import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import console_reclassified_profiles as reclassified
import console_double_dragon_ii_release as double_dragon


class ConsoleReclassificationTests(unittest.TestCase):
    def setUp(self):
        self.game = {'id': reclassified.YUME_ID, 'name': 'Yume Penguin Monogatari', 'year': 1991,
                     'description': 'Original source prose.', 'platforms': ['NES'], 'developer': 'Konami',
                     'publisher': 'Konami', 'genres': ['Platformer', 'Shooter'], 'modes': ['Singleplayer'],
                     'categories': ['Singleplayer'], 'tags': ['Platformer', 'Singleplayer']}
        release = {'name': self.game['name'], 'platforms': ['Windows'], 'released': True, 'playableCoreGame': True,
                   'releaseDate': '2006', 'basis': 'Same Famicom game on i-revo.',
                   'sourceUrl': reclassified.YUME_SOURCES['compatibility']}
        exclusivity = {'status': 'not-console-exclusive', 'reason': 'Windows distribution.', 'relatedReleases': [release]}
        prose_hash = reclassified.sha(self.game['description'])
        self.game['consoleExclusivityReview'] = exclusivity
        self.game['consoleMetadataReview'] = {'reviewFile': 'scripts/console-metadata-reviews.json', 'entryId': self.game['id'],
            'originalIdentity': {'name': self.game['name'], 'year': self.game['year']},
            'sourceDescriptionSha256': prose_hash, 'originalFields': {'consoleExclusivityReview': None}}
        self.ledger = {'version': 1, 'entries': [{'id': self.game['id'], 'name': self.game['name'], 'year': self.game['year'],
            'sourceDescriptionSha256': prose_hash, 'expectedFields': {'consoleExclusivityReview': None},
            'fields': {'consoleExclusivityReview': exclusivity}, 'evidence': [{'field': 'consoleExclusivityReview',
                'kind': 'archived-exact-irevo-release', 'metadataOnly': True, 'sourceUrl': release['sourceUrl']}]}]}
        self.receipt = {'kind': 'exact-released-windows-reissue', 'id': self.game['id'], 'name': self.game['name'],
            'year': self.game['year'], 'sourceDescriptionSha256': prose_hash,
            'exclusivityReviewSha256': reclassified.sha(json.dumps(exclusivity, ensure_ascii=False, sort_keys=True, separators=(',', ':')))}
        self.assessed = {'quality': {'holds': ['proven-nonconsole-core-release', 'selected-source-platform-scope-unresolved'], 'sourceErrors': []},
            'sourceHardwareReview': {'sourceFieldError': 'unknown-platform-token:i-Revo', 'sourcePlatforms': ['NES']},
            'associatedFields': {'publisher': {'status': 'established', 'values': ['Konami']},
                'developer': {'status': 'established', 'values': ['Konami']},
                'franchise': {'status': 'not-established'}, 'genre': {'status': 'established', 'values': ['Platformer, shooter']}},
            'modes': [{'tag': 'Singleplayer'}], 'tagEvidence': [{'tag': 'Platformer'}]}
        self.sidecar = {'gameId': self.game['id'], 'name': self.game['name'], 'year': self.game['year'],
            'sourceDescriptionSha256': prose_hash, 'quality': {'readyForAuthoring': False,
                'holds': [*self.assessed['quality']['holds'], 'record-not-console-only']}}

    def validate(self):
        with patch.object(reclassified, 'verify_yume_release', return_value=True), patch.object(reclassified, 'replay_gameplay', return_value=self.assessed):
            return reclassified.valid(self.game, self.sidecar, self.receipt, root=Path.cwd(), metadata_reviews=self.ledger)

    def test_mixed_hardware_proof_closes_with_the_playable_profile_still_fully_complete(self):
        self.assertTrue(self.validate())
        self.sidecar['quality']['readyForAuthoring'] = True
        self.assertFalse(self.validate())

    def test_reclassification_cannot_clear_other_unresolved_gameplay_or_association_holds(self):
        for hold in ('specific-gameplay-not-established', 'explicit-product-modes-not-established', 'publisher-not-established'):
            with self.subTest(hold=hold):
                self.assessed['quality']['holds'].append(hold)
                self.assertFalse(self.validate())
                self.assessed['quality']['holds'].pop()
        self.game['tags'].append('Multiplayer')
        self.assertFalse(self.validate())

    def test_missing_applied_review_or_changed_source_prose_prevents_closure(self):
        original = copy.deepcopy(self.ledger)
        self.ledger['entries'].clear()
        self.assertFalse(self.validate())
        self.ledger = original
        self.game['description'] = 'Changed description.'
        self.assertFalse(self.validate())

    def test_pdf_archive_requires_the_exact_public_retrieval_identity(self):
        url = reclassified.YUME_SOURCES['compatibility']
        response = (f' ({url})\nContent type: application/pdf; Number of pages: 2; '
                    f'Source: open({json.dumps({"ref_id": url})})\nL74@P0-1: 更新：2006/11/28タイトル\n'
                    'L159@P1: 夢ペンギン物語 FC ○ ○')
        document = {'provider': 'openai-web', 'sourceUrl': url, 'request': {'open': [{'ref_id': url}]}, 'responseText': response}
        self.assertIn('夢ペンギン物語 FC ○ ○', reclassified.compatibility_text(json.dumps(document), url))
        document['responseText'] = response.replace('Content type: application/pdf', 'Content type: text/html')
        with self.assertRaises(ValueError):
            reclassified.compatibility_text(json.dumps(document), url)

    def test_windows_release_receipts_require_the_exact_steam_app_and_xbox_launch_roster(self):
        steam = {'2172010': {'success': True, 'data': {'steam_appid': 2172010, 'name': 'Until Dawn™'}}}
        self.assertEqual(json.loads(reclassified.steam_release_text(json.dumps(steam)))['steam_appid'], 2172010)
        steam['2172010']['data']['steam_appid'] = 1111111
        with self.assertRaises(ValueError):
            reclassified.steam_release_text(json.dumps(steam))

        clone_wars = 'Star Wars: The Clone Wars'
        launch = ('2026-11-12\nThe 21 additional games available to players in supported countries starting today are:\n'
                  f'{clone_wars}\nThese join the four games already available on PC:\n'
                  'Requires Windows 11. Specific features vary by game; download required (xbox.com/game-compatibility).')
        self.assertTrue(reclassified.xbox_pc_release(launch, clone_wars))
        self.assertFalse(reclassified.xbox_pc_release(launch, clone_wars + ' – Jedi Alliance'))
        self.assertFalse(reclassified.xbox_pc_release(launch.replace('download required', 'streaming only'), clone_wars))

    def test_project_egg_receipt_requires_actual_exact_console_game_on_windows(self):
        title = double_dragon.PROJECT_EGG_TITLE
        texts = {
            'launch': ('2010/04/13\n'
                       f'家庭用ゲーム機向けタイトル『{title}』など旧テクノスジャパンのタイトル3本の配信を開始しました。\n'
                       'https://www.amusement-center.com/project/egg/cgi/ecatalog-detail.cgi?contcode=7&product_id=834'),
            'launchBulletin': (f'2010年4月13日\n{title}\n旧テクノスジャパンのタイトル3本の配信を開始しました。\n'
                               'product_id=834\n過去の名作をWindows上に復刻し'),
            'desktopClient': ('ランチャーおよびプロジェクトEGGのゲームコンテンツはデスクトップモード専用のアプリケーション\n'
                              'FC\n2010年3月から\nXP SP3\nVista\n7'),
            'catalog': title + '\n￥550\nCS1989\nアークシステムワークス（テクノスジャパン）',
        }
        self.assertTrue(double_dragon.windows_distribution_valid(texts))
        for role, before, after in (
            ('launch', '配信を開始しました。', '配信開始予定です。'),
            ('launchBulletin', 'product_id=834', 'product_id=835'),
            ('desktopClient', 'デスクトップモード専用', 'ストリーミング専用'),
            ('catalog', 'CS1989', 'Arcade1988'),
        ):
            with self.subTest(role=role):
                self.assertFalse(double_dragon.windows_distribution_valid(
                    {**texts, role: texts[role].replace(before, after)}))


if __name__ == '__main__':
    unittest.main()
