import json
import subprocess

import numpy as np
import pytest

from tests import samples
from tools import energy, likeness, motion


def test_loudness_sections_split_quiet_from_loud():
    curve = np.array([0.1] * 16 + [0.9] * 16)
    assert energy.sections(curve) == [
        {"start": 0.0, "end": 4.0, "level": "quiet"},
        {"start": 4.0, "end": 8.0, "level": "loud"},
    ]
    assert energy.drops(curve) == [4.0]


def test_a_short_blip_does_not_make_its_own_section():
    curve = np.array([0.1] * 10 + [0.9] + [0.1] * 10)
    assert [s["level"] for s in energy.sections(curve)] == ["quiet"]
    assert energy.drops(curve) == []


def test_steady_audio_has_no_drop():
    assert energy.drops(np.array([0.8] * 40)) == []


def test_silence_gives_an_empty_result():
    assert energy.sections(energy.loudness_curve(np.zeros(100))) == []


def test_file_without_audio_is_reported(tmp_path):
    video = tmp_path / "silent.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=64x64:d=1", "-an", str(video)], check=True)
    with pytest.raises(SystemExit, match="no audio"):
        energy.load_mono(str(video))


@pytest.mark.parametrize(
    "pan_x,pan_y,zoom,kind",
    [
        (0, 0, 0, "static"),
        (0.2, 0, 0, "pan-right"),
        (-0.2, 0.01, 0, "pan-left"),
        (0, 0.2, 0, "tilt-up"),
        (0, 0, 0.2, "push-in"),
        (0, 0, -0.2, "pull-out"),
        (0.2, 0.19, 0, "mixed"),
    ],
)
def test_motion_classification(pan_x, pan_y, zoom, kind):
    assert motion.classify(pan_x, pan_y, zoom)[0] == kind


def test_motion_finds_a_pan_and_a_still_shot(tmp_path):
    # Two seconds: a textured image scrolling left (camera panning right) at one frame width
    # per second, then held still.
    import cv2

    rng = np.random.default_rng(1)
    big = cv2.GaussianBlur((rng.random((400, 900)) * 255).astype(np.uint8), (0, 0), 4)
    big = cv2.normalize(big, None, 0, 255, cv2.NORM_MINMAX)
    video = tmp_path / "pan.mp4"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 30, (180, 320))
    for i in range(60):
        x = min(i, 30) * 6
        writer.write(cv2.cvtColor(big[40:360, x:x + 180], cv2.COLOR_GRAY2BGR))
    writer.release()
    shots = motion.measure(str(video), [1.0])
    assert [s["n"] for s in shots] == [1, 2]
    assert shots[1]["kind"] == "static"
    assert shots[0]["kind"] == "pan-right"
    assert shots[0]["panX"] == pytest.approx(1.0, abs=0.1)


def test_text_coverage_merges_overlaps():
    assert likeness.covered([(0, 2), (1, 3), (6, 20)], 10) == pytest.approx(0.7)


def run_folder(tmp_path, **brief_changes):
    (tmp_path / "references").mkdir()
    (tmp_path / "v1").mkdir()
    (tmp_path / "brief.json").write_text(json.dumps({**samples.brief(), **brief_changes}))
    (tmp_path / "references" / "ref1.analysis.json").write_text(json.dumps(samples.reference_analysis()))
    (tmp_path / "v1" / "reel-plan.json").write_text(json.dumps(samples.reel_plan()))
    return tmp_path


def test_likeness_compares_against_the_reference(tmp_path):
    result = likeness.compare(run_folder(tmp_path))
    assert result["mode"] == "close"
    rows = {r["metric"]: r for r in result["rows"]}
    assert rows["medianShotSeconds"]["reel"] == 2.0
    assert rows["medianShotSeconds"]["from"] == ["ref1"]
    assert rows["medianShotSeconds"]["result"] in {"match", "differs"}
    assert rows["transitionsPer10s"]["reel"] == 2.5


def test_loose_mode_never_says_match(tmp_path):
    result = likeness.compare(run_folder(tmp_path, referenceMode="loose"))
    assert {r["result"] for r in result["rows"]} <= {"near", "differs", "not measured"}


def test_no_references_lists_the_reel_only(tmp_path):
    result = likeness.compare(run_folder(tmp_path, references=[], referenceMode="none"))
    assert result["mode"] == "none"
    assert all("reference" not in r for r in result["rows"])


def test_verdict_tolerances():
    assert likeness.verdict(1.2, 1.0, "close") == "match"
    assert likeness.verdict(1.4, 1.0, "close") == "differs"
    assert likeness.verdict(1.4, 1.0, "loose") == "near"
    assert likeness.verdict(None, 1.0, "close") == "not measured"
    assert likeness.verdict(0.05, 0.0, "close") == "match"
