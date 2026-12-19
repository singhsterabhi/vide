"""Rank shots as hook candidates.

Two signals:
- motion in the first half second, measured locally with OpenCV;
- optionally, a vision model's scores for the five hook criteria.

This only shortlists. The final hook choice stays with the editor.
"""

from __future__ import annotations

import base64
import json

import cv2
import numpy as np

from .video import read_frames

HOOK_TIMES = (0.0, 0.25, 0.5)
MODEL = "claude-opus-5-5"

CRITERIA = ["movement", "readable_subject", "scale_or_surprise", "space_for_text", "raises_question"]

PROMPT = """These are three frames from the first half second of a vertical travel clip \
(0.0 s, 0.25 s, 0.5 s). I am choosing the opening shot (the hook) of an Instagram reel.

Score each criterion from 0 to 10:
- movement: something is already moving in the first frame.
- readable_subject: a viewer can tell what the subject is within half a second.
- scale_or_surprise: the shot shows impressive scale or something unexpected.
- space_for_text: there is calm, empty space for hook text. The bottom fifth and the \
right edge do not count, because Instagram's buttons cover them.
- raises_question: the shot makes the viewer want to know what happens next.

A pretty but static shot is usually a better ending than a hook, so do not reward \
beauty on its own. Give one short sentence explaining the scores."""

SCHEMA = {
    "type": "object",
    "properties": {**{c: {"type": "integer"} for c in CRITERIA}, "reason": {"type": "string"}},
    "required": [*CRITERIA, "reason"],
    "additionalProperties": False,
}


def opening_frames(shot: dict) -> list[np.ndarray]:
    return read_frames(shot["file"], [shot["start"] + t for t in HOOK_TIMES], max_side=768)


def motion_score(frames: list[np.ndarray]) -> float:
    """Mean pixel change across the opening frames, 0 (static) to 1."""
    if len(frames) < 2:
        return 0.0
    grays = [cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (5, 5), 0) for f in frames]
    diffs = [cv2.absdiff(a, b).mean() for a, b in zip(grays, grays[1:])]
    return round(min(float(np.mean(diffs)) / 25.0, 1.0), 3)


def vision_score(client, frames: list[np.ndarray]) -> dict | None:
    content = []
    for frame in frames:
        ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if not ok:
            continue
        content.append(
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/jpeg",
                    "data": base64.standard_b64encode(jpg.tobytes()).decode(),
                },
            }
        )
    content.append({"type": "text", "text": PROMPT})
    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=4000,
        # If the model declines a request, the API retries it on a fallback model.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": content}],
    )
    if response.stop_reason != "end_turn":
        return None
    text = next((b.text for b in response.content if b.type == "text"), None)
    return json.loads(text) if text else None


def run(manifest: dict, use_vision: bool) -> None:
    client = None
    if use_vision:
        import anthropic

        client = anthropic.Anthropic()
    for shot in manifest["shots"]:
        if shot.get("drop"):
            continue
        frames = opening_frames(shot)
        hook = {"motion": motion_score(frames)}
        if client and frames:
            scores = vision_score(client, frames)
            if scores:
                hook["vision"] = scores
                # The brief asks for at least two of the five criteria.
                hook["criteria_met"] = sum(scores[c] >= 6 for c in CRITERIA)
                hook["total"] = sum(scores[c] for c in CRITERIA)
        shot["hook"] = hook


def ranked(manifest: dict) -> list[dict]:
    shots = [s for s in manifest["shots"] if s.get("hook")]
    return sorted(shots, key=lambda s: (s["hook"].get("total", -1), s["hook"]["motion"]), reverse=True)
