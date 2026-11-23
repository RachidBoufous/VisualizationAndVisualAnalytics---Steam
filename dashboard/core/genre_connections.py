
"""
SteamScope 2.0 — Genre Connections Analytics

Pure Pandas implementation.

Features:
- Genre co-occurrence counts
- Conditional overlap percentages
- Jaccard similarity
- Genre overlap matrix
- Exact game-population intersections

All genres are multi-label and non-exclusive.
"""

import numpy as np
import pandas as pd


REGION_MODES = ("Both", "A only", "B only", "Either")


def membership_sets(memberships):
    """Map each genre to its unique Steam appIDs."""

    if memberships.empty:
        return {}

    return {
        str(genre): set(group["appID"].astype(str))
        for genre, group in memberships.groupby(
            "genre", observed=True
        )
    }



def genre_overlaps(memberships, primary, population_size):
    """
    Calculate genre connections through vectorized
    grouping and membership filtering.

    Preserves the original output columns and metrics.
    """

    columns = [
        "genre",
        "shared_games",
        "pct_of_primary",
        "pct_of_other",
        "jaccard_pct",
        "lift",
    ]

    if memberships.empty or population_size <= 0:
        return pd.DataFrame(columns=columns)

    data = memberships[
        ["appID", "genre"]
    ].dropna().copy()

    data["appID"] = data["appID"].astype(str)
    data["genre"] = data["genre"].astype(str)

    data = data.drop_duplicates(
        ["appID", "genre"]
    )

    # All game counts per genre.
    totals = data.groupby("genre")[
        "appID"
    ].size()

    if primary not in totals.index:
        return pd.DataFrame(columns=columns)

    primary_count = int(totals.loc[primary])

    primary_ids = data.loc[
        data["genre"].eq(primary),
        "appID",
    ]

    # Find all genre memberships belonging to
    # games that carry the primary genre.
    shared_memberships = data.loc[
        data["appID"].isin(primary_ids)
    ]

    shared_counts = (
        shared_memberships
        .groupby("genre")["appID"]
        .size()
    )

    other_totals = totals.drop(primary)

    shared = shared_counts.reindex(
        other_totals.index,
        fill_value=0,
    )

    union = (
        primary_count
        + other_totals
        - shared
    )

    expected = (
        primary_count
        * other_totals
        / population_size
    )

    result = pd.DataFrame({
        "shared_games": shared,
        "pct_of_primary": (
            100 * shared / primary_count
        ),
        "pct_of_other": (
            100 * shared / other_totals
        ),
        "jaccard_pct": (
            100 * shared / union
        ),
        "lift": (
            shared / expected
        ),
    })

    result = result.reset_index()

    return (
        result[columns]
        .sort_values(
            ["shared_games", "genre"],
            ascending=[False, True],
        )
        .reset_index(drop=True)
    )



def genre_overlap_matrix(memberships, genres):
    """
    Calculate genre co-occurrence using vectorized
    matrix multiplication rather than repeated sets.

    Returns:
        counts: shared game counts
        jaccard: intersection / union percentages

    Each game contributes at most once per genre.
    """

    genres = list(dict.fromkeys(genres))

    if not genres or memberships.empty:
        return (
            pd.DataFrame(
                0, index=genres, columns=genres,
                dtype=int,
            ),
            pd.DataFrame(
                np.nan, index=genres, columns=genres,
                dtype=float,
            ),
        )

    data = memberships.loc[
        memberships["genre"].isin(genres),
        ["appID", "genre"],
    ].dropna().copy()

    data["appID"] = data["appID"].astype(str)
    data["genre"] = data["genre"].astype(str)

    # Multi-label associations must remain unique.
    data = data.drop_duplicates(
        ["appID", "genre"]
    )

    if data.empty:
        return (
            pd.DataFrame(
                0, index=genres, columns=genres,
                dtype=int,
            ),
            pd.DataFrame(
                np.nan, index=genres, columns=genres,
                dtype=float,
            ),
        )

    app_codes, app_ids = pd.factorize(
        data["appID"],
        sort=False,
    )

    genre_codes = pd.Index(genres).get_indexer(
        data["genre"]
    )

    valid = (
        (app_codes >= 0)
        & (genre_codes >= 0)
    )

    # Rows = games, columns = genres.
    # 1.0 means that game carries that genre.
    presence = np.zeros(
        (len(app_ids), len(genres)),
        dtype=np.float64,
    )

    presence[
        app_codes[valid],
        genre_codes[valid],
    ] = 1.0

    # Matrix multiplication counts shared games.
    shared = (
        presence.T @ presence
    ).astype(np.int64)

    # |A union B| = |A| + |B| - |A intersection B|
    totals = np.diag(shared)

    unions = (
        totals[:, None]
        + totals[None, :]
        - shared
    )

    similarities = np.full(
        shared.shape,
        np.nan,
        dtype=float,
    )

    np.divide(
        shared * 100.0,
        unions,
        out=similarities,
        where=unions > 0,
    )

    counts = pd.DataFrame(
        shared,
        index=genres,
        columns=genres,
    )

    jaccard = pd.DataFrame(
        similarities,
        index=genres,
        columns=genres,
    )

    return counts, jaccard


def genre_pair_regions(memberships, genre_a, genre_b):
    """
    Calculate mutually exclusive regions.

    A only means A but not B. A game can still carry
    other unrelated genre labels.
    """

    groups = membership_sets(memberships)

    a_ids = groups.get(genre_a, set())
    b_ids = groups.get(genre_b, set())

    both = a_ids & b_ids
    a_only = a_ids - b_ids
    b_only = b_ids - a_ids

    return {
        "Both": both,
        "A only": a_only,
        "B only": b_only,
        "Either": a_ids | b_ids,
    }


def select_genre_region(
    games,
    memberships,
    genre_a,
    genre_b,
    mode="Both",
):
    """Return actual game records from a selected region."""

    if mode not in REGION_MODES:
        raise ValueError(f"Unknown overlap mode: {mode}")

    if genre_a == genre_b:
        raise ValueError("Choose two different genres.")

    regions = genre_pair_regions(
        memberships,
        genre_a,
        genre_b,
    )

    selected_ids = regions[mode]

    return games.loc[
        games["appID"].astype(str).isin(selected_ids)
    ].copy()
