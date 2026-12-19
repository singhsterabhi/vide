"""Frame access and the on-disk manifest shared by every step."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

VIDEO_EXTS = {".mp4", ".mov", ".m4v"}
MANIFEST = "manifest.json"


def find_videos(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in VIDEO_EXTS)


def load_manifest(out: Path) -> dict:
    path = out / MANIFEST
    if not path.exists():
        raise SystemExit(f"No manifest at {path}. Run `reelsort scenes` first.")
    return json.loads(path.read_text())


def save_manifest(out: Path, manifest: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / MANIFEST).write_text(json.dumps(manifest, indent=2))


def read_frames(path: str | Path, times: list[float], max_side: int = 640) -> list[np.ndarray]:
    """Return BGR frames at the given times (seconds), downscaled, upright.

    OpenCV applies the rotation metadata phones write, so vertical clips come
    back vertical. Times that cannot be decoded are skipped.
    """
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open {path}")
    frames = []
    try:
        for t in times:
            cap.set(cv2.CAP_PROP_POS_MSEC, max(t, 0.0) * 1000.0)
            ok, frame = cap.read()
            if not ok:
                continue
            h, w = frame.shape[:2]
            scale = max_side / max(h, w)
            if scale < 1:
                frame = cv2.resize(frame, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)
            frames.append(frame)
    finally:
        cap.release()
    return frames


def spread(start: float, end: float, n: int) -> list[float]:
    """n times spread inside [start, end], avoiding the exact edges."""
    return [start + (end - start) * (i + 0.5) / n for i in range(n)]
