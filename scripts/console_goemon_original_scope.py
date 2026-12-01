"""Distinguish the original PlayStation Goemon from the reworked GBA release."""

from console_reclassified_profiles import archived_text, sha
from console_zelda_original_release import source_text

GAME_ID = 'wikidata-Q11303515'
TITLE = 'Goemon: Shin Sedai Shūmei!'
JAPANESE_TITLE = 'ゴエモン 新世代襲名！'
METHOD = 'goemon-new-generation-original-playstation-v1'
PLATFORMS = ['PlayStation']
SOURCE_PLATFORMS = ['PlayStation', 'Game Boy Advance']
PLATFORM_FIELD = '[[PlayStation]], [[Game Boy Advance]]'
RELEASE_FIELD = ("'''PlayStation'''<br />{{vgrelease|JP|December 20, 2001}}"
                 "'''Game Boy Advance'''<br />{{vgrelease|JP|February 28, 2002}}")
PACKAGE_FIELD = 'Goemon_Shin_Sedai_Shūmei!.jpg'
KONAMI = ('https://web.archive.org/web/20011204203423id_/http://www.konamistyle.com:80/'
          'webapp/commerce/command/ProductDisplay?prrfnbr=457267&prmenbr=13726')
NINTENDO = ('https://web.archive.org/web/20060525072848id_/'
            'http://www.nintendo.co.jp:80/n08/software/agnj/index.html')
SONY = 'https://sonyinteractive.com/uploads/sites/5/2023/02/021107c.pdf'
PS_MANUAL = 'https://psinstructionmanual.com/goemonshinsedaishumei/'
KONAMI_HARDWARE = '対応機種：プレイステーション'
PS_MANUAL_HARDWARE = 'プレイステーション(PS1)ソフト\n' + JAPANESE_TITLE + 'の説明書です'
PUBLISHER_CARD = (
    JAPANESE_TITLE + ' （PS）',
    '商品番号\nVX251-J1\n発売日\n2001年12月20日\n対応機種\nプレイステーション\n発売元\nコナミ',
    'ゴエモン、エビス、サスケMarkII（マークツー）、ユイたちが、各地の武将を倒すために、多彩な武器を駆使して大暴れするアクションゲームです。',
    '３Ｄ画面を分かりやすい２Ｄの操作で遊ぶシステムになっています。',
    '仕様：CD-ROM×１枚\nプレイ人数：1人',
)
HANDHELD_CARD = (
    'ゴエモン ニューエイジ出動！',
    'メーカー\nコナミ\n発売日\n2002年2月28日',
    'ゲームボーイアドバンスに登場！',
    'プレイヤーキャラは2種類で、ゴエモン、エビス。',
    'さらに２人の仲間キャラクターが登場するイベントステージを持っている。',
    'タイムアタックステージなど、携帯ゲームとして暇つぶしに便利な仕様を準備。',
)
ORIGINAL_SOURCES = [
    {'sourceUrl': KONAMI, 'platforms': PLATFORMS,
     'basis': 'The original KonamiStyle product VX251-J1 names the December 2001 PlayStation game with four characters.'},
    {'sourceUrl': SONY, 'platforms': PLATFORMS,
     'basis': 'Sony separately names the same PlayStation title in its 2002 PS one Books catalog.'},
]
EXCLUDED = {'name': 'Goemon: New Age Shutsudō!', 'platforms': ['Game Boy Advance'],
            'relationship': 'separate-adaptation', 'sourceUrl': NINTENDO,
            'basis': 'The separate licensed February 2002 release changes the playable roster structure to two main characters '
                     'and two event characters and adds handheld time attack stages.'}


def publisher_title(canonical, observed, url, text):
    if (canonical, observed) != (TITLE, JAPANESE_TITLE):
        return False
    if url == KONAMI:
        return all(quote in text for quote in PUBLISHER_CARD)
    return (url == PS_MANUAL and PS_MANUAL_HARDWARE in text
            and 'SELECTボタン\nプレイヤーチェンジ' in text
            and 'これを破壊することでステージクリアとなる' in text)


def playstation_hardware(quote, platform, title, url):
    return (platform, title) == ('PlayStation', JAPANESE_TITLE) and (
        (url, quote) in {(KONAMI, KONAMI_HARDWARE), (PS_MANUAL, PS_MANUAL_HARDWARE)})


def release_claim(documents, root):
    if set(documents) != {'original', 'handheld', 'reissue'}:
        return None
    original = archived_text(documents['original'], KONAMI, root)
    handheld = source_text(documents['handheld'], NINTENDO, root)
    sony = archived_text(documents['reissue'], SONY, root)
    if (not publisher_title(TITLE, JAPANESE_TITLE, KONAMI, original)
            or not all(quote in handheld for quote in HANDHELD_CARD)
            or '発売のご案内' not in sony
            or not any('ゴエモン新世代襲名！' in row and '(PS one Books)' in row and '１２月１２日' in row
                       for row in sony.splitlines())):
        return None
    return {'original': {'title': JAPANESE_TITLE, 'code': 'VX251-J1', 'releaseDate': '2001-12-20'},
            'adaptation': {'title': HANDHELD_CARD[0], 'releaseDate': '2002-02-28',
                           'mainCharacters': 2, 'eventCharacters': 2, 'handheldTimeAttack': True}}


def supporting_proof(game, article, box, hardware, maintained, *, root):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 2001
            or game.get('platforms') != PLATFORMS or article.get('title') != TITLE
            or box.get('title') != TITLE or box.get('image') != PACKAGE_FIELD
            or box.get('platforms') != PLATFORM_FIELD or box.get('released') != RELEASE_FIELD
            or game.get('consoleMetadataReview', {}).get('originalFields', {}).get('platforms') != SOURCE_PLATFORMS
            or hardware.get('sourceConsolePlatforms') != SOURCE_PLATFORMS
            or hardware.get('sourceNonConsolePlatforms') or hardware.get('sourceUnknownPlatforms')
            or hardware.get('sourceFieldError') or not maintained or maintained.get('value') != PLATFORMS):
        return None
    proofs = [item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD]
    if len(proofs) != 1:
        return None
    proof, = proofs
    if (proof.get('kind') != 'original-product-scope-review' or proof.get('field') != 'platforms'
            or proof.get('metadataOnly') is not True or not proof.get('basis')
            or proof.get('sourceUrl') != article['sourceUrl']
            or proof.get('sourceRevision') != article['lastRevisionId']
            or proof.get('sourceSha256') != article['revisionWikitextSha256']
            or proof.get('platformFieldSha256') != sha(PLATFORM_FIELD)
            or proof.get('releaseFieldSha256') != sha(RELEASE_FIELD)
            or proof.get('platforms') != PLATFORMS or proof.get('originalSources') != ORIGINAL_SOURCES
            or proof.get('excludedReleases') != [EXCLUDED]):
        return None
    try:
        claim = release_claim(proof['primaryArtifacts'], root)
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    if claim and claim == proof.get('releaseClaim'):
        return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['Game Boy Advance'],
                'metadataOnlyIdentitySources': [],
                'definition': 'Konami and Nintendo describe separately named original and handheld editions with different player roles.'}
    return None
