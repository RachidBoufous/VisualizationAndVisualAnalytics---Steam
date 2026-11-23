
"""
SteamScope 2.0 — Genre Growth & Studio Tests

Run:
    python scripts/test_genre_studios.py
"""

from pathlib import Path
import sys

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "dashboard"))

from core.genre_studios import (
    genre_growth,
    studio_specialization,
)
from core.explorer import filter_explorer
from core.studio_platforms import filter_studio


# --------------------------------------------------------
# 1. Controlled dataset
# --------------------------------------------------------

toy = pd.DataFrame({
    "appID": ["1", "2", "3", "4", "5"],
    "release_year": [2021, 2021, 2022, 2022, 2023],
    "genre_list": [
        ["Action"],
        ["Action", "RPG"],
        ["RPG"],
        ["Casual"],
        ["Action"],
    ],
    "developer_list": [
        ["Studio A"],
        ["Studio A", "Studio B"],
        ["Studio B"],
        ["Studio C"],
        ["Studio B"],
    ],
    "publisher_list": [
        ["Publisher X"],
        ["Publisher X"],
        ["Publisher Y"],
        ["Publisher Y"],
        ["Publisher Z"],
    ],
    "source_reviews": [10, 0, 5, 11, 20],
})

trend = genre_growth(
    toy,
    genre="Action",
    years=[2021, 2022, 2023],
)

assert trend["genre_games"].tolist() == [2, 0, 1]
assert trend["all_games"].tolist() == [2, 2, 1]

assert trend["genre_share_pct"].tolist() == [
    100.0, 0.0, 100.0
]

assert pd.isna(
    trend.loc[
        trend["year"].eq(2022),
        "zero_review_pct",
    ].iloc[0]
)

print("[PASS] Genre growth and annual denominators")


# --------------------------------------------------------
# 2. Studio specialization
# --------------------------------------------------------

action = toy.loc[
    toy["genre_list"].apply(
        lambda labels: "Action" in labels
    )
].copy()

studios = studio_specialization(
    toy,
    action,
    kind="Developers",
).set_index("studio")

assert studios.loc["Studio A", "portfolio_games"] == 2
assert studios.loc["Studio A", "matching_games"] == 2
assert studios.loc["Studio A", "specialization_pct"] == 100

assert studios.loc["Studio B", "portfolio_games"] == 3
assert studios.loc["Studio B", "matching_games"] == 2

assert abs(
    studios.loc["Studio B", "specialization_pct"]
    - 200 / 3
) < 1e-9

print("[PASS] Developer specialization")


publishers = studio_specialization(
    toy,
    action,
    kind="Publishers",
).set_index("studio")

assert publishers.loc["Publisher X", "matching_games"] == 2
assert publishers.loc["Publisher X", "portfolio_games"] == 2

print("[PASS] Publisher specialization")


studio_games = filter_studio(
    action,
    "Developers",
    "Studio B",
)

assert set(studio_games["appID"]) == {"2", "5"}

print("[PASS] Studio-to-game filtering")


# --------------------------------------------------------
# 3. Actual Steam dataset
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

action_trend = genre_growth(
    primary,
    "Action",
    [2021, 2022, 2023, 2024],
)

assert int(action_trend["genre_games"].sum()) == 21270

action_2024 = action_trend.loc[
    action_trend["year"].eq(2024)
]

assert int(action_2024["genre_games"].iloc[0]) == 7009

print("[PASS] Validated Action genre counts")


action_games = primary.loc[
    primary["genre_list"].apply(
        lambda labels: "Action" in labels
    )
]

real_studios = studio_specialization(
    primary,
    action_games,
    kind="Developers",
)

assert not real_studios.empty

assert (
    real_studios["matching_games"]
    <= real_studios["portfolio_games"]
).all()

assert real_studios["specialization_pct"].between(
    0, 100
).all()

assert real_studios["contribution_pct"].between(
    0, 100
).all()

print("[PASS] Real studio portfolio bounds")


print()
print("=" * 65)
print("GENRE GROWTH & STUDIO SPECIALIZATION TESTS PASSED")
print("=" * 65)

print(f"Research-cohort games: {len(primary):,}")
print(f"Action games: {len(action_games):,}")
print(f"Studios associated with Action: {len(real_studios):,}")
