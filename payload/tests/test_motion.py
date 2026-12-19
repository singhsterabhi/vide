"""Render tests for motion/render.mjs. Slow: run with `uv run pytest -m slow`."""

import json
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from tools.safezone import check
from tools.validate import validate

ROOT = Path(__file__).resolve().parent.parent
RENDER = ROOT / "motion" / "render.mjs"
SAMPLE = ROOT / "motion" / "fixtures" / "sample-instances.json"

pytestmark = pytest.mark.slow


def render(instances: Path, out: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["node", str(RENDER), str(instances), str(out)], capture_output=True, text=True, cwd=ROOT)


def spec(tmp_path: Path, instances: list[dict], reel_duration: float = 30) -> Path:
    path = tmp_path / "instances.json"
    path.write_text(json.dumps({"fps": 30, "width": 1080, "height": 1920, "reelDuration": reel_duration, "beats": [], "instances": instances}))
    return path


def probe(path: str) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=codec_name,pix_fmt,width,height,r_frame_rate,duration", "-of", "json", path],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)["streams"][0]


@pytest.fixture(scope="module")
def sample(tmp_path_factory):
    out = tmp_path_factory.mktemp("motion")
    result = render(SAMPLE, out)
    assert result.returncode == 0, result.stderr
    return json.loads((out / "manifest.json").read_text())["items"]


def test_sample_spec_matches_schema():
    assert validate("motion-instances", SAMPLE) == []


def test_manifest_lists_every_instance(sample):
    assert [i["component"] for i in sample] == ["TitleCard", "RunningList", "Label", "Kinetic", "Outro"]


def test_clips_are_transparent_prores_at_reel_format(sample):
    for item in sample:
        s = probe(item["file"])
        assert s["codec_name"] == "prores" and s["pix_fmt"].startswith("yuva")
        assert (s["width"], s["height"], s["r_frame_rate"]) == (1080, 1920, "30/1")
        assert abs(float(s["duration"]) - item["duration"]) <= 1 / 30 + 1e-6


def test_stills_are_inside_the_safe_zones_and_transparent(sample):
    for item in sample:
        assert check(Path(item["still"])) == []
        img = Image.open(item["still"]).convert("RGBA")
        assert img.getpixel((0, 0))[3] == 0
        assert img.getchannel("A").getbbox() is not None, f"{item['id']} still is empty"


def test_long_text_stays_inside_the_safe_zones(tmp_path):
    long = "a very long reel title that keeps on going"
    instances = [
        {"id": "title", "component": "TitleCard", "start": 0, "duration": 1, "props": {"text": long, "sub": long}},
        {"id": "list", "component": "RunningList", "start": 0, "duration": 1, "props": {"items": [long, "short"], "highlights": [{"index": 0, "at": 0}], "header": long, "x": 0.8}},
        {"id": "label", "component": "Label", "start": 0, "duration": 1, "props": {"text": long, "x": 0.95, "y": 0.99}},
        {"id": "kinetic", "component": "Kinetic", "start": 0, "duration": 1, "props": {"words": ["supercalifragilistic"], "hits": [0], "y": 0.95}},
        {"id": "outro", "component": "Outro", "start": 0, "duration": 1, "props": {"lines": [long, long], "thanks": long, "y": 0.9}},
    ]
    out = tmp_path / "out"
    result = render(spec(tmp_path, instances), out)
    assert result.returncode == 0, result.stderr
    for inst in instances:
        assert check(out / f"{inst['id']}.png") == [], inst["id"]


def test_instance_past_the_end_of_the_reel_is_rejected(tmp_path):
    result = render(spec(tmp_path, [{"id": "late", "component": "Label", "start": 29, "duration": 3, "props": {"text": "x"}}]), tmp_path / "out")
    assert result.returncode == 1 and '"late"' in result.stderr


def test_unknown_component_is_rejected(tmp_path):
    result = render(spec(tmp_path, [{"id": "x", "component": "Nope", "start": 0, "duration": 1, "props": {}}]), tmp_path / "out")
    assert result.returncode == 1 and "Nope" in result.stderr


def test_missing_required_prop_is_rejected(tmp_path):
    result = render(spec(tmp_path, [{"id": "x", "component": "TitleCard", "start": 0, "duration": 1, "props": {}}]), tmp_path / "out")
    assert result.returncode == 1 and "props.text" in result.stderr


def test_title_entrance_frames_stay_inside_the_safe_zones(tmp_path):
    instances = [
        {"id": f"t{i}", "component": "TitleCard", "start": 0, "duration": 1, "stillAt": i / 30,
         "props": {"text": "GOKARNA", "entrance": "stamp", "y": 0.72, "scale": 1.5}}
        for i in range(1, 7)
    ]
    out = tmp_path / "out"
    result = render(spec(tmp_path, instances), out)
    assert result.returncode == 0, result.stderr
    for inst in instances:
        assert check(out / f"{inst['id']}.png", allow_empty=True) == [], inst["id"]


def test_very_long_unwrapped_text_stays_inside(tmp_path):
    long = "WWWW MMMM " * 7
    instances = [
        {"id": "label", "component": "Label", "start": 0, "duration": 1, "props": {"text": long}},
        {"id": "outro", "component": "Outro", "start": 0, "duration": 1, "props": {"lines": [long], "thanks": long}},
        {"id": "kinetic", "component": "Kinetic", "start": 0, "duration": 1, "props": {"words": ["MMMMMMMMMMMMMMMM"], "hits": [0]}},
        {"id": "title", "component": "TitleCard", "start": 0, "duration": 1, "props": {"text": "WWWWWWWWWWWWWWWW", "sub": long}},
    ]
    out = tmp_path / "out"
    result = render(spec(tmp_path, instances), out)
    assert result.returncode == 0, result.stderr
    for inst in instances:
        assert check(out / f"{inst['id']}.png") == [], inst["id"]


@pytest.mark.parametrize(
    "props,needle",
    [
        ({"text": 2026}, "props.text"),
    ],
)
def test_wrong_prop_type_is_rejected(tmp_path, props, needle):
    result = render(spec(tmp_path, [{"id": "x", "component": "TitleCard", "start": 0, "duration": 1, "props": props}]), tmp_path / "out")
    assert result.returncode == 1 and needle in result.stderr


def test_hit_after_the_instance_ends_is_rejected(tmp_path):
    inst = {"id": "k", "component": "Kinetic", "start": 0, "duration": 2, "props": {"words": ["a"], "hits": [9.7]}}
    result = render(spec(tmp_path, [inst]), tmp_path / "out")
    assert result.returncode == 1 and "hits" in result.stderr


# Custom graphics (motion/src/custom/): one SVG example and one Three.js example.
CUSTOM = ROOT / "motion" / "fixtures" / "custom-instances.json"


@pytest.fixture(scope="module")
def custom(tmp_path_factory):
    out = tmp_path_factory.mktemp("custom")
    result = render(CUSTOM, out)
    assert result.returncode == 0, result.stderr
    return json.loads((out / "manifest.json").read_text())["items"]


def test_custom_spec_matches_schema():
    assert validate("motion-instances", CUSTOM) == []


def test_custom_graphics_render_as_transparent_clips(custom):
    assert [(i["component"], i["custom"]) for i in custom] == [("RouteDraw", True), ("PaperPlane3D", True)]
    for item in custom:
        s = probe(item["file"])
        assert s["codec_name"] == "prores" and s["pix_fmt"].startswith("yuva")
        assert (s["width"], s["height"]) == (1080, 1920)


def test_custom_stills_draw_something_on_a_clear_background(custom):
    # Catches a WebGL canvas that rendered blank or opaque.
    for item in custom:
        alpha = Image.open(item["still"]).convert("RGBA").getchannel("A")
        assert alpha.getextrema()[1] == 255, f"{item['id']}: nothing drawn"
        assert alpha.getpixel((5, 5)) == 0, f"{item['id']}: background is not transparent"
        assert check(Path(item["still"])) == [], item["id"]


def test_unknown_component_is_rejected_with_the_custom_folder_named(tmp_path):
    result = render(spec(tmp_path, [{"id": "x", "component": "NoSuchThing", "start": 0, "duration": 1, "props": {}}]), tmp_path / "out")
    assert result.returncode != 0
    assert "motion/src/custom/NoSuchThing.tsx" in result.stderr
