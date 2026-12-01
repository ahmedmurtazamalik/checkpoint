"""Replay Mercenary Force's original credits and later regional packaging."""

from datetime import datetime, timezone
import json

from console_manual_ocr import extract_manual_ocr
from console_reclassified_profiles import ARCHIVE, sha


GAME_ID = 'wikidata-Q11443252'
TITLE = 'Mercenary Force'
KIND = 'archived-mercenary-force-credits-v1'
COMPANIES = {
    'developer': ['Live Planning'],
    'publisher': ['Meldac (Japan)', 'Meldac of America (US)', 'Nintendo (Europe)'],
}
ROLES = {
    'developer': {'Live Planning': 'developer', 'Lenar': 'licensor'},
    'publisher': dict.fromkeys(COMPANIES['publisher'], 'regional publisher'),
}
SOURCES = {
    'japaneseManual': ('https://gbdbstorage.s3.amazonaws.com/manuals/dmg/DMG-TKJ_Ja_0.pdf', '.pdf',
                       '56208cb3d6ac0f9080859a0becb2f285ee8885c08ec16a13fd2c49934c8ce7ca'),
    'americanManual': ('https://gbdbstorage.s3.amazonaws.com/manuals/dmg/DMG-TK-USA_En_0.pdf', '.pdf',
                       '27d34380ad2111bfc9c2e636471116aa1979d987c60f99313dd22da81b70e3d3'),
    'europeanPackaging': ('https://www.game-boy-database.com/back/1230.jpg', '.jpg',
                          'c4576c10b70a791f91c2f2a8327b072a16254c99e0eec17b85daa71232eb2b21'),
    'printedReview': ('https://electronicsandbooks.com/edt/manual/Magazine/R/Retro%20Gamer%20UK/29.pdf#page=30', '.search.json',
                      '64d0c2ab0ae0cceea6506300d18975c1cd834a8c9c45654cb5037551e270a38a'),
}
PRINT_QUERY = '"CHEAP AS CHIPS" "MERCENARY FORCE" "LICENSED FROM LENAR" 29'
VISUAL_QUOTES = {
    'americanManual': {'page': 13, 'quote': 'Distributed by Meldac of America, Inc.'},
    'europeanPackaging': {'productCode': 'DMG-TK-FAH', 'quote': 'Licensed from Meldac, Inc. to Nintendo Co., Ltd.'},
}


def read_artifact(root, role, item):
    url, suffix, fingerprint = SOURCES[role]
    relative = ARCHIVE / (sha(url)[:24] + '-' + fingerprint[:12] + suffix)
    path = (root / relative).resolve()
    if (item['sourceUrl'] != url or item['rawFile'] != relative.as_posix() or item['rawSha256'] != fingerprint
            or not path.is_relative_to((root / ARCHIVE).resolve())
            or datetime.fromisoformat(item['fetchedAt']).date() > datetime.now(timezone.utc).date()):
        raise ValueError('Wrong exact Mercenary Force archive')
    if role in VISUAL_QUOTES and item.get('visualInspection') != VISUAL_QUOTES[role]:
        raise ValueError('Missing visually inspected original Mercenary Force packaging or manual')
    raw = path.read_bytes()
    if sha(raw) != fingerprint:
        raise ValueError('Mercenary Force original archive bytes changed')
    return raw


def replay(game, source, field, raw_field, item, *, root):
    expected_raw = '' if field == 'developer' else 'Meldac of America (US)'
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 1990
                or game['platforms'] != ['Game Boy'] or item['kind'] != KIND or item['field'] != field
                or game[field] != ', '.join(COMPANIES[field]) or item.get('companies') != COMPANIES[field]
                or item.get('roles') != ROLES[field] or item.get('metadataOnly') is not True
                or raw_field != expected_raw or item.get('fieldSha256') != sha(raw_field)
                or item['sourceUrl'] != source['sourceUrl'] or item['sourceRevision'] != source['lastRevisionId']
                or item['sourceSha256'] != source['revisionWikitextSha256']):
            return False
        artifacts = item['creditDocuments']
        if set(artifacts) != set(SOURCES):
            return False
        records = {role: read_artifact(root, role, artifact) for role, artifact in artifacts.items()}
        manual = extract_manual_ocr(records['japaneseManual'], [1, 2, 10], language='jpn')
        if (manual['ocr'] != artifacts['japaneseManual']['ocr']
                or 'DMG -TK' not in manual['pages'][0]
                or 'MELDAC の ゲー ム ボ ー イ' not in manual['pages'][1]
                or '(C)1990 MELDAC/LIVE PLANNING' not in manual['pages'][9]
                or '発売 元\n株 式 会 社 メル ダッ ク' not in manual['pages'][9]):
            return False
        indexed = json.loads(records['printedReview'])
        lines = [line.strip() for line in indexed['responseText'].splitlines()]
        return (indexed['provider'] == 'openai-web' and indexed['sourceUrl'] == SOURCES['printedReview'][0]
                and indexed['request'] == {'search_query': [{'q': PRINT_QUERY, 'domains': ['electronicsandbooks.com']}]}
                and lines[0] == '» CHEAP AS CHIPS: MERCENARY FORCE (' + indexed['sourceUrl'] + ')'
                and {'**MERCENARY FORCE**', '» SYSTEM: GAME BOY', '» RELEASED: 1990', '» PUBLISHER: MELDAC',
                     '» DEVELOPER: LIVE PLANNING', '[LICENSED FROM LENAR]'}.issubset(lines))
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError):
        return False
