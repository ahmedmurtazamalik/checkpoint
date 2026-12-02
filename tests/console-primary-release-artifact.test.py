import copy
import datetime as dt
import hashlib
import html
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
import console_crash_bash_release as crash
import console_evercade_release as evercade
import console_fu_un_bakumatsu as bakumatsu
import console_kirby_adventure_release as kirby
import console_kingdom_hearts_com_scope as chain_of_memories
import console_maken_x_scope as maken_x
from console_metadata_reviews import apply_console_metadata_reviews
from console_primary_release_artifact import (COOKIE_CREAM_PS3_ROSTER, CTR_PS1_CHART, JAK_COLLECTION_LAUNCHES, LOST_LEVELS,
                                              LOST_LEVELS_GBA, LOST_LEVELS_SWITCH, MIDNIGHT_CLUB_PS3_ROSTER, SLY_VITA_LAUNCH,
                                              VITA_PS1_ROSTER, release_claim)
spec = importlib.util.spec_from_file_location('primary_release_audit', ROOT / 'scripts/audit-console-expansion-3.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class PrimaryReleaseArtifactTests(unittest.TestCase):
    def test_tak_ps3_reissues_require_each_exact_paid_original_game(self):
        import console_tak_variants as tak

        cases = (
            (tak.DREAMS_PS3_POST, 'Tak 2: The Staff of Dreams', '2011-11-29',
             ['PlayStation Store Update', 'PS3 Full Games', 'PS2 Classics'],
             'November 29, 2011November 30, 2011\nPlayStation Store Update\nPS3 Full Games\nPS2 Classics\n'
             'Tak 2 Staff Of Dreams ($9.99)\nTak is back! It’s time to bravely venture outside the pupanunu tribe and discover adventure!\nPSP',
             'Tak 2 Staff Of Dreams ($9.99)'),
            (tak.CHALLENGE_PS3_POST, 'Tak: The Great Juju Challenge', '2012-03-21',
             ['‘Heads-Up’ Game Store Update 21st March 2012', 'PS2 Games'],
             'March 21, 2012\nFor PlayStation 3 this week\nPS2 Games\nTak: The Great Juju Challenge\n'
             'Prices: £7.99, €9.99, AU$15.95\nPEGI: 3\nAvailability: All\nPS3 Downloadable Content\n',
             'Prices: £7.99, €9.99, AU$15.95'),
        )
        for url, title, released, headings, text, required in cases:
            with self.subTest(title=title):
                game = {'name': title}
                card = {'title': headings[0], 'headings': headings, 'text': text}
                claim = release_claim(card, url, game, released, quality.supplemental_title_key)
                observed = dt.date.fromisoformat(released)
                self.assertEqual(claim['releaseDates'], {'PlayStation 3': released})
                self.assertEqual(audit.audited_classic_post_claim(card, url, title, observed), claim)
                changed = {**card, 'text': text.replace(required, 'Unrelated game demo')}
                with self.assertRaises(ValueError):
                    release_claim(changed, url, game, released, quality.supplemental_title_key)
                self.assertIsNone(audit.audited_classic_post_claim(changed, url, title, observed))

    def test_jedi_requires_exact_original_nintendo_wii_card(self):
        from console_primary_release_artifact import SUPER_RETURN_JEDI_WII

        game = {'id': 'wikidata-Q54335', 'name': 'Super Star Wars: Return of the Jedi', 'year': 1994}
        heading = game['name'] + '™'
        block = 'Consola virtual (Wii)\nConsola\nWii\nFecha de lanzamiento\n16-10-2009'
        card = {'headings': [heading, 'Consola virtual (Wii)', 'Super Nintendo'],
                'title': heading + ' | Consola virtual (Wii) | Juegos | Nintendo ES',
                'text': 'Distribuidor\nLucasArts\n' + block}
        claim = release_claim(card, SUPER_RETURN_JEDI_WII, game, '2009-10-16', quality.supplemental_title_key)
        self.assertEqual(claim['releaseDates'], {'Wii': '2009-10-16'})
        for changed, observed in ((card, '2009-10-15'),
                                  ({**card, 'headings': [heading, 'Consola virtual (Wii)', 'Game Boy']}, '2009-10-16'),
                                  ({**card, 'text': card['text'].replace('LucasArts', 'THQ')}, '2009-10-16'),
                                  ({**card, 'text': card['text'].replace('16-10-2009', '02-10-2009')}, '2009-10-16')):
            with self.assertRaises(ValueError):
                release_claim(changed, SUPER_RETURN_JEDI_WII, game, observed, quality.supplemental_title_key)

    def test_bakumatsu_requires_exact_ps3_download_and_actual_observed_date(self):
        game = {'id': bakumatsu.GAME_ID, 'name': bakumatsu.TITLE, 'year': 2005}
        text = '\n'.join((bakumatsu.PS3_CARD, bakumatsu.PS3_PLAY, 'ゲームアーカイブスの種類\nPS2'))
        card = {'title': bakumatsu.PS3_TITLE, 'text': text}
        claim = release_claim(card, bakumatsu.PS3_URL, game, '2014-12-17', quality.supplemental_title_key)
        self.assertEqual(claim['releaseDates'], {'PlayStation 3': '2014-12-17'})
        for wrong_card, date in (
                ({**card, 'text': text.replace('ダウンロード', 'ストリーミング')}, '2014-12-17'),
                ({**card, 'title': '風雲 新撰組'}, '2014-12-17'),
                (card, '2014-12-16')):
            with self.assertRaises(ValueError):
                release_claim(wrong_card, bakumatsu.PS3_URL, game, date, quality.supplemental_title_key)

    def test_maken_x_original_date_cannot_be_inherited_from_the_playstation_rebuild(self):
        texts = {
            'originalAtlus': ('[DC]\n魔剣X\n［発売日］\n1999年11月25日 発売\n［発売元］\nアトラス\n[PS2]\n魔剣爻（通常版）'),
            'originalSegaCatalogue': ('Dreamcast\n1999年\n11月25日 | 魔剣Ⅹ | アトラス | アドベンチャー | 6,800円 | T-14401M\n2000年\n'),
            'originalSegaManual': ('Thank you for purchasing Maken X.\nDreamcast console.\n'
                                   'localization, marketing\nand manual production for the U.S. version of Maken X.'),
            'originalSegaShipment': ("# Sega Ships Two\nTwo games shipped for the Sega Dreamcast today: Atlus' adventure game Maken X"),
            'remakeSony': ('魔剣爻(通常版)\n(株)アトラス\nフォーマット\nPlayStation 2\n品番\nSLPS-25043\n発売日\n2001年06月07日\n'
                           'プレイヤーキャラを常に後方から操作できる、完全なるバックビュー\n'
                           '各キャラの支配率を上げると技が増える、イマージュフレアシステム'),
            'remakeComparison': ('A third-person perspective replaces the first-person camera angle from Maken X, with '
                                 'slightly updated level designs, and new fighting moves.'),
            'remakeMidas': 'Our report says that our sister company Midas have at last released Atlus’ superb action game Maken Shao: Demon Sword on PSN.',
        }
        claim = maken_x.release_claim(texts)
        self.assertEqual(claim['initialDreamcastRelease'], '1999-11-25')
        self.assertEqual(claim['firstPlayStation2RemakeRelease'], '2001-06-07')
        for role, current, wrong in (
                ('originalAtlus', '1999年', '2001年'),
                ('originalSegaCatalogue', '1999年', '2000年'),
                ('remakeSony', 'SLPS-25043', 'T-14401M'),
                ('remakeComparison', 'third-person perspective', 'the same perspective')):
            with self.subTest(role=role):
                self.assertIsNone(maken_x.release_claim({**texts, role: texts[role].replace(current, wrong)}))

    def test_chain_of_memories_publisher_requires_the_applied_original_scope(self):
        case = chain_of_memories
        game = {'id': case.GAME_ID}
        article = {'sourceUrl': 'https://en.wikipedia.org/wiki/Kingdom_Hearts:_Chain_of_Memories',
                   'lastRevisionId': 1386672310, 'revisionWikitextSha256': 'source-hash'}
        scope = {'sourceMethod': case.METHOD, 'releaseClaim': {'europeanImporter': 'Nintendo of Europe GmbH'},
                 'europeanPackage': {'rawSha256': case.PACKAGE_HASH}, 'platformFieldSha256': quality.digest(case.RAW_HARDWARE),
                 'releaseFieldSha256': quality.digest(case.RAW_RELEASE)}
        hardware = {'originalProductScopeReview': scope, 'holds': []}
        proof = {'sourceMethod': case.METHOD, 'kind': 'original-product-company-scope-review', 'metadataOnly': True,
                 'sourceUrl': article['sourceUrl'], 'sourceRevision': article['lastRevisionId'],
                 'sourceSha256': article['revisionWikitextSha256'], 'fieldSha256': quality.digest(case.RAW_PUBLISHER),
                 'sourceValues': ['Square Enix', 'Nintendo'], 'retainedValues': case.PUBLISHERS,
                 'regionalImporter': 'Nintendo of Europe GmbH', 'originalProductScopeSha256': case.scope_digest(scope, quality.digest)}

        def evaluate(proposal, value):
            return case.publisher_scope(game, article, 'publisher', case.RAW_PUBLISHER, proof['sourceValues'],
                {'evidence': [proposal], 'value': value}, hardware, quality.digest)

        publisher = ', '.join(case.PUBLISHERS)
        self.assertEqual(evaluate(proof, publisher), (case.PUBLISHERS, [proof]))
        self.assertIsNone(evaluate(proof, 'Square Enix, Nintendo'))
        self.assertIsNone(evaluate({**proof, 'regionalImporter': 'Square Enix'}, publisher))
        self.assertIsNone(evaluate({**proof, 'originalProductScopeSha256': 'different-scope'}, publisher))

    def test_kirby_original_requires_exact_reissues_and_a_distinct_gba_remake(self):
        texts = {
            'originalDeveloper': ("星のカービィ 夢の泉の物語／Kirby's Adventure\nJapanese Release Date\n1993-03-23\n"
                                  'Console\nNintendo Entertainment System\nPublisher\nNintendo Co., Ltd.'),
            'remakeDeveloper': ('星のカービィ 夢の泉デラックス／Kirby: Nightmare in Dream Land\nJapanese Release Date\n2002-10-25\n'
                                'Console\nGame Boy Advance\nPublisher\nNintendo Co., Ltd.'),
            'originalVirtualConsole': ("Kirby's Adventure\nSystem: Nintendo Entertainment System, Wii, Wii U Release date: 16/02/2007\n"
                                       'Wii U (European version)\nRelease date\n18/04/2013\n'
                                       'This game comes built-in with Nintendo Classic Mini: Nintendo Entertainment System.'),
            'original3ds': ("3D Classics Kirby's Adventure\nSystem: Nintendo 3DS Release date: 17/11/2011\n"
                            "Originally on NES, Kirby's Adventure introduced Kirby's copy ability.\n"
                            'Kirby must reassemble the pieces of the Star Rod.\nPlayers\n1\nPublisher\nNintendo'),
            'remakePublisher': ('Kirby: Nightmare in Dream Land\nSystem: Game Boy Advance, Wii U Release date: 26/09/2003\n'
                                "The original appeared as Kirby's Adventure on the NES, but the graphics have been given a complete overhaul.\n"
                                "It features the frantic Bomb Rally or the super-fast Kirby's Air Grind.\n"
                                'Multi-Pak Link and Single Pak Link, are not available in the Wii U Virtual Console version.'),
            'originalMiniConsole': ('ニンテンドークラシックミニ ファミリーコンピュータ\n2016年11月10日\n'
                                    '星のカービィ 夢の泉の物語\n1993/3/23\n任天堂'),
            'originalSwitchRoster': ('Nintendo Entertainment System – Nintendo Classics\nSystem: Nintendo Switch Release date: 19/09/2018\n'
                                     "Enjoy access to a growing library of classic NES games.\nKirby's Adventure"),
        }
        claim = kirby.release_claim(texts)
        self.assertEqual(claim['originalInitialRelease'], '1993-03-23')
        self.assertEqual(claim['separateRemake']['platforms'], ['Game Boy Advance'])
        for role, current, wrong in (
                ('original3ds', 'Players\n1', 'Players\n4'),
                ('remakePublisher', 'graphics have been given a complete overhaul', 'graphics are unchanged'),
                ('originalSwitchRoster', "Kirby's Adventure", "Kirby's Dream Land")):
            with self.subTest(role=role):
                self.assertIsNone(kirby.release_claim({**texts, role: texts[role].replace(current, wrong)}))

    def test_cookie_cream_requires_the_paid_ps2_classic_listing(self):
        game = {'id': 'wikidata-Q7712517', 'name': 'The Adventures of Cookie & Cream', 'year': 2000}
        card = {'headings': ['PlayStation Store Update', 'PS3 Full Games', 'PS2 Classic'],
                'text': ('November 5, 2013\nPlayStation Store Update\nPS3 Full Games\nPS2 Classic\n'
                         'The Adventures of Cookie & Cream ($9.99)\n'
                         'Players must guide the two cartoonish, bunny-like characters (Cookie and Cream) through parallel courses.')}
        claim = release_claim(card, COOKIE_CREAM_PS3_ROSTER, game, '2026-12-01', quality.supplemental_title_key)
        self.assertEqual(claim['releaseDates'], {'PlayStation 3': '2013-11-05'})
        self.assertEqual(audit.audited_classic_post_claim(card, COOKIE_CREAM_PS3_ROSTER, game['name'],
                                                       dt.date(2026, 12, 1)), claim)
        different = {**card, 'text': card['text'].replace('($9.99)', '(DLC)')}
        with self.assertRaises(ValueError):
            release_claim(different, COOKIE_CREAM_PS3_ROSTER, game, '2026-12-01', quality.supplemental_title_key)
        self.assertIsNone(audit.audited_classic_post_claim(different, COOKIE_CREAM_PS3_ROSTER, game['name'],
                                                         dt.date(2026, 12, 1)))

    def test_evercade_exact_original_requires_named_physical_retail_release(self):
        product = 'Sunsoft Collection 1'
        game = {'id': evercade.GAME_ID, 'name': evercade.TITLE, 'year': 1991}
        card = {'title': 'Cartridges and Games - Evercade', 'headings': [product, product],
                'text': ('Buy Now\nIncluding 6 Games\nBlaster Master\nBlaster Master Boy\nGenre: Action\n'
                         "Players: 1\nIn Blaster Master Boy for Evercade, you'll use bombs to defeat the mutant bosses.")}
        retail = ('Released October 6, 2023.\nThe Sunsoft Collection 1 cartridge brings 6 exciting games to the Evercade!\n'
                  'Playable on all Evercade hardware.\nCollectible cartridge number: 31\nGames\nBlaster Master Boy\nJourney to Silius')
        claim = evercade.claim(card, evercade.PRODUCT_URL, game, '2026-12-01', retail)
        self.assertEqual(claim['releaseDates'], {'Evercade': '2023-10-06'})
        for failed_card, failed_retail, observed in (
                ({**card, 'text': card['text'].replace('Blaster Master Boy', 'Blaster Master: Enemy Below')}, retail, '2026-12-01'),
                (card, retail.replace('Released October 6', 'Expected October 6'), '2026-12-01'),
                (card, retail, '2023-10-05')):
            with self.subTest(observed=observed, retail=failed_retail):
                with self.assertRaises(ValueError):
                    evercade.claim(failed_card, evercade.PRODUCT_URL, game, observed, failed_retail)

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

    def test_japanese_crash_reissue_needs_publisher_report_exact_alias_and_preserved_card(self):
        self.game.update(id='wikidata-Q597808', name='Crash Bash', year=2000)
        stamp = '2026-11-23'

        def archive(url, raw, *, final=None, web=False):
            source_id = quality.digest(url)[:24]
            path = self.path.parent / (source_id + ('.web.json' if web else '.html'))
            path.write_bytes(raw)
            item = {'sourceId':source_id,'sourceUrl':url,'finalUrl':final or url,'fetchedAt':stamp + 'T00:00:00Z',
                    'rawFile':str(path.relative_to(self.root)), 'rawSha256':hashlib.sha256(raw).hexdigest(),
                    'extractionVersion':'public-indexed-view-receipt-v1' if web else 'visible-html-v2'}
            if not web:
                document = quality.extract_supplemental_html(raw)
                item.update(title=document['title'],textSha256=quality.digest(document['text']))
            return item

        heading = 'SCEJ、「ゲームアーカイブス」「METAL GEAR SOLID」など6タイトル追加'
        report = ('株式会社ソニー・コンピュータエンタテインメント(SCEJ)は、プレイステーション 3用オンラインサービス「PLAYSTATION Store」の'
                  '「ゲームアーカイブス」に、PS3・PSPでプレイ可能なプレイステーション規格のタイトルを、3月21日に追加した。価格は各600円。')
        roster = ['【「ゲームアーカイブス」3月21日販売開始タイトル(PS3・PSPでプレイ可能)】',
                  '「A」','「B」','「C」','「D」',f'「{crash.LOCALIZED}」(SCEJ)※','「F」','(2008年3月21日)']
        page = ('<title>Game Watch</title><h1>' + heading + '</h1>'
                + ''.join('<p>' + html.escape(line) + '</p>' for line in [report,*roster])).encode()
        alias = ('<title>PSP Fanboy</title><h1>Six PS1 games hit Japanese PSN</h1>'
                 '<p>Posted Mar 21st 2008 12:30PM by Majed Athab</p><p>Filed under: Downloads</p>'
                 '<p>Several PS1 games have hit the Japanese PSN today.</p>'
                 '<p>Atelier Elie</p><p>Crash Bash (aka Crash Bandicoot Carnival)</p>').encode()
        shell = (f'<title>PlayStationPlayStation</title><script type="application/json">'
                 f'{{"productId":"{crash.PRODUCT}","message":"product {crash.PRODUCT} game-title is required but is empty with status code 204"}}'
                 '</script>').encode()
        query = {'ref_id':'turn12view5','lineno':172}
        rows = [(0,'Fixture'),(154,'2008/03/21'),(163,'【46†Sony Interactive Entertainment】'),(167,crash.LOCALIZED),
                (168,'## Description'),(169,'npji00061_7.png†j.dl.playstation.net'),(173,crash.PSP_SOLO),
                (176,'■発売年月日：2000年12月14日'),(182,crash.OWN_HARDWARE),
                (189,'Crash Bandicoot Carnival TM & ©2000 Universal Interactive Studios, Inc.')]
        card = {'provider':'openai-web','sourceUrl':crash.STORE_COPY,'request':{'open':[query]},
                'responseText':f'{crash.LOCALIZED} PS3 / PSP price history & deals — PS Deals 日本 ({crash.STORE_COPY})\n'
                + 'Content type: text/html; Source: open(' + json.dumps(query) + '); Total lines: 305\n'
                + '\n'.join(f'L{index}: {value}' for index,value in rows)}
        artifact = archive(crash.LAUNCH,page)
        artifact.update(localizedTitleArtifact=archive(crash.ALIAS,alias),
                        sonyProductShell=archive(crash.SONY,shell,final=crash.SONY_ERROR),
                        preservedStoreCopy=archive(crash.STORE_COPY,json.dumps(card).encode(),web=True))
        proof = {**self.proof,'sourceUrl':crash.LAUNCH,'sourceMethod':crash.SOURCE_METHOD,'primaryReleaseArtifact':artifact}
        artifact['releaseClaim'] = crash.replay(quality.extract_supplemental_html(page), self.game, proof, stamp,
            root=self.root, through=dt.date.fromisoformat(stamp), extract=quality.extract_supplemental_html)
        self.assertTrue(self.assess(proof)[4])
        for invalid in ({**proof,'platforms':['PlayStation 3','PS Vita']},
                        {**proof,'sourceMethod':'other'},
                        {**proof,'primaryReleaseArtifact':{**artifact,'localizedTitleArtifact':{**artifact['localizedTitleArtifact'],'rawSha256':'a'*64}}}):
            self.assertEqual(self.assess(invalid)[3:], ({}, False))
        card['responseText'] += '\nL182: Other device'
        artifact['preservedStoreCopy'] = archive(crash.STORE_COPY,json.dumps(card).encode(),web=True)
        self.assertEqual(self.assess(proof)[3:], ({}, False))

        self.game['platforms'].append('PS Vita')
        vita_title = 'PlayStation®Vita 我が青春・ダウンロード 600タイトル以上！'
        rights = '©2012 Sony Computer Entertainment Inc. All Rights Reserved.'
        heading = '2012/8/28公開 タイトル一覧'
        table = ['タイトル','販売価格（円）','タイトル','販売価格（円）','クラッシュ・バンディクー® カーニバル','600',rights]
        roster = (f'<title>{vita_title}</title><h3>{heading}</h3>'
                  + ''.join(f'<p>{line}</p>' for line in table)).encode()
        index = (f'<title>{vita_title}</title><a href="lineup01.html">List</a><p>{rights}</p>').encode()
        vita = archive(crash.VITA_ROSTER,roster)
        vita.update(localizedTitleArtifact=artifact['localizedTitleArtifact'],
                    publisherIndexArtifact=archive(crash.VITA_INDEX,index))
        vita_proof = {**self.proof,'sourceUrl':crash.VITA_ROSTER,'sourceMethod':crash.VITA_METHOD,
                      'platforms':['PS Vita'],'primaryReleaseArtifact':vita}
        vita['releaseClaim'] = crash.replay_vita(quality.extract_supplemental_html(roster), self.game, vita_proof, stamp,
            root=self.root, through=dt.date.fromisoformat(stamp), extract=quality.extract_supplemental_html)
        self.assertTrue(self.assess(vita_proof)[4])
        for replacement in ('2012/8/28公開予定 タイトル一覧', '2012/9/4公開 タイトル一覧'):
            changed = roster.replace(heading.encode(),replacement.encode())
            vita.update(archive(crash.VITA_ROSTER,changed))
            self.assertEqual(self.assess(vita_proof)[3:], ({}, False))

    def test_actual_released_store_roster_and_full_applied_ledger_are_required(self):
        _, _, _, retained, accepted = self.assess()
        self.assertEqual(set(retained), {'PlayStation 3', 'PSP'})
        self.assertTrue(accepted)
        bare = copy.deepcopy(self.proof)
        bare.pop('primaryReleaseArtifact')
        self.assertEqual(self.assess(bare)[3], {})
        self.assertFalse(self.assess(bare)[4])

    def test_lost_levels_release_requires_exact_title_and_retail_device(self):
        game = {'id': 'wikidata-Q631331', 'name': LOST_LEVELS, 'year': 1986}
        exact_gba = {'title': 'ファミコンミニ／スーパーマリオブラザーズ２', 'headings': [],
                     'text': 'GAMEBOY ADVANCE ロゴ\n発売日：2004年8月10日（火）\n21 スーパーマリオブラザーズ２'}
        exact_switch = {'title': 'Nintendo Entertainment System™ - Nintendo Switch Online',
                        'headings': ['Nintendo Entertainment System™ – Nintendo Classics'],
                        'text': f'Included games:\n{LOST_LEVELS}\nPick up and play\nSystem\nNintendo Switch\n'}
        for url, evidence, label in [(LOST_LEVELS_GBA, exact_gba, 'Game Boy Advance'),
                                     (LOST_LEVELS_SWITCH, exact_switch, 'Nintendo Switch')]:
            with self.subTest(platform=label):
                verified = release_claim(evidence, url, game, '2026-11-23', quality.supplemental_title_key)
                self.assertEqual(verified['platforms'], [label])
                with self.assertRaises(ValueError):
                    release_claim(evidence, url, {**game, 'name': 'Super Mario Bros. 2'},
                                  '2026-11-23', quality.supplemental_title_key)
        wrong = {**exact_switch, 'text': exact_switch['text'].replace(LOST_LEVELS, 'Super Mario Bros. 2')}
        with self.assertRaises(ValueError):
            release_claim(wrong, LOST_LEVELS_SWITCH, game, '2026-11-23', quality.supplemental_title_key)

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

    def test_original_midnight_club_needs_own_entry_in_the_explicit_ps3_download_roster(self):
        game = {'name': 'Midnight Club: Street Racing', 'year': 2000}
        heading = 'The Warriors Coming Next Week to PSN'
        lines = ['May 22, 2013May 23, 2013', heading,
                 'We’ve got another Rockstar Games PS2 Classic coming up for you to download to your PS3.',
                 'This is our latest PS2 Classics release on PlayStation Network.',
                 'PS2 Classics Available on PSN:', 'Bully | Midnight Club: Street Racing | Midnight Club II']
        extracted = {'title': heading, 'headings': [heading], 'text': '\n'.join(lines)}
        observed = '2026-11-23'
        verified = release_claim(extracted, MIDNIGHT_CLUB_PS3_ROSTER, game, observed, quality.supplemental_title_key)
        self.assertEqual(verified['platforms'], ['PlayStation 3'])
        self.assertEqual(verified['releaseDates'], {})
        self.assertEqual(verified, audit.audited_classic_post_claim(
            extracted, MIDNIGHT_CLUB_PS3_ROSTER, game['name'], dt.date.fromisoformat(observed)))
        for before, after in [('download to your PS3', 'play on your PS2'),
                              ('Midnight Club: Street Racing |', 'Midnight Club 3 |')]:
            modified = {**extracted, 'text': extracted['text'].replace(before, after)}
            with self.subTest(changed=before):
                with self.assertRaises(ValueError):
                    release_claim(modified, MIDNIGHT_CLUB_PS3_ROSTER, game, observed, quality.supplemental_title_key)
                self.assertIsNone(audit.audited_classic_post_claim(
                    modified, MIDNIGHT_CLUB_PS3_ROSTER, game['name'], dt.date.fromisoformat(observed)))

    def test_full_named_collection_launch_and_actual_ps5_conversion(self):
        collector = 'https://blog.playstation.com' + SLY_VITA_LAUNCH
        exact_sly = {'name':'Sly 3: Honor Among Thieves', 'year':2005}
        paragraphs = [
            'May 27, 2014',
            'The Sly Collection is launching today on PS Vita!',
            ('The Sly Collection is a single purchase that features the original Sly Cooper, '
             'Sly 2: Band of Thieves, and Sly 3: Honor Among Thieves'),
            'All three games have been remastered in widescreen HD',
        ]
        heading = 'The Sly Cooper Collection Arrives on PS Vita Today'
        extract = lambda lines, title=heading: {'text':'\n'.join(lines), 'headings':[title], 'title':title}
        claim = release_claim(extract(paragraphs), collector, exact_sly, '2026-12-01', quality.supplemental_title_key)
        self.assertEqual(claim['releaseDates'], {'PS Vita':'2014-05-27'})
        for old, changed in [('launching today','coming someday'),('Sly 3: Honor Among Thieves','Sly 4')]:
            with self.assertRaises(ValueError):
                release_claim(extract([line.replace(old,changed) for line in paragraphs]), collector,
                              exact_sly, '2026-12-01', quality.supplemental_title_key)

        jak = {'name':'Jak and Daxter: The Precursor Legacy', 'year':2001}
        for path, (platform, released, posted, heading, *assertions) in JAK_COLLECTION_LAUNCHES.items():
            claim = release_claim(extract([posted, *assertions], heading), 'https://blog.playstation.com'+path,
                                  jak, '2026-12-01', quality.supplemental_title_key)
            self.assertEqual(claim['releaseDates'], {platform:released})
        self.game.update(name=jak['name'], year=2001, platforms=['PlayStation 2','PlayStation 4','PlayStation 5'])
        self.url = 'https://store.playstation.com/en-us/concept/10010137'
        title = 'Jak and Daxter™: The Precursor Legacy'
        raw = (f'<title>{title}</title><h1>{title}</h1>'
               f'<p>Experience {title} originally released on the PlayStation®2 console.</p>'
               '<p>This title has been converted from the PlayStation®2 version to the PlayStation®4 and PlayStation®5 consoles.</p>'
               '<p>Platform:PS4, PS5Release:12/10/2024Publisher:Sony Interactive Entertainment</p>').encode()
        extracted = quality.extract_supplemental_html(raw)
        source_id = quality.digest(self.url)[:24]
        self.path = self.path.with_name(source_id + '.html')
        self.path.write_bytes(raw)
        day = dt.datetime.now(dt.timezone.utc).date().isoformat()
        self.proof.update(sourceUrl=self.url, platforms=['PlayStation 4','PlayStation 5'])
        self.proof['primaryReleaseArtifact'].update(sourceId=source_id, sourceUrl=self.url, finalUrl=self.url,
            fetchedAt=day+'T00:00:00Z', rawFile=str(self.path.relative_to(self.root)), rawSha256=hashlib.sha256(raw).hexdigest(),
            textSha256=quality.digest(extracted['text']), title=extracted['title'],
            releaseClaim=release_claim(extracted,self.url,self.game,day,quality.supplemental_title_key))
        self.assertTrue(self.assess()[4])
        future = copy.deepcopy(self.proof)
        future['primaryReleaseArtifact']['fetchedAt'] = (dt.date.fromisoformat(day)+dt.timedelta(days=2)).isoformat()+'T00:00:00Z'
        self.assertFalse(self.assess(future)[4])

    def test_original_psone_roster_and_sales_keep_named_hardware_and_dates(self):
        game = {'name':'Crash Team Racing','year':1999}
        observed = dt.date(2026,12,1)
        vita = {'headings':['PS Vita System Software Update (v1.80) – The Full PSone Classics Line-up'],
            'text':('\n'.join(['August 27, 2012', 'available for download directly on your PS Vita via PlayStation Store',
                'Here is a list of PSone Classics titles that will be available for download on 29th August:',
                'CTR: Crash Team Racing','SCEE','Latest News']))}
        claim = release_claim(vita,VITA_PS1_ROSTER,game,observed.isoformat(),quality.supplemental_title_key)
        self.assertEqual(claim['releaseDates'],{'PS Vita':'2012-08-29'})
        self.assertEqual(audit.audited_classic_post_claim(vita,VITA_PS1_ROSTER,game['name'],observed),claim)
        changed = {**vita,'text':vita['text'].replace('CTR: Crash Team Racing\nSCEE','Crash Team Racing Nitro-Fueled\nSCEE')}
        with self.assertRaises(ValueError):
            release_claim(changed,VITA_PS1_ROSTER,game,observed.isoformat(),quality.supplemental_title_key)
        self.assertIsNone(audit.audited_classic_post_claim(changed,VITA_PS1_ROSTER,game['name'],observed))

        sales = {'headings':['PlayStation Store: November’s Top Sellers'],
            'text':'December 11, 2014\nPS Classics\n10\nCTR: Crash Team Racing (PS3/PSP)\nDid you like this?'}
        claim = release_claim(sales,CTR_PS1_CHART,game,observed.isoformat(),quality.supplemental_title_key)
        self.assertEqual(claim['platforms'],['PlayStation 3','PSP'])
        self.assertEqual(claim['releaseDates'],{})
        self.assertEqual(audit.audited_classic_post_claim(sales,CTR_PS1_CHART,game['name'],observed),claim)


if __name__ == '__main__':
    unittest.main()
