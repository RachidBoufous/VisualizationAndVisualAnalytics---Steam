
"""
SteamScope 2.0 — Interactive Genre Connections

Provides:
- Genre overlap heatmap
- Clickable connected-genre ranking
- Exclusive overlap breakdown
- Linked selection of exact game records

Returns:
    (selected_games, description)

If no second genre is selected:
    (None, None)
"""

import hashlib

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from core.genre_connections import (
    genre_overlaps,
    genre_overlap_matrix,
    genre_pair_regions,
    select_genre_region,
)
from core.explorer import count_genres


BLUE = "#58A6D9"
TEAL = "#25B8A5"
ORANGE = "#E58C62"


def chart_key(name, *values):
    signature = hashlib.sha256(
        repr((name, values)).encode("utf-8")
    ).hexdigest()[:16]

    return f"gconn_{name}_{signature}"


def on_primary_genre_change():
    """Synchronize the dropdown with the main leaderboard."""

    choice = st.session_state.get(
        "gi_connections_primary_input"
    )

    st.session_state["gi_focus"] = (
        None if choice == "— Choose a genre —"
        else choice
    )

    st.session_state["gi_revision"] = (
        int(st.session_state.get("gi_revision", 0)) + 1
    )


def render_genre_connections(games, memberships, primary):
    st.divider()

    st.subheader("4. Genre Connections")

    st.markdown(
        "Which Steam genre labels frequently occur "
        "together? Explore the relationships, select "
        "a pair, and investigate the actual games "
        "behind that combination."
    )

    ranking = count_genres(games)

    if ranking.empty:
        st.info("No genre connections are available.")
        return None, None


    # Direct genre selection, synchronized with the
    # main Genre Intelligence leaderboard.

    placeholder = "— Choose a genre —"

    options = (
        [placeholder]
        + ranking["genre"].tolist()
    )

    expected = (
        primary
        if primary in options
        else placeholder
    )

    dropdown_key = "gi_connections_primary_input"

    # Synchronize external changes from the leaderboard
    # before the selectbox widget is instantiated.
    if st.session_state.get(dropdown_key) != expected:
        st.session_state[dropdown_key] = expected

    st.selectbox(
        "Choose primary genre",
        options=options,
        key=dropdown_key,
        on_change=on_primary_genre_change,
        help=(
            "This selection is synchronized with "
            "the main genre leaderboard above."
        ),
    )


    # --------------------------------------------------------
    # 1. OVERLAP MATRIX
    # --------------------------------------------------------

    left, right = st.columns([1, 1])

    with left:
        matrix_size = st.select_slider(
            "Genre labels in matrix",
            options=[8, 12, 16, 24],
            value=12,
            key="gi_connections_matrix_size",
        )

    with right:
        matrix_measure = st.radio(
            "Matrix measure",
            ["Shared games", "Jaccard overlap (%)"],
            horizontal=True,
            key="gi_connections_matrix_measure",
        )

    visible_genres = ranking.head(
        matrix_size
    )["genre"].tolist()

    # Always include the selected primary genre.
    if primary and primary not in visible_genres:
        visible_genres.append(primary)

    selected_other = st.session_state.get("gi_pair_other")

    if (
        selected_other
        and selected_other not in visible_genres
    ):
        visible_genres.append(selected_other)

    counts, jaccard = genre_overlap_matrix(
        memberships,
        visible_genres,
    )

    values = (
        counts
        if matrix_measure == "Shared games"
        else jaccard
    )

    triangular = st.checkbox("Show only one half (hide diagonal)", key="gi_overlap_triangle")
    matrix_values = values.to_numpy(dtype=float)
    if triangular:
        matrix_values = np.where(np.triu(np.ones(matrix_values.shape, dtype=bool), k=1), matrix_values, np.nan)
    heatmap = go.Figure(
        go.Heatmap(
            x=visible_genres,
            y=visible_genres,
            z=matrix_values,
            customdata=counts.to_numpy(dtype=int),
            colorscale="YlGnBu",
            xgap=2,
            ygap=2,
            colorbar=dict(title=matrix_measure),
            hovertemplate=(
                "<b>%{y} + %{x}</b><br>"
                "Shared games: %{customdata:,}<br>"
                "Displayed value: %{z:,.2f}"
                "<extra></extra>"
            ),
        )
    )

    heatmap.update_layout(
        title="Genre co-occurrence matrix",
        xaxis=dict(
            title="Genre",
            tickangle=-40,
        ),
        yaxis=dict(title="Genre"),
        height=max(
            540,
            len(visible_genres) * 29 + 180,
        ),
        margin=dict(
            l=20, r=20, t=65, b=110,
        ),
    )

    st.plotly_chart(
        heatmap,
        width="stretch",
    )

    st.caption(
        "Hover over a cell to inspect overlap. "
        "Diagonal cells show each genre's own size. "
        "The matrix is exploratory; choose a second "
        "genre in the ranking below to filter games."
    )

    # --------------------------------------------------------
    # 2. REQUIRE A PRIMARY GENRE
    # --------------------------------------------------------

    if not primary:
        st.info(
        "Choose a primary genre using the dropdown "
        "above to explore its connections."
          )
        return None, None

    # Reset the secondary selection when the primary
    # genre changes.
    if st.session_state.get("gi_pair_primary") != primary:
        st.session_state["gi_pair_primary"] = primary
        st.session_state["gi_pair_other"] = None
        st.session_state["gi_pair_mode"] = "Both"
        st.session_state["gi_pair_revision"] = (
            st.session_state.get("gi_pair_revision", 0) + 1
        )

    other = st.session_state["gi_pair_other"]
    revision = st.session_state["gi_pair_revision"]
    if "gi_pair_mode" not in st.session_state:
      st.session_state["gi_pair_mode"] = "Both"

    connections = genre_overlaps(
        memberships,
        primary=primary,
        population_size=len(games),
    )

    connections = connections.loc[
        connections["shared_games"].gt(0)
    ].copy()

    if connections.empty:
        st.info(
            f"No overlapping genre labels were found "
            f"for {primary} in this population."
        )
        return None, None

    # --------------------------------------------------------
    # 3. CLICKABLE CONNECTED-GENRE RANKING
    # --------------------------------------------------------

    st.markdown(
        f"#### Which genres are connected to {primary}?"
    )

    c1, c2 = st.columns([2, 1])

    with c1:
        rank_measure = st.selectbox(
            "Measure genre connections by",
            [
                "Shared games",
                "Share of focused genre (%)",
                "Jaccard overlap (%)",
            ],
            key="gi_connection_rank_measure",
        )

    with c2:
        top_n = st.selectbox(
            "Connections to display",
            [10, 15, 25, "All"],
            index=1,
            key="gi_connection_limit",
        )

    column = {
        "Shared games": "shared_games",
        "Share of focused genre (%)": "pct_of_primary",
        "Jaccard overlap (%)": "jaccard_pct",
    }[rank_measure]

    ordered = connections.sort_values(
        [column, "shared_games"],
        ascending=False,
    )

    visible = (
        ordered.copy()
        if top_n == "All"
        else ordered.head(top_n).copy()
    )

    # Keep an already selected genre visible.
    if other and other not in visible["genre"].tolist():
        import pandas as pd

        visible = pd.concat([
            visible,
            ordered.loc[
                ordered["genre"].eq(other)
            ],
        ], ignore_index=True)

    visible = (
        visible.sort_values(column)
        .iloc[::-1]
    )

    fig = go.Figure(
        go.Bar(
            x=visible[column],
            y=visible["genre"],
            orientation="h",
            marker_color=[
                TEAL if genre == other else BLUE
                for genre in visible["genre"]
            ],
            customdata=visible[
                [
                    "shared_games",
                    "pct_of_primary",
                    "jaccard_pct",
                ]
            ].to_numpy(dtype=float),
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Shared games: %{customdata[0]:,.0f}<br>"
                f"Share of {primary}: "
                "%{customdata[1]:.1f}%<br>"
                "Jaccard overlap: "
                "%{customdata[2]:.1f}%"
                "<extra></extra>"
            ),
        )
    )

    fig.update_layout(
        title=f"{primary} — connected genre labels",
        xaxis_title=rank_measure,
        yaxis_title="",
        height=max(
            420,
            len(visible) * 26 + 100,
        ),
        clickmode="event+select",
    )

    event = st.plotly_chart(
        fig,
        width="stretch",
        key=chart_key(
            "connections",
            primary,
            tuple(
                sorted(
                    games["release_year"]
                    .dropna()
                    .astype(int)
                    .unique()
                )
            ),
            len(games),
            rank_measure,
            top_n,
            revision,
        ),
        on_select="rerun",
        selection_mode="points",
    )

    if event.selection.points:
        candidate = str(
            event.selection.points[-1].get("y", "")
        )

        if (
            candidate != primary
            and candidate in set(connections["genre"])
            and candidate != other
        ):
            st.session_state["gi_pair_other"] = candidate
            st.session_state["gi_pair_mode"] = "Both"
            st.session_state["gi_pair_revision"] += 1
            st.rerun()

    # --------------------------------------------------------
    # 4. PAIR SELECTION AND EXCLUSIVE REGIONS
    # --------------------------------------------------------

    if not other:
        st.info(
            "Click a connected-genre bar to choose "
            "the second genre and investigate the "
            "overlapping game population."
        )
        return None, None

    st.markdown(
        f"#### Explore {primary} and {other}"
    )

    if st.button(
        "Clear second genre",
        key="gi_clear_pair",
    ):
        st.session_state["gi_pair_other"] = None
        st.session_state["gi_pair_mode"] = "Both"
        st.session_state["gi_pair_revision"] += 1
        st.rerun()

    regions = genre_pair_regions(
        memberships,
        primary,
        other,
    )

    a, b, c, d = st.columns(4)

    a.metric(
        f"{primary}, not {other}",
        f"{len(regions['A only']):,}",
    )

    b.metric(
        "Both genres",
        f"{len(regions['Both']):,}",
    )

    c.metric(
        f"{other}, not {primary}",
        f"{len(regions['B only']):,}",
    )

    d.metric(
        "Either genre",
        f"{len(regions['Either']):,}",
    )

    # Mutually exclusive regions of the union.
    region_names = ["A only", "Both", "B only"]

    region_fig = go.Figure(
        go.Bar(
            x=region_names,
            y=[
                len(regions[region])
                for region in region_names
            ],
            marker_color=[BLUE, TEAL, ORANGE],
            text=[
                len(regions[region])
                for region in region_names
            ],
            texttemplate="%{text:,}",
            textposition="outside",
            hovertemplate=(
                "Group: %{x}<br>"
                "Games: %{y:,}<extra></extra>"
            ),
        )
    )

    region_fig.update_layout(
        title="Exclusive groups within the genre union",
        xaxis_title="Game population",
        yaxis_title="Unique games",
        height=340,
        clickmode="event+select",
    )

    region_event = st.plotly_chart(
        region_fig,
        width="stretch",
        key=chart_key(
            "regions",
            primary,
            other,
            st.session_state["gi_pair_mode"],
            revision,
        ),
        on_select="rerun",
        selection_mode="points",
    )

    # A region-bar click changes the game-table population.
    if region_event.selection.points:
        candidate = str(
            region_event.selection.points[-1].get("x", "")
        )

        if (
            candidate in region_names
            and candidate != st.session_state["gi_pair_mode"]
        ):
            st.session_state["gi_pair_mode"] = candidate
            st.rerun()

    descriptions = {
        "Both": f"{primary} AND {other}",
        "A only": f"{primary} but NOT {other}",
        "B only": f"{other} but NOT {primary}",
        "Either": f"{primary} OR {other}",
    }

    mode = st.radio(
        "Which games should the table show?",
        options=list(descriptions),
        format_func=lambda value: descriptions[value],
        horizontal=True,
        key="gi_pair_mode",
    )

    selected_games = select_genre_region(
        games,
        memberships,
        primary,
        other,
        mode=mode,
    )

    st.success(
        f"{len(selected_games):,} games selected: "
        f"{descriptions[mode]}."
    )

    st.caption(
        "Only A or only B excludes the other selected "
        "genre, not every possible additional genre. "
        "The game table below reflects this selection."
    )

    return selected_games, descriptions[mode]
