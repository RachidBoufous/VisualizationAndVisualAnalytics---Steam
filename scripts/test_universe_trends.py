
"""
SteamScope 2.0 — Universe Trends Validation

Run:
    python scripts/test_universe_trends.py
"""

from pathlib import Path
import sys

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT / "dashboard"),
)

from core.explorer import (
    count_genres,
    filter_explorer,
)

from core.universe_trends import (
    genre_rank_series,
    monthly_release_profile,
    weekday_release_profile,
)


DATA = (
    ROOT / "data/processed/dashboard_explorer_games.parquet"
)

YEARS = [2021, 2022, 2023, 2024]

games = pd.read_parquet(DATA)

primary = filter_explorer(
    games,
    years=YEARS,
    include_playtests=False,
)

assert len(primary) == 53172
print("[PASS] Primary population")


# ------------------------------------------------------------
# 1. Monthly counts
# ------------------------------------------------------------

monthly = monthly_release_profile(
    primary,
    YEARS,
)

assert len(monthly) == 48

expected_years = {
    2021: 10394,
    2022: 11380,
    2023: 13324,
    2024: 18074,
}

for year, expected in expected_years.items():

    cohort = monthly.loc[
        monthly["year"].eq(year)
    ]

    assert int(cohort["games"].sum()) == expected

    assert abs(
        cohort["annual_share_pct"].sum() - 100
    ) < 1e-8

assert int(
    monthly.loc[
        monthly["month"].eq(10),
        "games",
    ].sum()
) == 5247

print("[PASS] Monthly totals and normalized shares")


# ------------------------------------------------------------
# 2. Weekday counts
# ------------------------------------------------------------

weekdays = weekday_release_profile(primary)

assert len(weekdays) == 7
assert int(weekdays["games"].sum()) == 53172

counts = weekdays.set_index("weekday")["games"]

assert int(counts.loc["Thursday"]) == 11719
assert int(counts.loc["Friday"]) == 11636

assert abs(
    weekdays["share_pct"].sum() - 100
) < 1e-8

print("[PASS] Weekday release distribution")


# ------------------------------------------------------------
# 3. Genre rank evolution
# ------------------------------------------------------------

evolution = genre_rank_series(
    primary,
    YEARS,
    top_n=8,
)

assert evolution["year"].nunique() == 4
assert evolution["genre"].nunique() == 8
assert len(evolution) == 32

for year in YEARS:

    cohort = primary.loc[
        primary["release_year"].eq(year)
    ]

    annual_ranking = count_genres(cohort)

    top_genre = annual_ranking.iloc[0]["genre"]

    matching = evolution.loc[
        evolution["year"].eq(year)
        & evolution["genre"].eq(top_genre)
    ]

    if not matching.empty:
        assert int(matching.iloc[0]["rank"]) == 1

print("[PASS] Genre ranking evolution")


# ------------------------------------------------------------
# 4. Selected genre outside the top N
# ------------------------------------------------------------

highlighted = genre_rank_series(
    primary,
    YEARS,
    top_n=3,
    selected_genre="Action",
)

assert "Action" in set(highlighted["genre"])

assert highlighted.loc[
    highlighted["genre"].eq("Action")
].shape[0] == 4

print("[PASS] Selected-genre inclusion")


# ------------------------------------------------------------
# 5. Coordinated subset
# ------------------------------------------------------------

selected = filter_explorer(
    primary,
    years=[2024],
    genre="Action",
    month=10,
)

selected_weekdays = weekday_release_profile(
    selected
)

assert (
    selected_weekdays["games"].sum()
    == len(selected)
)

selected_months = monthly_release_profile(
    selected,
    [2024],
)

assert (
    selected_months["games"].sum()
    == len(selected)
)

print("[PASS] Filtered calendar and weekday counts")


# ------------------------------------------------------------
# Finished
# ------------------------------------------------------------

print()
print("=" * 65)
print("STEAMSCOPE 2.0 — UNIVERSE TRENDS TESTS PASSED")
print("=" * 65)

print(f"Primary games: {len(primary):,}")
print("Release months: 12")
print("Weekdays: 7")
print("Annual genre-ranking comparisons: 4 years")
print(
    "2024 October Action releases:",
    f"{len(selected):,}",
)
