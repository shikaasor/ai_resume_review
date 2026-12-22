"""Tests for weighted scoring and verdict-first ranking."""

from io import BytesIO

import pytest
from openpyxl import load_workbook

from app_core import SCORECARDS, generate_excel, overall_score, rank_reviews, verdict_rank

GENERAL = SCORECARDS["General"]


def _review(name, verdict, default=3, **scores):
    review = {key: default for key, _ in GENERAL["score_fields"]}
    review.update(scores, name_applicant=name, overall_assessment=f"{verdict}. Reason.")
    return review


def test_general_weights_cover_every_field_and_total_100():
    weights = GENERAL["score_weights"]
    assert set(weights) == {key for key, _ in GENERAL["score_fields"]}
    assert sum(weights.values()) == 100


@pytest.mark.parametrize("score, expected", [(1, 20.0), (3, 60.0), (5, 100.0)])
def test_uniform_scores_are_unaffected_by_weights(score, expected):
    assert overall_score(_review("A", "Recommend", score), GENERAL) == expected


def test_skills_count_more_than_completeness():
    skilled = _review("A", "Recommend", technical_functional_skills=5)
    tidy = _review("B", "Recommend", application_completeness=5)
    assert overall_score(skilled, GENERAL) == 70.0
    assert overall_score(tidy, GENERAL) == 62.0


def test_scorecard_without_weights_uses_plain_average():
    card = {"score_fields": [("a", "A"), ("b", "B")]}
    assert overall_score({"a": 5, "b": 2}, card) == 70.0


@pytest.mark.parametrize("text, rank", [
    ("Strongly Recommend. X", 0),
    ("Recommend - X", 1),
    ('"Consider": X', 2),
    ("**Do Not Recommend** X", 3),
    ("Something else", 2),
    ("", 2),
])
def test_verdict_rank(text, rank):
    assert verdict_rank({"overall_assessment": text}) == rank


def test_verdict_outranks_percentage_and_excel_keeps_the_order():
    reviews = [
        _review("rejected", "Do Not Recommend", 5),
        _review("rec_low", "Recommend", 3),
        _review("consider", "Consider", 4),
        _review("rec_high", "Recommend", 4),
        _review("strong", "Strongly Recommend", 4),
    ]
    ranked = rank_reviews(reviews, GENERAL)
    expected = ["strong", "rec_high", "rec_low", "consider", "rejected"]
    assert [r["name_applicant"] for r in ranked] == expected

    sheet = load_workbook(BytesIO(generate_excel(ranked, GENERAL))).active
    assert [row[0].value for row in sheet.iter_rows(min_row=2)] == expected
