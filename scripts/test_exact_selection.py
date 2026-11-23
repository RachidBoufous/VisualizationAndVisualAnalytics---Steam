
"""Test exact cross-page Steam game selections."""

from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard"))

from core.exact_selection import (
    build_exact_selection,
    apply_exact_selection,
    reset_explorer_for_import,
)

games = pd.read_parquet(
    ROOT / "data/processed/dashboard_explorer_games.parquet"
)

# Choose a real, reproducible sample.
source = games.loc[
    games["release_year"].eq(2024)
].head(100)

assert len(source) == 100

scope = build_exact_selection(
    source,
    description="2024 sample",
    years=[2024],
)

assert scope["count"] == 100

destination = apply_exact_selection(games, scope)

assert set(destination["appID"].astype(str)) == set(
    source["appID"].astype(str)
)

print("[PASS] Exact game identities transferred")

# Other game records must not leak into the selection.
assert len(destination) == 100

print("[PASS] Unselected games excluded")

# Global year selection must remain untouched.
state = {
    "selected_years": [2021, 2022, 2023, 2024],
    "ex_search": "old search",
    "ex_genre": "Casual",
    "sp_studio": "Old studio",
}

reset_explorer_for_import(state)

assert state["selected_years"] == [
    2021, 2022, 2023, 2024
]
assert state["ex_search"] == ""
assert state["ex_genre"] is None
assert state["sp_studio"] is None

print("[PASS] Global years preserved")
print("[PASS] Stale Explorer filters reset")
print()
print("EXACT SELECTION TESTS PASSED")
