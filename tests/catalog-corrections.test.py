"""Exact publisher-backed release corrections preserve unrelated source fields."""
from pathlib import Path
import copy
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from catalog_corrections import apply_catalog_corrections, read_catalog_corrections

ROOT = Path(__file__).resolve().parents[1]


class ReviewedCatalogCorrections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entries = json.loads((ROOT / 'scripts/console-expansion.json').read_text())['entries']
        cls.originals = [entry['game'] for entry in entries if entry['game']['id'] in {'wikidata-Q4707360', 'wikidata-Q796643'}]
        cls.review = read_catalog_corrections()

    def test_only_two_exact_platform_corrections_apply(self):
        self.assertEqual(len(self.originals), 2)
        source = copy.deepcopy(self.originals)
        games = copy.deepcopy(source)
        stats = apply_catalog_corrections(games)
        self.assertEqual(stats['appliedCorrections'], 2)
        self.assertEqual(stats['gameIds'], ['wikidata-Q4707360', 'wikidata-Q796643'])
        self.assertEqual(self.originals, source)
        for before, after in zip(source, games):
            self.assertEqual(after['platforms'], ['SNES', 'Game Boy Advance', 'Windows'])
            self.assertEqual(after['platformCorrection']['kind'], 'included-in-publisher-windows-collection')
            self.assertEqual(after['platformCorrection']['publisherUrl'], 'https://www.konami.com/games/goemon/index.php')
            restored = copy.deepcopy(after)
            restored.pop('platformCorrection')
            restored['platforms'] = before['platforms']
            self.assertEqual(restored, before, 'No source prose, tags, reviews or identities may change')
        self.assertEqual(apply_catalog_corrections(games)['appliedCorrections'], 0, 'A corrected baseline is stable')

    def test_changed_identity_prose_and_platform_evidence_fail_closed(self):
        for field, value in [('name', 'Different game'), ('year', 1992), ('description', 'Changed prose'), ('platforms', ['SNES'])]:
            with self.subTest(field=field):
                games = copy.deepcopy(self.originals)
                games[0][field] = value
                with self.assertRaisesRegex(ValueError, 'source identity changed|source platforms changed'):
                    apply_catalog_corrections(games)
        games = copy.deepcopy(self.originals)
        review = copy.deepcopy(self.review)
        review['entries'].append(review['entries'][0])
        with self.assertRaisesRegex(ValueError, 'Duplicate catalog correction'):
            apply_catalog_corrections(games, review)


if __name__ == '__main__':
    unittest.main()
