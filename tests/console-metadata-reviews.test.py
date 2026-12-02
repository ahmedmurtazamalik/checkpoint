import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from catalog_enrichment import apply_catalog_enrichment, source_hash
from console_metadata_reviews import apply_console_metadata_reviews


def game():
    return {'id': 'wikidata-Q42', 'name': 'Example', 'year': 1992,
            'description': 'The original factual source prose.', 'tags': ['Action'],
            'platforms': ['SNES'], 'rating': None, 'positive': None, 'negative': None,
            'audience': {'source': 'encyclopedia', 'count': 20}, 'externalIds': {'wikidata': 'Q42'}}


def reviews():
    return {'version': 1, 'checkedAt': '2026-11-20', 'entries': [{
        'id': 'wikidata-Q42', 'name': 'Example', 'year': 1992,
        'sourceDescriptionSha256': source_hash(game()), 'reason': 'Complete source-backed metadata.',
        'expectedFields': {'publisher': None, 'tags': ['Action'], 'platforms': ['SNES']},
        'fields': {'publisher': 'Example Publisher', 'tags': ['Action', 'Platformer'], 'platforms': ['SNES', 'Windows']},
        'evidence': [
            {'field': 'publisher', 'sourceUrl': 'https://example.com/game', 'excerpt': 'Example Publisher'},
            {'field': 'tags', 'sourceUrl': 'https://example.com/game', 'excerpt': 'platform game', 'tag': 'Platformer'},
            {'field': 'platforms', 'sourceUrl': 'https://example.com/collection', 'basis': 'The original game is in the released Windows collection.', 'platforms': ['Windows']}]}]}


class ConsoleMetadataReviewTests(unittest.TestCase):
    def test_new_cohort_review_points_at_its_own_versioned_ledger(self):
        data = [game()]
        apply_console_metadata_reviews(data, reviews(), review_file='scripts/console-expansion-3-metadata-reviews.json')
        self.assertEqual(data[0]['consoleMetadataReview']['reviewFile'], 'scripts/console-expansion-3-metadata-reviews.json')
        with self.assertRaisesRegex(ValueError, 'Unknown versioned'):
            apply_console_metadata_reviews([game()], reviews(), review_file='../../unreviewed.json')

    def test_source_backed_fields_preserve_originals_and_apply_idempotently(self):
        data = [game()]; before = copy.deepcopy(data[0]); review = reviews()
        stats = apply_console_metadata_reviews(data, review)
        self.assertEqual(stats['reviewedGames'], 1)
        self.assertEqual(data[0]['publisher'], 'Example Publisher')
        for field in ('id', 'description', 'audience', 'rating', 'positive', 'negative', 'externalIds'):
            self.assertEqual(data[0][field], before[field])
        self.assertEqual(data[0]['consoleMetadataReview']['originalFields']['publisher'], None)
        once = copy.deepcopy(data)
        self.assertEqual(apply_console_metadata_reviews(data, review), stats)
        self.assertEqual(data, once)

    def test_stale_identity_field_or_prose_fails_without_partial_mutation(self):
        for mutate in (lambda entry: entry.update(name='Wrong'),
                       lambda entry: entry.update(sourceDescriptionSha256='0' * 64),
                       lambda entry: entry['expectedFields'].update(platforms=['PlayStation'])):
            review = reviews(); mutate(review['entries'][0]); data = [game()]; before = copy.deepcopy(data)
            with self.assertRaises(ValueError):
                apply_console_metadata_reviews(data, review)
            self.assertEqual(data, before)

    def test_identical_platform_replacement_keeps_guarded_original_console_hardware(self):
        data = [game()]
        general = {'platform-reviews.json': {'version': 1, 'checkedAt': '2026-11-20', 'entries': [{
            'id': data[0]['id'], 'name': data[0]['name'], 'year': data[0]['year'],
            'sourceDescriptionSha256': source_hash(data[0]), 'mode': 'replace',
            'expectedPlatforms': ['SNES'], 'platforms': ['SNES', 'Windows'],
            'reason': 'Confirmed original and released Windows edition.',
            'sources': [{'url': 'https://example.com/game', 'basis': 'Both devices are named.',
                         'platforms': ['SNES', 'Windows']}],
        }]}}
        apply_catalog_enrichment(data, general)
        conflicting = copy.deepcopy(data)
        conflicting[0]['metadataEnrichment']['platformReviews'][0]['platforms'] = ['Windows']
        with self.assertRaisesRegex(ValueError, 'Console metadata original field changed'):
            apply_console_metadata_reviews(conflicting, reviews())
        apply_console_metadata_reviews(data, reviews())
        self.assertEqual(data[0]['platforms'], ['SNES', 'Windows'])
        self.assertEqual(data[0]['consoleMetadataReview']['originalFields']['platforms'], ['SNES'])

    def test_no_review_measurements_source_prose_or_uncited_platforms_can_change(self):
        for field, value in [('description', 'Rewritten'), ('rating', 99), ('id', 'wikidata-Q99')]:
            review = reviews(); entry = review['entries'][0]
            entry['fields'][field] = value; entry['expectedFields'][field] = game().get(field)
            with self.subTest(field=field), self.assertRaises(ValueError):
                apply_console_metadata_reviews([game()], review)
        review = reviews(); review['entries'][0]['evidence'][-1]['platforms'] = []
        with self.assertRaisesRegex(ValueError, 'Unsupported console platform'):
            apply_console_metadata_reviews([game()], review)

    def test_name_year_corrections_preserve_original_identity_and_rerun(self):
        review = reviews(); entry = review['entries'][0]
        entry['expectedFields'].update(name='Example', year=1992)
        entry['fields'].update(name='Correct Original Name', year=1991)
        for field in ('name', 'year'):
            entry['evidence'].append({'field': field, 'sourceUrl': 'https://example.com/original', 'basis': 'Exact original game identity and first release.'})
        data = [game()]; apply_console_metadata_reviews(data, review)
        self.assertEqual(data[0]['name'], 'Correct Original Name')
        self.assertEqual(data[0]['year'], 1991)
        self.assertEqual(data[0]['consoleMetadataReview']['originalIdentity'], {'name': 'Example', 'year': 1992})
        once = copy.deepcopy(data); apply_console_metadata_reviews(data, review)
        self.assertEqual(data, once)

    def test_subset_opt_in_skips_absent_ids_but_never_wrong_selected_identity(self):
        with self.assertRaises(ValueError):
            apply_console_metadata_reviews([], reviews())
        self.assertEqual(apply_console_metadata_reviews([], reviews(), allow_missing=True)['reviewedGames'], 0)
        data = game(); data['name'] = 'Wrong'
        with self.assertRaises(ValueError):
            apply_console_metadata_reviews([data], reviews(), allow_missing=True)

    def test_core_game_counterpart_preserves_original_product_platforms(self):
        review = reviews(); entry = review['entries'][0]
        entry['fields'] = {'consoleExclusivityReview': {
            'status': 'not-console-exclusive', 'reason': 'Released PC remaster of the same playable game.',
            'checkedAt': '2026-11-20', 'relatedReleases': [{
                'name': 'Example Remastered', 'platforms': ['Windows'], 'released': True,
                'playableCoreGame': True, 'releaseDate': '2020-02-01',
                'sourceUrl': 'https://example.com/remaster', 'basis': 'Released remaster retains the original game.'}]}}
        entry['expectedFields'] = {'consoleExclusivityReview': None}
        entry['evidence'] = [{'field': 'consoleExclusivityReview', 'sourceUrl': 'https://example.com/remaster',
                              'basis': 'Released Windows remaster contains the playable core game.'}]
        data = [game()]; apply_console_metadata_reviews(data, review)
        self.assertEqual(data[0]['platforms'], ['SNES'])
        for field, value in [('released', False), ('playableCoreGame', False), ('platforms', ['SNES']),
                             ('releaseDate', '2027-01-01')]:
            invalid = copy.deepcopy(review)
            invalid['entries'][0]['fields']['consoleExclusivityReview']['relatedReleases'][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                apply_console_metadata_reviews([game()], invalid)


if __name__ == '__main__':
    unittest.main()
