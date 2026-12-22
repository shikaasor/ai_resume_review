"""Tests for scanned-page detection, engine fallback and ZIP reporting."""

import json
import struct
import zipfile
from io import BytesIO

import docx
import olefile
import pytest
from PIL import Image, ImageDraw

import app_core
import file_types
import ocr
from duplicates import DuplicateFinder
from file_types import detect_type
from ocr import OcrUnavailable, PageReader


@pytest.fixture(autouse=True)
def _clear_cache():
    ocr._cache.clear()


def _page(kind):
    image = Image.new("RGB", (850, 1100), "white")
    if kind == "scan":
        draw = ImageDraw.Draw(image)
        for y in range(100, 1000, 25):
            draw.rectangle((80, y, 760, y + 10), fill="black")
    return image


def _pdf(*kinds):
    buf = BytesIO()
    first, *rest = [_page(kind) for kind in kinds]
    first.save(buf, "PDF", save_all=True, append_images=rest)
    return buf.getvalue()


def _fail(_):
    raise RuntimeError("bad page")


def _gone(_):
    raise OcrUnavailable("offline")


def test_only_scanned_pages_are_selected():
    data = _pdf("scan", "blank", "scan")
    assert list(ocr.scanned_pdf_pages(data, ["", "", "typed text " * 20])) == [0]


def test_scanned_page_behind_typed_page_is_read_in_place(monkeypatch):
    class Page:
        def __init__(self, text): self.text = text
        def extract_text(self): return self.text

    class Reader:
        def __init__(self, _): self.pages = [Page("typed cover letter " * 20), Page("")]

    monkeypatch.setattr(app_core.pdf, "PdfReader", Reader)
    text = app_core.extract_text_from_file(
        _pdf("scan", "scan"), "cv.pdf", PageReader([("ok", lambda _: "SCANNED CV")])
    )
    assert text.startswith("typed cover letter") and text.endswith("SCANNED CV")


def test_falls_back_and_drops_unavailable_engine():
    calls = []
    def good(_):
        calls.append(1)
        return "text"
    reader = PageReader([("gone", _gone), ("bad", _fail), ("good", good)])
    assert reader.read(_page("scan")) == "text"
    assert [name for name, _ in reader.engines] == ["bad", "good"]
    assert reader.errors == ["gone: offline", "bad: bad page"]
    reader.read(_page("scan"))
    assert len(calls) == 1  # second read came from the cache


def test_unreadable_page_is_marked_and_fully_unreadable_file_is_rejected():
    reader = PageReader([("bad", _fail)])
    assert app_core._read_scans([_page("scan")], reader) == [app_core.UNREAD_PAGE]
    assert app_core.extract_text_from_file(_pdf("scan"), "cv.pdf", reader) is None


def test_docx_holding_only_a_picture_is_read():
    picture, buf = BytesIO(), BytesIO()
    _page("scan").save(picture, "PNG")
    document = docx.Document()
    document.add_picture(BytesIO(picture.getvalue()))
    document.save(buf)
    reader = PageReader([("ok", lambda _: "PICTURE TEXT")])
    assert "PICTURE TEXT" in app_core.extract_text_from_file(buf.getvalue(), "cv.docx", reader)


def test_multi_page_tiff_reads_every_page():
    buf = BytesIO()
    _page("scan").save(buf, "TIFF", save_all=True, append_images=[_page("blank")])
    assert len(ocr.load_images(buf.getvalue())) == 2


def test_prepared_image_fits_limits():
    png = ocr.prepare_image(Image.new("RGB", (4000, 6000)))
    size = Image.open(BytesIO(png)).size
    assert size[0] % 28 == size[1] % 28 == 0
    assert size[0] * size[1] < ocr.MAX_PIXELS * 1.05


def test_html_to_text():
    markup = "<p><b>A &amp; B</b><br/>\nc</p>\n<table><tr><td>x</td>\n<td>y</td></tr></table>"
    assert ocr.html_to_text(markup) == "A & B\nc\nx | y"
    assert ocr.html_to_text("<p>one\ntwo</p>") == "one\ntwo"


class _Stream:
    """Stands in for a streamed llama-server response."""

    def __init__(self, *chunks, finish="stop"):
        self.lines = [
            b"data: " + json.dumps({"choices": [{"delta": {"content": c}, "finish_reason": None}]}).encode()
            for c in chunks
        ] + [b"data: " + json.dumps({"choices": [{"delta": {}, "finish_reason": finish}]}).encode(), b"data: [DONE]"]

    def __enter__(self): return self
    def __exit__(self, *_): pass
    def raise_for_status(self): pass
    def iter_lines(self): return iter(self.lines)


def _surya_replies(monkeypatch, *replies):
    replies = list(replies)
    def post(*_, **__):
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply
    monkeypatch.setattr(ocr, "_ensure_surya", lambda: None)
    monkeypatch.setattr(ocr.requests, "post", post)


def test_surya_is_retried_once_after_a_crash(monkeypatch):
    _surya_replies(monkeypatch, ocr.requests.ConnectionError("reset"), _Stream("<p>o", "k</p>"))
    assert ocr.read_with_surya(b"png") == "ok"


@pytest.mark.parametrize("stream, message", [
    (_Stream(*["<td></td>"] * 100), "repeating"),
    (_Stream("<p>half a pa", finish="length"), "cut off"),
])
def test_bad_surya_output_is_rejected(monkeypatch, stream, message):
    _surya_replies(monkeypatch, stream)
    with pytest.raises(RuntimeError, match=message):
        ocr.read_with_surya(b"png")


def test_engine_order_follows_choice(monkeypatch):
    monkeypatch.setattr(app_core, "surya_installed", lambda: True)
    def names(*args):
        return [name for name, _ in app_core.build_page_reader(*args).engines]
    assert names(app_core.OCR_VISION, "OpenAI", "m", "key", "ck") == [
        app_core.OCR_VISION, app_core.OCR_SURYA, app_core.OCR_CHANDRA]
    assert names(app_core.OCR_VISION, "Groq", "m", "key") == [app_core.OCR_SURYA]


def _docx(text):
    buf = BytesIO()
    document = docx.Document()
    document.add_paragraph(text)
    document.save(buf)
    return buf.getvalue()


def _png():
    buf = BytesIO()
    _page("scan").save(buf, "PNG")
    return buf.getvalue()


@pytest.mark.parametrize("data, name, expected", [
    (_docx("x"), "Tila Document", "docx"),
    (_docx("x"), "cv.doc", "docx"),
    (_pdf("blank"), "cv", "pdf"),
    (_png(), "cv.pdf", "image"),
    (olefile.MAGIC + "WordDocument".encode("utf-16-le"), "cv", "doc"),
    (olefile.MAGIC + "Workbook".encode("utf-16-le"), "sheet.xls", "xls"),
    (b"hello", "No Extension", ""),
], ids=["docx-no-ext", "docx-as-doc", "pdf-no-ext", "png-as-pdf", "doc", "xls", "unknown"])
def test_type_comes_from_content(data, name, expected):
    assert detect_type(data, name) == expected


def test_doc_text_is_assembled_from_both_encodings(monkeypatch):
    first, second = "Name\rSQL\x07Power BI\x07\x07R\x07Python\x07\x07", "Zo\u00eb \u2013 \x13 HYPERLINK x \x14link\x15"
    main = bytearray(0x400)
    offsets = [(len(main) * 2) | 0x40000000]
    main += first.encode("cp1252")
    offsets.append(len(main))
    main += second.encode("utf-16-le")
    bounds = [0, len(first), len(first) + len(second)]
    pieces = struct.pack("<3I", *bounds) + b"".join(struct.pack("<HIH", 0, o, 0) for o in offsets)
    clx = b"\x01\x02\x00ab" + b"\x02" + struct.pack("<I", len(pieces)) + pieces
    struct.pack_into("<H", main, 0x0A, 0x0200)
    struct.pack_into("<II", main, 0x01A2, 0, len(clx))

    class Ole:
        def __init__(self, _): pass
        def __enter__(self): return self
        def __exit__(self, *_): pass
        def openstream(self, name):
            return BytesIO({"WordDocument": bytes(main), "1Table": clx}[name])

    monkeypatch.setattr(file_types.olefile, "OleFileIO", Ole)
    assert file_types.read_doc_text(b"") == "Name\nSQL | Power BI\nR | Python\nZo\u00eb \u2013 link"

    struct.pack_into("<H", main, 0x0A, 0x0300)
    with pytest.raises(ValueError, match="password"):
        file_types.read_doc_text(b"")


def test_zip_scores_unnamed_types_and_reports_the_rest(monkeypatch):
    warnings = []
    monkeypatch.setattr(app_core.st, "warning", warnings.append)
    monkeypatch.setattr(app_core, "generate_review", lambda text, *_: {"text": text})
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("Tila Document", _docx("resume text " * 20))
        zf.writestr("notes", b"x")
        zf.writestr("__MACOSX/._cv.pdf", b"x")
    result = app_core.process_zip_file(
        buf, "", "OpenAI", "m", "", "", app_core.SCORECARDS["General"], PageReader([]), DuplicateFinder())
    assert [r["File"] for r in result] == ["Tila Document"]
    assert "1 file(s) were not scored" in warnings[-1] and "notes" in warnings[-1]
