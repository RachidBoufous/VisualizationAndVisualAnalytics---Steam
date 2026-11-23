
"""
SteamScope 2.0 — Available Release Years

Reads the actual release years from the complete
exploration-ready Steam dataset.

The global sidebar filter is managed in app.py.
"""

from pathlib import Path

import pandas as pd
import streamlit as st


ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = (
    ROOT
    / "data/processed/dashboard_explorer_games.parquet"
)


@st.cache_data(show_spinner=False)
def get_available_exploration_years():
    """
    Return every valid release year found in the
    Steam exploration dataset.
    """

    if not DATA_PATH.is_file():
        raise FileNotFoundError(
            f"Explorer dataset not found: {DATA_PATH}"
        )

    data = pd.read_parquet(
        DATA_PATH,
        columns=["release_year"],
    )

    numeric_years = pd.to_numeric(
        data["release_year"],
        errors="coerce",
    ).dropna()

    numeric_years = numeric_years.loc[
        numeric_years.gt(0)
    ]

    years = sorted(
        numeric_years.astype(int).unique().tolist()
    )

    if not years:
        raise ValueError(
            "No valid release years found."
        )

    return tuple(years)
