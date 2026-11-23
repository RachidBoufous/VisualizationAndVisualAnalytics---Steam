
"""
SteamScope 2.0 — Genre Growth & Studio Specialization

Pure Pandas analytics.

- Genre release counts and annual catalog shares
- Developer/publisher portfolio sizes
- Studio specialization in a selected game population

All calculations respect the caller's year scope.
"""

import numpy as np
import pandas as pd


STUDIO_FIELDS = {
    "Developers": "developer_list",
    "Publishers": "publisher_list",
}


def has_genre(value, genre):
    if isinstance(value, (list, tuple, np.ndarray)):
        return genre in value
    return False


def genre_growth(games, genre, years):
    """
    Genre releases by year, with denominators.

    Share (%) = games with genre / all releases in year.

    Zero-review rates are undefined when the selected
    genre has no games in a given year.
    """

    years = sorted({int(y) for y in years})

    if not years:
        return pd.DataFrame(columns=[
            "year", "all_games", "genre_games",
            "genre_share_pct", "zero_review_pct",
        ])

    scoped = games.loc[
        games["release_year"].isin(years)
    ].copy()

    matched = scoped.loc[
        scoped["genre_list"].apply(
            lambda labels: has_genre(labels, genre)
        )
    ]

    totals = (
        scoped.groupby("release_year")
        .size()
        .reindex(years, fill_value=0)
    )

    genre_totals = (
        matched.groupby("release_year")
        .size()
        .reindex(years, fill_value=0)
    )

    zero_counts = (
        matched.loc[
            matched["source_reviews"].eq(0)
        ]
        .groupby("release_year")
        .size()
        .reindex(years, fill_value=0)
    )

    result = pd.DataFrame({
        "year": years,
        "all_games": totals.to_numpy(dtype=int),
        "genre_games": genre_totals.to_numpy(dtype=int),
        "zero_games": zero_counts.to_numpy(dtype=int),
    })

    result["genre_share_pct"] = (
        100 * result["genre_games"]
        / result["all_games"].replace(0, np.nan)
    )

    result["zero_review_pct"] = (
        100 * result["zero_games"]
        / result["genre_games"].replace(0, np.nan)
    )

    return result.drop(columns="zero_games")



def studio_specialization(
    all_games,
    selected_games,
    kind="Developers",
):
    """
    Calculate studio specialization using one
    grouped aggregation.

    Each game-studio association is counted once.

    portfolio_games:
        All studio games within the current year scope.

    matching_games:
        Studio games belonging to the selected population.

    specialization_pct:
        Matching games / studio portfolio games.

    contribution_pct:
        Matching games / selected population games.
    """

    if kind not in STUDIO_FIELDS:
        raise ValueError(
            f"Invalid studio type: {kind}"
        )

    columns = [
        "studio",
        "portfolio_games",
        "matching_games",
        "specialization_pct",
        "contribution_pct",
    ]

    if all_games.empty or selected_games.empty:
        return pd.DataFrame(columns=columns)

    field = STUDIO_FIELDS[kind]

    # Build studio-game associations.
    associations = (
        all_games[["appID", field]]
        .explode(field, ignore_index=True)
        .rename(columns={field: "studio"})
    )

    associations["appID"] = (
        associations["appID"].astype(str)
    )

    associations["studio"] = (
        associations["studio"]
        .astype("string")
        .str.strip()
    )

    associations = associations.loc[
        associations["studio"].notna()
        & associations["studio"].ne("")
    ].drop_duplicates(
        ["appID", "studio"]
    ).copy()

    if associations.empty:
        return pd.DataFrame(columns=columns)

    # Identify which games belong to the selection.
    selected_ids = set(
        selected_games["appID"].astype(str)
    )

    associations["_matches"] = (
        associations["appID"]
        .isin(selected_ids)
        .astype("int8")
    )

    # One groupby produces both portfolio and
    # matching-population counts.
    result = (
        associations
        .groupby("studio", observed=True)
        .agg(
            portfolio_games=("appID", "size"),
            matching_games=("_matches", "sum"),
        )
        .reset_index()
    )

    result = result.loc[
        result["matching_games"].gt(0)
    ].copy()

    result["portfolio_games"] = (
        result["portfolio_games"].astype(int)
    )

    result["matching_games"] = (
        result["matching_games"].astype(int)
    )

    result["specialization_pct"] = (
        100
        * result["matching_games"]
        / result["portfolio_games"]
    )

    result["contribution_pct"] = (
        100
        * result["matching_games"]
        / len(selected_games)
    )

    return (
        result[columns]
        .sort_values(
            ["matching_games", "studio"],
            ascending=[False, True],
        )
        .reset_index(drop=True)
    )
