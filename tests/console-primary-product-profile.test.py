from datetime import date
import copy
import html
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import console_metadata_quality as quality
import console_primary_product_profile as primary
from console_metadata_reviews import apply_console_metadata_reviews
from console_reclassified_profiles import ARCHIVE, sha


class PrimaryProductProfileTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        (self.root / ARCHIVE).mkdir(parents=True)
        self.game = {'id': primary.GAME_ID, 'name': primary.TITLE, 'year': 1998,
                     'description': '1998 video game by Nintendo', 'externalIds': {'wikidata': 'Q1988120'},
                     'platforms': primary.ORIGINAL_PLATFORMS, 'cover': None}
        self.lines = {
            'englishProduct': [primary.PUBLIC_TITLE, 'System: Game Boy, Nintendo 3DS Release date: 16/06/2000',
                               primary.VIRTUAL_CONSOLE_CARD, 'Publisher\nNintendo'],
            'developerCredit': ['Product information', primary.TITLE, 'Title' + primary.TITLE,
                                'Available platformsGame Boy, Virtual Console', 'DeveloperGAME FREAK inc.'],
            'developerRoster': [primary.JAPANESE_TITLE, 'GB', 'VC(3DS)', primary.ARTWORK['rights'], '1998年9月12日発売'],
            'originalRelease': [primary.JAPANESE_TITLE, '発売元', '任天堂株式会社', '発売日', '1998年9月12日（土）',
                                primary.ORIGINAL_COMPATIBILITY, 'ジャンル\nRPG', primary.ARTWORK['rights']],
            'virtualConsole': ['『' + primary.JAPANESE_TITLE + '』'] * 2 + ['『ポケットモンスター』シリーズ',
                                '対応機種\nニンテンドー3DS バーチャルコンソール', primary.MODE_CAPACITY,
                                '通信機能\nローカルプレイ対応', '配信日\n2016年2月27日（土）'],
            'westernCartridge': [primary.WESTERN_CARTRIDGE],
        }
        artwork = self.archive(primary.COVER_URL, b'\xff\xd8\xffExample JPEG\xff\xd9', '.jpg')
        cover = {'url': primary.COVER_URL, 'path': artwork[0], 'rawSha256': artwork[1]}
        artifacts = {role: self.source(role) for role in primary.SOURCES}
        self.receipt = {'kind': primary.KIND, 'field': 'platforms', 'metadataOnly': True,
                        'sourceUrl': primary.SOURCES['englishProduct'], 'platforms': primary.PLATFORMS,
                        'basis': 'Exact released product and original artwork.', 'artifacts': artifacts,
                        'coverArtwork': cover}
        entry = {'id': self.game['id'], 'name': self.game['name'], 'year': self.game['year'],
                 'sourceDescriptionSha256': sha(self.game['description']),
                 'fields': {'cover': primary.COVER_URL, 'artworkSource': primary.ARTWORK,
                            'platforms': primary.PLATFORMS},
                 'expectedFields': {'cover': None, 'artworkSource': None, 'platforms': primary.ORIGINAL_PLATFORMS},
                 'evidence': [self.receipt, *[{'field': field, 'sourceUrl': primary.ARTWORK['sourceUrl'],
                                               'basis': 'Exact original publisher artwork.'}
                                              for field in ('cover', 'artworkSource')]],
                 'reason': self.receipt['basis']}
        self.ledger = {'version': 1, 'checkedAt': '2026-11-23', 'entries': [entry]}
        apply_console_metadata_reviews([self.game], self.ledger)

    def archive(self, url, raw, suffix):
        fingerprint = sha(raw)
        relative = ARCHIVE / (sha(url)[:24] + '-' + fingerprint[:12] + suffix)
        (self.root / relative).write_bytes(raw)
        return relative.as_posix(), fingerprint

    def source(self, role):
        url = primary.SOURCES[role]
        paragraphs = '\n'.join(self.lines[role]).splitlines()
        fragment = ''.join(f'<p>{html.escape(line)}</p>' for line in paragraphs)
        if role == 'developerRoster':
            fragment += f'<a href="{primary.SOURCES["originalRelease"]}">Original release</a>'
        if role == 'originalRelease':
            fragment += f'<figure class="game-detail__main-image"><img src="{primary.COVER_FILE}"></figure>'
        raw = f'<html><body>{fragment}</body></html>'.encode()
        path, fingerprint = self.archive(url, raw, '.html')
        return {'url': url, 'path': path, 'rawSha256': fingerprint, 'format': 'html',
                'textSha256': sha(quality.extract_supplemental_html(raw)['text']),
                'acquiredAt': '2026-11-23T00:00:00+00:00'}

    def replay(self, game=None):
        record = self.game if game is None else game
        applied = quality.applied_field_review(record, 'platforms', self.ledger)
        return primary.replay(record, applied, self.root, date(2026, 11, 23))

    def test_requires_released_product_and_explicit_compatibility_roles(self):
        identity, hardware, fields, modes = self.replay()
        self.assertEqual(identity['sourceType'], primary.KIND)
        self.assertNotIn('sourceRevision', identity)
        self.assertEqual(hardware['effectivePlatforms'], primary.PLATFORMS)
        self.assertEqual(hardware['releaseDates']['Game Boy'], '1998-09-12')
        self.assertEqual(hardware['compatibility'][0]['platform'], 'Game Boy Color')
        self.assertEqual(fields['developer']['values'], ['Game Freak'])
        self.assertEqual([fact['tag'] for fact in modes], ['Singleplayer', 'Multiplayer'])
        for role, exact, substitution in [('developerCredit', 'DeveloperGAME FREAK inc.', 'DeveloperOther'),
                                           ('originalRelease', '1998年9月12日（土）', '1999年9月12日（土）'),
                                           ('englishProduct', primary.VIRTUAL_CONSOLE_CARD, 'Compatible with Nintendo 3DS'),
                                           ('westernCartridge', primary.WESTERN_CARTRIDGE, 'Pokémon Blue')]:
            position = self.lines[role].index(exact)
            original = self.receipt['artifacts'][role]
            try:
                self.lines[role][position] = substitution
                self.receipt['artifacts'][role] = self.source(role)
                with self.subTest(role=role):
                    self.assertIsNone(self.replay())
            finally:
                self.lines[role][position] = exact
                self.receipt['artifacts'][role] = original

    def test_baseline_partition_and_original_cover_are_guarded(self):
        changed = copy.deepcopy(self.game)
        changed['consoleMetadataReview']['originalFields']['platforms'] = ['Game Boy']
        self.assertIsNone(self.replay(changed))
        (self.root / self.receipt['coverArtwork']['path']).write_bytes(b'Changed')
        self.assertIsNone(self.replay())

    def test_primary_identity_without_native_gameplay_remains_held(self):
        with patch.object(quality, 'ROOT', self.root), patch.object(quality, 'source_record', return_value=(None, None, [])), \
                patch.object(quality, 'validated_supplemental_sources', return_value=([], [])):
            assessment = quality.assess_game(self.game, metadata_reviews=self.ledger)
        self.assertEqual(assessment['sourceIdentity']['sourceType'], primary.KIND)
        self.assertFalse(assessment['quality']['readyForAuthoring'])
        self.assertIn('primary-profile-gameplay-sources-unavailable', assessment['quality']['holds'])


if __name__ == '__main__':
    unittest.main()
