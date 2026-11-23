import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import console_metadata_quality as quality
from console_metadata_reviews import apply_console_metadata_reviews
from console_nintendo_reward_release import reward_claim
spec = importlib.util.spec_from_file_location('reward_release_audit', ROOT / 'scripts/audit-console-expansion-3.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class NintendoRewardReleaseTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.game = {'id': 'wikidata-Q42', 'name': 'Fixture: Touched!', 'year': 2004,
                     'description': 'Original prose.', 'platforms': ['Nintendo DS', 'Nintendo 3DS']}
        self.url = 'https://my.nintendo.com/rewards/83b11e1ecaa11422'
        self.reward = {'context': {'parameters': {}, 'pathParameters': {'rewardId': '83b11e1ecaa11422'}}, 'data': {
            'id': '83b11e1ecaa11422', 'title': self.game['name'], 'links': {'myNintendo': {'href': self.url}},
            'category': 'download_code', 'type': 'download_code', 'disabled': False, 'visibility': 'visible', 'visible': False,
            'beginsAt': None, 'beginsAtLocalTime': False, 'endsAtLocalTime': False, 'itemId': 'MYTWLNZ2AT',
            'points': [{'amount': 1000, 'category': 'platinum'}], 'tags': ['3ds', 'offdevice_eshop'],
            'createdAt': 1458000931, 'endsAt': 1467360000, 'updatedAt': 1612201227,
            'description': 'Originally released in 2005 for the Nintendo DS, this action game is now available for your Nintendo 3DS system. Enjoy more than 180 microgames using touch controls.',
            'notice': 'The download code will be displayed once you redeem your points for this reward. Visit the Nintendo eShop on your Nintendo 3DS system and enter your code to download this game.<br>*A Nintendo 3DS system is required to use this reward.<br>*This game will be saved in system memory as "DSiWare" and will require 214 open blocks. More instructions.'}}
        self.proof = {'kind': 'archived-primary-release-proof', 'field': 'platforms', 'platforms': ['Nintendo 3DS'],
                      'metadataOnly': True, 'sourceMethod': 'publisher-embedded-api-reward-detail-v1',
                      'sourceUrl': self.url, 'basis': 'Exact historical own-title actual download-code reward.'}
        self.proof['primaryReleaseArtifact'] = self.archive(self.reward, claim=True)

    def archive(self, reward, *, claim=False, extra=None):
        response = {'api_reward_detail': reward, **(extra or {})}
        encoded = json.dumps(json.dumps(response, ensure_ascii=False, separators=(',', ':')), ensure_ascii=False)
        raw = ('<html><head><title>' + self.game['name'] + ' | Rewards | My Nintendo</title></head><body><script>\n'
               '        embeddedResponses: JSON.parse(' + encoded + '),\n</script></body></html>').encode()
        source_id = quality.digest(self.url)[:24]
        path = self.root / ('.cache/console-expansion-3/supplemental/raw/' + source_id + '.html')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        page = quality.extract_supplemental_html(raw)
        artifact = {'sourceId': source_id, 'sourceUrl': self.url, 'finalUrl': self.url, 'fetchedAt': '2026-11-23T00:00:00Z',
            'rawFile': str(path.relative_to(self.root)), 'rawSha256': hashlib.sha256(raw).hexdigest(),
            'textSha256': quality.digest(page['text']), 'extractionVersion': 'visible-html-v2', 'title': page['title']}
        if claim:
            artifact['releaseClaim'] = reward_claim(raw, self.url, self.game, '2026-11-23', quality.PLATFORMS.CUTOFF, page)
        return artifact

    def assess(self, proof=None):
        proof = copy.deepcopy(self.proof if proof is None else proof)
        game = copy.deepcopy(self.game)
        ledger = {'version': 1, 'checkedAt': '2026-11-23', 'entries': [{'id': game['id'], 'name': game['name'], 'year': game['year'],
            'sourceDescriptionSha256': quality.digest(game['description']), 'expectedFields': {'platforms': game['platforms']},
            'fields': {'platforms': game['platforms']}, 'evidence': [proof], 'reason': proof['basis']}]}
        apply_console_metadata_reviews([game], ledger)
        with patch.object(quality, 'ROOT', self.root):
            retained = quality.reviewed_release_proofs(game, ledger)
        bound = retained['Nintendo 3DS'][0] if retained else proof
        with patch.object(audit, 'ROOT', self.root):
            accepted = audit.archived_primary_release_valid(game, bound, ledger)
        return game, bound, ledger, retained, accepted

    def test_actual_embedded_own_expired_download_is_metadata_without_a_fabricated_launch_date(self):
        game, _, _, retained, accepted = self.assess()
        self.assertTrue(accepted)
        self.assertEqual(set(retained), {'Nintendo 3DS'})
        claim = self.proof['primaryReleaseArtifact']['releaseClaim']
        self.assertEqual(claim['releaseDates'], {})
        self.assertEqual(claim['observedAvailableOn'], '2026-11-23')
        self.assertEqual(claim['offerEndedAt'], '2016-07-01T08:00:00Z')
        self.assertEqual(game['year'], 2004)
        self.assertEqual(self.proof['primaryReleaseArtifact']['textSha256'], quality.digest(''))

    def test_wrong_title_reward_context_future_offer_or_test_record_cannot_pass(self):
        cases = [('title', 'Fixture Remake'), ('id', 'aaaaaaaaaaaaaaaa'), ('type', 'coupon'), ('category', 'coupon'),
                 ('disabled', True), ('visibility', 'hidden'), ('visible', True), ('endsAt', 2200000000),
                 ('createdAt', 1700000000), ('updatedAt', 1460000000), ('endsAtLocalTime', True)]
        for field, value in cases:
            changed = copy.deepcopy(self.reward)
            changed['data'][field] = value
            artifact = self.archive(changed)
            artifact['releaseClaim'] = self.proof['primaryReleaseArtifact']['releaseClaim']
            proof = {**self.proof, 'primaryReleaseArtifact': artifact}
            with self.subTest(field=field):
                self.assertEqual(self.assess(proof)[3], {})
                self.assertFalse(self.assess(proof)[4])

    def test_other_platform_compatibility_or_preannouncement_is_not_original_download_release(self):
        for field, before, after in [('description', 'is now available', 'will be available'),
                                     ('description', 'your Nintendo 3DS system', 'your Nintendo Switch system'),
                                     ('notice', 'enter your code to download this game', 'play an existing compatible Nintendo DS cartridge')]:
            changed = copy.deepcopy(self.reward)
            changed['data'][field] = changed['data'][field].replace(before, after)
            artifact = self.archive(changed)
            artifact['releaseClaim'] = self.proof['primaryReleaseArtifact']['releaseClaim']
            self.assertFalse(self.assess({**self.proof, 'primaryReleaseArtifact': artifact})[4])

    def test_other_reward_list_cannot_replace_exact_detail_and_no_javascript_is_executed(self):
        changed = copy.deepcopy(self.reward)
        changed['context']['pathParameters']['rewardId'] = 'bbbbbbbbbbbbbbbb'
        artifact = self.archive(changed, extra={'api_reward_list': {'data': {'items': [self.reward['data']]}}})
        artifact['releaseClaim'] = self.proof['primaryReleaseArtifact']['releaseClaim']
        self.assertFalse(self.assess({**self.proof, 'primaryReleaseArtifact': artifact})[4])
        self.archive(self.reward, claim=True)
        path = self.root / self.proof['primaryReleaseArtifact']['rawFile']
        path.write_bytes(path.read_bytes().replace(b'embeddedResponses: JSON.parse(', b'embeddedResponses: executeInstead('))
        self.assertFalse(self.assess()[4])

    def test_full_applied_ledger_artifact_and_projection_are_required(self):
        game, proof, ledger, _, _ = self.assess()
        with patch.object(audit, 'ROOT', self.root):
            self.assertFalse(audit.archived_primary_release_valid(game, proof, {'version': 1, 'entries': []}))
            game['consoleMetadataReview']['sourceDescriptionSha256'] = 'a' * 64
            self.assertFalse(audit.archived_primary_release_valid(game, proof, ledger))
        for field, value in [('rawSha256', 'b' * 64), ('fetchedAt', '2016-03-31T00:00:00Z')]:
            changed = copy.deepcopy(self.proof)
            changed['primaryReleaseArtifact'][field] = value
            self.assertFalse(self.assess(changed)[4])
        changed = copy.deepcopy(self.proof)
        changed.pop('sourceMethod')
        self.assertEqual(self.assess(changed)[3], {})
        self.assertFalse(self.assess(changed)[4])


if __name__ == '__main__':
    unittest.main()
