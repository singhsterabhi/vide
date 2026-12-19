import copy

import pytest

from tests import samples
from tools.validate import validate_data


@pytest.mark.parametrize("name", sorted(samples.SAMPLES))
def test_sample_is_valid(name):
    assert validate_data(name, samples.SAMPLES[name]()) == []


def test_reference_without_beats_is_valid():
    d = samples.reference_analysis()
    d["audio"]["bpm"] = None
    d["audio"]["beatIntervalSeconds"] = None
    d["pacing"]["cutsOnBeatShare"] = None
    for s in d["shots"]:
        s["beats"] = None
    assert validate_data("reference-analysis", d) == []


def test_reference_from_run05_has_real_shots():
    d = samples.reference_analysis()
    assert d["pacing"]["shotCount"] == 15 and d["audio"]["bpm"] == 152.0


def test_footage_with_one_photo_is_valid():
    d = samples.footage()
    d["items"] = [d["items"][1]]
    assert validate_data("footage", d) == []


def test_footage_without_items_is_invalid():
    d = samples.footage()
    d["items"] = []
    assert validate_data("footage", d) != []


def test_photo_with_a_time_range_is_invalid():
    d = samples.footage()
    d["items"][1]["segments"][0]["end"] = 3
    assert validate_data("footage", d) != []


def test_remotion_graphic_needs_a_component():
    d = samples.reel_plan()
    d["graphics"][0]["component"] = None
    assert validate_data("reel-plan", d) != []


def test_plan_needs_a_shot():
    d = samples.reel_plan()
    d["shots"] = []
    assert validate_data("reel-plan", d) != []


def test_build_log_allows_no_music_yet():
    d = samples.build_log(complete=False)
    d["music"] = None
    assert validate_data("build-log", d) == []


def test_motion_component_must_be_a_component_name():
    # Any CamelCase name passes the schema (custom graphics); render.mjs checks it exists.
    d = copy.deepcopy(samples.motion_instances())
    d["instances"][0]["component"] = "RouteDraw"
    assert validate_data("motion-instances", d) == []
    d["instances"][0]["component"] = "not a component"
    assert validate_data("motion-instances", d) != []


def test_complete_build_log_needs_an_export_and_shots():
    d = samples.build_log(complete=True)
    d["exportPath"] = None
    assert validate_data("build-log", d) != []
    d = samples.build_log(complete=True)
    d["shots"] = []
    assert validate_data("build-log", d) != []


def test_brief_without_references_is_valid():
    brief = samples.brief()
    brief.update({"references": [], "referenceMode": "none", "targetSeconds": None})
    assert validate_data("brief", brief) == []


def test_brief_reference_use_must_be_a_known_aspect():
    brief = samples.brief()
    brief["references"][0]["use"] = ["pacing", "text"]
    assert validate_data("brief", brief) == []
    brief["references"][0]["use"] = ["vibes"]
    assert validate_data("brief", brief)


def test_picks_without_a_song_need_a_cut_grid():
    assert validate_data("picks", {"hook": 1, "song": None})
    assert validate_data("picks", {"hook": 1, "song": None, "grid": {"intervalSeconds": 0.5}}) == []


def test_plan_without_music_needs_a_cut_grid():
    plan = samples.reel_plan()
    plan["music"] = None
    assert validate_data("reel-plan", plan)
    plan.update({"grid": {"intervalSeconds": 0.5}, "clipAudio": "keep"})
    assert validate_data("reel-plan", plan) == []


def test_decision_needs_a_basis_and_a_default():
    doc = samples.decisions()
    del doc["questions"][0]["basis"]
    assert validate_data("decisions", doc)


def test_reference_analysis_accepts_measured_loudness_and_motion():
    doc = samples.reference_analysis()
    doc["audio"]["sections"] = [{"start": 0, "end": 4.75, "level": "quiet"}]
    doc["audio"]["drops"] = [4.5]
    doc["shots"][0]["measuredMotion"] = {"kind": "push-in", "strength": 0.1}
    assert validate_data("reference-analysis", doc) == []
    doc["shots"][0]["measuredMotion"] = {"kind": "wobble", "strength": 0.1}
    assert validate_data("reference-analysis", doc)
