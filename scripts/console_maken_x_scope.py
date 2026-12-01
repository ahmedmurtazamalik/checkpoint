"""Select Maken X's Dreamcast release and distinguish the rebuilt Maken Shao."""
import json

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q282450'
TITLE = 'Maken X'
METHOD = 'maken-x-dreamcast-original-v1'
PLATFORMS = ['Dreamcast']
SOURCE_PLATFORMS = ['Dreamcast', 'PlayStation 2']
RAW_HARDWARE = '[[Dreamcast]]<br/>[[PlayStation 2]]'
RAW_RELEASE = ("'''Dreamcast'''{{vgrelease|JP|November 25, 1999|NA|April 25, 2000|EU|July 7, 2000}}"
               "'''PlayStation 2'''{{vgrelease|JP|June 7, 2001|EU|June 27, 2003}}")
RAW_PUBLISHER = '{{vgrelease|JP|Atlus|NA/EU|[[Sega]] (DC)|EU|Midas Interactive Entertainment (PS2)}}'
PUBLISHER_VALUES = ['Atlus', 'Sega (DC)', 'Midas Interactive Entertainment (PS2)']
PUBLISHERS = ['Atlus', 'Sega']
SOURCES = {
    'originalAtlus': ('https://web.archive.org/web/20131024185916id_/http://www.atlusnet.jp/catalog_nw/d1_det_63.html', 'html'),
    'originalSegaCatalogue': ('https://www.sega.jp/history/hard/dreamcast/software_l.html', 'openai-web'),
    'originalSegaManual': ('https://www.digitpress.com/library/manuals/dreamcast/maken_x.pdf', 'pdf'),
    'originalSegaShipment': ('https://www.gamespot.com/articles/sega-ships-two/1100-2565558/', 'openai-web'),
    'remakeSony': ('https://web.archive.org/web/2006id_/http://www.jp.playstation.com/software/title/slps25043.html', 'html'),
    'remakeComparison': ('https://www.gamespot.com/articles/spring-tgs-2001-maken-shao/1100-2703039/', 'openai-web'),
    'remakeMidas': ('https://www.ghostlight.uk.com/post/an-update-on-devil-survivor-2', 'openai-web'),
}
ORIGINAL_SOURCES = [
    {'sourceUrl': SOURCES['originalAtlus'][0], 'platforms': PLATFORMS,
     'basis': 'Atlus identifies the dated Dreamcast original and separately names the PlayStation 2 products.'},
    {'sourceUrl': SOURCES['originalSegaCatalogue'][0], 'platforms': PLATFORMS,
     'basis': 'Sega independently dates the exact Atlus licensed Dreamcast product T-14401M.'},
]
EXCLUDED = {'name': 'Maken Shao: Demon Sword', 'platforms': ['PlayStation 2'], 'relationship': 'separate-remake',
            'sourceUrl': SOURCES['remakeSony'][0],
            'basis': 'Sony identifies the distinct PlayStation 2 disc with a behind-the-character view and skills that unlock as control increases.'}


def release_claim(texts):
    atlus, sega, manual, shipment, sony, comparison, midas = (texts[role] for role in SOURCES)
    _, marked, table = sega.partition('\n1999年\n')
    year, next_year, _ = table.partition('\n2000年\n')
    if not all((
            '[DC]\n魔剣X' in atlus, '［発売日］\n1999年11月25日 発売' in atlus, '［発売元］\nアトラス' in atlus,
            '[PS2]\n魔剣爻（通常版）' in atlus,
            marked and next_year and '11月25日 | 魔剣Ⅹ | アトラス | アドベンチャー | 6,800円 | T-14401M' in year,
            'Thank you for purchasing Maken X.' in manual and 'Dreamcast console.' in manual,
            'localization, marketing\nand manual production for the U.S. version of Maken X.' in manual,
            '# Sega Ships Two' in shipment and 'Two games shipped for the Sega Dreamcast today: Atlus\' adventure game Maken X' in shipment,
            '魔剣爻(通常版)\n(株)アトラス\nフォーマット\nPlayStation 2\n品番\nSLPS-25043' in sony,
            '発売日\n2001年06月07日' in sony and 'プレイヤーキャラを常に後方から操作できる、完全なるバックビュー' in sony,
            '各キャラの支配率を上げると技が増える、イマージュフレアシステム' in sony,
            'third-person perspective' in comparison and 'first-person camera angle from Maken X' in comparison,
            'slightly updated level designs, and new fighting moves' in comparison,
            'our sister company Midas have at last released Atlus’ superb action game Maken Shao: Demon Sword on PSN' in midas,
    )):
        return None
    return {'initialDreamcastRelease': '1999-11-25', 'firstPlayStation2RemakeRelease': '2001-06-07',
            'dreamcastProductCode': 'T-14401M', 'playstationRemakeProductCode': 'SLPS-25043',
            'originalPublishers': PUBLISHERS, 'excludedPublisher': PUBLISHER_VALUES[-1]}


def fingerprint(scope, digest):
    reviewed = {key: scope[key] for key in ('releaseClaim', 'platformFieldSha256', 'releaseFieldSha256', 'primaryArtifacts')}
    return digest(json.dumps(reviewed, sort_keys=True, ensure_ascii=False, separators=(',', ':')))


def supporting_proof(game, article, box, hardware, maintained, year, *, root, digest):
    try:
        original = game['consoleMetadataReview']['originalFields']
        if (game['id'] != GAME_ID or game['name'] != TITLE or article['title'] != TITLE or box['title'] != TITLE
                or game['year'] != 1999 or original['year'] != 2001 or game['platforms'] != PLATFORMS
                or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE or box['publisher'] != RAW_PUBLISHER
                or hardware['sourceConsolePlatforms'] != SOURCE_PLATFORMS or hardware['sourceNonConsolePlatforms']
                or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms') or maintained['value'] != PLATFORMS
                or original['platforms'] != SOURCE_PLATFORMS or year['value'] != 1999):
            return None
        proof, = [item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD]
        date, = [item for item in year['evidence'] if item.get('sourceMethod') == METHOD]
        artifacts = proof['primaryArtifacts']
        if (proof['kind'] != 'original-product-scope-review' or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or not proof['basis'] or proof['sourceUrl'] != article['sourceUrl'] or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['platformFieldSha256'] != digest(RAW_HARDWARE)
                or proof['releaseFieldSha256'] != digest(RAW_RELEASE) or proof['platforms'] != PLATFORMS
                or proof['originalSources'] != ORIGINAL_SOURCES or proof['excludedReleases'] != [EXCLUDED]
                or date['kind'] != 'archived-original-maken-x-release-year' or date['field'] != 'year' or date['metadataOnly'] is not True
                or date['sourceUrl'] != SOURCES['originalAtlus'][0] or date['originalProductScopeSha256'] != fingerprint(proof, digest)
                or set(artifacts) != set(SOURCES)
                or any(artifacts[role]['format'] != expected_format for role, (_, expected_format) in SOURCES.items())):
            return None
        claim = release_claim({role: archived_text(artifacts[role], url, root) for role, (url, _) in SOURCES.items()})
        if claim and claim == proof['releaseClaim'] and date['releaseDate'] == claim['initialDreamcastRelease']:
            return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['PlayStation 2'],
                    'metadataOnlyIdentitySources': [],
                    'definition': 'The dated 1999 first-person Dreamcast product is scoped independently of the later PlayStation 2 rebuild.'}
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return None


def publisher_scope(game, article, field, raw, values, maintained, hardware, digest):
    scope = hardware.get('originalProductScopeReview') or {}
    if (game['id'] != GAME_ID or field != 'publisher' or raw != RAW_PUBLISHER or values != PUBLISHER_VALUES
            or scope.get('sourceMethod') != METHOD or hardware.get('holds') or not maintained
            or maintained.get('value') != ', '.join(PUBLISHERS)):
        return None
    proofs = [proof for proof in maintained['evidence'] if proof.get('sourceMethod') == METHOD]
    if len(proofs) != 1:
        return None
    proof = proofs[0]
    if (proof.get('kind') != 'original-product-company-scope-review' or proof.get('metadataOnly') is not True
            or proof.get('sourceUrl') != article['sourceUrl'] or proof.get('sourceRevision') != article['lastRevisionId']
            or proof.get('sourceSha256') != article['revisionWikitextSha256'] or proof.get('fieldSha256') != digest(raw)
            or proof.get('sourceValues') != values or proof.get('retainedValues') != PUBLISHERS
            or proof.get('excludedValues') != [{'sourceValue': values[-1], 'releaseName': EXCLUDED['name']}]
            or proof.get('originalProductScopeSha256') != fingerprint(scope, digest)):
        return None
    return PUBLISHERS, [proof]
