"""
duplicates.py — spots the same resume uploaded more than once.

Two files are duplicates if they are byte-for-byte identical, or if they hold
the same words in the same order. File names, layout, punctuation and capitals
are ignored, so a Word file and its PDF export match, but an updated resume
does not. This module is UI-free — no streamlit imports.
"""

from __future__ import annotations

import hashlib
import re
from typing import Dict, List, Optional, Tuple

# Below this, matching text proves little (e.g. only a scanner app's footer).
MIN_WORDS = 50


def text_fingerprint(text: str) -> Optional[str]:
    """Return a hash of the text's word sequence, or None if it is too short."""
    words = re.findall(r"\w+", text.casefold())
    if len(words) < MIN_WORDS:
        return None
    # Joined without spaces: PDF and Word files break words differently.
    return hashlib.sha256("".join(words).encode()).hexdigest()


class DuplicateFinder:
    """Remembers scored files and records later copies in ``skipped``."""

    def __init__(self) -> None:
        self._seen: Dict[str, str] = {}  # fingerprint -> name of the scored file
        self.skipped: List[Tuple[str, str]] = []  # (copy, scored file)

    def is_duplicate(self, name: str, fingerprint: Optional[str]) -> bool:
        original = self._seen.get(fingerprint) if fingerprint else None
        if original is None:
            return False
        self.skipped.append((name, original))
        return True

    def add(self, name: str, *fingerprints: Optional[str]) -> None:
        """Remember a file. Call only once it is scored, so a copy can stand in for a failure."""
        for fingerprint in fingerprints:
            if fingerprint:
                self._seen.setdefault(fingerprint, name)


def file_fingerprint(file_bytes: bytes) -> str:
    return hashlib.sha256(file_bytes).hexdigest()
