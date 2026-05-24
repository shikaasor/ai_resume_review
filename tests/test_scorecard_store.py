"""
Tests for scorecard_store.py persistence + key-derivation contract.

Uses tmp_path fixture so tests never touch the real scorecards/ directory.
"""

import json
import os
import pytest

from scorecard_store import (
    derive_key,
    assign_keys,
    save_scorecard,
    load_scorecards,
    delete_scorecard,
    STORE_DIR,
)


# ── derive_key ──────────────────────────────────────────────────────────────


def test_derive_key_simple():
    """Two-word title produces snake_case."""
    assert derive_key("System Design") == "system_design"


def test_derive_key_punctuation():
    """Ampersand and space collapse to a single underscore."""
    assert derive_key("Communication & Reporting") == "communication_reporting"


def test_derive_key_mixed_case_and_dots():
    """Mixed case with dots is lowercased and dots become underscores."""
    assert derive_key("Problem.Solving") == "problem_solving"


def test_derive_key_leading_trailing_stripped():
    """Leading/trailing non-alphanumeric chars are stripped from the result."""
    result = derive_key("  Technical Skills  ")
    assert result == "technical_skills"
    assert not result.startswith("_")
    assert not result.endswith("_")


def test_derive_key_multiple_non_alphanumeric_collapse():
    """Multiple consecutive non-alphanumeric chars collapse to one underscore."""
    assert derive_key("A -- B") == "a_b"


# ── assign_keys ─────────────────────────────────────────────────────────────


def test_assign_keys_no_duplicates():
    """Unique labels yield unique keys with no suffix."""
    metrics = [
        {"label": "Communication"},
        {"label": "Leadership"},
    ]
    result = assign_keys(metrics)
    keys = [m["key"] for m in result]
    assert keys == ["communication", "leadership"]


def test_assign_keys_dedup_two():
    """Two metrics with the same label get _2 suffix on the second."""
    metrics = [
        {"label": "Communication"},
        {"label": "Communication"},
    ]
    result = assign_keys(metrics)
    keys = [m["key"] for m in result]
    assert keys == ["communication", "communication_2"]


def test_assign_keys_dedup_three():
    """Three metrics with the same label get _2 and _3 suffixes."""
    metrics = [
        {"label": "Communication"},
        {"label": "Communication"},
        {"label": "Communication"},
    ]
    result = assign_keys(metrics)
    keys = [m["key"] for m in result]
    assert keys == ["communication", "communication_2", "communication_3"]


# ── save_scorecard ───────────────────────────────────────────────────────────


def test_save_creates_file(tmp_path):
    """save_scorecard writes a JSON file and returns its path."""
    metrics = [{"label": "System Design", "description": "Design skill", "weight": 1.5, "max_score": 5}]
    path = save_scorecard("Senior Engineer", metrics, dir=str(tmp_path))
    assert os.path.isfile(path)


def test_save_json_schema(tmp_path):
    """Saved JSON has top-level 'name' and 'metrics' array with required keys."""
    metrics = [{"label": "System Design", "description": "Design skill", "weight": 1.5, "max_score": 5}]
    path = save_scorecard("Senior Engineer", metrics, dir=str(tmp_path))
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data["name"] == "Senior Engineer"
    assert isinstance(data["metrics"], list)
    assert len(data["metrics"]) == 1
    m = data["metrics"][0]
    assert "key" in m
    assert "label" in m
    assert "description" in m
    assert "weight" in m
    assert "max_score" in m


def test_save_applies_defaults(tmp_path):
    """Missing description defaults to label, weight to 1.0, max_score to 5."""
    metrics = [{"label": "Communication"}]  # no description, weight, or max_score
    path = save_scorecard("Test Card", metrics, dir=str(tmp_path))
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    m = data["metrics"][0]
    assert m["description"] == "Communication"
    assert m["weight"] == 1.0
    assert m["max_score"] == 5


def test_save_creates_directory_if_absent(tmp_path):
    """save_scorecard creates the store directory if it does not exist."""
    new_dir = os.path.join(str(tmp_path), "new_store")
    assert not os.path.isdir(new_dir)
    metrics = [{"label": "Adaptability"}]
    save_scorecard("My Card", metrics, dir=new_dir)
    assert os.path.isdir(new_dir)


def test_save_json_is_pretty_printed(tmp_path):
    """Saved JSON must be pretty-printed (newlines + 2-space indent)."""
    metrics = [{"label": "Leadership"}]
    path = save_scorecard("Leaders", metrics, dir=str(tmp_path))
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read()
    assert "\n" in raw
    assert "  " in raw  # 2-space indentation


# ── load_scorecards ──────────────────────────────────────────────────────────


def test_load_after_save_round_trip(tmp_path):
    """load_scorecards returns saved scorecard; round-trip preserves all fields."""
    metrics = [
        {
            "label": "System Design",
            "description": "Evaluate distributed systems knowledge.",
            "weight": 1.5,
            "max_score": 5,
        }
    ]
    save_scorecard("Senior Engineer", metrics, dir=str(tmp_path))

    loaded = load_scorecards(dir=str(tmp_path))
    assert len(loaded) == 1
    sc = loaded[0]
    assert sc["name"] == "Senior Engineer"
    m = sc["metrics"][0]
    assert m["label"] == "System Design"
    assert m["description"] == "Evaluate distributed systems knowledge."
    assert m["weight"] == 1.5
    assert m["max_score"] == 5
    assert m["key"] == "system_design"


def test_load_empty_directory(tmp_path):
    """load_scorecards on an empty directory returns an empty list."""
    result = load_scorecards(dir=str(tmp_path))
    assert result == []


def test_load_creates_directory_if_absent(tmp_path):
    """load_scorecards creates the store directory if it does not exist."""
    new_dir = os.path.join(str(tmp_path), "missing_store")
    result = load_scorecards(dir=new_dir)
    assert result == []
    assert os.path.isdir(new_dir)


# ── delete_scorecard ─────────────────────────────────────────────────────────


def test_delete_removes_file(tmp_path):
    """delete_scorecard removes the JSON file from disk."""
    metrics = [{"label": "Communication"}]
    save_scorecard("To Delete", metrics, dir=str(tmp_path))
    files_before = list(tmp_path.iterdir())
    assert len(files_before) == 1

    delete_scorecard("To Delete", dir=str(tmp_path))
    files_after = list(tmp_path.iterdir())
    assert len(files_after) == 0


def test_delete_then_load_excludes_it(tmp_path):
    """After deletion, load_scorecards does not include the deleted scorecard."""
    metrics = [{"label": "Communication"}]
    save_scorecard("Gone Card", metrics, dir=str(tmp_path))
    delete_scorecard("Gone Card", dir=str(tmp_path))
    loaded = load_scorecards(dir=str(tmp_path))
    assert not any(sc["name"] == "Gone Card" for sc in loaded)


# ── corrupt file handling ────────────────────────────────────────────────────


def test_load_skips_corrupt_json(tmp_path):
    """Corrupt JSON files are silently skipped; valid files still load."""
    # Write a corrupt file
    corrupt_path = os.path.join(str(tmp_path), "bad.json")
    with open(corrupt_path, "w", encoding="utf-8") as f:
        f.write("{ this is not valid json !!!")

    # Write a valid scorecard alongside it
    metrics = [{"label": "Reliability"}]
    save_scorecard("Good Card", metrics, dir=str(tmp_path))

    # load_scorecards should not raise and must return the valid one
    loaded = load_scorecards(dir=str(tmp_path))
    assert len(loaded) == 1
    assert loaded[0]["name"] == "Good Card"


# ── validation ───────────────────────────────────────────────────────────────


def test_save_rejects_empty_name(tmp_path):
    """save_scorecard raises ValueError if name is empty or blank."""
    with pytest.raises(ValueError):
        save_scorecard("", [{"label": "Metric"}], dir=str(tmp_path))


def test_save_rejects_empty_metrics(tmp_path):
    """save_scorecard raises ValueError if metrics list is empty."""
    with pytest.raises(ValueError):
        save_scorecard("My Card", [], dir=str(tmp_path))
