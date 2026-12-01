"""Replay the original Game Boy Color review and developer publisher credit."""

from datetime import datetime, timezone

from console_reclassified_profiles import ARCHIVE, sha


GAME_ID = 'wikidata-Q16677736'
TITLE = 'Spirou: The Robot Invasion'
PUBLISHER = 'Ubi Soft'
KIND = 'archived-spirou-developer-publisher-panel-v1'
ROOT_URL = 'https://web.archive.org/web/20020304222451id_/http://www.planetvg.com:80/Essai_site/'
DEVELOPER_PAGE = ROOT_URL + 'Spirou_page.htm'
DEVELOPER_PANEL = ROOT_URL + 'spirou.jpg'
REVIEW = 'https://archive.org/download/game-boy-official-magazine-4/Game%20Boy%20Official%20Magazine%204.pdf'
PRINT_TITLE = 'Spirou Robot Invasion'
PRINT_HARDWARE = 'Game Boy X Game Boy Color y'
PUBLISHER_QUOTE = 'Publisher : Ubi Soft'
ARTIFACTS = {
    'page': (DEVELOPER_PAGE, '.html', '284f4b55b8137d50f3112d790a454f224398f5b59265cb1c0b4bfe881f18c07d'),
    'panel': (DEVELOPER_PANEL, '.jpg', 'dfd6ea9a130303bf826267a92e43472b6a8bfcf261d622305eabb097845ff6e5'),
}
PANEL_INSPECTION = {
    'title': 'SPIROU : The robot invasion',
    'device': 'GAME BOY COLOR',
    'studio': 'Planet Interactive Development',
    'publisherQuote': PUBLISHER_QUOTE,
}


def review_title(canonical, printed, url, text):
    header = PRINT_TITLE + '\nBy Ubi Soft Price £24.99 Game Link X Infra Red ✓\n' + PRINT_HARDWARE
    return (canonical == TITLE and printed == PRINT_TITLE and url == REVIEW and text.startswith(header + '\n')
            and "mistakenly freed the evil Cyanida" in text and 'the robot factory' in text)


def review_hardware(quote, platform, title, url):
    return (quote, platform, title, url) == (PRINT_HARDWARE, 'Game Boy Color', PRINT_TITLE, REVIEW)


def archived_bytes(root, role, proof):
    url, suffix, fingerprint = ARTIFACTS[role]
    relative = ARCHIVE / (sha(url)[:24] + '-' + fingerprint[:12] + suffix)
    path = (root / relative).resolve()
    observed = datetime.fromisoformat(proof['fetchedAt']).date()
    if (proof['sourceUrl'] != url or proof['rawFile'] != relative.as_posix() or proof['rawSha256'] != fingerprint
            or not path.is_relative_to((root / ARCHIVE).resolve()) or observed > datetime.now(timezone.utc).date()):
        raise ValueError('Wrong original Planet Interactive Spirou artifact')
    raw = path.read_bytes()
    if sha(raw) != fingerprint:
        raise ValueError('Original Planet Interactive Spirou bytes changed')
    return raw


def publisher_scope(game, article, box, maintained, root):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 2000
                or game['platforms'] != ['Game Boy Color'] or game['publisher'] != PUBLISHER
                or box.get('publisher') or box.get('producer') != '[[Ubi Soft]]'
                or box.get('developer') != PANEL_INSPECTION['studio'] or maintained['value'] != PUBLISHER):
            return None
        proof, = (item for item in maintained['evidence'] if item.get('kind') == KIND)
        if (proof['field'] != 'publisher' or proof['sourceUrl'] != DEVELOPER_PANEL
                or proof['companies'] != [PUBLISHER] or proof['metadataOnly'] is not True
                or proof['sourceRevision'] != 'Wayback 20020304222451'
                or proof['sourceSha256'] != ARTIFACTS['panel'][2] or proof['excerpt'] != PUBLISHER_QUOTE
                or proof['selectedSourceUrl'] != article['sourceUrl']
                or proof['selectedSourceRevision'] != article['lastRevisionId']
                or proof['selectedSourceSha256'] != article['revisionWikitextSha256']
                or proof['producerFieldSha256'] != sha(box['producer'])
                or proof['visualInspection'] != PANEL_INSPECTION):
            return None
        artifacts = proof['creditDocuments']
        if set(artifacts) != set(ARTIFACTS):
            return None
        page = archived_bytes(root, 'page', artifacts['page'])
        panel = archived_bytes(root, 'panel', artifacts['panel'])
        if page.count(b'<img src="spirou.jpg" width="753" height="589">') != 1 or not panel.startswith(b'\xff\xd8'):
            return None
        return [PUBLISHER], [proof]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
