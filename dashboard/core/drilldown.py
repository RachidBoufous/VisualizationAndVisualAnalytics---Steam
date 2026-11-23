
"""
SteamScope 2.0 — Cross-Page Analytical Drilldown

Transfers a Steam Universe selection into Game Explorer.

Important:
- Keeps one global release-year filter.
- Resets unrelated Explorer filters.
- Preserves the previous global years for return.
- Allows numerical verification of the transfer.
"""

import streamlit as st


PENDING_KEY = "universe_drilldown_pending"
CONTEXT_KEY = "universe_drilldown_context"


def queue_drilldown(
    state,
    year,
    genre,
    month,
    expected_games,
    expected_reviews,
):
    """Prepare a cross-page transfer using a state mapping."""

    previous_years = list(
        state.get("selected_years", [])
    )

    year = int(year) if year is not None else None

    if month is not None:
        month = int(month)

        if not 1 <= month <= 12:
            raise ValueError("Month must be between 1 and 12.")

    if year is not None and year not in previous_years:
        raise ValueError(
            "The selected year is outside the global filter."
        )

    # Change both the permanent global state and its
    # associated sidebar widget state.
    #
    # The UI calls this through a button callback,
    # BEFORE the sidebar widget renders.
    if year is not None:
        state["selected_years"] = [year]
        state["_selected_years_input"] = [year]

    state[PENDING_KEY] = {
        "year": year,
        "genre": genre or None,
        "month": month,
        "previous_years": previous_years,
        "expected_games": int(expected_games),
        "expected_reviews": int(expected_reviews),
        "transfer_checked": False,
    }


def consume_drilldown(state):
    """
    Apply a pending transfer before Explorer widgets render.

    Returns True only when a transfer was actually applied.
    """

    pending = state.pop(PENDING_KEY, None)

    if pending is None:
        return False

    # Apply the Universe selection.
    state["ex_genre"] = pending["genre"]
    state["ex_month"] = pending["month"]

    # Remove previous Explorer restrictions that would
    # otherwise silently change the transferred population.
    state["ex_band"] = None
    state["ex_search"] = ""
    state["ex_platforms"] = []
    state["ex_playtests"] = False

    # Clear old studio and platform drilldowns.
    state["sp_studio"] = None
    state["sp_platform"] = None
    state["sp_studio_search"] = ""

    # Rotate chart identities to discard previous
    # Plotly selections and brushing events.
    for key in (
        "ex_reset_version",
        "ex_brush_version",
        "sp_revision",
    ):
        state[key] = int(state.get(key, 0)) + 1

    state[CONTEXT_KEY] = pending

    return True


def restore_previous_years(state):
    """Restore the global year scope saved by the transfer."""

    context = state.get(CONTEXT_KEY)

    if context is None:
        return False

    previous_years = list(context["previous_years"])

    state["selected_years"] = previous_years
    state["_selected_years_input"] = previous_years.copy()

    state.pop(CONTEXT_KEY, None)
    state.pop(PENDING_KEY, None)

    return True


# ------------------------------------------------------------
# Streamlit callback wrappers
# ------------------------------------------------------------

def prepare_universe_drilldown(
    year,
    genre,
    month,
    expected_games,
    expected_reviews,
):
    queue_drilldown(
        st.session_state,
        year,
        genre,
        month,
        expected_games,
        expected_reviews,
    )


def accept_pending_drilldown():
    return consume_drilldown(st.session_state)


def restore_universe_years():
    return restore_previous_years(st.session_state)
