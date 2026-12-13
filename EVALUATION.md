# Evaluation: tests written from metadata, run on the revealed datasets

**Date:** 2026-12-13
**Metadata tool:** Metadata Studio 2.0 (CSVW profiles in `metadata/`)
**Datasets:** `data/StudentsPerformance.csv`, `data/netflix_titles.csv`

The evaluation has two parts:

- **Part 1:** a test suite I designed from the metadata (302 tests). It was written before
  the data was available.
- **Part 2:** the 20 conceptual data-quality tests suggested in
  [chatgpt-suggested-tests.md](chatgpt-suggested-tests.md), implemented using only the
  metadata (21 tests). They were added after Part 1; see Part 2 for how this was kept
  independent of the data.

# Part 1: metadata conformance and processing tests

## Procedure

1. The test suite in `tests/` was written using only the two metadata files, before the data was available.
2. The datasets were then placed in `data/`. Their names already matched the metadata
   table titles, so nothing had to be moved or renamed. No test was changed.
3. Command:
   ```
   PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest
   ```
   (Python 3.14.4, pytest 9 in `.venv`.)

## Part 1 result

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

# Part 2: conceptual data-quality tests

## Procedure

1. The 20 tests in `chatgpt-suggested-tests.md` (10 per dataset) were implemented in
   `tests/quality_checks.py` (the checks) and in `tests/test_quality_netflix.py` and
   `tests/test_quality_students.py` (the tests).
2. Every expected outcome was derived from the metadata files only. Recognised values
   come from the metadata's complete frequency lists, or from general domain knowledge
   (US film and TV rating codes, the earliest possible film year). The data was in
   `data/` at the time, but the checks were not tuned to it.
3. Each check produces the structured result that section 4 of the document asks for:
   - status (passed / failed / warning / inconclusive);
   - number of affected records;
   - up to 5 example records as evidence;
   - severity;
   - explanation;
   - suggested action;
   - kind (deterministic / statistical / semantic).

   The results are written to `reports/quality-netflix.{json,md}` and
   `reports/quality-students.{json,md}`.
4. **What a pytest pass means here.** A test passes when the check's outcome matches what
   the metadata predicts. It does **not** mean the data is clean. For example,
   `test_06_valid_maturity_ratings` *passes* because the rating check *fails*, exactly
   as the metadata predicted.
5. **Two levels of prediction.**
   - **Predicted:** the metadata determines the outcome, so the test asserts the status
     and the affected count.
   - **`exploratory`:** the metadata cannot determine the outcome (chronology, group
     differences, semantic coherence). The test asserts only that the result is well
     formed and agrees with figures the metadata does state, such as missing counts,
     group sizes, and group means that add back up to the overall mean. The finding
     itself is recorded in the report.
6. The tests ran once, and nothing was changed afterwards.

## Part 2 result

All **21 of 21** tests passed: 10 per dataset, plus one `inferred` check that every
`date_added` value parses. Every outcome the metadata predicted occurred exactly.

| Dataset | Tests | Outcome predicted from metadata | Exploratory |
|---|---|---|---|
| Netflix | 11 | 6 (tests 1, 2, 3, 4, 6, 9) + 1 inferred | 4 (tests 5, 7, 8, 10) |
| Students | 10 | 5 (tests 1, 2, 3, 4, 10) | 5 (tests 5, 6, 7, 8, 9) |

### Data-quality findings: Netflix

| # | Test | Status | Affected | Predicted from metadata? |
|---|---|---|---|---|
| 1 | Unique title identifiers | passed | 0 | Yes: `unique_count` = rows, 0 missing |
| 2 | Valid content types | passed | 0 | Yes: complete frequency list has only Movie and TV Show |
| 3 | Duration consistency | **failed** | 3 | Yes: `duration` has 3 missing values |
| 4 | Plausible release years | warning | 719 | Yes: count and cut-offs both come from the metadata (see below) |
| 5 | Netflix addition chronology | warning | 14 | Partly: only the 10 unverifiable records (missing `date_added`) |
| 6 | Valid maturity ratings | **failed** | 3 | Yes: "66 min", "74 min", "84 min" are in the complete frequency list |
| 7 | Genre completeness and validity | passed | 0 | Partly: only that no `listed_in` value is missing |
| 8 | Country consistency | warning | 7 | Partly: only the 831 missing values |
| 9 | Duplicate content detection | **failed** | 13 | Partly: "Consequences" is a repeated title (the mode, ×2) |
| 10 | Metadata coherence | warning | 12 | No |

What the checks found:

- **Tests 3 and 6: the same 3 rows.** The 3 records with no `duration` are exactly the 3
  movies whose `rating` holds "66 min", "74 min" or "84 min". The check suggests moving
  the values back. The metadata already pointed to this (see Part 1, section 4).
- **Test 4: old titles are flagged, but none is invalid.** No release year is invalid,
  since all fall between 1925 and 2021. The 719 flagged titles are statistical outliers:
  release years before 2004. The cut-off comes from the metadata's quartiles
  (Q1 = 2013, Q3 = 2019, so the lower cut-off is 2013 − 1.5 × 6 = 2004). The 719 is the
  metadata's own outlier count. They are plausible catalogue classics, so the suggested
  action is to accept them with a documented exception.
- **Test 5: 14 titles were added before their release year.** All 5 examples in the
  report are TV shows added in the year before their `release_year`, e.g. *Fuller House*, added in
  December 2019 with release year 2020. For a TV show, `release_year` probably means
  the latest season, so this is a matter of meaning rather than an error. The other
  8,783 dated records are consistent; the 10 records with no `date_added` could not be
  checked.
- **Test 8: 7 country lists have empty elements**, for example `", South Korea"`,
  `"United Kingdom,"` and `"France, Belgium, Luxembourg, Cambodia,"`. No inconsistent
  spellings or repeated countries were found among the 122 distinct country names.
  **The metadata could not reveal this**: only whole cell values are profiled, and these
  leading or trailing commas are on rare values outside the top-20 frequency list.
- **Test 9: one exact duplicate and six shared titles.**
  - *Consequences* (s3372 and s6530) is an **exact duplicate**: every field except
    `show_id` is identical.
  - 6 titles are shared by more than one record, when titles are compared ignoring case
    and extra spaces.
  - 4 of them are probable duplicates, with the same type and release year:
    *Consequences*, *Love in a Puff*, *Esperando la carroza* and
    *Sin senos sí hay paraíso*.
  - 2 are different productions sharing a title: *Death Note* and
    *Fullmetal Alchemist* (a 2017 movie and a 2003 TV show).
  - The metadata compares text case-sensitively, so it reveals only *Consequences*.
    The other three probable duplicates differ in case or spacing and appear only when
    titles are normalised.
- **Test 10: 12 records flagged for review.**
  - 11 are movies whose description uses series words. The two examples in the report
    are a spin-off and a special: one movie inspired "the series …", the other is a
    "special episode of *Kingdom*". The other 9 were not inspected.
  - 1 record is in "Children & Family Movies" but is rated TV-MA.
  - As the document intends, these need human review. The two series-word examples
    shown are false positives.

### Data-quality findings: Students Performance

| # | Test | Status | Affected | Predicted from metadata? |
|---|---|---|---|---|
| 1 | Score range validity | passed | 0 | Yes: min/max of each score lie within 0–100 |
| 2 | Categorical domain validity | passed | 0 | Yes for the categories; stray spaces could not be predicted |
| 3 | Missing student attributes | passed | 0 | Yes: 0 missing values |
| 4 | Duplicate student records | warning | 6 | Partly: 0 exact duplicates; near duplicates not predictable |
| 5 | Cross-subject consistency | warning | 2 | No (only the mean differences between subjects) |
| 6 | Test preparation and performance | passed | 0 | No (group sizes and the means do agree with the metadata) |
| 7 | Parental education and performance | passed | 0 | Partly: no group under 30 (smallest is 59) |
| 8 | Lunch status and performance | passed | 0 | No (group sizes and the means do agree with the metadata) |
| 9 | Gender and subject performance | passed | 0 | No (group sizes and the means do agree with the metadata) |
| 10 | Group-level sample adequacy | warning | 128 | Yes: group A underrepresented; at least 2 small cells (see below) |

What the checks found:

- **Test 4: 3 near-duplicate pairs (6 records).** In each pair the demographic values
  are identical and every score differs by at most 1 point. There are no exact
  duplicates. The metadata notes that rows are records, not necessarily unique people,
  so the pairs are reported rather than removed.
- **Test 5: 2 records with an unusual gap between subjects.** Reading and writing scores
  are highly correlated (r = 0.955), so a gap of 13 or 14 points between them exceeds
  3 standard deviations of the difference. Only 5 students (0.5%) have the same score
  in all three subjects, which is not unusual.
- **Tests 6, 8 and 9: no unusually strong group difference.** "Large" here means an
  effect size of at least 0.8. All differences below are clear (p < 10⁻⁷), but they are
  associations, not causes, and the report says so.

  | Comparison | Math | Reading | Writing |
  |---|---|---|---|
  | Test preparation (completed − none) | +5.6 (small) | +7.4 (medium) | +9.9 (medium) |
  | Lunch (standard − free/reduced) | +11.1 (medium, d = 0.78) | +7.0 (small) | +7.8 (medium) |
  | Gender (female − male) | −5.1 (small) | +7.1 (medium) | +9.2 (medium) |

  The gender difference is **subject-specific**: males score higher in math, and
  females in reading and writing. The lunch difference in math comes close to the
  "large" threshold.
- **Test 7: parental education explains little.** It accounts for 3–7% of the variance
  in scores. The ranking of group means is identical for all three subjects: master's,
  bachelor's, associate's, some college, some high school, high school. "Some high
  school" ranks above "high school", which is worth noting but does not indicate an
  error.
- **Test 10: imbalanced groups.**
  - Group A makes up 8.9% of students, below half of an even share (10%).
  - 7 of the 24 gender × lunch × parental-education cells have fewer than 30 students,
    128 students in total. The smallest is male / free-reduced lunch / master's degree,
    with 10 students.
  - The metadata guaranteed this before the data was seen. The 59 "master's degree"
    and 118 "bachelor's degree" students are each split over 4 gender × lunch cells,
    so each level must have a cell with at most 14 and at most 29 students
    respectively. The data has 10 and 22.

## What Part 2 shows about the metadata

1. **Deterministic domain and completeness checks are fully predictable.** For tests on
   identifiers, types, ranges, categories, ratings and missing values, the metadata gave
   the exact outcome, including the affected count. A data steward could have filed the
   `rating` and `duration` defects without access to the data.
2. **The metadata's distribution statistics helped plan the analysis.** Quartiles and
   outlier counts predicted the release-year warning exactly. Category counts were
   enough to prove that some subgroups would be too small, so analysts could be warned
   before running any comparison.
3. **Checks that combine columns could not be predicted.** These are chronology, duration
   against type, near duplicates, subject gaps, group differences and semantic
   coherence. The metadata profiles each column separately and has no
   cross-tabulations, so these outcomes could only be found in the data. This is
   inherent to per-column profiling, and is the main gap for federated use.
4. **Problems inside a cell value are invisible to the metadata.** The country lists
   with empty elements (Netflix 8) and the duplicate titles that differ only in case
   (Netflix 9) were not detectable. The frequency lists show only the 20 most common
   whole values, and text is compared case-sensitively. A per-column summary of
   comma-separated items, or a case-insensitive distinct count, would have exposed both.

# Observations not covered by the tests

- `netflix_titles.csv` holds 8,810 LF characters but only 8,808 CSV records (header plus
  8,807 rows). This means some quoted fields contain line breaks. The metadata does not
  mention them. They were parsed correctly, and the row count matched.
- Neither file has a byte-order mark. Both decode as strict UTF-8, as the metadata states.

# Conclusion

**Combined result:** 316 passed, 2 failed, 5 skipped (323 tests).

For these two datasets the metadata was accurate and complete enough to write correct
processing code without seeing the data:

- 295 of 297 Part 1 tests that ran passed.
- All 21 Part 2 tests passed: every data-quality outcome that the metadata could
  predict occurred exactly as predicted.
- Every numeric, frequency and completeness claim was reproduced exactly.
- The only discrepancy is that the dialect's line terminator does not match the original
  files. This comes from not saying which file the dialect describes, not from a profiling
  error.
- The detailed frequency lists, together with clearly written computation rules, were
  enough to find and repair a real data-quality problem: durations shifted into the
  `rating` column.
- The conceptual tests marked the limit. Problems that span several columns or sit
  inside a cell value (14 chronology exceptions, 7 malformed country lists, 1 exact and
  3 case-variant duplicate titles, near-duplicate students) could only be found in the
  data. Cross-column summaries would close much of this gap.

**Limitations:**

- Only two small, single-table CSV datasets were tested.
- The tests were written by the same agent that designed the checks, so some test choices
  may reflect what the metadata exposes rather than what a typical user needs.
- No multi-table, spreadsheet or privacy-controlled case was covered.
- The Part 2 thresholds are my own choices: small group under 30, extreme gap over
  3 standard deviations, large effect at d ≥ 0.8, eta² ≥ 0.14. The semantic heuristics
  in Netflix test 10 have known false positives.
- Part 2 was written after Part 1 had been run on the data. Its expectations use only
  the metadata, but I had already seen some details of the raw files, so it is not as
  strictly blind as Part 1.
