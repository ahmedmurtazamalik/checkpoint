import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('console_maintenance', ROOT / 'scripts/maintain-console-metadata.py')
MODULE = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MODULE)


class ConsoleMaintenanceTests(unittest.TestCase):
    def test_explicit_quality_universe_retains_corrected_pc_row_without_readiness(self):
        original = {'id': 'wikidata-Q42', 'name': 'Original', 'year': 1992,
                    'description': 'Frozen source prose.', 'platforms': ['Sega Genesis']}
        unrelated_pc = {'id': 'wikidata-Q43', 'name': 'Already excluded', 'year': 1992,
                        'description': 'Other frozen source.', 'platforms': ['Windows']}
        correction = {'id': original['id'], 'name': original['name'], 'year': original['year'],
            'sourceDescriptionSha256': MODULE.source_hash(original),
            'expectedFields': {'platforms': ['Sega Genesis']},
            'fields': {'platforms': ['Sega Genesis', 'Windows']},
            'evidence': [{'field': 'platforms', 'sourceUrl': 'https://publisher.example/original',
                          'platforms': ['Windows'],
                          'basis': 'The original game also has an actual released Windows version.'}],
            'reason': 'Preserve the released original and exclude it from console-only coverage.'}
        automatic = {'gameId': original['id'], 'quality': {'readyForAuthoring': True, 'holds': []}}
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            baseline, manual, universe = [directory / name for name in ('baseline.json', 'manual.json', 'universe.json')]
            baseline.write_text(json.dumps([original, unrelated_pc]))
            manual.write_text(json.dumps({'version': 1, 'entries': [correction]}))
            universe.write_text(json.dumps({'version': 1, 'gameIds': [original['id']]}))
            rows = directory / 'reviews.jsonl'
            rows.write_text(json.dumps({'id': original['id'], 'generation': {'jobId': 'ready-model'}}) + '\n')
            job = directory / 'jobs/ready-model'
            job.mkdir(parents=True)
            (job / 'input.json').write_text(json.dumps({'games': [{'id': original['id']}]}))
            output, quality_output, report = [directory / name for name in ('output.json', 'quality.json', 'report.json')]
            argv = ['maintain-console-metadata.py', '--baseline', str(baseline), '--review', str(manual),
                    '--quality-universe', str(universe), '--gameplay-reviews', str(rows), '--jobs', str(directory / 'jobs'),
                    '--output', str(output), '--quality-output', str(quality_output), '--report', str(report)]
            # A successful model merge must still be clamped by current hardware.
            model_ready = {**copy.deepcopy(automatic), 'reviewedGameplay': {'status': 'ready'}}
            with patch.object(sys, 'argv', argv), patch.object(MODULE.QUALITY, 'assess_game', return_value=automatic) as assess, \
                    patch.object(MODULE.QUALITY, 'merge_validated_review', return_value=model_ready) as merge, \
                    patch.object(MODULE, 'corrections_from_quality') as generate:
                MODULE.main()
            self.assertEqual(assess.call_count, 1)
            merge.assert_called_once()
            generate.assert_not_called()
            result = json.loads(quality_output.read_text())['entries']
            self.assertEqual([row['gameId'] for row in result], [original['id']])
            self.assertFalse(result[0]['quality']['readyForAuthoring'])
            self.assertIn('record-not-console-only', result[0]['quality']['holds'])
            self.assertEqual(result[0]['reviewedGameplay']['status'], 'ready')
            self.assertEqual(result[0]['consoleEligibilityReview']['classification']['nonConsolePlatforms'], ['Windows'])
            summary = json.loads(report.read_text())
            self.assertEqual(summary['ready'], 0)
            self.assertEqual(summary['acceptedIds'], [])
            self.assertEqual(summary['retainedIneligibleIds'], [original['id']])
            self.assertEqual([row['id'] for row in summary['pending']], [original['id']])
            final_reviews = json.loads(output.read_text())
            self.assertNotIn('metadataQuality', final_reviews['entries'][0]['fields'])
            final_games = copy.deepcopy([original, unrelated_pc])
            MODULE.apply_console_metadata_reviews(final_games, final_reviews)
            from console_coverage import coverage_summary, metadata_ready
            self.assertEqual(coverage_summary(final_games)['metadataReadyConsoleCount'], 0)
            self.assertFalse(metadata_ready(final_games[0]))
            self.assertEqual(final_games[0]['description'], original['description'])

    def test_quality_universe_validation_and_default_selection(self):
        games = [{'id': 'console', 'platforms': ['SNES']}, {'id': 'old-pc', 'platforms': ['Windows']},
                 {'id': 'steam', 'steamId': 123, 'platforms': ['SNES']}]
        self.assertEqual(MODULE.quality_game_ids(games), {'console'})
        self.assertEqual(MODULE.quality_game_ids(games, {'version': 1, 'gameIds': ['old-pc']}), {'old-pc'})
        for document in [None, [], {'version': 2, 'gameIds': ['console']}, {'version': 1, 'gameIds': []},
                         {'version': 1, 'gameIds': ['console', 'console']}, {'version': 1, 'gameIds': ['unknown']},
                         {'version': 1, 'gameIds': [None]}]:
            with self.subTest(document=document), self.assertRaises(ValueError):
                MODULE.quality_game_ids(games, document)

    def test_ineligible_clamp_also_rejects_steam_identity(self):
        quality = {'quality': {'readyForAuthoring': True, 'holds': []}, 'reviewedGameplay': {'status': 'ready'}}
        game = {'id': 'steam', 'steamId': 123, 'platforms': ['SNES']}
        result = MODULE.require_console_eligibility(game, quality)
        self.assertFalse(result['quality']['readyForAuthoring'])
        self.assertTrue(result['consoleEligibilityReview']['steamIdentity'])
        self.assertIn('record-not-console-only', result['quality']['holds'])

    def test_final_ledger_date_can_advance_without_redating_source_evidence(self):
        old={'reviewFile':'scripts/console-metadata-reviews.json','entryId':'wikidata-Q42','checkedAt':'2026-11-20',
             'sourceUrl':'https://publisher.example/original','releaseDate':'1992-01-01','primaryArtifact':{'fetchedAt':'2026-11-20T00:00:00Z'}}
        new={**copy.deepcopy(old),'checkedAt':'2026-11-23'}
        self.assertEqual(MODULE.without_ledger_hashes(old),MODULE.without_ledger_hashes(new))
        new['primaryArtifact']['fetchedAt']='2026-11-23T00:00:00Z'
        self.assertNotEqual(MODULE.without_ledger_hashes(old),MODULE.without_ledger_hashes(new))
        plain={'checkedAt':'2026-11-20','releaseDate':'1992-01-01'}
        self.assertNotEqual(MODULE.without_ledger_hashes(plain),MODULE.without_ledger_hashes({**plain,'checkedAt':'2026-11-23'}))

    def test_source_platform_fighter_core_precedes_secondary_features(self):
        original = {'id': 'wikidata-Q42', 'name': 'Example', 'year': 2000, 'description': 'Preserved source.',
                    'developer': 'Studio', 'publisher': 'Publisher', 'franchise': None, 'genres': ['Fighting'],
                    'tags': ['Character Customization', 'Exploration', 'Multiplayer']}
        source = 'https://en.wikipedia.org/wiki/Example'
        evidence = {'sourceUrl': source, 'basis': 'explicit-own-platform-fighter-classification'}
        quality = {'sourceIdentity': {'sourceUrl': source, 'sourceRevision': 456}, 'objective': 'Win battles.',
                   'objectiveEvidence': [{**evidence, 'excerpt': 'Win battles.'}],
                   'associatedFields': {field: {'values': values, 'evidence': [evidence] if values else []}
                       for field, values in [('developer', ['Studio']), ('publisher', ['Publisher']), ('franchise', []), ('genre', ['Platform Fighter', 'Fighting'])]},
                   'tagEvidence': [{**evidence, 'tag': 'Character Customization'}, {**evidence, 'tag': 'Exploration'}] +
                       [{**evidence, 'tag': tag, 'sourceClassification': 'Platform Fighter'} for tag in ['Platform Fighter', 'Platformer', 'Fighting']],
                   'modes': [{**evidence, 'tag': 'Multiplayer'}]}
        correction = MODULE.corrections_from_quality(original, copy.deepcopy(original), quality)
        self.assertEqual(correction['fields']['tags'], ['Platform Fighter', 'Platformer', 'Fighting', 'Character Customization', 'Exploration', 'Multiplayer'])
        self.assertEqual(correction['fields']['genres'], ['Platform Fighter', 'Fighting'])
        self.assertEqual(original['tags'], ['Character Customization', 'Exploration', 'Multiplayer'])

    def test_automatic_extraction_cannot_stand_in_for_completed_gameplay_review(self):
        automatic = {'quality': {'readyForAuthoring': True, 'holds': []},
                     'tagEvidence': [{'tag': 'Stealth'}]}
        pending = MODULE.require_gameplay_completion(copy.deepcopy(automatic))
        self.assertFalse(pending['quality']['readyForAuthoring'])
        self.assertEqual(pending['quality']['holds'], ['full-gameplay-source-review-required'])
        reviewed = {**copy.deepcopy(automatic), 'reviewedGameplay': {'status': 'ready'}}
        self.assertTrue(MODULE.require_gameplay_completion(reviewed)['quality']['readyForAuthoring'])
        reviewed['quality']['holds'] = ['unresolved-hardware']
        reviewed['quality']['readyForAuthoring'] = False
        self.assertFalse(MODULE.require_gameplay_completion(reviewed)['quality']['readyForAuthoring'])

    def test_final_company_credit_binding_preserves_every_assessed_fact(self):
        game = {'id': 'wikidata-Q42'}
        info = {'values': ['Original Studio', 'Port Studio (Wii)'], 'evidence': [
            {'kind': 'additional-platform-company-credit', 'metadataOnly': True, 'reviewEntrySha256': 'a' * 64}]}
        quality = {'gameId': game['id'], 'sourceIdentity': {'sourceRevision': 123},
                   'associatedFields': {'developer': info}, 'playFacts': [{'excerpt': 'Original reviewed mechanics.'}]}
        fresh = copy.deepcopy(quality)
        fresh['associatedFields']['developer']['evidence'][0]['reviewEntrySha256'] = 'b' * 64
        with patch.object(MODULE.QUALITY, 'assess_game', return_value=fresh):
            self.assertEqual(MODULE.rebind_final_company_reviews([game], [quality], {}), [game['id'] + ':developer'])
        self.assertEqual(quality['associatedFields'], fresh['associatedFields'])
        self.assertEqual(quality['playFacts'], [{'excerpt': 'Original reviewed mechanics.'}])
        fresh['associatedFields']['developer']['values'].append('Another Studio')
        with patch.object(MODULE.QUALITY, 'assess_game', return_value=fresh), self.assertRaises(ValueError):
            MODULE.rebind_final_company_reviews([game], [quality], {})

    def test_final_mode_binding_cannot_change_a_mode_or_its_source(self):
        game = {'id': 'wikidata-Q42'}
        quality = {'gameId': game['id'], 'sourceIdentity': {'sourceRevision': 123},
                   'modes': [{'tag': 'Multiplayer'}, {'tag': 'Co-op', 'excerpt': 'Two players can play cooperatively.',
                       'manualModeAugmentation': {'reviewEntrySha256': 'a' * 64}}],
                   'reviewedGameplay': {'generation': {'jobId': 'frozen-job'}}}
        fresh = copy.deepcopy(quality)
        fresh['modes'][1]['manualModeAugmentation']['reviewEntrySha256'] = 'b' * 64
        with patch.object(MODULE.QUALITY, 'assess_game', return_value=fresh):
            self.assertEqual(MODULE.rebind_final_mode_reviews([game], [quality], {}), [game['id']])
        self.assertEqual(quality['modes'], fresh['modes'])
        self.assertEqual(quality['reviewedGameplay']['generation']['jobId'], 'frozen-job')
        for changed in ('mode', 'excerpt', 'source'):
            bad = copy.deepcopy(fresh)
            if changed == 'source':
                bad['sourceIdentity']['sourceRevision'] = 124
            elif changed == 'mode':
                bad['modes'][1]['tag'] = 'Singleplayer'
            else:
                bad['modes'][1]['excerpt'] = 'Different evidence.'
            with self.subTest(changed=changed), patch.object(MODULE.QUALITY, 'assess_game', return_value=bad), self.assertRaises(ValueError):
                MODULE.rebind_final_mode_reviews([game], [quality], {})

    def test_final_company_display_binding_preserves_raw_credit_and_parse(self):
        game = {'id': 'wikidata-Q42'}
        proof = {'kind': 'reviewed-company-display-parse', 'metadataOnly': True,
                 'excerpt': "'''Jaguar'''{{vgrelease|NA|[[Publisher]]}}",
                 'ignoredHardwareHeadings': ['Jaguar'], 'retainedValues': ['Publisher'],
                 'reviewEntrySha256': 'a' * 64}
        quality = {'gameId': game['id'], 'sourceIdentity': {'sourceRevision': 123},
                   'associatedFields': {'publisher': {'values': ['Publisher'], 'evidence': [proof]}},
                   'reviewedGameplay': {'generation': {'jobId': 'frozen-job'}}}
        fresh = copy.deepcopy(quality)
        fresh['associatedFields']['publisher']['evidence'][0]['reviewEntrySha256'] = 'b' * 64
        with patch.object(MODULE.QUALITY, 'assess_game', return_value=fresh):
            self.assertEqual(MODULE.rebind_final_company_reviews([game], [quality], {}), [game['id'] + ':publisher'])
        self.assertEqual(quality['associatedFields'], fresh['associatedFields'])
        self.assertEqual(quality['reviewedGameplay']['generation']['jobId'], 'frozen-job')
        for changed in ('excerpt', 'retainedValues', 'ignoredHardwareHeadings'):
            bad = copy.deepcopy(fresh)
            bad['associatedFields']['publisher']['evidence'][0][changed] = 'tampered'
            with self.subTest(changed=changed), patch.object(MODULE.QUALITY, 'assess_game', return_value=bad), self.assertRaises(ValueError):
                MODULE.rebind_final_company_reviews([game], [quality], {})

    def test_final_non_mode_field_binding_preserves_the_rejected_raw_label(self):
        game = {'id': 'wikidata-Q42'}
        quality = {'gameId': game['id'], 'sourceIdentity': {'sourceRevision': 123},
                   'modes': [{'nonModeSourceFieldReview': {
                       'reviewEntrySha256': 'a' * 64, 'rawMode': '[[Role Playing Game]]'}}]}
        fresh = copy.deepcopy(quality)
        fresh['modes'][0]['nonModeSourceFieldReview']['reviewEntrySha256'] = 'b' * 64
        with patch.object(MODULE.QUALITY, 'assess_game', return_value=fresh):
            self.assertEqual(MODULE.rebind_final_mode_reviews([game], [quality], {}), [game['id']])
        self.assertEqual(quality['modes'], fresh['modes'])
        fresh['modes'][0]['nonModeSourceFieldReview']['rawMode'] = 'Single-player'
        with patch.object(MODULE.QUALITY, 'assess_game', return_value=fresh), self.assertRaises(ValueError):
            MODULE.rebind_final_mode_reviews([game], [quality], {})

    def test_final_hardware_binding_changes_only_ledger_provenance(self):
        game = {'id': 'wikidata-Q42', 'name': 'Original', 'year': 1992}
        data = {'sourceUrl': 'https://en.wikipedia.org/wiki/Original', 'lastRevisionId': 123,
                'revisionWikitextSha256': 'a' * 64, 'qualityProductSelection': 'exact-product-title'}
        hardware = {'status': 'resolved-by-exact-original-product-scope-review', 'holds': [],
                    'sourcePlatforms': ['GameCube', 'Wii U'], 'effectivePlatforms': ['GameCube'],
                    'originalProductScopeReview': {'reviewEntrySha256': 'b' * 64, 'platforms': ['GameCube']}}
        quality = {'gameId': game['id'], 'sourceIdentity': {'sourceUrl': data['sourceUrl'], 'sourceRevision': 123,
                   'revisionWikitextSha256': 'a' * 64, 'productSelection': 'exact-product-title'},
                   'sourceHardwareReview': hardware, 'reviewedGameplay': {'generation': {'jobId': 'frozen-job'}}}
        updated = copy.deepcopy(hardware)
        updated['originalProductScopeReview']['reviewEntrySha256'] = 'c' * 64
        ledger = {'version': 1, 'entries': []}
        with patch.object(MODULE.QUALITY, 'source_record', return_value=(data, {}, [])), \
                patch.object(MODULE.QUALITY, 'source_hardware_review', return_value=updated) as derive:
            self.assertEqual(MODULE.rebind_final_hardware_reviews([game], [quality], ledger), [game['id']])
            derive.assert_called_once_with(data, game, {}, metadata_reviews=ledger)
        self.assertEqual(quality['sourceHardwareReview'], updated)
        self.assertEqual(quality['reviewedGameplay'], {'generation': {'jobId': 'frozen-job'}})
        for changed in ('facts', 'source'):
            bad = copy.deepcopy(updated)
            source = copy.deepcopy(data)
            if changed == 'facts':
                bad['effectivePlatforms'].append('Nintendo Switch')
            else:
                source['lastRevisionId'] = 124
            with self.subTest(changed=changed), \
                    patch.object(MODULE.QUALITY, 'source_record', return_value=(source, {}, [])), \
                    patch.object(MODULE.QUALITY, 'source_hardware_review', return_value=bad), self.assertRaises(ValueError):
                MODULE.rebind_final_hardware_reviews([game], [quality], ledger)

    def test_final_faithful_binding_preserves_relationship_and_frozen_gameplay(self):
        import console_faithful_core
        game = {'id': 'wikidata-Q42', 'name': 'Original', 'year': 1992}
        data = {'sourceUrl': 'https://en.wikipedia.org/wiki/Original', 'lastRevisionId': 123,
                'revisionWikitextSha256': 'a' * 64, 'qualityProductSelection': 'exact-product-title'}
        proof = {'kind': 'selected-wikipedia-faithful-core-review', 'metadataOnly': True,
                 'relationshipExcerpt': 'The original game was ported to the later hardware.',
                 'originalIdentity': {'name': 'Original', 'year': 1992, 'platforms': ['Game Boy', 'SNES']},
                 'sourceSha256': 'a' * 64, 'reviewEntrySha256': 'b' * 64}
        quality = {'gameId': game['id'], 'sourceIdentity': {'sourceUrl': data['sourceUrl'], 'sourceRevision': 123,
                   'revisionWikitextSha256': 'a' * 64, 'productSelection': 'exact-product-title'},
                   'faithfulCoreReleaseReviews': [proof], 'reviewedGameplay': {'generation': {'jobId': 'frozen-job'}}}
        updated = copy.deepcopy(quality['faithfulCoreReleaseReviews'])
        updated[0]['reviewEntrySha256'] = 'c' * 64
        ledger = {'version': 1, 'entries': []}
        with patch.object(MODULE.QUALITY, 'source_record', return_value=(data, {}, [])), \
                patch.object(console_faithful_core, 'reviewed', return_value=updated) as derive:
            self.assertEqual(MODULE.rebind_final_faithful_reviews([game], [quality], ledger), [game['id']])
            derive.assert_called_once_with(game, data, {}, MODULE.QUALITY, ledger)
        self.assertEqual(quality['faithfulCoreReleaseReviews'], updated)
        self.assertEqual(quality['reviewedGameplay'], {'generation': {'jobId': 'frozen-job'}})
        for changed in ('relationshipExcerpt', 'originalIdentity', 'sourceSha256', 'metadataOnly', 'missing', 'source'):
            bad = copy.deepcopy(updated)
            source = copy.deepcopy(data)
            if changed == 'source':
                source['lastRevisionId'] = 124
            elif changed == 'missing':
                bad = []
            elif changed == 'originalIdentity':
                bad[0]['originalIdentity']['year'] = 1993
            elif changed == 'metadataOnly':
                bad[0]['metadataOnly'] = False
            else:
                bad[0][changed] = 'changed'
            with self.subTest(changed=changed), \
                    patch.object(MODULE.QUALITY, 'source_record', return_value=(source, {}, [])), \
                    patch.object(console_faithful_core, 'reviewed', return_value=bad), self.assertRaises(ValueError):
                MODULE.rebind_final_faithful_reviews([game], [quality], ledger)

    def test_independent_field_reviews_merge_without_losing_guards_or_proof(self):
        base = {'id': 'wikidata-Q42', 'name': 'Original', 'year': 1992,
                'sourceDescriptionSha256': 'a' * 64, 'reason': 'Original source checked.',
                'expectedFields': {'publisher': None}, 'fields': {'publisher': 'Publisher'},
                'evidence': [{'field': 'publisher', 'sourceUrl': 'https://example.com/original', 'basis': 'Publisher credit.'}]}
        extra = copy.deepcopy(base)
        extra.update(expectedFields={'cover': None}, fields={'cover': 'https://example.com/cover.png'},
                     evidence=[{'field': 'cover', 'sourceUrl': 'https://example.com/art', 'basis': 'Exact original cover.'}])
        merged = MODULE.merge_documents([{'entries': [base]}, {'entries': [extra]}])
        result = merged['entries'][0]
        self.assertEqual(result['fields'], {'publisher': 'Publisher', 'cover': 'https://example.com/cover.png'})
        self.assertEqual(len(result['evidence']), 2)
        self.assertEqual(base['fields'], {'publisher': 'Publisher'})
        for field, value in [('name', 'Different'), ('sourceDescriptionSha256', 'b' * 64)]:
            invalid = copy.deepcopy(extra); invalid[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                MODULE.merge_documents([{'entries': [base]}, {'entries': [invalid]}])
        invalid = copy.deepcopy(base); invalid['fields']['publisher'] = 'Different Publisher'
        with self.assertRaises(ValueError):
            MODULE.merge_documents([{'entries': [base]}, {'entries': [invalid]}])

    def test_compact_quality_uses_the_actual_record_and_preserves_full_proofs_outside_runtime(self):
        game = {'id': 'wikidata-Q42', 'description': 'Frozen prose.'}
        proof = {'sourceUrl': 'https://example.com/original', 'excerpt': 'Players rescue the stranded crew.'}
        quality = {'sourceIdentity': {'sourceUrl': proof['sourceUrl'], 'sourceRevision': 123}, 'objectiveEvidence': [proof],
                   'tagEvidence': [proof], 'modes': [proof]}
        value = MODULE.compact_quality(game, quality)
        self.assertEqual(value['sourceDescriptionSha256'], MODULE.source_hash(game))
        self.assertEqual(value['recordId'], game['id'])
        self.assertEqual(value['sourceUrls'], [proof['sourceUrl']])
        self.assertEqual(value['sourceUrl'], proof['sourceUrl'])
        self.assertEqual(value['sourceRevision'], 123)
        self.assertNotIn('tagEvidence', value)
        self.assertEqual(value['qualityFile'], 'scripts/console-metadata-quality.json.gz')
        self.assertEqual(quality['objectiveEvidence'], [proof])


if __name__ == '__main__':
    unittest.main()
