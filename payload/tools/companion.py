"""The live page for a vide run: progress, footage, questions, gallery, plan and result.

    uv run python -m tools.companion runs/NN-name [--port 8765] [--open] [--hours 12]
    uv run python -m tools.companion wait runs/NN-name [--hours 6]
    uv run python -m tools.companion                   (gallery only)

Started once, right after intake creates the run folder, it stays up for the whole run. The page
polls /api/state, which is built from the run folder on every request (tools.progress), so each
stage only has to write its files. A second start for the same run finds the running server
through runs/NN-name/.companion.json, opens the page and exits at once.

Questions: every answer is written to decisions.json at once. "Send to Claude Code" completes the
file and leaves the marker .companion/questions-sent; `wait` exits 0 when it appears (3 when
--hours pass first), which is how the session knows to carry on.

When tools.run_state reports done, the page loads the finished reel into memory and says goodbye
(/api/bye); the server then stops (or DONE_GRACE seconds after done with no page) and exits 0. A revision
starts it again after creating vN+1/. It listens on 127.0.0.1 only; with nothing done in --hours
it exits 3.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
import re
import subprocess
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from tools import progress
from tools.run_state import next_stage
from tools.validate import validate_data

ROOT = Path(__file__).resolve().parent.parent
PAGE = Path(__file__).with_name("companion.html")
PICKS = "gallery-picks"
NO_PICKS = "No preference: Claude proposes the graphics in the plan"
DONE_GRACE = 120  # seconds the finished page waits for a browser before closing anyway
INSTANCE = ".companion.json"
CHUNK = 1 << 20


# ---- decisions --------------------------------------------------------------------------------

def _refresh(decisions: dict) -> None:
    decisions["complete"] = all(q["answer"] is not None for q in decisions["questions"])


def set_answer(decisions: dict, qid: str, answer: str | None) -> None:
    """Record the user's answer; an empty answer reopens the question."""
    entry = next((q for q in decisions["questions"] if q["id"] == qid and qid != PICKS), None)
    if entry is None:
        raise KeyError(qid)
    text = (answer or "").strip()
    entry["answer"], entry["answeredBy"] = (text, "user") if text else (None, None)
    _refresh(decisions)


def set_gallery(decisions: dict, picks: list[dict], note: str) -> None:
    """Keep the gallery choices as one question, so later stages find them with the rest."""
    decisions["questions"] = [q for q in decisions["questions"] if q["id"] != PICKS]
    note = " ".join((note or "").split())
    if picks or note:
        chosen = ", ".join(f"{p['title']} ({p['component']})" for p in picks) or "nothing picked"
        decisions["questions"].append({
            "id": PICKS, "topic": "graphics",
            "question": "Which graphics from the gallery should this reel use?",
            "basis": "Chosen by the user in the companion page's gallery.",
            "default": NO_PICKS, "asked": True,
            "answer": f"Use: {chosen}." + (f" Note: {note}" if note else ""), "answeredBy": "user"})
    _refresh(decisions)


def gallery_picks(decisions: dict) -> dict:
    entry = next((q for q in decisions["questions"] if q["id"] == PICKS), None)
    if not entry or not entry["answer"]:
        return {"components": [], "note": ""}
    chosen, _, note = entry["answer"].partition(" Note: ")
    return {"components": re.findall(r"\(([A-Z][A-Za-z0-9]*)\)", chosen), "note": note}


def take_defaults(decisions: dict) -> None:
    """Answer every open question with its default, marked as a default so the user can still change it."""
    for q in decisions["questions"]:
        if q["answer"] is None:
            q["answer"], q["answeredBy"] = q["default"], "default"
    _refresh(decisions)


def finish(decisions: dict, use_defaults: bool) -> list[str]:
    """Complete the file. Returns the asked questions still open (then nothing is changed)."""
    open_ids = [q["id"] for q in decisions["questions"] if q["asked"] and q["answer"] is None]
    if open_ids and not use_defaults:
        return open_ids
    take_defaults(decisions)
    return []


def sent_marker(run_dir: Path) -> Path:
    return Path(run_dir) / ".companion" / "questions-sent"


def mark_sent(run_dir: Path) -> None:
    marker = sent_marker(run_dir)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + "\n")


def wait_for_decisions(run_dir: Path, hours: float, poll: float = 1.0) -> int:
    """0 once the user has sent the questions, 3 if --hours pass first."""
    deadline = time.time() + hours * 3600
    while time.time() < deadline:
        if sent_marker(run_dir).exists():
            return 0
        time.sleep(poll)
    return 3


def save(run_dir: Path, decisions: dict) -> None:
    errors = validate_data("decisions", decisions)
    if errors:
        raise ValueError("; ".join(errors))
    target = run_dir / "decisions.json"
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(decisions, indent=1, ensure_ascii=False) + "\n")
    tmp.replace(target)


# ---- one server per run ------------------------------------------------------------------------

def write_instance(run_dir: Path, url: str) -> None:
    (Path(run_dir) / INSTANCE).write_text(json.dumps({"pid": os.getpid(), "url": url}) + "\n")


def remove_instance(run_dir: Path) -> None:
    (Path(run_dir) / INSTANCE).unlink(missing_ok=True)


def running_instance(run_dir: Path) -> str | None:
    """The address of the server already serving this run, if one answers."""
    try:
        info = json.loads((Path(run_dir) / INSTANCE).read_text())
        os.kill(int(info["pid"]), 0)
        with urllib.request.urlopen(info["url"] + "api/ping", timeout=2) as response:
            if json.loads(response.read()).get("runName") == Path(run_dir).name:
                return info["url"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


# ---- thumbnails -------------------------------------------------------------------------------

_thumb_slots = threading.Semaphore(3)


def make_thumb(source: Path, cache: Path) -> Path | None:
    """A small JPEG of a photo or of a clip's first second, cached by path and modification time."""
    stat = source.stat()
    key = hashlib.sha1(f"{source.resolve()}|{stat.st_mtime_ns}|{stat.st_size}".encode()).hexdigest()[:20]
    target = cache / f"{key}.jpg"
    if target.is_file():
        return target
    cache.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp.jpg")
    with _thumb_slots:
        if source.suffix.lower() in progress.VIDEO:
            hlg = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_transfer",
                                  "-of", "csv=p=0", str(source)], capture_output=True, text=True).stdout.strip().startswith("arib-std-b67")
            look = ",eq=contrast=1.2:saturation=1.35:gamma=0.9" if hlg else ""  # phone HDR looks washed out untreated
            for at in ("1", "0"):
                subprocess.run(["ffmpeg", "-v", "error", "-ss", at, "-i", str(source), "-frames:v", "1",
                                "-vf", f"scale=480:-2{look}", "-q:v", "4", "-y", str(tmp)], capture_output=True)
                if tmp.is_file() and tmp.stat().st_size:
                    break
        else:
            subprocess.run(["sips", "-s", "format", "jpeg", "-Z", "640", str(source), "--out", str(tmp)], capture_output=True)
    if not tmp.is_file() or not tmp.stat().st_size:
        return None
    tmp.replace(target)
    return target


# ---- server -----------------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    server: "Companion"

    def log_message(self, *args) -> None:  # keep the terminal quiet
        pass

    def handle(self) -> None:
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):  # the browser stopped a video mid-transfer
            pass

    def reply(self, status: int, body: bytes, kind: str, extra: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def reply_json(self, status: int, data) -> None:
        self.reply(status, json.dumps(data).encode(), "application/json")

    def local(self) -> bool:
        """Refuse requests that reach us under another site's name (DNS rebinding)."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        return host in ("127.0.0.1", "localhost")

    def state(self) -> dict:
        server = self.server
        index = server.gallery_dir / "index.json"
        gallery = json.loads(index.read_text()) if index.exists() else []
        decisions = server.load()
        questions = [q for q in decisions["questions"] if q["id"] != PICKS] if decisions else []
        snap = progress.snapshot(server.run_dir) if server.run_dir else None
        if snap:
            server.note_stage(snap["stage"], time.time())
        data = {"runName": server.run_dir.name if server.run_dir else None, "questions": questions, "gallery": gallery,
                "picks": gallery_picks(decisions) if decisions else {"components": [], "note": ""},
                "finished": server.finished, "progress": snap}
        data["stamp"] = hashlib.sha1(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()[:16]
        return data

    def do_GET(self) -> None:
        if not self.local():
            return self.reply_json(403, {"error": "this page only answers on 127.0.0.1"})
        parts = urlsplit(self.path)
        path, query = parts.path, parse_qs(parts.query)
        if path == "/":
            return self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        if path == "/api/ping":
            return self.reply_json(200, {"runName": self.server.run_dir.name if self.server.run_dir else None})
        if path == "/api/state":
            return self.reply_json(200, self.state())
        if path.startswith("/gallery/"):
            base = self.server.gallery_dir.resolve()
            target = (base / unquote(path[len("/gallery/"):])).resolve()
            return self.send_path(target if target.parent == base else None)
        if path in ("/file", "/thumb"):
            wanted = Path(query.get("p", [""])[0])
            if not self.server.run_dir or not wanted.is_absolute() or not progress.allowed(wanted, progress.media_roots(self.server.run_dir)):
                return self.reply_json(404, {"error": "not found"})
            if path == "/file":
                return self.send_path(wanted.resolve())
            if not wanted.is_file():
                return self.reply_json(404, {"error": "not found"})
            thumb = make_thumb(wanted, self.server.run_dir / ".companion" / "thumbs")
            return self.send_path(thumb, cache=True)
        self.reply_json(404, {"error": "not found"})

    do_HEAD = do_GET

    def send_path(self, target: Path | None, cache: bool = False) -> None:
        """Send a file, reading only the asked range from disk (clips can be hundreds of MB)."""
        if target is None or not target.is_file():
            return self.reply_json(404, {"error": "not found"})
        size = target.stat().st_size
        kind = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        start, end, status = 0, size - 1, 200
        asked = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if asked and (asked[1] or asked[2]):  # browsers ask for video in ranges
            start = int(asked[1]) if asked[1] else max(0, size - int(asked[2]))
            end = min(int(asked[2]), size - 1) if asked[1] and asked[2] else size - 1
            if start > end:
                return self.reply(416, b"", kind, {"Content-Range": f"bytes */{size}"})
            status = 206
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "max-age=86400" if cache else "no-store")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if self.command == "HEAD":
            return
        with target.open("rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(CHUNK, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    def do_POST(self) -> None:
        server = self.server
        if not self.local() or "application/json" not in (self.headers.get("Content-Type") or ""):
            return self.reply_json(403, {"error": "refused"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except ValueError:
            return self.reply_json(400, {"error": "the request was not JSON"})
        if self.path == "/api/bye":  # the page holds the finished reel in memory: safe to close
            server.done_shown = True
            return self.reply_json(200, {"closing": server.done_since is not None})
        if self.path == "/api/reveal":
            export = progress.snapshot(server.run_dir)["export"] if server.run_dir else None
            if not export or not Path(export).is_file():
                return self.reply_json(409, {"error": "there is no exported reel yet"})
            subprocess.run(["open", "-R", export], check=False)
            return self.reply_json(200, {"revealed": export})
        with server.lock:
            decisions = server.load()
            if decisions is None:
                return self.reply_json(409, {"error": "no questions are open, so there is nothing to save"})
            if server.finished:
                return self.reply_json(409, {"error": "these choices were already sent to Claude Code"})
            try:
                if self.path == "/api/answer":
                    set_answer(decisions, str(body.get("id")), body.get("answer"))
                elif self.path == "/api/gallery":
                    known = {g["component"]: g["title"] for g in self.state()["gallery"]}
                    picks = [{"component": c, "title": known[c]} for c in body.get("components", []) if c in known]
                    set_gallery(decisions, picks, str(body.get("note") or ""))
                elif self.path == "/api/defaults":
                    take_defaults(decisions)
                elif self.path == "/api/finish":
                    still_open = finish(decisions, bool(body.get("useDefaults")))
                    if still_open:
                        return self.reply_json(409, {"error": "some questions have no answer yet", "open": still_open})
                else:
                    return self.reply_json(404, {"error": "not found"})
                save(server.run_dir, decisions)
            except KeyError as exc:
                return self.reply_json(404, {"error": f"no question called {exc.args[0]}"})
            except ValueError as exc:
                return self.reply_json(400, {"error": str(exc)})
            if self.path == "/api/finish":
                mark_sent(server.run_dir)
        self.reply_json(200, self.state())


class Companion(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, run_dir: Path | None, gallery_dir: Path):
        super().__init__(address, Handler)
        self.run_dir, self.gallery_dir = (Path(run_dir) if run_dir else None), gallery_dir
        self.lock = threading.Lock()
        self.done_since: float | None = None
        self.done_shown = False

    @property
    def finished(self) -> bool:
        """The questions were sent (a file, so a restarted page still knows), or the run has moved past them."""
        if not self.run_dir:
            return False
        return sent_marker(self.run_dir).exists() or next_stage(self.run_dir)["stage"] not in ("intake", "analyze", "questions")

    def load(self) -> dict | None:
        if self.run_dir is None or not (self.run_dir / "decisions.json").exists():
            return None
        return json.loads((self.run_dir / "decisions.json").read_text())

    def note_stage(self, stage: str, now: float) -> None:
        if stage == "done":
            if self.done_since is None:
                self.done_since = now
        else:  # a revision started: carry on
            self.done_since, self.done_shown = None, False

    def should_close(self, now: float) -> bool:
        return self.done_since is not None and (self.done_shown or now - self.done_since > DONE_GRACE)


def make_server(run_dir: Path | None, gallery_dir: Path, port: int) -> Companion:
    last = None
    for candidate in ([0] if port == 0 else range(port, port + 20)):
        try:
            return Companion(("127.0.0.1", candidate), run_dir, gallery_dir)
        except OSError as exc:  # port taken: try the next one
            last = exc
    raise SystemExit(f"companion: no free port from {port}: {last}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("args", nargs="*", help="[wait] [runs/NN-name]")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--hours", type=float, default=None)
    ap.add_argument("--stay", action="store_true", help="keep serving after the reel is finished (to look back over a run)")
    a = ap.parse_args(argv)
    if a.args[:1] == ["wait"]:
        if len(a.args) != 2:
            raise SystemExit("usage: python -m tools.companion wait runs/NN-name")
        code = wait_for_decisions(Path(a.args[1]), a.hours or 6)
        print("companion: questions sent" if code == 0 else "companion: nothing sent in time", flush=True)
        return code
    run_dir = Path(a.args[0]) if a.args else None
    if run_dir and not run_dir.is_dir():
        raise SystemExit(f"companion: {run_dir} does not exist yet; create the run folder first")
    if run_dir and (url := running_instance(run_dir)):
        print(f"companion: {url} (already running)", flush=True)
        if a.open:
            webbrowser.open(url)
        return 0
    server = make_server(run_dir, ROOT / "motion" / "gallery", a.port)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"companion: {url}", flush=True)
    if run_dir:
        write_instance(run_dir, url)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    if a.open:
        webbrowser.open(url)
    idle = (a.hours or 12) * 3600
    last_change, last_stage = time.time(), None
    try:
        while True:
            time.sleep(1)
            now = time.time()
            if run_dir:
                stage = next_stage(run_dir)["stage"]
                server.note_stage(stage, now)
                if stage != last_stage:
                    last_change, last_stage = now, stage
                if not a.stay and server.should_close(now):
                    time.sleep(1)  # let the page receive its last reply
                    print("companion: the reel is finished; page closed", flush=True)
                    return 0
            if now - last_change > idle:
                print("companion: closed after a long time with no progress", flush=True)
                return 3
    finally:
        server.shutdown()
        server.server_close()
        if run_dir:
            remove_instance(run_dir)


if __name__ == "__main__":
    raise SystemExit(main())
