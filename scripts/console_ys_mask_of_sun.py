"""Replay the Tonkin House original, Falcom Windows release and separate remake."""

from console_coverage import classify_game
from console_reclassified_profiles import archived_text, sha


GAME_ID = 'wikidata-Q5229996'
TITLE = 'Ys IV: Mask of the Sun'
YEAR = 1993
METHOD = 'ys-mask-of-sun-original-releases-v1'
KIND = 'exact-ys-mask-of-sun-released-windows-compilation-v1'
WINDOWS_PROOF = 'archived-falcom-ys-complete-works-v1'
COMPANY_PROOF = 'archived-tonkin-house-original-release-credit-v1'
ORIGINAL_DATE = '1993-11-19'
WINDOWS_DATE = '2003-09-27'
PLATFORMS = ['SNES']
SOURCE_PLATFORMS = ['SNES', 'PlayStation 2']
COMPANY = 'Tonkin House'
RAW_HARDWARE = '[[Super Famicom]], [[PlayStation 2]]'
RAW_RELEASE = "'''Super Famicom'''{{vgrelease|JP|November 19, 1993}}'''PlayStation 2'''{{vgrelease|JP|May 26, 2005}}"
RAW_COMPANIES = {'developer': '[[Tonkin House]] <br> [[Arc System Works]] <small>(PS2)</small>',
                 'publisher': 'Tonkin House <br> [[Taito]] <small>(PS2)</small>'}
SOURCE_COMPANIES = {'developer': [COMPANY, 'Arc System Works (PS2)'],
                    'publisher': [COMPANY, 'Taito (PS2)']}
SOURCES = {
    'original': 'https://collection.rcgs.jp/page/PACKAGE0001612',
    'licence': 'https://www.falcom.co.jp/licence/list_e/software.html',
    'remake': 'https://game.watch.impress.co.jp/docs/20050428/ys4.htm',
    'contents': 'https://www.falcom.co.jp/ys6/complete/ys_cw.html',
    'windows': 'https://www.falcom.co.jp/company/history-2000',
    'package': 'https://collection.rcgs.jp/page/PACKAGE0009732',
    'download': 'https://www.falcom.co.jp/games-data/egg_yscompleteworks',
}
MANUAL = 'https://archive.org/download/ys-iv-mask-of-the-sun-japan/Ys%20IV%20-%20Mask%20of%20the%20Sun%20(Japan).pdf'
MANUAL_SHA256 = '2829c133cae829ef21e751979ae2f9c5a831a36e6197a635b4ca0d2ee0a9b350'
PRINTED_TITLE = 'MASK OF THE SUN'
PRINTED_HARDWARE = 'スー パー ファ ミコ ン 用 ソフ ト'
SCOPE_ROLES = ('original', 'licence', 'remake', 'contents')
ORIGINAL_SOURCES = [{'sourceUrl': SOURCES['original'], 'platforms': PLATFORMS,
                     'basis': 'Ritsumeikan preserves the 1993 Tonkin House Super Famicom cartridge, product SHVC-Y4.'}]
EXCLUDED = {'name': 'Ys IV: Mask of the Sun – A New Theory', 'platforms': ['PlayStation 2'],
            'relationship': 'separate-adaptation', 'sourceUrl': SOURCES['remake'],
            'basis': 'Taito’s separately licensed edition replaces collision attacks with button strikes and introduces summonable elements.'}
WINDOWS_BASIS = ('Falcom’s Windows Ys VI first-print package contains its original Tonkin House Ys IV in the playable Ys Complete Works CD. '
                 'The same collection entered the Windows Project EGG download catalog in February 2007.')
RELATED = {'name': TITLE, 'platforms': ['Windows'], 'sourceUrl': SOURCES['contents'], 'releaseDate': WINDOWS_DATE,
           'released': True, 'playableCoreGame': True, 'developer': COMPANY, 'publisher': 'Nihon Falcom', 'basis': WINDOWS_BASIS}


def manual_title(game, record, identity):
    return (game.get('id') == GAME_ID and game.get('name') == TITLE and record.get('sourceUrl') == MANUAL
            and record.get('rawSha256') == MANUAL_SHA256 and record.get('extractionVersion') == 'pdf-ocr-v1'
            and identity.get('observedTitleAlias') == identity.get('titleQuote') == PRINTED_TITLE
            and identity.get('platforms') == PLATFORMS)


def manual_hardware(quote, platform, title, url):
    return (quote, platform, title, url) == (PRINTED_HARDWARE, 'SNES', PRINTED_TITLE, MANUAL)


def source_texts(artifacts, roles, root):
    if set(artifacts) != set(roles) or any(artifact.get('format') != 'html' for artifact in artifacts.values()):
        raise ValueError('The exact Ys source set is incomplete')
    return {role: archived_text(artifacts[role], SOURCES[role], root) for role in roles}


def original_and_remake(text):
    original = text['original']
    licence = text['licence']
    remake = text['remake']
    return (f'Ys MASK OF THE SUN\n{ORIGINAL_DATE}\n東京書籍株式会社\nスーパーファミコン' in original
            and '\nSHVC-Y4\n' in original and '\n開発企業:\nTonkin House\n' in original
            and 'TONKIN HOUSE/TOKYO SHOSEKI CO.,LTD' in licence and '\nYs IV [SFC]\n' in licence
            and '\nTAITO\n' in licence and '\nYs IV MASK OF THE SUN -a new theory- [Play Station2]\n' in licence
            and 'プレイステーション 2用アクションRPG「イースIV Mask of the Sun - a new theory -」' in remake
            and 'エレメントを召喚して使えるようになる' in remake and '□ボタンの小攻撃' in remake
            and 'シナリオ原案と音楽の制作をファルコムが担当、トンキンハウスが開発を手がけた' in text['contents'])


def exact_original(game, article, box):
    return (game['id'] == GAME_ID and game['name'] == TITLE and game['year'] == YEAR
            and game['platforms'] == PLATFORMS and article['title'] == TITLE
            and box['title'] == TITLE and box['platforms'] == RAW_HARDWARE and box['released'] == RAW_RELEASE
            and all(box[field] == raw for field, raw in RAW_COMPANIES.items()))


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    try:
        if (not exact_original(game, article, box) or maintained['value'] != PLATFORMS
                or game['consoleMetadataReview']['originalFields']['platforms'] != SOURCE_PLATFORMS
                or hardware['sourceConsolePlatforms'] != SOURCE_PLATFORMS or hardware['sourceNonConsolePlatforms']
                or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms')):
            return None
        proof, = (item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD)
        if (proof['kind'] != 'original-product-scope-review' or proof['field'] != 'platforms'
                or proof['metadataOnly'] is not True or not proof['basis'] or proof['platforms'] != PLATFORMS
                or proof['sourceUrl'] != article['sourceUrl'] or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['platformFieldSha256'] != digest(RAW_HARDWARE) or proof['releaseFieldSha256'] != digest(RAW_RELEASE)
                or proof['originalSources'] != ORIGINAL_SOURCES or proof['excludedReleases'] != [EXCLUDED]):
            return None
        if original_and_remake(source_texts(proof['primaryArtifacts'], SCOPE_ROLES, root)):
            return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['PlayStation 2'],
                    'metadataOnlyIdentitySources': [],
                    'definition': 'The 1993 Tonkin House original and the separately licensed Taito remake have distinct gameplay scopes.'}
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None


def company_scope(game, article, field, raw, values, maintained, hardware, digest):
    if (not maintained or hardware.get('holds') or game.get('id') != GAME_ID or game.get('platforms') != PLATFORMS
            or raw != RAW_COMPANIES.get(field) or values != SOURCE_COMPANIES.get(field) or maintained['value'] != COMPANY):
        return None
    proofs = [item for item in maintained['evidence'] if item.get('kind') == COMPANY_PROOF]
    if len(proofs) != 1:
        return None
    proof, = proofs
    source = SOURCES['contents' if field == 'developer' else 'original']
    scope = hardware.get('originalProductScopeReview') or {}
    if (scope.get('sourceMethod') == METHOD and proof.get('metadataOnly') is True and proof.get('field') == field
            and proof.get('sourceUrl') == source and proof.get('sourceRevision') == article['lastRevisionId']
            and proof.get('sourceSha256') == article['revisionWikitextSha256'] and proof.get('fieldSha256') == digest(raw)
            and proof.get('company') == COMPANY and proof.get('excludedRelease') == EXCLUDED['name']):
        return [COMPANY], [proof]
    return None


def verify_release(game, quality, entry, root):
    from console_metadata_quality import DEFAULT_CACHES, source_record

    text = source_texts(entry['releaseSources'], SOURCES, root)
    if (entry['releaseDate'] != WINDOWS_DATE or not original_and_remake(text)
            or '初回限定特典である『イース大全集』' not in text['contents']
            or '初回限定特典にWindowsで遊べる「イースI～V」が付く' not in text['windows']
            or f'Ys 6 THE ARK OF NAPISHTIM 初回限定版\n{WINDOWS_DATE}' not in text['package']
            or 'イース大全集for Windows(イース1-5全てのプレイが可能なCD-ROM)' not in text['package']
            or '2003年に発売したwindows版' not in text['download'] or '2007年2月23日' not in text['download']):
        return False
    article, box, errors = source_record(game, DEFAULT_CACHES)
    identity = quality['sourceIdentity']
    return (not errors and exact_original(game, article, box)
            and article['qualityProductSelection'] == 'exact-product-title'
            and article['sourceUrl'] == identity['sourceUrl'] and article['lastRevisionId'] == identity['sourceRevision']
            and article['revisionWikitextSha256'] == identity['revisionWikitextSha256']
            and entry['platformFieldSha256'] == sha(RAW_HARDWARE) and entry['releaseFieldSha256'] == sha(RAW_RELEASE)
            and classify_game(game)['status'] == 'reviewed-non-console-exclusive'
            and game['consoleExclusivityReview']['relatedReleases'] == [RELATED])
