"""Replay Mystic Heroes home scope and the separately sold linked GBA RPG."""

from copy import deepcopy
from datetime import date

from console_retained_editions import archived_product_cards


GAME_ID = 'wikidata-Q3331738'
TITLE = 'Mystic Heroes'
YEAR = 2002
METHOD = 'mystic-heroes-sold-separate-link-rpg-v1'
CREDIT = 'mystic-heroes-exclude-handheld-developer-credit'
ORIGINAL = ['GameCube', 'PlayStation 2']
PLATFORMS = [*ORIGINAL, 'PlayStation 3']
EXCLUDED = ['Game Boy Advance']
ARTICLE = 'https://en.wikipedia.org/wiki/Mystic_Heroes'
ARTICLE_SHA = '65a4a527f31c1ab827c67dc918d4426bbb3ad4c1da203c2995e6b64be5ef8101'
RAW_PLATFORMS = '[[GameCube]], [[Game Boy Advance]], [[PlayStation 2]]'
RAW_DEVELOPER = '[[Koei]] <br /> [[Quintet (company)|Quintet]] <small>(GBA)</small>'
DOCS = {
    'gameCube': 'https://www.nintendo.co.jp/ngc/before/2002.html',
    'playStation2': 'https://www.gamecity.ne.jp/products/products/ee/Rlhousin_c.htm',
    'gameBoyAdvance': 'https://www.nintendo.co.jp/n08/before/02_0103.html',
    'linkRelationship': 'https://game.watch.impress.co.jp/docs/20020913/batt.htm',
}
PS3_STORE = 'https://blog.playstation.com/?p=115490'
PS3_DATE = '2013-09-10'
PS3_HEADING = 'Mystic Heroes PS2 Classic ($9.99)'
LINK_QUOTE = ('ニンテンドーゲームキューブ用ソフトとして発売されていた「バトル封神」は、'
              'ゲームボーイアドバンスの「マジカル封神」とリンクすることで特別の「宝貝」を手に入れることができた')
HOME_SOURCES = [
    {'sourceUrl': DOCS['gameCube'], 'platforms': ['GameCube'],
     'basis': 'Nintendo released-software roster lists Koei’s original action game Battle Houshin on March 29, 2002.'},
    {'sourceUrl': DOCS['playStation2'], 'platforms': ['PlayStation 2'],
     'basis': 'Koei’s own active catalog lists Chou Battle Houshin on PlayStation 2 with rune combat and multiplayer.'},
]
HANDHELD = {'name': 'Magical Houshin', 'sourceUrl': DOCS['gameBoyAdvance'], 'platforms': EXCLUDED,
            'relationship': 'separate-adaptation',
            'basis': 'Nintendo lists a separately sold RPG. Koei’s contemporary press coverage describes optional linked rune rewards for the GameCube action game.'}


def exact_article(data, box, digest):
    return (data.get('wikidataId') == 'Q3331738' and data.get('pageId') == 3529951
            and data.get('sourceUrl') == ARTICLE and data.get('lastRevisionId') == 1349553094
            and data.get('revisionWikitextSha256') == digest(data.get('revisionWikitext') or '') == ARTICLE_SHA
            and box.get('title') == TITLE and box.get('platforms') == RAW_PLATFORMS
            and box.get('developer') == RAW_DEVELOPER)


def issued_scope(pages):
    gamecube, ps2, gba, relation = (pages[role] for role in DOCS)
    return ('2002.3.29\nバトル封神\nコーエー\nアクション' in gamecube['text']
            and '2002.3.29\nマジカル封神\nコーエー\nふしぎＲＰＧ' in gba['text']
            and (b'alt="' + '超・バトル封神'.encode('euc_jp') + b'"') in ps2['raw']
            and 'PlayStation 2\n発売中' in ps2['text']
            and '入手出来る宝貝の数は約70種類！' in ps2['text']
            and 'PS2「超・バトル封神」' in relation['title'] and LINK_QUOTE in relation['text'])


def supporting_proof(game, data, box, hardware, maintained, *, root, extract, digest):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != YEAR
            or game.get('platforms') != PLATFORMS or not maintained or maintained.get('value') != PLATFORMS
            or not exact_article(data, box, digest) or hardware.get('sourceConsolePlatforms') != ['GameCube', *EXCLUDED, 'PlayStation 2']
            or hardware.get('sourceNonConsolePlatforms') != [] or hardware.get('sourceFieldError')):
        return None
    claims = [item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD]
    if len(claims) != 1:
        return None
    claim, = claims
    if (claim.get('kind') != 'original-product-scope-review' or claim.get('metadataOnly') is not True
            or claim.get('sourceUrl') != ARTICLE or claim.get('sourceSha256') != ARTICLE_SHA
            or claim.get('sourceRevision') != data['lastRevisionId'] or claim.get('platforms') != PLATFORMS
            or claim.get('platformFieldSha256') != digest(RAW_PLATFORMS)
            or claim.get('releaseFieldSha256') != digest(box.get('released', ''))
            or claim.get('originalSources') != HOME_SOURCES or claim.get('excludedReleases') != [HANDHELD]
            or not claim.get('basis')):
        return None
    pages = archived_product_cards(claim.get('primaryArtifacts', {}), root=root, urls=DOCS,
                                  minimum=date(2002, 11, 16), extract=extract, digest=digest)
    if not pages or not issued_scope(pages):
        return None
    return {**deepcopy(claim), 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': EXCLUDED,
            'metadataOnlyIdentitySources': [],
            'definition': 'Retain the two home editions and the later PlayStation 3 download. Magical Houshin is a distinct Game Boy Advance RPG linked to the GameCube action game.'}


def developer_scope(game, data, field, raw_field, maintained, hardware, digest, license_fields):
    if (field != 'developer' or game.get('id') != GAME_ID or raw_field != RAW_DEVELOPER or not maintained
            or hardware.get('originalProductScopeReview', {}).get('sourceMethod') != METHOD
            or hardware.get('holds') or maintained.get('value') != 'Koei'):
        return None
    matches = [item for item in maintained['evidence'] if item.get('kind') == CREDIT
               and item.get('metadataOnly') is True and item.get('sourceUrl') == ARTICLE
               and item.get('sourceSha256') == ARTICLE_SHA and item.get('sourceRevision') == data['lastRevisionId']
               and item.get('fieldSha256') == digest(RAW_DEVELOPER)
               and item.get('excludedValue') == 'Quintet (GBA)']
    if len(matches) != 1:
        return None
    return ['Koei'], [{**matches[0], 'section': 'Infobox video game.developer', **license_fields}]
