"""Verify the Bandai sequel's release against the separately boxed predecessor."""
from datetime import date, datetime, timezone

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q7322237'
TITLE = 'Ribbit King'
KIND = 'archived-ribbit-king-sequel-release-chronology'
YEAR = 2003
RELEASE = '2003-07-11'
PLATFORMS = ['GameCube', 'PlayStation 2']
HARDWARE = '[[GameCube]], [[PlayStation 2]]'
PREDECESSOR_HARDWARE = '[[PlayStation (console)|PlayStation]]'
NINTENDO = 'https://www.nintendo.co.jp/ngc/before/03_0108.html'
INFINITY = 'https://www.infinity-soft.co.jp/?page_id=117'


def article_claim(game, article, boxes, digest):
    raw = article['revisionWikitext']
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != YEAR
            or game.get('platforms') != PLATFORMS or article.get('title') != TITLE
            or article.get('wikidataId') != 'Q7322237' or article.get('pageId') != 2811569
            or article.get('revisionWikitextSha256') != digest(raw) or len(boxes) != 2):
        return None
    sequel, predecessor = boxes
    lead = raw.split('\n==', 1)[0]
    if (sequel.get('title') != TITLE or sequel.get('platforms') != HARDWARE
            or sequel.get('image') != 'RibbitKing.jpg' or sequel.get('publisher') != '[[Bandai]]'
            or "'''GameCube'''<br/>{{vgrelease|JP|11 July 2003|" not in sequel.get('released', '')
            or "'''PlayStation 2'''<br/>{{vgrelease|JP|18 December 2003|" not in sequel.get('released', '')
            or predecessor.get('title') != 'Kero Kero King' or predecessor.get('platforms') != PREDECESSOR_HARDWARE
            or predecessor.get('publisher') != '[[Media Factory]]' or '2000' not in predecessor.get('released', '')
            or "It is the successor to ''Kero Kero King'', released only in Japan in 2000" not in lead
            or 'Japanese title: {{nihongo|' not in lead
            or 'ケロケロキングDX' not in lead or 'ケロケロキング スーパーDX' not in lead):
        return None
    return {
        'sequelDate': RELEASE, 'sequelPlatforms': PLATFORMS,
        'sequelReleaseFieldSha256': digest(sequel['released']),
        'predecessorTitle': predecessor['title'], 'predecessorYear': 2000,
        'predecessorPlatform': 'PlayStation',
        'predecessorReleaseFieldSha256': digest(predecessor['released']),
    }


def primary_claim(artifacts, root, cutoff):
    if set(artifacts) != {'manufacturerRoster', 'developerWorks'}:
        return None
    nintendo_row = '2003.7.11\nケロケロキングＤＸ\nバンダイ\nスポーツ'
    works_rows = ('ケロケロキング スーパーDX［2003年］\nプレイステーション２\n(株）バンダイ\n'
                  'ケロケロキングDX［2003年］\nゲームキューブ\n(株）バンダイ')
    for key, url, markers in (
            ('manufacturerRoster', NINTENDO, ('▼2003年1月〜8月発売ソフト', nintendo_row)),
            ('developerWorks', INFINITY, (works_rows,))):
        artifact = artifacts[key]
        acquired = datetime.fromisoformat(artifact['acquiredAt']).date()
        if (artifact.get('format') != 'html' or date.fromisoformat(RELEASE) > min(acquired, cutoff)
                or acquired > datetime.now(timezone.utc).date()):
            return None
        text = archived_text(artifact, url, root)
        if any(text.count(quote) != 1 for quote in markers):
            return None
    return {'releaseDate': RELEASE, 'manufacturerRow': nintendo_row, 'developerRows': works_rows}
