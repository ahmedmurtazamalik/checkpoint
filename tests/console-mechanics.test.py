#!/usr/bin/env python3
"""Verify imported mechanics remain assertions about this game's gameplay."""
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('console_expansion_mechanics', ROOT / 'scripts/expand-console-catalog.py')
expansion = importlib.util.module_from_spec(spec)
spec.loader.exec_module(expansion)


def source(*, intro='', gameplay='', sections=None):
    return {'title': 'Test Title', 'sourceUrl': 'https://en.wikipedia.org/wiki/Test_Title', 'lastRevisionId': 123,
            'introductionText': intro,
            'sections': sections if sections is not None else [{'heading': 'Gameplay', 'kind': 'gameplay', 'text': gameplay}]}


def tags(record):
    return {tag for item in expansion.source_mechanic_tags(record) for tag in item['tags']}


class SourceMechanicsTests(unittest.TestCase):
    def test_maps_own_game_mechanics_and_retains_exact_evidence(self):
        record = source(gameplay='Players control inline skaters across the city. Combat uses turn-based battles. Players traverse obstacles using parkour.')
        evidence = expansion.source_mechanic_tags(record)
        self.assertEqual(tags(record), {'Skating', 'Turn-Based Combat', 'Parkour'})
        for item in evidence:
            self.assertEqual(item['sourceUrl'], record['sourceUrl'])
            self.assertEqual(item['revisionId'], 123)
            self.assertEqual(item['section'], 'Gameplay')
            self.assertIn(item['sourceExcerpt'], record['sections'][0]['text'])

    def test_dimensions_require_an_explicit_gameplay_classification(self):
        self.assertEqual(tags(source(intro='It is a 3D platform game.')), {'3D Platformer', 'Platformer', '3D'})
        self.assertEqual(tags(source(gameplay='It is a two-dimensional fighting game.')), {'2D Fighter', 'Fighting', '2D'})
        self.assertEqual(tags(source(gameplay='It has 3D graphics and colorful scenery.')), set())

    def test_negated_or_compared_mechanics_do_not_create_tags(self):
        for sentence in [
            'The game is not a 3D platform game.',
            'It proceeds without turn-based combat.',
            'Unlike the tennis game that inspired it, the game uses a paddle.',
            'Reviewers compared the controls to parkour.',
            'The visuals resemble a 2D fighting game.',
            'Combat resembles the turn-based combat in another game.',
        ]:
            with self.subTest(sentence=sentence):
                self.assertEqual(tags(source(gameplay=sentence)), set())

    def test_plot_reception_and_title_cannot_establish_mechanics(self):
        record = source(sections=[
            {'heading': 'Plot', 'kind': 'story', 'text': 'The hero plays tennis and goes skating.'},
            {'heading': 'Reception', 'kind': 'reception', 'text': 'It is a 3D platform game with parkour.'},
        ])
        record['title'] = 'Tennis Skating Parkour'
        self.assertEqual(tags(record), set())

    def test_fitness_does_not_inherit_a_minor_snowboarding_activity(self):
        record = source(intro='It is an exergaming video game.', sections=[
            {'heading': 'Aerobics and Balance Games', 'kind': 'gameplay', 'text': 'Snowboarding is also available.'},
            {'heading': 'Gameplay', 'kind': 'gameplay', 'text': 'A bonus game includes tennis.'},
        ])
        self.assertEqual(tags(record), {'Fitness'})

    def test_specific_sports_are_preserved_when_the_game_asserts_them(self):
        self.assertEqual(tags(source(intro='It is a snowboarding video game.')), {'Snowboarding'})
        self.assertEqual(tags(source(gameplay='Players compete in tennis matches.')), {'Tennis'})

    def test_other_sports_titles_and_incidental_celebrations_do_not_change_the_sport(self):
        for sentence in [
            'Items often function in the same way as Mario Kart or Mario Tennis video games.',
            'Power-ups follow in the vein of other Mario sports games such as Mario Golf and Mario Power Tennis.',
            'One new celebration mimicked a baseball player and his famous bat flip.',
            'A celebration recreates the bat flip of baseball player José Bautista.',
        ]:
            with self.subTest(sentence=sentence):
                self.assertEqual(tags(source(gameplay=sentence)), set())

    def test_a_separately_named_other_game_cannot_supply_a_dimension(self):
        record = source(intro='This is a 3D platform game. The other, Operation: S.O.D.A., is a 2D platform game developed for the Game Boy Advance.')
        self.assertEqual(tags(record), {'3D Platformer', 'Platformer', '3D'})


if __name__ == '__main__':
    unittest.main()
