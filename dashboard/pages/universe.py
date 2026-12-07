
"""
SteamScope 2.0 — Steam Catalog

Interactive landing workspace:
    1. Select release years by clicking chart bars.
    2. Select genres by clicking chart bars.
    3. Select a calendar month.
    4. Explore linked population metrics and heatmap.
    5. Discover and inspect top-ranked games.

This page uses original-source observations only.
"""

from pathlib import Path
import hashlib

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.explorer import filter_explorer
from core.universe import (
    MONTHS,
    year_counts,
    genre_counts,
    release_calendar,
    universe_filter,
    universe_metrics,
    top_games,
)

from components.universe_trends import render_universe_trends
from core.drilldown import prepare_universe_drilldown

ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = (
    ROOT / "data/processed/dashboard_explorer_games.parquet"
)

BLUE = "#58A6D9"
TEAL = "#25B8A5"
ORANGE = "#E58C62"


@st.cache_data(show_spinner="Loading Steam Catalog...")
def load_data():
    columns = [
        "appID", "name",
        "release_year", "release_month",
        "release_date", "genre_list",
        "likely_playtest", "source_reviews",
        "source_positive_pct", "peak_ccu",
        "header_image", "short_description",
        "windows", "mac", "linux",
    ]

    return pd.read_parquet(DATA_PATH, columns=columns)


def identity(name, *values):
    """Rotate chart identity when selections change."""
    payload = repr(
        (name, st.session_state["uni_revision"], values)
    )

    digest = hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()[:12]

    return f"uni_{name}_{digest}"


def set_selection(key, value):
    if st.session_state[key] != value:
        st.session_state[key] = value
        st.session_state["uni_revision"] += 1
        st.rerun()


def genre_text(value):
    if isinstance(value, np.ndarray):
        value = value.tolist()

    if isinstance(value, (list, tuple)):
        return ", ".join(str(item) for item in value)

    return "Not reported"


# ============================================================
# 1. PAGE INITIALIZATION
# ============================================================

st.title("Steam Catalog")

st.markdown(
    "**Guiding question:** What does the Steam catalog look like "
    "across years, genres, and release dates?"
)

st.caption(
    "Original Steam dataset | Cumulative review counts | "
    "Release-cohort exploration"
)

games = load_data()

global_years = sorted(
    int(y)
    for y in st.session_state.get(
        "selected_years", []
    )
)

if not global_years:
    st.warning(
        "Choose one or more release years in the "
        "global sidebar."
    )
    st.stop()

for key, default in {
    "uni_year": None,
    "uni_genre": None,
    "uni_revision": 0,
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

if st.session_state["uni_year"] not in (
    [None] + global_years
):
    st.session_state["uni_year"] = None
    st.session_state["uni_revision"] += 1

# Match the existing research population: no Playtests.
base = filter_explorer(
    games,
    years=global_years,
    include_playtests=False,
)

selected_year = st.session_state["uni_year"]
selected_genre = st.session_state["uni_genre"]

all_genres = set(
    genre_counts(base)["genre"].tolist()
)

if selected_genre not in all_genres:
    st.session_state["uni_genre"] = None
    selected_genre = None


# ============================================================
# 2. EXPLORATION CONTROLS
# ============================================================

st.subheader("Explore the catalog")

control_a, control_b, control_c = st.columns(
    [1.3, 1.3, 1.2]
)

with control_a:
    if st.button(
        (
            f"Year: {selected_year} ✕"
            if selected_year else
            "Year: All selected cohorts"
        ),
        disabled=selected_year is None,
        width="stretch",
    ):
        set_selection("uni_year", None)

with control_b:
    if st.button(
        (
            f"Genre: {selected_genre} ✕"
            if selected_genre else
            "Genre: All"
        ),
        disabled=selected_genre is None,
        width="stretch",
    ):
        set_selection("uni_genre", None)

with control_c:
    if st.button(
        "Reset exploration",
        width="stretch",
    ):
        st.session_state["uni_year"] = None
        st.session_state["uni_genre"] = None
        st.session_state["uni_month"] = "All months"
        st.session_state["uni_revision"] += 1
        st.rerun()

month_label = st.selectbox(
    "Release month",
    options=["All months"] + MONTHS,
    key="uni_month",
    help=(
        "Choose a calendar month. The annual and "
        "genre charts will update to match it."
    ),
)

selected_month = (
    MONTHS.index(month_label) + 1
    if month_label != "All months"
    else None
)

# Full intersection of the three local dimensions.
focus = universe_filter(
    base,
    years=global_years,
    selected_year=selected_year,
    genre=selected_genre,
    month=selected_month,
)

# Faceted views omit their own selection dimension,
# so selecting a value doesn't collapse its chart.
year_pool = universe_filter(
    base,
    years=global_years,
    genre=selected_genre,
    month=selected_month,
)

genre_pool = universe_filter(
    base,
    years=global_years,
    selected_year=selected_year,
    month=selected_month,
)

# Keep all months in the calendar so users can
# compare their chosen month with other months.
calendar_pool = universe_filter(
    base,
    years=global_years,
    selected_year=selected_year,
    genre=selected_genre,
)

# ============================================================
# 3. LIVE KPI CARDS
# ============================================================

metrics = universe_metrics(focus)

a, b, c, d = st.columns(4)

a.metric(
    "Matching games",
    f"{metrics['games']:,}",
)

b.metric(
    "Distinct genre labels",
    f"{metrics['genres']:,}",
)

c.metric(
    "Zero-review games",
    (
        f"{metrics['zero_review_pct']:.1f}%"
        if metrics["zero_review_pct"] is not None
        else "—"
    ),
)

d.metric(
    "Median recorded reviews",
    (
        f"{metrics['median_reviews']:,.0f}"
        if metrics["median_reviews"] is not None
        else "—"
    ),
)

st.caption(
    f"{len(base):,} games in the selected global cohorts; "
    f"{len(focus):,} match the current local filters."
)



# ============================================================
# CROSS-PAGE DRILLDOWN
# ============================================================

st.markdown(
    "Want to investigate the individual games behind "
    "these results?"
)

if st.button(
    "🔎 Explore these games in Game Explorer",
    type="primary",
    disabled=focus.empty,
    key="uni_open_explorer",
    on_click=prepare_universe_drilldown,
    args=(
        selected_year,
        selected_genre,
        selected_month,
        len(focus),
        int(focus["source_reviews"].sum()),
    ),
):
    st.switch_page("pages/explorer.py")


if focus.empty:
    st.warning(
        "This combination contains no games. Clear a "
        "genre, year or month selection to continue."
    )

st.divider()


# ============================================================
# 4. CLICKABLE YEAR AND GENRE VISUALIZATIONS
# ============================================================

st.subheader("1. Discover the market")

st.markdown(
    "Click a year or genre bar to narrow the catalog. "
    "The other chart, headline metrics, calendar and "
    "game rankings will update together."
)

left, right = st.columns([0.9, 1.25])


# ------------------------------------------------------------
# 4A. ANNUAL RELEASE COUNTS
# ------------------------------------------------------------

with left:
    st.markdown("#### How many games were released?")

    annual = year_counts(year_pool, global_years)

    fig = go.Figure(
        go.Bar(
            x=annual["year"].astype(str),
            y=annual["games"],
            marker_color=[
                TEAL if year == selected_year else BLUE
                for year in annual["year"]
            ],
            text=annual["games"],
            texttemplate="%{text:,}",
            textposition="outside",
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Matching releases: %{y:,}"
                "<extra></extra>"
            ),
        )
    )

    fig.update_layout(
        title="Games by release year",
        xaxis_title="Release cohort",
        yaxis_title="Number of games",
        height=480,
        clickmode="event+select",
        margin=dict(l=20, r=20, t=55, b=50),
    )

    event = st.plotly_chart(
        fig,
        width="stretch",
        key=identity(
            "years",
            global_years,
            selected_year,
            selected_genre,
            selected_month,
        ),
        on_select="rerun",
        selection_mode="points",
    )

    if event.selection.points:
        candidate = event.selection.points[-1].get("x")

        try:
            candidate = int(candidate)
        except (TypeError, ValueError):
            candidate = None

        if (
            candidate in global_years
            and candidate != selected_year
        ):
            set_selection("uni_year", candidate)


# ------------------------------------------------------------
# 4B. GENRE RANKING
# ------------------------------------------------------------

with right:
    st.markdown("#### What kinds of games are released?")

    ranking = genre_counts(genre_pool)

    show_all = st.checkbox(
        "Show all genre labels",
        value=False,
        key="uni_all_genres",
    )

    visible = (
        ranking.copy()
        if show_all
        else ranking.head(15).copy()
    )

    if (
        selected_genre
        and selected_genre not in visible["genre"].tolist()
    ):
        visible = pd.concat([
            visible,
            ranking.loc[
                ranking["genre"].eq(selected_genre)
            ],
        ], ignore_index=True)

    visible = visible.iloc[::-1]

    if visible.empty:
        st.info("No genre data for this selection.")

    else:
        fig = go.Figure(
            go.Bar(
                x=visible["games"],
                y=visible["genre"],
                orientation="h",
                marker_color=[
                    TEAL if genre == selected_genre else BLUE
                    for genre in visible["genre"]
                ],
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    "Games: %{x:,}<extra></extra>"
                ),
            )
        )

        fig.update_layout(
            title="Games by genre label",
            xaxis_title="Associated games",
            yaxis_title="",
            height=max(480, 25 * len(visible) + 110),
            clickmode="event+select",
            margin=dict(l=10, r=10, t=55, b=50),
        )

        event = st.plotly_chart(
            fig,
            width="stretch",
            key=identity(
                "genres",
                global_years,
                selected_year,
                selected_genre,
                selected_month,
                show_all,
            ),
            on_select="rerun",
            selection_mode="points",
        )

        if event.selection.points:
            candidate = str(
                event.selection.points[-1].get("y", "")
            )

            if (
                candidate in set(ranking["genre"])
                and candidate != selected_genre
            ):
                set_selection("uni_genre", candidate)

    st.caption(
        "Genre labels overlap. A game can belong "
        "to several genres; this is not a market-share "
        "partition."
    )

st.divider()


# ============================================================
# 5. INTERACTIVE RELEASE CALENDAR
# ============================================================

st.subheader("2. When do games arrive on Steam?")

st.markdown(
    "Explore monthly release density by year. "
    "Hover over a cell for the number of releases, "
    "then change the year, genre or month filters "
    "to investigate different populations."
)

calendar = release_calendar(
    calendar_pool,
    global_years,
)

# When a single local year is selected, display it
# without pretending other years belong to the selection.
if selected_year is not None:
    calendar = calendar.loc[[selected_year]]

calendar_view = st.radio("Calendar measure", ["Release counts", "Share of yearly releases"], horizontal=True, key="calendar_measure")
calendar_totals = calendar.sum(axis=1)
calendar_shares = calendar.div(calendar_totals.replace(0, np.nan), axis=0).mul(100)
calendar_values = calendar if calendar_view == "Release counts" else calendar_shares
calendar_custom = np.stack([calendar.to_numpy(), calendar_shares.to_numpy()], axis=-1)
fig_calendar = go.Figure(
    go.Heatmap(
        z=calendar_values.to_numpy(),
        customdata=calendar_custom,
        x=calendar.columns.tolist(),
        y=[str(y) for y in calendar.index],
        colorscale=[
            [0.0, "#142434"],
            [0.3, "#246286"],
            [0.7, "#35A9B8"],
            [1.0, "#9EE6D6"],
        ],
        xgap=3,
        ygap=3,
        colorbar=dict(title="Games" if calendar_view == "Release counts" else "% of year"),
        hovertemplate=(
            "Year: %{y}<br>"
            "Month: %{x}<br>"
            "Games: %{customdata[0]:,.0f}<br>"
            "Share of year: %{customdata[1]:.1f}%"
            "<extra></extra>"
        ),
    )
)

fig_calendar.update_layout(
    title="Monthly release heatmap",
    xaxis_title="Calendar month",
    yaxis_title="Release year",
    height=max(270, 85 + 60 * len(calendar)),
    margin=dict(l=35, r=25, t=55, b=50),
)

st.plotly_chart(
    fig_calendar,
    width="stretch",
)

st.caption(
    "Calendar cells show recorded release dates, not "
    "monthly player activity. Some dates in source "
    "datasets may be approximate or placeholders."
)

st.divider()

# ============================================================
# GENRE EVOLUTION & RELEASE SEASONALITY
# ============================================================

render_universe_trends(
    base=base,
    focus=focus,
    years=global_years,
    selected_year=selected_year,
    selected_genre=selected_genre,
    selected_month=selected_month,
    identity=identity,
    set_selection=set_selection,
)

st.divider()

# ============================================================
# 6. TOP GAMES DISCOVERY
# ============================================================

st.subheader("4. Discover standout games")

st.markdown(
    "Find the actual titles behind the aggregated data. "
    "Rankings automatically respect the current year, "
    "genre and month selections."
)

rank_a, rank_b = st.columns([2, 1])

with rank_a:
    metric_label = st.selectbox(
        "Rank games by",
        [
            "Most recorded reviews",
            "Highest positive-review rate (100+ reviews)",
            "Highest reported peak concurrent players",
        ],
        key="uni_ranking_metric",
    )

with rank_b:
    top_n = st.selectbox(
        "Number of titles",
        [10, 20, 50],
        key="uni_top_n",
    )

metric_map = {
    "Most recorded reviews": "reviews",
    "Highest positive-review rate (100+ reviews)": "rating",
    "Highest reported peak concurrent players": "peak_ccu",
}

metric = metric_map[metric_label]

leaders = top_games(
    focus,
    metric=metric,
    limit=top_n,
)

if leaders.empty:
    st.info(
        "No games meet the selected ranking criteria."
    )

else:
    column_map = {
        "reviews": "source_reviews",
        "rating": "source_positive_pct",
        "peak_ccu": "peak_ccu",
    }

    value_col = column_map[metric]

    chart_data = leaders.iloc[::-1].copy()

    # Unique labels prevent identical game titles
    # from collapsing into the same Plotly category.
    chart_data["game_label"] = (
        chart_data["name"].astype(str).str.slice(0, 34)
        + " · "
        + chart_data["appID"].astype(str)
    )

    fig_top = go.Figure(
        go.Bar(
            x=chart_data[value_col],
            y=chart_data["game_label"],
            orientation="h",
            marker_color=ORANGE,
            customdata=chart_data[
                ["name", "appID"]
            ].astype(str).to_numpy(),
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                "Steam appID: %{customdata[1]}<br>"
                "Value: %{x:,.1f}"
                "<extra></extra>"
            ),
        )
    )

    fig_top.update_layout(
        title=metric_label,
        xaxis_title=metric_label,
        yaxis_title="",
        height=max(430, 28 * len(leaders) + 100),
        margin=dict(l=15, r=15, t=55, b=50),
    )

    st.plotly_chart(
        fig_top,
        width="stretch",
    )

    table = pd.DataFrame({
        "Game": leaders["name"].astype(str),
        "Steam appID": leaders["appID"].astype(str),
        "Year": leaders["release_year"],
        "Genres": leaders["genre_list"].map(genre_text),
        "Reviews": leaders["source_reviews"],
        "Positive (%)": leaders["source_positive_pct"],
        "Reported peak CCU": leaders["peak_ccu"],
    })

    st.markdown("#### Explore individual titles")

    st.caption(
        "Select a row to inspect the game and open "
        "its Steam store page."
    )

    # Changing the ranking resets stale row selections.
    table_key = identity(
        "top_table",
        global_years,
        selected_year,
        selected_genre,
        selected_month,
        metric,
        top_n,
        tuple(leaders["appID"].astype(str)),
    )

    table_event = st.dataframe(
        table,
        width="stretch",
        hide_index=True,
        height=360,
        key=table_key,
        on_select="rerun",
        selection_mode="single-row",
    )

    selected_rows = table_event.selection.rows

    if selected_rows:
        game = leaders.iloc[selected_rows[0]]

        st.markdown(f"### {game['name']}")

        col_image, col_details = st.columns(
            [1, 1.8]
        )

        with col_image:
            image_url = str(
                game.get("header_image", "")
            )

            if image_url.startswith(
                ("https://", "http://")
            ):
                st.image(
                    image_url,
                    width="stretch",
                )

        with col_details:
            st.markdown(
                f"**Release year:** "
                f"{int(game['release_year'])}"
            )

            st.markdown(
                f"**Genres:** "
                f"{genre_text(game['genre_list'])}"
            )

            st.markdown(
                f"**Recorded reviews:** "
                f"{int(game['source_reviews']):,}"
            )

            pct = game["source_positive_pct"]

            if pd.notna(pct):
                st.markdown(
                    f"**Positive reviews:** "
                    f"{float(pct):.1f}%"
                )

            app_id = str(game["appID"])

            if app_id.isdigit():
                st.link_button(
                    "Open Steam store",
                    f"https://store.steampowered.com/app/{app_id}/",
                )

        description = game.get(
            "short_description"
        )

        if (
            isinstance(description, str)
            and description.strip()
        ):
            st.caption(description[:500])

    st.download_button(
        "Export current game ranking (CSV)",
        data=table.to_csv(index=False).encode("utf-8"),
        file_name="steamscope_universe_top_games.csv",
        mime="text/csv",
    )

st.caption(
    "Rankings by reviews measure cumulative recorded "
    "review activity, not sales or annual play counts. "
    "The peak-CCU field is not a historical per-year "
    "time series. A 100-review minimum is applied to "
    "the positivity ranking."
)

with st.expander("About the data and filters"):
    st.markdown("""
    - **Population:** Games in the globally selected
      release years, excluding likely Playtests.
    - **Years:** A selected release cohort is not the
      same as games played during that calendar year.
    - **Genres:** Multi-label and non-exclusive.
    - **Reviews:** Original-source positive plus
      negative review counts.
    - **Ratings:** Original-source positive percentage;
      undefined for games with zero reviews.
    - **Peak CCU:** Reported source peak concurrent
      players, not historical annual player totals.
    - **Release dates:** Dates as recorded in the source;
      they may contain approximation or default dates.
    """)

st.caption("SteamScope 2.0 | Steam Catalog")
