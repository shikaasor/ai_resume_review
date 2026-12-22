"""
ocr.py — reads scanned pages and images as text.

Three engines can do the reading:
  - Surya   : local, through llama.cpp's llama-server (started on first use)
  - vision  : the selected AI model, through a callable the app supplies
  - Chandra : Datalab's cloud API

PageReader tries its engines in order, so one being unavailable does not lose
the candidate. This module is UI-free — no streamlit imports.
"""

from __future__ import annotations

import atexit
import base64
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from io import BytesIO
from typing import Callable, Dict, List, Optional, Tuple

import pypdfium2
import requests
from PIL import Image, ImageOps, ImageSequence

# A page with fewer characters than this may be a scan.
MIN_PAGE_CHARS = 100
# Share of a page that must be non-background before it is worth reading.
MIN_INK = 0.01
RENDER_DPI = 144
MAX_PIXELS = 2_000_000

SURYA_MODEL = "datalab-to/surya-ocr-2-gguf"
SURYA_PROMPT = "OCR this block image to HTML."
SURYA_MAX_TOKENS = 5000
SURYA_PAGE_SECONDS = 300
CHANDRA_API_URL = "https://www.datalab.to/api/v1/marker"

_pdfium_lock = threading.Lock()  # PDFium is not thread-safe.

Engine = Tuple[str, Callable[[bytes], str]]


class OcrUnavailable(Exception):
    """The engine cannot be used at all, so don't try it again in this run."""


# ── Images ────────────────────────────────────────────────────────────────────
def prepare_image(image: Image.Image) -> bytes:
    """Return PNG bytes, upright and small enough for every engine."""
    image = ImageOps.exif_transpose(image).convert("RGB")
    scale = min(1.0, (MAX_PIXELS / (image.width * image.height)) ** 0.5)
    # Surya works on a 28-pixel grid.
    size = tuple(max(28, round(side * scale / 28) * 28) for side in image.size)
    if size != image.size:
        image = image.resize(size, Image.Resampling.LANCZOS)
    buf = BytesIO()
    image.save(buf, "PNG")
    return buf.getvalue()


def load_images(file_bytes: bytes) -> List[Image.Image]:
    """Return every frame of an image file (TIFFs can hold several pages)."""
    with Image.open(BytesIO(file_bytes)) as image:
        return [frame.copy() for frame in ImageSequence.Iterator(image)]


def ink_share(image: Image.Image) -> float:
    """Share of pixels that clearly differ from the page's main shade."""
    histogram = image.convert("L").histogram()
    background = histogram.index(max(histogram))
    ink = sum(n for shade, n in enumerate(histogram) if abs(shade - background) > 60)
    return ink / sum(histogram)


def is_garbled(text: str) -> bool:
    """True if a PDF's text has lost its word breaks: "J o h n" or "JohnSmithLagos"."""
    words = re.findall(r"[^\W\d_]+", text)
    letters = sum(map(len, words))
    if letters < MIN_PAGE_CHARS:
        return False
    single = sum(len(word) == 1 for word in words) / len(words)
    return single > 0.4 or letters / len(words) > 10


def read_pdf(file_bytes: bytes) -> Tuple[List[str], Dict[int, Image.Image]]:
    """Return each page's text, and images of the pages that text doesn't cover.

    Those are pages that show content but have almost no text, or whose text is
    garbled. Checked per page: a typed cover letter in front of a scanned CV
    would otherwise pass as a file with enough text.
    """
    texts, images = [], {}
    with _pdfium_lock:
        pdf = pypdfium2.PdfDocument(file_bytes)
        try:
            for i, page in enumerate(pdf):
                # PDFium marks a hyphen at a line end with U+FFFE.
                text = page.get_textpage().get_text_range()
                text = text.replace("\r\n", "\n").replace("\ufffe", "-").strip()
                texts.append(text)
                if len(text) < MIN_PAGE_CHARS or is_garbled(text):
                    image = page.render(scale=RENDER_DPI / 72).to_pil()
                    if ink_share(image) >= MIN_INK:
                        images[i] = image
        finally:
            pdf.close()
    return texts, images


# ── Surya (local) ─────────────────────────────────────────────────────────────
_surya_lock = threading.Lock()
_surya_process: Optional[subprocess.Popen] = None


def _surya_url() -> str:
    return os.getenv("SURYA_URL", "http://127.0.0.1:8090").rstrip("/")


def _surya_ready() -> bool:
    try:
        return requests.get(f"{_surya_url()}/health", timeout=3).ok
    except requests.RequestException:
        return False


def surya_installed() -> bool:
    return bool(os.getenv("SURYA_URL") or shutil.which("llama-server"))


def stop_surya() -> None:
    """Stop the server if this process started it."""
    global _surya_process
    if _surya_process and _surya_process.poll() is None:
        _surya_process.terminate()
    _surya_process = None


def _ensure_surya() -> None:
    """Start llama-server with the Surya model unless one is already running."""
    global _surya_process
    with _surya_lock:
        if _surya_ready():
            return
        binary = shutil.which("llama-server")
        if os.getenv("SURYA_URL") or not binary:
            raise OcrUnavailable("no Surya server is running and llama-server was not found")
        if _surya_process is None or _surya_process.poll() is not None:
            port = _surya_url().rsplit(":", 1)[-1]
            log = open(os.path.join(tempfile.gettempdir(), "surya-server.log"), "w")
            _surya_process = subprocess.Popen(
                [binary, "-hf", SURYA_MODEL, "-ngl", "99", "--host", "127.0.0.1",
                 "--port", port, "--parallel", "1", "--ctx-size", "8192", "--jinja"],
                stdout=log,
                stderr=log,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            log.close()  # The server keeps its own handle.
            atexit.register(stop_surya)
        # The first ever start downloads the model (about 1.4 GB).
        for _ in range(600):
            if _surya_ready():
                return
            if _surya_process.poll() is not None:
                raise OcrUnavailable("llama-server could not start Surya")
            time.sleep(1)
        stop_surya()
        raise OcrUnavailable("Surya did not become ready in time")


def html_to_text(markup: str) -> str:
    """Flatten Surya's HTML output to plain lines."""
    text = re.sub(r"</t[dh]>\s*(?=<t[dh])", " | ", markup)
    text = re.sub(r"<br\s*/?>|</(?:p|div|li|h[1-6]|tr|ul|ol|table)>", "\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    lines = (line.strip(" |") for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def read_with_surya(png: bytes) -> str:
    try:
        return _ask_surya(png)
    except requests.ConnectionError:
        return _ask_surya(png)  # The server died mid-page: restart it and retry once.


def _ask_surya(png: bytes) -> str:
    _ensure_surya()
    image_url = "data:image/png;base64," + base64.b64encode(png).decode()
    output, finished = "", None
    deadline = time.monotonic() + SURYA_PAGE_SECONDS
    # Streamed so that a runaway page can be stopped early.
    with requests.post(
        f"{_surya_url()}/v1/chat/completions",
        json={
            "messages": [{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": image_url}},
                {"type": "text", "text": SURYA_PROMPT},
            ]}],
            "max_tokens": SURYA_MAX_TOKENS,
            "temperature": 0,
            "stream": True,
        },
        stream=True,
        timeout=120,
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith(b"data: {"):
                continue
            choice = json.loads(line[6:])["choices"][0]
            output += choice["delta"].get("content") or ""
            finished = choice.get("finish_reason") or finished
            if is_looping(output):
                raise RuntimeError("Surya began repeating itself")
            if time.monotonic() > deadline:
                raise RuntimeError("Surya took too long on this page")
    if finished != "stop":
        raise RuntimeError("Surya's output was cut off")
    return html_to_text(output)


def is_looping(text: str, window: int = 600, longest: int = 100) -> bool:
    """True if the last *window* characters are one short piece repeated."""
    tail = text[-window:]
    return len(tail) == window and any(
        tail[size:] == tail[:-size] for size in range(1, longest + 1)
    )


# ── Chandra (cloud) ───────────────────────────────────────────────────────────
def read_with_chandra(png: bytes, api_key: str) -> str:
    headers = {"X-Api-Key": api_key}
    files = {
        "file": ("page.png", png, "image/png"),
        "output_format": (None, "markdown"),
        "mode": (None, "accurate"),
    }
    try:
        response = requests.post(CHANDRA_API_URL, files=files, headers=headers, timeout=60)
        response.raise_for_status()
        check_url = response.json()["request_check_url"]
    except (requests.RequestException, KeyError, ValueError) as e:
        raise OcrUnavailable(f"Chandra did not accept the page: {e}") from e

    for _ in range(60):
        time.sleep(2)
        result = requests.get(check_url, headers=headers, timeout=30).json()
        if result["status"] == "complete":
            return result.get("markdown") or ""
        if result["status"] == "failed":
            raise RuntimeError(result.get("error") or "Chandra could not read the page")
    raise RuntimeError("Chandra timed out")


# ── Reader ────────────────────────────────────────────────────────────────────
_cache: Dict[Tuple[str, str], str] = {}


class PageReader:
    """Reads page images, falling back through *engines* in order."""

    def __init__(self, engines: List[Engine]):
        self.engines = list(engines)
        self.errors: List[str] = []

    def read(self, image: Image.Image) -> Optional[str]:
        """Return the page's text, or None if no engine could read it."""
        png = prepare_image(image)
        digest = hashlib.sha256(png).hexdigest()
        for name, engine in list(self.engines):
            if (name, digest) in _cache:
                return _cache[name, digest]
            try:
                text = engine(png).strip()
            except OcrUnavailable as e:
                self.engines = [item for item in self.engines if item[0] != name]
                self.errors.append(f"{name}: {e}")
                continue
            except Exception as e:
                self.errors.append(f"{name}: {e}")
                continue
            if text:
                _cache[name, digest] = text
                return text
        return None
