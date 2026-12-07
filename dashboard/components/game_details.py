
"""
SteamScope — Reusable Game Inspector

Search and select games from the current filtered
population. Optionally display enriched API metadata.

IMPORTANT:
- Source reviews and API reviews remain distinct.
- Missing API values are never presented as zero.
- Search and row selection operate on real game records.
"""

import hashlib

import numpy as np
import pandas as pd
import streamlit as st

from components.ui import download_table
from components.live_game import render_live_game


def format_genres(value):
    """Format array-like genres for display."""

    if isinstance(value, (list, tuple, np.ndarray)):
        return ", ".join(str(item) for item in value)

    return "Not available"


def find_matching_games(games, query, limit=100):
    """
    Return matching games and total match count.

    Without a search query, show the most-reviewed
    games from the current filtered population.
    """

    result = games

    query = str(query).strip()

    if query:
        title_match = (
            result["name"]
            .astype("string")
            .str.contains(
                query,
                case=False,
                regex=False,
                na=False,
            )
        )

        id_match = (
            result["appID"]
            .astype("string")
            .str.contains(
                query,
                case=False,
                regex=False,
                na=False,
            )
        )

        result = result.loc[
            title_match | id_match
        ].copy()

    total_matches = len(result)

    result = (
        result.sort_values(
            ["source_reviews", "appID"],
            ascending=[False, True],
        )
        .head(limit)
        .reset_index(drop=True)
    )

    return result, total_matches


def show_source_details(game):
    """Display original dataset game information."""

    title = str(game["name"])
    appid = str(game["appID"])

    st.markdown(f"### {title}")
    st.caption(f"Steam appID: {appid}")

    a, b, c = st.columns(3)

    year = game["release_year"]
    reviews = game["source_reviews"]

    a.metric(
        "Release year",
        str(int(year)) if pd.notna(year) else "Unknown",
    )

    b.metric(
        "Source reviews",
        f"{int(reviews):,}" if pd.notna(reviews) else "Unknown",
    )

    c.metric(
        "Genre labels",
        int(game["genre_count"]),
    )

    st.markdown(
        f"**Genres:** {format_genres(game['genre_list'])}"
    )

    st.markdown(
        "**Likely Playtest:** "
        + ("Yes" if bool(game["likely_playtest"]) else "No")
    )

    if (
        "source_count_missing" in game.index
        and bool(game["source_count_missing"])
    ):
        st.warning(
            "This record had a missing source review "
            "component. The preparation pipeline filled "
            "missing components with zero."
        )

    if appid.isdecimal():
        st.link_button(
            "View game on Steam",
            f"https://store.steampowered.com/app/{appid}/",
        )

    st.caption(
        "Source review counts originate from the "
        "original Steam dataset. They are cumulative "
        "and are not direct sales or player counts."
    )


def show_enriched_details(game, enriched_games):
    """
    Display enriched metadata if this game was sampled.
    """

    appid = str(game["appID"])

    match = enriched_games.loc[
        enriched_games["appID"].astype("string").eq(appid)
    ]

    st.markdown("#### Enriched API information")

    if match.empty:
        st.info(
            "This game is not in the 15,000-game "
            "enriched sample. API metadata is unavailable "
            "in our project dataset."
        )
        return

    api = match.iloc[0]

    price = api["current_price_usd"]

    if pd.notna(price):
        price_text = f"${float(price):,.2f}"
    else:
        price_text = "Unavailable"

    valid_api = (
        pd.notna(api["has_valid_api_reviews"])
        and bool(api["has_valid_api_reviews"])
    )

    reviews = (
        f"{int(api['api_reviews']):,}"
        if valid_api and pd.notna(api["api_reviews"])
        else "Unavailable"
    )

    positivity = api["api_positive_pct"]

    positivity_text = (
        f"{float(positivity):.1f}%"
        if valid_api and pd.notna(positivity)
        else "Unavailable"
    )

    a, b, c = st.columns(3)

    a.metric("Saved API price", price_text)
    b.metric("API reviews", reviews)
    c.metric("Positive reviews", positivity_text)

    st.caption(
        "Enriched-sample record. Price is a snapshot "
        "of the Steam Store API, not necessarily the "
        "launch price. Source and API review counts "
        "are not interchangeable."
    )


def render_game_inspector(
    games,
    key_prefix,
    enriched_games=None,
    max_results=100,
):
    """
    Render a linked search-results table and details panel.

    Parameters
    ----------
    games:
        The current filtered game-level DataFrame.

    key_prefix:
        Unique identifier for the page's widgets.

    enriched_games:
        Optional complete enriched sample.

    Returns
    -------
    Selected game as a Series, or None.
    """

    st.subheader("Game Inspector")

    st.markdown(
        "Explore individual games behind the statistics. "
        "Search by title or Steam appID, then select a "
        "row to inspect it."
    )

    if games.empty:
        st.info("No games match the current filters.")
        return None

    search = st.text_input(
        "Search games",
        placeholder="Enter a game title or appID...",
        key=f"{key_prefix}_search",
    )

    matches, total_matches = find_matching_games(
        games,
        query=search,
        limit=max_results,
    )

    if matches.empty:
        st.info("No matching games found.")
        return None

    if search.strip():
        st.caption(
            f"{total_matches:,} matching games. "
            f"Displaying up to {max_results:,}, "
            "ranked by source review count."
        )
    else:
        st.caption(
            f"{len(games):,} games in the current selection. "
            f"Displaying the {len(matches)} most-reviewed. "
            "Use search to find other games."
        )

    # Build a display-friendly table.
    display_data = matches[
        [
            "appID",
            "name",
            "release_year",
            "source_reviews",
            "genre_list",
        ]
    ].copy()

    display_data["genre_list"] = (
        display_data["genre_list"].apply(format_genres)
    )

    display_data.columns = [
        "Steam appID",
        "Game",
        "Year",
        "Source reviews",
        "Genres",
    ]

    # Give different result sets different widget identities.
    # This prevents an old row selection from accidentally
    # selecting a different game after filtering.
    ids = "|".join(matches["appID"].astype(str))

    signature = hashlib.sha256(
        ids.encode("utf-8")
    ).hexdigest()[:12]

    table_key = f"{key_prefix}_results_{signature}"

    event = st.dataframe(
        display_data,
        hide_index=True,
        use_container_width=True,
        height=350,
        key=table_key,
        on_select="rerun",
        selection_mode="single-row",
    )

    download_table(
        display_data,
        filename="steamscope_game_search.csv",
        key=f"{key_prefix}_download_{signature}",
    )

    selected_rows = event.selection.rows

    if not selected_rows:
        st.info(
            "Select a row in the table above "
            "to inspect the game's details."
        )
        return None

    position = selected_rows[0]

    # Streamlit returns positions relative to the original
    # displayed DataFrame, including after UI sorting.
    selected_game = matches.iloc[position]

    st.divider()

    with st.container(border=True):
        show_source_details(selected_game)

        if enriched_games is not None:
            st.divider()
            show_enriched_details(
                selected_game,
                enriched_games,
            )
        st.divider()
        render_live_game(selected_game, key_prefix=key_prefix)

    return selected_game

