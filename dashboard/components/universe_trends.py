
"""
SteamScope 2.0 — Universe Trends Visualizations

Three coordinated exploratory views:

1. Genre-ranking evolution
2. Monthly release seasonality
3. Weekday release patterns

Inputs are calculated populations from Universe.
No changes are made to the underlying data.
"""

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from core.explorer import filter_explorer
from core.platform_trends import platform_release_trends
from core.universe_trends import (
    MONTHS,
    genre_rank_series,
    monthly_release_profile,
    weekday_release_profile,
)


PALETTE = [
    "#58A6D9",
    "#25B8A5",
    "#E5B65C",
    "#E58C62",
    "#A78BFA",
    "#E879A8",
    "#73C1A9",
    "#93A6FF",
    "#C4A484",
]

YEAR_COLORS = {
    2021: "#58A6D9",
    2022: "#25B8A5",
    2023: "#E5B65C",
    2024: "#E58C62",
}


def render_universe_trends(
    base,
    focus,
    years,
    selected_year,
    selected_genre,
    selected_month,
    identity,
    set_selection,
):
    """
    Add exploratory visualizations to Steam Universe.

    base:
        Full population under global year filters.

    focus:
        Population after local year, genre and month
        selections.

    identity:
        Existing Universe chart-key function.

    set_selection:
        Existing Universe state-update function.
    """

    st.subheader("3. How is the Steam catalog changing?")

    st.markdown(
        "Explore how genre rankings and release timing "
        "change across cohorts. These views complement "
        "the release counts and genre composition above."
    )

    # Allow users to compare a manageable number of
    # years without restricting the Universe dataset.

    available_years = sorted({
        int(year) for year in years
    })

    if len(available_years) > 6:

        comparison_years = st.multiselect(
            "Years shown in trend comparisons",
            options=available_years,
            default=available_years[-6:],
            max_selections=6,
            key=(
                f"uni_comparison_years_"
                f"{available_years[0]}_"
                f"{available_years[-1]}"
            ),
            help=(
                "Choose up to six years. This affects "
                "the genre-evolution and monthly-seasonality "
                "comparisons, not the main Universe filters."
            ),
        )

        if not comparison_years:
            st.info(
                "Select at least one year to compare. "
                "The latest available year is shown "
                "until you make a selection."
            )
            comparison_years = available_years[-1:]

    else:
        comparison_years = available_years

    comparison_years = sorted(comparison_years)

    comparison_colors = {
        year: PALETTE[index % len(PALETTE)]
        for index, year in enumerate(comparison_years)
    }


    tab_ranks, tab_months, tab_weekdays, tab_platforms = st.tabs([
        "Genre ranking evolution",
        "Monthly seasonality",
        "Weekday release patterns",
        "Platform support over time",
    ])

    # ========================================================
    # A. GENRE RANKING EVOLUTION
    # ========================================================

    with tab_ranks:

        st.markdown(
            "#### Which genres are gaining or losing rank?"
        )

        st.caption(
            "Each line represents a Steam genre label. "
            "Position 1 is the genre with the most games "
            "released in that year."
        )

        ranking = genre_rank_series(
    base,
    years=comparison_years,
    top_n=8,
    selected_genre=selected_genre,
)

        if ranking.empty:
            st.info(
                "No genre-ranking data is available."
            )

        else:
            genres = (
                ranking["genre"]
                .drop_duplicates()
                .tolist()
            )

            defaults = genres[:5]
            if selected_genre in genres and selected_genre not in defaults:
                defaults = defaults[:4] + [selected_genre]
            genres = st.multiselect("Genres shown in ranking", genres, default=defaults, key="uni_rank_visible_genres")
            figure = go.Figure()

            for index, genre in enumerate(genres):

                series = ranking.loc[
                    ranking["genre"].eq(genre)
                ].sort_values("year")

                is_selected = (
                    selected_genre == genre
                )

                color = (
                    "#FFFFFF"
                    if is_selected
                    else PALETTE[index % len(PALETTE)]
                )

                figure.add_trace(
                    go.Scatter(
                        x=series["year"],
                        y=series["rank"],
                        mode="lines+markers+text",
                        text=[""] * max(0, len(series) - 1) + [genre],
                        textposition="middle right",
                        name=genre,
                        line=dict(
                            color=color,
                            width=4 if is_selected else 2.5,
                        ),
                        marker=dict(
                            size=12 if is_selected else 9,
                        ),
                        customdata=np.column_stack([
                            series["games"].to_numpy()
                        ]),
                        opacity=(
                            1.0
                            if selected_genre is None
                            or is_selected
                            else 0.4
                        ),
                        hovertemplate=(
                            f"<b>{genre}</b><br>"
                            "Year: %{x}<br>"
                            "Rank: %{y:.0f}<br>"
                            "Released games: "
                            "%{customdata[0]:,.0f}"
                            "<extra></extra>"
                        ),
                    )
                )

            max_rank = int(
                ranking["rank"].dropna().max()
            )

            tick_step = (
                1 if max_rank <= 12 else 2
            )

            figure.update_layout(
                title="Genre ranking by release count",
                xaxis=dict(
                    title="Release year",
                    tickmode="array",
                    tickvals=comparison_years,
                ),
                yaxis=dict(
                    title="Rank (1 = most releases)",
                    autorange="reversed",
                    tickmode="linear",
                    dtick=tick_step,
                ),
                height=530,
                clickmode="event+select",
                legend=dict(
                    orientation="h",
                    y=-0.26,
                ),
                margin=dict(
                    l=50,
                    r=100,
                    t=60,
                    b=85,
                ),
            )

            event = st.plotly_chart(
                figure,
                width="stretch",
                key=identity(
                    "genre_evolution",
                    tuple(years),
                    selected_genre,
                ),
                on_select="rerun",
                selection_mode="points",
            )

            points = event.selection.points

            if points:

                curve_index = points[-1].get(
                    "curve_number"
                )

                if (
                    isinstance(curve_index, int)
                    and 0 <= curve_index < len(genres)
                ):
                    clicked_genre = genres[
                        curve_index
                    ]

                    if clicked_genre != selected_genre:
                        set_selection(
                            "uni_genre",
                            clicked_genre,
                        )

            st.caption(
                "Click a line marker to explore that "
                "genre throughout Steam Catalog. "
                "Ranks are based on release counts "
                "within each year, not player activity. "
                "Labels may overlap; tied counts are "
                "ordered alphabetically."
            )

    # ========================================================
    # B. MONTHLY SEASONALITY
    # ========================================================

    with tab_months:

        st.markdown(
            "#### Are some release months consistently busier?"
        )

        st.markdown(
            "Compare annual release patterns. "
            "Use percentages to account for the "
            "different numbers of games released "
            "in each year."
        )

        measure = st.radio(
            "Monthly measure",
            [
                "Share of annual releases (%)",
                "Number of games",
            ],
            horizontal=True,
            key="uni_monthly_measure",
        )

        # Genre selection applies here, but local year
        # and month selections are omitted deliberately:
        # otherwise comparison across years/months
        # would collapse to a single category.
        monthly_pool = filter_explorer(
            base,
            genre=selected_genre,
        )

        profile = monthly_release_profile(
    monthly_pool,
    comparison_years,
)

        metric_column = (
            "annual_share_pct"
            if measure.startswith("Share")
            else "games"
        )

        figure = go.Figure()

        for year in comparison_years:

            series = profile.loc[
                profile["year"].eq(year)
            ].sort_values("month")

            figure.add_trace(
                go.Scatter(
                    x=series["month_label"],
                    y=series[metric_column],
                    mode="lines+markers",
                    name=str(year),
                    line=dict(
                        color=comparison_colors[year],
                        width=(
                            4 if selected_year == year
                            else 2.5
                        ),
                    ),
                    marker=dict(size=8),
                    opacity=(
                        1.0
                        if selected_year is None
                        or selected_year == year
                        else 0.35
                    ),
                    customdata=np.column_stack([
                        series["games"].to_numpy(),
                        series["annual_share_pct"].to_numpy(),
                    ]),
                    hovertemplate=(
                        f"<b>{year} — %{{x}}</b><br>"
                        "Releases: %{customdata[0]:,.0f}"
                        "<br>Annual share: "
                        "%{customdata[1]:.2f}%"
                        "<extra></extra>"
                    ),
                )
            )

        figure.update_layout(
            title="Monthly release patterns by cohort",
            xaxis_title="Calendar month",
            yaxis_title=(
                "Share of annual releases (%)"
                if metric_column == "annual_share_pct"
                else "Games released"
            ),
            height=450,
            hovermode="x unified",
            legend=dict(
                orientation="h",
                y=-0.24,
            ),
            margin=dict(
                l=45,
                r=20,
                t=60,
                b=80,
            ),
        )

        combined_tab, panels_tab = st.tabs(["Combined lines", "Separate year panels"])
        with combined_tab:
            st.plotly_chart(figure, width="stretch")
        with panels_tab:
            panel = make_subplots(rows=len(comparison_years), cols=1, shared_xaxes=True, subplot_titles=[str(year) for year in comparison_years], vertical_spacing=min(0.06, 0.3 / max(1, len(comparison_years))))
            finite_values = profile[metric_column].dropna()
            panel_max = float(finite_values.max()) if not finite_values.empty else 1
            for row, year in enumerate(comparison_years, start=1):
                series = profile.loc[profile["year"].eq(year)].sort_values("month")
                panel.add_trace(go.Scatter(x=series["month_label"], y=series[metric_column], mode="lines+markers", line=dict(color=comparison_colors[year]), name=str(year), customdata=np.column_stack([series["games"], series["annual_share_pct"]]), hovertemplate="%{x}<br>Games: %{customdata[0]:,.0f}<br>Share of year: %{customdata[1]:.2f}%<extra>%{fullData.name}</extra>"), row=row, col=1)
                panel.update_yaxes(range=[0, panel_max * 1.08 if panel_max > 0 else 1], row=row, col=1)
            panel.update_layout(height=max(300, 180 * len(comparison_years)), showlegend=False, title="Monthly release patterns — common scale")
            st.plotly_chart(panel, width="stretch")
        totals = (
            profile.groupby("month")["games"]
            .sum()
        )

        if totals.sum():

            peak_month = int(totals.idxmax())

            st.caption(
                f"Across the compared cohorts"
                + (
                    f" for the {selected_genre} label"
                    if selected_genre else ""
                )
                + f", {MONTHS[peak_month - 1]} "
                f"has the highest combined release "
                f"count ({int(totals.max()):,} games). "
                "Use the normalized view to compare "
                "seasonality across years."
            )

        if selected_month is not None:
            st.info(
                f"Your current Universe selection "
                f"includes {MONTHS[selected_month - 1]}. "
                "This comparison deliberately shows "
                "all months."
            )

    # ========================================================
    # C. WEEKDAY RELEASE PATTERNS
    # ========================================================

    with tab_weekdays:

        st.markdown(
            "#### Which weekdays have the most releases?"
        )

        st.caption(
            "Unlike the normalized monthly comparison, "
            "this visualization respects all active "
            "Universe filters, including the selected "
            "year, genre and release month."
        )

        weekdays = weekday_release_profile(focus)

        metric = st.radio(
            "Display weekday values as",
            ["Number of games", "Percentage of releases"],
            horizontal=True,
            key="uni_weekday_measure",
        )

        use_percentage = (
            metric == "Percentage of releases"
        )

        values = (
            weekdays["share_pct"]
            if use_percentage
            else weekdays["games"]
        )

        figure = go.Figure(
            go.Bar(
                x=weekdays["weekday"],
                y=values,
                marker_color=[
                    "#E58C62"
                    if day in ("Saturday", "Sunday")
                    else "#58A6D9"
                    for day in weekdays["weekday"]
                ],
                customdata=np.column_stack([
                    weekdays["games"].to_numpy(),
                    weekdays["share_pct"].to_numpy(),
                ]),
                hovertemplate=(
                    "<b>%{x}</b><br>"
                    "Releases: %{customdata[0]:,.0f}"
                    "<br>Share: %{customdata[1]:.2f}%"
                    "<extra></extra>"
                ),
            )
        )

        figure.update_layout(
            title="Recorded releases by weekday",
            xaxis_title="Day of week",
            yaxis_title=metric,
            height=420,
            margin=dict(
                l=40,
                r=20,
                t=60,
                b=50,
            ),
        )

        weekday_bar, weekday_dot = st.tabs(["Bars", "Dots"])
        with weekday_bar:
            st.plotly_chart(figure, width="stretch")
        with weekday_dot:
            dots = go.Figure(go.Scatter(x=values, y=weekdays["weekday"], mode="markers", marker=dict(size=12, color="#58A6D9"), customdata=np.column_stack([weekdays["games"], weekdays["share_pct"]]), hovertemplate="%{y}<br>Games: %{customdata[0]:,}<br>Share: %{customdata[1]:.2f}%<extra></extra>"))
            dots.update_layout(title="Recorded releases by weekday", xaxis_title=metric, height=400)
            st.plotly_chart(dots, width="stretch")

        valid_total = int(
            weekdays["games"].sum()
        )

        if valid_total:
            busiest = weekdays.loc[
                weekdays["games"].idxmax()
            ]

            weekend = weekdays.loc[
                weekdays["weekday"].isin(
                    ["Saturday", "Sunday"]
                ),
                "games",
            ].sum()

            col_a, col_b, col_c = st.columns(3)

            col_a.metric(
                "Releases with valid dates",
                f"{valid_total:,}",
            )

            col_b.metric(
                "Busiest weekday",
                busiest["weekday"],
            )

            col_c.metric(
                "Weekend releases",
                f"{100 * weekend / valid_total:.1f}%",
            )

        else:
            st.info(
                "There are no valid release dates "
                "in this selection."
            )

        st.caption(
            "These are weekdays calculated from the "
            "recorded release dates. They are not "
            "the days with the most players or sales. Some source dates may be approximate or placeholders, which can affect weekday patterns."
        )


    # Platform support is compared across all globally selected years.
    with tab_platforms:
        st.markdown("#### How has platform support varied across release cohorts?")
        st.caption("Compare the number or share of releases reporting support for each operating system in the saved dataset.")
        measure = st.radio("Platform measure", ["Share of releases (%)", "Number of games"], horizontal=True, key="uni_platform_trend_measure")
        platform_pool = filter_explorer(base, genre=selected_genre, month=selected_month, include_playtests=True)
        trend = platform_release_trends(platform_pool, years)
        figure = go.Figure()
        for name, color in [("Windows", "#58A6D9"), ("macOS", "#E5B65C"), ("Linux", "#25B8A5")]:
            series = trend.loc[trend["platform"].eq(name)].sort_values("year")
            y = series["share_pct"] if measure.startswith("Share") else series["games"]
            custom = np.column_stack([series["games"].to_numpy(dtype=float), series["cohort_games"].to_numpy(dtype=float)])
            figure.add_trace(go.Scatter(x=series["year"], y=y, mode="lines+markers", name=name, line=dict(color=color, width=3), marker=dict(size=7), connectgaps=False, customdata=custom, hovertemplate="<b>" + name + "</b><br>Release year: %{x}<br>Value: %{y:,.1f}" + ("%" if measure.startswith("Share") else " games") + "<br>Games supporting OS: %{customdata[0]:,.0f}<br>Games in cohort: %{customdata[1]:,.0f}<extra></extra>"))
        figure.update_layout(xaxis_title="Release cohort", yaxis_title=measure, height=470, legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom"), margin=dict(l=50, r=20, t=55, b=55))
        if measure.startswith("Share"):
            figure.update_yaxes(range=[0, 100], ticksuffix="%")
        st.plotly_chart(figure, width="stretch")
        st.caption("Percentages use all games in each filtered release cohort as the denominator. Operating systems overlap: a game can support multiple systems. The selected genre and month apply; the local year selection is omitted to show the trend. Global cohort filters still apply.")
        st.caption("These are support flags in the dataset snapshot, grouped by release year—not a history of when support was added, player counts, or OS market share. Missing platform flags were filled as unsupported during preparation, so availability may be understated; recent cohorts can be incomplete.")
        with st.expander("View platform counts and denominators"):
            st.dataframe(trend.loc[trend["games"].notna()].round(1), hide_index=True, width="stretch")
