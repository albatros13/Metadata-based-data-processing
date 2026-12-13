# Metadata-based data processing

This project evaluates how good a metadata generation tool is for **federated data access**.

In a federated setting, analysts cannot see the data itself. They get a description of
it (metadata) and write processing code that is shipped to where the data lives. That
only works if the metadata is accurate and detailed enough to write correct code against
data you have never seen.

To test this, we:

1. took metadata for two datasets, produced by
   [Metadata Studio](https://github.com/CM-04/metadata-studio) as CSVW profiles;
2. kept the datasets themselves hidden;
3. wrote a test suite using **only the metadata**, covering both the metadata's
   claims and typical processing tasks;
4. revealed the datasets and ran the tests unchanged, to see how many of them hold.

The results are in [EVALUATION.md](EVALUATION.md).

## Datasets

| Metadata file | Data file | Size |
|---|---|---|
| `metadata/csv-metadata - student performance in exam.json` | `data/StudentsPerformance.csv` | 1,000 rows × 8 columns |
| `metadata/csv-metadata - netflix titles.json` | `data/netflix_titles.csv` | 8,807 rows × 12 columns |

## Project layout

```
metadata/      CSVW metadata produced by Metadata Studio (the only input used to write the tests)
data/          the datasets, revealed after the tests were written
tests/         the test suite written from the metadata (see tests/README.md)
reports/       data-quality reports produced by the conceptual checks
EVALUATION.md  report on what happened when the tests were run on the real data
```

The tests fall into four groups:

- **Conformance** (`tests/test_conformance.py`): every statistic in the metadata is
  recomputed from the data, using the computation rules stated in the metadata notes.
  This includes counts, missing values, frequencies, quantiles and histograms.
- **Description** (`tests/test_description.py`): each factual sentence in the
  free-text dataset description.
- **Processing** (`tests/test_student_performance.py`, `tests/test_netflix_titles.py`):
  the filters, group-bys, parsing and cleaning steps an analyst would write. Their
  expected results are derived from the metadata.
- **Conceptual quality checks** (`tests/test_quality_*.py`): the 20 tests suggested in
  [chatgpt-suggested-tests.md](chatgpt-suggested-tests.md). Each produces a structured
  result (status, affected records, evidence, severity, suggested action) and writes it
  to `reports/`.

Tests marked `inferred` depend on value formats guessed from the sample values in the
metadata, not on anything the metadata states explicitly.

## Running the tests

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest
```

Useful variations:

- Check only what the metadata explicitly claims:
  `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -m "not inferred"`
- Read the data from another folder: `DATA_DIR=/path/to/data`. Tests whose data file
  is missing are skipped.

`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` stops pytest plugins installed system-wide (for
example by ROS) from loading. Leave it out if you have no such plugins.

## Results in brief

- 295 of the 297 tests that ran passed on the revealed data, and 5 were skipped as not
  applicable.
- Every numeric and frequency claim in the metadata was reproduced exactly.
- The 2 failures are a line-ending mismatch: the CSVW dialect says `\r\n`, but the
  source files use `\n`.

See [EVALUATION.md](EVALUATION.md) for details.
