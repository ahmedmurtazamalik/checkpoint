"""Verify the 1997 Tales of Destiny and the two PlayStation 2 remake releases."""
import json

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q336100'
TITLE = 'Tales of Destiny'
METHOD = 'tales-of-destiny-playstation-original-v1'
PLATFORMS = ['PlayStation']
SOURCE_PLATFORMS = ['PlayStation', 'PlayStation 2']
RAW_HARDWARE = '[[PlayStation (console)|PlayStation]], [[PlayStation 2]]'
RAW_RELEASE = ("'''PlayStation'''<br/>{{vgrelease|JP|December 23, 1997|NA|September 30, 1998}}"
               "'''PlayStation 2'''<br />{{vgrelease|JP|November 30, 2006}}"
               "{{vgrelease|JP|January 31, 2008 <small>(''Director's Cut'')</small>}}")
COMPANIES = {
    'developer': ('[[Namco Tales Studio|Wolf Team]] <small>(PS)</small><br/>[[Namco Tales Studio]] <small>(PS2)</small>',
                  ['Wolf Team (PS)', 'Namco Tales Studio (PS2)'], ['Wolf Team']),
    'publisher': ("'''PlayStation'''{{vgrelease|JP|[[Namco]]|NA|[[Namco Hometek]]}}'''PlayStation 2'''<br>[[Bandai Namco Games]]",
                  ['Namco', 'Namco Hometek', 'Bandai Namco Games'], ['Namco', 'Namco Hometek']),
}
SOURCES = {
    'originalSony': ('https://web.archive.org/web/2008id_/http://www.jp.playstation.com/software/title/slps01100.html', 'html'),
    'publisherSeries': ('https://tales-ch.jp/titles/tod/', 'html'),
    'remakeAnnouncement': ('https://www.bandainamcoent.co.jp/corporate/press/pdf/52-054.pdf', 'pdf'),
    'directorsCutSony': ('https://web.archive.org/web/2008id_/http://www.jp.playstation.com/software/title/slps25842.html', 'html'),
    'originalDeveloperReview': ('https://www.rpgfan.com/review/tales-of-destiny-2/', 'html'),
    'originalStaffCredits': ('https://www.mobygames.com/game/10900/tales-of-destiny/credits/playstation/', 'openai-web'),
}
ORIGINAL_SOURCES = [
    {'sourceUrl': SOURCES['originalSony'][0], 'platforms': PLATFORMS,
     'basis': 'Sony dates the original PlayStation disc SLPS-01100 to December 23, 1997.'},
    {'sourceUrl': SOURCES['publisherSeries'][0], 'platforms': PLATFORMS,
     'basis': 'Bandai Namco’s series product page dates the original PlayStation and PlayStation 2 releases separately.'},
]
EXCLUDED = {
    'name': 'Tales of Destiny (PlayStation 2 remake and Director’s Cut)', 'platforms': ['PlayStation 2'],
    'relationship': 'separate-remake', 'sourceUrl': SOURCES['remakeAnnouncement'][0],
    'basis': 'Bandai Namco says the 2006 remake rebuilt the game and combat systems and all original 2D maps. Sony identifies the 2008 Director’s Cut as an expansion of that remake with an added Leon campaign.',
}


def release_claim(texts):
    original, series, remake, directors_cut, developer, staff = (texts[key] for key in SOURCES)
    if not all((
            'テイルズ オブ デスティニー\n(株)バンダイナムコゲームス\nSLPS-01100\n発売日\n1997年12月23日' in original,
            'フォーマット\nPlayStation®\n販売形態\nディスク' in original,
            '対応ハード\nPlayStation®\n発売日\n1997年12月23日' in series,
            '対応ハード\nPlayStation®2\n発売日\n2006年11月30日' in series,
            'テイルズ オブ デスティニー 1997年12月23日 プレイステーション RPG' in remake,
            '製品名 テイルズ オブ デスティニー\n発売日 2006 年 11 月 30 日（木）\n対応機種 プレイステーション 2' in remake,
            'ゲームシステムやビジュアル、戦闘システム、\nボイスなど、全てを刷新したシリーズ初の完全セルフカバー（リメイク）版' in remake,
            'PS 版では 2D だったマップを全て 3D に書き直し' in remake,
            'テイルズ オブ デスティニー ディレクターズカット\n(株)バンダイナムコゲームス\n品番：SLPS-25842\n2008年01月31日 発売' in directors_cut,
            'フォーマット\nPlayStation®2' in directors_cut,
            '2006年11月にPlayStation®2でセルフカバーされた「テイルズ オブ デスティニー」' in directors_cut,
            '新シナリオモード「リオンサイド」' in directors_cut,
            'Review Platform:\nSony PlayStation\nGenre:\nAction RPG\nDeveloper(s)\nWolf Team' in developer,
            'This review is based on the Japanese version of the game.\nTales of Destiny' in developer,
            '# Tales of Destiny\nMoby ID: 10900' in staff and '## PlayStation credits (1997)' in staff,
            '#### US Localization\n---\nPublished by | Namco Hometek Inc.' in staff and 'Produced By | Namco' in staff,
    )):
        return None
    return {
        'originalRelease': {'date': '1997-12-23', 'productCode': 'SLPS-01100'},
        'remakeRelease': {'date': '2006-11-30', 'featureChanges': ['Rebuilt combat system', 'Rebuilt 3D maps']},
        'directorsCutRelease': {'date': '2008-01-31', 'productCode': 'SLPS-25842', 'derivedFrom': 'remakeRelease',
                                'extraCampaign': 'Leon Side'},
        'originalCompanyValues': {field: details[2] for field, details in COMPANIES.items()},
    }


def fingerprint(scope, digest):
    fields = ('releaseClaim', 'platformFieldSha256', 'releaseFieldSha256', 'primaryArtifacts')
    return digest(json.dumps({key: scope[key] for key in fields}, sort_keys=True, ensure_ascii=False, separators=(',', ':')))


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    try:
        original = game['consoleMetadataReview']['originalFields']
        if (game['id'] != GAME_ID or game['name'] != TITLE or article['title'] != TITLE or box['title'] != TITLE
                or game['year'] != 1997 or game['platforms'] != PLATFORMS or original['platforms'] != SOURCE_PLATFORMS
                or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE
                or any(box[field] != details[0] for field, details in COMPANIES.items())
                or hardware['sourceConsolePlatforms'] != SOURCE_PLATFORMS or hardware['sourceNonConsolePlatforms']
                or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms')
                or maintained['value'] != PLATFORMS):
            return None
        proof, = [item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD]
        artifacts = proof['primaryArtifacts']
        if (proof['kind'] != 'original-product-scope-review' or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or not proof['basis'] or proof['sourceUrl'] != article['sourceUrl'] or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['platformFieldSha256'] != digest(RAW_HARDWARE)
                or proof['releaseFieldSha256'] != digest(RAW_RELEASE) or proof['platforms'] != PLATFORMS
                or proof['originalSources'] != ORIGINAL_SOURCES or proof['excludedReleases'] != [EXCLUDED]
                or set(artifacts) != set(SOURCES)
                or any(artifacts[role]['format'] != kind for role, (_, kind) in SOURCES.items())):
            return None
        claim = release_claim({role: archived_text(artifacts[role], url, root) for role, (url, _) in SOURCES.items()})
        if claim and claim == proof['releaseClaim']:
            return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['PlayStation 2'],
                    'metadataOnlyIdentitySources': [],
                    'definition': 'The dated first PlayStation release is scoped independently of the full PlayStation 2 remake and its Director’s Cut.'}
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return None


def company_scope(game, article, field, raw, values, maintained, hardware, digest):
    scope = hardware.get('originalProductScopeReview') or {}
    if (game['id'] != GAME_ID or field not in COMPANIES or scope.get('sourceMethod') != METHOD
            or hardware.get('holds') or not maintained):
        return None
    expected_raw, expected_values, retained = COMPANIES[field]
    if raw != expected_raw or values != expected_values or maintained.get('value') != ', '.join(retained):
        return None
    proofs = [proof for proof in maintained['evidence'] if proof.get('sourceMethod') == METHOD]
    if len(proofs) != 1:
        return None
    proof = proofs[0]
    if (proof.get('kind') != 'original-product-company-scope-review' or proof.get('field') != field
            or proof.get('metadataOnly') is not True or proof.get('sourceUrl') != article['sourceUrl']
            or proof.get('sourceRevision') != article['lastRevisionId'] or proof.get('sourceSha256') != article['revisionWikitextSha256']
            or proof.get('fieldSha256') != digest(raw) or proof.get('sourceValues') != values
            or proof.get('retainedValues') != retained or scope.get('releaseClaim', {}).get('originalCompanyValues', {}).get(field) != retained
            or proof.get('excludedValues') != [{'sourceValue': values[-1], 'releaseName': EXCLUDED['name']}]
            or proof.get('originalProductScopeSha256') != fingerprint(scope, digest)):
        return None
    return retained, [proof]
