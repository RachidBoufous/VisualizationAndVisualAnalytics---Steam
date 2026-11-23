
"""
SteamScope — Reusable statistical calculations.

All functions operate on supplied observations.
They do not load data or depend on Streamlit.
"""

import math

import numpy as np
import pandas as pd


def _numeric(values):
    """Convert values to a float array, preserving missing values."""
    return pd.to_numeric(
        pd.Series(values),
        errors="coerce",
    ).to_numpy(dtype=float, na_value=np.nan)


def _reviews(values):
    """Validate nonnegative, finite review counts."""
    x = _numeric(values)

    if len(x) == 0:
        raise ValueError("Review data is empty.")

    if not np.isfinite(x).all():
        raise ValueError("Review counts contain missing/invalid values.")

    if (x < 0).any():
        raise ValueError("Review counts cannot be negative.")

    return x


def gini_coefficient(values):
    """
    Calculate the unweighted Gini coefficient.

    Returns NaN if total recorded reviews are zero.
    """
    x = np.sort(_reviews(values))
    n = len(x)
    total = x.sum()

    if total == 0:
        return np.nan

    ranks = np.arange(1, n + 1)

    gini = (
        2 * np.dot(ranks, x) / (n * total)
        - (n + 1) / n
    )

    return float(np.clip(gini, 0, 1))


def lorenz_curve(values):
    """
    Return cumulative game share and cumulative review share.

    Both axes range from 0 to 1.
    """
    x = np.sort(_reviews(values))
    total = x.sum()
    n = len(x)

    cumulative_games = np.arange(n + 1) / n

    if total == 0:
        cumulative_reviews = np.full(n + 1, np.nan)
        cumulative_reviews[0] = 0.0
    else:
        cumulative_reviews = np.concatenate([
            [0.0],
            np.cumsum(x) / total,
        ])

    return pd.DataFrame({
        "game_share": cumulative_games,
        "review_share": cumulative_reviews,
    })


def top_review_share(values, top_pct=1.0):
    """
    Percentage of reviews captured by the top X% of games.

    Uses fractional boundary weighting to represent the
    requested percentage exactly.

    Example:
    1% of 18,074 games = 180.74 games, not 181.
    """
    x = np.sort(_reviews(values))[::-1]
    n = len(x)
    total = x.sum()

    if not 0 <= top_pct <= 100:
        raise ValueError("top_pct must be between 0 and 100.")

    if total == 0:
        return np.nan

    requested = n * (top_pct / 100)

    whole = int(math.floor(requested))
    fraction = requested - whole

    selected_reviews = x[:whole].sum()

    if whole < n:
        selected_reviews += fraction * x[whole]

    return float(100 * selected_reviews / total)


def exclude_top_games(values, exclude_pct=1.0):
    """
    Remove the highest-reviewed X% of games.

    Exclusion uses CEIL because whole games must be removed.

    Returns:
        remaining_reviews
        number_removed
        percentage_of_reviews_removed
    """
    x = np.sort(_reviews(values))
    n = len(x)
    total = x.sum()

    if not 0 <= exclude_pct < 100:
        raise ValueError(
            "exclude_pct must be at least 0 and below 100."
        )

    removed_n = int(math.ceil(n * exclude_pct / 100))

    if removed_n == 0:
        return x, 0, 0.0

    remaining = x[:n - removed_n]
    removed = x[n - removed_n:]

    removed_share = (
        100 * removed.sum() / total
        if total > 0 else np.nan
    )

    return remaining, removed_n, float(removed_share)


def weighted_median(values, weights):
    """Median using positive sampling weights."""
    x = _numeric(values)
    w = _numeric(weights)

    if len(x) != len(w):
        raise ValueError("Values and weights differ in length.")

    valid = (
        np.isfinite(x)
        & np.isfinite(w)
        & (w > 0)
    )

    x = x[valid]
    w = w[valid]

    if len(x) == 0:
        return np.nan

    order = np.argsort(x)
    x = x[order]
    w = w[order]

    midpoint = w.sum() / 2
    position = np.searchsorted(
        np.cumsum(w), midpoint, side="left"
    )

    return float(x[position])


def weighted_percentage(indicator, weights):
    """
    Weighted percentage of observations with indicator == 1.

    Missing indicators are excluded from the denominator.
    """
    y = _numeric(indicator)
    w = _numeric(weights)

    if len(y) != len(w):
        raise ValueError("Indicator and weights differ in length.")

    valid = (
        np.isfinite(y)
        & np.isfinite(w)
        & (w > 0)
    )

    if not valid.any():
        return np.nan

    if not np.isin(y[valid], [0, 1]).all():
        raise ValueError("Indicator must contain only 0 or 1.")

    return float(
        100 * np.dot(y[valid], w[valid]) / w[valid].sum()
    )


def summarize_reviews(values, exclude_pct=1.0):
    """
    Compute the core concentration metrics for one game group.

    top_1_pct_share uses the exact fractional top 1%.
    Exclusion removes whole games using CEIL.
    """
    x = _reviews(values)

    remaining, removed_n, removed_share = exclude_top_games(
        x, exclude_pct=exclude_pct
    )

    return {
        "games": len(x),
        "total_reviews": float(x.sum()),
        "zero_review_pct": float(100 * np.mean(x == 0)),
        "median_reviews": float(np.median(x)),
        "top_1_pct_share": top_review_share(x, 1.0),
        "gini_all": gini_coefficient(x),
        "games_removed": removed_n,
        "reviews_removed_pct": removed_share,
        "gini_after_exclusion": gini_coefficient(remaining),
    }
