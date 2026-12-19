"""Valid sample documents for each vide schema. Tests copy and break them."""

from __future__ import annotations

import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN05 = Path(__file__).parent / "fixtures" / "reference-analysis.run05.json"


def brief() -> dict:
    return json.loads((Path(__file__).parent / "fixtures" / "brief.valid.json").read_text())


def reference_analysis() -> dict:
    """Run 05's real analysis mapped into the new field names."""
    old = json.loads(RUN05.read_text())
    shots = old["shots"]
    durations = [s["duration"] for s in shots]
    pacing = old["pacing"]
    on_beat = pacing.get("cuts_within_0.06s_of_a_beat")
    cuts = pacing.get("cuts")
    share = round(on_beat / cuts, 3) if isinstance(on_beat, (int, float)) and isinstance(cuts, (int, float)) and cuts else None
    return {
        "source": {
            "path": old["source"]["file"],
            "durationSeconds": old["source"]["duration"],
            "width": old["source"]["width"],
            "height": old["source"]["height"],
            "fps": old["source"]["fps"],
        },
        "audio": {
            "bpm": old["audio"]["tempo_bpm"],
            "beatIntervalSeconds": old["audio"]["beat_interval_s"],
            "energy": "steady, high",
            "mood": ["upbeat"],
            "song": None,
        },
        "structure": [
            {"name": "hook", "start": 0, "end": shots[0]["end"], "purpose": "open on the payoff"},
            {"name": "body", "start": shots[0]["end"], "end": shots[-1]["start"], "purpose": "the day in order"},
            {"name": "ending", "start": shots[-1]["start"], "end": shots[-1]["end"], "purpose": "return to the payoff"},
        ],
        "pacing": {
            "shotCount": len(shots),
            "medianShotSeconds": statistics.median(durations),
            "minShotSeconds": min(durations),
            "maxShotSeconds": max(durations),
            "cutsOnBeatShare": share,
            "notes": str(pacing.get("note", "")),
        },
        "shots": [
            {
                "n": i + 1,
                "start": s["start"],
                "end": s["end"],
                "duration": s["duration"],
                "beats": s.get("beats_long"),
                "shotType": "other",
                "movement": "",
                "content": s["description"],
                "purpose": s.get("role") or "",
            }
            for i, s in enumerate(shots)
        ],
        "text": [],
        "transitions": [],
        "effects": [{"time": None, "kind": "signature", "description": str(e)} for e in old["signature_effects"]],
        "signature": [str(e) for e in old["signature_effects"]][:5] + ["filler"] * max(0, 3 - len(old["signature_effects"])),
        "confidence": {"measured": ["shot times", "beats"], "judged": ["descriptions"]},
    }


def footage() -> dict:
    seg = {"id": "clip1-s1", "start": 0.0, "end": 4.2, "shotType": "wide", "movement": "static", "content": "waves on rocks",
           "quality": 0.8, "hookScore": 0.7, "notes": ""}
    return {
        "dir": "/Users/x/Movies/vide/11-sample/footage",
        "items": [
            {"file": "clip1.mp4", "kind": "video", "width": 2160, "height": 3840, "durationSeconds": 4.2, "segments": [seg]},
            {"file": "p1.jpg", "kind": "photo", "width": 3000, "height": 4000, "durationSeconds": None,
             "segments": [{**seg, "id": "p1", "start": 0, "end": 0, "content": "sunset"}]},
        ],
    }


def picks() -> dict:
    return {"hook": 2, "song": {"audioAssetId": "405134633621218", "title": "Ilahi", "artist": "Arijit Singh",
                                "startSeconds": 116.07, "bpm": 68, "beatsFile": "beats-ilahi.raw.json"}}


def decisions(answered: bool = True) -> dict:
    return {
        "runName": "11-sample",
        "complete": answered,
        "questions": [
            {"id": "length", "topic": "length", "question": "The reference runs 16.5 s. Same length?",
             "basis": "ref1 is 16.5 s; the footage has 40 usable shots", "default": "20 s", "asked": True,
             "options": [{"label": "20 s", "detail": "about 22 shots"}, {"label": "30 s", "detail": "about 33 shots"}],
             "answer": "30 s" if answered else None, "answeredBy": "user" if answered else None},
            {"id": "grade", "topic": "colour", "question": "Colour grade?", "basis": "description says vibrant",
             "default": "vibrant and warm", "asked": False, "answer": "vibrant and warm", "answeredBy": "default"},
        ],
    }


def reel_plan(approved: bool = False, version: int = 1) -> dict:
    return {
        "version": version,
        "approved": approved,
        "concept": "four days in gokarna",
        "targetSeconds": 30,
        "reelDuration": 4.0,
        "hook": {"segmentId": "clip1-s1", "rulesMet": ["movement", "scale"], "openingText": "gokarna"},
        "music": {"audioAssetId": "405134633621218", "title": "Ilahi", "artist": "Arijit Singh", "bpm": 68, "startSeconds": 116.07,
                  "fadeOutSeconds": 1, "beatsFile": "beats-ilahi.raw.json"},
        "shots": [
            {"n": 1, "start": 0, "end": 2, "beats": 2, "file": "clip1.mp4", "segmentId": "clip1-s1", "inPoint": 0.5, "shotType": "wide",
             "content": "waves", "purpose": "hook", "transitionIn": None, "kind": "video"},
            {"n": 2, "start": 2, "end": 4, "beats": 2, "file": "p1.jpg", "segmentId": "p1", "inPoint": 0, "shotType": "wide",
             "content": "sunset", "purpose": "ending", "transitionIn": "dissolve", "kind": "photo"},
        ],
        "graphics": [
            {"id": "title", "content": "gokarna", "start": 0, "end": 2, "position": "centre upper", "via": "remotion",
             "component": "TitleCard", "props": {"text": "gokarna", "color": "#FFFFFF", "accent": "#FFD84D", "entrance": "stamp"},
             "editsText": None},
            {"id": "thanks", "content": "thanks", "start": 3, "end": 4, "position": "centre", "via": "edits", "component": None,
             "props": None, "editsText": {"font": "rounded", "animation": "fadeIn", "color": "#FFFFFF"}},
        ],
        "effects": {"cutouts": [], "grade": {"saturation": 1.3}, "photoMoves": [{"shot": 2, "move": "slow zoom in"}]},
        "ruleCheck": [{"rule": "hook has 2 of 5", "pass": True, "reason": "movement and scale"}],
        "openQuestions": [],
    }


def build_log(complete: bool = True) -> dict:
    return {
        "projectId": "ABC",
        "projectName": "REEL 11-sample",
        "complete": complete,
        "music": {"elementId": "M1", "start": 0, "duration": 4},
        "shots": [{"n": 1, "elementId": "S1", "start": 0, "duration": 2}, {"n": 2, "elementId": "S2", "start": 2, "duration": 2}],
        "graphics": [{"id": "title", "elementId": "G1", "start": 0, "duration": 2, "file": "/Users/x/Movies/vide/11-sample/motion/title.mov"}],
        "overlays": [],
        "transitions": [{"at": 2, "filterId": "dissolve"}],
        "exportPath": "/Users/x/Movies/vide/exports/11-sample-v1.mp4" if complete else None,
        "deviations": [],
    }


def motion_instances() -> dict:
    return {
        "fps": 30, "width": 1080, "height": 1920, "reelDuration": 30, "beats": [0, 0.88, 1.76],
        "instances": [{"id": "title", "component": "TitleCard", "start": 0, "duration": 2,
                       "props": {"text": "gokarna", "color": "#FFFFFF", "accent": "#FFD84D", "entrance": "stamp"}}],
    }


SAMPLES = {
    "brief": brief,
    "reference-analysis": reference_analysis,
    "footage": footage,
    "picks": picks,
    "decisions": decisions,
    "reel-plan": reel_plan,
    "build-log": build_log,
    "motion-instances": motion_instances,
}
