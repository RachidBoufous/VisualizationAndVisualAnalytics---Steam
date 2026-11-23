
"""
SteamScope 2.0 — Cross-Page Drilldown Tests

Run:
    python scripts/test_drilldown.py

Tests:
    Transfer of year, genre and month
    Removal of stale Explorer filters
    Population consistency
    Restoration of previous global years
"""

from pathlib import Path
import sys

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard"))

from core.drilldown import (
    queue_drilldown,
    consume_drilldown,
    restore_previous_years,
)
from core.explorer import filter_explorer


games = pd.read_parquet(
    ROOT
    / "data/processed/dashboard_explorer_games.parquet"
)

original_years = [2021, 2022, 2023, 2024]

# Simulate the population shown in Steam Universe.
universe_games = filter_explorer(
    games,
    years=[2024],
    genre="Action",
    month=10,
    include_playtests=False,
)

expected_ids = set(
    universe_games["appID"].astype(str)
)

expected_reviews = int(
    universe_games["source_reviews"].sum()
)

# Simulate a user who previously used many different
# Game Explorer filters.
state = {
    "selected_years": original_years.copy(),
    "_selected_years_input": original_years.copy(),
    "ex_genre": "Casual",
    "ex_month": 5,
    "ex_band": "1000+",
    "ex_search": "some previous game",
    "ex_platforms": ["Linux"],
    "ex_playtests": True,
    "sp_studio": "Previous developer",
    "sp_platform": "Linux",
    "ex_reset_version": 2,
    "ex_brush_version": 3,
    "sp_revision": 4,
}

# --------------------------------------------------------
# 1. Queue the drilldown
# --------------------------------------------------------

queue_drilldown(
    state,
    year=2024,
    genre="Action",
    month=10,
    expected_games=len(universe_games),
    expected_reviews=expected_reviews,
)

assert state["selected_years"] == [2024]
assert state["_selected_years_input"] == [2024]

print("[PASS] Global release-year transfer")

# --------------------------------------------------------
# 2. Consume the transfer
# --------------------------------------------------------

assert consume_drilldown(state) is True
assert consume_drilldown(state) is False

assert state["ex_genre"] == "Action"
assert state["ex_month"] == 10
assert state["ex_band"] is None

print("[PASS] Genre and month transfer")

# --------------------------------------------------------
# 3. Clear stale filters
# --------------------------------------------------------

assert state["ex_search"] == ""
assert state["ex_platforms"] == []
assert state["ex_playtests"] is False
assert state["sp_studio"] is None
assert state["sp_platform"] is None

assert state["ex_reset_version"] == 3
assert state["ex_brush_version"] == 4
assert state["sp_revision"] == 5

print("[PASS] Unrelated filters and selections reset")

# --------------------------------------------------------
# 4. Reproduce the Explorer population
# --------------------------------------------------------

explorer_base = filter_explorer(
    games,
    years=state["selected_years"],
    include_playtests=state["ex_playtests"],
    platforms=state["ex_platforms"],
    search=state["ex_search"],
)

explorer_focus = filter_explorer(
    explorer_base,
    genre=state["ex_genre"],
    month=state["ex_month"],
    review_band=state["ex_band"],
)

actual_ids = set(
    explorer_focus["appID"].astype(str)
)

assert actual_ids == expected_ids

assert len(explorer_focus) == len(universe_games)

assert int(
    explorer_focus["source_reviews"].sum()
) == expected_reviews

print("[PASS] Identical game IDs and review totals")

# --------------------------------------------------------
# 5. Restore the previous years
# --------------------------------------------------------

assert restore_previous_years(state) is True

assert state["selected_years"] == original_years
assert state["_selected_years_input"] == original_years

print("[PASS] Previous global years restored")

# --------------------------------------------------------
# 6. Transfer without a single selected year
# --------------------------------------------------------

state = {
    "selected_years": original_years.copy(),
    "_selected_years_input": original_years.copy(),
}

queue_drilldown(
    state,
    year=None,
    genre="Casual",
    month=None,
    expected_games=0,
    expected_reviews=0,
)

assert state["selected_years"] == original_years

assert consume_drilldown(state) is True

assert state["ex_genre"] == "Casual"
assert state["ex_month"] is None

print("[PASS] Multi-year transfer without narrowing years")

print()
print("=" * 65)
print("STEAMSCOPE — ALL DRILLDOWN TESTS PASSED")
print("=" * 65)

print(f"Test population: 2024 October Action")
print(f"Matching games: {len(universe_games):,}")
print(f"Recorded reviews: {expected_reviews:,}")
