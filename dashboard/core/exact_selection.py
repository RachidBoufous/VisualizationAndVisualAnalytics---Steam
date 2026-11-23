
"""
SteamScope 2.0 — Exact Cross-Page Game Selection

Preserves the exact Steam appIDs selected on a source page.
Does not create another global year filter.
"""

EXACT_SELECTION_KEY = "ex_exact_selection"


def build_exact_selection(games, description, years):
    """Build a transferable game population."""

    if "appID" not in games.columns:
        raise KeyError("Game data must contain appID.")

    ids = tuple(sorted(set(
        games["appID"]
        .dropna()
        .astype(str)
        .str.strip()
    ) - {""}))

    return {
        "source": "Genre Intelligence",
        "description": str(description),
        "app_ids": ids,
        "count": len(ids),
        "source_years": tuple(sorted(int(y) for y in years)),
    }


def apply_exact_selection(games, selection):
    """Intersect a population with the imported appIDs."""

    if selection is None:
        return games

    ids = set(selection["app_ids"])

    return games.loc[
        games["appID"].astype(str).isin(ids)
    ].copy()


def reset_explorer_for_import(state, include_playtests=False):
    """
    Clear known Explorer filters before navigating.

    This runs on Genre Intelligence, before the
    destination page creates its filter widgets.
    """

    state.update({
        "ex_genre": None,
        "ex_month": None,
        "ex_band": None,
        "ex_search": "",
        "ex_platforms": [],
        "ex_playtests": bool(include_playtests),
        "sp_studio": None,
        "sp_platform": None,
        "sp_studio_search": "",
    })

    for key in (
        "ex_reset_version",
        "ex_brush_version",
        "sp_revision",
    ):
        state[key] = int(state.get(key, 0)) + 1

    # Prevent an older Universe transfer from being
    # applied over this new selection.
    state.pop("universe_drilldown_pending", None)
    state.pop("universe_drilldown_context", None)
