"""Write a reel plan's picture as an FCPXML timeline that DaVinci Resolve can import.

    uv run python -m tools.resolve_fcpxml <reel-plan.json> <footage dir> <out dir>
        [--overlay <file>:<start seconds>:<lane>]... [--photo-focus <shot n>:<focus x>]...

Covers the cuts, in-points, cross dissolves and transparent overlays (pop-ins, graphics). Photos are
first cropped to 1080x1920 stills in <out dir> (same crop as tools.popin), so Resolve's scaling
settings do not matter. Not covered: audio, colour grade, text, zooms on photos.
In Resolve: File > Import > Timeline, choose the .fcpxml in <out dir>.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from xml.sax.saxutils import quoteattr

FPS, W, H = 30, 1080, 1920
PHOTO = {".jpg", ".jpeg", ".png", ".heic"}


def fr(seconds: float) -> int:
    return round(seconds * FPS)


def t(frames: int) -> str:
    return f"{frames}/{FPS}s"


def media_frames(path: Path) -> int:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return round(float(out) * FPS)


def crop_photo(src: Path, dst: Path, focus_x: float) -> None:
    crop_x = f"min(max({focus_x}*iw-{W // 2}\\,0)\\,iw-{W})"
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}:{crop_x}:(ih-{H})/2"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", vf, "-frames:v", "1", str(dst)], check=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("footage")
    ap.add_argument("out")
    ap.add_argument("--overlay", action="append", default=[])
    ap.add_argument("--photo-focus", action="append", default=[])
    a = ap.parse_args()
    plan = json.loads(Path(a.plan).read_text())
    footage, out = Path(a.footage), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    focus = {int(k): float(v) for k, v in (item.split(":") for item in a.photo_focus)}

    assets: dict[Path, tuple[str, bool]] = {}  # path -> (id, is still)
    resources = [f'<format id="r0" name="FFVideoFormat{W}x{H}p{FPS}" frameDuration="1/{FPS}s" width="{W}" height="{H}"/>',
                 f'<format id="r1" name="FFVideoFormatRateUndefined" width="{W}" height="{H}"/>']

    def asset(path: Path) -> tuple[str, bool]:
        if path not in assets:
            still = path.suffix.lower() in PHOTO
            aid = f"a{len(assets) + 1}"
            duration = "0s" if still else t(media_frames(path))
            resources.append(
                f'<asset id="{aid}" name={quoteattr(path.name)} start="0s" duration="{duration}" hasVideo="1" '
                f'format="{"r1" if still else "r0"}" videoSources="1">'
                f'<media-rep kind="original-media" src={quoteattr(path.resolve().as_uri())}/></asset>')
            assets[path] = (aid, still)
        return assets[path]

    def clip(path: Path, offset: int, start: int, duration: int, lane: int | None = None, inner: str = "") -> str:
        aid, still = asset(path)
        tag = "video" if still else "asset-clip"
        lane_attr = f' lane="{lane}"' if lane else ""
        return (f'<{tag} ref="{aid}" name={quoteattr(path.stem)}{lane_attr} offset="{t(offset)}" start="{t(start)}" '
                f'duration="{t(duration)}">{inner}</{tag}>')

    shots = []
    for s in plan["shots"]:
        path = footage / s["file"]
        if s["kind"] == "photo":
            cropped = out / (Path(s["file"]).stem + ".png")
            crop_photo(path, cropped, focus.get(s["n"], 0.5))
            path = cropped
        shots.append({"n": s["n"], "path": path, "at": fr(s["start"]), "len": fr(s["end"]) - fr(s["start"]),
                      "in": 0 if s["kind"] == "photo" else fr(s["inPoint"]),
                      "dissolve": fr(s.get("transitionSeconds", 0)) if s.get("transitionIn") else 0})

    overlays = []
    for item in a.overlay:
        file, start, lane = item.rsplit(":", 2)
        overlays.append({"path": Path(file), "at": fr(float(start)), "lane": int(lane)})

    spine = []
    for s in shots:
        inner = ""
        for o in overlays:  # an overlay hangs on the shot that is on screen when it starts
            if s["at"] <= o["at"] < s["at"] + s["len"]:
                inner += clip(o["path"], s["in"] + o["at"] - s["at"], 0, media_frames(o["path"]), o["lane"])
        if s["dissolve"]:
            spine.append(f'<transition name="Cross Dissolve" offset="{t(s["at"] - s["dissolve"] // 2)}" '
                         f'duration="{t(s["dissolve"])}"/>')
        spine.append(clip(s["path"], s["at"], s["in"], s["len"], inner=inner))

    total = shots[-1]["at"] + shots[-1]["len"]
    name = Path(a.plan).resolve().parent.parent.name + "-v" + str(plan["version"])
    xml = (f'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n<fcpxml version="1.9">\n<resources>\n'
           + "\n".join(resources) + f'\n</resources>\n<library><event name={quoteattr(name)}><project name={quoteattr(name)}>\n'
           f'<sequence format="r0" duration="{t(total)}" tcStart="0s" tcFormat="NDF">\n<spine>\n'
           + "\n".join(spine) + "\n</spine>\n</sequence>\n</project></event></library>\n</fcpxml>\n")
    target = out / (name + ".fcpxml")
    target.write_text(xml)
    print(f"{target}: {len(shots)} shots, {len(overlays)} overlays, {total} frames")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
