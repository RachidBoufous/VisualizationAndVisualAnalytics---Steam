
"""
SteamScope 2.0 — Interactive Explorer Data Audit
================================================

Purpose:
    Discover which dataset fields can support
    meaningful interactive data exploration.

Run:
    python scripts/audit_explorer.py

Inputs (READ ONLY):
    data/raw/steam_source.parquet
    data/processed/dashboard_full_games.parquet
    data/processed/dashboard_enriched_games.parquet

Outputs:
    reports/steam_explorer_fields.csv
    reports/steam_genre_inventory.csv

The original and prepared datasets are never modified.
"""

from pathlib import Path

import numpy as np
import pandas as pd


# ============================================================
# 1. CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

REPORTS = ROOT / "reports"
REPORTS.mkdir(parents=True, exist_ok=True)

SOURCES = {
    "original": ROOT / "data/raw/steam_source.parquet",
    "full": ROOT / "data/processed/dashboard_full_games.parquet",
    "enriched": ROOT / "data/processed/dashboard_enriched_games.parquet",
}

PRIMARY_YEARS = [2021, 2022, 2023, 2024]

INTERESTING_FIELDS = [
    "genre",
    "tag",
    "categor",
    "develop",
    "publish",
    "platform",
    "windows",
    "linux",
    "mac",
    "language",
    "review",
    "positive",
    "negative",
    "price",
    "free",
    "player",
    "release",
    "achiev",
    "dlc",
    "metacritic",
    "owner",
    "controller",
    "recommend",
    "website",
    "description",
]


# ============================================================
# 2. HELPER FUNCTIONS
# ============================================================

def is_present(value):
    """
    Identify meaningful, non-empty values.

    Handles:
        None / NaN / pd.NA
        Strings
        Lists
        NumPy arrays
        Dictionaries
        Numbers
        Booleans
    """

    if value is None or value is pd.NA:
        return False

    if isinstance(value, str):
        return bool(value.strip())

    if isinstance(
        value,
        (list, tuple, np.ndarray, dict, set)
    ):
        return len(value) > 0

    try:
        missing = pd.isna(value)

        if np.isscalar(missing):
            return not bool(missing)

    except (TypeError, ValueError):
        pass

    return True


def preview_value(value, max_length=100):
    """Create a readable example of a field."""

    if isinstance(value, np.ndarray):
        value = value.tolist()

    result = str(value)

    if len(result) > max_length:
        result = result[:max_length] + "..."

    return result


def print_heading(title):
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)


def profile_dataset(name, frame):
    """
    Inspect each column and calculate:

        Data type
        Number of rows
        Non-empty values
        Coverage percentage
        Distinct values
        Whether it contains nested data
        Example value
    """

    records = []

    for column in frame.columns:

        series = frame[column]

        present_mask = series.map(is_present)

        present = series.loc[present_mask]

        available_count = int(present_mask.sum())

        coverage = (
            100 * available_count / len(frame)
            if len(frame) > 0
            else 0
        )

        nested = any(
            isinstance(
                value,
                (list, tuple, np.ndarray, dict, set)
            )
            for value in present.head(100)
        )

        if nested:
            distinct = np.nan
        else:
            try:
                distinct = int(
                    series.nunique(dropna=True)
                )
            except (TypeError, ValueError):
                distinct = np.nan

        example = (
            preview_value(present.iloc[0])
            if not present.empty
            else ""
        )

        records.append({
            "dataset": name,
            "field": column,
            "dtype": str(series.dtype),
            "total_rows": len(frame),
            "available_values": available_count,
            "missing_or_empty_values": (
                len(frame) - available_count
            ),
            "coverage_pct": round(coverage, 2),
            "distinct_values": distinct,
            "nested_field": nested,
            "example": example,
        })

    return pd.DataFrame(records)


# ============================================================
# 3. LOAD ALL THREE DATASETS
# ============================================================

print_heading("STEAMSCOPE 2.0 — DATA EXPLORATION AUDIT")

datasets = {}

for name, path in SOURCES.items():

    if not path.is_file():
        raise FileNotFoundError(
            f"Required dataset not found: {path}"
        )

    frame = pd.read_parquet(path)

    datasets[name] = frame

    print(
        f"\n{name.upper():<12} "
        f"{len(frame):>9,} records | "
        f"{len(frame.columns):>3} columns"
    )

original = datasets["original"]
full = datasets["full"]
enriched = datasets["enriched"]


# ============================================================
# 4. VERIFY OUR EXISTING RESEARCH POPULATIONS
# ============================================================

print_heading("REFERENCE POPULATION VALIDATION")

primary = full.loc[
    full["release_year"].isin(PRIMARY_YEARS)
    & ~full["likely_playtest"]
        .fillna(False)
        .astype(bool)
].copy()

assert len(full) == 124146, (
    f"Expected 124146 source records, got {len(full)}"
)

assert len(enriched) == 15000, (
    f"Expected 15000 enriched records, got {len(enriched)}"
)

assert len(primary) == 53172, (
    f"Expected 53172 primary games, got {len(primary)}"
)

print(f"Original/full records: {len(full):,}")
print(f"Enriched sample:       {len(enriched):,}")
print(f"Primary 2021–2024:    {len(primary):,}")

print("\nAll reference population checks passed.")


# ============================================================
# 5. INVENTORY EVERY FIELD
# ============================================================

print_heading("COMPLETE FIELD INVENTORY")

field_profiles = []

for name, frame in datasets.items():

    print(f"\nProfiling {name} dataset...")

    profile = profile_dataset(
        name=name,
        frame=frame,
    )

    field_profiles.append(profile)

field_audit = pd.concat(
    field_profiles,
    ignore_index=True,
)

field_path = (
    REPORTS / "steam_explorer_fields.csv"
)

field_audit.to_csv(
    field_path,
    index=False,
    encoding="utf-8-sig",
)

print(f"\nSaved field inventory: {field_path}")


# ============================================================
# 6. PRINT ORIGINAL DATASET COLUMNS
# ============================================================

print_heading("ORIGINAL STEAM DATASET — ALL COLUMNS")

for i, column in enumerate(original.columns, start=1):

    print(
        f"{i:>2}. {column:<35} "
        f"{str(original[column].dtype)}"
    )


# ============================================================
# 7. IDENTIFY POTENTIAL EXPLORATION FIELDS
# ============================================================

print_heading("POTENTIAL DASHBOARD EXPLORATION DIMENSIONS")

candidates = field_audit.loc[
    field_audit["field"].str.lower().apply(
        lambda value: any(
            term in value
            for term in INTERESTING_FIELDS
        )
    )
].copy()

for name in SOURCES:

    subset = candidates.loc[
        candidates["dataset"].eq(name)
    ]

    print(f"\n--- {name.upper()} ---")

    if subset.empty:
        print("No matching fields found.")
        continue

    for row in subset.itertuples(index=False):

        print(
            f"{row.field:<40} "
            f"{row.coverage_pct:>6.2f}% coverage | "
            f"{row.dtype}"
        )


# ============================================================
# 8. EXPLORE GENRES
# ============================================================

print_heading("GENRE INVENTORY — PRIMARY POPULATION")

genre_rows = (
    primary[
        ["appID", "release_year", "genre_list"]
    ]
    .explode(
        "genre_list",
        ignore_index=True,
    )
    .rename(
        columns={"genre_list": "genre"}
    )
)

genre_rows = (
    genre_rows
    .dropna(subset=["genre"])
    .drop_duplicates(
        subset=[
            "appID",
            "release_year",
            "genre",
        ]
    )
    .reset_index(drop=True)
)

genre_counts = (
    genre_rows
    .groupby("genre")
    .agg(
        games=("appID", "nunique")
    )
    .sort_values(
        "games",
        ascending=False,
    )
    .reset_index()
)

genre_counts["share_of_primary_games_pct"] = (
    100 * genre_counts["games"] / len(primary)
)

genre_path = (
    REPORTS / "steam_genre_inventory.csv"
)

genre_counts.to_csv(
    genre_path,
    index=False,
    encoding="utf-8-sig",
)

distinct_genres = len(genre_counts)

games_with_genres = (
    genre_rows["appID"].nunique()
)

games_without_genres = (
    len(primary) - games_with_genres
)

print(f"\nDistinct genre labels: {distinct_genres}")

print(
    f"Games with genre labels: "
    f"{games_with_genres:,}"
)

print(
    f"Games without genre labels: "
    f"{games_without_genres:,}"
)

print("\nTOP 25 GENRES:")

print(
    genre_counts
    .head(25)
    .round(2)
    .to_string(index=False)
)

print(
    "\nNOTE: Genre labels overlap. A game can "
    "belong to multiple genres, so the percentages "
    "do not add up to 100%."
)


# ============================================================
# 9. RELEASE YEAR DISTRIBUTION
# ============================================================

print_heading("RELEASE YEAR DISTRIBUTION")

release_counts = (
    primary
    .groupby("release_year")
    .agg(
        games=("appID", "size"),
        zero_review_games=(
            "source_reviews",
            lambda x: int(x.eq(0).sum()),
        ),
        median_reviews=(
            "source_reviews",
            "median",
        ),
    )
    .reset_index()
)

release_counts["zero_review_pct"] = (
    100
    * release_counts["zero_review_games"]
    / release_counts["games"]
)

print(
    release_counts
    .round(2)
    .to_string(index=False)
)


# ============================================================
# 10. RELEASE DATE QUALITY AND SEASONALITY
# ============================================================

print_heading("RELEASE CALENDAR FEASIBILITY")

if "release_date" in primary.columns:

    try:
        release_dates = pd.to_datetime(
            primary["release_date"],
            errors="coerce",
            format="mixed",
        )

    except TypeError:
        release_dates = pd.to_datetime(
            primary["release_date"],
            errors="coerce",
        )

    valid_dates = release_dates.dropna()

    print(
        f"\nValid release dates: "
        f"{len(valid_dates):,} / {len(primary):,}"
    )

    print(
        "Date coverage: "
        f"{100 * len(valid_dates) / len(primary):.2f}%"
    )

    if not valid_dates.empty:

        print(f"Earliest date: {valid_dates.min()}")
        print(f"Latest date:   {valid_dates.max()}")

        monthly_counts = (
            valid_dates.dt.month
            .value_counts()
            .sort_index()
        )

        weekday_counts = (
            valid_dates.dt.day_name()
            .value_counts()
        )

        print("\nGames released by calendar month:")
        print(monthly_counts.to_string())

        print("\nGames released by weekday:")
        print(weekday_counts.to_string())

        print(
            "\nPotential visualizations:"
            "\n- Release timeline"
            "\n- Monthly release seasonality"
            "\n- Release calendar heatmap"
            "\n- Weekday release distributions"
        )


# ============================================================
# 11. REVIEW DISTRIBUTION
# ============================================================

print_heading("REVIEW DISTRIBUTION FEASIBILITY")

reviews = pd.to_numeric(
    primary["source_reviews"],
    errors="coerce",
)

print(f"\nGames: {len(reviews):,}")

print(
    f"Zero-review games: "
    f"{reviews.eq(0).sum():,}"
)

print(
    f"Games with 1+ reviews: "
    f"{reviews.ge(1).sum():,}"
)

print(
    f"Games with 10+ reviews: "
    f"{reviews.ge(10).sum():,}"
)

print(
    f"Games with 100+ reviews: "
    f"{reviews.ge(100).sum():,}"
)

print(
    f"Games with 1000+ reviews: "
    f"{reviews.ge(1000).sum():,}"
)

print(f"\nMedian reviews: {reviews.median():,.1f}")

print(
    f"90th percentile: "
    f"{reviews.quantile(0.90):,.1f}"
)

print(
    f"99th percentile: "
    f"{reviews.quantile(0.99):,.1f}"
)

print(f"Maximum reviews: {reviews.max():,.0f}")

print(
    "\nPotential visualizations:"
    "\n- Interactive review histogram"
    "\n- Review-count ECDF"
    "\n- Top-games ranking"
    "\n- Long-tail / rank-review distribution"
    "\n- Review-volume segment comparisons"
)


# ============================================================
# 12. POSITIVE / NEGATIVE REVIEW AVAILABILITY
# ============================================================

print_heading("PLAYER RECEPTION DATA")

for dataset_name, frame in datasets.items():

    print(f"\n--- {dataset_name.upper()} ---")

    for column in frame.columns:

        lower = column.lower()

        if (
            "positive" in lower
            or "negative" in lower
            or "score" in lower
            or "rating" in lower
        ):

            series = frame[column]

            available = int(
                series.map(is_present).sum()
            )

            print(
                f"{column:<40} "
                f"{available:,} available"
            )

print(
    "\nPotential visualizations:"
    "\n- Positive-review percentage distribution"
    "\n- Genre reception comparisons"
    "\n- Review volume versus positivity"
    "\n- Top positively rated games"
    "\n- Rating confidence / minimum-review filters"
)

print(
    "\nIMPORTANT: Zero-review games do not have "
    "a meaningful positive-review percentage."
)


# ============================================================
# 13. PRICE AND STORE DATA AVAILABILITY
# ============================================================

print_heading("PRICE AND STORE DATA")

price_columns = [
    column
    for column in enriched.columns
    if (
        "price" in column.lower()
        or "free" in column.lower()
    )
]

for column in price_columns:

    values = enriched[column]

    available = int(
        values.map(is_present).sum()
    )

    print(
        f"{column:<40} "
        f"{available:,} available"
    )

if "current_price_usd" in enriched.columns:

    prices = pd.to_numeric(
        enriched["current_price_usd"],
        errors="coerce",
    )

    print("\nCurrent-price summary:")

    print(f"Known prices: {prices.notna().sum():,}")
    print(f"Zero prices: {prices.eq(0).sum():,}")

    if prices.notna().any():
        print(f"Median price: ${prices.median():.2f}")
        print(f"Maximum price: ${prices.max():.2f}")

print(
    "\nIMPORTANT: The enriched price field is "
    "a Store API snapshot, not a historical price."
)


# ============================================================
# 14. PLAYER COUNT DATA
# ============================================================

print_heading("PLAYER ACTIVITY AVAILABILITY")

player_columns = [
    column
    for column in enriched.columns
    if "player" in column.lower()
]

if not player_columns:

    print("No player-count fields found.")

else:

    for column in player_columns:

        numeric = pd.to_numeric(
            enriched[column],
            errors="coerce",
        )

        print(f"\nField: {column}")

        print(
            f"Non-missing: "
            f"{numeric.notna().sum():,}"
        )

        print(
            f"Positive player counts: "
            f"{numeric.gt(0).sum():,}"
        )

        print(
            f"Zero counts: "
            f"{numeric.eq(0).sum():,}"
        )

        if numeric.notna().any():

            print(
                f"Maximum observed value: "
                f"{numeric.max():,.0f}"
            )

print(
    "\nIMPORTANT: A snapshot of concurrent players "
    "cannot tell us which games were played the most "
    "during a historical calendar year."
)


# ============================================================
# 15. FINAL SUMMARY
# ============================================================

print_heading("AUDIT COMPLETED SUCCESSFULLY")

print("\nSaved reports:")

print(f"1. {field_path}")
print(f"2. {genre_path}")

print(
    "\nOriginal and processed Parquet datasets "
    "were not modified."
)

print(
    "\nNEXT STEP:"
    "\nUse these reports to design SteamScope 2.0's "
    "interactive Game Explorer and Steam Universe."
)
