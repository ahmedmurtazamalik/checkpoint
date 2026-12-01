"""Replay the original Metal Max and the separately issued Super Famicom remake."""

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q2332808'
TITLE = 'Metal Max'
JAPANESE_TITLE = 'メタルマックス'
METHOD = 'metal-max-original-and-returns-v1'
COMPANY_KIND = 'archived-metal-max-original-development'
DEVELOPERS = ['Crea-Tech', 'Data East']
RAW_DEVELOPER = '[[Crea-Tech]] <br /> [[Data East]] <br /> Kuusoukagaku <small>(SNES)</small>'
SOURCE_PLATFORMS = ['NES', 'SNES']
PLATFORMS = ['NES', 'Wii', 'Nintendo 3DS']
RAW_HARDWARE = '[[Family Computer]]<br>[[Super Famicom]]'
RAW_RELEASE = "'''Family Computer'''<br />{{vgrelease|JP|May 24, 1991}}'''Super Famicom'''<br />{{vgrelease|JP|September 29, 1995}}"
ORIGINAL = 'https://www.nintendo.co.jp/wii/vc/vc_mmx/vc_mmx_01.html'
ORIGINAL_HARDWARE = '『メタルマックス』は、1991年5月24日にファミコンで発売されたRPGです。'
RETURNS = 'https://www.nintendo.co.jp/wii/vc/vc_mmr/vc_mmr_01.html'
PRODUCER = 'https://www.4gamer.net/games/106/G010672/20101006028/'
CREATORS = 'https://news.denfaminicogamer.jp/interview/180418/2'
WII = 'https://www.nintendo.co.jp/wii/vc/software/12.html'
THREE_DS = ('https://web.archive.org/web/20151127020921id_/'
            'http://www.nintendo.co.jp/3ds/eshop/vc/tbtj/index.html')
VIRTUAL_CONSOLE_URLS = {WII, THREE_DS}
SCOPE_SOURCES = {'original': ORIGINAL, 'remake': RETURNS, 'originalProducer': PRODUCER}
ORIGINAL_SOURCES = [
    {'sourceUrl': ORIGINAL, 'platforms': ['NES'], 'basis': 'Nintendo explicitly dates the original Famicom RPG.'},
    {'sourceUrl': WII, 'platforms': ['Wii'], 'basis': 'Nintendo dates the exact Wii Virtual Console download separately from Returns.'},
    {'sourceUrl': THREE_DS, 'platforms': ['Nintendo 3DS'], 'basis': 'The archived Nintendo card identifies the 1991 Famicom original in its dated 3DS Virtual Console release.'},
]
EXCLUDED = {'name': 'Metal Max Returns', 'platforms': ['SNES'], 'relationship': 'separate-remake',
            'sourceUrl': RETURNS, 'basis': 'Nintendo explicitly calls the 1995 Super Famicom release a remake with new systems, enemies, graphics and music.'}


def is_original(game):
    return game.get('id') == GAME_ID and game.get('name') == TITLE and game.get('year') == 1991


def source_hardware(quote, platform, title, url):
    from console_metal_max_2_scope import source_hardware as sequel_hardware
    return ((url, platform, title, quote) == (ORIGINAL, 'NES', JAPANESE_TITLE, ORIGINAL_HARDWARE)
            or sequel_hardware(quote, platform, title, url))


def virtual_console_game(game, url):
    from console_metal_max_2_scope import WII as sequel_wii, is_original as is_sequel
    return is_original(game) and url in VIRTUAL_CONSOLE_URLS or is_sequel(game) and url == sequel_wii


def virtual_console_claim(extracted, url, game, observed):
    from console_metal_max_2_scope import is_original as is_sequel, virtual_console_claim as sequel_claim
    if is_sequel(game):
        return sequel_claim(extracted, url, game, observed)
    if not is_original(game):
        raise ValueError('Metal Max download evidence requires the exact original')
    text = extracted['text']
    if url == WII:
        row = 'Wii バーチャルコンソール\nメタルマックス\n2010.4.27 配信開始\n［エンターブレイン］'
        if extracted['title'] != 'Wii | Virtual Console バーチャルコンソール' or text.count('\n' + row + '\n') != 1:
            raise ValueError('The exact dated Metal Max Wii roster entry is required')
        platform, released, quotes = 'Wii', '2010-04-27', [row]
    elif url == THREE_DS:
        heading = 'バーチャルコンソール メタルマックス'
        card = heading + '\n2013.1.9配信開始514円（税込）\nエンターブレインロールプレイング1人'
        original = 'このソフトは、1991年に発売されたファミリーコンピュータ用のロールプレイングゲームです。'
        if (extracted['title'] != heading + '｜ニンテンドー3DS｜Nintendo' or text.count(card) != 1
                or original not in text.splitlines() or '©1991 CREA-TECH\nPUBLISHED BY ENTERBRAIN, INC.' not in text):
            raise ValueError('The exact dated original Metal Max Nintendo 3DS card is required')
        platform, released, quotes = 'Nintendo 3DS', '2013-01-09', [card, original]
    else:
        raise ValueError('Unrecognized Nintendo Metal Max release artifact')
    return {'layout': 'nintendo-japan-metal-max-original-virtual-console', 'originalTitle': TITLE,
            'platforms': [platform], 'releaseDates': {platform: released}, 'observedAvailableOn': observed, 'quotes': quotes}


def original_release_claim(texts):
    original, remake, producer = (texts[role] for role in SCOPE_SOURCES)
    if not all((
            ORIGINAL_HARDWARE in original.splitlines(),
            '『METAL MAX RETURNS／メタルマックス リターンズ』は、1995年9月29日に発売された' in remake,
            '1991年5月24日にファミコンで発売された『メタルマックス』がSFCでリメイクされました。' in remake,
            'グラフィックや音楽が進化しただけでなく、新たなシステムや敵も登場' in remake,
            'メタルマックス1と2でプロデューサーをつとめた桝田省治氏' in producer,
            '発売元だったデータイーストから，2年に1度しか出せない' in producer,
    )):
        return None
    return {'originalRelease': {'platform': 'NES', 'date': '1991-05-24', 'publisher': 'Data East'},
            'remake': {'platform': 'SNES', 'date': '1995-09-29', 'changes': ['Graphics', 'Music', 'New systems', 'New enemies']}}


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    try:
        if (not is_original(game) or article['title'] != 'Metal Max (video game)' or box['title'] != TITLE
                or game['platforms'] != PLATFORMS or game['consoleMetadataReview']['originalFields']['platforms'] != SOURCE_PLATFORMS
                or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE
                or hardware['sourceConsolePlatforms'] != SOURCE_PLATFORMS or hardware['sourceNonConsolePlatforms']
                or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms')
                or hardware['unsupportedRecordOnlyConsolePlatforms'] or hardware['reviewedRecordOnlyConsolePlatforms'] != PLATFORMS[1:]
                or maintained['value'] != PLATFORMS):
            return None
        proof, = [item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD]
        artifacts = proof['primaryArtifacts']
        if (proof['kind'] != 'original-product-scope-review' or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or not proof['basis'] or proof['sourceUrl'] != article['sourceUrl'] or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['platformFieldSha256'] != digest(RAW_HARDWARE)
                or proof['releaseFieldSha256'] != digest(RAW_RELEASE) or proof['platforms'] != PLATFORMS
                or proof['originalSources'] != ORIGINAL_SOURCES or proof['excludedReleases'] != [EXCLUDED]
                or set(artifacts) != set(SCOPE_SOURCES) or any(item['format'] != 'html' for item in artifacts.values())):
            return None
        claim = original_release_claim({role: archived_text(artifacts[role], url, root) for role, url in SCOPE_SOURCES.items()})
        if claim and claim == proof['releaseClaim']:
            return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['SNES'],
                    'metadataOnlyIdentitySources': [],
                    'definition': 'Nintendo confirms the original Famicom RPG and its dated downloads separately from the materially changed 1995 Super Famicom remake.'}
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return None
    return None


def company_scope(game, article, raw_field, maintained, hardware, *, root, digest):
    try:
        scope = hardware['originalProductScopeReview']
        if (not is_original(game) or scope['sourceMethod'] != METHOD or hardware['holds']
                or scope['excludedReleases'] != [EXCLUDED] or raw_field != RAW_DEVELOPER
                or maintained['value'] != ', '.join(DEVELOPERS)):
            return None
        proof, = [item for item in maintained['evidence'] if item.get('kind') == COMPANY_KIND]
        if (proof['field'] != 'developer' or proof['metadataOnly'] is not True or not proof['basis']
                or proof['sourceUrl'] != article['sourceUrl'] or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['fieldSha256'] != digest(RAW_DEVELOPER)
                or proof['values'] != DEVELOPERS or proof['excludedDeveloper'] != 'Kuusoukagaku (SNES)'):
            return None
        creators = archived_text(proof['creatorsInterview'], CREATORS, root)
        card = archived_text(proof['nintendoStorefront'], THREE_DS, root)
        if not all((
                'そして『メタルマックス』の始まり' in creators,
                'データイーストで『メタルマックス』の開発がスタートしたとき' in creators,
                '実質『メタルマックス』を作っているのは、ゲーム制作経験のないわたしと福島くんだった' in creators,
                'このソフトは、1991年に発売されたファミリーコンピュータ用のロールプレイングゲームです。' in card,
                '©1991 CREA-TECH\nPUBLISHED BY ENTERBRAIN, INC.' in card,
        )):
            return None
        return DEVELOPERS, [proof]
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return None
