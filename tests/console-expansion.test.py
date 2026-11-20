#!/usr/bin/env python3
"""Offline evidence and identity gates for additive console acquisition."""
from __future__ import annotations

import contextlib
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


EXPANSION = module('console_expansion', ROOT / 'scripts/expand-console-catalog.py')
CORPUS = module('console_expansion_corpus', ROOT / 'scripts/prepare-description-corpus.py')


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def game():
    return {'id': 'wikidata-Q42', 'name': 'Fixture Adventure', 'steamId': None,
            'year': 1998, 'description': '1998 video game',
            'platforms': ['PlayStation'], 'positive': None, 'negative': None,
            'reviewCount': None, 'rating': None, 'cover': None,
            'externalIds': {'wikidata': 'Q42'},
            'source': {'url': 'https://www.wikidata.org/wiki/Q42',
                       'wikipediaUrl': 'https://en.wikipedia.org/wiki/Fixture_Adventure'}}


def wiki():
    text = ('A young cartographer follows a missing expedition into a flooded city. '
            'Players explore abandoned districts, repair bridges and solve spatial puzzles '
            'to reach new routes. Each recovered journal reveals another part of the '
            'expedition while companions help the cartographer cross dangerous waters '
            'and return safely to the harbor.')
    full = text + '\n== Gameplay ==\nThe player explores the city and solves puzzles.'
    return {
        'wikidataId': 'Q42', 'sourceText': text, 'sourceTextSha256': digest(text),
        'fullText': full, 'fullTextSha256': digest(full),
        'sourceUrl': 'https://en.wikipedia.org/wiki/Fixture_Adventure',
        'lastRevisionId': 123, 'platformEvidenceRevisionId': 123,
        'platformEvidenceChecked': True, 'narrativeSectionsChecked': True,
        'platformEvidence': {'found': True, 'raw': '[[PlayStation (console)|PlayStation]]',
                             'plainText': 'PlayStation', 'pcOrMobileIndicators': []},
        'artwork': {'cover': 'https://upload.wikimedia.org/fixture.jpg',
                    'fileUrl': 'https://en.wikipedia.org/wiki/File:Fixture.jpg'},
    }


def claim(value):
    return {'mainsnak': {'datavalue': {'value': value}}}


def entity(qid='Q42', name='Fixture Adventure', year=1998, slug=None):
    claims = {'P400': [claim({'id': 'QPlayStation'})],
              'P136': [claim({'id': 'QAdventure'})],
              'P577': [claim({'time': f'+{year:04d}-01-01T00:00:00Z'})]}
    if slug:
        claims['P5794'] = [claim(slug)]
    return {'id': qid, 'lastrevid': 99, 'labels': {'en': {'value': name}},
            'descriptions': {'en': {'value': f'{year} video game'}},
            'sitelinks': {'enwiki': {'title': name}}, 'claims': claims}


class WikipediaReviewTests(unittest.TestCase):
    def test_accepts_the_real_producer_schema_and_preserves_source_attribution(self):
        target, evidence = game(), wiki()
        before = copy.deepcopy(evidence)
        self.assertTrue(EXPANSION.apply_wikipedia_review(target, evidence, '2026-11-19T00:00:00Z'))
        self.assertEqual(evidence, before)
        self.assertEqual(target['description'], evidence['sourceText'])
        self.assertEqual(target['cover'], evidence['artwork']['cover'])
        self.assertEqual(target['artworkSource']['fileUrl'], evidence['artwork']['fileUrl'])
        self.assertEqual(target['descriptionSource']['revisionId'], 123)
        for key, value in evidence['platformEvidence'].items():
            self.assertEqual(target['platformReview']['infobox'][key], value)
        for field in ['positive', 'negative', 'reviewCount', 'rating']:
            self.assertIsNone(target[field])

    def test_empty_or_untrusted_evidence_cannot_pass_or_partly_mutate_game(self):
        invalid = [{}, {'wikidataId': 'Q42'}]
        for field in ['wikidataId', 'sourceTextSha256', 'fullText', 'fullTextSha256',
                      'platformEvidenceChecked', 'platformEvidence', 'artwork']:
            value = wiki(); value.pop(field)
            invalid.append(value)
        value = wiki(); value['wikidataId'] = 'Q999'; invalid.append(value)
        value = wiki(); value['sourceText'] += ' Tampered prose.'; invalid.append(value)
        value = wiki(); value['fullText'] += ' Tampered full article.'; invalid.append(value)
        value = wiki(); value['platformEvidence']['found'] = False; invalid.append(value)
        value = wiki(); value['platformEvidence']['pcOrMobileIndicators'] = ['Windows']; invalid.append(value)
        value = wiki(); value.pop('lastRevisionId'); value.pop('platformEvidenceRevisionId'); invalid.append(value)
        for evidence in invalid:
            with self.subTest(keys=sorted(evidence)):
                target = game(); before = copy.deepcopy(target)
                self.assertFalse(EXPANSION.apply_wikipedia_review(target, evidence, '2026-11-19T00:00:00Z'))
                self.assertEqual(target, before)

    def test_a_port_mentioned_only_in_full_article_vetoes_a_console_claim(self):
        evidence = wiki()
        evidence['fullText'] += '\n== Releases ==\nA Windows version was released the following year.'
        evidence['fullTextSha256'] = digest(evidence['fullText'])
        self.assertNotIn('Windows', evidence['sourceText'])
        self.assertFalse(EXPANSION.apply_wikipedia_review(game(), evidence, '2026-11-19T00:00:00Z'))

    def test_cancelled_port_review_is_bound_to_identity_revision_and_exact_article(self):
        qid = 'Q2292272'
        binding = copy.deepcopy(EXPANSION.REVIEWED_PORT_EXCLUSIONS[qid])
        self.assertEqual(binding['revisionId'], 1378965972)
        self.assertEqual(binding['fullTextSha256'], 'bcc4a44ada889dd4d482cd1c047e2db925e6f04ccce4cd2a0c0b2a331966563d')
        evidence = wiki()
        evidence.update({'wikidataId': qid, 'sourceUrl': binding['sourceUrl'],
                         'lastRevisionId': binding['revisionId'],
                         'platformEvidenceRevisionId': binding['revisionId']})
        evidence['fullText'] += '\n' + '\n'.join(binding['sourceExcerpts'])
        evidence['fullTextSha256'] = digest(evidence['fullText'])
        # A bounded synthetic article tests the gate without copying the full
        # encyclopedia page into the test suite. Production uses the fixed hash above.
        binding['fullTextSha256'] = evidence['fullTextSha256']
        with mock.patch.dict(EXPANSION.REVIEWED_PORT_EXCLUSIONS, {qid: binding}, clear=True):
            target = game(); target['externalIds']['wikidata'] = qid
            self.assertTrue(EXPANSION.apply_wikipedia_review(target, evidence, '2026-11-19T00:00:00Z'))
            review = target['platformReview']
            self.assertEqual(review['articlePortIndicators'], [])
            self.assertEqual(review['reviewedPortExclusions'][0]['excludedScannerMatches'], ['port for Windows'])
            self.assertEqual(review['reviewedPortExclusions'][0]['sourceExcerpts'], binding['sourceExcerpts'])
            mutations = []
            value = copy.deepcopy(evidence); value['lastRevisionId'] += 1; mutations.append(value)
            value = copy.deepcopy(evidence); value['platformEvidenceRevisionId'] += 1; mutations.append(value)
            value = copy.deepcopy(evidence); value['sourceUrl'] += '?different'; mutations.append(value)
            value = copy.deepcopy(evidence)
            value['fullText'] += ' A Windows version was released the next year.'
            value['fullTextSha256'] = digest(value['fullText']); mutations.append(value)
            for value in mutations:
                target = game(); target['externalIds']['wikidata'] = qid
                before = copy.deepcopy(target)
                self.assertFalse(EXPANSION.apply_wikipedia_review(target, value, '2026-11-19T00:00:00Z'))
                self.assertEqual(target, before)
            other = copy.deepcopy(evidence); other['wikidataId'] = 'Q42'
            self.assertFalse(EXPANSION.apply_wikipedia_review(game(), other, '2026-11-19T00:00:00Z'))

    def test_cancelled_plan_review_never_suppresses_an_additional_actual_port_match(self):
        qid = 'Q2292272'
        evidence = wiki()
        binding = copy.deepcopy(EXPANSION.REVIEWED_PORT_EXCLUSIONS[qid])
        evidence.update({'wikidataId': qid, 'sourceUrl': binding['sourceUrl'],
                         'lastRevisionId': binding['revisionId'],
                         'platformEvidenceRevisionId': binding['revisionId']})
        evidence['fullText'] += '\n' + '\n'.join(binding['sourceExcerpts']) + '\nA Windows version was released the next year.'
        evidence['fullTextSha256'] = digest(evidence['fullText'])
        binding['fullTextSha256'] = evidence['fullTextSha256']
        with mock.patch.dict(EXPANSION.REVIEWED_PORT_EXCLUSIONS, {qid: binding}, clear=True):
            unresolved, excluded = EXPANSION.review_article_ports(qid, evidence, evidence['fullText'], evidence['fullTextSha256'])
            self.assertTrue(excluded)
            self.assertTrue(any('Windows' in item for item in unresolved))
            target = game(); target['externalIds']['wikidata'] = qid
            self.assertFalse(EXPANSION.apply_wikipedia_review(target, evidence, '2026-11-19T00:00:00Z'))

    def test_pc_engine_and_pc_fx_are_not_pc_port_indicators(self):
        for platform in ['PC Engine', 'PC-FX']:
            with self.subTest(platform=platform):
                evidence = wiki()
                evidence['fullText'] += f'\nThe game was released on {platform} in Japan.'
                evidence['fullTextSha256'] = digest(evidence['fullText'])
                self.assertTrue(EXPANSION.apply_wikipedia_review(game(), evidence, '2026-11-19T00:00:00Z'))
                infobox = CORPUS.wikipedia_platform_evidence('{{Infobox video game|platforms=[[' + platform + ']]}}')
                self.assertFalse(infobox['pcOrMobileIndicators'])

    def test_historical_computer_platform_infobox_claims_are_review_flags(self):
        for platform in ['Macintosh', 'ZX Spectrum', 'Amstrad CPC', 'MSX', 'NEC PC-8801']:
            with self.subTest(platform=platform):
                result = CORPUS.wikipedia_platform_evidence('{{Infobox video game|platforms=[[' + platform + ']]}}')
                self.assertTrue(result['found'])
                self.assertTrue(result['pcOrMobileIndicators'])

    def test_arcade_infobox_release_cannot_pass_a_console_only_review(self):
        for platform in ['[[Arcade video game|arcade]]', '[[Nintendo VS. System]]',
                         '[[PlayChoice-10]]', '[[Nintendo Super System]]']:
            with self.subTest(platform=platform):
                evidence = wiki()
                evidence['platformEvidence'] = CORPUS.wikipedia_platform_evidence(
                    '{{Infobox video game|platforms=[[Nintendo Entertainment System]], ' + platform + '}}')
                self.assertFalse(EXPANSION.apply_wikipedia_review(game(), evidence, '2026-11-19T00:00:00Z'))

    def test_display_hardware_comes_from_infobox_not_unsupported_wikidata_claims(self):
        target, evidence = game(), wiki()
        target['platforms'] = ['PlayStation', 'Xbox 360', 'PSP']
        claims = [{'id': 'QPlayStation', 'label': 'PlayStation'},
                  {'id': 'QXbox', 'label': 'Xbox 360'}, {'id': 'QPSP', 'label': 'PSP'}]
        target['source']['reportedPlatformClaims'] = copy.deepcopy(claims)
        self.assertTrue(EXPANSION.apply_wikipedia_review(target, evidence, '2026-11-19T00:00:00Z'))
        self.assertEqual(target['platforms'], ['PlayStation'])
        self.assertEqual(target['source']['reportedPlatformClaims'], claims)
        review = target['platformReview']['sourcePlatformClassification']
        self.assertEqual(review['wikidataOnlyHardware'], ['Xbox 360', 'PSP'])
        self.assertEqual(review['wikipediaOnlyHardware'], [])

        target, evidence = game(), wiki()
        target['platforms'] = ['PlayStation 2']
        self.assertTrue(EXPANSION.apply_wikipedia_review(target, evidence, '2026-11-19T00:00:00Z'))
        self.assertEqual(target['platforms'], ['PlayStation'])
        self.assertEqual(target['platformReview']['sourcePlatformClassification']['wikipediaOnlyHardware'], ['PlayStation'])

    def test_auxiliary_only_source_requires_compatible_concrete_hardware(self):
        cases = [('WiiWare', 'Wii'), ('DSiWare', 'Nintendo DSi'),
                 ('Nintendo e-Reader', 'Game Boy Advance'), ('PlayStation VR', 'PlayStation 4')]
        for auxiliary, hardware in cases:
            with self.subTest(auxiliary=auxiliary):
                evidence = wiki()
                evidence['platformEvidence'] = CORPUS.wikipedia_platform_evidence(
                    '{{Infobox video game|platforms=[[' + auxiliary + ']]}}')
                target = game(); target['platforms'] = [hardware]
                self.assertTrue(EXPANSION.apply_wikipedia_review(target, evidence, '2026-11-19T00:00:00Z'))
                self.assertEqual(target['platforms'], [hardware])
                self.assertTrue(target['platformReview']['sourcePlatformClassification']['auxiliaryHardwareReview'])
                for incompatible in [[auxiliary], ['Xbox 360'], []]:
                    target = game(); target['platforms'] = incompatible
                    before = copy.deepcopy(target)
                    self.assertFalse(EXPANSION.apply_wikipedia_review(target, evidence, '2026-11-19T00:00:00Z'))
                    self.assertEqual(target, before)

    def test_dsiware_channel_does_not_establish_an_original_ds_release(self):
        evidence = wiki()
        evidence['platformEvidence'] = CORPUS.wikipedia_platform_evidence(
            '{{Infobox video game|platforms=[[DSiWare]]}}')
        target = game()
        target['platforms'] = ['Nintendo DS']
        before = copy.deepcopy(target)
        self.assertFalse(EXPANSION.apply_wikipedia_review(target, evidence, '2026-11-19T00:00:00Z'))
        self.assertEqual(target, before, 'An enhanced-hardware service cannot validate the original DS claim')

    def test_unknown_only_infobox_does_not_borrow_console_status_from_wikidata(self):
        evidence = wiki()
        evidence['platformEvidence'] = CORPUS.wikipedia_platform_evidence(
            '{{Infobox video game|platforms=Unrecognized platform}}')
        self.assertFalse(EXPANSION.apply_wikipedia_review(game(), evidence, '2026-11-19T00:00:00Z'))


class SelectionIdentityTests(unittest.TestCase):
    def select(self, entities, baseline):
        labels = {'QPlayStation': {'labels': {'en': {'value': 'PlayStation'}}},
                  'QAdventure': {'labels': {'en': {'value': 'adventure game'}}}}
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            discovery = {'results': {'bindings': [
                {'game': {'value': 'https://www.wikidata.org/entity/' + qid},
                 'sitelinks': {'value': '10'}} for qid in entities]}}
            (cache / 'discovery.json').write_text(json.dumps(discovery))
            with mock.patch.object(EXPANSION, 'load_entities', return_value=entities), \
                    mock.patch.object(EXPANSION, 'load_labels', return_value=labels), \
                    contextlib.redirect_stdout(io.StringIO()):
                return EXPANSION.select(cache, baseline, cache / 'out.json', reviewed=False)

    def test_ordinary_hd_or_edition_titles_do_not_duplicate_a_steam_game(self):
        for name in ['Fixture Adventure HD', 'Fixture Adventure: Definitive Edition',
                     "Fixture Adventure Director's Cut"]:
            with self.subTest(name=name):
                baseline = [{'id': 'steam-1', 'steamId': 1, 'name': name, 'year': 2020}]
                result = self.select({'Q42': entity()}, baseline)
                self.assertFalse(result['entries'])
                self.assertEqual(result['rejectionCounts']['uncertain-title-or-edition-duplicate'], 1)

    def test_source_id_or_store_slug_collision_is_rejected_without_title_guessing(self):
        fixtures = [
            ({'id': 'wikidata-Q42', 'name': 'Different Name', 'year': 1998,
              'externalIds': {'wikidata': 'Q42'}}, 'baseline-wikidata-id'),
            ({'id': 'steam-1', 'steamId': 1, 'name': 'Different Name', 'year': 2020,
              'externalIds': {'igdbSlug': 'fixture'}}, 'baseline-store-identifier'),
        ]
        for record, reason in fixtures:
            with self.subTest(reason=reason):
                result = self.select({'Q42': entity(slug='fixture')}, [record])
                self.assertFalse(result['entries'])
                self.assertEqual(result['rejectionCounts'][reason], 1)

    def test_two_incoming_entities_with_same_exact_title_year_are_not_both_added(self):
        result = self.select({'Q42': entity(), 'Q43': entity('Q43')}, [])
        self.assertLessEqual(len(result['entries']), 1)

    def test_two_incoming_entities_with_one_igdb_identity_are_not_both_added(self):
        result = self.select({'Q42': entity(slug='fixture'),
                              'Q43': entity('Q43', name='Another Fixture', slug='fixture')}, [])
        self.assertLessEqual(len(result['entries']), 1)

    def test_missing_genre_can_use_exact_attributed_description_phrase(self):
        record = entity()
        record['claims'].pop('P136')
        description = '1998 real-time pet simulation video game'
        record['descriptions']['en']['value'] = description
        result = self.select({'Q42': record}, [])
        self.assertEqual(len(result['entries']), 1)
        accepted = result['entries'][0]['game']
        self.assertEqual(accepted['tags'], ['Life Sim', 'Simulation'])
        evidence = accepted['source']['genreDescriptionEvidence']
        self.assertEqual(evidence['rawDescription'], description)
        self.assertEqual(evidence['mappedPhrase'], 'real-time pet simulation video game')
        self.assertEqual(evidence['mappedTags'], accepted['tags'])
        self.assertEqual(evidence['sourceUrl'], 'https://www.wikidata.org/wiki/Q42')
        self.assertEqual(evidence['revision'], 99)

    def test_a_genre_in_the_title_cannot_supply_missing_source_metadata(self):
        record = entity(name='Real-time pet simulation video game')
        record['claims'].pop('P136')
        result = self.select({'Q42': record}, [])
        self.assertFalse(result['entries'])
        self.assertEqual(result['rejectionCounts']['unmapped-genre'], 1)

    def test_explicit_p136_genre_wins_over_description_fallback(self):
        record = entity()
        record['descriptions']['en']['value'] = '1998 real-time pet simulation video game'
        result = self.select({'Q42': record}, [])
        accepted = result['entries'][0]['game']
        self.assertEqual(accepted['tags'], ['Adventure'])
        self.assertNotIn('genreDescriptionEvidence', accepted['source'])


if __name__ == '__main__':
    unittest.main()
