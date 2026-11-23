
# ============================================================
# STEAMSCOPE — DASHBOARD DATA PREPARATION
# Stage 1.2
#
# Input:
#   data/raw/steam_source.parquet
#   data/processed/steam_enriched_2021_2025.parquet
#
# Output:
#   data/processed/dashboard_full_games.parquet
#   data/processed/dashboard_enriched_games.parquet
#
# Original files are never modified.
# ============================================================

from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"

SOURCE_PATH = RAW_DIR / "steam_source.parquet"
ENRICHED_PATH = PROCESSED_DIR / "steam_enriched_2021_2025.parquet"

FULL_OUTPUT = PROCESSED_DIR / "dashboard_full_games.parquet"
ENRICHED_OUTPUT = PROCESSED_DIR / "dashboard_enriched_games.parquet"

EXPECTED_PRIMARY_COUNTS = {
    2021: 10394,
    2022: 11380,
    2023: 13324,
    2024: 18074,
}

REVIEW_STRATA = [
    "0 reviews",
    "1-9",
    "10-99",
    "100-999",
    "1000+",
]


def print_section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def available_columns(path):
    return set(pq.ParquetFile(path).schema_arrow.names)


def normalize_genres(value):
    """Convert Steam genre arrays into consistent string lists."""

    if isinstance(value, (list, tuple, np.ndarray)):
        values = value
    elif isinstance(value, str):
        values = [value]
    else:
        return []

    return sorted({
        str(item).strip()
        for item in values
        if item is not None and str(item).strip()
    })


def calculate_review_stratum(counts):
    return pd.cut(
        counts,
        bins=[-0.1, 0, 9, 99, 999, np.inf],
        labels=REVIEW_STRATA,
    ).astype("string")


def load_full_population():
    print_section("1. LOADING ORIGINAL POPULATION")

    required = {
        "appID",
        "name",
        "release_date",
        "positive",
        "negative",
        "genres",
    }

    optional = {"price"}

    existing = available_columns(SOURCE_PATH)
    missing = required - existing

    if missing:
        raise ValueError(
            f"Missing source columns: {sorted(missing)}"
        )

    columns = sorted(required | (optional & existing))

    src = pd.read_parquet(
        SOURCE_PATH,
        columns=columns,
    )

    if len(src) != 124146:
        raise ValueError(
            f"Unexpected source size: {len(src)}"
        )

    src["appID"] = src["appID"].astype("string").str.strip()

    if src["appID"].isna().any():
        raise ValueError("Source contains missing appIDs.")

    if src["appID"].duplicated().any():
        raise ValueError("Source contains duplicate appIDs.")

    # Keep original title, but normalize missing titles
    src["name"] = src["name"].astype("string")

    # Parse release dates
    src["release_date"] = pd.to_datetime(
        src["release_date"],
        errors="coerce",
    )

    src["release_year"] = (
        src["release_date"].dt.year.astype("Int64")
    )

    # Preserve missing-count information before conversion
    positive = pd.to_numeric(
        src["positive"], errors="coerce"
    )

    negative = pd.to_numeric(
        src["negative"], errors="coerce"
    )

    src["source_count_missing"] = (
        positive.isna() | negative.isna()
    )

    # This matches the convention used in the notebooks
    src["source_positive"] = positive.fillna(0)
    src["source_negative"] = negative.fillna(0)

    src["source_reviews"] = (
        src["source_positive"]
        + src["source_negative"]
    )

    if (src["source_reviews"] < 0).any():
        raise ValueError("Negative review counts detected.")

    src["source_zero_reviews"] = (
        src["source_reviews"] == 0
    )

    # Normalize genre arrays
    src["genre_list"] = (
        src["genres"].apply(normalize_genres)
    )

    src["genre_count"] = (
        src["genre_list"].apply(len)
    )

    # Preserve heuristic Playtest detection
    src["likely_playtest"] = (
        src["name"]
        .fillna("")
        .str.contains(
            r"\bplaytest\b",
            case=False,
            regex=True,
        )
    )

    # Primary 2021–2024 analysis population
    src["is_primary_population"] = (
        src["release_year"].between(2021, 2024)
        & ~src["likely_playtest"]
    )

    # Review categories used in the original sampling
    src["review_stratum"] = calculate_review_stratum(
        src["source_reviews"]
    )

    output_columns = [
        "appID",
        "name",
        "release_date",
        "release_year",
        "source_positive",
        "source_negative",
        "source_reviews",
        "source_zero_reviews",
        "source_count_missing",
        "genre_list",
        "genre_count",
        "likely_playtest",
        "is_primary_population",
        "review_stratum",
    ]

    # Original source price can be useful for diagnostics,
    # but must not be confused with Store API price.
    if "price" in src.columns:
        src["source_price"] = pd.to_numeric(
            src["price"], errors="coerce"
        )
        output_columns.append("source_price")

    full = src[output_columns].copy()

    print("Full source games:", f"{len(full):,}")
    print("Games with missing review components:",
          f"{full['source_count_missing'].sum():,}")
    print("Games with missing genres:",
          f"{full['genre_count'].eq(0).sum():,}")

    return full


def validate_primary_population(full):
    print_section("2. VALIDATING PRIMARY POPULATION")

    primary = full.loc[
        full["is_primary_population"]
    ].copy()

    observed = (
        primary.groupby("release_year")
        .size()
        .to_dict()
    )

    for year, expected in EXPECTED_PRIMARY_COUNTS.items():
        actual = observed.get(year, 0)

        if actual != expected:
            raise AssertionError(
                f"{year}: expected {expected}, got {actual}"
            )

        print(f"{year}: {actual:,} games — PASS")

    assert len(primary) == 53172

    print("\nTotal primary games:", f"{len(primary):,}")

    # Check two previously validated headline findings
    cohort = primary.loc[
        primary["release_year"] == 2024
    ]

    zero_pct = (
        100 * cohort["source_zero_reviews"].mean()
    )

    n_top = max(1, int(np.ceil(len(cohort) * 0.01)))

    top_pct = (
        100
        * cohort["source_reviews"].nlargest(n_top).sum()
        / cohort["source_reviews"].sum()
    )

    print(f"2024 zero-review rate: {zero_pct:.3f}%")
    print(f"2024 top-1% review share: {top_pct:.3f}%")

    assert abs(zero_pct - 31.183) < 0.1
    assert abs(top_pct - 82.132) < 0.5

    print("\nPrimary population validation: PASS")


def load_enriched_sample(full):
    print_section("3. LOADING ENRICHED SAMPLE")

    required = {
        "appID",
        "store_is_free",
        "store_current_price",
        "reviews_status",
        "reviews_total_reviews",
        "reviews_total_positive",
        "reviews_total_negative",
    }

    optional = {
        "store_status",
        "players_current_players",
    }

    existing = available_columns(ENRICHED_PATH)
    missing = required - existing

    if missing:
        raise ValueError(
            f"Missing enriched columns: {sorted(missing)}"
        )

    columns = sorted(required | (optional & existing))

    api = pd.read_parquet(
        ENRICHED_PATH,
        columns=columns,
    )

    api["appID"] = api["appID"].astype("string").str.strip()

    if len(api) != 15000:
        raise ValueError(
            f"Expected 15,000 enriched games, got {len(api)}"
        )

    if api["appID"].isna().any():
        raise ValueError("Enriched sample contains missing appIDs.")

    if api["appID"].duplicated().any():
        raise ValueError("Enriched sample contains duplicate appIDs.")

    # Match API observations with original game information
    enriched = api.merge(
        full,
        on="appID",
        how="left",
        validate="one_to_one",
        indicator=True,
    )

    missing_matches = (
        enriched["_merge"] != "both"
    ).sum()

    if missing_matches:
        raise ValueError(
            f"{missing_matches} sampled games did not "
            "match the original population."
        )

    enriched = enriched.drop(columns="_merge")

    # --------------------------------------------------------
    # Store API price
    # --------------------------------------------------------

    price = pd.to_numeric(
        enriched["store_current_price"],
        errors="coerce",
    )

    is_free = (
        enriched["store_is_free"]
        .eq(True)
        .fillna(False)
    )

    # Free products have price zero.
    # For non-free products, invalid or zero prices
    # are treated as unknown rather than automatically free.
    price = price.where(price >= 0)
    price = price.mask(is_free, 0.0)
    price = price.mask(~is_free & price.le(0))

    enriched["current_price_usd"] = price

    # --------------------------------------------------------
    # Steam Reviews API
    # --------------------------------------------------------

    numeric_review_columns = {
        "reviews_total_reviews": "api_reviews",
        "reviews_total_positive": "api_positive",
        "reviews_total_negative": "api_negative",
    }

    for source_col, target_col in numeric_review_columns.items():
        enriched[target_col] = pd.to_numeric(
            enriched[source_col],
            errors="coerce",
        )

    enriched["api_rating_count"] = (
        enriched["api_positive"]
        + enriched["api_negative"]
    )

    valid_api = (
        enriched["reviews_status"].eq("success")
        & enriched["api_reviews"].ge(0)
        & enriched["api_rating_count"].ge(0)
    )

    enriched["has_valid_api_reviews"] = valid_api

    enriched["api_positive_pct"] = (
        100
        * enriched["api_positive"]
        / enriched["api_rating_count"].replace(0, np.nan)
    )

    # Never treat missing API reviews as zero reviews.
    enriched["api_has_any_reviews"] = (
        enriched["api_reviews"].gt(0).where(valid_api)
    )

    if "players_current_players" in enriched.columns:
        enriched["current_players_snapshot"] = pd.to_numeric(
            enriched["players_current_players"],
            errors="coerce",
        )

    # --------------------------------------------------------
    # Reconstruct original post-stratification weights
    # --------------------------------------------------------

    keys = ["release_year", "review_stratum"]

    population_2021_2025 = full.loc[
        full["release_year"].between(2021, 2025)
    ]

    pop_counts = (
        population_2021_2025.groupby(keys)
        .size()
        .rename("population_n")
        .reset_index()
    )

    sample_counts = (
        enriched.groupby(keys)
        .size()
        .rename("sample_n")
        .reset_index()
    )

    weight_lookup = pop_counts.merge(
        sample_counts,
        on=keys,
        how="left",
        validate="one_to_one",
    )

    missing_strata = weight_lookup.loc[
        weight_lookup["sample_n"].isna()
    ]

    if not missing_strata.empty:
        raise ValueError(
            "Some population strata have no sampled games:\n"
            + missing_strata.to_string(index=False)
        )

    weight_lookup["sample_weight"] = (
        weight_lookup["population_n"]
        / weight_lookup["sample_n"]
    )

    enriched = enriched.merge(
        weight_lookup[keys + ["sample_weight"]],
        on=keys,
        how="left",
        validate="many_to_one",
    )

    if enriched["sample_weight"].isna().any():
        raise ValueError("Missing reconstructed sample weights.")

    print("Enriched games:", f"{len(enriched):,}")
    print(
        "Games with valid API reviews:",
        f"{enriched['has_valid_api_reviews'].sum():,}",
    )
    print(
        "Games with available current prices:",
        f"{enriched['current_price_usd'].notna().sum():,}",
    )

    # Preserve all matched games, including unsuccessful API calls
    # and likely Playtests. Filters are applied in the dashboard.
    keep = [
        "appID",
        "name",
        "release_date",
        "release_year",
        "genre_list",
        "genre_count",
        "likely_playtest",
        "is_primary_population",
        "review_stratum",
        "sample_weight",
        "source_reviews",
        "source_positive",
        "source_negative",
        "source_zero_reviews",
        "source_count_missing",
        "store_is_free",
        "current_price_usd",
        "reviews_status",
        "has_valid_api_reviews",
        "api_reviews",
        "api_positive",
        "api_negative",
        "api_rating_count",
        "api_positive_pct",
        "api_has_any_reviews",
    ]

    for optional_col in [
        "source_price",
        "store_status",
        "current_players_snapshot",
    ]:
        if optional_col in enriched.columns:
            keep.append(optional_col)

    return enriched[keep].copy()


def main():
    print_section("STEAMSCOPE — DASHBOARD DATA PREPARATION")

    full = load_full_population()
    validate_primary_population(full)

    enriched = load_enriched_sample(full)

    print_section("4. SAVING DASHBOARD DATASETS")

    full.to_parquet(
        FULL_OUTPUT,
        index=False,
        compression="zstd",
    )

    enriched.to_parquet(
        ENRICHED_OUTPUT,
        index=False,
        compression="zstd",
    )

    for path in [FULL_OUTPUT, ENRICHED_OUTPUT]:
        metadata = pq.ParquetFile(path).metadata

        print(
            f"{path.name}: "
            f"{metadata.num_rows:,} rows, "
            f"{path.stat().st_size / 1024**2:.2f} MB"
        )

    print_section("5. FINAL VALIDATION")

    assert len(full) == 124146
    assert len(enriched) == 15000

    assert (
        enriched["release_year"]
        .between(2021, 2024)
        .sum()
        == 12000
    )

    assert enriched["sample_weight"].gt(0).all()

    print("Source population size: PASS")
    print("Enriched sample size: PASS")
    print("2021–2024 sample size: PASS")
    print("Sample weights: PASS")
    print("\nSTAGE 1.2 COMPLETE")


if __name__ == "__main__":
    main()
