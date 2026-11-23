
"""
SteamScope 2.0 — Steam Universe Regression Tests

Run:
    python scripts/test_universe.py
"""

from pathlib import Path
import sys

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT / "dashboard"),
)

from core.explorer import filter_explorer
from core.universe import (
    MONTHS,
    year_counts,
    genre_counts,
    release_calendar,
    universe_filter,
    universe_metrics,
    top_games,
    genre_rank_evolution,
)


DATA_PATH = (
    ROOT / "data/processed/dashboard_explorer_games.parquet"
)

games = pd.read_parquet(DATA_PATH)

YEARS = [2021, 2022, 2023, 2024]

primary = filter_explorer(
    games,
    years=YEARS,
    include_playtests=False,
)

assert len(games) == 124146
assert len(primary) == 53172

print("[PASS] Reference population")

annual = year_counts(primary, YEARS)

expected = {
    2021: 10394,
    2022: 11380,
    2023: 13324,
    2024: 18074,
}

actual = dict(zip(
    annual["year"],
    annual["games"],
))

assert actual == expected

print("[PASS] Annual release counts")

genres = genre_counts(primary).set_index("genre")

assert int(genres.loc["Indie", "games"]) == 36830
assert int(genres.loc["Casual", "games"]) == 24233
assert int(genres.loc["Action", "games"]) == 21270

print("[PASS] Genre counts")

calendar = release_calendar(primary, YEARS)

assert calendar.shape == (4, 12)
assert list(calendar.columns) == MONTHS
assert int(calendar.to_numpy().sum()) == 53172
assert int(calendar["Oct"].sum()) == 5247

print("[PASS] Year-month release calendar")

metrics = universe_metrics(primary)

assert metrics["games"] == 53172
assert metrics["genres"] == 24
assert abs(metrics["zero_review_pct"] - 26.01) < 0.05
assert metrics["median_reviews"] == 7

print("[PASS] Population statistics")

action_2024 = universe_filter(
    primary,
    years=YEARS,
    selected_year=2024,
    genre="Action",
)

assert len(action_2024) == 7009

action_october = universe_filter(
    primary,
    years=YEARS,
    selected_year=2024,
    genre="Action",
    month=10,
)

assert action_october["release_year"].eq(2024).all()
assert action_october["release_month"].eq(10).all()

assert all(
    "Action" in labels
    for labels in action_october["genre_list"]
)

print("[PASS] Combined year/genre/month filters")

review_leaders = top_games(
    primary, "reviews", limit=20
)

assert len(review_leaders) == 20
assert review_leaders["source_reviews"].is_monotonic_decreasing

rating_leaders = top_games(
    primary, "rating", limit=20
)

assert rating_leaders["source_reviews"].ge(100).all()
assert rating_leaders["source_positive_pct"].notna().all()

peak_leaders = top_games(
    primary, "peak_ccu", limit=20
)

assert peak_leaders["peak_ccu"].gt(0).all()

print("[PASS] Top-game rankings")

evolution = genre_rank_evolution(
    primary,
    YEARS,
    top_n=8,
)

assert len(evolution) == 32
assert evolution["year"].nunique() == 4
assert evolution["genre"].nunique() == 8

print("[PASS] Genre ranking evolution preparation")

print()
print("=" * 60)
print("STEAMSCOPE 2.0 — STEAM UNIVERSE TESTS PASSED")
print("=" * 60)

print(f"Population: {len(primary):,}")
print(f"Genre labels: {metrics['genres']}")
print(f"October releases: {int(calendar['Oct'].sum()):,}")
print(f"2024 Action games: {len(action_2024):,}")
print(f"2024 October Action games: {len(action_october):,}")
