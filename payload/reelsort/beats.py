"""Beat timestamps from an audio file with librosa.

Only needed for audio you have on disk. For songs from the Edits music
library, the editor's own `beatMarkers` tool gives beats directly.
"""

from __future__ import annotations

from pathlib import Path

import librosa
import numpy as np


def detect_beats(audio: Path) -> dict:
    y, sr = librosa.load(str(audio), sr=22050, mono=True)
    onset = librosa.onset.onset_strength(y=y, sr=sr)
    tempo, frames = librosa.beat.beat_track(onset_envelope=onset, sr=sr)
    times = librosa.frames_to_time(frames, sr=sr)
    strength = onset[frames] if len(frames) else np.array([])
    cutoff = float(np.percentile(strength, 75)) if len(strength) else 0.0
    return {
        "file": str(audio.resolve()),
        "duration": round(len(y) / sr, 3),
        "tempo_bpm": round(float(np.atleast_1d(tempo)[0]), 1),
        "beats": [
            {"time": round(float(t), 3), "strong": bool(s >= cutoff)}
            for t, s in zip(times, strength)
        ],
    }
