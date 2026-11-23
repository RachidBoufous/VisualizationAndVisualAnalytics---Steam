
"""
SteamScope 2.0 — Studio & Platform Validation

Run:
    python scripts/test_studio_platforms.py
"""

from pathlib import Path
import sys

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard"))

from core.studio_platforms import (
    studio_ranking,
    filter_studio,
    platform_counts,
    filter_platform,
    platform_combinations,
    filter_studio_platform,
)
from core.explorer import filter_explorer


def require(condition, message):
    if not condition:
        raise AssertionError(message)


# ============================================================
# 1. Controlled example with known answers
# ============================================================

toy = pd.DataFrame({
    "appID": ["1", "2", "3", "4"],
    "developer_list": [
        ["Studio A", "Studio B"],
        ["Studio A"],
        ["Studio C"],
        [],
    ],
    "publisher_list": [
        ["Publisher X"],
        ["Publisher X", "Publisher Y"],
        [],
        ["Publisher Y"],
    ],
    "source_reviews": [10, 0, 50, 5],
    "windows": [True, True, False, True],
    "mac": [True, False, True, False],
    "linux": [False, True, True, False],
})


developers = studio_ranking(
    toy, "Developers"
).set_index("studio")

require(
    developers.loc["Studio A", "games"] == 2,
    "Studio A must contain two distinct games.",
)

require(
    developers.loc["Studio A", "zero_review_pct"] == 50,
    "Studio A zero-review rate should be 50%.",
)

print("[PASS] Developer rankings")


publishers = studio_ranking(
    toy, "Publishers"
).set_index("studio")

require(
    publishers.loc["Publisher X", "games"] == 2,
    "Publisher X count mismatch.",
)

require(
    publishers.loc["Publisher Y", "games"] == 2,
    "Publisher Y count mismatch.",
)

print("[PASS] Publisher rankings")


platforms = platform_counts(
    toy
).set_index("platform")

require(
    platforms.loc["Windows", "games"] == 3,
    "Windows count mismatch.",
)

require(
    platforms.loc["macOS", "games"] == 2,
    "macOS count mismatch.",
)

require(
    platforms.loc["Linux", "games"] == 2,
    "Linux count mismatch.",
)

print("[PASS] Overlapping operating-system support")


combinations = platform_combinations(toy)

require(
    combinations["games"].sum() == 4,
    "Exclusive combinations must sum to four games.",
)

require(
    abs(combinations["share_pct"].sum() - 100) < 1e-9,
    "Exclusive percentages must sum to 100%.",
)

print("[PASS] Exclusive platform combinations")


selected = filter_studio_platform(
    toy,
    kind="Developers",
    studio="Studio A",
    platform="Linux",
)

require(
    selected["appID"].tolist() == ["2"],
    "Studio A AND Linux must return game 2.",
)

print("[PASS] Combined studio/platform filtering")


# ============================================================
# 2. Validate against the actual Steam dataset
# ============================================================

path = (
    ROOT
    / "data/processed/dashboard_explorer_games.parquet"
)

games = pd.read_parquet(path)

primary = filter_explorer(
    games,
    years=[2021, 2022, 2023, 2024],
)

require(
    len(primary) == 53172,
    "Primary population unexpectedly changed.",
)

developer_ranking = studio_ranking(
    primary, "Developers"
)

publisher_ranking = studio_ranking(
    primary, "Publishers"
)

require(
    not developer_ranking.empty,
    "No developers found.",
)

require(
    not publisher_ranking.empty,
    "No publishers found.",
)

require(
    developer_ranking["games"].le(
        len(primary)
    ).all(),
    "A developer cannot have more distinct games "
    "than the entire population.",
)

require(
    publisher_ranking["games"].le(
        len(primary)
    ).all(),
    "A publisher count exceeds the population.",
)

print("[PASS] Real developer/publisher inventory")


real_platforms = platform_counts(primary)

require(
    real_platforms["games"].between(
        0, len(primary)
    ).all(),
    "Platform counts outside valid bounds.",
)

real_combinations = platform_combinations(
    primary
)

require(
    real_combinations["games"].sum() == len(primary),
    "Exclusive combinations do not cover "
    "the entire primary population.",
)

print("[PASS] Real platform coverage")


# Test selection consistency using the highest-ranked
# developer present in the actual dataset.
studio_name = developer_ranking.iloc[0]["studio"]

portfolio = filter_studio(
    primary,
    "Developers",
    studio_name,
)

require(
    len(portfolio)
    == int(developer_ranking.iloc[0]["games"]),
    "Ranking and portfolio counts disagree.",
)

linux_portfolio = filter_platform(
    portfolio,
    "Linux",
)

require(
    set(linux_portfolio["appID"]).issubset(
        set(portfolio["appID"])
    ),
    "Platform filter returned outside games.",
)

require(
    linux_portfolio["linux"].fillna(False).all(),
    "Linux-selected games must support Linux.",
)

print("[PASS] Real portfolio drill-down")


print()
print("=" * 65)
print("STAGE 9.2D — ALL STUDIO & PLATFORM TESTS PASSED")
print("=" * 65)

print(f"Primary games: {len(primary):,}")
print(f"Distinct developers: {len(developer_ranking):,}")
print(f"Distinct publishers: {len(publisher_ranking):,}")
print(f"Top developer: {studio_name}")
print(f"Games in top developer portfolio: {len(portfolio):,}")

print("\nOperating-system support:")
print(real_platforms.to_string(index=False))
