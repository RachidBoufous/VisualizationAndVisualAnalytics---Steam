
"""
SteamScope — Shared Data Loading

Loads prepared Parquet datasets with Streamlit caching.
Every analytical page should use these functions.
"""

from pathlib import Path

import pandas as pd
import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parents[2]

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def validate_dataset(data, required_columns, name):
    """Fail early when a prepared dataset is invalid."""

    missing = set(required_columns) - set(data.columns)

    if missing:
        raise ValueError(
            f"{name} is missing columns: {sorted(missing)}"
        )

    if data["appID"].isna().any():
        raise ValueError(f"{name} contains missing appIDs.")

    if data["appID"].duplicated().any():
        raise ValueError(f"{name} contains duplicate appIDs.")


@st.cache_data(show_spinner="Loading Steam population...")
def load_full_games():

    path = PROCESSED_DIR / "dashboard_full_games.parquet"

    data = pd.read_parquet(path)

    validate_dataset(
        data,
        required_columns=[
            "appID",
            "name",
            "release_year",
            "source_reviews",
            "source_zero_reviews",
            "genre_list",
            "likely_playtest",
            "is_primary_population",
        ],
        name="Full population",
    )

    return data


@st.cache_data(show_spinner="Loading enriched games...")
def load_enriched_games():

    path = PROCESSED_DIR / "dashboard_enriched_games.parquet"

    data = pd.read_parquet(path)

    validate_dataset(
        data,
        required_columns=[
            "appID",
            "name",
            "release_year",
            "genre_list",
            "likely_playtest",
            "sample_weight",
            "current_price_usd",
            "api_reviews",
            "api_positive_pct",
            "has_valid_api_reviews",
        ],
        name="Enriched sample",
    )

    return data
