"""Replay Nintendo's original Metal Max 2 and Now Production's complete port."""

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q2332991'
TITLE = 'Metal Max 2'
JAPANESE_TITLE = 'メタルマックス2'
METHOD = 'metal-max-2-original-and-complete-port-v1'
COMPANY_KIND = 'archived-metal-max-2-original-credits'
RAW_HARDWARE = '[[Super Famicom]], [[Game Boy Advance]], [[Nintendo DS]]'
RAW_RELEASE = ("'''Super Famicom'''{{vgrelease|JP|March 5, 1993}}"
               "'''Game Boy Advance'''{{vgrelease|JP|July 20, 2003}}"
               "'''Nintendo DS'''{{vgrelease|JP|December 8, 2011}}")
SOURCE_PLATFORMS = ['SNES', 'Game Boy Advance', 'Nintendo DS']
PLATFORMS = ['SNES', 'Game Boy Advance', 'Wii']
ORIGINAL = 'https://www.nintendo.co.jp/wii/vc/vc_mmx2/vc_mmx2_01.html'
ORIGINAL_HARDWARE = '『メタルマックス2』は、1993年3月5日にスーパーファミコン用ソフトとして発売された「メタルマックス」シリーズ第2弾のロールプレイングゲームです。'
WII = 'https://www.nintendo.co.jp/wii/vc/software/12.html'
GBA = 'https://www.nintendo.co.jp/n08/before/03_0406.html'
REMAKE = 'https://www.nintendo.co.jp/ds/software/tmxj/index.html'
PORT = 'https://web.archive.org/web/20030622043611id_/http://www.nowpro.co.jp:80/mm/mm01.htm'
PORT_SYSTEM = 'https://web.archive.org/web/20030803085428id_/http://www.nowpro.co.jp/mm2/system.html'
PORT_STORY = 'https://web.archive.org/web/20030605092852id_/http://www.nowpro.co.jp/mm/story2.htm'
PRODUCER = 'https://www.4gamer.net/games/106/G010672/20101006028/'
SCOPE_SOURCES = {'original': ORIGINAL, 'gbaRoster': GBA, 'port': PORT, 'portSystem': PORT_SYSTEM,
                 'portStory': PORT_STORY, 'remake': REMAKE, 'producer': PRODUCER}
ORIGINAL_SOURCES = [
    {'sourceUrl': ORIGINAL, 'platforms': ['SNES'], 'basis': 'Nintendo dates the 1993 Super Famicom original.'},
    {'sourceUrl': PORT_SYSTEM, 'platforms': ['Game Boy Advance'], 'basis': 'Now Production explicitly calls Kai a complete port with additions.'},
    {'sourceUrl': GBA, 'platforms': ['Game Boy Advance'], 'basis': 'Nintendo dates the retained Game Boy Advance port to June 20, 2003.'},
    {'sourceUrl': WII, 'platforms': ['Wii'], 'basis': 'Nintendo dates the original Wii Virtual Console download.'},
]
EXCLUDED = {'name': 'Metal Max 2: Reloaded', 'platforms': ['Nintendo DS'], 'relationship': 'separate-remake',
            'sourceUrl': REMAKE, 'basis': 'Nintendo documents a revised scenario, vehicle customization, systems and character designs.'}
RAW_COMPANIES = {
    'developer': '[[Crea-Tech]] <br> [[Data East]]',
    'publisher': 'Data East <small>(Super Famicom)</small><br>[[Now Production]] <small>(GBA)</small><br>[[Kadokawa Shoten|Kadokawa Games]] <small>(Nintendo DS)</small>',
}
COMPANIES = {
    'developer': ['Crea-Tech', 'Data East', 'Now Production (Game Boy Advance)'],
    'publisher': ['Data East (SNES)', 'Now Production (Game Boy Advance)'],
}


def is_original(game):
    return game.get('id') == GAME_ID and game.get('name') == TITLE and game.get('year') == 1993


def source_hardware(quote, platform, title, url):
    return (quote, platform, title, url) == (ORIGINAL_HARDWARE, 'SNES', JAPANESE_TITLE, ORIGINAL)


def publisher_title(canonical, observed, url, text):
    return ((canonical, observed, url) == (TITLE, JAPANESE_TITLE, ORIGINAL)
            and ORIGINAL_HARDWARE in text.splitlines())


def virtual_console_claim(extracted, url, game, observed):
    row = 'Wii バーチャルコンソール\nメタルマックス2\n2010.7.13 配信開始\n［エンターブレイン］'
    if (not is_original(game) or url != WII or extracted['title'] != 'Wii | Virtual Console バーチャルコンソール'
            or extracted['text'].count('\n' + row + '\n') != 1):
        raise ValueError('Expected the exact dated Metal Max 2 Wii roster entry')
    return {'layout': 'nintendo-japan-metal-max-2-original-virtual-console', 'originalTitle': TITLE,
            'platforms': ['Wii'], 'releaseDates': {'Wii': '2010-07-13'}, 'observedAvailableOn': observed, 'quotes': [row]}


def release_claim(texts):
    required = {
        'original': (ORIGINAL_HARDWARE, '少年は、軍団のあとを追って冒険の旅に出ます。'),
        'gbaRoster': ('2003.6.20\nメタルマックス２改\nナウプロダクション',),
        'port': ('発売日\n：\n２００３年６月２０日(金)', 'GAME BOY ADVANCE\n周辺機器', 'AGB-P-A9TJ(JPN)',
                 '(C)2003 NOW PRODUCTION (C)1993 DATA EAST CORP./CREA-TECH'),
        'portSystem': ('メタルマックス２改は、基本的にはSFC版メタルマックス２の完全移植。',
                       'SFC版にはなかった要素が追加されている', '賞金首モンスターを倒して、大金をゲットしよう。'),
        'portStory': ('極悪非道のバイアス・グラップラー軍団', '女ソルジャー・マリア', '復讐のため'),
        'remake': ('メーカー名：角川ゲームス\n発売日：2011年12月8日', 'シナリオ、システムなどそのすべてを大胆にアレンジ',
                   '『メタルマックス2』をReLOADする！！'),
        'producer': ('メタルマックス1と2でプロデューサーをつとめた桝田省治氏', '発売元だったデータイーストから'),
    }
    if not all(quote in texts[role] for role, quotes in required.items() for quote in quotes):
        return None
    return {'original': {'platform': 'SNES', 'date': '1993-03-05'},
            'completePort': {'platform': 'Game Boy Advance', 'date': '2003-06-20', 'productCode': 'AGB-P-A9TJ(JPN)'},
            'separateRemake': {'platform': 'Nintendo DS', 'date': '2011-12-08'}}


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    try:
        if (not is_original(game) or box['title'] != TITLE or game['platforms'] != PLATFORMS
                or game['consoleMetadataReview']['originalFields']['platforms'] != SOURCE_PLATFORMS
                or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE
                or hardware['sourceConsolePlatforms'] != SOURCE_PLATFORMS or hardware['sourceNonConsolePlatforms']
                or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms')
                or hardware['unsupportedRecordOnlyConsolePlatforms'] or hardware['reviewedRecordOnlyConsolePlatforms'] != ['Wii']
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
        claim = release_claim({role: archived_text(artifacts[role], url, root) for role, url in SCOPE_SOURCES.items()})
        if claim and proof['releaseClaim'] == claim:
            return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['Nintendo DS'],
                    'metadataOnlyIdentitySources': [],
                    'definition': 'Include the original, complete portable port and original download. The documented DS redesign is a separate product.'}
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return None
    return None


def company_scope(game, article, field, raw_field, maintained, hardware, digest):
    try:
        scope = hardware['originalProductScopeReview']
        companies = COMPANIES[field]
        if (not is_original(game) or scope['sourceMethod'] != METHOD or hardware['holds'] or raw_field != RAW_COMPANIES[field]
                or maintained['value'] != ', '.join(companies)):
            return None
        proof, = [item for item in maintained['evidence'] if item.get('kind') == COMPANY_KIND]
        artifacts = scope['primaryArtifacts']
        source = PORT_SYSTEM if field == 'developer' else PORT
        documents = {role: artifacts[role]['rawSha256'] for role in ('original', 'port', 'portSystem', 'producer')}
        if (proof['field'] == field and proof['metadataOnly'] is True and proof['basis'] and proof['sourceUrl'] == source
                and proof['sourceRevision'] == article['lastRevisionId'] and proof['sourceSha256'] == article['revisionWikitextSha256']
                and proof['fieldSha256'] == digest(raw_field) and proof['companies'] == companies
                and proof['scopeArtifactHashes'] == documents):
            return companies, [proof]
    except (KeyError, ValueError, TypeError, AttributeError):
        return None
    return None
