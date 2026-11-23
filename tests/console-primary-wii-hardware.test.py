import copy
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import console_metadata_quality as quality
from console_metadata_reviews import apply_console_metadata_reviews
from console_primary_wii_hardware import release_card

spec = importlib.util.spec_from_file_location('primary_wii_audit', ROOT / 'scripts/audit-console-expansion-3.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class PrimaryWiiHardwareTests(unittest.TestCase):
    def setUp(self):
        quality.display_prose('')
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.game = {'id': 'wikidata-Q42', 'name': 'Fixture Quest', 'year': 2000,
                     'description': 'Preserved prose.', 'platforms': ['Wii'], 'externalIds': {'wikidata': 'Q42'}}
        self.url = 'https://www.nintendo.com/en-gb/Games/WiiWare/Fixture-42.html'
        self.raw = b'<html><title>Fixture Quest | WiiWare | Nintendo UK</title><main><h1>Fixture Quest</h1><div>System: Wii Release date: 01/01/2000</div><p>Original product information.</p></main></html>'
        source_id = quality.digest(self.url)[:24]
        self.path = self.root / ('.cache/console-expansion-3/supplemental/raw/' + source_id + '.html')
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(self.raw)
        extracted = quality.extract_supplemental_html(self.raw)
        artifact = {'sourceId': source_id, 'sourceUrl': self.url, 'finalUrl': self.url,
                    'fetchedAt': '2026-11-23T00:00:00Z', 'rawFile': str(self.path.relative_to(self.root)),
                    'rawSha256': __import__('hashlib').sha256(self.raw).hexdigest(),
                    'textSha256': quality.digest(extracted['text']), 'title': extracted['title'],
                    'extractionVersion': 'visible-html-v2', 'releaseCard': release_card(extracted, self.url, self.game['name'])}
        self.proof = {'field': 'platforms', 'kind': 'primary-released-hardware-proof', 'metadataOnly': True,
                      'platforms': ['Wii'], 'sourceUrl': self.url, 'basis': 'Exact official released product card.',
                      'primaryArtifact': artifact}
        raw = '{{Infobox video game|title=Fixture Quest|platforms=[[WiiWare]]|released=2000}}\n\n\'\'\'Fixture Quest\'\'\' is a game.'
        self.data = {'wikidataId': 'Q42', 'sourceUrl': 'https://en.wikipedia.org/wiki/Fixture_Quest',
                     'lastRevisionId': 123, 'revisionWikitext': raw, 'revisionWikitextSha256': quality.digest(raw)}
        self.box = {'title': 'Fixture Quest', 'platforms': '[[WiiWare]]', 'released': '2000'}
        self.source = {'wikidata': 'Q42', 'sourceUrl': self.data['sourceUrl'], 'sourceRevision': 123,
                       'revisionWikitextSha256': self.data['revisionWikitextSha256']}

    def assess(self, proof=None, game=None):
        game = copy.deepcopy(self.game if game is None else game)
        proof = copy.deepcopy(self.proof if proof is None else proof)
        ledger = {'version': 1, 'checkedAt': '2026-11-23', 'entries': [
            {'id': game['id'], 'name': game['name'], 'year': game['year'],
             'sourceDescriptionSha256': quality.digest(game['description']), 'checkedAt': '2026-11-23',
             'fields': {'platforms': game['platforms']}, 'expectedFields': {'platforms': game['platforms']},
             'evidence': [proof], 'reason': proof['basis']}]}
        apply_console_metadata_reviews([game], ledger)
        with patch.object(quality, 'ROOT', self.root):
            hardware = quality.source_hardware_review(self.data, game, self.box, ledger)
        with patch.object(audit, 'ROOT', self.root), patch.object(audit, 'frozen_article', return_value=self.data):
            accepted = audit.verified_primary_wii_hardware(game, self.source, hardware, ledger)
        return game, hardware, ledger, accepted

    def test_exact_primary_artifact_supports_wii_without_inferring_from_wiiware(self):
        _, hardware, _, accepted = self.assess()
        self.assertTrue(accepted)
        self.assertEqual(hardware['sourcePlatforms'], [])
        self.assertEqual(hardware['sourceAuxiliaryPlatforms'], ['WiiWare'])
        self.assertEqual(hardware['holds'], [])
        bare = copy.deepcopy(self.proof)
        bare.pop('primaryArtifact')
        _, hardware, _, accepted = self.assess(bare)
        self.assertFalse(accepted)
        # Existing guarded manual proofs retain their production behavior;
        # the independent auxiliary-only path still requires archived bytes.
        self.assertEqual(hardware['holds'], [])

    def test_missing_or_forged_artifact_never_supports_the_platform(self):
        for field, value in [('rawSha256', 'a' * 64), ('textSha256', 'b' * 64), ('title', 'Other product'),
                             ('rawFile', '.cache/console-expansion-3/supplemental/raw/missing.html'),
                             ('finalUrl', 'https://publisher.example/forged')]:
            proof = copy.deepcopy(self.proof)
            proof['primaryArtifact'][field] = value
            with self.subTest(field=field):
                _, hardware, _, accepted = self.assess(proof)
                self.assertFalse(accepted)
                self.assertTrue(hardware['unsupportedRecordOnlyConsolePlatforms'])
        self.path.unlink()
        self.assertFalse(self.assess()[3])

    def test_other_title_hardware_or_release_year_cannot_reuse_a_valid_artifact(self):
        for changed in ('title', 'platform', 'year', 'alias'):
            proof = copy.deepcopy(self.proof)
            if changed == 'title':
                proof['primaryArtifact']['releaseCard']['productTitle'] = 'Other game'
            elif changed == 'platform':
                proof['platforms'] = ['Nintendo DS']
            elif changed == 'year':
                proof['primaryArtifact']['releaseCard']['releaseDate'] = '2001-01-01'
            else:
                proof['primaryArtifact']['reviewedTitleAlias'] = {'value': 'Fixture Quest', 'excerpt': 'Invented relationship.'}
            with self.subTest(changed=changed):
                self.assertFalse(self.assess(proof)[3])
        game = copy.deepcopy(self.game)
        game['platforms'] = ['Nintendo DS']
        self.assertFalse(self.assess(game=game)[3])

    def test_missing_or_changed_applied_ledger_is_rejected_independently(self):
        game, hardware, ledger, accepted = self.assess()
        self.assertTrue(accepted)
        with patch.object(audit, 'ROOT', self.root), patch.object(audit, 'frozen_article', return_value=self.data):
            self.assertFalse(audit.verified_primary_wii_hardware(game, self.source, hardware, {'version': 1, 'entries': []}))
            changed = copy.deepcopy(ledger)
            changed['entries'][0]['reason'] += ' Extra metadata merged.'
            self.assertFalse(audit.verified_primary_wii_hardware(game, self.source, hardware, changed))
            game['consoleMetadataReview']['originalFields']['platforms'] = ['Nintendo DS']
            self.assertFalse(audit.verified_primary_wii_hardware(game, self.source, hardware, ledger))

    def test_auxiliary_field_cannot_be_changed_or_generalized(self):
        game, hardware, ledger, _ = self.assess()
        for changed in ('auxiliary', 'raw'):
            data, result = copy.deepcopy(self.data), copy.deepcopy(hardware)
            if changed == 'auxiliary':
                result['sourceAuxiliaryPlatforms'] = ['Nintendo eShop']
            else:
                data['revisionWikitext'] = data['revisionWikitext'].replace('[[WiiWare]]', '[[Nintendo DS]]')
            with self.subTest(changed=changed), patch.object(audit, 'ROOT', self.root), patch.object(audit, 'frozen_article', return_value=data):
                self.assertFalse(audit.verified_primary_wii_hardware(game, self.source, result, ledger))


if __name__ == '__main__':
    unittest.main()
