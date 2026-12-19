"""Measure how loud a reel's audio is over time, so a plan can tell the quiet intro from the drop.

    uv run python -m tools.energy <video or audio file> [out.json]

Prints (and optionally writes) JSON:
  step      seconds between curve values
  curve     loudness 0 to 1 per step (1 is about the loudest sustained level)
  sections  [{start, end, level}] with level quiet, medium or loud
  drops     times where the loudness jumps up and stays up

This measures loudness only. It says nothing about melody, lyrics or mood.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

STEP = 0.25
MIN_SECTION = 0.75


def load_mono(path: str, sr: int = 22050) -> np.ndarray:
    """Decode any media file to mono float samples with ffmpeg."""
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "a.f32"
        done = subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", path, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", str(raw)],
            capture_output=True, text=True,
        )
        if done.returncode != 0 or not raw.exists():
            raise SystemExit(f"energy: no audio could be read from {path}: {done.stderr.strip()[:200]}")
        return np.fromfile(raw, dtype=np.float32)


def loudness_curve(samples: np.ndarray, sr: int = 22050, step: float = STEP) -> np.ndarray:
    n = int(sr * step)
    count = len(samples) // n
    if count == 0:
        return np.zeros(0)
    rms = np.sqrt((samples[: count * n].reshape(count, n) ** 2).mean(axis=1))
    top = np.percentile(rms, 95)
    return np.clip(rms / top, 0, 1) if top > 1e-6 else np.zeros(count)


def level_of(value: float) -> str:
    return "quiet" if value < 0.35 else "medium" if value < 0.7 else "loud"


def sections(curve: np.ndarray, step: float = STEP) -> list[dict]:
    if len(curve) == 0:
        return []
    runs: list[list] = []  # [start index, end index, level]
    for i, v in enumerate(curve):
        lvl = level_of(float(v))
        if runs and runs[-1][2] == lvl:
            runs[-1][1] = i + 1
        else:
            runs.append([i, i + 1, lvl])
    # Fold runs shorter than MIN_SECTION into the longer neighbour.
    changed = True
    while changed and len(runs) > 1:
        changed = False
        for k, (a, b, _) in enumerate(runs):
            if (b - a) * step < MIN_SECTION:
                left = runs[k - 1] if k > 0 else None
                right = runs[k + 1] if k + 1 < len(runs) else None
                into = left if right is None or (left and left[1] - left[0] >= right[1] - right[0]) else right
                into[0], into[1] = min(into[0], a), max(into[1], b)
                del runs[k]
                changed = True
                break
    merged: list[list] = []
    for run in runs:
        if merged and merged[-1][2] == run[2]:
            merged[-1][1] = run[1]
        else:
            merged.append(run)
    return [{"start": round(a * step, 2), "end": round(b * step, 2), "level": lvl} for a, b, lvl in merged]


def drops(curve: np.ndarray, step: float = STEP) -> list[float]:
    """Times where the next second is much louder than the previous one."""
    w = max(1, int(round(1.0 / step)))
    jump = {
        i: float(curve[i:i + w].mean() - curve[i - w:i].mean())
        for i in range(w, len(curve) - w + 1)
        if curve[i:i + w].mean() >= 0.6
    }
    out: list[float] = []
    for i, d in sorted(jump.items()):
        # Keep the step where the jump is largest, not the first one that crosses the line.
        if d > 0.3 and d >= max(jump.get(j, 0.0) for j in range(i - w, i + w + 1)):
            t = round(i * step, 2)
            if not out or t - out[-1] > 2.0:
                out.append(t)
    return out


def analyse(path: str) -> dict:
    curve = loudness_curve(load_mono(path))
    return {
        "step": STEP,
        "curve": [round(float(v), 2) for v in curve],
        "sections": sections(curve),
        "drops": drops(curve),
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not 1 <= len(argv) <= 2:
        print("usage: python -m tools.energy <video or audio file> [out.json]", file=sys.stderr)
        return 2
    text = json.dumps(analyse(argv[0]), indent=2)
    if len(argv) == 2:
        Path(argv[1]).write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
