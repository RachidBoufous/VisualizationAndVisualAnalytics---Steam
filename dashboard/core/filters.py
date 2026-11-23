
"""
SteamScope — Shared Filtering Engine

All filters operate on individual game records.

Supports:
- release-year selection
- Playtest inclusion/exclusion
- genre selection (ANY or ALL)
- review-count thresholds
- game-name search
- enriched-sample price and API filters
"""

import numpy as np
import pandas as pd


def _contains_genres(value, selected, mode):
    """Check Steam's overlapping genre labels."""

    if isinstance(value, (list, tuple, np.ndarray)):
        game_genres = set(str(x) for x in value)
    else:
        game_genres = set()

    selected = set(selected)

    if mode == "any":
        return bool(game_genres.intersection(selected))

    if mode == "all":
        return selected.issubset(game_genres)

    raise ValueError("genre_mode must be 'any' or 'all'.")


def filter_games(
    data,
    years,
    include_playtests=False,
    genres=None,
    genre_mode="any",
    min_reviews=None,
    max_reviews=None,
    name_search="",
):
    """
    Filter full-population or enriched game records.

    years:
        Selected release years. An empty list returns
        no games rather than silently selecting all years.

    genres:
        None means no genre restriction.
        [] means an explicitly empty selection.

    genre_mode:
        'any' = game matches at least one selected genre
        'all' = game must have every selected genre
    """

    if genre_mode not in ("any", "all"):
        raise ValueError("Invalid genre_mode.")

    if (
        min_reviews is not None
        and max_reviews is not None
        and min_reviews > max_reviews
    ):
        raise ValueError(
            "Minimum reviews cannot exceed maximum reviews."
        )

    selected_years = list(years)

    result = data.loc[
        data["release_year"].isin(selected_years)
    ].copy()

    if not include_playtests:
        result = result.loc[
            ~result["likely_playtest"].fillna(False)
        ].copy()

    # Genre filters
    if genres is not None:

        selected_genres = list(genres)

        if not selected_genres:
            return result.iloc[0:0].copy()

        mask = result["genre_list"].apply(
            lambda value: _contains_genres(
                value,
                selected_genres,
                genre_mode,
            )
        )

        result = result.loc[mask].copy()

    # Review-count filters use ORIGINAL source counts
    if min_reviews is not None:
        result = result.loc[
            result["source_reviews"] >= min_reviews
        ].copy()

    if max_reviews is not None:
        result = result.loc[
            result["source_reviews"] <= max_reviews
        ].copy()

    # Literal search: user input is not interpreted as regex
    if name_search and name_search.strip():

        query = name_search.strip()

        mask = (
            result["name"]
            .astype("string")
            .str.contains(
                query,
                case=False,
                regex=False,
                na=False,
            )
        )

        result = result.loc[mask].copy()

    return result.reset_index(drop=True)


def filter_enriched_games(
    data,
    years,
    include_playtests=False,
    genres=None,
    genre_mode="any",
    price_min=None,
    price_max=None,
    require_valid_api=False,
    name_search="",
):
    """
    Filter enriched games using Store API and Reviews API data.

    Does not automatically discard missing prices or
    unsuccessful API observations unless a relevant filter
    explicitly requires valid values.
    """

    if (
        price_min is not None
        and price_max is not None
        and price_min > price_max
    ):
        raise ValueError(
            "Minimum price cannot exceed maximum price."
        )

    result = filter_games(
        data,
        years=years,
        include_playtests=include_playtests,
        genres=genres,
        genre_mode=genre_mode,
        name_search=name_search,
    )

    if price_min is not None:
        result = result.loc[
            result["current_price_usd"] >= price_min
        ].copy()

    if price_max is not None:
        result = result.loc[
            result["current_price_usd"] <= price_max
        ].copy()

    if require_valid_api:
        result = result.loc[
            result["has_valid_api_reviews"].fillna(False)
        ].copy()

    return result.reset_index(drop=True)
