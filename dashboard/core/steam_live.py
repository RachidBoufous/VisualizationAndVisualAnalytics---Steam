"""Small, read-only client for public Steam game endpoints."""

import json
from datetime import datetime, timezone

import requests
import streamlit as st

BASE_URL = "https://api.steampowered.com"
TIMEOUT_SECONDS = (3.0, 7.0)


def _get(path, params):
    try:
        response = requests.get(BASE_URL + path, params=params, timeout=TIMEOUT_SECONDS)
        if response.status_code == 429:
            return {"error": "Steam is rate limiting requests. Please try again later."}
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            return {"error": "Steam returned an unexpected response."}
        return {"data": payload, "checked_at": datetime.now(timezone.utc).isoformat()}
    except (requests.RequestException, ValueError):
        return {"error": "Could not reach Steam or read its response. Please try again later."}


def _response(result, field):
    if "error" in result:
        return result
    value = result["data"].get(field)
    if not isinstance(value, dict):
        return {"error": "Steam did not provide this information for this game."}
    return {"data": value, "checked_at": result["checked_at"]}


@st.cache_data(ttl=300, show_spinner=False)
def fetch_live_game(app_id):
    """Fetch independently so partial failures do not hide successful data."""
    app_id = int(app_id)
    players = _response(_get("/ISteamUserStats/GetNumberOfCurrentPlayers/v1/", {"appid": app_id}), "response")
    if "data" in players and (players["data"].get("result") != 1 or players["data"].get("player_count") is None):
        players = {"error": "Steam did not provide a current player count for this game."}

    review_query = {"appid": app_id, "languages": ["all"], "review_type": 0,
                    "purchase_type": 0, "filter_offtopic_activity": True, "filter": 1, "num_per_page": 50}
    reviews = _response(_get("/IUserReviewsService/GetAppReviews/v1/", {"input_json": json.dumps(review_query)}), "response")
    if "data" in reviews and not isinstance(reviews["data"].get("query_summary"), dict):
        reviews = {"error": "Steam did not provide a review summary for this game."}

    news = _response(_get("/ISteamNews/GetNewsForApp/v2/", {"appid": app_id, "count": 3, "maxlength": 0}), "appnews")
    achievements = _response(_get("/ISteamUserStats/GetGlobalAchievementPercentagesForApp/v2/", {"gameid": app_id}), "achievementpercentages")
    return {"players": players, "reviews": reviews, "news": news, "achievements": achievements}


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_store_profile(app_id):
    """Fetch public store metadata for a single selected game."""
    try:
        response = requests.get(
            "https://store.steampowered.com/api/appdetails",
            params={"appids": int(app_id), "l": "english", "cc": "us"},
            timeout=TIMEOUT_SECONDS,
        )
        if response.status_code == 429:
            return {"error": "Steam Store is rate limiting requests."}
        response.raise_for_status()
        payload = response.json()
        item = payload.get(str(int(app_id))) if isinstance(payload, dict) else None
        if not isinstance(item, dict) or item.get("success") is not True or not isinstance(item.get("data"), dict):
            return {"error": "Steam Store details are unavailable for this game."}
        return {"data": item["data"], "checked_at": datetime.now(timezone.utc).isoformat()}
    except (requests.RequestException, ValueError, TypeError):
        return {"error": "Steam Store details could not be loaded."}
