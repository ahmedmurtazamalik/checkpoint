import copy
from datetime import date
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
from console_primary_release_artifact import release_claim
from console_release_chronology import NAMED_EXPANSION, article_claim, expanded_article_claim, expanded_official_claim, official_claim
import console_release_chronology_audit
import console_asterix_release as asterix
import console_iss_pro_98_chronology as iss_pro_98
import console_f1_sensation_release as f1_sensation
import console_jetsons_release as jetsons
import console_lolo_3_release as lolo
import console_ribbit_king_release as ribbit_king
import console_demolition_man_release as demolition
import console_sitio_release as sitio
import console_somari_release as somari
from console_reclassified_profiles import ARCHIVE, sha
import console_dsi_subset_scope as dsi_scope
import console_retained_remaster as remaster
import console_retained_remaster_audit as remaster_audit
from console_retained_editions import (PRODUCT_TITLE, SCHEDULED_EDITION, SCHEDULED_PAGES, SCHEDULED_TITLE,
                                       companion_cards, release_cards, scheduled_edition_is_separate)
spec = importlib.util.spec_from_file_location('chronology_audit', ROOT / 'scripts/audit-console-expansion-3.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class AsterixReleaseTests(unittest.TestCase):
    def test_original_european_release_keeps_canceled_region_separate(self):
        raw = 'Frozen original European product'
        game = {'id': asterix.GAME_ID, 'name': asterix.TITLE, 'year': 1993, 'platforms': asterix.PLATFORMS}
        article = {'title': 'Asterix (1993 video game)', 'revisionWikitext': raw, 'revisionWikitextSha256': sha(raw)}
        box = {'title': asterix.TITLE, 'platforms': asterix.HARDWARE_FIELD, 'released': asterix.RELEASE_FIELD}
        self.assertEqual(asterix.article_claim(game, article, box, sha), {
            'releaseFieldSha256': sha(asterix.RELEASE_FIELD), 'initialReleaseYear': 1993,
            'releasedRegions': ['EU'], 'canceledRegion': 'NA',
        })
        for changed in ({**box, 'released': '{{vgrelease|NA|1993|EU|Cancelled}}'},
                        {**box, 'platforms': '[[Sega Genesis]]'}, {**box, 'title': 'Astérix and Obelix'}):
            with self.subTest(box=changed), self.assertRaises(ValueError):
                asterix.article_claim(game, article, changed, sha)


class ScheduledEditionTests(unittest.TestCase):
    def test_future_edition_requires_matching_original_and_scheduled_product(self):
        game = {'id': 'wikidata-Q98969837', 'name': SCHEDULED_TITLE, 'year': 2020, 'platforms': ['Nintendo Switch']}
        box = {'title': SCHEDULED_TITLE, 'released': (
            "'''Nintendo Switch'''{{vgrelease|WW|November 20, 2020}}"
            "'''Nintendo Switch 2'''{{Efn|Released for the [[Nintendo Switch 2]] as ''"
            + SCHEDULED_EDITION + "''.}}{{vgrelease|WW|February 25, 2027}}")}
        scope = {'sourceMethod': 'nintendo-scheduled-edition-v1', 'excludedSourcePlatforms': ['Nintendo Switch 2'],
                 'excludedReleases': [{'name': SCHEDULED_EDITION, 'platforms': ['Nintendo Switch 2'],
                                       'releaseDate': '2027-02-25', 'sourceUrl': SCHEDULED_PAGES['scheduled'],
                                       'relationship': 'separate-remaster'}]}
        cards = {
            'original': {'headings': [SCHEDULED_TITLE], 'text': 'System: Nintendo Switch Release date: 20/11/2020'},
            'scheduled': {'headings': [SCHEDULED_EDITION], 'text': (
                'System\nNintendo Switch 2\nRelease date\nFebruary 25, 2027\nA separate product, the '
                + SCHEDULED_TITLE + ' game, is also available for Nintendo Switch and is playable on Nintendo Switch 2.')},
        }
        context = {'root': ROOT, 'extract': quality.extract_supplemental_html, 'digest': quality.digest}
        with patch('console_retained_editions.archived_product_cards', return_value=cards):
            self.assertTrue(scheduled_edition_is_separate(game, box, scope, date(2026, 12, 1), **context))
            self.assertFalse(scheduled_edition_is_separate(game, box, scope, date(2027, 2, 25), **context))
            cards['scheduled']['text'] = cards['scheduled']['text'].replace('February 25, 2027', 'February 26, 2027')
            self.assertFalse(scheduled_edition_is_separate(game, box, scope, date(2026, 12, 1), **context))


class ReleaseChronologyTests(unittest.TestCase):
    def test_somari_original_alias_only_supports_year_precision(self):
        game = {'id': somari.GAME_ID, 'name': somari.TITLE, 'year': 1994,
                'platforms': ['NES'], 'externalIds': {'wikidata': 'Q887292'}}
        raw = somari.ALIAS + ') is a cartridge for the Family Computer.'
        wiki = {'title': somari.TITLE, 'wikidataId': 'Q887292', 'pageId': 8572878,
                'revisionWikitext': raw, 'revisionWikitextSha256': sha(raw)}
        box = {'title': somari.BOX_TITLE, 'platforms': somari.HARDWARE,
               'released': '', 'developer': '[[Hummer Team]]'}
        claim = somari.article_claim(game, wiki, box, sha)
        self.assertEqual((claim['initialReleaseYear'], claim['precision']), (1994, 'year'))
        self.assertIsNone(somari.article_claim({**game, 'releaseDate': '1994-11-26'}, wiki, box, sha))
        self.assertIsNone(somari.article_claim(game, wiki, {**box, 'platforms': '[[Sega Genesis]]'}, sha))
        self.assertIsNone(somari.article_claim(game, {**wiki, 'wikidataId': 'Q1'}, box, sha))

    def test_demolition_man_release_year_is_bound_to_the_acclaim_box_and_hardware(self):
        game = {'id': demolition.GAME_ID, 'name': demolition.TITLE, 'year': demolition.YEAR,
                'platforms': demolition.PLATFORMS, 'externalIds': {'wikidata': 'Q3022202'},
                'cover': 'https://upload.wikimedia.org/wikipedia/en/d/d5/Demolition_Man_Coverart.png'}
        raw = 'exact two-box fixture'
        article = {'pageId': 5083558, 'lastRevisionId': 1373680862, 'sourceUrl': demolition.ARTICLE_URL,
                   'revisionWikitext': raw, 'revisionWikitextSha256': sha(raw)}
        acclaim = {'title': demolition.TITLE, 'platforms': demolition.HARDWARE_FIELD,
                   'released': demolition.RELEASE_FIELD, 'image': 'Demolition Man Coverart.png',
                   'developer': 'Alexandria', 'publisher': '[[Acclaim Entertainment]]'}
        virgin = {'title': demolition.TITLE, 'platforms': demolition.OTHER_HARDWARE_FIELD,
                  'released': demolition.OTHER_RELEASE_FIELD, 'publisher': 'Virgin Interactive Entertainment'}
        with patch.object(demolition, 'ARTICLE_SHA', sha(raw)):
            claim = demolition.article_claim(game, article, [acclaim, virgin], sha)
            self.assertEqual(claim['selectedReleaseYear'], 1995)
            self.assertEqual(claim['excludedInitialReleaseYear'], 1994)
            self.assertIsNone(demolition.article_claim(game, article, [virgin, acclaim], sha))
            self.assertIsNone(demolition.article_claim({**game, 'year': 1994}, article, [acclaim, virgin], sha))
            self.assertIsNone(demolition.article_claim({**game, 'cover': 'https://example.org/3do.jpg'},
                                                      article, [acclaim, virgin], sha))

    def test_ribbit_king_does_not_inherit_the_predecessor_year_or_hardware(self):
        game = {'id': ribbit_king.GAME_ID, 'name': ribbit_king.TITLE, 'year': 2003,
                'platforms': ['GameCube', 'PlayStation 2']}
        raw = ("Japanese title: {{nihongo|Kero Kero King DX|ケロケロキングDX}}. "
               'Japanese title: {{nihongo|Kero Kero King Super DX|ケロケロキング スーパーDX}}. '
               "It is the successor to ''Kero Kero King'', released only in Japan in 2000.")
        article = {'title': ribbit_king.TITLE, 'wikidataId': 'Q7322237', 'pageId': 2811569,
                   'revisionWikitext': raw, 'revisionWikitextSha256': sha(raw)}
        sequel = {'title': ribbit_king.TITLE, 'platforms': ribbit_king.HARDWARE, 'publisher': '[[Bandai]]',
                  'image': 'RibbitKing.jpg', 'released': ("'''GameCube'''<br/>{{vgrelease|JP|11 July 2003|NA|8 June 2004}}"
                    "'''PlayStation 2'''<br/>{{vgrelease|JP|18 December 2003|NA|8 June 2004}}")}
        predecessor = {'title': 'Kero Kero King', 'platforms': ribbit_king.PREDECESSOR_HARDWARE,
                       'publisher': '[[Media Factory]]', 'released': '{{vgrelease|JP|2000}}'}
        claim = ribbit_king.article_claim(game, article, [sequel, predecessor], sha)
        self.assertEqual(claim['sequelDate'], '2003-07-11')
        self.assertEqual(claim['predecessorPlatform'], 'PlayStation')
        self.assertIsNone(ribbit_king.article_claim({**game, 'year': 2000}, article, [sequel, predecessor], sha))
        self.assertIsNone(ribbit_king.article_claim(game, article, [predecessor, sequel], sha))
        self.assertIsNone(ribbit_king.article_claim(game, article, [sequel, {**predecessor, 'publisher': '[[Bandai]]'}], sha))

    def test_sitio_release_requires_explicit_year_group_and_product_target(self):
        menu = ('<head><title>Master System</title></head><body><strong><a target="contents" href="t0898_ms.htm">agosto</a> '
                '<a href="t0998_ms.htm" target="contents">setembro</a> <a href="t1198_ms.htm">novembro</a>\n'
                '98&nbsp;</strong></body>')
        month = ('<head><title>Master System</title></head><body><p>Agosto</p>'
                 '<a target="main" href="0898_sitio.htm"><img src="master/sitio.jpg"></a></body>')
        product = ('<head><title>Sitio do Pica-Pau Amarelo</title></head><body><p>SÍTIO<br>DO PICAPAU AMARELO</p>'
                   '<p>Categoria:ação</p><p>Número de Jogadores: 1 a 2</p>'
                   '<p>escolher entre Pedrinho e Emília e encontrar cinco ingredientes</p></body>')

        def artifacts(pages):
            records = {}
            for role, raw in pages.items():
                url = sitio.SOURCES[role]
                encoded = raw.encode()
                path = ARCHIVE / (sha(url)[:24] + '-' + sha(encoded)[:12] + '.html')
                (self.root / path).parent.mkdir(parents=True, exist_ok=True)
                (self.root / path).write_bytes(encoded)
                records[role] = {'url': url, 'format': 'html', 'acquiredAt': '2026-11-23', 'path': path.as_posix(),
                                 'rawSha256': sha(encoded), 'textSha256': sha(quality.extract_supplemental_html(encoded)['text'])}
            return records

        pages = {'yearMenu': menu, 'monthMenu': month, 'product': product}
        cutoff = date(2026, 11, 23)
        self.assertEqual(sitio.catalog_claim(artifacts(pages), self.root, cutoff)['releaseMonth'], '1998-08')
        self.assertIsNone(sitio.catalog_claim(artifacts({**pages, 'yearMenu': menu.replace('98&nbsp;', '97&nbsp;')}), self.root, cutoff))
        self.assertIsNone(sitio.catalog_claim(artifacts({**pages, 'monthMenu': month.replace('0898_sitio', '0898_other')}), self.root, cutoff))
        self.assertIsNone(sitio.catalog_claim(artifacts(pages), self.root, date(1998, 7, 31)))

    def test_lolo_3_dates_the_separate_western_campaign(self):
        game = {'id': lolo.GAME_ID, 'name': lolo.TITLE, 'year': 1991, 'platforms': ['NES']}
        box = {'title': lolo.TITLE, 'platforms': lolo.HARDWARE_FIELD, 'released': lolo.RELEASE_FIELD}
        raw = "'''''Adventures of Lolo 3''''' is a 1990 puzzle game. " + lolo.REUSE + '. ' + lolo.DIFFERENT_LEVELS
        article = {'title': lolo.TITLE, 'revisionWikitext': raw, 'revisionWikitextSha256': quality.digest(raw)}
        self.assertEqual(lolo.article_claim(game, article, box, quality.digest)['initialOriginalReleaseMonth'], '1991-09')
        with self.assertRaises(ValueError):
            lolo.article_claim({**game, 'year': 1990}, article, box, quality.digest)
        catalog = {'title': 'NES Games', 'pages': [lolo.CATALOG_SECTION + lolo.CATALOG_ROW]}
        self.assertEqual(lolo.published_claim(catalog)['region'], 'NA')
        catalog['pages'][0] = catalog['pages'][0].replace('Lolo III', 'Lolo II')
        with self.assertRaises(ValueError):
            lolo.published_claim(catalog)
        texts = {'japaneseDeveloper': lolo.JOINT_HEADING + '\n' + lolo.FAMICOM_QUOTE,
                 'englishDeveloper': lolo.JOINT_HEADING + '\nJapanese Release Info\nJapanese Release Date\n'
                 + lolo.JAPANESE_DATE + '\n' + lolo.AMERICAN_CREDIT,
                 'publishedComparison': lolo.COMPARISON_HEADING + '\nAdventures of Lolo 3 (USA)\n'
                 + lolo.COMPARISON + '\nAdventures of Lolo 2 (JPN)'}
        self.assertEqual(lolo.scope_claim(texts)['earlierJapaneseReleaseDate'], '1990-12-26')
        texts['publishedComparison'] = texts['publishedComparison'].replace(lolo.COMPARISON, 'The puzzle rooms are the same.')
        self.assertIsNone(lolo.scope_claim(texts))

    def test_jetsons_uses_original_nes_month_instead_of_later_regional_lead_year(self):
        game = {'id': jetsons.GAME_ID, 'name': jetsons.TITLE, 'year': 1992, 'platforms': ['NES']}
        box = {'title': jetsons.TITLE, 'platforms': jetsons.HARDWARE_FIELD, 'released': jetsons.RELEASE_FIELD}
        opening = f"{jetsons.TITLE} {jetsons.LEAD_YEAR}. It {jetsons.LEAD_REGIONS}"
        wiki = {'title': jetsons.TITLE, 'revisionWikitext': opening, 'revisionWikitextSha256': quality.digest(opening)}
        article = jetsons.article_claim(game, wiki, box, quality.digest)
        self.assertEqual(article['initialReleaseMonth'], '1992-12')
        self.assertEqual(article['selectedOpeningYear'], 1993)
        heading = 'NES Games\nTitle: Licensee Released\n'
        catalog = {'title': 'NES Games', 'pages': [heading] * 6 + [heading + jetsons.ROW]}
        self.assertEqual(jetsons.published_claim(catalog)['releaseMonth'], '1992-12')
        for altered in (jetsons.ROW.replace('December 1992', 'August 1993'),
                        jetsons.ROW.replace("Cogswell's Caper", 'Invasion of the Planet Pirates')):
            with self.subTest(row=altered), self.assertRaises(ValueError):
                jetsons.published_claim({**catalog, 'pages': [heading] * 6 + [heading + altered]})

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

    def assess(self, proof=None, game=None, data=None, box=None, verifier=console_release_chronology_audit):
        game = copy.deepcopy(self.game if game is None else game)
        data = self.data if data is None else data
        box = self.box if box is None else box
        proof = copy.deepcopy(self.proof if proof is None else proof)
        field = proof['field']
        ledger = {'version': 1, 'checkedAt': '2026-11-23', 'entries': [{'id': game['id'], 'name': game['name'],
            'year': game['year'], 'sourceDescriptionSha256': quality.digest(game['description']),
            'expectedFields': {field: game[field]}, 'fields': {field: game[field]}, 'evidence': [proof], 'reason': proof['basis']}]}
        apply_console_metadata_reviews([game], ledger)
        with patch.object(quality, 'ROOT', self.root):
            hardware = quality.source_hardware_review(data, game, box, ledger)
        context = SimpleNamespace(**vars(audit))
        context.ROOT = self.root
        context.frozen_article = lambda *_: data
        context.snapshot_game_boxes = lambda *_: [box]
        accepted = verifier.valid(game, {}, hardware, ledger, context)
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

    def test_separately_titled_expansion_retains_both_release_dates(self):
        self.game.update(name='Detective Pikachu', year=2018, platforms=['Nintendo 3DS'])
        self.box = {'title': 'Detective Pikachu', 'platforms': '[[Nintendo 3DS]]', 'released':
                    "''Birth of a New Duo''{{Video game release|JP|February 3, 2016}}"
                    "''Detective Pikachu''{{Video game release|WW|March 23, 2018}}"}
        raw = ('A shorter, downloadable version of the game called {{nihongo foot|Great Detective Pikachu: Birth of a New Duo|'
               '名探偵ピカチュウ|Meitantei Pikachū}} was released in Japan in February 2016, while the full version was released '
               'worldwide in March 2018.')
        self.data.update(title='Detective Pikachu (video game)', revisionWikitext=raw, revisionWikitextSha256=quality.digest(raw))
        self.proof.update(kind=NAMED_EXPANSION, sourceSha256=self.data['revisionWikitextSha256'],
                          articleChronology=expanded_article_claim(self.game, self.data, self.box, quality.PLATFORMS),
                          primaryArtifacts={})
        for role, number, title, date_lines in (
            ('earlier', '50010000039257', '名探偵ピカチュウ ～新コンビ誕生～',
             '<p>ダウンロード版配信開始日：</p><p>2016.2.3</p>'
             '<p>※2018年3月23日発売予定の『名探偵ピカチュウ』は、『名探偵ピカチュウ ～新コンビ誕生～』のゲーム内容をすべて含んでいます。</p>'),
            ('expanded', '50010000045116', '名探偵ピカチュウ',
             '<p>パッケージ版発売日：</p><p>2018.3.23</p><p>ダウンロード版配信開始日：</p><p>2018.3.23</p>'),
        ):
            url = f'https://www.nintendo.com/jp/titles/{number}.html'
            source_id = quality.digest(url)[:24]
            relative = f'.cache/console-expansion-3/supplemental/raw/{source_id}.html'
            raw_html = f'<title>{title} | ニンテンドー3DS | 任天堂</title><h1>{title}</h1>{date_lines}'.encode()
            (self.root / relative).write_bytes(raw_html)
            extracted = quality.extract_supplemental_html(raw_html)
            self.proof['primaryArtifacts'][role] = {'sourceId': source_id, 'sourceUrl': url, 'finalUrl': url,
                'rawFile': relative, 'rawSha256': hashlib.sha256(raw_html).hexdigest(), 'textSha256': quality.digest(extracted['text']),
                'fetchedAt': '2026-11-23T00:00:00Z', 'extractionVersion': 'visible-html-v2', 'title': extracted['title'],
                'releaseClaim': expanded_official_claim(extracted, url, role, self.game)}

        game, hardware, ledger, accepted, context = self.assess()
        self.assertTrue(accepted)
        self.assertEqual(hardware['sourceInitialReleaseYear'], 2016)
        self.assertEqual(hardware['effectiveInitialReleaseYear'], 2018)
        self.assertTrue(console_release_chronology_audit.required(game, {}, context))
        self.assertFalse(console_release_chronology_audit.valid(game, {}, dict(hardware, initialReleaseChronologyReview=None), ledger, context))
        forged = copy.deepcopy(self.proof)
        forged['primaryArtifacts']['expanded']['fetchedAt'] = '2018-03-22T00:00:00Z'
        self.assertFalse(self.assess(forged)[3])

    def test_exact_domestic_edition_date_does_not_move_international_launch(self):
        self.game.update(id=iss_pro_98.GAME_ID, name=iss_pro_98.TITLE, year=1998, platforms=['PlayStation'])
        self.box = {'title': iss_pro_98.TITLE, 'platforms': '[[PlayStation (console)|PlayStation]]',
                    'released': iss_pro_98.RELEASE_FIELD}
        raw = 'Exact selected release field: ' + iss_pro_98.RELEASE_FIELD
        self.data.update(title=iss_pro_98.TITLE, revisionWikitext=raw, revisionWikitextSha256=quality.digest(raw))
        self.proof.update(kind=iss_pro_98.KIND, sourceSha256=self.data['revisionWikitextSha256'], primaryArtifacts={},
                          articleChronology=iss_pro_98.article_claim(self.game, self.data, self.box, quality.digest))
        for role, (url, title, released) in iss_pro_98.CARDS.items():
            if role == 'original-na':
                headline = 'KONAMI KICKS OFF HIT SOCCER GAME FOR N64, PLAYSTATION AND GAME BOY'
                raw_html = (f'<title>Konami: {headline}</title><p>For Immediate Release</p><p>August 21, 1998</p>'
                            f'<p>{headline}</p><p>Konami of America, Inc., leading developer of electronic entertainment for '
                            'the home video game and PC game markets, announces the shipping of three new Konami Sports Series titles.</p>'
                            '<p>International Superstar Soccer Pro ’98 for the Sony PlayStation</p>').encode()
            else:
                year, month, day = released.split('-')
                raw_html = (f'<title>{title} まとめ [PS] / ファミ通.com</title><h1>ファミ通.com</h1><h2>{title}</h2>'
                            f'<p>PS</p><p>{title}</p><p>発売日:</p><p>{year}年{month}月{day}日</p>'
                            '<p>価格:</p><p>メーカー:</p><p>KONAMI</p><p>概要</p>').encode()
            source_id = quality.digest(url)[:24]
            relative = f'.cache/console-expansion-3/supplemental/raw/{source_id}.html'
            (self.root / relative).write_bytes(raw_html)
            extracted = quality.extract_supplemental_html(raw_html)
            self.proof['primaryArtifacts'][role] = {'sourceId': source_id, 'sourceUrl': url, 'finalUrl': url,
                'rawFile': relative, 'rawSha256': hashlib.sha256(raw_html).hexdigest(), 'textSha256': quality.digest(extracted['text']),
                'fetchedAt': '2026-11-23T00:00:00Z', 'extractionVersion': 'visible-html-v2', 'title': extracted['title'],
                'releaseClaim': iss_pro_98.published_claim(extracted, url, role, self.game)}

        game, hardware, ledger, accepted, context = self.assess()
        self.assertTrue(accepted)
        self.assertTrue(console_release_chronology_audit.required(game, {}, context))
        self.assertEqual((hardware['sourceInitialReleaseYear'], hardware['effectiveInitialReleaseYear']), (1997, 1998))
        self.assertFalse(console_release_chronology_audit.valid(game, {}, dict(hardware, sourceInitialReleaseYear=1998), ledger, context))
        incomplete = copy.deepcopy(self.proof)
        incomplete['primaryArtifacts'].pop('domestic-club')
        self.assertFalse(self.assess(incomplete)[3])
        swapped = copy.deepcopy(self.proof)
        swapped['primaryArtifacts']['domestic-club'] = swapped['primaryArtifacts']['international-jp']
        self.assertFalse(self.assess(swapped)[3])

    def test_released_nes_regions_preserve_the_canceled_region(self):
        self.game.update(id=f1_sensation.GAME_ID, name=f1_sensation.TITLE, year=1993, platforms=['NES'])
        self.box = {'title': 'F-1 Sensation<br>Formula 1 Sensation', 'platforms': '[[Nintendo Entertainment System|NES]]',
                    'released': f1_sensation.RELEASE_FIELD}
        raw = 'Exact selected release field: ' + f1_sensation.RELEASE_FIELD
        self.data.update(title=f1_sensation.TITLE, revisionWikitext=raw, revisionWikitextSha256=quality.digest(raw))
        self.proof.update(kind=f1_sensation.KIND, sourceSha256=self.data['revisionWikitextSha256'], primaryArtifacts={},
                          articleChronology=f1_sensation.article_claim(self.game, self.data, self.box, quality.digest))
        sources = {
            'japan': ('<title>F-1 センセーション (FC)の関連情報 | ゲーム・エンタメ最新情報のファミ通.com</title>'
                      '<h1>F-1 センセーション(FC)の関連情報</h1><p>発売日1993年1月29日</p><p>価格5,800 円＋税</p>'
                      '<p>対応機種FC他の機種を見る</p><p>ジャンルレース</p><p>メーカーKONAMI</p>'),
            'japan-players': ('<title>F-1 センセーション | コナミ</title><h1>F-1 センセーション</h1>'
                              '<p>発売日 1993年1月29日</p><p>品番 KDS-FE</p><p>最大人数 1人</p><p>同時プレイ 1人専用</p>'),
            'pal': ('<title>Formula 1 Sensation - NesCartDB</title><p>Catalog ID</p><p>NES-FL-NOE</p><p>Region</p>'
                    '<p>Germany (PAL-B)</p><p>Class</p><p>Licensed</p><p>Release Date</p><p>February 23, 1993</p>'
                    '<p>Publisher</p><p>Palcom</p><p>Developer</p><p>Konami</p><p>Players</p><p>1</p>'),
        }
        for role, raw_markup in sources.items():
            raw_html = raw_markup.encode()
            url = f1_sensation.CARDS[role][0]
            source_id = quality.digest(url)[:24]
            relative = f'.cache/console-expansion-3/supplemental/raw/{source_id}.html'
            (self.root / relative).write_bytes(raw_html)
            extracted = quality.extract_supplemental_html(raw_html)
            self.proof['primaryArtifacts'][role] = {'sourceId': source_id, 'sourceUrl': url, 'finalUrl': url,
                'rawFile': relative, 'rawSha256': hashlib.sha256(raw_html).hexdigest(), 'textSha256': quality.digest(extracted['text']),
                'fetchedAt': '2026-11-23T00:00:00Z', 'extractionVersion': 'visible-html-v2', 'title': extracted['title'],
                'releaseClaim': f1_sensation.published_claim(extracted, url, role, self.game)}

        game, hardware, ledger, accepted, context = self.assess()
        self.assertTrue(accepted)
        self.assertEqual(hardware['sourceReleaseStatus'], 'unresolved-or-unreleased-date')
        self.assertEqual(hardware['holds'], [])
        self.assertTrue(console_release_chronology_audit.required(game, {}, context))
        self.assertFalse(console_release_chronology_audit.valid(game, {}, dict(hardware, sourceReleaseStatus=None), ledger, context))
        changed = dict(self.box, released=self.box['released'].replace('|NA|Cancelled', '|NA|1993'))
        self.assertFalse(self.assess(box=changed)[3])
        incomplete = copy.deepcopy(self.proof)
        incomplete['primaryArtifacts'].pop('japan')
        self.assertFalse(self.assess(incomplete)[3])
        japanese_players = self.proof['primaryArtifacts']['japan-players']
        path = self.root / japanese_players['rawFile']
        path.write_text(path.read_text().replace('1人専用', '2人同時'))
        self.assertFalse(self.assess()[3])

    def test_retained_remaster_requires_the_released_same_product_hardware(self):
        self.game.update(name='Gravity Rush', year=2012, platforms=['PS Vita', 'PlayStation 4'])
        self.box = {'title': 'Gravity Rush', 'platforms': remaster.RAW_HARDWARE,
                    'released': "{{Video game release|JP|February 9, 2012}}'''''Remastered'''''"
                                "{{Video game release|NA|February 2, 2016}}"}
        raw = ("{{Infobox video game|title=Gravity Rush|platforms=" + self.box['platforms']
               + "|released=" + self.box['released'] + "}}")
        self.data.update(title='Gravity Rush', revisionWikitext=raw, revisionWikitextSha256=quality.digest(raw))
        self.proof = {'kind': remaster.KIND, 'field': 'platforms', 'metadataOnly': True,
                      'basis': 'Retain both original and confirmed remastered hardware releases.',
                      'platforms': self.game['platforms'], 'sourceUrl': self.data['sourceUrl'],
                      'sourceRevision': self.data['lastRevisionId'], 'sourceSha256': self.data['revisionWikitextSha256'],
                      'platformFieldSha256': quality.digest(self.box['platforms']),
                      'releaseFieldSha256': quality.digest(self.box['released']), 'primaryArtifacts': {}}
        for role, date, heading, quote in (
            ('relationship', 'September 15, 2015', 'Gravity Rush Remastered Coming to PS4 on February 9th, 2016',
             'Gravity Rush Remastered, an upgraded version of the highly acclaimed PlayStation Vita hit'),
            ('launch', 'February 2, 2016', 'Gravity Rush Remastered Hits PS4 Today with Original Soundtrack',
             'Gravity Rush Remastered launches today on PS4!'),
        ):
            url = remaster.PAGES[role]
            raw_html = (f'<head><title>{heading} – PlayStation.Blog</title></head>'
                        f'<body><p>{date}</p><h1>{heading}</h1><p>{quote}</p></body>').encode()
            source_id = quality.digest(url)[:24]
            relative = f'.cache/console-expansion-3/supplemental/raw/{source_id}.html'
            (self.root / relative).write_bytes(raw_html)
            extracted = quality.extract_supplemental_html(raw_html)
            self.proof['primaryArtifacts'][role] = {'sourceId': source_id, 'sourceUrl': url, 'finalUrl': url,
                'rawFile': relative, 'rawSha256': hashlib.sha256(raw_html).hexdigest(), 'textSha256': quality.digest(extracted['text']),
                'fetchedAt': '2026-11-23T00:00:00Z', 'extractionVersion': 'visible-html-v2', 'title': extracted['title'],
                'releaseClaim': remaster.official_claim(extracted, role)}

        game, hardware, ledger, accepted, context = self.assess(verifier=remaster_audit)
        self.assertTrue(accepted)
        self.assertTrue(remaster_audit.required(game, {}, context))
        self.assertEqual(hardware['holds'], [])
        self.assertEqual(hardware['sourcePlatforms'], self.game['platforms'])
        self.assertFalse(remaster_audit.valid(game, {}, dict(hardware, retainedRemasterHardwareReview=None), ledger, context))
        forged = copy.deepcopy(self.proof)
        forged['primaryArtifacts']['launch']['fetchedAt'] = '2016-02-01T00:00:00Z'
        _, forged_hardware, _, accepted, _ = self.assess(forged, verifier=remaster_audit)
        self.assertFalse(accepted)
        self.assertIn('selected-source-platform-scope-unresolved', forged_hardware['holds'])

    def test_later_edition_card_must_include_the_exact_released_base_game(self):
        pages = {
            'original': {'headings': ['Xenoblade Chronicles', 'Xenoblade Chronicles 3D'],
                'text': 'Wii download version (Wii U)\nSystem\nWii U\nRelease date\n05/08/2015\n'
                        'Xenoblade Chronicles 3D is available now, only for New Nintendo 3DS and New Nintendo 3DS XL.'},
            'switch': {'headings': ['Xenoblade Chronicles: Definitive Edition'],
                'text': 'System: Nintendo Switch Release date: 29/05/2020\nFuture Connected is a newly included story chapter'},
            'switch-2': {'headings': ['Xenoblade Chronicles: Definitive Edition – Nintendo Switch 2 Edition'],
                'text': 'System: Nintendo Switch 2 Release date: 09/06/2026\n'
                        'Nintendo Switch game: Xenoblade Chronicles: Definitive Edition\n'
                        'you can play the Nintendo Switch version of the game, without any of the additional features exclusive to the Nintendo Switch 2 Edition.'},
            'relationship': {'title': 'Xenoblade Definitive Edition（ゼノブレイド ディフィニティブ・エディション） | Nintendo Switch | 任天堂',
                'text': '2010年に発売されたWiiソフト「ゼノブレイド」に追加要素が加わったリマスター版です。'},
        }
        self.assertTrue(release_cards(pages))
        for old, new in [('Nintendo Switch game:', 'Upgrade pack for'), ('09/06/2026', '09/06/2027'),
                         ('Nintendo Switch game: Xenoblade Chronicles:', 'Nintendo Switch game: Xenoblade Chronicles X:')]:
            alternative = copy.deepcopy(pages)
            alternative['switch-2']['text'] = pages['switch-2']['text'].replace(old, new)
            self.assertFalse(release_cards(alternative))

    def test_companion_must_be_released_and_play_the_original_rhythm_game(self):
        pages = {
            'launch': {'headings': ['本日開幕！「ドリーミーシアター」配信開始！'],
                'text': '2010/6/24(木)\n『初音ミク -Project DIVA- ドリーミーシアター』配信開始です！\n'
                        'PSP版『初音ミク -Project DIVA-』とPSP本体'},
            'product': {'title': PRODUCT_TITLE,
                'text': '『初音ミク -Project DIVA-』が、\nPlayStation®3の美しい画面でプレイ可能になる！'},
            'purchase': {'title': PRODUCT_TITLE,
                'text': 'ドリーミーシアター本体（PlayStation®3用ソフトウェア）\n'
                        '接続アプリは、PlayStation®3とPSP®を接続する際の認証に使用します。'},
        }
        self.assertTrue(companion_cards(pages))
        for page, old, new in [('launch', '配信開始です！', '配信予定です！'),
                               ('product', 'プレイ可能', '視聴可能'), ('purchase', 'PlayStation®3用', 'PSP®用')]:
            alternative = copy.deepcopy(pages)
            alternative[page]['text'] = pages[page]['text'].replace(old, new)
            self.assertFalse(companion_cards(alternative))

    def test_dsiware_scope_requires_the_complete_ds_card_and_each_five_game_subset(self):
        pages = {
            'original': {'headings': ['42 All-Time Classics'],
                'text': 'System: Nintendo DS Release date: 29/09/2006\nNintendo DS Game Card\n'
                        '42 All-Time Classics features a total of 42 famous games'},
            'japan': {'title': 'だれでもアソビ大全',
                'raw': ('<img alt="40種類以上の定番ゲームを1本に収録　だれでもアソビ大全">'
                        '<img alt="■発売日：2005年11月3日">').encode('cp932')},
            'cards': {'title': 'ちょっとアソビ大全 じっくりトランプ',
                'text': '■配信開始日\n：2009年1月28日\n'
                        '※5つのトランプゲームは、DSソフト『だれでもアソビ大全』および『Wi-Fi対応 世界のだれでもアソビ大全』にも収録されています。'},
            'family': {'headings': ['A Little Bit of… All Time Classics™: Family Games'],
                'text': 'System: Nintendo DSi, Nintendo 3DS Release date: 06/11/2009\n'
                        'features five popular board and parlour-style games: Hearts, Contract Bridge, Dominoes, Dots and Boxes, and Ludo.'},
            'strategy': {'text': '19/11/2009\nNintendo DSiWare\nA Little Bit of… All-Time Classics: Strategy Games\n'
                         'third and final in the A Little Bit of… All-Time Classics series features five classic games'},
        }
        self.assertTrue(dsi_scope.product_scope(pages))
        for role, present, changed in (
            ('original', '42 famous games', 'five famous games'),
            ('cards', '収録されています', '収録されていません'),
            ('family', 'five popular', '42 popular'),
            ('strategy', 'third and final', 'first'),
        ):
            alternative = copy.deepcopy(pages)
            alternative[role]['text'] = pages[role]['text'].replace(present, changed)
            self.assertFalse(dsi_scope.product_scope(alternative))

    def test_playstation_store_requires_an_elapsed_exact_ps2_conversion(self):
        title = 'Fixture Game'
        source = {'headings': [title], 'text': f'Experience {title} originally released on the PlayStation®2 console\n'
            'This title has been converted from the PlayStation®2 version to the PlayStation®4 and PlayStation®5 consoles\n'
            'Platform:PS4, PS5Release:6/11/2024Publisher:The Publisher'}
        url = 'https://store.playstation.com/en-us/concept/10010584'
        self.assertEqual(release_claim(source, url, {'name': title}, '2026-12-01', str.casefold)['releaseDates'],
                         {'PlayStation 4': '2024-06-11', 'PlayStation 5': '2024-06-11'})
        with self.assertRaises(ValueError):
            release_claim(source, url, {'name': title}, '2024-06-10', str.casefold)
        source['text'] = source['text'].replace('has been converted from', 'is backwards compatible with')
        with self.assertRaises(ValueError):
            release_claim(source, url, {'name': title}, '2026-12-01', str.casefold)


if __name__ == '__main__':
    unittest.main()
