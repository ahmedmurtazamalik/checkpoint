"""Evidence-backed changes retain identity and measurements and reject stale claims."""
from pathlib import Path
import copy
import hashlib
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from catalog_enrichment import apply_catalog_enrichment


def game():
    return {'id': 'steam-42', 'steamId': 42, 'name': 'Fixture', 'year': 2020,
            'description': 'Players solve spatial puzzles.', 'tags': ['Adventure'],
            'platforms': ['Windows'], 'reviewCount': 1000, 'positive': 900, 'negative': 100,
            'rating': 90, 'popularity': .7}


def tag_review():
    return {'version': 1, 'checkedAt': '2026-11-20', 'entries': [{
        'id': 'steam-42', 'name': 'Fixture', 'year': 2020,
        'sourceDescriptionSha256': hashlib.sha256(game()['description'].encode()).hexdigest(),
        'originalTags': ['Adventure'], 'addTags': ['Puzzle'],
        'evidence': [{'tag': 'Puzzle', 'sourceUrl': 'https://example.com/fixture', 'excerpt': 'solve spatial puzzles'}]}]}


def platform_review():
    return {'version': 1, 'checkedAt': '2026-11-20', 'entries': [{
        'id': 'steam-42', 'name': 'Fixture', 'year': 2020, 'mode': 'add',
        'platforms': ['Nintendo Switch'], 'reason': 'Released console port.',
        'sources': [{'url': 'https://example.com/fixture', 'platforms': ['Nintendo Switch'], 'basis': 'Publisher lists the released Switch version.'}]}]}


class CatalogEnrichmentTests(unittest.TestCase):
    def test_provenance_idempotence_and_untouched_measurements(self):
        baseline = game(); games = [copy.deepcopy(baseline)]
        reviews = {'gameplay-enrichment.json': tag_review(), 'platform-reviews.json': platform_review()}
        stats = apply_catalog_enrichment(games, reviews)
        self.assertEqual(stats['gameplayEnrichedGames'], 1)
        self.assertEqual(stats['platformCorrectedGames'], 1)
        self.assertEqual(games[0]['tags'], ['Adventure', 'Puzzle'])
        self.assertEqual(games[0]['platforms'], ['Windows', 'Nintendo Switch'])
        self.assertEqual(games[0]['gameplayEnrichment']['originalTags'], ['Adventure'])
        self.assertEqual(games[0]['metadataEnrichment']['originalPlatforms'], ['Windows'])
        for field in ('id', 'name', 'year', 'description', 'reviewCount', 'positive', 'negative', 'rating', 'popularity'):
            self.assertEqual(games[0][field], baseline[field])
        once = copy.deepcopy(games)
        apply_catalog_enrichment(games, reviews)
        self.assertEqual(games, once)

    def test_wrong_identity_stale_description_and_unsupported_tags_fail_atomically(self):
        changes = [('name', 'Different version'), ('year', 2021), ('sourceDescriptionSha256', '0' * 64), ('addTags', ['Racing'])]
        for field, value in changes:
            review = tag_review(); review['entries'][0][field] = value
            games = [game()]; before = copy.deepcopy(games)
            with self.subTest(field=field), self.assertRaises(ValueError):
                apply_catalog_enrichment(games, {'gameplay-enrichment.json': review})
            self.assertEqual(games, before)

    def test_explicit_subset_build_skips_absent_games_but_validates_selected_ones(self):
        reviews = {'gameplay-enrichment.json': tag_review()}
        with self.assertRaisesRegex(ValueError, 'identity changed'):
            apply_catalog_enrichment([], reviews)
        self.assertEqual(apply_catalog_enrichment([], reviews, allow_missing=True)['gameplayEnrichedGames'], 0)
        reviews['gameplay-enrichment.json']['entries'][0]['name'] = 'Wrong identity'
        with self.assertRaisesRegex(ValueError, 'identity changed'):
            apply_catalog_enrichment([game()], reviews, allow_missing=True)

    def test_curated_gameplay_adds_to_extracted_evidence_and_reruns_are_stable(self):
        automatic = tag_review()
        curated = tag_review()
        curated['entries'][0]['addTags'] = ['Resource Management']
        curated['entries'][0]['evidence'][0].update(tag='Resource Management', excerpt='manage resources')
        reviews = {'gameplay-enrichment.json': automatic, 'gameplay-reviews.json': curated}
        games = [game()]
        stats = apply_catalog_enrichment(games, reviews)
        self.assertEqual(games[0]['tags'], ['Adventure', 'Puzzle', 'Resource Management'])
        self.assertEqual(stats['addedGameplayTags'], 2)
        once = copy.deepcopy(games)
        apply_catalog_enrichment(games, reviews)
        self.assertEqual(games, once)

    def test_a_later_invalid_platform_review_does_not_partly_apply_gameplay(self):
        platform = platform_review(); platform['entries'][0]['name'] = 'Wrong edition'
        games = [game()]; before = copy.deepcopy(games)
        with self.assertRaises(ValueError):
            apply_catalog_enrichment(games, {'gameplay-enrichment.json': tag_review(), 'platform-reviews.json': platform})
        self.assertEqual(games, before)

    def test_new_wikidata_identity_requires_the_exact_store_property_binding(self):
        review = platform_review(); entry = review['entries'][0]
        entry['wikidata'] = 'Q42'
        with self.assertRaisesRegex(ValueError, 'identity changed'):
            apply_catalog_enrichment([game()], {'platform-reviews.json': review})
        entry['identityEvidence'] = {'kind': 'exact-steam-app-id', 'steamId': 42, 'wikidata': 'Q42',
                                     'url': 'https://www.wikidata.org/wiki/Q42', 'property': 'P1733'}
        self.assertEqual(apply_catalog_enrichment([game()], {'platform-reviews.json': review})['platformCorrectedGames'], 1)
        entry['identityEvidence']['steamId'] = 999
        with self.assertRaisesRegex(ValueError, 'identity changed'):
            apply_catalog_enrichment([game()], {'platform-reviews.json': review})

    def test_steam_os_and_uncited_platform_additions_are_protected(self):
        for platform in ('macOS', 'PlayStation 5'):
            review = platform_review(); review['entries'][0]['platforms'] = [platform]
            with self.subTest(platform=platform), self.assertRaises(ValueError):
                apply_catalog_enrichment([game()], {'platform-reviews.json': review})

    def test_reviewed_replacement_removes_spurious_claims_and_manual_review_wins(self):
        original = game(); original['platforms'] += ['Bogus device']
        automatic = platform_review(); automatic['entries'][0].update(mode='replace', platforms=['Windows', 'Nintendo Switch'])
        manual = platform_review(); manual['entries'][0].update(mode='replace', platforms=['Windows', 'PlayStation 5'])
        manual['entries'][0]['sources'][0]['platforms'] = ['PlayStation 5']
        reviews = {'release-platform-enrichment.json': automatic, 'platform-reviews.json': manual}
        games = [original]
        apply_catalog_enrichment(games, reviews)
        self.assertEqual(games[0]['platforms'], ['Windows', 'PlayStation 5'])
        self.assertEqual(games[0]['metadataEnrichment']['originalPlatforms'], ['Windows', 'Bogus device'])
        once = copy.deepcopy(games)
        apply_catalog_enrichment(games, reviews)
        self.assertEqual(games, once)

    def test_retained_import_claims_are_not_new_assertions_on_rerun(self):
        original = game(); original['platforms'] += ['Bogus device']
        automatic = platform_review()
        automatic['entries'][0].update(mode='replace', platforms=['Windows', 'Bogus device', 'Nintendo Switch'])
        manual = platform_review()
        manual['entries'][0].update(mode='replace', platforms=['Windows', 'Nintendo Switch'])
        reviews = {'release-platform-enrichment.json': automatic, 'platform-reviews.json': manual}
        games = [original]
        apply_catalog_enrichment(games, reviews)
        once = copy.deepcopy(games)
        apply_catalog_enrichment(games, reviews)
        self.assertEqual(games, once)
        self.assertNotIn('Bogus device', games[0]['platforms'])


if __name__ == '__main__':
    unittest.main()
