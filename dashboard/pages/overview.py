
"""
SteamScope — Market Overview

Research question:
How does the growth of Steam's release catalog relate
to the distribution of recorded reviews?

Data:
Full original Steam population.

Features:
- Global release-year filtering
- Optional Playtest inclusion
- Dynamic review threshold
- Release growth and low-review trends
- Interactive review-count ECDF
- Genre composition heatmap
- Downloadable statistics
- Individual Game Inspector
"""

import colorsys

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from core.data import load_full_games, load_enriched_games
from core.filters import filter_games
from core.exploration_years import get_available_exploration_years
from components.ui import page_intro, download_table
from components.game_details import render_game_inspector


# ============================================================
# 1. PAGE CONFIGURATION AND DATA
# ============================================================

page_intro(
    title="Market Overview",
    question=(
        "How have Steam releases grown, and how do review counts "
        "differ between release years?"
    ),
    source="Original Steam dataset — full population",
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
research_years = [year for year in years if 2021 <= year <= 2024]
if research_years:
    scope = st.radio("Market period", ["All selected cohorts", "Research years (2021–2024)"], horizontal=True, key="market_period_preset")
    if scope == "Research years (2021–2024)":
        years = research_years
        st.caption("Showing research years that are also included in the global cohort selection.")

# ============================================================
# 2. ANALYTICAL CONTROLS
# ============================================================

st.subheader("Explore the Market")

control_left, control_right = st.columns([1, 2])

with control_left:
    include_playtests = st.checkbox(
        "Include likely Playtests",
        value=False,
        key="market_include_playtests",
        help=(
            "Include records whose names contain "
            "the word Playtest. They are excluded "
            "from the primary research population."
        ),
    )

with control_right:
    review_threshold = st.select_slider(
        "Low-attention threshold (recorded reviews)",
        options=[0, 1, 5, 10, 25, 50, 100, 500, 1000],
        value=10,
        key="market_review_threshold",
        help=(
            "A game is counted as having few reviews "
            "when its recorded review total is less "
            "than or equal to this threshold."
        ),
    )

# Apply actual game-level filtering
games = filter_games(
    full,
    years=years,
    include_playtests=include_playtests,
)

if games.empty:
    st.warning("No games match the current selection.")
    st.stop()

reviews = games["source_reviews"]


# ============================================================
# 3. DYNAMIC MARKET METRICS
# ============================================================

total_games = len(games)

zero_review_pct = (
    100 * reviews.eq(0).mean()
)

low_review_pct = (
    100 * reviews.le(review_threshold).mean()
)

median_reviews = float(reviews.median())

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Games in selection",
    f"{total_games:,}",
)

c2.metric(
    "Zero recorded reviews",
    f"{zero_review_pct:.2f}%",
)

c3.metric(
    f"At most {review_threshold:,} reviews",
    f"{low_review_pct:.2f}%",
)

c4.metric(
    "Median recorded reviews",
    f"{median_reviews:,.1f}",
)

st.caption(
    f"Based on {total_games:,} games from "
    f"{min(years)}–{max(years)}. "
    + (
        "Likely Playtests included."
        if include_playtests
        else "Likely Playtests excluded."
    )
)

st.divider()


# ============================================================
# 4. COHORT-LEVEL STATISTICS
# ============================================================

annual = (
    games.groupby("release_year")
    .agg(
        games=("appID", "size"),
        zero_games=(
            "source_reviews",
            lambda x: int(x.eq(0).sum()),
        ),
        low_review_games=(
            "source_reviews",
            lambda x: int(
                x.le(review_threshold).sum()
            ),
        ),
        median_reviews=("source_reviews", "median"),
        p90_reviews=(
            "source_reviews",
            lambda x: float(x.quantile(0.90)),
        ),
        total_reviews=("source_reviews", "sum"),
    )
    .reset_index()
)

annual["zero_pct"] = (
    100 * annual["zero_games"] / annual["games"]
)

annual["low_review_pct"] = (
    100 * annual["low_review_games"] / annual["games"]
)

annual["Year"] = annual["release_year"].astype(int)

annual = annual.sort_values("Year").reset_index(drop=True)


# ============================================================
# 5. ANNUAL RELEASES AND LOW-REVIEW TRENDS
# ============================================================

st.subheader("1. Catalog Growth and Review Accumulation")

st.markdown(
    "Compare how many games were released each year "
    "and what proportion of those games accumulated "
    "few recorded reviews."
)

left, right = st.columns(2)

with left:

    fig_releases = go.Figure()

    fig_releases.add_trace(
        go.Bar(
            x=annual["Year"].astype(str),
            y=annual["games"],
            text=annual["games"] if len(annual) <= 12 else None,
            texttemplate="%{text:,}",
            textposition="outside",
            marker_color="#58A6D9",
            name="Releases",
            hovertemplate=(
                "Release year: %{x}<br>"
                "Games: %{y:,}<extra></extra>"
            ),
        )
    )

    fig_releases.update_layout(
        title="How many games were released?",
        xaxis_title="Release year",
        yaxis_title="Number of games",
        yaxis=dict(rangemode="tozero"),
        height=390,
        margin=dict(t=60, b=40),
    )

    st.plotly_chart(
        fig_releases,
        use_container_width=True,
    )

with right:

    fig_low = go.Figure()

    fig_low.add_trace(
        go.Scatter(
            x=annual["Year"].astype(str),
            y=annual["zero_pct"],
            name="Zero reviews",
            mode="lines+markers",
            line=dict(color="#E58C62", width=3),
            marker=dict(size=9),
            hovertemplate=(
                "Year: %{x}<br>"
                "Zero reviews: %{y:.2f}%"
                "<extra></extra>"
            ),
        )
    )

    if review_threshold > 0:
        fig_low.add_trace(
            go.Scatter(
                x=annual["Year"].astype(str),
                y=annual["low_review_pct"],
                name=f"At most {review_threshold:,} reviews",
                mode="lines+markers",
                line=dict(color="#25B8A5", width=3),
                marker=dict(size=9),
                hovertemplate=(
                    "Year: %{x}<br>"
                    "Low-review games: %{y:.2f}%"
                    "<extra></extra>"
                ),
            )
        )

    fig_low.update_layout(
        title="How common are low-review games?",
        xaxis_title="Release year",
        yaxis_title="Share of games (%)",
        yaxis=dict(range=[0, 100]),
        legend=dict(orientation="h", y=-0.22),
        height=390,
        margin=dict(t=60, b=65),
    )

    combined_tab, panels_tab = st.tabs(["Combined trends", "Separate trends"])
    with combined_tab:
        st.plotly_chart(fig_low, use_container_width=True)
    with panels_tab:
        labels = ["Zero reviews"] + ([f"At most {review_threshold:,} reviews"] if review_threshold > 0 else [])
        columns = ["zero_pct"] + (["low_review_pct"] if review_threshold > 0 else [])
        panels = make_subplots(rows=len(labels), cols=1, shared_xaxes=True, subplot_titles=labels)
        for row, (label, col, color) in enumerate(zip(labels, columns, ["#E58C62", "#25B8A5"]), start=1):
            panels.add_trace(go.Scatter(x=annual["Year"], y=annual[col], mode="lines+markers", name=label, line=dict(color=color), customdata=annual["games"], hovertemplate="Year: %{x}<br>Share: %{y:.2f}%<br>Cohort games: %{customdata:,}<extra></extra>"), row=row, col=1)
            panels.update_yaxes(range=[0, 100], title_text="%", row=row, col=1)
        panels.update_layout(height=390, showlegend=False, title="Review rates by release cohort")
        st.plotly_chart(panels, width="stretch")

st.info(
    "Review totals are cumulative snapshots. "
    "Older release cohorts have had more time "
    "to accumulate reviews, so differences "
    "do not establish that catalog growth "
    "caused attention to decline. The 2025 cohort has a documented "
    "review-data discontinuity, and 2026 values require caution."
)

st.divider()


# ============================================================
# 6. INTERACTIVE REVIEW DISTRIBUTION (ECDF)
# ============================================================

st.subheader("2. Review Distribution Explorer")

st.markdown(
    "The empirical cumulative distribution function "
    "(ECDF) shows the percentage of games with **at most "
    "a given number of recorded reviews**."
)

st.markdown(
    "The horizontal axis uses a log(1 + reviews) scale "
    "so zero-review games and heavily reviewed games "
    "can appear in the same chart."
)

default_comparison = [year for year in years if 2021 <= year <= 2024]
if not default_comparison:
    default_comparison = years[-2:]

compare_years = st.multiselect(
    "Overlay release cohorts",
    options=years,
    default=default_comparison,
    key="market_compare_years",
)

fig_ecdf = go.Figure()

colors = {
    2021: "#58A6D9",
    2022: "#25B8A5",
    2023: "#E5B65C",
    2024: "#E58C62",
}

available_years = sorted(int(year) for year in get_available_exploration_years())
used_colors = set(colors.values())
for year in available_years:
    if year in colors:
        continue
    hue = ((year - 1997) * 0.61803398875) % 1
    while True:
        rgb = colorsys.hsv_to_rgb(hue, 0.68, 0.95)
        color = "#{:02X}{:02X}{:02X}".format(*(round(channel * 255) for channel in rgb))
        if color not in used_colors:
            colors[year] = color
            used_colors.add(color)
            break
        hue = (hue + 0.01) % 1

for year in compare_years:

    cohort = games.loc[
        games["release_year"].eq(year),
        "source_reviews",
    ]

    # Compress repeated review counts into unique
    # x-coordinates, retaining the exact ECDF.
    counts = cohort.value_counts().sort_index()

    cumulative_count = counts.cumsum()

    cumulative_pct = (
        100 * cumulative_count / len(cohort)
    )

    review_values = counts.index.to_numpy(dtype=float)

    log_review_values = np.log10(
        1 + review_values
    )

    hover_data = np.column_stack([
        review_values,
        cumulative_count.to_numpy(),
    ])

    fig_ecdf.add_trace(
        go.Scatter(
            x=log_review_values,
            y=cumulative_pct,
            customdata=hover_data,
            name=str(year),
            mode="lines+markers" if len(review_values) == 1 else "lines",
            marker=dict(size=8),
            line=dict(
                color=colors[year],
                width=3,
                shape="hv",
            ),
            hovertemplate=(
                f"<b>{year}</b><br>"
                "Reviews ≤ %{customdata[0]:,.0f}<br>"
                "Games: %{customdata[1]:,.0f}<br>"
                "Cumulative share: %{y:.2f}%"
                "<extra></extra>"
            ),
        )
    )

# Show the selected low-review threshold
fig_ecdf.add_vline(
    x=np.log10(1 + review_threshold),
    line_dash="dot",
    line_color="#CCCCCC",
    line_width=2,
)

max_reviews = float(games["source_reviews"].max())

tick_counts = [
    0, 1, 10, 100, 1000,
    10000, 100000, 1000000, 10000000,
]

tick_counts = [
    x for x in tick_counts
    if x <= max_reviews or x in [0, 1, 10]
]

fig_ecdf.update_layout(
    title="What proportion of games receive few reviews?",
    xaxis_title="Recorded reviews (logarithmic display)",
    yaxis_title="Cumulative share of games (%)",
    yaxis=dict(range=[0, 101]),
    xaxis=dict(
        tickmode="array",
        tickvals=[np.log10(1 + x) for x in tick_counts],
        ticktext=[f"{x:,}" for x in tick_counts],
    ),
    hovermode="closest",
    height=530,
    legend_title="Release cohort",
)

if compare_years:
    st.plotly_chart(
        fig_ecdf,
        use_container_width=True,
    )
else:
    st.info("Choose at least one cohort to display its ECDF.")

st.caption(
    "The dotted line marks the selected review threshold. "
    "The ECDF uses individual games from the original dataset, "
    "not sample-based estimates."
)

st.divider()



# ============================================================
# 7. GENRE COMPOSITION HEATMAP — CORRECTED
# ============================================================

st.subheader("3. How Is Steam's Genre Mix Changing?")

st.markdown(
    "Explore the percentage of releases carrying each "
    "major genre label within each selected cohort."
)

major_genres = [
    "Action",
    "Adventure",
    "Casual",
    "Simulation",
    "Strategy",
    "RPG",
    "Sports",
    "Racing",
]

# ------------------------------------------------------------
# 1. Convert genre lists into individual rows
# ------------------------------------------------------------

genre_records = (
    games[
        ["appID", "release_year", "genre_list"]
    ]
    .explode("genre_list", ignore_index=True)
    .rename(columns={"genre_list": "genre"})
)

# Retain only the eight selected gameplay genres.
# Each game can contribute once to each genre.
genre_records = (
    genre_records.loc[
        genre_records["genre"].isin(major_genres),
        ["appID", "release_year", "genre"]
    ]
    .drop_duplicates(
        subset=["appID", "release_year", "genre"]
    )
    .reset_index(drop=True)
)

# ------------------------------------------------------------
# 2. Count games per genre and release year
# ------------------------------------------------------------

# Groupby is more robust here than pd.crosstab because
# it does not depend on aligning duplicate index labels.

genre_counts = (
    genre_records
    .groupby(["genre", "release_year"])
    .size()
    .unstack("release_year", fill_value=0)
    .reindex(
        index=major_genres,
        columns=years,
        fill_value=0,
    )
)

# ------------------------------------------------------------
# 3. Calculate genre shares within each release cohort
# ------------------------------------------------------------


# ------------------------------------------------------------
# 3. Calculate genre shares — robust version
# ------------------------------------------------------------

# Ensure each column corresponds to the selected years
# in exactly the same order.
genre_counts = genre_counts.reindex(
    index=major_genres,
    columns=years,
    fill_value=0,
)

# Convert yearly population totals to a plain NumPy array.
# This avoids Pandas index-alignment issues with nullable
# integer indexes.
cohort_totals = (
    annual
    .set_index("Year")["games"]
    .reindex(years)
    .to_numpy(dtype=float)
)

# Validate denominators
if not np.isfinite(cohort_totals).all():
    raise ValueError("Missing annual cohort totals.")

if (cohort_totals <= 0).any():
    raise ValueError("Cohort totals must be positive.")

# Divide each genre count by the corresponding yearly total.
# Each column is divided by its own year's game count.
share_values = (
    genre_counts.to_numpy(dtype=float)
    / cohort_totals[np.newaxis, :]
) * 100.0

# Reconstruct the DataFrame with explicit labels.
genre_shares = pd.DataFrame(
    share_values,
    index=genre_counts.index,
    columns=genre_counts.columns,
)

# Validate percentages
assert np.isfinite(genre_shares.to_numpy()).all()
assert (
    (genre_shares.to_numpy() >= 0)
    & (genre_shares.to_numpy() <= 100)
).all()

# Compare against our validated 2024 genre counts.
if 2024 in years and not include_playtests:
    expected_2024 = {
        "Action": 7009,
        "Adventure": 7240,
        "Casual": 8344,
        "Simulation": 4002,
        "Strategy": 3606,
        "RPG": 3586,
        "Sports": 683,
        "Racing": 647,
    }

    for genre, expected in expected_2024.items():
        actual = int(genre_counts.loc[genre, 2024])

        assert actual == expected, (
            f"2024 {genre}: expected {expected}, "
            f"got {actual}"
        )


# ------------------------------------------------------------
# 4. Interactive metric selection
# ------------------------------------------------------------

genre_metric = st.radio(
    "Genre composition metric",
    options=[
        "Share of releases (%)",
        "Number of releases",
    ],
    horizontal=True,
    key="market_genre_metric",
)

if genre_metric == "Share of releases (%)":
    heatmap_data = genre_shares
    color_label = "Share of releases (%)"
    chart_title = "Which genres account for more releases?"
    text_format = ".1f"
else:
    heatmap_data = genre_counts
    color_label = "Number of releases"
    chart_title = "How many games carry each genre label?"
    text_format = ".0f"

# ------------------------------------------------------------
# 5. Create heatmap
# ------------------------------------------------------------

fig_genres = px.imshow(
    heatmap_data,
    text_auto=text_format if len(heatmap_data.columns) <= 8 else False,
    aspect="auto",
    color_continuous_scale="Blues",
    labels={
        "x": "Release year",
        "y": "Genre",
        "color": color_label,
    },
    title=chart_title,
)

cohort_sizes = annual.set_index("Year")["games"].reindex(heatmap_data.columns)
fig_genres.update_traces(customdata=np.stack([genre_counts.reindex(index=heatmap_data.index, columns=heatmap_data.columns).to_numpy(), np.tile(cohort_sizes.to_numpy(), (len(heatmap_data), 1))], axis=-1), hovertemplate="Genre: %{y}<br>Year: %{x}<br>Value: %{z:.1f}<br>Games with genre: %{customdata[0]:,.0f}<br>Games in cohort: %{customdata[1]:,.0f}<extra></extra>")
if genre_metric == "Share of releases (%)":
    fig_genres.update_coloraxes(cmin=0, cmax=100)
fig_genres.update_layout(
    height=480,
    xaxis_title="Release year",
    yaxis_title="Steam genre",
    coloraxis_colorbar=dict(
        title=color_label
    ),
)

st.plotly_chart(
    fig_genres,
    width="stretch",
)
trend_genre = st.selectbox("Inspect a genre over time", options=heatmap_data.index.tolist(), key="market_genre_trend")
trend_data = pd.DataFrame({"Year": heatmap_data.columns, "Value": heatmap_data.loc[trend_genre].to_numpy(), "Games with label": genre_counts.loc[trend_genre].to_numpy()})
trend_data = trend_data.set_index("Year").reindex(range(int(trend_data["Year"].min()), int(trend_data["Year"].max()) + 1)).rename_axis("Year").reset_index()
trend_figure = px.line(trend_data, x="Year", y="Value", markers=True, custom_data=["Games with label"], title=f"{trend_genre}: {genre_metric}")
trend_figure.update_traces(hovertemplate="Year: %{x}<br>Value: %{y:.1f}<br>Games with label: %{customdata[0]:,}<extra></extra>")
trend_figure.update_yaxes(title=color_label)
st.plotly_chart(trend_figure, width="stretch")

# ------------------------------------------------------------
# 6. Display underlying data
# ------------------------------------------------------------

with st.expander("View genre composition data"):

    st.markdown("**Number of games per genre**")
    st.dataframe(
        genre_counts,
        width="stretch",
    )

    st.markdown("**Share of releases (%)**")
    st.dataframe(
        genre_shares.round(2),
        width="stretch",
    )

# ------------------------------------------------------------
# 7. Methodological explanation
# ------------------------------------------------------------

st.caption(
    "Steam genre labels overlap: a game can belong "
    "to several genres. Therefore, genre shares do not "
    "add up to 100%. The percentage is calculated as "
    "the number of games carrying a genre label divided "
    "by the total games in the selected release cohort."
)

st.divider()


# ============================================================
# 8. COPYABLE COHORT DATA
# ============================================================

st.subheader("4. Explore the Calculated Statistics")

summary = annual[
    [
        "Year",
        "games",
        "zero_games",
        "zero_pct",
        "low_review_games",
        "low_review_pct",
        "median_reviews",
        "p90_reviews",
        "total_reviews",
    ]
].copy()

summary.columns = [
    "Year",
    "Games",
    "Zero-review games",
    "Zero-review rate (%)",
    f"Games with ≤{review_threshold:,} reviews",
    f"At most {review_threshold:,} reviews (%)",
    "Median reviews",
    "90th percentile reviews",
    "Total recorded reviews",
]

st.dataframe(
    summary.round(2),
    hide_index=True,
    use_container_width=True,
)

download_table(
    data=summary,
    filename="steamscope_market_pulse.csv",
    key="market_pulse_download",
)

st.divider()


# ============================================================
# 9. INDIVIDUAL GAME EXPLORATION
# ============================================================

st.subheader("5. Investigate Individual Games")

st.markdown(
    "Aggregated trends don't tell us which individual "
    "games produced them. Open the Game Inspector "
    "to search, select, and investigate specific titles."
)

show_inspector = st.checkbox(
    "Open Game Inspector",
    value=False,
    key="market_show_game_inspector",
)

if show_inspector:
    render_game_inspector(
        games=games,
        key_prefix="market_pulse",
        enriched_games=load_enriched_games(),
        max_results=100,
    )


# ============================================================
# 10. METHODOLOGY AND LIMITATIONS
# ============================================================

with st.expander("Data definitions and limitations"):

    st.markdown("""
    **Release cohort:** Games grouped by the release year
    recorded in the original Steam dataset.

    **Recorded reviews:** The sum of positive and negative
    reviews in the original dataset.

    **Zero reviews:** A recorded total of zero. This does
    not necessarily imply zero players or zero sales.

    **Likely Playtests:** Identified through the word
    "Playtest" in the game title. This is a heuristic,
    not a verified Steam product-type classification.

    **Review accumulation:** Older games have had more
    time to receive reviews than newer games.

    **Source quality:** Some original records may have
    missing review-count components that were filled
    with zero during preparation.

    **Interpretation:** Associations shown here are
    descriptive. They do not establish that increased
    competition caused lower attention.
    """)

st.caption(
    "SteamScope | Market Overview | Full original population"
)
