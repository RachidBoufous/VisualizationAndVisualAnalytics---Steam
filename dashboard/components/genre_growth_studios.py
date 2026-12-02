
"""
SteamScope 2.0 — Genre Growth & Studio Explorer

Adds:
- Genre growth over the global year selection
- Normalized annual genre share
- Developer/publisher specialization leaderboard
- Clickable studio selection linked to game table

Returns:
    (table_games, studio_description)
"""

import hashlib

import numpy as np

import plotly.graph_objects as go
import streamlit as st

from core.genre_studios import (
    genre_growth,
    studio_specialization,
)
from core.studio_platforms import filter_studio


BLUE = "#58A6D9"
TEAL = "#25B8A5"
ORANGE = "#E58C62"


def population_signature(games):
    """Stable identity for the current game population."""

    ids = sorted(games["appID"].astype(str))

    return hashlib.sha256(
        "|".join(ids).encode("utf-8")
    ).hexdigest()[:16]


def render_genre_growth_studios(
    games,
    focus_games,
    focused_genre,
    focus_description,
    years,
):
    st.divider()

    st.subheader("5. Genre Growth & Studio Specialization")

    st.markdown(
        "Investigate how a genre changes over time "
        "and which developers or publishers are most "
        "strongly associated with your selected games."
    )

    tab_growth, tab_studios = st.tabs([
        "Genre growth",
        "Developer & publisher specialization",
    ])

    # ========================================================
    # A. GENRE GROWTH
    # ========================================================

    with tab_growth:

        if not focused_genre:
            st.info(
                "Choose a genre in the leaderboard or "
                "Genre Connections dropdown to explore "
                "its annual growth."
            )

        else:
            trend = genre_growth(
                games,
                focused_genre,
                years,
            )

            st.markdown(
                f"#### How has {focused_genre} changed?"
            )

            left, right = st.columns(2)

            with left:
                fig_counts = go.Figure(
                    go.Bar(
                        x=trend["year"].astype(str),
                        y=trend["genre_games"],
                        marker_color=BLUE,
                        hovertemplate=(
                            "Year: %{x}<br>"
                            "Genre releases: %{y:,}"
                            "<extra></extra>"
                        ),
                    )
                )

                fig_counts.update_layout(
                    title="Games released per year",
                    xaxis_title="Release year",
                    yaxis_title="Games",
                    height=400,
                )

                st.plotly_chart(
                    fig_counts,
                    width="stretch",
                )

            with right:
                # Add missing calendar years as gaps rather than joining nonconsecutive selections.
                share_trend = trend.set_index("year").reindex(range(int(trend["year"].min()), int(trend["year"].max()) + 1)).rename_axis("year").reset_index()
                fig_share = go.Figure(
                    go.Scatter(
                        x=share_trend["year"],
                        y=share_trend["genre_share_pct"],
                        mode="lines+markers",
                        line=dict(
                            color=TEAL,
                            width=3,
                        ),
                        marker=dict(size=7),
                        customdata=share_trend[["genre_games", "all_games"]].to_numpy(),
                        hovertemplate=(
                            "Year: %{x}<br>"
                            "Share: %{y:.2f}%<br>"
                            "Genre releases: %{customdata[0]:,.0f}<br>All releases: %{customdata[1]:,.0f}"
                            "<extra></extra>"
                        ),
                    )
                )

                fig_share.update_layout(
                    title="Share of annual Steam releases",
                    xaxis_title="Release year",
                    yaxis_title="Share of games (%)",
                    height=400,
                )

                st.plotly_chart(
                    fig_share,
                    width="stretch",
                )

            st.dataframe(
                trend.round(2),
                hide_index=True,
                width="stretch",
            )

            st.caption(
                "Annual genre share uses all releases "
                "in that year as its denominator. "
                "Counts measure games with the genre "
                "label, not players or sales."
            )

    # ========================================================
    # B. STUDIO SPECIALIZATION
    # ========================================================

    with tab_studios:

        if not focused_genre:
            st.info(
                "Choose a primary genre first to make "
                "the studio-specialization comparison "
                "meaningful."
            )

            return focus_games, None

        if focus_games.empty:
            st.info(
                "The current genre selection contains "
                "no games."
            )
            return focus_games, None

        st.caption(
            f"Current analytical population: "
            f"{focus_description} "
            f"({len(focus_games):,} games)."
        )

        c1, c2, c3 = st.columns([1.2, 1.5, 1])

        with c1:
            kind = st.radio(
                "Studio type",
                ["Developers", "Publishers"],
                horizontal=True,
                key="gi_studio_kind",
            )

        with c2:
            measure = st.selectbox(
                "Rank by",
                [
                    "Matching games",
                    "Portfolio specialization (%)",
                    "Contribution to selection (%)",
                ],
                key="gi_studio_measure",
            )

        with c3:
            minimum_portfolio = st.selectbox(
                "Minimum studio games",
                [1, 2, 5, 10],
                index=1,
                key="gi_studio_min_portfolio",
            )

        st.caption("Small studio portfolios can produce unstable specialization percentages. Increase the minimum size to compare larger portfolios; hover to see both counts.")
        ranking = studio_specialization(
            games,
            focus_games,
            kind=kind,
        )

        ranking = ranking.loc[
            ranking["portfolio_games"].ge(
                minimum_portfolio
            )
        ].copy()

        if ranking.empty:
            st.info(
                "No studios meet the minimum-size "
                "requirement. Try selecting 1 game."
            )
            return focus_games, None

        # Reset studio selection if its underlying
        # game population or studio type changes.
        scope = (
            population_signature(focus_games),
            kind,
        )

        if st.session_state.get("gi_studio_scope") != scope:
            st.session_state["gi_studio_scope"] = scope
            st.session_state["gi_studio_selected"] = None
            st.session_state["gi_studio_revision"] = (
                st.session_state.get(
                    "gi_studio_revision", 0
                ) + 1
            )

        selected = st.session_state.get(
            "gi_studio_selected"
        )

        valid_studios = set(ranking["studio"])

        if selected not in valid_studios:
            selected = None
            st.session_state["gi_studio_selected"] = None

        measure_column = {
            "Matching games": "matching_games",
            "Portfolio specialization (%)": (
                "specialization_pct"
            ),
            "Contribution to selection (%)": (
                "contribution_pct"
            ),
        }[measure]

        ordered = ranking.sort_values(
            [measure_column, "matching_games"],
            ascending=[False, False],
        )

        visible = ordered.head(20).copy()

        if (
            selected
            and selected not in visible["studio"].tolist()
        ):
            import pandas as pd

            visible = pd.concat([
                visible,
                ordered.loc[
                    ordered["studio"].eq(selected)
                ],
            ], ignore_index=True)

        visible = visible.sort_values(measure_column)

        fig = go.Figure(
            go.Bar(
                x=visible[measure_column],
                y=visible["studio"],
                orientation="h",
                marker_color=[
                    ORANGE if studio == selected
                    else BLUE
                    for studio in visible["studio"]
                ],
                customdata=visible[
                    [
                        "portfolio_games",
                        "matching_games",
                        "specialization_pct",
                    ]
                ].to_numpy(),
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    "All studio games: "
                    "%{customdata[0]:,.0f}<br>"
                    "Matching games: "
                    "%{customdata[1]:,.0f}<br>"
                    "Specialization: "
                    "%{customdata[2]:.1f}%"
                    "<extra></extra>"
                ),
            )
        )

        fig.update_layout(
            title=f"{kind} — {measure}",
            xaxis_title=measure,
            yaxis_title="",
            height=max(450, 24 * len(visible) + 100),
            clickmode="event+select",
        )

        chart_identity = hashlib.sha256(
            repr((
                scope,
                measure,
                minimum_portfolio,
                selected,
                st.session_state["gi_studio_revision"],
            )).encode("utf-8")
        ).hexdigest()[:16]

        bar_tab, dot_tab = st.tabs(["Studio bars", "Portfolio dot plot"])
        with bar_tab:
            event = st.plotly_chart(fig, width="stretch", key=f"gi_studio_chart_{chart_identity}", on_select="rerun", selection_mode="points")
        with dot_tab:
            dot_fig = go.Figure(go.Scatter(x=visible["specialization_pct"], y=visible["studio"], mode="markers", marker=dict(size=np.clip(np.sqrt(visible["portfolio_games"]) * 3, 7, 28), color=TEAL), customdata=visible[["matching_games", "portfolio_games"]].to_numpy(), hovertemplate="%{y}<br>Specialization: %{x:.1f}%<br>Matching games: %{customdata[0]:,.0f}<br>Portfolio games: %{customdata[1]:,.0f}<extra></extra>"))
            dot_fig.update_layout(title="Studio specialization and portfolio size", xaxis_title="Matching share of studio portfolio (%)", height=max(450, 24 * len(visible) + 100))
            st.plotly_chart(dot_fig, width="stretch")
            st.caption("Dot size represents portfolio size. Select studios using the bar chart.")

        if event.selection.points:
            clicked = str(
                event.selection.points[-1].get("y", "")
            )

            if clicked in valid_studios and clicked != selected:
                st.session_state[
                    "gi_studio_selected"
                ] = clicked

                st.session_state[
                    "gi_studio_revision"
                ] += 1

                st.rerun()

        if selected:
            st.success(
                f"Selected {kind[:-1].lower()}: "
                f"{selected}"
            )

            if st.button(
                "Clear studio selection",
                key="gi_clear_studio",
            ):
                st.session_state[
                    "gi_studio_selected"
                ] = None

                st.session_state[
                    "gi_studio_revision"
                ] += 1

                st.rerun()

            selected_games = filter_studio(
                focus_games,
                kind,
                selected,
            )

            studio_stats = ranking.loc[
                ranking["studio"].eq(selected)
            ].iloc[0]

            a, b, c = st.columns(3)

            a.metric(
                "Matching games",
                f"{len(selected_games):,}",
            )

            b.metric(
                "Studio portfolio games",
                f"{int(studio_stats['portfolio_games']):,}",
            )

            c.metric(
                "Portfolio specialization",
                f"{studio_stats['specialization_pct']:.1f}%",
            )

            st.caption(
                "The game table below is now narrowed "
                "to this studio within the current "
                "genre or genre-pair selection."
            )

            return (
                selected_games,
                f"{focus_description}; {kind}: {selected}",
            )

        st.info(
            "Click a studio bar to filter the game "
            "table below to that developer's or "
            "publisher's matching games."
        )

    return focus_games, None

