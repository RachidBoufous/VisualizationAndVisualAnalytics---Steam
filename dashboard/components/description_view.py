"""Description comparison and word-cloud views for Game Explorer."""

import math
import random

import matplotlib.font_manager as font_manager
from PIL import Image, ImageDraw, ImageFont
import plotly.graph_objects as go
import streamlit as st

from core.description_analysis import compare_descriptions
from core.explorer import count_genres, filter_explorer
from core.exact_selection import apply_exact_selection


@st.cache_data(show_spinner=False, ttl=3600)
def _compare(games, mode):
    return compare_descriptions(games, mode=mode)


def make_word_cloud(frequencies):
    """Place words without overlapping; font size reflects game frequency."""
    canvas = Image.new("RGB", (1400, 620), "#101923")
    draw = ImageDraw.Draw(canvas)
    randomizer = random.Random(72)
    occupied = []
    font_file = font_manager.findfont("DejaVu Sans")
    colors = ["#78B8DC", "#62CCBA", "#E6C278", "#ECA68C", "#B8A7E9"]
    entries = sorted(frequencies.items(), key=lambda item: (-item[1], item[0]))[:55]
    if not entries:
        return canvas
    peak = entries[0][1]
    for term, count in entries:
        size = int(20 + 70 * math.sqrt(count / peak))
        for attempt_size in (size, max(16, int(size * 0.8))):
            font = ImageFont.truetype(font_file, attempt_size)
            bounds = draw.textbbox((0, 0), term, font=font)
            w, h = bounds[2] - bounds[0] + 12, bounds[3] - bounds[1] + 12
            if w >= canvas.width or h >= canvas.height:
                continue
            for _ in range(600):
                x = randomizer.randrange(0, canvas.width - w)
                y = randomizer.randrange(0, canvas.height - h)
                box = (x, y, x + w, y + h)
                if all(box[2] <= other[0] or box[0] >= other[2] or box[3] <= other[1] or box[1] >= other[3] for other in occupied):
                    draw.text((x + 6 - bounds[0], y + 6 - bounds[1]), term, font=font, fill=randomizer.choice(colors))
                    occupied.append(box)
                    break
            else:
                continue
            break
    return canvas


def render_description_analysis(base, selected_genre, selected_month, imported):
    st.divider()
    st.subheader("What do game descriptions emphasize?")
    st.write("Compare the language used by games with fewer and more recorded reviews. Each game counts once per term.")
    if "short_description" not in base.columns:
        st.info("Short descriptions are not available in this dataset.")
        return
    years_available = sorted(base["release_year"].dropna().astype(int).unique().tolist())
    genres = count_genres(base)
    genre_options = genres["genre"].tolist() if not genres.empty else []
    if not years_available or not genre_options:
        st.info("No years or genres are available for this selection.")
        return
    default_years = [year for year in years_available if 2021 <= year <= 2024] or years_available
    default_genre = selected_genre if selected_genre in genre_options else ("Action" if "Action" in genre_options else genre_options[0])
    controls_a, controls_b = st.columns(2)
    with controls_a:
        chosen_years = st.multiselect("Description release years", years_available, default=default_years, key="description_years")
    with controls_b:
        genre = st.selectbox("Description genre", genre_options, index=genre_options.index(default_genre), key="description_genre")
    mode = st.radio("Compare", ["Words", "Two-word phrases"], horizontal=True, key="description_term_mode")
    if not chosen_years:
        st.info("Select at least one year to compare descriptions.")
        return
    population = filter_explorer(base, years=chosen_years, genre=genre, month=selected_month, include_playtests=True)
    if imported is not None:
        population = apply_exact_selection(population, imported)
    analysis = _compare(population[[c for c in ["appID", "short_description", "source_reviews", "source_count_missing"] if c in population.columns]], mode)
    st.caption("Uses global years, search, platform and playtest filters, the selected month, and any imported selection. The review-band chart selection is not applied so both groups can be compared.")
    a, b = st.columns(2)
    a.metric("0–9 reviews", f"{analysis['low_n']:,} descriptions", help=f"{analysis['low_total']:,} games in this review group before excluding missing descriptions.")
    b.metric("100+ reviews", f"{analysis['high_n']:,} descriptions", help=f"{analysis['high_total']:,} games in this review group before excluding missing descriptions.")
    st.caption(f"Games with 10–99 reviews are excluded from this comparison: {analysis['excluded_middle']:,}. Games with missing or invalid source review counts excluded: {analysis['excluded_missing_reviews']:,}.")
    comparison_tab, cloud_tab = st.tabs(["Description comparison", "Word cloud"])
    if analysis["low_n"] < 30 or analysis["high_n"] < 30:
        with comparison_tab:
            st.info("At least 30 nonempty descriptions are needed in each group. Broaden the years or choose another genre.")
        with cloud_tab:
            st.info("The word cloud uses the same groups and needs at least 30 descriptions in each group.")
        return
    table = analysis["table"]
    if table.empty:
        with comparison_tab:
            st.info("No terms meet the minimum frequency for this selection.")
        with cloud_tab:
            st.info("No terms meet the minimum frequency for this selection.")
        return
    with comparison_tab:
        shown = table.head(15).iloc[::-1]
        fig = go.Figure()
        for row in shown.itertuples():
            fig.add_trace(go.Scatter(x=[row.low_pct, row.high_pct], y=[row.term, row.term], mode="lines", line=dict(color="#60758A", width=2), hoverinfo="skip", showlegend=False))
        for name, pct, count, n, color in [("0–9 reviews", "low_pct", "low_count", analysis["low_n"], "#58A6D9"), ("100+ reviews", "high_pct", "high_count", analysis["high_n"], "#E5B65C")]:
            fig.add_trace(go.Scatter(x=shown[pct], y=shown["term"], mode="markers", name=name, marker=dict(size=11, color=color), customdata=shown[count], hovertemplate=f"<b>%{{y}}</b><br>{name}: %{{x:.1f}}%<br>Games: %{{customdata:,}} of {n:,}<extra></extra>"))
        axis_max = min(100, max(10, math.ceil(max(shown["low_pct"].max(), shown["high_pct"].max()) / 10) * 10))
        st.markdown("#### Which terms differ most between review groups?")
        fig.update_layout(xaxis=dict(title="Share of descriptions containing term (%)", range=[0, axis_max], ticksuffix="%"), yaxis_title="", height=max(380, len(shown) * 32 + 140), margin=dict(l=20, r=20, t=55, b=55), legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom"))
        st.plotly_chart(fig, width="stretch")
        with st.expander("See counts and percentage-point differences"):
            st.dataframe(table[["term", "low_count", "low_pct", "high_count", "high_pct", "difference_pp"]].round(1), hide_index=True, width="stretch")
    with cloud_tab:
        st.image(make_word_cloud(analysis["cloud"]), width="stretch", caption="Larger terms appear in more games across the two review groups combined. The cloud does not show which group uses a term more often.")
    st.caption(f"English-pattern words; common and generic gaming terms are removed. A term appears at most once per game and must occur in at least {analysis['minimum_support']:,} descriptions across both groups. Results are exploratory, not evidence that wording causes reviews; older games have had more time to accumulate reviews. The 30-description minimum is a display rule, not a significance test.")


