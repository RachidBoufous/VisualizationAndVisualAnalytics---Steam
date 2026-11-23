
"""
SteamScope — End-to-End Data and Regression Validation

Run:
    python scripts/validate_steamscope.py

Checks:
- Python page syntax
- Required data schemas
- Population and cohort sizes
- Market statistics
- Attention concentration
- Genre filtering
- Enriched price sample
- Sampling coverage
- Methodology dependencies
"""

from pathlib import Path
import sys

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DASHBOARD = ROOT / "dashboard"
DATA = ROOT / "data" / "processed"

sys.path.insert(0, str(DASHBOARD))

from core.metrics import (
    gini_coefficient,
    top_review_share,
    exclude_top_games,
)
from core.filters import filter_games


FULL_PATH = DATA / "dashboard_full_games.parquet"
SAMPLE_PATH = DATA / "dashboard_enriched_games.parquet"

YEARS = [2021, 2022, 2023, 2024]

EXPECTED_COHORTS = {
    2021: 10394,
    2022: 11380,
    2023: 13324,
    2024: 18074,
}

failures = []


def check(name, function):
    """Run one test and record any failure."""

    try:
        detail = function()
        print(f"[PASS] {name}")

        if detail:
            print(f"       {detail}")

    except Exception as exc:
        failures.append(name)
        print(f"[FAIL] {name}")
        print(f"       {type(exc).__name__}: {exc}")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def approx(actual, expected, tolerance, label):
    require(
        abs(float(actual) - expected) <= tolerance,
        (
            f"{label}: expected {expected}, "
            f"got {actual}"
        ),
    )


print("=" * 70)
print("STEAMSCOPE — PROJECT REGRESSION VALIDATION")
print("=" * 70)

full = pd.read_parquet(FULL_PATH)
sample = pd.read_parquet(SAMPLE_PATH)

primary = full.loc[
    full["release_year"].isin(YEARS)
    & ~full["likely_playtest"].fillna(False).astype(bool)
].copy()


# ============================================================
# TEST 1 — PAGE SYNTAX
# ============================================================

def test_page_syntax():

    files = [
        DASHBOARD / "app.py",
        DASHBOARD / "pages" / "overview.py",
        DASHBOARD / "pages" / "attention.py",
        DASHBOARD / "pages" / "genres.py",
        DASHBOARD / "pages" / "pricing.py",
        DASHBOARD / "pages" / "methodology.py",
        DASHBOARD / "components" / "ui.py",
        DASHBOARD / "components" / "game_details.py",
    ]

    for path in files:
        require(path.is_file(), f"Missing file: {path}")

        compile(
            path.read_text(encoding="utf-8"),
            str(path),
            "exec",
        )

    return f"{len(files)} Python files compile"


check("Application and page syntax", test_page_syntax)


# ============================================================
# TEST 2 — REQUIRED SCHEMAS
# ============================================================

def test_schemas():

    full_required = {
        "appID",
        "name",
        "release_year",
        "release_date",
        "genre_list",
        "genre_count",
        "source_reviews",
        "likely_playtest",
        "is_primary_population",
    }

    sample_required = {
        "appID",
        "name",
        "release_year",
        "source_reviews",
        "current_price_usd",
        "api_reviews",
        "api_rating_count",
        "api_positive_pct",
        "has_valid_api_reviews",
        "sample_weight",
    }

    missing_full = full_required - set(full.columns)
    missing_sample = sample_required - set(sample.columns)

    require(
        not missing_full,
        f"Missing full-population columns: {sorted(missing_full)}",
    )

    require(
        not missing_sample,
        f"Missing enriched-sample columns: {sorted(missing_sample)}",
    )

    return "All currently referenced analytical fields exist"


check("Data schemas and page dependencies", test_schemas)


# ============================================================
# TEST 3 — DATASET SIZES
# ============================================================

def test_dataset_sizes():

    require(
        len(full) == 124146,
        f"Full dataset: expected 124146, got {len(full)}",
    )

    require(
        len(sample) == 15000,
        f"Enriched sample: expected 15000, got {len(sample)}",
    )

    require(
        len(primary) == 53172,
        f"Primary population: expected 53172, got {len(primary)}",
    )

    return "124,146 full / 15,000 enriched / 53,172 primary"


check("Dataset population sizes", test_dataset_sizes)


# ============================================================
# TEST 4 — ANNUAL COHORT SIZES
# ============================================================

def test_cohort_sizes():

    actual = (
        primary.groupby("release_year")
        .size()
        .to_dict()
    )

    require(
        actual == EXPECTED_COHORTS,
        f"Cohort counts differ: {actual}",
    )

    return str(actual)


check("Market Pulse annual cohorts", test_cohort_sizes)


# ============================================================
# TEST 5 — ZERO-REVIEW RATE
# ============================================================

def test_zero_review_rates():

    expected = {
        2021: 17.866,
        2022: 23.866,
        2023: 27.207,
        2024: 31.183,
    }

    for year, target in expected.items():

        cohort = primary.loc[
            primary["release_year"].eq(year)
        ]

        actual = (
            100 * cohort["source_reviews"].eq(0).mean()
        )

        approx(
            actual,
            target,
            0.02,
            f"{year} zero-review rate",
        )

    return "All four years match validated zero-review rates"


check("Market Pulse zero-review rates", test_zero_review_rates)


# ============================================================
# TEST 6 — ATTENTION CONCENTRATION
# ============================================================

def test_attention():

    cohort = primary.loc[
        primary["release_year"].eq(2024)
    ]

    reviews = cohort["source_reviews"].to_numpy(
        dtype=float
    )

    gini = gini_coefficient(reviews)

    share = top_review_share(
        reviews,
        top_pct=1.0,
    )

    remaining, removed_n, removed_share = (
        exclude_top_games(
            reviews,
            exclude_pct=1.0,
        )
    )

    after_gini = gini_coefficient(remaining)

    approx(gini, 0.979, 0.002, "2024 Gini")
    approx(share, 82.132, 0.1, "2024 top 1% share")
    approx(
        after_gini,
        0.914,
        0.003,
        "2024 Gini after exclusion",
    )

    require(
        removed_n == 181,
        f"Expected 181 removed games, got {removed_n}",
    )

    require(
        len(remaining) == 17893,
        f"Expected 17893 remaining games, got {len(remaining)}",
    )

    return (
        f"Gini={gini:.4f}; top 1%={share:.2f}%; "
        f"after exclusion={after_gini:.4f}"
    )


check("Attention Atlas concentration", test_attention)


# ============================================================
# TEST 7 — GENRE LAB
# ============================================================

def test_genres():

    action = filter_games(
        full,
        years=[2024],
        include_playtests=False,
        genres=["Action"],
        genre_mode="any",
    )

    casual = filter_games(
        full,
        years=[2024],
        include_playtests=False,
        genres=["Casual"],
        genre_mode="any",
    )

    require(
        len(action) == 7009,
        f"Expected 7009 Action games, got {len(action)}",
    )

    require(
        len(casual) == 8344,
        f"Expected 8344 Casual games, got {len(casual)}",
    )

    approx(
        100 * action["source_reviews"].eq(0).mean(),
        25.98,
        0.05,
        "Action zero-review rate",
    )

    approx(
        100 * casual["source_reviews"].eq(0).mean(),
        37.79,
        0.05,
        "Casual zero-review rate",
    )

    return "2024 Action and Casual counts/rates match"


check("Genre Lab statistics", test_genres)


# ============================================================
# TEST 8 — PRICE ANALYSIS SAMPLE
# ============================================================

def test_pricing():

    subset = sample.loc[
        sample["release_year"].isin(YEARS)
        & ~sample["likely_playtest"].fillna(False).astype(bool)
        & sample["current_price_usd"].notna()
        & sample["has_valid_api_reviews"].fillna(False).astype(bool)
    ].copy()

    require(
        len(subset) == 10899,
        f"Expected 10899 pricing games, got {len(subset)}",
    )

    price = subset["current_price_usd"].to_numpy(
        dtype=float
    )

    actual_bands = [
        int(np.sum(price == 0)),
        int(np.sum((price > 0) & (price < 5))),
        int(np.sum((price >= 5) & (price < 10))),
        int(np.sum((price >= 10) & (price < 20))),
        int(np.sum(price >= 20)),
    ]

    expected_bands = [
        1796, 4811, 2223, 1538, 531
    ]

    require(
        actual_bands == expected_bands,
        (
            f"Price bands differ: expected "
            f"{expected_bands}, got {actual_bands}"
        ),
    )

    return "10,899 games; all five price bands match"


check("Price & Reception sample", test_pricing)


# ============================================================
# TEST 9 — SAMPLING BIAS / BLOCKBUSTER AUDIT
# ============================================================

def test_sampling():

    population_2024 = primary.loc[
        primary["release_year"].eq(2024)
    ]

    top12 = population_2024.nlargest(
        12,
        "source_reviews",
    )

    sample_ids = set(
        sample["appID"].astype(str)
    )

    found = int(
        top12["appID"].astype(str).isin(sample_ids).sum()
    )

    require(
        found == 0,
        f"Expected 0 of top 12 sampled, found {found}",
    )

    return "All 12 top-reviewed 2024 games absent from sample"


check("Sampling blockbuster coverage", test_sampling)


# ============================================================
# TEST 10 — GAME IDENTITIES AND WEIGHTS
# ============================================================

def test_integrity():

    require(
        full["appID"].is_unique,
        "Duplicate game IDs in full population",
    )

    require(
        sample["appID"].is_unique,
        "Duplicate game IDs in enriched sample",
    )

    weights = pd.to_numeric(
        sample["sample_weight"],
        errors="coerce",
    )

    require(
        weights.notna().all(),
        "Missing or invalid sampling weights",
    )

    require(
        np.isfinite(weights.to_numpy(dtype=float)).all(),
        "Non-finite sampling weights",
    )

    require(
        weights.gt(0).all(),
        "Non-positive sampling weights",
    )

    return "Unique game IDs and positive finite sample weights"


check("Game identity and weight integrity", test_integrity)


# ============================================================
# FINAL REPORT
# ============================================================

print()
print("=" * 70)

if failures:
    print(
        f"VALIDATION FAILED — "
        f"{len(failures)} test(s) need attention"
    )
    print("=" * 70)

    for name in failures:
        print(f"  - {name}")

    sys.exit(1)

else:
    print("ALL 10 REGRESSION TESTS PASSED")
    print("=" * 70)
    print(
        "Dataset, metrics and key page dependencies "
        "match the validated research."
    )
