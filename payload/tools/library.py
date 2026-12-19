"""Asset library: analyse each footage file and each song once, reuse it in every run.

    uv run python -m tools.library scan <footage folder>
    uv run python -m tools.library ingest-footage <footage.json> --run <run-name> [--sheets <dir>] [--replace]
    uv run python -m tools.library catalogue <footage folder> <out footage.json>
    uv run python -m tools.library ingest-beats <raw beats.json> --id <audioAssetId> --start <s> --title T --artist A --bpm N
    uv run python -m tools.library ingest-song <song.json> --run <run-name> [--reason "..."]
    uv run python -m tools.library beats <audioAssetId> <startSeconds> <seconds> <out beats.raw.json>
    uv run python -m tools.library song <audioAssetId> [<startSeconds> <seconds>]

Trust (every stored fact has a basis: estimated, measured or confirmed; only the user confirms):
    uv run python -m tools.library unconfirmed <run_dir> [--json]      facts the run's plan uses that are not confirmed, and open flags
    uv run python -m tools.library confirm <run_dir> [--only song|footage]   after the user says they watched/listened
    uv run python -m tools.library correct-word <id> --at <s> [--start <startSeconds>] --text W [--new-at <s>] --run R --reason "..."
    uv run python -m tools.library correct-segment <file|fingerprint> <segmentId> --set field=value --run R --reason "..."
    uv run python -m tools.library flag|clear-flag songs|footage <key> [--at <song s>] [--segment id] --run R --note|--reason "..."
    uv run python -m tools.library undo songs|footage <key>             restore the previous version from library/history/
    uv run python -m tools.library check-plan <run_dir>                 plan lyric words vs the library
    uv run python -m tools.library crosscheck-song <run_dir> <transcript.json>
    uv run python -m tools.library shot-sheet <run_dir> <export> <out.jpg>

Footage lives in library/footage/<fingerprint>.json. The fingerprint is a hash of the file's size and its first
and last MiB, so a renamed or copied file is still recognised and an edited one is not. Songs live in
library/songs/<audioAssetId>.json, in song seconds (from the start of the track); reel time = song time - startSeconds.
"""

from __future__ import annotations

import argparse
import datetime
import re
import hashlib
import json
import shutil
import statistics
import sys
from pathlib import Path

from tools.validate import validate_data

LIBRARY = Path(__file__).resolve().parent.parent / "library"
MEDIA_EXTS = {".mp4", ".mov", ".m4v", ".jpg", ".jpeg", ".png", ".heic"}
CHUNK = 1 << 20


def fingerprint(path: Path) -> str:
    path = Path(path)
    size = path.stat().st_size
    h = hashlib.sha256(str(size).encode())
    with path.open("rb") as f:
        h.update(f.read(CHUNK))
        if size > CHUNK:
            f.seek(max(CHUNK, size - CHUNK))
            h.update(f.read(CHUNK))
    return h.hexdigest()[:16]


def _today() -> str:
    return datetime.date.today().isoformat()


def _keep_history(kind: str, key: str, before: dict | None, after: dict, run: str, reason: str) -> None:
    """Append the previous version of a library entry to library/history/<kind>/<key>.jsonl before it changes."""
    strip = lambda d: {k: v for k, v in d.items() if k != "seenAs"}
    if before is None or strip(before) == strip(after):
        return
    p = LIBRARY / "history" / kind / f"{key}.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps({"date": _today(), "run": run, "reason": reason, "before": before}, ensure_ascii=False) + "\n")


def _save_footage(entry: dict, run: str, reason: str) -> None:
    if errors := validate_data("library-footage", entry):
        raise ValueError(f"footage entry is invalid: {errors[0]}")
    _keep_history("footage", entry["fingerprint"], load_footage(entry["fingerprint"]), entry, run, reason)
    _write(_footage_path(entry["fingerprint"]), entry)


def _media(folder: Path) -> list[Path]:
    return sorted(p for p in Path(folder).iterdir() if p.is_file() and p.suffix.lower() in MEDIA_EXTS and not p.name.startswith("."))


def _footage_path(fp: str) -> Path:
    return LIBRARY / "footage" / f"{fp}.json"


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def load_footage(fp: str) -> dict | None:
    p = _footage_path(fp)
    return json.loads(p.read_text()) if p.exists() else None


# ---------------- footage ----------------

def scan(folder: Path) -> dict:
    """Split a footage folder into files the library knows and files that still need analysing."""
    known, new = [], []
    for p in _media(folder):
        fp = fingerprint(p)
        (known if _footage_path(fp).exists() else new).append({"file": p.name, "fingerprint": fp})
    return {"dir": str(Path(folder).resolve()), "known": known, "new": new}


def ingest_footage(catalogue_path: Path, run: str, sheets: Path | None = None, replace: bool = False,
                   reason: str = "re-analysed") -> dict:
    """Store every item of a run's footage.json (or a partial one holding only new files) in the library."""
    data = json.loads(Path(catalogue_path).read_text())
    if errors := validate_data("footage", data):
        raise ValueError(f"{catalogue_path} is not a valid footage catalogue: {errors[0]}")
    folder = Path(data["dir"])
    report = {"added": [], "kept": [], "replaced": []}
    for item in data["items"]:
        path = folder / item["file"]
        fp = fingerprint(path)
        old = load_footage(fp)
        seen = sorted(set((old or {}).get("seenAs", [])) | {str(path.resolve())})
        if old and not replace:
            old["seenAs"] = seen
            _write(_footage_path(fp), old)
            report["kept"].append(item["file"])
            continue
        sheet = None
        if sheets and (src := Path(sheets) / f"{path.stem}.jpg").exists():
            sheet = f"sheets/{fp}.jpg"
            (LIBRARY / "sheets").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, LIBRARY / sheet)
        elif old:
            sheet = old.get("sheet")
        entry = {"fingerprint": fp, "kind": item["kind"], "width": item["width"], "height": item["height"],
                 "durationSeconds": item["durationSeconds"], "seenAs": seen, "analysedIn": run, "sheet": sheet,
                 "segments": item["segments"]}
        if old and old.get("flags"):
            entry["flags"] = old["flags"]
        _save_footage(entry, run, reason)
        report["replaced" if old else "added"].append(item["file"])
    return report


def catalogue(folder: Path, out: Path) -> list[str]:
    """Write a run's footage.json from the library. Returns the files not yet in the library (and then writes nothing)."""
    folder = Path(folder).resolve()
    items, missing = [], []
    for p in _media(folder):
        entry = load_footage(fingerprint(p))
        if entry is None:
            missing.append(p.name)
            continue
        items.append({"file": p.name, "kind": entry["kind"], "width": entry["width"], "height": entry["height"],
                      "durationSeconds": entry["durationSeconds"], "segments": entry["segments"]})
    if missing:
        return missing
    data = {"dir": str(folder), "items": items}
    if errors := validate_data("footage", data):
        raise ValueError(f"library entries make an invalid catalogue: {errors[0]}")
    _write(Path(out), data)
    return []


# ---------------- songs ----------------

def _song_path(audio_id: str) -> Path:
    return LIBRARY / "songs" / f"{audio_id}.json"


def load_song(audio_id: str) -> dict | None:
    p = _song_path(audio_id)
    return json.loads(p.read_text()) if p.exists() else None


def _save_song(song: dict, run: str = "", reason: str = "") -> None:
    if errors := validate_data("library-song", song):
        raise ValueError(f"song entry is invalid: {errors[0]}")
    _keep_history("songs", song["audioAssetId"], load_song(song["audioAssetId"]), song, run, reason)
    _write(_song_path(song["audioAssetId"]), song)


def ingest_beats(audio_id: str, raw_path: Path, start: float, title: str, artist: str, bpm: float) -> None:
    """Store an Edits beat grid (beats-*.raw.json, as saved in a run) in song seconds.

    Edits markers carry timelineSeconds and sourceSeconds. When sourceSeconds differs from timelineSeconds by a
    constant it is already song time; when the two are equal the grid was read relative to the placed song, so
    song time = startSeconds + timelineSeconds.
    """
    raw = json.loads(Path(raw_path).read_text())
    markers = raw.get("markers") or raw.get("beats") or []
    if not markers:
        raise ValueError(f"{raw_path} has no beat markers")
    offset = statistics.median(m["sourceSeconds"] - m["timelineSeconds"] for m in markers)
    to_song = (lambda m: m["sourceSeconds"]) if abs(offset) > 0.05 else (lambda m: start + m["timelineSeconds"])
    new = [{"at": round(to_song(m), 3), "downbeat": bool(m.get("isDownbeat"))} for m in markers]
    song = load_song(audio_id) or {"audioAssetId": audio_id, "title": title, "artist": artist, "bpm": bpm}
    old = [b for b in song.get("beats", []) if not (new[0]["at"] - 0.01 <= b["at"] <= new[-1]["at"] + 0.01)]
    song["beats"] = sorted(old + new, key=lambda b: b["at"])
    lo = min(start, new[0]["at"])
    hi = new[-1]["at"]
    if cover := song.get("beatsCover"):
        if cover["from"] <= hi and lo <= cover["to"]:
            lo, hi = min(lo, cover["from"]), max(hi, cover["to"])
    song["beatsCover"] = {"from": round(lo, 3), "to": round(hi, 3)}
    _save_song(song, "", "beat grid stored")


def ingest_song(path: Path, run: str = "", reason: str = "") -> None:
    """Merge a measured song analysis (sections, lines, words, notes) into the library entry. Beats are kept."""
    new = json.loads(Path(path).read_text())
    song = load_song(new["audioAssetId"]) or {}
    for key in ("measured", "notes"):
        if key in new:
            new[key] = song.get(key, []) + [x for x in new[key] if x not in song.get(key, [])]
    _save_song({**song, **new}, run, reason or "song analysis stored")


def beats_for_run(audio_id: str, start: float, seconds: float, out: Path) -> bool:
    """Write a run's beats file from the library if the stored grid covers start..start+seconds."""
    song = load_song(audio_id)
    cover = (song or {}).get("beatsCover")
    if not cover or cover["from"] > start + 0.5 or cover["to"] < start + seconds - 0.5:
        return False
    markers = [{"timelineSeconds": round(b["at"] - start, 3), "sourceSeconds": b["at"], "isDownbeat": b["downbeat"]}
               for b in song["beats"] if start <= b["at"] <= start + seconds]
    _write(Path(out), {"source": "library", "audioAssetId": audio_id, "startSeconds": start,
                       "estimatedBpm": song["bpm"], "markers": markers})
    return True


def reel_view(audio_id: str, start: float, seconds: float) -> dict:
    """The song's measured structure in reel time for a reel that starts at `start` and runs `seconds`."""
    song = load_song(audio_id) or {}
    r = lambda t: round(t - start, 3)
    end = start + seconds
    sections = [{**s, "from": max(0.0, r(s["from"])), "to": min(float(seconds), r(s["to"]))}
                for s in song.get("sections", []) if s["to"] > start and s["from"] < end]
    lines = [{**ln, "start": r(ln["start"]), "end": None if ln["end"] is None else r(ln["end"])}
             for ln in song.get("lines", []) if ln["start"] < end and (ln["end"] is None or ln["end"] > start)]
    all_lines = song.get("lines", [])
    clean = []
    for a, b in zip(all_lines, all_lines[1:]):
        if a["end"] is not None and start < a["end"] <= end:
            clean.append({"at": r(a["end"]), "gapUntil": r(b["start"])})
    words = [{**w, "at": r(w["at"])} for w in song.get("words", []) if start <= w["at"] < end]
    measured = [m for m in song.get("measured", []) if m["to"] > start and m["from"] < end]
    return {"audioAssetId": audio_id, "startSeconds": start, "seconds": seconds, "measured": measured,
            "sections": sections, "lines": lines, "cleanEnds": clean, "words": words, "notes": song.get("notes", [])}


# ---------------- trust: how sure each fact is, corrections, flags ----------------

ORDER = {"estimated": 0, "measured": 1, "confirmed": 2}
basis = lambda x: x.get("basis", "measured")


def run_context(run_dir: Path) -> dict:
    """What a run's latest plan uses from the library: the song range and the footage segments."""
    run_dir = Path(run_dir)
    versions = sorted((int(m.group(1)), d) for d in run_dir.glob("v*") if (m := re.fullmatch(r"v(\d+)", d.name)))
    if not versions:
        raise ValueError(f"{run_dir} has no plan version")
    version, vdir = versions[-1]
    plan = json.loads((vdir / "reel-plan.json").read_text())
    music = plan.get("music") or {}
    footage = json.loads((run_dir / "footage.json").read_text())
    folder = Path(footage["dir"])
    fps = {}
    segments = []
    for s in plan["shots"]:
        if s.get("segmentId") in (None, "black") or not s.get("file"):
            continue
        path = folder / s["file"]
        if not path.exists():
            continue
        if s["file"] not in fps:
            fps[s["file"]] = fingerprint(path)
        segments.append({"shot": s["n"], "fingerprint": fps[s["file"]], "segment": s["segmentId"],
                         "start": s["start"], "end": s["end"]})
    return {"run": run_dir.name, "version": version, "label": f"{run_dir.name} v{version}", "plan": plan,
            "audioAssetId": music.get("audioAssetId"), "start": music.get("startSeconds", 0.0),
            "seconds": plan["reelDuration"], "segments": segments}


def _open_flags(entry: dict) -> list[dict]:
    return [f for f in entry.get("flags", []) if f["open"]]


def _flag_near(entry: dict, at: float, tol: float = 0.3) -> bool:
    return any("at" in f and abs(f["at"] - at) <= tol for f in _open_flags(entry))


def unconfirmed(run_dir: Path) -> dict:
    """Stored facts the run's plan relies on that the user has not confirmed, and open flags."""
    ctx = run_context(run_dir)
    start, end = ctx["start"], ctx["start"] + ctx["seconds"]
    out = {"song": [], "footage": [], "flags": [], "label": ctx["label"]}
    if ctx["audioAssetId"]:
        song = load_song(ctx["audioAssetId"])
        if song is None:
            out["song"].append("The song is not in the library: its structure was not measured.")
        else:
            lines = [ln for ln in song.get("lines", []) if start <= ln["start"] < end]
            words = [w for w in song.get("words", []) if start <= w["at"] < end]
            for ln in lines:
                nxt = min([x["start"] for x in song.get("lines", []) if x["start"] > ln["start"]] + [end])
                ws = [w for w in words if ln["start"] - 0.05 <= w["at"] < nxt - 0.05]
                worst = min([basis(ln)] + [basis(w) for w in ws], key=ORDER.get)
                if worst != "confirmed":
                    out["song"].append(f"Lyric line '{ln['text']}' at {ln['start'] - start:.2f} s: {worst}, not confirmed by you.")
            if not lines and song.get("sections"):
                out["song"].append("Song sections (sung / music only) are measured, not heard.")
            for f in _open_flags(song):
                if "at" not in f or start <= f["at"] < end:
                    where = f" at {f['at'] - start:.2f} s" if "at" in f else ""
                    out["flags"].append(f"Song{where}: {f['note']} (flagged in {f['run']})")
    seen = set()
    for s in ctx["segments"]:
        entry = load_footage(s["fingerprint"])
        if entry is None or (s["fingerprint"], s["segment"]) in seen:
            continue
        seen.add((s["fingerprint"], s["segment"]))
        seg = next((x for x in entry["segments"] if x["id"] == s["segment"]), None)
        if seg and basis(seg) != "confirmed":
            out["footage"].append(s["segment"])
        for f in _open_flags(entry):
            if f.get("segment") in (None, s["segment"]):
                out["flags"].append(f"Shot {s['shot']} ({s['segment']}): {f['note']} (flagged in {f['run']})")
    return out


def format_unconfirmed(u: dict) -> list[str]:
    lines = [f"Needs your check: {x}" for x in u["flags"]] + u["song"]
    if u["footage"]:
        lines.append(f"{len(u['footage'])} shot descriptions come from the library and are not confirmed by you "
                     f"({', '.join(u['footage'][:6])}{', ...' if len(u['footage']) > 6 else ''}).")
    return lines


def confirm(run_dir: Path, song: bool = True, footage: bool = True) -> dict:
    """Mark what the run's latest version used as confirmed. Call only when the user says they watched (and, for the
    song, listened to) that version and did not object. Flagged items are left as they are."""
    ctx = run_context(run_dir)
    start, end = ctx["start"], ctx["start"] + ctx["seconds"]
    report = {"words": 0, "lines": 0, "segments": 0, "skippedFlagged": []}
    if song and ctx["audioAssetId"] and (entry := load_song(ctx["audioAssetId"])):
        new = json.loads(json.dumps(entry))
        for key, tkey in (("words", "at"), ("lines", "start")):
            for x in new.get(key, []):
                if start <= x[tkey] < end and basis(x) != "confirmed":
                    if _flag_near(new, x[tkey]):
                        report["skippedFlagged"].append(f"{x['text']} at {x[tkey] - start:.2f} s")
                        continue
                    x["basis"], x["confirmedIn"] = "confirmed", ctx["label"]
                    report[key] += 1
        _save_song(new, ctx["run"], f"confirmed by the user after {ctx['label']}")
    if footage:
        for fp in {s["fingerprint"] for s in ctx["segments"]}:
            entry = load_footage(fp)
            if entry is None:
                continue
            used = {s["segment"] for s in ctx["segments"] if s["fingerprint"] == fp}
            flagged = {f.get("segment") for f in _open_flags(entry)}
            new = json.loads(json.dumps(entry))
            for seg in new["segments"]:
                if seg["id"] in used and basis(seg) != "confirmed":
                    if seg["id"] in flagged or None in flagged:
                        report["skippedFlagged"].append(seg["id"])
                        continue
                    seg["basis"], seg["confirmedIn"] = "confirmed", ctx["label"]
                    report["segments"] += 1
            _save_footage(new, ctx["run"], f"confirmed by the user after {ctx['label']}")
    return report


def _close_flags(entry: dict, run: str, at: float | None = None, segment: str | None = None, tol: float = 0.3) -> int:
    n = 0
    for f in _open_flags(entry):
        if (at is not None and "at" in f and abs(f["at"] - at) <= tol) or (segment is not None and f.get("segment") == segment):
            f["open"], f["closedBy"] = False, run
            n += 1
    return n


def correct_word(audio_id: str, at: float, text: str, run: str, reason: str, new_at: float | None = None,
                 tol: float = 0.15) -> dict:
    """The user corrected a lyric word: fix it in the library (song seconds) and mark it confirmed."""
    song = load_song(audio_id)
    if song is None:
        raise ValueError(f"song {audio_id} is not in the library")
    new = json.loads(json.dumps(song))
    near = sorted((abs(w["at"] - at), i) for i, w in enumerate(new.get("words", [])) if abs(w["at"] - at) <= tol)
    if not near:
        raise ValueError(f"no stored word within {tol} s of {at}")
    w = new["words"][near[0][1]]
    before = dict(w)
    w.update({"text": text, "basis": "confirmed", "confirmedIn": run})
    if new_at is not None:
        w["at"] = round(new_at, 3)
    new["words"].sort(key=lambda x: x["at"])
    _close_flags(new, run, at=at)
    _save_song(new, run, reason)
    return {"before": before, "after": w}


def correct_segment(fp: str, segment: str, fields: dict, run: str, reason: str) -> dict:
    """The user corrected a shot description: fix the stored segment and mark it confirmed."""
    entry = load_footage(fp)
    if entry is None:
        raise ValueError(f"footage {fp} is not in the library")
    new = json.loads(json.dumps(entry))
    seg = next((s for s in new["segments"] if s["id"] == segment), None)
    if seg is None:
        raise ValueError(f"{fp} has no segment {segment}")
    seg.update(fields)
    seg.update({"basis": "confirmed", "confirmedIn": run})
    _close_flags(new, run, segment=segment)
    _save_footage(new, run, reason)
    return seg


def add_flag(kind: str, key: str, note: str, run: str, at: float | None = None, segment: str | None = None) -> None:
    """Record a doubt about a stored fact. It is listed for the user until corrected or cleared."""
    flag = {"note": note, "run": run, "date": _today(), "open": True}
    if at is not None:
        flag["at"] = round(at, 3)
    if segment is not None:
        flag["segment"] = segment
    if kind == "songs":
        entry = load_song(key)
        if entry is None:
            raise ValueError(f"song {key} is not in the library")
        entry.setdefault("flags", []).append(flag)
        _save_song(entry, run, f"flagged: {note}")
    else:
        entry = load_footage(key)
        if entry is None:
            raise ValueError(f"footage {key} is not in the library")
        entry.setdefault("flags", []).append(flag)
        _save_footage(entry, run, f"flagged: {note}")


def clear_flag(kind: str, key: str, run: str, reason: str, at: float | None = None, segment: str | None = None) -> int:
    """Close a flag that turned out to be a false alarm (the stored fact was right)."""
    entry = load_song(key) if kind == "songs" else load_footage(key)
    n = _close_flags(entry, run, at=at, segment=segment)
    (_save_song if kind == "songs" else _save_footage)(entry, run, reason)
    return n


def undo(kind: str, key: str) -> str:
    """Restore the previous version of an entry from its history."""
    p = LIBRARY / "history" / kind / f"{key}.jsonl"
    rows = p.read_text().splitlines() if p.exists() else []
    if not rows:
        raise ValueError(f"no history for {kind}/{key}")
    last = json.loads(rows[-1])
    path = _song_path(key) if kind == "songs" else _footage_path(key)
    _write(path, last["before"])
    p.write_text("".join(r + "\n" for r in rows[:-1]))
    return f"restored {kind}/{key} to before '{last['reason']}' ({last['date']}, {last['run']})"


# ---------------- cross-checks on reuse ----------------

_norm = lambda s: re.sub(r"[^A-Z0-9]", "", s.upper())
TEXT_KEYS = ("text", "word", "token")
TIME_KEYS = ("start", "startSeconds", "startTime", "at", "timelineStart", "timelineSeconds")


def transcript_words(data, offset: float = 0.0) -> list[dict]:
    """Words with times from a transcribeClip result (any nesting), shifted by offset.

    A file may also hold {"pieces": [{"offset": <reel s where the piece starts>, "raw": <transcribeClip result>}]}."""
    if isinstance(data, dict) and "pieces" in data:
        return sorted((w for p in data["pieces"] for w in transcript_words(p["raw"], p.get("offset", 0.0))), key=lambda w: w["at"])
    out = []
    def walk(x):
        if isinstance(x, dict):
            tk = next((k for k in TEXT_KEYS if isinstance(x.get(k), str)), None)
            nk = next((k for k in TIME_KEYS if isinstance(x.get(k), (int, float))), None)
            if tk and nk and len(x[tk].split()) == 1:
                out.append({"text": x[tk], "at": round(x[nk] + offset, 3)})
                return
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(data)
    return sorted(out, key=lambda w: w["at"])


def crosscheck_song(run_dir: Path, transcript_path: Path, tol: float = 0.35) -> dict:
    """Compare the export's transcript with the stored words. Unconfirmed words the transcript hears as a different
    word are flagged; the check is stored on the song. Transcripts of songs are unreliable, so nothing is changed."""
    ctx = run_context(run_dir)
    song = load_song(ctx["audioAssetId"]) if ctx["audioAssetId"] else None
    if song is None:
        raise ValueError("the run's song is not in the library")
    heard = transcript_words(json.loads(Path(transcript_path).read_text()))
    start, end = ctx["start"], ctx["start"] + ctx["seconds"]
    stored = [w for w in song.get("words", []) if start <= w["at"] < end]
    matched, differs, missing = 0, [], []
    for w in stored:
        t = w["at"] - start
        near = [h for h in heard if abs(h["at"] - t) <= tol]
        if any(_norm(h["text"]) == _norm(w["text"]) for h in near):
            matched += 1
        elif near:
            differs.append((w, near[0]))
        else:
            missing.append(w)
    new = json.loads(json.dumps(song))
    notes = []
    for w, h in differs:
        note = f"stored {w['text']} at {w['at'] - start:.2f} s, the export's transcript heard {h['text'].upper()}"
        notes.append(note)
        if basis(w) != "confirmed" and not _flag_near(new, w["at"]):
            new.setdefault("flags", []).append({"note": note, "run": ctx["label"], "date": _today(), "open": True, "at": w["at"]})
    notes += [f"stored {w['text']} at {w['at'] - start:.2f} s, not heard in the transcript" for w in missing]
    new.setdefault("checks", []).append({"run": ctx["label"], "date": _today(), "kind": "export transcript",
                                         "matched": matched, "total": len(stored), "mismatches": notes[:30]})
    _save_song(new, ctx["run"], "cross-check against the export")
    return {"matched": matched, "total": len(stored), "differs": len(differs), "notHeard": len(missing), "notes": notes}


def check_plan(run_dir: Path, tol: float = 0.1) -> list[str]:
    """Lyric words in the plan's graphics that disagree with the library (a correction not stored, or a plan error)."""
    ctx = run_context(run_dir)
    song = load_song(ctx["audioAssetId"]) if ctx["audioAssetId"] else None
    if song is None:
        return []
    start = ctx["start"]
    lib = [{"text": w["text"], "at": w["at"] - start} for w in song.get("words", [])]
    out = []
    for g in ctx["plan"].get("graphics", []):
        words = (g.get("props") or {}).get("words")
        if not isinstance(words, list) or not words or not isinstance(words[0], dict) or "at" not in words[0]:
            continue
        span = (g["start"], g["end"])
        for w in words:
            near = [x for x in lib if abs(x["at"] - w["at"]) <= tol]
            if not near:
                out.append(f"{g['id']}: plan has {w['text']} at {w['at']:.2f} s; the library has no word there")
            elif not any(_norm(x["text"]) == _norm(w["text"]) for x in near):
                out.append(f"{g['id']}: plan has {w['text']} at {w['at']:.2f} s; the library has {near[0]['text']}")
        for x in lib:
            if span[0] <= x["at"] < span[1] and not any(abs(w["at"] - x["at"]) <= tol for w in words):
                out.append(f"{g['id']}: the library has {x['text']} at {x['at']:.2f} s; the plan shows no word there")
    return out


def shot_sheet(run_dir: Path, export: Path, out: Path, cols: int = 4, cell_w: int = 480) -> int:
    """One frame from the middle of the first shot that uses each segment in the export, captioned with the library's stored description,
    so each description can be checked against the picture."""
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    ctx = run_context(run_dir)
    cap = cv2.VideoCapture(str(export))
    cells = []
    font = ImageFont.load_default(size=15)
    done = set()
    for s in ctx["segments"]:
        if (s["fingerprint"], s["segment"]) in done:
            continue
        done.add((s["fingerprint"], s["segment"]))
        entry = load_footage(s["fingerprint"])
        seg = next((x for x in (entry or {}).get("segments", []) if x["id"] == s["segment"]), None)
        cap.set(cv2.CAP_PROP_POS_MSEC, (s["start"] + s["end"]) / 2 * 1000)
        ok, frame = cap.read()
        if not ok:
            continue
        h, w = frame.shape[:2]
        img = Image.fromarray(cv2.cvtColor(cv2.resize(frame, (cell_w, round(h * cell_w / w))), cv2.COLOR_BGR2RGB))
        cell = Image.new("RGB", (cell_w, img.height + 60), "white")
        cell.paste(img, (0, 0))
        text = f"{s['shot']} {s['segment']} [{basis(seg) if seg else 'not in library'}]: {seg['content'] if seg else ''}"
        d = ImageDraw.Draw(cell)
        line, y = "", img.height + 3
        for word in text.split():
            if d.textlength(line + " " + word, font=font) > cell_w - 8 and line:
                d.text((4, y), line, fill="black", font=font)
                line, y = word, y + 18
            else:
                line = (line + " " + word).strip()
        if y < img.height + 58:
            d.text((4, y), line, fill="black", font=font)
        cells.append(cell)
    if not cells:
        raise ValueError("no frames read from the export")
    ch = max(c.height for c in cells)
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, rows * ch), "white")
    for i, c in enumerate(cells):
        sheet.paste(c, ((i % cols) * cell_w, (i // cols) * ch))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=85)
    return len(cells)


# ---------------- CLI ----------------

def _footage_key(x: str) -> str:
    return fingerprint(Path(x)) if Path(x).is_file() else x


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tools.library")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan"); s.add_argument("folder")
    s = sub.add_parser("ingest-footage"); s.add_argument("catalogue"); s.add_argument("--run", required=True)
    s.add_argument("--sheets"); s.add_argument("--replace", action="store_true")
    s = sub.add_parser("catalogue"); s.add_argument("folder"); s.add_argument("out")
    s = sub.add_parser("ingest-beats"); s.add_argument("raw"); s.add_argument("--id", required=True)
    s.add_argument("--start", type=float, required=True); s.add_argument("--title", required=True)
    s.add_argument("--artist", required=True); s.add_argument("--bpm", type=float, required=True)
    s = sub.add_parser("ingest-song"); s.add_argument("file"); s.add_argument("--run", required=True)
    s.add_argument("--reason", default="")
    s = sub.add_parser("unconfirmed"); s.add_argument("run_dir"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("confirm"); s.add_argument("run_dir")
    s.add_argument("--only", choices=["song", "footage"])
    s = sub.add_parser("correct-word"); s.add_argument("id"); s.add_argument("--at", type=float, required=True)
    s.add_argument("--start", type=float, help="give --at in reel time for a reel starting at this song second")
    s.add_argument("--text", required=True); s.add_argument("--new-at", type=float)
    s.add_argument("--run", required=True); s.add_argument("--reason", required=True)
    s = sub.add_parser("correct-segment"); s.add_argument("footage", help="file path or fingerprint")
    s.add_argument("segment"); s.add_argument("--set", action="append", required=True, metavar="FIELD=VALUE")
    s.add_argument("--run", required=True); s.add_argument("--reason", required=True)
    for name in ("flag", "clear-flag"):
        s = sub.add_parser(name); s.add_argument("kind", choices=["songs", "footage"]); s.add_argument("key")
        s.add_argument("--at", type=float, help="song seconds"); s.add_argument("--segment")
        s.add_argument("--run", required=True)
        s.add_argument("--note" if name == "flag" else "--reason", required=True)
    s = sub.add_parser("undo"); s.add_argument("kind", choices=["songs", "footage"]); s.add_argument("key")
    s = sub.add_parser("check-plan"); s.add_argument("run_dir")
    s = sub.add_parser("crosscheck-song"); s.add_argument("run_dir"); s.add_argument("transcript")
    s = sub.add_parser("shot-sheet"); s.add_argument("run_dir"); s.add_argument("export"); s.add_argument("out")
    s = sub.add_parser("beats"); s.add_argument("id"); s.add_argument("start", type=float)
    s.add_argument("seconds", type=float); s.add_argument("out")
    s = sub.add_parser("song"); s.add_argument("id"); s.add_argument("start", type=float, nargs="?")
    s.add_argument("seconds", type=float, nargs="?")
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)

    if a.cmd == "scan":
        res = scan(Path(a.folder))
        print(json.dumps(res, indent=1))
        print(f"{len(res['known'])} known, {len(res['new'])} new", file=sys.stderr)
    elif a.cmd == "ingest-footage":
        print(json.dumps(ingest_footage(Path(a.catalogue), a.run, Path(a.sheets) if a.sheets else None, a.replace)))
    elif a.cmd == "catalogue":
        missing = catalogue(Path(a.folder), Path(a.out))
        if missing:
            print("not in the library yet (analyse these, then ingest-footage): " + ", ".join(missing))
            return 1
        print(f"wrote {a.out}")
    elif a.cmd == "ingest-beats":
        ingest_beats(a.id, Path(a.raw), a.start, a.title, a.artist, a.bpm)
        print("OK", json.dumps(load_song(a.id)["beatsCover"]))
    elif a.cmd == "ingest-song":
        ingest_song(Path(a.file), a.run, a.reason)
        print("OK")
    elif a.cmd == "unconfirmed":
        u = unconfirmed(Path(a.run_dir))
        print(json.dumps(u, indent=1) if a.json else "\n".join(format_unconfirmed(u)) or "everything used is confirmed")
    elif a.cmd == "confirm":
        print(json.dumps(confirm(Path(a.run_dir), song=a.only != "footage", footage=a.only != "song")))
    elif a.cmd == "correct-word":
        at = a.at + a.start if a.start is not None else a.at
        new_at = (a.new_at + a.start if a.start is not None else a.new_at) if a.new_at is not None else None
        print(json.dumps(correct_word(a.id, at, a.text, a.run, a.reason, new_at), ensure_ascii=False))
    elif a.cmd == "correct-segment":
        fields = {}
        for kv in a.set:
            k, _, v = kv.partition("=")
            fields[k] = json.loads(v) if v[:1] in "[{0123456789-" or v in ("true", "false") else v
        print(json.dumps(correct_segment(_footage_key(a.footage), a.segment, fields, a.run, a.reason), ensure_ascii=False))
    elif a.cmd in ("flag", "clear-flag"):
        key = _footage_key(a.key) if a.kind == "footage" else a.key
        if a.cmd == "flag":
            add_flag(a.kind, key, a.note, a.run, a.at, a.segment)
            print("flagged")
        else:
            print(f"closed {clear_flag(a.kind, key, a.run, a.reason, a.at, a.segment)} flag(s)")
    elif a.cmd == "undo":
        print(undo(a.kind, _footage_key(a.key) if a.kind == "footage" else a.key))
    elif a.cmd == "check-plan":
        diffs = check_plan(Path(a.run_dir))
        print("\n".join(diffs) or "plan lyric words agree with the library")
        return 1 if diffs else 0
    elif a.cmd == "crosscheck-song":
        print(json.dumps(crosscheck_song(Path(a.run_dir), Path(a.transcript)), indent=1, ensure_ascii=False))
    elif a.cmd == "shot-sheet":
        print(f"{shot_sheet(Path(a.run_dir), Path(a.export), Path(a.out))} shots on {a.out}")
    elif a.cmd == "beats":
        if not beats_for_run(a.id, a.start, a.seconds, Path(a.out)):
            print("the library's beat grid does not cover that range; read it in Edits")
            return 1
        print(f"wrote {a.out}")
    elif a.cmd == "song":
        if load_song(a.id) is None:
            print("not in the library")
            return 1
        out = reel_view(a.id, a.start, a.seconds) if a.start is not None and a.seconds is not None else load_song(a.id)
        print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
