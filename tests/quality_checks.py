"""Conceptual data-quality checks from ``chatgpt-suggested-tests.md``.

Each check takes the records of a table (as loaded by ``csvw_profile``: trimmed,
NFC-normalised, missing cells as ``None``) and returns a ``QualityResult`` with
the fields asked for in section 4 of that document.

The checks are generic data-quality logic. Allowed category values and formats
come from the metadata (complete frequency lists and sample values) or from
general domain knowledge (e.g. US film and TV rating codes), never from the
data files.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime
from itertools import combinations
from pathlib import Path

PASSED, FAILED, WARNING, INCONCLUSIVE = "passed", "failed", "warning", "inconclusive"
STATUSES = {PASSED, FAILED, WARNING, INCONCLUSIVE}
SEVERITIES = {"critical", "high", "medium", "low"}
KINDS = {"deterministic", "statistical", "semantic"}
MAX_EVIDENCE = 5


@dataclass
class QualityResult:
    test_id: str
    name: str
    description: str
    category: str
    kind: str
    status: str
    affected: int
    severity: str
    explanation: str
    suggested_action: str
    evidence: list = field(default_factory=list)
    details: dict = field(default_factory=dict)

    def validate(self) -> None:
        assert self.status in STATUSES, self.status
        assert self.severity in SEVERITIES, self.severity
        assert self.kind in KINDS, self.kind
        assert self.affected >= 0
        assert len(self.evidence) <= MAX_EVIDENCE
        assert self.explanation and self.suggested_action
        if self.status == PASSED:
            assert self.affected == 0, "a passed check cannot have affected records"


def status_from(hard: int, soft: int = 0) -> str:
    if hard:
        return FAILED
    if soft:
        return WARNING
    return PASSED


# --------------------------------------------------------------------------- #
# Statistics helpers
# --------------------------------------------------------------------------- #


def mean(xs):
    return math.fsum(xs) / len(xs)


def sd(xs):
    m = mean(xs)
    return math.sqrt(math.fsum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def cohens_d(a, b):
    na, nb = len(a), len(b)
    pooled = math.sqrt(((na - 1) * sd(a) ** 2 + (nb - 1) * sd(b) ** 2) / (na + nb - 2))
    return (mean(a) - mean(b)) / pooled if pooled else 0.0


def welch(a, b):
    """Welch t statistic and a two-sided p-value from the normal approximation
    (adequate for the group sizes in the metadata, all >= 59)."""
    se = math.sqrt(sd(a) ** 2 / len(a) + sd(b) ** 2 / len(b))
    t = (mean(a) - mean(b)) / se if se else 0.0
    return t, math.erfc(abs(t) / math.sqrt(2))


def eta_squared(groups):
    allx = [x for g in groups for x in g]
    m = mean(allx)
    ss_between = sum(len(g) * (mean(g) - m) ** 2 for g in groups)
    ss_total = sum((x - m) ** 2 for x in allx)
    return ss_between / ss_total if ss_total else 0.0


def effect_label(d):
    d = abs(d)
    return "negligible" if d < 0.2 else "small" if d < 0.5 else "medium" if d < 0.8 else "large"


def group_summary(records, group_col, score_cols):
    groups = defaultdict(list)
    for r in records:
        groups[r[group_col]].append(r)
    return {
        g: {
            "n": len(rs),
            **{
                s: {
                    "mean": round(mean([r[s] for r in rs]), 3),
                    "sd": round(sd([r[s] for r in rs]), 3),
                    "median": median([r[s] for r in rs]),
                }
                for s in score_cols
            },
        }
        for g, rs in sorted(groups.items())
    }


# --------------------------------------------------------------------------- #
# Netflix
# --------------------------------------------------------------------------- #

NETFLIX_TYPES = {"Movie", "TV Show"}
# US film (MPA) and US TV Parental Guidelines codes, plus the usual not-rated codes.
RECOGNISED_RATINGS = {
    "G", "PG", "PG-13", "R", "NC-17", "NR", "UR",
    "TV-Y", "TV-Y7", "TV-Y7-FV", "TV-G", "TV-PG", "TV-14", "TV-MA",
}
DURATION_RE = re.compile(r"^(\d+) (min|Season|Seasons)$")
DATE_ADDED_FORMAT = "%B %d, %Y"  # inferred from sample values such as "January 1, 2020"
OBSERVATION_END_YEAR = 2021
EARLIEST_PLAUSIBLE_YEAR = 1888  # earliest surviving motion pictures


def ex(r, *cols):
    return {c: r.get(c) for c in ("show_id",) + cols if c in r}


def n1_unique_ids(rows):
    missing = [r for r in rows if r["show_id"] is None]
    counts = Counter(r["show_id"] for r in rows if r["show_id"] is not None)
    dup_rows = [r for r in rows if r["show_id"] is not None and counts[r["show_id"]] > 1]
    affected = len(missing) + len(dup_rows)
    return QualityResult(
        "netflix-01", "Unique title identifiers",
        "Every show_id is non-null and identifies exactly one record.",
        "Duplicate and completeness checks", "deterministic",
        status_from(affected), affected, "critical",
        "show_id is the record key; nulls or repeats break joins and deduplication.",
        "Reject" if affected else "Accept",
        [ex(r) for r in (missing + dup_rows)[:MAX_EVIDENCE]],
        {"missing": len(missing), "duplicated_ids": sum(1 for c in counts.values() if c > 1)},
    )


def n2_types(rows):
    bad = [r for r in rows if r["type"] not in NETFLIX_TYPES]
    return QualityResult(
        "netflix-02", "Valid content types",
        "type is one of Movie or TV Show.",
        "Structural and domain constraints", "deterministic",
        status_from(len(bad)), len(bad), "critical",
        "Downstream logic (durations, genres) branches on the content type.",
        "Correct" if bad else "Accept",
        [ex(r, "type") for r in bad[:MAX_EVIDENCE]],
        {"observed": dict(Counter(r["type"] for r in rows))},
    )


def n3_duration(rows):
    missing, malformed, cross, plural = [], [], [], []
    for r in rows:
        d = r["duration"]
        if d is None:
            missing.append(r)
            continue
        m = DURATION_RE.match(d)
        if not m:
            malformed.append(r)
            continue
        n, unit = int(m.group(1)), m.group(2)
        if n <= 0:
            malformed.append(r)
        elif (r["type"] == "Movie") != (unit == "min"):
            cross.append(r)
        elif unit.startswith("Season") and (unit == "Seasons") != (n > 1):
            plural.append(r)
    hard = missing + malformed + cross
    duration_in_rating = [r for r in missing if r["rating"] and DURATION_RE.match(r["rating"])]
    return QualityResult(
        "netflix-03", "Duration consistency",
        "Movies have durations in minutes; TV Shows in seasons; values are well formed.",
        "Cross-field consistency", "deterministic",
        status_from(len(hard), len(plural)), len(hard) + len(plural), "high",
        "Duration units must agree with the content type to be comparable; missing or "
        "malformed durations cannot be used in runtime analyses.",
        "Correct (check whether the duration was shifted into another column)" if hard else
        ("Investigate manually" if plural else "Accept"),
        [ex(r, "type", "duration", "rating") for r in (hard + plural)[:MAX_EVIDENCE]],
        {
            "missing": len(missing), "malformed": len(malformed), "cross_type": len(cross),
            "season_plural_mismatch": len(plural),
            "missing_with_duration_like_rating": len(duration_in_rating),
        },
    )


def n4_release_year(rows):
    invalid, years = [], []
    for r in rows:
        y = r["release_year"]
        try:
            y = int(y)
        except (TypeError, ValueError):
            invalid.append(r)
            continue
        if y > OBSERVATION_END_YEAR or y < EARLIEST_PLAUSIBLE_YEAR:
            invalid.append(r)
        else:
            years.append((y, r))
    ys = sorted(y for y, _ in years)

    def q(p):
        pos = (len(ys) - 1) * p
        lo = math.floor(pos)
        return ys[lo] + (ys[min(lo + 1, len(ys) - 1)] - ys[lo]) * (pos - lo)

    q1, q3 = q(0.25), q(0.75)
    lo_fence, hi_fence = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
    suspicious = [r for y, r in years if y < lo_fence or y > hi_fence]
    return QualityResult(
        "netflix-04", "Plausible release years",
        f"release_year is an integer in [{EARLIEST_PLAUSIBLE_YEAR}, {OBSERVATION_END_YEAR}]; "
        "Tukey outliers are flagged as suspicious.",
        "Structural and domain constraints", "deterministic",
        status_from(len(invalid), len(suspicious)), len(invalid) + len(suspicious),
        "high" if invalid else "low",
        "Years outside the observation period or before cinema existed are errors; "
        "statistically old titles are plausible (catalogue classics) but worth review.",
        "Reject" if invalid else ("Accept with a documented exception" if suspicious else "Accept"),
        [ex(r, "title", "release_year") for r in (invalid + suspicious)[:MAX_EVIDENCE]],
        {"invalid": len(invalid), "suspicious_old_or_new": len(suspicious),
         "tukey_fences": [lo_fence, hi_fence]},
    )


def parse_date_added(text):
    try:
        return datetime.strptime(text, DATE_ADDED_FORMAT).date()
    except (TypeError, ValueError):
        return None


def n5_chronology(rows):
    unchecked, before = [], []
    for r in rows:
        d = parse_date_added(r["date_added"])
        try:
            y = int(r["release_year"])
        except (TypeError, ValueError):
            y = None
        if d is None or y is None:
            unchecked.append(r)
        elif d.year < y:
            before.append(r)
    checked = len(rows) - len(unchecked)
    status = INCONCLUSIVE if checked == 0 else status_from(0, len(before))
    return QualityResult(
        "netflix-05", "Netflix addition chronology",
        "date_added is not earlier than the release year (compared at year granularity).",
        "Cross-field consistency", "deterministic",
        status, len(before), "medium",
        "A title cannot normally be added to the catalogue before it was released; "
        "exceptions exist (pre-release deals, wrong release_year of a remake/season).",
        "Investigate manually" if before else "Accept",
        [ex(r, "title", "type", "date_added", "release_year") for r in before[:MAX_EVIDENCE]],
        {"checked": checked, "unchecked": len(unchecked),
         "unchecked_missing_date": sum(1 for r in unchecked if r["date_added"] is None),
         "added_before_release": len(before)},
    )


def n6_ratings(rows):
    missing = [r for r in rows if r["rating"] is None]
    unknown = [r for r in rows if r["rating"] is not None and r["rating"] not in RECOGNISED_RATINGS]
    duration_like = [r for r in unknown if DURATION_RE.match(r["rating"])]
    return QualityResult(
        "netflix-06", "Valid maturity ratings",
        "rating belongs to the US film (MPA) or TV Parental Guidelines systems.",
        "Structural and domain constraints", "deterministic",
        status_from(len(unknown)), len(unknown), "high",
        "Unrecognised ratings break audience filtering; duration-like values indicate a "
        "column shift during data entry or export.",
        "Correct (move duration-like values to duration)" if duration_like else
        ("Investigate manually" if unknown else "Accept"),
        [ex(r, "type", "rating", "duration") for r in unknown[:MAX_EVIDENCE]],
        {"missing": len(missing), "unknown": len(unknown), "duration_like": len(duration_like),
         "unknown_values": sorted({r["rating"] for r in unknown})},
    )


def split_list(text):
    return [e.strip() for e in text.split(",")]


def n7_genres(rows):
    missing, empty_elem, dup_elem, junk = [], [], [], []
    labels = Counter()
    for r in rows:
        if r["listed_in"] is None:
            missing.append(r)
            continue
        elems = split_list(r["listed_in"])
        labels.update(e for e in elems if e)
        if any(e == "" for e in elems):
            empty_elem.append(r)
        if len([e for e in elems if e]) != len({e for e in elems if e}):
            dup_elem.append(r)
        if any(e and (len(e) < 3 or not re.search(r"[A-Za-z]", e)) for e in elems):
            junk.append(r)
    hard = {id(r): r for r in missing + empty_elem + junk}
    soft = [r for r in dup_elem if id(r) not in hard]
    return QualityResult(
        "netflix-07", "Genre completeness and validity",
        "listed_in is populated; its comma-separated labels are non-empty, meaningful and not repeated.",
        "Duplicate and completeness checks", "deterministic",
        status_from(len(hard), len(soft)), len(hard) + len(soft), "medium",
        "Genre labels are used for grouping and recommendation; empty or repeated labels "
        "distort genre counts.",
        "Correct" if hard or soft else "Accept",
        [ex(r, "listed_in") for r in (list(hard.values()) + soft)[:MAX_EVIDENCE]],
        {"missing": len(missing), "empty_elements": len(empty_elem),
         "duplicated_labels": len(dup_elem), "meaningless_labels": len(junk),
         "distinct_labels": len(labels),
         "rare_labels": sorted(l for l, c in labels.items() if c == 1)[:20]},
    )


def canonical(name):
    return re.sub(r"[^a-z]", "", name.lower())


def n8_countries(rows):
    empty_elem, dup_elem, malformed = [], [], []
    variants = defaultdict(set)
    present = 0
    for r in rows:
        c = r["country"]
        if c is None:
            continue
        present += 1
        elems = split_list(c)
        if any(e == "" for e in elems):
            empty_elem.append(r)
        names = [e for e in elems if e]
        if len(names) != len(set(names)):
            dup_elem.append(r)
        if any(not re.fullmatch(r"[^\W\d_][\w .'&()\-]*", e) for e in names):
            malformed.append(r)
        for e in names:
            variants[canonical(e)].add(e)
    inconsistent = {k: sorted(v) for k, v in variants.items() if len(v) > 1}
    inconsistent_rows = [r for r in rows if r["country"] and any(
        canonical(e) in inconsistent for e in split_list(r["country"]) if e)]
    flagged = {id(r): r for r in empty_elem + dup_elem + malformed + inconsistent_rows}
    return QualityResult(
        "netflix-08", "Country and production consistency",
        "Multi-country entries have no empty elements, repeats, malformed or inconsistently spelled names.",
        "Cross-field consistency", "deterministic",
        status_from(0, len(flagged)), len(flagged), "medium",
        "Inconsistent country representation splits one country into several groups in "
        "per-country statistics; missing country is reported but not an error.",
        "Correct (normalise the list separator and names)" if flagged else "Accept",
        [ex(r, "country") for r in list(flagged.values())[:MAX_EVIDENCE]],
        {"missing": len(rows) - present, "empty_elements": len(empty_elem),
         "duplicated_countries": len(dup_elem), "malformed_names": len(malformed),
         "inconsistent_spellings": inconsistent, "distinct_countries": len(variants)},
    )


def norm_title(t):
    return re.sub(r"\s+", " ", t).strip().casefold()


def n9_duplicates(rows):
    content_cols = [c for c in rows[0] if c != "show_id"]
    exact = Counter(tuple(r[c] for c in content_cols) for r in rows)
    exact_rows = sum(c - 1 for c in exact.values() if c > 1)
    by_title = defaultdict(list)
    for r in rows:
        by_title[norm_title(r["title"])].append(r)
    groups = {t: rs for t, rs in by_title.items() if len(rs) > 1}
    probable, different = {}, {}
    for t, rs in groups.items():
        keys = {(r["type"], r["release_year"]) for r in rs}
        (probable if len(keys) < len(rs) else different)[t] = rs
    affected = sum(len(rs) for rs in probable.values()) + exact_rows
    return QualityResult(
        "netflix-09", "Duplicate content detection",
        "Exact duplicates (all fields but show_id) and titles shared by several records, "
        "split into probable duplicates (same type and release year) and different productions.",
        "Duplicate and completeness checks", "deterministic",
        status_from(exact_rows, len(groups)), affected + sum(len(rs) for rs in different.values()),
        "medium",
        "Duplicates inflate catalogue counts; but different productions can share a title, so "
        "records are never deleted automatically.",
        "Investigate manually" if groups or exact_rows else "Accept",
        [{"title": t, "records": [ex(r, "type", "release_year", "country") for r in rs]}
         for t, rs in list((probable | different).items())[:MAX_EVIDENCE]],
        {"exact_duplicates": exact_rows, "shared_title_groups": len(groups), "shared_titles": sorted(groups),
         "probable_duplicate_groups": sorted(probable), "different_production_groups": len(different)},
    )


TV_GENRE = re.compile(r"\bTV\b")
MOVIE_GENRE = re.compile(r"\bMovies\b")
SERIES_WORDS = re.compile(r"\b(this series|the series|docuseries|seasons?\b \d|episodes?)\b", re.I)
KIDS_GENRES = {"Kids' TV", "Children & Family Movies"}
ADULT_RATINGS = {"R", "NC-17", "TV-MA"}


def n10_coherence(rows):
    flags = defaultdict(list)
    for r in rows:
        genres = split_list(r["listed_in"]) if r["listed_in"] else []
        if r["type"] == "Movie" and any(TV_GENRE.search(g) for g in genres):
            flags["movie_with_tv_genre"].append(r)
        if r["type"] == "TV Show" and any(MOVIE_GENRE.search(g) for g in genres):
            flags["tv_show_with_movie_genre"].append(r)
        if r["type"] == "Movie" and r["description"] and SERIES_WORDS.search(r["description"]):
            flags["movie_described_as_series"].append(r)
        if r["rating"] in ADULT_RATINGS and KIDS_GENRES & set(genres):
            flags["kids_genre_with_adult_rating"].append(r)
    flagged = {id(r): r for rs in flags.values() for r in rs}
    return QualityResult(
        "netflix-10", "Metadata coherence",
        "Heuristic semantic checks: genre family vs type, series vocabulary in movie "
        "descriptions, children's genres with adult ratings.",
        "Semantic and analytical validation", "semantic",
        status_from(0, len(flagged)), len(flagged), "low",
        "Contradictory attribute combinations suggest mis-typed records; the heuristics have "
        "false positives (e.g. a film about a TV series) and need human review.",
        "Investigate manually" if flagged else "Accept",
        [{"reason": k, **ex(r, "type", "rating", "listed_in", "description")}
         for k, rs in flags.items() for r in rs[:2]][:MAX_EVIDENCE],
        {k: len(v) for k, v in flags.items()},
    )


NETFLIX_CHECKS = [n1_unique_ids, n2_types, n3_duration, n4_release_year, n5_chronology,
                  n6_ratings, n7_genres, n8_countries, n9_duplicates, n10_coherence]


# --------------------------------------------------------------------------- #
# Students
# --------------------------------------------------------------------------- #

SCORES = ["math score", "reading score", "writing score"]
DEMOGRAPHICS = ["gender", "race/ethnicity", "parental level of education", "lunch", "test preparation course"]
SMALL_GROUP = 30
LARGE_EFFECT = 0.8


def sx(r, *cols):
    return {c: r[c] for c in cols}


def s1_score_range(raw_rows):
    bad = []
    for i, r in enumerate(raw_rows):
        for s in SCORES:
            try:
                v = float(r[s])
            except (TypeError, ValueError):
                bad.append((i, s, r[s]))
                continue
            if not (0 <= v <= 100) or v != int(v):
                bad.append((i, s, r[s]))
    rows_hit = len({i for i, _, _ in bad})
    return QualityResult(
        "students-01", "Score range validity",
        "math, reading and writing scores are integers within 0-100.",
        "Structural and domain constraints", "deterministic",
        status_from(rows_hit), rows_hit, "critical",
        "Scores outside the scale are impossible and corrupt every aggregate.",
        "Reject" if bad else "Accept",
        [{"row": i, "column": s, "value": v} for i, s, v in bad[:MAX_EVIDENCE]],
        {"invalid_cells": len(bad)},
    )


def s2_categories(records, raw_records, domains):
    invalid, padded = [], []
    for i, (r, raw) in enumerate(zip(records, raw_records)):
        for c, allowed in domains.items():
            if r[c] not in allowed:
                invalid.append((i, c, raw[c]))
            elif raw[c] != raw[c].strip():
                padded.append((i, c, raw[c]))
    hard = {i for i, _, _ in invalid}
    soft = {i for i, _, _ in padded} - hard
    return QualityResult(
        "students-02", "Categorical domain validity",
        "Demographic and course attributes take only the recognised categories; stray "
        "surrounding whitespace is a warning.",
        "Structural and domain constraints", "deterministic",
        status_from(len(hard), len(soft)), len(hard) + len(soft), "high" if hard else "low",
        "Unexpected categories create spurious groups in every comparison; padded values "
        "only do so for code that does not trim.",
        "Correct" if invalid or padded else "Accept",
        [{"row": i, "column": c, "value": v} for i, c, v in (invalid + padded)[:MAX_EVIDENCE]],
        {"domains": {c: sorted(v) for c, v in domains.items()},
         "invalid_cells": len(invalid), "whitespace_cells": len(padded)},
    )


def s3_missing(records):
    cols = DEMOGRAPHICS + SCORES
    per_col = {c: sum(r[c] is None for r in records) for c in cols}
    rows_hit = sum(any(r[c] is None for c in cols) for r in records)
    by_group = {}
    for g in DEMOGRAPHICS:
        groups = defaultdict(lambda: [0, 0])
        for r in records:
            groups[r[g]][0] += 1
            groups[r[g]][1] += any(r[c] is None for c in cols)
        by_group[g] = {k: round(m / n, 4) for k, (n, m) in groups.items()}
    return QualityResult(
        "students-03", "Missing student attributes",
        "Quantify missing values per attribute and check whether missingness concentrates in groups.",
        "Duplicate and completeness checks", "deterministic",
        status_from(0, rows_hit), rows_hit, "medium",
        "Missing values must be reported, not silently imputed; concentrated missingness biases group comparisons.",
        "Investigate manually" if rows_hit else "Accept",
        [sx(r, *cols) for r in records if any(r[c] is None for c in cols)][:MAX_EVIDENCE],
        {"missing_per_column": per_col, "missing_row_rate_by_group": by_group},
    )


def s4_duplicates(records, tolerance=1):
    cols = DEMOGRAPHICS + SCORES
    exact = Counter(tuple(r[c] for c in cols) for r in records)
    exact_rows = sum(c - 1 for c in exact.values() if c > 1)
    by_demo = defaultdict(list)
    for r in records:
        by_demo[tuple(r[c] for c in DEMOGRAPHICS)].append(r)
    near = []
    for rs in by_demo.values():
        for a, b in combinations(rs, 2):
            diffs = [abs(a[s] - b[s]) for s in SCORES]
            if max(diffs) <= tolerance and any(diffs):
                near.append((a, b))
    return QualityResult(
        "students-04", "Duplicate student records",
        f"Exact duplicates over all attributes, and near duplicates (same demographics, "
        f"every score within {tolerance} point).",
        "Duplicate and completeness checks", "deterministic",
        status_from(exact_rows, len(near)), exact_rows + len({id(x) for p in near for x in p}), "medium",
        "Rows are records, not necessarily unique students (metadata note): repeats may be "
        "real coincidences, so they are reported, not removed.",
        "Investigate manually" if exact_rows or near else "Accept",
        [{"a": sx(a, *cols), "b": sx(b, *cols)} for a, b in near[:MAX_EVIDENCE]],
        {"exact_duplicates": exact_rows, "near_duplicate_pairs": len(near)},
    )


def s5_cross_subject(records, z=3.0):
    identical = [r for r in records if len({r[s] for s in SCORES}) == 1]
    extreme = defaultdict(list)
    stats = {}
    for a, b in combinations(SCORES, 2):
        d = [r[a] - r[b] for r in records]
        m, s = mean(d), sd(d)
        stats[f"{a} - {b}"] = {"mean": round(m, 3), "sd": round(s, 3)}
        for r, v in zip(records, d):
            if s and abs(v - m) > z * s:
                extreme[id(r)].append(f"{a} - {b} = {v}")
    by_id = {id(r): r for r in records}
    corr = {f"{a} ~ {b}": round(pearson([r[a] for r in records], [r[b] for r in records]), 3)
            for a, b in combinations(SCORES, 2)}
    identical_rate = len(identical) / len(records)
    flagged = len(extreme) + (len(identical) if identical_rate > 0.05 else 0)
    return QualityResult(
        "students-05", "Cross-subject score consistency",
        f"Flag score pairs whose difference lies more than {z} SD from the mean difference, "
        "and an unusually high share (>5%) of identical scores across all subjects.",
        "Cross-field consistency", "statistical",
        status_from(0, flagged), flagged, "low",
        "Extreme gaps between subjects or many identical triples can indicate entry errors "
        "or copied values, but can also be genuine.",
        "Investigate manually" if flagged else "Accept",
        [{**sx(by_id[k], *SCORES), "reason": v} for k, v in list(extreme.items())[:MAX_EVIDENCE]],
        {"identical_triples": len(identical), "identical_rate": round(identical_rate, 4),
         "extreme_difference_records": len(extreme), "difference_stats": stats, "correlations": corr},
    )


def pearson(x, y):
    mx, my = mean(x), mean(y)
    sxy = math.fsum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = math.fsum((a - mx) ** 2 for a in x)
    syy = math.fsum((b - my) ** 2 for b in y)
    return sxy / math.sqrt(sxx * syy)


def two_group_comparison(records, col, a, b, test_id, name, description, caveat):
    comps = {}
    large = []
    for s in SCORES:
        xa = [r[s] for r in records if r[col] == a]
        xb = [r[s] for r in records if r[col] == b]
        d = cohens_d(xa, xb)
        t, p = welch(xa, xb)
        comps[s] = {"mean_difference": round(mean(xa) - mean(xb), 3), "cohens_d": round(d, 3),
                    "effect": effect_label(d), "welch_t": round(t, 3), "p_normal_approx": p}
        if abs(d) >= LARGE_EFFECT:
            large.append(s)
    signs = {math.copysign(1, c["mean_difference"]) for c in comps.values() if c["mean_difference"]}
    return QualityResult(
        test_id, name, description, "Semantic and analytical validation", "statistical",
        status_from(0, len(large)), 0, "low",
        caveat + " Large effects (|d| >= 0.8) are flagged as unusually strong.",
        "Accept with a documented exception" if large else "Accept",
        [{"subject": s, **comps[s]} for s in SCORES],
        {"groups": group_summary(records, col, SCORES), "comparison": comps,
         "direction": "consistent across subjects" if len(signs) <= 1 else "subject-specific",
         "unusually_strong": large},
    )


def s6_test_prep(records):
    return two_group_comparison(
        records, "test preparation course", "completed", "none", "students-06",
        "Test preparation and performance",
        "Compare score distributions of students who completed the preparation course and those who did not.",
        "Observed differences are associations; completion is not randomised, so no causal claim is made.",
    )


def s7_parental_education(records):
    col = "parental level of education"
    summary = group_summary(records, col, SCORES)
    small = [g for g, v in summary.items() if v["n"] < SMALL_GROUP]
    eta = {}
    for s in SCORES:
        groups = defaultdict(list)
        for r in records:
            groups[r[col]].append(r[s])
        eta[s] = round(eta_squared(list(groups.values())), 4)
    large = [s for s, e in eta.items() if e >= 0.14]
    ranking = {s: sorted(summary, key=lambda g: -summary[g][s]["mean"]) for s in SCORES}
    return QualityResult(
        "students-07", "Parental education and performance",
        "Compare average scores and distributions across parental education categories.",
        "Semantic and analytical validation", "statistical",
        status_from(0, len(small) + len(large)), sum(summary[g]["n"] for g in small), "low",
        "Group differences are descriptive; small groups (< 30) make means unstable, and a "
        "large eta² (>= 0.14) would be unusually strong for a background variable.",
        "Accept with a documented exception" if small or large else "Accept",
        [{"subject": s, "eta_squared": eta[s], "ranking": ranking[s]} for s in SCORES],
        {"groups": summary, "eta_squared": eta, "small_groups": small, "unusually_strong": large},
    )


def s8_lunch(records):
    return two_group_comparison(
        records, "lunch", "standard", "free/reduced", "students-08",
        "Lunch status and performance",
        "Compare scores of students with standard and free/reduced lunch.",
        "Lunch status is only a proxy for socioeconomic status; associations are not causal.",
    )


def s9_gender(records):
    return two_group_comparison(
        records, "gender", "female", "male", "students-09",
        "Gender and subject performance",
        "Compare per-subject score distributions across genders and whether differences are subject-specific.",
        "Demographic differences are not data errors and are not causal statements.",
    )


def s10_sample_adequacy(records):
    n = len(records)
    race = Counter(r["race/ethnicity"] for r in records)
    k = len(race)
    under = sorted(g for g, c in race.items() if c / n < 0.5 / k)
    cells = Counter((r["gender"], r["lunch"], r["parental level of education"]) for r in records)
    genders = sorted({r["gender"] for r in records})
    lunches = sorted({r["lunch"] for r in records})
    edus = sorted({r["parental level of education"] for r in records})
    all_cells = {(g, l, e): cells.get((g, l, e), 0) for g in genders for l in lunches for e in edus}
    small = {" | ".join(c): v for c, v in all_cells.items() if v < SMALL_GROUP}
    empty = [c for c, v in all_cells.items() if v == 0]
    flagged = len(under) + len(small)
    return QualityResult(
        "students-10", "Group-level sample adequacy and bias",
        "Distribution over race/ethnicity groups and over gender x lunch x parental education cells.",
        "Semantic and analytical validation", "statistical",
        status_from(0, flagged), sum(small.values()), "medium",
        f"Groups below half of an even share, and cells with fewer than {SMALL_GROUP} records, "
        "give unstable estimates; comparisons involving them can mislead.",
        "Accept with a documented exception (report subgroup sizes, avoid conclusions on small cells)"
        if flagged else "Accept",
        [{"cell": c, "n": v} for c, v in sorted(small.items(), key=lambda kv: kv[1])[:MAX_EVIDENCE]],
        {"race_shares": {g: round(c / n, 4) for g, c in sorted(race.items())},
         "underrepresented_race_groups": under, "cells": len(all_cells), "small_cells": len(small),
         "empty_cells": len(empty), "smallest_cell": min(all_cells.values())},
    )


# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #

REPORT_DIR = Path(__file__).resolve().parent.parent / "reports"


def write_report(name: str, results: list[QualityResult]) -> None:
    REPORT_DIR.mkdir(exist_ok=True)
    data = [asdict(r) for r in sorted(results, key=lambda r: r.test_id)]
    (REPORT_DIR / f"{name}.json").write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    lines = [f"# Data-quality report: {name}", "",
             "| ID | Test | Kind | Status | Affected | Severity | Suggested action |",
             "|---|---|---|---|---|---|---|"]
    for r in data:
        lines.append(f"| {r['test_id']} | {r['name']} | {r['kind']} | **{r['status']}** | "
                     f"{r['affected']} | {r['severity']} | {r['suggested_action']} |")
    for r in data:
        lines += ["", f"## {r['test_id']}: {r['name']}", "", r["description"], "",
                  f"*Explanation:* {r['explanation']}", "",
                  "```json", json.dumps({"details": r["details"], "evidence": r["evidence"]},
                                        indent=2, default=str, ensure_ascii=False), "```"]
    (REPORT_DIR / f"{name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
