
"""
SteamScope 2.0 — Genre Intelligence UI State

Reset local investigation state without affecting
the global release-year selection.
"""


def reset_genre_investigation(state):
    """Clear genre, pair, studio and title selections."""

    state["gi_focus"] = None

    state["gi_pair_primary"] = None
    state["gi_pair_other"] = None
    state["gi_pair_mode"] = "Both"

    state["gi_studio_selected"] = None
    state["gi_studio_scope"] = None

    state["gi_game_search"] = ""

    # Invalidate existing chart selections.
    for key in (
        "gi_revision",
        "gi_pair_revision",
        "gi_studio_revision",
    ):
        state[key] = int(state.get(key, 0)) + 1
