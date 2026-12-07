"""Verify description comparisons count games rather than repeated words."""
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))
from core.description_analysis import compare_descriptions, description_terms  # noqa: E402


class DescriptionAnalysisTests(unittest.TestCase):
    def test_terms_are_unique_and_phrases_are_adjacent(self):
        self.assertEqual(description_terms('<b>Space</b> space adventure', 'Words'), {'space', 'adventure'})
        self.assertEqual(description_terms('space and adventure', 'Two-word phrases'), set())
        self.assertEqual(description_terms('space adventure', 'Two-word phrases'), {'space adventure'})

    def test_group_boundaries_exclusions_and_document_counts(self):
        rows = ([{'short_description': 'space space survival', 'source_reviews': 9, 'source_count_missing': False}] * 30 +
                [{'short_description': 'space puzzle', 'source_reviews': 100, 'source_count_missing': False}] * 30 +
                [{'short_description': 'space', 'source_reviews': 10, 'source_count_missing': False},
                 {'short_description': 'space', 'source_reviews': 0, 'source_count_missing': True},
                 {'short_description': None, 'source_reviews': 0, 'source_count_missing': False}])
        result = compare_descriptions(pd.DataFrame(rows))
        self.assertEqual((result['low_n'], result['high_n']), (30, 30))
        self.assertEqual(result['low_total'], 31)
        self.assertEqual(result['excluded_middle'], 1)
        self.assertEqual(result['excluded_missing_reviews'], 1)
        space = result['table'].set_index('term').loc['space']
        self.assertEqual((space['low_count'], space['high_count']), (30, 30))
        self.assertEqual(space['difference_pp'], 0)

    def test_small_group_is_not_plotted(self):
        result = compare_descriptions(pd.DataFrame([{'short_description': 'space survival', 'source_reviews': 0}]))
        self.assertTrue(result['table'].empty)


if __name__ == '__main__':
    unittest.main()
