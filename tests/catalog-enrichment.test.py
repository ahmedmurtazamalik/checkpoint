"""Evidence-backed changes retain identity and measurements and reject stale claims."""
from pathlib import Path
import copy
import hashlib
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from catalog_enrichment import apply_catalog_enrichment, review_hash
from catalog_review_queue import matching_review, product_role_support, review_progress
from steam_desktop_release import native_desktop_release
from steam_product_reviews import (
    CONFIG_ALIAS_FIELDS, CONVICTION_CONFIG_NAME, CONVICTION_STORE_NAME, CORRECTED_FIELDS,
    REVIEW_PATH, VIDEO_FIELDS, apply_steam_product_reviews,
)


def game():
    return {'id': 'steam-42', 'steamId': 42, 'name': 'Fixture', 'year': 2020,
            'description': 'Players solve spatial puzzles.', 'tags': ['Adventure'],
            'platforms': ['Windows'], 'reviewCount': 1000, 'positive': 900, 'negative': 100,
            'rating': 90, 'popularity': .7}


def tag_review():
    return {'version': 1, 'checkedAt': '2026-11-20', 'entries': [{
        'id': 'steam-42', 'name': 'Fixture', 'year': 2020,
        'sourceDescriptionSha256': hashlib.sha256(game()['description'].encode()).hexdigest(),
        'originalTags': ['Adventure'], 'addTags': ['Puzzle'],
        'evidence': [{'tag': 'Puzzle', 'sourceUrl': 'https://example.com/fixture', 'excerpt': 'solve spatial puzzles'}]}]}


def platform_review():
    return {'version': 1, 'checkedAt': '2026-11-20', 'entries': [{
        'id': 'steam-42', 'name': 'Fixture', 'year': 2020, 'mode': 'add',
        'platforms': ['Nintendo Switch'], 'reason': 'Released console port.',
        'sources': [{'url': 'https://example.com/fixture', 'platforms': ['Nintendo Switch'], 'basis': 'Publisher lists the released Switch version.'}]}]}


class CatalogEnrichmentTests(unittest.TestCase):
    def test_steam_named_edition_date_requires_its_own_release_notice(self):
        record = game()
        original = copy.deepcopy(record)
        app_url = 'https://store.steampowered.com/api/appdetails?appids=42&cc=US&l=english'
        news_url = 'https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=42&count=100&maxlength=0'

        def capture(url, data):
            body = json.dumps(data)
            return {'url': url, 'response': body, 'sha256': hashlib.sha256(body.encode()).hexdigest()}

        announced = {'gid': '2', 'author': 'Publisher', 'url': 'https://example.com/launch',
                     'title': 'Fixture is out now!', 'date': 1640995200,
                     'feedname': 'steam_community_announcements'}
        relationship = {**announced, 'gid': '1', 'url': 'https://example.com/relationship',
                        'contents': 'Fixture is a Re-worked game from Prototype.', 'date': 1640995199}
        store = {'42': {'success': True, 'data': {'steam_appid': 42, 'name': 'Fixture', 'type': 'game',
                                                'release_date': {'coming_soon': False, 'date': 'May 7, 2020'}}}}
        news = {'appnews': {'appid': 42, 'newsitems': [announced, relationship]}}
        entry = {'id': 'steam-42', 'steamId': 42, 'kind': 'same-app-named-edition', 'checkedAt': '2026-12-01',
                 'sourceDescriptionSha256': hashlib.sha256(record['description'].encode()).hexdigest(),
                 'expectedPlatforms': ['Windows'],
                 'expectedFields': {'name': 'Fixture', 'year': 2020, 'releaseDate': None},
                 'fields': {'name': 'Fixture', 'year': 2022, 'releaseDate': '2022-01-01'},
                 'baseResponse': capture(app_url, store), 'publisherNews': capture(news_url, news),
                 'historicalProduct': {'name': 'Prototype', 'steamStoreReleaseDate': '2020-05-07'},
                 'namedEditionRelease': {'launchGid': '2', 'relationshipGid': '1', 'releaseDate': '2022-01-01',
                                         'launchUrl': announced['url'], 'relationshipUrl': relationship['url']},
                 'reason': 'The exact AppID shipped its named replacement two years after the prototype.'}
        ledger = {'version': 1, 'entries': [entry]}
        future = {**announced, 'title': 'Fixture is launching soon'}
        no_launch = {**news, 'appnews': {**news['appnews'], 'newsitems': [future, relationship]}}
        wrong_news = {**entry, 'publisherNews': capture(news_url, no_launch)}
        with self.assertRaisesRegex(ValueError, 'named replacement release'):
            apply_steam_product_reviews([record], {**ledger, 'entries': [wrong_news]})
        self.assertEqual(record, original)
        self.assertEqual(apply_steam_product_reviews([record], ledger), 1)
        self.assertEqual(apply_steam_product_reviews([record], ledger), 0)
        self.assertEqual(record['releaseDate'], '2022-01-01')
        self.assertEqual(record['steamProductReview']['historicalProduct']['name'], 'Prototype')
        self.assertEqual(record['reviewCount'], original['reviewCount'])
        self.assertTrue(matching_review(record, {**tag_review()['entries'][0], 'steamId': 42}))

    def test_steam_original_release_preserves_the_later_store_date_as_provenance(self):
        record = {**game(), 'cover': 'https://example.com/fixture.jpg'}
        before = copy.deepcopy(record)
        app_url = 'https://store.steampowered.com/api/appdetails?appids=42&cc=US&l=english'
        response = json.dumps({'42': {'success': True, 'data': {
            'steam_appid': 42, 'name': 'Fixture', 'type': 'game',
            'release_date': {'coming_soon': False, 'date': 'May 7, 2020'},
        }}})
        dates = {'year': 1994, 'storeReleaseDate': '2020-05-07', 'sources': [
            {'url': 'https://example.com/game', 'title': 'Publisher catalog',
             'excerpt': 'Fixture originally shipped in 1994.', 'rawSha256': 'b' * 64},
            {'url': 'https://example.org/game', 'title': 'Original retail review',
             'excerpt': 'Fixture arrived at retailers in 1994.', 'rawSha256': 'a' * 64},
        ]}
        entry = {'id': 'steam-42', 'steamId': 42, 'kind': 'same-app-original-release', 'checkedAt': '2026-12-01',
                 'sourceDescriptionSha256': hashlib.sha256(record['description'].encode()).hexdigest(),
                 'expectedPlatforms': ['Windows'],
                 'expectedFields': {'name': 'Fixture', 'year': 2020, 'releaseDate': None},
                 'fields': {'name': 'Fixture', 'year': 1994, 'releaseDate': None},
                 'baseResponse': {'url': app_url, 'response': response,
                                  'sha256': hashlib.sha256(response.encode()).hexdigest()},
                 'originalRelease': dates, 'reason': 'The store lists the later digital publication.'}
        ledger = {'version': 1, 'entries': [entry]}
        wrong = copy.deepcopy(ledger)
        wrong['entries'][0]['originalRelease']['sources'][1]['excerpt'] = 'Another Game released in 1994.'
        with self.assertRaisesRegex(ValueError, 'original release'):
            apply_steam_product_reviews([record], wrong)
        self.assertEqual(record, before)
        self.assertEqual(apply_steam_product_reviews([record], ledger), 1)
        self.assertEqual(apply_steam_product_reviews([record], ledger), 0)
        self.assertEqual(record['year'], 1994)
        self.assertEqual(record['steamProductReview']['originalRelease'], dates)
        self.assertEqual(record['cover'], before['cover'])
        self.assertTrue(matching_review(record, {**tag_review()['entries'][0], 'steamId': 42}))

    def test_steam_video_repair_binds_the_video_and_keeps_the_playable_parent(self):
        video = game()
        parent = {**game(), 'id': 'steam-43', 'steamId': 43}
        original = copy.deepcopy(video)
        original_parent = copy.deepcopy(parent)
        app_url = 'https://api.steamcmd.net/v1/info/42'
        store_url = 'https://store.steampowered.com/api/appdetails?appids=42&l=english'
        support_url = 'https://help.steampowered.com/en/wizard/HelpWithGame/?appid=42'
        news_url = 'https://store.steampowered.com/oldnews/?appids=43'
        cover_url = 'https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/42/header.jpg'
        raw_video = {'appid': '42', 'common': {'gameid': '42', 'name': 'Short Film', 'type': 'Video',
                                              'parent': '43', 'steam_release_date': '1600000000',
                                              'header_image': {'english': 'header.jpg'},
                                              'associations': {'0': {'type': 'developer', 'name': 'Studio'},
                                                               '1': {'type': 'publisher', 'name': 'Publisher'}}},
                     'config': {'videoid': '123'}}

        def capture(url, data):
            body = json.dumps(data)
            return {'url': url, 'response': body, 'sha256': hashlib.sha256(body.encode()).hexdigest()}

        before = {field: video.get(field) for field in VIDEO_FIELDS}
        after = {**before, 'name': 'Short Film', 'releaseDate': '2020-09-13', 'productType': 'Video',
                 'parentSteamId': 43, 'developer': 'Studio', 'publisher': 'Publisher', 'url': support_url,
                 'cover': cover_url, 'tags': ['Animation'], 'genres': ['Animation'], 'platforms': [], 'categories': [],
                 'positive': None, 'negative': None, 'reviewCount': None, 'rating': None, 'popularity': None}
        excerpt = 'The pack includes a bonus animated episode.'
        signature = hashlib.sha256(excerpt.encode()).hexdigest()
        entry = {'id': 'steam-42', 'steamId': 42, 'kind': 'parent-video', 'checkedAt': '2026-12-01',
                 'sourceDescriptionSha256': hashlib.sha256(video['description'].encode()).hexdigest(),
                 'expectedPlatforms': ['Windows'], 'expectedFields': before, 'fields': after,
                 'appInfo': capture(app_url, {'data': {'42': raw_video}, 'status': 'success'}),
                 'baseResponse': capture(store_url, {'42': {'success': True, 'data': {'steam_appid': 43,
                                                                                     'type': 'game', 'name': 'Fixture'}}}),
                 'coverEvidence': {'url': cover_url, 'sha256': 'b' * 64},
                 'productRoleEvidence': {'kind': 'animated-short', 'section': 'Publisher announcement',
                                         'url': news_url, 'supportUrl': support_url, 'excerpt': excerpt,
                                         'summary': 'Watch the bonus animated episode.',
                                         'sourceExcerptSha256': signature, 'sourceArtifactSha256': 'a' * 64},
                 'reason': 'The exact child is a video whose storefront response points to the playable parent.'}
        ledger = {'version': 1, 'entries': [entry]}
        mismatched = copy.deepcopy(ledger)
        mismatched['entries'][0]['baseResponse'] = capture(store_url, {'42': {'success': True, 'data': {
            'steam_appid': 24, 'type': 'game', 'name': 'Fixture'}}})
        with self.assertRaisesRegex(ValueError, 'bundled video'):
            apply_steam_product_reviews([video, parent], mismatched)
        self.assertEqual(video, original)
        self.assertEqual(apply_steam_product_reviews([video, parent], ledger), 1)
        self.assertEqual(apply_steam_product_reviews([video, parent], ledger), 0)
        self.assertEqual(video['steamProductReview']['originalDescription'], original['description'])
        self.assertEqual(video['steamProductReview']['originalFields'], before)
        self.assertEqual(parent, original_parent)

        title = 'Steam Support - Short Film'
        role = {'name': original['name'], 'year': original['year'], 'steamId': 42, 'parentSteamId': 43,
                'sourceDescriptionSha256': entry['sourceDescriptionSha256'], 'kind': 'published-video',
                'purpose': 'Watch the bonus episode.', 'reason': 'The publisher confirms the packaged film.',
                'sources': [{'url': support_url, 'section': 'Support title', 'excerpt': title,
                             'excerptSha256': hashlib.sha256(title.encode()).hexdigest()},
                            {'url': news_url, 'section': 'Publisher announcement', 'excerpt': excerpt,
                             'excerptSha256': signature}]}
        self.assertTrue(product_role_support(video, role))
        self.assertFalse(product_role_support(video, {**role, 'parentSteamId': 24}))
        self.assertFalse(product_role_support(video, {**role, 'sources': role['sources'][:1]}))
        self.assertFalse(product_role_support(original, role))

    def test_conviction_config_alias_requires_exact_valve_evidence_and_keeps_playable_parent(self):
        genre = ['Action']
        audience = {'source': 'wikidata-sitelinks', 'count': 25, 'score': .6}
        alias = {**game(), 'id': 'steam-33229', 'steamId': 33229, 'name': CONVICTION_STORE_NAME,
                 'year': 2010, 'genres': genre, 'crossPlatformAudience': audience,
                 'externalIds': {'steam': [33229, 33220], 'wikidata': 'Q907508',
                                 'igdbSlug': 'tom-clancy-s-splinter-cell-conviction'}}
        parent = {**game(), 'id': 'steam-33220', 'steamId': 33220, 'name': CONVICTION_STORE_NAME,
                  'year': 2010, 'genres': genre, 'platforms': ['Windows', 'Xbox 360']}
        original_alias, original_parent = copy.deepcopy((alias, parent))
        before = {field: alias.get(field) for field in CONFIG_ALIAS_FIELDS}
        after = {**before, 'name': CONVICTION_CONFIG_NAME, 'year': None, 'productType': 'Config',
                 'parentSteamId': 33220, 'developer': 'Ubisoft Montreal', 'publisher': 'Ubisoft',
                 'url': 'https://store.steampowered.com/app/33220/', 'genres': [], 'tags': [],
                 'platforms': [], 'categories': [], 'externalIds': {'steam': [33229]},
                 'crossPlatformAudience': None, 'positive': None, 'negative': None, 'reviewCount': None,
                 'rating': None, 'popularity': None}
        raw_alias = {'appid': '33229', 'common': {'gameid': '33229', 'type': 'Config',
                                                 'name': "Tom Clancy's Splinter Cell Conviction"},
                     'extended': {'developer': 'Ubisoft Montreal', 'publisher': 'Ubisoft'}}
        raw_parent = {
            'appid': '33220', 'common': {'gameid': '33220', 'type': 'game',
                                        'name': "Tom Clancy's Splinter Cell: Conviction"},
            'config': {'launch': {'0': {'executable': r'src\system\conviction_game.exe',
                                        'config': {'oslist': 'windows'}}}},
            'depots': {'33221': {'config': {'oslist': 'windows'}, 'manifests': {'public': {'gid': '123'}}},
                       '33229': {'config': {'oslist': 'windows', 'language': 'swedish'},
                                 'manifests': {'public': {'gid': '4023247615730998962', 'size': '36827'}}}},
        }
        commercial = {'steam_appid': 33220, 'type': 'game', 'name': CONVICTION_STORE_NAME,
                      'platforms': {'windows': True, 'mac': False, 'linux': False}}
        app_info_url = 'https://steamraw.com/api/app/{}/raw'
        store_url = 'https://store.steampowered.com/api/appdetails?appids={}&cc=us&l=en'

        def capture(url, data):
            body = json.dumps(data)
            return {'url': url, 'response': body, 'sha256': hashlib.sha256(body.encode()).hexdigest()}

        entry = {'id': alias['id'], 'steamId': 33229, 'kind': 'configuration-alias', 'checkedAt': '2026-12-01',
                 'sourceDescriptionSha256': hashlib.sha256(alias['description'].encode()).hexdigest(),
                 'expectedPlatforms': ['Windows'], 'expectedFields': before, 'fields': after,
                 'appInfo': capture(app_info_url.format(33229), raw_alias),
                 'parentAppInfo': capture(app_info_url.format(33220), raw_parent),
                 'baseResponse': capture(store_url.format(33229), {'33229': {'success': True, 'data': commercial}}),
                 'parentResponse': capture(store_url.format(33220), {'33220': {'success': True, 'data': commercial}}),
                 'reason': 'The exact configuration AppID serves the separate full-game product.'}
        ledger = {'version': 1, 'entries': [entry]}
        wrong_store = {'33229': {'success': True, 'data': {**commercial, 'steam_appid': 33229}}}
        altered_parent = copy.deepcopy(raw_parent)
        altered_parent['depots']['33229']['config'].pop('language')
        for change in (
            {'steamId': 33228},
            {'baseResponse': capture(store_url.format(33229), wrong_store)},
            {'parentAppInfo': capture(app_info_url.format(33220), altered_parent)},
            {'appInfo': capture(app_info_url.format(33229), {**raw_alias, 'config': raw_parent['config']})},
            {'appInfo': {**entry['appInfo'], 'sha256': '0' * 64}},
            {'fields': {**after, 'platforms': ['Windows']}},
            {'fields': {**after, 'reviewCount': 1000}},
        ):
            with self.subTest(change=tuple(change)), self.assertRaisesRegex(ValueError, 'configuration alias'):
                apply_steam_product_reviews([alias, parent], {'version': 1, 'entries': [{**entry, **change}]})
        with self.assertRaisesRegex(ValueError, 'playable parent'):
            apply_steam_product_reviews([alias], ledger)
        self.assertEqual(alias, original_alias)
        self.assertEqual(parent, original_parent)
        self.assertEqual(apply_steam_product_reviews([alias, parent], ledger), 1)
        self.assertEqual(apply_steam_product_reviews([alias, parent], ledger), 0)
        self.assertEqual(parent, original_parent)
        self.assertEqual(alias['steamProductReview']['originalFields'], before)
        self.assertEqual(alias['steamProductReview']['originalDescription'], original_alias['description'])
        self.assertEqual(alias['steamProductReview']['productRoleEvidence']['parentSwedishDepotId'], 33229)
        self.assertEqual(alias['externalIds'], {'steam': [33229]})
        self.assertEqual(apply_steam_product_reviews([original_alias], ledger, allow_missing=True), 1)

    def test_reviewed_tag_removal_retains_the_original_and_replays_exactly(self):
        original = {**game(), 'tags': ['Adventure', 'VR']}
        ledger = tag_review()
        entry = ledger['entries'][0]
        url = 'https://store.steampowered.com/app/42/'
        excerpt = 'The desktop application does not use a VR headset.'
        exclusion = {'tag': 'VR', 'sourceUrl': url, 'section': 'Product format', 'excerpt': excerpt,
                     'basis': 'The exact publisher describes the desktop-only viewing format.',
                     'sourceExcerptSha256': hashlib.sha256(excerpt.encode()).hexdigest()}
        entry.update(steamId=42, originalTags=original['tags'][:], removeTags=['VR'], tagExclusions=[exclusion],
                     queueReview={'scope': 'gameplay', 'objective': 'Solve the illustrated puzzle.',
                                  'objectiveSourceUrl': url, 'objectiveEvidence': 'Solve the illustrated puzzle.'})
        reviews = {'gameplay-reviews.json': ledger}
        record = copy.deepcopy(original)
        apply_catalog_enrichment([record], reviews)
        self.assertEqual(record['tags'], ['Adventure', 'Puzzle'])
        provenance = record['gameplayEnrichment']
        self.assertEqual(provenance['originalTags'], original['tags'])
        self.assertEqual(provenance['removedTags'], ['VR'])
        self.assertEqual(provenance['tagExclusions'], [exclusion])
        corrected = copy.deepcopy(record)
        apply_catalog_enrichment([record], reviews)
        self.assertEqual(record, corrected)

        for change in ({'sourceUrl': 'https://store.steampowered.com/app/24/'}, {'excerpt': 'An edited description.'}):
            invalid = copy.deepcopy(ledger)
            invalid['entries'][0]['tagExclusions'][0].update(change)
            unchanged = copy.deepcopy(original)
            with self.assertRaisesRegex(ValueError, 'gameplay tag exclusion evidence'):
                apply_catalog_enrichment([unchanged], {'gameplay-reviews.json': invalid})
            self.assertEqual(unchanged, original)
        stale = {**original, 'tags': ['VR', 'Adventure']}
        with self.assertRaisesRegex(ValueError, 'gameplay tag exclusion'):
            apply_catalog_enrichment([stale], reviews)

    def test_steam_doom_compilation_dates_the_default_build_and_retains_the_original(self):
        def capture(url, document):
            body = json.dumps(document)
            return {'url': url, 'response': body, 'sha256': hashlib.sha256(body.encode()).hexdigest()}

        title = 'DOOM + DOOM II'
        beta = 'previous-re-rerelease'
        release = 'https://slayersclub.bethesda.net/en-US/news/doom-doomii-release-notes'
        release_hash = '0bdac716a421db40a97d9f032b8c8e3c9b9fb53546b5acc1739591a91e4e975f'
        store_url = 'https://store.steampowered.com/app/2280/'
        app_info_url = 'https://steamraw.com/api/app/2280/raw'
        raw = {'appid': '2280', 'common': {'gameid': '2280', 'type': 'Game', 'name': title,
                                          'oslist': 'windows', 'steam_release_date': '1186183800'},
               'config': {'launch': {'0': {'executable': r'rerelease\DOOM.exe', 'config': {'osarch': '64'}},
                                     '1': {'executable': r'dosbox\launcher.exe', 'description': 'Launch DOS version'}}},
               'depots': {'branches': {'public': {'buildid': '10'},
                                      beta: {'buildid': '9', 'description': '2019 version of DOOM (1993)'}},
                          '2281': {'manifests': {'public': {'gid': '1', 'size': '100'},
                                                 beta: {'gid': '2', 'size': '99'}}}}}
        store = {'steam_appid': 2280, 'type': 'game', 'name': title,
                 'platforms': {'windows': True, 'mac': False, 'linux': False},
                 'release_date': {'coming_soon': False, 'date': 'Aug 3, 2007'},
                 'about_the_game': 'Now on the KEX engine. Includes Legacy of Rust.'}
        before = {'name': title, 'year': 2007, 'releaseDate': None, 'url': None,
                  'externalIds': {'steam': [2280], 'wikidata': 'Q189784', 'igdbSlug': 'doom'},
                  'crossPlatformSource': {'url': 'https://www.wikidata.org/wiki/Q189784'},
                  'crossPlatformAudience': {'source': 'wikidata-sitelinks', 'count': 56}}
        after = {**before, 'year': 2024, 'releaseDate': '2024-08-08', 'url': store_url,
                 'externalIds': {'steam': [2280]}, 'crossPlatformSource': None, 'crossPlatformAudience': None}
        platforms = ['Windows', 'Xbox One', 'Xbox Series X|S', 'PlayStation 4', 'PlayStation 5', 'Nintendo Switch']
        steam_game = {**game(), **before, 'id': 'steam-2280', 'steamId': 2280, 'platforms': platforms}
        entry = {'id': 'steam-2280', 'steamId': 2280, 'kind': 'same-app-compilation', 'checkedAt': '2026-12-01',
                 'reason': 'The public build is the 2024 compilation.', 'expectedPlatforms': platforms,
                 'sourceDescriptionSha256': hashlib.sha256(steam_game['description'].encode()).hexdigest(),
                 'expectedFields': before, 'fields': after, 'appInfo': capture(app_info_url, raw),
                 'baseResponse': capture('https://store.steampowered.com/api/appdetails?appids=2280&cc=us&l=en',
                                         {'2280': {'data': store, 'success': True}}),
                 'compilationRelease': {'url': release, 'date': '2024-08-08', 'dateKind': 'release-date',
                                        'sha256': release_hash},
                 'historicalProduct': {'name': 'DOOM', 'releaseDate': '1993-12-10', 'platforms': ['DOS'],
                                       'releaseSourceUrl': 'https://bethesda.net/en-ZA/news/doom-turns-22',
                                       'dosSourceUrl': 'https://doom.bethesda.net/en-US/doom_doomii',
                                       'accessSourceUrl': 'https://help.bethesda.net/app/answers/detail/a_id/66400',
                                       'steamStoreReleaseDate': '2007-08-03', 'steamBetaBranch': beta},
                 'playEvidence': {'url': release, 'section': 'Legacy of Rust',
                                  'summary': 'Play two new episodes including new weapons and enemies.', 'sha256': release_hash}}
        ledger = {'version': 1, 'entries': [entry]}
        original = copy.deepcopy(steam_game)
        raw['config']['launch']['0']['executable'] = raw['config']['launch']['1']['executable']
        wrong_launcher = {'version': 1, 'entries': [{**entry, 'appInfo': capture(app_info_url, raw)}]}
        with self.assertRaisesRegex(ValueError, 'exact default release'):
            apply_steam_product_reviews([steam_game], wrong_launcher)
        self.assertEqual(steam_game, original)
        self.assertEqual(apply_steam_product_reviews([steam_game], ledger), 1)
        self.assertEqual(apply_steam_product_reviews([steam_game], ledger), 0)
        self.assertEqual(steam_game['year'], 2024)
        self.assertEqual(steam_game['externalIds'], {'steam': [2280]})
        self.assertEqual(steam_game['reviewCount'], original['reviewCount'])
        self.assertEqual(steam_game['steamProductReview']['originalFields'], before)
        self.assertEqual(steam_game['steamProductReview']['historicalProduct']['releaseDate'], '1993-12-10')
        self.assertTrue(matching_review(steam_game, {**entry, 'name': title, 'year': 2007}))
        partial = copy.deepcopy(original)
        partial['crossPlatformAudience']['score'] = .5
        self.assertEqual(apply_steam_product_reviews([partial], ledger), 1)
        self.assertEqual(apply_steam_product_reviews([partial], ledger), 0)
        self.assertEqual(partial['steamProductReview']['originalFields']['crossPlatformAudience']['score'], .5)

    def test_steam_dlc_correction_preserves_the_misattributed_review_values_with_the_source(self):
        ledger = json.loads(REVIEW_PATH.read_text())
        entry = next(row for row in ledger['entries'] if row['id'] == 'steam-24043')
        ledger['entries'] = [entry]
        steam_game = {'id': entry['id'], 'steamId': entry['steamId'], **copy.deepcopy(entry['expectedFields']),
                      'description': 'Frozen parent product prose', 'platforms': entry['expectedPlatforms']}
        entry['sourceDescriptionSha256'] = hashlib.sha256(steam_game['description'].encode()).hexdigest()
        original = copy.deepcopy(steam_game)
        wrong_parent = copy.deepcopy(ledger)
        wrong_parent['entries'][0]['baseResponse']['appId'] += 1
        with self.assertRaisesRegex(ValueError, 'base-game response'):
            apply_steam_product_reviews([steam_game], wrong_parent)
        self.assertEqual(steam_game, original)
        self.assertEqual(apply_steam_product_reviews([steam_game], ledger), 1)
        self.assertEqual(apply_steam_product_reviews([steam_game], ledger), 0)
        self.assertEqual(steam_game['description'], original['description'])
        self.assertEqual(steam_game['productType'], 'DLC')
        self.assertIsNone(steam_game['reviewCount'])
        self.assertEqual(steam_game['steamProductReview']['originalFields']['reviewCount'], original['reviewCount'])
        unchanged_receipt = {**entry, 'name': original['name'], 'year': original['year']}
        self.assertTrue(matching_review(steam_game, unchanged_receipt))
        self.assertFalse(matching_review(steam_game, {**unchanged_receipt, 'steamId': 24010}))

    def test_steam_double_pack_uses_the_two_standalone_games(self):
        ledger = json.loads(REVIEW_PATH.read_text())
        ledger['entries'] = [entry for entry in ledger['entries'] if entry['steamId'] in {37400, 37420}]
        self.assertEqual(len(ledger['entries']), 2)
        originals = []
        for entry in ledger['entries']:
            originals.append({'id': entry['id'], 'steamId': entry['steamId'], **copy.deepcopy(entry['expectedFields']),
                              'description': 'Frozen shared bundle prose', 'platforms': entry['expectedPlatforms']})
            entry['sourceDescriptionSha256'] = hashlib.sha256(originals[-1]['description'].encode()).hexdigest()
        wrong_executable = copy.deepcopy(ledger)
        wrong_executable['entries'][0]['executable'] = wrong_executable['entries'][1]['executable']
        games = copy.deepcopy(originals)
        with self.assertRaisesRegex(ValueError, 'independent game'):
            apply_steam_product_reviews(games, wrong_executable)
        self.assertEqual(games, originals)
        self.assertEqual(apply_steam_product_reviews(games, ledger), 2)
        self.assertEqual({game['name']: game['year'] for game in games},
                         {'Time Gentlemen, Please!': 2009, 'Ben There, Dan That!': 2008})
        for game, original in zip(games, originals):
            self.assertIsNone(game['reviewCount'])
            self.assertEqual(game['steamProductReview']['originalFields']['reviewCount'], original['reviewCount'])

    def test_steam_hidden_condition_zero_bundle_binds_both_games_and_native_launches(self):
        def capture(url, data):
            body = json.dumps(data)
            return {'url': url, 'response': body, 'sha256': hashlib.sha256(body.encode()).hexdigest()}

        base_title = 'Counter-Strike: Condition Zero'
        title = base_title + ' Deleted Scenes'
        roles = {'developer': 'Valve', 'publisher': 'Valve'}
        platforms = ['Windows', 'macOS', 'Linux']
        launch = {str(index): {'config': {'oslist': os_name}, 'executable': exe,
                               'arguments': '-steam -game czeror'}
                  for index, (os_name, exe) in enumerate((('windows', 'hl.exe'),
                                                          ('macos', 'hl.sh'), ('linux', 'hl.sh')))}
        def content(gid):
            return {'manifests': {'public': {'gid': gid}}}

        raw = {'appid': '100', 'common': {'gameid': '100', 'name': title, 'type': 'Game',
               'oslist': 'windows,macos,linux', 'header_image': {'english': 'header.jpg'},
               'category': {'category_62': '1'}, 'store_tags': {'0': '19'},
               'associations': {role: {'type': role, 'name': name} for role, name in roles.items()}},
               'extended': {**roles, 'visibleonlywhensubscribed': '1', 'dependantonapp': '70',
                            'purchasedisabledreason': '#Steam_CZDeletedScenesMustBeBoughtWithCZ',
                            'gamedir': 'czeror', 'primarycache': '101'},
               'config': {'installdir': 'Half-Life', 'launch': launch},
               'depots': {'101': content('7000'), **{depot: {'depotfromapp': '70', 'config': {'oslist': os_name}}
                          for depot, os_name in [('2', 'windows'), ('8', 'linux'), ('9', 'macos')]}}}
        base_raw = {'appid': '80', 'common': {'gameid': '80', 'name': base_title},
                    'extended': {'gamedir': 'czero', 'primarycache': '81'},
                    'config': {'launch': {'0': {'arguments': '-steam -game czero'}}},
                    'depots': {'81': content('8000')}}
        store = {'100': {'success': True, 'data': {'steam_appid': 80, 'name': base_title, 'type': 'game',
                 'platforms': {'windows': True, 'mac': True, 'linux': True}}}}
        cover = 'https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/100/header.jpg'
        url = 'https://steamcommunity.com/app/100/'
        credits = {'developer': ('Ritual Entertainment', 'https://www.cgwmuseum.org/galleries/issues/cgw_234.pdf#page=37'),
                   'publisher': ('Sierra Entertainment', 'https://web.archive.org/web/20030603182506id_/http://www.cs-conditionzero.com/overview.html')}
        original = {**game(), 'id': 'steam-100', 'steamId': 100, 'name': base_title, 'year': 2004,
                    **roles, 'platforms': platforms, 'description': 'Imported base game description.'}
        entry = {'id': 'steam-100', 'steamId': 100, 'kind': 'bundled-standalone-game',
                 'reason': 'Exact AppID has a separate bundled play mode.', 'checkedAt': '2026-12-01',
                 'expectedPlatforms': platforms,
                 'expectedFields': {field: original.get(field) for field in CORRECTED_FIELDS},
                 'sourceDescriptionSha256': hashlib.sha256(original['description'].encode()).hexdigest(),
                 'fields': dict.fromkeys(CORRECTED_FIELDS) | {'name': title, 'year': 2004,
                    'productType': 'game', 'developer': 'Ritual Entertainment', 'publisher': 'Sierra Entertainment',
                    'tags': ['Action', 'Singleplayer'], 'categories': ['Single-player', 'Family Sharing'],
                    'cover': cover, 'url': url},
                 'appInfo': capture('https://steamraw.com/api/app/100/raw', raw),
                 'baseResponse': capture('https://store.steampowered.com/api/appdetails?appids=100&l=english&cc=us', store)
                    | {'requestedAppId': 100, 'appId': 80, 'type': 'game', 'name': base_title, 'platforms': platforms},
                 'packageEvidence': {'url': 'https://steamdb.info/sub/7/apps/', 'packageId': 7,
                    'appIds': [10, 80, 100], 'app100ContentDepotId': 101},
                 'sharedEngineEvidence': {'engineAppId': 70,
                    'baseAppInfo': capture('https://steamraw.com/api/app/80/raw', base_raw),
                    'contentManifest': {'url': 'https://steamdb.info/depot/101/', 'manifestId': '7000', 'depotId': 101,
                       'files': ['czeror/liblist.gam', *[f'czeror/{path}.{extension}'
                                  for path in ('cl_dlls/client', 'dlls/cz') for extension in ('dll', 'dylib', 'so')]]}},
                 'playEvidence': {'url': 'https://valvearchive.com/Games/DeletedScenes.pdf',
                    'section': 'Chapter 6: Condition Zero: Deleted Scenes', 'summary': 'Complete scripted solo missions.',
                    'sha256': 'a' * 64},
                 'coverEvidence': {'url': cover, 'sourceUrl': url, 'basis': 'Exact game header.', 'sha256': 'b' * 64},
                 'originalCredits': {role: {'name': name, 'url': source, 'basis': 'Historical credit.', 'sha256': 'c' * 64}
                                     for role, (name, source) in credits.items()},
                 'originalRelease': {'url': 'https://store.steampowered.com/oldnews/252?l=english',
                    'date': '2004-03-29', 'dateKind': 'available-by'}}
        commercial = {'id': 'steam-80', 'steamId': 80, 'name': base_title}
        current = copy.deepcopy(original)
        for rejected_key, expression in [
            ('package', 'hidden game and its purchase'), ('alias', 'hidden game and its purchase'),
            ('launch', 'distinct native Deleted Scenes launch'), ('credit', 'historical profile')
        ]:
            with self.subTest(rejected_key=rejected_key):
                bad = copy.deepcopy(entry)
                if rejected_key == 'package':
                    bad['packageEvidence']['appIds'].remove(100)
                elif rejected_key == 'alias':
                    wrong_store = copy.deepcopy(store)
                    wrong_store['100']['data']['steam_appid'] = 100
                    bad['baseResponse'].update(capture(entry['baseResponse']['url'], wrong_store))
                elif rejected_key == 'launch':
                    wrong_app = copy.deepcopy(raw)
                    wrong_app['config']['launch']['2']['arguments'] = '-steam -game czero'
                    bad['appInfo'] = capture(entry['appInfo']['url'], wrong_app)
                else:
                    bad['fields']['publisher'] = 'Valve'
                with self.assertRaisesRegex(ValueError, expression):
                    apply_steam_product_reviews([current, commercial], {'version': 1, 'entries': [bad]})
                self.assertEqual(current, original)
        ledger = {'version': 1, 'entries': [entry]}
        self.assertEqual(apply_steam_product_reviews([current, commercial], ledger), 1)
        self.assertEqual(apply_steam_product_reviews([current, commercial], ledger), 0)
        self.assertEqual(commercial, {'id': 'steam-80', 'steamId': 80, 'name': base_title})
        self.assertEqual(current['name'], title)
        self.assertEqual(current['description'], original['description'])
        self.assertEqual(current['steamProductReview']['steamCredits'], roles)
        self.assertEqual(current['steamProductReview']['originalCredits'], entry['originalCredits'])
        self.assertTrue(matching_review(current, {**entry, 'name': base_title, 'year': 2004}))

    def test_wasteland_shared_store_identifies_original_and_separate_directors_cut(self):
        def capture(url, data):
            body = json.dumps(data)
            return {'url': url, 'response': body, 'sha256': hashlib.sha256(body.encode()).hexdigest()}

        launchers = {'windows': r'Build\WL2.exe', 'macos': r'OSX\WL2.app\Contents\MacOS\WL2',
                     'linux': r'Linux\WL2'}
        roles = {'developer': 'inXile Entertainment', 'publisher': 'inXile Entertainment'}
        platforms = ['Windows', 'macOS', 'Linux']
        title, cut_title = 'Wasteland 2', "Wasteland 2: Director's Cut"

        def app_info(app_id, name, timestamp):
            return {'appid': str(app_id), 'common': {'gameid': str(app_id), 'name': name, 'type': 'Game',
                    'releasestate': 'released', 'steam_release_date': timestamp,
                    'oslist': ','.join(launchers), 'associations': {
                        role: {'type': role, 'name': credit} for role, credit in roles.items()}},
                    'extended': roles | {'state': 'eStateComingSoonNoPreload'},
                    'config': {'installdir': name.replace(':', ''), 'launch': {str(index): {'executable': exe,
                               'config': {'oslist': os_name}} for index, (os_name, exe) in enumerate(launchers.items())}},
                    'depots': {'branches': {'public': {'buildid': str(app_id)}},
                               **{str(depot): {'config': {'oslist': os_name}, 'manifests': {
                                  'public': {'gid': str(depot), 'size': '100'}}}
                                  for depot, os_name in enumerate(launchers, app_id + 1)}}}

        original_info = app_info(240760, title, '1411109640')
        cut_info = app_info(404730, cut_title, '1444755600')
        alias = {'success': True, 'data': {'steam_appid': 240760, 'name': cut_title, 'type': 'game',
                 'packages': [79408], 'release_date': {'coming_soon': False, 'date': 'Sep 18, 2014'},
                 'platforms': {'windows': True, 'mac': True, 'linux': True}}}
        store_url = 'https://store.steampowered.com/api/appdetails?appids={}&cc=us&l=en'
        app_url = 'https://steamraw.com/api/app/{}/raw'
        manual_root = 'https://cdn.akamai.steamstatic.com/steam/apps/240760/manuals/'
        header = 'https://web.archive.org/web/20140714025111id_/http://cdn.akamai.steamstatic.com/steam/apps/240760/header.jpg'
        old_store = 'https://web.archive.org/web/20140920224342id_/http://store.steampowered.com:80/app/240760/?'
        original = game() | {'id': 'steam-240760', 'steamId': 240760, 'name': cut_title, 'year': 2014,
                             'platforms': platforms, 'categories': ['Single-player'], **roles}
        expected = {field: original.get(field) for field in CORRECTED_FIELDS}
        entry = {'id': original['id'], 'steamId': 240760, 'kind': 'bundled-standalone-game',
                 'reason': 'The store purchase grants both separately installed games.', 'checkedAt': '2026-12-01',
                 'sourceDescriptionSha256': hashlib.sha256(original['description'].encode()).hexdigest(),
                 'expectedFields': expected, 'expectedPlatforms': platforms,
                 'fields': dict.fromkeys(CORRECTED_FIELDS) | {'name': title, 'year': 2014,
                    'releaseDate': '2014-09-19', 'productType': 'game', **roles, 'tags': original['tags'],
                    'categories': original['categories'], 'cover': header, 'url': 'https://steamcommunity.com/app/240760/'},
                 'appInfo': capture(app_url.format(240760), original_info),
                 'baseResponse': capture(store_url.format(240760), {'240760': alias}),
                 'pairedStoreEvidence': {
                     'siblingAppInfo': capture(app_url.format(404730), cut_info),
                     'siblingResponse': capture(store_url.format(404730), {'404730': alias}),
                     'publisherBundleNotice': {'url': 'https://store.steampowered.com/oldnews/?appgroupname=Wasteland+2&appids=240760&feed=steam_community_announcements',
                                               'siblingInstallUri': 'steam://install/404730', 'sha256': 'a' * 64},
                     'referenceGuide': {'url': manual_root + 'Wasteland2_ReferenceCard_2014-04-16.pdf?t=1400616985',
                                        'sha256': 'a' * 64}},
                 'packageEvidence': {'url': 'https://steamdb.info/sub/79408/apps/', 'packageId': 79408,
                                     'appIds': [240760, 404730]},
                 'originalRelease': {'url': 'https://store.steampowered.com/news/posts/?appids=240760&enddate=1418675468&feed=steam_community_announcements',
                                     'date': '2014-09-19', 'dateKind': 'release-date', 'sha256': 'a' * 64},
                 'playEvidence': {'url': manual_root + 'Wasteland_2_Ranger_Field_Manual.pdf', 'section': 'Combat',
                                  'summary': 'Command a squad of Desert Rangers in turn-based combat.', 'sha256': 'a' * 64},
                 'coverEvidence': {'url': header, 'sourceUrl': old_store, 'basis': 'The original title appears on the 2014 header.',
                                   'sha256': '3bb4ab829d930aee74391411bd2e9dbff4100243072e2c985499bb9c55e70aae'}}
        sibling = {'id': 'steam-404730', 'steamId': 404730, 'name': cut_title, 'platforms': platforms}
        games = [copy.deepcopy(original), copy.deepcopy(sibling)]
        wrong_alias, missing_depot, borrowed_manifest, updated_cover = [copy.deepcopy(entry) for _ in range(4)]
        wrong_game = copy.deepcopy(alias)
        wrong_game['data']['steam_appid'] = 404730
        wrong_alias['pairedStoreEvidence']['siblingResponse'] = capture(store_url.format(404730), {'404730': wrong_game})
        wrong_info = copy.deepcopy(cut_info)
        wrong_info['depots']['404732']['manifests']['public']['size'] = '0'
        missing_depot['pairedStoreEvidence']['siblingAppInfo'] = capture(app_url.format(404730), wrong_info)
        wrong_info = copy.deepcopy(cut_info)
        wrong_info['depots']['404731']['manifests']['public']['gid'] = '240761'
        borrowed_manifest['pairedStoreEvidence']['siblingAppInfo'] = capture(app_url.format(404730), wrong_info)
        current_cover = 'https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/240760/header.jpg'
        updated_cover['coverEvidence']['url'] = updated_cover['fields']['cover'] = current_cover
        for bad, expression in [(wrong_alias, 'shared purchase'), (missing_depot, 'exact native release'),
                                (borrowed_manifest, 'shares original and Director'), (updated_cover, 'archived original artwork')]:
            with self.subTest(expression=expression), self.assertRaisesRegex(ValueError, expression):
                apply_steam_product_reviews(games, {'version': 1, 'entries': [bad]})
            self.assertEqual(games, [original, sibling])

        ledger = {'version': 1, 'entries': [entry]}
        self.assertEqual(apply_steam_product_reviews(games, ledger), 1)
        self.assertEqual(apply_steam_product_reviews(games, ledger), 0)
        self.assertEqual(games[1], sibling)
        corrected = games[0]
        self.assertEqual(corrected['name'], title)
        self.assertEqual(corrected['releaseDate'], '2014-09-19')
        self.assertEqual(corrected['description'], original['description'])
        self.assertEqual(corrected['tags'], original['tags'])
        self.assertEqual(corrected['categories'], original['categories'])
        self.assertEqual(corrected['steamProductReview']['originalFields']['reviewCount'], original['reviewCount'])
        self.assertIn(old_store, corrected['steamProductReview']['sourceUrls'])
        self.assertTrue(matching_review(corrected, {**entry, 'name': cut_title, 'year': 2014}))

    def test_current_steam_linux_addition_requires_exact_app_and_native_public_depot(self):
        def capture(url, response):
            body = json.dumps(response)
            return {'url': url, 'body': body, 'sha256': hashlib.sha256(body.encode()).hexdigest()}

        store = 'https://store.steampowered.com/api/appdetails?appids=42&l=english'
        app_info = 'https://steamraw.com/api/app/42/raw'
        reviewed = {'checkedAt': '2026-11-20', 'platform': 'Linux', 'depotId': 43, 'manifestId': '123', 'buildId': '456',
                    'launchIndex': 0, 'executable': 'bin/game',
                    'store': capture(store, {'42': {'success': True, 'data': {'steam_appid': 42, 'platforms': {'linux': True}}}})}
        app_payload = {'appid': '42', 'common': {'oslist': 'windows,linux'},
                       'depots': {'branches': {'public': {'buildid': '456'}},
                                  '43': {'config': {'oslist': 'linux'}, 'manifests': {'public': {'gid': '123'}}}},
                       'config': {'launch': {'0': {'executable': 'bin/game', 'config': {'oslist': 'linux'}}}}}
        reviewed['appInfo'] = capture(app_info, app_payload)
        ledger = platform_review()
        row = ledger['entries'][0]
        row.update(mode='replace', expectedPlatforms=['Windows'], platforms=['Windows', 'Linux'],
                   nativeSteamDesktopRelease=reviewed,
                   sources=[{'url': store, 'platforms': ['Windows', 'Linux'], 'basis': 'Exact current release and native depot.'}])
        before = game()
        after = copy.deepcopy(before)
        apply_catalog_enrichment([after], {'platform-reviews.json': ledger})
        self.assertEqual(after['platforms'], ['Windows', 'Linux'])
        self.assertEqual(after['metadataEnrichment']['originalPlatforms'], ['Windows'])
        self.assertEqual(after['metadataEnrichment']['platformReviews'][0]['nativeSteamDesktopRelease']['depotId'], 43)
        app_payload['config']['launch']['0']['executable'] = 'game.exe'
        reviewed.update(executable='game.exe', appInfo=capture(app_info, app_payload))
        with self.assertRaisesRegex(ValueError, 'lacks the claimed Linux package'):
            apply_catalog_enrichment([before], {'platform-reviews.json': ledger})
        self.assertEqual(before, game())

    def test_shared_linux_depot_requires_matching_public_manifest_and_runtime(self):
        def capture(url, payload):
            body = json.dumps(payload)
            return {'url': url, 'body': body, 'sha256': hashlib.sha256(body.encode()).hexdigest()}

        date = '2026-12-01'
        executable = 'linux/Game'
        manifest_url = 'https://steamdb.info/depot/43/'
        snapshot = {'url': manifest_url, 'retrievedAt': date, 'depotId': 43,
                    'buildId': '1001', 'manifestId': '1002',
                    'metadata': ['L10: Depot ID | 43', 'L11: Build ID | 【8†1001】',
                                 'L20: Displaying manifest 1002 dated 2026-11-20'],
                    'rows': ['L200: linux/Game | | 100 KiB', 'L201: linux/jre/bin/java | | 10 KiB']}
        review = {'platform': 'Linux', 'checkedAt': date, 'buildId': '1001', 'manifestId': '1002',
                  'depotId': 43, 'launchIndex': '0', 'executable': executable,
                  'store': capture('https://store.steampowered.com/api/appdetails?appids=42', {'42': {
                      'success': True, 'data': {'steam_appid': 42, 'platforms': {'linux': True}}}}),
                  'appInfo': capture('https://steamraw.com/api/app/42/raw', {
                      'appid': '42', 'common': {'oslist': 'windows,linux'},
                      'depots': {'branches': {'public': {'buildid': '1001'}},
                                 '43': {'manifests': {'public': {'gid': '1002'}}}},
                      'config': {'launch': {'0': {'executable': executable, 'config': {'oslist': 'linux'}}}}}),
                  'sharedDepotFiles': capture(manifest_url, snapshot)}
        self.assertIn(manifest_url, native_desktop_release(review, 42, date)['sources'])
        for altered in ({**snapshot, 'manifestId': '3'}, {**snapshot, 'rows': snapshot['rows'][:1]}):
            with self.assertRaisesRegex(ValueError, 'lacks the claimed Linux package'):
                native_desktop_release({**review, 'sharedDepotFiles': capture(manifest_url, altered)}, 42, date)

    def test_full_platform_review_preserves_the_exact_earlier_add_receipt(self):
        receipt = platform_review()
        initial = receipt['entries'][0]
        replacement = copy.deepcopy(initial)
        replacement.update(mode='replace', platforms=['Windows', 'Nintendo Switch'],
                           supersedes=review_hash(initial), checkedAt='2026-12-01')
        replacement['sources'][0]['platforms'] = ['Windows', 'Nintendo Switch']
        receipt['entries'].append(replacement)

        record = game()
        apply_catalog_enrichment([record], {'platform-reviews.json': receipt})
        history = record['metadataEnrichment']['platformReviews']
        self.assertEqual([row['mode'] for row in history], ['add', 'replace'])
        self.assertEqual(history[0]['sources'], initial['sources'])
        self.assertEqual(record['platforms'], ['Windows', 'Nintendo Switch'])

        replacement['supersedes'] = 'different-prior-receipt'
        unmodified = game()
        with self.assertRaisesRegex(ValueError, 'Invalid superseding enrichment'):
            apply_catalog_enrichment([unmodified], {'platform-reviews.json': receipt})
        self.assertEqual(unmodified, game())

    def test_queue_uses_preserved_identity_after_an_exact_year_correction(self):
        record = game()
        entry = tag_review()['entries'][0]
        record['year'] = 2021
        self.assertFalse(matching_review(record, entry))

        record['consoleMetadataReview'] = {
            'entryId': record['id'], 'sourceDescriptionSha256': entry['sourceDescriptionSha256'],
            'originalIdentity': {'name': record['name'], 'year': 2020},
            'originalFields': {'year': 2020},
        }
        self.assertTrue(matching_review(record, entry))
        record['description'] = 'A different profile.'
        self.assertFalse(matching_review(record, entry))

    def test_profile_queue_retains_unresolved_dimensions_and_unsupported_removals(self):
        record = game()
        record['tags'].append('Puzzle')
        backlog = {'version': 1, 'claims': {
            'console-profile': {},
            'gameplay': {'steam-42': 'source-gap'},
            'release-platform': {'steam-42': {'reason': 'mixed release', 'platforms': ['Windows', 'Xbox 360']}},
        }}
        gameplay = tag_review()
        release = platform_review()
        tag_receipt = gameplay['entries'][0]
        release_receipt = release['entries'][0]
        release_receipt.update(mode='replace', platforms=['Windows'], queueReview=['release-platform'],
                               sourceDescriptionSha256=tag_receipt['sourceDescriptionSha256'])
        release_source = release_receipt['sources'][0]
        release_source['platforms'] = ['Windows']
        reviews = {'gameplay-reviews.json': gameplay, 'platform-reviews.json': release}

        progress = review_progress(backlog, [record], reviews, [])
        self.assertEqual(progress['openOtherProfiles'], 1)
        self.assertEqual(len(progress['records']['steam-42']['pending']), 2)

        backlog['acceptedReviewGaps'] = {'gameplay': ['steam-42']}
        progress = review_progress(backlog, [record], reviews, [])
        self.assertEqual(progress['openClaims'], {'release-platform': 1})
        self.assertEqual(progress['records']['steam-42']['acceptedGaps'], {'gameplay': 'source-gap'})
        self.assertEqual(progress['completedProfiles'], 0)

        backlog['acceptedReviewGaps']['release-platform'] = ['steam-42']
        progress = review_progress(backlog, [record], reviews, [])
        self.assertEqual(progress['completedProfiles'], 1)
        self.assertEqual(progress['reviewedProfiles'], 0)
        self.assertEqual(progress['records']['steam-42']['reviewStatus'], 'complete')
        del backlog['acceptedReviewGaps']

        tag_receipt['queueReview'] = dict(scope='gameplay', objective='Solve spatial puzzles.',
                                        objectiveSourceUrl='https://example.com/fixture',
                                        objectiveEvidence='Players solve spatial puzzles.')
        progress = review_progress(backlog, [record], reviews, [])
        self.assertEqual(progress['openClaims'], {'release-platform': 1})

        release_source['excludedPlatforms'] = ['Xbox 360']
        progress = review_progress(backlog, [record], reviews, [])
        self.assertEqual(progress['reviewedProfiles'], 1)
        self.assertEqual(progress['openOtherProfiles'], 0)

    def test_legacy_review_can_close_without_verifying_missing_evidence(self):
        identity = 'wikidata-Q42'
        other = 'wikidata-Q43'
        backlog = {'version': 1, 'completedLegacyConsoleReviews': [identity], 'claims': {
            'console-profile': {identity: True, other: True},
        }}
        games = [{'id': value, 'name': value, 'platforms': ['NES']} for value in (identity, other)]
        reviews = {'gameplay-reviews.json': {'entries': []}, 'platform-reviews.json': {'entries': []}}
        progress = review_progress(backlog, games, reviews, [])
        self.assertEqual(progress['completedLegacyConsoleReviews'], 1)
        self.assertEqual(progress['reviewedProfiles'], 0)
        self.assertEqual(progress['openConsoleProfiles'], 1)
        self.assertEqual(progress['openClaims'], {'console-profile': 1})
        completed = progress['records'][identity]
        self.assertEqual(completed['reviewStatus'], 'complete')
        self.assertEqual(completed['acceptedGaps'], {'console-profile': True})
        self.assertEqual(completed['reviewed'], [])
        self.assertNotIn('metadataQuality', games[0])

    def test_product_role_evidence_closes_only_the_gameplay_claim(self):
        record = game()
        record['description'] = 'A tool for designing rooms.'
        identity = record['id']
        backlog = {'version': 1, 'claims': {
            'console-profile': {},
            'gameplay': {identity: 'source-gap'},
            'release-platform': {identity: {'reason': 'release-gap', 'platforms': ['Windows']}},
        }}
        excerpt = 'Draw and visualize floor plans.'
        receipt = {'name': record['name'], 'year': record['year'], 'steamId': record['steamId'],
                   'sourceDescriptionSha256': hashlib.sha256(record['description'].encode()).hexdigest(),
                   'kind': 'software-tool', 'purpose': 'Interior design', 'reason': 'The product is a floor-plan editor.',
                   'sources': [{'url': 'https://store.steampowered.com/app/42/', 'section': 'Overview',
                                'excerpt': excerpt, 'excerptSha256': hashlib.sha256(excerpt.encode()).hexdigest()}]}
        reviews = {'gameplay-reviews.json': {'entries': []}, 'platform-reviews.json': {'entries': []}}
        progress = review_progress(backlog, [record], reviews, [], product_roles={identity: receipt})
        self.assertEqual(progress['openClaims'], {'release-platform': 1})
        self.assertEqual(progress['records'][identity]['gameplayDisposition'], 'no-standalone-gameplay')
        self.assertEqual(record['tags'], ['Adventure'])

        for key, stale in [('url', 'https://store.steampowered.com/app/24/'), ('excerpt', 'A different excerpt.')]:
            changed = copy.deepcopy(receipt)
            changed['sources'][0][key] = stale
            progress = review_progress(backlog, [record], reviews, [], product_roles={identity: changed})
            self.assertEqual(progress['openClaims'], {'gameplay': 1, 'release-platform': 1})

    def test_historical_product_role_requires_exact_developer_archive(self):
        record = {'id': 'wikidata-Q1314490', 'externalIds': {'wikidata': 'Q1314490'},
                  'name': 'M.U.G.E.N', 'year': 1999, 'description': 'Original engine distribution.'}
        excerpt = 'M.U.G.E.N is a powerful 2D fighting game engine'
        receipt = {'name': record['name'], 'year': record['year'], 'wikidata': 'Q1314490',
                   'sourceDescriptionSha256': hashlib.sha256(record['description'].encode()).hexdigest(),
                   'kind': 'software-tool', 'purpose': 'Create fighting games', 'reason': 'Original engine.',
                   'sources': [{'url': 'https://web.archive.org/web/20000308124335id_/http://www.elecbyte.com/games/mugen/index.html',
                                'section': 'Original developer overview', 'excerpt': excerpt,
                                'excerptSha256': hashlib.sha256(excerpt.encode()).hexdigest()}]}
        self.assertTrue(product_role_support(record, receipt))
        self.assertFalse(product_role_support(record, {**receipt, 'wikidata': 'Q25'}))
        unrelated = {**receipt['sources'][0], 'url': 'https://example.com/mugen'}
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [unrelated]}))

    def test_kinetic_novel_requires_format_and_explicit_interaction_limit(self):
        record = game()

        def source(scope, excerpt, url='https://store.steampowered.com/app/42/'):
            return {'url': url, 'section': 'Product description', 'scope': scope, 'excerpt': excerpt,
                    'excerptSha256': hashlib.sha256(excerpt.encode()).hexdigest()}

        format_source = source('format', 'A linear visual novel with original illustrations.')
        input_source = source('interaction-limit', 'There is no gameplay, just click to progress!')
        receipt = {'name': record['name'], 'year': record['year'], 'steamId': record['steamId'],
                   'sourceDescriptionSha256': hashlib.sha256(record['description'].encode()).hexdigest(),
                   'kind': 'kinetic-visual-novel', 'purpose': 'Read the illustrated story.',
                   'reason': 'The publisher describes its format and click-to-advance input.'}

        self.assertTrue(product_role_support(record, {**receipt, 'sources': [format_source, input_source]}))
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source]}))
        implied = source('interaction-limit', 'Read a linear story with a single ending.')
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, implied]}))
        unrelated = {**format_source, 'url': 'https://store.steampowered.com/app/24/'}
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [unrelated, input_source]}))
        explicit_format = source('format', 'This is a visual novel game without player selections.')
        self.assertTrue(product_role_support(record, {**receipt, 'sources': [explicit_format, input_source]}))
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [explicit_format]}))

    def test_visual_novel_reading_requires_exact_controls_and_no_choices(self):
        record = game()
        store_url = 'https://store.steampowered.com/app/42/?l=japanese'
        reviews_url = 'https://steamcommunity.com/app/42/reviews/?l=japanese'

        def source(scope, excerpt, url=store_url):
            return {'url': url, 'section': 'Released edition', 'scope': scope, 'excerpt': excerpt,
                    'excerptSha256': hashlib.sha256(excerpt.encode()).hexdigest()}

        format_source = source('reading-format', 'ホラーノベルゲームです。')
        controls = source('reading-controls', '左クリックまたは[Enter]で進行します。')
        reading = source('reading-only', '選択肢や分岐もなく、ひたすらテキストを読んでいく形の作品です。', reviews_url)
        receipt = {'name': record['name'], 'year': record['year'], 'steamId': record['steamId'],
                   'sourceDescriptionSha256': hashlib.sha256(record['description'].encode()).hexdigest(),
                   'kind': 'kinetic-visual-novel', 'purpose': 'Advance the text to read the short stories.',
                   'reason': 'The source describes continuing by click or Enter and having no choices or branches.'}

        self.assertTrue(product_role_support(record, {**receipt, 'sources': [format_source, controls, reading]}))
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, reading]}))
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, controls]}))
        unrelated = {**reading, 'url': 'https://steamcommunity.com/app/24/reviews/?l=japanese'}
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, controls, unrelated]}))
        vague = source('reading-only', 'The main story is mostly linear.', reviews_url)
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, controls, vague]}))
        screenshot_url = 'https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/42/ss_a4.1920x1080.jpg'
        controls_image = source('reading-controls', 'save / load / auto / skip / history', screenshot_url)
        self.assertTrue(product_role_support(record, {**receipt, 'sources': [format_source, controls_image, reading]}))
        other_title = {**controls_image, 'url': screenshot_url.replace('/42/', '/24/')}
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, other_title, reading]}))
        unclear = source('reading-controls', 'auto', screenshot_url)
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, unclear, reading]}))

        chinese_format = source('reading-format', '是一部视觉小说。')
        chinese_controls = source('reading-controls', '本游戏的演出编排为自动模式进行了最优化。')
        chinese_reading = source('reading-only', '没有分支选项，27个成就，单周目7小时通关。',
                                 'https://steamcommunity.com/id/reader/recommended/42/')
        self.assertTrue(product_role_support(record, {**receipt, 'sources': [chinese_format, chinese_controls,
                                                                          chinese_reading]}))
        brief_mode_label = source('reading-controls', '自动模式')
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [chinese_format, brief_mode_label,
                                                                           chinese_reading]}))
        played_controls = source('reading-controls', '小说，开自动看一遍都不用动手。',
                                 'https://steamcommunity.com/id/other-reader/recommended/42/')
        self.assertTrue(product_role_support(record, {**receipt, 'sources': [chinese_format, played_controls,
                                                                          chinese_reading]}))
        wrong_app = {**played_controls, 'url': played_controls['url'].replace('/42/', '/43/')}
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [chinese_format, wrong_app,
                                                                           chinese_reading]}))

        aftlife = {**record, 'id': 'steam-1263610', 'steamId': 1263610}
        aftlife_receipt = {**receipt, 'steamId': 1263610}
        app_scope = source('product', 'AftLife', 'https://store.steampowered.com/app/1263610/')
        issuer_format = source('reading-format', 'フリーのビジュアルノベルです。',
                               'https://note.com/ryodist/n/nf6c706fde243')
        issuer_controls = source('reading-controls', 'クリックすることで続きの文章が表示される。',
                                 'https://note.com/ryodist/n/n7c73b2e6dd0c')
        read_all = source('reading-only', 'the only input the game requires is for you to click once on each "episode"',
                          'https://steamcommunity.com/profiles/76561198300098744/recommended/1263610/')
        aftlife_sources = [app_scope, issuer_format, issuer_controls, read_all]
        self.assertTrue(product_role_support(aftlife, {**aftlife_receipt, 'sources': aftlife_sources}))
        self.assertFalse(product_role_support(aftlife, {**aftlife_receipt, 'sources': aftlife_sources[1:]}))
        wrong_issuer = {**issuer_controls, 'url': issuer_format['url']}
        self.assertFalse(product_role_support(aftlife, {**aftlife_receipt,
                                                       'sources': [app_scope, issuer_format, wrong_issuer, read_all]}))

    def test_installation_requires_exact_format_goal_scope_and_interaction(self):
        record = game()

        def source(scope, excerpt):
            return {'url': 'https://store.steampowered.com/app/42/', 'section': 'Product description',
                    'scope': scope, 'excerpt': excerpt,
                    'excerptSha256': hashlib.sha256(excerpt.encode()).hexdigest()}

        format_source = source('format', 'An interactive art installation.')
        goal_source = source('goal-scope', 'The point is not to win, lose or compete.')
        interaction_source = source('interaction', 'Fly freely through the models on display.')
        receipt = {'name': record['name'], 'year': record['year'], 'steamId': record['steamId'],
                   'sourceDescriptionSha256': hashlib.sha256(record['description'].encode()).hexdigest(),
                   'kind': 'interactive-audiovisual-installation', 'purpose': 'Explore the sculptures.',
                   'reason': 'The exact release documents how to navigate an art installation.'}
        sources = [format_source, goal_source, interaction_source]

        self.assertTrue(product_role_support(record, {**receipt, 'sources': sources}))
        for index in range(len(sources)):
            self.assertFalse(product_role_support(record, {**receipt, 'sources': sources[:index] + sources[index + 1:]}))
        playable = source('goal-scope', 'Find all the sculptures to win the game.')
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, playable, interaction_source]}))
        unrelated = {**goal_source, 'url': 'https://store.steampowered.com/app/24/'}
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, unrelated, interaction_source]}))

    def test_digital_publication_requires_an_exact_reader_receipt(self):
        record = game()

        def source(scope, url, excerpt):
            return {'url': url, 'section': 'Product description', 'scope': scope, 'excerpt': excerpt,
                    'excerptSha256': hashlib.sha256(excerpt.encode()).hexdigest()}

        format_source = source('format', 'https://store.steampowered.com/app/42/', 'Download the digital comic series.')
        reader = source('reader-use', 'https://steamcommunity.com/app/42/reviews/',
                        'Click the arrow to turn the page.')
        receipt = {'name': record['name'], 'year': record['year'], 'steamId': record['steamId'],
                   'sourceDescriptionSha256': hashlib.sha256(record['description'].encode()).hexdigest(),
                   'kind': 'standalone-digital-publication', 'purpose': 'Read the five issues.',
                   'reason': 'The exact publisher sells the comic and the reader turns its pages.'}

        self.assertTrue(product_role_support(record, {**receipt, 'sources': [format_source, reader]}))
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source]}))
        unrelated = {**reader, 'url': 'https://steamcommunity.com/app/24/reviews/'}
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, unrelated]}))
        playable = source('reader-use', reader['url'], 'Choose the ending by matching the comic panels.')
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, playable]}))
        return_to_page = source('reader-use', reader['url'], 'Use the Contents page to fast-track back to it.')
        self.assertTrue(product_role_support(record, {**receipt, 'sources': [format_source, return_to_page]}))
        contents_label = source('reader-use', reader['url'], 'Select the game mode from the contents page.')
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, contents_label]}))
        animated = source('format', format_source['url'], 'A twenty-minute animated graphic novel.')
        chapter = source('reader-use', 'https://steamcommunity.com/id/reader/recommended/42/',
                         'Click when you are done reading one set of dialogue to move on to the next.')
        self.assertTrue(product_role_support(record, {**receipt, 'sources': [animated, chapter]}))
        wrong_app = {**chapter, 'url': chapter['url'].replace('/42/', '/43/')}
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [animated, wrong_app]}))
        generic_click = source('reader-use', chapter['url'], 'Click to select a different ending.')
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [animated, generic_click]}))

    def test_immersive_gallery_requires_exact_viewing_and_presentation_scope(self):
        record = game()

        def source(scope, excerpt, steam_id=42):
            return {'url': f'https://store.steampowered.com/app/{steam_id}/', 'section': 'Product description',
                    'scope': scope, 'excerpt': excerpt,
                    'excerptSha256': hashlib.sha256(excerpt.encode()).hexdigest()}

        format_source = source('format', 'A gallery where you can get the feeling of being inside famous paintings.')
        visitor_use = source('visitor-use', 'Movement is restricted in the experience.')
        scope_source = source('presented-content', 'This is not a game.')
        receipt = {'name': record['name'], 'year': record['year'], 'steamId': record['steamId'],
                   'sourceDescriptionSha256': hashlib.sha256(record['description'].encode()).hexdigest(),
                   'kind': 'immersive-presentation', 'presentationKind': 'virtual-painting-gallery',
                   'purpose': 'Select paintings to view the corresponding scenes.',
                   'reason': 'The exact publisher explains the viewing format and the limited movement.'}
        self.assertTrue(product_role_support(record, {**receipt, 'sources': [format_source, visitor_use, scope_source]}))
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, visitor_use]}))
        playable = source('presented-content', 'Unlock paintings by solving movement puzzles.')
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, visitor_use, playable]}))
        unrelated = source('presented-content', 'This is not a game.', steam_id=24)
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, visitor_use, unrelated]}))

    def test_countdown_show_requires_original_format_and_observed_piano(self):
        record = {**game(), 'id': 'steam-1204270', 'steamId': 1204270}
        store_url = 'https://store.steampowered.com/app/1204270/'
        review_url = 'https://steamcommunity.com/id/deviationtv/recommended/1204270/'

        def proof(scope, excerpt, url=store_url):
            return {'scope': scope, 'excerpt': excerpt, 'url': url, 'section': 'Exact original edition',
                    'excerptSha256': hashlib.sha256(excerpt.encode()).hexdigest()}

        format_source = proof('format', "A real time New Year's Eve simulator.")
        content = proof('presented-content', 'New Year countdown and fireworks')
        piano = proof('visitor-use', 'it turns your keyboard into a simple midi keyboard', review_url)
        receipt = {'name': record['name'], 'year': record['year'], 'steamId': record['steamId'],
                   'sourceDescriptionSha256': hashlib.sha256(record['description'].encode()).hexdigest(),
                   'kind': 'immersive-presentation', 'presentationKind': 'real-time-countdown-show',
                   'purpose': 'Watch the calendar-triggered show or play the virtual piano.',
                   'reason': 'The publisher describes a scheduled show and the reader observed piano input.'}
        self.assertTrue(product_role_support(record, {**receipt, 'sources': [format_source, content, piano]}))
        unrelated = {**piano, 'url': review_url.replace('/1204270/', '/1204271/')}
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, content, unrelated]}))
        scored = proof('visitor-use', 'Play notes in order to start the countdown.', review_url)
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, content, scored]}))

    def test_walkable_painting_requires_observed_movement_scope(self):
        record = {**game(), 'id': 'steam-482390', 'steamId': 482390}
        exact_url = 'https://store.steampowered.com/app/482390/'
        review_url = 'https://steamcommunity.com/id/DeathlessVoid/recommended/482390/'

        def proof(scope, url, excerpt):
            return {'url': url, 'section': 'Exact product and use', 'scope': scope, 'excerpt': excerpt,
                    'excerptSha256': hashlib.sha256(excerpt.encode()).hexdigest()}

        publisher = [proof('format', exact_url, 'An immersive virtual reality environment.'),
                     proof('presented-content', exact_url, 'Enjoy his iconic sunflowers in 3 dimensions.')]
        visitor = proof('visitor-use', review_url, 'The only alloted controls are for movement.')
        receipt = {'name': record['name'], 'year': record['year'], 'steamId': record['steamId'],
                   'sourceDescriptionSha256': hashlib.sha256(record['description'].encode()).hexdigest(),
                   'kind': 'immersive-presentation', 'presentationKind': 'walkable-painting',
                   'purpose': 'View an authored walk-through interpretation of the artwork.',
                   'reason': 'The publisher documents the exhibition and the exact visitor describes movement.'}
        self.assertTrue(product_role_support(record, {**receipt, 'sources': [*publisher, visitor]}))
        self.assertFalse(product_role_support(record, {**receipt, 'sources': publisher}))
        unrelated = {**visitor, 'url': 'https://steamcommunity.com/id/DeathlessVoid/recommended/1/'}
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [*publisher, unrelated]}))
        objective = proof('visitor-use', review_url, 'Find the paintings to unlock the exit.')
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [*publisher, objective]}))

    def test_narrated_diary_requires_public_build_and_released_controls(self):
        record = {**game(), 'id': 'steam-1021850', 'steamId': 1021850}
        store = 'https://store.steampowered.com/app/1021850/?l=schinese'

        def presentation_source(scope, excerpt, url=store):
            return {'scope': scope, 'section': 'Released audio diary', 'excerpt': excerpt, 'url': url,
                    'excerptSha256': hashlib.sha256(excerpt.encode()).hexdigest()}

        sources = [
            presentation_source('format', '虚构的声音日记的形式'),
            presentation_source('presented-content', '19个章节'),
            presentation_source('visitor-use', '游戏仅有选择章节跟离开，没有操作',
                                'https://steamcommunity.com/profiles/76561198353873501/recommended/1021850/'),
            presentation_source('released-ending', '暂时没有交互式选项，目前只有一个结局',
                                'https://steamcommunity.com/profiles/76561198383309338/recommended/1021850/'),
            presentation_source('observed-build', '2019.2.27的版本',
                                'https://steamcommunity.com/profiles/76561198353873501/recommended/1021850/'),
            presentation_source('public-build', '3599677', 'https://api.steamcmd.net/v1/info/1021850'),
            presentation_source('public-manifest', '4500343965409351703', 'https://api.steamcmd.net/v1/info/1021850'),
        ]
        receipt = {'name': record['name'], 'year': record['year'], 'steamId': record['steamId'],
                   'sourceDescriptionSha256': hashlib.sha256(record['description'].encode()).hexdigest(),
                   'kind': 'immersive-presentation', 'presentationKind': 'narrated-diary',
                   'purpose': 'Select and listen to a narrated chapter.', 'reason': 'The delivered build is an audio diary.',
                   'sources': sources}
        self.assertTrue(product_role_support(record, receipt))
        self.assertFalse(product_role_support(record, {**receipt, 'sources': sources[:-1]}))
        planned_branches = presentation_source('released-ending', '计划增加多结局支线')
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [*sources[:3], planned_branches, *sources[4:]]}))
        unrelated = {**record, 'id': 'steam-24', 'steamId': 24}
        unrelated_sources = [{**sources[0], 'url': 'https://store.steampowered.com/app/24/'}, *sources[1:]]
        self.assertFalse(product_role_support(unrelated, {**receipt, 'steamId': 24, 'sources': unrelated_sources}))

    def test_passive_achievement_countdown_requires_exact_no_task_observation(self):
        record = game()

        def proof(scope, url, excerpt):
            return {'url': url, 'section': 'Exact release', 'scope': scope, 'excerpt': excerpt,
                    'excerptSha256': hashlib.sha256(excerpt.encode()).hexdigest()}

        store = proof('passive-launch', 'https://store.steampowered.com/app/42/',
                      'You start up to idle in the background and get the achievements.')
        observation = proof('countdown-observation', 'https://steamcommunity.com/id/viewer/recommended/42/',
                            'It is a black screen which counts down achievements and closes.')
        receipt = {'name': record['name'], 'year': record['year'], 'steamId': record['steamId'],
                   'sourceDescriptionSha256': hashlib.sha256(record['description'].encode()).hexdigest(),
                   'kind': 'passive-achievement-countdown', 'purpose': 'Wait for Steam achievements to unlock.',
                   'reason': 'The exact publisher and independent user confirm passive awards.'}
        self.assertTrue(product_role_support(record, {**receipt, 'sources': [store, observation]}))
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [store]}))
        unobserved = {**observation, 'url': store['url']}
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [store, unobserved]}))
        wrong_app = {**observation, 'url': observation['url'].replace('/42/', '/24/')}
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [store, wrong_app]}))
        tasks = proof('countdown-observation', observation['url'], 'Finish the quests to unlock the awards.')
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [store, tasks]}))

    def test_platform_role_requires_matching_launch_and_separate_content(self):
        record = {'id': 'wikidata-Q106827', 'externalIds': {'wikidata': 'Q106827'},
                  'name': 'Second Life', 'year': 2003, 'description': 'A virtual world.'}
        publisher = 'https://lindenlab.com/press-release/second-life-celebrates-10-year-anniversary'

        def source(scope, excerpt):
            return {'url': publisher, 'section': 'Publisher statement', 'scope': scope, 'excerpt': excerpt,
                    'excerptSha256': hashlib.sha256(excerpt.encode()).hexdigest()}

        format_source = source('format', 'A 3D virtual world.')
        authoring = source('authored-content', 'A user-created world.')
        client = source('client-use', 'Use the viewer to enter the virtual world.')
        launch = source('release-origin', 'The world first opened to the public in 2003.')
        receipt = {'name': record['name'], 'year': record['year'], 'wikidata': 'Q106827',
                   'sourceDescriptionSha256': hashlib.sha256(record['description'].encode()).hexdigest(),
                   'kind': 'user-created-experience-platform', 'purpose': 'Visit resident-built virtual spaces.',
                   'reason': 'The base viewer connects to worlds authored by individual residents.'}
        sources = [format_source, authoring, client, launch]

        self.assertTrue(product_role_support(record, {**receipt, 'sources': sources}))
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, client, launch]}))
        wrong_year = source('release-origin', 'The destination opened in 2011.')
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [*sources[:3], wrong_year]}))
        unrelated = {**client, 'url': 'https://example.com/different-viewer'}
        self.assertFalse(product_role_support(record, {**receipt, 'sources': [format_source, authoring, unrelated, launch]}))

    def test_gameplay_confirmation_preserves_existing_tags_and_requires_proof(self):
        record = game()
        record['tags'].append('Puzzle')
        review = tag_review()
        entry = review['entries'][0]
        entry.update(
            originalTags=record['tags'][:], addTags=[],
            queueReview=dict(scope='gameplay', confirmedTags=['Puzzle'], objective='Solve spatial puzzles.',
                             objectiveSourceUrl='https://example.com/fixture',
                             objectiveEvidence='Players solve spatial puzzles.'))
        documents = {'gameplay-reviews.json': review}

        apply_catalog_enrichment([record], documents)
        self.assertEqual(record['tags'], ['Adventure', 'Puzzle'])
        self.assertEqual(record['gameplayEnrichment']['addedTags'], [])
        self.assertEqual(record['gameplayEnrichment']['evidence'], entry['evidence'])

        entry['queueReview']['confirmedTags'] = ['Adventure']
        with self.assertRaisesRegex(ValueError, 'Unsupported gameplay tag'):
            apply_catalog_enrichment([record], documents)

    def test_provenance_idempotence_and_untouched_measurements(self):
        baseline = game(); games = [copy.deepcopy(baseline)]
        reviews = {'gameplay-enrichment.json': tag_review(), 'platform-reviews.json': platform_review()}
        stats = apply_catalog_enrichment(games, reviews)
        self.assertEqual(stats['gameplayEnrichedGames'], 1)
        self.assertEqual(stats['platformCorrectedGames'], 1)
        self.assertEqual(games[0]['tags'], ['Adventure', 'Puzzle'])
        self.assertEqual(games[0]['platforms'], ['Windows', 'Nintendo Switch'])
        self.assertEqual(games[0]['gameplayEnrichment']['originalTags'], ['Adventure'])
        self.assertEqual(games[0]['metadataEnrichment']['originalPlatforms'], ['Windows'])
        for field in ('id', 'name', 'year', 'description', 'reviewCount', 'positive', 'negative', 'rating', 'popularity'):
            self.assertEqual(games[0][field], baseline[field])
        once = copy.deepcopy(games)
        apply_catalog_enrichment(games, reviews)
        self.assertEqual(games, once)

    def test_wrong_identity_stale_description_and_unsupported_tags_fail_atomically(self):
        changes = [('name', 'Different version'), ('year', 2021), ('sourceDescriptionSha256', '0' * 64), ('addTags', ['Racing'])]
        for field, value in changes:
            review = tag_review(); review['entries'][0][field] = value
            games = [game()]; before = copy.deepcopy(games)
            with self.subTest(field=field), self.assertRaises(ValueError):
                apply_catalog_enrichment(games, {'gameplay-enrichment.json': review})
            self.assertEqual(games, before)

    def test_explicit_subset_build_skips_absent_games_but_validates_selected_ones(self):
        reviews = {'gameplay-enrichment.json': tag_review()}
        with self.assertRaisesRegex(ValueError, 'identity changed'):
            apply_catalog_enrichment([], reviews)
        self.assertEqual(apply_catalog_enrichment([], reviews, allow_missing=True)['gameplayEnrichedGames'], 0)
        reviews['gameplay-enrichment.json']['entries'][0]['name'] = 'Wrong identity'
        with self.assertRaisesRegex(ValueError, 'identity changed'):
            apply_catalog_enrichment([game()], reviews, allow_missing=True)

    def test_curated_gameplay_adds_to_extracted_evidence_and_reruns_are_stable(self):
        automatic = tag_review()
        curated = tag_review()
        curated['entries'][0]['addTags'] = ['Resource Management']
        curated['entries'][0]['evidence'][0].update(tag='Resource Management', excerpt='manage resources')
        reviews = {'gameplay-enrichment.json': automatic, 'gameplay-reviews.json': curated}
        games = [game()]
        stats = apply_catalog_enrichment(games, reviews)
        self.assertEqual(games[0]['tags'], ['Adventure', 'Puzzle', 'Resource Management'])
        self.assertEqual(stats['addedGameplayTags'], 2)
        once = copy.deepcopy(games)
        apply_catalog_enrichment(games, reviews)
        self.assertEqual(games, once)

    def test_a_later_invalid_platform_review_does_not_partly_apply_gameplay(self):
        platform = platform_review(); platform['entries'][0]['name'] = 'Wrong edition'
        games = [game()]; before = copy.deepcopy(games)
        with self.assertRaises(ValueError):
            apply_catalog_enrichment(games, {'gameplay-enrichment.json': tag_review(), 'platform-reviews.json': platform})
        self.assertEqual(games, before)

    def test_new_wikidata_identity_requires_the_exact_store_property_binding(self):
        review = platform_review(); entry = review['entries'][0]
        entry['wikidata'] = 'Q42'
        with self.assertRaisesRegex(ValueError, 'identity changed'):
            apply_catalog_enrichment([game()], {'platform-reviews.json': review})
        entry['identityEvidence'] = {'kind': 'exact-steam-app-id', 'steamId': 42, 'wikidata': 'Q42',
                                     'url': 'https://www.wikidata.org/wiki/Q42', 'property': 'P1733'}
        self.assertEqual(apply_catalog_enrichment([game()], {'platform-reviews.json': review})['platformCorrectedGames'], 1)
        entry['identityEvidence']['steamId'] = 999
        with self.assertRaisesRegex(ValueError, 'identity changed'):
            apply_catalog_enrichment([game()], {'platform-reviews.json': review})

    def test_steam_os_and_uncited_platform_additions_are_protected(self):
        for platform in ('macOS', 'PlayStation 5'):
            review = platform_review(); review['entries'][0]['platforms'] = [platform]
            with self.subTest(platform=platform), self.assertRaises(ValueError):
                apply_catalog_enrichment([game()], {'platform-reviews.json': review})

    def test_reviewed_replacement_removes_spurious_claims_and_manual_review_wins(self):
        original = game(); original['platforms'] += ['Bogus device']
        automatic = platform_review(); automatic['entries'][0].update(mode='replace', platforms=['Windows', 'Nintendo Switch'])
        manual = platform_review(); manual['entries'][0].update(mode='replace', platforms=['Windows', 'PlayStation 5'])
        manual['entries'][0]['sources'][0]['platforms'] = ['PlayStation 5']
        reviews = {'release-platform-enrichment.json': automatic, 'platform-reviews.json': manual}
        games = [original]
        apply_catalog_enrichment(games, reviews)
        self.assertEqual(games[0]['platforms'], ['Windows', 'PlayStation 5'])
        self.assertEqual(games[0]['metadataEnrichment']['originalPlatforms'], ['Windows', 'Bogus device'])
        once = copy.deepcopy(games)
        apply_catalog_enrichment(games, reviews)
        self.assertEqual(games, once)

    def test_retained_import_claims_are_not_new_assertions_on_rerun(self):
        original = game(); original['platforms'] += ['Bogus device']
        automatic = platform_review()
        automatic['entries'][0].update(mode='replace', platforms=['Windows', 'Bogus device', 'Nintendo Switch'])
        manual = platform_review()
        manual['entries'][0].update(mode='replace', platforms=['Windows', 'Nintendo Switch'])
        reviews = {'release-platform-enrichment.json': automatic, 'platform-reviews.json': manual}
        games = [original]
        apply_catalog_enrichment(games, reviews)
        once = copy.deepcopy(games)
        apply_catalog_enrichment(games, reviews)
        self.assertEqual(games, once)
        self.assertNotIn('Bogus device', games[0]['platforms'])


if __name__ == '__main__':
    unittest.main()
