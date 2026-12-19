from pathlib import Path

from tools.validate import validate

FX = Path(__file__).parent / "fixtures"


def test_valid_brief():
    assert validate("brief", FX / "brief.valid.json") == []


def test_missing_footage_dir_is_reported():
    errs = validate("brief", FX / "brief.missing-footage.json")
    assert len(errs) == 1 and "footageDir" in errs[0]


def test_truncated_json_is_reported(tmp_path):
    p = tmp_path / "b.json"
    p.write_text('{"runName": ')
    assert validate("brief", p)[0].startswith("<root>: invalid JSON")
