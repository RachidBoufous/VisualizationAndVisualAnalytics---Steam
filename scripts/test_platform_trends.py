"""Validate OS cohort counts, overlapping support, and selection gaps."""
import sys
import unittest
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from core.platform_trends import platform_release_trends  # noqa: E402

class PlatformTrendTests(unittest.TestCase):
    def test_overlap_denominator_and_gaps(self):
        games = pd.DataFrame([
            {'appID': 1, 'release_year': 2021, 'windows': True, 'mac': True, 'linux': False},
            {'appID': 2, 'release_year': 2021, 'windows': True, 'mac': False, 'linux': True},
            {'appID': 3, 'release_year': 2023, 'windows': False, 'mac': None, 'linux': True},
        ])
        data = platform_release_trends(games, [2021, 2023]).set_index(['year', 'platform'])
        self.assertEqual(data.loc[(2021, 'Windows'), 'games'], 2)
        self.assertEqual(data.loc[(2021, 'macOS'), 'share_pct'], 50)
        self.assertEqual(data.loc[(2021, 'Linux'), 'share_pct'], 50)
        self.assertEqual(data.loc[(2023, 'macOS'), 'games'], 0)
        self.assertTrue(pd.isna(data.loc[(2022, 'Windows'), 'games']))
        self.assertEqual(data.loc[(2023, 'Linux'), 'cohort_games'], 1)

    def test_no_games_has_undefined_share(self):
        empty = pd.DataFrame(columns=['appID', 'release_year', 'windows', 'mac', 'linux'])
        result = platform_release_trends(empty, [2024])
        self.assertTrue(result['share_pct'].isna().all())
        self.assertTrue(result['games'].eq(0).all())

if __name__ == '__main__':
    unittest.main()
