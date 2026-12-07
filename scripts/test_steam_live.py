"""Checks public Steam response parsing and partial failures without network access."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))
from core import steam_live  # noqa: E402


class Response:
    def __init__(self, payload, status=200):
        self.payload, self.status_code = payload, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise steam_live.requests.HTTPError(str(self.status_code))

    def json(self):
        return self.payload


class SteamLiveTests(unittest.TestCase):
    def test_partial_failures_keep_valid_results(self):
        replies = [Response({"response": {"result": 1, "player_count": 0}}),
                   Response({}, 429),
                   Response({"appnews": {"newsitems": []}}),
                   Response({"achievementpercentages": {"achievements": []}})]
        with patch.object(steam_live.requests, "get", side_effect=replies):
            result = steam_live.fetch_live_game.__wrapped__(730)
        self.assertEqual(result["players"]["data"]["player_count"], 0)
        self.assertIn("rate limiting", result["reviews"]["error"])
        self.assertEqual(result["news"]["data"]["newsitems"], [])

    def test_missing_player_count_is_unavailable_not_zero(self):
        replies = [Response({"response": {"result": 42}}),
                   Response({"response": {"query_summary": {"total_reviews": 0}}}),
                   Response({"appnews": {"newsitems": []}}),
                   Response({"achievementpercentages": {"achievements": []}})]
        with patch.object(steam_live.requests, "get", side_effect=replies):
            result = steam_live.fetch_live_game.__wrapped__(730)
        self.assertIn("error", result["players"])
        self.assertEqual(result["reviews"]["data"]["query_summary"]["total_reviews"], 0)

    def test_offline_error_is_handled(self):
        with patch.object(steam_live.requests, "get", side_effect=steam_live.requests.Timeout):
            result = steam_live.fetch_live_game.__wrapped__(730)
        self.assertTrue(all("error" in item for item in result.values()))


if __name__ == "__main__":
    unittest.main()
