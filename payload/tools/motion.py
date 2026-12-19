"""Measure the camera movement in each shot of a video.

    uv run python -m tools.motion <video> <cut times, comma-separated> [out.json]

The cut times split the video into shots (shot 1 runs from 0 to the first cut). For each
shot it prints {n, start, end, kind, strength, panX, panY, zoom}:

  kind      static, pan-left, pan-right, tilt-up, tilt-down, push-in, pull-out or mixed
  strength  frame widths (or heights) per second for pans and tilts; scale change per
            second for push-in and pull-out
  panX      camera pan, frame widths per second (positive: camera moves right)
  panY      camera tilt, frame heights per second (positive: camera moves up)
  zoom      scale change per second (positive: pushing in)

It measures the whole frame, so a large moving subject reads as camera movement, and
speed ramps or composites confuse it. Confirm odd results on frames.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

W, H = 96, 170
PAN_MIN = 0.04    # frame widths per second
ZOOM_MIN = 0.04   # scale change per second


def classify(pan_x: float, pan_y: float, zoom: float) -> tuple[str, float]:
    moves = []
    if abs(zoom) >= ZOOM_MIN:
        moves.append(("push-in" if zoom > 0 else "pull-out", abs(zoom)))
    if abs(pan_x) >= PAN_MIN:
        moves.append(("pan-right" if pan_x > 0 else "pan-left", abs(pan_x)))
    if abs(pan_y) >= PAN_MIN:
        moves.append(("tilt-up" if pan_y > 0 else "tilt-down", abs(pan_y)))
    if not moves:
        return "static", 0.0
    moves.sort(key=lambda m: -m[1])
    if len(moves) > 1 and moves[1][1] > 0.6 * moves[0][1]:
        return "mixed", round(moves[0][1], 3)
    return moves[0][0], round(moves[0][1], 3)


def measure(path: str, cuts: list[float]) -> list[dict]:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise SystemExit(f"motion: cannot open video: {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (W, H)))
    duration = len(frames) / fps
    bounds = [0.0] + sorted(c for c in cuts if 0 < c < duration) + [duration]

    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    rx, ry = xs - W / 2, ys - H / 2
    rr = float((rx * rx + ry * ry).sum())

    out = []
    for n, (start, end) in enumerate(zip(bounds, bounds[1:]), 1):
        # Stay one frame clear of each cut so the cut itself is not measured as motion.
        a, b = int(round(start * fps)) + 1, int(round(end * fps)) - 1
        dx, dy, zoom = [], [], []
        for i in range(a, b - 1):
            flow = cv2.calcOpticalFlowFarneback(frames[i], frames[i + 1], None, 0.5, 3, 15, 3, 5, 1.2, 0)
            fx, fy = flow[..., 0], flow[..., 1]
            mx, my = float(np.median(fx)), float(np.median(fy))
            dx.append(mx)
            dy.append(my)
            zoom.append(float(((fx - mx) * rx + (fy - my) * ry).sum()) / rr)
        if dx:
            # Content moving left means the camera is moving right; content moving down means tilting up.
            pan_x = -float(np.median(dx)) / W * fps
            pan_y = float(np.median(dy)) / H * fps
            z = float(np.median(zoom)) * fps
        else:
            pan_x = pan_y = z = 0.0
        kind, strength = classify(pan_x, pan_y, z)
        out.append({"n": n, "start": round(start, 3), "end": round(end, 3), "kind": kind, "strength": strength,
                    "panX": round(pan_x, 3), "panY": round(pan_y, 3), "zoom": round(z, 3)})
    return out


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not 2 <= len(argv) <= 3:
        print("usage: python -m tools.motion <video> <cut times, comma-separated> [out.json]", file=sys.stderr)
        return 2
    try:
        cuts = [float(t) for t in argv[1].split(",") if t.strip()]
    except ValueError:
        print(f"motion: cut times must be numbers separated by commas, got: {argv[1]}", file=sys.stderr)
        return 2
    text = json.dumps(measure(argv[0], cuts), indent=2)
    if len(argv) == 3:
        Path(argv[2]).write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
