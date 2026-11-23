import copy
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
SPEC = importlib.util.spec_from_file_location('identity_review', ROOT / 'scripts/review-console-supplement-identities.py')
REVIEW = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REVIEW)


class IdentityReviewTests(unittest.TestCase):
    def fixture(self):
        start = 'The player explores a deserted island and solves its puzzles.'
        end = 'The adventure ends after the last of these challenges is completed.'
        text = 'Navigation\n' + start + '\n' + 'You explore rooms, gather clues, and choose routes through the island. ' * 12 + end + '\nReader comments'
        record = {'id': 'example', 'name': 'Example', 'sourceId': 'source-one', 'text': text,
                  'rawSha256': 'original-frozen-acquisition'}
        value = {'status': 'ready', 'titleQuote': 'Example', 'platformQuote': 'Platforms\nPS2',
                 'platforms': ['PlayStation 2'], 'scopeStartQuote': start, 'scopeEndQuote': end,
                 'observedTitleAlias': '', 'basis': 'The own released-game review names the exact product and PlayStation 2.'}
        return record, value

    def test_schema_keeps_two_sources_for_one_game_distinct(self):
        record, _ = self.fixture()
        other = {**record, 'sourceId': 'source-two'}
        keys = REVIEW.schema([record, other])['properties']['records']['required']
        self.assertEqual(keys, ['example:source-one', 'example:source-two'])

    def test_editorial_selection_preserves_full_frozen_acquisition(self):
        record, value = self.fixture()
        original = copy.deepcopy(record)
        revised = REVIEW.scoped_record(record, value)
        scope = revised['editorialScope']
        selected = revised['text'][scope['start']:scope['end']]
        self.assertNotIn('Navigation', selected)
        self.assertNotIn('Reader comments', selected)
        self.assertEqual(record, original)
        self.assertEqual(revised['rawSha256'], original['rawSha256'])
        self.assertEqual(revised['text'], original['text'])

    def test_nonconsole_card_or_nonunique_boundaries_stay_held(self):
        record, value = self.fixture()
        with self.assertRaisesRegex(ValueError, 'non-console hardware'):
            REVIEW.scoped_record(record, {**value, 'platformQuote': 'Platforms\nPS2, PC'})
        with self.assertRaisesRegex(ValueError, 'unique exact'):
            REVIEW.scoped_record({**record, 'text': record['text'] + value['scopeEndQuote']}, value)


if __name__ == '__main__':
    unittest.main()
