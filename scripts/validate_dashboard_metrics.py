
"""
SteamScope — Stage 1.3 statistical validation.

Checks:
1. Statistical functions against known examples.
2. Real 2021–2024 concentration results.
3. Reconstructed sample weights against population totals.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard"))

from core.metrics import (
    gini_coefficient,
    lorenz_curve,
    top_review_share,
    exclude_top_games,
    weighted_median,
    weighted_percentage,
    summarize_reviews,
)


def test_small_examples():
    print("\n" + "=" * 65)
    print("1. SMALL MATHEMATICAL TEST CASES")
    print("=" * 65)

    reviews = [0, 0, 10, 30]

    assert np.isclose(gini_coefficient(reviews), 0.625)
    assert np.isclose(top_review_share(reviews, 25), 75.0)
    assert np.isclose(top_review_share(reviews, 1), 3.0)

    remaining, removed_n, removed_share = exclude_top_games(
        reviews, exclude_pct=25
    )

    assert removed_n == 1
    assert np.isclose(removed_share, 75.0)
    assert np.isclose(gini_coefficient(remaining), 2 / 3)

    curve = lorenz_curve(reviews)

    assert np.isclose(curve.iloc[0]["game_share"], 0)
    assert np.isclose(curve.iloc[0]["review_share"], 0)
    assert np.isclose(curve.iloc[-1]["game_share"], 1)
    assert np.isclose(curve.iloc[-1]["review_share"], 1)

    assert np.isclose(
        weighted_median([1, 5, 100], [1, 8, 1]), 5
    )

    assert np.isclose(
        weighted_percentage([1, 0, 1], [2, 5, 3]),
        50.0
    )

    # Undefined inequality when nobody has reviews
    assert np.isnan(gini_coefficient([0, 0, 0]))

    print("Gini: PASS")
    print("Top-share fractional boundary: PASS")
    print("Blockbuster exclusion: PASS")
    print("Lorenz endpoints: PASS")
    print("Weighted median: PASS")
    print("Weighted percentage: PASS")
    print("Zero-total handling: PASS")


def validate_real_population():
    print("\n" + "=" * 65)
    print("2. REAL POPULATION VS NOTEBOOK 05")
    print("=" * 65)

    full = pd.read_parquet(
        ROOT / "data/processed/dashboard_full_games.parquet",
        columns=[
            "release_year",
            "is_primary_population",
            "source_reviews",
        ],
    )

    reference = pd.read_csv(
        ROOT / "reports/research/attention_concentration_final.csv"
    )

    # Support either year-column convention
    year_col = (
        "release_year"
        if "release_year" in reference.columns
        else "year"
    )

    reference = reference.set_index(year_col)

    rows = []

    for year in [2021, 2022, 2023, 2024]:
        selected = full.loc[
            full["is_primary_population"]
            & full["release_year"].eq(year),
            "source_reviews",
        ]

        result = summarize_reviews(
            selected, exclude_pct=1.0
        )

        expected = reference.loc[year]

        checks = {
            "games": (
                result["games"],
                expected["games"],
                0
            ),
            "zero_review_pct": (
                result["zero_review_pct"],
                expected["zero_review_pct"],
                0.02
            ),
            "top_1_pct_share": (
                result["top_1_pct_share"],
                expected["top_1_pct_share"],
                0.02
            ),
            "gini_all": (
                result["gini_all"],
                expected["gini_all"],
                0.002
            ),
            "reviews_removed_with_top_1_pct": (
                result["reviews_removed_pct"],
                expected["reviews_removed_with_top_1_pct"],
                0.02
            ),
            "gini_after_exclusion": (
                result["gini_after_exclusion"],
                expected["gini_after_exclusion"],
                0.002
            ),
        }

        for metric, (actual, target, tolerance) in checks.items():
            if not np.isclose(
                actual, target, atol=tolerance, rtol=0
            ):
                raise AssertionError(
                    f"{year} {metric}: "
                    f"calculated={actual:.6f}, "
                    f"reference={target:.6f}"
                )

        rows.append({
            "year": year,
            "games": result["games"],
            "zero_review_pct": result["zero_review_pct"],
            "top_1_pct_share": result["top_1_pct_share"],
            "gini_all": result["gini_all"],
            "gini_after_exclusion":
                result["gini_after_exclusion"],
            "status": "PASS",
        })

    comparison = pd.DataFrame(rows)

    print(comparison.round(4).to_string(index=False))
    print("\nFull-population comparisons: PASS")


def validate_sample_weights():
    print("\n" + "=" * 65)
    print("3. ENRICHED SAMPLE WEIGHT VALIDATION")
    print("=" * 65)

    full = pd.read_parquet(
        ROOT / "data/processed/dashboard_full_games.parquet",
        columns=["release_year", "review_stratum"],
    )

    enriched = pd.read_parquet(
        ROOT / "data/processed/dashboard_enriched_games.parquet",
        columns=[
            "release_year",
            "review_stratum",
            "sample_weight",
        ],
    )

    years = [2021, 2022, 2023, 2024, 2025]

    population_counts = (
        full.loc[full["release_year"].isin(years)]
        .groupby(
            ["release_year", "review_stratum"]
        )
        .size()
        .rename("population")
    )

    weighted_counts = (
        enriched.loc[
            enriched["release_year"].isin(years)
        ]
        .groupby(
            ["release_year", "review_stratum"]
        )["sample_weight"]
        .sum()
        .rename("weighted_sample")
    )

    comparison = pd.concat(
        [population_counts, weighted_counts], axis=1
    ).reset_index()

    comparison["difference"] = (
        comparison["weighted_sample"]
        - comparison["population"]
    )

    assert comparison["population"].notna().all()
    assert comparison["weighted_sample"].notna().all()

    assert np.allclose(
        comparison["population"],
        comparison["weighted_sample"],
        rtol=0,
        atol=0.001
    )

    year_summary = (
        comparison.groupby("release_year")[
            ["population", "weighted_sample"]
        ]
        .sum()
        .reset_index()
    )

    print(year_summary.round(2).to_string(index=False))
    print("\nPopulation-stratum weight reconstruction: PASS")


if __name__ == "__main__":
    test_small_examples()
    validate_real_population()
    validate_sample_weights()

    print("\n" + "=" * 65)
    print("STAGE 1.3 — ALL VALIDATIONS PASSED")
    print("=" * 65)
