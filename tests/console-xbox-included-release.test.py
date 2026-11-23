import copy
import hashlib
import importlib.util
import re
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import console_metadata_quality as quality
from console_metadata_reviews import apply_console_metadata_reviews
from console_xbox_included_release import included_claim, native_claim
spec = importlib.util.spec_from_file_location('included_release_audit', ROOT / 'scripts/audit-console-expansion-3.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class IncludedOriginalReleaseTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.game = {'id': 'wikidata-Q42', 'name': 'Fixture Instincts', 'year': 2005,
                     'description': 'Original prose.', 'platforms': ['Xbox', 'Xbox 360']}
        self.edition = 'Fixture Instincts Predator'
        self.store_url = 'https://www.xbox.com/en-us/games/store/fixture-instincts-predator/ABC123ABC123'
        self.native_url = 'https://news.xbox.com/en-us/2016/01/25/fixture-sale/'
        store = ('<html><head><title>Buy Fixture Instincts Predator | XBOX</title></head><body>'
                 '<h1>Fixture Instincts Predator</h1><h2>Description</h2>'
                 '<p>Based on Ubisoft\'s award-winning franchise, Fixture Instincts Predator™ includes two games in one—'
                 'all new Fixture Instincts Predator content, as well as the original Fixture Instincts™ game.</p>'
                 '<h2>Published by</h2><p>Ubisoft</p><h2>Release date</h2><p>3/28/2006</p>'
                 '<h2>Play with</h2><p>XBOX One</p><p>XBOX Series X|S</p></body></html>').encode()
        native = ('<html><head><title>Fixture Sale - XBOX Wire</title></head><body>'
                  '<div class="art-by__meta">January 25, 2016 · 2 min read</div><article>'
                  '<p>Here are this week’s games and add-on deals on the Xbox Games Store. Discounts are valid now through 01 February 2016.</p>'
                  '<h4>Xbox One Deals</h4><table class="sortable"><thead><tr><th>Content Title</th><th>Content Type</th><th>Discount</th><th>Notes</th></tr></thead>'
                  '<tbody><tr><td>Unrelated One Game</td><td>Xbox One Game</td><td>60%</td><td>DWG</td></tr></tbody></table>'
                  '<h4>Xbox 360 Deals</h4><table class="sortable"><thead><tr><th>Content Title</th><th>Content Type</th><th>Discount</th><th>Notes</th></tr></thead>'
                  '<tbody><tr><td><a href="http://marketplace.xbox.com/Product/Fixture/123?DownloadType=Game">Fixture Instincts Predator</a></td>'
                  '<td>Arcade</td><td>75%</td><td>DWG</td></tr></tbody></table><p>' + 'Archived sale context. ' * 40 + '</p></article></body></html>').encode()
        native = native.replace(b'</th>', b'</th>\n').replace(b'</td>', b'</td>\n')
        self.store, self.store_page = self.archive(self.store_url, store)
        self.native, self.native_page = self.archive(self.native_url, native)
        self.native['availabilityClaim'] = native_claim(self.native_page, native, self.native_url, self.edition, quality.supplemental_title_key)
        self.store['releaseClaim'] = included_claim(self.store_page, self.store_url, self.game, '2026-11-23', self.native['availabilityClaim'], quality.supplemental_title_key)
        self.proof = {'kind': 'archived-primary-release-proof', 'field': 'platforms', 'platforms': ['Xbox 360'],
                      'metadataOnly': True, 'sourceUrl': self.store_url, 'basis': 'Original game explicitly included in an actually sold native edition.',
                      'primaryReleaseArtifact': self.store, 'nativeReleaseArtifact': self.native}

    def archive(self, url, raw):
        source_id = quality.digest(url)[:24]
        relative = '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        page = quality.extract_supplemental_html(raw)
        return ({'sourceId': source_id, 'sourceUrl': url, 'finalUrl': url, 'fetchedAt': '2026-11-23T00:00:00Z',
                 'rawFile': relative, 'rawSha256': hashlib.sha256(raw).hexdigest(), 'textSha256': quality.digest(page['text']),
                 'extractionVersion': 'visible-html-v2', 'title': page['title']}, page)

    def assess(self, proof=None):
        proof = copy.deepcopy(self.proof if proof is None else proof)
        game = copy.deepcopy(self.game)
        ledger = {'version': 1, 'checkedAt': '2026-11-23', 'entries': [{'id': game['id'], 'name': game['name'], 'year': game['year'],
            'sourceDescriptionSha256': quality.digest(game['description']), 'expectedFields': {'platforms': game['platforms']},
            'fields': {'platforms': game['platforms']}, 'evidence': [proof], 'reason': proof['basis']}]}
        apply_console_metadata_reviews([game], ledger)
        with patch.object(quality, 'ROOT', self.root):
            retained = quality.reviewed_release_proofs(game, ledger)
        checked = retained['Xbox 360'][0] if retained else proof
        with patch.object(audit, 'ROOT', self.root):
            accepted = audit.archived_primary_release_valid(game, checked, ledger)
        return game, checked, ledger, retained, accepted

    def test_explicit_included_original_and_actual_native_sale_both_required(self):
        _, _, _, retained, accepted = self.assess()
        self.assertEqual(set(retained), {'Xbox 360'})
        self.assertTrue(accepted)
        claim = self.proof['primaryReleaseArtifact']['releaseClaim']
        self.assertEqual(claim['releaseDates'], {})
        self.assertEqual(claim['nativeAvailableByDate'], '2016-01-25')
        self.assertEqual(claim['editionReleaseDate'], '2006-03-28')
        for field in ['nativeReleaseArtifact', 'primaryReleaseArtifact']:
            proof = copy.deepcopy(self.proof)
            proof.pop(field)
            self.assertEqual(self.assess(proof)[3], {})
            self.assertFalse(self.assess(proof)[4])

    def test_missing_changed_archive_and_future_or_prepublication_acquisition_rejected(self):
        for field, value in [('rawSha256', 'a' * 64), ('textSha256', 'b' * 64), ('fetchedAt', '2040-01-01T00:00:00Z'),
                             ('fetchedAt', '2016-01-01T00:00:00Z'), ('finalUrl', 'https://publisher.example/other')]:
            proof = copy.deepcopy(self.proof)
            proof['nativeReleaseArtifact'][field] = value
            with self.subTest(field=field):
                self.assertEqual(self.assess(proof)[3], {})
                self.assertFalse(self.assess(proof)[4])
        (self.root / self.native['rawFile']).unlink()
        self.assertFalse(self.assess()[4])

    def test_compatibility_addon_another_game_or_moved_row_cannot_prove_native_release(self):
        path = self.root / self.native['rawFile']
        original = path.read_bytes()
        for before, after in [('Xbox 360 Deals', 'Xbox One Backward Compatibility'), ('<td>Arcade</td>', '<td>Add-On</td>'),
                              ('Fixture Instincts Predator', 'Other Instincts Predator'), ('DownloadType=Game', 'DownloadType=Avatar')]:
            raw = original.replace(before.encode(), after.encode())
            proof = copy.deepcopy(self.proof)
            artifact, page = self.archive(self.native_url, raw)
            artifact['availabilityClaim'] = proof['nativeReleaseArtifact']['availabilityClaim']
            proof['nativeReleaseArtifact'] = artifact
            with self.subTest(after=after):
                with self.assertRaises(ValueError):
                    native_claim(page, raw, self.native_url, self.edition, quality.supplemental_title_key)
                self.assertFalse(self.assess(proof)[4])
        # A real title row elsewhere on the page does not enter this device table.
        raw = original.replace(b'<h4>Xbox One Deals</h4>', b'<h4>Xbox 360 Deals</h4>')
        with self.assertRaises(ValueError):
            native_claim(quality.extract_supplemental_html(raw), raw, self.native_url, self.edition, quality.supplemental_title_key)
        target = re.search(br'(?s)<tr><td><a [^>]+>Fixture Instincts Predator</a></td>.*?</tr>', original)[0]
        moved = original.replace(target, b'<tr><td>Other Native Game</td>\n<td>Arcade</td>\n<td>75%</td>\n<td>DWG</td>\n</tr>')
        moved = moved.replace(b'</tbody></table>', target + b'</tbody></table>', 1)
        proof = copy.deepcopy(self.proof)
        artifact, page = self.archive(self.native_url, moved)
        artifact['availabilityClaim'] = self.native['availabilityClaim']
        proof['nativeReleaseArtifact'] = artifact
        with self.assertRaises(ValueError):
            native_claim(page, moved, self.native_url, self.edition, quality.supplemental_title_key)
        self.assertEqual(self.assess(proof)[3], {})
        self.assertFalse(self.assess(proof)[4])
        path.write_bytes(original)

    def test_modern_play_with_devices_cannot_replace_literal_original_relationship(self):
        path = self.root / self.store['rawFile']
        raw = path.read_bytes().replace(b'as well as the original Fixture Instincts', b'with music from Fixture Instincts')
        proof = copy.deepcopy(self.proof)
        artifact, page = self.archive(self.store_url, raw)
        artifact['releaseClaim'] = self.store['releaseClaim']
        proof['primaryReleaseArtifact'] = artifact
        self.assertFalse(self.assess(proof)[4])
        with self.assertRaises(ValueError):
            included_claim(page, self.store_url, self.game, '2026-11-23', self.native['availabilityClaim'], quality.supplemental_title_key)

    def test_full_ledger_source_prose_and_hardware_projection_remain_guarded(self):
        game, proof, ledger, _, _ = self.assess()
        with patch.object(audit, 'ROOT', self.root):
            self.assertFalse(audit.archived_primary_release_valid(game, proof, {'version': 1, 'entries': []}))
            game['consoleMetadataReview']['sourceDescriptionSha256'] = 'a' * 64
            self.assertFalse(audit.archived_primary_release_valid(game, proof, ledger))
        proof = copy.deepcopy(self.proof)
        proof['platforms'] = ['Xbox One']
        self.assertEqual(self.assess(proof)[3], {})
        self.assertFalse(self.assess(proof)[4])


if __name__ == '__main__':
    unittest.main()
