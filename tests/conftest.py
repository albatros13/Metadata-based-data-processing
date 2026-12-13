import sys
from functools import lru_cache
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from csvw_profile import all_tables, find_data_file, load_table  # noqa: E402

TABLES = all_tables()
TABLE_IDS = [t.title for t in TABLES]


@lru_cache(maxsize=None)
def _load(index: int):
    meta = TABLES[index]
    path = find_data_file(meta)
    if path is None:
        return None
    return load_table(path, meta)


def get_table(meta):
    """Return the loaded data table for a metadata table, or skip the test."""
    table = _load(TABLES.index(meta))
    if table is None:
        pytest.skip(f"data file for {meta.title!r} not found under data/ (set DATA_DIR to override)")
    return table


def table_by_title(title: str):
    for meta in TABLES:
        if meta.title == title:
            return meta, get_table(meta)
    raise LookupError(f"no metadata for table {title!r}")
