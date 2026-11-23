
# SteamScope 2.0

**Interactive Steam Game Discovery and Visual Analytics**

SteamScope is a Python-based visual analytics dashboard built with Streamlit, Pandas, NumPy and Plotly.

The project examines the Steam games catalog through interactive exploration of release patterns, genre composition, review attention, prices, developer/publisher portfolios and platform availability.

## Project Objectives

SteamScope addresses questions such as:

- How has the number of Steam releases changed over time?
- Which genres are most common, and how do they overlap?
- How concentrated is recorded review attention?
- What distinguishes highly reviewed games from low-visibility titles?
- How do developers and publishers specialize in particular genres?
- How can users investigate individual games behind aggregate patterns?

## Dataset

The project's original catalog source is the [FronkonGames Steam Games Dataset](https://huggingface.co/datasets/FronkonGames/steam-games-dataset).

A subset of 15,000 games released during 2021–2025 was additionally processed using Steam-related API data.

### Validated Local Data

| Dataset | Games | Purpose |
|---|---:|---|
| Full source catalog | 124,146 | Historical catalog exploration |
| Main research population | 53,172 | 2021–2024 analysis excluding likely Playtests |
| Enriched sample | 15,000 | Additional store, review and player-snapshot attributes |
| Price & Reception analytical sample | 10,899 | Validated price-related research |

The local source snapshot covers 1997–2026, with 30 distinct recorded release years.

**Reproducibility note:** The public source dataset is updated over time. Downloading its latest version may not reproduce these exact validated counts. Reproducing the published results requires the corresponding source snapshot and prepared data files.

## Dashboard Pages

### Explore Steam

**Steam Universe**

Explore release-year trends, monthly release patterns, genre rankings, release calendars and individual games.

**Game Explorer**

Search, filter and inspect games using review distributions, genres, studios, platform support and linked interactive selections.

**Genre Intelligence**

Investigate genre popularity, historical growth, genre intersections, review distributions, developer/publisher specialization and exact game populations.

### Research & Insights

**Market Pulse** — Release patterns and catalog growth.

**Attention Atlas** — Review concentration and visibility inequality.

**Genre Research** — Validated genre-level statistical comparisons.

**Price & Reception** — Relationships between pricing and recorded reviews using the enriched sample.

**Methodology** — Data provenance, processing choices and analytical limitations.

## Key Interactive Features

- Shared global release-year selection
- Linked genre, year and month filtering
- Genre-overlap and co-occurrence analysis
- Developer and publisher specialization
- Platform and review-distribution exploration
- Game-level inspection and CSV export
- Cross-page population transfers
- Resettable local investigation state

## Installation

Clone or obtain the project repository and open a terminal in its root directory.

Create a virtual environment:

```bash
python -m venv .env
```

Activate it on Windows Git Bash:

```bash
source .env/Scripts/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Local Windows Workspace

Open the parent jupyter folder as the workspace and run the dashboard and numbered notebooks from this SteamScope project folder. If the existing Python environment lives in the parent folder, launch the dashboard from PowerShell with:

```powershell
& ../.env/Scripts/python.exe -m streamlit run dashboard/app.py
```

Activate that same Python environment in Git Bash before running the preflight documented below.

| Location | Purpose |
|---|---|
| dashboard/ | Streamlit entry point, dashboard pages, analytics code, and dashboard inputs |
| data/raw/ and data/processed/ | Source snapshot and validated analysis and dashboard datasets |
| data/sample/ and data/cache/ | Sample and collection snapshots |
| scripts/ | Preparation, audit, benchmark, and validation scripts |
| Numbered notebooks | Research workflow, run from this project folder |
| reports/research/ | Research tables and figures used by later notebooks |
| reports/ and exports/ | Benchmark reports and HTML exports |
| Parent jupyter folder | Python environment, collection workspace, and dated archives |

Notebooks 03 through 05 use the snapshots under data/raw/ and data/processed/. Start their kernels with this project folder as the working directory. Research tables and figures are read and written under reports/research/. Notebook 04 writes its analysis-ready Parquet to data/processed/.

Run the collectors and their diagnostics from the sibling collection/ folder. The scripts and collection inputs live together there, including the writable SQLite database and the JSONL cache used by notebook 00. Use the prepared project snapshots for dashboard validation.

## Required Data Files

The application requires its locally prepared Parquet datasets.

Place the following files in `data/processed/`:

```text
dashboard_explorer_games.parquet
dashboard_full_games.parquet
dashboard_enriched_games.parquet
```

The application will not work completely without the required data files.

If the repository excludes large data files, they must be supplied or reconstructed from the corresponding source snapshot before launching the application.

## Running the Dashboard

From the project root:

```bash
python -m streamlit run dashboard/app.py
```

Open the local address displayed by Streamlit.

## Validation

Run the project's automated preflight checks:

```bash
bash scripts/preflight.sh
```

The preflight procedure checks Python syntax, undefined names, dataset integrity and regression tests.

To run the performance benchmark:

```bash
python scripts/benchmark_dashboard.py
```

Benchmark output is saved under `reports/`.

## Methodological Considerations

**Genre labels are non-exclusive.**

A game may be assigned multiple genres. Genre shares therefore should not be summed as though the categories were mutually exclusive.

**Review counts are cumulative snapshots.**

Recorded review totals represent observations at data-collection time. They are not complete historical time series of review activity.

**Release cohorts differ in age.**

Older games have had more time to accumulate reviews. Comparisons across release years require appropriate interpretation.

**Unreviewed does not mean negatively reviewed.**

Games with zero recorded reviews have undefined review positivity and must not be assigned a 0% positive-review score.

**The enriched sample has coverage limitations.**

The 15,000-game sample should not be assumed to represent every Steam release or every blockbuster. Missing or unavailable API observations can affect some metrics.

**Platform and player metrics are snapshots.**

Reported peak concurrent-player values and collected current-player snapshots must not be interpreted as equivalent longitudinal measurements.

## Technology Stack

- Python
- Streamlit
- Pandas and NumPy
- Plotly
- Parquet
- Ruff for static analysis

## Academic Context

Master's-level Visual Analytics project.

University of Debrecen.

## Data Attribution

Original Steam catalog dataset:

FronkonGames — [Steam Games Dataset](https://huggingface.co/datasets/FronkonGames/steam-games-dataset).

Additional information was collected from Steam-related API endpoints as part of the project's enrichment workflow.

Steam and related trademarks belong to their respective owners.
