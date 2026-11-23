
"""
SteamScope 2.0 — Studio & Platform Analytics

Pure Pandas operations. No Streamlit dependencies.

Studio counts are non-exclusive: a game with multiple
developers or publishers contributes to each associated
studio's portfolio.
"""

import numpy as np
import pandas as pd


STUDIO_COLUMNS = {
    "Developers": "developer_list",
    "Publishers": "publisher_list",
}

PLATFORM_COLUMNS = {
    "Windows": "windows",
    "macOS": "mac",
    "Linux": "linux",
}


def labels(value):
    """Normalize array-like labels without inventing data."""

    if isinstance(value, np.ndarray):
        value = value.tolist()

    if not isinstance(value, (list, tuple, set)):
        return []

    result = []

    for item in value:
        if item is None:
            continue

        name = str(item).strip()

        if name and name not in result:
            result.append(name)

    return result


def studio_ranking(games, kind="Developers"):
    """
    Rank developers or publishers by unique games.

    Counts are based on game associations, not sales.
    """

    if kind not in STUDIO_COLUMNS:
        raise ValueError(f"Unknown studio type: {kind}")

    column = STUDIO_COLUMNS[kind]

    if games.empty:
        return pd.DataFrame(
            columns=[
                "studio", "games",
                "total_reviews", "zero_review_pct",
            ]
        )

    records = (
        games[["appID", "source_reviews", column]]
        .explode(column, ignore_index=True)
        .rename(columns={column: "studio"})
    )

    records["studio"] = (
        records["studio"].astype("string").str.strip()
    )

    records = records.loc[
        records["studio"].notna()
        & records["studio"].ne("")
    ].drop_duplicates(
        ["appID", "studio"]
    )

    result = (
        records.groupby("studio", observed=True)
        .agg(
            games=("appID", "nunique"),
            total_reviews=("source_reviews", "sum"),
            zero_review_pct=(
                "source_reviews",
                lambda x: 100 * x.eq(0).mean(),
            ),
        )
        .reset_index()
        .sort_values(
            ["games", "studio"],
            ascending=[False, True],
        )
        .reset_index(drop=True)
    )

    return result


def filter_studio(games, kind, studio):
    """Select games associated with one named studio."""

    if not studio:
        return games.copy()

    if kind not in STUDIO_COLUMNS:
        raise ValueError(f"Unknown studio type: {kind}")

    column = STUDIO_COLUMNS[kind]

    mask = games[column].apply(
        lambda value: studio in labels(value)
    )

    return games.loc[mask].copy()


def platform_counts(games):
    """
    Count games supporting each operating system.

    Support flags overlap: a game may support several.
    """

    rows = []
    total = len(games)

    for name, column in PLATFORM_COLUMNS.items():
        count = int(
            games[column]
            .fillna(False)
            .astype(bool)
            .sum()
        )

        rows.append({
            "platform": name,
            "games": count,
            "share_pct": (
                100 * count / total if total else 0.0
            ),
        })

    return pd.DataFrame(rows)


def filter_platform(games, platform=None):
    """Require support for one selected operating system."""

    if platform is None:
        return games.copy()

    if platform not in PLATFORM_COLUMNS:
        raise ValueError(
            f"Unknown operating system: {platform}"
        )

    column = PLATFORM_COLUMNS[platform]

    mask = (
        games[column]
        .fillna(False)
        .astype(bool)
    )

    return games.loc[mask].copy()


def platform_combinations(games):
    """
    Count mutually exclusive operating-system
    combinations such as Windows + Linux.
    """

    if games.empty:
        return pd.DataFrame(
            columns=["combination", "games", "share_pct"]
        )

    flags = (
        games[list(PLATFORM_COLUMNS.values())]
        .fillna(False)
        .astype(bool)
    )

    combinations = flags.apply(
        lambda row: (
            " + ".join(
                name
                for name, column in PLATFORM_COLUMNS.items()
                if row[column]
            )
            or "No listed support"
        ),
        axis=1,
    )

    counts = (
        combinations.value_counts()
        .rename_axis("combination")
        .reset_index(name="games")
    )

    counts["share_pct"] = (
        100 * counts["games"] / len(games)
    )

    return counts


def filter_studio_platform(
    games,
    kind="Developers",
    studio=None,
    platform=None,
):
    """Apply studio AND operating-system conditions."""

    result = filter_studio(
        games,
        kind=kind,
        studio=studio,
    )

    return filter_platform(
        result,
        platform=platform,
    )
