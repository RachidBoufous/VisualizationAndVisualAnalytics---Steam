
from pathlib import Path

import pandas as pd
import streamlit as st

DASHBOARD_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = DASHBOARD_DIR.parent


@st.cache_data
def load_dashboard_csv(filename):
    path = DASHBOARD_DIR / filename

    if not path.is_file():
        raise FileNotFoundError(
            f"Dashboard dataset not found: {path}"
        )

    return pd.read_csv(path)


@st.cache_data
def load_project_csv(filename):
    path = PROJECT_DIR / filename

    if not path.is_file():
        raise FileNotFoundError(
            f"Project dataset not found: {path}"
        )

    return pd.read_csv(path)


def filter_years(data, year_column, selected_years):
    return data.loc[
        data[year_column].isin(selected_years)
    ].copy()
