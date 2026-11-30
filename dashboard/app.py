
"""
SteamScope — Interactive Steam Market Observatory

Application entry point:
    python -m streamlit run dashboard/app.py
"""

from pathlib import Path

import pandas as pd
import streamlit as st

from core.state import (
    initialize_global_state,
    get_selected_years,
)
from core.visual_style import apply_steamscope_theme


from core.exploration_years import get_available_exploration_years


# ============================================================
# 1. APPLICATION CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="SteamScope | Steam Visibility Analytics",
    page_icon=":material/sports_esports:",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_steamscope_theme()
ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parent

# ============================================================
# 2. READ AVAILABLE RELEASE YEARS
# ============================================================

@st.cache_data
def load_available_years():
    path = ROOT / "market_attention_overview.csv"

    if not path.is_file():
        raise FileNotFoundError(
            f"Required dashboard file not found: {path}"
        )

    data = pd.read_csv(path)

    if "Year" not in data.columns:
        raise ValueError(
            "The market overview file has no Year column."
        )

    return sorted(
        data["Year"]
        .dropna()
        .astype(int)
        .unique()
        .tolist()
    )


try:
    AVAILABLE_YEARS = list(get_available_exploration_years())

except (FileNotFoundError, ValueError) as exc:
    st.error(f"Dashboard initialization failed: {exc}")
    st.stop()


# ============================================================
# 3. PERSISTENT GLOBAL YEAR FILTER STATE
# ============================================================

# Application state is kept separately from widget state.
# This prevents the selected years from disappearing
# when navigating between Streamlit pages.

initialize_global_state(AVAILABLE_YEARS)

if "_selected_years_input" not in st.session_state:
    st.session_state["_selected_years_input"] = list(
        st.session_state["selected_years"]
    )


def reset_global_years():
    """Restore all available release years."""

    years = AVAILABLE_YEARS.copy()

    st.session_state["_selected_years_input"] = years
    st.session_state["selected_years"] = years


# ============================================================
# 4. SIDEBAR IDENTITY
# ============================================================

with st.sidebar:

    st.markdown("## SteamScope")

    st.caption(
        "Steam's Visibility Crisis: "
        "More Games, Less Attention?"
    )

    st.divider()


# ============================================================
# 5. PAGE NAVIGATION
# ============================================================


# ============================================================
# NAVIGATION — EXPLORE + RESEARCH
# ============================================================

page_definitions = {
    "Explore Steam": [
        st.Page(
            "pages/universe.py",
            title="Steam Catalog",
            icon=":material/public:",
            default=True,
        ),
        st.Page(
            "pages/explorer.py",
            title="Game Explorer",
            icon=":material/search:",
        ),
        st.Page(
            "pages/genre_intelligence.py",
            title="Genre Analysis",
            icon=":material/hub:",
        ),
    ],
    "Research & Insights": [
        st.Page(
            "pages/overview.py",
            title="Market Overview",
            icon=":material/bar_chart:",
        ),
        st.Page(
            "pages/attention.py",
            title="Review Concentration",
            icon=":material/track_changes:",
        ),
        st.Page(
            "pages/genres.py",
            title="Genre Research",
            icon=":material/show_chart:",
        ),
        st.Page(
            "pages/pricing.py",
            title="Price & Reviews",
            icon=":material/sell:",
        ),
        st.Page(
            "pages/methodology.py",
            title="Methodology",
            icon=":material/menu_book:",
        ),
    ],
}


navigation = st.navigation(
    page_definitions,
    position="sidebar",
)


# ============================================================
# 6. GLOBAL FILTERS — FIXED
# ============================================================

with st.sidebar:

    st.divider()
    st.markdown("### Global Filters")

    # The widget now uses a temporary key.
    st.multiselect(
        "Release cohorts",
        options=AVAILABLE_YEARS,
        key="_selected_years_input",
        help=(
            "Choose which release cohorts to examine. "
            "The selection is shared across all dashboard pages."
        ),
    )

    # Synchronize widget selection with permanent app state.
    # Pages read st.session_state["selected_years"].
    st.session_state["selected_years"] = list(
        st.session_state["_selected_years_input"]
    )

    # Reset BOTH the widget state and permanent state.
    st.button(
        "Reset year selection",
        on_click=reset_global_years,
        use_container_width=True,
    )

    selected_years = get_selected_years()

    st.caption(
        f"{len(selected_years)} of "
        f"{len(AVAILABLE_YEARS)} cohorts selected"
    )

    st.divider()

    st.markdown("### Research Scope")

    st.caption(
        "Primary population: Steam releases, 2021–2024. "
        "Likely Playtests excluded from core findings."
    )

    st.caption(
        "Price and API reception analyses use "
        "a separately enriched, weighted sample."
    )

    st.divider()

    st.caption(
        "Visualization & Visual Analytics\n\n"
        "University of Debrecen"
    )


# ============================================================
# 7. GLOBAL FILTER VALIDATION
# ============================================================

if not selected_years:
    st.warning(
        "Select at least one release cohort "
        "using the sidebar."
    )
    st.stop()


# ============================================================
# 8. EXECUTE SELECTED PAGE
# ============================================================

navigation.run()
