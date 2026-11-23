
"""
SteamScope 2.0 — Steam Universe Analytics

Pure Pandas operations used by the landing dashboard.
No Streamlit dependencies.

Source:
    dashboard_explorer_games.parquet
"""

import numpy as np
import pandas as pd

from core.explorer import count_genres, filter_explorer


MONTHS = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]


def universe_filter(
    games,
    years,
    selected_year=None,
    genre=None,
    month=None,
):
    """
    Apply year, genre and month as AND conditions.

    Assumes games is already scoped to the global
    release years and Playtest policy.
    """
    return filter_explorer(
        games,
        years=[selected_year] if selected_year is not None else None,
        genre=genre,
        month=month,
    )


def year_counts(games, years):
    """Return a complete year series, including empty years."""
    years = [int(y) for y in years]

    counts = (
        games.groupby("release_year", observed=True)
        .size()
        .reindex(years, fill_value=0)
    )

    return pd.DataFrame({
        "year": years,
        "games": counts.to_numpy(dtype=int),
    })


def genre_counts(games):
    """Non-exclusive, unique-game counts per genre label."""
    return count_genres(games)


def release_calendar(games, years):
    """
    Year × month count matrix.

    Every game contributes exactly once to a
    year/month cell when its date is valid.
    """
    years = [int(y) for y in years]

    matrix = pd.DataFrame(
        0,
        index=years,
        columns=range(1, 13),
        dtype=int,
    )

    valid = games.loc[
        games["release_year"].notna()
        & games["release_month"].between(1, 12).fillna(False)
    ]

    counts = (
        valid.groupby(
            ["release_year", "release_month"],
            observed=True,
        )
        .size()
    )

    for (year, month), count in counts.items():
        year, month = int(year), int(month)

        if year in matrix.index:
            matrix.loc[year, month] = int(count)

    matrix.index.name = "year"
    matrix.columns = MONTHS

    return matrix


def universe_metrics(games):
    """Simple, interpretable population measurements."""
    count = len(games)

    if count == 0:
        return {
            "games": 0,
            "genres": 0,
            "zero_review_pct": None,
            "median_reviews": None,
        }

    reviews = pd.to_numeric(
        games["source_reviews"],
        errors="coerce",
    )

    return {
        "games": count,
        "genres": len(genre_counts(games)),
        "zero_review_pct": 100 * reviews.eq(0).mean(),
        "median_reviews": float(reviews.median()),
    }


def top_games(games, metric="reviews", limit=15):
    """
    Rank titles without confusing different measures.

    reviews:
        Highest cumulative original-source reviews.

    rating:
        Highest original-source positive percentage,
        requiring >=100 recorded reviews.

    peak_ccu:
        Highest reported historical peak concurrent
        player count. Not annual player activity.
    """
    frame = games.copy()
    limit = max(1, int(limit))

    if metric == "reviews":
        frame["_rank_value"] = pd.to_numeric(
            frame["source_reviews"],
            errors="coerce",
        )

    elif metric == "rating":
        frame = frame.loc[
            frame["source_reviews"].ge(100)
        ].copy()

        frame["_rank_value"] = pd.to_numeric(
            frame["source_positive_pct"],
            errors="coerce",
        )

    elif metric == "peak_ccu":
        frame["_rank_value"] = pd.to_numeric(
            frame["peak_ccu"],
            errors="coerce",
        )

        # Zero often represents unavailable/unobserved
        # player activity in this source. Do not rank it
        # as a meaningful peak.
        frame = frame.loc[
            frame["_rank_value"].gt(0)
        ].copy()

    else:
        raise ValueError(
            f"Unsupported game-ranking metric: {metric}"
        )

    frame = frame.loc[
        frame["_rank_value"].notna()
    ]

    return (
        frame.sort_values(
            ["_rank_value", "source_reviews", "appID"],
            ascending=[False, False, True],
        )
        .head(limit)
        .drop(columns=["_rank_value"])
        .reset_index(drop=True)
    )


def genre_rank_evolution(games, years, top_n=8):
    """
    Prepare genre ranks for a later bump chart.

    Genres are selected by their combined game counts,
    then individually ranked within each year.
    """
    years = [int(y) for y in years]

    leading_genres = (
        genre_counts(games)
        .head(top_n)["genre"]
        .tolist()
    )

    rows = []

    for year in years:
        cohort = games.loc[
            games["release_year"].eq(year)
        ]

        annual = genre_counts(cohort)
        ranks = {
            genre: rank
            for rank, genre in enumerate(
                annual["genre"], start=1
            )
        }

        for genre in leading_genres:
            rows.append({
                "year": year,
                "genre": genre,
                "rank": ranks.get(genre, np.nan),
                "games": int(
                    annual.loc[
                        annual["genre"].eq(genre),
                        "games",
                    ].sum()
                ),
            })

    return pd.DataFrame(rows)
