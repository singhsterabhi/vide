"""Make a transparent cut-out clip of one object, for the pop-in effect.

    uv run python -m tools.popin <source> <out.mov> --at <seconds> --frames 10 --box x0,y0,x1,y1 [--focus-x 0.5]

The clip shows the object alone (everything else transparent), framed exactly as Edits frames the
source when it fills a 1080x1920 canvas, for the `frames` frames that end at `--at` (the shot's
in-point). Laid over the previous shot so that it ends on the cut, the object appears early and the
shot then continues from the same frame.

--box is the object's rough box in that 1080x1920 frame, as fractions. The frame is cropped to the
box and macOS Vision picks the subject inside the crop (tools/swift/subject_mask.swift, compiled on
first use). A photo source gives a still clip; --focus-x is the source x placed at the canvas centre.

Writes ProRes 4444 with alpha, 30 fps, plus <out>.preview.jpg (first, middle and last frame on grey).
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent
W, H, FPS = 1080, 1920, 30
PHOTO = {".jpg", ".jpeg", ".png", ".heic"}


def run(cmd: list[str]) -> None:
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode != 0:
        raise SystemExit(f"popin: {' '.join(cmd[:3])} failed: {done.stderr.strip()[-400:]}")


def mask_tool() -> Path:
    exe = ROOT / "swift" / "subject_mask"
    src = ROOT / "swift" / "subject_mask.swift"
    if not exe.exists() or exe.stat().st_mtime < src.stat().st_mtime:
        run(["swiftc", "-O", str(src), "-o", str(exe)])
    return exe


def framed_frames(source: Path, at: float, frames: int, focus_x: float, tmp: Path) -> list[np.ndarray]:
    """The frames as Edits shows them with fitMode fill on a 9:16 canvas."""
    crop_x = f"min(max({focus_x}*iw-{W // 2}\\,0)\\,iw-{W})"
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}:{crop_x}:(ih-{H})/2"
    if source.suffix.lower() in PHOTO:
        run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-vf", vf, "-frames:v", "1", str(tmp / "f_0001.png")])
        still = cv2.imread(str(tmp / "f_0001.png"))
        return [still] * frames
    start = max(0.0, at - frames / FPS)
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.4f}", "-i", str(source), "-vf", vf + f",fps={FPS}",
         "-frames:v", str(frames), str(tmp / "f_%04d.png")])
    return [cv2.imread(str(p)) for p in sorted(tmp.glob("f_*.png"))]


def subject_mask(frame: np.ndarray, box: tuple[float, float, float, float], tmp: Path, exe: Path) -> np.ndarray:
    x0, y0, x1, y1 = (int(box[0] * W), int(box[1] * H), int(box[2] * W), int(box[3] * H))
    crop = tmp / "crop.png"
    cv2.imwrite(str(crop), frame[y0:y1, x0:x1])
    for old in tmp.glob("m-*.png"):
        old.unlink()
    run([str(exe), str(crop), str(tmp / "m")])
    full = np.zeros((H, W), np.uint8)
    for part in tmp.glob("m-*.png"):  # every instance Vision found inside the box
        m = cv2.imread(str(part), cv2.IMREAD_GRAYSCALE)
        m = cv2.resize(m, (x1 - x0, y1 - y0))
        full[y0:y1, x0:x1] = np.maximum(full[y0:y1, x0:x1], m)
    return cv2.GaussianBlur(full, (0, 0), 1.2)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("out")
    ap.add_argument("--at", type=float, default=0.0)
    ap.add_argument("--frames", type=int, default=10)
    ap.add_argument("--box", required=True)
    ap.add_argument("--focus-x", type=float, default=0.5)
    a = ap.parse_args()
    box = tuple(float(v) for v in a.box.split(","))
    out = Path(a.out)
    exe = mask_tool()
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        frames = framed_frames(Path(a.source), a.at, a.frames, a.focus_x, tmp)
        if len(frames) < a.frames:
            raise SystemExit(f"popin: only {len(frames)} frames before {a.at} s in {a.source}")
        still = Path(a.source).suffix.lower() in PHOTO
        mask = None
        coverage = []
        for i, frame in enumerate(frames):
            if mask is None or not still:
                mask = subject_mask(frame, box, tmp, exe)
            coverage.append(round(float((mask > 127).mean()), 4))
            cv2.imwrite(str(tmp / f"o_{i + 1:04d}.png"), np.dstack([frame, mask]))
        run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(tmp / "o_%04d.png"),
             "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", str(out)])
        views = []
        for i in (0, len(frames) // 2, len(frames) - 1):
            rgba = cv2.imread(str(tmp / f"o_{i + 1:04d}.png"), cv2.IMREAD_UNCHANGED)
            alpha = rgba[:, :, 3:4] / 255.0
            views.append(cv2.resize((rgba[:, :, :3] * alpha + 60 * (1 - alpha)).astype(np.uint8), (W // 3, H // 3)))
        cv2.imwrite(str(out) + ".preview.jpg", np.hstack(views))
    print(f"{out}: {len(frames)} frames; share of frame kept per frame: {coverage}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
