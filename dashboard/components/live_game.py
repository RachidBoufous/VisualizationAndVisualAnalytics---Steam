"""Live, optional game context kept separate from research snapshots."""

from datetime import datetime, timezone
from urllib.parse import urlparse

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.steam_live import fetch_live_game


def _timestamp(value):
    try:
        return datetime.fromisoformat(value).astimezone(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    except (TypeError, ValueError):
        return "time unavailable"


def _number(value):
    return f"{value:,}" if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else "Unavailable"


def _safe_url(value):
    if not isinstance(value, str):
        return None
    parsed = urlparse(value)
    return value if parsed.scheme in ("http", "https") and parsed.netloc else None


def render_live_game(game, key_prefix="explorer", auto_load=False):
    raw_app_id = str(game["appID"])
    st.markdown("#### Live on Steam")
    st.caption("Optional current context for this game. The research dataset and its results stay unchanged.")
    if not raw_app_id.isdecimal() or int(raw_app_id) <= 0:
        st.info("A valid Steam app ID is required to load live information.")
        return
    app_id = int(raw_app_id)
    state_key = f"{key_prefix}_live_steam_{app_id}"
    loaded = state_key in st.session_state
    if auto_load and not loaded:
        with st.spinner("Loading current Steam activity..."):
            st.session_state[state_key] = fetch_live_game(app_id)
        loaded = True
    if st.button("Load / refresh Steam data", key=f"{state_key}_button", icon=":material/refresh:"):
        if loaded:
            fetch_live_game.clear(app_id)
        with st.spinner("Checking Steam for this game..."):
            st.session_state[state_key] = fetch_live_game(app_id)
    if not loaded and state_key not in st.session_state:
        st.caption("Select ‘Load Steam data’ to make a request for this game.")
        return

    result = st.session_state[state_key]
    players = result["players"]
    reviews = result["reviews"]
    summary = reviews.get("data", {}).get("query_summary", {})
    positive = summary.get("total_positive")
    negative = summary.get("total_negative")
    total = summary.get("total_reviews")
    percentage = (100 * positive / (positive + negative)
                  if isinstance(positive, int) and isinstance(negative, int)
                  and positive >= 0 and negative >= 0 and positive + negative > 0 else None)
    left, middle, right = st.columns(3)
    left.metric("Playing now", _number(players.get("data", {}).get("player_count")), help="Players currently active on Steam. Offline players are not included.")
    middle.metric("Steam reviews", _number(total), help="Steam purchases, all languages; Steam's off-topic filtering is enabled.")
    right.metric("Positive reviews", f"{percentage:.1f}%" if percentage is not None else "Unavailable", help="Positive share of the returned positive and negative review counts.")
    if "error" in players:
        st.warning("Players: " + players["error"])
    if "error" in reviews:
        st.warning("Reviews: " + reviews["error"])
    if percentage is not None:
        review_fig = go.Figure()
        for name, count, color in [("Positive", positive, "#49BFA9"), ("Negative", negative, "#EE8E77")]:
            review_fig.add_bar(name=name, x=[count], y=["Steam reviews"], orientation="h", marker_color=color, hovertemplate="%{fullData.name}: %{x:,}<extra></extra>")
        review_fig.update_layout(barmode="stack", height=170, margin=dict(l=5, r=10, t=15, b=35), legend=dict(orientation="h", y=1.25), xaxis_title="Reviews", yaxis_title="", xaxis=dict(rangemode="tozero"))
        st.plotly_chart(review_fig, width="stretch", key=f"{state_key}_review_chart")
        label = summary.get("review_score_desc")
        if isinstance(label, str) and label:
            st.caption(f"Steam review summary: {label}")
    checks = [f"{name}: {_timestamp(result[key]['checked_at'])}" for key, name in [("players", "Players"), ("reviews", "Reviews"), ("news", "News"), ("achievements", "Achievements")] if result[key].get("checked_at")]
    if checks:
        st.caption("Last fetched from Steam — " + " · ".join(checks))
    st.caption("Review totals cover Steam purchases in all languages with off-topic filtering enabled; they may differ from the saved dataset. Steam may cache anonymous review responses for up to 10 minutes. Live counts are not sales or historical trends.")

    recent_reviews = reviews.get("data", {}).get("reviews", [])
    if isinstance(recent_reviews, list) and recent_reviews:
        records = []
        for review in recent_reviews:
            if not isinstance(review, dict) or not isinstance(review.get("voted_up"), bool):
                continue
            try:
                day = datetime.fromtimestamp(int(review["timestamp_created"]), tz=timezone.utc).date()
            except (KeyError, TypeError, ValueError, OSError, OverflowError):
                continue
            records.append({"Date": day, "Recommendation": "Positive" if review["voted_up"] else "Negative"})
        if records:
            daily = pd.DataFrame(records).groupby(["Date", "Recommendation"]).size().unstack(fill_value=0).sort_index()
            timeline = go.Figure()
            for name, color in [("Positive", "#49BFA9"), ("Negative", "#EE8E77")]:
                if name in daily.columns:
                    timeline.add_bar(x=daily.index, y=daily[name], name=name, marker_color=color)
            timeline.update_layout(title="Recently returned reviews", barmode="stack", height=290, xaxis_title="Review date (UTC)", yaxis_title="Reviews returned", margin=dict(l=10, r=10, t=55, b=40), legend=dict(orientation="h", y=1.15))
            st.plotly_chart(timeline, width="stretch", key=f"{state_key}_recent_chart")
            st.caption(f"Up to the 50 most recent reviews returned by Steam ({len(records)} shown), filtered to Steam purchases in all languages. This is a limited sample, not the complete daily review history.")

    with st.expander("Recent Steam news"):
        news = result["news"]
        if "error" in news:
            st.info(news["error"])
        else:
            items = news["data"].get("newsitems") or []
            if not isinstance(items, list) or not items:
                st.info("No recent news was returned for this game.")
            else:
                for item in items[:3]:
                    if not isinstance(item, dict):
                        continue
                    title = str(item.get("title") or "Steam announcement")
                    st.text(title)
                    timestamp = item.get("date")
                    try:
                        published = datetime.fromtimestamp(int(timestamp), tz=timezone.utc).strftime("%d %b %Y, %H:%M UTC")
                    except (TypeError, ValueError, OSError, OverflowError):
                        published = "Date unavailable"
                    st.caption(published)
                    link = _safe_url(item.get("url"))
                    if link:
                        st.link_button("Read announcement", link, key=f"{state_key}_news_{item.get('gid', title)}")
    with st.expander("Global achievement percentages"):
        achievements = result["achievements"]
        if "error" in achievements:
            st.info(achievements["error"])
        else:
            rows = achievements["data"].get("achievements") or []
            if not isinstance(rows, list) or not rows:
                st.info("Steam returned no achievement percentages for this game.")
            else:
                valid = [item for item in rows if isinstance(item, dict) and isinstance(item.get("percent"), (int, float)) and 0 <= item["percent"] <= 100]
                valid.sort(key=lambda item: item["percent"], reverse=True)
                if valid:
                    shown = valid[:10][::-1]
                    achievement_chart = go.Figure(go.Bar(x=[item["percent"] for item in shown], y=[str(item.get("name", "Unknown")) for item in shown], orientation="h", marker_color="#58A6D9", hovertemplate="%{y}<br>Players: %{x:.1f}%<extra></extra>"))
                    achievement_chart.update_layout(title="Most achieved", height=max(250, len(shown) * 32 + 100), xaxis=dict(title="Players (%)", range=[0, 100]), margin=dict(l=10, r=10, t=55, b=45))
                    st.plotly_chart(achievement_chart, width="stretch", key=f"{state_key}_achievement_chart")
                    st.dataframe([{"Achievement identifier": str(item.get("name", "Unknown")), "Players (%)": round(item["percent"], 1)} for item in valid], hide_index=True, width="stretch")
                    st.caption("Steam returns achievement identifiers, which may be technical names. Percentages are not comparable measures of game quality.")
                else:
                    st.info("No usable achievement percentages were returned.")

