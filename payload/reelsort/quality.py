"""Flag blurry or badly exposed shots with OpenCV."""

from __future__ import annotations

import cv2
import numpy as np

from .video import read_frames, spread


def measure(shot: dict, samples: int = 5) -> dict | None:
    frames = read_frames(shot["file"], spread(shot["start"], shot["end"], samples), max_side=480)
    if not frames:
        return None
    sharp, luma, dark, bright = [], [], [], []
    for frame in frames:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        sharp.append(cv2.Laplacian(gray, cv2.CV_64F).var())
        luma.append(gray.mean())
        dark.append((gray < 16).mean())
        bright.append((gray > 240).mean())
    return {
        "sharpness": round(float(np.median(sharp)), 1),
        "luma": round(float(np.mean(luma)), 1),
        "dark_fraction": round(float(np.mean(dark)), 3),
        "bright_fraction": round(float(np.mean(bright)), 3),
    }


def judge(q: dict, min_sharpness: float, max_dark: float, max_bright: float) -> list[str]:
    """Reasons to drop the shot; empty means keep."""
    reasons = []
    if q["sharpness"] < min_sharpness:
        reasons.append("blurry")
    if q["dark_fraction"] > max_dark:
        reasons.append("underexposed")
    if q["bright_fraction"] > max_bright:
        reasons.append("overexposed")
    return reasons


def run(manifest: dict, min_sharpness: float, max_dark: float, max_bright: float) -> None:
    for shot in manifest["shots"]:
        q = measure(shot)
        if q is None:
            shot["quality"], shot["drop"] = None, ["unreadable"]
            continue
        shot["quality"] = q
        shot["drop"] = judge(q, min_sharpness, max_dark, max_bright)
