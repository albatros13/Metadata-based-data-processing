"""Processing tests for "Student performance in Exams" (StudentsPerformance.csv).

These are the tasks a remote data user would write having seen only the
metadata: typed loading, filters, group-bys, derived columns and encodings.
Every expected number is derived from the metadata; the comment beside it
says from which annotation.
"""

import math
from collections import Counter

import pytest

from conftest import table_by_title

TITLE = "StudentsPerformance.csv"
SCORES = ["math score", "reading score", "writing score"]
CATEGORIES = {
    "gender": {"female": 518, "male": 482},
    "race/ethnicity": {"group A": 89, "group B": 190, "group C": 319, "group D": 262, "group E": 140},
    "parental level of education": {
        "some college": 226,
        "associate's degree": 222,
        "high school": 196,
        "some high school": 179,
        "bachelor's degree": 118,
        "master's degree": 59,
    },
    "lunch": {"standard": 645, "free/reduced": 355},
    "test preparation course": {"none": 642, "completed": 358},
}


@pytest.fixture(scope="module")
def students():
    meta, table = table_by_title(TITLE)
    rows = []
    for rec in table.records():
        row = dict(rec)
        for s in SCORES:
            row[s] = int(row[s])
        rows.append(row)
    return rows


def count(rows, pred):
    return sum(1 for r in rows if pred(r))


# --- loading ---------------------------------------------------------------


def test_loads_1000_complete_rows(students):
    assert len(students) == 1000  # row_count
    assert all(v is not None for r in students for v in r.values())  # missing_count 0


def test_columns_in_order(students):
    assert list(students[0]) == list(CATEGORIES) + SCORES  # tableSchema.columns


def test_scores_are_integers_between_0_and_100(students):
    for s in SCORES:
        assert all(isinstance(r[s], int) and 0 <= r[s] <= 100 for r in students)


def test_score_extremes(students):
    assert (min(r["math score"] for r in students), max(r["math score"] for r in students)) == (0, 100)
    assert (min(r["reading score"] for r in students), max(r["reading score"] for r in students)) == (17, 100)
    assert (min(r["writing score"] for r in students), max(r["writing score"] for r in students)) == (10, 100)


# --- categorical processing -----------------------------------------------


@pytest.mark.parametrize("column", list(CATEGORIES))
def test_group_counts(students, column):
    assert Counter(r[column] for r in students) == CATEGORIES[column]  # frequencies (not truncated)


def test_one_hot_encoding_width(students):
    encoded_width = sum(len({r[c] for r in students}) for c in CATEGORIES)
    assert encoded_width == 2 + 5 + 6 + 2 + 2  # unique_count per column


def test_categories_need_no_cleaning(students):
    # all values are already trimmed and their lengths match min/max_length
    for c in CATEGORIES:
        assert all(r[c] == r[c].strip() and r[c] != "" for r in students)


# --- filters derived from histograms (bins are [lower, upper)) -----------


def test_math_top_bin(students):
    assert count(students, lambda r: r["math score"] >= 90) == 58  # last histogram bin [90, 100]


def test_math_below_50(students):
    assert count(students, lambda r: r["math score"] < 50) == 2 + 2 + 10 + 26 + 95


def test_math_pass_rate_at_50(students):
    passed = count(students, lambda r: r["math score"] >= 50)
    assert passed == 865
    assert passed / len(students) == pytest.approx(0.865)


def test_reading_at_most_50(students):
    # reading bins of width 8.3 from 17: values <= 50 fall in the first four bins
    assert count(students, lambda r: r["reading score"] <= 50) == 4 + 7 + 22 + 64


def test_writing_91_and_over(students):
    assert count(students, lambda r: r["writing score"] >= 91) == 68  # last writing bin [91, 100]


def test_single_zero_in_math(students):
    zeros = [r for r in students if r["math score"] == 0]
    assert len(zeros) == 1  # zero_count
    assert sum(r[s] == 0 for r in students for s in ("reading score", "writing score")) == 0


def test_most_common_scores(students):
    assert Counter(r["math score"] for r in students).most_common(1) == [(65, 36)]
    assert Counter(r["reading score"] for r in students).most_common(1) == [(72, 34)]
    assert Counter(r["writing score"] for r in students).most_common(1) == [(74, 35)]


# --- aggregates -----------------------------------------------------------


def test_mean_scores(students):
    n = len(students)
    assert sum(r["math score"] for r in students) / n == pytest.approx(66.089)
    assert sum(r["reading score"] for r in students) / n == pytest.approx(69.169)
    assert sum(r["writing score"] for r in students) / n == pytest.approx(68.054)


def test_mean_of_average_score(students):
    avg = [sum(r[s] for s in SCORES) / 3 for r in students]
    assert sum(avg) / len(avg) == pytest.approx((66.089 + 69.169 + 68.054) / 3)
    assert all(0 <= a <= 100 for a in avg)


def test_total_score_sum(students):
    assert sum(r[s] for r in students for s in SCORES) == 66089 + 69169 + 68054


def test_score_standard_deviation(students):
    xs = [r["math score"] for r in students]
    m = sum(xs) / len(xs)
    assert math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) == pytest.approx(15.163080096009452)


def test_group_means_recombine_to_overall_mean(students):
    by_gender = {}
    for r in students:
        by_gender.setdefault(r["gender"], []).append(r["math score"])
    weighted = sum(sum(v) for v in by_gender.values()) / sum(len(v) for v in by_gender.values())
    assert weighted == pytest.approx(66.089)
    assert {g: len(v) for g, v in by_gender.items()} == {"female": 518, "male": 482}


def test_standardised_scores(students):
    xs = [r["math score"] for r in students]
    m, sd = 66.089, 15.163080096009452
    z = [(x - m) / sd for x in xs]
    assert sum(z) / len(z) == pytest.approx(0, abs=1e-9)
    assert min(z) == pytest.approx((0 - m) / sd)


def test_rows_are_unique_records(students):
    assert len({tuple(r.values()) for r in students}) == 1000  # duplicate_row_count 0


def test_rank_top_math_score(students):
    ranked = sorted(students, key=lambda r: r["math score"], reverse=True)
    assert ranked[0]["math score"] == 100
    assert ranked[-1]["math score"] == 0
