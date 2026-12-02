
"""
SteamScope — Genre Lab

Full-population visual analytics for Steam genres.

Features:
- Dynamic genre/year heatmap
- Market-relative zero-review gaps
- Two-genre ECDF comparison
- Genre co-occurrence analysis
- Searchable Game Inspector

Steam genre labels are non-exclusive.
"""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core.data import load_full_games, load_enriched_games
from core.filters import filter_games
from components.ui import page_intro, download_table
from components.game_details import render_game_inspector


# ============================================================
# 1. CONFIGURATION
# ============================================================

GENRES = [
    "Action",
    "Adventure",
    "Casual",
    "Simulation",
    "Strategy",
    "RPG",
    "Sports",
    "Racing",
]

COLORS = [
    "#58A6D9",
    "#E58C62",
    "#25B8A5",
    "#E5B65C",
]

page_intro(
    title="Genre Research",
    question=(
        "How do review counts differ across Steam genres?"
    ),
    source="Full original Steam population",
    scope="Selected release cohorts; primary research focuses on 2021–2024",
)

years = sorted(
    int(y)
    for y in st.session_state.get("selected_years", [])
)

if not years:
    st.warning("Select at least one release year.")
    st.stop()

full = load_full_games()


# ============================================================
# 2. ANALYTICAL FILTERS
# ============================================================

st.subheader("Explore Steam Genres")

control_a, control_b = st.columns([3, 1])

with control_a:
    selected_genres = st.multiselect(
        "Genres to investigate",
        options=GENRES,
        default=GENRES,
        key="genre_lab_selected_genres",
    )

with control_b:
    include_playtests = st.checkbox(
        "Include likely Playtests",
        value=False,
        key="genre_lab_playtests",
    )

low_threshold = st.select_slider(
    "Low-review threshold",
    options=[0, 1, 5, 10, 25, 50, 100, 500, 1000],
    value=10,
    key="genre_lab_low_threshold",
    help=(
        "Define how many recorded reviews count as "
        "low review activity. This affects the "
        "low-review statistics, not the zero-review rate."
    ),
)

if not selected_genres:
    st.info("Select at least one genre to continue.")
    st.stop()

# Full cohort population, before applying genre selection.
# This is the denominator for market comparisons.
market_games = filter_games(
    full,
    years=years,
    include_playtests=include_playtests,
)

if market_games.empty:
    st.warning("No games match the selected cohorts.")
    st.stop()

# ============================================================
# 3. EXPLODE GENRES AND CALCULATE METRICS
# ============================================================

# Keep one record per game / genre combination.
# Reset the index during explode to avoid duplicate-index
# alignment errors in later calculations.
genre_rows = (
    market_games[
        ["appID", "release_year", "source_reviews", "genre_list"]
    ]
    .explode("genre_list", ignore_index=True)
    .rename(columns={"genre_list": "genre"})
)

genre_rows = (
    genre_rows.loc[
        genre_rows["genre"].isin(GENRES),
        ["appID", "release_year", "source_reviews", "genre"]
    ]
    .drop_duplicates(
        subset=["appID", "release_year", "genre"]
    )
    .reset_index(drop=True)
)

genre_rows["release_year"] = (
    genre_rows["release_year"].astype(int)
)

market_base = (
    market_games
    .groupby("release_year")
    .agg(
        market_games=("appID", "size"),
        market_zero_pct=(
            "source_reviews",
            lambda x: 100 * x.eq(0).mean()
        ),
        market_low_pct=(
            "source_reviews",
            lambda x: 100 * x.le(low_threshold).mean()
        ),
    )
    .reset_index()
)

market_base["release_year"] = (
    market_base["release_year"].astype(int)
)

genre_stats = (
    genre_rows
    .groupby(["genre", "release_year"])
    .agg(
        games=("appID", "size"),
        zero_pct=(
            "source_reviews",
            lambda x: 100 * x.eq(0).mean()
        ),
        low_pct=(
            "source_reviews",
            lambda x: 100 * x.le(low_threshold).mean()
        ),
        median_reviews=("source_reviews", "median"),
        total_reviews=("source_reviews", "sum"),
    )
    .reset_index()
)

genre_stats = genre_stats.merge(
    market_base,
    on="release_year",
    how="left",
    validate="many_to_one",
)

genre_stats["zero_gap_pp"] = (
    genre_stats["zero_pct"]
    - genre_stats["market_zero_pct"]
)

genre_stats["low_gap_pp"] = (
    genre_stats["low_pct"]
    - genre_stats["market_low_pct"]
)

# Limit displayed genres without changing the market baseline.
visible_stats = genre_stats.loc[
    genre_stats["genre"].isin(selected_genres)
].copy()

# ============================================================
# 4. HIGH-LEVEL METRICS
# ============================================================

selected_games = market_games.loc[
    market_games["appID"].isin(
        genre_rows.loc[
            genre_rows["genre"].isin(selected_genres),
            "appID"
        ]
    )
].copy()

a, b, c, d = st.columns(4)

a.metric(
    "Games with selected labels",
    f"{len(selected_games):,}"
)

b.metric(
    "Zero-review rate",
    f"{100 * selected_games['source_reviews'].eq(0).mean():.2f}%"
)

c.metric(
    f"At most {low_threshold} reviews",
    f"{100 * selected_games['source_reviews'].le(low_threshold).mean():.2f}%"
)

d.metric(
    "Median reviews",
    f"{selected_games['source_reviews'].median():,.1f}"
)

st.caption(
    "The KPI cards count unique games carrying at least "
    "one selected genre label. The market baseline "
    "uses all games in the selected cohorts."
)

st.divider()

# ============================================================
# 5. HEATMAP — GENRE × YEAR
# ============================================================

st.subheader("1. Genre Performance Heatmap")

st.markdown(
    "Compare genres across release cohorts. "
    "Switch between absolute measurements and "
    "differences from the overall market."
)

metric_options = {
    "Zero-review rate (%)": "zero_pct",
    f"At most {low_threshold} reviews (%)": "low_pct",
    "Zero-review gap vs market (pp)": "zero_gap_pp",
    "Low-review gap vs market (pp)": "low_gap_pp",
    "Median reviews": "median_reviews",
    "Number of games": "games",
}

selected_metric = st.selectbox(
    "Heatmap metric",
    options=list(metric_options.keys()),
    key="genre_lab_heatmap_metric",
)

metric_column = metric_options[selected_metric]
research_years = [year for year in years if 2021 <= year <= 2024]
heatmap_years = st.multiselect("Years shown in research heatmap", years, default=research_years or years, key="genre_heatmap_years")
if not heatmap_years:
    st.info("Select at least one year for the heatmap; all globally selected years are shown until then.")
    heatmap_years = years

heatmap_data = (
    visible_stats
    .pivot(
        index="genre",
        columns="release_year",
        values=metric_column,
    )
    .reindex(
        index=selected_genres,
        columns=heatmap_years,
    )
)

is_gap = metric_column in ("zero_gap_pp", "low_gap_pp")
is_count = metric_column == "games"

heatmap_values = heatmap_data.to_numpy(dtype=float)

heatmap_kwargs = {}

if is_gap:
    max_abs = max(
        1.0,
        float(np.nanmax(np.abs(heatmap_values)))
    )
    heatmap_kwargs = {
        "color_continuous_scale": "RdBu_r",
        "zmin": -max_abs,
        "zmax": max_abs,
    }
else:
    heatmap_kwargs = {
        "color_continuous_scale": "Blues",
    }

fig_heatmap = px.imshow(
    heatmap_data,
    text_auto=(".0f" if is_count else ".1f") if len(heatmap_years) <= 8 else False,
    aspect="auto",
    labels={
        "x": "Release year",
        "y": "Genre",
        "color": selected_metric,
    },
    title=f"How do genres compare? — {selected_metric}",
    **heatmap_kwargs,
)

counts = (
    visible_stats.pivot(index="genre", columns="release_year", values="games")
    .reindex(index=selected_genres, columns=heatmap_years)
)
fig_heatmap.update_traces(
    customdata=counts.to_numpy(),
    hovertemplate="Genre: %{y}<br>Year: %{x}<br>Value: %{z:.2f}<br>Games: %{customdata:,.0f}<extra></extra>",
)

fig_heatmap.update_layout(
    height=480,
    xaxis_title="Release year",
    yaxis_title="Steam genre",
)

heatmap_tab, comparison_tab = st.tabs(["Heatmap", "Compare two years"])
with heatmap_tab:
    st.plotly_chart(fig_heatmap, width="stretch")
    selected_trend_genre = st.selectbox("Inspect a genre over time", selected_genres, key="genre_research_trend")
    trend_values = heatmap_data.loc[selected_trend_genre]
    trend_counts = counts.loc[selected_trend_genre]
    trend = pd.DataFrame({"Year": trend_values.index, "Value": trend_values.to_numpy(), "Games": trend_counts.to_numpy()}).sort_values("Year")
    if len(trend):
        trend = trend.set_index("Year").reindex(range(int(trend["Year"].min()), int(trend["Year"].max()) + 1)).rename_axis("Year").reset_index()
    trend_fig = px.line(trend, x="Year", y="Value", markers=True, custom_data=["Games"], title=f"{selected_trend_genre}: {selected_metric}")
    trend_fig.update_traces(hovertemplate="Year: %{x}<br>Value: %{y:.2f}<br>Games: %{customdata[0]:,.0f}<extra></extra>")
    st.plotly_chart(trend_fig, width="stretch")
with comparison_tab:
    if len(years) < 2:
        st.info("Select at least two release cohorts in the global filter to compare years.")
    else:
        left_year, right_year = st.columns(2)
        defaults = [year for year in (2021, 2024) if year in years]
        first_default = defaults[0] if len(defaults) == 2 else years[0]
        second_default = defaults[1] if len(defaults) == 2 else years[-1]
        with left_year:
            first_year = st.selectbox("First year", years, index=years.index(first_default), key="genre_compare_first")
        with right_year:
            second_year = st.selectbox("Second year", years, index=years.index(second_default), key="genre_compare_second")
        if first_year == second_year:
            st.info("Choose two different years.")
        else:
            first = visible_stats.loc[visible_stats["release_year"].eq(first_year), ["genre", "zero_pct", "games"]]
            second = visible_stats.loc[visible_stats["release_year"].eq(second_year), ["genre", "zero_pct", "games"]]
            pair = first.merge(second, on="genre", suffixes=("_first", "_second"))
            if pair.empty:
                st.info("No selected genres have games in both years.")
            else:
                fig_compare = go.Figure()
                for row in pair.itertuples(index=False):
                    fig_compare.add_trace(go.Scatter(
                        x=[row.zero_pct_first, row.zero_pct_second], y=[row.genre, row.genre],
                        mode="lines", line=dict(color="#708294", width=2), showlegend=False, hoverinfo="skip",
                    ))
                for year, suffix, color in [(first_year, "first", "#58A6D9"), (second_year, "second", "#E58C62")]:
                    fig_compare.add_trace(go.Scatter(
                        x=pair[f"zero_pct_{suffix}"], y=pair["genre"],
                        customdata=pair[f"games_{suffix}"], mode="markers", name=str(year),
                        marker=dict(color=color, size=11),
                        hovertemplate="%{y}<br>Year: " + str(year) + "<br>Zero-review rate: %{x:.2f}%<br>Games: %{customdata:,}<extra></extra>",
                    ))
                fig_compare.update_layout(title="Zero-review rate by genre", xaxis=dict(title="Games with zero reviews (%)", range=[0, 100]), yaxis_title="Genre", height=max(320, 55 * len(pair) + 120))
                st.plotly_chart(fig_compare, width="stretch")
                st.caption("Each rate uses games with that genre in that year. Genre labels overlap; small groups can produce unstable rates. Cohorts have different time to accumulate reviews.")

if is_gap:
    st.info(
        "Positive values mean a higher zero/low-review "
        "rate than the overall market for that year. "
        "Negative values mean a lower rate."
    )

st.caption(
    "Each cell represents games carrying the indicated "
    "genre label in that release cohort. Genre labels "
    "overlap, and comparisons are descriptive. Hover to see the number "
    "of games in each cell; small groups can produce unstable rates."
)

st.divider()

# ============================================================
# 6. GENRE REVIEW-DISTRIBUTION COMPARISON
# ============================================================

st.subheader("2. Compare Review Distributions")

st.markdown(
    "Aggregate percentages can hide important differences. "
    "Use the ECDF to compare the distribution of recorded "
    "reviews for up to two genre groups."
)

default_compare = [
    g for g in ["Action", "Casual"]
    if g in selected_genres
]

if not default_compare:
    default_compare = selected_genres[:2]

compare_genres = st.multiselect(
    "Choose up to two genres",
    options=selected_genres,
    default=default_compare,
    max_selections=2,
    key="genre_lab_compare_genres",
)

max_display_reviews = st.select_slider(
    "Horizontal chart range — maximum reviews",
    options=[
        10, 100, 1000, 10000,
        100000, 1000000, 10000000
    ],
    value=10000,
    key="genre_lab_ecdf_max",
)

fig_ecdf = go.Figure()

for i, genre in enumerate(compare_genres):
    values = genre_rows.loc[
        genre_rows["genre"].eq(genre),
        "source_reviews",
    ]

    if values.empty:
        continue

    counts = values.value_counts().sort_index()
    cumulative = counts.cumsum()

    x_reviews = counts.index.to_numpy(dtype=float)
    y_pct = 100 * cumulative.to_numpy() / len(values)

    fig_ecdf.add_trace(
        go.Scatter(
            x=np.log10(1 + x_reviews),
            y=y_pct,
            mode="lines",
            name=f"{genre} (n={len(values):,})",
            line=dict(
                color=COLORS[i],
                width=3,
                shape="hv",
            ),
            customdata=x_reviews,
            hovertemplate=(
                f"<b>{genre}</b><br>"
                "Reviews ≤ %{customdata:,.0f}<br>"
                "Games ≤ threshold: %{y:.2f}%"
                "<extra></extra>"
            ),
        )
    )

fig_ecdf.add_vline(
    x=np.log10(1 + low_threshold),
    line_dash="dot",
    line_color="#CCCCCC",
)

ticks = [
    v for v in [
        0, 1, 10, 100, 1000,
        10000, 100000, 1000000, 10000000
    ]
    if v <= max_display_reviews
]

fig_ecdf.update_layout(
    title="What fraction of games have at most X reviews?",
    xaxis_title="Recorded reviews (log display)",
    yaxis_title="Cumulative share of games (%)",
    xaxis=dict(
        range=[0, np.log10(1 + max_display_reviews)],
        tickmode="array",
        tickvals=[np.log10(1 + v) for v in ticks],
        ticktext=[f"{v:,}" for v in ticks],
    ),
    yaxis=dict(range=[0, 101]),
    height=500,
    hovermode="closest",
)

if compare_genres:
    st.plotly_chart(fig_ecdf, width="stretch")
else:
    st.info("Select one or two genres to compare.")

st.caption(
    "The horizontal-range control zooms the visualization; "
    "it does not remove higher-reviewed games from the "
    "denominator. Games can belong to both compared genres."
)

st.divider()

# ============================================================
# 7. GENRE CO-OCCURRENCE MATRIX
# ============================================================

st.subheader("3. Which Genres Overlap?")

st.markdown(
    "Steam games often have multiple genre labels. "
    "This matrix helps explain those overlaps."
)

overlap_mode = st.radio(
    "Overlap metric",
    [
        "Games with both labels",
        "Percentage of row genre",
    ],
    horizontal=True,
    key="genre_lab_overlap_mode",
)

# Build one row per game and one column per selected genre.
# The appID/genre pairs are unique after our earlier cleanup.
incidence = (
    genre_rows.loc[
        genre_rows["genre"].isin(selected_genres),
        ["appID", "genre"]
    ]
    .assign(present=1)
    .pivot(
        index="appID",
        columns="genre",
        values="present",
    )
    .fillna(0)
    .reindex(
        columns=selected_genres,
        fill_value=0,
    )
    .astype("int64")
)

# Matrix multiplication counts intersections.
overlap_counts = incidence.T @ incidence

if overlap_mode == "Percentage of row genre":
    matrix = overlap_counts.to_numpy(dtype=float)

    row_totals = np.diag(matrix)

    result = np.divide(
        matrix,
        row_totals[:, None],
        out=np.zeros_like(matrix),
        where=row_totals[:, None] > 0,
    ) * 100

    overlap_data = pd.DataFrame(
        result,
        index=overlap_counts.index,
        columns=overlap_counts.columns,
    )

    fmt = ".1f"
else:
    overlap_data = overlap_counts
    fmt = ".0f"

triangle = st.checkbox("Show only one half (hide diagonal)", value=False, key="genre_overlap_triangle")
if triangle:
    overlap_data = overlap_data.where(np.triu(np.ones(overlap_data.shape, dtype=bool), k=1))
    if overlap_mode == "Percentage of row genre":
        st.caption("Percentages use the row as the denominator, so reversing a pair can give a different result. Turn off this view to see both directions.")

fig_overlap = px.imshow(
    overlap_data,
    text_auto=fmt,
    aspect="auto",
    color_continuous_scale="Teal",
    labels={
        "x": "Second genre",
        "y": "First genre",
        "color": overlap_mode,
    },
    title="How frequently do genre labels occur together?",
)

fig_overlap.update_layout(height=570)

st.plotly_chart(fig_overlap, width="stretch")

st.caption(
    "For counts, each cell shows the number of unique "
    "games carrying both labels. For percentages, "
    "the denominator is the row genre, so the "
    "percentage matrix is not necessarily symmetric."
)

st.divider()

# ============================================================
# 8. COPYABLE STATISTICS
# ============================================================

st.subheader("4. Underlying Genre Statistics")

display_columns = [
    "genre",
    "release_year",
    "games",
    "zero_pct",
    "low_pct",
    "median_reviews",
    "zero_gap_pp",
    "low_gap_pp",
]

st.dataframe(
    visible_stats[display_columns].round(2),
    hide_index=True,
    width="stretch",
)

download_table(
    visible_stats,
    filename="steamscope_genre_lab.csv",
    key="genre_lab_statistics_download",
)

st.divider()

# ============================================================
# 9. LINKED GAME INSPECTOR
# ============================================================

st.subheader("5. Investigate Individual Games")

st.markdown(
    "Use the same year and genre selections to find "
    "the games behind the statistics."
)

inspector_a, inspector_b = st.columns(2)

with inspector_a:
    inspector_mode = st.radio(
        "Genre matching",
        ["ANY selected genre", "ALL selected genres"],
        key="genre_lab_inspector_mode",
    )

with inspector_b:
    focus_year = st.selectbox(
        "Focus release cohort",
        ["All selected years"] + [str(y) for y in years],
        key="genre_lab_focus_year",
    )

inspector_years = (
    years
    if focus_year == "All selected years"
    else [int(focus_year)]
)

inspector_games = filter_games(
    full,
    years=inspector_years,
    include_playtests=include_playtests,
    genres=selected_genres,
    genre_mode=(
        "all"
        if inspector_mode == "ALL selected genres"
        else "any"
    ),
)

st.caption(
    f"{len(inspector_games):,} unique games match "
    "the inspector's current selection."
)

show_inspector = st.checkbox(
    "Open searchable Game Inspector",
    value=False,
    key="genre_lab_show_inspector",
)

if show_inspector:
    render_game_inspector(
        games=inspector_games,
        key_prefix="genre_lab",
        enriched_games=load_enriched_games(),
        max_results=100,
    )

# ============================================================
# 10. METHODOLOGY
# ============================================================

with st.expander("Definitions and limitations"):
    st.markdown("""
    **Genre labels:** Non-exclusive labels from the
    original Steam dataset. A game may carry multiple labels.

    **Review counts:** Original dataset positive plus
    negative reviews, not Steam Reviews API totals.

    **Zero-review rate:** Percentage of games with
    zero recorded reviews.

    **Low-review rate:** Percentage with at most
    the selected number of reviews.

    **Market gap:** Genre rate minus the overall rate
    among all games in the same release cohort.

    **ECDF:** Percentage of games with at most X reviews.

    **Co-occurrence:** Number or conditional percentage
    of games carrying two genre labels.

    **Important limitations:** Release cohorts have
    different review accumulation times. The data
    shows descriptive associations, not causal
    relationships or direct Steam visibility measures.
    """)

st.caption(
    "SteamScope | Genre Research | Full original population"
)
