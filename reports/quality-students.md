# Data-quality report: quality-students

| ID | Test | Kind | Status | Affected | Severity | Suggested action |
|---|---|---|---|---|---|---|
| students-01 | Score range validity | deterministic | **passed** | 0 | critical | Accept |
| students-02 | Categorical domain validity | deterministic | **passed** | 0 | low | Accept |
| students-03 | Missing student attributes | deterministic | **passed** | 0 | medium | Accept |
| students-04 | Duplicate student records | deterministic | **warning** | 6 | medium | Investigate manually |
| students-05 | Cross-subject score consistency | statistical | **warning** | 2 | low | Investigate manually |
| students-06 | Test preparation and performance | statistical | **passed** | 0 | low | Accept |
| students-07 | Parental education and performance | statistical | **passed** | 0 | low | Accept |
| students-08 | Lunch status and performance | statistical | **passed** | 0 | low | Accept |
| students-09 | Gender and subject performance | statistical | **passed** | 0 | low | Accept |
| students-10 | Group-level sample adequacy and bias | statistical | **warning** | 128 | medium | Accept with a documented exception (report subgroup sizes, avoid conclusions on small cells) |

## students-01: Score range validity

math, reading and writing scores are integers within 0-100.

*Explanation:* Scores outside the scale are impossible and corrupt every aggregate.

```json
{
  "details": {
    "invalid_cells": 0
  },
  "evidence": []
}
```

## students-02: Categorical domain validity

Demographic and course attributes take only the recognised categories; stray surrounding whitespace is a warning.

*Explanation:* Unexpected categories create spurious groups in every comparison; padded values only do so for code that does not trim.

```json
{
  "details": {
    "domains": {
      "gender": [
        "female",
        "male"
      ],
      "race/ethnicity": [
        "group A",
        "group B",
        "group C",
        "group D",
        "group E"
      ],
      "parental level of education": [
        "associate's degree",
        "bachelor's degree",
        "high school",
        "master's degree",
        "some college",
        "some high school"
      ],
      "lunch": [
        "free/reduced",
        "standard"
      ],
      "test preparation course": [
        "completed",
        "none"
      ]
    },
    "invalid_cells": 0,
    "whitespace_cells": 0
  },
  "evidence": []
}
```

## students-03: Missing student attributes

Quantify missing values per attribute and check whether missingness concentrates in groups.

*Explanation:* Missing values must be reported, not silently imputed; concentrated missingness biases group comparisons.

```json
{
  "details": {
    "missing_per_column": {
      "gender": 0,
      "race/ethnicity": 0,
      "parental level of education": 0,
      "lunch": 0,
      "test preparation course": 0,
      "math score": 0,
      "reading score": 0,
      "writing score": 0
    },
    "missing_row_rate_by_group": {
      "gender": {
        "female": 0.0,
        "male": 0.0
      },
      "race/ethnicity": {
        "group B": 0.0,
        "group C": 0.0,
        "group A": 0.0,
        "group D": 0.0,
        "group E": 0.0
      },
      "parental level of education": {
        "bachelor's degree": 0.0,
        "some college": 0.0,
        "master's degree": 0.0,
        "associate's degree": 0.0,
        "high school": 0.0,
        "some high school": 0.0
      },
      "lunch": {
        "standard": 0.0,
        "free/reduced": 0.0
      },
      "test preparation course": {
        "none": 0.0,
        "completed": 0.0
      }
    }
  },
  "evidence": []
}
```

## students-04: Duplicate student records

Exact duplicates over all attributes, and near duplicates (same demographics, every score within 1 point).

*Explanation:* Rows are records, not necessarily unique students (metadata note): repeats may be real coincidences, so they are reported, not removed.

```json
{
  "details": {
    "exact_duplicates": 0,
    "near_duplicate_pairs": 3
  },
  "evidence": [
    {
      "a": {
        "gender": "female",
        "race/ethnicity": "group C",
        "parental level of education": "some college",
        "lunch": "standard",
        "test preparation course": "completed",
        "math score": 69,
        "reading score": 90,
        "writing score": 88
      },
      "b": {
        "gender": "female",
        "race/ethnicity": "group C",
        "parental level of education": "some college",
        "lunch": "standard",
        "test preparation course": "completed",
        "math score": 70,
        "reading score": 89,
        "writing score": 88
      }
    },
    {
      "a": {
        "gender": "female",
        "race/ethnicity": "group C",
        "parental level of education": "associate's degree",
        "lunch": "standard",
        "test preparation course": "none",
        "math score": 65,
        "reading score": 77,
        "writing score": 74
      },
      "b": {
        "gender": "female",
        "race/ethnicity": "group C",
        "parental level of education": "associate's degree",
        "lunch": "standard",
        "test preparation course": "none",
        "math score": 66,
        "reading score": 77,
        "writing score": 73
      }
    },
    {
      "a": {
        "gender": "female",
        "race/ethnicity": "group C",
        "parental level of education": "bachelor's degree",
        "lunch": "free/reduced",
        "test preparation course": "none",
        "math score": 44,
        "reading score": 63,
        "writing score": 62
      },
      "b": {
        "gender": "female",
        "race/ethnicity": "group C",
        "parental level of education": "bachelor's degree",
        "lunch": "free/reduced",
        "test preparation course": "none",
        "math score": 43,
        "reading score": 62,
        "writing score": 61
      }
    }
  ]
}
```

## students-05: Cross-subject score consistency

Flag score pairs whose difference lies more than 3.0 SD from the mean difference, and an unusually high share (>5%) of identical scores across all subjects.

*Explanation:* Extreme gaps between subjects or many identical triples can indicate entry errors or copied values, but can also be genuine.

```json
{
  "details": {
    "identical_triples": 5,
    "identical_rate": 0.005,
    "extreme_difference_records": 2,
    "difference_stats": {
      "math score - reading score": {
        "mean": -3.08,
        "sd": 9.005
      },
      "math score - writing score": {
        "mean": -1.965,
        "sd": 9.537
      },
      "reading score - writing score": {
        "mean": 1.115,
        "sd": 4.528
      }
    },
    "correlations": {
      "math score ~ reading score": 0.818,
      "math score ~ writing score": 0.803,
      "reading score ~ writing score": 0.955
    }
  },
  "evidence": [
    {
      "math score": 64,
      "reading score": 60,
      "writing score": 74,
      "reason": [
        "reading score - writing score = -14"
      ]
    },
    {
      "math score": 59,
      "reading score": 54,
      "writing score": 67,
      "reason": [
        "reading score - writing score = -13"
      ]
    }
  ]
}
```

## students-06: Test preparation and performance

Compare score distributions of students who completed the preparation course and those who did not.

*Explanation:* Observed differences are associations; completion is not randomised, so no causal claim is made. Large effects (|d| >= 0.8) are flagged as unusually strong.

```json
{
  "details": {
    "groups": {
      "completed": {
        "n": 358,
        "math score": {
          "mean": 69.696,
          "sd": 14.445,
          "median": 69.0
        },
        "reading score": {
          "mean": 73.894,
          "sd": 13.638,
          "median": 75.0
        },
        "writing score": {
          "mean": 74.419,
          "sd": 13.375,
          "median": 76.0
        }
      },
      "none": {
        "n": 642,
        "math score": {
          "mean": 64.078,
          "sd": 15.192,
          "median": 64.0
        },
        "reading score": {
          "mean": 66.534,
          "sd": 14.464,
          "median": 67.0
        },
        "writing score": {
          "mean": 64.505,
          "sd": 15.0,
          "median": 65.0
        }
      }
    },
    "comparison": {
      "math score": {
        "mean_difference": 5.618,
        "cohens_d": 0.376,
        "effect": "small",
        "welch_t": 5.787,
        "p_normal_approx": 7.166176054820926e-09
      },
      "reading score": {
        "mean_difference": 7.36,
        "cohens_d": 0.519,
        "effect": "medium",
        "welch_t": 8.004,
        "p_normal_approx": 1.2031193374300342e-15
      },
      "writing score": {
        "mean_difference": 9.914,
        "cohens_d": 0.687,
        "effect": "medium",
        "welch_t": 10.753,
        "p_normal_approx": 5.767040125944399e-27
      }
    },
    "direction": "consistent across subjects",
    "unusually_strong": []
  },
  "evidence": [
    {
      "subject": "math score",
      "mean_difference": 5.618,
      "cohens_d": 0.376,
      "effect": "small",
      "welch_t": 5.787,
      "p_normal_approx": 7.166176054820926e-09
    },
    {
      "subject": "reading score",
      "mean_difference": 7.36,
      "cohens_d": 0.519,
      "effect": "medium",
      "welch_t": 8.004,
      "p_normal_approx": 1.2031193374300342e-15
    },
    {
      "subject": "writing score",
      "mean_difference": 9.914,
      "cohens_d": 0.687,
      "effect": "medium",
      "welch_t": 10.753,
      "p_normal_approx": 5.767040125944399e-27
    }
  ]
}
```

## students-07: Parental education and performance

Compare average scores and distributions across parental education categories.

*Explanation:* Group differences are descriptive; small groups (< 30) make means unstable, and a large eta² (>= 0.14) would be unusually strong for a background variable.

```json
{
  "details": {
    "groups": {
      "associate's degree": {
        "n": 222,
        "math score": {
          "mean": 67.883,
          "sd": 15.112,
          "median": 67.0
        },
        "reading score": {
          "mean": 70.928,
          "sd": 13.869,
          "median": 72.5
        },
        "writing score": {
          "mean": 69.896,
          "sd": 14.311,
          "median": 70.5
        }
      },
      "bachelor's degree": {
        "n": 118,
        "math score": {
          "mean": 69.39,
          "sd": 14.944,
          "median": 68.0
        },
        "reading score": {
          "mean": 73.0,
          "sd": 14.285,
          "median": 73.0
        },
        "writing score": {
          "mean": 73.381,
          "sd": 14.728,
          "median": 74.0
        }
      },
      "high school": {
        "n": 196,
        "math score": {
          "mean": 62.138,
          "sd": 14.54,
          "median": 63.0
        },
        "reading score": {
          "mean": 64.704,
          "sd": 14.132,
          "median": 66.0
        },
        "writing score": {
          "mean": 62.449,
          "sd": 14.086,
          "median": 64.0
        }
      },
      "master's degree": {
        "n": 59,
        "math score": {
          "mean": 69.746,
          "sd": 15.154,
          "median": 73
        },
        "reading score": {
          "mean": 75.373,
          "sd": 13.775,
          "median": 76
        },
        "writing score": {
          "mean": 75.678,
          "sd": 13.731,
          "median": 75
        }
      },
      "some college": {
        "n": 226,
        "math score": {
          "mean": 67.128,
          "sd": 14.313,
          "median": 67.5
        },
        "reading score": {
          "mean": 69.46,
          "sd": 14.057,
          "median": 70.5
        },
        "writing score": {
          "mean": 68.841,
          "sd": 15.012,
          "median": 70.0
        }
      },
      "some high school": {
        "n": 179,
        "math score": {
          "mean": 63.497,
          "sd": 15.928,
          "median": 65
        },
        "reading score": {
          "mean": 66.939,
          "sd": 15.479,
          "median": 67
        },
        "writing score": {
          "mean": 64.888,
          "sd": 15.736,
          "median": 66
        }
      }
    },
    "eta_squared": {
      "math score": 0.0318,
      "reading score": 0.0446,
      "writing score": 0.0677
    },
    "small_groups": [],
    "unusually_strong": []
  },
  "evidence": [
    {
      "subject": "math score",
      "eta_squared": 0.0318,
      "ranking": [
        "master's degree",
        "bachelor's degree",
        "associate's degree",
        "some college",
        "some high school",
        "high school"
      ]
    },
    {
      "subject": "reading score",
      "eta_squared": 0.0446,
      "ranking": [
        "master's degree",
        "bachelor's degree",
        "associate's degree",
        "some college",
        "some high school",
        "high school"
      ]
    },
    {
      "subject": "writing score",
      "eta_squared": 0.0677,
      "ranking": [
        "master's degree",
        "bachelor's degree",
        "associate's degree",
        "some college",
        "some high school",
        "high school"
      ]
    }
  ]
}
```

## students-08: Lunch status and performance

Compare scores of students with standard and free/reduced lunch.

*Explanation:* Lunch status is only a proxy for socioeconomic status; associations are not causal. Large effects (|d| >= 0.8) are flagged as unusually strong.

```json
{
  "details": {
    "groups": {
      "free/reduced": {
        "n": 355,
        "math score": {
          "mean": 58.921,
          "sd": 15.16,
          "median": 60
        },
        "reading score": {
          "mean": 64.654,
          "sd": 14.895,
          "median": 65
        },
        "writing score": {
          "mean": 63.023,
          "sd": 15.434,
          "median": 64
        }
      },
      "standard": {
        "n": 645,
        "math score": {
          "mean": 70.034,
          "sd": 13.654,
          "median": 69
        },
        "reading score": {
          "mean": 71.654,
          "sd": 13.831,
          "median": 72
        },
        "writing score": {
          "mean": 70.823,
          "sd": 14.339,
          "median": 72
        }
      }
    },
    "comparison": {
      "math score": {
        "mean_difference": 11.113,
        "cohens_d": 0.782,
        "effect": "medium",
        "welch_t": 11.484,
        "p_normal_approx": 1.5857768430008354e-30
      },
      "reading score": {
        "mean_difference": 7.001,
        "cohens_d": 0.492,
        "effect": "small",
        "welch_t": 7.293,
        "p_normal_approx": 3.039968072302714e-13
      },
      "writing score": {
        "mean_difference": 7.801,
        "cohens_d": 0.529,
        "effect": "medium",
        "welch_t": 7.841,
        "p_normal_approx": 4.474487367201767e-15
      }
    },
    "direction": "consistent across subjects",
    "unusually_strong": []
  },
  "evidence": [
    {
      "subject": "math score",
      "mean_difference": 11.113,
      "cohens_d": 0.782,
      "effect": "medium",
      "welch_t": 11.484,
      "p_normal_approx": 1.5857768430008354e-30
    },
    {
      "subject": "reading score",
      "mean_difference": 7.001,
      "cohens_d": 0.492,
      "effect": "small",
      "welch_t": 7.293,
      "p_normal_approx": 3.039968072302714e-13
    },
    {
      "subject": "writing score",
      "mean_difference": 7.801,
      "cohens_d": 0.529,
      "effect": "medium",
      "welch_t": 7.841,
      "p_normal_approx": 4.474487367201767e-15
    }
  ]
}
```

## students-09: Gender and subject performance

Compare per-subject score distributions across genders and whether differences are subject-specific.

*Explanation:* Demographic differences are not data errors and are not causal statements. Large effects (|d| >= 0.8) are flagged as unusually strong.

```json
{
  "details": {
    "groups": {
      "female": {
        "n": 518,
        "math score": {
          "mean": 63.633,
          "sd": 15.491,
          "median": 65.0
        },
        "reading score": {
          "mean": 72.608,
          "sd": 14.378,
          "median": 73.0
        },
        "writing score": {
          "mean": 72.467,
          "sd": 14.845,
          "median": 74.0
        }
      },
      "male": {
        "n": 482,
        "math score": {
          "mean": 68.728,
          "sd": 14.356,
          "median": 69.0
        },
        "reading score": {
          "mean": 65.473,
          "sd": 13.932,
          "median": 66.0
        },
        "writing score": {
          "mean": 63.311,
          "sd": 14.114,
          "median": 64.0
        }
      }
    },
    "comparison": {
      "math score": {
        "mean_difference": -5.095,
        "cohens_d": -0.341,
        "effect": "small",
        "welch_t": -5.398,
        "p_normal_approx": 6.738765574786162e-08
      },
      "reading score": {
        "mean_difference": 7.135,
        "cohens_d": 0.504,
        "effect": "medium",
        "welch_t": 7.968,
        "p_normal_approx": 1.6079841465377717e-15
      },
      "writing score": {
        "mean_difference": 9.156,
        "cohens_d": 0.632,
        "effect": "medium",
        "welch_t": 9.998,
        "p_normal_approx": 1.5594771585263472e-23
      }
    },
    "direction": "subject-specific",
    "unusually_strong": []
  },
  "evidence": [
    {
      "subject": "math score",
      "mean_difference": -5.095,
      "cohens_d": -0.341,
      "effect": "small",
      "welch_t": -5.398,
      "p_normal_approx": 6.738765574786162e-08
    },
    {
      "subject": "reading score",
      "mean_difference": 7.135,
      "cohens_d": 0.504,
      "effect": "medium",
      "welch_t": 7.968,
      "p_normal_approx": 1.6079841465377717e-15
    },
    {
      "subject": "writing score",
      "mean_difference": 9.156,
      "cohens_d": 0.632,
      "effect": "medium",
      "welch_t": 9.998,
      "p_normal_approx": 1.5594771585263472e-23
    }
  ]
}
```

## students-10: Group-level sample adequacy and bias

Distribution over race/ethnicity groups and over gender x lunch x parental education cells.

*Explanation:* Groups below half of an even share, and cells with fewer than 30 records, give unstable estimates; comparisons involving them can mislead.

```json
{
  "details": {
    "race_shares": {
      "group A": 0.089,
      "group B": 0.19,
      "group C": 0.319,
      "group D": 0.262,
      "group E": 0.14
    },
    "underrepresented_race_groups": [
      "group A"
    ],
    "cells": 24,
    "small_cells": 7,
    "empty_cells": 0,
    "smallest_cell": 10
  },
  "evidence": [
    {
      "cell": "male | free/reduced | master's degree",
      "n": 10
    },
    {
      "cell": "male | standard | master's degree",
      "n": 13
    },
    {
      "cell": "female | free/reduced | master's degree",
      "n": 14
    },
    {
      "cell": "female | free/reduced | bachelor's degree",
      "n": 22
    },
    {
      "cell": "female | standard | master's degree",
      "n": 22
    }
  ]
}
```
