"""Tests for reading the model's reply."""

import json

import pytest

import app_core
from app_core import SCORECARDS, generate_review, parse_response

GENERAL = SCORECARDS["General"]


def _reply(**renamed):
    scores = {key for key, _ in GENERAL["score_fields"]}
    data = {key: 4 if key in scores else "text" for key in GENERAL["required_keys"]}
    for old, new in renamed.items():
        data[new] = data.pop(old)
    return json.dumps(data)


def _generate():
    return generate_review("resume", "", "OpenAI", "model", "key", "", GENERAL)


def test_misspelled_key_is_accepted():
    reply = _reply(years_depth_of_experience="years_depth_of_experiences")
    result = parse_response(reply, GENERAL)
    assert result["years_depth_of_experience"] == 4
    assert "years_depth_of_experiences" not in result


@pytest.mark.parametrize("name", list(SCORECARDS))
def test_no_scorecard_has_keys_close_enough_to_confuse(name):
    scorecard = SCORECARDS[name]
    for missing in scorecard["required_keys"]:
        data = {key: 3 for key in scorecard["required_keys"] if key != missing}
        assert parse_response(json.dumps(data), scorecard) is None


def test_unrelated_key_is_not_used_for_a_missing_score():
    reply = _reply(years_depth_of_experience="years_of_education")
    assert parse_response(reply, GENERAL) is None


@pytest.mark.parametrize("replies, calls, scored", [
    (["not json", _reply()], 2, True),
    (["not json", "still not json"], 2, False),
    ([_reply()], 1, True),
])
def test_unusable_reply_is_asked_for_once_more(monkeypatch, replies, calls, scored):
    made = []

    def call(*_, **__):
        made.append(1)
        return replies[len(made) - 1]

    monkeypatch.setattr(app_core, "call_llm", call)
    assert (_generate() is not None) == scored
    assert len(made) == calls
