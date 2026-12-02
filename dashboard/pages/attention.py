
"""
SteamScope — Review Concentration

Explore review inequality across Steam release cohorts.

Data source:
    Full original Steam population.

Features:
    - Dynamic Lorenz curves
    - Cohort comparison
    - Adjustable top-X% concentration
    - Live blockbuster exclusion
    - Gini coefficient recalculation
    - Game rankings and individual inspection
"""

import colorsys

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.data import load_full_games, load_enriched_games
from core.filters import filter_games
from core.metrics import (
    gini_coefficient,
    lorenz_curve,
    top_review_share,
    exclude_top_games,
)
from components.ui import page_intro, download_table
from components.game_details import (
    render_game_inspector,
    format_genres,
)


# ============================================================
# 1. PAGE INTRODUCTION
# ============================================================

page_intro(
    title="Review Concentration",
    question=(
        "How much of Steam's recorded review activity is concentrated "
        "among a small number of games?"
    ),
    source="Original Steam dataset — full population",
    scope="Selected release cohorts; primary research focuses on 2021–2024",
)

years = sorted(
    int(y)
    for y in st.session_state.get("selected_years", [])
)

if not years:
    st.warning("Select at least one release cohort.")
    st.stop()

full = load_full_games()


# ============================================================
# 2. INTERACTIVE CONTROLS
# ============================================================

st.subheader("Explore Review Concentration")

left, right = st.columns(2)

with left:
    primary_year = st.selectbox(
        "Release cohort to investigate",
        options=years,
        index=years.index(2024) if 2024 in years else len(years) - 1,
    )

with right:
    include_playtests = st.checkbox(
        "Include likely Playtests",
        value=False,
        help=(
            "Primary research excludes games whose titles "
            "contain the word Playtest."
        ),
    )

control_a, control_b = st.columns(2)

with control_a:
    top_pct = st.slider(
        "Top share of games to examine (%)",
        min_value=0.1,
        max_value=10.0,
        value=1.0,
        step=0.1,
        help=(
            "Calculate the percentage of recorded reviews "
            "captured by the highest-reviewed X% of games."
        ),
    )

with control_b:
    exclude_pct = st.slider(
        "Exclude highest-reviewed games (%)",
        min_value=0.0,
        max_value=5.0,
        value=0.0,
        step=0.1,
        help=(
            "Remove the highest-reviewed X% of games, "
            "then recalculate inequality among the "
            "remaining games."
        ),
    )

# Full population filtering
pool = filter_games(
    full,
    years=years,
    include_playtests=include_playtests,
)

cohort = (
    pool.loc[pool["release_year"].eq(primary_year)]
    .copy()
)

if cohort.empty:
    st.warning("No games match the current selection.")
    st.stop()

# Ranking is deterministic, including when reviews are tied.
ranked = (
    cohort.sort_values(
        ["source_reviews", "appID"],
        ascending=[False, True],
        kind="mergesort",
    )
    .reset_index(drop=True)
)

reviews = ranked["source_reviews"]

# Remove actual whole games from the top.
remaining_values, removed_n, removed_review_share = (
    exclude_top_games(
        reviews,
        exclude_pct=exclude_pct,
    )
)

removed_games = ranked.iloc[:removed_n].copy()
remaining_games = ranked.iloc[removed_n:].copy()


# ============================================================
# 3. RECALCULATE METRICS
# ============================================================

baseline_gini = gini_coefficient(reviews)
remaining_gini = gini_coefficient(remaining_values)

baseline_top_share = top_review_share(
    reviews,
    top_pct=top_pct,
)

remaining_top_share = top_review_share(
    remaining_values,
    top_pct=top_pct,
)

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Games in cohort",
    f"{len(cohort):,}",
)

c2.metric(
    f"Top {top_pct:g}% review share",
    f"{baseline_top_share:.2f}%" if np.isfinite(baseline_top_share) else "Unavailable",
)

c3.metric(
    "Original Gini",
    f"{baseline_gini:.3f}" if np.isfinite(baseline_gini) else "Unavailable",
)

c4.metric(
    "Gini after exclusion",
    f"{remaining_gini:.3f}" if np.isfinite(remaining_gini) else "Unavailable",
)

st.caption(
    f"{removed_n:,} games excluded; "
    f"{len(remaining_games):,} games remain. "
    f"Excluded games accounted for "
    f"{removed_review_share:.2f}% of recorded reviews."
)

if not np.isfinite(baseline_gini) or not np.isfinite(remaining_gini):
    st.info("Review concentration is unavailable when a cohort or remaining group has no recorded reviews.")

if removed_n:
    st.info(
        "The exclusion recalculates inequality among "
        "the remaining games. The resulting Gini refers "
        "to a smaller population, not the original cohort."
    )

st.divider()


# ============================================================
# 4. INTERACTIVE LORENZ CURVES
# ============================================================

st.subheader("1. Lorenz Curve Explorer")

st.markdown(
    "A Lorenz curve compares the cumulative share "
    "of games, ordered from least to most reviewed, "
    "against their cumulative share of recorded reviews. "
    "The diagonal represents perfect equality."
)

compare_years = st.multiselect(
    "Compare release cohorts",
    options=years,
    default=[year for year in years if 2021 <= year <= 2024] or [primary_year],
    help=(
        "Overlay the original distribution for each "
        "selected cohort."
    ),
)

fig_lorenz = go.Figure()

fig_lorenz.add_trace(
    go.Scatter(
        x=[0, 100],
        y=[0, 100],
        name="Perfect equality",
        mode="lines",
        line=dict(
            color="#999999",
            dash="dash",
            width=2,
        ),
        hoverinfo="skip",
    )
)

colors = {
    2021: "#58A6D9",
    2022: "#25B8A5",
    2023: "#E5B65C",
    2024: "#E58C62",
}


def add_lorenz_trace(
    figure,
    values,
    label,
    color,
    dash="solid",
    width=2.5,
):
    """
    Render an efficiently sampled Lorenz curve.

    Statistics are calculated from all games.
    Sampling affects only plotted coordinates.
    """

    curve = lorenz_curve(values)

    if curve["review_share"].isna().all():
        return

    max_points = 1200

    indices = np.unique(
        np.linspace(
            0,
            len(curve) - 1,
            min(len(curve), max_points),
            dtype=int,
        )
    )

    visible = curve.iloc[indices]

    figure.add_trace(
        go.Scatter(
            x=visible["game_share"] * 100,
            y=visible["review_share"] * 100,
            mode="lines",
            name=label,
            line=dict(
                color=color,
                width=width,
                dash=dash,
            ),
            hovertemplate=(
                "Bottom %{x:.2f}% of games<br>"
                "Capture %{y:.2f}% of reviews"
                "<extra></extra>"
            ),
        )
    )


# Always show the primary cohort's original curve.
comparison = sorted(set(compare_years) | {primary_year})
extra_years = [year for year in comparison if year not in colors]
for index, year in enumerate(extra_years):
    rgb = colorsys.hsv_to_rgb((index * 0.61803398875) % 1, 0.66, 0.92)
    colors[year] = "#" + "".join(f"{round(channel * 255):02X}" for channel in rgb)
undefined_years = []
for year in comparison:

    values = pool.loc[
        pool["release_year"].eq(year),
        "source_reviews",
    ]

    if values.sum() <= 0:
        undefined_years.append(year)
    add_lorenz_trace(
        fig_lorenz,
        values=values,
        label=f"{year} — original",
        color=colors.get(year, "#FFFFFF"),
        width=3 if year == primary_year else 2,
    )

# Overlay recalculated Lorenz curve after removing games.
if removed_n > 0:
    add_lorenz_trace(
        fig_lorenz,
        values=remaining_values,
        label=f"{primary_year} — after exclusion",
        color="#FFFFFF",
        dash="dot",
        width=3,
    )

fig_lorenz.update_layout(
    title="How unequally are recorded reviews distributed?",
    xaxis_title="Cumulative share of games (%)",
    yaxis_title="Cumulative share of reviews (%)",
    xaxis=dict(range=[0, 100]),
    yaxis=dict(range=[0, 100]),
    height=550,
    hovermode="closest",
    legend=dict(
        orientation="h",
        y=-0.18,
    ),
    margin=dict(t=60, b=90),
)

lorenz_tab, share_tab = st.tabs(["Lorenz curve", "Review shares"])
with lorenz_tab:
    st.plotly_chart(fig_lorenz, width="stretch")
    if undefined_years:
        st.caption("No Lorenz curve can be calculated for cohorts with no recorded reviews: " + ", ".join(map(str, undefined_years)) + ".")
with share_tab:
    if not np.isfinite(baseline_gini):
        st.info("Review shares are unavailable because this cohort has no recorded reviews.")
    else:
        top_one = top_review_share(reviews, 1)
        top_ten = top_review_share(reviews, 10)
        shares = [top_one, top_ten - top_one, 100 - top_ten]
        labels = ["Top 1%", "Next 9%", "Remaining 90%"]
        fig_shares = go.Figure()
        for label, share, color in zip(labels, shares, ["#E58C62", "#E5B65C", "#58A6D9"]):
            fig_shares.add_trace(go.Bar(
                y=[str(primary_year)], x=[share], name=label,
                orientation="h", marker_color=color,
                hovertemplate="%{fullData.name}<br>Review share: %{x:.2f}%<extra></extra>",
            ))
        fig_shares.update_layout(
            barmode="stack", height=280, xaxis=dict(range=[0, 100], title="Share of recorded reviews (%)"),
            yaxis_title="Release cohort", legend_title="Ranked games",
            title="How are recorded reviews distributed across games?",
        )
        st.plotly_chart(fig_shares, width="stretch")
        st.caption("Groups are non-overlapping. Shares use fractional boundary weighting for exact 1% and 10% thresholds. This view describes the original cohort before exclusion.")

st.caption(
    "Curves are drawn from the full game populations. "
    "Only plotting coordinates are reduced for performance. "
    "When exclusions are enabled, the dotted curve is "
    "normalized to the remaining games and reviews."
)

st.divider()


# ============================================================
# 5. TOP-X% REVIEW CONCENTRATION
# ============================================================

st.subheader("2. Concentration Explorer")

st.markdown(
    "Instead of examining only the top 1%, explore "
    "how much recorded review activity is captured "
    "by different proportions of games."
)

thresholds = [
    0.1, 0.25, 0.5, 1.0, 2.0,
    5.0, 10.0, 25.0, 50.0, 100.0,
]

concentration = pd.DataFrame({
    "Top games (%)": thresholds,
    "Original review share (%)": [
        top_review_share(reviews, p)
        for p in thresholds
    ],
})

if removed_n > 0:
    concentration["After exclusion (%)"] = [
        top_review_share(remaining_values, p)
        for p in thresholds
    ]

fig_concentration = go.Figure()

fig_concentration.add_trace(
    go.Scatter(
        x=concentration["Top games (%)"],
        y=concentration["Original review share (%)"],
        mode="lines+markers",
        name="Original cohort",
        line=dict(color="#58A6D9", width=3),
        hovertemplate=(
            "Top %{x:g}% of games<br>"
            "Capture %{y:.2f}% of reviews"
            "<extra></extra>"
        ),
    )
)

if removed_n > 0:
    fig_concentration.add_trace(
        go.Scatter(
            x=concentration["Top games (%)"],
            y=concentration["After exclusion (%)"],
            mode="lines+markers",
            name="After exclusion",
            line=dict(color="#E58C62", width=3),
        )
    )

fig_concentration.add_vline(
    x=top_pct,
    line_dash="dot",
    line_color="#CCCCCC",
)

fig_concentration.update_layout(
    title="How much attention goes to the highest-reviewed games?",
    xaxis_title="Top share of games (%) — logarithmic scale",
    yaxis_title="Share of recorded reviews (%)",
    xaxis_type="log",
    yaxis=dict(range=[0, 105]),
    height=440,
)

st.plotly_chart(
    fig_concentration,
    width="stretch",
)

st.caption(
    "Top-share percentages use fractional boundary "
    "weighting for exact percentage thresholds. "
    "Blockbuster exclusion instead removes whole "
    "games, rounding the number removed upward."
)

st.divider()


# ============================================================
# 6. COHORT COMPARISON TABLE
# ============================================================

st.subheader("3. Compare Inequality Across Cohorts")

summary_rows = []

for year in years:

    year_reviews = pool.loc[
        pool["release_year"].eq(year),
        "source_reviews",
    ]

    summary_rows.append({
        "Year": year,
        "Games": len(year_reviews),
        "Zero reviews (%)": (
            100 * year_reviews.eq(0).mean()
        ),
        "Gini": gini_coefficient(year_reviews),
        "Top 1% share (%)": top_review_share(
            year_reviews, 1.0
        ),
        "Top 5% share (%)": top_review_share(
            year_reviews, 5.0
        ),
    })

year_summary = pd.DataFrame(summary_rows)

st.dataframe(
    year_summary.round(3),
    hide_index=True,
    width="stretch",
)

download_table(
    year_summary,
    filename="steamscope_attention_by_year.csv",
    key="atlas_download_years",
)

st.divider()


# ============================================================
# 7. GAME RANKINGS AND EXCLUSION INSPECTION
# ============================================================

st.subheader("4. Which Games Drive Concentration?")

ranking_scope = st.radio(
    "Games to examine",
    options=[
        "Highest-reviewed games",
        "Excluded games",
        "Remaining games",
    ],
    horizontal=True,
)

if ranking_scope == "Highest-reviewed games":
    shown_games = ranked

elif ranking_scope == "Excluded games":
    shown_games = removed_games

else:
    shown_games = remaining_games

if shown_games.empty:
    st.info(
        "No games are excluded at the current threshold. "
        "Increase the blockbuster-exclusion percentage "
        "to examine excluded titles."
    )

else:
    display_games = shown_games[
        [
            "appID",
            "name",
            "release_year",
            "source_reviews",
            "genre_list",
        ]
    ].copy()

    display_games["genre_list"] = (
        display_games["genre_list"].apply(format_genres)
    )

    display_games = display_games.rename(columns={
        "appID": "Steam appID",
        "name": "Game",
        "release_year": "Release year",
        "source_reviews": "Recorded reviews",
        "genre_list": "Genres",
    })

    st.caption(
        f"{len(shown_games):,} games in this group. "
        "Displaying the first 100, ranked by reviews."
    )

    st.dataframe(
        display_games.head(100),
        hide_index=True,
        width="stretch",
    )

    download_table(
        display_games,
        filename="steamscope_attention_games.csv",
        key="atlas_download_games",
    )

    with st.expander("Open Game Inspector"):
        render_game_inspector(
            games=shown_games,
            key_prefix="attention_atlas",
            enriched_games=load_enriched_games(),
            max_results=100,
        )

st.divider()


# ============================================================
# 8. RESEARCH LIMITATIONS
# ============================================================

with st.expander("Methodology and interpretation"):

    st.markdown("""
    **Source:** Original Steam dataset, using positive
    plus negative recorded reviews.

    **Gini coefficient:** Summarizes inequality across
    the selected population. Values near 1 indicate
    extreme concentration.

    **Lorenz curve:** Games are ordered from least
    to most reviewed. The curve shows the cumulative
    share of reviews received.

    **Top-X% share:** Reviews captured by the
    highest-reviewed X% of games. Fractional
    boundaries are used for exact percentages.

    **Blockbuster exclusion:** Removes the highest-
    reviewed whole games before recalculating
    the concentration of the remaining population.

    **Likely Playtests:** Identified by title matching,
    not a verified product classification.

    **Limitations:** Review totals are cumulative
    snapshots. Release cohorts have unequal
    exposure times. Reviews are proxies for
    attention, not direct measures of sales,
    unique players, or Steam recommendation
    impressions.

    **Interpretation:** Concentration patterns
    are descriptive and do not establish that
    catalog growth caused reduced visibility.
    """)

st.caption(
    "SteamScope | Review Concentration | Full original population"
)
2