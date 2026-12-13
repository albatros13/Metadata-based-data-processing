"""Processing tests for "netflix_titles" (netflix_titles.csv).

These are the tasks a remote data user would write having seen only the
metadata. Expected numbers come from the metadata (the comment says which
annotation). Tests marked ``inferred`` rest on a format guessed from the
sample values in the frequency lists, not on an explicit metadata claim;
they measure whether the samples were representative.
"""

import re
from collections import Counter
from datetime import date, datetime

import pytest

from conftest import table_by_title

TITLE = "netflix_titles.csv"
inferred = pytest.mark.inferred

RATINGS = {
    "TV-MA": 3207, "TV-14": 2160, "TV-PG": 863, "R": 799, "PG-13": 490, "TV-Y7": 334,
    "TV-Y": 307, "PG": 287, "TV-G": 220, "NR": 80, "G": 41, "TV-Y7-FV": 6, "NC-17": 3,
    "UR": 3, "66 min": 1, "74 min": 1, "84 min": 1,
}
DURATION_RE = re.compile(r"^(\d+) (min|Seasons?)$")


@pytest.fixture(scope="module")
def titles():
    meta, table = table_by_title(TITLE)
    return table.records()


def count(rows, pred):
    return sum(1 for r in rows if pred(r))


# --- loading & keys ---------------------------------------------------------


def test_row_count(titles):
    assert len(titles) == 8807


def test_show_id_is_a_key(titles):
    ids = [r["show_id"] for r in titles]
    assert None not in ids
    assert len(set(ids)) == len(ids)  # unique_count == row_count


@inferred
def test_show_id_format(titles):
    # samples are s1, s10, s100 ...; lengths 2..5
    assert all(re.fullmatch(r"s\d{1,4}", r["show_id"]) for r in titles)


def test_titles_unique_except_one(titles):
    dup = {t: c for t, c in Counter(r["title"] for r in titles).items() if c > 1}
    assert dup == {"Consequences": 2}  # unique_count 8806, mode "Consequences" x2


def test_release_year_is_integer(titles):
    years = [int(r["release_year"]) for r in titles]
    assert min(years) == 1925 and max(years) == 2021


# --- filtering & grouping -------------------------------------------------


def test_type_split(titles):
    assert Counter(r["type"] for r in titles) == {"Movie": 6131, "TV Show": 2676}


def test_titles_with_known_director(titles):
    assert count(titles, lambda r: r["director"] is not None) == 6173


def test_missing_values_per_column(titles):
    missing = {k: count(titles, lambda r, k=k: r[k] is None) for k in titles[0]}
    assert missing == {
        "show_id": 0, "type": 0, "title": 0, "director": 2634, "cast": 825, "country": 831,
        "date_added": 10, "release_year": 0, "rating": 4, "duration": 3, "listed_in": 0, "description": 0,
    }


def test_rating_distribution(titles):
    assert Counter(r["rating"] for r in titles if r["rating"]) == RATINGS


def test_release_year_counts(titles):
    c = Counter(int(r["release_year"]) for r in titles)
    assert (c[2018], c[2017], c[2019], c[2020], c[2021]) == (1147, 1032, 1030, 953, 592)


def test_recent_releases(titles):
    # last release_year histogram bin is [2011.4, 2021]
    assert count(titles, lambda r: int(r["release_year"]) >= 2012) == 7093


def test_releases_before_1973(titles):
    # first five histogram bins end at 1973 (exclusive)
    assert count(titles, lambda r: int(r["release_year"]) < 1973) == 1 + 8 + 7 + 21 + 27


def test_release_year_mean(titles):
    years = [int(r["release_year"]) for r in titles]
    assert sum(years) / len(years) == pytest.approx(2014.1801975701146)


def test_single_country_counts(titles):
    c = Counter(r["country"] for r in titles if r["country"])
    assert c["United States"] == 2818
    assert c["India"] == 972
    assert c["United Kingdom, United States"] == 75


def test_country_cells_are_comma_separated_lists(titles):
    # "United Kingdom, United States" appears as one value, so multi-country cells exist
    exploded = [c.strip() for r in titles if r["country"] for c in r["country"].split(",")]
    per_country = Counter(c for c in exploded if c)
    assert per_country["United States"] >= 2818 + 75 + 73
    assert per_country["United Kingdom"] >= 419 + 75
    assert per_country["Canada"] >= 181 + 73


def test_genre_explode(titles):
    genres = Counter(g.strip() for r in titles for g in r["listed_in"].split(","))
    # "Dramas, International Movies" alone accounts for 362 rows
    assert genres["International Movies"] >= 362 + 274 + 252 + 186 + 180 + 176 + 152 + 134 + 132
    assert genres["Documentaries"] >= 359 + 186


def test_top_director(titles):
    c = Counter(r["director"] for r in titles if r["director"])
    assert c.most_common(1) == [("Rajiv Chilaka", 19)]


# --- parsing text fields ----------------------------------------------------


@inferred
def test_date_added_parses(titles):
    # sample values look like "January 1, 2020"; lengths 11..18
    bad = []
    for r in titles:
        if r["date_added"] is None:
            continue
        try:
            datetime.strptime(r["date_added"], "%B %d, %Y")
        except ValueError:
            bad.append(r["date_added"])
    assert bad == []


@inferred
def test_date_added_by_month(titles):
    added = [datetime.strptime(r["date_added"], "%B %d, %Y").date() for r in titles if r["date_added"]]
    assert len(added) == 8797
    assert Counter(added)[date(2020, 1, 1)] == 110
    assert Counter(added)[date(2019, 11, 1)] == 91


@inferred
def test_duration_format(titles):
    bad = [r["duration"] for r in titles if r["duration"] and not DURATION_RE.match(r["duration"])]
    assert bad == []


@inferred
def test_duration_unit_matches_type(titles):
    mismatched = []
    for r in titles:
        if not r["duration"]:
            continue
        unit = DURATION_RE.match(r["duration"]).group(2)
        expected = "min" if r["type"] == "Movie" else "Season"
        if not unit.startswith(expected):
            mismatched.append((r["show_id"], r["type"], r["duration"]))
    assert mismatched == []


def test_season_counts(titles):
    c = Counter(r["duration"] for r in titles if r["duration"])
    assert (c["1 Season"], c["2 Seasons"], c["3 Seasons"]) == (1793, 425, 199)
    assert c["90 min"] == 152


# --- repairing a quality problem the metadata exposes ----------------------


@inferred
def test_durations_misplaced_in_rating(titles):
    """The rating column contains "66 min", "74 min" and "84 min" and the
    duration column has exactly 3 missing values: the durations were most
    likely shifted into rating. The repair moves them back."""
    shifted = [r for r in titles if r["rating"] and DURATION_RE.match(r["rating"])]
    assert sorted(r["rating"] for r in shifted) == ["66 min", "74 min", "84 min"]
    assert all(r["duration"] is None for r in shifted)
    assert all(r["type"] == "Movie" for r in shifted)

    repaired = []
    for r in titles:
        r = dict(r)
        if r["rating"] and DURATION_RE.match(r["rating"]) and r["duration"] is None:
            r["duration"], r["rating"] = r["rating"], None
        repaired.append(r)
    assert count(repaired, lambda r: r["duration"] is None) == 0
    assert count(repaired, lambda r: r["rating"] is None) == 4 + 3
    assert len({r["rating"] for r in repaired if r["rating"]}) == 14


def test_movie_minutes_distribution(titles):
    minutes = [int(r["duration"].split()[0]) for r in titles if r["duration"] and r["duration"].endswith(" min")]
    c = Counter(minutes)
    assert (c[90], c[93], c[94], c[97]) == (152, 146, 146, 146)
