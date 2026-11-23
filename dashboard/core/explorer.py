
"""
SteamScope 2.0 — Game Explorer Engine

Pure Pandas functions for coordinated exploration.
No Streamlit widgets and no modification of source data.
"""

import calendar

import numpy as np
import pandas as pd


REVIEW_BANDS = [
    "0 reviews",
    "1-9",
    "10-99",
    "100-999",
    "1000+",
]

MONTH_NAMES = [
    calendar.month_abbr[i] for i in range(1, 13)
]

PLATFORM_COLUMNS = {
    "Windows": "windows",
    "macOS": "mac",
    "Linux": "linux",
}

REQUIRED_COLUMNS = {
    "appID", "name", "release_year", "release_month",
    "genre_list", "review_stratum", "source_reviews",
    "source_positive_pct", "source_positive",
    "source_negative", "likely_playtest",
    "windows", "mac", "linux",
}


def validate_explorer_data(games):
    missing = REQUIRED_COLUMNS - set(games.columns)

    if missing:
        raise ValueError(
            f"Missing explorer columns: {sorted(missing)}"
        )

    if not games["appID"].is_unique:
        raise ValueError("Duplicate Steam appIDs detected.")

    if games["source_reviews"].lt(0).any():
        raise ValueError("Negative review counts detected.")

    return True


def has_genre(value, genre):
    if isinstance(value, (list, tuple, np.ndarray)):
        return genre in value
    return False


def filter_explorer(
    games,
    years=None,
    include_playtests=False,
    genre=None,
    month=None,
    review_band=None,
    platforms=None,
    search="",
):
    """
    Apply AND filtering across different dimensions.

    Genres overlap, but a single selected genre is
    interpreted as membership in that label.

    Multiple selected platforms use ANY matching
    platform support.
    """

    mask = pd.Series(True, index=games.index)

    if years is not None:
        mask &= games["release_year"].isin(years)

    if not include_playtests:
        mask &= ~games["likely_playtest"].fillna(
            False
        ).astype(bool)

    if genre:
        mask &= games["genre_list"].apply(
            lambda value: has_genre(value, genre)
        )

    if month is not None:
        mask &= games["release_month"].eq(
            int(month)
        ).fillna(False)

    if review_band:
        mask &= games["review_stratum"].eq(
            review_band
        ).fillna(False)

    if platforms:
        columns = [
            PLATFORM_COLUMNS[label]
            for label in platforms
        ]

        mask &= (
            games[columns]
            .fillna(False)
            .astype(bool)
            .any(axis=1)
        )

    search = str(search).strip()

    if search:
        title_match = (
            games["name"]
            .astype("string")
            .str.contains(
                search,
                case=False,
                regex=False,
                na=False,
            )
        )

        id_match = (
            games["appID"]
            .astype("string")
            .str.contains(
                search,
                case=False,
                regex=False,
                na=False,
            )
        )

        mask &= title_match | id_match

    return games.loc[mask.fillna(False)].copy()


def count_genres(games):
    """Count unique games carrying each genre label."""

    records = (
        games[["appID", "genre_list"]]
        .explode("genre_list", ignore_index=True)
        .rename(columns={"genre_list": "genre"})
        .dropna(subset=["genre"])
        .drop_duplicates(["appID", "genre"])
    )

    result = (
        records.groupby("genre")
        .size()
        .rename("games")
        .reset_index()
        .sort_values(
            ["games", "genre"],
            ascending=[False, True],
        )
        .reset_index(drop=True)
    )

    return result


def count_months(games):
    """Return all 12 months, including zero-count months."""

    counts = (
        games["release_month"]
        .value_counts()
        .reindex(range(1, 13), fill_value=0)
    )

    return pd.DataFrame({
        "month": list(range(1, 13)),
        "label": MONTH_NAMES,
        "games": counts.to_numpy(dtype=int),
    })


def count_review_bands(games):
    """Return the five original-source review strata."""

    counts = (
        games["review_stratum"]
        .value_counts()
        .reindex(REVIEW_BANDS, fill_value=0)
    )

    return pd.DataFrame({
        "band": REVIEW_BANDS,
        "games": counts.to_numpy(dtype=int),
    })


def count_years(games):
    """Annual release counts for the current selection."""

    result = (
        games.groupby("release_year")
        .size()
        .rename("games")
        .reset_index()
        .sort_values("release_year")
    )

    return result


def positivity_distribution(games, minimum_reviews=10):
    """
    Return a pre-aggregated review-positivity histogram.

    Games with insufficient reviews are excluded.
    Percentages are based on original-source reviews.
    """

    eligible = games.loc[
        games["source_reviews"].ge(minimum_reviews)
        & games["source_positive_pct"].notna()
    ]

    bins = np.linspace(0, 100, 21)

    values = pd.to_numeric(
        eligible["source_positive_pct"],
        errors="coerce",
    ).dropna().to_numpy(dtype=float)

    hist, edges = np.histogram(values, bins=bins)

    return pd.DataFrame({
        "label": [
            f"{edges[i]:.0f}–{edges[i+1]:.0f}%"
            for i in range(len(hist))
        ],
        "games": hist,
    }), len(eligible)
