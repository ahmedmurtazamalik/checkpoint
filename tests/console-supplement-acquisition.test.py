from pathlib import Path
import importlib.util
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('supplement_acquisition', ROOT / 'scripts/acquire-console-supplements.py')
MODULE = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MODULE)


class SupplementAcquisitionTests(unittest.TestCase):
    def test_title_matching_preserves_sequel_and_season_boundaries(self):
        self.assertTrue(MODULE.contains_title('Medal of Honor: Rising Sun', 'Medal of Honor - Rising Sun Review'))
        self.assertFalse(MODULE.contains_title('NHL 2K', 'NHL 2K9 Review'))
        self.assertFalse(MODULE.contains_title('Example', 'Examples Review'))

    def test_only_known_public_research_domains_are_fetchable(self):
        self.assertTrue(MODULE.safe_url('https://www.gamespot.com/reviews/game/'))
        for url in ('file:///etc/passwd', 'http://127.0.0.1/', 'https://gamespot.com.evil.example/',
                    'https://user:password@gamespot.com/', 'https://gamespot.com:8000/'):
            self.assertFalse(MODULE.safe_url(url))

    def test_citation_duplicates_do_not_consume_the_per_game_bound(self):
        first = {'url': 'https://www.ign.com/articles/example-review', 'title': 'Example Review'}
        second = {'url': 'https://www.gamespot.com/reviews/example/', 'title': 'Example Review'}
        discovery = {'entries': [{'game': {'name': 'Example'}, 'citations': [first, first, second]}]}
        self.assertEqual(len(MODULE.proposals(discovery, 2)), 2)

    def test_platform_navigation_does_not_establish_product_hardware(self):
        game = {'name': 'Example', 'platforms': ['PlayStation 2']}
        extracted = {'headings': ['Example Review'], 'text': 'Example Review\nPlayStation 2\nXbox\nNintendo\nA review of the game.'}
        self.assertIsNone(MODULE.context_quotes(game, extracted)[1])
        extracted['text'] += '\nExample was released for PlayStation 2 in 2001.'
        self.assertIn('released for PlayStation 2', MODULE.context_quotes(game, extracted)[1])


if __name__ == '__main__':
    unittest.main()
