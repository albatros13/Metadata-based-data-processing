"""Conceptual quality tests 1-10 for Students Performance (chatgpt-suggested-tests.md, section 2).

Each test runs a check from ``quality_checks`` and asserts the outcome that the
metadata predicts. Where the metadata cannot predict the outcome, the test is
marked ``exploratory``: it asserts only that the result is well formed and
agrees with what the metadata does state (group sizes, overall means). The
finding itself goes to ``reports/quality-students.{json,md}``.
"""

import unicodedata

import pytest

import quality_checks as qc
from conftest import table_by_title

TITLE = "StudentsPerformance.csv"
RESULTS = []


@pytest.fixture(scope="module")
def data():
    meta, table = table_by_title(TITLE)
    records = table.records()
    for r in records:
        for s in qc.SCORES:
            r[s] = int(r[s])
    raw = [
        {h: unicodedata.normalize("NFC", v) for h, v in zip(table.header, row)}
        for row in table.raw_rows
    ]
    return meta, records, raw


@pytest.fixture(scope="module", autouse=True)
def report():
    yield
    if RESULTS:
        qc.write_report("quality-students", RESULTS)


def keep(result):
    result.validate()
    RESULTS.append(result)
    return result


def domains(meta):
    """Recognised categories: the complete (untruncated) frequency lists in the metadata."""
    out = {}
    for c in qc.DEMOGRAPHICS:
        col = meta.column(c)
        assert not col["frequencies_truncated"]
        out[c] = {f["value"] for f in col["frequencies"]}
    return out


def sizes(meta, column):
    return {f["value"]: f["count"] for f in meta.column(column)["frequencies"]}


def assert_groups_match_metadata(meta, result, column):
    groups = result.details["groups"]
    assert {g: v["n"] for g, v in groups.items()} == sizes(meta, column)
    for s in qc.SCORES:
        n = sum(v["n"] for v in groups.values())
        weighted = sum(v["n"] * v[s]["mean"] for v in groups.values()) / n
        # group means are rounded to 3 decimals in the report
        assert weighted == pytest.approx(meta.column(s)["mean"], abs=1e-3)


def test_01_score_range(data):
    meta, records, raw = data
    r = keep(qc.s1_score_range(raw))
    # metadata: integer scores, minimum >= 0 and maximum <= 100 for all three
    for s in qc.SCORES:
        col = meta.column(s)
        assert col["datatype"] == "integer" and 0 <= col["minimum"] and col["maximum"] <= 100
    assert (r.status, r.affected) == (qc.PASSED, 0)


def test_02_categorical_domains(data):
    meta, records, raw = data
    r = keep(qc.s2_categories(records, raw, domains(meta)))
    # values compared after trimming are exactly the metadata categories; padding
    # (if any) is invisible to the metadata because lengths are measured after trimming
    assert r.details["invalid_cells"] == 0
    assert r.status in {qc.PASSED, qc.WARNING}


def test_03_missing_attributes(data):
    meta, records, raw = data
    r = keep(qc.s3_missing(records))
    # metadata: missing_count 0 for the table
    assert meta.table["missing_count"] == 0
    assert (r.status, r.affected) == (qc.PASSED, 0)
    assert set(r.details["missing_per_column"].values()) == {0}


def test_04_duplicate_records(data):
    meta, records, raw = data
    r = keep(qc.s4_duplicates(records))
    # metadata: duplicate_row_count 0; near duplicates are not predictable
    assert r.details["exact_duplicates"] == meta.table["duplicate_row_count"] == 0
    assert r.status in {qc.PASSED, qc.WARNING}


@pytest.mark.exploratory
def test_05_cross_subject_consistency(data):
    meta, records, raw = data
    r = keep(qc.s5_cross_subject(records))
    # mean pairwise differences follow from the metadata means
    for key, stats in r.details["difference_stats"].items():
        a, b = key.split(" - ")
        assert stats["mean"] == pytest.approx(meta.column(a)["mean"] - meta.column(b)["mean"], abs=1e-3)
    assert r.status in {qc.PASSED, qc.WARNING}


@pytest.mark.exploratory
def test_06_test_preparation(data):
    meta, records, raw = data
    r = keep(qc.s6_test_prep(records))
    assert_groups_match_metadata(meta, r, "test preparation course")
    assert "causal" in r.explanation
    assert r.status in {qc.PASSED, qc.WARNING}


@pytest.mark.exploratory
def test_07_parental_education(data):
    meta, records, raw = data
    r = keep(qc.s7_parental_education(records))
    assert_groups_match_metadata(meta, r, "parental level of education")
    # metadata: smallest category "master's degree" has 59 records >= 30
    assert r.details["small_groups"] == []
    assert r.status in {qc.PASSED, qc.WARNING}


@pytest.mark.exploratory
def test_08_lunch(data):
    meta, records, raw = data
    r = keep(qc.s8_lunch(records))
    assert_groups_match_metadata(meta, r, "lunch")
    assert "proxy" in r.explanation
    assert r.status in {qc.PASSED, qc.WARNING}


@pytest.mark.exploratory
def test_09_gender(data):
    meta, records, raw = data
    r = keep(qc.s9_gender(records))
    assert_groups_match_metadata(meta, r, "gender")
    assert r.details["direction"] in {"consistent across subjects", "subject-specific"}
    assert r.status in {qc.PASSED, qc.WARNING}


def test_10_sample_adequacy(data):
    meta, records, raw = data
    r = keep(qc.s10_sample_adequacy(records))
    n = meta.table["row_count"]
    race = sizes(meta, "race/ethnicity")
    # metadata: 5 race groups; those under half an even share (10%) -> only "group A" (8.9%)
    assert r.details["underrepresented_race_groups"] == sorted(g for g, c in race.items() if c / n < 0.5 / len(race))
    assert r.details["underrepresented_race_groups"] == ["group A"]
    # metadata: 2 genders x 2 lunch types x 6 education levels = 24 cells
    assert r.details["cells"] == 24
    # pigeonhole on metadata counts: "master's degree" (59) and "bachelor's degree" (118)
    # are each split over 4 gender x lunch cells, so each has a cell with <= 14 and <= 29 records
    assert r.details["smallest_cell"] <= 59 // 4
    assert r.details["small_cells"] >= 2
    assert r.status == qc.WARNING
