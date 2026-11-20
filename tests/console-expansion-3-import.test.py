"""New-cohort source identity, dated hardware and annotation safety."""
from pathlib import Path
import copy
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
SPEC = importlib.util.spec_from_file_location('console_expansion_3_import', ROOT / 'scripts/expand-console-catalog.py')
importer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(importer)


def wiki(platforms='[[Xbox (console)|Xbox]]', released='June 1, 2005', title='Exact Product'):
    raw = '{{Infobox video game\n|title=' + title + '\n|platforms=' + platforms + '\n|released=' + released + '\n|genre=[[Racing video game|Racing]]\n}}\n'
    return {'wikidataId': 'Q123', 'title': title, 'sourceUrl': 'https://en.wikipedia.org/wiki/Exact_Product',
            'lastRevisionId': 1234, 'revisionWikitext': raw, 'revisionWikitextSha256': hashlib.sha256(raw.encode()).hexdigest()}


class NewCohortSourceReview(unittest.TestCase):
    def test_dsiware_date_scope_establishes_dsi_without_borrowing_ds_dates(self):
        source = wiki('[[Nintendo DS]], [[Nintendo DSi]]',
                      "'''Nintendo DS'''{{vgrelease|JP|June 7, 2007}}'''DSiWare'''{{vgrelease|JP|January 28, 2009}}")
        product, error = importer.new_product_source(source, 'Q123')
        self.assertIsNone(error)
        self.assertEqual(product['platforms'], ['Nintendo DS', 'Nintendo DSi'])
        self.assertEqual({p['platform']: p['releaseDate'] for p in product['releaseEvidence']},
                         {'Nintendo DS': '2007-06-07', 'Nintendo DSi': '2009-01-28'})
        undated = wiki('[[Wii]], [[Nintendo DSi]]', "'''WiiWare''' November 24, 2008 '''DSiWare'''")
        self.assertEqual(importer.new_product_source(undated, 'Q123')[1], 'undated-platform:Nintendo DSi')

    def test_dsi_release_must_postdate_actual_hardware_launch(self):
        for released in ('October 31, 2008', '2008'):
            self.assertEqual(importer.new_product_source(wiki('[[Nintendo DSi]]', released), 'Q123')[1],
                             'platform-release-date-conflict:Nintendo DSi')
        product, error = importer.new_product_source(wiki('[[Nintendo DSi]]', 'November 30, 2009'), 'Q123')
        self.assertIsNone(error)
        self.assertEqual(product['platforms'], ['Nintendo DSi'])
        self.assertNotIn('Nintendo DS', product['platforms'])

    def external_id_fixture(self):
        source = wiki()
        raw_sha = source['revisionWikitextSha256']
        game = {'id': 'wikidata-Q123', 'name': 'Exact Product', 'year': 2005,
                'description': 'Preserved exact source prose.', 'externalIds': {'wikidata': 'Q123', 'igdbSlug': 'one-edition'},
                'platforms': ['Xbox'], 'source': {'revision': 99},
                'identityReview': {'revisionId': 1234, 'sourceSha256': raw_sha},
                'platformReview': {'sourcePlatformClassification': {'recognizedConsolePlatforms': ['Xbox'],
                                  'nonConsoleIndicators': [], 'unresolvedPlatformTokens': []},
                                  'platformFieldSha256': 'positive-platform-field-hash', 'articlePortIndicators': [],
                                  'releaseEvidence': [{'platform': 'Xbox', 'releaseDate': '2005-06-01',
                                                       'revisionId': 1234, 'sourceSha256': raw_sha}]}}
        entry = {'id': game['id'], 'name': game['name'], 'year': game['year'],
                 'mode': 'clear-external-id', 'field': 'igdbSlug',
                 'sourceDescriptionSha256': hashlib.sha256(game['description'].encode()).hexdigest(),
                 'expectedExternalIds': copy.deepcopy(game['externalIds']), 'expectedRevision': 1234,
                 'expectedWikitextSha256': raw_sha,
                 'expectedPlatformQualificationSha256': importer.platform_qualification_sha256(game),
                 'sources': [{'url': source['sourceUrl'], 'basis': 'Own exact title covers all versions.'},
                             {'url': 'https://www.igdb.com/games/one-edition/presskit', 'basis': 'Foreign identity selects one edition.'}],
                 'reason': 'The foreign identifier is too specific for this exact source-established record.',
                 'reviewedAt': '2026-11-20'}
        product = {'platforms': ['Xbox'], 'name': game['name'], 'year': game['year'], 'sha256': raw_sha,
                   'releaseEvidence': copy.deepcopy(game['platformReview']['releaseEvidence'])}
        return game, source, product, {'version': 1, 'externalIdReviews': [entry]}

    def test_external_id_review_clears_only_foreign_slug_and_preserves_identity_and_claim(self):
        game, source, product, document = self.external_id_fixture()
        before = copy.deepcopy(game)
        importer.apply_new_external_id_reviews(game, source, product, document)
        self.assertEqual(game['externalIds'], {'wikidata': 'Q123'})
        for field in ('id', 'name', 'year', 'description', 'platforms', 'platformReview', 'identityReview'):
            self.assertEqual(game[field], before[field])
        self.assertEqual(game['source']['originalExternalIds'], before['externalIds'])
        self.assertEqual(game['source']['externalIdReviews'][0]['reviewFile'], importer.NEW_ID_REVIEW_FILE)
        self.assertEqual(game['source']['externalIdReviews'][0]['expectedExternalIds'], before['externalIds'])
        self.assertEqual(game['source']['revision'], 99)

    def test_external_id_review_rejects_changed_identity_or_frozen_qualification(self):
        for field, value in (('name', 'Another Product'), ('year', 2006), ('description', 'Changed prose.'),
                             ('externalIds', {'wikidata': 'Q123', 'igdbSlug': 'different-edition'}),
                             ('id', 'wikidata-Q124'), ('platforms', ['Xbox', 'PlayStation 2'])):
            game, source, product, document = self.external_id_fixture()
            # An unrelated ID is normally a no-op; retain the match to prove the
            # exact Wikidata stable-ID guard separately.
            game[field] = value
            if field == 'id':
                document['externalIdReviews'][0]['id'] = value
            before = copy.deepcopy(game)
            with self.assertRaisesRegex(ValueError, 'changed'):
                importer.apply_new_external_id_reviews(game, source, product, document)
            self.assertEqual(game, before)
        for field, value in (('lastRevisionId', 999), ('revisionWikitext', '{{Changed raw source}}'),
                             ('wikidataId', 'Q999')):
            game, source, product, document = self.external_id_fixture()
            source[field] = value
            before = copy.deepcopy(game)
            with self.assertRaisesRegex(ValueError, 'source identity changed'):
                importer.apply_new_external_id_reviews(game, source, product, document)
            self.assertEqual(game, before)

    def test_external_id_review_forbids_clearing_wikidata_or_overwriting_other_identity_fields(self):
        for alteration in ({'field': 'wikidata'}, {'mode': 'replace-external-id'}, {'replacement': 'another-slug'},
                           {'fields': {'name': 'Other Product'}}, {'externalIds': {'wikidata': 'Q999'}}):
            game, source, product, document = self.external_id_fixture()
            document['externalIdReviews'][0].update(alteration)
            before = copy.deepcopy(game)
            with self.assertRaisesRegex(ValueError, 'only clear igdbSlug'):
                importer.apply_new_external_id_reviews(game, source, product, document)
            self.assertEqual(game, before)

    def test_external_id_review_cannot_establish_console_qualification_or_hide_port_conflicts(self):
        for alteration in ('unknown-hardware', 'missing-release', 'future-release', 'unresolved-port',
                           'missing-positive-classification', 'invalid-release-date', 'product-release-disagreement'):
            game, source, product, document = self.external_id_fixture()
            if alteration == 'unknown-hardware':
                game['platforms'] = product['platforms'] = ['Generic device']
            elif alteration == 'missing-release':
                game['platformReview']['releaseEvidence'] = []
            elif alteration == 'future-release':
                game['platformReview']['releaseEvidence'][0]['releaseDate'] = '2027-01-01'
            elif alteration == 'unresolved-port':
                game['platformReview']['articlePortIndicators'] = ['Possible Windows port']
            elif alteration == 'invalid-release-date':
                game['platformReview']['releaseEvidence'][0]['releaseDate'] = '2005-99-99'
                product['releaseEvidence'] = copy.deepcopy(game['platformReview']['releaseEvidence'])
            elif alteration == 'product-release-disagreement':
                product['releaseEvidence'][0]['releaseDate'] = '2006-01-01'
            else:
                game['platformReview']['sourcePlatformClassification'] = {}
            # Even updating the frozen snapshot cannot make an unqualified
            # product pass this ID-only correction.
            document['externalIdReviews'][0]['expectedPlatformQualificationSha256'] = importer.platform_qualification_sha256(game)
            before = copy.deepcopy(game)
            with self.assertRaisesRegex(ValueError, 'console qualification changed'):
                importer.apply_new_external_id_reviews(game, source, product, document)
            self.assertEqual(game, before)

    def test_adjacent_hardware_labels_share_only_their_following_dated_block(self):
        source = wiki('[[PlayStation 2]], [[Xbox (console)|Xbox]], [[GameCube]]',
                      "'''PlayStation 2''', '''Xbox'''{{vgrelease|NA|June 1, 2005}}'''GameCube'''{{vgrelease|NA|July 1, 2005}}")
        product, error = importer.new_product_source(source, 'Q123')
        self.assertIsNone(error)
        dates = {p['platform']: p['releaseDate'] for p in product['releaseEvidence']}
        self.assertEqual(dates, {'PlayStation 2': '2005-06-01', 'Xbox': '2005-06-01', 'GameCube': '2005-07-01'})
        self.assertEqual(product['releaseEvidence'][0]['releaseScope'][0]['platforms'], ['PlayStation 2', 'Xbox'])
        self.assertNotIn('releaseScope', product['releaseEvidence'][2])

    def test_hardware_groups_do_not_fill_undated_or_qualified_later_platforms(self):
        for released in (
            "'''PlayStation 2''' June 1, 2005 '''Xbox'''",
            "'''PlayStation 2''' (original edition), '''Xbox''' June 1, 2005",
            "'''PlayStation 2''' '''Remastered edition''' '''Xbox''' June 1, 2005",
        ):
            product, error = importer.new_product_source(wiki('[[PlayStation 2]], [[Xbox (console)|Xbox]]', released), 'Q123')
            self.assertIsNone(product)
            self.assertTrue(error.startswith('undated-platform:'), error)
        product, error = importer.new_product_source(wiki('[[PlayStation 2]], [[Xbox (console)|Xbox]]',
                    "'''PlayStation 2''' & '''Xbox''' June 1, 2005 '''Mobile''' January 2006"), 'Q123')
        self.assertIsNone(product)
        self.assertEqual(error, 'source-non-console-release-block')

    def test_primary_series_identity_is_not_a_games_series_relationship(self):
        for sentence in (
            "Suikoden IV is a role-playing video game developed by Konami and is the fourth installment of the Suikoden video game series.",
            "NASCAR 06 is the ninth installment of the EA Sports NASCAR video game series.",
            "Mario's Super Picross is a Super Famicom sequel to Mario's Picross, and a part of Nintendo's Picross video game franchise.",
            "Captain Tsubasa 4 is the third sequel and fourth installment in the Captain Tsubasa video game series.",
            "MVP 06 is the fourth edition of the baseball video game series developed by Electronic Arts.",
        ):
            self.assertFalse(importer.primary_compilation_identity(sentence), sentence)
        for sentence in (
            'Exact Collection is a 2007 video game compilation developed by Namco.',
            'Exact Franchise is an action-adventure video game franchise developed by Nintendo.',
            'Exact Series is a role-playing video game series created by a developer.',
            'Exact Compilation is a collection of video games released on one disc.',
            'Exact Expansion is a 2005 expansion pack for another game.',
        ):
            self.assertTrue(importer.primary_compilation_identity(sentence), sentence)

    def test_source_genre_equivalents_do_not_invent_mechanics_or_styles(self):
        self.assertEqual(importer.source_genres('[[Vertically scrolling shooter]]')[1], ['Shooter'])
        self.assertEqual(importer.source_genres('[[Tube shooter]]')[1], ['Shooter'])
        self.assertEqual(importer.source_genres('[[Space combat simulator]]')[1], ['Simulation'])
        self.assertEqual(importer.source_genres('[[Combat flight simulation game|Air combat simulation]]')[1], ['Simulation'])
        self.assertEqual(importer.source_genres('[[Mini-game]]s')[1], ['Minigames'])
        self.assertEqual(importer.source_genres('[[Casino game|Casino]]')[1], ['Casino'])
        self.assertEqual(importer.source_genres('[[Horse racing]]')[1], ['Sports'])
        self.assertEqual(importer.source_genres('Karaoke')[1], ['Music'])
        self.assertEqual(importer.source_genres('[[Quiz game]]')[1], ['Trivia'])

    def test_source_genre_equivalents_leave_placeholders_and_technology_unmapped(self):
        for label in ('Various', 'Compilation', '[[Augmented reality]]', '[[Side-scrolling]]',
                      '[[Interactive art]]', '[[Edutainment]]', 'Art training game'):
            self.assertEqual(importer.source_genres(label)[1], [], label)

    def test_new_cohort_modes_use_their_own_versioned_ledger_and_eligible_source(self):
        from console_metadata_quality import assess_game, proof, source_passages
        source = wiki()
        source['revisionWikitext'] += "\n'''Exact Product''' is a 2005 racing video game.\n\n==Gameplay==\nStory: Single player. Drivers race through timed checkpoints and complete the course before the clock expires.\n"
        source['revisionWikitextSha256'] = hashlib.sha256(source['revisionWikitext'].encode()).hexdigest()
        passage = next(item for item in source_passages(source) if item['section'] == 'Gameplay')
        at = passage['text'].index('Single player')
        evidence = {**proof(passage, at, at + len('Single player'), 'explicit-own-product-mode'),
                    'field': 'modes', 'tag': 'Singleplayer', 'modes': ['Singleplayer']}
        game = {'id': 'wikidata-Q123', 'name': 'Exact Product', 'year': 2005, 'description': 'Preserved source prose.',
                'externalIds': {'wikidata': 'Q123'}, 'platforms': ['Xbox'], 'genres': ['Racing'], 'tags': [], 'modes': None}
        document = {'version': 1, 'checkedAt': '2026-11-20', 'entries': [{
            'id': game['id'], 'name': game['name'], 'year': game['year'],
            'sourceDescriptionSha256': hashlib.sha256(game['description'].encode()).hexdigest(),
            'expectedFields': {'modes': None}, 'fields': {'modes': ['Singleplayer']},
            'evidence': [evidence], 'reason': 'Eligible own gameplay names the story mode explicitly.'}]}
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            (cache / 'Q123.json').write_text(json.dumps(source))
            before = assess_game(game, [cache], metadata_reviews=document)
            self.assertEqual(before['modes'], [])
            importer.apply_new_metadata_reviews(game, document)
            self.assertEqual(game['description'], 'Preserved source prose.')
            self.assertEqual(game['consoleMetadataReview']['reviewFile'], importer.NEW_METADATA_REVIEW_FILE)
            after = assess_game(game, [cache], metadata_reviews=document)
            self.assertEqual([item['tag'] for item in after['modes']], ['Singleplayer'])
            changed = copy.deepcopy(source)
            changed['revisionWikitext'] = changed['revisionWikitext'].replace('Single player', 'Story mode')
            changed['revisionWikitextSha256'] = hashlib.sha256(changed['revisionWikitext'].encode()).hexdigest()
            (cache / 'Q123.json').write_text(json.dumps(changed))
            self.assertEqual(assess_game(game, [cache], metadata_reviews=document)['modes'], [])

    def test_new_cohort_field_review_rejects_changed_source_identity(self):
        game = {'id': 'wikidata-Q123', 'name': 'Exact Product', 'year': 2005, 'description': 'Changed prose.', 'modes': None}
        entry = {'id': game['id'], 'name': game['name'], 'year': game['year'],
                 'sourceDescriptionSha256': hashlib.sha256(b'Original prose.').hexdigest(),
                 'expectedFields': {'modes': None}, 'fields': {'modes': ['Singleplayer']},
                 'evidence': [{'field': 'modes', 'sourceUrl': 'https://example.com/manual', 'basis': 'Original manual.'}],
                 'reason': 'Source-bound mode correction.'}
        with self.assertRaisesRegex(ValueError, 'source identity changed'):
            importer.apply_new_metadata_reviews(game, {'version': 1, 'checkedAt': '2026-11-20', 'entries': [entry]})
        self.assertIsNone(game['modes'])

    def test_new_cohort_ledger_does_not_apply_another_games_fields(self):
        game = {'id': 'wikidata-Q123', 'name': 'Exact Product', 'year': 2005, 'description': 'Unchanged.', 'modes': None}
        before = copy.deepcopy(game)
        importer.apply_new_metadata_reviews(game, {'version': 1, 'entries': [{'id': 'wikidata-Q999'}]})
        self.assertEqual(game, before)

    def test_artwork_kind_review_is_bound_to_revision_hash_and_exact_file(self):
        importer.release_parser()
        source = wiki()
        source['artwork'] = {'fileUrl': 'https://en.wikipedia.org/wiki/File:Exact_Product.png'}
        review = {'wikidataId': 'Q123', 'expectedRevision': 1234, 'expectedWikitextSha256': source['revisionWikitextSha256'],
                  'expectedFileUrl': source['artwork']['fileUrl'], 'kind': 'screenshot', 'basis': 'The exact-product body caption identifies this game screenshot.'}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'scripts').mkdir()
            (root / 'scripts/console-expansion-3-reviews.json').write_text(json.dumps({'artworkReviews': [review]}))
            with mock.patch.object(importer, 'ROOT', root):
                product, hold = importer.new_product_source(source, 'Q123')
                self.assertIsNone(hold)
                self.assertEqual(product['artworkReview']['kind'], 'screenshot')
                source['artwork']['fileUrl'] = 'https://en.wikipedia.org/wiki/File:Other_Product.png'
                self.assertEqual(importer.new_product_source(source, 'Q123')[1], 'manual-artwork-review-source-changed')

    def test_exact_infobox_product_name_and_release_year_are_positive_evidence(self):
        source = wiki(title='Full Auto', released='February 14, 2006')
        before = copy.deepcopy(source)
        product, hold = importer.new_product_source(source, 'Q123')
        self.assertIsNone(hold)
        self.assertEqual(product['name'], 'Full Auto')
        self.assertEqual(product['year'], 2006)
        self.assertEqual(product['releaseEvidence'][0]['releaseDate'], '2006-02-14')
        self.assertEqual(source, before)

    def test_negative_backwards_compatibility_footnotes_never_add_hardware(self):
        source = wiki('[[Xbox (console)|Xbox]], [[Wii|Nintendo Wii]]{{#tag:ref|The Xbox version is NOT compatible with [[Xbox 360]], [[Xbox One]] or [[Xbox Series X/S]].}}',
                      "'''Xbox'''{{vgrelease|NA|November 2005}}'''Wii'''{{vgrelease|NA|November 19, 2006}}")
        product, hold = importer.new_product_source(source, 'Q123')
        self.assertIsNone(hold)
        self.assertEqual(product['platforms'], ['Xbox', 'Wii'])
        self.assertEqual({item['platform'] for item in product['releaseEvidence']}, {'Xbox', 'Wii'})

    def test_hardware_cannot_be_released_before_the_platform_exists(self):
        product, hold = importer.new_product_source(wiki('[[PlayStation 4]]', 'October 26, 2010'), 'Q123')
        self.assertIsNone(product)
        self.assertEqual(hold, 'platform-release-date-conflict:PlayStation 4')

    def test_undated_port_does_not_borrow_another_hardware_date(self):
        source = wiki('[[PlayStation 4]]<br>[[Nintendo Switch 2]]', "'''PS4''' June 1, 2014; '''Nintendo Switch 2'''")
        product, hold = importer.new_product_source(source, 'Q123')
        self.assertIsNone(product)
        self.assertEqual(hold, 'undated-platform:Nintendo Switch 2')

    def test_prefix_hardware_names_cannot_borrow_successor_dates(self):
        for platforms, released, expected in [
            ('[[Xbox]]<br>[[Xbox 360]]', "'''Xbox'''<br>'''Xbox 360''' June 1, 2006", 'Xbox'),
            ('[[PlayStation]]<br>[[PlayStation 2]]', "'''PlayStation'''<br>'''PlayStation 2''' June 1, 2002", 'PlayStation'),
            ('[[Game Boy]]<br>[[Game Boy Color]]', "'''Game Boy'''<br>'''Game Boy Color''' June 1, 2000", 'Game Boy'),
            ('[[Nintendo 3DS]]<br>[[New Nintendo 3DS]]', "'''Nintendo 3DS'''<br>'''New Nintendo 3DS''' June 1, 2015", 'Nintendo 3DS'),
        ]:
            product, hold = importer.new_product_source(wiki(platforms, released), 'Q123')
            self.assertIsNone(product)
            self.assertEqual(hold, 'undated-platform:' + expected)

    def test_original_year_precision_is_not_lost_among_later_precise_port_dates(self):
        source = wiki('[[Nintendo Entertainment System|NES]]<br>[[Super Nintendo Entertainment System|SNES]]', "'''NES'''{{vgrelease|JP|1988}}'''SNES'''{{vgrelease|JP|June 1, 1993}}")
        product, hold = importer.new_product_source(source, 'Q123')
        self.assertIsNone(hold)
        self.assertEqual(product['year'], 1988)
        self.assertEqual(product['releaseEvidence'][0]['precision'], 'year')

    def test_source_month_precision_and_exact_template_redirects(self):
        for name in ['Infobox VG', 'Infobox videogame']:
            source = wiki(released='{{vgrelease|NA|2005-06}}')
            source['revisionWikitext'] = source['revisionWikitext'].replace('Infobox video game', name)
            source['revisionWikitextSha256'] = hashlib.sha256(source['revisionWikitext'].encode()).hexdigest()
            product, hold = importer.new_product_source(source, 'Q123')
            self.assertIsNone(hold)
            self.assertEqual(product['releaseEvidence'][0]['releaseDate'], '2005-06')
            self.assertEqual(product['releaseEvidence'][0]['precision'], 'month')
        source = wiki(released='{{vgrelease|NA|2026-11}}')
        self.assertEqual(importer.new_product_source(source, 'Q123')[1], 'current-year-release-date-insufficiently-specific')

    def test_explicit_hardware_aliases_and_channel_punctuation_preserve_scope(self):
        platforms, channels, error = importer.product_platform_field('[[Virtual Console]] ([[Wii|Nintendo Wii]], [[Wii U]])')
        self.assertIsNone(error)
        self.assertEqual(platforms, ['Wii', 'Wii U'])
        self.assertEqual(channels, ['Virtual Console'])
        self.assertEqual(importer.product_platform_field('Nintendo Wii')[0], ['Wii'])
        self.assertEqual(importer.product_platform_field('[[Family Computer Disk System]]')[0], ['Famicom Disk System'])
        self.assertEqual(importer.product_platform_field('[[PlayStation&nbsp;Portable]]')[0], ['PSP'])
        self.assertTrue(importer.product_platform_field('[[Wii]] (compatible with PC)')[2])
        self.assertEqual(importer.product_platform_field('[[Nvidia Shield TV]]')[0], ['Nvidia Shield TV'])
        self.assertTrue(importer.product_platform_field('[[Nvidia Shield]]')[2])
        self.assertEqual(importer.product_platform_field('{{cslist|[[Wii]]|[[Nintendo DS]]}}')[0], ['Wii', 'Nintendo DS'])
        self.assertTrue(importer.product_platform_field('{{cslist|[[Wii]]|unreleased PC port}}')[2])

    def test_pc_mobile_and_unscoped_multiple_product_articles_stay_out(self):
        for platforms in ['[[Xbox]]<br>[[Windows]]', '[[PlayStation 2]]<br>[[Android (operating system)|Android]]', '[[Arcade video game|Arcade]]']:
            product, hold = importer.new_product_source(wiki(platforms), 'Q123')
            self.assertIsNone(product)
            self.assertEqual(hold, 'source-non-console-hardware')
        source = wiki()
        source['revisionWikitext'] += '{{Infobox video game|title=Exact Product HD|platforms=[[PlayStation 5]]|released=2024}}'
        source['revisionWikitextSha256'] = hashlib.sha256(source['revisionWikitext'].encode()).hexdigest()
        self.assertEqual(importer.new_product_source(source, 'Q123')[1], 'multi-product-main-original-not-established')

    def test_multiple_boxes_require_exact_main_original_title_year_and_art(self):
        source = wiki()
        source['artwork'] = {'fileUrl': 'https://en.wikipedia.org/wiki/File:Exact_Product.png'}
        original = source['revisionWikitext'].replace('|title=', '|image=Exact Product.png\n|title=')
        intro = 'Exact Product is a 2005 racing video game. The player competes in races to reach the finish line.\n\n'
        later = ('== Remake ==\n{{Infobox video game|title=Exact Product HD|image=Other.png|platforms=[[PlayStation 5]]|released=2024}}\n'
                 'The remake features a different race mode.\n=== Gameplay ===\nThe player collects remake-only rewards.\n')
        source['revisionWikitext'] = original + intro + '== Gameplay ==\nThe player races against seven opponents.\n' + later
        source['revisionWikitextSha256'] = hashlib.sha256(source['revisionWikitext'].encode()).hexdigest()
        source['sourceTextSha256'] = hashlib.sha256((intro + later).encode()).hexdigest()
        product, hold = importer.new_product_source(source, 'Q123')
        self.assertIsNone(hold)
        self.assertEqual(product['name'], 'Exact Product')
        self.assertEqual(product['year'], 2005)
        self.assertEqual(product['platforms'], ['Xbox'])
        scoped = product['scopedOriginal']
        self.assertEqual(scoped['selection']['selectedInfoboxIndex'], 0)
        self.assertEqual(scoped['selection']['infoboxCount'], 2)
        self.assertIn('seven opponents', scoped['description'])
        self.assertNotIn('remake-only', scoped['description'])
        self.assertNotIn('different race', scoped['description'])
        source['artwork']['fileUrl'] = 'https://en.wikipedia.org/wiki/File:Other.png'
        self.assertEqual(importer.new_product_source(source, 'Q123')[1], 'multi-product-selected-artwork-not-established')
        source['artwork']['fileUrl'] = 'https://en.wikipedia.org/wiki/File:Exact_Product.png'
        source['revisionWikitext'] = source['revisionWikitext'].replace('Exact Product is a 2005', 'Exact Product is a 2024')
        source['revisionWikitextSha256'] = hashlib.sha256(source['revisionWikitext'].encode()).hexdigest()
        self.assertIsNone(importer.new_product_source(source, 'Q123')[0])

    def test_title_punctuation_does_not_hide_the_original_opening_year(self):
        source = wiki(title='Exact Product!')
        source['artwork'] = {'fileUrl': 'https://en.wikipedia.org/wiki/File:Exact.png'}
        source['revisionWikitext'] = source['revisionWikitext'].replace('|title=', '|image=Exact.png\n|title=')
        source['revisionWikitext'] += ('Exact Product! is a 2005 racing video game. The player races toward the finish.\n'
                                     '== Sequel ==\n{{Infobox video game|title=Exact Product 2|platforms=Xbox 360|released=2006}}')
        source['revisionWikitextSha256'] = hashlib.sha256(source['revisionWikitext'].encode()).hexdigest()
        self.assertEqual(importer.new_product_source(source, 'Q123')[0]['name'], 'Exact Product!')

    def test_same_name_boxes_with_the_same_year_are_never_selected_by_position(self):
        source = wiki()
        source['revisionWikitext'] += 'Exact Product is a 2005 racing video game.\n' + source['revisionWikitext']
        source['revisionWikitextSha256'] = hashlib.sha256(source['revisionWikitext'].encode()).hexdigest()
        self.assertEqual(importer.new_product_source(source, 'Q123')[1], 'multi-product-main-original-not-unique')

    def test_console_creative_reference_software_is_held_but_company_names_are_not(self):
        for introduction in ['Exact Product is a music creation program for Nintendo DS.',
                             'Exact Product is a dictionary based training software developed for Xbox.',
                             'Exact Product is a music sequencer video game developed for Xbox.']:
            source = wiki(); source['introductionText'] = introduction
            self.assertEqual(importer.new_product_source(source, 'Q123')[1], 'source-utility-game-activity-not-established')
        source = wiki(); source['introductionText'] = 'Exact Product is a racing video game developed by Example Software.'
        self.assertIsNone(importer.new_product_source(source, 'Q123')[1])

    def test_explicit_regional_aliases_select_the_exact_page_component_only(self):
        source = wiki(title='Exact Product<br>Other Regional Title')
        source['title'] = 'Exact Product'
        source['revisionWikitext'] += 'Exact Product, known in Europe as Other Regional Title, is a 2005 racing video game.'
        source['revisionWikitextSha256'] = hashlib.sha256(source['revisionWikitext'].encode()).hexdigest()
        product, hold = importer.new_product_source(source, 'Q123')
        self.assertIsNone(hold)
        self.assertEqual(product['name'], 'Exact Product')
        self.assertEqual(product['titleAliasReview']['aliases'], ['Exact Product', 'Other Regional Title'])
        wrapped = wiki(title='Exact Product:<br>A Real Subtitle')
        wrapped['title'] = 'Exact Product: A Real Subtitle'
        product, hold = importer.new_product_source(wrapped, 'Q123')
        self.assertIsNone(hold)
        self.assertEqual(product['name'], 'Exact Product: A Real Subtitle')
        self.assertIsNone(product['titleAliasReview'])
        source = wiki(); source['introductionText'] = 'Exact Product is an educational puzzle video game.'
        self.assertIsNone(importer.new_product_source(source, 'Q123')[1])

    def test_changed_revision_and_qid_cannot_supply_facts(self):
        source = wiki()
        source['revisionWikitext'] += 'Changed'
        self.assertIsNone(importer.new_product_source(source, 'Q123')[0])
        self.assertEqual(importer.new_product_source(wiki(), 'Q999')[1], 'source-identity-unverified')

    def test_core_game_pc_remaster_or_collection_is_held_without_assigning_hardware(self):
        for text in [
            'The remastered collection contains this game. ' + 'Other historical details. ' * 14 + 'It launched on Windows in 2024.',
            'The original game is bundled with the anthology, which was released on Macintosh.',
            'The collection containing this original game subsequently appeared on Steam.',
            'An arcade version of this game was released in 1995.',
        ]:
            indicators, exclusions = importer.review_article_ports('Q123', wiki(), text, hashlib.sha256(text.encode()).hexdigest())
            self.assertTrue(indicators)
            self.assertEqual(exclusions, [])
        source = 'The game uses the PC Engine hardware. It is an arcade-style racing game released for Xbox.'
        self.assertEqual(importer.review_article_ports('Q123', wiki(), source, hashlib.sha256(source.encode()).hexdigest()), ([], []))

    def test_separate_product_port_exclusion_is_exact_snapshot_and_match_bound(self):
        source = wiki(); source['platformEvidenceRevisionId'] = source['lastRevisionId']
        text = 'The unrelated named sequel was released for Windows.'
        sha = hashlib.sha256(text.encode()).hexdigest()
        indicators, _ = importer.review_article_ports('Q123', source, text, sha)
        self.assertTrue(indicators)
        review = {'wikidataId': 'Q123', 'sourceUrl': source['sourceUrl'], 'revisionId': 1234,
                  'fullTextSha256': sha, 'sourceExcerpts': ['unrelated named sequel'], 'scannerMatches': indicators,
                  'reason': 'The source explicitly names a separate sequel.',
                  'sources': [{'url': 'https://publisher.example/sequel', 'basis': 'Publisher explicitly identifies the sequel.'}]}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); (root / 'scripts').mkdir()
            (root / 'scripts/console-expansion-3-reviews.json').write_text(json.dumps({'portExclusions': [review]}))
            with mock.patch.object(importer, 'ROOT', root):
                unresolved, exclusions = importer.review_article_ports('Q123', source, text, sha)
                self.assertEqual(unresolved, [])
                self.assertTrue(exclusions)
                changed = text + ' The original was later released for Linux.'
                self.assertTrue(importer.review_article_ports('Q123', source, changed, hashlib.sha256(changed.encode()).hexdigest())[0])
                source['lastRevisionId'] += 1
                self.assertTrue(importer.review_article_ports('Q123', source, text, sha)[0])

    def test_genre_bootstrap_uses_explicit_field_and_keeps_unicode_identities(self):
        labels, tags = importer.source_genres('[[Action role-playing game|Action role-playing]], [[Adventure game|Adventure]]')
        self.assertIn('Action RPG', tags)
        self.assertIn('Adventure', tags)
        self.assertTrue(labels)
        self.assertEqual(importer.source_genres('Unclassified'), ([], []))
        self.assertNotEqual(importer.title_key('天空'), importer.title_key('海底'))

    def test_structured_review_uses_its_exact_job_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for job, name in [('job-one', 'Original snapshot'), ('job-two', 'Changed snapshot')]:
                path = root / 'gameplay-jobs' / job / 'input.json'
                path.parent.mkdir(parents=True)
                path.write_text(json.dumps({'games': [{'id': 'wikidata-Q123', 'name': name}]}))
            review = {'id': 'wikidata-Q123', 'generation': {'jobId': 'job-one'}}
            self.assertEqual(importer.frozen_gameplay_input(review, root / 'reviews.jsonl', {})['name'], 'Original snapshot')
            review['generation']['jobId'] = '../job-two'
            with self.assertRaises(ValueError):
                importer.frozen_gameplay_input(review, root / 'reviews.jsonl', {})
            ledger = root / 'reviews.jsonl'
            ledger.write_text(json.dumps({'id': 'wikidata-Q123', 'status': 'needs_research'}) + '\n' + json.dumps({'id': 'wikidata-Q123', 'status': 'ready'}) + '\n')
            self.assertEqual(importer.read_jsonl_by_id(ledger, revisions=True)['wikidata-Q123']['status'], 'ready')
            with self.assertRaises(ValueError):
                importer.read_jsonl_by_id(ledger)

    def test_new_uncited_sources_do_not_invalidate_unchanged_review_proof(self):
        source = {'url': 'https://en.wikipedia.org/wiki/Exact_Product', 'field': 'Gameplay',
                  'kind': 'wikipedia-gameplay', 'text': 'The player wins races.'}
        frozen = {'id': 'wikidata-Q123', 'name': 'Exact Product', 'year': 2005, 'wikidataId': 'Q123',
                  'sourceDescriptionSha256': 'a' * 64, 'fieldSnapshot': {'name': 'Exact Product'}, 'sources': [source]}
        current = copy.deepcopy(frozen)
        current['sources'].append({'url': source['url'], 'field': 'Plot', 'kind': 'wikipedia-plot',
                                   'text': 'The hero rescues a friend.', 'objectiveOnly': True})
        proof = {'sourceUrl': source['url'], 'sourceField': 'Gameplay', 'sourceKind': 'wikipedia-gameplay',
                 'sourceTextSha256': hashlib.sha256(source['text'].encode()).hexdigest()}
        review = {'objectiveEvidence': proof, 'tagEvidence': [proof]}
        self.assertEqual(importer.review_snapshot_differences(frozen, current, review), [])
        current['sources'][0]['text'] = 'Changed scope.'
        self.assertIn('cited-source-scope:Gameplay', importer.review_snapshot_differences(frozen, current, review))
        current = copy.deepcopy(frozen); current['sources'][0]['objectiveOnly'] = True
        self.assertIn('cited-source-scope:Gameplay', importer.review_snapshot_differences(frozen, current, review))
        current = copy.deepcopy(frozen); current['fieldSnapshot']['name'] = 'Other Product'
        self.assertIn('fieldSnapshot', importer.review_snapshot_differences(frozen, current, review))

    def test_taxonomy_mapping_does_not_invent_style_or_mode_tags(self):
        product, hold = importer.new_product_source(wiki(), 'Q123')
        self.assertIsNone(hold)
        product['box']['genre'] = '[[Kart racing game|Kart racing]]'
        game = {'tags': ['Racing', 'Driving', 'Colorful', 'Multiplayer'], 'genres': ['Racing'], 'source': {},
                'identityReview': {'sourceUrl': wiki()['sourceUrl'], 'revisionId': 1234}}
        quality = {'tagEvidence': [{'tag': 'Vehicular Combat'}], 'modes': [{'tag': 'Singleplayer'}],
                   'associatedFields': {'genre': {'values': ['Kart racing']}}}
        importer.finalize_new_tags(game, quality, product)
        self.assertIn('Vehicular Combat', game['tags'])
        self.assertIn('Singleplayer', game['tags'])
        self.assertNotIn('Colorful', game['tags'])
        self.assertNotIn('Multiplayer', game['tags'])
        self.assertIn('Colorful', game['source']['originalMappedTags'])
        self.assertEqual(game['categories'], ['Single-player'])

    def test_platform_fighter_leaf_and_proven_core_precede_secondary_features(self):
        self.assertEqual(importer.source_genres('Platform Fighter')[1], ['Platform Fighter', 'Fighting', 'Platformer'])
        self.assertNotIn('Platform Fighter', importer.source_genres('Fighting')[1])
        self.assertNotIn('Platformer', importer.source_genres('Fighting')[1])
        product, hold = importer.new_product_source(wiki(), 'Q123')
        self.assertIsNone(hold)
        game = {'tags': ['Character Customization'], 'genres': ['Fighting'], 'source': {},
                'identityReview': {'sourceUrl': wiki()['sourceUrl'], 'revisionId': 1234}}
        quality = {'tagEvidence': [{'tag': 'Character Customization'}] +
                   [{'tag': tag, 'sourceClassification': 'Platform Fighter'} for tag in ['Platform Fighter', 'Platformer', 'Fighting']],
                   'modes': [{'tag': 'Multiplayer'}], 'associatedFields': {'genre': {'values': ['Platform Fighter']}}}
        importer.finalize_new_tags(game, quality, product)
        self.assertEqual(game['tags'], ['Platform Fighter', 'Platformer', 'Fighting', 'Character Customization', 'Multiplayer'])
        self.assertEqual(game['genres'], ['Platform Fighter'])

    def test_hidden_genre_link_targets_and_unestablished_franchise_are_not_display_proof(self):
        product, hold = importer.new_product_source(wiki(), 'Q123')
        self.assertIsNone(hold)
        product['box']['genre'] = '[[Sports video game|Baseball simulation]]'
        game = {'tags': ['Sports'], 'genres': ['Sports'], 'source': {}, 'franchise': 'Unverified series',
                'identityReview': {'sourceUrl': wiki()['sourceUrl'], 'revisionId': 1234}}
        quality = {'tagEvidence': [{'tag': 'Baseball'}], 'modes': [{'tag': 'Singleplayer'}],
                   'associatedFields': {'genre': {'values': ['Baseball simulation']},
                                        'franchise': {'status': 'not-established', 'values': []},
                                        'developer': {'status': 'established', 'values': ['Exact studio']}}}
        importer.finalize_new_tags(game, quality, product)
        importer.apply_established_fields(game, quality)
        self.assertEqual(game['tags'], ['Baseball', 'Singleplayer'])
        self.assertEqual(game['genres'], ['Baseball simulation'])
        self.assertIsNone(game['franchise'])
        self.assertEqual(game['developer'], 'Exact studio')
        self.assertEqual(game['source']['originalAssociatedFields']['franchise'], 'Unverified series')

    def test_published_refresh_fails_closed_without_original_source_baseline(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / 'console-expansion-3.json'
            game = {'id': 'wikidata-Q123', 'externalIds': {'wikidata': 'Q123'}, 'identityReview': {'revisionId': 1234}}
            output.write_text(json.dumps({'entries': [{'game': game}]}))
            with self.assertRaises(ValueError):
                importer.validate_production_refresh(output, [game], root)
            with self.assertRaises(ValueError):
                importer.validate_production_refresh(output, [], root)
            source = root / 'wikipedia/Q123.json'
            source.parent.mkdir()
            source.write_text(json.dumps(wiki()))
            importer.validate_production_refresh(output, [], root)
            changed = wiki(); changed['revisionWikitext'] += 'Changed source'
            source.write_text(json.dumps(changed))
            with self.assertRaises(ValueError):
                importer.validate_production_refresh(output, [], root)

    def test_missing_p400_needs_positive_source_hardware_and_never_overrules_a_pc_claim(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'wikipedia').mkdir()
            entity = {'id': 'Q123', 'lastrevid': 99, 'labels': {'en': {'value': 'Exact Product'}},
                      'descriptions': {'en': {'value': '2005 video game'}}, 'claims': {},
                      'sitelinks': {'enwiki': {'title': 'Exact Product'}}}
            quality = {'tagEvidence': [{'tag': 'Racing'}], 'modes': [{'tag': 'Singleplayer'}],
                       'associatedFields': {field: {'status': 'established', 'values': [value]} for field, value in
                                            [('developer', 'Test Studio'), ('publisher', 'Test Publisher'), ('genre', 'Racing')]},
                       'quality': {'readyForAuthoring': True, 'holds': []}, 'reviewedGameplay': {'status': 'ready'}}
            for raw_platform, structured_pc, reviewed, expected in [('[[Xbox]]', False, True, 1),
                         ('[[Windows]]', False, True, 0), ('[[Xbox]]', True, True, 0), ('[[Xbox]]', False, False, 0)]:
                source = wiki(raw_platform)
                text = ('Exact Product is a 2005 racing video game. The player races around courses, avoids obstacles and competes to finish first. '
                        'Each course has several routes and hazards. Players steer vehicles, choose their route and try to reach the finish line before the other racers.')
                source.update({'sourceText': text, 'sourceTextSha256': hashlib.sha256(text.encode()).hexdigest(),
                               'fullArticleText': text, 'fullArticleTextSha256': hashlib.sha256(text.encode()).hexdigest(),
                               'platformEvidenceChecked': True, 'platformEvidenceRevisionId': 1234,
                               'platformEvidence': {'found': True, 'raw': raw_platform, 'plainText': raw_platform, 'pcOrMobileIndicators': []},
                               'artwork': {'cover': 'https://upload.wikimedia.org/fixture.jpg', 'fileUrl': 'https://en.wikipedia.org/wiki/File:Fixture.jpg'}})
                (root / 'wikipedia/Q123.json').write_text(json.dumps(source))
                record = copy.deepcopy(entity)
                assessment = copy.deepcopy(quality)
                if not reviewed:
                    assessment.pop('reviewedGameplay')
                if structured_pc:
                    record['claims']['P400'] = [{'mainsnak': {'datavalue': {'value': {'id': 'QWindows'}}}}]
                with mock.patch.object(importer, 'load_entities', return_value={'Q123': record}), \
                     mock.patch.object(importer, 'load_labels', return_value={'QWindows': {'labels': {'en': {'value': 'Windows'}}}}), \
                     mock.patch.object(importer, 'load_discovery', return_value=([], [])), \
                     mock.patch.object(importer, 'steam_reference', return_value=({}, {}, {'sourceUrl': 'https://store.steampowered.com/', 'definition': 'Test reference'})), \
                     mock.patch('console_metadata_quality.assess_game', return_value=assessment):
                    result = importer.select(root, [], root / 'candidate.json', complete_metadata=True)
                self.assertEqual(len(result['entries']), expected)
                if not reviewed:
                    candidates = json.loads((root / 'quality-candidates.json').read_text())['entries']
                    self.assertEqual(len(candidates), 1, 'Useful automatic facts remain available for source review')
                    self.assertIn('structured-gameplay-review-required', candidates[0]['game']['metadataQuality']['quality']['holds'])

    def test_source_plan_reuses_cached_identity_failure_instead_of_refetching_a_series(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            requests = root / 'wikipedia/requests'
            requests.mkdir(parents=True)
            page = {'title': 'Unrelated Series', 'pageprops': {'wikibase_item': 'Q999'}, 'lastrevid': 200}
            response = {'query': {'redirects': [{'from': 'Exact Product', 'to': 'Unrelated Series'}], 'pages': {'1': page}}}
            cached = requests / 'revision-art-platforms-v1-example.json'
            cached.write_text(json.dumps(response))
            entity = {'labels': {'en': {'value': 'Exact Product'}}, 'claims': {}, 'sitelinks': {'enwiki': {'title': 'Exact Product'}}}
            discovery = [{'game': {'value': 'https://www.wikidata.org/entity/Q123'}}]
            with mock.patch.object(importer, 'load_entities', return_value={'Q123': entity}), \
                 mock.patch.object(importer, 'load_labels', return_value={}), \
                 mock.patch.object(importer, 'load_discovery', return_value=(discovery, [])):
                self.assertEqual(importer.prepare_source_acquisition(root, [], root / 'pending.json'), [])
                holds = json.loads((root / 'source-identity-holds.json').read_text())['entries']
                self.assertEqual(holds[0]['wikidataId'], 'Q123')
                self.assertEqual(holds[0]['returnedWikidataId'], 'Q999')
                self.assertEqual(holds[0]['responseSha256'], hashlib.sha256(cached.read_bytes()).hexdigest())
                page['pageprops']['wikibase_item'] = 'Q123'
                cached.write_text(json.dumps(response))
                pending = importer.prepare_source_acquisition(root, [], root / 'pending.json')
                self.assertEqual(pending[0]['externalIds']['wikidata'], 'Q123')

    def test_entity_cache_chooses_newest_revision_without_unioning_stale_claims(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'entities').mkdir()
            newest = {'id': 'Q123', 'lastrevid': 200, 'claims': {'P400': []}}
            stale = {'id': 'Q123', 'lastrevid': 100, 'claims': {'P400': [{'stale': True}]}}
            (root / 'entities/a.json').write_text(json.dumps({'entities': {'Q123': newest}}))
            (root / 'entities/z.json').write_text(json.dumps({'entities': {'Q123': stale}}))
            self.assertEqual(importer.load_entities(root)['Q123'], newest)


if __name__ == '__main__':
    unittest.main()
