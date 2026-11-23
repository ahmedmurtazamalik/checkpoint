import copy
import hashlib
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
from console_primary_release_artifact import release_claim
spec = importlib.util.spec_from_file_location('primary_release_audit', ROOT / 'scripts/audit-console-expansion-3.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class PrimaryReleaseArtifactTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.url = 'https://blog.playstation.com/2008/01/10/playstation-store-update/'
        self.game = {'id': 'wikidata-Q42', 'name': 'Fixture Quest', 'year': 1997,
                     'description': 'Original prose.', 'platforms': ['PlayStation', 'PlayStation 3', 'PSP']}
        raw = b'<html><head><title>PlayStation Store Update</title></head><body>January 10, 2008<h1>PlayStation Store Update</h1><h2>PS one Classics for PS3 / PSP</h2><p>Fixture Quest ($5.99)</p></body></html>'
        source_id = quality.digest(self.url)[:24]
        self.path = self.root / ('.cache/console-expansion-3/supplemental/raw/' + source_id + '.html')
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(raw)
        extracted = quality.extract_supplemental_html(raw)
        self.proof = {'field': 'platforms', 'kind': 'archived-primary-release-proof', 'metadataOnly': True,
                      'sourceUrl': self.url, 'basis': 'Exact positive original release roster.', 'platforms': ['PlayStation 3', 'PSP'],
                      'primaryReleaseArtifact': {'sourceId': source_id, 'sourceUrl': self.url, 'finalUrl': self.url,
                          'fetchedAt': '2026-11-23T00:00:00Z', 'rawFile': str(self.path.relative_to(self.root)),
                          'rawSha256': hashlib.sha256(raw).hexdigest(), 'textSha256': quality.digest(extracted['text']),
                          'extractionVersion': 'visible-html-v2', 'title': extracted['title'],
                          'releaseClaim': release_claim(extracted, self.url, self.game, '2026-11-23', quality.supplemental_title_key)}}

    def assess(self, proof=None):
        proof = copy.deepcopy(self.proof if proof is None else proof)
        game = copy.deepcopy(self.game)
        ledger = {'version': 1, 'checkedAt': '2026-11-23', 'entries': [
            {'id': game['id'], 'name': game['name'], 'year': game['year'], 'sourceDescriptionSha256': quality.digest(game['description']),
             'fields': {'platforms': game['platforms']}, 'expectedFields': {'platforms': game['platforms']},
             'evidence': [proof], 'reason': proof['basis']}]}
        apply_console_metadata_reviews([game], ledger)
        with patch.object(quality, 'ROOT', self.root):
            retained = quality.reviewed_release_proofs(game, ledger)
        checked = next(iter(retained.values()))[0] if retained else proof
        with patch.object(audit, 'ROOT', self.root):
            accepted = audit.archived_primary_release_valid(game, checked, ledger)
        return game, checked, ledger, retained, accepted

    def test_actual_released_store_roster_and_full_applied_ledger_are_required(self):
        _, _, _, retained, accepted = self.assess()
        self.assertEqual(set(retained), {'PlayStation 3', 'PSP'})
        self.assertTrue(accepted)
        bare = copy.deepcopy(self.proof)
        bare.pop('primaryReleaseArtifact')
        self.assertEqual(self.assess(bare)[3], {})
        self.assertFalse(self.assess(bare)[4])

    def test_forged_missing_or_changed_artifact_cannot_establish_hardware(self):
        for field, value in [('rawSha256', 'a' * 64), ('textSha256', 'b' * 64), ('title', 'Other page'),
                             ('sourceUrl', 'https://publisher.example/forged'), ('fetchedAt', '2040-01-01T00:00:00Z')]:
            proof = copy.deepcopy(self.proof)
            proof['primaryReleaseArtifact'][field] = value
            with self.subTest(field=field):
                self.assertEqual(self.assess(proof)[3], {})
                self.assertFalse(self.assess(proof)[4])
        self.path.unlink()
        self.assertFalse(self.assess()[4])

    def test_other_platform_title_date_or_compact_binding_is_rejected(self):
        for field, value in [('platforms', ['Nintendo DS']), ('originalTitle', 'Other Game'),
                             ('releaseDates', {'PlayStation 3': '2040-01-01', 'PSP': '2040-01-01'}),
                             ('observedAvailableOn', '1997-01-01')]:
            proof = copy.deepcopy(self.proof)
            proof['primaryReleaseArtifact']['releaseClaim'][field] = value
            with self.subTest(field=field):
                self.assertFalse(self.assess(proof)[4])
        game, proof, ledger, _, _ = self.assess()
        with patch.object(audit, 'ROOT', self.root):
            self.assertFalse(audit.archived_primary_release_valid(game, proof, {'version': 1, 'entries': []}))
            game['consoleMetadataReview']['sourceDescriptionSha256'] = 'a' * 64
            self.assertFalse(audit.archived_primary_release_valid(game, proof, ledger))

    def test_compatibility_or_another_collection_game_is_not_a_release(self):
        for before, after in [('PS one Classics for PS3 / PSP', 'Compatible with PS3 / PSP'),
                              ('Fixture Quest ($5.99)', 'Other Game ($5.99)')]:
            text = self.path.read_bytes().replace(before.encode(), after.encode())
            extracted = quality.extract_supplemental_html(text)
            with self.subTest(changed=before), self.assertRaises(ValueError):
                release_claim(extracted, self.url, self.game, '2026-11-23', quality.supplemental_title_key)

    def test_later_classic_entry_is_bounded_by_actual_next_heading(self):
        self.game['name'] = "Fixture: Ripto's Rage!"
        for header in ['PSone Classics PS3 / PSP', 'PSone Classics – PS3 / PSP']:
            raw = ('<html><head><title>PlayStation Store Update</title></head><body>May 14, 2009'
                   '<h1>PlayStation Store Update</h1><h2>' + header + '</h2>'
                   '<p>Other game ($5.99)</p><p>Another game ($5.99)</p>'
                   '<p>FIXTURE: Ripto’s Rage! ($5.99)</p><h2>Game Demos</h2><p>Unrelated demo</p></body></html>').encode()
            self.path.write_bytes(raw)
            extracted = quality.extract_supplemental_html(raw)
            artifact = self.proof['primaryReleaseArtifact']
            artifact.update(rawSha256=hashlib.sha256(raw).hexdigest(), textSha256=quality.digest(extracted['text']),
                            releaseClaim=release_claim(extracted, self.url, self.game, '2026-11-23', quality.supplemental_title_key))
            with self.subTest(header=header):
                self.assertTrue(self.assess()[4])
            moved = raw.replace('<p>FIXTURE: Ripto’s Rage! ($5.99)</p><h2>Game Demos</h2>'.encode(),
                                '<h2>Game Demos</h2><p>FIXTURE: Ripto’s Rage! ($5.99)</p>'.encode())
            with self.assertRaises(ValueError):
                release_claim(quality.extract_supplemental_html(moved), self.url, self.game, '2026-11-23', quality.supplemental_title_key)
            plain = raw.replace(('<h2>' + header + '</h2>').encode(), ('<p>' + header + '</p>').encode())
            with self.assertRaises(ValueError):
                release_claim(quality.extract_supplemental_html(plain), self.url, self.game, '2026-11-23', quality.supplemental_title_key)


if __name__ == '__main__':
    unittest.main()
