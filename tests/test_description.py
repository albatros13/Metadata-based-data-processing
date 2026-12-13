"""Tests for the claims made in the free-text ``dc:description`` of each dataset.

The description is what a human data user reads first, so each sentence that
states a fact is parsed and checked against the data.
"""

import math
import re
from collections import Counter

import pytest

from conftest import TABLES, TABLE_IDS, get_table
from csvw_profile import is_integer_text


def num(text: str) -> float:
    return float(text.replace(",", ""))


def description(meta) -> str:
    return meta.group["dc:description"]


def per_table_paragraph(meta) -> str:
    m = re.search(rf"Table “{re.escape(meta.title)}”.*?(?=\n\n|$)", description(meta), re.S)
    if not m:
        pytest.skip("description has no paragraph for this table")
    return m.group(0)


@pytest.mark.parametrize("meta", TABLES, ids=TABLE_IDS)
class TestDescription:
    def test_record_total(self, meta):
        m = re.search(r"contains (\d+) tables? and ([\d,]+) records", description(meta))
        assert m, "record total sentence not found"
        assert int(m.group(1)) == len([t for t in TABLES if t.metadata_file == meta.metadata_file])
        assert get_table(meta).n_rows == num(m.group(2))

    def test_rows_and_columns(self, meta):
        m = re.search(r"has ([\d,]+) rows and ([\d,]+) columns", per_table_paragraph(meta))
        table = get_table(meta)
        assert table.n_rows == num(m.group(1))
        assert len(table.header) == num(m.group(2))

    def test_listed_columns_are_leading_headers(self, meta):
        m = re.search(r"The columns include (.+?)(?:, and others| and others)?\.\s", per_table_paragraph(meta))
        assert m
        listed = [c.strip() for c in m.group(1).split(", ")]
        header = get_table(meta).header
        assert header[: len(listed)] == listed

    def test_inferred_type_counts(self, meta):
        para = per_table_paragraph(meta)
        table = get_table(meta)
        int_cols = sum(
            all(is_integer_text(v) for v in table.present(h)) and len(table.present(h)) > 0 for h in table.header
        )
        m_int = re.search(r"(\d+) integer columns?", para)
        m_txt = re.search(r"(\d+) text columns?", para)
        if m_int:
            assert int_cols == int(m_int.group(1))
        if m_txt:
            assert len(table.header) - int_cols == int(m_txt.group(1))

    def test_completeness_sentence(self, meta):
        m = re.search(r"Completeness: ([\d,]+) of ([\d,]+) cells are missing \(([\d.]+)%\)", description(meta))
        assert m
        table = get_table(meta)
        missing = sum(v is None for r in table.cells for v in r)
        cells = table.n_rows * len(table.header)
        assert missing == num(m.group(1))
        assert cells == num(m.group(2))
        assert round(100 * missing / cells, 2) == pytest.approx(num(m.group(3)))

    def test_columns_with_missing_values(self, meta):
        m = re.search(r"Missing values occur in (\d+) of (\d+) columns", description(meta))
        table = get_table(meta)
        with_missing = [h for h in table.header if any(v is None for v in table.values(h))]
        if not m:
            assert "No missing values were found" in description(meta)
            assert with_missing == []
            return
        assert len(with_missing) == int(m.group(1))
        assert len(table.header) == int(m.group(2))

    def test_largest_missing_counts(self, meta):
        m = re.search(r"The largest missing-value counts are in (.+?)\.\n", description(meta) + "\n")
        if not m:
            pytest.skip("no largest-missing sentence")
        stated = re.findall(r"“([^”]+)” \(([\d,]+); ([\d.]+)%\)", m.group(1))
        table = get_table(meta)
        actual = Counter({h: sum(v is None for v in table.values(h)) for h in table.header})
        top = actual.most_common(len(stated))
        assert [(h, int(num(c))) for h, c, _ in stated] == top
        for h, c, pct in stated:
            assert round(100 * actual[h] / table.n_rows, 2) == pytest.approx(num(pct))

    def test_numeric_summaries(self, meta):
        pattern = r"“([^”]+)” ranges from (-?[\d,.]+) to (-?[\d,.]+), with a mean of (-?[\d,.]+) across ([\d,]+) available values"
        found = re.findall(pattern, description(meta))
        if not found:
            pytest.skip("no numeric summaries")
        table = get_table(meta)
        for header, lo, hi, mean, n in found:
            xs = [float(v) for v in table.present(header)]
            assert min(xs) == num(lo), header
            assert max(xs) == num(hi), header
            assert round(math.fsum(xs) / len(xs), 3) == pytest.approx(num(mean)), header
            assert len(xs) == num(n), header

    def test_identifier_flag_count(self, meta):
        m = re.search(r"(\d+) columns? (?:is|are) flagged as possible identifiers", description(meta))
        flagged = [c for c in meta.columns if c.get("inferred_role") == "identifier_or_code_candidate"]
        assert (int(m.group(1)) if m else 0) == len(flagged)
