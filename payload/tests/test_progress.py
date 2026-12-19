import json
from pathlib import Path

from tests import samples
from tools import progress


def w(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data))


def run_with_footage(tmp_path: Path) -> Path:
    footage = tmp_path / "footage"
    footage.mkdir()
    (footage / "clip1.mp4").write_bytes(b"x")
    (footage / "p1.jpg").write_bytes(b"x")
    (footage / "notes.txt").write_text("not media")
    (footage / ".hidden.mp4").write_bytes(b"x")
    run = tmp_path / "runs" / "11-sample"
    brief = samples.brief()
    brief["footageDir"], brief["references"], brief["referenceMode"] = str(footage), [], "none"
    w(run / "brief.json", brief)
    return run


def step_status(snap):
    return {s["key"]: s["status"] for s in snap["steps"]}


def test_empty_run_folder_is_at_the_brief_step(tmp_path):
    run = tmp_path / "runs" / "11-sample"
    run.mkdir(parents=True)
    snap = progress.snapshot(run)
    assert snap["runName"] == "11-sample"
    assert snap["stage"] == "intake"
    assert step_status(snap)["brief"] == "current"
    assert step_status(snap)["done"] == "todo"
    assert snap["brief"] is None and snap["assets"] == []


def test_assets_are_listed_from_the_folder_before_the_analysis_exists(tmp_path):
    run = run_with_footage(tmp_path)
    snap = progress.snapshot(run)
    assert snap["stage"] == "analyze"
    assert step_status(snap) ["brief"] == "done" and step_status(snap)["footage"] == "current"
    assert [(a["file"], a["kind"], a["segments"]) for a in snap["assets"]] == [("clip1.mp4", "video", []), ("p1.jpg", "photo", [])]
    assert snap["brief"]["title"] == "gokarna"


def test_assets_carry_their_analysis_once_it_is_written(tmp_path):
    run = run_with_footage(tmp_path)
    w(run / "footage.json", samples.footage())
    snap = progress.snapshot(run)
    clip = next(a for a in snap["assets"] if a["file"] == "clip1.mp4")
    assert clip["segments"][0]["content"] == "waves on rocks"
    assert clip["durationSeconds"] == 4.2


def test_new_analysis_is_used_while_the_catalogue_is_not_written_yet(tmp_path):
    run = run_with_footage(tmp_path)
    w(run / "footage.new.json", samples.footage())
    clip = next(a for a in progress.snapshot(run)["assets"] if a["file"] == "clip1.mp4")
    assert clip["segments"][0]["id"] == "clip1-s1"


def test_contact_sheet_is_linked_when_there_is_one(tmp_path):
    run = run_with_footage(tmp_path)
    w(run / "footage-sheets" / "clip1.jpg", "jpg")
    clip = next(a for a in progress.snapshot(run)["assets"] if a["file"] == "clip1.mp4")
    assert clip["sheet"] == str(run / "footage-sheets" / "clip1.jpg")


def finished_run(tmp_path: Path) -> Path:
    run = run_with_footage(tmp_path)
    w(run / "footage.json", samples.footage())
    w(run / "style.md", "# Style\nsix skies")
    w(run / "decisions.json", samples.decisions(answered=True))
    w(run / "shortlist.md", "# Shortlist")
    w(run / "picks.json", samples.picks())
    w(run / "v1" / "reel-plan.json", samples.reel_plan(approved=True))
    w(run / "v1" / "reel-plan.md", "# Plan v1")
    w(run / "v1" / "build-log.json", samples.build_log(complete=True))
    w(run / "v1" / "verify.json", {"exportPath": "/Users/x/Movies/vide/11-sample/exports/11-sample-v1.mp4",
                                   "checks": [{"name": "format", "pass": True, "detail": "ok"}]})
    return run


def test_a_finished_run_shows_every_section_and_the_export(tmp_path):
    snap = progress.snapshot(finished_run(tmp_path))
    assert snap["stage"] == "done"
    assert set(step_status(snap).values()) == {"done"}
    assert snap["style"].startswith("# Style")
    assert snap["shortlist"] == "# Shortlist" and snap["picks"]["hook"] == 2
    assert snap["plan"]["version"] == 1 and snap["plan"]["markdown"] == "# Plan v1" and len(snap["plan"]["shots"]) == 2
    assert snap["checks"]["checks"][0]["name"] == "format"
    assert snap["export"] == "/Users/x/Movies/vide/11-sample/exports/11-sample-v1.mp4"


def test_build_progress_counts_what_is_placed_against_the_plan(tmp_path):
    run = finished_run(tmp_path)
    log = samples.build_log(complete=False)
    log["shots"] = log["shots"][:1]
    w(run / "v1" / "build-log.json", log)
    (run / "v1" / "verify.json").unlink()
    snap = progress.snapshot(run)
    assert snap["stage"] == "build"
    assert snap["build"]["shots"] == {"placed": 1, "planned": 2}
    assert snap["build"]["graphics"] == {"placed": 1, "planned": 2}
    assert snap["build"]["complete"] is False
    assert snap["export"] is None


def test_a_revision_shows_the_new_plan_and_reopens_the_later_steps(tmp_path):
    run = finished_run(tmp_path)
    w(run / "v2" / "reel-plan.json", samples.reel_plan(approved=False, version=2))
    w(run / "v2" / "reel-plan.md", "# Plan v2")
    snap = progress.snapshot(run)
    assert (snap["stage"], snap["version"]) == ("review", 2)
    assert snap["plan"]["markdown"] == "# Plan v2"
    assert step_status(snap)["plan"] == "current" and step_status(snap)["build"] == "todo"
    assert snap["build"] is None and snap["checks"] is None and snap["export"] is None


def test_media_roots_cover_run_footage_and_exports_only(tmp_path):
    run = finished_run(tmp_path)
    roots = progress.media_roots(run)
    assert run.resolve() in roots
    assert (tmp_path / "footage").resolve() in roots
    assert Path("/Users/x/Movies/vide/11-sample/exports") in roots
    assert progress.allowed(run / "v1" / "reel-plan.md", roots)
    assert not progress.allowed(tmp_path / "elsewhere.txt", roots)
    assert not progress.allowed(run / ".." / ".." / "footage" / ".." / "secret", roots)
