"""Separate the original Vita Omega Labyrinth and its separately sold sequel."""
import copy
import json

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q22129772'
TITLE = 'Omega Labyrinth'
METHOD = 'omega-labyrinth-original-and-sequel-scope-v1'
PLATFORMS = ['PS Vita']
SOURCE_PLATFORMS = ['PlayStation 4', 'PS Vita']
PLATFORM_FIELD = '[[PlayStation 4]]<br />[[PlayStation Vita]]'
RELEASE_FIELD = '{{vgrelease|JP|November 19, 2015|KR/TW|June 21, 2017}}'
PUBLISHER_FIELD = '{{vgrelease|JP|[[D3 Publisher]]|KR/TW|H2 Interactive}}'
URLS = {
    'originalDeveloper': 'https://www.matrixsoft.co.jp/products/567/',
    'releasedCatalog': 'https://www.d3p.co.jp/cs/?srs=80',
    'sequelDeveloper': 'https://www.matrixsoft.co.jp/products/564/',
    'regionalKorea': 'https://store.playstation.com/ko-kr/product/HP5035-CUSA07778_00-0000000000000001',
    'regionalTaiwan': 'https://store.playstation.com/zh-hant-tw/product/HP5035-CUSA07778_00-0000000000000001',
    'regionalDistributor': 'https://asia.gamesource-ent.com/zh-Hant-HK/news/detail/186',
}
ORIGINAL = 'オメガラビリンス'
SEQUEL = 'オメガラビリンスZ'
ORIGINAL_SOURCES = [
    {'sourceUrl': URLS['originalDeveloper'], 'platforms': PLATFORMS,
     'basis': 'Matrix’s exact 2015 original product specifies the Vita release and D3 Publisher credit.'},
    {'sourceUrl': URLS['releasedCatalog'], 'platforms': PLATFORMS,
     'basis': 'The issuer’s released product catalog names the original Vita and Vita download products separately.'},
]
EXCLUDED = {'name': 'Omega Labyrinth Z', 'platforms': ['PlayStation 4'], 'relationship': 'separate-sequel',
            'sourceUrl': URLS['sequelDeveloper'],
            'basis': 'Matrix and D3 Publisher identify this independently released PS4 sequel and Sony identifies its regional H2 publication.'}


def listed_product(text, title, platform, release):
    rows = text.splitlines()
    return sum(rows[i:i+4] == [title, platform, '発売日', release] for i in range(len(rows) - 3)) == 1


def release_claim(texts):
    original, catalog, sequel, korea, taiwan, distributor = (texts[role] for role in URLS)
    if (not all(value in original for value in (
            ORIGINAL + '（ωLabyrinth）', '対応機種\nplaystation® Vita / playstation® Vita TV',
            '発売日\n2015年11月19日', '発売元\n株式会社ディースリー・パブリッシャー'))
            or not listed_product(catalog, ORIGINAL, 'PS Vita', '2015年11月19日')
            or not listed_product(catalog, ORIGINAL + ' - ダウンロード版', 'PS Vitaダウンロード', '2015年11月19日')
            or not listed_product(catalog, SEQUEL, 'PS4', '2017年07月06日')
            or not all(value in sequel for value in (SEQUEL + '（ωLabyrinth Z）',
                   'playstation® Vita / playstation® Vita TV / playstation® 4', '【通常版】2017年7月6日',
                   '【オメガラビリンス】のその後を描く完全新作の続編。'))
            or '오메가 라비린스 Z (한국어판)' not in korea or 'Omega Labyrinth Z (中日韓文版)' not in taiwan
            or '플랫폼:PS4출시:2017/8/30퍼블리셔:H2 Interactive Co., Ltd.' not in korea
            or '平台:PS4推出日:2017/8/30發行商:H2 Interactive Co., Ltd.' not in taiwan
            or '由 H2 INTERACTIVE 發行' not in distributor or '《ω 迷宮 Z (ω Labyrinth Z)》繁體中文版' not in distributor
            or '發售日期：2017 年 8月31 日' not in distributor):
        return None
    return {'original': {'name': TITLE, 'platform': 'PS Vita', 'releaseDate': '2015-11-19', 'publisher': 'D3 Publisher'},
            'sequel': {'name': EXCLUDED['name'], 'platforms': SOURCE_PLATFORMS,
                       'releaseDate': '2017-07-06', 'regionalPublisher': 'H2 Interactive'}}


def supporting_proof(game, data, box, hardware, maintained, *, root, digest):
    if (game.get('id') != GAME_ID or game.get('name') != data.get('title') or game.get('name') != TITLE
            or box.get('title') != TITLE or game.get('year') != 2015 or game.get('platforms') != PLATFORMS
            or (game.get('consoleMetadataReview') or {}).get('originalFields', {}).get('platforms') != SOURCE_PLATFORMS
            or box.get('platforms') != PLATFORM_FIELD or box.get('released') != RELEASE_FIELD
            or box.get('publisher') != PUBLISHER_FIELD
            or hardware.get('sourceConsolePlatforms') != SOURCE_PLATFORMS or hardware.get('sourceNonConsolePlatforms')
            or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms')
            or not maintained or maintained.get('value') != PLATFORMS):
        return None
    candidates = [item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD]
    if len(candidates) != 1:
        return None
    proof = candidates[0]
    if (proof.get('kind') != 'original-product-scope-review' or proof.get('field') != 'platforms'
            or proof.get('metadataOnly') is not True or not proof.get('basis')
            or proof.get('sourceUrl') != data.get('sourceUrl') or proof.get('sourceRevision') != data.get('lastRevisionId')
            or proof.get('sourceSha256') != data.get('revisionWikitextSha256')
            or proof.get('platformFieldSha256') != digest(PLATFORM_FIELD)
            or proof.get('releaseFieldSha256') != digest(RELEASE_FIELD)
            or proof.get('platforms') != PLATFORMS or proof.get('originalSources') != ORIGINAL_SOURCES
            or proof.get('excludedReleases') != [EXCLUDED]):
        return None
    try:
        artifacts = proof['primaryArtifacts']
        if set(artifacts) != set(URLS) or any(item.get('format') != 'html' for item in artifacts.values()):
            return None
        claim = release_claim({role: archived_text(artifacts[role], url, root) for role, url in URLS.items()})
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    if claim and proof.get('releaseClaim') == claim:
        return {**copy.deepcopy(proof), 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['PlayStation 4'],
                'metadataOnlyIdentitySources': [],
                'definition': 'Original publisher and developer releases distinguish the 2015 Vita game and independently published 2017 sequel.'}
    return None


def scope_digest(scope, digest):
    return digest(json.dumps(scope['releaseClaim'], sort_keys=True, ensure_ascii=False, separators=(',', ':')))


def publisher_scope(game, data, field, raw, values, maintained, hardware, digest):
    scope = hardware.get('originalProductScopeReview') or {}
    if (game.get('id') != GAME_ID or field != 'publisher' or raw != PUBLISHER_FIELD
            or scope.get('sourceMethod') != METHOD or hardware.get('holds') or not maintained
            or maintained.get('value') != 'D3 Publisher' or values != ['D3 Publisher', 'H2 Interactive']):
        return None
    proofs = [proof for proof in maintained['evidence'] if proof.get('sourceMethod') == METHOD]
    if len(proofs) != 1:
        return None
    proof = proofs[0]
    if (proof.get('kind') != 'original-product-company-scope-review' or proof.get('metadataOnly') is not True
            or proof.get('sourceUrl') != data.get('sourceUrl') or proof.get('sourceRevision') != data.get('lastRevisionId')
            or proof.get('sourceSha256') != data.get('revisionWikitextSha256') or proof.get('fieldSha256') != digest(raw)
            or proof.get('sourceValues') != values or proof.get('retainedValues') != ['D3 Publisher']
            or proof.get('excludedValues') != [{'sourceValue': 'H2 Interactive', 'releaseName': EXCLUDED['name']}]
            or proof.get('originalProductScopeSha256') != scope_digest(scope, digest)):
        return None
    return ['D3 Publisher'], [copy.deepcopy(proof)]
