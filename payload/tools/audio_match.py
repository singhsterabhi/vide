"""Find where a short piece of audio (a reference reel's sound) sits inside a longer recording.

    uv run python -m tools.audio_match <reference video/audio> <long video/audio> [--ref-start 0] [--ref-len 9]

Compares harmony (chroma) and hit pattern (onset strength) at every offset and prints the best
offsets in the long file, in seconds, with a score from 0 to 1. A score under about 0.5, or several
offsets with nearly the same score, means no trustworthy match (a different recording or part).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import librosa
import numpy as np

SR, HOP = 22050, 512


def load(path: str) -> np.ndarray:
    with tempfile.TemporaryDirectory() as t:
        wav = Path(t) / "a.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vn", "-ac", "1", "-ar", str(SR), str(wav)], check=True)
        return librosa.load(wav, sr=SR)[0]


def features(y: np.ndarray) -> np.ndarray:
    chroma = librosa.feature.chroma_cens(y=y, sr=SR, hop_length=HOP)
    onset = librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP)
    onset = (onset - onset.mean()) / (onset.std() + 1e-9)
    n = min(chroma.shape[1], len(onset))
    return np.vstack([chroma[:, :n], 0.15 * onset[None, :n]])


def match(ref: np.ndarray, long: np.ndarray, top: int = 5) -> list[dict]:
    a, b = features(ref), features(long)
    n = a.shape[1]
    if b.shape[1] < n:
        return []
    an = a / (np.linalg.norm(a) + 1e-9)
    scores = np.array([float((an * b[:, i:i + n]).sum() / (np.linalg.norm(b[:, i:i + n]) + 1e-9)) for i in range(b.shape[1] - n + 1)])
    out, taken = [], np.zeros(len(scores), bool)
    for i in np.argsort(-scores):
        if taken[i]:
            continue
        out.append({"offsetSeconds": round(i * HOP / SR, 2), "score": round(float(scores[i]), 3)})
        taken[max(0, i - 40):i + 40] = True  # ignore neighbours within about a second
        if len(out) == top:
            break
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("reference")
    ap.add_argument("long")
    ap.add_argument("--ref-start", type=float, default=0)
    ap.add_argument("--ref-len", type=float, default=9)
    a = ap.parse_args()
    ref = load(a.reference)[int(a.ref_start * SR):int((a.ref_start + a.ref_len) * SR)]
    print(json.dumps(match(ref, load(a.long)), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
