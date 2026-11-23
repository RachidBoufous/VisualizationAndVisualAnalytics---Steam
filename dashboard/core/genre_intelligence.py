
"""
SteamScope 2.0 — Genre Intelligence Engine

Reusable analytical functions.

Important:
- Steam genre labels are non-exclusive.
- Counts are unique games within each genre.
- Zero-review games have undefined review positivity.
- No years are hardcoded.
"""

import numpy as np
import pandas as pd


def genre_memberships(games):
    """Create one game-genre association per row."""

    columns = [
        "appID", "release_year", "source_reviews",
        "source_positive_pct", "genre_list",
    ]

    result = (
        games[columns]
        .explode("genre_list", ignore_index=True)
        .rename(columns={"genre_list": "genre"})
    )

    result["genre"] = (
        result["genre"].astype("string").str.strip()
    )

    result = (
        result.loc[
            result["genre"].notna()
            & result["genre"].ne("")
        ]
        .drop_duplicates(["appID", "genre"])
        .reset_index(drop=True)
    )

    return result


def genre_summary(games, memberships):
    """
    Summarize all available genre labels.

    The denominator for genre share is the number of
    distinct games in the selected population.

    Median positive-review percentage is calculated
    only for games with 10+ source reviews.
    """

    columns = [
        "genre", "games", "share_pct",
        "zero_review_pct", "median_reviews",
        "rated_games", "median_positive_pct",
    ]

    if games.empty or memberships.empty:
        return pd.DataFrame(columns=columns)

    data = memberships.copy()

    data["_rated_positive"] = (
        data["source_positive_pct"].where(
            data["source_reviews"].ge(10)
        )
    )

    result = (
        data.groupby("genre")
        .agg(
            games=("appID", "nunique"),
            zero_games=(
                "source_reviews",
                lambda s: int(s.eq(0).sum()),
            ),
            median_reviews=(
                "source_reviews", "median"
            ),
            rated_games=(
                "_rated_positive", "count"
            ),
            median_positive_pct=(
                "_rated_positive", "median"
            ),
        )
        .reset_index()
    )

    result["share_pct"] = (
        100 * result["games"] / len(games)
    )

    result["zero_review_pct"] = (
        100 * result["zero_games"] / result["games"]
    )

    return (
        result[columns]
        .sort_values(
            ["games", "genre"],
            ascending=[False, True],
        )
        .reset_index(drop=True)
    )


def genre_year_matrix(
    games,
    memberships,
    genres,
    years,
    measure="Games",
):
    """
    Return genre-by-year values and raw game counts.

    Supported measures:
    - Games
    - Share of annual releases (%)
    - Zero-review rate (%)

    A missing genre/year combination has zero games.
    Its zero-review rate is undefined, not zero.
    """

    genres = list(genres)
    years = [int(y) for y in years]

    relevant = memberships.loc[
        memberships["genre"].isin(genres)
        & memberships["release_year"].isin(years)
    ]

    counts = (
        relevant.groupby(["genre", "release_year"])
        .size()
        .unstack(fill_value=0)
        .reindex(
            index=genres,
            columns=years,
            fill_value=0,
        )
        .astype(int)
    )

    if measure == "Games":
        values = counts.astype(float)

    elif measure == "Share of annual releases (%)":
        totals = (
            games.groupby("release_year")
            .size()
            .reindex(years, fill_value=0)
        )

        values = (
            counts.div(
                totals.replace(0, np.nan),
                axis="columns",
            ) * 100
        )

    elif measure == "Zero-review rate (%)":
        zero_counts = (
            relevant.loc[
                relevant["source_reviews"].eq(0)
            ]
            .groupby(["genre", "release_year"])
            .size()
            .unstack(fill_value=0)
            .reindex(
                index=genres,
                columns=years,
                fill_value=0,
            )
        )

        values = (
            100 * zero_counts
            / counts.replace(0, np.nan)
        )

    else:
        raise ValueError(
            f"Unsupported genre heatmap measure: {measure}"
        )

    return values.astype(float), counts


def games_in_genre(games, memberships, genre):
    """Return actual records associated with one genre."""

    if not genre:
        return games.copy()

    app_ids = memberships.loc[
        memberships["genre"].eq(genre),
        "appID",
    ]

    return games.loc[
        games["appID"].isin(app_ids)
    ].copy()


def review_ecdf(games):
    """
    Return a compressed empirical CDF of recorded
    reviews, including zero-review games.
    """

    values = (
        pd.to_numeric(
            games["source_reviews"],
            errors="coerce",
        )
        .dropna()
        .to_numpy(dtype=float)
    )

    if not len(values):
        return pd.DataFrame(
            columns=["reviews", "cumulative_pct"]
        )

    values = np.maximum(values, 0)

    unique, frequencies = np.unique(
        values,
        return_counts=True,
    )

    cumulative = (
        100 * np.cumsum(frequencies)
        / frequencies.sum()
    )

    return pd.DataFrame({
        "reviews": unique,
        "cumulative_pct": cumulative,
    })
