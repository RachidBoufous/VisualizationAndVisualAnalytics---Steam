"""Platform support by release cohort in the prepared Steam snapshot."""

import pandas as pd

PLATFORMS = {"Windows": "windows", "macOS": "mac", "Linux": "linux"}


def platform_release_trends(games, years):
    """Count distinct releases supporting each OS; OS categories can overlap."""
    columns = ["year", "platform", "games", "cohort_games", "share_pct"]
    selected = sorted({int(year) for year in years})
    if not selected:
        return pd.DataFrame(columns=columns)
    scoped = games.loc[games["release_year"].isin(selected)].drop_duplicates("appID").copy()
    records = []
    for year in range(selected[0], selected[-1] + 1):
        if year not in selected:
            for name in PLATFORMS:
                records.append({"year": year, "platform": name, "games": None, "cohort_games": None, "share_pct": None})
            continue
        cohort = scoped.loc[scoped["release_year"].eq(year)]
        total = len(cohort)
        for name, column in PLATFORMS.items():
            count = int(cohort[column].fillna(False).astype(bool).sum())
            records.append({"year": year, "platform": name, "games": count, "cohort_games": total, "share_pct": 100 * count / total if total else None})
    return pd.DataFrame(records, columns=columns)
