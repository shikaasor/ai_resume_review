"""
file_types.py — works out what a file really is, and reads old Word files.

People upload files with missing or wrong extensions, so the content decides.
Old .doc files are read directly rather than through Word: that works on any
machine and never opens an untrusted file in an application that runs macros.
This module is UI-free — no streamlit imports.
"""

from __future__ import annotations

import os
import re
import struct
import zipfile
from io import BytesIO

import olefile
from PIL import Image


def detect_type(file_bytes: bytes, filename: str) -> str:
    """Return "pdf", "docx", "doc", "zip", "image", or the name's own extension."""
    if b"%PDF-" in file_bytes[:1024]:
        return "pdf"
    if file_bytes.startswith(b"PK"):
        try:
            with zipfile.ZipFile(BytesIO(file_bytes)) as zf:
                names = zf.namelist()
        except zipfile.BadZipFile:
            names = []
        if "word/document.xml" in names:
            return "docx"
        if names and "[Content_Types].xml" not in names:
            return "zip"
    # The same container is used by old Excel and PowerPoint files.
    if file_bytes.startswith(olefile.MAGIC) and "WordDocument".encode("utf-16-le") in file_bytes:
        return "doc"
    try:
        with Image.open(BytesIO(file_bytes)):
            return "image"
    except Exception:
        return os.path.splitext(filename)[1].lower().lstrip(".")


def read_doc_text(file_bytes: bytes) -> str:
    """Return the text of a Word 97-2003 file, including headers and text boxes.

    Layout per Microsoft's [MS-DOC]: the header (FIB) points to a piece table,
    which lists where each run of text is stored and how it is encoded.
    """
    with olefile.OleFileIO(BytesIO(file_bytes)) as ole:
        main = ole.openstream("WordDocument").read()
        flags = struct.unpack_from("<H", main, 0x0A)[0]
        if flags & 0x0100:
            raise ValueError("the document is password-protected")
        table = ole.openstream("1Table" if flags & 0x0200 else "0Table").read()

    start, length = struct.unpack_from("<II", main, 0x01A2)
    clx = table[start:start + length]
    pos = 0
    while clx[pos] == 1:  # Skip formatting records in front of the piece table.
        pos += 3 + struct.unpack_from("<H", clx, pos + 1)[0]
    if clx[pos] != 2:
        raise ValueError("the document's text table is damaged")
    size = struct.unpack_from("<I", clx, pos + 1)[0]
    pieces = clx[pos + 5:pos + 5 + size]
    count = (size - 4) // 12
    bounds = struct.unpack_from(f"<{count + 1}I", pieces)

    text = ""
    for i in range(count):
        chars = bounds[i + 1] - bounds[i]
        offset = struct.unpack_from("<I", pieces, 4 * (count + 1) + 8 * i + 2)[0]
        if offset & 0x40000000:  # One byte per character
            offset = (offset & 0x3FFFFFFF) // 2
            text += main[offset:offset + chars].decode("cp1252", "replace")
        else:
            text += main[offset:offset + 2 * chars].decode("utf-16-le", "replace")
    return _clean_doc_text(text)


def _clean_doc_text(text: str) -> str:
    # Fields are stored as \x13 code \x14 result \x15: keep only the result.
    text = re.sub(r"\x13[^\x13\x14\x15]*\x14?", "", text).replace("\x15", "")
    # \x07 ends a table cell, and a second one ends the row.
    text = text.replace("\x07\x07", "\n").replace("\x07", " | ")
    text = re.sub(r"[\r\x0b\x0c]", "\n", text)
    text = text.replace("\x1e", "-").replace("\xa0", " ")
    text = re.sub(r"[\x00-\x08\x0e-\x1f]", "", text)
    lines = (line.strip(" |\t") for line in text.splitlines())
    return "\n".join(line for line in lines if line)
