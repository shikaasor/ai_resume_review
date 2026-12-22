"""Tests for saving, resuming, retrying and stopping a run."""

import zipfile
from io import BytesIO

import docx
import pytest

import app_core
import progress as progress_module
from duplicates import DuplicateFinder
from ocr import PageReader
from progress import (
    RunProgress, call_with_retries, delete_saved_results, has_saved_results,
    is_account_problem, is_temporary,
)


class ApiError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status_code = status


class ConnectTimeout(Exception):
    pass


GEMINI_DAILY = ApiError("You exceeded your current quota. GenerateRequestsPerDayPerProjectPerModel", 429)
GEMINI_MINUTE = ApiError("You exceeded your current quota. GenerateRequestsPerMinutePerProject limit: 10", 429)
OPENAI_QUOTA = ApiError("You exceeded your current quota. 'code': 'insufficient_quota'", 429)
CLAUDE_CREDIT = ApiError("Your credit balance is too low to access the Anthropic API.", 400)


@pytest.fixture(autouse=True)
def _no_waiting(monkeypatch):
    monkeypatch.setattr(app_core, "_show_wait", lambda _: None)


def _zip(count):
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for n in range(count):
            document, data = docx.Document(), BytesIO()
            document.add_paragraph(f"Candidate number {n}. " + "Relevant work. " * 30)
            document.save(data)
            zf.writestr(f"cv{n}.docx", data.getvalue())
    return buf


def _run(monkeypatch, tmp_path, archive, reply, jd="JD", model="m"):
    calls = []
    def generate(text, *_):
        calls.append(text)
        return reply(len(calls), text)
    monkeypatch.setattr(app_core, "generate_review", generate)
    progress = RunProgress(jd, "OpenAI", model, "prompt", dir=str(tmp_path))
    reviews = app_core.process_zip_file(
        archive, jd, "OpenAI", model, "", "", app_core.SCORECARDS["General"],
        PageReader([]), DuplicateFinder(), progress)
    return [r["File"] for r in reviews], len(calls), progress


def _ok(_, text):
    return {"name_applicant": text[:20]}


def test_run_stops_on_quota_and_resumes_where_it_left_off(monkeypatch, tmp_path):
    archive = _zip(5)
    def quota_after_two(n, text):
        if n > 2:
            raise GEMINI_DAILY
        return _ok(n, text)

    files, calls, progress = _run(monkeypatch, tmp_path, archive, quota_after_two)
    assert files == ["cv0.docx", "cv1.docx"] and calls == 3
    assert "PerDay" in progress.stopped

    files, calls, progress = _run(monkeypatch, tmp_path, archive, _ok)
    assert files == [f"cv{n}.docx" for n in range(5)]
    assert calls == 3 and progress.reused == 2 and progress.stopped is None


def test_one_bad_file_does_not_stop_the_run_but_three_in_a_row_do(monkeypatch, tmp_path):
    def one_bad(n, text):
        if n == 2:
            raise ApiError("bad request", 400)
        return _ok(n, text)
    files, _, progress = _run(monkeypatch, tmp_path, _zip(4), one_bad)
    assert files == ["cv0.docx", "cv2.docx", "cv3.docx"] and progress.stopped is None

    def always_bad(*_):
        raise ApiError("server error", 500)
    files, calls, progress = _run(monkeypatch, tmp_path, _zip(6), always_bad, jd="other")
    assert files == [] and calls == 3 and progress.stopped == "server error"


@pytest.mark.parametrize("change", [{"jd": "Another JD"}, {"model": "m2"}])
def test_a_different_setup_starts_fresh(monkeypatch, tmp_path, change):
    archive = _zip(2)
    _run(monkeypatch, tmp_path, archive, _ok)
    assert _run(monkeypatch, tmp_path, archive, _ok, **change)[1] == 2
    assert _run(monkeypatch, tmp_path, archive, _ok, jd=" JD\n")[1] == 0  # Spacing is ignored


def test_result_with_an_unread_page_is_not_saved(monkeypatch, tmp_path):
    monkeypatch.setattr(app_core, "extract_text_from_file", lambda *_: "CV " + app_core.UNREAD_PAGE)
    archive = _zip(1)
    assert _run(monkeypatch, tmp_path, archive, _ok)[0] == ["cv0.docx"]
    assert _run(monkeypatch, tmp_path, archive, _ok)[1] == 1


def test_cut_off_save_loses_only_that_entry(tmp_path):
    first = RunProgress("", "", "", "", dir=str(tmp_path))
    first.save("a", None, {"n": "Zoë"})
    with open(first.path, "a", encoding="utf-8") as f:
        f.write('\n{"file": "b", "rev')
    first.save("c", "t", {"n": 3})
    again = RunProgress("", "", "", "", dir=str(tmp_path))
    assert again.get("a")["review"] == {"n": "Zoë"}
    assert again.get("b") is None and again.get("c")["text"] == "t"


def test_saved_results_can_be_deleted(tmp_path):
    folder = str(tmp_path)
    assert not has_saved_results(folder)
    RunProgress("", "", "", "", dir=folder).save("a", None, {})
    assert has_saved_results(folder)
    delete_saved_results(folder)
    assert not has_saved_results(folder)


@pytest.mark.parametrize("error, account, temporary", [
    (GEMINI_DAILY, True, False),
    (GEMINI_MINUTE, False, True),
    (OPENAI_QUOTA, True, False),
    (CLAUDE_CREDIT, True, False),
    (ApiError("limit: 0, model: gemini-4-neon", 429), True, False),
    (ApiError("invalid key", 401), True, False),
    (ApiError("overloaded", 529), False, True),
    (ApiError("bad request", 400), False, False),
    (ConnectTimeout("timed out"), False, True),
    (ValueError("bug"), False, False),
])
def test_error_kinds(error, account, temporary):
    assert (is_account_problem(error), is_temporary(error)) == (account, temporary)


def test_retries_wait_then_succeed_or_give_up():
    waits, replies = [], [ApiError("busy", 503), ConnectTimeout("x"), "ok"]
    def call():
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply
    assert call_with_retries(call, waits.append) == "ok"
    assert waits == list(progress_module.RETRY_WAITS[:2])

    def down():
        raise ConnectTimeout("offline")
    waits.clear()
    with pytest.raises(ConnectTimeout):
        call_with_retries(down, waits.append)
    assert waits == list(progress_module.RETRY_WAITS)
