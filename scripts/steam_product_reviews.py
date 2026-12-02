"""Repair Steam imports whose storefront metadata combines different releases."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from catalog_enrichment import public_url, review_hash, source_hash


REVIEW_PATH = Path(__file__).with_name('steam-product-reviews.json')
IMPORTED_RECEPTION = ('positive', 'negative', 'reviewCount', 'rating')
CORRECTED_FIELDS = {'name', 'year', 'releaseDate', 'productType', 'parentSteamId',
                    'developer', 'publisher', 'cover', 'url', 'tags', 'categories',
                    'popularity', *IMPORTED_RECEPTION}
COMPILATION_FIELDS = {'name', 'year', 'releaseDate', 'url', 'externalIds', 'crossPlatformSource',
                      'crossPlatformAudience'}
VIDEO_FIELDS = CORRECTED_FIELDS | {'genres', 'platforms'}
CONFIG_ALIAS_FIELDS = VIDEO_FIELDS | {'externalIds', 'crossPlatformSource', 'crossPlatformAudience'}
CONVICTION_STORE_NAME = "Tom Clancy's Splinter Cell Conviction™"
CONVICTION_CONFIG_NAME = "Tom Clancy's Splinter Cell Conviction (Steam configuration)"
NAMED_EDITION_FIELDS = {'name', 'year', 'releaseDate'}
ROHAN_APP_ID = 213176
ROHAN_PARENT_ID = 212500
ROHAN_NOTES = 'https://www.lotro.com/update-notes/lotro-update-8-release-notes-en'


def captured_response(evidence, expected_url, error):
    snapshot = evidence['response']
    if (evidence['url'] != expected_url
            or evidence['sha256'] != hashlib.sha256(snapshot.encode()).hexdigest()):
        raise ValueError(error)
    return json.loads(snapshot)


def bundle_fields(entry, raw, common, extended):
    """Bind one independently playable game to its own AppInfo, depot and manual section."""
    app_id, identity = entry['steamId'], entry['id']
    store, fields, play = entry['baseResponse'], entry['fields'], entry['playEvidence']
    apps = play['sharedPublisherManualForApps']
    depot = raw['depots'][str(entry['depotId'])]
    canonical_name = common['name']
    release = entry['originalRelease']
    observed = date.fromisoformat(release['date'])
    timestamp = common.get('steam_release_date')
    steam_date = datetime.fromtimestamp(int(timestamp), timezone.utc).date().isoformat() if timestamp else None
    staff = {assoc['type']: assoc['name'] for assoc in common['associations'].values()}
    if (identity != f'steam-{app_id}' or raw['appid'] != str(app_id) or common['gameid'] != str(app_id)
            or common['type'].lower() != 'game' or extended['state'] != 'eStateAvailable'
            or raw['config']['installdir'] != canonical_name
            or raw['config']['launch']['0']['executable'] != entry['executable']
            or not entry['executable'].lower().endswith('.exe') or not depot.get('manifests', {}).get('public')
            or type(entry['retailPackageId']) is not int or entry['retailPackageId'] < 1
            or store['url'] != f'https://store.steampowered.com/api/appdetails?appids={app_id}&l=english&cc=us'
            or store['requestedAppId'] != app_id or store['appId'] not in apps or store['type'] != 'game'
            or store['name'] != entry['expectedFields']['name'] or canonical_name not in store['name']
            or 'Double Pack' not in store['name'] or store['platforms'] != ['Windows']
            or store['platforms'] != entry['expectedPlatforms'] or not re.fullmatch(r'[0-9a-f]{64}', store['sha256'])
            or len(apps) != len(set(apps)) or len(apps) < 2 or app_id not in apps
            or not play['section'].startswith(canonical_name + ' (')
            or not public_url(release['url']) or release['dateKind'] not in {'release-date', 'available-by'}
            or entry.get('steamReleaseDate') != steam_date):
        raise ValueError(f'Steam bundle source does not establish an independent game: {identity}')
    values = list(common['store_tags'].values())
    tag_labels = entry['storeTagIdLabels']
    categories = {'category_2': 'Single-player', 'category_62': 'Family Sharing'}
    reviewed_categories = [name for key, name in categories.items() if common.get('category', {}).get(key) == '1']
    if (set(tag_labels) != set(values) or fields['tags'] != [tag_labels[tag] for tag in values]
            or fields['categories'] != reviewed_categories
            or any(not staff.get(role) or staff[role] != extended[role] for role in ('developer', 'publisher'))
            or any(fields[key] != value for key, value in {
                'name': canonical_name, 'year': observed.year,
                'releaseDate': observed.isoformat() if release['dateKind'] == 'release-date' else None,
                'productType': 'game', 'parentSteamId': None, **staff}.items())):
        raise ValueError(f'Steam bundle metadata conflicts with the exact AppInfo: {identity}')
    cover = entry['coverEvidence']
    if (cover['url'] != fields['cover'] or not public_url(cover['url'])
            or not public_url(cover['sourceUrl']) or not re.fullmatch(r'[0-9a-f]{64}', cover['sha256'])
            or not cover['basis'].strip() or not public_url(fields['url'])):
        raise ValueError(f'Steam bundle lacks an exact game artwork receipt: {identity}')
    manual_url = urlsplit(play['url'])
    if (not public_url(play['url']) or not manual_url.hostname.endswith('.steamstatic.com')
            or not manual_url.path.startswith(f"/store_item_assets/steam/apps/{store['appId']}/manuals/")):
        raise ValueError(f'Steam bundle manual does not match its shared store release: {identity}')
    return fields


def condition_zero_bundle_fields(entry, raw, common, extended):
    """Check Valve's hidden Deleted Scenes app within the Condition Zero package."""
    identity = entry['id']
    fields, store = entry['fields'], entry['baseResponse']
    package = entry['packageEvidence']
    shared = entry['sharedEngineEvidence']
    base_info = shared['baseAppInfo']
    manifest = shared['contentManifest']
    release = entry['originalRelease']
    cover = entry['coverEvidence']
    credits = entry['originalCredits']
    title = 'Counter-Strike: Condition Zero Deleted Scenes'
    base_title = 'Counter-Strike: Condition Zero'
    desktop = {'windows': 'Windows', 'macos': 'macOS', 'linux': 'Linux'}
    store_body = store['response']
    envelope = json.loads(store_body).get('100', {})
    store_game = envelope.get('data', {})
    if (identity != 'steam-100' or entry['steamId'] != 100 or raw['appid'] != '100'
            or common['gameid'] != '100' or common['name'] != title or common['type'] != 'Game'
            or common['oslist'].split(',') != list(desktop) or entry['expectedPlatforms'] != list(desktop.values())
            or extended['visibleonlywhensubscribed'] != '1'
            or extended['purchasedisabledreason'] != '#Steam_CZDeletedScenesMustBeBoughtWithCZ'
            or store['url'] != 'https://store.steampowered.com/api/appdetails?appids=100&l=english&cc=us'
            or store['requestedAppId'] != 100 or store['appId'] != 80 or store['type'] != 'game'
            or store['name'] != base_title or entry['expectedFields']['name'] != base_title
            or store['platforms'] != entry['expectedPlatforms']
            or store['sha256'] != hashlib.sha256(store_body.encode()).hexdigest()
            or envelope.get('success') is not True or store_game.get('steam_appid') != 80
            or store_game.get('type') != 'game' or store_game.get('name') != base_title
            or any(store_game.get('platforms', {}).get(os_name) is not True
                   for os_name in ('windows', 'mac', 'linux'))
            or package['url'] != 'https://steamdb.info/sub/7/apps/' or package['packageId'] != 7
            or package['appIds'] != [10, 80, 100] or package['app100ContentDepotId'] != 101):
        raise ValueError(f'Steam bundle does not establish the hidden game and its purchase: {identity}')

    if (base_info['url'] != 'https://steamraw.com/api/app/80/raw'
            or hashlib.sha256(base_info['response'].encode()).hexdigest() != base_info['sha256']):
        raise ValueError(f'Steam bundle base AppInfo archive changed: {identity}')
    base_raw = json.loads(base_info['response'])
    launches = {item['config']['oslist']: (item['executable'], item['arguments'])
                for item in raw['config']['launch'].values()}
    shared_depots = {'windows': '2', 'macos': '9', 'linux': '8'}
    public = raw['depots']['101']['manifests']['public']
    if (base_raw['appid'] != '80' or base_raw['common']['gameid'] != '80'
            or base_raw['common']['name'] != base_title or base_raw['extended']['gamedir'] != 'czero'
            or base_raw['extended']['primarycache'] != '81'
            or base_raw['config']['launch']['0']['arguments'] != '-steam -game czero'
            or not base_raw['depots']['81']['manifests']['public']['gid']
            or extended['gamedir'] != 'czeror' or extended['primarycache'] != '101'
            or shared['engineAppId'] != 70 or extended['dependantonapp'] != '70'
            or raw['config']['installdir'] != 'Half-Life'
            or launches != {'windows': ('hl.exe', '-steam -game czeror'),
                             'macos': ('hl.sh', '-steam -game czeror'),
                             'linux': ('hl.sh', '-steam -game czeror')}
            or any(raw['depots'][depot]['depotfromapp'] != '70'
                   or raw['depots'][depot]['config']['oslist'] != os_name
                   for os_name, depot in shared_depots.items())
            or manifest['url'] != 'https://steamdb.info/depot/101/'
            or manifest['depotId'] != 101 or manifest['manifestId'] != public['gid']
            or not re.fullmatch(r'[0-9]+', public['gid'])
            or not {'czeror/liblist.gam', 'czeror/cl_dlls/client.dll', 'czeror/cl_dlls/client.dylib',
                    'czeror/cl_dlls/client.so', 'czeror/dlls/cz.dll', 'czeror/dlls/cz.dylib',
                    'czeror/dlls/cz.so'} <= set(manifest['files'])):
        raise ValueError(f'Steam bundle lacks the distinct native Deleted Scenes launch and content: {identity}')

    play = entry['playEvidence']
    original_roles = {'developer': 'Ritual Entertainment', 'publisher': 'Sierra Entertainment'}
    credit_urls = {
        'developer': 'https://www.cgwmuseum.org/galleries/issues/cgw_234.pdf#page=37',
        'publisher': 'https://web.archive.org/web/20030603182506id_/http://www.cs-conditionzero.com/overview.html',
    }
    steam_roles = {assoc['type']: assoc['name'] for assoc in common['associations'].values()}
    if (any(steam_roles.get(role) != 'Valve' or extended[role] != 'Valve'
            or credits[role]['name'] != name or fields[role] != name
            or credits[role]['url'] != credit_urls[role] or not credits[role]['basis'].strip()
            or not re.fullmatch(r'[0-9a-f]{64}', credits[role]['sha256'])
            for role, name in original_roles.items())
            or release['url'] != 'https://store.steampowered.com/oldnews/252?l=english'
            or release['dateKind'] != 'available-by' or release['date'] != '2004-03-29'
            or entry.get('steamReleaseDate') is not None or common.get('steam_release_date') is not None
            or play['section'] != 'Chapter 6: Condition Zero: Deleted Scenes'
            or urlsplit(play['url']).hostname != 'valvearchive.com' or not public_url(play['url'])
            or common['category'].get('category_62') != '1' or set(common['store_tags'].values()) != {'19'}
            or any(fields[key] != value for key, value in {
                'name': title, 'year': 2004, 'releaseDate': None, 'productType': 'game',
                'parentSteamId': None, 'tags': ['Action', 'Singleplayer'],
                'categories': ['Single-player', 'Family Sharing'],
                'url': 'https://steamcommunity.com/app/100/'}.items())):
        raise ValueError(f'Steam bundle historical profile conflicts with its evidence: {identity}')

    artwork = urlsplit(fields['cover'])
    if (cover['url'] != fields['cover'] or not public_url(cover['url'])
            or not artwork.hostname.endswith('.steamstatic.com')
            or artwork.path != f"/store_item_assets/steam/apps/100/{common['header_image']['english']}"
            or not public_url(cover['sourceUrl']) or not cover['basis'].strip()
            or not re.fullmatch(r'[0-9a-f]{64}', cover['sha256'])):
        raise ValueError(f'Steam bundle lacks exact Deleted Scenes artwork: {identity}')
    return fields


def wasteland_release_manifests(raw, app_id, title, release_date, first_depot):
    """Establish the exact installed game and its three native public content manifests."""
    common, config, depots = raw['common'], raw['config'], raw['depots']
    launch_files = {'windows': r'Build\WL2.exe', 'macos': r'OSX\WL2.app\Contents\MacOS\WL2',
                    'linux': r'Linux\WL2'}
    launches = list(config['launch'].values())
    published = depots['branches']['public']
    observed_date = datetime.fromtimestamp(int(common['steam_release_date']), timezone.utc).date()
    error = f'Steam Wasteland bundle lacks the exact native release: steam-{app_id}'
    if (raw['appid'] != str(app_id) or common['gameid'] != str(app_id) or common['name'] != title
            or common['type'] != 'Game' or common['releasestate'] != 'released'
            or common['oslist'].split(',') != list(launch_files) or config['installdir'] != title.replace(':', '')
            or len(launches) != len(launch_files)
            or {launch['config']['oslist']: launch['executable'] for launch in launches} != launch_files
            or observed_date.isoformat() != release_date or not re.fullmatch(r'[1-9][0-9]*', published['buildid'])):
        raise ValueError(error)

    manifests = set()
    for depot_id, os_name in enumerate(launch_files, first_depot):
        depot = depots[str(depot_id)]
        manifest = depot['manifests']['public']
        if (depot['config']['oslist'] != os_name or depot.get('depotfromapp')
                or not re.fullmatch(r'[1-9][0-9]*', manifest['gid'])
                or not re.fullmatch(r'[1-9][0-9]*', manifest['size'])):
            raise ValueError(error)
        manifests.add(manifest['gid'])
    if len(manifests) != len(launch_files):
        raise ValueError(error)
    return manifests


def wasteland_bundle_fields(entry, raw, common, extended):
    """Distinguish original Wasteland 2 from its separately installed Director's Cut."""
    identity = entry['id']
    fields, originals = entry['fields'], entry['expectedFields']
    pair, package = entry['pairedStoreEvidence'], entry['packageEvidence']
    title, sibling_title = 'Wasteland 2', "Wasteland 2: Director's Cut"
    store_url = 'https://store.steampowered.com/api/appdetails?appids={}&cc=us&l=en'
    store_error = f'Steam Wasteland bundle does not establish the shared purchase: {identity}'
    original_store = captured_response(entry['baseResponse'], store_url.format(240760), store_error)['240760']
    sibling_store = captured_response(pair['siblingResponse'], store_url.format(404730), store_error)['404730']
    store_game = original_store['data']
    if (identity != 'steam-240760' or entry['steamId'] != 240760 or originals['name'] != sibling_title
            or entry['expectedPlatforms'] != ['Windows', 'macOS', 'Linux']
            or original_store != sibling_store or original_store['success'] is not True
            or store_game['steam_appid'] != 240760 or store_game['name'] != sibling_title
            or store_game['type'] != 'game' or 79408 not in store_game['packages']
            or store_game['release_date'] != {'coming_soon': False, 'date': 'Sep 18, 2014'}
            or any(store_game['platforms'].get(os_name) is not True for os_name in ('windows', 'mac', 'linux'))
            or package['url'] != 'https://steamdb.info/sub/79408/apps/' or package['packageId'] != 79408
            or package['appIds'] != [240760, 404730]):
        raise ValueError(store_error)

    sibling = captured_response(pair['siblingAppInfo'], 'https://steamraw.com/api/app/404730/raw',
                                f'Steam Wasteland Director\'s Cut AppInfo archive changed: {identity}')
    original_manifests = wasteland_release_manifests(raw, 240760, title, '2014-09-19', 240761)
    sibling_manifests = wasteland_release_manifests(sibling, 404730, sibling_title, '2015-10-13', 404731)
    if original_manifests & sibling_manifests:
        raise ValueError(f'Steam Wasteland bundle shares original and Director\'s Cut content: {identity}')

    launch_url = 'https://store.steampowered.com/news/posts/?appids=240760&enddate=1418675468&feed=steam_community_announcements'
    notice_url = 'https://store.steampowered.com/oldnews/?appgroupname=Wasteland+2&appids=240760&feed=steam_community_announcements'
    manual_url = 'https://cdn.akamai.steamstatic.com/steam/apps/240760/manuals/Wasteland_2_Ranger_Field_Manual.pdf'
    reference_url = 'https://cdn.akamai.steamstatic.com/steam/apps/240760/manuals/Wasteland2_ReferenceCard_2014-04-16.pdf?t=1400616985'
    release, notice, play, reference = (entry['originalRelease'], pair['publisherBundleNotice'],
                                        entry['playEvidence'], pair['referenceGuide'])
    staff = {assoc['type']: assoc['name'] for assoc in common['associations'].values()
             if assoc['type'] in {'developer', 'publisher'}}
    if (release['date'] != '2014-09-19' or release['dateKind'] != 'release-date'
            or any(item['url'] != url or not re.fullmatch(r'[0-9a-f]{64}', item['sha256']) for item, url in
                   ((release, launch_url), (notice, notice_url), (play, manual_url), (reference, reference_url)))
            or notice['siblingInstallUri'] != 'steam://install/404730'
            or any(staff.get(role) != 'inXile Entertainment' or extended[role] != staff[role]
                   for role in ('developer', 'publisher'))
            or any(fields[key] != value for key, value in {
                'name': title, 'year': 2014, 'releaseDate': release['date'], 'productType': 'game',
                'parentSteamId': None, 'url': 'https://steamcommunity.com/app/240760/',
                'tags': originals['tags'], 'categories': originals['categories'], **staff}.items())):
        raise ValueError(f'Steam Wasteland original profile conflicts with its evidence: {identity}')

    cover = entry['coverEvidence']
    archive = 'https://web.archive.org/web/'
    original_header = archive + '20140714025111id_/http://cdn.akamai.steamstatic.com/steam/apps/240760/header.jpg'
    archived_store = archive + '20140920224342id_/http://store.steampowered.com:80/app/240760/?'
    if (cover['url'] != fields['cover'] or cover['url'] != original_header
            or cover['sourceUrl'] != archived_store or not cover['basis'].strip()
            or cover['sha256'] != '3bb4ab829d930aee74391411bd2e9dbff4100243072e2c985499bb9c55e70aae'):
        raise ValueError(f'Steam Wasteland profile lacks the archived original artwork: {identity}')
    return fields


def doom_compilation_fields(entry, raw):
    """Bind AppID 2280's current compilation to its own launch and release date."""
    title = 'DOOM + DOOM II'
    store_url = 'https://store.steampowered.com/api/appdetails?appids=2280&cc=us&l=en'
    release_url = 'https://slayersclub.bethesda.net/en-US/news/doom-doomii-release-notes'
    original_url = 'https://bethesda.net/en-ZA/news/doom-turns-22'
    error = 'Steam DOOM compilation lacks the exact default release: steam-2280'
    store = captured_response(entry['baseResponse'], store_url, error)['2280']
    info = store['data']
    common, depots = raw['common'], raw['depots']
    launchers = raw['config']['launch']
    branches = depots['branches']
    manifests = depots['2281']['manifests']
    beta = 'previous-re-rerelease'
    release, historical = entry['compilationRelease'], entry['historicalProduct']
    originals = entry['expectedFields']
    if (entry['id'] != 'steam-2280' or entry['steamId'] != 2280 or raw['appid'] != '2280'
            or common['gameid'] != '2280' or common['type'] != 'Game' or common['name'] != title
            or common['oslist'] != 'windows'
            or store['success'] is not True or info['steam_appid'] != 2280 or info['type'] != 'game'
            or info['name'] != title or info['platforms'] != {'windows': True, 'mac': False, 'linux': False}
            or info['release_date'] != {'coming_soon': False, 'date': 'Aug 3, 2007'}
            or common['steam_release_date'] != '1186183800' or 'Now on the KEX engine' not in info['about_the_game']
            or 'Legacy of Rust' not in info['about_the_game']
            or launchers['0']['executable'] != r'rerelease\DOOM.exe' or launchers['0']['config']['osarch'] != '64'
            or launchers['1']['executable'] != r'dosbox\launcher.exe'
            or launchers['1']['description'] != 'Launch DOS version'
            or branches[beta]['description'] != '2019 version of DOOM (1993)'
            or branches['public']['buildid'] == branches[beta]['buildid']
            or any(not re.fullmatch(r'[1-9][0-9]*', manifests[key][field])
                   for key in ('public', beta) for field in ('gid', 'size'))
            or manifests['public']['gid'] == manifests[beta]['gid']
            or release['url'] != release_url or release['date'] != '2024-08-08'
            or release['sha256'] != '0bdac716a421db40a97d9f032b8c8e3c9b9fb53546b5acc1739591a91e4e975f'
            or release['dateKind'] != 'release-date' or entry['playEvidence']['url'] != release_url
            or entry['playEvidence']['sha256'] != release['sha256']
            or entry['expectedPlatforms'] != ['Windows', 'Xbox One', 'Xbox Series X|S', 'PlayStation 4',
                                             'PlayStation 5', 'Nintendo Switch']):
        raise ValueError(error)
    historical_ids = {'steam': [2280], 'wikidata': 'Q189784', 'igdbSlug': 'doom'}
    if (originals['name'] != title or originals['year'] != 2007 or originals['releaseDate'] is not None
            or originals['externalIds'] != historical_ids
            or originals['crossPlatformSource']['url'] != 'https://www.wikidata.org/wiki/Q189784'
            or originals['crossPlatformAudience']['source'] != 'wikidata-sitelinks'
            or originals['crossPlatformAudience']['count'] != 56
            or historical['name'] != 'DOOM' or historical['releaseDate'] != '1993-12-10'
            or historical['platforms'] != ['DOS'] or historical['releaseSourceUrl'] != original_url
            or historical['steamStoreReleaseDate'] != '2007-08-03' or historical['steamBetaBranch'] != beta
            or historical['dosSourceUrl'] != 'https://doom.bethesda.net/en-US/doom_doomii'
            or historical['accessSourceUrl'] != 'https://help.bethesda.net/app/answers/detail/a_id/66400'
            or entry['fields'] != {**originals, 'year': 2024, 'releaseDate': release['date'],
                                   'crossPlatformSource': None, 'crossPlatformAudience': None,
                                   'externalIds': {'steam': [2280]}, 'url': 'https://store.steampowered.com/app/2280/'}):
        raise ValueError('Steam DOOM product metadata conflicts with its original and current editions: steam-2280')
    return entry['fields']


def parent_video_fields(entry):
    app_id = entry['steamId']
    identity = entry['id']
    error = f'Steam product evidence does not establish a bundled video: {identity}'
    response = captured_response(entry['appInfo'], f'https://api.steamcmd.net/v1/info/{app_id}', error)
    raw = response['data'][str(app_id)]
    info = raw['common']
    parent = int(info['parent'])
    store = captured_response(entry['baseResponse'],
                              f'https://store.steampowered.com/api/appdetails?appids={app_id}&l=english', error)
    envelope = store[str(app_id)]
    details = envelope['data']
    role = entry['productRoleEvidence']
    fields = entry['fields']
    credits = {item['type']: item['name'] for item in info['associations'].values()}
    release_date = datetime.fromtimestamp(int(info['steam_release_date']), timezone.utc).date()
    support_url = f'https://help.steampowered.com/en/wizard/HelpWithGame/?appid={app_id}'
    announcement = urlsplit(role['url'])
    cover = entry['coverEvidence']
    cover_url = urlsplit(cover['url'])
    if (type(app_id) is not int or identity != f'steam-{app_id}' or parent == app_id
            or response.get('status') != 'success' or raw['appid'] != str(app_id) or info['gameid'] != str(app_id)
            or info['type'] != 'Video' or not re.fullmatch(r'[0-9]+', raw.get('config', {}).get('videoid', ''))
            or raw.get('depots') or envelope.get('success') is not True
            or details.get('steam_appid') != parent or details.get('type') != 'game'
            or details.get('name') != entry['expectedFields']['name']
            or set(entry['expectedFields']) != VIDEO_FIELDS or set(fields) != VIDEO_FIELDS
            or entry['expectedFields']['platforms'] != entry['expectedPlatforms']
            or any(fields.get(field) is not None for field in (*IMPORTED_RECEPTION, 'popularity'))
            or any(not credits.get(key) for key in ('developer', 'publisher'))
            or fields.get('cover') != cover['url'] or not public_url(cover['url'])
            or not cover_url.hostname.endswith('.steamstatic.com')
            or cover_url.path != f"/store_item_assets/steam/apps/{app_id}/{info['header_image']['english']}"
            or not re.fullmatch(r'[0-9a-f]{64}', cover['sha256'])
            or role['kind'] != 'animated-short' or role['supportUrl'] != support_url
            or not public_url(role['url']) or announcement.hostname != 'store.steampowered.com'
            or announcement.path != '/oldnews/' or parse_qs(announcement.query).get('appids') != [str(parent)]
            or not all(isinstance(role.get(key), str) and role[key].strip() for key in ('section', 'excerpt', 'summary'))
            or hashlib.sha256(role['excerpt'].encode('utf-8')).hexdigest() != role['sourceExcerptSha256']
            or not re.fullmatch(r'[0-9a-f]{64}', role['sourceArtifactSha256'])
            or not re.search(r'\banimated (?:episode|project)\b', role['excerpt'], re.IGNORECASE)
            or not entry['reason'].strip() or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', entry['checkedAt'])):
        raise ValueError(error)
    if any(fields.get(key) != value for key, value in {
            'name': info['name'], 'year': release_date.year, 'releaseDate': release_date.isoformat(),
            'productType': 'Video', 'parentSteamId': parent, 'url': support_url,
            'genres': ['Animation'], 'tags': ['Animation'], 'platforms': [], 'categories': [], **credits}.items()):
        raise ValueError(error)
    return fields


def riders_of_rohan_fields(entry):
    """Bind the legacy Heroic Edition AppID to its issued expansion and parent."""
    error = 'Steam evidence does not identify the Riders of Rohan Heroic Edition expansion'
    if entry['id'] != f'steam-{ROHAN_APP_ID}' or entry['steamId'] != ROHAN_APP_ID:
        raise ValueError(error)
    response = captured_response(entry['appInfo'], f'https://api.steamcmd.net/v1/info/{ROHAN_APP_ID}', error)
    raw = response['data'][str(ROHAN_APP_ID)]
    parent = captured_response(entry['parentAppInfo'], f'https://steamraw.com/api/app/{ROHAN_PARENT_ID}/raw', error)
    store = captured_response(entry['baseResponse'],
                              f'https://store.steampowered.com/api/appdetails?appids={ROHAN_APP_ID}&cc=us&l=english', error)
    envelope = store[str(ROHAN_APP_ID)]
    details = envelope['data']
    common, extended = raw['common'], raw['extended']
    parent_app = str(ROHAN_PARENT_ID)
    credits = {item['type']: item['name'] for item in common['associations'].values()}
    released = datetime.fromtimestamp(int(common['steam_release_date']), timezone.utc).date()
    cover = entry['coverEvidence']
    cover_url = urlsplit(cover['url'])
    play = entry['playEvidence']
    fields = entry['fields']
    required = CORRECTED_FIELDS | {'genres'}
    if (response['status'] != 'success' or raw['appid'] != str(ROHAN_APP_ID)
            or common['gameid'] != raw['appid'] or common['type'] != 'DLC' or common['releasestate'] != 'released'
            or common['parent'] != parent_app or extended['dlcforappid'] != parent_app
            or extended['mustownapptopurchase'] != parent_app or raw.get('depots') or raw.get('config')
            or parent['appid'] != parent_app or parent['common']['type'] != 'Game'
            or raw['appid'] not in parent['extended']['listofdlc'].split(',')
            or envelope['success'] is not True or details['steam_appid'] != ROHAN_PARENT_ID or details['type'] != 'game'
            or details['name'] != entry['expectedFields']['name'] or entry['expectedPlatforms'] != ['Windows']
            or set(entry['expectedFields']) != required or set(fields) != required
            or any(fields[key] is not None for key in (*IMPORTED_RECEPTION, 'popularity'))
            or common['name'] != 'The Lord of the Rings Online™: Riders of Rohan™ Heroic Edition Live'
            or released != date(2012, 10, 15) or common['oslist'] != 'windows,macos'
            or any(not credits.get(key) or credits[key] != extended[key] for key in ('developer', 'publisher'))
            or fields['cover'] != cover['url'] or not public_url(cover['url'])
            or cover_url.hostname != 'shared.akamai.steamstatic.com'
            or cover_url.path != f"/store_item_assets/steam/apps/{ROHAN_APP_ID}/{common['header_image']['english']}"
            or not re.fullmatch(r'[0-9a-f]{64}', cover['sha256'])
            or set(common['genres'].values()) != {'37', '29', '3'}
            or set(common['store_tags'].values()) != {'113', '122', '128'} or common['category'] != {'category_20': '1'}
            or play['url'] != ROHAN_NOTES or play['section'] != 'Mounted Combat'
            or 'Riders of Rohan, released on October 15th, 2012.' not in play['excerpt']
            or not play['summary'].strip() or not entry['reason'].strip()
            or not re.fullmatch(r'[0-9a-f]{64}', play['sha256'])
            or play['excerptSha256'] != hashlib.sha256(play['excerpt'].encode()).hexdigest()
            or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', entry['checkedAt'])):
        raise ValueError(error)
    expected = {'name': common['name'].removesuffix(' Live'), 'year': released.year, 'releaseDate': released.isoformat(),
                'productType': 'DLC', 'parentSteamId': ROHAN_PARENT_ID, 'url': ROHAN_NOTES,
                'genres': ['Massively Multiplayer', 'RPG', 'Free To Play'],
                'tags': ['Free to Play', 'RPG', 'Massively Multiplayer'], 'categories': ['MMO'], **credits}
    if any(fields[key] != value for key, value in expected.items()):
        raise ValueError(error)
    return fields


def conviction_configuration_fields(entry):
    """Check the exact AppID 33229 fallback and distinguish its same-numbered depot."""
    identity = entry['id']
    error = f'Steam product evidence does not establish the Conviction configuration alias: {identity}'
    if identity != 'steam-33229' or entry['steamId'] != 33229:
        raise ValueError(error)
    app_info_url = 'https://steamraw.com/api/app/{}/raw'
    details_url = 'https://store.steampowered.com/api/appdetails?appids={}&cc=us&l=en'
    alias = captured_response(entry['appInfo'], app_info_url.format(33229), error)
    base = captured_response(entry['parentAppInfo'], app_info_url.format(33220), error)
    details = [captured_response(entry[key], details_url.format(app_id), error)[str(app_id)]
               for key, app_id in (('baseResponse', 33229), ('parentResponse', 33220))]
    primary = base['depots']['33221']
    language = base['depots']['33229']
    launch = base['config']['launch']['0']
    old, fields = entry['expectedFields'], entry['fields']
    credits = {'developer': 'Ubisoft Montreal', 'publisher': 'Ubisoft'}
    if (alias['appid'] != '33229' or alias['common']['gameid'] != '33229'
            or alias['common']['name'] != CONVICTION_CONFIG_NAME.removesuffix(' (Steam configuration)')
            or alias['common']['type'] != 'Config' or alias.get('config') or alias.get('depots')
            or any(alias['extended'].get(role) != value for role, value in credits.items())
            or base['appid'] != '33220' or base['common']['gameid'] != '33220'
            or base['common']['name'] != "Tom Clancy's Splinter Cell: Conviction"
            or base['common']['type'].lower() != 'game'
            or launch['executable'] != r'src\system\conviction_game.exe'
            or launch['config']['oslist'] != 'windows' or primary['config']['oslist'] != 'windows'
            or not re.fullmatch(r'[0-9]+', primary['manifests']['public']['gid'])
            or language['config'] != {'language': 'swedish', 'oslist': 'windows'}
            or language['manifests']['public']['gid'] != '4023247615730998962'
            or language['manifests']['public']['size'] != '36827'
            or any(row.get('success') is not True or row['data'].get('steam_appid') != 33220
                   or row['data'].get('type') != 'game' or row['data'].get('name') != CONVICTION_STORE_NAME
                   or row['data'].get('platforms') != {'windows': True, 'mac': False, 'linux': False}
                   for row in details)
            or set(old) != CONFIG_ALIAS_FIELDS or old['name'] != CONVICTION_STORE_NAME
            or old['year'] != 2010 or old['platforms'] != entry['expectedPlatforms']
            or old['externalIds'] != {'steam': [33229, 33220], 'wikidata': 'Q907508',
                                      'igdbSlug': 'tom-clancy-s-splinter-cell-conviction'}
            or not entry['reason'].strip() or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', entry['checkedAt'])):
        raise ValueError(error)
    if fields != {
            **old, **credits, 'name': CONVICTION_CONFIG_NAME, 'year': None, 'releaseDate': None,
            'productType': 'Config', 'parentSteamId': 33220, 'url': 'https://store.steampowered.com/app/33220/',
            'genres': [], 'tags': [], 'platforms': [], 'categories': [],
            'externalIds': {'steam': [33229]}, 'crossPlatformSource': None, 'crossPlatformAudience': None,
            **dict.fromkeys((*IMPORTED_RECEPTION, 'popularity'))}:
        raise ValueError(error)
    return fields


def named_edition_fields(entry):
    """Resolve a named replacement release on an unchanged Steam AppID."""
    app_id, identity = entry['steamId'], entry['id']
    error = f'Steam product evidence does not establish the named replacement release: {identity}'
    basename = str(app_id)
    store = captured_response(entry['baseResponse'],
                              f'https://store.steampowered.com/api/appdetails?appids={app_id}&cc=US&l=english', error)
    envelope = store[basename]
    details = envelope['data']
    edition = entry['namedEditionRelease']
    historical = entry['historicalProduct']
    originals, fields = entry['expectedFields'], entry['fields']
    feed = captured_response(entry['publisherNews'],
                             f'https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid={app_id}&count=100&maxlength=0',
                             error)['appnews']
    announcements = {item['gid']: item for item in feed['newsitems']}
    launch = announcements[edition['launchGid']]
    relationship = announcements[edition['relationshipGid']]
    inherited = datetime.strptime(details['release_date']['date'], '%b %d, %Y').date()
    release = datetime.fromtimestamp(launch['date'], timezone.utc).date()
    title, prior_title = details['name'], historical['name']
    relationship_text = f'{title} is a Re-worked game from {prior_title}'
    reworked_launch = (launch['title'] == f'{title} is out now!'
                       and relationship_text in relationship['contents'])
    launch_text = re.sub(r'\[/?(?:b|i)\]', '', launch.get('contents', ''))
    ownership = re.sub(r'\[/?(?:b|i)\]', '', relationship['contents'])
    library_migration = (launch['title'] == f'{title} - Available Now!'
                         and f'{title} is available now' in launch_text
                         and f'{prior_title} will become' in ownership
                         and re.search(rf"you['’]ll receive {re.escape(title)} for free", ownership)
                         and 'in your Steam Library' in ownership)
    rebuilt_edition = (launch['title'] == f'{title} is now available'
                       and launch_text.startswith(f'{title} is out')
                       and 'completely created from scratch' in launch_text
                       and relationship['title'] == f'{title} release date'
                       and ownership.startswith(f'After the success of {prior_title},')
                       and 'created again the whole game from scratch' in ownership)
    if (identity != f'steam-{app_id}' or type(app_id) is not int or envelope['success'] is not True
            or details['steam_appid'] != app_id or details['type'] != 'game' or feed['appid'] != app_id
            or details['release_date']['coming_soon'] is not False or not prior_title or prior_title == title
            or set(originals) != NAMED_EDITION_FIELDS or originals['name'] != title
            or originals['year'] != inherited.year or originals['releaseDate'] not in (None, inherited.isoformat())
            or historical['steamStoreReleaseDate'] != inherited.isoformat() or inherited >= release
            or not (reworked_launch or library_migration or rebuilt_edition)
            or (not rebuilt_edition and launch['author'] != relationship['author'])
            or not launch['author'].strip() or not relationship['author'].strip()
            or relationship['feedname'] != 'steam_community_announcements'
            or launch['feedname'] != 'steam_community_announcements' or relationship['date'] > launch['date']
            or not public_url(launch['url']) or not public_url(relationship['url'])
            or edition['launchUrl'] != launch['url'] or edition['relationshipUrl'] != relationship['url']
            or edition['releaseDate'] != release.isoformat() or not entry['reason'].strip()
            or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', entry['checkedAt'])
            or fields != {**originals, 'year': release.year, 'releaseDate': release.isoformat()}):
        raise ValueError(error)
    return fields


def publisher_dated_edition_fields(entry):
    """Recover a named rerelease from dated publisher records for the exact edition."""
    app_id, identity = entry['steamId'], entry['id']
    error = f'Steam product evidence does not establish the publisher-dated edition: {identity}'
    response_url = f'https://store.steampowered.com/api/appdetails?appids={app_id}&cc=US&l=english'
    envelope = captured_response(entry['baseResponse'], response_url, error)[str(app_id)]
    details = envelope['data']
    inherited = datetime.strptime(details['release_date']['date'], '%b %d, %Y').date()
    edition = entry['namedEditionRelease']
    released = date.fromisoformat(edition['releaseDate'])
    old_fields, fields = entry['expectedFields'], entry['fields']
    title = details['name']
    historical = entry['historicalProduct']
    if (type(app_id) is not int or identity != f'steam-{app_id}' or envelope['success'] is not True
            or details['steam_appid'] != app_id or details['type'] != 'game'
            or details['release_date']['coming_soon'] is not False or not re.search(r'\bHD$', title)
            or set(old_fields) != NAMED_EDITION_FIELDS or old_fields['name'] != title
            or old_fields['year'] != inherited.year or old_fields['releaseDate'] not in (None, inherited.isoformat())
            or not historical['name'].strip() or historical['name'] == title
            or historical['steamStoreReleaseDate'] != inherited.isoformat() or released <= inherited
            or fields != {**old_fields, 'year': released.year, 'releaseDate': released.isoformat()}
            or not entry['reason'].strip() or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', entry['checkedAt'])):
        raise ValueError(error)
    release_day = rf'\b{released.day}(?:st|nd|rd|th)? of {released:%B},? {released.year}\b'
    release_heading = re.compile(rf'^{re.escape(title)} (?:Edition )?released!', re.I)
    hosts = set()
    for source in edition['sources']:
        url, excerpt = source['url'], source['excerpt']
        if (not public_url(url) or not source['title'].strip() or not release_heading.match(excerpt)
                or not re.search(release_day, excerpt, re.I)
                or not re.fullmatch(r'[0-9a-f]{64}', source['rawSha256'])):
            raise ValueError(error)
        hosts.add(urlsplit(url).hostname.removeprefix('www.'))
    if len(hosts) < 2:
        raise ValueError(error)
    return fields


def storefront_launch_after_placeholder(release, app_id, storefront_title, published):
    """Verify the actual launch of an AppID whose imported date precedes release."""
    notice = release['launchAnnouncement']
    launch = date.fromisoformat(notice['date'])
    source_title = notice['name']
    title = escape(source_title)
    body = notice['response']
    url = urlsplit(notice['url'])
    if (url.scheme != 'https' or url.netloc != 'store.steampowered.com'
            or not re.fullmatch(r'/oldnews/\d+', url.path) or url.query or url.fragment
            or not source_title or storefront_title not in {source_title, source_title + ' Collection'}
            or launch <= published or launch.year != release['year']
            or notice['sha256'] != hashlib.sha256(body.encode()).hexdigest()
            or f'<h2 class="pageheader">Now Available - {title}</h2>' not in body
            or f'<div class="date">{launch.day} {launch:%b, %Y}</div>' not in body
            or not re.search(r'<div class="feed">\s*Product Release\s*- Valve\s*</div>', body)
            or not re.search(rf'<a href=[\'\"]https?://store\.steampowered\.com/app/{app_id}/[\'\"]>'
                             rf'{re.escape(title)}</a> is Now Available on Steam\.', body)):
        raise ValueError(f'Steam launch announcement does not correct the imported date: steam-{app_id}')
    return source_title


def original_release_fields(entry):
    """Recover an original release year when the store supplies its later listing date."""
    app_id = entry['steamId']
    identity = entry['id']
    error = f'Steam product evidence does not establish the original release: {identity}'
    store = captured_response(entry['baseResponse'],
                              f'https://store.steampowered.com/api/appdetails?appids={app_id}&cc=US&l=english', error)
    envelope = store[str(app_id)]
    details = envelope['data']
    old_fields, fields = entry['expectedFields'], entry['fields']
    release = entry['originalRelease']
    published = datetime.strptime(details['release_date']['date'], '%b %d, %Y').date()
    year = release['year']
    notice = release.get('launchAnnouncement')
    if (identity != f'steam-{app_id}' or type(app_id) is not int or envelope['success'] is not True
            or details['steam_appid'] != app_id or details['type'] != 'game'
            or details['release_date']['coming_soon'] is not False or set(old_fields) != NAMED_EDITION_FIELDS
            or old_fields['name'] != details['name'] or old_fields['year'] != published.year
            or old_fields['releaseDate'] not in (None, published.isoformat())
            or release['storeReleaseDate'] != published.isoformat() or type(year) is not int
            or not 1970 <= year or year == published.year or bool(notice) != (year > published.year)
            or not entry['reason'].strip()
            or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', entry['checkedAt'])
            or fields != {**old_fields, 'year': year, 'releaseDate': None}):
        raise ValueError(error)

    def normalized_title(text):
        text = re.sub(r'\bTomb Raider (?:IV|VI|V|I{1,3})\b', 'Tomb Raider', text, flags=re.I)
        return ' '.join(word for word in re.findall(r'[a-z0-9]+', text.lower().replace('&', ' and '))
                        if word != 'classic')

    release_qualifier = r' \((?:Classic, )?(?:19|20)\d{2}\)$'
    original_title = (storefront_launch_after_placeholder(release, app_id, details['name'], published) if notice
                      else re.sub(release_qualifier, '', details['name'], flags=re.I))
    title = normalized_title(original_title)
    hosts = set()
    for source in release['sources']:
        url, excerpt = source['url'], source['excerpt']
        if (not public_url(url) or not source['title'].strip() or title not in normalized_title(excerpt)
                or not re.search(rf'\b{year}\b', excerpt) or not re.fullmatch(r'[0-9a-f]{64}', source['rawSha256'])):
            raise ValueError(error)
        hosts.add(urlsplit(url).hostname.removeprefix('www.'))
    if len(hosts) < 2:
        raise ValueError(error)
    return fields


def doom_bfg_edition_fields(entry):
    """Recover the edition name from the playable app behind the shared storefront."""
    identity, app_id = entry['id'], entry['steamId']
    error = f'Steam product evidence does not distinguish the DOOM 3 editions: {identity}'
    bfg = captured_response(entry['appInfo'], 'https://steamraw.com/api/app/208200/raw', error)
    original = captured_response(entry['originalAppInfo'], 'https://steamraw.com/api/app/9050/raw', error)
    store_url = 'https://store.steampowered.com/api/appdetails?appids=208200&l=english&cc=US'
    store = captured_response(entry['baseResponse'], store_url, error)['208200']
    details = store['data']
    title = 'DOOM 3: BFG Edition'
    old_fields, fields = entry['expectedFields'], entry['fields']
    for raw, exact_id, name, executable, depot_id in (
        (bfg, '208200', title, 'Doom3BFG.exe', '208202'),
        (original, '9050', 'DOOM 3', 'Doom3.exe', '9051'),
    ):
        common = raw['common']
        depot = raw['depots'][depot_id]['manifests']['public']
        if (raw['appid'] != exact_id or common['gameid'] != exact_id or common['name'] != name
                or common['type'].casefold() != 'game' or raw['extended']['state'] != 'eStateAvailable'
                or raw['config']['launch']['0']['executable'] != executable
                or int(depot['gid']) <= 0 or int(depot['size']) <= 0):
            raise ValueError(error)
    if (identity != 'steam-208200' or type(app_id) is not int or app_id != 208200
            or store['success'] is not True or details['steam_appid'] != app_id or details['type'] != 'game'
            or details['name'] != 'DOOM 3' or details['release_date']['coming_soon'] is not False
            or 'It was remastered with the DOOM 3: BFG Edition in 2012.' not in details['detailed_description']
            or set(old_fields) != NAMED_EDITION_FIELDS or old_fields['name'] != details['name']
            or old_fields['year'] != datetime.strptime(details['release_date']['date'], '%b %d, %Y').year
            or fields != {**old_fields, 'name': title}
            or not entry['reason'].strip() or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', entry['checkedAt'])):
        raise ValueError(error)
    return fields


def reviewed_fields(entry):
    kind = entry.get('kind', 'parent-dlc')
    if kind == 'parent-video':
        return parent_video_fields(entry)
    if kind == 'historical-parent-expansion':
        return riders_of_rohan_fields(entry)
    if kind == 'configuration-alias':
        return conviction_configuration_fields(entry)
    if kind == 'same-app-named-edition':
        return (publisher_dated_edition_fields(entry) if 'sources' in entry['namedEditionRelease']
                else named_edition_fields(entry))
    if kind == 'same-app-original-release':
        return original_release_fields(entry)
    if kind == 'same-app-storefront-title':
        return doom_bfg_edition_fields(entry)
    app_id = entry['steamId']
    identity = entry['id']
    evidence = entry['appInfo']
    raw = captured_response(evidence, f'https://steamraw.com/api/app/{app_id}/raw',
                            f'Steam product AppInfo archive changed: {identity}')
    fields = entry['fields']
    play = entry['playEvidence']
    compilation = kind == 'same-app-compilation'
    required_fields = COMPILATION_FIELDS if compilation else CORRECTED_FIELDS
    if (set(fields) != required_fields or set(entry['expectedFields']) != required_fields
            or (not compilation and any(fields[key] is not None for key in (*IMPORTED_RECEPTION, 'popularity')))
            or not re.fullmatch(r'[0-9a-f]{64}', play['sha256'])
            or not play['summary'].strip() or not play['section'].strip()
            or not entry['reason'].strip() or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', entry['checkedAt'])):
        raise ValueError(f'Steam product review does not support the displayed fields: {identity}')
    if compilation:
        return doom_compilation_fields(entry, raw)
    common, extended = raw['common'], raw['extended']
    if kind == 'bundled-standalone-game':
        if 'sharedEngineEvidence' in entry:
            return condition_zero_bundle_fields(entry, raw, common, extended)
        if 'pairedStoreEvidence' in entry:
            return wasteland_bundle_fields(entry, raw, common, extended)
        return bundle_fields(entry, raw, common, extended)
    if kind != 'parent-dlc':
        raise ValueError(f'Unsupported Steam product review kind: {identity}')
    parent = int(common['parent'])
    store = entry['baseResponse']
    platforms = entry['expectedPlatforms']
    if (type(app_id) is not int or identity != f'steam-{app_id}' or parent == app_id
            or raw['appid'] != str(app_id) or common['gameid'] != str(app_id) or common['type'] != 'DLC'
            or extended['dlcforappid'] != str(parent) or extended['mustownapptopurchase'] != str(parent)
            or extended['state'] != 'eStateAvailable' or store['requestedAppId'] != app_id
            or store['appId'] != parent or store['name'] != entry['expectedFields']['name']
            or store['type'] != 'game' or store['platforms'] != platforms
            or store['url'] != f'https://store.steampowered.com/api/appdetails?appids={app_id}&l=english&cc=us'
            or not re.fullmatch(r'[0-9a-f]{64}', store['sha256'])):
        raise ValueError(f'Steam product evidence does not resolve a base-game response: {identity}')
    date = datetime.fromtimestamp(int(common['steam_release_date']), timezone.utc).date()
    staff = {assoc['type']: assoc['name'] for assoc in common['associations'].values()}
    if not all(staff.get(role) and staff[role] == extended[role] for role in ('developer', 'publisher')):
        raise ValueError(f'Steam product credits disagree: {identity}')
    cover = urlsplit(fields['cover'])
    if (any(fields[key] != value for key, value in {
                'name': common['name'], 'year': date.year, 'releaseDate': date.isoformat(),
                'productType': 'DLC', 'parentSteamId': parent, **staff}.items())
            or not public_url(fields['cover']) or not cover.hostname.endswith('.steamstatic.com')
            or cover.path != f"/store_item_assets/steam/apps/{app_id}/{common['header_image']['english']}"
            or not public_url(fields['url']) or urlsplit(fields['url']).hostname != 'steamraw.com'
            or not urlsplit(fields['url']).path.startswith(f'/app/{app_id}/')):
        raise ValueError(f'Steam product display fields are unbound: {identity}')
    manual_url = urlsplit(play['url'])
    if (not public_url(play['url']) or not manual_url.hostname.endswith('.steamstatic.com')
            or not manual_url.path.startswith(f'/store_item_assets/steam/apps/{app_id}/manuals/')):
        raise ValueError(f'Steam product is missing exact gameplay evidence: {identity}')
    if ('Simulation' not in fields['tags'] or '599' not in common['store_tags'].values()
            or fields['categories'] != ['Single-player'] or common['category'].get('category_2') != '1'):
        raise ValueError(f'Steam product taxonomy conflicts with its review: {identity}')
    return fields


def apply_steam_product_reviews(games, ledger=None, *, allow_missing=False):
    if ledger is None:
        ledger = json.loads(REVIEW_PATH.read_text(encoding='utf-8'))
    if ledger.get('version') != 1 or not isinstance(ledger.get('entries'), list):
        raise ValueError('Invalid Steam product review file')
    by_id = {game['id']: game for game in games}
    seen, updates = set(), []
    for entry in ledger['entries']:
        identity = entry['id']
        if identity in seen:
            raise ValueError(f'Duplicate Steam product review: {identity}')
        seen.add(identity)
        game = by_id.get(identity)
        if game is None and allow_missing:
            continue
        fields = reviewed_fields(entry)
        if not game or game.get('steamId') != entry['steamId'] or source_hash(game) != entry['sourceDescriptionSha256']:
            raise ValueError(f'Steam product source identity changed: {identity}')
        previous = game.get('steamProductReview')
        kind = entry.get('kind')
        is_video = kind == 'parent-video'
        configuration = kind == 'configuration-alias'
        original_platforms = (previous.get('originalFields', {}).get('platforms')
                              if previous and (is_video or configuration) else game.get('platforms'))
        if original_platforms != entry['expectedPlatforms']:
            raise ValueError(f'Steam product source platforms changed: {identity}')
        originals = entry['expectedFields']
        provenance = {
            'entrySha256': review_hash(entry), 'checkedAt': entry['checkedAt'],
            'sourceDescriptionSha256': entry['sourceDescriptionSha256'],
            'originalFields': originals, 'reason': entry['reason'],
        }
        if configuration:
            parent = by_id.get('steam-33220')
            if ((parent is None and not allow_missing) or
                    (parent is not None and (parent.get('steamId') != 33220
                                             or parent.get('name') != CONVICTION_STORE_NAME
                                             or parent.get('productType') not in (None, 'game')))):
                raise ValueError(f'Steam configuration alias is missing its exact playable parent: {identity}')
            audience = (previous['originalFields'] if previous else game).get('crossPlatformAudience')
            recorded_audience = originals['crossPlatformAudience']
            if (not isinstance(recorded_audience, dict) or not isinstance(audience, dict)
                    or any(audience.get(key) != recorded_audience.get(key) for key in ('source', 'count'))):
                raise ValueError(f'Steam configuration alias audience source changed: {identity}')
            originals = {**originals, 'crossPlatformAudience': audience}
            provenance.update(kind=kind, originalFields=originals, originalDescription=game['description'],
                              sourceUrls=[entry[key]['url'] for key in ('appInfo', 'baseResponse',
                                                                        'parentAppInfo', 'parentResponse')],
                              productRoleEvidence={
                                  'kind': 'steam-configuration', 'parentSteamId': 33220, 'appId': 33229,
                                  'url': entry['appInfo']['url'],
                                  'parentPrimaryDepotId': 33221, 'parentSwedishDepotId': 33229,
                                  'parentSwedishManifestId': '4023247615730998962',
                                  'summary': 'Steam AppID 33229 is a configuration entry. Its storefront '
                                             'serves Splinter Cell Conviction under playable AppID 33220.',
                              })
        elif entry.get('kind') == 'same-app-original-release':
            release = entry['originalRelease']
            if notice := release.get('launchAnnouncement'):
                release = {**release, 'launchAnnouncement': {key: notice[key] for key in ('name', 'date', 'url', 'sha256')}}
            release_urls = [entry['baseResponse']['url'], *(row['url'] for row in release['sources'])]
            if notice:
                release_urls.append(notice['url'])
            provenance.update(kind=entry['kind'], originalRelease=release,
                              sourceUrls=list(dict.fromkeys(release_urls)))
        elif entry.get('kind') == 'same-app-named-edition':
            edition = entry['namedEditionRelease']
            if 'sources' in edition:
                edition_urls = [row['url'] for row in edition['sources']]
            else:
                edition_urls = [entry['publisherNews']['url'], edition['launchUrl'], edition['relationshipUrl']]
            provenance.update(kind=entry['kind'], historicalProduct=entry['historicalProduct'],
                              namedEditionRelease=edition,
                              sourceUrls=list(dict.fromkeys([entry['baseResponse']['url'], *edition_urls])))
        elif kind == 'same-app-storefront-title':
            provenance.update(kind=kind, sourceUrls=[entry[key]['url'] for key in (
                'appInfo', 'originalAppInfo', 'baseResponse')])
        elif kind == 'historical-parent-expansion':
            provenance.update(kind=kind, playEvidence={key: entry['playEvidence'][key] for key in ('url', 'section', 'summary')},
                              sourceUrls=[entry[key]['url'] for key in ('appInfo', 'parentAppInfo', 'baseResponse', 'playEvidence')])
        else:
            evidence_key = 'productRoleEvidence' if is_video else 'playEvidence'
            evidence = entry[evidence_key]
            provenance[evidence_key] = {key: evidence[key] for key in ('url', 'section', 'summary')}
            provenance['sourceUrls'] = [entry['appInfo']['url'], fields['url'], evidence['url']]
        if fields.get('cover'):
            provenance['sourceUrls'].append(fields['cover'])
        if is_video:
            provenance.update(kind='parent-video', productRoleEvidence=evidence,
                              originalDescription=game['description'])
            provenance['sourceUrls'].append(entry['baseResponse']['url'])
        elif entry.get('kind') == 'bundled-standalone-game':
            provenance['kind'] = entry['kind']
            provenance['sourceUrls'].append(entry['originalRelease']['url'])
            if 'sharedEngineEvidence' in entry:
                provenance['originalCredits'] = entry['originalCredits']
                provenance['steamCredits'] = {'developer': 'Valve', 'publisher': 'Valve'}
                source_urls = [entry['sharedEngineEvidence']['baseAppInfo']['url'],
                               entry['sharedEngineEvidence']['contentManifest']['url'],
                               entry['packageEvidence']['url'], entry['baseResponse']['url'],
                               *(receipt['url'] for receipt in entry['originalCredits'].values())]
                provenance['sourceUrls'] = list(dict.fromkeys(provenance['sourceUrls'] + source_urls))
            elif 'pairedStoreEvidence' in entry:
                pair = entry['pairedStoreEvidence']
                source_urls = [entry['baseResponse']['url'], entry['packageEvidence']['url'],
                               entry['coverEvidence']['sourceUrl'],
                               *(pair[key]['url'] for key in ('siblingAppInfo', 'siblingResponse',
                                                              'publisherBundleNotice', 'referenceGuide'))]
                provenance['sourceUrls'] = list(dict.fromkeys(provenance['sourceUrls'] + source_urls))
        elif entry.get('kind') == 'same-app-compilation':
            historical = entry['historicalProduct']
            # A partial import may calibrate the same historical source count differently.
            historical_fields = previous.get('originalFields', {}) if previous else game
            audience = historical_fields.get('crossPlatformAudience') or {}
            if any(audience.get(key) != originals['crossPlatformAudience'][key] for key in ('source', 'count')):
                raise ValueError(f'Steam product historical audience source changed: {identity}')
            originals = {**originals, 'crossPlatformAudience': audience}
            provenance['originalFields'] = originals
            provenance.update(kind=entry['kind'], historicalProduct=historical,
                              compilationRelease=entry['compilationRelease'])
            source_urls = [entry['baseResponse']['url'], historical['releaseSourceUrl'],
                           historical['dosSourceUrl'], historical['accessSourceUrl']]
            provenance['sourceUrls'] = list(dict.fromkeys(provenance['sourceUrls'] + source_urls))
        if previous == provenance and all(game.get(k) == v for k, v in fields.items()):
            continue
        if previous is not None or any(game.get(k) != v for k, v in originals.items()):
            raise ValueError(f'Steam product imported fields changed: {identity}')
        updates.append((game, fields, provenance))
    for game, fields, provenance in updates:
        game.update(fields, steamProductReview=provenance)
    return len(updates)
