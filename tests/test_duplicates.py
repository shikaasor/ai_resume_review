"""Tests for skipping repeated resumes."""

import tempfile
import zipfile
from io import BytesIO

import docx
import pytest

import app_core
from duplicates import DuplicateFinder, text_fingerprint
from ocr import PageReader
from progress import RunProgress

RESUME = "Test Person A, Data Analyst. Phone 0800 000 0001. " + "Built SQL pipelines for clinics. " * 12


def _docx(text, author):
    buf = BytesIO()
    document = docx.Document()
    document.core_properties.author = author  # Same words, different bytes
    document.add_paragraph(text)
    document.save(buf)
    return buf.getvalue()


def _run(monkeypatch, files, score=lambda text, *_: {"text": text}):
    monkeypatch.setattr(app_core, "generate_review", score)
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files:
            zf.writestr(name, data)
    finder = DuplicateFinder()
    reviews = app_core.process_zip_file(
        buf, "", "OpenAI", "m", "", "", app_core.SCORECARDS["General"], PageReader([]), finder,
        RunProgress("", "", "", "", dir=tempfile.mkdtemp()))
    return [r["File"] for r in reviews], finder.skipped


def test_layout_case_and_punctuation_are_ignored():
    assert text_fingerprint(RESUME) == text_fingerprint(RESUME.upper().replace(". ", "\n • "))


@pytest.mark.parametrize("changed", [
    RESUME.replace("0001", "0002"),
    RESUME.replace("Person A", "Person B"),
    RESUME + "Added a new job.",
    " ".join(reversed(RESUME.split())),
])
def test_any_change_in_words_or_order_is_not_a_duplicate(changed):
    assert text_fingerprint(changed) != text_fingerprint(RESUME)


def test_short_text_is_never_matched():
    assert text_fingerprint("Scanned with CamScanner") is None


def test_copies_are_skipped_whatever_they_are_called(monkeypatch):
    first = _docx(RESUME, "one")
    scored, skipped = _run(monkeypatch, [
        ("cv.docx", first),
        ("exact copy.docx", first),
        ("renamed", _docx(RESUME, "two")),
        ("updated.docx", _docx(RESUME + "New job.", "one")),
    ])
    assert scored == ["cv.docx", "updated.docx"]
    assert skipped == [("exact copy.docx", "cv.docx"), ("renamed", "cv.docx")]


def test_copy_is_scored_when_the_first_one_failed(monkeypatch):
    replies = [None, {"ok": True}]
    data = _docx(RESUME, "one")
    scored, skipped = _run(
        monkeypatch, [("a.docx", data), ("b.docx", data)], lambda *_: replies.pop(0))
    assert scored == ["b.docx"] and skipped == []


def test_files_with_an_unread_page_are_not_matched_on_text(monkeypatch):
    monkeypatch.setattr(
        app_core, "extract_text_from_file", lambda *_: RESUME + app_core.UNREAD_PAGE)
    scored, skipped = _run(monkeypatch, [("a.pdf", b"1"), ("b.pdf", b"2")])
    assert scored == ["a.pdf", "b.pdf"] and skipped == []
