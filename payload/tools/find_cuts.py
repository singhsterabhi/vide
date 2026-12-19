"""List hard cuts in a video by frame difference. Frame-exact, unlike a contact sheet.

    uv run python tools/find_cuts.py <video> [threshold]

Prints one cut time (seconds) per line with its difference score. A lower threshold
(default 25) finds softer cuts but also flashes and fast motion; confirm on frames.
"""
import sys

import cv2
import numpy as np


def find_cuts(path: str, threshold: float = 25.0) -> list[tuple[float, float]]:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        sys.exit(f"find_cuts: cannot open video: {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    prev, diffs = None, []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        gray = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (90, 160)).astype(float)
        diffs.append(0.0 if prev is None else float(np.abs(gray - prev).mean()))
        prev = gray
    d = np.array(diffs)
    return [
        (i / fps, d[i])
        for i in range(1, len(d))
        if d[i] > threshold and d[i] > 3 * max(np.median(d[max(0, i - 5):i]), 0.5)
    ]


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: find_cuts.py <video> [threshold]")
    for t, score in find_cuts(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 25.0):
        print(f"{t:.3f}\t{score:.1f}")
