
"""
SteamScope 2.0 — Genre Evolution & Release Seasonality

Pure Pandas calculations.
No Streamlit dependencies.

Provides:
- Genre ranking evolution
- Monthly releases by year
- Normalized monthly seasonality
- Weekday release distributions

Source: full exploration-ready Steam dataset.
"""

import calendar

import numpy as np
import pandas as pd

from core.explorer import count_genres


MONTHS = [
    calendar.month_abbr[i]
    for i in range(1, 13)
]

WEEKDAYS = [
    "Monday", "Tuesday", "Wednesday",
    "Thursday", "Friday", "Saturday", "Sunday",
]


def genre_rank_series(
    games,
    years,
    top_n=8,
    selected_genre=None,
):
    """
    Rank genres by number of distinct releases per year.

    Top genres are chosen using combined counts across
    the supplied cohorts.

    The selected genre is also included when it isn't
    among the overall top N.

    Rank 1 means the genre has the most releases in
    that year. Ties are ordered alphabetically.

    Genres overlap; ranks measure catalog size,
    not popularity among players.
    """

    years = sorted({int(year) for year in years})

    scoped = games.loc[
        games["release_year"].isin(years)
    ]

    overall = count_genres(scoped)

    visible_genres = (
        overall.head(top_n)["genre"].tolist()
    )

    if (
        selected_genre
        and selected_genre in set(overall["genre"])
        and selected_genre not in visible_genres
    ):
        visible_genres.append(selected_genre)

    records = []

    for year in years:

        cohort = scoped.loc[
            scoped["release_year"].eq(year)
        ]

        annual = count_genres(cohort)

        counts = dict(
            zip(annual["genre"], annual["games"])
        )

        ranks = {
            genre: index
            for index, genre in enumerate(
                annual["genre"], start=1
            )
        }

        for genre in visible_genres:
            records.append({
                "year": year,
                "genre": genre,
                "rank": ranks.get(genre, np.nan),
                "games": int(counts.get(genre, 0)),
            })

    return pd.DataFrame(
        records,
        columns=["year", "genre", "rank", "games"],
    )


def monthly_release_profile(games, years):
    """
    Return every year/month combination, including
    combinations with zero games.

    annual_share_pct:
        Percentage of releases in a given year that
        occurred during each calendar month.

    The percentages for a year sum to 100% when that
    year has valid recorded release dates.
    """

    years = sorted({int(year) for year in years})

    columns = [
        "year", "month", "games",
        "annual_share_pct", "month_label",
    ]

    if not years:
        return pd.DataFrame(columns=columns)

    valid = games.loc[
        games["release_year"].isin(years)
        & games["release_month"]
            .between(1, 12)
            .fillna(False),
        ["release_year", "release_month"],
    ].copy()

    valid["release_year"] = (
        valid["release_year"].astype(int)
    )

    valid["release_month"] = (
        valid["release_month"].astype(int)
    )

    counts = (
        valid.groupby(
            ["release_year", "release_month"]
        )
        .size()
    )

    complete_index = pd.MultiIndex.from_product(
        [years, range(1, 13)],
        names=["year", "month"],
    )

    profile = (
        counts.reindex(
            complete_index,
            fill_value=0,
        )
        .rename("games")
        .reset_index()
    )

    annual_totals = (
        profile.groupby("year")["games"]
        .transform("sum")
    )

    profile["annual_share_pct"] = (
        100.0 * profile["games"]
        / annual_totals.replace(0, np.nan)
    ).fillna(0.0)

    profile["month_label"] = (
        profile["month"].map(
            dict(enumerate(MONTHS, start=1))
        )
    )

    return profile[columns]


def weekday_release_profile(games):
    """
    Count games by recorded release weekday.

    Percentages use games with valid release dates,
    not the number of days in each weekday category.
    """

    dates = pd.to_datetime(
        games["release_date"],
        errors="coerce",
    )

    weekdays = dates.dt.dayofweek.dropna()

    counts = (
        weekdays.astype(int)
        .value_counts()
        .reindex(range(7), fill_value=0)
    )

    total = int(counts.sum())

    return pd.DataFrame({
        "weekday_number": range(7),
        "weekday": WEEKDAYS,
        "games": counts.to_numpy(dtype=int),
        "share_pct": (
            100.0 * counts.to_numpy(dtype=float) / total
            if total
            else np.zeros(7)
        ),
    })
