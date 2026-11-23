
"""
SteamScope — Global application state.

The sidebar widgets are created in app.py, the shared
Streamlit entry point, so their state survives navigation.
"""

import streamlit as st


def initialize_global_state(available_years):
    """Initialize valid release-year selections."""

    years = sorted(int(year) for year in available_years)

    if "selected_years" not in st.session_state:
        st.session_state["selected_years"] = years.copy()
        return

    previous = st.session_state["selected_years"]

    # Preserve selections, including an intentionally empty list.
    st.session_state["selected_years"] = [
        int(year)
        for year in previous
        if int(year) in years
    ]


def reset_years(available_years):
    """Restore the full range of supported years."""

    st.session_state["selected_years"] = sorted(
        int(year) for year in available_years
    )


def get_selected_years():
    """Return the active release cohorts."""

    return sorted(
        int(year)
        for year in st.session_state.get("selected_years", [])
    )
