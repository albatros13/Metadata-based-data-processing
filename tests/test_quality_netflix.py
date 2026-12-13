"""Conceptual quality tests 1-10 for Netflix (chatgpt-suggested-tests.md, section 1).

Each test runs a check from ``quality_checks`` and asserts the outcome that the
metadata predicts. Where the metadata cannot predict the outcome, the test is
marked ``exploratory``: it asserts only that the result is well formed and
agrees with what the metadata does state. The finding itself goes to
``reports/quality-netflix.{json,md}``.
"""

import pytest

import quality_checks as qc
from conftest import table_by_title

TITLE = "netflix_titles.csv"
RESULTS = []


@pytest.fixture(scope="module")
def data():
    meta, table = table_by_title(TITLE)
    return meta, table.records()


@pytest.fixture(scope="module", autouse=True)
def report():
    yield
    if RESULTS:
        qc.write_report("quality-netflix", RESULTS)


def run(check, rows):
    result = check(rows)
    result.validate()
    RESULTS.append(result)
    return result


def test_01_unique_identifiers(data):
    meta, rows = data
    r = run(qc.n1_unique_ids, rows)
    col = meta.column("show_id")
    # metadata: show_id missing_count 0, unique_count == row_count
    assert col["missing_count"] == 0 and col["unique_count"] == meta.table["row_count"]
    assert (r.status, r.affected) == (qc.PASSED, 0)


def test_02_valid_content_types(data):
    meta, rows = data
    r = run(qc.n2_types, rows)
    # metadata: complete frequency list of type is exactly {Movie, TV Show}, no missing
    freq = {f["value"] for f in meta.column("type")["frequencies"]}
    assert freq == qc.NETFLIX_TYPES and not meta.column("type")["frequencies_truncated"]
    assert (r.status, r.affected) == (qc.PASSED, 0)


def test_03_duration_consistency(data):
    meta, rows = data
    r = run(qc.n3_duration, rows)
    # metadata: duration missing_count 3 -> at least 3 records cannot be verified
    assert r.details["missing"] == meta.column("duration")["missing_count"] == 3
    assert r.status == qc.FAILED
    assert r.affected >= 3


def test_04_plausible_release_years(data):
    meta, rows = data
    r = run(qc.n4_release_year, rows)
    col = meta.column("release_year")
    # metadata: integer column, minimum 1925, maximum 2021 -> no invalid years
    assert qc.EARLIEST_PLAUSIBLE_YEAR <= col["minimum"] and col["maximum"] <= qc.OBSERVATION_END_YEAR
    assert r.details["invalid"] == 0
    # metadata: Tukey fences from p25/p75 and tukey_outlier_count
    q1, q3 = col["quantiles"]["p25"], col["quantiles"]["p75"]
    assert r.details["tukey_fences"] == [q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)]
    assert r.details["suspicious_old_or_new"] == col["tukey_outlier_count"]
    assert r.status == qc.WARNING and r.affected == col["tukey_outlier_count"]


@pytest.mark.exploratory
def test_05_addition_chronology(data):
    meta, rows = data
    r = run(qc.n5_chronology, rows)
    # metadata: date_added missing_count 10; the chronology itself is not in the metadata
    assert r.details["unchecked_missing_date"] == meta.column("date_added")["missing_count"]
    assert r.status in {qc.PASSED, qc.WARNING}


@pytest.mark.inferred
def test_05b_date_added_format_covers_all_dates(data):
    """The date format was inferred from sample values; every present date should parse."""
    meta, rows = data
    r = qc.n5_chronology(rows)
    assert r.details["unchecked"] == meta.column("date_added")["missing_count"]


def test_06_valid_maturity_ratings(data):
    meta, rows = data
    r = run(qc.n6_ratings, rows)
    col = meta.column("rating")
    # metadata: complete (untruncated) frequency list of rating
    assert not col["frequencies_truncated"]
    unknown = {f["value"]: f["count"] for f in col["frequencies"] if f["value"] not in qc.RECOGNISED_RATINGS}
    assert r.details["unknown_values"] == sorted(unknown)  # "66 min", "74 min", "84 min"
    assert r.affected == sum(unknown.values()) == 3
    assert r.details["duration_like"] == 3
    assert r.details["missing"] == col["missing_count"] == 4
    assert r.status == qc.FAILED


@pytest.mark.exploratory
def test_07_genre_completeness(data):
    meta, rows = data
    r = run(qc.n7_genres, rows)
    # metadata: listed_in missing_count 0; label-level quality is not in the metadata
    assert r.details["missing"] == meta.column("listed_in")["missing_count"] == 0
    assert r.details["distinct_labels"] > 0


@pytest.mark.exploratory
def test_08_country_consistency(data):
    meta, rows = data
    r = run(qc.n8_countries, rows)
    # metadata: country missing_count 831; multi-country cells exist (e.g. "United States, Canada")
    assert r.details["missing"] == meta.column("country")["missing_count"] == 831
    assert r.status in {qc.PASSED, qc.WARNING}


def test_09_duplicate_content(data):
    meta, rows = data
    r = run(qc.n9_duplicates, rows)
    title = meta.column("title")
    # metadata: unique_count 8806 of 8807, mode "Consequences" x2 -> at least one shared title
    assert title["unique_count"] == meta.table["row_count"] - 1
    assert r.details["shared_title_groups"] >= 1
    assert qc.norm_title(title["modes"][0]) in r.details["shared_titles"]
    assert r.status in {qc.WARNING, qc.FAILED}


@pytest.mark.exploratory
def test_10_metadata_coherence(data):
    meta, rows = data
    r = run(qc.n10_coherence, rows)
    assert r.kind == "semantic"
    assert r.status in {qc.PASSED, qc.WARNING}  # never a hard failure: human review only
