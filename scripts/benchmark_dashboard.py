
"""
SteamScope 2.0 — Performance Benchmark

Measures analytics execution time for:
- The validated 2021–2024 research cohort
- The full available historical timeline

Run from project root:
    python scripts/benchmark_dashboard.py

Results:
    reports/performance_baseline.csv

This measures backend data operations, not browser
rendering time or Streamlit widget rerun overhead.
"""

from pathlib import Path
from time import perf_counter
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard"))

from core.explorer import filter_explorer
from core.genre_intelligence import (
    genre_memberships,
    genre_summary,
    games_in_genre,
)
from core.genre_connections import (
    genre_overlap_matrix,
    genre_overlaps,
)
from core.genre_studios import (
    genre_growth,
    studio_specialization,
)


DATA_PATH = (
    ROOT / "data/processed/dashboard_explorer_games.parquet"
)

OUTPUT_PATH = (
    ROOT / "reports/performance_baseline.csv"
)

COLUMNS = [
    "appID",
    "name",
    "release_year",
    "genre_list",
    "likely_playtest",
    "source_reviews",
    "source_positive_pct",
    "developer_list",
    "publisher_list",
]

results = []


def measure(scope, run, operation, function):
    start = perf_counter()
    result = function()
    elapsed = perf_counter() - start

    results.append({
        "scope": scope,
        "run": run,
        "operation": operation,
        "seconds": round(elapsed, 6),
    })

    print(
        f"  {operation:<30}"
        f"{elapsed:>9.4f} s"
    )

    return result


def benchmark_scope(data, scope_name, years):
    print()
    print("=" * 60)
    print(f" BENCHMARK: {scope_name}")
    print("=" * 60)

    # Execute twice to detect expensive repeated
    # calculations. These are NOT Streamlit cache hits.
    for run in (1, 2):
        print(f"\nRun {run}")

        games = measure(
            scope_name,
            run,
            "Filter release years",
            lambda: filter_explorer(
                data,
                years=years,
                include_playtests=False,
            ),
        )

        members = measure(
            scope_name,
            run,
            "Build genre memberships",
            lambda: genre_memberships(games),
        )

        summary = measure(
            scope_name,
            run,
            "Calculate genre leaderboard",
            lambda: genre_summary(games, members),
        )

        genres = summary.head(12)["genre"].tolist()

        if not genres:
            print("No genres found; skipping overlap tests.")
            continue

        primary_genre = (
            "Action"
            if "Action" in set(summary["genre"])
            else genres[0]
        )

        measure(
            scope_name,
            run,
            "Genre overlap matrix",
            lambda: genre_overlap_matrix(
                members, genres
            ),
        )

        measure(
            scope_name,
            run,
            "Connected genre ranking",
            lambda: genre_overlaps(
                members,
                primary_genre,
                len(games),
            ),
        )

        selected = measure(
            scope_name,
            run,
            "Select genre games",
            lambda: games_in_genre(
                games,
                members,
                primary_genre,
            ),
        )

        measure(
            scope_name,
            run,
            "Annual genre growth",
            lambda: genre_growth(
                games,
                primary_genre,
                years,
            ),
        )

        measure(
            scope_name,
            run,
            "Developer specialization",
            lambda: studio_specialization(
                games,
                selected,
                kind="Developers",
            ),
        )

        measure(
            scope_name,
            run,
            "Publisher specialization",
            lambda: studio_specialization(
                games,
                selected,
                kind="Publishers",
            ),
        )

        print(
            f"  Population: {len(games):,} games | "
            f"{len(members):,} genre associations"
        )

        if scope_name.startswith("Research"):
            assert len(games) == 53172
            assert len(summary) == 24


def main():
    if not DATA_PATH.is_file():
        raise FileNotFoundError(DATA_PATH)

    print("SteamScope 2.0 — Performance Benchmark")
    print(f"Dataset: {DATA_PATH.name}")

    data = measure(
        "Dataset",
        1,
        "Read Parquet",
        lambda: pd.read_parquet(
            DATA_PATH,
            columns=COLUMNS,
        ),
    )

    assert len(data) == 124146

    available_years = sorted({
        int(y)
        for y in pd.to_numeric(
            data["release_year"],
            errors="coerce",
        ).dropna()
        if int(y) > 0
    })

    benchmark_scope(
        data,
        "Research 2021-2024",
        [2021, 2022, 2023, 2024],
    )

    benchmark_scope(
        data,
        "Full history",
        available_years,
    )

    report = pd.DataFrame(results)

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    report.to_csv(
        OUTPUT_PATH,
        index=False,
    )

    print()
    print("=" * 60)
    print(" SLOWEST OPERATIONS")
    print("=" * 60)

    slowest = (
        report.loc[
            report["scope"].ne("Dataset")
        ]
        .groupby(["scope", "operation"])[
            "seconds"
        ]
        .mean()
        .sort_values(ascending=False)
        .head(10)
    )

    print(slowest.round(4).to_string())

    print()
    print(f"Saved: {OUTPUT_PATH}")
    print("BENCHMARK COMPLETED")


if __name__ == "__main__":
    main()
