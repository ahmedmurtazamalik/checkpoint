"""Replay current native Steam desktop additions against an exact AppID."""
from __future__ import annotations

import hashlib
import json
import re
from urllib.parse import parse_qs, urlsplit


SUPPORTED_ADDITIONS = {'Linux': ('linux', 'linux'), 'macOS': ('mac', 'macos')}


def shared_linux_depot_support(capture, review, executable):
    """Check a Linux launcher and its Linux Java runtime in a mixed-OS depot."""
    depot, build, manifest = (str(review[field]) for field in ('depotId', 'buildId', 'manifestId'))
    url = f'https://steamdb.info/depot/{depot}/'
    if (capture['url'] != url or hashlib.sha256(capture['body'].encode()).hexdigest() != capture['sha256']
            or not re.fullmatch(r'linux/[A-Za-z0-9_][A-Za-z0-9_.-]*', executable)):
        return False
    snapshot = json.loads(capture['body'])
    if (snapshot['url'] != url or snapshot['retrievedAt'] != review['checkedAt']
            or str(snapshot['depotId']) != depot or snapshot['buildId'] != build or snapshot['manifestId'] != manifest):
        return False
    metadata = '\n'.join(snapshot['metadata'])
    if not (re.search(r'(?m)^L\d+: Depot ID\s*\|\s*' + re.escape(depot) + r'$', metadata)
            and re.search(r'(?m)^L\d+: Build ID\s*\|\s*【\d+†' + re.escape(build) + r'】$', metadata)
            and re.search(r'(?m)^L\d+: Displaying manifest ' + re.escape(manifest) + r' dated ', metadata)):
        return False
    files = set()
    for row in snapshot['rows']:
        match = re.fullmatch(r'L\d+: ([^|]+?)\s*\|\s*\|\s*[1-9]\d*(?:\.\d+)? (?:B|KiB|MiB|GiB)', row)
        if match:
            files.add(match[1])
    return {executable, 'linux/jre/bin/java'} <= files


def native_desktop_release(review, steam_id, checked_at):
    """Require a current Steam platform flag and a released native executable depot."""
    try:
        platform = review['platform']
        store_os, app_os = SUPPORTED_ADDITIONS[platform]
        store, app_info = review['store'], review['appInfo']
        store_url = urlsplit(store['url'])
        raw_id = str(steam_id)
        if (review['checkedAt'] != checked_at or store_url.scheme != 'https'
                or store_url.netloc != 'store.steampowered.com' or store_url.path != '/api/appdetails'
                or parse_qs(store_url.query).get('appids') != [raw_id]
                or app_info['url'] != f'https://steamraw.com/api/app/{steam_id}/raw'):
            raise ValueError('wrong Steam launch evidence locator')
        for capture in (store, app_info):
            if hashlib.sha256(capture['body'].encode()).hexdigest() != capture['sha256']:
                raise ValueError('Steam launch evidence capture changed')
        response = json.loads(store['body'])[raw_id]
        product = response['data']
        raw = json.loads(app_info['body'])
        published = raw['depots']['branches']['public']
        depot_id = str(review['depotId'])
        depot = raw['depots'][depot_id]
        manifest = depot['manifests']['public']
        launch = raw['config']['launch'][str(review['launchIndex'])]
        executable = launch['executable']
        supported_launch = (executable.lower().endswith('.app') or '/Contents/MacOS/' in executable
                            if platform == 'macOS' else not executable.lower().endswith('.exe'))
        depot_os = depot.get('config', {}).get('oslist')
        shared_files = review.get('sharedDepotFiles')
        supported_depot = depot_os == app_os and shared_files is None
        if shared_files is not None and platform == 'Linux' and not depot_os:
            supported_depot = shared_linux_depot_support(shared_files, review, executable)
        if (response['success'] is not True or product['steam_appid'] != steam_id
                or product['platforms'][store_os] is not True or raw['appid'] != raw_id
                or app_os not in raw['common']['oslist'].split(',')
                or not supported_depot or str(manifest['gid']) != review['manifestId']
                or str(published['buildid']) != review['buildId']
                or launch['config']['oslist'] != app_os or executable != review['executable']
                or not executable.strip() or not supported_launch):
            raise ValueError(f'the current exact Steam game lacks the claimed {platform} package')
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ValueError(f'Invalid native Steam desktop release for AppID {steam_id}: {error}') from error
    captures = [store, app_info] if shared_files is None else [store, app_info, shared_files]
    return {'checkedAt': checked_at, 'steamId': steam_id, 'platform': platform,
            'sources': [capture['url'] for capture in captures], 'sourceSha256s': [capture['sha256'] for capture in captures],
            'depotId': review['depotId'], 'manifestId': review['manifestId'], 'buildId': review['buildId']}


def proton_compatibility_release(review, steam_id, checked_at):
    """Confirm that an advertised Linux option only launches the Windows release."""
    try:
        store, app_info = review['store'], review['appInfo']
        locator = urlsplit(store['url'])
        raw_id = str(steam_id)
        if (review['checkedAt'] != checked_at or locator.scheme != 'https'
                or locator.netloc != 'store.steampowered.com' or locator.path != '/api/appdetails'
                or parse_qs(locator.query).get('appids') != [raw_id]
                or app_info['url'] != f'https://steamraw.com/api/app/{steam_id}/raw'):
            raise ValueError('Wrong Steam compatibility evidence locator')
        for capture in (store, app_info):
            if hashlib.sha256(capture['body'].encode()).hexdigest() != capture['sha256']:
                raise ValueError('Steam compatibility evidence capture changed')
        response = json.loads(store['body'])[raw_id]
        product = response['data']
        app = json.loads(app_info['body'])
        operating_systems = [re.search(r'<strong>OS:</strong>\s*([^<]+)', product['linux_requirements'][level])
                             for level in ('minimum', 'recommended')]
        if (response['success'] is not True or product['steam_appid'] != steam_id
                or not all(product['platforms'][name] is True for name in ('windows','linux'))
                or app['appid'] != raw_id or app['common']['oslist'] != 'windows'
                or not all(match and re.fullmatch(r'[^+]+\+\s*Proton', match[1].strip(), re.IGNORECASE)
                           for match in operating_systems)):
            raise ValueError('The exact Steam product does not establish a Proton-only Linux listing')
        launches = list(app['config']['launch'].values())
        windows_launches = [launch for launch in launches if launch['executable'].lower().endswith('.exe')
                            and launch.get('config', {}).get('oslist') == 'windows']
        ancillary = [launch for launch in launches if launch.get('description') == 'Show Key'
                     and launch['executable'].lower().endswith('.png') and not launch.get('config')]
        depots = [entry for key, entry in app['depots'].items() if key.isdigit()]
        if (not windows_launches or len(launches) != len(windows_launches) + len(ancillary)
                or not depots or not all(depot.get('config', {}).get('oslist') == 'windows'
                                         and depot.get('manifests', {}).get('public', {}).get('gid')
                                         for depot in depots)):
            raise ValueError('A Windows-only launch and public depot set could not be verified')
        build = str(app['depots']['branches']['public']['buildid'])
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ValueError(f'Invalid Proton-only Linux release evidence for AppID {steam_id}: {error}') from error
    return {'checkedAt':checked_at,'steamId':steam_id,'nativePlatform':'Windows','compatibilityPlatform':'Linux',
            'sources':[store['url'],app_info['url']],'sourceSha256s':[store['sha256'],app_info['sha256']],
            'buildId':build,'launchFiles':[launch['executable'] for launch in windows_launches]}
