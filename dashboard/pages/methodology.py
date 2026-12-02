
"""
SteamScope — Behind the Data

Explores:
- Dataset provenance and preparation
- Source population and API coverage
- Sampling reliability and blockbuster omissions
- Original source vs Reviews API discrepancies
- 2025 review-data anomaly

The statistics are computed from prepared game-level data.
"""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core.data import load_full_games, load_enriched_games
from components.ui import page_intro, download_table


# ============================================================
# 1. LOAD DATA
# ============================================================

page_intro(
    title="Methodology",
    question=(
        "How were the data collected and analyzed, "
        "and what are the limitations?"
    ),
    source="Original Steam dataset and enriched Steam APIs",
    scope="Data quality across 2021–2025",
)

full = load_full_games()
enriched = load_enriched_games()

years = sorted(
    int(y)
    for y in st.session_state.get("selected_years", [])
)

if not years:
    st.warning("Select at least one release cohort.")
    st.stop()

# Normalize types without changing cached data.
full = full.copy()
enriched = enriched.copy()

for frame in (full, enriched):
    frame["year"] = pd.to_numeric(
        frame["release_year"], errors="coerce"
    )
    frame["likely_playtest"] = (
        frame["likely_playtest"].fillna(False).astype(bool)
    )
    frame["source_reviews"] = pd.to_numeric(
        frame["source_reviews"], errors="coerce"
    )

enriched["api_reviews"] = pd.to_numeric(
    enriched["api_reviews"], errors="coerce"
)

enriched["sample_weight"] = pd.to_numeric(
    enriched["sample_weight"], errors="coerce"
)

enriched["current_price_usd"] = pd.to_numeric(
    enriched["current_price_usd"], errors="coerce"
)

enriched["has_valid_api_reviews"] = (
    enriched["has_valid_api_reviews"]
    .fillna(False)
    .astype(bool)
)


# ============================================================
# 2. DATASET PROVENANCE AND PIPELINE
# ============================================================

st.subheader("1. From Raw Data to Analytical Evidence")

st.markdown(
    "This project combines an existing Steam game dataset "
    "with additional Steam Store and Reviews API observations. "
    "Different research questions require different data scopes."
)

a, b, c = st.columns(3)

a.metric(
    "Original records",
    f"{len(full):,}",
)

b.metric(
    "Enriched sample",
    f"{len(enriched):,}",
)

c.metric(
    "Primary research population",
    f"{int(full['is_primary_population'].sum()):,}",
)

st.markdown("#### Data preparation pipeline")

with st.container(border=True):
    st.markdown(
        "**Original Steam game dataset** — game IDs, "
        "release dates, genres, original review counts"
    )

    st.markdown("↓ Cleaning, type conversion and validation")

    st.markdown(
        "**Prepared full population** — release cohorts, "
        "Playtest flags, normalized genres, review strata"
    )

    st.markdown("↓ Stratified sample and API enrichment")

    st.markdown(
        "**15,000 enriched games** — Store prices, "
        "Reviews API measurements, availability indicators"
    )

    st.markdown("↓ Statistical validation and visual analytics")

    st.markdown(
        "**SteamScope** — population-based market analysis "
        "and clearly labeled enriched-sample investigations"
    )

st.markdown(
    "**Original dataset:** "
    "[FronkonGames / Steam Games Dataset]"
    "(https://huggingface.co/datasets/FronkonGames/"
    "steam-games-dataset)"
)

st.caption(
    "The original source and enriched API observations "
    "are separate snapshots. Exact source and API collection times "
    "have not been verified; comparisons use the available local snapshots."
)

st.divider()


# ============================================================
# 3. POPULATION AND DATA COVERAGE
# ============================================================

st.markdown("#### Original dataset snapshot")
st.caption(
    "These facts describe the original local Parquet snapshot before "
    "dashboard filters. The public source may have changed since this "
    "snapshot was obtained; its collection date has not been verified."
)
snapshot_a, snapshot_b, snapshot_c = st.columns(3)
snapshot_a.metric("Rows", "124,146")
snapshot_b.metric("Columns", "41")
snapshot_c.metric("Unique Steam appIDs", "124,146")
st.markdown("""
- **Missing or duplicate appIDs:** 0 in the original snapshot.
- **File size:** 190,863,511 bytes (approximately 182.0 MiB).
- **Fields include:** game identity, release date, price, review counts,
  platform support, genres, developers, publishers, and descriptions.
- **Platform support:** 124,102 Windows, 21,486 macOS, and 15,888 Linux
  records. A game can support more than one platform.
- **Local source file:** `data/raw/steam_source.parquet`.
""")
with st.expander("Original dataset columns and snapshot identifier"):
    st.markdown("""
    `appID`, `name`, `release_date`, `estimated_owners`, `peak_ccu`,
    `required_age`, `price`, `dlc_count`, `detailed_description`,
    `short_description`, `supported_languages`, `full_audio_languages`,
    `reviews`, `header_image`, `website`, `support_url`, `support_email`,
    `windows`, `mac`, `linux`, `metacritic_score`, `metacritic_url`,
    `user_score`, `positive`, `negative`, `score_rank`, `achievements`,
    `recommendations`, `notes`, `average_playtime_forever`,
    `average_playtime_2weeks`, `median_playtime_forever`,
    `median_playtime_2weeks`, `developers`, `publishers`, `categories`,
    `genres`, `tags`, `screenshots`, `movies`, `packages`.

    **SHA-256:** `b0f0ce4daa75a44cefdf97935d4d46ce0b8a52dd798deaf09352b0a4d1bbfad5`
    """)
st.divider()

st.markdown("#### Dashboard data sources")
st.markdown("""
The dashboard reads these prepared files from `data/processed/`. Charts
calculate their displayed values from the relevant data and current filters.

| Dashboard page | Main data file | Data displayed |
|---|---|---|
| Steam Catalog | `dashboard_explorer_games.parquet` | Games, releases, genres, source reviews, platforms, developers, and publishers. |
| Game Explorer | `dashboard_explorer_games.parquet` | Searchable game records and distributions. Game details can also load enriched data. |
| Genre Analysis | `dashboard_explorer_games.parquet` | Genre memberships, releases, source reviews, developers, and publishers. |
| Market Overview | `dashboard_full_games.parquet` | Release counts, review distributions, and genre comparisons. Game Inspector can also load enriched data. |
| Review Concentration | `dashboard_full_games.parquet` | Source reviews used for review shares, Lorenz curves, and Gini coefficients. Game Inspector can also load enriched data. |
| Genre Research | `dashboard_full_games.parquet` | Genre, cohort, and source-review comparisons. Game Inspector can also load enriched data. |
| Price & Reviews | `dashboard_enriched_games.parquet` | Enriched sample prices, API reviews, positivity, and sampling weights. |
| Methodology | `dashboard_full_games.parquet` and `dashboard_enriched_games.parquet` | Population and sample coverage, source comparisons, and diagnostics. Key findings are a fixed summary of validated results. |
| Global release-year filter | `dashboard_explorer_games.parquet` | Available release years in the sidebar. |
""")
st.caption(
    "Source review counts and API review counts are separate measurements "
    "and may differ. The findings summary below uses a fixed research scope."
)
st.divider()

st.subheader("2. Data Availability Explorer")

st.markdown(
    "Explore the size of the Steam release cohorts and "
    "the availability of enriched metadata."
)

population = full.loc[
    full["year"].isin(years)
].copy()

sample = enriched.loc[
    enriched["year"].isin(years)
].copy()

population_summary = (
    population.groupby("year")
    .agg(
        all_records=("appID", "size"),
        likely_playtests=("likely_playtest", "sum"),
    )
    .reset_index()
)

population_summary["nonplaytest_games"] = (
    population_summary["all_records"]
    - population_summary["likely_playtests"]
)

sample_summary = (
    sample.groupby("year")
    .agg(
        sampled_games=("appID", "size"),
        valid_api=("has_valid_api_reviews", "sum"),
        prices_available=(
            "current_price_usd",
            lambda x: int(x.notna().sum())
        ),
    )
    .reset_index()
)

sample_summary["api_coverage_pct"] = (
    100
    * sample_summary["valid_api"]
    / sample_summary["sampled_games"]
)

sample_summary["price_coverage_pct"] = (
    100
    * sample_summary["prices_available"]
    / sample_summary["sampled_games"]
)

coverage = population_summary.merge(
    sample_summary,
    on="year",
    how="left",
    validate="one_to_one",
)

coverage["year"] = coverage["year"].astype(int)

left, right = st.columns(2)

with left:
    population_long = coverage.melt(
        id_vars="year",
        value_vars=["nonplaytest_games", "likely_playtests"],
        var_name="Record type",
        value_name="Games",
    )

    population_long["Record type"] = population_long["Record type"].map({"nonplaytest_games": "Other games", "likely_playtests": "Likely playtests"})
    fig_pop = px.bar(
        population_long,
        x="year",
        y="Games",
        color="Record type",
        barmode="stack",
        title="How many games are in each release cohort?",
        color_discrete_map={
            "Other games": "#58A6D9",
            "Likely playtests": "#E58C62",
        },
    )

    fig_pop.update_layout(
        height=420,
        xaxis_title="Release year",
    )
    fig_pop.update_xaxes(type="category", tickmode="array", tickvals=population_long["year"].drop_duplicates().tolist()[::max(1, len(coverage) // 8)])

    st.plotly_chart(fig_pop, width="stretch")

with right:
    coverage_long = coverage.melt(
        id_vars="year",
        value_vars=[
            "api_coverage_pct",
            "price_coverage_pct",
        ],
        var_name="Coverage metric",
        value_name="Coverage (%)",
    )

    fig_coverage = px.line(
        coverage_long,
        x="year",
        y="Coverage (%)",
        color="Coverage metric",
        markers=True,
        title="How complete is the enriched metadata?",
    )

    fig_coverage.update_layout(
        height=420,
        yaxis_range=[0, 105],
        xaxis_title="Release year",
    )
    fig_coverage.update_xaxes(tickmode="array", tickvals=sample_summary["year"].astype(int).tolist())
    line_tab, matrix_tab = st.tabs(["Coverage trends", "Coverage matrix"])
    with line_tab:
        st.plotly_chart(fig_coverage, width="stretch")
    with matrix_tab:
        sampled_coverage = coverage.loc[coverage["sampled_games"].notna()].copy()
        if sampled_coverage.empty:
            st.info("No enriched sample is available for these cohorts.")
        else:
            matrix = sampled_coverage.set_index("year")[["api_coverage_pct", "price_coverage_pct"]].T
            matrix.index = ["Valid API reviews", "Available price"]
            fig_matrix = px.imshow(matrix, zmin=0, zmax=100, text_auto=".1f", aspect="auto", color_continuous_scale="Blues", labels={"x": "Release year", "y": "Metadata", "color": "Coverage (%)"}, title="Metadata coverage among sampled games")
            fig_matrix.update_traces(customdata=np.tile(sampled_coverage["sampled_games"].to_numpy(), (2, 1)), hovertemplate="%{y}<br>Year: %{x}<br>Coverage: %{z:.1f}%<br>Sampled games: %{customdata:,.0f}<extra></extra>")
            st.plotly_chart(fig_matrix, width="stretch")
        missing_coverage = coverage.loc[coverage["sampled_games"].isna(), "year"].tolist()
        if missing_coverage:
            st.caption("No enriched sample for: " + ", ".join(map(str, missing_coverage)) + ".")

st.caption(
    "API and price coverage are calculated among enriched "
    "sample records, including likely Playtests. They do "
    "not describe API coverage of the full Steam population."
)

with st.expander("View data availability statistics"):
    st.dataframe(
        coverage.round(2),
        hide_index=True,
        width="stretch",
    )

    download_table(
        coverage,
        "steamscope_data_coverage.csv",
        "methodology_coverage_download",
    )

st.divider()


# ============================================================
# 4. SAMPLING RELIABILITY
# ============================================================

st.subheader("3. How Reliable Is the Enriched Sample?")

st.markdown(
    "A stratified sample can reproduce category proportions "
    "while still missing extremely influential observations."
)

# Compare the same release cohorts, excluding likely
# Playtests from both the census and the sampled data.
population_main = full.loc[
    full["year"].isin(years)
    & ~full["likely_playtest"]
].copy()

sample_main = enriched.loc[
    enriched["year"].isin(years)
    & ~enriched["likely_playtest"]
].copy()

audit_rows = []

for year in years:
    pop_year = population_main.loc[
        population_main["year"].eq(year)
    ]

    sample_year = sample_main.loc[
        sample_main["year"].eq(year)
    ]

    actual_reviews = float(
        pop_year["source_reviews"].sum()
    )

    valid_weighted = sample_year.loc[
        sample_year["source_reviews"].notna()
        & sample_year["sample_weight"].notna()
        & sample_year["sample_weight"].gt(0)
    ]

    estimated_reviews = (
        float((valid_weighted["source_reviews"] * valid_weighted["sample_weight"]).sum())
        if not valid_weighted.empty else np.nan
    )

    estimated_pct = (
        100 * estimated_reviews / actual_reviews
        if actual_reviews > 0
        else np.nan
    )

    audit_rows.append({
        "Year": year,
        "Population games": len(pop_year),
        "Sampled games": len(sample_year),
        "Actual source reviews": actual_reviews,
        "Weighted sample estimate": estimated_reviews,
        "Estimate / actual (%)": estimated_pct,
    })

sampling_audit = pd.DataFrame(audit_rows)

fig_sampling = px.bar(
    sampling_audit,
    x="Year",
    y="Estimate / actual (%)",
    text_auto=".1f",
    color_discrete_sequence=["#58A6D9"],
    title="How closely does the weighted sample reproduce review totals?",
)

fig_sampling.add_hline(
    y=100,
    line_dash="dash",
    line_color="#25B8A5",
    annotation_text="Exact agreement",
)

fig_sampling.update_layout(
    height=450,
    yaxis_title="Weighted estimate / actual reviews (%)",
)
fig_sampling.update_xaxes(type="category")

bar_tab, dot_tab = st.tabs(["Estimate ratio", "Population and estimate"])
with bar_tab:
    st.plotly_chart(fig_sampling, width="stretch")
    missing_estimates = sampling_audit.loc[sampling_audit["Weighted sample estimate"].isna(), "Year"].tolist()
    if missing_estimates:
        st.caption("No valid weighted estimate for: " + ", ".join(map(str, missing_estimates)) + ". Missing estimates are not zero.")
with dot_tab:
    sampled = sampling_audit.loc[sampling_audit["Weighted sample estimate"].notna()].copy()
    missing_years = sampling_audit.loc[sampling_audit["Weighted sample estimate"].isna(), "Year"].tolist()
    if sampled.empty:
        st.info("No sampled games with valid weights are available for the selected cohorts.")
    else:
        dots = go.Figure()
        for _, row in sampled.iterrows():
            dots.add_trace(go.Scatter(x=[row["Actual source reviews"], row["Weighted sample estimate"]], y=[str(row["Year"]), str(row["Year"])], mode="lines", line=dict(color="#76889B", width=2), showlegend=False, hoverinfo="skip"))
        for column, label, color in [("Actual source reviews", "Population review total", "#58A6D9"), ("Weighted sample estimate", "Weighted sample estimate", "#E58C62")]:
            dots.add_trace(go.Scatter(
                x=sampled[column], y=sampled["Year"].astype(str), mode="markers", name=label,
                marker=dict(color=color, size=10), customdata=sampled["Sampled games"],
                hovertemplate="Year: %{y}<br>Reviews: %{x:,.0f}<br>Sampled games: %{customdata:,}<extra>%{fullData.name}</extra>",
            ))
        dots.update_layout(title="Population reviews and weighted sample estimates", xaxis_title="Original-source review total", yaxis_title="Release cohort", height=max(300, 45 * len(sampled) + 140))
        st.plotly_chart(dots, width="stretch")
    if missing_years:
        st.caption("No valid weighted sample for: " + ", ".join(map(str, missing_years)) + ". These years have no estimate.")

st.caption(
    "The numerator uses original-source review counts "
    "in the enriched sample, multiplied by sampling weights. "
    "The denominator uses original-source reviews from "
    "the complete non-Playtest cohort. Values above 100% "
    "indicate overestimation, not extra reviews."
)

# ------------------------------------------------------------
# 2024 blockbuster coverage
# ------------------------------------------------------------

st.markdown("#### Case study: Missing 2024 blockbusters")

top_2024 = (
    full.loc[
        full["year"].eq(2024)
        & ~full["likely_playtest"]
    ]
    .sort_values(
        ["source_reviews", "appID"],
        ascending=[False, True],
    )
    .head(12)
    .copy()
)

sample_ids = set(
    enriched["appID"].astype(str)
)

top_2024["In enriched sample"] = (
    top_2024["appID"].astype(str).isin(sample_ids)
)

covered_top12 = int(
    top_2024["In enriched sample"].sum()
)

top_review_share = (
    100
    * top_2024["source_reviews"].sum()
    / full.loc[
        full["year"].eq(2024)
        & ~full["likely_playtest"],
        "source_reviews",
    ].sum()
)

a, b = st.columns(2)

a.metric(
    "Top 12 games represented in sample",
    f"{covered_top12} / 12",
)

b.metric(
    "Reviews captured by those 12 games",
    f"{top_review_share:.2f}%",
)

with st.expander("Inspect the 12 most-reviewed 2024 games"):
    st.dataframe(
        top_2024[
            [
                "appID",
                "name",
                "source_reviews",
                "In enriched sample",
            ]
        ],
        hide_index=True,
        width="stretch",
    )

st.warning(
    "Sample weights cannot fully correct for an extreme "
    "upper tail when influential games are absent from "
    "the sample. Therefore, our primary concentration "
    "analysis uses the original full population."
)

st.dataframe(
    sampling_audit.round(2),
    hide_index=True,
    width="stretch",
)

download_table(
    sampling_audit,
    "steamscope_sampling_audit.csv",
    "methodology_sampling_download",
)

st.divider()


# ============================================================
# 5. ORIGINAL SOURCE VS REVIEWS API
# ============================================================

st.subheader("4. Do the Two Review Sources Agree?")

st.markdown(
    "The original dataset and the Steam Reviews API "
    "can report different review totals for the same game."
)

matched = sample_main.loc[
    sample_main["has_valid_api_reviews"]
    & sample_main["source_reviews"].notna()
    & sample_main["api_reviews"].notna()
    & sample_main["source_reviews"].ge(0)
    & sample_main["api_reviews"].ge(0)
].copy()

if matched.empty:
    st.info(
        "No matching valid review observations are "
        "available for the selected years."
    )
else:
    matched["source_log"] = np.log10(
        1 + matched["source_reviews"]
    )

    matched["api_log"] = np.log10(
        1 + matched["api_reviews"]
    )

    matched["Cohort"] = (
        matched["year"].astype(int).astype(str)
    )

    status_disagreement = (
        matched["source_reviews"].eq(0)
        != matched["api_reviews"].eq(0)
    )

    disagreement_pct = (
        100 * status_disagreement.mean()
    )

    a, b = st.columns(2)

    a.metric(
        "Games with valid paired observations",
        f"{len(matched):,}",
    )

    b.metric(
        "Disagreement on zero-review status",
        f"{disagreement_pct:.2f}%",
    )

    fig_compare = px.scatter(
        matched,
        x="source_log",
        y="api_log",
        color="Cohort",
        hover_name="name",
        custom_data=[
            "appID",
            "source_reviews",
            "api_reviews",
        ],
        opacity=0.55,
        render_mode="webgl",
        title="Original versus API review counts",
        labels={
            "source_log": "log10(1 + original reviews)",
            "api_log": "log10(1 + API reviews)",
        },
    )

    maximum_log = float(
        max(
            matched["source_log"].max(),
            matched["api_log"].max(),
        )
    )

    fig_compare.update_traces(hovertemplate="%{hovertext}<br>Original reviews: %{customdata[1]:,}<br>API reviews: %{customdata[2]:,}<extra>%{fullData.name}</extra>")
    fig_compare.add_trace(
        go.Scatter(
            x=[0, maximum_log],
            y=[0, maximum_log],
            mode="lines",
            line=dict(
                color="#E58C62",
                dash="dash",
                width=2,
            ),
            name="Exact agreement",
            hoverinfo="skip",
        )
    )

    fig_compare.update_layout(
        height=560,
        xaxis=dict(range=[0, maximum_log]),
        yaxis=dict(range=[0, maximum_log], scaleanchor="x", scaleratio=1),
    )

    points_tab, density_tab = st.tabs(["Paired games", "Comparison density"])
    with points_tab:
        st.plotly_chart(fig_compare, width="stretch")
    with density_tab:
        density_compare = px.density_heatmap(matched, x="source_log", y="api_log", nbinsx=45, nbinsy=45, color_continuous_scale="Blues", title="Density of paired review counts")
        density_compare.add_trace(go.Scatter(x=[0, maximum_log], y=[0, maximum_log], mode="lines", line=dict(color="#E58C62", dash="dash"), name="Exact agreement", hoverinfo="skip"))
        density_compare.update_layout(xaxis=dict(title="log10(1 + original reviews)", range=[0, maximum_log]), yaxis=dict(title="log10(1 + API reviews)", range=[0, maximum_log], scaleanchor="x", scaleratio=1), coloraxis_colorbar_title="Games", height=560)
        st.plotly_chart(density_compare, width="stretch")
        st.caption(f"Density summarizes {len(matched):,} games with paired observations. Use Paired games to inspect individual review counts.")

    st.caption(
        "Each dot represents one game with a valid API "
        "observation. The diagonal represents equal review "
        "counts. The axes are transformed to accommodate "
        "zero values and extremely skewed counts."
    )

    with st.expander("Inspect source disagreements"):
        differences = matched[
            [
                "appID",
                "name",
                "year",
                "source_reviews",
                "api_reviews",
            ]
        ].copy()

        differences["Absolute difference"] = (
            differences["source_reviews"]
            - differences["api_reviews"]
        ).abs()

        differences = differences.sort_values(
            "Absolute difference",
            ascending=False,
        )

        st.dataframe(
            differences.head(100),
            hide_index=True,
            width="stretch",
        )

        download_table(
            differences,
            "steamscope_review_disagreements.csv",
            "methodology_api_download",
        )

st.divider()


# ============================================================
# 6. THE 2025 DATA ANOMALY
# ============================================================

st.subheader("5. Why Is 2025 Treated Differently?")

st.markdown(
    "Our earlier notebooks detected a discontinuity "
    "in the source review data for the 2025 cohort. "
    "This diagnostic shows monthly release counts "
    "and zero-review rates, rather than assuming "
    "the pattern reflects a real market change."
)

source_2025 = full.loc[
    full["year"].eq(2025)
    & ~full["likely_playtest"]
].copy()

source_2025["release_date"] = pd.to_datetime(
    source_2025["release_date"],
    errors="coerce",
)

source_2025 = source_2025.loc[
    source_2025["release_date"].notna()
].copy()

if source_2025.empty:
    st.info("No dated 2025 records are available.")
else:
    source_2025["month"] = (
        source_2025["release_date"]
        .dt.to_period("M")
        .astype(str)
    )

    monthly = (
        source_2025.groupby("month")
        .agg(
            games=("appID", "size"),
            zero_pct=(
                "source_reviews",
                lambda x: 100 * x.eq(0).mean()
            ),
            median_reviews=("source_reviews", "median"),
        )
        .reset_index()
    )

    left, right = st.columns(2)

    with left:
        fig_2025_count = px.bar(
            monthly,
            x="month",
            y="games",
            title="2025 monthly release counts",
            color_discrete_sequence=["#58A6D9"],
        )

        fig_2025_count.update_layout(
            height=400,
            xaxis_title="Release month",
        )

        st.plotly_chart(
            fig_2025_count,
            width="stretch",
        )

    with right:
        fig_2025_zero = px.line(
            monthly,
            x="month",
            y="zero_pct",
            markers=True,
            title="2025 monthly zero-review rate",
        )

        fig_2025_zero.update_layout(
            height=400,
            yaxis_range=[0, 100],
            xaxis_title="Release month",
            yaxis_title="Zero-review rate (%)",
        )

        st.plotly_chart(
            fig_2025_zero,
            width="stretch",
        )

    st.dataframe(
        monthly.round(2),
        hide_index=True,
        width="stretch",
    )

    download_table(
        monthly,
        "steamscope_2025_diagnostic.csv",
        "methodology_2025_download",
    )

st.warning(
    "The 2025 anomaly requires source-level interpretation. "
    "Newer games also have shorter review accumulation "
    "periods. The monthly plots alone cannot distinguish "
    "a coverage problem from genuine cohort-age effects. "
    "We exclude 2025 from our primary attention trends."
)

st.divider()


# ============================================================
# 7. METHODS AND REPRODUCIBILITY
# ============================================================

# These findings summarize the validated, fixed research scope.
st.subheader("6. Research Questions and Key Findings")

st.caption(
    "Validated findings below use the 2021–2024 research period and "
    "exclude likely Playtests. They summarize the original source snapshot "
    "unless the enriched sample is explicitly identified. These fixed "
    "findings do not change with the global release-year filter."
)

with st.expander("How did releases and review activity change?", expanded=True):
    st.markdown("""
    The number of non-Playtest releases rose from **10,394 in 2021**
    to **18,074 in 2024**. The share with zero recorded reviews rose
    from **17.87%** to **31.18%** across those cohorts.

    These are descriptive snapshot comparisons. Older cohorts have had
    more time to accumulate reviews, and recorded reviews are an indirect
    measure of attention. The comparison does not establish causation.
    """)

with st.expander("How concentrated were recorded reviews?"):
    st.markdown("""
    In the **2024** non-Playtest cohort, the highest-reviewed **1% of
    games accounted for 82.13% of recorded reviews**. The Gini coefficient
    was **0.979**. After removing the top 1% of games, it remained **0.914**
    among the remaining games.

    Top-share calculations use fractional weighting at the boundary.
    Exclusion removes whole games and changes the population being compared.
    """)

with st.expander("How do genres and price relate to reviews?"):
    st.markdown("""
    Genre comparisons show differences in recorded-review distributions.
    Games can carry several genre labels, so groups overlap. Explore the
    sizes and year-specific results on **Genre Research**.

    In the enriched 2021–2024 sample, the recorded analysis found a
    positive association between price and review activity after accounting
    for release year and genre. Higher price did not consistently imply
    higher review positivity. These are exploratory associations, and current
    prices, missing API observations, and sample coverage limit interpretation.
    """)

with st.expander("How reliable are the findings?"):
    st.markdown("""
    The enriched sample misses some highly reviewed games. Its weighted
    estimate captured **46.42%** of the original-source review total in
    the 2024 non-Playtest cohort. This limits sample-based estimates of
    review concentration. A 2025 review-data discontinuity also requires
    caution, so the primary attention findings focus on 2021–2024.
    """)

st.divider()

st.subheader("7. Technologies and Project Stack")
st.markdown("""
| Technology | Role in SteamScope |
|---|---|
| **Python** | Data preparation, analysis, validation, and application logic. |
| **Streamlit** | Dashboard pages, filters, tables, and interaction state. |
| **Plotly** | Interactive charts and linked selections. |
| **Pandas and NumPy** | Data manipulation and numerical calculations. |
| **Jupyter Notebook** | Exploratory analysis, validation, and research documentation. |
| **Parquet and PyArrow** | Storage and reading of prepared datasets. |
| **SQLite and Steam APIs** | Local storage of collection results and additional Store and Reviews observations. |
| **Matplotlib and Seaborn** | Research figures and statistical visualizations. |
| **Git, Ruff, and Bash** | Version control, static checks, and validation scripts. |
| **Material Symbols and CSS** | Navigation icons and dashboard styling. |
""")

st.divider()

st.subheader("8. Definitions and Research Limitations")

with st.expander("Data preparation decisions", expanded=True):
    st.markdown("""
    - Parse and validate Steam release dates.
    - Preserve game IDs and flag duplicate records.
    - Derive original-source review totals from positive
      and negative review counts.
    - Normalize multi-label genre arrays.
    - Flag likely Playtests using a title-based heuristic.
    - Match the enriched observations by Steam appID.
    - Preserve API failures as missing observations,
      rather than automatically treating them as zero.
    - Reconstruct sampling weights by release cohort
      and original-review stratum.
    - Use the full population for primary inequality
      and concentration findings.
    """)

with st.expander("Interpretation limits"):
    st.markdown("""
    **Reviews are not sales.** We do not observe
    actual Steam impressions, purchases, or revenue.

    **Cohort age matters.** Games released earlier
    have had longer to accumulate reviews.

    **Review sources differ.** API counts and original
    dataset counts are separate measurements.

    **Current price is not launch price.** Price
    relationships are observational.

    **Genre labels overlap.** Genre-based populations
    are not mutually exclusive.

    **Sampling bias remains.** Weighting does not
    recover missing blockbuster observations.

    **2025 is diagnostically sensitive.** Our primary
    attention conclusions focus on 2021–2024.

    **Correlation is not causation.** The dashboard
    does not demonstrate that more releases caused
    lower visibility for individual games.
    """)

st.caption(
    "SteamScope | Behind the Data | "
    "Population, sampling, and source-quality diagnostics"
)
