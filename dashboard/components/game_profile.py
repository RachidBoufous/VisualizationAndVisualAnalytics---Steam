"""Selected-game profile using only the selected app's data."""

from urllib.parse import urlparse

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.game_details import format_genres, show_enriched_details
from components.live_game import render_live_game
from core.steam_live import fetch_store_profile


def _image_url(value):
    if not isinstance(value, str):
        return None
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    trusted = host == "steamstatic.com" or host.endswith(".steamstatic.com") or host == "steamcdn-a.akamaihd.net"
    return value if parsed.scheme == "https" and trusted else None


def _list_text(value):
    if isinstance(value, (list, tuple, np.ndarray)):
        return ", ".join(str(item) for item in value) or "Unavailable"
    return str(value) if value is not None and not pd.isna(value) else "Unavailable"


def _count(value):
    if pd.isna(value):
        return None
    try:
        return int(value) if float(value) >= 0 else None
    except (ValueError, TypeError, OverflowError):
        return None


def render_game_profile(game, enriched_games):
    """Show a game-specific profile without altering the analytical data."""
    appid = str(game["appID"])
    store = fetch_store_profile(int(appid)) if appid.isdecimal() and int(appid) > 0 else {"error": "Invalid Steam app ID."}
    metadata = store.get("data", {})
    image = _image_url(metadata.get("header_image"))

    artwork, details = st.columns([1.15, 1.4], gap="large", vertical_alignment="center")
    with artwork:
        if image:
            st.image(image, width="stretch", caption="Official Steam Store artwork")
        else:
            st.info("Steam artwork is unavailable for this game.")
    with details:
        st.subheader(str(game["name"]))
        year = _count(game.get("release_year"))
        st.caption(f"Steam app ID {appid}  |  Released {year if year is not None else 'year unavailable'}")
        description = metadata.get("short_description")
        if isinstance(description, str) and description.strip():
            st.write(description)
        st.write("**Genres**", format_genres(game.get("genre_list")))
        st.write("**Developer**", _list_text(game.get("developer_list")))
        st.write("**Publisher**", _list_text(game.get("publisher_list")))
        platforms = [name for name, col in [("Windows", "windows"), ("macOS", "mac"), ("Linux", "linux")] if pd.notna(game.get(col)) and bool(game.get(col))]
        st.caption("Available platforms in dataset: " + (", ".join(platforms) if platforms else "Unavailable"))
        if appid.isdecimal():
            st.link_button("Open on Steam", f"https://store.steampowered.com/app/{appid}/", icon=":material/open_in_new:")
    if "error" in store:
        st.caption("Store artwork and description could not be loaded. Saved game details remain available.")
    else:
        st.caption("Artwork and description: Steam Store. Other profile details: saved dataset.")

    st.divider()
    st.markdown("#### Reviews in the research snapshot")
    positive = _count(game.get("source_positive"))
    negative = _count(game.get("source_negative"))
    total = _count(game.get("source_reviews"))
    a, b, c = st.columns(3)
    a.metric("Recorded reviews", f"{total:,}" if total is not None else "Unavailable")
    a_value = positive + negative if positive is not None and negative is not None else None
    b.metric("Positive reviews", f"{100 * positive / a_value:.1f}%" if a_value else "Unavailable")
    c.metric("Reported peak players", f"{_count(game.get('peak_ccu')):,}" if _count(game.get('peak_ccu')) is not None else "Unavailable", help="Source snapshot of peak concurrent players; not the number playing now.")
    if positive is not None and negative is not None and positive + negative > 0:
        fig = go.Figure()
        for name, value, color in [("Positive", positive, "#49BFA9"), ("Negative", negative, "#EE8E77")]:
            fig.add_bar(name=name, x=[value], y=["Recorded reviews"], orientation="h", marker_color=color, hovertemplate="%{fullData.name}: %{x:,}<extra></extra>")
        fig.update_layout(barmode="stack", height=170, margin=dict(l=5, r=10, t=15, b=35), legend=dict(orientation="h", y=1.25), xaxis_title="Reviews", yaxis_title="", xaxis=dict(rangemode="tozero"))
        st.plotly_chart(fig, width="stretch", key=f"game_profile_snapshot_{appid}")
    else:
        st.caption("There are no recorded positive or negative reviews to plot in this snapshot.")
    if bool(game.get("source_count_missing", False)):
        st.warning("A source review component was missing and filled with zero during dataset preparation.")
    st.caption("Original dataset snapshot. Counts reflect this game's recorded reviews, not sales or current players.")

    st.divider()
    render_live_game(game, key_prefix="explorer_selected", auto_load=True)

    screenshots = metadata.get("screenshots") or []
    images = [_image_url(item.get("path_full")) for item in screenshots if isinstance(item, dict)] if isinstance(screenshots, list) else []
    images = [url for url in images if url][:4]
    if images:
        with st.expander("Steam screenshots"):
            cols = st.columns(2)
            for i, url in enumerate(images):
                cols[i % 2].image(url, width="stretch", caption=f"Steam screenshot {i + 1}")
    with st.expander("Saved dataset details"):
        st.write("**Estimated owners**", str(game.get("estimated_owners", "Unavailable")))
        st.caption("Owner figures are estimated ranges, not exact sales totals.")
        show_enriched_details(game, enriched_games)
