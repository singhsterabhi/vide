import json

import pytest

from tests import samples
from tools.run_state import next_stage


def w(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data))


def build(run, upto):
    """Fill a run folder up to and including the named step."""
    steps = ["brief", "analysis", "shortlist", "picks", "plan", "approved", "build-partial", "build", "verify"]
    done = steps[: steps.index(upto) + 1] if upto else []
    if "brief" in done:
        w(run / "brief.json", samples.brief())
    if "analysis" in done:
        w(run / "references" / "ref1.analysis.json", samples.reference_analysis())
        w(run / "footage.json", samples.footage())
        w(run / "style.md", "style")
    if "shortlist" in done:
        w(run / "shortlist.md", "shortlist")
    if "picks" in done:
        w(run / "picks.json", samples.picks())
    if "plan" in done:
        w(run / "v1" / "reel-plan.json", samples.reel_plan(approved="approved" in done))
    if "build-partial" in done:
        w(run / "v1" / "build-log.json", samples.build_log(complete="build" in done))
    if "verify" in done:
        w(run / "v1" / "verify.json", {"exportPath": "x", "checks": []})
    return run


@pytest.mark.parametrize(
    "upto,stage",
    [
        (None, "intake"),
        ("brief", "analyze"),
        ("analysis", "shortlist"),
        ("shortlist", "pick"),
        ("picks", "plan"),
        ("plan", "review"),
        ("approved", "build"),
        ("build-partial", "build"),
        ("build", "verify"),
        ("verify", "done"),
    ],
)
def test_stage_progression(tmp_path, upto, stage):
    assert next_stage(build(tmp_path, upto))["stage"] == stage


def test_truncated_footage_goes_back_to_analyze(tmp_path):
    run = build(tmp_path, "picks")
    (run / "footage.json").write_text('{"dir": ')
    result = next_stage(run)
    assert result["stage"] == "analyze" and "invalid JSON" in result["reason"]


def test_unapproved_v2_is_review_at_version_2(tmp_path):
    run = build(tmp_path, "verify")
    w(run / "v2" / "reel-plan.json", samples.reel_plan(approved=False, version=2))
    result = next_stage(run)
    assert result["stage"] == "review" and result["version"] == 2


def test_missing_reference_analysis_is_analyze(tmp_path):
    run = build(tmp_path, "analysis")
    (run / "references" / "ref1.analysis.json").unlink()
    result = next_stage(run)
    assert result["stage"] == "analyze" and "ref1" in result["reason"]


def test_missing_run_folder_is_intake(tmp_path):
    assert next_stage(tmp_path / "nope")["stage"] == "intake"


def test_truncated_verify_is_still_verify(tmp_path):
    run = build(tmp_path, "verify")
    (run / "v1" / "verify.json").write_text('{"exportPath": ')
    result = next_stage(run)
    assert result["stage"] == "verify" and "invalid JSON" in result["reason"]


def new_brief(**changes):
    return {**samples.brief(), "referenceMode": "loose", **changes}


def test_new_run_stops_at_questions_until_decisions_exist(tmp_path):
    run = build(tmp_path, "analysis")
    w(run / "brief.json", new_brief())
    result = next_stage(run)
    assert result["stage"] == "questions" and "decisions.json is missing" in result["reason"]


def test_unanswered_question_keeps_the_run_at_questions(tmp_path):
    run = build(tmp_path, "analysis")
    w(run / "brief.json", new_brief())
    w(run / "decisions.json", samples.decisions(answered=False))
    result = next_stage(run)
    assert result["stage"] == "questions" and "length" in result["reason"]


def test_answered_questions_move_on_to_shortlist(tmp_path):
    run = build(tmp_path, "analysis")
    w(run / "brief.json", new_brief())
    w(run / "decisions.json", samples.decisions())
    assert next_stage(run)["stage"] == "shortlist"


def test_questions_stage_must_set_the_length(tmp_path):
    run = build(tmp_path, "analysis")
    w(run / "brief.json", new_brief(targetSeconds=None))
    w(run / "decisions.json", samples.decisions())
    result = next_stage(run)
    assert result["stage"] == "questions" and "targetSeconds" in result["reason"]


def test_run_without_references_needs_no_analysis_files(tmp_path):
    run = tmp_path
    w(run / "brief.json", new_brief(references=[], referenceMode="none"))
    w(run / "footage.json", samples.footage())
    w(run / "style.md", "style")
    assert next_stage(run)["stage"] == "questions"


def test_old_run_without_reference_mode_skips_questions(tmp_path):
    assert next_stage(build(tmp_path, "analysis"))["stage"] == "shortlist"
