import json
import threading
import urllib.error
import urllib.request

import pytest

from tools import companion
from tools.validate import validate_data


def question(qid, asked=True, answer=None, by=None, default="A"):
    return {"id": qid, "topic": "other", "question": f"{qid}?", "basis": "a guess",
            "options": [{"label": "A", "detail": "first"}, {"label": "B", "detail": "second"}],
            "default": default, "asked": asked, "answer": answer, "answeredBy": by}


def decisions(*questions):
    return {"runName": "99-test", "complete": False, "questions": list(questions)}


def test_answer_is_recorded_as_the_users():
    d = decisions(question("length"), question("pace"))
    companion.set_answer(d, "length", "  B ")
    assert d["questions"][0]["answer"] == "B"
    assert d["questions"][0]["answeredBy"] == "user"
    assert d["complete"] is False
    companion.set_answer(d, "pace", "A")
    assert d["complete"] is True
    assert validate_data("decisions", d) == []


def test_empty_answer_reopens_the_question():
    d = decisions(question("length", answer="B", by="user"))
    companion.set_answer(d, "length", "")
    assert d["questions"][0]["answer"] is None
    assert d["questions"][0]["answeredBy"] is None
    assert d["complete"] is False


def test_unknown_question_is_refused():
    with pytest.raises(KeyError):
        companion.set_answer(decisions(question("length")), "nope", "x")


def test_finish_reports_open_asked_questions_and_changes_nothing():
    d = decisions(question("length"), question("grade", asked=False), question("pace", answer="B", by="user"))
    assert companion.finish(d, use_defaults=False) == ["length"]
    assert d["questions"][0]["answer"] is None
    assert d["complete"] is False


def test_finish_fills_listed_defaults_without_being_told():
    d = decisions(question("pace", answer="B", by="user"), question("grade", asked=False, default="natural"))
    assert companion.finish(d, use_defaults=False) == []
    assert d["questions"][1]["answer"] == "natural"
    assert d["questions"][1]["answeredBy"] == "default"
    assert d["complete"] is True


def test_finish_with_defaults_fills_the_rest_and_keeps_the_users_answers():
    d = decisions(question("length"), question("pace", answer="B", by="user"))
    assert companion.finish(d, use_defaults=True) == []
    assert (d["questions"][0]["answer"], d["questions"][0]["answeredBy"]) == ("A", "default")
    assert (d["questions"][1]["answer"], d["questions"][1]["answeredBy"]) == ("B", "user")
    assert d["complete"] is True


def test_taking_defaults_answers_open_questions_but_does_not_finish(served):
    base, run, server = served
    call(base + "/api/defaults", {})
    saved = json.loads((run / "decisions.json").read_text())
    assert [(q["answer"], q["answeredBy"]) for q in saved["questions"]] == [("A", "default"), ("A", "default")]
    assert server.finished is False
    call(base + "/api/answer", {"id": "length", "answer": "B"})
    assert json.loads((run / "decisions.json").read_text())["questions"][0]["answeredBy"] == "user"


def test_gallery_picks_round_trip_as_one_question():
    d = decisions(question("length", answer="A", by="user"))
    picks = [{"component": "StationBoard", "title": "Station board"}, {"component": "Label", "title": "Label"}]
    companion.set_gallery(d, picks, "board in yellow please")
    assert validate_data("decisions", d) == []
    entry = d["questions"][-1]
    assert entry["id"] == "gallery-picks" and entry["topic"] == "graphics" and entry["answeredBy"] == "user"
    assert "StationBoard" in entry["answer"] and "board in yellow please" in entry["answer"]
    assert companion.gallery_picks(d) == {"components": ["StationBoard", "Label"], "note": "board in yellow please"}
    assert d["complete"] is True


def test_clearing_gallery_picks_removes_the_question():
    d = decisions(question("length", answer="A", by="user"))
    companion.set_gallery(d, [{"component": "Label", "title": "Label"}], "")
    companion.set_gallery(d, [], "")
    assert [q["id"] for q in d["questions"]] == ["length"]
    assert companion.gallery_picks(d) == {"components": [], "note": ""}


@pytest.fixture
def served(tmp_path):
    run = tmp_path / "99-test"
    run.mkdir()
    (run / "decisions.json").write_text(json.dumps(decisions(question("length"), question("grade", asked=False))))
    gallery = tmp_path / "gallery"
    gallery.mkdir()
    (gallery / "index.json").write_text(json.dumps([{"id": "label", "component": "Label", "title": "Label", "use": "a pill",
                                                     "duration": 2, "kind": "catalogue", "clip": "label.mp4", "poster": "label.jpg"}]))
    (gallery / "label.mp4").write_bytes(bytes(range(256)) * 4)
    server = companion.make_server(run, gallery, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}", run, server
    server.shutdown()
    server.server_close()


def call(url, body=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(request, timeout=5) as response:
        return response.status, response.read(), response.headers


def test_page_and_state_are_served(served):
    base, _, _ = served
    status, body, _ = call(base + "/")
    assert status == 200 and b"<html" in body.lower()
    state = json.loads(call(base + "/api/state")[1])
    assert state["runName"] == "99-test"
    assert [q["id"] for q in state["questions"]] == ["length", "grade"]
    assert state["gallery"][0]["component"] == "Label"


def test_answer_is_written_to_the_run_folder_at_once(served):
    base, run, _ = served
    call(base + "/api/answer", {"id": "length", "answer": "B"})
    saved = json.loads((run / "decisions.json").read_text())
    assert saved["questions"][0]["answer"] == "B"


def test_finish_is_refused_while_a_question_is_open(served):
    base, run, server = served
    with pytest.raises(urllib.error.HTTPError) as err:
        call(base + "/api/finish", {"useDefaults": False})
    assert err.value.code == 409
    assert json.loads(err.value.read())["open"] == ["length"]
    assert server.finished is False


def test_finish_completes_the_file_and_marks_the_server_done(served):
    base, run, server = served
    call(base + "/api/answer", {"id": "length", "answer": "B"})
    call(base + "/api/finish", {"useDefaults": False})
    saved = json.loads((run / "decisions.json").read_text())
    assert saved["complete"] is True and saved["questions"][1]["answeredBy"] == "default"
    assert server.finished is True


def test_clip_supports_byte_ranges(served):
    base, _, _ = served
    status, body, headers = call(base + "/gallery/label.mp4", headers={"Range": "bytes=10-19"})
    assert status == 206 and body == bytes(range(10, 20))
    assert headers["Content-Range"] == "bytes 10-19/1024"


def test_paths_outside_the_gallery_are_refused(served):
    base, _, _ = served
    with pytest.raises(urllib.error.HTTPError) as err:
        call(base + "/gallery/..%2F99-test%2Fdecisions.json")
    assert err.value.code == 404


def test_requests_from_another_site_are_refused(served):
    base, run, _ = served
    with pytest.raises(urllib.error.HTTPError) as err:
        call(base + "/api/answer", {"id": "length", "answer": "B"}, headers={"Host": "evil.example"})
    assert err.value.code == 403
    assert json.loads((run / "decisions.json").read_text())["questions"][0]["answer"] is None


# ---- live run page -----------------------------------------------------------------------------

import subprocess
import time

from tests import samples


def make_live_run(tmp_path, with_decisions=True):
    footage = tmp_path / "footage"
    footage.mkdir()
    (footage / "p1.jpg").write_bytes(b"photo-bytes")
    run = tmp_path / "runs" / "11-sample"
    run.mkdir(parents=True)
    brief = samples.brief()
    brief["footageDir"], brief["references"], brief["referenceMode"] = str(footage), [], "none"
    (run / "brief.json").write_text(json.dumps(brief))
    if with_decisions:
        (run / "decisions.json").write_text(json.dumps(samples.decisions(answered=False)))
    return run, footage


@pytest.fixture
def live(tmp_path):
    run, footage = make_live_run(tmp_path, with_decisions=False)
    gallery = tmp_path / "gallery"
    gallery.mkdir()
    server = companion.make_server(run, gallery, port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}", run, footage, server
    server.shutdown()
    server.server_close()


def test_page_runs_before_there_are_questions_and_shows_progress(live):
    base, run, _, _ = live
    state = json.loads(call(base + "/api/state")[1])
    assert state["runName"] == "11-sample" and state["questions"] == []
    assert state["progress"]["stage"] == "analyze"
    assert state["progress"]["assets"][0]["file"] == "p1.jpg"
    assert state["stamp"]


def test_stamp_changes_only_when_the_run_folder_changes(live):
    base, run, _, _ = live
    first = json.loads(call(base + "/api/state")[1])["stamp"]
    assert json.loads(call(base + "/api/state")[1])["stamp"] == first
    (run / "style.md").write_text("# Style")
    assert json.loads(call(base + "/api/state")[1])["stamp"] != first


def test_footage_files_are_served_and_others_refused(live, tmp_path):
    base, _, footage, _ = live
    status, body, _ = call(base + "/file?p=" + urllib.request.quote(str(footage / "p1.jpg")))
    assert status == 200 and body == b"photo-bytes"
    (tmp_path / "secret.txt").write_text("no")
    with pytest.raises(urllib.error.HTTPError) as err:
        call(base + "/file?p=" + urllib.request.quote(str(tmp_path / "secret.txt")))
    assert err.value.code == 404


def test_large_files_are_served_in_ranges_from_disk(live):
    base, _, footage, _ = live
    (footage / "clip.mp4").write_bytes(bytes(range(256)) * 4)
    status, body, headers = call(base + "/file?p=" + urllib.request.quote(str(footage / "clip.mp4")), headers={"Range": "bytes=10-19"})
    assert status == 206 and body == bytes(range(10, 20)) and headers["Content-Range"] == "bytes 10-19/1024"


def test_thumbnail_is_made_once_and_cached(live):
    base, run, footage, _ = live
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x96:d=1", "-y", str(footage / "c.mp4")], check=True)
    status, body, headers = call(base + "/thumb?p=" + urllib.request.quote(str(footage / "c.mp4")))
    assert status == 200 and headers["Content-Type"] == "image/jpeg" and body[:2] == b"\xff\xd8"
    assert len(list((run / ".companion" / "thumbs").iterdir())) == 1


def test_finished_comes_from_the_file_so_a_restarted_page_knows(tmp_path):
    run, _ = make_live_run(tmp_path)
    server = companion.make_server(run, tmp_path, port=0)
    assert server.finished is False
    d = json.loads((run / "decisions.json").read_text())
    companion.take_defaults(d)
    (run / "decisions.json").write_text(json.dumps(d))
    assert server.finished is False  # every question answered is not the same as sent
    companion.mark_sent(run)
    assert server.finished is True
    server.server_close()


def test_closes_only_after_the_page_has_seen_the_done_state(tmp_path):
    run, _ = make_live_run(tmp_path)
    server = companion.make_server(run, tmp_path, port=0)
    now = 1000.0
    assert server.should_close(now) is False
    server.note_stage("done", now)
    assert server.should_close(now + 5) is False
    server.done_shown = True
    assert server.should_close(now + 5) is True
    server.server_close()


def test_closes_a_while_after_done_when_no_page_is_open(tmp_path):
    run, _ = make_live_run(tmp_path)
    server = companion.make_server(run, tmp_path, port=0)
    server.note_stage("done", 1000.0)
    assert server.should_close(1000.0 + companion.DONE_GRACE - 1) is False
    assert server.should_close(1000.0 + companion.DONE_GRACE + 1) is True
    server.note_stage("plan", 2000.0)  # a revision started while it was waiting
    assert server.should_close(9999.0) is False
    server.server_close()


def test_instance_file_lets_a_second_start_reuse_the_running_page(live):
    base, run, _, server = live
    companion.write_instance(run, base + "/")
    assert companion.running_instance(run) == base + "/"
    companion.remove_instance(run)
    assert companion.running_instance(run) is None


def test_stale_instance_file_is_ignored(tmp_path):
    run, _ = make_live_run(tmp_path)
    (run / ".companion.json").write_text(json.dumps({"pid": 999999, "url": "http://127.0.0.1:1/"}))
    assert companion.running_instance(run) is None


def test_wait_returns_when_the_questions_are_sent(tmp_path):
    run, _ = make_live_run(tmp_path)
    def send_later():
        time.sleep(0.3)
        d = json.loads((run / "decisions.json").read_text())
        companion.take_defaults(d)
        (run / "decisions.json").write_text(json.dumps(d))
        companion.mark_sent(run)
    threading.Thread(target=send_later).start()
    assert companion.wait_for_decisions(run, hours=0.01, poll=0.05) == 0


def test_wait_times_out_with_code_3(tmp_path):
    run, _ = make_live_run(tmp_path)
    assert companion.wait_for_decisions(run, hours=0.2 / 3600, poll=0.05) == 3


def test_reveal_opens_finder_on_the_export_only(live, monkeypatch):
    base, run, _, _ = live
    calls = []
    monkeypatch.setattr(companion.subprocess, "run", lambda args, **kw: calls.append(args))
    with pytest.raises(urllib.error.HTTPError) as err:
        call(base + "/api/reveal", {})
    assert err.value.code == 409 and calls == []


def test_page_says_goodbye_once_it_holds_the_finished_reel(live):
    base, run, _, server = live
    assert server.done_shown is False
    json.loads(call(base + "/api/state")[1])
    assert server.done_shown is False  # fetching the state is not enough: the video must be loaded
    call(base + "/api/bye", {})
    assert server.done_shown is True


def test_questions_count_as_sent_once_the_run_has_moved_past_them(tmp_path):
    run, _ = make_live_run(tmp_path)
    (run / "decisions.json").write_text(json.dumps(samples.decisions(answered=True)))
    (run / "footage.json").write_text(json.dumps(samples.footage()))
    (run / "style.md").write_text("style")
    server = companion.make_server(run, tmp_path, port=0)
    assert server.finished is True  # an older run, answered in the chat or before the marker existed
    server.server_close()
