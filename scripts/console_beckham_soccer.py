"""Replay the original David Beckham Soccer studio and regional publishing credits."""

from console_manual_ocr import extract_manual_ocr
from console_reclassified_profiles import archived_text, sha
from console_zelda_original_release import verified_bytes


GAME_ID = 'wikidata-Q5231242'
TITLE = 'David Beckham Soccer'
HARDWARE = ['PlayStation', 'PlayStation 2', 'Xbox', 'Game Boy Advance', 'Game Boy Color']
DEVELOPMENT = 'archived-david-beckham-soccer-original-development-credits'
PUBLISHING = 'archived-david-beckham-soccer-original-publishing-credits'
PRESS = 'https://www.nintendoworldreport.com/news/7319/majesco-announces-david-beckham-soccer'
RELEASES = 'https://www.mobygames.com/game/9027/david-beckham-soccer/releases/'
PLAYSTATION = 'https://www.videogamemanual.com/ps1/David%20Beckham%20Soccer%20%28USA%29.pdf'
PLAYSTATION_SHA = '65b7f21b2f96e40686e4d52a5bd5bc79eaa0bf3e296f0f272b8d45b640308397'
BOXES = {
    'advancePal': ('https://images.launchbox-app.com/b41f8a95-a300-4667-be3f-f53fb8a45e16.jpg',
                   'e219975618ec1df63c0a5f3cc4ce203840f1a90f2af91ab508c3b1a0c6260123', 'AGB P ABQP'),
    'colorPal': ('https://www.gamesdatabase.org/Media/SYSTEM/Nintendo_Game_Boy_Color/BoxBack/big/'
                 'David_Beckham_Soccer_-_2002_-_Rage_Software.jpg',
                 '871190aeaf86f6a44feb33e4d2a8530b227e6a469c062072937e8e7e4d7561d0', 'CGB P BJ2P'),
    'advanceNorthAmerica': ('https://images.launchbox-app.com/6f2e9542-6afc-4bdc-a752-8ab71322b995.jpg',
                            'ce2d465d8b8e2815ec698f12faa6593edcb7a0fbd0b1c1a3ab0385ed2dbd373d', 'AGB-ABQE-USA'),
}
FIELDS = {
    'developer': (DEVELOPMENT, '[[Rage Software]]<br /> Yoyo Entertainment, [[Majesco]] (GBA and GBC versions)',
                  ['Rage Software', 'Yoyo Entertainment, Majesco (GBA and GBC versions)'],
                  ['Rage Software (PlayStation, PlayStation 2, Xbox)', 'Yoyo Entertainment (Game Boy Advance, Game Boy Color)']),
    'publisher': (PUBLISHING, 'Rage Software', ['Rage Software'],
                  ['Rage Software', 'Majesco Sales (North American PlayStation, Game Boy Advance)']),
}


def credit_sources(artifacts, root):
    notice = archived_text(artifacts['publishingNotice'], PRESS, root)
    release = archived_text(artifacts['handheldReleaseArchive'], RELEASES, root)
    advance = release.partition('#### Game Boy Advance\n')[2].partition('\n#### ')[0]
    color = release.partition('#### Game Boy Color\n')[2].partition('\n#### ')[0]
    manual = artifacts['playStationManual']
    if (manual['rawSha256'] != PLAYSTATION_SHA or 'is being created by UK-based Rage Software' not in notice
            or 'one of the fastest-growing publishers of interactive entertainment software' not in notice
            or 'Published by: | Majesco Sales, Inc.\nDeveloped by: | Yoyo Entertainment Ltd.' not in advance
            or 'Published by: | Rage Games Ltd.\nDeveloped by: | Yoyo Entertainment Ltd.' not in color):
        return False
    extracted = extract_manual_ocr(verified_bytes(manual, PLAYSTATION, '.pdf', root), [4, 31])
    if (manual['ocr'] != extracted['ocr'] or manual['textSha256'] != sha(extracted['text'])
            or 'David Beckham Soccer' not in extracted['pages'][3]
            or 'Majesco Sales, Inc. Limited Warranty' not in extracted['pages'][30]):
        return False
    north_american_cart = artifacts['northAmericanCart']
    if (north_american_cart['rawSha256'] != '2ca5f6985a84ba3a6a748579b65350ed51e28e20867406957c6b1789670f48ea'
            or not verified_bytes(north_american_cart, 'https://images.launchbox-app.com/b7bbce6f-6662-4f28-b6c5-401b82e0e599.png',
                                  '.png', root).startswith(b'\x89PNG\r\n\x1a\n')):
        return False
    for key, (url, raw_hash, code) in BOXES.items():
        package = artifacts[key]
        if (package['rawSha256'] != raw_hash or package['productCode'] != code
                or not verified_bytes(package, url, '.jpg', root).startswith(b'\xff\xd8\xff')):
            return False
    return True


def company_scope(game, article, field, raw, values, maintained, *, root):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 2001
            or game.get('platforms') != HARDWARE or field not in FIELDS or not maintained):
        return None
    kind, original, parsed, companies = FIELDS[field]
    if raw != original or values != parsed or maintained.get('value') != ', '.join(companies):
        return None
    try:
        proof, = (item for item in maintained['evidence'] if item.get('kind') == kind)
        if (proof['field'] != field or proof['metadataOnly'] is not True or proof['sourceUrl'] != PRESS
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['fieldSha256'] != sha(raw) or proof['sourceValues'] != parsed or proof['companies'] != companies
                or not proof['basis'] or not credit_sources(proof['productionDocuments'], root)):
            return None
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    return companies, [proof]
