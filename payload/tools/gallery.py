"""Render a short preview clip of every motion component, for the companion page's gallery.

    uv run python -m tools.gallery [--background <image>] [--all]

Reads motion/gallery.json (one entry per preview: id, component, title, use, duration, props) and
adds a plain entry for any component in motion/src/custom/ that the file does not list yet. Each
entry is rendered with Remotion over a background picture and saved to motion/gallery/ as
<id>.mp4 (540x960, plays in a browser) and <id>.jpg. motion/gallery/index.json lists them.

An entry is rendered again only when it, its component's source or the background changed
(--all renders everything). Rendering takes about 25 seconds per entry.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MOTION = ROOT / "motion"
OUT = MOTION / "gallery"
W, H = 540, 960


def source_of(component: str) -> tuple[Path, str] | None:
    for kind, folder in (("catalogue", "components"), ("custom", "custom")):
        path = MOTION / "src" / folder / f"{component}.tsx"
        if path.exists():
            return path, kind
    return None


def entries() -> list[dict]:
    listed = json.loads((MOTION / "gallery.json").read_text())
    known = {e["component"] for e in listed}
    for path in sorted((MOTION / "src" / "custom").glob("[A-Z]*.tsx")):
        if path.stem not in known:  # a new custom graphic: show it with its own default props
            slug = re.sub(r"(?<!^)(?=[A-Z])", "-", path.stem).lower()
            listed.append({"id": slug, "component": path.stem, "title": path.stem,
                           "use": "Custom graphic, not described yet.", "duration": 3, "props": {}})
    return listed


def default_background(path: Path) -> None:
    """A soft sky-to-hill gradient, so light and dark graphics both show."""
    top, bottom = np.array([201, 163, 120], float), np.array([52, 70, 48], float)  # BGR
    ramp = np.linspace(0, 1, 1920)[:, None, None] ** 1.4
    cv2.imwrite(str(path), np.broadcast_to(top + (bottom - top) * ramp, (1920, 1080, 3)).astype(np.uint8))


def run(cmd: list[str], tries: int = 1) -> None:
    for attempt in range(tries):
        done = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
        if done.returncode == 0:
            return
        if attempt + 1 < tries:
            print(f"gallery: {cmd[0]} failed, trying again", flush=True)
    raise SystemExit(f"gallery: {' '.join(cmd[:3])} failed: {(done.stderr or done.stdout).strip()[:600]}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--background")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    background = OUT / "background.jpg"
    if a.background:
        picture = cv2.imread(a.background)
        if picture is None:
            raise SystemExit(f"gallery: cannot read {a.background}")
        scale = max(1080 / picture.shape[1], 1920 / picture.shape[0])
        picture = cv2.resize(picture, None, fx=scale, fy=scale)
        y, x = (picture.shape[0] - 1920) // 2, (picture.shape[1] - 1080) // 2
        cv2.imwrite(str(background), picture[y:y + 1920, x:x + 1080])
    elif not background.exists():
        default_background(background)
    background_hash = hashlib.sha256(background.read_bytes()).hexdigest()

    index_path = OUT / "index.json"
    old = {e["id"]: e for e in json.loads(index_path.read_text())} if index_path.exists() else {}
    index, todo = [], []
    for entry in entries():
        found = source_of(entry["component"])
        if not found:
            raise SystemExit(f"gallery: no source file for component {entry['component']}")
        source, kind = found
        digest = hashlib.sha256((json.dumps(entry, sort_keys=True) + source.read_text() + background_hash).encode()).hexdigest()[:16]
        item = {**{k: entry[k] for k in ("id", "component", "title", "use", "duration")}, "kind": kind,
                "clip": f"{entry['id']}.mp4", "poster": f"{entry['id']}.jpg", "hash": digest}
        index.append(item)
        fresh = old.get(entry["id"], {}).get("hash") == digest and (OUT / item["clip"]).exists()
        if a.all or not fresh:
            todo.append(entry)

    if todo:
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            spec = {"fps": 30, "width": 1080, "height": 1920, "reelDuration": 30, "beats": [],
                    "instances": [{"id": e["id"], "component": e["component"], "start": 0, "duration": e["duration"],
                                   "props": e["props"], **({"stillAt": e["stillAt"]} if "stillAt" in e else {})} for e in todo]}
            (tmp / "instances.json").write_text(json.dumps(spec))
            print(f"rendering {len(todo)} of {len(index)}: {', '.join(e['id'] for e in todo)}", flush=True)
            run(["node", "motion/render.mjs", str(tmp / "instances.json"), str(tmp)], tries=3)  # a font download sometimes times out
            for e in todo:
                over = f"[0]scale={W}:{H}[b];[1]scale={W}:{H}[f];[b][f]overlay=shortest=1,format=yuv420p"
                run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", str(background), "-i", str(tmp / f"{e['id']}.mov"),
                     "-filter_complex", over, "-r", "30", "-c:v", "libx264", "-crf", "23", "-movflags", "+faststart",
                     "-an", str(OUT / f"{e['id']}.mp4")])
                run(["ffmpeg", "-v", "error", "-y", "-i", str(background), "-i", str(tmp / f"{e['id']}.png"),
                     "-filter_complex", f"[0]scale={W}:{H}[b];[1]scale={W}:{H}[f];[b][f]overlay", "-frames:v", "1",
                     "-q:v", "4", str(OUT / f"{e['id']}.jpg")])
    index_path.write_text(json.dumps(index, indent=2) + "\n")
    print(f"gallery: {len(index)} previews in {OUT} ({len(todo)} rendered)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
