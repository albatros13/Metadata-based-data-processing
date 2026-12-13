"""Helpers for testing data against Metadata Studio CSVW profiles.

The metadata files in ``metadata/`` describe datasets we cannot see. This module
loads those descriptions and reimplements the profiling rules stated in their
``notes`` so that, once a data file is available, every claim in the metadata
can be recomputed from the data and compared.

Rules taken from the metadata notes:
* blank and whitespace-only cells, plus configured missing tokens, are missing;
* text is compared after NFC normalisation and trimming, case-sensitively;
* ratios and proportions use non-missing cells as the denominator;
* quantiles use linear interpolation at (n - 1) * p;
* variance and standard deviation use n - 1;
* histograms use up to 10 equal-width bins, left-closed and right-open, the
  last one including the maximum;
* Tukey outliers lie strictly outside [Q1 - 1.5 IQR, Q3 + 1.5 IQR];
* string lengths count Unicode code points after trimming;
* duplicate rows are repeats of an earlier row comparing all trimmed cells,
  with every missing value treated as equal.
"""

from __future__ import annotations

import csv
import json
import math
import os
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

NS = "https://github.com/CM-04/metadata-studio#"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
METADATA_DIR = PROJECT_ROOT / "metadata"
DATA_DIR = Path(os.environ.get("DATA_DIR", PROJECT_ROOT / "data"))


def strip_ns(obj):
    """Return a copy of a JSON value with the Metadata Studio namespace removed from keys."""
    if isinstance(obj, dict):
        return {
            (k[len(NS):] if k.startswith(NS) else k): strip_ns(v) for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [strip_ns(v) for v in obj]
    return obj


# --------------------------------------------------------------------------- #
# Metadata
# --------------------------------------------------------------------------- #


@dataclass
class TableMeta:
    group: dict
    table: dict
    metadata_file: Path

    @property
    def title(self) -> str:
        return self.table["dc:title"]

    @property
    def columns(self) -> list[dict]:
        return self.table["tableSchema"]["columns"]

    @property
    def dialect(self) -> dict:
        return self.group.get("dialect", {})

    @property
    def missing_tokens(self) -> list[str]:
        return self.group.get("source_import", {}).get("missing_tokens", []) or []

    def column(self, header: str) -> dict:
        for c in self.columns:
            if c["titles"] == header or c.get("source_header") == header:
                return c
        raise KeyError(header)


def load_metadata(path: Path) -> list[TableMeta]:
    group = strip_ns(json.loads(path.read_text(encoding="utf-8")))
    return [TableMeta(group, t, path) for t in group["tables"]]


def all_tables() -> list[TableMeta]:
    tables = []
    for p in sorted(METADATA_DIR.glob("*.json")):
        tables.extend(load_metadata(p))
    return tables


def find_data_file(meta: TableMeta) -> Path | None:
    """Locate the data file for a table.

    Tries, in order: the source title (e.g. ``StudentsPerformance.csv``), a
    case-insensitive match of it, and a subfolder named after the metadata file
    that holds the normalised rendition (``table-1.csv``).
    """
    if not DATA_DIR.is_dir():
        return None
    candidates = [DATA_DIR / meta.title]
    lowered = meta.title.lower()
    candidates += [p for p in DATA_DIR.rglob("*") if p.is_file() and p.name.lower() == lowered]
    stem = meta.metadata_file.stem.replace("csv-metadata - ", "")
    candidates += [DATA_DIR / stem / meta.table["url"], DATA_DIR / meta.group["dc:title"] / meta.table["url"]]
    for c in candidates:
        if c.is_file():
            return c
    return None


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #


def normalise(cell: str) -> str:
    return unicodedata.normalize("NFC", cell).strip()


@dataclass
class Table:
    path: Path
    header: list[str]
    raw_rows: list[list[str]]
    missing_tokens: list[str] = field(default_factory=list)

    def __post_init__(self):
        tokens = {normalise(t) for t in self.missing_tokens}
        width = len(self.header)
        self.cells: list[list[str | None]] = []
        for raw in self.raw_rows:
            padded = list(raw) + [""] * (width - len(raw))
            row = []
            for cell in padded[:width]:
                v = normalise(cell)
                row.append(None if v == "" or v in tokens else v)
            self.cells.append(row)

    @property
    def n_rows(self) -> int:
        return len(self.cells)

    def index(self, header: str) -> int:
        return self.header.index(header)

    def values(self, header: str) -> list[str | None]:
        i = self.index(header)
        return [r[i] for r in self.cells]

    def present(self, header: str) -> list[str]:
        return [v for v in self.values(header) if v is not None]

    def records(self) -> list[dict[str, str | None]]:
        return [dict(zip(self.header, r)) for r in self.cells]


def load_table(path: Path, meta: TableMeta) -> Table:
    dialect = meta.dialect
    encoding = dialect.get("encoding", "utf-8")
    with open(path, encoding="utf-8-sig" if encoding.lower() == "utf-8" else encoding, newline="") as fh:
        reader = csv.reader(
            fh,
            delimiter=dialect.get("delimiter", ","),
            quotechar=dialect.get("quoteChar", '"'),
            doublequote=dialect.get("doubleQuote", True),
            strict=True,
        )
        rows = list(reader)
    header_rows = dialect.get("headerRowCount", 1)
    header = [unicodedata.normalize("NFC", h) for h in rows[0]] if header_rows else []
    return Table(path, header, rows[header_rows:], meta.missing_tokens)


# --------------------------------------------------------------------------- #
# Statistics, following the rules in the metadata notes
# --------------------------------------------------------------------------- #


def quantile(sorted_values: list[float], p: float) -> float:
    pos = (len(sorted_values) - 1) * p
    lo = math.floor(pos)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def sample_variance(values: list[float]) -> float:
    m = math.fsum(values) / len(values)
    return math.fsum((v - m) ** 2 for v in values) / (len(values) - 1)


def histogram(values: list[float], bins: int = 10) -> list[tuple[float, float, int]]:
    lo, hi = min(values), max(values)
    if lo == hi:
        return [(lo, hi, len(values))]
    width = (hi - lo) / bins
    edges = [lo + i * width for i in range(bins)] + [hi]
    counts = [0] * bins
    for v in values:
        i = min(int((v - lo) / width), bins - 1)
        # guard against floating-point drift at bin edges
        while i > 0 and v < edges[i]:
            i -= 1
        while i < bins - 1 and v >= edges[i + 1]:
            i += 1
        counts[i] += 1
    return [(edges[i], edges[i + 1], counts[i]) for i in range(bins)]


def tukey_outliers(sorted_values: list[float]) -> int:
    q1, q3 = quantile(sorted_values, 0.25), quantile(sorted_values, 0.75)
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return sum(1 for v in sorted_values if v < lo or v > hi)


def frequencies(values: list[str]) -> Counter:
    return Counter(values)


def duplicate_row_count(table: Table) -> int:
    seen = set()
    dups = 0
    for row in table.cells:
        key = tuple(row)
        if key in seen:
            dups += 1
        else:
            seen.add(key)
    return dups


def parse_number(text: str) -> float:
    return float(text)


def is_integer_text(text: str) -> bool:
    try:
        int(text)
        return True
    except ValueError:
        try:
            f = float(text)
        except ValueError:
            return False
        return math.isfinite(f) and f == int(f)
