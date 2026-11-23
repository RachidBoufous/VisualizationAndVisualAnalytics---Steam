
"""
SteamScope 2.0 — Genre Connections Tests

Run:
    python scripts/test_genre_connections.py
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
from core.genre_intelligence import genre_memberships
from core.genre_connections import (
    genre_overlaps,
    genre_overlap_matrix,
    genre_pair_regions,
    select_genre_region,
)


# --------------------------------------------------------
# 1. Controlled example
# --------------------------------------------------------

toy = pd.DataFrame({
    "appID": ["1", "2", "3", "4", "5", "6"],
    "release_year": [2021] * 6,
    "genre_list": [
        ["Action", "Indie"],
        ["Action", "RPG"],
        ["RPG", "Indie"],
        ["Action", "RPG", "Indie"],
        ["Casual"],
        ["Action"],
    ],
    "source_reviews": [0, 10, 20, 30, 5, 100],
    "source_positive_pct": [
        None, 80, 90, 95, 100, 75,
    ],
})

members = genre_memberships(toy)

connections = genre_overlaps(
    members,
    primary="Action",
    population_size=len(toy),
)

rpg = connections.set_index("genre").loc["RPG"]

assert int(rpg["shared_games"]) == 2
assert abs(rpg["pct_of_primary"] - 50) < 1e-9
assert abs(rpg["pct_of_other"] - 200 / 3) < 1e-9
assert abs(rpg["jaccard_pct"] - 40) < 1e-9

print("[PASS] Conditional overlap and Jaccard")


# --------------------------------------------------------
# 2. Matrix calculations
# --------------------------------------------------------

counts, jaccard = genre_overlap_matrix(
    members,
    ["Action", "RPG", "Indie", "Casual"],
)

assert counts.loc["Action", "Action"] == 4
assert counts.loc["RPG", "RPG"] == 3
assert counts.loc["Action", "RPG"] == 2
assert counts.loc["RPG", "Action"] == 2
assert counts.loc["Action", "Casual"] == 0

assert abs(
    jaccard.loc["Action", "RPG"] - 40
) < 1e-9

assert (
    counts.to_numpy() == counts.to_numpy().T
).all()

print("[PASS] Symmetric overlap matrix")


# --------------------------------------------------------
# 3. Exclusive population regions
# --------------------------------------------------------

regions = genre_pair_regions(
    members,
    "Action",
    "RPG",
)

assert regions["Both"] == {"2", "4"}
assert regions["A only"] == {"1", "6"}
assert regions["B only"] == {"3"}
assert regions["Either"] == {"1", "2", "3", "4", "6"}

assert (
    len(regions["A only"])
    + len(regions["Both"])
    + len(regions["B only"])
    == len(regions["Either"])
)

print("[PASS] Exclusive population regions")


# --------------------------------------------------------
# 4. Actual game selection
# --------------------------------------------------------

for mode, expected_ids in regions.items():
    selected = select_genre_region(
        toy,
        members,
        "Action",
        "RPG",
        mode=mode,
    )

    assert set(
        selected["appID"].astype(str)
    ) == expected_ids

print("[PASS] Linked game selection")


# --------------------------------------------------------
# 5. Actual Steam dataset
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

action_rpg = select_genre_region(
    primary,
    members,
    "Action",
    "RPG",
    mode="Both",
)

direct = primary.loc[
    primary["genre_list"].apply(
        lambda labels: (
            "Action" in labels and "RPG" in labels
        )
    )
]

assert set(
    action_rpg["appID"].astype(str)
) == set(
    direct["appID"].astype(str)
)

real_counts, real_jaccard = genre_overlap_matrix(
    members,
    ["Action", "RPG", "Casual", "Indie"],
)

assert real_counts.loc["Action", "Action"] == 21270
assert real_counts.loc["Casual", "Casual"] == 24233
assert real_counts.loc["Indie", "Indie"] == 36830

print("[PASS] Real Steam co-occurrence consistency")


print()
print("=" * 65)
print("GENRE CONNECTIONS — ALL TESTS PASSED")
print("=" * 65)

print(f"Research-cohort games: {len(primary):,}")
print(f"Action + RPG games: {len(action_rpg):,}")
print("Pair selection matches direct dataset filtering.")
