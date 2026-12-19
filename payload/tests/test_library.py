import json

import pytest

from tests import samples
from tools import library as lib
from tools.validate import validate_data


@pytest.fixture
def setup(tmp_path, monkeypatch):
    root = tmp_path / "library"
    monkeypatch.setattr(lib, "LIBRARY", root)
    footage = tmp_path / "footage"
    footage.mkdir()
    (footage / "clip1.mp4").write_bytes(b"video-one" * 1000)
    (footage / "p1.jpg").write_bytes(b"photo-one" * 1000)
    (footage / "notes.txt").write_text("not media")
    cat = samples.footage()
    cat["dir"] = str(footage)
    cat["items"][0]["segments"][0]["direction"] = "left to right"
    (tmp_path / "footage.json").write_text(json.dumps(cat))
    return tmp_path, footage, cat


def test_fingerprint_follows_content_not_name(tmp_path):
    a, b, c = tmp_path / "a.mp4", tmp_path / "renamed.mp4", tmp_path / "c.mp4"
    a.write_bytes(b"x" * 5_000_000)
    b.write_bytes(b"x" * 5_000_000)
    c.write_bytes(b"x" * 4_999_999 + b"y")
    assert lib.fingerprint(a) == lib.fingerprint(b)
    assert lib.fingerprint(a) != lib.fingerprint(c)


def test_scan_before_and_after_ingest(setup):
    tmp, footage, _ = setup
    first = lib.scan(footage)
    assert [x["file"] for x in first["new"]] == ["clip1.mp4", "p1.jpg"] and first["known"] == []
    report = lib.ingest_footage(tmp / "footage.json", run="11-sample")
    assert report == {"added": ["clip1.mp4", "p1.jpg"], "kept": [], "replaced": []}
    again = lib.scan(footage)
    assert again["new"] == [] and [x["file"] for x in again["known"]] == ["clip1.mp4", "p1.jpg"]


def test_library_entries_are_valid(setup):
    tmp, footage, _ = setup
    lib.ingest_footage(tmp / "footage.json", run="11-sample")
    for p in (lib.LIBRARY / "footage").glob("*.json"):
        assert validate_data("library-footage", json.loads(p.read_text())) == []


def test_second_ingest_keeps_unless_replace(setup):
    tmp, _, cat = setup
    lib.ingest_footage(tmp / "footage.json", run="11-sample")
    cat["items"][0]["segments"][0]["content"] = "changed"
    (tmp / "footage.json").write_text(json.dumps(cat))
    assert lib.ingest_footage(tmp / "footage.json", run="x")["kept"] == ["clip1.mp4", "p1.jpg"]
    assert lib.ingest_footage(tmp / "footage.json", run="x", replace=True)["replaced"] == ["clip1.mp4", "p1.jpg"]
    fp = lib.fingerprint(tmp / "footage" / "clip1.mp4")
    assert lib.load_footage(fp)["segments"][0]["content"] == "changed"


def test_catalogue_rebuilds_run_footage_and_survives_rename(setup, tmp_path):
    tmp, footage, cat = setup
    lib.ingest_footage(tmp / "footage.json", run="11-sample")
    moved = tmp_path / "elsewhere"
    moved.mkdir()
    (moved / "IMG_0001.mp4").write_bytes((footage / "clip1.mp4").read_bytes())
    out = tmp_path / "run" / "footage.json"
    missing = lib.catalogue(moved, out)
    assert missing == []
    data = json.loads(out.read_text())
    assert validate_data("footage", data) == []
    assert data["dir"] == str(moved)
    item = data["items"][0]
    assert item["file"] == "IMG_0001.mp4"
    assert item["segments"][0]["id"] == "clip1-s1" and item["segments"][0]["direction"] == "left to right"


def test_catalogue_reports_new_files_and_writes_nothing(setup, tmp_path):
    tmp, footage, _ = setup
    out = tmp_path / "run" / "footage.json"
    assert lib.catalogue(footage, out) == ["clip1.mp4", "p1.jpg"]
    assert not out.exists()


def test_ingest_rejects_invalid_catalogue(setup):
    tmp, _, cat = setup
    del cat["items"][0]["segments"][0]["quality"]
    (tmp / "footage.json").write_text(json.dumps(cat))
    with pytest.raises(ValueError, match="quality"):
        lib.ingest_footage(tmp / "footage.json", run="x")


# ---- songs ----

def raw_beats(start, source_is_song_time):
    beats = []
    for i in range(40):
        t = 0.3 + i * 0.5
        beats.append({"timelineSeconds": t, "sourceSeconds": t + start if source_is_song_time else t, "isDownbeat": i % 4 == 0})
    return beats


@pytest.mark.parametrize("song_time,key", [(True, "beats"), (False, "markers")])
def test_beats_in_and_out_use_song_time(tmp_path, monkeypatch, song_time, key):
    monkeypatch.setattr(lib, "LIBRARY", tmp_path / "library")
    raw = tmp_path / "raw.json"
    raw.write_text(json.dumps({key: raw_beats(60.0, song_time), "estimatedBpm": 120}))
    lib.ingest_beats("123", raw, start=60.0, title="T", artist="A", bpm=120)
    song = lib.load_song("123")
    assert validate_data("library-song", song) == []
    assert song["beats"][0] == {"at": 60.3, "downbeat": True}
    assert song["beatsCover"] == {"from": 60.0, "to": 79.8}

    out = tmp_path / "run" / "beats-t.raw.json"
    assert lib.beats_for_run("123", start=62.0, seconds=10, out=out) is True
    data = json.loads(out.read_text())
    assert data["source"] == "library" and data["startSeconds"] == 62.0
    assert data["markers"][0] == {"timelineSeconds": 0.3, "sourceSeconds": 62.3, "isDownbeat": True}
    assert all(0 <= m["timelineSeconds"] <= 10 for m in data["markers"])


def test_beats_for_run_refuses_when_not_covered(tmp_path, monkeypatch):
    monkeypatch.setattr(lib, "LIBRARY", tmp_path / "library")
    raw = tmp_path / "raw.json"
    raw.write_text(json.dumps({"beats": raw_beats(60.0, True)}))
    lib.ingest_beats("123", raw, start=60.0, title="T", artist="A", bpm=120)
    out = tmp_path / "b.json"
    assert lib.beats_for_run("123", start=70.0, seconds=30, out=out) is False
    assert lib.beats_for_run("999", start=0, seconds=5, out=out) is False
    assert not out.exists()


def test_song_analysis_merges_with_beats(tmp_path, monkeypatch):
    monkeypatch.setattr(lib, "LIBRARY", tmp_path / "library")
    raw = tmp_path / "raw.json"
    raw.write_text(json.dumps({"beats": raw_beats(60.0, True)}))
    lib.ingest_beats("123", raw, start=60.0, title="T", artist="A", bpm=120)
    analysis = {
        "audioAssetId": "123", "title": "T", "artist": "A", "bpm": 120,
        "measured": [{"from": 60, "to": 80, "run": "x", "method": "voice isolation", "heard": False}],
        "sections": [{"from": 60, "to": 70, "kind": "sung"}, {"from": 70, "to": 80, "kind": "instrumental"}],
        "lines": [{"text": "LA LA", "start": 60.5, "end": 62.0}],
        "words": [{"text": "LA", "at": 60.5}, {"text": "LA", "at": 61.0}],
    }
    p = tmp_path / "a.json"
    p.write_text(json.dumps(analysis))
    lib.ingest_song(p)
    song = lib.load_song("123")
    assert validate_data("library-song", song) == []
    assert len(song["beats"]) == 40 and song["lines"][0]["end"] == 62.0


def test_reel_view_shifts_song_to_reel_time(tmp_path, monkeypatch):
    monkeypatch.setattr(lib, "LIBRARY", tmp_path / "library")
    p = tmp_path / "a.json"
    p.write_text(json.dumps({
        "audioAssetId": "123", "title": "T", "artist": "A", "bpm": 120,
        "sections": [{"from": 50, "to": 70, "kind": "sung"}, {"from": 70, "to": 90, "kind": "instrumental"}],
        "lines": [{"text": "A", "start": 58, "end": 61}, {"text": "B", "start": 61.5, "end": None}],
        "words": [{"text": "X", "at": 59}, {"text": "Y", "at": 75}],
    }))
    lib.ingest_song(p)
    view = lib.reel_view("123", start=60.0, seconds=12)
    assert view["sections"] == [{"from": 0.0, "to": 10.0, "kind": "sung"}, {"from": 10.0, "to": 12.0, "kind": "instrumental"}]
    assert view["words"] == []
    assert view["lines"] == [{"text": "A", "start": -2.0, "end": 1.0}, {"text": "B", "start": 1.5, "end": None}]
    assert view["cleanEnds"] == [{"at": 1.0, "gapUntil": 1.5}]


# ---- trust: confidence, confirmation, corrections, flags, history, cross-checks ----

@pytest.fixture
def run(setup, tmp_path):
    """A run whose v1 plan uses clip1 and a library song starting at song second 60."""
    tmp, footage, cat = setup
    lib.ingest_footage(tmp / "footage.json", run="11-sample")
    run_dir = tmp_path / "runs" / "11-sample"
    (run_dir / "v1").mkdir(parents=True)
    (run_dir / "footage.json").write_text(json.dumps(cat))
    song = {"audioAssetId": "123", "title": "T", "artist": "A", "bpm": 120,
            "sections": [{"from": 60, "to": 70, "kind": "sung"}],
            "lines": [{"text": "Now wave", "start": 60.5, "end": 61.5, "basis": "estimated"},
                      {"text": "Now go", "start": 62.0, "end": None}],
            "words": [{"text": "NOW", "at": 60.5, "basis": "estimated"}, {"text": "WAVE", "at": 61.0},
                      {"text": "NOW", "at": 62.0}, {"text": "GO", "at": 62.5}, {"text": "LATER", "at": 75.0}]}
    (tmp / "song.json").write_text(json.dumps(song))
    lib.ingest_song(tmp / "song.json", run="11-sample")
    plan = {"reelDuration": 4.0, "music": {"audioAssetId": "123", "startSeconds": 60.0},
            "shots": [{"n": 1, "start": 0, "end": 4.0, "file": "clip1.mp4", "segmentId": "clip1-s1"}],
            "graphics": [{"id": "lyrics", "start": 0, "end": 4.0, "props": {"words": [
                {"text": "SO", "at": 0.5}, {"text": "WAVE", "at": 1.0}, {"text": "NOW", "at": 2.0}]}}]}
    (run_dir / "v1" / "reel-plan.json").write_text(json.dumps(plan))
    return run_dir


def test_unconfirmed_lists_song_lines_and_shots(run):
    u = lib.unconfirmed(run)
    assert u["song"] == ["Lyric line 'Now wave' at 0.50 s: estimated, not confirmed by you.",
                         "Lyric line 'Now go' at 2.00 s: measured, not confirmed by you."]
    assert u["footage"] == ["clip1-s1"] and u["flags"] == []
    assert any("1 shot descriptions" in x for x in lib.format_unconfirmed(u))


def test_confirm_marks_only_what_the_version_used(run):
    rep = lib.confirm(run)
    assert rep == {"words": 4, "lines": 2, "segments": 1, "skippedFlagged": []}
    song = lib.load_song("123")
    assert validate_data("library-song", song) == []
    assert [w.get("basis", "measured") for w in song["words"]] == ["confirmed"] * 4 + ["measured"]
    assert song["words"][0]["confirmedIn"] == "11-sample v1"
    assert lib.unconfirmed(run) == {"song": [], "footage": [], "flags": [], "label": "11-sample v1"}


def test_correct_word_keeps_history_and_undo_restores(run):
    lib.correct_word("123", at=60.5, text="SO", run="11-sample v2", reason="user: the line is 'So wave'")
    w = lib.load_song("123")["words"][0]
    assert w == {"text": "SO", "at": 60.5, "basis": "confirmed", "confirmedIn": "11-sample v2"}
    hist = (lib.LIBRARY / "history" / "songs" / "123.jsonl").read_text().splitlines()
    assert json.loads(hist[-1])["reason"] == "user: the line is 'So wave'"
    assert "restored" in lib.undo("songs", "123")
    assert lib.load_song("123")["words"][0]["text"] == "NOW"
    with pytest.raises(ValueError):
        lib.correct_word("123", at=63.9, text="X", run="r", reason="r")


def test_check_plan_finds_a_correction_not_stored(run):
    diffs = lib.check_plan(run)
    assert diffs == ["lyrics: plan has SO at 0.50 s; the library has NOW",
                     "lyrics: the library has GO at 2.50 s; the plan shows no word there"]
    lib.correct_word("123", at=60.5, text="SO", run="r", reason="user")
    assert len(lib.check_plan(run)) == 1


def test_flags_block_confirmation_until_cleared(run):
    lib.add_flag("songs", "123", "maybe 'me' not 'you'", run="r", at=61.0)
    fp = lib.fingerprint(run.parent.parent / "footage" / "clip1.mp4")
    lib.add_flag("footage", fp, "people walk right, not left", run="r", segment="clip1-s1")
    u = lib.unconfirmed(run)
    assert len(u["flags"]) == 2
    rep = lib.confirm(run)
    assert rep["segments"] == 0 and "WAVE at 1.00 s" in rep["skippedFlagged"] and "clip1-s1" in rep["skippedFlagged"]
    lib.correct_segment(fp, "clip1-s1", {"direction": "right"}, run="r", reason="user")
    assert lib.load_footage(fp)["segments"][0]["basis"] == "confirmed"
    assert lib.clear_flag("songs", "123", run="r", reason="heard it: 'you' is right", at=61.0) == 1
    assert lib.unconfirmed(run)["flags"] == []
    assert validate_data("library-footage", lib.load_footage(fp)) == []


def test_crosscheck_flags_unconfirmed_words_heard_differently(run, tmp_path):
    raw = {"segments": [{"words": [{"text": "So", "start": 0.1}, {"text": "wave", "start": 0.62}, {"text": "now", "start": 1.6}]}]}
    t = tmp_path / "transcript.json"
    t.write_text(json.dumps({"pieces": [{"offset": 0.4, "raw": raw}]}))
    res = lib.crosscheck_song(run, t)
    assert (res["matched"], res["total"], res["differs"], res["notHeard"]) == (2, 4, 1, 1)
    song = lib.load_song("123")
    assert song["checks"][-1]["matched"] == 2
    assert [f["at"] for f in song["flags"] if f["open"]] == [60.5]
    assert validate_data("library-song", song) == []


def test_transcript_words_reads_nested_results():
    raw = {"result": {"words": [{"word": "hey", "startSeconds": 1.0}, {"word": "two words", "startSeconds": 2.0}]}}
    assert lib.transcript_words(raw, offset=0.5) == [{"text": "hey", "at": 1.5}]


def test_shot_sheet_captions_frames_with_stored_description(run, tmp_path):
    cv2 = pytest.importorskip("cv2")
    import numpy as np
    export = tmp_path / "export.mp4"
    vw = cv2.VideoWriter(str(export), cv2.VideoWriter_fourcc(*"mp4v"), 30, (320, 180))
    for _ in range(120):
        vw.write(np.full((180, 320, 3), 128, np.uint8))
    vw.release()
    out = tmp_path / "sheet.jpg"
    assert lib.shot_sheet(run, export, out) == 1 and out.stat().st_size > 1000
