"""Generic conformance tests: every annotation in the CSVW metadata is recomputed
from the data and compared with the stated value.

These tests are generated from the metadata files themselves, so they run for
any number of datasets in ``metadata/``. A test is skipped when the data file
has not been supplied yet or when the metadata does not carry the annotation.
"""

import math
from collections import Counter

import pytest

from conftest import TABLES, TABLE_IDS, get_table
from csvw_profile import (
    duplicate_row_count,
    histogram,
    is_integer_text,
    quantile,
    sample_variance,
    tukey_outliers,
)

PCT_TOL = 1e-4 + 1e-9  # percentages are rounded to 4 decimals
FLOAT_TOL = 1e-6

COLUMN_CASES = [(t, c) for t in TABLES for c in t.columns]
COLUMN_IDS = [f"{t.title}::{c['titles']}" for t, c in COLUMN_CASES]
NUMERIC_CASES = [(t, c) for t, c in COLUMN_CASES if c.get("datatype") in ("integer", "decimal", "double", "number", "float")]
NUMERIC_IDS = [f"{t.title}::{c['titles']}" for t, c in NUMERIC_CASES]


def need(column, *keys):
    missing = [k for k in keys if k not in column]
    if missing:
        pytest.skip(f"metadata has no {', '.join(missing)} for {column['titles']!r}")


def numbers(table, column):
    return sorted(float(v) for v in table.present(column["titles"]))


# --------------------------------------------------------------------------- #
# Table structure
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("meta", TABLES, ids=TABLE_IDS)
class TestTableStructure:
    def test_header_matches_column_titles(self, meta):
        table = get_table(meta)
        assert table.header == [c["titles"] for c in meta.columns]

    def test_header_matches_source_headers(self, meta):
        table = get_table(meta)
        assert table.header == [c.get("source_header", c["titles"]) for c in meta.columns]

    def test_every_row_has_column_count_fields(self, meta):
        table = get_table(meta)
        bad = [i + 2 for i, r in enumerate(table.raw_rows) if len(r) != len(table.header)]
        assert bad == [], f"rows (1-based file lines, approx.) with wrong field count: {bad[:10]}"

    def test_row_count(self, meta):
        assert get_table(meta).n_rows == meta.table["row_count"]

    def test_column_count(self, meta):
        assert len(get_table(meta).header) == meta.table["column_count"] == len(meta.columns)

    def test_cell_count(self, meta):
        table = get_table(meta)
        assert table.n_rows * len(table.header) == meta.table["cell_count"]

    def test_missing_cells(self, meta):
        table = get_table(meta)
        missing = sum(v is None for row in table.cells for v in row)
        total = table.n_rows * len(table.header)
        assert missing == meta.table["missing_count"]
        assert total - missing == meta.table["non_missing_count"]
        assert 100 * missing / total == pytest.approx(meta.table["missing_percentage"], abs=PCT_TOL)
        assert 100 * (total - missing) / total == pytest.approx(meta.table["completeness_percentage"], abs=PCT_TOL)

    def test_duplicate_rows(self, meta):
        table = get_table(meta)
        dups = duplicate_row_count(table)
        assert dups == meta.table["duplicate_row_count"]
        assert 100 * dups / table.n_rows == pytest.approx(meta.table["duplicate_row_percentage"], abs=PCT_TOL)

    def test_file_is_strict_utf8(self, meta):
        table = get_table(meta)
        table.path.read_bytes().decode(meta.dialect.get("encoding", "utf-8"))

    def test_line_terminators(self, meta):
        """The dialect lists the line terminators; no other kind should occur.

        Note: CSVW dialects describe the normalised rendition (``table-1.csv``).
        If the supplied file is the original source this checks whether the
        dialect also holds for it.
        """
        terminators = meta.dialect.get("lineTerminators")
        if not terminators:
            pytest.skip("no lineTerminators in dialect")
        data = table_bytes_outside_quotes(get_table(meta).path.read_bytes())
        found = set()
        i = 0
        while i < len(data):
            if data[i:i + 2] == b"\r\n":
                found.add("\r\n")
                i += 2
                continue
            if data[i:i + 1] in (b"\n", b"\r"):
                found.add(data[i:i + 1].decode())
            i += 1
        assert found <= set(terminators), f"found {found!r}, dialect says {terminators!r}"


def table_bytes_outside_quotes(data: bytes) -> bytes:
    """Drop the content of quoted fields so embedded newlines are not counted."""
    out = bytearray()
    quoted = False
    for b in data:
        if b == 0x22:
            quoted = not quoted
            continue
        if not quoted:
            out.append(b)
    return bytes(out)


@pytest.mark.parametrize("meta", TABLES, ids=TABLE_IDS)
def test_table_group_totals(meta):
    group = meta.group
    tables = [t for t in TABLES if t.metadata_file == meta.metadata_file]
    if meta is not tables[0]:
        pytest.skip("checked once per table group")
    loaded = [get_table(t) for t in tables]
    rows = sum(t.n_rows for t in loaded)
    cells = sum(t.n_rows * len(t.header) for t in loaded)
    missing = sum(v is None for t in loaded for r in t.cells for v in r)
    assert group["table_count"] == len(tables)
    assert rows == group["total_rows"]
    assert cells == group["total_cells"]
    assert missing == group["missing_count"]
    assert cells - missing == group["non_missing_count"]
    assert 100 * missing / cells == pytest.approx(group["missing_percentage"], abs=PCT_TOL)
    assert 100 * (cells - missing) / cells == pytest.approx(group["completeness_percentage"], abs=PCT_TOL)


# --------------------------------------------------------------------------- #
# Per-column annotations
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("meta,column", COLUMN_CASES, ids=COLUMN_IDS)
class TestColumn:
    def test_completeness(self, meta, column):
        need(column, "missing_count", "non_missing_count")
        values = get_table(meta).values(column["titles"])
        missing = sum(v is None for v in values)
        assert missing == column["missing_count"]
        assert len(values) - missing == column["non_missing_count"]
        assert 100 * missing / len(values) == pytest.approx(column["missing_percentage"], abs=PCT_TOL)
        assert 100 * (len(values) - missing) / len(values) == pytest.approx(
            column["completeness_percentage"], abs=PCT_TOL
        )

    def test_unique_count_and_distinct_ratio(self, meta, column):
        need(column, "unique_count", "distinct_ratio")
        present = get_table(meta).present(column["titles"])
        unique = len(set(present))
        assert unique == column["unique_count"]
        assert unique / len(present) == pytest.approx(column["distinct_ratio"], rel=1e-9)

    def test_is_constant(self, meta, column):
        need(column, "is_constant")
        present = get_table(meta).present(column["titles"])
        assert (len(set(present)) == 1) == column["is_constant"]

    def test_datatype(self, meta, column):
        present = get_table(meta).present(column["titles"])
        all_int = all(is_integer_text(v) for v in present)
        if column["datatype"] == "integer":
            bad = [v for v in present if not is_integer_text(v)]
            assert bad == [], f"non-integer values: {bad[:10]}"
        elif column["datatype"] == "string":
            assert not all_int, "every value is an integer but the column is typed string"

    def test_string_lengths(self, meta, column):
        need(column, "min_length", "max_length")
        lengths = [len(v) for v in get_table(meta).present(column["titles"])]
        assert min(lengths) == column["min_length"]
        assert max(lengths) == column["max_length"]

    def test_modes(self, meta, column):
        need(column, "modes", "mode_count")
        counts = Counter(get_table(meta).present(column["titles"]))
        top = max(counts.values())
        assert top == column["mode_count"]
        if top == 1:
            assert column["modes"] == [], "no value repeats, so the mode list should be empty"
            return
        modes = sorted(v for v, c in counts.items() if c == top)
        if column.get("modes_truncated"):
            assert len(column["modes"]) == 20
            assert set(column["modes"]) <= set(modes)
        else:
            assert sorted(column["modes"]) == modes

    def test_frequency_counts(self, meta, column):
        need(column, "frequencies")
        present = get_table(meta).present(column["titles"])
        counts = Counter(present)
        wrong = {
            f["value"]: (f["count"], counts.get(f["value"], 0))
            for f in column["frequencies"]
            if counts.get(f["value"], 0) != f["count"]
        }
        assert wrong == {}, "value: (stated, actual)"
        for f in column["frequencies"]:
            assert f["count"] / len(present) == pytest.approx(f["proportion"], abs=1e-4 + 1e-12)

    def test_frequency_list_is_top_n(self, meta, column):
        need(column, "frequencies", "frequencies_truncated")
        counts = Counter(get_table(meta).present(column["titles"]))
        listed = [f["value"] for f in column["frequencies"]]
        stated = [f["count"] for f in column["frequencies"]]
        assert stated == sorted(stated, reverse=True), "frequencies not ordered by count"
        assert len(listed) == len(set(listed))
        if column["frequencies_truncated"]:
            assert len(listed) == column.get("frequency_limit", 20) < len(counts)
            unlisted = [c for v, c in counts.items() if v not in set(listed)]
            assert max(unlisted) <= min(stated)
        else:
            assert set(listed) == set(counts)

    def test_frequency_tie_order(self, meta, column):
        """Ties are listed in ascending text order and, when truncated, the
        lowest values of a tied group are the ones kept (observed convention)."""
        need(column, "frequencies")
        counts = Counter(get_table(meta).present(column["titles"]))
        expected = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[: len(column["frequencies"])]
        assert [(f["value"], f["count"]) for f in column["frequencies"]] == expected


@pytest.mark.parametrize("meta,column", NUMERIC_CASES, ids=NUMERIC_IDS)
class TestNumericColumn:
    def test_min_max_range(self, meta, column):
        need(column, "minimum", "maximum")
        xs = numbers(get_table(meta), column)
        assert xs[0] == column["minimum"]
        assert xs[-1] == column["maximum"]
        if "range_width" in column:
            assert xs[-1] - xs[0] == pytest.approx(column["range_width"], abs=FLOAT_TOL)

    def test_mean(self, meta, column):
        need(column, "mean")
        xs = numbers(get_table(meta), column)
        assert math.fsum(xs) / len(xs) == pytest.approx(column["mean"], abs=FLOAT_TOL)

    def test_median_and_quantiles(self, meta, column):
        need(column, "median")
        xs = numbers(get_table(meta), column)
        assert quantile(xs, 0.5) == pytest.approx(column["median"], abs=FLOAT_TOL)
        for key, q in column.get("quantiles", {}).items():
            p = int(key.lstrip("p")) / 100
            assert quantile(xs, p) == pytest.approx(q, abs=FLOAT_TOL), key

    def test_interquartile_range(self, meta, column):
        need(column, "interquartile_range")
        xs = numbers(get_table(meta), column)
        assert quantile(xs, 0.75) - quantile(xs, 0.25) == pytest.approx(column["interquartile_range"], abs=FLOAT_TOL)

    def test_variance_and_std(self, meta, column):
        need(column, "sample_variance", "sample_standard_deviation")
        xs = numbers(get_table(meta), column)
        var = sample_variance(xs)
        assert var == pytest.approx(column["sample_variance"], rel=1e-9)
        assert math.sqrt(var) == pytest.approx(column["sample_standard_deviation"], rel=1e-9)

    def test_histogram(self, meta, column):
        need(column, "histogram")
        xs = numbers(get_table(meta), column)
        actual = histogram(xs, bins=len(column["histogram"]))
        stated = column["histogram"]
        assert sum(b["count"] for b in stated) == len(xs)
        for (lo, hi, n), b in zip(actual, stated):
            assert lo == pytest.approx(b["lower"], abs=FLOAT_TOL)
            assert hi == pytest.approx(b["upper"], abs=FLOAT_TOL)
            assert n == b["count"], f"bin [{b['lower']}, {b['upper']})"

    def test_zero_and_negative_counts(self, meta, column):
        need(column, "zero_count", "negative_count")
        xs = numbers(get_table(meta), column)
        assert sum(x == 0 for x in xs) == column["zero_count"]
        assert sum(x < 0 for x in xs) == column["negative_count"]

    def test_tukey_outliers(self, meta, column):
        need(column, "tukey_outlier_count")
        assert tukey_outliers(numbers(get_table(meta), column)) == column["tukey_outlier_count"]
