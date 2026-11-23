
"""
SteamScope — Stage 2.2 Filter Validation
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "dashboard"))

from core.filters import (
    filter_games,
    filter_enriched_games,
)


def main():

    print("=" * 65)
    print("STEAMSCOPE — FILTER VALIDATION")
    print("=" * 65)

    full = pd.read_parquet(
        ROOT / "data/processed/dashboard_full_games.parquet"
    )

    enriched = pd.read_parquet(
        ROOT / "data/processed/dashboard_enriched_games.parquet"
    )

    # --------------------------------------------------------
    # TEST 1 — Full primary population
    # --------------------------------------------------------

    primary = filter_games(
        full,
        years=[2021, 2022, 2023, 2024],
    )

    assert len(primary) == 53172

    print("TEST 1 — Full primary population: PASS")

    # --------------------------------------------------------
    # TEST 2 — 2024 release cohort
    # --------------------------------------------------------

    year_2024 = filter_games(
        full,
        years=[2024],
    )

    assert len(year_2024) == 18074

    print("TEST 2 — 2024 cohort: PASS")

    # --------------------------------------------------------
    # TEST 3 — 2024 Action games
    # --------------------------------------------------------

    action = filter_games(
        full,
        years=[2024],
        genres=["Action"],
    )

    assert len(action) == 7009, (
        f"Expected 7,009 Action games, found {len(action)}"
    )

    print("TEST 3 — 2024 Action games: PASS")

    # --------------------------------------------------------
    # TEST 4 — Combined genre selection
    # --------------------------------------------------------

    action_and_casual = filter_games(
        full,
        years=[2024],
        genres=["Action", "Casual"],
        genre_mode="all",
    )

    assert len(action_and_casual) <= len(action)

    assert set(action_and_casual["appID"]).issubset(
        set(action["appID"])
    )

    print("TEST 4 — Overlapping genres: PASS")

    # --------------------------------------------------------
    # TEST 5 — Zero-review games
    # --------------------------------------------------------

    zero_games = filter_games(
        full,
        years=[2024],
        min_reviews=0,
        max_reviews=0,
    )

    actual_pct = 100 * len(zero_games) / len(year_2024)

    assert np.isclose(
        actual_pct, 31.183, atol=0.1
    )

    print(
        "TEST 5 — Zero-review games: PASS "
        f"({actual_pct:.3f}%)"
    )

    # --------------------------------------------------------
    # TEST 6 — Empty selection
    # --------------------------------------------------------

    empty = filter_games(
        full,
        years=[],
    )

    assert empty.empty

    print("TEST 6 — Empty year selection: PASS")

    # --------------------------------------------------------
    # TEST 7 — Enriched sample
    # --------------------------------------------------------

    enriched_2024 = filter_enriched_games(
        enriched,
        years=[2024],
        price_min=10,
        require_valid_api=True,
    )

    assert enriched_2024["release_year"].eq(2024).all()

    assert enriched_2024[
        "current_price_usd"
    ].ge(10).all()

    assert enriched_2024[
        "has_valid_api_reviews"
    ].eq(True).all()

    print(
        "TEST 7 — Enriched price/API filtering: PASS "
        f"({len(enriched_2024):,} games)"
    )

    # --------------------------------------------------------
    # TEST 8 — Source DataFrames remain unchanged
    # --------------------------------------------------------

    assert len(full) == 124146
    assert len(enriched) == 15000

    print("TEST 8 — Original datasets unchanged: PASS")

    print("\n" + "=" * 65)
    print("STAGE 2.2 — FILTER VALIDATION PASSED")
    print("=" * 65)


if __name__ == "__main__":
    main()
