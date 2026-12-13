# Evaluation: tests written from metadata, run on the revealed datasets

**Date:** 2026-12-13
**Metadata tool:** Metadata Studio 2.0 (CSVW profiles in `metadata/`)
**Datasets:** `data/StudentsPerformance.csv`, `data/netflix_titles.csv`

## Procedure

1. The test suite in `tests/` was written using only the two metadata files, before the data was available.
2. The datasets were then placed in `data/`. Their names already matched the metadata
   table titles, so nothing had to be moved or renamed. No test was changed.
3. Command:
   ```
   PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest
   ```
   (Python 3.14.4, pytest 9 in `.venv`.)

## Overall result

| Outcome | Count |
|---|---|
| Passed  | **295** |
| Failed  | **2** |
| Skipped | 5 |
| **Total** | 302 |

**Pass rate:** 99.3% of the tests that ran (295 of 297).

| Test file | What it checks | Passed | Failed | Skipped |
|---|---|---|---|---|
| `test_conformance.py` | Every metadata annotation recomputed from the data | 228 | 2 | 4 |
| `test_description.py` | Factual sentences in the free-text description | 17 | 0 | 1 |
| `test_student_performance.py` | Processing tasks on the student data | 26 | 0 | 0 |
| `test_netflix_titles.py` | Processing tasks on the Netflix data | 24 | 0 | 0 |

## Findings

### 1. The statistics in the metadata match the data exactly

Every column-level and table-level number checked was reproduced from the raw files:

- **Counts:** row, column and cell counts; missing counts and percentages; non-missing
  counts and completeness, per column, per table and for the dataset as a whole.
- **Values:** duplicate rows, unique counts and distinct ratios, constant flags, minimum
  and maximum string lengths.
- **Frequencies:** modes and mode counts; for each listed value, its count and
  proportion; whether the list is truncated; and the top-20 selection.
- **Numeric summaries:** minimum, maximum, range, mean, median, p05/p25/p75/p95, IQR,
  sample variance and standard deviation, all 10-bin histograms, zero and negative
  counts, and Tukey outlier counts.
- **Data types:** every `integer` column contains only integers. No `string` column
  turned out to be entirely integers.

The rules written in the metadata `notes` were precise enough to recompute these values
exactly. They were reimplemented independently, without seeing the tool's code. The rules
cover missing-value detection, NFC normalisation and trimming, how quantiles are
interpolated, variance with n − 1, histogram bin edges, the Tukey fences, and how
duplicate rows are defined.

One convention is not written in the notes: tied values in a frequency list are sorted in
ascending text order, and when the list is cut off, the lowest values of a tie are kept.
I inferred it from the samples (`s1, s10, s100` for `show_id`). The test for it
(`test_frequency_tie_order`) passed for all 20 columns.

### 2. The free-text description is accurate

All 17 description tests that ran passed, covering both datasets:

- the record totals and the row and column counts;
- the leading column names listed;
- the integer and text column counts;
- the sentence on how many cells are missing;
- "Missing values occur in 6 of 12 columns";
- the three columns with the most missing values;
- the numeric range and mean sentences;
- the number of columns flagged as identifiers.

### 3. The metadata was enough to write working processing code

All 50 processing tests passed. They cover the tasks a remote analyst would write from
the metadata alone:

- **Student data:**
  - typed loading and group counts;
  - one-hot encoding width (17);
  - filters whose expected sizes come from histogram bins, e.g. math ≥ 90 → 58,
    math ≥ 50 → 865, reading ≤ 50 → 97, writing ≥ 91 → 68;
  - means, sums and standardisation.
- **Netflix data:**
  - `show_id` works as a key;
  - exactly one duplicated title ("Consequences");
  - per-column missing values;
  - the full `rating` distribution;
  - year filters based on the histogram;
  - splitting countries and genres into separate values;
  - counts of seasons and minutes.

### 4. Formats guessed from samples held up (`inferred` tests: 6/6 passed)

These tests rely on formats I guessed from the sample values; the metadata does not state
them. All of them held:

- `show_id` has the form `s<digits>`.
- All 8,797 non-missing `date_added` values parse as `"%B %d, %Y"`.
- Every duration has the form `N min` or `N Season(s)`, and the unit agrees with `type`.
- **A data-quality problem was found from the metadata alone:** `rating` contains
  `66 min`, `74 min` and `84 min`, and `duration` has exactly 3 missing values. The data
  confirms that these are the same 3 rows, all movies. Moving the durations back leaves
  0 missing durations and 14 valid rating codes.

The trimming rule in the notes was needed for this. 88 `date_added` cells in the raw
file start with a space, and 1 `title` cell has surrounding whitespace. Code that follows
the stated rules handles them correctly. Code that ignores the notes would fail to parse
those 88 dates.

### 5. The two failures: line terminators

```
FAILED test_conformance.py::TestTableStructure::test_line_terminators[netflix_titles.csv]
FAILED test_conformance.py::TestTableStructure::test_line_terminators[StudentsPerformance.csv]
AssertionError: found {'\n'}, dialect says ['\r\n']
```

Both source files end their lines with LF (`\n`) only. There are no CRLF sequences at all.
The CSVW `dialect` says `lineTerminators: ["\r\n"]`.

This is an ambiguity in the metadata rather than a wrong statistic. The notes say that
relative table URLs (`table-1.csv`) name the tool's normalised CSV renditions, and the
dialect probably describes that rendition. But the same top-level `dialect` block sits
next to the `source_import` settings (encoding, delimiter, decimal separator), which do
describe the original files. A consumer reading the original files with the stated dialect
would be misled.

Strict CRLF parsing would break the files. Most CSV readers accept either line ending, so
in practice the impact is small.

**Recommendation for the tool:** record the source file's line terminator under
`source_import`, or state explicitly that `dialect` applies only to the normalised
rendition.

### 6. Skipped tests (5): none is a defect

| Test | Reason |
|---|---|
| `test_string_lengths` × 4 (`release_year`, `math score`, `reading score`, `writing score`) | The metadata gives no length statistics for numeric columns. This is by design. |
| `test_largest_missing_counts[StudentsPerformance.csv]` | The student data has no missing values, so the description has no such sentence. The related test `test_columns_with_missing_values` passed on the "No missing values were found" branch. |

## Observations not covered by the tests

- `netflix_titles.csv` holds 8,810 LF characters but only 8,808 CSV records (header plus
  8,807 rows). This means some quoted fields contain line breaks. The metadata does not
  mention them. They were parsed correctly, and the row count matched.
- Neither file has a byte-order mark. Both decode as strict UTF-8, as the metadata states.

## Conclusion

For these two datasets the metadata was accurate and complete enough to write correct
processing code without seeing the data:

- 295 of 297 tests that ran passed.
- Every numeric, frequency and completeness claim was reproduced exactly.
- The only discrepancy is that the dialect's line terminator does not match the original
  files. This comes from not saying which file the dialect describes, not from a profiling
  error.
- The detailed frequency lists, together with clearly written computation rules, were
  enough to find and repair a real data-quality problem: durations shifted into the
  `rating` column.

**Limitations:**

- Only two small, single-table CSV datasets were tested.
- The tests were written by the same agent that designed the checks, so some test choices
  may reflect what the metadata exposes rather than what a typical user needs.
- No multi-table, spreadsheet or privacy-controlled case was covered.
