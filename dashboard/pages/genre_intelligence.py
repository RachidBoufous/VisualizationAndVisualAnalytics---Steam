
"""
SteamScope 2.0 — Genre Analysis

Interactive exploration:
1. Clickable genre leaderboard
2. Multi-measure genre/year heatmap
3. Two-genre comparison with review ECDF
4. Game-level drilldown and export

Preserves the existing Genre Lab research page.
"""

from pathlib import Path
import hashlib

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.explorer import filter_explorer
from core.genre_intelligence import (
    genre_memberships,
    genre_summary,
    genre_year_matrix,
    games_in_genre,
    review_ecdf,
)
from components.genre_connections import render_genre_connections

from components.genre_growth_studios import (
    render_genre_growth_studios,
)

from core.exact_selection import (
    EXACT_SELECTION_KEY,
    build_exact_selection,
    reset_explorer_for_import,
)

from core.genre_ui import reset_genre_investigation

ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = (
    ROOT / "data/processed/dashboard_explorer_games.parquet"
)

BLUE = "#58A6D9"
TEAL = "#25B8A5"
ORANGE = "#E58C62"


@st.cache_data(show_spinner="Loading genre data...")
def load_games():
    return pd.read_parquet(
        DATA_PATH,
        columns=[
            "appID",
            "name",
            "release_year",
            "genre_list",
            "likely_playtest",
            "source_reviews",
            "source_positive_pct",
            "developer_list",
            "publisher_list",
        ],
    )


def chart_key(*values):
    digest = hashlib.sha256(
        repr(values).encode("utf-8")
    ).hexdigest()[:16]
    return f"gi_{digest}"


def genre_text(value):
    if isinstance(value, np.ndarray):
        value = value.tolist()
    if isinstance(value, (list, tuple)):
        return ", ".join(map(str, value))
    return ""


def comparison_metrics(frame):
    if frame.empty:
        return 0, None, None

    return (
        len(frame),
        100 * frame["source_reviews"].eq(0).mean(),
        float(frame["source_reviews"].median()),
    )


# ============================================================
# PAGE AND DATA
# ============================================================

st.title("Genre Analysis")
with st.expander("How to use Genre Analysis"):
    st.markdown("""
    **Start with a genre.**

    1. Choose a genre in the leaderboard or
       Genre Connections dropdown.
    2. Explore its release history and review activity.
    3. Choose a second genre to investigate overlaps.
    4. Compare developers and publishers.
    5. Inspect the matching games in the table.
    6. Open those exact games in Game Explorer
       for further analysis.

    **Global versus local filters**

    - Release years apply across the dashboard.
    - Genre, genre pair, studio and title search
      are local to this investigation.
    - Reset investigation clears local selections
      without changing global years.
    """)

st.markdown(
    "**Guiding question:** How are Steam genres related, "
    "and how have they changed over time?"
)

st.caption(
    "Full Steam catalog | Global release-year filter | "
    "Multi-label genre classifications"
)

years = sorted({
    int(y)
    for y in st.session_state.get("selected_years", [])
})

if not years:
    st.warning("Select at least one release year in the sidebar.")
    st.stop()

include_playtests = st.checkbox(
    "Include likely Playtests",
    value=False,
    key="gi_include_playtests",
)

games = filter_explorer(
    load_games(),
    years=years,
    include_playtests=include_playtests,
)

if games.empty:
    st.warning("No games match the selected years.")
    st.stop()

members = genre_memberships(games)
summary = genre_summary(games, members)
all_genres = summary["genre"].tolist()

if not all_genres:
    st.warning("No genre labels are available.")
    st.stop()

if "gi_focus" not in st.session_state:
    st.session_state["gi_focus"] = None

if "gi_revision" not in st.session_state:
    st.session_state["gi_revision"] = 0

if st.session_state["gi_focus"] not in all_genres:
    st.session_state["gi_focus"] = None

focused_genre = st.session_state["gi_focus"]



# ============================================================
# CURRENT INVESTIGATION SUMMARY
# ============================================================

state = st.session_state

year_description = (
    ", ".join(map(str, years))
    if len(years) <= 6
    else (
        f"{len(years)} selected years "
        f"({min(years)}–{max(years)})"
    )
)

primary = focused_genre

pair_is_current = (
    primary is not None
    and state.get("gi_pair_primary") == primary
)

secondary = (
    state.get("gi_pair_other")
    if pair_is_current
    else None
)

with st.container(border=True):
    st.markdown("**Current investigation**")

    st.caption(
        f"Release years: {year_description} | "
        f"Primary genre: {primary or 'All genres'}"
    )

    if secondary:
        st.caption(
            f"Genre pair: {primary} + {secondary} | "
            f"Population: "
            f"{state.get('gi_pair_mode', 'Both')}"
        )

    if state.get("gi_studio_selected"):
        st.caption(
            "Selected studio: "
            f"{state['gi_studio_selected']}"
        )

    if state.get("gi_game_search"):
        st.caption(
            "Title search: "
            f"{state['gi_game_search']}"
        )

    st.button(
        "Reset investigation",
        icon=":material/restart_alt:",
        key="gi_reset_investigation",
        on_click=reset_genre_investigation,
        args=(st.session_state,),
    )


# ============================================================
# KPI SUMMARY
# ============================================================

k1, k2, k3, k4 = st.columns(4)

k1.metric("Games", f"{len(games):,}")
k2.metric("Distinct genre labels", len(all_genres))
k3.metric(
    "Labeled games",
    f"{members['appID'].nunique():,}",
)
k4.metric(
    "Genre associations",
    f"{len(members):,}",
)

st.caption(
    "A game may have multiple genre labels. "
    "The number of genre associations can exceed "
    "the number of games."
)

st.divider()


# ============================================================
# 1. INTERACTIVE GENRE LEADERBOARD
# ============================================================

st.subheader("1. Explore the Genre Landscape")

st.markdown(
    "Which genres have the largest catalogs? "
    "Switch the ranking metric and click a bar "
    "to focus the rest of the investigation."
)

c1, c2, c3 = st.columns([2, 1, 1])

with c1:
    metric = st.selectbox(
        "Rank genres by",
        [
            "Games",
            "Share of all games (%)",
            "Zero-review rate (%)",
            "Median recorded reviews",
        ],
        key="gi_ranking_metric",
    )

with c2:
    minimum_games = st.select_slider(
        "Minimum genre size",
        options=[1, 10, 30, 100, 500],
        value=30,
        key="gi_min_size",
    )

with c3:
    show_all = st.checkbox(
        "Show all eligible labels",
        value=False,
        key="gi_all_labels",
    )

metric_column = {
    "Games": "games",
    "Share of all games (%)": "share_pct",
    "Zero-review rate (%)": "zero_review_pct",
    "Median recorded reviews": "median_reviews",
}[metric]

ranking = (
    summary.loc[summary["games"].ge(minimum_games)]
    .sort_values(
        [metric_column, "games"],
        ascending=[False, False],
    )
)

visible = (
    ranking.copy()
    if show_all
    else ranking.head(15).copy()
)

if focused_genre and focused_genre not in visible["genre"].tolist():
    extra = summary.loc[
        summary["genre"].eq(focused_genre)
    ]
    visible = pd.concat([visible, extra], ignore_index=True)

visible = (
    visible.sort_values(metric_column)
    .reset_index(drop=True)
)

fig = go.Figure(
    go.Bar(
        x=visible[metric_column],
        y=visible["genre"],
        orientation="h",
        marker_color=[
            TEAL if g == focused_genre else BLUE
            for g in visible["genre"]
        ],
        customdata=visible[
            ["games", "share_pct", "zero_review_pct"]
        ].to_numpy(dtype=float),
        hovertemplate=(
            "<b>%{y}</b><br>"
            "Games: %{customdata[0]:,.0f}<br>"
            "Catalog share: %{customdata[1]:.1f}%<br>"
            "Zero-review rate: %{customdata[2]:.1f}%"
            "<extra></extra>"
        ),
    )
)

fig.update_layout(
    title=f"Genre ranking — {metric}",
    xaxis_title=metric,
    yaxis_title="",
    height=max(430, 24 * len(visible) + 110),
    clickmode="event+select",
)

event = st.plotly_chart(
    fig,
    width="stretch",
    key=chart_key(
        "ranking",
        tuple(years),
        include_playtests,
        metric,
        minimum_games,
        show_all,
        st.session_state["gi_revision"],
    ),
    on_select="rerun",
    selection_mode="points",
)

if event.selection.points:
    clicked = str(
        event.selection.points[-1].get("y", "")
    )

    if clicked in all_genres and clicked != focused_genre:
        st.session_state["gi_focus"] = clicked
        st.session_state["gi_revision"] += 1
        st.rerun()

if focused_genre:
    st.success(f"Investigating: {focused_genre}")

    if st.button("Clear genre focus"):
        st.session_state["gi_focus"] = None
        st.session_state["gi_revision"] += 1
        st.rerun()
else:
    st.info(
        "Click any genre bar to investigate its games "
        "and historical patterns."
    )

st.caption(
    "Rates and medians are calculated per genre. "
    "Rare genres may have extreme values, so use the "
    "minimum-size control when ranking by rates."
)

st.divider()


# ============================================================
# 2. GENRE × YEAR HEATMAP
# ============================================================

st.subheader("2. How Have Genres Changed Over Time?")

heatmap_metric = st.radio(
    "Heatmap measure",
    [
        "Games",
        "Share of annual releases (%)",
        "Zero-review rate (%)",
    ],
    horizontal=True,
    key="gi_heatmap_metric",
)

# Keep the full timeline available while allowing
# users to limit the heatmap's visible width.
if len(years) > 4:
    research_years = [year for year in years if 2021 <= year <= 2024]
    default_range = (research_years[0], research_years[-1]) if len(research_years) >= 2 else (years[max(0, len(years) - 4)], years[-1])
    start, end = st.select_slider(
        "Years displayed in heatmap",
        options=years,
        value=default_range,
        key=chart_key("heatmap_range", tuple(years)),
    )
    view_years = [
        y for y in years if start <= y <= end
    ]
else:
    view_years = years

heatmap_genres = summary.head(12)["genre"].tolist()

if focused_genre and focused_genre not in heatmap_genres:
    heatmap_genres.append(focused_genre)

values, counts = genre_year_matrix(
    games,
    members,
    genres=heatmap_genres,
    years=view_years,
    measure=heatmap_metric,
)

fig_heatmap = go.Figure(
    go.Heatmap(
        x=[str(y) for y in view_years],
        y=heatmap_genres,
        z=values.to_numpy(dtype=float),
        customdata=counts.to_numpy(dtype=int),
        colorscale="YlGnBu",
        zmin=0 if heatmap_metric != "Games" else None,
        zmax=100 if heatmap_metric != "Games" else None,
        colorbar=dict(title=heatmap_metric),
        xgap=2,
        ygap=2,
        hovertemplate=(
            "Genre: %{y}<br>"
            "Year: %{x}<br>"
            "Value: %{z:,.2f}<br>"
            "Games in cell: %{customdata:,}"
            "<extra></extra>"
        ),
    )
)

fig_heatmap.update_layout(
    title=f"Genre × release year — {heatmap_metric}",
    xaxis_title="Release year",
    yaxis_title="",
    height=max(460, len(heatmap_genres) * 32 + 110),
)

st.plotly_chart(
    fig_heatmap,
    width="stretch",
)

st.caption(
    "The share measure uses all games released "
    "in that year as the denominator. "
    "A zero-review rate is undefined where a "
    "genre/year combination contains no games."
)

st.divider()


# ============================================================
# 3. TWO-GENRE COMPARISON
# ============================================================

st.subheader("3. Compare Two Genres")

st.markdown(
    "Compare two populations using consistent metrics "
    "and an empirical distribution of recorded reviews."
)

if len(all_genres) < 2:
    st.info("At least two genre labels are required.")

else:
    default_a = (
        "Action" if "Action" in all_genres else all_genres[0]
    )
    default_b = (
        "Casual" if "Casual" in all_genres
        else next(g for g in all_genres if g != default_a)
    )

    if st.session_state.get("gi_compare_a") not in all_genres:
        st.session_state["gi_compare_a"] = default_a

    if st.session_state.get("gi_compare_b") not in all_genres:
        st.session_state["gi_compare_b"] = default_b

    left, right = st.columns(2)

    with left:
        genre_a = st.selectbox(
            "Population A",
            all_genres,
            key="gi_compare_a",
        )

    with right:
        genre_b = st.selectbox(
            "Population B",
            all_genres,
            key="gi_compare_b",
        )

    if genre_a == genre_b:
        st.warning("Select two different genre labels.")

    else:
        a_games = games_in_genre(
            games, members, genre_a
        )
        b_games = games_in_genre(
            games, members, genre_b
        )

        a_ids = set(a_games["appID"])
        b_ids = set(b_games["appID"])

        overlap = len(a_ids & b_ids)

        n_a, zero_a, median_a = comparison_metrics(a_games)
        n_b, zero_b, median_b = comparison_metrics(b_games)

        st.markdown("#### Population comparison")

        c1, c2, c3 = st.columns(3)

        c1.metric(f"{genre_a} games", f"{n_a:,}")
        c2.metric(f"{genre_b} games", f"{n_b:,}")
        c3.metric("Games in both genres", f"{overlap:,}")

        comparison = pd.DataFrame({
            "Measure": [
                "Games",
                "Zero-review rate (%)",
                "Median recorded reviews",
            ],
            genre_a: [n_a, zero_a, median_a],
            genre_b: [n_b, zero_b, median_b],
        })

        st.dataframe(
            comparison,
            hide_index=True,
            width="stretch",
        )

        fig_ecdf = go.Figure()

        ticks = [
            0, 1, 10, 100, 1000,
            10000, 100000, 1000000,
        ]

        for label, population, color in [
            (genre_a, a_games, BLUE),
            (genre_b, b_games, ORANGE),
        ]:
            curve = review_ecdf(population)

            if curve.empty:
                continue

            fig_ecdf.add_trace(
                go.Scatter(
                    x=np.log10(
                        1 + curve["reviews"].to_numpy()
                    ),
                    y=curve["cumulative_pct"],
                    mode="lines+markers" if len(curve) == 1 else "lines",
                    name=f"{label} (n={len(population):,})",
                    line=dict(color=color, width=3, shape="hv"),
                    customdata=curve["reviews"],
                    hovertemplate=(
                        "<b>" + label + "</b><br>"
                        "Reviews: %{customdata:,.0f}<br>"
                        "Games at or below: %{y:.1f}%"
                        "<extra></extra>"
                    ),
                )
            )

        fig_ecdf.update_layout(
            title="Distribution of recorded reviews",
            xaxis=dict(
                title="Recorded reviews (log-scaled display)",
                tickmode="array",
                tickvals=[
                    np.log10(1 + value)
                    for value in ticks
                ],
                ticktext=[
                    f"{value:,}" for value in ticks
                ],
            ),
            yaxis=dict(
                title="Cumulative share of games (%)",
                range=[0, 101],
            ),
            height=460,
        )

        ecdf_tab, band_tab, profile_tab = st.tabs(["Review distributions", "Review bands", "Radar preview"])
        with ecdf_tab:
            st.plotly_chart(fig_ecdf, width="stretch")
        with band_tab:
            band_names = ["Zero reviews", "1–9 reviews", "10–99 reviews", "100+ reviews"]
            band_colors = ["#58A6D9", "#25B8A5", "#E5B65C", "#E58C62"]
            band_fig = go.Figure()
            for i, (band, color) in enumerate(zip(band_names, band_colors)):
                shares, counts, totals = [], [], []
                for population in (a_games, b_games):
                    values = population["source_reviews"]
                    masks = [values.eq(0), values.between(1, 9), values.between(10, 99), values.ge(100)]
                    count = int(masks[i].sum())
                    counts.append(count)
                    totals.append(len(population))
                    shares.append(100 * count / len(population) if len(population) else 0)
                band_fig.add_bar(y=[genre_a, genre_b], x=shares, orientation="h", name=band,
                    marker_color=color, customdata=np.column_stack([counts, totals]),
                    hovertemplate="%{y}<br>%{fullData.name}: %{x:.1f}%<br>%{customdata[0]:,} of %{customdata[1]:,} games<extra></extra>")
            band_fig.update_layout(barmode="stack", title="Recorded review bands by genre", xaxis_title="Share of genre games (%)", xaxis_range=[0, 100], height=350)
            st.plotly_chart(band_fig, width="stretch")
            st.caption("Unweighted counts; genre groups can overlap. Review counts are cumulative snapshots.")
        with profile_tab:
            profile = go.Figure()
            categories = ["Zero reviews", "1–9 reviews", "10–99 reviews", "100+ reviews"]
            for label, population, color in [(genre_a, a_games, BLUE), (genre_b, b_games, ORANGE)]:
                counts = population["source_reviews"]
                shares = [counts.eq(0).mean(), counts.between(1, 9).mean(), counts.between(10, 99).mean(), counts.ge(100).mean()]
                percentages = [100 * share for share in shares]
                profile.add_trace(go.Scatterpolar(
                    r=percentages + percentages[:1], theta=categories + categories[:1],
                    mode="lines+markers", name=f"{label} (n={len(population):,})",
                    line=dict(color=color, width=3),
                    hovertemplate="%{theta}<br>Share of genre games: %{r:.1f}%<extra>%{fullData.name}</extra>",
                ))
            profile.update_layout(
                title="Recorded review-count profile", height=480,
                polar=dict(radialaxis=dict(range=[0, 100], ticksuffix="%")),
            )
            st.plotly_chart(profile, width="stretch")
            st.caption("Each axis is the share of games in one non-overlapping review-count band within that genre. Genre groups can overlap. Review counts are cumulative snapshots; axis order affects the shape.")

        st.caption(
            f"{overlap:,} games belong to both selected "
            "genres. These are overlapping populations, "
            "not two mutually exclusive experimental groups. "
            "Review counts are cumulative source snapshots."
        )

st.divider()


# ============================================================
# GENRE CONNECTIONS & LINKED GAME SELECTION
# ============================================================

connection_games, connection_description = (
    render_genre_connections(
        games=games,
        memberships=members,
        primary=focused_genre,
    )
)


# Determine the current population before applying
# the optional developer/publisher selection.

if connection_games is not None:
    table_population = connection_games
    population_description = connection_description
else:
    table_population = games_in_genre(
        games,
        members,
        focused_genre,
    )
    population_description = (
        focused_genre or "All selected games"
    )

# Add genre growth and studio specialization.
# A selected studio further narrows the game table.
focused_games, studio_description = (
    render_genre_growth_studios(
        games=games,
        focus_games=table_population,
        focused_genre=focused_genre,
        focus_description=population_description,
        years=years,
    )
)




# ============================================================
# 4. GAME-LEVEL DRILLDOWN
# ============================================================

st.subheader("6. Explore the Actual Games")


# Use the linked genre-pair selection when one exists.
# Otherwise preserve the original focused-genre view.






if studio_description:
    st.caption(
        f"{len(focused_games):,} games matching "
        f"{studio_description}."
    )
elif connection_description:
    st.caption(
        f"{len(focused_games):,} games matching "
        f"{connection_description}."
    )
elif focused_genre:
    st.caption(
        f"{len(focused_games):,} games carrying "
        f"the {focused_genre} label."
    )
else:
    st.caption(
        f"{len(focused_games):,} games in the "
        "current global release-year selection."
    )

search = st.text_input(
    "Search titles in this population",
    placeholder="Enter part of a game title...",
    key="gi_game_search",
)

# ============================================================
# GAME TABLE SEARCH
# ============================================================


if search.strip():
    focused_games = focused_games.loc[
        focused_games["name"]
        .astype("string")
        .str.contains(
            search.strip(),
            case=False,
            regex=False,
            na=False,
        )
    ]


# ============================================================
# CROSS-PAGE EXACT GAME SELECTION
# ============================================================

current_description = (
    studio_description
    or connection_description
    or focused_genre
    or "All selected games"
)

if search.strip():
    current_description += (
        f"; title contains '{search.strip()}'"
    )

st.caption(
    f"Transfer these {len(focused_games):,} matching "
    "games to Game Explorer for further investigation."
)

if st.button(
    "🔎 Explore these exact games in Game Explorer",
    disabled=focused_games.empty,
    key="gi_to_game_explorer",
):
    st.session_state[EXACT_SELECTION_KEY] = (
        build_exact_selection(
            focused_games,
            description=current_description,
            years=years,
        )
    )

    reset_explorer_for_import(
        st.session_state,
        include_playtests=include_playtests,
    )

    st.switch_page("pages/explorer.py")


ranked = (
    focused_games.sort_values(
        ["source_reviews", "appID"],
        ascending=[False, True],
    )
    .reset_index(drop=True)
)

displayed = ranked.head(250)

def make_table(frame):
    return pd.DataFrame({
        "Steam appID": frame["appID"].astype(str),
        "Game": frame["name"].astype(str),
        "Release year": frame["release_year"],
        "Recorded reviews": frame["source_reviews"],
        "Positive reviews (%)": frame["source_positive_pct"],
        "Genres": frame["genre_list"].map(genre_text),
    })

table = make_table(displayed)

if table.empty:
    st.info("No games match the current search.")

else:
    signature = chart_key(
        "games_table",
        tuple(displayed["appID"].astype(str)),
    )

    selection = st.dataframe(
        table,
        width="stretch",
        height=420,
        hide_index=True,
        key=signature,
        on_select="rerun",
        selection_mode="single-row",
    )

    if selection.selection.rows:
        row_index = selection.selection.rows[0]
        game = displayed.iloc[row_index]

        st.markdown(f"### {game['name']}")
        st.write(
            f"**Recorded reviews:** "
            f"{int(game['source_reviews']):,}"
        )

        app_id = str(game["appID"])

        if app_id.isdigit():
            st.link_button(
                "Open on Steam",
                f"https://store.steampowered.com/app/{app_id}/",
            )

if st.checkbox("Prepare CSV export of matching games"):
    st.download_button(
        "Download matching games",
        data=make_table(ranked).to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name="steamscope_genre_games.csv",
        mime="text/csv",
    )

with st.expander("Methodology and limitations"):
    st.markdown("""
    - Genre labels are non-exclusive.
    - Genre rankings show catalog composition,
      not number of players or sales.
    - Review measures use cumulative original-source
      positive and negative reviews.
    - Review positivity is undefined when a game has
      no recorded reviews.
    - Genre comparisons across release cohorts can
      be affected by unequal review-accumulation time.
    - Some Steam labels, such as Early Access or Indie,
      describe characteristics beyond gameplay mechanics.
    """)

st.caption("SteamScope 2.0 | Genre Analysis")
