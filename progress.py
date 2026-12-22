"""
progress.py — keeps a long run safe: saves each result, retries, and stops early.

Results are appended to progress/<run>.jsonl as soon as they are scored. A run
is identified by its job description, model and scorecard, so changing any of
them starts afresh and scores from different setups are never mixed.

The files hold applicants' personal data. The folder is ignored by git.
This module is UI-free — no streamlit imports.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from typing import Callable, Dict, List, Optional

STORE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "progress")

# Waits long enough for per-minute limits and short connection drops.
RETRY_WAITS = (5, 20, 60)
# This many failed files in a row means the problem isn't the files.
MAX_FAILURES_IN_A_ROW = 3


class RunStopped(Exception):
    """Carrying on would only repeat the same failure for every file."""


# ── Saved results ─────────────────────────────────────────────────────────────
class RunProgress:
    """Saved results for one job description, model and scorecard."""

    def __init__(self, jd: str, provider: str, model: str, system_prompt: str, dir: str = STORE_DIR):
        setup = json.dumps([" ".join(jd.split()), provider, model, system_prompt])
        run_id = hashlib.sha256(setup.encode()).hexdigest()[:16]
        self.path = os.path.join(dir, f"{run_id}.jsonl")
        self.reused = 0
        self.stopped: Optional[str] = None  # Why the run ended early, if it did
        self._failures = 0
        self._saved: Dict[str, dict] = {}
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                for line in f:
                    try:
                        entry = json.loads(line)
                        self._saved[entry["file"]] = entry
                    except (ValueError, KeyError, TypeError):
                        continue  # A line cut short by a crash: that file is scored again.

    def get(self, file_print: str) -> Optional[dict]:
        """Return {"text": fingerprint, "review": ...} for a file scored earlier."""
        return self._saved.get(file_print)

    def save(self, file_print: str, text_print: Optional[str], review: Dict) -> None:
        entry = {"file": file_print, "text": text_print, "review": review}
        self._saved[file_print] = entry
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        # The leading newline keeps this entry whole if the last write was cut short.
        with open(self.path, "a", encoding="utf-8") as f:
            f.write("\n" + json.dumps(entry, ensure_ascii=False))

    def record_success(self) -> None:
        self._failures = 0

    def record_failure(self, error: Exception) -> None:
        """Count a failed file, raising RunStopped if the run can't usefully go on."""
        self._failures += 1
        if is_account_problem(error) or self._failures >= MAX_FAILURES_IN_A_ROW:
            raise RunStopped(short_error(error)) from error


def _saved_files(dir: str) -> List[str]:
    if not os.path.isdir(dir):
        return []
    return [os.path.join(dir, name) for name in os.listdir(dir) if name.endswith(".jsonl")]


def has_saved_results(dir: str = STORE_DIR) -> bool:
    return bool(_saved_files(dir))


def delete_saved_results(dir: str = STORE_DIR) -> None:
    for path in _saved_files(dir):
        os.remove(path)


# ── Errors and retries ────────────────────────────────────────────────────────
def _status(error: Exception) -> Optional[int]:
    """Return the HTTP status from any provider's exception, if it has one."""
    response = getattr(error, "response", None)
    for value in (
        getattr(error, "status_code", None),
        getattr(error, "code", None),
        getattr(response, "status_code", None),
    ):
        if isinstance(value, int):
            return value
    return None


def is_account_problem(error: Exception) -> bool:
    """True for a used-up quota or credit, a bad key or a missing model."""
    if _status(error) in (401, 402, 403, 404):
        return True
    return bool(re.search(
        r"insufficient_quota|credit balance|per ?day|limit: 0\b|api key not valid|api_key_invalid",
        str(error), re.IGNORECASE,
    ))


def is_temporary(error: Exception) -> bool:
    """True for errors that often clear by themselves."""
    if is_account_problem(error):
        return False
    status = _status(error)
    if status is not None:
        return status in (408, 409, 429) or status >= 500
    names = " ".join(cls.__name__ for cls in type(error).__mro__)
    return bool(re.search(r"Timeout|Connect|Network|Protocol", names))


def short_error(error: Exception) -> str:
    text = " ".join(str(error).split()) or type(error).__name__
    return text if len(text) <= 300 else text[:300] + "…"


def call_with_retries(call: Callable[[], str], wait: Callable[[int], None] = time.sleep) -> str:
    """Run *call*, waiting and retrying after temporary errors."""
    for seconds in RETRY_WAITS:
        try:
            return call()
        except Exception as error:
            if not is_temporary(error):
                raise
            wait(seconds)
    return call()
