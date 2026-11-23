
"""
SteamScope 2.0 — Review & Reception Brush

Provides:
- Game-level review vs positivity scatterplot
- Point, box, and lasso selection
- Linked positivity distribution comparison
- Linked genre composition comparison
- Selected game population for the main explorer table

All measurements come from the original Steam dataset.
"""

import hashlib

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.explorer import count_genres


COLORS = {
    2021: "#58A6D9",
    2022: "#25B8A5",
    2023: "#E5B65C",
    2024: "#E58C62",
}

BLUE = "#58A6D9"
TEAL = "#25B8A5"


def eligible_reception(games, minimum_reviews=10):
    """Select games with meaningful review percentages."""

    reviews = pd.to_numeric(
        games["source_reviews"],
        errors="coerce",
    )

    positivity = pd.to_numeric(
        games["source_positive_pct"],
        errors="coerce",
    )

    mask = (
        reviews.ge(minimum_reviews)
        & positivity.notna()
        & positivity.between(0, 100)
    )

    return games.loc[mask.fillna(False)].copy()


def selected_appids(points):
    """Extract stable appIDs from Plotly selection events."""

    result = set()

    for point in points:
        custom = point.get("customdata")

        if isinstance(custom, (list, tuple)) and custom:
            result.add(str(custom[0]))

    return result


def scatter_identity(games, minimum_reviews, version):
    """
    Change chart identity when the underlying game
    population or rating threshold changes.
    """

    ids = sorted(games["appID"].astype(str).tolist())

    payload = (
        f"{minimum_reviews}|{version}|"
        + "|".join(ids)
    )

    digest = hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()[:14]

    return f"ex_reception_scatter_{digest}"


def positivity_histogram(games):
    """Return ten percentage bins for a game population."""

    values = pd.to_numeric(
        games["source_positive_pct"],
        errors="coerce",
    ).dropna().to_numpy(dtype=float)

    edges = np.linspace(0, 100, 11)

    counts, _ = np.histogram(
        values,
        bins=edges,
    )

    shares = (
        100 * counts / len(values)
        if len(values)
        else np.zeros(10)
    )

    return pd.DataFrame({
        "rating_band": [
            f"{int(edges[i])}–{int(edges[i+1])}%"
            for i in range(10)
        ],
        "share": shares,
    })


def render_comparison(eligible, selected):
    """Compare selected games against all eligible games."""

    left, right = st.columns(2)

    # --------------------------------------------------------
    # A. Positivity distribution
    # --------------------------------------------------------

    with left:
        baseline = positivity_histogram(eligible)
        brushed = positivity_histogram(selected)

        fig = go.Figure()

        fig.add_trace(
            go.Bar(
                x=baseline["rating_band"],
                y=baseline["share"],
                name="All eligible games",
                marker_color=BLUE,
            )
        )

        fig.add_trace(
            go.Bar(
                x=brushed["rating_band"],
                y=brushed["share"],
                name="Selected games",
                marker_color=TEAL,
            )
        )

        fig.update_layout(
            title="How do selected ratings differ?",
            barmode="group",
            xaxis_title="Positive-review percentage",
            yaxis_title="Share of games (%)",
            height=420,
            legend=dict(
                orientation="h",
                y=-0.3,
            ),
        )

        fig.update_xaxes(tickangle=-35)

        st.plotly_chart(
            fig,
            width="stretch",
        )

    # --------------------------------------------------------
    # B. Genre composition
    # --------------------------------------------------------

    with right:
        baseline = count_genres(eligible)
        brushed = count_genres(selected)

        if brushed.empty:
            st.info(
                "Selected games have no available genre labels."
            )

        else:
            top_genres = (
                brushed.head(10)["genre"].tolist()
            )[::-1]

            base_counts = (
                baseline.set_index("genre")["games"]
            )

            selected_counts = (
                brushed.set_index("genre")["games"]
            )

            base_share = [
                100 * base_counts.get(genre, 0)
                / len(eligible)
                for genre in top_genres
            ]

            selected_share = [
                100 * selected_counts.get(genre, 0)
                / len(selected)
                for genre in top_genres
            ]

            fig = go.Figure()

            fig.add_trace(
                go.Bar(
                    x=base_share,
                    y=top_genres,
                    orientation="h",
                    name="All eligible games",
                    marker_color=BLUE,
                )
            )

            fig.add_trace(
                go.Bar(
                    x=selected_share,
                    y=top_genres,
                    orientation="h",
                    name="Selected games",
                    marker_color=TEAL,
                )
            )

            fig.update_layout(
                title="Which genres are overrepresented?",
                barmode="group",
                xaxis_title="Games carrying genre (%)",
                yaxis_title="",
                height=420,
                legend=dict(
                    orientation="h",
                    y=-0.3,
                ),
            )

            st.plotly_chart(
                fig,
                width="stretch",
            )

    st.caption(
        "Both comparison charts normalize each group "
        "by its own game count. Genre labels overlap, "
        "so their percentages can sum above 100%. "
        "A visual selection is not a random sample."
    )


def render_reception_brush(games):
    """
    Render the linked scatterplot and comparison charts.

    Returns:
        Original games when no brush is active.
        Only selected games when a brush is active.

    The returned population is intended for the
    existing Game Explorer table and Inspector.
    """

    st.divider()

    st.subheader(
        "3. Review Activity vs Player Reception"
    )

    st.markdown(
        "Does receiving more recorded reviews correspond "
        "to a higher positive-review percentage? "
        "Select points to investigate a group of games."
    )

    if games.empty:
        st.info("No games available for reception analysis.")
        return games

    minimum_reviews = st.select_slider(
        "Minimum recorded reviews per game",
        options=[1, 5, 10, 20, 50, 100, 500, 1000],
        value=10,
        key="ex_brush_min_reviews",
        help=(
            "Avoid interpreting a 100% positive rating "
            "from just one or two reviews as reliable."
        ),
    )

    eligible = eligible_reception(
        games,
        minimum_reviews=minimum_reviews,
    )

    st.caption(
        f"{len(eligible):,} of {len(games):,} matching games "
        "meet the selected review threshold."
    )

    if eligible.empty:
        st.info(
            "No games meet this rating threshold. "
            "The game table below will retain the "
            "original filtered population."
        )
        return games

    if "ex_brush_version" not in st.session_state:
        st.session_state["ex_brush_version"] = 0

    if st.button(
        "Clear scatterplot selection",
        key="ex_clear_brush",
    ):
        st.session_state["ex_brush_version"] += 1
        st.rerun()

    figure = go.Figure()

    cohort_years = sorted(
        eligible["release_year"]
        .dropna()
        .astype(int)
        .unique()
        .tolist()
    )

    for year in cohort_years:
        cohort = eligible.loc[
            eligible["release_year"].eq(year)
        ]

        reviews = cohort["source_reviews"].to_numpy(
            dtype=float
        )

        positivity = pd.to_numeric(
            cohort["source_positive_pct"]
        ).to_numpy(dtype=float)

        custom = np.column_stack([
            cohort["appID"].astype(str).to_numpy(),
            cohort["name"].astype(str).to_numpy(),
            cohort["source_reviews"].astype(str).to_numpy(),
        ])

        figure.add_trace(
            go.Scattergl(
                x=np.log10(1 + reviews),
                y=positivity,
                customdata=custom,
                name=str(year),
                mode="markers",
                marker=dict(
                    size=6,
                    opacity=0.4,
                    color=COLORS.get(year, "#A78BFA"),
                ),
                selected=dict(
                    marker=dict(size=8, opacity=0.95)
                ),
                unselected=dict(
                    marker=dict(opacity=0.12)
                ),
                hovertemplate=(
                    "<b>%{customdata[1]}</b><br>"
                    f"Release year: {year}<br>"
                    "Recorded reviews: %{customdata[2]}<br>"
                    "Positive: %{y:.1f}%"
                    "<extra></extra>"
                ),
            )
        )

    ticks = [
        1, 10, 100, 1000,
        10000, 100000, 1000000,
    ]

    figure.update_layout(
        title="Review volume versus positive reception",
        xaxis=dict(
            title="Recorded reviews (logarithmic display)",
            tickmode="array",
            tickvals=[np.log10(1 + n) for n in ticks],
            ticktext=[f"{n:,}" for n in ticks],
        ),
        yaxis=dict(
            title="Positive-review percentage (%)",
            range=[-2, 102],
        ),
        height=560,
        hovermode="closest",
        dragmode="lasso",
        legend_title="Release cohort",
        margin=dict(t=65, b=65),
    )

    event = st.plotly_chart(
        figure,
        width="stretch",
        key=scatter_identity(
            eligible,
            minimum_reviews,
            st.session_state["ex_brush_version"],
        ),
        on_select="rerun",
        selection_mode=("points", "box", "lasso"),
    )

    selected_ids = selected_appids(
        event.selection.points
    )

    if not selected_ids:
        st.info(
            "Use the lasso, box-select, or point-selection "
            "tool above. Your selected games will be "
            "compared with the eligible population, "
            "and the game table below will update."
        )

        return games

    selected = eligible.loc[
        eligible["appID"].astype(str).isin(selected_ids)
    ].copy()

    if selected.empty:
        st.warning(
            "The chart selection no longer matches "
            "the current games. Clear the selection."
        )
        return games

    st.success(
        f"{len(selected):,} games selected from "
        f"{len(eligible):,} eligible games."
    )

    a, b, c = st.columns(3)

    a.metric(
        "Selected games",
        f"{len(selected):,}",
    )

    b.metric(
        "Median recorded reviews",
        f"{selected['source_reviews'].median():,.0f}",
    )

    c.metric(
        "Median positive reviews",
        (
            f"{selected['source_positive_pct'].median():.1f}%"
        ),
    )

    st.markdown("#### Compare your selection")

    render_comparison(
        eligible=eligible,
        selected=selected,
    )

    st.caption(
        "The game table below now displays only "
        "the games selected in this scatterplot. "
        "The original genre, month and review-band "
        "charts above retain their full filter context."
    )

    return selected
