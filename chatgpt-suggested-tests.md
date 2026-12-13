# **Conceptual tests for the two Kaggle datasets**

The following are **20 conceptual data-quality and semantic tests**, with 10 tests per dataset. They are designed to validate not only technical correctness (missing values, types, ranges), but also domain-specific consistency, relationships between attributes, and plausible interpretations of the data.

Each test describes:

- **Purpose:** What the test aims to detect.
- **Test logic:** What conditions should be checked.
- **Expected outcome:** What should be reported as a failure or warning.

The tests are suitable for evaluating a data-quality agent or a semantic validation component in an ETL pipeline. They should distinguish hard failures from suspicious patterns that require human review.

## **1. Netflix Movies and TV Shows**

Dataset: [Netflix Movies and TV Shows – Kaggle](https://www.kaggle.com/datasets/shivamb/netflix-shows?utm_source=chatgpt.com).

The dataset contains title identifiers, content type, title, directors, cast, countries, Netflix addition dates, release years, maturity ratings, duration, genres, and descriptions.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+1



| #  | Test                               | What the test should do                                                                                                                                                                                                                                       | Expected outcome                                                         |
| -- | ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| 1  | Unique title identifiers           | Check that every `show_id` identifies exactly one record and is non-null.                                                                                                                                                                                     | No duplicate or missing identifiers.                                     |
| 2  | Valid content types                | Verify that `type` contains only supported values: Movie or TV Show.                                                                                                                                                                                          | All records have a recognized content type.                              |
| 3  | Duration consistency               | Check that Movies have durations expressed in minutes and TV Shows have durations expressed in seasons.                                                                                                                                                       | No cross-type duration inconsistencies or malformed values.              |
| 4  | Plausible release years            | Check that `release_year` is a valid year, not later than the dataset's observation period (2021), and not unreasonably old.                                                                                                                                  | Invalid or suspicious release years are flagged.                         |
| 5  | Netflix addition chronology        | Compare `date_added` with `release_year`. A title cannot normally be added before it was released.                                                                                                                                                            | Addition dates preceding release dates are flagged for review.           |
| 6  | Valid maturity ratings             | Check whether `rating` values belong to recognized film or television rating systems, such as PG-13, R, TV-MA, TV-14 and TV-PG.                                                                                                                               | Unknown or malformed ratings are identified.                             |
| 7  | Genre completeness and validity    | Check that `listed_in` is populated, contains meaningful genre labels, and does not contain empty or duplicated categories.                                                                                                                                   | Every title has valid, non-empty genre assignments.                      |
| 8  | Country and production consistency | Examine multi-country entries and identify malformed country names, empty elements, duplicated countries, or inconsistent country naming.                                                                                                                     | Country information follows a consistent representation.                 |
| 9  | Duplicate content detection        | Identify potential duplicate titles using title, release year, content type, country and other available metadata. Distinguish genuine duplicates from different editions or productions.                                                                     | Exact duplicates and possible duplicate content are reported separately. |
| 10 | Metadata coherence                 | Examine whether the combination of title, description, genre, content type and rating is semantically plausible. For example, identify descriptions suggesting a TV series classified as a Movie, or descriptions and genre labels that appear contradictory. | Semantically suspicious records are flagged for human review.            |

**Additional considerations:**

- Tests 3, 5 and 10 are particularly useful for evaluating whether an agent can reason across multiple attributes rather than validate individual columns independently.
- Test 9 should not automatically delete records because different productions can share a title.
- Test 10 is a semantic test: it may require NLP or an LLM-based evaluator rather than simple database constraints.

## **2. Students Performance in Exams**

Dataset: [Students Performance in Exams – Kaggle](https://www.kaggle.com/datasets/spscientist/students-performance-in-exams?utm_source=chatgpt.com).

The dataset contains 1,000 student records with demographic and educational attributes, lunch type, test preparation status, and mathematics, reading and writing scores.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+2



| #  | Test                                 | What the test should do                                                                                                                                                                                                | Expected outcome                                                                                                   |
| -- | ------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| 1  | Score range validity                 | Verify that mathematics, reading and writing scores are numeric and fall within the 0–100 range.                                                                                                                       | No negative scores or scores exceeding 100.                                                                        |
| 2  | Categorical domain validity          | Check that gender, race/ethnicity, parental education, lunch and test preparation contain only recognized categories.                                                                                                  | No unexpected or malformed categorical values.                                                                     |
| 3  | Missing student attributes           | Identify missing values in demographic, educational and examination attributes. Check whether missingness is concentrated in particular columns or groups.                                                             | Missing values are quantified and reported without silently imputing them.                                         |
| 4  | Duplicate student records            | Identify records with identical values across all attributes. Also examine possible duplicates with matching demographic attributes and scores.                                                                        | Exact duplicates and potential duplicates are distinguished.                                                       |
| 5  | Cross-subject score consistency      | Compare mathematics, reading and writing scores. Identify unusual patterns, such as identical scores across all subjects for many records or extreme differences between subjects.                                     | Statistically unusual combinations are flagged, not automatically rejected.                                        |
| 6  | Test preparation and performance     | Compare score distributions between students who completed the preparation course and those who did not.                                                                                                               | The test reports whether observed performance differences exist, without assuming that preparation caused them.    |
| 7  | Parental education and performance   | Examine whether students' average scores and score distributions vary across parental education categories.                                                                                                            | Group-level inconsistencies and unexpected distributions are identified.                                           |
| 8  | Lunch status and performance         | Compare examination outcomes between students receiving standard and free/reduced lunch. Identify unusually strong or weak patterns.                                                                                   | Potential associations are reported without treating lunch status as a definitive measure of socioeconomic status. |
| 9  | Gender and subject performance       | Compare mathematics, reading and writing score distributions across gender categories. Check whether differences are subject-specific or consistent across subjects.                                                   | Differences are quantified and statistically unusual results are flagged.                                          |
| 10 | Group-level sample adequacy and bias | Examine the distribution of students across race/ethnicity groups and combinations of gender, lunch and parental education. Identify small groups, underrepresented categories and potentially misleading comparisons. | The test reports sampling imbalances and warns against drawing conclusions from insufficient subgroup sizes.       |

**Additional considerations:**

- Tests 6–9 are analytical rather than strict data-quality checks. They assess whether relationships between attributes are plausible and whether the dataset supports particular interpretations.
- Test 10 is especially valuable for evaluating responsible data analysis. A system should recognize that an apparent relationship may be influenced by group composition or sample size.
- Tests should not assume that demographic differences indicate data errors.

## **3. Suggested classification of the tests**

For evaluating a data-quality agent, I would classify the 20 tests into four categories:

| Category                           | Netflix | Students |
| ---------------------------------- | ------- | -------- |
| Structural and domain constraints  | 3       | 3        |
| Cross-field consistency            | 3       | 2        |
| Duplicate and completeness checks  | 2       | 2        |
| Semantic and analytical validation | 2       | 3        |
| **Total**                          | **10**  | **10**   |

## **4. Recommended evaluation criteria**

Each test should produce a structured result with the following information:

1. **Test identification:** Name and description of the test.
2. **Execution status:** Passed, failed, warning, or inconclusive.
3. **Affected records:** Number of records that violate or potentially violate the condition.
4. **Evidence:** Examples of problematic records and the attributes involved.
5. **Severity:** Critical, high, medium or low.
6. **Explanation:** Why the detected condition is problematic.
7. **Suggested action:** Reject, correct, investigate manually, or accept with a documented exception.

An important distinction for your evaluation is between three types of tests:

- **Deterministic tests:** Should produce reproducible results, e.g. score ranges, unique identifiers and valid categories.
- **Statistical tests:** Detect unusual distributions, correlations and outliers. Their results should be interpreted relative to statistical thresholds.
- **Semantic tests:** Evaluate whether multiple attributes make sense together. These may require contextual reasoning and human review.

**My recommendation:** Use the Netflix dataset to evaluate multi-field semantic consistency, entity resolution and temporal reasoning. Use the Students Performance dataset to evaluate statistical reasoning, subgroup analysis, bias awareness and the distinction between correlation and causation.

Together, they provide a useful small benchmark for testing whether an automated data-quality system can go beyond conventional schema validation.