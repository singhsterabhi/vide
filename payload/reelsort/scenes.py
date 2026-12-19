"""Split every clip in a folder into shots with PySceneDetect."""

from __future__ import annotations

from pathlib import Path

from scenedetect import AdaptiveDetector, detect

from .video import find_videos


def detect_shots(folder: Path, min_shot: float = 1.0) -> dict:
    shots = []
    for video in find_videos(folder):
        # AdaptiveDetector compares each frame with its neighbours, so it
        # tolerates flashes and fast camera moves better than a fixed threshold.
        scenes = detect(str(video), AdaptiveDetector(), start_in_scene=True)
        for i, (start, end) in enumerate(scenes):
            s, e = start.get_seconds(), end.get_seconds()
            if e - s < min_shot:
                continue
            shots.append(
                {
                    "id": f"{video.stem}#{i:02d}",
                    "file": str(video.resolve()),
                    "start": round(s, 3),
                    "end": round(e, 3),
                    "duration": round(e - s, 3),
                }
            )
    return {"source": str(folder.resolve()), "shots": shots}
