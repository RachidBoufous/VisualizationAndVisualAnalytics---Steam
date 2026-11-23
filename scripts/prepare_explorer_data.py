
"""
SteamScope 2.0 — Explorer Dataset Preparation

Combines:
    1. Original Steam dataset (additional metadata)
    2. Validated full-population dataset (cleaned fields)

Creates:
    data/processed/dashboard_explorer_games.parquet

Properties:
    - One row per Steam appID
    - Preserves the original population
    - Retains genre, developer and publisher lists
    - Adds useful exploratory dimensions
    - Does NOT overwrite existing datasets

Run:
    python scripts/prepare_explorer_data.py
"""

from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

RAW_PATH = ROOT / "data/raw/steam_source.parquet"
FULL_PATH = (
    ROOT / "data/processed/dashboard_full_games.parquet"
)
OUTPUT_PATH = (
    ROOT / "data/processed/dashboard_explorer_games.parquet"
)

PRIMARY_YEARS = [2021, 2022, 2023, 2024]


# ------------------------------------------------------------
# 1. Original columns worth preserving
# ------------------------------------------------------------

ORIGINAL_FIELDS = [
    "appID",
    "estimated_owners",
    "peak_ccu",
    "required_age",
    "dlc_count",
    "short_description",
    "header_image",
    "windows",
    "mac",
    "linux",
    "metacritic_score",
    "user_score",
    "achievements",
    "recommendations",
    "average_playtime_forever",
    "average_playtime_2weeks",
    "median_playtime_forever",
    "median_playtime_2weeks",
    "developers",
    "publishers",
    "categories",
    "supported_languages",
    "full_audio_languages",
]


def normalize_list(value):
    """
    Convert source array-like fields to simple string lists.

    Keep missing values as empty lists rather than
    inventing categories.
    """

    if isinstance(value, np.ndarray):
        value = value.tolist()

    if isinstance(value, (list, tuple, set)):
        items = []

        for item in value:
            if item is None or item is pd.NA:
                continue

            if isinstance(item, float) and np.isnan(item):
                continue

            label = str(item).strip()

            if label:
                items.append(label)

        return list(dict.fromkeys(items))

    if isinstance(value, str):
        value = value.strip()

        if value and value != "[]":
            return [value]

    return []


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():

    print("=" * 72)
    print("STEAMSCOPE 2.0 — EXPLORER DATA PREPARATION")
    print("=" * 72)

    # --------------------------------------------------------
    # 2. Load input datasets
    # --------------------------------------------------------

    print("\nLoading datasets...")

    original = pd.read_parquet(
        RAW_PATH,
        columns=ORIGINAL_FIELDS,
    )

    full = pd.read_parquet(FULL_PATH)

    print(f"Original metadata: {len(original):,} rows")
    print(f"Prepared population: {len(full):,} rows")

    require(
        len(original) == 124146,
        "Unexpected original dataset size.",
    )

    require(
        len(full) == 124146,
        "Unexpected prepared population size.",
    )

    # --------------------------------------------------------
    # 3. Normalize game identifiers
    # --------------------------------------------------------

    original["appID"] = (
        original["appID"].astype("string").str.strip()
    )

    full["appID"] = (
        full["appID"].astype("string").str.strip()
    )

    for name, frame in [
        ("original", original),
        ("full", full),
    ]:
        require(
            frame["appID"].notna().all(),
            f"Missing appIDs in {name}.",
        )

        require(
            frame["appID"].is_unique,
            f"Duplicate appIDs in {name}.",
        )

    # --------------------------------------------------------
    # 4. Join one-to-one by Steam appID
    # --------------------------------------------------------

    print("\nJoining datasets by appID...")

    games = full.merge(
        original,
        on="appID",
        how="left",
        validate="one_to_one",
        indicator=True,
    )

    require(
        len(games) == len(full),
        "The join changed the population size.",
    )

    require(
        games["_merge"].eq("both").all(),
        "Some game IDs have no matching original metadata.",
    )

    games = games.drop(columns=["_merge"])

    # --------------------------------------------------------
    # 5. Normalize multi-value attributes
    # --------------------------------------------------------

    print("Normalizing multi-value attributes...")

    list_fields = {
        "developers": "developer_list",
        "publishers": "publisher_list",
        "categories": "category_list",
        "supported_languages": "language_list",
        "full_audio_languages": "audio_language_list",
    }

    for original_col, new_col in list_fields.items():

        games[new_col] = (
            games[original_col].map(normalize_list)
        )

        games = games.drop(columns=[original_col])

    games["developer_count"] = (
        games["developer_list"].map(len)
    )

    games["publisher_count"] = (
        games["publisher_list"].map(len)
    )

    games["language_count"] = (
        games["language_list"].map(len)
    )

    # --------------------------------------------------------
    # 6. Derive release calendar dimensions
    # --------------------------------------------------------

    print("Creating calendar dimensions...")

    games["release_date"] = pd.to_datetime(
        games["release_date"],
        errors="coerce",
    )

    games["release_month"] = (
        games["release_date"].dt.month.astype("Int64")
    )

    games["release_month_name"] = (
        games["release_date"].dt.month_name()
    )

    games["release_weekday"] = (
        games["release_date"].dt.day_name()
    )

    games["release_year_month"] = (
        games["release_date"]
        .dt.to_period("M")
        .astype("string")
    )

    # --------------------------------------------------------
    # 7. Derive original-source reception
    # --------------------------------------------------------

    print("Creating review/reception dimensions...")

    positive = pd.to_numeric(
        games["source_positive"],
        errors="coerce",
    )

    total_reviews = pd.to_numeric(
        games["source_reviews"],
        errors="coerce",
    )

    # Zero reviews: positivity is undefined, not 0%.
    denominator = total_reviews.where(
        total_reviews.gt(0)
    )

    games["source_positive_pct"] = (
        (100.0 * positive / denominator)
        .astype("Float64")
    )

    games["has_recorded_reviews"] = (
        total_reviews.gt(0)
    )

    games["has_10plus_reviews"] = (
        total_reviews.ge(10)
    )

    games["has_100plus_reviews"] = (
        total_reviews.ge(100)
    )

    # --------------------------------------------------------
    # 8. Platform support
    # --------------------------------------------------------

    print("Creating platform dimensions...")

    platforms = ["windows", "mac", "linux"]

    for column in platforms:
        games[column] = (
            games[column]
            .astype("boolean")
            .fillna(False)
        )

    games["platform_count"] = (
        games[platforms]
        .sum(axis=1)
        .astype("int64")
    )

    # --------------------------------------------------------
    # 9. Owner estimate ranges
    # --------------------------------------------------------

    print("Parsing estimated-owner ranges...")

    # Owner estimates are intervals, not exact counts.
    # For example, "20,000 - 50,000".
    owner_text = games[
        "estimated_owners"
    ].astype("string")

    bounds = owner_text.str.extract(
        r"^\s*([\d,]+)\s*-\s*([\d,]+)\s*$"
    )

    games["owners_min"] = pd.to_numeric(
        bounds[0].str.replace(
            ",", "", regex=False
        ),
        errors="coerce",
    ).astype("Int64")

    games["owners_max"] = pd.to_numeric(
        bounds[1].str.replace(
            ",", "", regex=False
        ),
        errors="coerce",
    ).astype("Int64")

    # --------------------------------------------------------
    # 10. Metacritic indicator
    # --------------------------------------------------------

    # A score of zero is generally an unavailable score
    # in this dataset. Preserve the original numeric value
    # and add an explicit reported-score flag.

    games["has_metacritic_score"] = (
        pd.to_numeric(
            games["metacritic_score"],
            errors="coerce",
        ).gt(0)
    )

    # --------------------------------------------------------
    # 11. Integrity validation
    # --------------------------------------------------------

    print("\nValidating explorer dataset...")

    require(
        len(games) == 124146,
        "Explorer row count does not match source.",
    )

    require(
        games["appID"].is_unique,
        "Explorer contains duplicate appIDs.",
    )

    require(
        games["source_reviews"].sum()
        == full["source_reviews"].sum(),
        "Total source reviews changed after joining.",
    )

    primary = games.loc[
        games["is_primary_population"]
        .fillna(False)
        .astype(bool)
    ]

    require(
        len(primary) == 53172,
        "Primary population must contain 53,172 games.",
    )

    cohort_2024 = primary.loc[
        primary["release_year"].eq(2024)
    ]

    require(
        len(cohort_2024) == 18074,
        "2024 cohort count changed.",
    )

    action_2024 = cohort_2024[
        "genre_list"
    ].apply(
        lambda labels: (
            "Action" in labels
            if isinstance(
                labels, (list, tuple, np.ndarray)
            )
            else False
        )
    )

    require(
        int(action_2024.sum()) == 7009,
        "2024 Action-game count changed.",
    )

    positivity = games[
        "source_positive_pct"
    ].dropna()

    require(
        positivity.between(0, 100).all(),
        "Invalid positive-review percentages.",
    )

    invalid_owners = (
        games["owners_min"].notna()
        & games["owners_max"].notna()
        & games["owners_min"].gt(
            games["owners_max"]
        )
    )

    require(
        not invalid_owners.any(),
        "Invalid estimated-owner intervals.",
    )

    # --------------------------------------------------------
    # 12. Save new exploration-ready dataset
    # --------------------------------------------------------

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    games.to_parquet(
        OUTPUT_PATH,
        index=False,
    )

    # Verify the saved file, not just the in-memory data.
    saved = pd.read_parquet(
        OUTPUT_PATH,
        columns=[
            "appID",
            "release_year",
            "source_reviews",
            "source_positive_pct",
        ],
    )

    require(
        len(saved) == len(games),
        "Saved Parquet row count mismatch.",
    )

    require(
        saved["appID"].is_unique,
        "Saved Parquet contains duplicate IDs.",
    )

    # --------------------------------------------------------
    # 13. Print useful diagnostic results
    # --------------------------------------------------------

    print("\n" + "=" * 72)
    print("EXPLORER DATASET SUMMARY")
    print("=" * 72)

    print(f"Records: {len(games):,}")
    print(f"Columns: {len(games.columns)}")
    print(f"Primary games: {len(primary):,}")

    print(
        "Games with named developers: "
        f"{games['developer_count'].gt(0).sum():,}"
    )

    print(
        "Games with named publishers: "
        f"{games['publisher_count'].gt(0).sum():,}"
    )

    print(
        "Games with language metadata: "
        f"{games['language_count'].gt(0).sum():,}"
    )

    print(
        "Games with reported Metacritic scores: "
        f"{games['has_metacritic_score'].sum():,}"
    )

    print(
        "Games with positive peak-CCU values: "
        f"{games['peak_ccu'].gt(0).sum():,}"
    )

    print(
        "Games with 0–0 owner estimates: "
        f"{games['estimated_owners'].eq('0 - 0').sum():,}"
    )

    print(
        "Games with parsed owner ranges: "
        f"{games['owners_min'].notna().sum():,}"
    )

    jan_first = (
        primary["release_date"].dt.month.eq(1)
        & primary["release_date"].dt.day.eq(1)
    )

    print(
        "Primary games dated January 1: "
        f"{jan_first.sum():,} "
        f"({100 * jan_first.mean():.2f}%)"
    )

    print("\n" + "=" * 72)
    print("STAGE 9.2A — EXPLORER DATA VALIDATION PASSED")
    print("=" * 72)

    print(f"\nCreated: {OUTPUT_PATH}")

    print(
        "\nThe original, full-population and enriched "
        "datasets were not modified."
    )


if __name__ == "__main__":
    main()
