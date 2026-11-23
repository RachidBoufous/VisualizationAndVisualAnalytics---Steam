
"""
SteamScope 2.0 — Genre Intelligence Tests

Run:
    python scripts/test_genre_intelligence.py
"""

from pathlib import Path
import sys

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard"))

from core.explorer import filter_explorer
from core.genre_intelligence import (
    genre_memberships,
    genre_summary,
    genre_year_matrix,
    games_in_genre,
    review_ecdf,
)


# --------------------------------------------------------
# 1. Small dataset with known answers
# --------------------------------------------------------

toy = pd.DataFrame({
    "appID": ["1", "2", "3", "4"],
    "release_year": [2021, 2021, 2022, 2022],
    "genre_list": [
        ["Action", "Indie"],
        ["Action"],
        ["Casual", "Indie"],
        ["Action", "Casual"],
    ],
    "source_reviews": [0, 10, 100, 5],
    "source_positive_pct": [
        pd.NA, 80.0, 90.0, 60.0
    ],
})

members = genre_memberships(toy)
summary = genre_summary(toy, members)

assert len(members) == 7
assert members[["appID", "genre"]].duplicated().sum() == 0

lookup = summary.set_index("genre")

assert lookup.loc["Action", "games"] == 3
assert lookup.loc["Casual", "games"] == 2
assert lookup.loc["Indie", "games"] == 2

assert abs(
    lookup.loc["Action", "share_pct"] - 75
) < 1e-9

assert abs(
    lookup.loc["Action", "zero_review_pct"]
    - 100 / 3
) < 1e-9

print("[PASS] Non-exclusive genre counts and rates")


# --------------------------------------------------------
# 2. Heatmap denominators
# --------------------------------------------------------

values, counts = genre_year_matrix(
    toy,
    members,
    genres=["Action", "Casual"],
    years=[2021, 2022],
    measure="Games",
)

assert counts.loc["Action", 2021] == 2
assert counts.loc["Action", 2022] == 1
assert counts.loc["Casual", 2021] == 0
assert counts.loc["Casual", 2022] == 2

shares, _ = genre_year_matrix(
    toy,
    members,
    genres=["Action", "Casual"],
    years=[2021, 2022],
    measure="Share of annual releases (%)",
)

assert shares.loc["Action", 2021] == 100
assert shares.loc["Action", 2022] == 50

rates, _ = genre_year_matrix(
    toy,
    members,
    genres=["Action", "Casual"],
    years=[2021, 2022],
    measure="Zero-review rate (%)",
)

assert pd.isna(rates.loc["Casual", 2021])

print("[PASS] Genre/year heatmap calculations")


# --------------------------------------------------------
# 3. Genre-to-game mapping
# --------------------------------------------------------

action_games = games_in_genre(
    toy, members, "Action"
)

assert set(action_games["appID"]) == {"1", "2", "4"}

print("[PASS] Game-level genre drilldown")


# --------------------------------------------------------
# 4. ECDF correctness
# --------------------------------------------------------

curve = review_ecdf(toy)

assert curve["reviews"].is_monotonic_increasing
assert curve["cumulative_pct"].is_monotonic_increasing
assert abs(curve["cumulative_pct"].iloc[-1] - 100) < 1e-9
assert curve["reviews"].iloc[0] == 0

print("[PASS] Review-distribution ECDF")


# --------------------------------------------------------
# 5. Actual Steam population
# --------------------------------------------------------

games = pd.read_parquet(
    ROOT
    / "data/processed/dashboard_explorer_games.parquet"
)

primary = filter_explorer(
    games,
    years=[2021, 2022, 2023, 2024],
    include_playtests=False,
)

assert len(primary) == 53172

members = genre_memberships(primary)
summary = genre_summary(primary, members)

lookup = summary.set_index("genre")

assert len(summary) == 24
assert lookup.loc["Indie", "games"] == 36830
assert lookup.loc["Casual", "games"] == 24233
assert lookup.loc["Action", "games"] == 21270

cohort_2024 = filter_explorer(
    primary,
    years=[2024],
)

members_2024 = genre_memberships(cohort_2024)
summary_2024 = genre_summary(
    cohort_2024,
    members_2024,
).set_index("genre")

assert summary_2024.loc["Action", "games"] == 7009
assert summary_2024.loc["Casual", "games"] == 8344

print("[PASS] Validated Steam genre benchmarks")


print()
print("=" * 65)
print("STEAMSCOPE — GENRE INTELLIGENCE TESTS PASSED")
print("=" * 65)
print(f"Primary games: {len(primary):,}")
print(f"Distinct genres: {len(summary)}")
print(f"Game–genre associations: {len(members):,}")
print("All benchmark counts preserved.")
