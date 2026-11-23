
"""
SteamScope 2.0 — Studios & Platforms Workspace

Interactive features:
- Developer / publisher rankings
- Searchable studio ranking
- Click-to-select studio portfolio
- Click-to-filter operating-system support
- Studio release-year and genre breakdowns
- Mutually exclusive platform combinations

Returns the final selected game population so
the existing Game Explorer table updates.
"""

import hashlib

import plotly.graph_objects as go
import streamlit as st

from core.studio_platforms import (
    STUDIO_COLUMNS,
    PLATFORM_COLUMNS,
    studio_ranking,
    filter_studio,
    platform_counts,
    filter_platform,
    platform_combinations,
    filter_studio_platform,
)
from core.explorer import count_genres, count_years


BLUE = "#58A6D9"
TEAL = "#25B8A5"
ORANGE = "#E58C62"


def chart_identity(prefix, data, revision):
    """Prevent stale chart selections after data changes."""

    signature = hashlib.sha256(
        (
            str(revision)
            + "|"
            + data.to_csv(index=False)
        ).encode("utf-8")
    ).hexdigest()[:14]

    return f"sp_{prefix}_{signature}"


def update_selection(key, value):
    """Set a selected value and refresh chart identities."""

    if st.session_state[key] != value:
        st.session_state[key] = value
        st.session_state["sp_revision"] += 1
        st.rerun()


def render_studio_platforms(games):
    """
    Render the linked studio/platform workspace.

    Return games matching the selected studio AND
    selected operating system.
    """

    st.divider()

    st.subheader("4. Studios & Platform Support")

    st.markdown(
        "Which developers and publishers have the largest "
        "catalogs? What platforms do their games support? "
        "Select a studio and operating system to investigate "
        "its actual games."
    )

    if games.empty:
        st.info("No games available for studio analysis.")
        return games

    # --------------------------------------------------------
    # 1. Initialize selection state
    # --------------------------------------------------------

    for key, default in {
        "sp_studio": None,
        "sp_platform": None,
        "sp_revision": 0,
    }.items():
        if key not in st.session_state:
            st.session_state[key] = default

    kind = st.radio(
        "Rank games by",
        list(STUDIO_COLUMNS.keys()),
        horizontal=True,
        key="sp_kind",
    )

    # A developer and a publisher may share a name.
    # Switching dimensions must clear the old selection.
    if st.session_state.get("sp_last_kind") != kind:
        st.session_state["sp_studio"] = None
        st.session_state["sp_last_kind"] = kind
        st.session_state["sp_revision"] += 1

    selected_studio = st.session_state["sp_studio"]
    selected_platform = st.session_state["sp_platform"]

    # --------------------------------------------------------
    # 2. Active selections and reset controls
    # --------------------------------------------------------

    st.markdown("#### Active studio and platform filters")

    a, b, c = st.columns([2, 1.4, 1])

    with a:
        if st.button(
            (
                f"{kind}: {selected_studio} ✕"
                if selected_studio else
                f"{kind}: All"
            ),
            disabled=selected_studio is None,
            width="stretch",
            key="sp_clear_studio",
        ):
            update_selection("sp_studio", None)

    with b:
        if st.button(
            (
                f"Platform: {selected_platform} ✕"
                if selected_platform else
                "Platform: All"
            ),
            disabled=selected_platform is None,
            width="stretch",
            key="sp_clear_platform",
        ):
            update_selection("sp_platform", None)

    with c:
        if st.button(
            "Reset both",
            width="stretch",
            key="sp_reset_all",
        ):
            st.session_state["sp_studio"] = None
            st.session_state["sp_platform"] = None
            st.session_state["sp_revision"] += 1
            st.rerun()

    # --------------------------------------------------------
    # 3. Cross-filtering: omit each chart's own dimension
    # --------------------------------------------------------

    # Studio chart respects the selected platform,
    # but does not restrict itself to one studio.
    studio_pool = filter_platform(
        games,
        selected_platform,
    )

    # Platform chart respects the selected studio,
    # but still shows all operating systems.
    platform_pool = filter_studio(
        games,
        kind,
        selected_studio,
    )

    ranking = studio_ranking(
        studio_pool,
        kind=kind,
    )

    platform_data = platform_counts(
        platform_pool
    )

    left, right = st.columns([1.25, 1])

    # --------------------------------------------------------
    # 4. Clickable studio ranking
    # --------------------------------------------------------

    with left:

        st.markdown(
            f"#### Which {kind.lower()} have the most games?"
        )

        search = st.text_input(
            f"Search {kind.lower()} by name",
            placeholder="Search the ranking...",
            key="sp_studio_search",
            help=(
                "This searches studio names in the chart. "
                "It does not filter games until a studio "
                "bar is selected."
            ),
        )

        limit = st.select_slider(
            "Ranking size",
            options=[10, 20, 30, 50],
            value=20,
            key="sp_top_limit",
        )

        visible = ranking

        if search.strip():
            visible = visible.loc[
                visible["studio"]
                .str.contains(
                    search.strip(),
                    case=False,
                    regex=False,
                    na=False,
                )
            ]

        visible = visible.head(limit).iloc[::-1]

        if visible.empty:
            st.info("No matching studio names.")
        else:
            fig = go.Figure(
                go.Bar(
                    x=visible["games"],
                    y=visible["studio"],
                    orientation="h",
                    marker_color=[
                        TEAL if name == selected_studio
                        else BLUE
                        for name in visible["studio"]
                    ],
                    customdata=visible[
                        ["zero_review_pct", "total_reviews"]
                    ].to_numpy(),
                    hovertemplate=(
                        "<b>%{y}</b><br>"
                        "Games: %{x:,}<br>"
                        "Zero-review rate: "
                        "%{customdata[0]:.1f}%<br>"
                        "Total recorded reviews: "
                        "%{customdata[1]:,.0f}"
                        "<extra></extra>"
                    ),
                )
            )

            fig.update_layout(
                title=f"Top {kind.lower()} by catalog size",
                xaxis_title="Associated games",
                yaxis_title="",
                height=max(440, len(visible) * 25 + 90),
                clickmode="event+select",
                margin=dict(l=20, r=20, t=55, b=45),
            )

            event = st.plotly_chart(
                fig,
                width="stretch",
                key=chart_identity(
                    "studios",
                    visible,
                    st.session_state["sp_revision"],
                ),
                on_select="rerun",
                selection_mode="points",
            )

            points = event.selection.points

            if points:
                chosen = str(points[-1].get("y", ""))

                if (
                    chosen in set(ranking["studio"])
                    and chosen != selected_studio
                ):
                    update_selection("sp_studio", chosen)

        st.caption(
            "Counts represent unique games associated "
            "with each studio. A game can have multiple "
            "developers or publishers."
        )

    # --------------------------------------------------------
    # 5. Clickable operating-system ranking
    # --------------------------------------------------------

    with right:

        st.markdown(
            "#### Which operating systems are supported?"
        )

        fig = go.Figure(
            go.Bar(
                x=platform_data["games"],
                y=platform_data["platform"],
                orientation="h",
                marker_color=[
                    ORANGE if name == selected_platform
                    else BLUE
                    for name in platform_data["platform"]
                ],
                customdata=platform_data[
                    "share_pct"
                ].to_numpy(),
                text=platform_data["games"],
                texttemplate="%{text:,}",
                textposition="outside",
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    "Games: %{x:,}<br>"
                    "Share of portfolio: "
                    "%{customdata:.1f}%"
                    "<extra></extra>"
                ),
            )
        )

        fig.update_layout(
            title="Games by supported operating system",
            xaxis_title="Games",
            yaxis_title="",
            height=350,
            clickmode="event+select",
        )

        event = st.plotly_chart(
            fig,
            width="stretch",
            key=chart_identity(
                "platforms",
                platform_data,
                st.session_state["sp_revision"],
            ),
            on_select="rerun",
            selection_mode="points",
        )

        points = event.selection.points

        if points:
            chosen = str(points[-1].get("y", ""))

            if (
                chosen in PLATFORM_COLUMNS
                and chosen != selected_platform
            ):
                update_selection("sp_platform", chosen)

        st.caption(
            "Operating systems overlap. These bars "
            "are not mutually exclusive market shares."
        )

    # --------------------------------------------------------
    # 6. Final combined game selection
    # --------------------------------------------------------

    selected_games = filter_studio_platform(
        games,
        kind=kind,
        studio=selected_studio,
        platform=selected_platform,
    )

    st.markdown("#### Selected portfolio")

    if selected_games.empty:
        st.warning(
            "No games match the selected studio and "
            "operating-system combination. Clear one "
            "of the selections above."
        )
        return selected_games

    m1, m2, m3, m4 = st.columns(4)

    m1.metric(
        "Matching games",
        f"{len(selected_games):,}",
    )

    m2.metric(
        "Zero-review rate",
        (
            f"{100 * selected_games['source_reviews'].eq(0).mean():.1f}%"
        ),
    )

    m3.metric(
        "Median source reviews",
        f"{selected_games['source_reviews'].median():,.0f}",
    )

    m4.metric(
        "Linux support",
        (
            f"{100 * selected_games['linux'].fillna(False).mean():.1f}%"
        ),
    )

    # --------------------------------------------------------
    # 7. Additional portfolio exploration
    # --------------------------------------------------------

    tab_genres, tab_years, tab_platforms = st.tabs([
        "Genre composition",
        "Release years",
        "Platform combinations",
    ])

    with tab_genres:

        top_genres = count_genres(
            selected_games
        ).head(12)

        if top_genres.empty:
            st.info("No genre labels reported.")
        else:
            top_genres["share_pct"] = (
                100 * top_genres["games"]
                / len(selected_games)
            )

            fig = go.Figure(
                go.Bar(
                    x=top_genres["games"][::-1],
                    y=top_genres["genre"][::-1],
                    orientation="h",
                    marker_color=TEAL,
                )
            )

            fig.update_layout(
                title="Genres in the selected portfolio",
                xaxis_title="Games",
                height=430,
            )

            st.plotly_chart(
                fig,
                width="stretch",
            )

            st.dataframe(
                top_genres.round(2),
                hide_index=True,
                width="stretch",
            )

            st.caption(
                "Genre membership overlaps; percentages "
                "are relative to unique matching games."
            )

    with tab_years:

        annual = count_years(selected_games)

        if not annual.empty:
            fig = go.Figure(
                go.Bar(
                    x=annual["release_year"].astype(str),
                    y=annual["games"],
                    marker_color=BLUE,
                    text=annual["games"],
                    texttemplate="%{text:,}",
                    textposition="outside",
                )
            )

            fig.update_layout(
                title="When were these games released?",
                xaxis_title="Release year",
                yaxis_title="Games",
                height=390,
            )

            st.plotly_chart(
                fig,
                width="stretch",
            )

    with tab_platforms:

        combinations = platform_combinations(
            selected_games
        )

        fig = go.Figure(
            go.Bar(
                x=combinations["combination"],
                y=combinations["games"],
                marker_color=ORANGE,
                text=combinations["games"],
                textposition="outside",
            )
        )

        fig.update_layout(
            title="Exact operating-system combinations",
            xaxis_title="Reported support combination",
            yaxis_title="Games",
            height=410,
        )

        st.plotly_chart(
            fig,
            width="stretch",
        )

        st.dataframe(
            combinations.round(2),
            hide_index=True,
            width="stretch",
        )

        st.caption(
            "Unlike the operating-system ranking, "
            "these categories are mutually exclusive."
        )

    st.caption(
        "The Game Explorer table below now reflects "
        "your studio and platform selections."
    )

    return selected_games
