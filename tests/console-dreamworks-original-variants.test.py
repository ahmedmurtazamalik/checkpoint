"""Retained console release families require exact scoped gameplay evidence."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import console_dreamworks_original_variants as dreamworks
import console_gameplay_variants as variants


class OriginalVariantTests(unittest.TestCase):
    def test_all_devices_need_their_exact_release_and_gameplay_evidence(self):
        for identity, (name, year, editions, _) in dreamworks.PROFILES.items():
            with self.subTest(name=name):
                game = {'id': identity, 'name': name, 'year': year, 'platforms': list(editions)}
                sources = {}
                for device, (url, _, excerpts) in editions.items():
                    kind, hardware = dreamworks.source_scope(identity, device)
                    sources[url] = {'url': url, 'kind': kind, 'platformScope': hardware,
                                    'text': '\n'.join(excerpts), 'sourceSha256': 'a' * 64,
                                    'manifestEntrySha256': 'b' * 64}
                checked = variants.verified_variants(game, list(sources.values()))
                self.assertEqual(list(editions), [item['platform'] for item in checked])
                ds_url = editions['Nintendo DS'][0]
                sources[ds_url] = {**sources[ds_url], 'platformScope': ['Wii']}
                self.assertIsNone(variants.verified_variants(game, list(sources.values())))

    def test_objective_keeps_distinct_handheld_behavior(self):
        for identity, (name, _, _, description) in dreamworks.PROFILES.items():
            with self.subTest(name=name):
                self.assertTrue(variants.scoped_objective(identity, description))
                self.assertFalse(variants.scoped_objective(identity, description.replace('Nintendo DS', 'handheld')))
        _, _, _, dragon = dreamworks.PROFILES[dreamworks.HOW_TO_TRAIN_YOUR_DRAGON]
        self.assertFalse(variants.scoped_objective(dreamworks.HOW_TO_TRAIN_YOUR_DRAGON,
                                                   dragon.replace('turn-based', 'real-time')))


if __name__ == '__main__':
    unittest.main()
