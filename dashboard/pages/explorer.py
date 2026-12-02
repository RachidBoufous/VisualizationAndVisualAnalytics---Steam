
"""
SteamScope 2.0 — Interactive Game Explorer

Three coordinated chart selections:
    Genre → Release month → Review-volume band

All filters ultimately affect the same game-level
population, KPI cards, and searchable game table.
"""

from pathlib import Path
import hashlib

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.explorer import (
    MONTH_NAMES,
    REVIEW_BANDS,
    filter_explorer,
    validate_explorer_data,
    count_genres,
    count_months,
    count_review_bands,
    count_years,
    positivity_distribution,
)
from components.ui import page_intro, download_table
from components.game_details import (
    show_source_details,
    show_enriched_details,
    format_genres,
)
from core.data import load_enriched_games
from components.reception_brush import render_reception_brush
from components.studio_platforms import render_studio_platforms
from core.drilldown import (
    accept_pending_drilldown,
    restore_universe_years,
    CONTEXT_KEY,
)

from core.exact_selection import (
    EXACT_SELECTION_KEY,
    apply_exact_selection,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

EXPLORER_PATH = (
    PROJECT_ROOT
    / "data/processed/dashboard_explorer_games.parquet"
)

BLUE = "#58A6D9"
TEAL = "#25B8A5"
ORANGE = "#E58C62"
MUTED = "#36536E"


@st.cache_data(show_spinner="Loading Steam games...")
def load_explorer():
    if not EXPLORER_PATH.is_file():
        raise FileNotFoundError(
            f"Run scripts/prepare_explorer_data.py first: "
            f"{EXPLORER_PATH}"
        )

    data = pd.read_parquet(EXPLORER_PATH)
    validate_explorer_data(data)
    return data


def chart_key(name, *context):
    """Create a chart identity for its filter context."""

    version = st.session_state["ex_reset_version"]

    text = repr((name, version, context))

    digest = hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()[:14]

    return f"ex_{name}_{digest}"


def accept_chart_selection(event, field, state_key, allowed):
    """
    Read an actual Plotly point selection and update
    the shared analytical selection.

    Empty chart events do not silently discard
    another filter. Clear buttons manage removal.
    """

    points = event.selection.points

    if not points:
        return

    candidate = str(points[-1].get(field, ""))

    if candidate not in allowed:
        return

    if st.session_state[state_key] != candidate:
        st.session_state[state_key] = candidate
        st.rerun()


def clear_selection(state_key):
    st.session_state[state_key] = None
    st.session_state["ex_reset_version"] += 1
    st.rerun()


def list_text(value):
    if isinstance(value, (list, tuple)):
        return ", ".join(str(v) for v in value)
    try:
        import numpy as np
        if isinstance(value, np.ndarray):
            return ", ".join(str(v) for v in value)
    except ImportError:
        pass
    return "Not reported"


# ============================================================
# 1. INITIALIZE THE PAGE
# ============================================================

page_intro(
    title="Game Explorer",
    question=(
        "Which games are behind the patterns in the Steam catalog?"
    ),
    source="Original Steam dataset — full population",
    scope="Selected release cohorts",
)

games = load_explorer()

# Apply an incoming Steam Universe selection before
# rendering any Game Explorer filter widgets.
if accept_pending_drilldown():
    # A new Universe transfer takes precedence over
    # any previous Genre Intelligence selection.
    st.session_state.pop(EXACT_SELECTION_KEY, None)


games = load_explorer()

# Receive an existing Steam Universe drilldown.
if accept_pending_drilldown():
    st.session_state.pop(EXACT_SELECTION_KEY, None)


# ============================================================
# IMPORTED ANALYTICAL POPULATION
# ============================================================

imported = st.session_state.get(EXACT_SELECTION_KEY)

if imported is not None:

    st.info(
        f"**Imported from {imported['source']}** — "
        f"{imported['description']}\n\n"
        f"Original selection: "
        f"{imported['count']:,} games."
    )

    if st.button(
        "Clear imported selection",
        key="ex_clear_exact_selection",
    ):
        st.session_state.pop(EXACT_SELECTION_KEY, None)
        st.rerun()


# ============================================================
# 2. DIRECT FILTERS
# ============================================================

# Your existing Explorer filter widgets continue here.


years = sorted(
    int(y)
    for y in st.session_state.get(
        "selected_years", []
    )
)
if not years:
    st.warning("Select release cohorts in the sidebar.")
    st.stop()

for state_key, default in {
    "ex_genre": None,
    "ex_month": None,
    "ex_band": None,
    "ex_reset_version": 0,
}.items():
    if state_key not in st.session_state:
        st.session_state[state_key] = default

# ============================================================
# UNIVERSE DRILLDOWN CONTEXT
# ============================================================

drilldown_context = st.session_state.get(CONTEXT_KEY)

if drilldown_context is not None:

    source_year = drilldown_context["year"]
    source_genre = drilldown_context["genre"]
    source_month = drilldown_context["month"]

    month_names = [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    ]

    month_name = (
        month_names[source_month - 1]
        if source_month is not None
        else "All months"
    )

    st.info(
        "Opened from Steam Catalog with: "
        f"Year: {source_year or 'All selected years'} | "
        f"Genre: {source_genre or 'All genres'} | "
        f"Month: {month_name}"
    )

    if st.button(
        "← Back to Steam Catalog (restore previous years)",
        key="ex_back_to_universe",
        on_click=restore_universe_years,
    ):
        st.switch_page("pages/universe.py")


# ============================================================
# 2. DIRECT FILTERS
# ============================================================

st.subheader("Explore the Steam Catalog")

st.markdown(
    "Start with a search or platform filter, then click "
    "the charts to narrow the dataset. All selections "
    "affect the game list below."
)

a, b, c = st.columns([2.2, 1.5, 1.2])

with a:
    search = st.text_input(
        "Find a game",
        placeholder="Search by title or Steam appID",
        key="ex_search",
    )

with b:
    platforms = st.multiselect(
        "Supported platforms (ANY)",
        ["Windows", "macOS", "Linux"],
        default=[],
        key="ex_platforms",
        help=(
            "Games matching at least one selected "
            "operating system are included."
        ),
    )

with c:
    include_playtests = st.checkbox(
        "Include likely Playtests",
        value=False,
        key="ex_playtests",
    )

# The initial population is filtered only by the
# global controls and the direct page filters.
base = filter_explorer(
    games,
    years=years,
    include_playtests=include_playtests,
    platforms=platforms,
    search=search,
)

if base.empty:
    st.warning(
        "No games match the direct search and platform "
        "filters. Clear the search or change platforms."
    )
    st.stop()


# ============================================================
# 3. ACTIVE COORDINATED SELECTION
# ============================================================

selected_genre = st.session_state["ex_genre"]
selected_month = st.session_state["ex_month"]
selected_band = st.session_state["ex_band"]

st.markdown("#### Active chart selections")

chips = st.columns(4)

with chips[0]:
    if st.button(
        f"Genre: {selected_genre} ✕"
        if selected_genre else "Genre: All",
        disabled=selected_genre is None,
        width="stretch",
    ):
        clear_selection("ex_genre")

with chips[1]:
    month_label = (
        MONTH_NAMES[int(selected_month) - 1]
        if selected_month is not None
        else "All"
    )

    if st.button(
        f"Month: {month_label} ✕"
        if selected_month is not None
        else "Month: All",
        disabled=selected_month is None,
        width="stretch",
    ):
        clear_selection("ex_month")

with chips[2]:
    if st.button(
        f"Reviews: {selected_band} ✕"
        if selected_band else "Reviews: All",
        disabled=selected_band is None,
        width="stretch",
    ):
        clear_selection("ex_band")

with chips[3]:
    if st.button(
        "Reset chart selections",
        width="stretch",
    ):
        for key in ["ex_genre", "ex_month", "ex_band"]:
            st.session_state[key] = None

        st.session_state["ex_reset_version"] += 1
        st.rerun()


# ============================================================
# 4. COMPUTE FULLY FILTERED POPULATION
# ============================================================

focus = filter_explorer(
    base,
    genre=selected_genre,
    month=selected_month,
    review_band=selected_band,
)


# ============================================================
# APPLY IMPORTED GAME IDS
# ============================================================

imported = st.session_state.get(EXACT_SELECTION_KEY)

if imported is not None:

    focus = apply_exact_selection(focus, imported)

    expected_count = imported["count"]

    if len(focus) == expected_count:
        st.success(
            f"Exact selection verified: "
            f"{len(focus):,} matching games."
        )

    else:
        st.warning(
            f"The imported population originally contained "
            f"{expected_count:,} games. "
            f"{len(focus):,} remain after the current "
            "Explorer and global-year filters. "
            "Check those filters if this was unexpected."
        )



# ============================================================
# VERIFY TRANSFERRED POPULATION
# ============================================================

context = st.session_state.get(CONTEXT_KEY)

if (
    context is not None
    and not context["transfer_checked"]
):
    expected_games = context["expected_games"]
    expected_reviews = context["expected_reviews"]

    actual_games = len(focus)
    actual_reviews = int(
        focus["source_reviews"].sum()
    )

    verified = (
        actual_games == expected_games
        and actual_reviews == expected_reviews
    )

    context["transfer_checked"] = True
    context["transfer_verified"] = verified

    if verified:
        st.success(
            f"Drilldown verified: {actual_games:,} games "
            "and identical total recorded reviews."
        )
    else:
        st.error(
            "Universe and Explorer populations do not match. "
            f"Universe: {expected_games:,} games, "
            f"{expected_reviews:,} reviews. "
            f"Explorer: {actual_games:,} games, "
            f"{actual_reviews:,} reviews."
        )

st.caption(
    f"Global release cohorts: {', '.join(map(str, years))}. "
    "Counts refer to distinct Steam games."
)

if focus.empty:
    st.warning(
        "These chart selections have no games in common. "
        "Clear one of the selections above."
    )
else:
    m1, m2, m3, m4 = st.columns(4)

    m1.metric(
        "Matching games",
        f"{len(focus):,}",
    )

    m2.metric(
        "Zero-review games",
        f"{100 * focus['source_reviews'].eq(0).mean():.2f}%",
    )

    m3.metric(
        "Median source reviews",
        f"{focus['source_reviews'].median():,.0f}",
    )

    m4.metric(
        "Total recorded reviews",
        f"{focus['source_reviews'].sum():,}",
    )

st.divider()


# ============================================================
# 5. COORDINATED CHARTS
# ============================================================

st.subheader("1. Explore Distributions")

st.caption(
    "Click a bar to select it. Each chart is calculated "
    "using the other active chart selections, so you can "
    "combine genre, month and review-volume filters."
)

# Each facet excludes its own filter. This avoids
# collapsing its chart to a single selected value.
genre_pool = filter_explorer(
    base,
    month=selected_month,
    review_band=selected_band,
)

month_pool = filter_explorer(
    base,
    genre=selected_genre,
    review_band=selected_band,
)

band_pool = filter_explorer(
    base,
    genre=selected_genre,
    month=selected_month,
)

left, right = st.columns(2)


# ============================================================
# 5A. GENRE RANKING — CLICK TO FILTER
# ============================================================

with left:
    st.markdown("#### Which genres contain the most games?")

    genre_data = count_genres(genre_pool)

    show_all_genres = st.checkbox(
        "Show all genre labels",
        value=False,
        key="ex_show_all_genres",
    )

    if show_all_genres:
        visible_genres = genre_data.copy()
    else:
        visible_genres = genre_data.head(15).copy()

        if (
            selected_genre
            and selected_genre not in visible_genres["genre"].tolist()
        ):
            extra = genre_data.loc[
                genre_data["genre"].eq(selected_genre)
            ]
            visible_genres = pd.concat(
                [visible_genres, extra],
                ignore_index=True,
            )

    visible_genres = visible_genres.iloc[::-1]

    fig_genre = go.Figure(
        go.Bar(
            x=visible_genres["games"],
            y=visible_genres["genre"],
            orientation="h",
            marker_color=[
                TEAL if genre == selected_genre else BLUE
                for genre in visible_genres["genre"]
            ],
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Games: %{x:,}<extra></extra>"
            ),
        )
    )

    fig_genre.update_layout(
        title="Games by Steam genre label",
        xaxis_title="Number of games",
        yaxis_title="",
        height=580,
        clickmode="event+select",
        margin=dict(l=15, r=15, t=55, b=50),
    )

    genre_event = st.plotly_chart(
        fig_genre,
        width="stretch",
        key=chart_key(
            "genres",
            years,
            include_playtests,
            platforms,
            search,
            selected_month,
            selected_band,
            show_all_genres,
        ),
        on_select="rerun",
        selection_mode="points",
    )

    accept_chart_selection(
        genre_event,
        field="y",
        state_key="ex_genre",
        allowed=set(genre_data["genre"]),
    )

    st.caption(
        "Genre labels overlap. A game can appear "
        "in multiple genre bars."
    )


# ============================================================
# 5B. RELEASE MONTH — CLICK TO FILTER
# ============================================================

with right:
    st.markdown("#### When were these games released?")

    month_data = count_months(month_pool)

    fig_month = go.Figure(
        go.Bar(
            x=month_data["label"],
            y=month_data["games"],
            marker_color=[
                TEAL if selected_month == i else BLUE
                for i in month_data["month"]
            ],
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Releases: %{y:,}<extra></extra>"
            ),
        )
    )

    fig_month.update_layout(
        title="Releases by calendar month",
        xaxis_title="Month",
        yaxis_title="Games released",
        height=580,
        clickmode="event+select",
        margin=dict(l=15, r=15, t=55, b=50),
    )

    month_event = st.plotly_chart(
        fig_month,
        width="stretch",
        key=chart_key(
            "months",
            years,
            include_playtests,
            platforms,
            search,
            selected_genre,
            selected_band,
        ),
        on_select="rerun",
        selection_mode="points",
    )

    month_points = month_event.selection.points

    if month_points:
        clicked_month = str(
            month_points[-1].get("x", "")
        )

        if clicked_month in MONTH_NAMES:
            candidate = MONTH_NAMES.index(
                clicked_month
            ) + 1

            if selected_month != candidate:
                st.session_state["ex_month"] = candidate
                st.rerun()

    st.caption(
        "January–December counts are aggregated over "
        "the selected release years."
    )


# ============================================================
# 5C. REVIEW-VOLUME BANDS — CLICK TO FILTER
# ============================================================

st.markdown("#### How many reviews do these games receive?")

band_data = count_review_bands(band_pool)

fig_bands = go.Figure(
    go.Bar(
        x=band_data["band"],
        y=band_data["games"],
        marker_color=[
            ORANGE if band == selected_band else MUTED
            for band in band_data["band"]
        ],
        text=band_data["games"],
        texttemplate="%{text:,}",
        textposition="outside",
        hovertemplate=(
            "<b>%{x}</b><br>"
            "Games: %{y:,}<extra></extra>"
        ),
    )
)

fig_bands.update_layout(
    title="Distribution of recorded review activity",
    xaxis_title="Original-source review band",
    yaxis_title="Number of games",
    height=390,
    clickmode="event+select",
    margin=dict(l=20, r=20, t=55, b=50),
)

band_event = st.plotly_chart(
    fig_bands,
    width="stretch",
    key=chart_key(
        "review_bands",
        years,
        include_playtests,
        platforms,
        search,
        selected_genre,
        selected_month,
    ),
    on_select="rerun",
    selection_mode="points",
)

accept_chart_selection(
    band_event,
    field="x",
    state_key="ex_band",
    allowed=set(REVIEW_BANDS),
)

st.divider()


# ============================================================
# 6. SECONDARY EXPLORATION
# ============================================================

st.subheader("2. Explore the Selected Population")

if focus.empty:
    st.info(
        "Clear a selection to examine the population."
    )
else:
    tab_years, tab_reception = st.tabs([
        "Releases by Year",
        "Original Review Positivity",
    ])

    with tab_years:
        annual = count_years(focus)

        fig_years = go.Figure(
            go.Bar(
                x=annual["release_year"].astype(str),
                y=annual["games"],
                marker_color=BLUE,
                text=annual["games"],
                texttemplate="%{text:,}",
                textposition="outside",
            )
        )

        fig_years.update_layout(
            title="How are the selected games distributed by year?",
            xaxis_title="Release year",
            yaxis_title="Matching games",
            height=390,
        )

        st.plotly_chart(
            fig_years,
            width="stretch",
        )

        st.dataframe(
            annual,
            hide_index=True,
            width="stretch",
        )

    with tab_reception:
        min_rating_reviews = st.select_slider(
            "Minimum recorded reviews for reception analysis",
            options=[1, 5, 10, 20, 50, 100],
            value=10,
            key="ex_reception_min_reviews",
        )

        positivity, eligible_n = positivity_distribution(
            focus,
            minimum_reviews=min_rating_reviews,
        )

        if eligible_n:
            fig_positive = go.Figure(
                go.Bar(
                    x=[2.5 + 5 * i for i in range(len(positivity))],
                    y=positivity["games"],
                    width=5,
                    customdata=positivity["label"],
                    marker_color=TEAL,
                    text=positivity["games"], textposition="outside",
                    hovertemplate="Rating range: %{customdata}<br>Games: %{y:,}<extra></extra>",
                )
            )

            eligible_ratings = pd.to_numeric(focus.loc[focus["source_reviews"].ge(min_rating_reviews) & focus["source_positive_pct"].notna(), "source_positive_pct"], errors="coerce").dropna()
            median_rating = float(eligible_ratings.median())
            fig_positive.add_vline(x=median_rating, line_color="#E58C62", line_dash="dash", annotation_text=f"Median: {median_rating:.1f}%", annotation_position="top left")
            fig_positive.update_xaxes(range=[0, 100], dtick=10, ticksuffix="%")
            fig_positive.update_layout(
                title="How positively are these games reviewed?",
                xaxis_title="Positive-review percentage",
                yaxis_title="Games",
                height=400,
            )

            st.plotly_chart(
                fig_positive,
                width="stretch",
            )

            st.caption(
                f"{eligible_n:,} eligible games with "
                f"at least {min_rating_reviews} reviews; {len(focus) - eligible_n:,} matching games do not meet the eligibility requirements. "
                "Uses original-source positive and "
                "negative review counts."
            )
        else:
            st.info(
                "No games meet the review threshold."
            )

st.divider()


# ============================================================
# 7. SEARCHABLE GAME TABLE
# ============================================================
# First, apply any reception scatterplot selection.
table_focus = render_reception_brush(focus)

# Then explore developer, publisher and platform
# attributes within that selected game population.
table_focus = render_studio_platforms(table_focus)


st.subheader("5. Which Games Match?")

if table_focus.empty:
    st.info("No matching games to display.")

else:
    ranked = (
        table_focus.sort_values(
            ["source_reviews", "appID"],
            ascending=[False, True],
        )
        .reset_index(drop=True)
    )

    displayed = ranked.head(250).copy()

    def make_table(frame):
        return pd.DataFrame({
            "Steam appID": frame["appID"].astype(str),
            "Game": frame["name"].astype(str),
            "Year": frame["release_year"],
            "Source reviews": frame["source_reviews"],
            "Positive (%)": frame["source_positive_pct"],
            "Genres": frame["genre_list"].apply(
                format_genres
            ),
            "Developers": frame["developer_list"].apply(
                list_text
            ),
            "Source price": frame["source_price"],
            "Owner estimate": frame["estimated_owners"],
            "Reported peak CCU": frame["peak_ccu"],
        })

    display_table = make_table(displayed)

    st.caption(
    f"{len(table_focus):,} games in the current table. "
    "Showing up to 250, ranked by source reviews. "
    "CSV export includes all games in the current "
    "table selection."
    )

    ids = "|".join(
        displayed["appID"].astype(str)
    )

    table_signature = hashlib.sha256(
        ids.encode("utf-8")
    ).hexdigest()[:14]

    table_event = st.dataframe(
        display_table,
        hide_index=True,
        width="stretch",
        height=460,
        key=f"ex_table_{table_signature}",
        on_select="rerun",
        selection_mode="single-row",
    )

    download_table(
        data=make_table(ranked),
        filename="steamscope_explorer_games.csv",
        key="ex_download_games",
    )

    selected_rows = table_event.selection.rows

    if selected_rows:
        selected_game = displayed.iloc[
            selected_rows[0]
        ]

        st.markdown("### Selected Game")

        with st.container(border=True):
            show_source_details(selected_game)

            st.divider()
            st.markdown("#### Additional catalog metadata")

            a, b, c = st.columns(3)

            a.markdown(
                "**Developer(s)**\n\n"
                + list_text(
                    selected_game["developer_list"]
                )
            )

            b.markdown(
                "**Publisher(s)**\n\n"
                + list_text(
                    selected_game["publisher_list"]
                )
            )

            c.markdown(
                "**Estimated owners**\n\n"
                + str(
                    selected_game["estimated_owners"]
                )
            )

            st.markdown(
                "**Platform support:** "
                + ", ".join(
                    name for name, col in [
                        ("Windows", "windows"),
                        ("macOS", "mac"),
                        ("Linux", "linux"),
                    ]
                    if bool(selected_game[col])
                )
            )

            st.caption(
                "Owner figures are estimated ranges, "
                "not exact sales totals. Reported peak "
                "CCU is not an annual player ranking."
            )

            st.divider()

            show_enriched_details(
                selected_game,
                load_enriched_games(),
            )

    else:
        st.info(
            "Select a game row to inspect its metadata, "
            "Steam information and enriched API records "
            "when available."
        )


# ============================================================
# 8. DEFINITIONS
# ============================================================

with st.expander("About this explorer"):
    st.markdown("""
    **Population:** Original Steam dataset, filtered to
    selected release cohorts and excluding likely
    Playtests unless enabled.

    **Genres:** Non-exclusive Steam labels. A game may
    appear in several genre categories.

    **Review bands:** Derived from original positive
    plus negative review counts.

    **Positive-review percentage:** Calculated from
    original review counts; undefined for zero-review
    games.

    **Release month:** Calendar month of the recorded
    release date, not the game's age in months.

    **Owner estimates:** Published ranges, not verified
    exact sales or player counts.

    **Player-count figures:** Not sufficient to identify
    the most-played games in historical calendar years.

    **Selections:** Different chart dimensions combine
    using AND. Multiple selected operating systems
    combine using OR.
    """)

st.caption(
    "SteamScope 2.0 | Game Explorer | Full-population exploration"
)
