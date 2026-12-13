# Metadata-derived tests

Tests written only from the CSVW metadata in `metadata/`, before the data was seen.
They check whether the metadata from Metadata Studio is accurate and complete enough
to write working data processing code against data you cannot see.

## Running

Put the data files in `data/`, under their source names (`StudentsPerformance.csv`,
`netflix_titles.csv`). The normalized renditions also work, as `data/<dataset>/table-1.csv`.
You can point `DATA_DIR` at another folder. If a data file is missing, its tests are skipped.

    pip install -r requirements.txt
    PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest            # all tests
    PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -m "not inferred"   # explicit claims only

(`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` keeps system-wide pytest plugins, such as ROS ones, from loading.)

## Files

| File | What it checks |
|---|---|
| `csvw_profile.py` | Loads the metadata and data, and recomputes every statistic using the rules in the metadata `notes` |
| `test_conformance.py` | Generic checks run for every table and column, comparing each annotation with the recomputed value: header, counts, missing values, duplicates, uniqueness, modes, frequencies, lengths, min/max/mean/quantiles/variance/histogram/Tukey, dialect |
| `test_description.py` | Each factual sentence in the free-text `dc:description` |
| `test_student_performance.py` | Processing tasks on the student data: typing, group counts, filters from histogram bins, aggregates, encoding |
| `test_netflix_titles.py` | Processing tasks on the Netflix data: keys, missing values, explode of countries and genres, parsing dates and durations, and repair of the durations that ended up in `rating` |

| `quality_checks.py` | The 20 conceptual checks from `chatgpt-suggested-tests.md`. Each returns a structured result: status, affected records, evidence, severity, explanation and suggested action |
| `test_quality_netflix.py`, `test_quality_students.py` | Run those checks and assert the outcome the metadata predicts. They also write `reports/quality-*.json` and `reports/quality-*.md` |

Tests marked `exploratory` cover outcomes the metadata cannot predict, such as chronology,
group differences and semantic coherence. They assert only that the result is well formed
and agrees with figures the metadata does state, such as group sizes and overall means.
The finding itself is written to the report.

Tests marked `inferred` depend on a value format guessed from the sample values in the
metadata (for example, `date_added` written as "January 1, 2020"). The metadata does not
state these formats. Their results show whether the samples were representative.
A failure in any other test means the metadata disagrees with the data, or the
metadata's stated computation rules are ambiguous.
