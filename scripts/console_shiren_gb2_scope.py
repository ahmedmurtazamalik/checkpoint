"""Replay the original Chunsoft cartridge and the separately published DS remake."""
import copy

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q11361734'
TITLE = 'Shiren the Wanderer GB2: Magic Castle of the Desert'
JP_TITLE = '不思議のダンジョン 風来のシレンGB2 〜砂漠の魔城〜'
METHOD = 'shiren-gb2-original-and-ds2-remake-v1'
PLATFORMS = ['Game Boy Color']
SOURCE_PLATFORMS = [*PLATFORMS, 'Nintendo DS']
PLATFORM_FIELD = '[[Game Boy Color]], [[Nintendo DS]]'
RELEASE_FIELD = ("'''Game Boy Color'''{{Video game release|JP|July 19, 2001}}"
                 "'''Nintendo DS'''{{Video game release|JP|November 13, 2008}}")
PUBLISHER_FIELD = 'Chunsoft <br/> [[Sega]] (DS)'
SOURCE_PUBLISHERS = ['Chunsoft', 'Sega (DS)']
PUBLISHER = 'Chunsoft'
BASE = 'https://www.spike-chunsoft.co.jp/pages/games/shirengb2/'
URLS = {
    'original': BASE + 'info.html',
    'originalLaunch': 'https://game.watch.impress.co.jp/docs/20010719/chun.htm',
    'remake': 'https://www.nintendo.co.jp/ds/software/ywfj/index.html',
    'remakePresentation': 'https://game.watch.impress.co.jp/docs/20080916/sega.htm',
}
SYSTEM = BASE + 'system01.html'
SYSTEM_QUOTE = '[シレンGB2]'
OBJECTIVE = 'さまざまなアイテムや、ときにはワナや敵モンスターまで利用して、砂漠にそびえたつ「魔城」を攻略しよう！'
ORIGINAL_SOURCES = [
    {'sourceUrl': URLS['original'], 'platforms': PLATFORMS,
     'basis': 'Chunsoft’s original product card dates the native Game Boy Color cartridge.'},
    {'sourceUrl': URLS['originalLaunch'], 'platforms': PLATFORMS,
     'basis': 'The contemporaneous launch report names Chunsoft and verifies Game Boy Advance compatibility.'},
]
EXCLUDED = {'name': 'Shiren the Wanderer DS2: Magic Castle of the Desert', 'platforms': ['Nintendo DS'],
            'relationship': 'separate-remake', 'sourceUrl': URLS['remake'],
            'basis': 'Nintendo lists Sega’s separate DS2 release, and Chunsoft’s president detailed its rebuilt events and new dungeons.'}


def system_title(canonical, observed, url, text):
    return (canonical == TITLE and observed == JP_TITLE and url == SYSTEM
            and SYSTEM_QUOTE in text and OBJECTIVE in text)


def system_hardware(quote, platform, title, url):
    return (quote, platform, title, url) == (SYSTEM_QUOTE, PLATFORMS[0], JP_TITLE, SYSTEM)


def release_claim(texts):
    if not all(quote in texts[role] for role, quotes in {
        'original': ['GameBoyColor ソフト\n『風来のシレンGB2 〜砂漠の魔城〜』', '2001年7月19日発売'],
        'originalLaunch': ['株式会社チュンソフトは、', '不思議のダンジョン 風来のシレンGB2～砂漠の魔城～」を7月19日に発売した。',
                           'なお、同作品はゲームボーイカラー専用だが、ゲームボーイアドバンスでも動作する。'],
        'remake': ['ＤＳシリーズ本体', 'メーカー名：セガ\n発売日：2008年11月13日',
                   '大幅強化されたイベントシーンと、新しく追加されたダンジョン', '© 2001/2008 CHUNSOFT/すぎやまこういち'],
        'remakePresentation': ['「風来のシレンGB2 ～砂漠の魔城～」をアレンジしたDS「風来のシレンDS2」は、中村社長自らがプレゼンを行なった。',
                               'イベントシーンを大幅に強化するなど、全編にわたりドラマチックにリニューアル。さらに新ダンジョンも追加'],
    }.items() for quote in quotes):
        return None
    return {'original': {'name': TITLE, 'platform': PLATFORMS[0], 'releaseDate': '2001-07-19',
                         'publisher': PUBLISHER, 'compatibleHardware': ['Game Boy Advance']},
            'remake': {'name': EXCLUDED['name'], 'platform': 'Nintendo DS', 'releaseDate': '2008-11-13',
                       'publisher': 'Sega', 'changedContent': ['rebuilt events', 'additional dungeons']}}


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or article.get('title') != TITLE
            or box.get('title') != 'Shiren the Wanderer GB2: <br> Magic Castle of the Desert'
            or game.get('year') != 2001 or game.get('platforms') != PLATFORMS
            or (game.get('consoleMetadataReview') or {}).get('originalFields', {}).get('platforms') != SOURCE_PLATFORMS
            or box.get('platforms') != PLATFORM_FIELD or box.get('released') != RELEASE_FIELD
            or box.get('publisher') != PUBLISHER_FIELD or hardware.get('sourceConsolePlatforms') != SOURCE_PLATFORMS
            or hardware.get('sourceNonConsolePlatforms') or hardware.get('sourceFieldError')
            or hardware.get('sourceUnknownPlatforms') or not maintained or maintained.get('value') != PLATFORMS):
        return None
    candidates = [item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD]
    if len(candidates) != 1:
        return None
    proof = candidates[0]
    if (proof.get('kind') != 'original-product-scope-review' or proof.get('field') != 'platforms'
            or proof.get('metadataOnly') is not True or not proof.get('basis')
            or proof.get('sourceUrl') != article.get('sourceUrl') or proof.get('sourceRevision') != article.get('lastRevisionId')
            or proof.get('sourceSha256') != digest(article['revisionWikitext'])
            or proof.get('sourceSha256') != article.get('revisionWikitextSha256')
            or proof.get('platformFieldSha256') != digest(PLATFORM_FIELD) or proof.get('releaseFieldSha256') != digest(RELEASE_FIELD)
            or proof.get('platforms') != PLATFORMS or proof.get('originalSources') != ORIGINAL_SOURCES
            or proof.get('excludedReleases') != [EXCLUDED]):
        return None
    try:
        artifacts = proof['primaryArtifacts']
        if set(artifacts) != URLS.keys() or any(item.get('format') != 'html' for item in artifacts.values()):
            return None
        claim = release_claim({role: archived_text(artifacts[role], url, root) for role, url in URLS.items()})
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    if claim and proof.get('releaseClaim') == claim:
        return {**copy.deepcopy(proof), 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['Nintendo DS'],
                'metadataOnlyIdentitySources': [],
                'definition': 'The dated Chunsoft cartridge and independently issued Sega DS2 remake remain separately scoped.'}
    return None


def publisher_scope(game, article, field, raw, values, maintained, hardware, digest):
    scope = hardware.get('originalProductScopeReview') or {}
    if (game.get('id') != GAME_ID or field != 'publisher' or raw != PUBLISHER_FIELD or values != SOURCE_PUBLISHERS
            or scope.get('sourceMethod') != METHOD or hardware.get('holds') or not maintained
            or maintained.get('value') != PUBLISHER):
        return None
    candidates = [item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD]
    if len(candidates) != 1:
        return None
    proof = candidates[0]
    if (proof.get('kind') != 'original-product-company-scope-review' or proof.get('field') != field
            or proof.get('metadataOnly') is not True or not proof.get('basis')
            or proof.get('sourceUrl') != article.get('sourceUrl') or proof.get('sourceRevision') != article.get('lastRevisionId')
            or proof.get('sourceSha256') != article.get('revisionWikitextSha256') or proof.get('fieldSha256') != digest(raw)
            or proof.get('scopeArtifactSha256') != scope['primaryArtifacts']['original']['rawSha256']
            or proof.get('sourceValues') != values or proof.get('retainedValues') != [PUBLISHER]
            or proof.get('excludedValues') != [{'sourceValue': 'Sega (DS)', 'releaseName': EXCLUDED['name']}]):
        return None
    return [PUBLISHER], [copy.deepcopy(proof)]
