import copy
import hashlib
import importlib.util
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import console_metadata_quality as quality
from console_metadata_reviews import apply_console_metadata_reviews
from console_release_chronology import article_claim, official_claim
import console_release_chronology_audit
spec = importlib.util.spec_from_file_location('chronology_audit', ROOT / 'scripts/audit-console-expansion-3.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class ReleaseChronologyTests(unittest.TestCase):
    def setUp(self):
        quality.display_prose('')
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.game = {'id': 'wikidata-Q42', 'name': 'Fixture Sports Club', 'year': 2013,
                     'platforms': ['Wii U'], 'description': 'Original prose.', 'externalIds': {'wikidata': 'Q42'}}
        self.box = {'title': self.game['name'], 'platforms': '[[Wii U]]', 'released':
            '{{Video game release|EU|July 11, 2014|AU|July 12, 2014|JP|July 17, 2014|NA|July 25, 2014}}'}
        raw = ("{{Infobox video game|title=Fixture Sports Club|platforms=[[Wii U]]|released=" + self.box['released'] + "}}\n"
            "'''''Fixture Sports Club''''' is a 2014 sports simulation video game.\n"
            "=== Announcement and release ===\n"
            "The game was released initially on the [[Nintendo eShop]] to push Nintendo's digital distribution strategy, with shared ideas. "
            "The first set of sports, Bowling and Tennis, were released in Japan on October 30, 2013, and in Europe and North America on November 7, 2013. "
            "The complete version was physically sold separately starting in 2014 on July 11 in Europe, July 12 in Australia, July 17 in Japan, and July 25 in North America.\n"
            "== Reception ==\nUnrelated text.")
        self.data = {'title': self.game['name'], 'sourceUrl': 'https://en.wikipedia.org/wiki/Fixture_Sports_Club',
            'qualityProductSelection': 'exact-product-title', 'lastRevisionId': 123, 'wikidataId': 'Q42',
            'revisionWikitext': raw, 'revisionWikitextSha256': quality.digest(raw)}
        self.proof = {'kind': 'archived-digital-first-release-chronology', 'field': 'year', 'metadataOnly': True,
            'basis': 'Retain both the digital launch and the later complete retail package of the same title.',
            'sourceUrl': self.data['sourceUrl'], 'sourceRevision': 123, 'sourceSha256': self.data['revisionWikitextSha256'],
            'articleChronology': article_claim(self.game, self.data, self.box, quality.PLATFORMS), 'primaryArtifacts': {}}
        bodies = {
            'product': ('https://www.nintendo.com/en-gb/Games/Wii-U-download-software/Fixture-123.html',
                '<title>Fixture Sports Club | Games | Nintendo UK</title><h1>Fixture Sports Club</h1>'
                '<p>System: Wii U Release date: 07/11/2013</p><p>How you enjoy Fixture Sports Club is up to you. '
                'The retail version gives you full, unlimited access to all five sports, while the download software '
                'offers a range of timed passes that let you choose which sports to play, and for how long.</p>'),
            'launch': ('https://www.nintendo.com/en-gb/News/2013/November/Fixture-456.html',
                '<title>Available on Nintendo eShop now: Fixture Sports Club | News | Nintendo UK</title>'
                '<h1>Available on Nintendo eShop now: Fixture Sports Club</h1><p>07/11/2013</p>'
                '<p>Fixture Sports Club is available to download now from Nintendo eShop, only on Wii U.</p>')}
        for role, (url, body) in bodies.items():
            raw_html = ('<html><head></head><body>' + body + '</body></html>').encode()
            source_id = quality.digest(url)[:24]
            relative = '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw_html)
            extracted = quality.extract_supplemental_html(raw_html)
            self.proof['primaryArtifacts'][role] = {'sourceId': source_id, 'sourceUrl': url, 'finalUrl': url,
                'rawFile': relative, 'rawSha256': hashlib.sha256(raw_html).hexdigest(), 'textSha256': quality.digest(extracted['text']),
                'fetchedAt': '2026-11-23T00:00:00Z', 'extractionVersion': 'visible-html-v2', 'title': extracted['title'],
                'releaseClaim': official_claim(extracted, url, role, self.game)}

    def assess(self, proof=None, game=None, data=None, box=None):
        game = copy.deepcopy(self.game if game is None else game)
        data = self.data if data is None else data
        box = self.box if box is None else box
        proof = copy.deepcopy(self.proof if proof is None else proof)
        ledger = {'version': 1, 'checkedAt': '2026-11-23', 'entries': [{'id': game['id'], 'name': game['name'],
            'year': game['year'], 'sourceDescriptionSha256': quality.digest(game['description']),
            'expectedFields': {'year': game['year']}, 'fields': {'year': game['year']}, 'evidence': [proof], 'reason': proof['basis']}]}
        apply_console_metadata_reviews([game], ledger)
        with patch.object(quality, 'ROOT', self.root):
            hardware = quality.source_hardware_review(data, game, box, ledger)
        context = SimpleNamespace(**vars(audit))
        context.ROOT = self.root
        context.frozen_article = lambda *_: data
        context.snapshot_game_boxes = lambda *_: [box]
        accepted = console_release_chronology_audit.valid(game, {}, hardware, ledger, context)
        return game, hardware, ledger, accepted, context

    def test_own_digital_launch_and_later_raw_retail_claim_are_retained(self):
        game, hardware, _, accepted, _ = self.assess()
        self.assertTrue(accepted)
        self.assertEqual(hardware['holds'], [])
        self.assertEqual(hardware['sourceInitialReleaseYear'], 2014)
        self.assertEqual(hardware['effectiveInitialReleaseYear'], 2013)
        self.assertEqual(game['year'], 2013)
        self.assertEqual(hardware['initialReleaseChronologyReview']['articleChronology']['selectedReleaseField'], self.box['released'])
        with patch.object(quality, 'ROOT', self.root):
            bare = quality.source_hardware_review(self.data, self.game, self.box, {'version': 1, 'entries': []})
        self.assertEqual(bare['holds'], ['selected-source-initial-release-year-mismatch'])

    def test_full_applied_year_ledger_and_original_prose_are_required(self):
        game, hardware, ledger, _, context = self.assess()
        self.assertTrue(console_release_chronology_audit.required(game, {}, context))
        missing = copy.deepcopy(hardware)
        missing.pop('initialReleaseChronologyReview')
        missing['sourceInitialReleaseYear'] = game['year']
        self.assertTrue(console_release_chronology_audit.required(game, {}, context))
        self.assertFalse(console_release_chronology_audit.valid(game, {}, missing, ledger, context))
        for changed in [{}, {'version': 1, 'entries': []}]:
            self.assertFalse(console_release_chronology_audit.valid(game, {}, hardware, changed, context))
        game['consoleMetadataReview']['sourceDescriptionSha256'] = 'a' * 64
        self.assertFalse(console_release_chronology_audit.valid(game, {}, hardware, ledger, context))

    def test_missing_changed_or_future_archive_is_rejected(self):
        for field, value in [('rawSha256', 'a' * 64), ('fetchedAt', '2040-01-01T00:00:00Z'),
                             ('fetchedAt', '2013-11-01T00:00:00Z'), ('finalUrl', 'https://www.nintendo.com/other')]:
            proof = copy.deepcopy(self.proof)
            proof['primaryArtifacts']['launch'][field] = value
            with self.subTest(field=field, value=value):
                self.assertFalse(self.assess(proof)[3])
        path = self.root / self.proof['primaryArtifacts']['product']['rawFile']
        path.unlink()
        self.assertFalse(self.assess()[3])

    def test_sequel_remake_preannouncement_and_another_date_are_not_launch_proofs(self):
        artifact = self.proof['primaryArtifacts']['launch']
        path = self.root / artifact['rawFile']
        original = path.read_bytes()
        for before, after in [('Fixture Sports Club', 'Fixture Sports Club 2'),
                              ('Fixture Sports Club', 'Fixture Sports Club Remake'),
                              ('is available to download now', 'will be available to download'),
                              ('07/11/2013', '07/11/2014')]:
            changed = original.replace(before.encode(), after.encode())
            extracted = quality.extract_supplemental_html(changed)
            path.write_bytes(changed)
            proof = copy.deepcopy(self.proof)
            proof['primaryArtifacts']['launch'].update(rawSha256=hashlib.sha256(changed).hexdigest(),
                textSha256=quality.digest(extracted['text']), title=extracted['title'])
            with self.subTest(after=after):
                self.assertFalse(self.assess(proof)[3])
        path.write_bytes(original)

    def test_other_platform_or_timeline_cannot_clear_holds(self):
        game = copy.deepcopy(self.game)
        game['platforms'].append('Nintendo Switch')
        self.assertFalse(self.assess(game=game)[3])
        data = copy.deepcopy(self.data)
        data['revisionWikitext'] = data['revisionWikitext'].replace('were released in Japan', 'were announced for Japan')
        data['revisionWikitextSha256'] = quality.digest(data['revisionWikitext'])
        proof = copy.deepcopy(self.proof)
        proof['sourceSha256'] = data['revisionWikitextSha256']
        self.assertFalse(self.assess(proof, data=data)[3])
        game, hardware, ledger, _, context = self.assess()
        hardware['sourceInitialReleaseYear'] = 2013
        self.assertFalse(console_release_chronology_audit.valid(game, {}, hardware, ledger, context))


if __name__ == '__main__':
    unittest.main()
