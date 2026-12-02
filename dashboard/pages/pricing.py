
"""
SteamScope — Price & Reviews Lab

Research questions:
1. How is current price associated with API review activity?
2. Do games attracting more reviews also receive better ratings?

Source:
    Enriched 15,000-game Steam sample.

IMPORTANT:
    Price is a Store API snapshot.
    API reviews and original source reviews are distinct.
    Post-stratification weights are used where appropriate.
"""

import hashlib

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core.data import load_enriched_games
from core.filters import filter_enriched_games
from core.metrics import weighted_median, weighted_percentage
from components.ui import page_intro, download_table
from components.game_details import (
    render_game_inspector,
    format_genres,
)


PRICE_BANDS = [
    "Free",
    "$0.01–4.99",
    "$5–9.99",
    "$10–19.99",
    "$20+",
]

YEAR_COLORS = {
    2021: "#58A6D9",
    2022: "#25B8A5",
    2023: "#E5B65C",
    2024: "#E58C62",
}


def assign_price_bands(frame):
    """Assign mutually exclusive current-price categories."""

    result = frame.copy()
    price = result["current_price_usd"]

    conditions = [
        price.eq(0),
        price.gt(0) & price.lt(5),
        price.ge(5) & price.lt(10),
        price.ge(10) & price.lt(20),
        price.ge(20),
    ]

    result["price_band"] = pd.Categorical(
        np.select(
            conditions,
            PRICE_BANDS,
            default="Unknown",
        ),
        categories=PRICE_BANDS,
        ordered=True,
    )

    return result


def build_price_summary(frame, rating_threshold):
    """Build weighted statistics for each available price band."""

    rows = []

    for band in PRICE_BANDS:

        group = frame.loc[
            frame["price_band"].eq(band)
        ]

        if group.empty:
            continue

        reviewed = group["api_reviews"].gt(0)

        eligible_ratings = group.loc[
            group["api_rating_count"].ge(rating_threshold)
            & group["api_positive_pct"].notna()
        ]

        median_positive = weighted_median(
            eligible_ratings["api_positive_pct"],
            eligible_ratings["sample_weight"],
        )

        rows.append({
            "Price band": band,
            "Games": len(group),
            "Games with API reviews": int(reviewed.sum()),
            "Games meeting rating threshold":
                len(eligible_ratings),
            "Weighted review presence (%)":
                weighted_percentage(
                    reviewed.astype(int),
                    group["sample_weight"],
                ),
            "Weighted median positivity (%)":
                median_positive,
        })

    result = pd.DataFrame(rows)

    if not result.empty:
        result["Price band"] = pd.Categorical(
            result["Price band"],
            categories=PRICE_BANDS,
            ordered=True,
        )
        result = result.sort_values("Price band")

    return result.reset_index(drop=True)


# ============================================================
# 1. PAGE INTRODUCTION
# ============================================================

page_intro(
    title="Price & Reviews",
    question=(
        "How do review counts and positive ratings vary "
        "across game prices?"
    ),
    source="Enriched Steam sample — Store and Reviews APIs",
    scope="Selected release cohorts, primarily 2021–2024",
)

years = sorted(
    int(y)
    for y in st.session_state.get("selected_years", [])
)

if not years:
    st.warning("Select at least one release cohort.")
    st.stop()

enriched = load_enriched_games()

st.info(
    "This page uses the enriched sample, not the full "
    "Steam population. Weighted statistics help account "
    "for the original sampling design, but API availability "
    "and missing blockbuster games still limit inference."
)


# ============================================================
# 2. INTERACTIVE FILTERS
# ============================================================

st.subheader("Explore Pricing and Reception")

all_genres = [
    "Action", "Adventure", "Casual", "Simulation",
    "Strategy", "RPG", "Sports", "Racing",
]

filter_a, filter_b = st.columns([3, 1])

with filter_a:
    selected_genres = st.multiselect(
        "Filter by genre (empty means all genres)",
        options=all_genres,
        default=[],
        key="price_genres",
    )

with filter_b:
    include_playtests = st.checkbox(
        "Include likely Playtests",
        value=False,
        key="price_playtests",
    )

valid_prices = pd.to_numeric(
    enriched["current_price_usd"],
    errors="coerce",
)

default_max_price = float(
    np.ceil(valid_prices.max())
)

p1, p2, p3 = st.columns(3)

with p1:
    minimum_price = st.number_input(
        "Minimum current price ($)",
        min_value=0.0,
        value=0.0,
        step=1.0,
        key="price_minimum",
    )

with p2:
    maximum_price = st.number_input(
        "Maximum current price ($)",
        min_value=0.0,
        value=default_max_price,
        step=5.0,
        key="price_maximum",
    )

with p3:
    rating_threshold = st.select_slider(
        "Minimum reviews for rating analysis",
        options=[1, 5, 10, 20, 50, 100],
        value=10,
        key="price_rating_threshold",
    )

if minimum_price > maximum_price:
    st.warning("Minimum price cannot exceed maximum price.")
    st.stop()

selected_bands = st.multiselect(
    "Price categories",
    options=PRICE_BANDS,
    default=PRICE_BANDS,
    key="price_selected_bands",
)

if not selected_bands:
    st.info("Select at least one price category.")
    st.stop()


# ============================================================
# 3. FILTER REAL ENRICHED GAME RECORDS
# ============================================================

games = filter_enriched_games(
    enriched,
    years=years,
    include_playtests=include_playtests,
    genres=selected_genres if selected_genres else None,
    price_min=minimum_price,
    price_max=maximum_price,
    require_valid_api=True,
)

games = games.loc[
    games["current_price_usd"].notna()
    & games["sample_weight"].gt(0)
].copy()

for column in [
    "current_price_usd",
    "api_reviews",
    "api_rating_count",
    "api_positive_pct",
    "sample_weight",
]:
    games[column] = pd.to_numeric(
        games[column],
        errors="coerce",
    )

games = assign_price_bands(games)

games = games.loc[
    games["price_band"].isin(selected_bands)
].reset_index(drop=True)

if games.empty:
    st.warning("No games match the selected filters.")
    st.stop()

# Verify the analytical baseline when all defaults are used.
default_scope = (
    years == [2021, 2022, 2023, 2024]
    and not include_playtests
    and not selected_genres
    and minimum_price == 0
    and maximum_price == default_max_price
    and len(selected_bands) == len(PRICE_BANDS)
)

if default_scope and len(games) != 10899:
    st.warning(
        f"Baseline discrepancy: {len(games):,} games found; "
        "the validated Notebook 06 result contained 10,899. "
        "Check price and API filters before interpreting results."
    )


# ============================================================
# 4. DYNAMIC KPI CARDS
# ============================================================

reviewed_pct = weighted_percentage(
    games["api_reviews"].gt(0).astype(int),
    games["sample_weight"],
)

rating_games = games.loc[
    games["api_rating_count"].ge(rating_threshold)
    & games["api_positive_pct"].notna()
]

median_positive = weighted_median(
    rating_games["api_positive_pct"],
    rating_games["sample_weight"],
)

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Games in analysis",
    f"{len(games):,}",
)

c2.metric(
    "Weighted review presence",
    f"{reviewed_pct:.2f}%",
)

c3.metric(
    f"Games with {rating_threshold}+ ratings",
    f"{len(rating_games):,}",
)

c4.metric(
    "Weighted median positivity",
    (
        f"{median_positive:.2f}%"
        if np.isfinite(median_positive)
        else "N/A"
    ),
)

st.caption(
    "Only games with valid Reviews API results and known "
    "current prices are included. Rating positivity is "
    "calculated only among games meeting the review threshold."
)

st.divider()


# ============================================================
# 5. PRICE VS REVIEW SCATTERPLOT
# ============================================================

st.subheader("1. Price Versus Review Activity")

st.markdown(
    "Each point is one enriched game. The vertical axis "
    "shows API review counts on a log(1 + reviews) scale. "
    "Select points with a click, box, or lasso to investigate "
    "them in the linked views below."
)

fig_scatter = go.Figure()
extra_years = [year for year in years if year not in YEAR_COLORS]
cohort_colors = dict(YEAR_COLORS)
cohort_colors.update({year: px.colors.qualitative.Alphabet[index % len(px.colors.qualitative.Alphabet)] for index, year in enumerate(extra_years)})

for year in years:

    group = games.loc[
        games["release_year"].eq(year)
    ].copy()

    if group.empty:
        continue

    group["rating_label"] = group[
        "api_positive_pct"
    ].apply(
        lambda value: (
            f"{value:.1f}%"
            if pd.notna(value)
            else "Unavailable"
        )
    )

    custom = group[
        ["appID", "name", "rating_label", "api_reviews"]
    ].astype(str).to_numpy()

    fig_scatter.add_trace(
        go.Scattergl(
            x=group["current_price_usd"],
            y=np.log10(1 + group["api_reviews"]),
            customdata=custom,
            mode="markers",
            name=str(year),
            marker=dict(
                color=cohort_colors[year],
                size=6,
                opacity=0.55,
            ),
            selected=dict(
                marker=dict(opacity=0.95, size=9)
            ),
            unselected=dict(
                marker=dict(opacity=0.15)
            ),
            hovertemplate=(
                "<b>%{customdata[1]}</b><br>"
                "Year: " + str(year) + "<br>"
                "Current price: $%{x:.2f}<br>"
                "Positive reviews: %{customdata[2]}<br>"
                "API reviews: %{customdata[3]}"
                "<extra></extra>"
            ),
        )
    )

review_ticks = [
    0, 1, 10, 100, 1000,
    10000, 100000, 1000000,
]

fig_scatter.update_layout(
    title="Which games attract more reviews at different prices?",
    xaxis_title="Current recorded price ($)",
    yaxis_title="API reviews (logarithmic display)",
    yaxis=dict(
        tickmode="array",
        tickvals=[
            np.log10(1 + n)
            for n in review_ticks
        ],
        ticktext=[
            f"{n:,}" for n in review_ticks
        ],
    ),
    height=580,
    dragmode="lasso",
    legend_title="Release year",
    hovermode="closest",
)

# A new dataset selection gets a new chart key.
# This avoids mapping an old point selection onto new games.
signature = hashlib.sha256(
    "|".join(sorted(games["appID"].astype(str)))
    .encode("utf-8")
).hexdigest()[:12]

if "price_selection_version" not in st.session_state:
    st.session_state["price_selection_version"] = 0

if st.button("Clear scatterplot selection"):
    st.session_state["price_selection_version"] += 1

chart_key = (
    f"price_scatter_{signature}_"
    f"{st.session_state['price_selection_version']}"
)

scatter_tab, density_tab, box_tab = st.tabs(["Price scatterplot", "Price and review density", "Review distribution by price"])
with scatter_tab:
    event = st.plotly_chart(
        fig_scatter,
        width="stretch",
        key=chart_key,
        on_select="rerun",
        selection_mode=("points", "box", "lasso"),
    )
with density_tab:
    density_data = games.loc[games["api_reviews"].notna() & games["api_reviews"].ge(0)].copy()
    if density_data.empty:
        st.info("No valid API review counts are available for these filters.")
    else:
        density_data["log_reviews"] = np.log10(1 + density_data["api_reviews"])
        density = px.density_heatmap(density_data, x="current_price_usd", y="log_reviews", nbinsx=45, nbinsy=35, color_continuous_scale="Blues", title="Where are games concentrated by price and reviews?")
        density.update_yaxes(title="API reviews (logarithmic display)", tickmode="array", tickvals=[np.log10(1 + n) for n in review_ticks], ticktext=[f"{n:,}" for n in review_ticks])
        density.update_xaxes(title="Current recorded price ($)")
        density.update_layout(coloraxis_colorbar_title="Games", height=500)
        st.plotly_chart(density, width="stretch")
        st.caption(f"Unweighted density of {len(density_data):,} sample games. Use Price scatterplot to select titles. Association does not establish cause.")
with box_tab:
    box_data = games.loc[games["api_reviews"].notna() & games["api_reviews"].ge(0)].copy()
    if box_data.empty:
        st.info("No valid API review counts are available for these filters.")
    else:
        fig_box = go.Figure()
        for band in PRICE_BANDS:
            values = box_data.loc[box_data["price_band"].eq(band), "api_reviews"].dropna().to_numpy(dtype=float)
            if not len(values):
                continue
            q1, median, q3 = np.percentile(values, [25, 50, 75])
            iqr = q3 - q1
            inside = values[(values >= q1 - 1.5 * iqr) & (values <= q3 + 1.5 * iqr)]
            low, high = float(inside.min()), float(inside.max())
            fig_box.add_trace(go.Box(
                name=band, q1=[np.log10(1 + q1)], median=[np.log10(1 + median)],
                q3=[np.log10(1 + q3)], lowerfence=[np.log10(1 + low)],
                upperfence=[np.log10(1 + high)], boxpoints=False,
                hovertext=[f"{band}<br>Games: {len(values):,}<br>Lower whisker: {low:,.0f}<br>Q1: {q1:,.1f}<br>Median: {median:,.1f}<br>Q3: {q3:,.1f}<br>Upper whisker: {high:,.0f} reviews"],
                hoverinfo="text", marker_color="#58A6D9",
            ))
        fig_box.update_yaxes(title="API reviews (logarithmic display)", tickmode="array", tickvals=[np.log10(1 + n) for n in review_ticks], ticktext=[f"{n:,}" for n in review_ticks])
        fig_box.update_layout(showlegend=False, height=480, title="How do recorded review counts vary within each price band?")
        box_view, distribution_view = st.tabs(["Box plot", "Distribution by price"])
        with box_view:
            st.plotly_chart(fig_box, width="stretch")
        with distribution_view:
            distribution_data = box_data.copy()
            distribution_data["log_reviews"] = np.log10(1 + distribution_data["api_reviews"])
            distribution_fig = px.violin(distribution_data, x="price_band", y="log_reviews", color="price_band", category_orders={"price_band": PRICE_BANDS}, custom_data=["api_reviews"], points=False, title="Distribution of API reviews by price band")
            distribution_fig.update_yaxes(title="API reviews (logarithmic display)", tickmode="array", tickvals=[np.log10(1 + n) for n in review_ticks], ticktext=[f"{n:,}" for n in review_ticks])
            distribution_fig.update_layout(showlegend=False, height=480)
            st.plotly_chart(distribution_fig, width="stretch")
            st.caption("Unweighted sample; violin shapes summarize density on the log10(1 + reviews) display scale, so widths are not comparable to raw-count densities. Group sizes are shown below.")
        counts = box_data.groupby("price_band", observed=True).size()
        st.caption("Unweighted sample before scatterplot selection. Quartiles and 1.5 × IQR whiskers are calculated from original review counts, then displayed on a log10(1 + reviews) scale. Outliers are not shown. " + " · ".join(f"{band}: {count:,} games" for band, count in counts.items()))


selected_points = event.selection.points

selected_ids = {
    str(point["customdata"][0])
    for point in selected_points
    if point.get("customdata")
}

if selected_ids:
    focus_games = games.loc[
        games["appID"].astype(str).isin(selected_ids)
    ].copy()

    st.success(
        f"{len(focus_games):,} games selected from the chart. "
        "The distribution and table below now show "
        "only those games."
    )
else:
    focus_games = games.copy()
    st.caption(
        "No points selected. Linked views currently "
        "show all games matching the page filters."
    )

st.caption(
    "Selection is descriptive. A visually selected cluster "
    "is not a statistically representative sample."
)

st.divider()


# ============================================================
# 6. WEIGHTED PRICE-BAND COMPARISONS
# ============================================================

st.subheader("2. Price Bands: Attention Versus Reception")

st.markdown(
    "Compare the weighted share of games receiving "
    "at least one API review with the weighted median "
    "positivity among games meeting the rating threshold."
)

price_summary = build_price_summary(
    games,
    rating_threshold,
)

left, right = st.columns(2)

with left:
    fig_presence = px.bar(
        price_summary,
        x="Price band",
        y="Weighted review presence (%)",
        text_auto=".1f",
        title="Which price bands receive recorded reviews?",
        color_discrete_sequence=["#58A6D9"],
    )

    fig_presence.update_yaxes(range=[0, 105])
    fig_presence.update_layout(height=410)

    st.plotly_chart(fig_presence, width="stretch")

with right:
    fig_positive = px.bar(
        price_summary,
        x="Price band",
        y="Weighted median positivity (%)",
        text_auto=".1f",
        title="Which price bands are rated more positively?",
        color_discrete_sequence=["#25B8A5"],
    )

    fig_positive.update_yaxes(range=[0, 105])
    fig_positive.update_layout(height=410)

    bars_tab, dots_tab = st.tabs(["Bars", "Median dot plot"])
    with bars_tab:
        st.plotly_chart(fig_positive, width="stretch")
    with dots_tab:
        dots = px.scatter(price_summary, x="Weighted median positivity (%)", y="Price band", size="Games meeting rating threshold", hover_data=["Games meeting rating threshold", "Games"], title="Weighted median positivity by price band")
        dots.update_xaxes(range=[0, 100], title="Weighted median positive reviews (%)")
        dots.update_layout(height=410)
        st.plotly_chart(dots, width="stretch")
        st.caption(f"Weighted sample estimates; only games with at least {rating_threshold} API reviews and a valid rating are eligible. Dot sizes show eligible sample counts.")

st.dataframe(
    price_summary.round(2),
    hide_index=True,
    width="stretch",
)

download_table(
    price_summary,
    filename="steamscope_price_band_summary.csv",
    key="price_summary_download",
)

st.caption(
    "Both figures are calculated from the current filtered "
    "analytical sample using original post-stratification "
    "weights. Missing API results and prices can create "
    "additional selection bias."
)

st.divider()


# ============================================================
# 7. LINKED RECEPTION DISTRIBUTION
# ============================================================

st.subheader("3. Reception of the Selected Games")

st.markdown(
    "Investigate how player positivity is distributed "
    "among the games currently selected in the scatterplot."
)

eligible = focus_games.loc[
    focus_games["api_rating_count"].ge(rating_threshold)
    & focus_games["api_positive_pct"].notna()
].copy()

if eligible.empty:
    st.info(
        "No games in this selection meet the minimum "
        "review threshold for rating analysis."
    )
else:
    labels = [
        "0–20%", "20–40%", "40–60%",
        "60–80%", "80–100%",
    ]

    eligible["rating_band"] = pd.cut(
        eligible["api_positive_pct"],
        bins=[-0.001, 20, 40, 60, 80, 100],
        labels=labels,
        include_lowest=True,
    )

    weighted_distribution = (
        eligible
        .groupby("rating_band", observed=False)[
            "sample_weight"
        ]
        .sum()
        .reindex(labels, fill_value=0)
    )

    distribution = pd.DataFrame({
        "Positivity range": labels,
        "Weighted share (%)": (
            100 * weighted_distribution.to_numpy()
            / weighted_distribution.sum()
        ),
    })

    fig_distribution = px.bar(
        distribution,
        x="Positivity range",
        y="Weighted share (%)",
        text_auto=".1f",
        color_discrete_sequence=["#E58C62"],
        title="How are positive-review percentages distributed?",
    )

    fig_distribution.update_layout(height=400)
    fig_distribution.update_yaxes(range=[0, 105])

    st.plotly_chart(
        fig_distribution,
        width="stretch",
    )

    st.caption(
        f"Distribution includes {len(eligible):,} games "
        f"with at least {rating_threshold} API ratings. "
        "Percentages are weighted within the current "
        "selection."
    )

st.divider()


# ============================================================
# 8. LINKED GAME TABLE AND INSPECTOR
# ============================================================

st.subheader("4. Investigate Individual Games")

st.markdown(
    "Examine the games behind the selected price and "
    "review patterns. Source and API review counts "
    "are displayed separately."
)

display_games = focus_games[
    [
        "appID",
        "name",
        "release_year",
        "current_price_usd",
        "api_reviews",
        "api_positive_pct",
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
    "current_price_usd": "Current price ($)",
    "api_reviews": "API reviews",
    "api_positive_pct": "Positive (%)",
    "source_reviews": "Original source reviews",
    "genre_list": "Genres",
})

display_games = display_games.sort_values(
    "API reviews",
    ascending=False,
)

st.caption(
    f"{len(display_games):,} games in the current view. "
    "Displaying the first 150 below; the CSV export "
    "contains all matching records."
)

st.dataframe(
    display_games.head(150),
    hide_index=True,
    width="stretch",
    height=420,
)

download_table(
    display_games,
    filename="steamscope_price_selected_games.csv",
    key="price_games_download",
)

show_inspector = st.checkbox(
    "Open Game Inspector",
    value=False,
    key="price_show_inspector",
)

if show_inspector:
    render_game_inspector(
        games=focus_games,
        key_prefix="price_lab",
        enriched_games=enriched,
        max_results=100,
    )


# ============================================================
# 9. RESEARCH LIMITATIONS
# ============================================================

with st.expander("Definitions and methodological limitations"):

    st.markdown("""
    **Current price:** The Store API price recorded during
    enrichment. It may differ from launch price, previous
    prices, and actual transaction prices.

    **API review presence:** Whether a game has at least
    one valid recorded Reviews API review.

    **Positive-review percentage:** Positive API reviews
    divided by positive plus negative API reviews.

    **Minimum rating threshold:** Restricts reception
    analysis to games with sufficient recorded ratings.
    It does not restrict the scatterplot.

    **Sampling weights:** Constructed from release year
    and original-review stratum. They do not eliminate
    nonrandom API availability or all sampling biases.

    **Original versus API reviews:** Separate sources
    that may report substantially different counts.

    **Review activity versus satisfaction:** Receiving
    many reviews does not imply a high positive rating.

    **Important limitation:** Some major blockbuster
    games were absent from the enriched sample.

    **Interpretation:** Price and review associations
    are observational, not causal estimates.
    """)

st.caption(
    "SteamScope | Price & Reviews | Enriched sample"
)
