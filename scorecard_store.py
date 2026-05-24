"""
scorecard_store.py — JSON persistence layer for custom scorecards.

Provides:
  - derive_key(label)       : snake_case key derived from a metric label
  - assign_keys(metrics)    : attach deduplicated keys to a list of metric dicts
  - save_scorecard(...)     : write a scorecard to <dir>/<slug>.json
  - load_scorecards(...)    : read all valid *.json files from <dir>
  - delete_scorecard(...)   : remove <dir>/<slug>.json

This module is UI-free — no streamlit imports.
"""

from __future__ import annotations

import json
import os
import re
from typing import Dict, List

# ── Constants ────────────────────────────────────────────────────────────────

STORE_DIR: str = "scorecards"

# ── Key derivation ───────────────────────────────────────────────────────────


def derive_key(label: str) -> str:
    """Return a snake_case key derived from *label*.

    Rules (D-01):
      1. Lowercase the label.
      2. Replace every run of non-alphanumeric characters with a single ``_``.
      3. Strip leading and trailing underscores.

    Examples::

        derive_key("System Design")              -> "system_design"
        derive_key("Communication & Reporting")  -> "communication_reporting"
        derive_key("Problem.Solving")            -> "problem_solving"
    """
    lowered = label.lower()
    # Replace runs of non-alphanumeric chars with a single underscore
    keyed = re.sub(r"[^a-z0-9]+", "_", lowered)
    # Strip leading/trailing underscores
    keyed = keyed.strip("_")
    return keyed


# ── Key assignment + deduplication ───────────────────────────────────────────


def assign_keys(metrics: List[Dict]) -> List[Dict]:
    """Return *metrics* with a ``key`` field added to every entry.

    Keys are derived via :func:`derive_key` and deduplicated per D-03:
    the first occurrence keeps the bare key; subsequent duplicates receive
    ``_2``, ``_3``, … suffixes (counting starts at 2).

    The original dicts are not mutated — shallow copies are returned.
    """
    seen: Dict[str, int] = {}  # base_key -> next suffix counter
    result: List[Dict] = []

    for metric in metrics:
        base = derive_key(metric.get("label", ""))
        if base not in seen:
            seen[base] = 2  # next suffix to use if a duplicate appears
            key = base
        else:
            key = f"{base}_{seen[base]}"
            seen[base] += 1
        result.append({**metric, "key": key})

    return result


# ── Persistence helpers ───────────────────────────────────────────────────────


def _slug(name: str) -> str:
    """Return the filename slug for a scorecard *name* (no extension)."""
    return derive_key(name)


def _ensure_dir(directory: str) -> None:
    """Create *directory* if it does not already exist."""
    os.makedirs(directory, exist_ok=True)


# ── Public API ───────────────────────────────────────────────────────────────


def save_scorecard(
    name: str,
    metrics: List[Dict],
    dir: str = STORE_DIR,
) -> str:
    """Persist a scorecard to ``<dir>/<slug>.json`` and return the path.

    Applies metric defaults before writing:
      - ``description`` → metric label if blank / absent
      - ``weight``      → 1.0 if absent
      - ``max_score``   → 5 if absent

    Raises:
        ValueError: if *name* is empty/blank or *metrics* is empty.
    """
    if not name or not name.strip():
        raise ValueError("Scorecard name must not be empty.")
    if not metrics:
        raise ValueError("Scorecard must contain at least one metric.")

    _ensure_dir(dir)

    # Apply defaults and then assign canonical keys
    normalised: List[Dict] = []
    for m in metrics:
        entry = dict(m)
        label = entry.get("label", "")
        if not entry.get("description"):
            entry["description"] = label
        if "weight" not in entry or entry["weight"] is None:
            entry["weight"] = 1.0
        if "max_score" not in entry or entry["max_score"] is None:
            entry["max_score"] = 5
        normalised.append(entry)

    with_keys = assign_keys(normalised)

    # Build the canonical schema (FR-4 key order for readability)
    clean_metrics: List[Dict] = []
    for m in with_keys:
        clean_metrics.append({
            "key": m["key"],
            "label": m.get("label", ""),
            "description": m.get("description", ""),
            "weight": m.get("weight", 1.0),
            "max_score": m.get("max_score", 5),
        })

    payload = {"name": name, "metrics": clean_metrics}
    filename = f"{_slug(name)}.json"
    filepath = os.path.join(dir, filename)

    with open(filepath, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)

    return filepath


def load_scorecards(dir: str = STORE_DIR) -> List[Dict]:
    """Return all valid scorecards from ``<dir>/*.json``.

    Corrupt or unreadable JSON files are silently skipped (FR-4 graceful
    degradation). Creates *dir* if it does not exist.
    """
    _ensure_dir(dir)

    results: List[Dict] = []
    for filename in os.listdir(dir):
        if not filename.endswith(".json"):
            continue
        filepath = os.path.join(dir, filename)
        try:
            with open(filepath, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            results.append(data)
        except (json.JSONDecodeError, OSError):
            # Graceful degradation — skip invalid/unreadable files
            continue

    return results


def delete_scorecard(name: str, dir: str = STORE_DIR) -> None:
    """Remove the scorecard JSON file for *name* from ``<dir>``.

    No-ops silently if the file does not exist.
    """
    filename = f"{_slug(name)}.json"
    filepath = os.path.join(dir, filename)
    try:
        os.remove(filepath)
    except FileNotFoundError:
        pass
