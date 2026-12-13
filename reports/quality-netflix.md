# Data-quality report: quality-netflix

| ID | Test | Kind | Status | Affected | Severity | Suggested action |
|---|---|---|---|---|---|---|
| netflix-01 | Unique title identifiers | deterministic | **passed** | 0 | critical | Accept |
| netflix-02 | Valid content types | deterministic | **passed** | 0 | critical | Accept |
| netflix-03 | Duration consistency | deterministic | **failed** | 3 | high | Correct (check whether the duration was shifted into another column) |
| netflix-04 | Plausible release years | deterministic | **warning** | 719 | low | Accept with a documented exception |
| netflix-05 | Netflix addition chronology | deterministic | **warning** | 14 | medium | Investigate manually |
| netflix-06 | Valid maturity ratings | deterministic | **failed** | 3 | high | Correct (move duration-like values to duration) |
| netflix-07 | Genre completeness and validity | deterministic | **passed** | 0 | medium | Accept |
| netflix-08 | Country and production consistency | deterministic | **warning** | 7 | medium | Correct (normalise the list separator and names) |
| netflix-09 | Duplicate content detection | deterministic | **failed** | 13 | medium | Investigate manually |
| netflix-10 | Metadata coherence | semantic | **warning** | 12 | low | Investigate manually |

## netflix-01: Unique title identifiers

Every show_id is non-null and identifies exactly one record.

*Explanation:* show_id is the record key; nulls or repeats break joins and deduplication.

```json
{
  "details": {
    "missing": 0,
    "duplicated_ids": 0
  },
  "evidence": []
}
```

## netflix-02: Valid content types

type is one of Movie or TV Show.

*Explanation:* Downstream logic (durations, genres) branches on the content type.

```json
{
  "details": {
    "observed": {
      "Movie": 6131,
      "TV Show": 2676
    }
  },
  "evidence": []
}
```

## netflix-03: Duration consistency

Movies have durations in minutes; TV Shows in seasons; values are well formed.

*Explanation:* Duration units must agree with the content type to be comparable; missing or malformed durations cannot be used in runtime analyses.

```json
{
  "details": {
    "missing": 3,
    "malformed": 0,
    "cross_type": 0,
    "season_plural_mismatch": 0,
    "missing_with_duration_like_rating": 3
  },
  "evidence": [
    {
      "show_id": "s5542",
      "type": "Movie",
      "duration": null,
      "rating": "74 min"
    },
    {
      "show_id": "s5795",
      "type": "Movie",
      "duration": null,
      "rating": "84 min"
    },
    {
      "show_id": "s5814",
      "type": "Movie",
      "duration": null,
      "rating": "66 min"
    }
  ]
}
```

## netflix-04: Plausible release years

release_year is an integer in [1888, 2021]; Tukey outliers are flagged as suspicious.

*Explanation:* Years outside the observation period or before cinema existed are errors; statistically old titles are plausible (catalogue classics) but worth review.

```json
{
  "details": {
    "invalid": 0,
    "suspicious_old_or_new": 719,
    "tukey_fences": [
      2004.0,
      2028.0
    ]
  },
  "evidence": [
    {
      "show_id": "s8",
      "title": "Sankofa",
      "release_year": "1993"
    },
    {
      "show_id": "s23",
      "title": "Avvai Shanmughi",
      "release_year": "1996"
    },
    {
      "show_id": "s25",
      "title": "Jeans",
      "release_year": "1998"
    },
    {
      "show_id": "s27",
      "title": "Minsara Kanavu",
      "release_year": "1997"
    },
    {
      "show_id": "s42",
      "title": "Jaws",
      "release_year": "1975"
    }
  ]
}
```

## netflix-05: Netflix addition chronology

date_added is not earlier than the release year (compared at year granularity).

*Explanation:* A title cannot normally be added to the catalogue before it was released; exceptions exist (pre-release deals, wrong release_year of a remake/season).

```json
{
  "details": {
    "checked": 8797,
    "unchecked": 10,
    "unchecked_missing_date": 10,
    "added_before_release": 14
  },
  "evidence": [
    {
      "show_id": "s1552",
      "title": "Hilda",
      "type": "TV Show",
      "date_added": "December 14, 2020",
      "release_year": "2021"
    },
    {
      "show_id": "s1697",
      "title": "Polly Pocket",
      "type": "TV Show",
      "date_added": "November 15, 2020",
      "release_year": "2021"
    },
    {
      "show_id": "s2921",
      "title": "Love Is Blind",
      "type": "TV Show",
      "date_added": "February 13, 2020",
      "release_year": "2021"
    },
    {
      "show_id": "s3169",
      "title": "Fuller House",
      "type": "TV Show",
      "date_added": "December 6, 2019",
      "release_year": "2020"
    },
    {
      "show_id": "s3288",
      "title": "Maradona in Mexico",
      "type": "TV Show",
      "date_added": "November 13, 2019",
      "release_year": "2020"
    }
  ]
}
```

## netflix-06: Valid maturity ratings

rating belongs to the US film (MPA) or TV Parental Guidelines systems.

*Explanation:* Unrecognised ratings break audience filtering; duration-like values indicate a column shift during data entry or export.

```json
{
  "details": {
    "missing": 4,
    "unknown": 3,
    "duration_like": 3,
    "unknown_values": [
      "66 min",
      "74 min",
      "84 min"
    ]
  },
  "evidence": [
    {
      "show_id": "s5542",
      "type": "Movie",
      "rating": "74 min",
      "duration": null
    },
    {
      "show_id": "s5795",
      "type": "Movie",
      "rating": "84 min",
      "duration": null
    },
    {
      "show_id": "s5814",
      "type": "Movie",
      "rating": "66 min",
      "duration": null
    }
  ]
}
```

## netflix-07: Genre completeness and validity

listed_in is populated; its comma-separated labels are non-empty, meaningful and not repeated.

*Explanation:* Genre labels are used for grouping and recommendation; empty or repeated labels distort genre counts.

```json
{
  "details": {
    "missing": 0,
    "empty_elements": 0,
    "duplicated_labels": 0,
    "meaningless_labels": 0,
    "distinct_labels": 42,
    "rare_labels": []
  },
  "evidence": []
}
```

## netflix-08: Country and production consistency

Multi-country entries have no empty elements, repeats, malformed or inconsistently spelled names.

*Explanation:* Inconsistent country representation splits one country into several groups in per-country statistics; missing country is reported but not an error.

```json
{
  "details": {
    "missing": 831,
    "empty_elements": 7,
    "duplicated_countries": 0,
    "malformed_names": 0,
    "inconsistent_spellings": {},
    "distinct_countries": 122
  },
  "evidence": [
    {
      "show_id": "s194",
      "country": ", South Korea"
    },
    {
      "show_id": "s366",
      "country": ", France, Algeria"
    },
    {
      "show_id": "s1193",
      "country": "United Kingdom,"
    },
    {
      "show_id": "s2225",
      "country": "France, Belgium, Luxembourg, Cambodia,"
    },
    {
      "show_id": "s4654",
      "country": "United States,"
    }
  ]
}
```

## netflix-09: Duplicate content detection

Exact duplicates (all fields but show_id) and titles shared by several records, split into probable duplicates (same type and release year) and different productions.

*Explanation:* Duplicates inflate catalogue counts; but different productions can share a title, so records are never deleted automatically.

```json
{
  "details": {
    "exact_duplicates": 1,
    "shared_title_groups": 6,
    "shared_titles": [
      "consequences",
      "death note",
      "esperando la carroza",
      "fullmetal alchemist",
      "love in a puff",
      "sin senos sí hay paraíso"
    ],
    "probable_duplicate_groups": [
      "consequences",
      "esperando la carroza",
      "love in a puff",
      "sin senos sí hay paraíso"
    ],
    "different_production_groups": 2
  },
  "evidence": [
    {
      "title": "love in a puff",
      "records": [
        {
          "show_id": "s160",
          "type": "Movie",
          "release_year": "2010",
          "country": "Hong Kong"
        },
        {
          "show_id": "s7346",
          "type": "Movie",
          "release_year": "2010",
          "country": "Hong Kong"
        }
      ]
    },
    {
      "title": "esperando la carroza",
      "records": [
        {
          "show_id": "s304",
          "type": "Movie",
          "release_year": "1985",
          "country": "Argentina"
        },
        {
          "show_id": "s6706",
          "type": "Movie",
          "release_year": "1985",
          "country": "Argentina"
        }
      ]
    },
    {
      "title": "sin senos sí hay paraíso",
      "records": [
        {
          "show_id": "s1271",
          "type": "TV Show",
          "release_year": "2018",
          "country": "United States, Colombia"
        },
        {
          "show_id": "s8023",
          "type": "TV Show",
          "release_year": "2018",
          "country": "United States, Colombia"
        }
      ]
    },
    {
      "title": "consequences",
      "records": [
        {
          "show_id": "s3372",
          "type": "Movie",
          "release_year": "2014",
          "country": "Turkey"
        },
        {
          "show_id": "s6530",
          "type": "Movie",
          "release_year": "2014",
          "country": "Turkey"
        }
      ]
    },
    {
      "title": "fullmetal alchemist",
      "records": [
        {
          "show_id": "s5034",
          "type": "Movie",
          "release_year": "2017",
          "country": "Japan"
        },
        {
          "show_id": "s5096",
          "type": "TV Show",
          "release_year": "2003",
          "country": "Japan"
        }
      ]
    }
  ]
}
```

## netflix-10: Metadata coherence

Heuristic semantic checks: genre family vs type, series vocabulary in movie descriptions, children's genres with adult ratings.

*Explanation:* Contradictory attribute combinations suggest mis-typed records; the heuristics have false positives (e.g. a film about a TV series) and need human review.

```json
{
  "details": {
    "movie_described_as_series": 11,
    "kids_genre_with_adult_rating": 1
  },
  "evidence": [
    {
      "reason": "movie_described_as_series",
      "show_id": "s319",
      "type": "Movie",
      "rating": "TV-MA",
      "listed_in": "Documentaries, International Movies",
      "description": "Max S. reveals how he built a drug empire from his childhood bedroom in this story that inspired the series \"How to Sell Drugs Online (Fast).\""
    },
    {
      "reason": "movie_described_as_series",
      "show_id": "s399",
      "type": "Movie",
      "rating": "TV-MA",
      "listed_in": "Horror Movies, International Movies, Thrillers",
      "description": "Tragedy, betrayal and a mysterious discovery fuel a woman's vengeance for the loss of her tribe and family in this special episode of \"Kingdom.\""
    },
    {
      "reason": "kids_genre_with_adult_rating",
      "show_id": "s1031",
      "type": "Movie",
      "rating": "TV-MA",
      "listed_in": "Children & Family Movies, Comedies, Dramas",
      "description": "When their parents' marriage threatens to crumble, the teenage Salazar siblings plot to reconcile them before their 20th wedding anniversary."
    }
  ]
}
```
