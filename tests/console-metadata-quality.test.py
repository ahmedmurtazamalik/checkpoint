#!/usr/bin/env python3
"""Meaningful product/source boundaries for new console metadata quality."""
import copy
import datetime as dt
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("console_metadata_quality_test", ROOT / "scripts/console_metadata_quality.py")
QUALITY = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = QUALITY
SPEC.loader.exec_module(QUALITY)


def game():
    return {"id": "wikidata-Q123", "name": "Example", "year": 2000, "description": "Original source prose.",
            "discoveryDescription": "AUTHORED SUMMARY MUST NOT BECOME EVIDENCE", "genres": ["Action"], "tags": ["Action"],
            "platforms": ["Nintendo DS"], "externalIds": {"wikidata": "Q123"}}


def cache(directory, *, modes="Single-player", prose="The goal is to rescue the lost animals. Players collect keys to open locked pens.", title="Example"):
    raw = ("{{Infobox video game|title=" + title + "|released=2000|platforms=[[Nintendo DS]]|developer=[[Studio]]|publisher={{ubl|[[Publisher]]}}|genre=[[Platform game]]|modes=" + modes + "}}\n"
           "'''Example''' is a platform game.\n== Gameplay ==\n" + prose)
    data = {"wikidataId": "Q123", "sourceUrl": "https://en.wikipedia.org/wiki/Example", "pageId": 123,
            "lastRevisionId": 456, "revisionWikitext": raw, "revisionWikitextSha256": QUALITY.digest(raw)}
    (Path(directory) / "Q123.json").write_text(json.dumps(data))


class ConsoleMetadataQualityTests(unittest.TestCase):
    def test_rodea_requires_original_wii_and_paired_adaptation_proofs(self):
        import console_gameplay_variants as variants
        import console_rodea_variants as rodea

        profile = {'id': rodea.GAME_ID, 'name': rodea.TITLE, 'year': 2015, 'platforms': list(rodea.EDITIONS)}
        wii = {'url': rodea.WII_NOTICE, 'kind': 'supplemental-official-product', 'platformScope': ['Wii'],
               'sourceSha256': '0' * 64, 'manifestEntrySha256': '1' * 64, 'text': '\n'.join(rodea.WII[1])}
        updated = {**wii, 'url': rodea.INTERVIEW, 'kind': 'supplemental-published-review',
                   'platformScope': rodea.UPDATED_DEVICES, 'text': '\n'.join(rodea.UPDATED[1])}
        self.assertEqual(len(variants.verified_variants(profile, [wii, updated])), 3)
        self.assertIsNone(variants.verified_variants(profile, [updated]))
        self.assertIsNone(variants.verified_variants(profile, [wii, {**updated, 'platformScope': ['Wii U']}]))
        self.assertTrue(variants.scoped_objective(
            rodea.GAME_ID, 'Fly with the Wii Remote to defend Garuda on Wii. Explore and upgrade Rodea on Wii U and Nintendo 3DS.'))
        self.assertFalse(variants.scoped_objective(
            rodea.GAME_ID, 'Defend Garuda on Wii U and Nintendo 3DS using the remote to explore the world.'))

    def test_transformers_prime_variants_require_separate_ds_evidence(self):
        import console_gameplay_variants as variants
        import console_transformers_prime_sources as sources

        profile = {'id': sources.GAME_ID, 'name': sources.TITLE, 'year': 2012,
                   'platforms': ['Wii', 'Nintendo DS', 'Nintendo 3DS', 'Wii U']}
        approvals = []
        for platform, scope in [('Wii', sources.NOW_PRODUCTION_EDITIONS), ('Nintendo DS', ['Nintendo DS'])]:
            url, _, excerpts = sources.EDITIONS[platform]
            approvals.append({'url': url, 'kind': 'supplemental-published-review', 'platformScope': scope,
                              'sourceSha256': '0' * 64, 'manifestEntrySha256': '1' * 64,
                              'text': '\n'.join(excerpts)})
        self.assertEqual(len(variants.verified_variants(profile, approvals)), 4)
        self.assertIsNone(variants.verified_variants(profile, approvals[:1]))
        overstated = {**approvals[0], 'platformScope': profile['platforms']}
        self.assertIsNone(variants.verified_variants(profile, [overstated, approvals[1]]))
        objective = ('On Wii, Nintendo 3DS and Wii U, take on Megatron in driving and brawling missions. '
                     'On Nintendo DS, fight enemy robots in robot and vehicle form.')
        self.assertTrue(variants.scoped_objective(sources.GAME_ID, objective))
        self.assertFalse(variants.scoped_objective(sources.GAME_ID, objective.replace('On Nintendo DS', 'Also')))

    def test_transformers_prime_publisher_alias_is_exact_to_its_launch_release(self):
        import console_transformers_prime_sources as sources

        body = '\n'.join((
            f"Activision Publishing's {sources.ACTIVISION_TITLE} - Available Now",
            'October 30, 2012 at 8:30 AM EDT',
            "for Nintendo's Wii system, Nintendo 3DS and Wii U, and by Altron Corporation for Nintendo DS",
            'For more information and exclusive updates, fans can visit www.TransformersPrimeTheGame.com.',
            'SOURCE Activision Publishing, Inc.',
        ))
        check = QUALITY.own_review_brand_title
        self.assertTrue(check(sources.TITLE, sources.ACTIVISION_TITLE, sources.ACTIVISION_RELEASE, body))
        self.assertFalse(check(sources.TITLE, sources.ACTIVISION_TITLE, sources.ACTIVISION_RELEASE, body.replace('Altron', 'NowPro')))
        self.assertFalse(check(sources.TITLE, sources.ACTIVISION_TITLE, 'https://example.com/transformers-prime', body))

    def test_yellow_avenger_multiplayer_is_limited_to_the_psp_issuer_release(self):
        import console_gameplay_variants as variants

        game = {'id': variants.YELLOW_AVENGER, 'name': 'SpongeBob SquarePants: The Yellow Avenger',
                'year': 2005, 'platforms': ['Nintendo DS', 'PSP']}
        keys = ('sourceSha256', 'sectionSha256', 'supplementalSourceId', 'sourceAcquisitionId',
                'manifestEntrySha256', 'reviewedScopeBasis', 'sourceArtifactKind', 'sourceLicense')
        source = {**dict.fromkeys(keys, 'fixture'), 'kind': 'supplemental-official-product', 'objectiveOnly': False,
                  'url': variants.YELLOW_AVENGER_PSP_RELEASE, 'platformScope': ['PSP'], 'field': 'Supplemental gameplay',
                  'text': variants.YELLOW_AVENGER_PSP_MODE_QUOTE}
        proof = variants.yellow_avenger_multiplayer(game, [source])
        self.assertEqual(proof['modePlatformScope'], ['PSP'])
        self.assertIsNone(variants.yellow_avenger_multiplayer(game, [{**source, 'platformScope': game['platforms']}]))
        self.assertIsNone(variants.yellow_avenger_multiplayer(game, [{**source, 'text': 'No player count'}]))

    def test_flying_dutchman_variant_needs_all_original_products_and_scoped_objective(self):
        import console_gameplay_variants as variants

        record_id = variants.SPONGEBOB_DUTCHMAN
        title, year, proof_map, _ = variants.PROFILES[record_id]
        record = {'id': record_id, 'name': title, 'year': year, 'platforms': list(proof_map)}
        sources = [{'url': url, 'kind': 'supplemental-official-product', 'platformScope': [platform],
                    'sourceSha256': '0' * 64, 'manifestEntrySha256': '1' * 64, 'text': '\n'.join(excerpts)}
                   for platform, (url, _, excerpts) in proof_map.items()]
        self.assertEqual(len(variants.verified_variants(record, sources)), 3)
        self.assertIsNone(variants.verified_variants(record, sources[:-1]))
        wrong = {**sources[-1], 'text': sources[-1]['text'].replace('Float Bubbles', 'Jumping')}
        self.assertIsNone(variants.verified_variants(record, [*sources[:-1], wrong]))
        objective = ('On PlayStation 2 and GameCube, complete challenges to find lost treasure and lift the curse. '
                     'Use bubbles to find keys to the treasure on Game Boy Advance.')
        self.assertTrue(variants.scoped_objective(record_id, objective))
        self.assertFalse(variants.scoped_objective(record_id, 'Find the lost treasure and lift the curse.'))

    def test_original_licensed_variants_require_each_issued_edition(self):
        import console_gameplay_variants as variants
        import console_licensed_original_variants as originals

        handhelds = {
            originals.TRUTH_OR_SQUARE: 'Nintendo DS',
            originals.VAN_HELSING: 'Game Boy Advance',
            originals.BLADE: 'Game Boy Color',
            originals.WOLVERINE: 'SNES',
            originals.JET_FUSION: 'Game Boy Advance',
            originals.ROBOCOP: 'Game Gear',
        }
        for identity, handheld in handhelds.items():
            name, year, hardware, objective = originals.PROFILES[identity]
            with self.subTest(name=name):
                game = {'id': identity, 'name': name, 'year': year, 'platforms': list(hardware)}
                sources = {}
                for device, (url, _, excerpts) in hardware.items():
                    kind, scope = originals.source_scope(identity, device)
                    sources[url] = {'url': url, 'kind': kind, 'platformScope': scope,
                                    'sourceSha256': '0' * 64, 'manifestEntrySha256': '1' * 64,
                                    'supplementalSourceId': originals.VAN_HOME_SOURCE_ID,
                                    'text': '\n'.join(excerpts)}
                proof = variants.verified_variants(game, list(sources.values()))
                self.assertEqual(list(hardware), [item['platform'] for item in proof])
                sources[hardware[handheld][0]]['platformScope'] = game['platforms']
                self.assertIsNone(variants.verified_variants(game, list(sources.values())))
                self.assertTrue(variants.scoped_objective(identity, objective))
                self.assertFalse(variants.scoped_objective(identity, objective.replace(handheld, 'handheld')))

    def test_robocop_abbreviated_title_is_bound_to_the_original_manual_and_hardware(self):
        import console_licensed_original_variants as originals

        game = {'id': originals.ROBOCOP, 'name': originals.ROBOCOP_TITLE, 'year': 1993}
        platform, digest = originals.ROBOCOP_ABBREVIATED_MANUALS[originals.ROBOCOP_GB_MANUAL]
        entry = {'kind': 'official-manual', 'extractionVersion': 'pdf-ocr-v1',
                 'sourceUrl': originals.ROBOCOP_GB_MANUAL, 'rawSha256': digest}
        identity = {'platforms': [platform], 'observedTitleAlias': 'RoboCop™ vs. The Terminator™'}
        self.assertTrue(originals.robocop_manual_title(game, entry, identity))
        self.assertFalse(originals.robocop_manual_title(game, {**entry, 'rawSha256': '0' * 64}, identity))
        self.assertFalse(originals.robocop_manual_title(game, entry, {**identity, 'platforms': ['Game Boy Color']}))

    def test_wrestlemania_release_title_keeps_the_exact_nintendo_64_booklet(self):
        import console_licensed_print_variants as releases
        import console_gameplay_variants as variants

        game = {'id': releases.WWF, 'name': releases.WWF_TITLE, 'year': 1999}
        manual = {'sourceUrl': releases.WWF_N64, 'extractionVersion': 'pdf-ocr-v1',
                  'rawSha256': 'db609d47dbb972f1a740dc892e4a3b2be623076f27cbc27a862baba5acc11ce6'}
        identity = {'observedTitleAlias': 'WRESTLEMANIA® 2000', 'titleQuote': 'WRESTLEMANIA® 2000',
                    'titlePageNumber': 3, 'platforms': ['Nintendo 64']}
        self.assertTrue(releases.wrestlemania_n64_manual_title(game, manual, identity))
        self.assertFalse(releases.wrestlemania_n64_manual_title(game, {**manual, 'sourceUrl': releases.WWF_GBC}, identity))
        self.assertFalse(releases.wrestlemania_n64_manual_title(game, manual, {**identity, 'titlePageNumber': 23}))
        self.assertTrue(variants.scoped_objective(releases.WWF,
            'Win belts on Nintendo 64 and grapple through Championship mode on Game Boy and Game Boy Color.'))
        self.assertFalse(variants.scoped_objective(releases.WWF,
            'Win belts on Nintendo 64 and grapple through Championship mode on Game Boy Color.'))

    def test_terminator_multiplayer_claim_binds_only_to_the_gba_review(self):
        import console_licensed_print_variants as releases

        game = {'id': releases.TERMINATOR, 'name': 'Terminator 3: Rise of the Machines', 'year': 2003,
                'platforms': ['PlayStation 2', 'Xbox', 'Game Boy Advance']}
        source = dict.fromkeys(('sourceSha256', 'sectionSha256', 'supplementalSourceId', 'sourceAcquisitionId',
                               'manifestEntrySha256', 'reviewedScopeBasis', 'sourceArtifactKind', 'sourceLicense'), 'fixture')
        source.update(kind='supplemental-published-review', url=releases.TERMINATOR_GBA, objectiveOnly=False,
                      platformScope=['Game Boy Advance'], field='Game Boy Advance game review',
                      text=releases.TERMINATOR_GBA_MODE_QUOTE + '. There is also a capture-the-flag mode for up to four players.')
        proof = releases.terminator_gba_multiplayer(game, [source])
        self.assertEqual(proof['modePlatformScope'], ['Game Boy Advance'])
        self.assertIsNone(releases.terminator_gba_multiplayer(game, [{**source, 'platformScope': ['Xbox']}]))
        self.assertIsNone(releases.terminator_gba_multiplayer(game, [{**source, 'objectiveOnly': True}]))

    def test_aragorn_launch_coop_excludes_the_overhead_editions(self):
        import console_licensed_print_variants as releases

        game = {'id': releases.ARAGORN, 'name': releases.ARAGORN_TITLE, 'year': 2010,
                'platforms': ['Wii', 'Nintendo DS', 'PlayStation 2', 'PlayStation 3', 'PSP']}
        source = dict.fromkeys(('sourceSha256', 'sectionSha256', 'supplementalSourceId', 'sourceAcquisitionId',
                               'manifestEntrySha256', 'reviewedScopeBasis', 'sourceArtifactKind', 'sourceLicense'), 'fixture')
        source.update(kind='supplemental-official-product', url=releases.ARAGORN_LAUNCH, objectiveOnly=False,
                      platformScope=releases.ARAGORN_HOME, field='September 2010 publisher launch notice',
                      text=releases.ARAGORN_MODE_QUOTE)
        proof = releases.aragorn_multiplayer(game, [source])
        self.assertEqual(proof['modePlatformScope'], ['Wii', 'PlayStation 3'])
        self.assertIsNone(releases.aragorn_multiplayer(game, [{**source, 'platformScope': game['platforms']}]))
        self.assertIsNone(releases.aragorn_multiplayer(game, [{**source, 'url': releases.ARAGORN_REVIEW}]))
        self.assertFalse(releases.aragorn_launch_title(game['name'], releases.ARAGORN_LAUNCH, source['text']))

    def test_dragon_master_system_playthrough_requires_named_co_players_and_exact_recording(self):
        import console_licensed_print_variants as releases

        game = {'id': releases.DRAGON, 'name': releases.DRAGON_TITLE, 'year': 1994}
        details = {'title': releases.DRAGON_PLAYTHROUGH_TITLE, 'videoId': 'gG0glCznmrg', 'author': 'arronmunroe',
                   'shortDescription': ("I'm player 1 and Mark is player 2.\nThe Steamer Section Three\n"
                                        'The Icehouse Section Three\nVictoria Harbour Section Three\n'
                                        'The Graveyard Section Three\nEnding')}

        def raw(fields):
            return (f'<script>var ytInitialPlayerResponse = {json.dumps({"videoDetails": fields})};</script>').encode()

        result = releases.dragon_master_playthrough(raw(details), game, releases.DRAGON_PLAYTHROUGH)
        self.assertIn(releases.DRAGON_MODES[-1][3], result['text'])
        with self.assertRaises(ValueError):
            releases.dragon_master_playthrough(raw({**details, 'videoId': 'different'}), game, releases.DRAGON_PLAYTHROUGH)
        with self.assertRaises(ValueError):
            releases.dragon_master_playthrough(raw({**details, 'shortDescription': 'Solo play'}), game, releases.DRAGON_PLAYTHROUGH)
        with self.assertRaises(ValueError):
            releases.dragon_master_playthrough(raw(details), {**game, 'id': 'wikidata-Q1111'}, releases.DRAGON_PLAYTHROUGH)

    def test_moonwalker_original_modes_do_not_cross_the_console_or_arcade_releases(self):
        import console_moonwalker_home as moonwalker

        game = {'id': moonwalker.GAME_ID, 'name': moonwalker.TITLE, 'year': moonwalker.YEAR,
                'platforms': moonwalker.PLATFORMS}
        fixture = dict.fromkeys(('sourceSha256', 'sectionSha256', 'supplementalSourceId', 'sourceAcquisitionId',
                                 'manifestEntrySha256', 'reviewedScopeBasis', 'sourceArtifactKind', 'sourceLicense'), 'fixture')
        fixture.update(kind='supplemental-official-manual', objectiveOnly=False, field='Console instruction booklet')
        genesis = {**fixture, 'url': moonwalker.GENESIS_MANUAL, 'platformScope': ['Sega Genesis'],
                   'text': moonwalker.GENESIS_MODE_QUOTE}
        master_system = {**fixture, 'url': moonwalker.MASTER_SYSTEM_MANUAL, 'platformScope': ['Sega Master System'],
                         'text': moonwalker.MASTER_SYSTEM_SOLO_QUOTE}
        claim = moonwalker.scoped_multiplayer(game, [genesis, master_system])
        self.assertEqual(claim['modePlatformScope'], ['Sega Genesis'])
        self.assertIsNone(moonwalker.scoped_multiplayer(game, [genesis]))
        self.assertIsNone(moonwalker.scoped_multiplayer(game, [genesis, {**master_system, 'platformScope': ['Arcade']}]))

    def test_licensed_booklets_bind_each_original_playable_scope(self):
        import console_gameplay_variants as variants
        import console_licensed_print_variants as releases

        for identity, handheld in ((releases.PINOCCHIO, 'Game Boy'),
                                   (releases.CYBERTIGER, 'Game Boy Color'),
                                   (releases.BEAST_WARS, 'Nintendo 64'),
                                   (releases.FOREMAN, 'Game Gear'),
                                   (releases.ROCKY_BULLWINKLE, 'Game Boy'),
                                   (releases.ASTERIX, 'Game Boy'),
                                   (releases.GOAL, 'Game Boy')):
            with self.subTest(game_id=identity):
                name, year, devices, objective = releases.PROFILES[identity]
                game = {'id': identity, 'name': name, 'year': year, 'platforms': list(devices)}
                sources = []
                for device, (url, _, quotes) in devices.items():
                    kind, scope = releases.source_scope(identity, device)
                    sources.append({'url': url, 'kind': kind, 'platformScope': scope,
                                    'sourceSha256': 'a' * 64, 'manifestEntrySha256': 'b' * 64,
                                    'text': '\n'.join(quotes)})
                self.assertEqual(len(variants.verified_variants(game, sources)), len(devices))
                self.assertTrue(variants.scoped_objective(identity, objective))
                sources[-1]['platformScope'] = list(devices)
                self.assertIsNone(variants.verified_variants(game, sources))
                self.assertFalse(variants.scoped_objective(identity, objective.replace(handheld, 'handheld')))

    def test_mr_nutz_cartridge_hardware_keeps_the_handheld_ports_distinct(self):
        from console_game_boy_packages import (MR_NUTZ, MR_NUTZ_ADVANCE_BOX, MR_NUTZ_ADVANCE_HARDWARE,
                                               PRODUCTS, package_hardware)

        monochrome = PRODUCTS[MR_NUTZ]
        self.assertTrue(package_hardware(monochrome.hardware, 'Game Boy', monochrome.title, monochrome.url))
        self.assertTrue(package_hardware(MR_NUTZ_ADVANCE_HARDWARE, 'Game Boy Advance', monochrome.title,
                                         MR_NUTZ_ADVANCE_BOX))
        self.assertFalse(package_hardware(MR_NUTZ_ADVANCE_HARDWARE, 'Game Boy', monochrome.title,
                                          MR_NUTZ_ADVANCE_BOX))
        self.assertFalse(package_hardware(monochrome.hardware, 'Game Boy Advance', monochrome.title,
                                          MR_NUTZ_ADVANCE_BOX))

    def test_beckham_company_credits_bind_the_original_fields_and_roles(self):
        import console_beckham_soccer as beckham

        original = {'id': beckham.GAME_ID, 'name': beckham.TITLE, 'year': 2001, 'platforms': beckham.HARDWARE}
        article = {'lastRevisionId': 123, 'revisionWikitextSha256': 'a' * 64}
        for field, (kind, raw, parsed, companies) in beckham.FIELDS.items():
            evidence = {'kind': kind, 'field': field, 'metadataOnly': True, 'sourceUrl': beckham.PRESS,
                        'sourceRevision': 123, 'sourceSha256': 'a' * 64, 'fieldSha256': QUALITY.digest(raw),
                        'sourceValues': parsed, 'companies': companies, 'basis': 'Original regional retail evidence.',
                        'productionDocuments': {}}
            maintained = {'value': ', '.join(companies), 'evidence': [evidence]}
            with self.subTest(field=field), patch.object(beckham, 'credit_sources', return_value=True):
                self.assertEqual(beckham.company_scope(original, article, field, raw, parsed, maintained, root=ROOT),
                                 (companies, [evidence]))
                self.assertIsNone(beckham.company_scope(original, article, field, raw+' ', parsed, maintained, root=ROOT))
                evidence['field'] = 'publisher' if field == 'developer' else 'developer'
                self.assertIsNone(beckham.company_scope(original, article, field, raw, parsed, maintained, root=ROOT))

    def test_foreman_genesis_quadruple_crown_has_its_own_objective(self):
        import console_gameplay_variants as variants
        import console_licensed_print_variants as releases

        objective = releases.PROFILES[releases.FOREMAN][3]
        self.assertTrue(variants.scoped_objective(releases.FOREMAN, objective))
        self.assertFalse(variants.scoped_objective(releases.FOREMAN, objective.replace('four belts', 'three belts')))

    def test_mystic_heroes_distinguishes_linked_rpg_and_sold_home_download(self):
        import console_mystic_heroes_scope as mystic
        import console_primary_release_artifact as artifact

        records = {
            'gameCube': {'text': '2002.3.29\nバトル封神\nコーエー\nアクション'},
            'gameBoyAdvance': {'text': '2002.3.29\nマジカル封神\nコーエー\nふしぎＲＰＧ'},
            'playStation2': {'text': 'PlayStation 2\n発売中\n入手出来る宝貝の数は約70種類！',
                             'raw': b'alt="' + '超・バトル封神'.encode('euc_jp') + b'"'},
            'linkRelationship': {'title': 'PS2「超・バトル封神」', 'text': mystic.LINK_QUOTE},
        }
        self.assertTrue(mystic.issued_scope(records))
        self.assertFalse(mystic.issued_scope({**records, 'gameBoyAdvance': records['gameCube']}))
        self.assertFalse(mystic.issued_scope({**records, 'linkRelationship': {
            **records['linkRelationship'], 'text': 'ゲームボーイアドバンス'}}))
        target = {'id': mystic.GAME_ID, 'name': mystic.TITLE, 'year': mystic.YEAR}
        listing = {'text': 'September 10, 2013\nPS2 Classics\n' + mystic.PS3_HEADING,
                   'headings': ['PS2 Classics', mystic.PS3_HEADING]}
        proof = artifact.release_claim(listing, mystic.PS3_STORE, target, mystic.PS3_DATE, QUALITY.digest)
        self.assertEqual(proof['releaseDates'], {'PlayStation 3': '2013-09-10'})
        adjacent = {**listing, 'text': listing['text'].replace('PS2 Classics', 'PS3 Demo')}
        with self.assertRaises(ValueError):
            artifact.release_claim(adjacent, mystic.PS3_STORE, target, mystic.PS3_DATE, QUALITY.digest)

    def test_power_rangers_movie_link_requires_the_exact_game_gear_manual(self):
        import console_licensed_print_variants as releases

        title, year, devices, _ = releases.PROFILES[releases.POWER_RANGERS_MOVIE]
        game = {'id': releases.POWER_RANGERS_MOVIE, 'name': title, 'year': year, 'platforms': list(devices)}
        fixture = dict.fromkeys(('sourceSha256', 'sectionSha256', 'supplementalSourceId', 'sourceAcquisitionId',
                                 'manifestEntrySha256', 'reviewedScopeBasis', 'sourceArtifactKind', 'sourceLicense'), 'fixture')
        fixture.update(kind='supplemental-official-manual', objectiveOnly=False, field='Original hardware manual')
        _, specs = releases.ORIGINAL_MODE_PROOFS[game['id']]
        sources = [{**fixture, 'url': url, 'platformScope': [platform], 'text': quote} for platform, url, quote in specs]
        modes = releases.original_booklet_modes(game, sources)
        self.assertEqual([mode['modePlatformScope'] for mode in modes], [['SNES'], ['Sega Genesis'], ['Game Gear']])
        sources[-1] = {**sources[-1], 'platformScope': ['Game Boy']}
        self.assertIsNone(releases.original_booklet_modes(game, sources))

    def test_accessible_image_labels_are_opt_in_and_exclude_hidden_content(self):
        raw = (b'<head><title>Game Alpha</title></head><h1><img alt="Original Wii Title"></h1>'
               b'<p><img alt="Players follow the displayed moves."></p>'
               b'<div hidden><img alt="Unavailable sequel"></div>')
        original = QUALITY.extract_supplemental_html(raw)
        labelled = QUALITY.extract_supplemental_html(raw, include_image_labels=True)
        self.assertEqual(original['text'], '')
        self.assertEqual(labelled['headings'], ['Original Wii Title'])
        self.assertEqual(labelled['text'], 'Original Wii Title\nPlayers follow the displayed moves.')

    def test_contemporary_genre_card_is_bound_to_exact_title_page_and_field(self):
        import console_contemporary_genre as genre

        raw = b'Frozen publication fixture'
        text = 'FORTRESS\nOFFEA\n•ACCLAIM • ARCADE ADVENTURE\n& Warriors game on the Game Boy'
        artifact_hash = genre.digest(raw)
        relative = Path('.cache/console-expansion-3/supplemental/raw') / (
            genre.digest(genre.RAZE)[:24] + '-' + artifact_hash[:12] + '.pdf')
        game_info = {'name': genre.WIZARDS, 'year': 1990, 'platforms': ['Game Boy']}
        pinned = {'title': genre.WIZARDS, 'lastRevisionId': 456, 'revisionWikitextSha256': 'a' * 64}
        box = {'title': genre.WIZARDS, 'genre': ''}
        proof = {'kind': genre.KIND, 'field': 'genres', 'genres': genre.GENRES, 'metadataOnly': True,
                 'basis': 'The publication labels the exact original game.', 'sourceUrl': genre.RAZE,
                 'sourceKind': genre.KIND, 'sourceRevision': 'Raze February 1991, page 73',
                 'exactProductRevision': 456, 'exactProductSha256': 'a' * 64, 'sourceSha256': artifact_hash,
                 'sectionSha256': genre.digest(text), 'excerpt': 'ARCADE ADVENTURE', 'primaryArtifact': {
                     'sourceUrl': genre.RAZE, 'path': relative.as_posix(), 'page': 73, 'rawSha256': artifact_hash,
                     'textSha256': genre.digest(text), 'extractor': 'pdftotext-printed-page-73-lower-review-v1'}}
        maintained = {'value': genre.GENRES, 'evidence': [proof]}
        with tempfile.TemporaryDirectory() as directory, patch.object(genre, 'raze_page', return_value=text):
            root = Path(directory)
            archive = root / relative
            archive.parent.mkdir(parents=True)
            archive.write_bytes(raw)
            self.assertEqual(genre.supporting_proof(game_info, pinned, box, maintained, root), proof)
            self.assertIsNone(genre.supporting_proof(game_info, pinned, {**box, 'genre': 'Action'}, maintained, root))
            self.assertIsNone(genre.supporting_proof({**game_info, 'platforms': ['NES']}, pinned, box, maintained, root))
            proof['primaryArtifact']['page'] = 72
            self.assertIsNone(genre.supporting_proof(game_info, pinned, box, maintained, root))
            proof['primaryArtifact']['page'] = 73
            archive.write_bytes(b'Changed archived release')
            self.assertIsNone(genre.supporting_proof(game_info, pinned, box, maintained, root))

    def test_primary_company_override_requires_original_official_credit_and_year(self):
        data={'sourceUrl':'https://en.wikipedia.org/wiki/Example','lastRevisionId':456,'revisionWikitextSha256':'a'*64}
        raw='[[Studio]] (SNES)<br>[[Publisher]] (Nintendo DS)';values,error=QUALITY.field_values(raw);self.assertIsNone(error)
        full='Example\nPublisher\nOriginal Publisher\nSystem\nNintendo DS\nRelease date: 2000\n'
        source={'supplementalSourceId':'official','kind':'supplemental-official-product','url':'https://publisher.example/original',
            'sourceSha256':'b'*64,'manifestEntrySha256':'c'*64,'platformScope':['Nintendo DS'],
            'identity':{'extractedFullTextSha256':QUALITY.digest(full)}}
        doc={'entries':[{'sourceId':'official','id':game()['id'],'text':full}]}
        proof={'kind':'primary-product-company-field-review','metadataOnly':True,'sourceUrl':data['sourceUrl'],
            'sourceRevision':456,'sourceSha256':'a'*64,'fieldSha256':QUALITY.digest(raw),'sourceValues':values,
            'companies':['Original Publisher'],'regionalScope':'Europe','scopeBasis':'The original released European manufacturer card corrects the selected credit.',
            'primaryEvidence':{'supplementalSourceId':'official','sourceUrl':source['url'],'sourceSha256':'b'*64,
                'manifestEntrySha256':'c'*64,'sourceTextSha256':QUALITY.digest(full),'platforms':['Nintendo DS'],
                'sourceMetadataLabel':'Publisher','sourceMetadataValue':'Original Publisher','excerpt':'Publisher\nOriginal Publisher',
                'releaseYearQuote':'Release date: 2000'}}
        maintained={'value':'Original Publisher','evidence':[proof]}
        def check(review=maintained,sources=[source],document=doc):
            return QUALITY.primary_company_field_override(game(),data,'publisher',raw,values,review,sources,document)
        self.assertEqual(check()[0],['Original Publisher'])
        for change in ('field','source-values','year','role','region','manifest','hardware'):
            invalid=copy.deepcopy(maintained);p=invalid['evidence'][0]
            if change=='field':p['fieldSha256']='d'*64
            if change=='source-values':p['sourceValues']=[]
            if change=='year':p['primaryEvidence']['releaseYearQuote']='Release date: 2007'
            if change=='role':p['primaryEvidence']['sourceMetadataLabel']='Developer'
            if change=='region':p['regionalScope']=''
            if change=='manifest':p['primaryEvidence']['manifestEntrySha256']='d'*64
            if change=='hardware':p['primaryEvidence']['platforms']=['SNES']
            with self.subTest(change=change):self.assertIsNone(check(invalid))
        self.assertIsNone(check(sources=[{**source,'kind':'supplemental-published-review'}]))
        self.assertIsNone(check(document={'entries':[{**doc['entries'][0],'text':full+'changed'}]}))

    def test_adaptation_identity_sources_are_never_base_gameplay_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            directory=Path(directory);cache(directory)
            original=game();data,box,errors=QUALITY.source_record(original,[directory]);self.assertFalse(errors)
            raw=('<title>Example</title><h1>Example</h1><p>For Nintendo DS</p><p>'+('The player solves puzzles and collects keys in this separately identified adaptation. '*12)+'</p>').encode()
            extracted=QUALITY.extract_supplemental_html(raw)
            artifact=directory/'.cache/console-expansion-3/supplemental/raw/example.html';artifact.parent.mkdir(parents=True);artifact.write_bytes(raw)
            record={'sourceId':'adaptation','id':original['id'],'name':original['name'],'year':original['year'],
                'sourceDescriptionSha256':QUALITY.digest(original['description']),'sourceUrl':'https://review.example/example',
                'finalUrl':'https://review.example/example','title':extracted['title'],'text':extracted['text'],
                'rawFile':str(artifact.relative_to(directory)),'rawSha256':hashlib.sha256(raw).hexdigest(),'textSha256':QUALITY.digest(extracted['text']),
                'extractionVersion':'visible-html-v2','fetchedAt':'2026-11-23T00:00:00Z','kind':'published-review','scope':'metadata-only',
                'origin':'manual-source-review','identity':{'status':'exact-product','canonicalTitle':'Example','titleQuote':'Example',
                    'platforms':['Nintendo DS'],'platformQuote':'For Nintendo DS','basis':'Exact independently identified hardware adaptation for metadata only.',
                    'reviewedAt':'2026-11-23','productScope':'distinct-hardware-adaptation'}}
            document={'version':1,'entries':[record]};manifest={'version':1,'entries':[QUALITY.supplemental_manifest_entry(record)]}
            with patch.object(QUALITY,'ROOT',directory):
                eligible,errors=QUALITY.validated_supplemental_sources(original,data,box,document,manifest)
                self.assertEqual((eligible,errors),([],[]))
                eligible,errors=QUALITY.validated_supplemental_sources(original,data,box,document,manifest,include_metadata_only=True)
                self.assertFalse(errors);self.assertEqual(len(eligible),1)
                self.assertTrue(eligible[0]['metadataOnly']);self.assertTrue(eligible[0]['identity']['metadataOnly'])
                record['identity']['productScope']='base-game';manifest['entries']=[QUALITY.supplemental_manifest_entry(record)]
                self.assertTrue(QUALITY.validated_supplemental_sources(original,data,box,document,manifest,include_metadata_only=True)[1])

    def test_company_scope_requires_complete_partition_and_exact_official_role(self):
        data = {'sourceUrl':'https://en.wikipedia.org/wiki/Example','lastRevisionId':456,'revisionWikitextSha256':'a'*64}
        raw = '[[Studio]] (SNES)<br>[[Remake Studio]] (Nintendo DS)'
        values, error = QUALITY.field_values(raw)
        self.assertIsNone(error)
        scope = {'platforms':['SNES'],'effectivePlatforms':['SNES'],'excludedReleases':[{'name':'Example DS'}]}
        full = 'Example\nDeveloper\nStudio\nSystem\nSNES\n'
        supplemental = [{'supplementalSourceId':'official','kind':'supplemental-official-product',
            'url':'https://publisher.example/original','sourceSha256':'b'*64,'manifestEntrySha256':'c'*64,
            'platformScope':['SNES'],'identity':{'extractedFullTextSha256':QUALITY.digest(full)}}]
        document = {'entries':[{'sourceId':'official','id':game()['id'],'text':full}]}
        proof = {'kind':'original-product-company-scope-review','metadataOnly':True,**data,
            'sourceRevision':456,'sourceSha256':'a'*64,'fieldSha256':QUALITY.digest(raw),
            'originalProductScopeSha256':QUALITY.original_product_scope_fingerprint(scope),'sourceValues':values,
            'retainedValues':[{'sourceValue':'Studio (SNES)','company':'Studio','primaryEvidence':{
                'supplementalSourceId':'official','sourceUrl':supplemental[0]['url'],'sourceSha256':'b'*64,
                'manifestEntrySha256':'c'*64,'sourceTextSha256':QUALITY.digest(full),'platforms':['SNES'],
                'sourceMetadataLabel':'Developer','sourceMetadataValue':'Studio','excerpt':'Developer\nStudio'}}],
            'excludedValues':[{'sourceValue':'Remake Studio (Nintendo DS)','releaseName':'Example DS'}]}
        maintained = {'value':'Studio','evidence':[proof]}
        hardware = {'holds':[],'originalProductScopeReview':scope}
        def check(review=maintained, sources=supplemental, doc=document, hw=hardware):
            return QUALITY.original_product_company_credit(game(),data,'developer',raw,values,review,hw,sources,doc)
        self.assertEqual(check()[0],['Studio'])
        for change in ('field','scope','partition','release','role','source','platform'):
            invalid = copy.deepcopy(maintained)
            p = invalid['evidence'][0]
            if change == 'field':p['fieldSha256'] = 'd'*64
            if change == 'scope':p['originalProductScopeSha256'] = 'd'*64
            if change == 'partition':p['excludedValues'] = []
            if change == 'release':p['excludedValues'][0]['releaseName'] = 'Unreviewed release'
            if change == 'role':p['retainedValues'][0]['primaryEvidence']['sourceMetadataLabel'] = 'Publisher'
            if change == 'source':p['retainedValues'][0]['primaryEvidence']['manifestEntrySha256'] = 'd'*64
            if change == 'platform':p['retainedValues'][0]['primaryEvidence']['platforms'] = ['Nintendo DS']
            with self.subTest(change=change):self.assertIsNone(check(invalid))
        self.assertIsNone(check(sources=[{**supplemental[0],'kind':'wikipedia-infobox'}]))
        self.assertIsNone(check(hw={'holds':['unresolved'],'originalProductScopeReview':scope}))
        self.assertIsNone(check(doc={'entries':[{**document['entries'][0],'text':full+'changed'}]}))

    def test_same_title_adaptations_need_primary_identities_and_explicit_build_comparison(self):
        data = {'sourceUrl':'https://en.wikipedia.org/wiki/Example','lastRevisionId':456,'revisionWikitextSha256':'a'*64}
        quote = 'The PlayStation 2 and Nintendo DS versions are completely different games.'
        sources, records, identities = [], [], []
        for source_id, hardware, developer in [('console',['PlayStation 2'],'Original Studio'),('handheld',['Nintendo DS'],'Handheld Studio')]:
            text = 'Example\nDeveloper\n'+developer+'\nRelease date: 2000\n'+quote
            source = {'supplementalSourceId':source_id,'url':'https://review.example/'+source_id,
                'kind':'supplemental-published-review','sourceSha256':source_id[0]*64,'manifestEntrySha256':'b'*64,
                'text':text,'platformScope':hardware,'identity':{'sourceId':source_id,'extractedFullTextSha256':QUALITY.digest(text),
                    'productScope':'original-product-metadata' if source_id=='console' else 'distinct-hardware-adaptation'}}
            sources.append(source);records.append({'sourceId':source_id,'id':game()['id'],'text':text})
            identities.append({'name':'Example','year':2000,'developer':developer,'platforms':hardware,'identitySources':[{
                'sourceId':source_id,'sourceUrl':source['url'],'rawSha256':source['sourceSha256'],'textSha256':QUALITY.digest(text),
                'manifestEntrySha256':'b'*64,'platforms':hardware,'developerQuote':'Developer\n'+developer,'releaseYearQuote':'Release date: 2000'}]})
        scope = {'platforms':['PlayStation 2'],'originalProductIdentity':identities[0],
            'excludedReleases':[{'name':'Example','platforms':['Nintendo DS'],'relationship':'separate-adaptation','productIdentity':identities[1]}],
            'adaptationRelationship':{'sourceId':'console','sourceUrl':sources[0]['url'],'rawSha256':sources[0]['sourceSha256'],
                'manifestEntrySha256':'b'*64,'excerpt':quote,'originalPlatforms':['PlayStation 2'],'adaptationPlatforms':['Nintendo DS']}}
        def check(value=scope, prepared=sources):
            with patch.object(QUALITY,'validated_supplemental_sources',return_value=(prepared,[])):
                return QUALITY.adaptation_scope_identities(game(),data,{'released':'2000'},value,['PlayStation 2','Nintendo DS'],{'entries':records})
        self.assertEqual(len(check()),2)
        reissued=copy.deepcopy(scope);reissued['platforms'].append('GameCube')
        reissued['originalProductIdentity']['platforms']=['PlayStation 2','GameCube']
        reissued['adaptationRelationship']['originalPlatforms'].append('GameCube')
        self.assertEqual(len(check(reissued)),2)  # originalSources separately proves retained reissues.
        cross_source=copy.deepcopy(sources);cross_source[0]['platformScope']=['Nintendo DS']
        cross_scope=copy.deepcopy(scope);proof=cross_scope['originalProductIdentity']['identitySources'][0]
        proof['hardwareQuote']=quote;proof['metadataIdentityQuote']=records[0]['text']
        self.assertEqual(len(check(cross_scope,cross_source)),2)
        del proof['metadataIdentityQuote']
        self.assertIsNone(check(cross_scope,cross_source))
        for change in ('missing-relationship','same-developer','unproved-year','changed-source','wrong-hardware','unverified-source'):
            invalid = copy.deepcopy(scope)
            if change == 'missing-relationship':invalid['adaptationRelationship']['excerpt'] = 'Different developers made this game.'
            if change == 'same-developer':invalid['excludedReleases'][0]['productIdentity']['developer'] = 'Original Studio'
            if change == 'unproved-year':invalid['originalProductIdentity']['identitySources'][0]['releaseYearQuote'] = ''
            if change == 'changed-source':invalid['originalProductIdentity']['identitySources'][0]['rawSha256'] = 'f'*64
            if change == 'wrong-hardware':invalid['excludedReleases'][0]['productIdentity']['platforms'] = ['SNES']
            if change == 'unverified-source':invalid['excludedReleases'][0]['productIdentity']['identitySources'][0]['sourceId'] = 'unknown'
            with self.subTest(change=change):self.assertIsNone(check(invalid))

    def test_platform_fighter_requires_own_positive_classification_and_binds_parents(self):
        original = game()
        data = {"sourceUrl": "https://en.wikipedia.org/wiki/Example", "lastRevisionId": 456,
                "revisionWikitextSha256": "a" * 64}
        passage = {"text": "Example is a platform fighter for up to eight players.", "section": "Gameplay",
                   "sourceUrl": data["sourceUrl"], "sourceRevision": 456, "sourceSha256": "a" * 64}
        for selected, passages in (({"genre": "[[Platform fighter]]"}, []), ({"genre": "Fighting"}, [passage])):
            proofs = QUALITY.platform_fighter_classification(original, data, selected, passages)
            self.assertEqual([item["tag"] for item in proofs], ["Platform Fighter", "Platformer", "Fighting"])
            self.assertEqual([item["taxonomyRole"] for item in proofs], ["classification", "parent", "parent"])
            self.assertEqual(len({(item["excerpt"], item["sectionSha256"], item["sourceSha256"]) for item in proofs}), 1)
            for item in proofs:
                self.assertEqual(item["sourceClassification"], "Platform Fighter")
                self.assertEqual(item["sourceRevision"], 456)
        for text in ("OtherGame is a platform fighter.", "Example is not a platform fighter.",
                     "Unlike a platform fighter, Example is a puzzle game.",
                     "Example is a platform fighter-style cutscene collection.",
                     "Example is a platform fighter style cutscene.",
                     "Example is a platform fighter in the later remake edition.",
                     "Example is a platform fighter for Wii only.",
                     "Example is a platform fighter for its optional Challenge mode.",
                     "Example is a platform fighter, but only in the sequel.",
                     "Example has a platform fighter mode in its expansion.",
                     "The developers were inspired by platform fighters."):
            with self.subTest(text=text):
                self.assertEqual(QUALITY.platform_fighter_classification(original, data, {"genre": "Fighting"},
                    [{**passage, "text": text}]), [])
        for selected in ("[[Platform fighter|Fighting]]", "2D Fighter", "Platform fighter (remake)", "Platformer"):
            self.assertEqual(QUALITY.platform_fighter_classification(original, data, {"genre": selected}, []), [])
        for scope in ({"section": "Plot"}, {"section": "Gameplay", "objectiveOnly": True},
                      {"section": "Gameplay", "metadataOnly": True}):
            self.assertEqual(QUALITY.platform_fighter_classification(original, data, {"genre": "Fighting"},
                [{**passage, **scope}]), [])

    def test_platform_fighter_core_survives_secondary_structured_review_priority(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory, prose="Example is a platform fighter for four players. The goal is to rescue the lost animals. Players customize their characters.")
            assessment = QUALITY.assess_game(game(), [Path(directory)])
            prepared = QUALITY.prepare_review_input(game(), [Path(directory)])
            narrative = next(source for source in prepared["sources"] if source["field"] == "Gameplay")
            def evidence(excerpt):
                return {"sourceUrl": narrative["url"], "sourceField": narrative["field"], "sourceKind": narrative["kind"],
                        "sourceSha256": narrative["sourceSha256"], "sourceTextSha256": QUALITY.digest(narrative["text"]),
                        "excerpt": excerpt, "excerptVerified": True}
            review = {"id": prepared["id"], "name": prepared["name"], "year": prepared["year"],
                      "sourceDescriptionSha256": prepared["sourceDescriptionSha256"], "status": "ready", "concerns": [],
                      "objective": "Rescue the lost animals.", "objectiveEvidence": evidence("The goal is to rescue the lost animals."),
                      "tagEvidence": [{"tag": "Character Customization", **evidence("Players customize their characters.")}],
                      "generation": {"sourceInputHash": QUALITY.digest(json.dumps(prepared, ensure_ascii=False, sort_keys=True, separators=(",", ":")))}}
            merged = QUALITY.merge_validated_review(assessment, review, prepared)
            self.assertEqual([item["tag"] for item in merged["tagEvidence"]][:4],
                             ["Platform Fighter", "Platformer", "Fighting", "Character Customization"])
            self.assertEqual(merged["associatedFields"]["genre"]["values"][0], "Platform Fighter")
            self.assertEqual(merged["tagEvidence"][:3], assessment["tagEvidence"][:3])

    def test_snapshot_bound_eligibility_hold_preserves_gameplay_facts(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            original = game()
            data, _, _ = QUALITY.source_record(original, [Path(directory)])
            entry = {"id": original["id"], "name": original["name"], "year": original["year"],
                     "sourceDescriptionSha256": QUALITY.digest(original["description"]), "status": "research-required",
                     "reason": "A documented related PC release needs exact core-product scope research.",
                     "sourceUrl": data["sourceUrl"], "sourceRevision": data["lastRevisionId"], "sourceSha256": data["revisionWikitextSha256"],
                     "sources": [{"sourceUrl": "https://publisher.example/related-release", "basis": "The publisher identifies a related release, with equivalence unresolved."}]}
            document = {"version": 1, "entries": [entry]}
            path = Path(directory) / "eligibility.json"
            path.write_text(json.dumps(document))
            with patch.object(QUALITY, "ELIGIBILITY_RESEARCH_REVIEWS", path):
                result = QUALITY.assess_game(original, [Path(directory)])
                self.assertEqual(result["quality"]["holds"], ["console-core-release-eligibility-research-required"])
                self.assertTrue(result["tagEvidence"])
                self.assertTrue(result["objectiveEvidence"])
                self.assertFalse(result["quality"]["readyForAuthoring"])
            frozen = copy.deepcopy(entry)
            for field, value in (("name", "Other Game"), ("year", 2001), ("sourceDescriptionSha256", "a" * 64),
                                 ("sourceSha256", "b" * 64), ("sourceRevision", 999), ("sourceUrl", "https://en.wikipedia.org/wiki/Other")):
                entry.clear();entry.update(copy.deepcopy(frozen));entry[field] = value
                self.assertEqual(QUALITY.eligibility_research_review(original, data, document)["bindingStatus"], "stale-current-source", field)
            for field, value in (("status", "ready"), ("sources", []), ("checkedAt", "2027-01-01")):
                entry.clear();entry.update(copy.deepcopy(frozen));entry[field] = value
                self.assertIsNone(QUALITY.eligibility_research_review(original, data, document), field)

    def test_simple_game_can_pass_without_arbitrary_tag_count(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            original = game()
            snapshot = copy.deepcopy(original)
            result = QUALITY.assess_game(original, [Path(directory)])
            self.assertTrue(result["quality"]["readyForAuthoring"], result["quality"])
            self.assertEqual(result["associatedFields"]["publisher"]["values"], ["Publisher"])
            self.assertEqual(result["associatedFields"]["franchise"]["status"], "not-established")
            self.assertIn("Platformer", result["supportedTags"])
            self.assertEqual(original, snapshot)

    def test_dlc_fiction_and_development_cannot_establish_objectives(self):
        passages = [{"text": "The expansion was released later. Players collect keys.\n\nThe developers must create a platform game.",
                     "section": "Gameplay", "sourceUrl": "https://en.wikipedia.org/wiki/Example", "sourceRevision": 1, "sourceSha256": "a" * 64}]
        objectives, facts = QUALITY.objective_facts(game(), passages)
        self.assertEqual(objectives, [])
        self.assertEqual(facts, [])
        passages[0]["text"] = 'The plot describes a fictional game called "Players collect keys".'
        passages[0]["section"] = "Plot"
        self.assertEqual(QUALITY.objective_facts(game(), passages), ([], []))

    def test_optional_movement_is_a_fact_but_not_the_objective(self):
        passage = {"text": "Players can jump over fences.", "section": "Gameplay", "sourceUrl": "https://en.wikipedia.org/wiki/Example",
                   "sourceRevision": 1, "sourceSha256": "a" * 64}
        objective, actions = QUALITY.objective_facts(game(), [passage])
        self.assertFalse(objective)
        self.assertTrue(actions)

    def test_concrete_controlled_actions_and_task_grammar_without_bare_roles(self):
        passage = {"section": "Gameplay", "sourceUrl": "https://en.wikipedia.org/wiki/Example", "sourceRevision": 1, "sourceSha256": "a" * 64}
        for text in ("The player controls Mario to rescue the princess.",
                     "Players control Mario as he collects 120 stars to restore the island.",
                     "The player controls the Hunter and explores the city, fighting enemies.",
                     "The player controls Kirby in his quest to prevent a priest from reviving an evil force to destroy the universe.",
                     "Players take on the role of a pilot to escape the hostile planet.",
                     "Tower Control tasks players with guiding a mobile tower to the enemy base.",
                     "Players are placed into a team and tasked to defeat enemy hordes.",
                     "The goal being to get as many stars as possible, players take turns.",
                     "The player traverses levels and collects keys to unlock rooms."):
            passage["text"] = text
            self.assertTrue(QUALITY.objective_facts(game(), [passage])[0], text)
        for text in ("The player controls Kratos, a Spartan who serves the gods.",
                     "The player assumes the role of a detective.",
                     "The player controls a character who can jump.",
                     "The player controls one character at a time as they swim through the sphere performing passes, tackles, and attempts to score.",
                     "The player controls a detective who speaks to a villain who plans to destroy the world.",
                     "Players win.",
                     "The king must rescue the princess. Players can jump.",
                     "In the remastered edition, players control Mario to rescue the princess."):
            passage["text"] = text
            self.assertFalse(QUALITY.objective_facts(game(), [passage])[0], text)

    def test_qualified_mode_cannot_fill_a_product_mode_filter(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory, modes="Single-player, multiplayer (Wii only)")
            result = QUALITY.assess_game(game(), [Path(directory)])
            self.assertEqual([item["tag"] for item in result["modes"]], ["Singleplayer"])
            self.assertEqual(result["modeScopeReview"]["status"], "unqualified-first-mode-list-item")
            data, box, _ = QUALITY.source_record(game(), [Path(directory)])
            self.assertIsNotNone(QUALITY.selected_modes(data, game(), {"modes": "Single-player, Multiplayer (Xbox Live)"}))
            labels = QUALITY.selected_modes(data, game(), {"modes": "Up to 2 players simultaneously"})["explicitModeLabels"]
            self.assertEqual([label["tag"] for label in labels], ["Multiplayer"])

    def test_explicit_own_mode_classification_cannot_use_later_other_games(self):
        passage = {"text": "Example is a single-player puzzle game. OtherGame is a multiplayer shooter.", "section": "Introduction",
                   "sourceUrl": "https://en.wikipedia.org/wiki/Example", "sourceRevision": 1, "sourceSha256": "a" * 64}
        self.assertEqual([item["tag"] for item in QUALITY.explicit_narrative_modes(game(), [passage])], ["Singleplayer"])
        passage["text"] = "Example is based on a board game. OtherGame is a multiplayer shooter."
        self.assertEqual(QUALITY.explicit_narrative_modes(game(), [passage]), [])
        passage["text"] += " Designed as a multiplayer game, it was successful."
        self.assertEqual(QUALITY.explicit_narrative_modes(game(), [passage]), [])
        passage["section"] = "Gameplay"
        passage["text"] = "Designed as a single-player game for all ages, players can do things like walk or draw characters."
        self.assertEqual([item["tag"] for item in QUALITY.explicit_narrative_modes(game(), [passage])], ["Singleplayer"])
        passage["text"] = "The game supports up to four players."
        self.assertEqual([item["tag"] for item in QUALITY.explicit_narrative_modes(game(), [passage])], ["Multiplayer"])
        for text in ("Players control a single protagonist.", "The game supports up to four computer-controlled players.",
                     "The expansion was released. The game supports up to four players.",
                     "OtherGame was designed as a multiplayer game."):
            passage["text"] = text
            self.assertEqual(QUALITY.explicit_narrative_modes(game(), [passage]), [], text)

    def test_mode_citations_and_label_local_qualifiers_preserve_scope(self):
        data = {"sourceUrl": "https://en.wikipedia.org/wiki/Example", "lastRevisionId": 1, "revisionWikitextSha256": "a" * 64}
        for raw in ("[[Single-player]]{{sfn|Saturn Fan|1996|p=40}}", "[[Single-player]]{{sfn|Sega|1988|ref=manual}}",
                    "[[Single-player]], [[multiplayer]] (Genesis version)", "[[Single-player]]<br>[[Multiplayer]]{{efn|Only in the later expansion.}}"):
            result = QUALITY.selected_modes(data, game(), {"modes": raw})
            self.assertEqual([item["tag"] for item in result["explicitModeLabels"]], ["Singleplayer"], raw)
        for raw in ("Single-player (Wii only), Multiplayer", "Single-player and Multiplayer (Wii only)",
                    "Single-player{{efn|Only in the later expansion.}}, Multiplayer", "Multiplayer (Wii only), Single-player",
                    "Multiplayer<ref>Only in the Wii edition.</ref>", "Single-player<ref>Expansion only.</ref>, Multiplayer"):
            self.assertIsNone(QUALITY.selected_modes(data, game(), {"modes": raw}), raw)

    def test_source_requires_exact_product_and_frozen_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory, title="Example Remastered")
            result = QUALITY.assess_game(game(), [Path(directory)])
            self.assertFalse(result["quality"]["readyForAuthoring"])
            self.assertIn("exact-product-title-mismatch", result["quality"]["sourceErrors"][0])
            cache(directory)
            path = Path(directory) / "Q123.json"
            data = json.loads(path.read_text()); data["revisionWikitext"] += "Changed"
            path.write_text(json.dumps(data))
            self.assertFalse(QUALITY.assess_game(game(), [Path(directory)])["quality"]["readyForAuthoring"])

    def test_title_typography_and_distinct_remake_boxes_keep_release_scope(self):
        self.assertEqual(QUALITY.title_text("{{nowrap|Example}} {{nobold|2}}"), "Example 2")
        original = {"title": "Example", "released": "2000", "modes": "Single-player"}
        remake = {"title": "Example", "released": "2024", "modes": "Multiplayer"}
        selected, method = QUALITY.select_product_infobox({"title": "Example"}, [original, remake], game())
        self.assertEqual(selected, original)
        self.assertEqual(method, "exact-product-title-and-release-year")
        self.assertFalse(QUALITY.select_product_infobox({"title": "Example"}, [original, dict(original)], game())[0])
        self.assertNotEqual(QUALITY.title_text("Example Remastered"), QUALITY.title_text("Example"))

    def test_regional_title_components_require_exact_page_and_explicit_aliases(self):
        box = {"title": "Example (NA)<br>Other Name (PAL)", "released": "2000"}
        data = {"title": "Example", "revisionWikitext": "'''Example''', known as '''Other Name''' in Europe, is a platform game.",
                "sourceUrl": "https://en.wikipedia.org/wiki/Example", "lastRevisionId": 456, "revisionWikitextSha256": "a" * 64}
        self.assertEqual(QUALITY.select_product_infobox(data, [box], game())[1], "exact-page-title-component-with-explicit-opening-regional-aliases")
        data["revisionWikitext"] = "'''Example''' is a platform game."
        self.assertIsNone(QUALITY.select_product_infobox(data, [box], game())[0])
        self.assertIsNone(QUALITY.select_product_infobox(data, [{"title": "Example<br>Adventure", "released": "2000"}], game())[0])

    def test_mixed_gameplay_plot_exposes_only_explicit_player_activity_paragraphs(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            data = json.loads((Path(directory) / "Q123.json").read_text())
            data["revisionWikitext"] += "\n== Gameplay and plot ==\nThe player plays as a diver exploring the sea in search of treasure.\n\nLate in the story, the king conquers the kingdom.\n== Remastered version ==\n=== Gameplay and plot ===\nPlayers collect keys."
            passages = QUALITY.source_passages(data)
            mixed = [item for item in passages if item["section"] == "Gameplay and plot"]
            self.assertEqual(len(mixed), 1)
            self.assertIn("exploring the sea", mixed[0]["text"])
            self.assertNotIn("king", mixed[0]["text"])
            self.assertNotIn("collect keys", mixed[0]["text"])

    def test_sequel_and_exact_other_infobox_ancestors_cannot_supply_gameplay(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            data = json.loads((Path(directory) / "Q123.json").read_text());data["title"] = "Example"
            data["revisionWikitext"] += "\n{{Infobox video game|title=Other Game|released=2002}}\n== Sequel ==\n=== Gameplay ===\nPlayers build cities.\n== Other Game ==\n=== Gameplay ===\nPlayers fly helicopters."
            text = "\n".join(p["text"] for p in QUALITY.source_passages(data))
            self.assertNotIn("build cities", text);self.assertNotIn("fly helicopters", text)
            self.assertIn("collect keys", text)

    def test_video_game_template_alias_and_explicit_japanese_name_display(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            path = Path(directory) / "Q123.json";data = json.loads(path.read_text())
            data["revisionWikitext"] = data["revisionWikitext"].replace("Infobox video game", "Infobox VG")
            data["revisionWikitext"] = data["revisionWikitext"].replace("'''Example'''", "{{nihongo|'''Example'''|例|Rei}}")
            data["revisionWikitextSha256"] = QUALITY.digest(data["revisionWikitext"]);path.write_text(json.dumps(data))
            result = QUALITY.assess_game(game(), [Path(directory)])
            self.assertTrue(result["quality"]["readyForAuthoring"], result["quality"])
            self.assertTrue(QUALITY.prepare_review_input(game(), [Path(directory)])["sources"][0]["text"].startswith("Example is"))

    def test_company_lists_are_explicit_and_unknown_templates_fail_closed(self):
        self.assertEqual(QUALITY.field_values("{{ubl|[[Studio A]]|[[Studio B]]}}"), (["Studio A", "Studio B"], None))
        self.assertEqual(QUALITY.field_values("[[Studio A]]<br />[[Studio B]]"), (["Studio A", "Studio B"], None))
        self.assertEqual(QUALITY.field_values("{{vgrelease|JP|[[Studio A]]|NA/EU|[[Studio B]]{{efn|Distribution note}}}}"), (["Studio A", "Studio B"], None))
        self.assertEqual(QUALITY.field_values("[[Original Studio]]{{efn|Remaster by {{unknown|Other Studio}}.}}"), (["Original Studio"], None))
        self.assertEqual(QUALITY.field_values("{{vgrelease|BRA|[[Publisher A]]|FRA|[[Publisher B]]|}}"), (["Publisher A", "Publisher B"], None))
        self.assertEqual(QUALITY.field_values("{{collapsible list|title={{nobold|[[Main Publisher]]}}|'''NS, PS, XB'''{{vgrelease|WW|[[Port Publisher]]}}}}"), (["Main Publisher", "Port Publisher"], None))
        self.assertEqual(QUALITY.field_values("[[Studio]]{{sfn|Author|2001|p=2}}"), (["Studio"], None))
        self.assertEqual(QUALITY.field_values("''Another Century{{'}}s Episode''"), (["Another Century's Episode"], None))
        self.assertEqual(QUALITY.field_values("{{ill|Media Entertainment|ja|メディアエンターテイメント}}"), (["Media Entertainment"], None))
        self.assertEqual(QUALITY.field_values("{{ill|日本コンピュータシステム|ja|lt=NCS}}"), (["NCS"], None))
        self.assertEqual(QUALITY.field_values("{{vgrelease|JP|Spike|{{abbr|INT|International}}|BAM! Entertainment}}"), (["Spike", "BAM! Entertainment"], None))
        self.assertEqual(QUALITY.field_values("{{Video game release|[[Nintendo DS|DS]]|Spike|[[PlayStation Portable|PSP]]|Spike Chunsoft}}"), (["Spike", "Spike Chunsoft"], None))
        self.assertFalse(QUALITY.field_values("{{unknown-company|Studio}} ")[0])

    def test_bold_hardware_group_heading_requires_collapsible_regional_credits(self):
        raw = ("{{collapsible list|title=Virgin Interactive Entertainment|"
               "'''Genesis'''{{vgrelease|NA|[[Acclaim Entertainment]]}} "
               "'''Game Gear'''{{vgrelease|EU|Virgin Interactive Entertainment|NA|Acclaim Entertainment}} "
               "'''Master System'''{{vgrelease|EU|Virgin Interactive Entertainment}} "
               "'''Jaguar'''{{vgrelease|[[North America|NA]]/[[Europe|EU]]|[[Atari Corporation]]|JP|[[:ja:メッセサンオー|Messe Sansao, Inc.]]}} "
               "'''Super NES'''{{vgrelease|EU|Virgin Interactive Entertainment|NA|Acclaim Entertainment}}}}")
        self.assertEqual(QUALITY.field_values(raw),
                         (["Acclaim Entertainment", "Virgin Interactive Entertainment", "Atari Corporation", "Messe Sansao, Inc."], None))
        # A company called Jaguar is retained without that exact presentation
        # relationship, as are longer company names and unsupported headings.
        for raw in ("'''Jaguar'''", "{{ubl|'''Jaguar'''{{vgrelease|JP|[[Publisher]]}}}}",
                    "{{collapsible list|Jaguar{{vgrelease|JP|[[Publisher]]}}}}"):
            self.assertIn("Jaguar", QUALITY.field_values(raw)[0])
        self.assertEqual(QUALITY.field_values("{{collapsible list|'''Jaguar Corporation'''{{vgrelease|JP|[[Publisher]]}}}}"),
                         (["Jaguar Corporation", "Publisher"], None))
        self.assertEqual(QUALITY.field_values("{{collapsible list|'''Jaguar'''{{vgrelease|Unknown region|[[Publisher]]}}}}"),
                         ([], "ambiguous-regional-field-template"))

    def test_absent_company_field_can_use_explicit_own_opening_credit_only(self):
        passage = {"text": "Example is a 2000 action game developed by Named Studio and published by Named Publisher for Nintendo DS.",
                   "section": "Introduction", "sourceUrl": "https://en.wikipedia.org/wiki/Example", "sourceRevision": 1, "sourceSha256": "a" * 64}
        self.assertEqual(QUALITY.introductory_company({}, game(), "developer", [passage])[0], ["Named Studio"])
        self.assertEqual(QUALITY.introductory_company({}, game(), "publisher", [passage])[0], ["Named Publisher"])
        passage["text"] = "Example is a 2000 game. OtherGame was developed by Another Studio."
        self.assertFalse(QUALITY.introductory_company({}, game(), "developer", [passage])[0])
        passage["text"] = "Example was planned to be developed by Named Studio."
        self.assertFalse(QUALITY.introductory_company({}, game(), "developer", [passage])[0])
        passage["text"] = "Example is a game developed and published by Named Studio for Nintendo DS."
        self.assertEqual(QUALITY.introductory_company({}, game(), "developer", [passage])[0], ["Named Studio"])
        self.assertEqual(QUALITY.introductory_company({}, game(), "publisher", [passage])[0], ["Named Studio"])

    def test_ambiguous_franchise_holds_but_genre_can_use_own_intro(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            path = Path(directory) / "Q123.json"
            data = json.loads(path.read_text())
            data["revisionWikitext"] = data["revisionWikitext"].replace("|genre=[[Platform game]]", "|series={{unknown-series|Other}}")
            data["revisionWikitextSha256"] = QUALITY.digest(data["revisionWikitext"])
            path.write_text(json.dumps(data))
            result = QUALITY.assess_game(game(), [Path(directory)])
            self.assertIn("franchise-ambiguous-source-field", result["quality"]["holds"])
            self.assertEqual(result["associatedFields"]["genre"]["values"], ["Platformer"])
            self.assertEqual(result["associatedFields"]["genre"]["status"], "established")

    def test_review_input_contains_original_factual_sources_never_authored_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            result = QUALITY.prepare_review_input(game(), [Path(directory)])
            self.assertNotIn("AUTHORED SUMMARY", result["sourceText"])
            self.assertTrue(any(source["kind"] == "wikipedia-infobox" for source in result["sources"]))
            self.assertTrue(any(source["field"] == "Gameplay" for source in result["sources"]))
            self.assertTrue(all(source["sectionSha256"] == QUALITY.digest(source["text"]) for source in result["sources"]))
            self.assertEqual(result["publisher"], "Publisher")
            self.assertEqual(result["fieldSnapshot"]["developer"], "Studio")
            self.assertIsNone(result["originalFieldSnapshot"]["developer"])
            original = game(); original["franchise"] = "Unverified source association"
            prepared = QUALITY.prepare_review_input(original, [Path(directory)])
            self.assertIsNone(prepared["fieldSnapshot"]["franchise"])
            self.assertEqual(prepared["originalFieldSnapshot"]["franchise"], "Unverified source association")

    def test_prior_primary_release_facts_are_scoped_paraphrases(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            original = game()
            original["metadataEnrichment"] = {"platformReviews": [{"reviewFile": "platform-reviews.json", "checkedAt": "2026-11-20",
                "sources": [{"url": "https://official.example/release", "basis": "The official product lists this release.", "platforms": ["Nintendo DS"]}]}]}
            prepared = QUALITY.prepare_review_input(original, [Path(directory)])
            source = next(item for item in prepared["sources"] if item["kind"] == "prior-primary-release-review")
            self.assertTrue(source["factsAreParaphrases"])
            self.assertIn("Supported release hardware: Nintendo DS", source["text"])
            self.assertEqual(source["evidenceReviewFile"], "platform-reviews.json")
            original["consoleExclusivityReview"] = {"status": "not-console-exclusive"}
            result = QUALITY.assess_game(original, [Path(directory)])
            self.assertIn("proven-nonconsole-core-release", result["quality"]["holds"])
            self.assertFalse(result["quality"]["readyForAuthoring"])

    def test_selected_platform_pc_unknowns_and_notes_fail_closed_without_sibling_union(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            path = Path(directory) / "Q123.json"; original = json.loads(path.read_text())
            for hardware, hold in (("[[Nintendo DS]], [[Microsoft Windows|Windows]]", "selected-source-reports-nonconsole-hardware"),
                                   ("[[Mystery Machine]]", "selected-source-platform-scope-unresolved")):
                data = copy.deepcopy(original)
                data["revisionWikitext"] = data["revisionWikitext"].replace("|modes=", "|platforms=" + hardware + "|modes=")
                data["revisionWikitextSha256"] = QUALITY.digest(data["revisionWikitext"]);path.write_text(json.dumps(data))
                result = QUALITY.assess_game(game(), [Path(directory)])
                self.assertIn(hold, result["quality"]["holds"])
                self.assertFalse(result["quality"]["readyForAuthoring"])
            data = copy.deepcopy(original)
            data["revisionWikitext"] = data["revisionWikitext"].replace("|modes=", "|released=2000|platforms=[[Nintendo DS]]{{#tag:ref|Not available on [[Xbox 360]].}}|modes=")
            data["revisionWikitext"] += "\n{{Infobox video game|title=Example|released=2024|platforms=[[Windows]]|modes=Multiplayer}}"
            data["revisionWikitextSha256"] = QUALITY.digest(data["revisionWikitext"]);path.write_text(json.dumps(data))
            result = QUALITY.assess_game(game(), [Path(directory)])
            self.assertEqual(result["sourceHardwareReview"]["sourcePlatforms"], ["Nintendo DS"])
            self.assertFalse(result["sourceHardwareReview"]["holds"])

    def test_nested_remake_gameplay_does_not_leak_into_original(self):
        raw = "Example is a game.\n== Gameplay ==\nOriginal gameplay.\n== Remake ==\nOther product.\n=== Gameplay ===\nPlayers collect gems."
        data = {"revisionWikitext": raw, "sourceUrl": "https://en.wikipedia.org/wiki/Example", "lastRevisionId": 1,
                "revisionWikitextSha256": QUALITY.digest(raw)}
        passages = QUALITY.source_passages(data)
        self.assertEqual([item["text"] for item in passages], ["Example is a game.", "Original gameplay."])
        for heading in ("Remastered version", "Enhanced edition", "HD version", "2018 version"):
            data["revisionWikitext"] = raw.replace("== Remake ==", "== " + heading + " ==")
            self.assertEqual([item["text"] for item in QUALITY.source_passages(data)], ["Example is a game.", "Original gameplay."])
            history = QUALITY.release_history_sources(data)
            self.assertTrue(history)
            self.assertTrue(all(item["metadataOnly"] for item in history))
            self.assertIn("Players collect gems.", " ".join(item["text"] for item in history))
        data["revisionWikitext"] = "Example is a game.\n== Rules ==\nPlayers collect keys.\n== Remastered version ==\n=== Overview ===\nPlayers destroy planets.\n== Development ==\n=== Mechanics ===\nThe prototype was a board game."
        self.assertEqual([item["section"] for item in QUALITY.source_passages(data)], ["Introduction", "Rules"])

    def test_development_alias_history_is_metadata_only_and_preserves_exact_context(self):
        alias = 'Panda rereleased an identical version of Space Cavern under the name Space Canyon.'
        raw = ('Space Cavern is a game.\n== Gameplay ==\nPlayers shoot the attacking creatures.\n'
               '== Development ==\nA prototype used a different combat system.\n\n' + alias)
        data = {'revisionWikitext': raw, 'sourceUrl': 'https://en.wikipedia.org/wiki/Space_Cavern',
                'lastRevisionId': 123, 'revisionWikitextSha256': QUALITY.digest(raw)}
        history = QUALITY.release_history_sources(data)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]['text'], alias)
        self.assertTrue(history[0]['metadataOnly'])
        self.assertEqual(history[0]['sectionSha256'], QUALITY.digest(alias))
        self.assertNotIn('Development', [item['section'] for item in QUALITY.source_passages(data)])

    def test_own_game_content_activity_excludes_related_edition_and_development(self):
        raw = ('Example is a school simulation.\n== Game content ==\n'
               'Players attend school, choose club activities and build relationships before graduation.\n'
               '== Remake ==\n=== Game content ===\nPlayers collect new medals.\n'
               '== Development ==\n=== Game content ===\nThe prototype used a different scoring system.')
        data = {'revisionWikitext': raw, 'sourceUrl': 'https://en.wikipedia.org/wiki/Example', 'lastRevisionId': 1,
                'revisionWikitextSha256': QUALITY.digest(raw)}
        passages = QUALITY.source_passages(data)
        self.assertEqual([item['section'] for item in passages], ['Introduction', 'Game content'])
        self.assertIn('choose club activities', passages[1]['text'])
        self.assertNotIn('new medals', ' '.join(item['text'] for item in passages))

    def test_record_only_hardware_needs_per_platform_manual_release_proof(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            original = game(); original["platforms"] += ["Nintendo Switch", "PlayStation 4"]
            data, box, _ = QUALITY.source_record(original, [Path(directory)])
            result = QUALITY.source_hardware_review(data, original, box)
            self.assertIn("record-only-console-hardware-needs-release-proof", result["holds"])
            self.assertEqual(set(result["unsupportedRecordOnlyConsolePlatforms"]), {"Nintendo Switch", "PlayStation 4"})
            # An automatic overlay retained legacy labels; that is not new proof.
            original["metadataEnrichment"] = {"platformReviews": [{"reviewFile": "release-platform-enrichment.json", "sources": [
                {"url": "https://en.wikipedia.org/wiki/Example", "basis": "Preserve prior platforms.", "platforms": ["Nintendo Switch", "PlayStation 4"]}]}]}
            self.assertEqual(len(QUALITY.source_hardware_review(data, original, box)["unsupportedRecordOnlyConsolePlatforms"]), 2)
            original["metadataEnrichment"]["platformReviews"].append({"reviewFile": "platform-reviews.json", "sources": [
                {"url": "https://publisher.example/released", "basis": "The released subscription catalogue includes Example.", "platforms": ["Nintendo Switch"]}]})
            result = QUALITY.source_hardware_review(data, original, box)
            self.assertEqual(result["unsupportedRecordOnlyConsolePlatforms"], ["PlayStation 4"])
            original["platforms"].remove("PlayStation 4")
            self.assertFalse(QUALITY.source_hardware_review(data, original, box)["holds"])

    def test_release_status_and_initial_year_are_required_for_hardware_readiness(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            data, box, _ = QUALITY.source_record(game(), [Path(directory)])
            for value in ("", "TBA", "2099", "2026-12-31"):
                changed = dict(box, released=value)
                self.assertIn("selected-source-release-status-unresolved", QUALITY.source_hardware_review(data, game(), changed)["holds"])
            self.assertIn("selected-source-initial-release-year-mismatch", QUALITY.source_hardware_review(data, game(), dict(box, released="1999"))["holds"])

    def test_applied_full_metadata_ledger_binds_each_retained_platform(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            original = game(); original["platforms"].append("Nintendo Switch")
            original["consoleMetadataReview"] = {"reviewFile": "scripts/console-metadata-reviews.json", "entryId": original["id"],
                "sourceDescriptionSha256": QUALITY.digest(original["description"]), "originalIdentity": {"name": "Example", "year": 2000},
                "originalFields": {"platforms": copy.deepcopy(original["platforms"])}}
            entry = {"id": original["id"], "name": "Example", "year": 2000, "sourceDescriptionSha256": QUALITY.digest(original["description"]),
                "expectedFields": {"platforms": copy.deepcopy(original["platforms"])}, "fields": {"platforms": copy.deepcopy(original["platforms"])},
                "evidence": [{"field": "platforms", "kind": "primary-released-hardware-proof", "sourceUrl": "https://publisher.example/release", "basis": "A reviewed released catalogue includes this exact game.", "platforms": ["Nintendo Switch"]}]}
            document = {"version": 1, "entries": [entry]}
            data, box, _ = QUALITY.source_record(original, [Path(directory)])
            result = QUALITY.source_hardware_review(data, original, box, document)
            self.assertFalse(result["holds"])
            self.assertEqual(result["reviewedRecordOnlyConsolePlatforms"], ["Nintendo Switch"])
            self.assertIn("reviewEntrySha256", result["recordOnlyPlatformEvidence"]["Nintendo Switch"][0])
            prepared = QUALITY.prepare_review_input(original, [Path(directory)], metadata_reviews=document)
            primary = next(source for source in prepared["sources"] if source.get("reviewEntrySha256"))
            self.assertTrue(primary["metadataOnly"])
            self.assertTrue(primary["factsAreParaphrases"])
            self.assertEqual(primary["platforms"], ["Nintendo Switch"])
            original["description"] += "changed"
            self.assertIn("record-only-console-hardware-needs-release-proof", QUALITY.source_hardware_review(data, original, box, document)["holds"])

    def test_applied_field_proofs_fill_only_absent_source_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            path = Path(directory) / "Q123.json";data = json.loads(path.read_text())
            data["revisionWikitext"] = data["revisionWikitext"].replace("|developer=[[Studio]]", "").replace("|modes=Single-player", "")
            data["revisionWikitext"] += " The player enters the single-player mode."
            data["revisionWikitextSha256"] = QUALITY.digest(data["revisionWikitext"]);path.write_text(json.dumps(data))
            original = game();original["developer"] = "Reviewed Studio";original["modes"] = ["Singleplayer"]
            original["consoleMetadataReview"] = {"reviewFile": "scripts/console-metadata-reviews.json", "entryId": original["id"],
                "sourceDescriptionSha256": QUALITY.digest(original["description"]), "originalIdentity": {"name": "Example", "year": 2000},
                "originalFields": {"developer": None, "modes": None}}
            entry = {"id": original["id"], "name": "Example", "year": 2000, "sourceDescriptionSha256": QUALITY.digest(original["description"]),
                "expectedFields": {"developer": None, "modes": None}, "fields": {"developer": "Reviewed Studio", "modes": ["Singleplayer"]},
                "evidence": [{"field": "developer", "sourceUrl": "https://publisher.example/credits", "basis": "Official credits identify Reviewed Studio."},
                    {"field": "modes", "sourceUrl": "https://publisher.example/product", "basis": "Official product supports one player.", "modes": ["Singleplayer"]}]}
            document = {"version": 1, "entries": [entry]}
            result = QUALITY.assess_game(original, [Path(directory)], metadata_reviews=document)
            self.assertIn("explicit-product-modes-not-established", result["quality"]["holds"])
            # A public URL plus prose is not an external mode allowlist. Use
            # the exact frozen own-game narrative instead.
            passage = next(p for p in QUALITY.source_passages(data) if p["section"] == "Gameplay")
            start = passage["text"].index("single-player mode")
            entry["evidence"][1] = {"field": "modes", "modes": ["Singleplayer"], **QUALITY.proof(passage, start, start + 18, "explicit-own-product-mode")}
            result = QUALITY.assess_game(original, [Path(directory)], metadata_reviews=document)
            self.assertTrue(result["quality"]["readyForAuthoring"], result["quality"])
            self.assertEqual(result["associatedFields"]["developer"]["values"], ["Reviewed Studio"])
            self.assertEqual(result["modes"][0]["tag"], "Singleplayer")
            prepared = QUALITY.prepare_review_input(original, [Path(directory)], metadata_reviews=document)
            self.assertEqual(prepared["fieldSnapshot"]["developer"], "Reviewed Studio")
            self.assertTrue(any(source["kind"] == "prior-reviewed-metadata-field" and source["metadataOnly"] for source in prepared["sources"]))
            data["revisionWikitext"] = data["revisionWikitext"].replace("|title=Example", "|title=Example|developer=Conflicting Studio")
            data["revisionWikitextSha256"] = QUALITY.digest(data["revisionWikitext"]);path.write_text(json.dumps(data))
            self.assertIn("maintained-developer-contradicts-selected-source", QUALITY.assess_game(original, [Path(directory)], metadata_reviews=document)["quality"]["holds"])

    def test_qualified_mode_field_needs_separate_exact_base_mode_proof(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory, modes="multiplayer (Wii only), Single-player", prose="The game has a single-player campaign. Players collect keys to rescue animals.")
            original = game();original["modes"] = ["Singleplayer"]
            original["consoleMetadataReview"] = {"reviewFile": "scripts/console-metadata-reviews.json", "entryId": original["id"],
                "sourceDescriptionSha256": QUALITY.digest(original["description"]), "originalIdentity": {"name": "Example", "year": 2000}, "originalFields": {"modes": None}}
            data, _, _ = QUALITY.source_record(original, [Path(directory)])
            passage = next(p for p in QUALITY.source_passages(data) if p["section"] == "Gameplay")
            start = passage["text"].index("single-player campaign")
            item = {"field": "modes", "modes": ["Singleplayer"], "modeScope": "same-product-narrative",
                    **QUALITY.proof(passage, start, start + 22, "reviewed-own-base-game-mode")}
            entry = {"id": original["id"], "name": "Example", "year": 2000, "sourceDescriptionSha256": QUALITY.digest(original["description"]),
                     "expectedFields": {"modes": None}, "fields": {"modes": ["Singleplayer"]}, "evidence": [item]}
            document = {"version": 1, "entries": [entry]}
            result = QUALITY.assess_game(original, [Path(directory)], metadata_reviews=document)
            self.assertEqual([p["tag"] for p in result["modes"]], ["Singleplayer"])
            self.assertIn("modeScopeReview", result)
            self.assertNotIn("Multiplayer", result["supportedTags"])
            original["consoleMetadataReview"]["reviewFile"] = "scripts/console-expansion-3-metadata-reviews.json"
            self.assertEqual([p["tag"] for p in QUALITY.assess_game(original, [Path(directory)], metadata_reviews=document)["modes"]], ["Singleplayer"])
            original["consoleMetadataReview"]["reviewFile"] = "scripts/arbitrary-unapproved-reviews.json"
            self.assertFalse(QUALITY.assess_game(original, [Path(directory)], metadata_reviews=document)["modes"])
            original["consoleMetadataReview"]["reviewFile"] = "scripts/console-expansion-3-metadata-reviews.json"
            entry["evidence"][0]["sourceSha256"] = "a" * 64
            self.assertFalse(QUALITY.assess_game(original, [Path(directory)], metadata_reviews=document)["modes"])

    def test_applied_own_coop_proof_augments_without_replacing_base_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            quote = "One or two players can play this mode cooperatively."
            cache(directory, modes="Single-player, Multiplayer", prose="Players collect keys to rescue animals. " + quote)
            original = game();original["modes"] = ["Singleplayer", "Multiplayer", "Co-op"]
            original["consoleMetadataReview"] = {"reviewFile": "scripts/console-metadata-reviews.json", "entryId": original["id"],
                "sourceDescriptionSha256": QUALITY.digest(original["description"]), "originalIdentity": {"name": "Example", "year": 2000},
                "originalFields": {"modes": None}}
            data, _, _ = QUALITY.source_record(original, [Path(directory)])
            passage = next(p for p in QUALITY.source_passages(data) if p["section"] == "Gameplay")
            start = passage["text"].index(quote)
            evidence = {"field": "modes", "modes": ["Co-op"], "modeScope": "same-product-narrative",
                        **QUALITY.proof(passage, start, start + len(quote), "reviewed-own-base-game-cooperative-mode")}
            entry = {"id": original["id"], "name": "Example", "year": 2000, "sourceDescriptionSha256": QUALITY.digest(original["description"]),
                     "expectedFields": {"modes": None}, "fields": {"modes": original["modes"]}, "evidence": [evidence]}
            document = {"version": 1, "entries": [entry]}
            result = QUALITY.assess_game(original, [Path(directory)], metadata_reviews=document)
            self.assertEqual([item["tag"] for item in result["modes"]], original["modes"])
            coop = result["modes"][-1]
            self.assertEqual(coop["manualModeAugmentation"]["preservedModeLabels"], ["Singleplayer", "Multiplayer"])
            self.assertTrue(coop["manualReview"])
            self.assertTrue(coop["reviewEntrySha256"])
            # Neither a bare annotation, a stale source, nor unapproved ledger
            # membership can introduce a new cooperative mode.
            for field, value in (("modeScope", "unreviewed"), ("sourceSha256", "a" * 64), ("sectionSha256", "b" * 64),
                                 ("sourceTextSha256", "b" * 64), ("matchStart", 0), ("objectiveOnly", True), ("metadataOnly", True)):
                changed = copy.deepcopy(document);changed["entries"][0]["evidence"][0][field] = value
                self.assertEqual([p["tag"] for p in QUALITY.assess_game(original, [Path(directory)], metadata_reviews=changed)["modes"]], ["Singleplayer", "Multiplayer"], field)
            original["consoleMetadataReview"]["reviewFile"] = "scripts/unapproved.json"
            self.assertEqual([p["tag"] for p in QUALITY.assess_game(original, [Path(directory)], metadata_reviews=document)["modes"]], ["Singleplayer", "Multiplayer"])

    def test_manual_coop_augmentation_cannot_overturn_negative_or_other_edition_scope(self):
        data = {"sourceUrl": "https://en.wikipedia.org/wiki/Example", "lastRevisionId": 456, "revisionWikitextSha256": "a" * 64}
        current = [{"tag": "Singleplayer"}, {"tag": "Multiplayer"}]
        for text, section, raw_modes in (
                ("The game cannot be played cooperatively.", "Gameplay", "Single-player, Multiplayer"),
                ("The game can not be played cooperatively.", "Gameplay", "Single-player, Multiplayer"),
                ("Unlike the sequel, the game can be played cooperatively.", "Gameplay", "Single-player, Multiplayer"),
                ("The remake can be played cooperatively.", "Gameplay", "Single-player, Multiplayer"),
                ("The game can be played cooperatively on Wii only.", "Gameplay", "Single-player, Multiplayer"),
                ("The game can be played cooperatively.", "Remastered version", "Single-player, Multiplayer"),
                ("The game can be played cooperatively.", "Plot", "Single-player, Multiplayer"),
                ("The game can be played cooperatively.", "Gameplay", "Single-player, Multiplayer (Wii only)"),
                ("The game can be played cooperatively.", "Gameplay", "Single-player, Multiplayer, no Co-op")):
            passage = {"section": section, "text": text}
            item = {"modeScope": "same-product-narrative", "modes": ["Co-op"], "excerpt": text, "section": section,
                    "sectionSha256": QUALITY.digest(text), "sourceUrl": data["sourceUrl"], "sourceRevision": 456, "sourceSha256": "a" * 64}
            self.assertFalse(QUALITY.reviewed_cooperative_mode_augmentation(data, {"modes": raw_modes}, [passage],
                {"value": ["Singleplayer", "Multiplayer", "Co-op"], "evidence": [item]}, current), text + ": " + section)
        text = "Co-op can be achieved through Xbox Live, System Link, and by playing on a single console."
        passage = {"section": "Co-operative play", "text": text}
        item = {"modeScope": "same-product-narrative", "modes": ["Co-op"], "excerpt": text, "section": passage["section"],
                "sectionSha256": QUALITY.digest(text), "sourceUrl": data["sourceUrl"], "sourceRevision": 456, "sourceSha256": "a" * 64}
        self.assertEqual(QUALITY.reviewed_cooperative_mode_augmentation(data, {"modes": "Single-player, Multiplayer"}, [passage],
            {"value": ["Singleplayer", "Multiplayer", "Co-op"], "evidence": [item]}, current)[0]["tag"], "Co-op")

    def test_platform_presentation_aliases_keep_unknown_devices_and_editions_held(self):
        self.assertEqual(QUALITY.hardware_field("{{cslist|[[Nintendo Wii]]|[[Family Computer Disk System]]}}")[:2], (["Wii", "Famicom Disk System"], []))
        self.assertIsNone(QUALITY.hardware_field("[[PlayStation 2]] <small>(1991, 1993)</small> (PSN)")[2])
        self.assertTrue(QUALITY.hardware_field("[[PlayStation 2]] (Unknown Device)")[2])
        self.assertTrue(QUALITY.hardware_field("[[PlayStation 2]] (Remastered edition)")[2])
        self.assertEqual(QUALITY.hardware_field("{{unbulleted list|[[PlayStation 3]] (JPN)|[[PlayStation 4]] (WW)}}"), (["PlayStation 3", "PlayStation 4"], [], None))
        self.assertEqual(QUALITY.hardware_field("[[WonderSwan Color]] {{small|(Japan)}}<br>[[Game Boy Advance]] {{small|(Worldwide)}}"), (["WonderSwan Color", "Game Boy Advance"], [], None))
        self.assertTrue(QUALITY.hardware_field("[[PlayStation 2]] (Japanese remaster)")[2])

    def test_collapsed_platform_rows_preserve_all_values_and_service_is_auxiliary(self):
        raw = '{{collapsible list\n|title=[[SNES]]\n|[[SNES]], [[Game Boy Advance]], [[Wii Virtual Console]]\n}}'
        self.assertEqual(QUALITY.hardware_field(raw), (['SNES', 'Game Boy Advance'], ['Virtual Console'], None))
        self.assertEqual(QUALITY.hardware_field('{{collapsible list|title=[[Wii Virtual Console]]|[[Wii Virtual Console]]}}'),
                         ([], ['Virtual Console'], None))
        self.assertEqual(QUALITY.hardware_field('{{collapsible list|title=[[SNES]]|[[Windows]]}}')[0], ['SNES', 'Windows'])
        for raw in ['{{collapsible list|title=Unknown device|[[SNES]]}}',
                '{{collapsible list|title=[[SNES]]|unknown=[[SNES]]}}',
                '{{collapsible list|title=[[SNES]]|[[Unknown device]]}}',
                '{{collapsible list|title=[[SNES]]|[[SNES]]|Remastered edition}}']:
            with self.subTest(raw=raw): self.assertTrue(QUALITY.hardware_field(raw)[2])

    def test_console_peripherals_do_not_establish_new_hardware(self):
        self.assertEqual(QUALITY.hardware_field('[[Wii]] (uDraw)<br>[[Nintendo 3DS]]'),
                         (['Wii', 'Nintendo 3DS'], ['uDraw'], None))
        self.assertEqual(QUALITY.hardware_field('{{ubl|[[Satellaview]]|[[Super NES]]}}'),
                         (['SNES'], ['Satellaview'], None))
        self.assertEqual(QUALITY.hardware_field('[[Satellaview]]'), ([], ['Satellaview'], None))
        self.assertEqual(QUALITY.hardware_field('[[Family Computer]], [[Datach|Datach Joint ROM System]]'),
                         (['NES'], ['Datach Joint ROM System'], None))
        self.assertTrue(QUALITY.hardware_field('[[Wii]] (uDraw expansion edition)')[2])

    def test_stadia_is_recorded_as_streaming_service(self):
        self.assertEqual(QUALITY.hardware_field('{{ubl|[[Nintendo Switch]]|[[Google Stadia|Stadia]]}}'),
                         (['Nintendo Switch'], ['Stadia'], None))
        self.assertEqual(QUALITY.hardware_field('[[Google Stadia]]'), ([], ['Stadia'], None))
        self.assertEqual(QUALITY.hardware_field('[[Nintendo Switch]], [[Windows]], Google Stadia'),
                         (['Nintendo Switch', 'Windows'], ['Stadia'], None))

    def test_independent_collapsed_hardware_audit_rejects_service_hardware_and_hidden_values(self):
        spec = importlib.util.spec_from_file_location('collapsed_hardware_test_audit', ROOT / 'scripts/audit-console-expansion-3.py')
        audit = importlib.util.module_from_spec(spec); spec.loader.exec_module(audit)
        raw = '{{collapsible list|title=[[SNES]]|[[SNES]], [[Game Boy Advance]], [[Wii Virtual Console]]}}'
        hardware = {'sourcePlatforms': ['SNES', 'Game Boy Advance'], 'sourceAuxiliaryPlatforms': ['Virtual Console'],
                    'sourceFieldError': None}
        self.assertTrue(audit.collapsed_hardware_field_valid(raw, hardware))
        for mutation in ('service-hardware', 'missing-service', 'hidden-device', 'hidden-pc', 'unknown-parameter'):
            changed = copy.deepcopy(hardware); field = raw
            if mutation == 'service-hardware': changed['sourcePlatforms'].append('Wii')
            if mutation == 'missing-service': changed['sourceAuxiliaryPlatforms'] = []
            if mutation == 'hidden-device': field = field[:-2] + ', [[Unknown device]]}}'
            if mutation == 'hidden-pc': field = field[:-2] + ', [[Windows]]}}'
            if mutation == 'unknown-parameter': field = field[:-2] + '|unknown=extra}}'
            with self.subTest(mutation=mutation): self.assertFalse(audit.collapsed_hardware_field_valid(field, changed))

    def test_primary_hardware_override_is_versioned_and_bound_to_exact_source(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            original = game(); data, _, _ = QUALITY.source_record(original, [Path(directory)])
            intro = QUALITY.source_passages(data)[0]["text"]
            review = {"wikidataId": "Q123", "mode": "replace-platforms", "name": "Example", "year": 2000,
                      "expectedRevision": 456, "expectedWikitextSha256": data["revisionWikitextSha256"],
                      "platforms": ["Nintendo DS"], "releaseDate": "2000-01-01",
                      "sources": [{"url": "https://publisher.example/release", "basis": "The product was released on this hardware."}],
                      "actualReleaseConfirmation": {"sourceUrl": data["sourceUrl"], "revisionId": 456,
                         "introductionSha256": QUALITY.digest(intro), "basis": "The introduction confirms the actual release."}}
            original["platformReview"] = {"primaryPlatformReview": review}
            document = {"entries": [copy.deepcopy(review)]}
            self.assertIsNotNone(QUALITY.scoped_primary_hardware_override(data, original, document))
            review["platforms"].append("PlayStation 4")
            self.assertIsNone(QUALITY.scoped_primary_hardware_override(data, original, document))
            original["platformReview"]["primaryPlatformReview"] = copy.deepcopy(document["entries"][0])
            data["lastRevisionId"] += 1
            self.assertIsNone(QUALITY.scoped_primary_hardware_override(data, original, document))

    def test_structured_review_is_frozen_and_cannot_resolve_mode_holds(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            prepared = QUALITY.prepare_review_input(game(), [Path(directory)])
            assessment = QUALITY.assess_game(game(), [Path(directory)])
            assessment["quality"]["holds"] = ["concrete-player-objective-not-established", "explicit-product-modes-not-established"]
            assessment["quality"]["readyForAuthoring"] = False
            narrative = next(source for source in prepared["sources"] if source["field"] == "Gameplay")
            intro = next(source for source in prepared["sources"] if source["field"] == "Introduction")
            def evidence(source, excerpt):
                return {"sourceUrl": source["url"], "sourceField": source["field"], "sourceKind": source["kind"],
                        "sourceSha256": source["sourceSha256"], "sourceTextSha256": QUALITY.digest(source["text"]),
                        "excerpt": excerpt, "excerptVerified": True}
            review = {"id": prepared["id"], "name": prepared["name"], "year": prepared["year"], "sourceDescriptionSha256": prepared["sourceDescriptionSha256"],
                      "status": "ready", "concerns": [], "objective": "Rescue lost animals by gathering keys to unlock their pens.",
                      "objectiveEvidence": evidence(narrative, "The goal is to rescue the lost animals."),
                      "tagEvidence": [{"tag": "Platformer", **evidence(intro, "platform game")}],
                      "generation": {"sourceInputHash": QUALITY.digest(json.dumps(prepared, ensure_ascii=False, sort_keys=True, separators=(",", ":")))}}
            merged = QUALITY.merge_validated_review(assessment, review, prepared)
            self.assertEqual(merged["quality"]["holds"], ["explicit-product-modes-not-established"])
            self.assertFalse(merged["quality"]["readyForAuthoring"])
            self.assertEqual(merged["objective"], review["objective"])
            self.assertEqual(len(merged["objectiveEvidence"]), 1)
            self.assertEqual(merged["objectiveEvidence"][0]["excerpt"], review["objectiveEvidence"]["excerpt"])
            self.assertEqual(merged["automaticObjectiveEvidence"], assessment["objectiveEvidence"])
            self.assertEqual(merged["tagEvidence"][0]["tag"], 'Platformer')
            repeated = QUALITY.merge_validated_review(merged, review, prepared)
            self.assertEqual(repeated['automaticObjectiveEvidence'], assessment['objectiveEvidence'])
            self.assertEqual(repeated['tagEvidence'], merged['tagEvidence'])
            self.assertEqual(merged["objectiveEvidence"][-1]["sourceRevision"], 456)
            self.assertEqual(merged["objectiveEvidence"][-1]["sourceLicense"], "CC BY-SA 4.0")
            selected_input = copy.deepcopy(prepared)
            selected_assessment = copy.deepcopy(assessment)
            selected_review = copy.deepcopy(review)
            selected = next(item for item in selected_input["sources"] if item["field"] == "Gameplay")
            selected_text = "The goal is to rescue\n the lost animals."
            selected_field = "Selected original gameplay: Gameplay > Original [13:48]"
            selected.update(field=selected_field, text=selected_text, sectionSha256=QUALITY.digest(selected_text))
            selected_assessment["eligibleSourceSections"].append({"section": selected_field, "sourceKind": selected["kind"],
                                                                  "sectionSha256": QUALITY.digest(selected_text)})
            selected_review["generation"]["sourceInputHash"] = QUALITY.digest(json.dumps(
                selected_input, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
            selected_review["objectiveEvidence"] = evidence(selected, "rescue the lost animals.")
            selected_result = QUALITY.merge_validated_review(selected_assessment, selected_review, selected_input)
            selected_proof, = selected_result["objectiveEvidence"]
            self.assertEqual(selected_proof["excerpt"], "rescue\n the lost animals.")
            self.assertEqual(selected_text[selected_proof["matchStart"]:selected_proof["matchEnd"]], selected_proof["excerpt"])
            broad = copy.deepcopy(review)
            broad["tagEvidence"].append({"tag": "3D", **evidence(intro, "platform game")})
            filtered = QUALITY.merge_validated_review(assessment, broad, prepared)
            self.assertEqual(filtered["reviewedGameplay"]["ignoredBroadAnnotations"][0]["tag"], "3D")
            self.assertEqual(filtered["quality"]["structuredReviewSpecificFactCount"], 1)
            self.assertNotIn("3D", filtered["supportedTags"])
            broad["tagEvidence"] = broad["tagEvidence"][1:]
            with self.assertRaisesRegex(ValueError, "lacks-objective-or-specific-facts"):
                QUALITY.merge_validated_review(assessment, broad, prepared)
            metadata = next(source for source in prepared["sources"] if source["field"] == "Infobox video game.developer")
            bad = copy.deepcopy(review); bad["tagEvidence"] = [{"tag": "Platformer", **evidence(metadata, "Studio")}]
            with self.assertRaisesRegex(ValueError, "unrelated-metadata-field"):
                QUALITY.merge_validated_review(assessment, bad, prepared)
            prepared["tags"].append("Changed")
            with self.assertRaisesRegex(ValueError, "frozen-input-mismatch"):
                QUALITY.merge_validated_review(assessment, review, prepared)

    def test_research_concerns_cannot_reassert_stale_fields_but_new_sources_do_not_erase_valid_concerns(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            prepared = QUALITY.prepare_review_input(game(), [Path(directory)])
            assessment = QUALITY.assess_game(game(), [Path(directory)])
            review = {"id": prepared["id"], "name": prepared["name"], "year": prepared["year"],
                      "sourceDescriptionSha256": prepared["sourceDescriptionSha256"], "status": "needs_research",
                      "concerns": ["The supplied release scope remains ambiguous."],
                      "generation": {"sourceInputHash": QUALITY.digest(json.dumps(prepared, ensure_ascii=False, sort_keys=True, separators=(",", ":")))}}
            self.assertIn("structured-review-needs-research", QUALITY.merge_validated_review(assessment, review, prepared)["quality"]["holds"])
            added = copy.deepcopy(assessment)
            added["eligibleSourceSections"].append({"section": "Plot: Plot", "sourceKind": "wikipedia-plot", "sectionSha256": "a" * 64, "objectiveOnly": True})
            self.assertIn("structured-review-needs-research", QUALITY.merge_validated_review(added, review, prepared)["quality"]["holds"])
            assessment["fieldSnapshot"]["developer"] = "Newly source-established Studio"
            with self.assertRaisesRegex(ValueError, "current-field-snapshot-changed"):
                QUALITY.merge_validated_review(assessment, review, prepared)
            assessment["fieldSnapshot"] = copy.deepcopy(prepared["fieldSnapshot"])
            assessment["currentManualReviewSourceUrls"] = ["https://publisher.example/new-exact-release-proof"]
            with self.assertRaisesRegex(ValueError, "missing-current-explicit-metadata-sources"):
                QUALITY.merge_validated_review(assessment, review, prepared)

    def test_plot_is_objective_only_and_edition_descendants_are_excluded(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            path = Path(directory) / "Q123.json";data = json.loads(path.read_text())
            data["revisionWikitext"] += "\n== Plot ==\nThe hero travels to rescue the lost animals.\n== Enhanced edition ==\n=== Plot ===\nThe villain wins."
            data["revisionWikitextSha256"] = QUALITY.digest(data["revisionWikitext"]);path.write_text(json.dumps(data))
            prepared = QUALITY.prepare_review_input(game(), [Path(directory)])
            plot = [source for source in prepared["sources"] if source.get("objectiveOnly")]
            self.assertEqual(len(plot), 1);self.assertIn("rescue", plot[0]["text"])
            self.assertNotIn("villain", plot[0]["text"])
            assessment = QUALITY.assess_game(game(), [Path(directory)])
            source = plot[0]
            def evidence(s, excerpt):
                return {"sourceUrl": s["url"], "sourceField": s["field"], "sourceKind": s["kind"],
                        "sourceSha256": s["sourceSha256"], "sourceTextSha256": QUALITY.digest(s["text"]), "excerpt": excerpt, "excerptVerified": True}
            intro = next(s for s in prepared["sources"] if s["field"] == "Introduction")
            review = {"id": prepared["id"], "name": prepared["name"], "year": prepared["year"], "sourceDescriptionSha256": prepared["sourceDescriptionSha256"],
                "status": "ready", "concerns": [], "objective": "Rescue lost animals.", "objectiveEvidence": evidence(source, "The hero travels to rescue the lost animals."),
                "tagEvidence": [{"tag": "Platformer", **evidence(intro, "platform game")}],
                "generation": {"sourceInputHash": QUALITY.digest(json.dumps(prepared, ensure_ascii=False, sort_keys=True, separators=(",", ":")))}}
            self.assertEqual(QUALITY.merge_validated_review(assessment, review, prepared)["objective"], "Rescue lost animals.")
            review["tagEvidence"] = [{"tag": "Exploration", **evidence(source, "travels")}]
            with self.assertRaisesRegex(ValueError, "objective-only-plot"):
                QUALITY.merge_validated_review(assessment, review, prepared)

    def test_supplemental_sources_require_frozen_artifacts_and_explicit_origin_approval(self):
        raw_directory = ROOT / ".cache/console-expansion-3/supplemental/raw"
        raw_directory.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory(dir=raw_directory) as artifacts:
            cache(directory)
            original = game();data, box, _ = QUALITY.source_record(original, [Path(directory)])
            citation = "{{cite web|url=http://publisher.example/example|title=Example review}}"
            data["revisionWikitext"] += "\n" + citation
            data["revisionWikitextSha256"] = QUALITY.digest(data["revisionWikitext"])
            (Path(directory) / "Q123.json").write_text(json.dumps(data))
            raw = b"<html><head><title>Example review</title><script>unrelated</script></head><body><h1>Example review</h1><p>Platform: Nintendo DS</p><p>Players collect keys to rescue the animals.</p></body></html>"
            artifact = Path(artifacts) / "source.html";artifact.write_bytes(raw)
            extracted = QUALITY.extract_supplemental_html(raw)
            record = {"sourceId": "example-review", "id": original["id"], "name": "Example", "year": 2000,
                      "sourceDescriptionSha256": QUALITY.digest(original["description"]), "origin": "cited-source",
                      "kind": "published-review", "scope": "gameplay-and-objective", "sourceUrl": "https://publisher.example/example",
                      "finalUrl": "https://publisher.example/example", "fetchedAt": "2026-11-20T00:00:00Z",
                      "rawFile": str(artifact.relative_to(ROOT)), "rawSha256": hashlib.sha256(raw).hexdigest(),
                      "title": extracted["title"], "text": extracted["text"], "textSha256": QUALITY.digest(extracted["text"]),
                      "extractionVersion": "visible-html-v2", "citation": {"wikipediaUrl": data["sourceUrl"],
                        "wikipediaRevision": data["lastRevisionId"], "wikipediaSha256": data["revisionWikitextSha256"],
                        "citationExcerpt": citation, "citationSha256": QUALITY.digest(citation),
                        "citedUrl": "http://publisher.example/example", "citedTitle": "Example review"},
                      "identity": {"status": "exact-product", "canonicalTitle": "Example", "titleQuote": "Example review",
                         "platforms": ["Nintendo DS"], "platformQuote": "Platform: Nintendo DS", "basis": "Exact product title and release hardware."}}
            def documents(value):
                return {"version": 1, "entries": [value]}, {"version": 1, "entries": [QUALITY.supplemental_manifest_entry(value)]}
            document, manifest = documents(record)
            sources, errors = QUALITY.validated_supplemental_sources(original, data, box, document, manifest)
            self.assertFalse(errors);self.assertEqual(len(sources), 1)
            self.assertNotIn("unrelated", sources[0]["text"])
            self.assertEqual(sources[0]["identity"]["origin"], "cited-source")
            self.assertNotIn("CC BY-SA", sources[0]["sourceLicense"])
            self.assertFalse(QUALITY.validated_supplemental_sources(original, data, box, document, {"version": 1, "entries": []})[0])
            manual = copy.deepcopy(record);manual["origin"] = "manual-source-review";manual.pop("citation")
            manual["identity"].update({"reviewedAt": "2026-11-20", "productScope": "base-game"})
            document, manifest = documents(manual)
            sources, errors = QUALITY.validated_supplemental_sources(original, data, box, document, manifest)
            self.assertFalse(errors);self.assertEqual(len(sources), 1)
            today = dt.datetime.now(dt.timezone.utc).date()
            for offset in (0, 1):
                acquired = copy.deepcopy(manual)
                observed = (today + dt.timedelta(days=offset)).isoformat()
                acquired['fetchedAt'] = observed + 'T00:00:00Z'
                acquired['identity']['reviewedAt'] = observed
                approved, failures = QUALITY.validated_supplemental_sources(original, data, box, *documents(acquired))
                self.assertEqual(bool(approved), offset == 0)
                self.assertEqual(failures, [] if offset == 0 else [
                    'example-review:source-acquisition-stamp-is-future'])
            missing = copy.deepcopy(manual);missing["identity"].pop("reviewedAt")
            document, manifest = documents(missing)
            self.assertIn("source-manual-identity-review-incomplete", QUALITY.validated_supplemental_sources(original, data, box, document, manifest)[1][0])
            document, manifest = documents(manual)
            assessment = QUALITY.assess_game(original, [Path(directory)], supplemental_sources=document, supplemental_manifest=manifest)
            prepared = QUALITY.prepare_review_input(original, [Path(directory)], supplemental_sources=document, supplemental_manifest=manifest)
            source = next(s for s in prepared["sources"] if s.get("supplementalSourceId"))
            proof = {"sourceUrl": source["url"], "sourceField": source["field"], "sourceKind": source["kind"],
                     "sourceSha256": source["sourceSha256"], "sourceTextSha256": QUALITY.digest(source["text"]),
                     "excerpt": "Players collect keys to rescue the animals.", "excerptVerified": True}
            review = {"id": prepared["id"], "name": prepared["name"], "year": prepared["year"], "sourceDescriptionSha256": prepared["sourceDescriptionSha256"],
                      "status": "ready", "concerns": [], "objective": "Rescue animals by collecting keys.", "objectiveEvidence": proof,
                      "tagEvidence": [{"tag": "Collectathon", **proof}],
                      "generation": {"sourceInputHash": QUALITY.digest(json.dumps(prepared, ensure_ascii=False, sort_keys=True, separators=(",", ":")))}}
            merged = QUALITY.merge_validated_review(assessment, review, prepared)
            normalized = merged["objectiveEvidence"][-1]
            self.assertEqual(normalized["sourceAcquisitionId"], "example-review")
            self.assertNotIn("sourceRevision", normalized)
            old_full_scope = copy.deepcopy(prepared)
            for frozen_source in old_full_scope["sources"]:
                if frozen_source.get("supplementalSourceId"):
                    frozen_source.pop("platformScope");frozen_source.pop("reviewedScopeBasis")
            old_review = copy.deepcopy(review);old_review["generation"]["sourceInputHash"] = QUALITY.digest(json.dumps(old_full_scope, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
            reused = QUALITY.merge_validated_review(assessment, old_review, old_full_scope)
            self.assertEqual(reused["objectiveEvidence"][-1]["platformScope"], ["Nintendo DS"])
            partial_game = copy.deepcopy(original);partial_game["platforms"].append("Wii")
            partial_input = QUALITY.prepare_review_input(partial_game, [Path(directory)], supplemental_sources=document, supplemental_manifest=manifest)
            partial_assessment = QUALITY.assess_game(partial_game, [Path(directory)], supplemental_sources=document, supplemental_manifest=manifest)
            for frozen_source in partial_input["sources"]:
                if frozen_source.get("supplementalSourceId"):
                    frozen_source.pop("platformScope");frozen_source.pop("reviewedScopeBasis")
            partial_review = copy.deepcopy(review);partial_review["generation"]["sourceInputHash"] = QUALITY.digest(json.dumps(partial_input, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
            with self.assertRaisesRegex(ValueError, "partial-platform-scope-missing"):
                QUALITY.merge_validated_review(partial_assessment, partial_review, partial_input)
            artifact.write_bytes(raw + b"tamper")
            self.assertIn("source-raw-artifact-changed", QUALITY.validated_supplemental_sources(original, data, box, document, manifest)[1][0])

    def test_additional_company_credit_requires_exact_role_scope_and_preserves_original(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            original = game();data, box, _ = QUALITY.source_record(original, [Path(directory)])
            text = "Example\nPlatform: Nintendo DS\nOwn gameplay narrative.\nDeveloper\nStudio, Port Studio\nPublisher\nPublisher"
            source = {"supplementalSourceId": "official-credit", "kind": "supplemental-official-product",
                "url": "https://publisher.example/example", "sourceSha256": "a" * 64, "manifestEntrySha256": "b" * 64,
                "platformScope": ["Nintendo DS"], "identity": {"extractedFullTextSha256": QUALITY.digest(text)}}
            document = {"version": 1, "entries": [{"sourceId": "official-credit", "id": original["id"], "text": text}]}
            item = {"kind": "additional-platform-company-credit", "metadataOnly": True, "sourceKind": "supplemental-metadata-company-credit",
                "sourceUrl": source["url"], "sourceSha256": source["sourceSha256"], "manifestEntrySha256": source["manifestEntrySha256"],
                "supplementalSourceId": source["supplementalSourceId"], "sourceTextSha256": QUALITY.digest(text), "sectionSha256": QUALITY.digest(text),
                "section": "Supplemental metadata: official-credit / developer", "sourceField": "Supplemental metadata: official-credit / developer",
                "sourceMetadataLabel": "Developer", "sourceMetadataValue": "Studio, Port Studio", "sourceCompanies": ["Studio", "Port Studio"],
                "additionalCompanies": [{"name": "Port Studio", "platforms": ["Nintendo DS"]}], "excerpt": "Developer\nStudio, Port Studio",
                "selectedSourceUrl": data["sourceUrl"], "selectedSourceRevision": data["lastRevisionId"],
                "selectedSourceSha256": data["revisionWikitextSha256"], "selectedSourceFieldSha256": QUALITY.digest(box["developer"]),
                "platformScope": ["Nintendo DS"]}
            maintained = {"value": "Studio, Port Studio (Nintendo DS)", "evidence": [item]}
            def assess():
                return QUALITY.additional_platform_company_credit(original, data, "developer", box["developer"], ["Studio"], maintained, [source], document)
            self.assertEqual(assess()[0], ["Studio", "Port Studio (Nintendo DS)"])
            frozen = copy.deepcopy(item)
            for field, value in (("metadataOnly", False), ("selectedSourceFieldSha256", "c" * 64), ("manifestEntrySha256", "d" * 64),
                                 ("sourceMetadataLabel", "Publisher"), ("sourceTextSha256", "e" * 64),
                                 ("sourceCompanies", ["Port Studio"]), ("additionalCompanies", [{"name": "Port Studio", "platforms": ["Wii"]}]),
                                 ("excerpt", "Developer\nUncredited Studio")):
                item.clear();item.update(copy.deepcopy(frozen));item[field] = value
                self.assertIsNone(assess(), field)
            item.clear();item.update(frozen)
            maintained["value"] = "Port Studio (Nintendo DS)"
            self.assertIsNone(assess(), "original company cannot be replaced")

    def test_supplemental_extraction_prefers_substantial_article_over_navigation(self):
        paragraph = " ".join(["Players collect keys to rescue animals."] * 20)
        raw = ("<html><head><title>Example review</title></head><body><nav>OtherGame multiplayer</nav>"
               "<main><aside>RelatedGame</aside><article><h1>Example</h1><p>" + paragraph +
               "</p><p hidden>Hidden unrelated game</p></article></main><footer>Unrelated port collection</footer></body></html>")
        extracted = QUALITY.extract_supplemental_html(raw)
        self.assertEqual(extracted["title"], "Example review")
        self.assertEqual(extracted["headings"], ["Example"])
        self.assertIn("Players collect keys", extracted["text"])
        for unrelated in ("OtherGame", "RelatedGame", "Unrelated", "Hidden", "Example review"):
            self.assertNotIn(unrelated, extracted["text"])

    def test_hardware_typography_cannot_change_exact_product_hardware(self):
        coverage = QUALITY.load_module("quality_typography_hardware", "console_coverage.py")
        self.assertTrue(QUALITY.hardware_quote_supports("launched on the PlayStation®3 in 2012", "PlayStation 3", coverage))
        self.assertTrue(QUALITY.hardware_quote_supports("Format: PlayStation(TM) 3", "PlayStation 3", coverage))
        self.assertFalse(QUALITY.hardware_quote_supports("launched on the PlayStation 4", "PlayStation 3", coverage))
        self.assertFalse(QUALITY.hardware_quote_supports("Sony PlayStation 30", "PlayStation 3", coverage))
        self.assertTrue(QUALITY.hardware_quote_supports("Platforms\nDS", "Nintendo DS", coverage))
        self.assertFalse(QUALITY.hardware_quote_supports("Reader remembers an unrelated DS game.", "Nintendo DS", coverage))
        self.assertTrue(QUALITY.hardware_quote_supports("Platforms\nPS", "PlayStation", coverage))
        self.assertFalse(QUALITY.hardware_quote_supports("Platforms\nPS3", "PlayStation", coverage))
        for quote, hardware in (("Platforms\nGC, PS2", "GameCube"), ("Platforms\nPS4, XONE", "Xbox One"),
                                ("Platforms\nPS3, X360", "Xbox 360"), ("Platforms\nDC, GBC, N64, PS", "PlayStation")):
            self.assertTrue(QUALITY.hardware_quote_supports(quote, hardware, coverage), quote)
        self.assertTrue(QUALITY.hardware_quote_supports("Platforms\nPS, SAT", "Sega Saturn", coverage))
        for quote in ("An unrelated GC, PS2 game", "Platforms\nGC, PC", "Platforms\nGC, Unreleased Console", "Platforms\nGBC2"):
            self.assertFalse(QUALITY.hardware_quote_supports(quote, "GameCube", coverage), quote)
        self.assertTrue(QUALITY.hardware_quote_supports("Review\nDS\nExample", "Nintendo DS", coverage, "Example"))
        self.assertTrue(QUALITY.hardware_quote_supports("NDS Review - 'Example'", "Nintendo DS", coverage, "Example"))
        self.assertTrue(QUALITY.own_review_header_supports("Xbox Review - 'Rocky'", "Xbox", "Rocky"))
        self.assertFalse(QUALITY.own_review_header_supports("Xbox Review - 'Rocky Legends'", "Xbox", "Rocky"))
        self.assertFalse(QUALITY.hardware_quote_supports("Review\nDS\nOther Game", "Nintendo DS", coverage, "Example"))
        self.assertTrue(QUALITY.hardware_quote_supports("Review\nGC\nExample", "GameCube", coverage, "Example"))
        self.assertFalse(QUALITY.hardware_quote_supports("Review\nGC\nOther Game", "GameCube", coverage, "Example"))
        self.assertTrue(QUALITY.hardware_quote_supports("PS2 Review - Regional Example", "PlayStation 2", coverage, "Regional Example"))
        self.assertFalse(QUALITY.own_review_header_supports("PS2 Review - Other Game", "PlayStation 2", "Example"))
        self.assertTrue(QUALITY.own_review_header_supports("Example\nSuper NES\nReview by Original Reviewer", "SNES", "Example"))
        self.assertTrue(QUALITY.own_review_header_supports("Example\nGenesis\nReview\nby Original Reviewer", "Sega Genesis", "Example"))
        self.assertFalse(QUALITY.own_review_header_supports("Other Game\nSuper NES\nReview by Original Reviewer", "SNES", "Example"))
        self.assertFalse(QUALITY.own_review_header_supports("Example\nSuper NES\nRelated games", "SNES", "Example"))
        self.assertTrue(QUALITY.own_review_header_supports("TEST PLAYSTATION\nTitan Wars", "PlayStation", "Titan Wars"))
        self.assertFalse(QUALITY.own_review_header_supports("TEST PLAYSTATION\nTitan Wars", "PlayStation 2", "Titan Wars"))
        self.assertFalse(QUALITY.own_review_header_supports("TEST PLAYSTATION\nAnother Game", "PlayStation", "Titan Wars"))
        self.assertTrue(QUALITY.hardware_quote_supports("Consola: N64", "Nintendo 64", coverage))
        self.assertFalse(QUALITY.hardware_quote_supports("Consola: GC, PC", "GameCube", coverage))
        self.assertTrue(QUALITY.hardware_quote_supports("another must-buy for the Genesis", "Sega Genesis", coverage))
        self.assertFalse(QUALITY.hardware_quote_supports("The tale quotes Genesis.", "Sega Genesis", coverage))
        manual_startup = "Set up the Genesis system and plug in Control Pad 1."
        self.assertTrue(QUALITY.hardware_quote_supports(manual_startup, "Sega Genesis", coverage, visually_reviewed_manual=True))
        self.assertFalse(QUALITY.hardware_quote_supports(manual_startup, "Sega Genesis", coverage))
        self.assertTrue(QUALITY.spanish_metadata_hardware_supports("Plataforma DS", "Nintendo DS", coverage))
        self.assertTrue(QUALITY.spanish_metadata_hardware_supports("Plataformas: Nintendo DS, PS2", "Nintendo DS", coverage))
        for quote in ("DS", "Otro juego tiene Plataforma DS", "No Plataforma DS", "Plataforma: no DS", "Plataforma: DS, PC", "Plataforma: DS, Unknown", "Plataforma: 3DS", "Plataforma: DS 8"):
            self.assertFalse(QUALITY.spanish_metadata_hardware_supports(quote, "Nintendo DS", coverage), quote)
        self.assertTrue(QUALITY.own_store_header_supports("Example\nAksys Games\nPS4", "PlayStation 4", "Example", "https://store.playstation.com/product/123"))
        self.assertFalse(QUALITY.own_store_header_supports("Other Game\nAksys Games\nPS4", "PlayStation 4", "Example", "https://store.playstation.com/product/123"))
        self.assertFalse(QUALITY.own_store_header_supports("Example\nAksys Games\nPS4", "PlayStation 4", "Example", "https://unrelated.example/"))
        self.assertEqual(QUALITY.supplemental_title_key("Detective Pikachu™ Returns"), QUALITY.supplemental_title_key("Detective Pikachu Returns"))
        self.assertTrue(QUALITY.japanese_hardware_game_statement("PlayStation Portable（以下，PSP）用音楽ゲーム", "PSP", coverage))
        self.assertFalse(QUALITY.japanese_hardware_game_statement("PlayStation Portable（以下，PSP）用音楽ゲーム 発売予定", "PSP", coverage))
        self.assertTrue(QUALITY.hardware_quote_supports("対応機種：ニンテンドー3DSTM／3DS LL", "Nintendo 3DS", coverage))
        self.assertFalse(QUALITY.hardware_quote_supports("対応機種：ニンテンドー3DSTM／3DS LL", "Nintendo DS", coverage))
        self.assertFalse(QUALITY.hardware_quote_supports("対応機種：ニンテンドー3DSTM／3DS LL 発売予定", "Nintendo 3DS", coverage))
        self.assertTrue(QUALITY.own_review_header_supports("PS Vita『ゲームアルファ 赤盤/青盤』", "PS Vita", "ゲームアルファ"))
        self.assertFalse(QUALITY.own_review_header_supports("PS Vita『ゲームアルファ 赤盤/青盤』", "PS Vita", "ゲームベータ"))
        self.assertTrue(QUALITY.substantial_source_text("プレイヤーは音楽に合わせてボタンを操作する。" * 60))
        self.assertFalse(QUALITY.substantial_source_text("ゲームタイトル" * 20))
        self.assertTrue(QUALITY.diacritic_title_alias("Lucha Libre AAA: Héroes del Ring", "Lucha Libre AAA: Heroes del Ring"))
        self.assertFalse(QUALITY.diacritic_title_alias("Lucha Libre AAA: Héroes del Ring", "Lucha Libre AAA: Heroes del Ring 2"))
        self.assertFalse(QUALITY.diacritic_title_alias("Pokémon", "Pocket Monsters"))

    def test_original_product_scope_requires_full_applied_snapshot_and_primary_relations(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            path = Path(directory) / "Q123.json"; data = json.loads(path.read_text())
            data["revisionWikitext"] = data["revisionWikitext"].replace("|platforms=[[Nintendo DS]]", "|platforms=[[Nintendo DS]], [[Nintendo Switch]]")
            data["revisionWikitextSha256"] = QUALITY.digest(data["revisionWikitext"]);path.write_text(json.dumps(data))
            original = game();original["consoleMetadataReview"] = {"reviewFile": "scripts/console-metadata-reviews.json", "entryId": original["id"],
                "sourceDescriptionSha256": QUALITY.digest(original["description"]), "originalIdentity": {"name": "Example", "year": 2000}, "originalFields": {"platforms": ["Nintendo DS"]}}
            selected, box, _ = QUALITY.source_record(original, [Path(directory)])
            proof = {"field": "platforms", "kind": "original-product-scope-review", "platforms": ["Nintendo DS"],
                     "sourceUrl": selected["sourceUrl"], "sourceRevision": selected["lastRevisionId"], "sourceSha256": selected["revisionWikitextSha256"],
                     "platformFieldSha256": QUALITY.digest(box["platforms"]), "releaseFieldSha256": QUALITY.digest(box["released"]),
                     "basis": "The raw field combines the original and a separately identified remaster.",
                     "originalSources": [{"sourceUrl": "https://publisher.example/original", "platforms": ["Nintendo DS"], "basis": "The original product was released on Nintendo DS."}],
                     "excludedReleases": [{"name": "Example Remastered", "platforms": ["Nintendo Switch"], "relationship": "separate-remaster", "sourceUrl": "https://publisher.example/remaster", "basis": "The publisher explicitly identifies the separate remaster of Example."}]}
            entry = {"id": original["id"], "name": "Example", "year": 2000, "sourceDescriptionSha256": QUALITY.digest(original["description"]),
                     "expectedFields": {"platforms": ["Nintendo DS"]}, "fields": {"platforms": ["Nintendo DS"]}, "evidence": [proof]}
            document = {"version": 1, "entries": [entry]}
            result = QUALITY.assess_game(original, [Path(directory)], metadata_reviews=document)
            hardware = result["sourceHardwareReview"]
            self.assertEqual(hardware["sourcePlatforms"], ["Nintendo DS", "Nintendo Switch"])
            self.assertEqual(hardware["effectivePlatforms"], ["Nintendo DS"])
            self.assertEqual(hardware["status"], "resolved-by-exact-original-product-scope-review")
            self.assertTrue(hardware["sourceHoldsBeforeOriginalProductScope"])
            self.assertTrue(result["quality"]["readyForAuthoring"])
            prepared = QUALITY.prepare_review_input(original, [Path(directory)], metadata_reviews=document)
            scope = next(source for source in prepared["sources"] if source["kind"] == "prior-original-product-scope-review")
            self.assertTrue(scope["metadataOnly"])
            self.assertIn("Example Remastered", scope["text"])
            frozen = copy.deepcopy(proof)
            for field, value in (("sourceSha256", "a" * 64), ("platformFieldSha256", "b" * 64), ("excludedReleases", []),
                                 ("originalSources", [{"sourceUrl": "https://en.wikipedia.org/wiki/Example", "platforms": ["Nintendo DS"], "basis": "Wiki alone is insufficient."}])):
                proof.clear();proof.update(copy.deepcopy(frozen));proof[field] = value
                self.assertIn("selected-source-console-hardware-missing-from-record", QUALITY.assess_game(original, [Path(directory)], metadata_reviews=document)["quality"]["holds"])
            proof.clear();proof.update(frozen)
            data["revisionWikitext"] = data["revisionWikitext"].replace("|released=2000", "|released=2000 (TBA for remaster)")
            data["revisionWikitextSha256"] = QUALITY.digest(data["revisionWikitext"]);path.write_text(json.dumps(data))
            selected, box, _ = QUALITY.source_record(original, [Path(directory)])
            proof.update(sourceSha256=selected["revisionWikitextSha256"], releaseFieldSha256=QUALITY.digest(box["released"]))
            result = QUALITY.assess_game(original, [Path(directory)], metadata_reviews=document)
            self.assertIn("selected-source-release-status-unresolved", result["quality"]["holds"])
            self.assertFalse(result["quality"]["readyForAuthoring"])
            # Separating a faithful PC remaster cannot hide a released core
            # PC counterpart from the console-exclusive collection contract.
            data["revisionWikitext"] = data["revisionWikitext"].replace("2000 (TBA for remaster)", "2000").replace("[[Nintendo Switch]]", "[[Windows]]")
            data["revisionWikitextSha256"] = QUALITY.digest(data["revisionWikitext"]);path.write_text(json.dumps(data))
            selected, box, _ = QUALITY.source_record(original, [Path(directory)])
            proof.update(sourceSha256=selected["revisionWikitextSha256"], releaseFieldSha256=QUALITY.digest(box["released"]), platformFieldSha256=QUALITY.digest(box["platforms"]))
            proof["excludedReleases"][0]["platforms"] = ["Windows"]
            original["consoleExclusivityReview"] = {"status": "not-console-exclusive"}
            self.assertIn("selected-source-reports-nonconsole-hardware", QUALITY.assess_game(original, [Path(directory)], metadata_reviews=document)["sourceHardwareReview"]["holds"])
            proof["excludedReleases"][0]["relationship"] = "separate-remake"
            self.assertNotIn("selected-source-reports-nonconsole-hardware", QUALITY.assess_game(original, [Path(directory)], metadata_reviews=document)["sourceHardwareReview"]["holds"])

    def test_pdf_extraction_uses_visible_frozen_text_and_rejects_sparse_scans(self):
        def pdf(lines):
            stream = ("BT /F1 12 Tf 50 750 Td " + " ".join("(" + line + ") Tj 0 -20 Td" for line in lines) + " ET").encode()
            objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                       b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
                       b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
                       b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
                       b"<< /Title (Unrelated metadata game) >>"]
            raw = b"%PDF-1.4\n";offsets = [0]
            for index, value in enumerate(objects, 1):
                offsets.append(len(raw));raw += str(index).encode() + b" 0 obj\n" + value + b"\nendobj\n"
            xref = len(raw);raw += b"xref\n0 7\n0000000000 65535 f \n"
            raw += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:])
            return raw + b"trailer\n<< /Size 7 /Root 1 0 R /Info 6 0 R >>\nstartxref\n" + str(xref).encode() + b"\n%%EOF\n"
        raw = pdf(["Example manual", "Platform: Nintendo DS"] + ["Players collect keys and rescue animals while solving puzzles across the island."] * 10)
        result = QUALITY.extract_supplemental_pdf(raw)
        self.assertEqual(result["title"], "Example manual")
        self.assertIn("pdftotext version", result["toolVersion"])
        self.assertIn("Platform: Nintendo DS", result["text"])
        self.assertNotIn("Unrelated metadata game", result["text"])
        with self.assertRaisesRegex(ValueError, "insufficient-readable-text"):
            QUALITY.extract_supplemental_pdf(pdf(["Example manual"]))
        with self.assertRaisesRegex(ValueError, "not-a-pdf"):
            QUALITY.extract_supplemental_pdf(b"<html>Example</html>")

    def test_reviewed_regional_title_alias_replays_own_pinned_assertion(self):
        with tempfile.TemporaryDirectory() as directory:
            cache(directory)
            data, box, _ = QUALITY.source_record(game(), [Path(directory)])
            raw = data["revisionWikitext"].replace("'''Example''' is a platform game.",
                "'''Example''' is a platform game. In North America it was retitled simply Regional Example.")
            data.update(revisionWikitext=raw, revisionWikitextSha256=QUALITY.digest(raw))
            intro = QUALITY.source_passages(data)[0]["text"]
            review = {"value": "Regional Example", "sourceUrl": data["sourceUrl"], "revisionId": data["lastRevisionId"],
                      "sourceSha256": data["revisionWikitextSha256"], "introductionSha256": QUALITY.digest(intro), "excerpt": intro}
            identity = {"reviewedTitleAlias": review}
            self.assertTrue(QUALITY.approved_wikipedia_title_alias(identity, game(), data, box, "Regional Example review", "manual-source-review"))
            self.assertFalse(QUALITY.approved_wikipedia_title_alias(identity, game(), data, box, "Regional Example review", "cited-source"))
            review["introductionSha256"] = "0" * 64
            self.assertFalse(QUALITY.approved_wikipedia_title_alias(identity, game(), data, box, "Regional Example review", "manual-source-review"))
            review["introductionSha256"] = QUALITY.digest(intro)
            review["excerpt"] = "Regional Example is a different game."
            self.assertFalse(QUALITY.approved_wikipedia_title_alias(identity, game(), data, box, "Regional Example review", "manual-source-review"))


if __name__ == "__main__":
    unittest.main()
