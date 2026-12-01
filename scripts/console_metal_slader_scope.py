"""Replay the distinct Metal Slader Glory original and Director's Cut releases."""

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q3006152'
TITLE = 'Metal Slader Glory'
JAPANESE_TITLE = 'メタルスレイダーグローリー'
METHOD = 'metal-slader-glory-original-and-directors-cut-v1'
PLATFORMS = ['NES', 'Wii', 'Wii U']
SOURCE_PLATFORMS = ['NES', 'SNES']
RAW_HARDWARE = '[[Nintendo Entertainment System|Family Computer]]<br />[[Super Nintendo Entertainment System|Super Famicom]]'
RAW_RELEASE = "'''Family Computer'''{{vgrelease|JP|30 August 1991}} '''Super Famicom'''{{vgrelease|JP|29 November 2000}}"
WII_RELEASE = 'https://www.nintendo.co.jp/wii/vc/software/06.html'
WII_U_RELEASE = ('https://web.archive.org/web/20151109094637id_/'
                 'http://www.nintendo.co.jp/wiiu/software/vc/fetj/index.html')
VIRTUAL_CONSOLE_URLS = {WII_RELEASE, WII_U_RELEASE}
SOURCES = {
    'originalPublisher': 'https://www.hallab.co.jp/works/detail/000756/',
    'directorsCutPublisher': 'https://www.nintendo.co.jp/n02/shvc/bmsj/mg.html',
    'directorsCutWiiU': 'https://www.nintendo.com/jp/titles/20010000016407.html',
}
ORIGINAL_SOURCES = [
    {'sourceUrl': SOURCES['originalPublisher'], 'platforms': ['NES'],
     'basis': 'HAL Laboratory dates its exact Famicom original to August 30, 1991.'},
    {'sourceUrl': WII_RELEASE, 'platforms': ['Wii'],
     'basis': 'Nintendo’s dated Wii Virtual Console release roster identifies the base title and HAL Laboratory.'},
    {'sourceUrl': WII_U_RELEASE, 'platforms': ['Wii U'],
     'basis': 'Nintendo’s archived original eShop card identifies the 1991 Famicom game and the Wii U download.'},
]
EXCLUDED = {'name': "Metal Slader Glory: Director's Cut", 'platforms': ['SNES'],
            'relationship': 'separate-remake', 'sourceUrl': SOURCES['directorsCutPublisher'],
            'basis': 'Nintendo released its separately titled Super Famicom remake with rebuilt graphics and soundtrack, restored partner selection and additional story scenes.'}


def is_original(game):
    return game.get('id') == GAME_ID and game.get('name') == TITLE and game.get('year') == 1991


def virtual_console_claim(extracted, url, game, observed):
    text = extracted['text']
    if not is_original(game):
        raise ValueError('Virtual Console evidence is product-specific')
    if url == WII_RELEASE:
        row = 'Wii バーチャルコンソール\n' + JAPANESE_TITLE + '\n2007.12.18 配信開始\n［ハル研究所］'
        if extracted['title'] != 'Wii | Virtual Console バーチャルコンソール' or text.count('\n' + row + '\n') != 1:
            raise ValueError('The exact dated Wii Virtual Console roster entry is required')
        platform, released, quotes = 'Wii', '2007-12-18', [row]
    elif url == WII_U_RELEASE:
        heading = 'Wii Uソフトウェアバーチャルコンソール' + JAPANESE_TITLE
        price = '2015.7.1\n配信開始\n617円'
        original = 'このソフトは、1991年に発売されたファミリーコンピュータ用のアドベンチャーゲームです。'
        if (extracted['title'] != JAPANESE_TITLE + '｜Wii U｜Nintendo'
                or extracted['headings'][:1] != [JAPANESE_TITLE]
                or not all(value in text.splitlines() for value in (heading, original)) or price not in text
                or 'メーカー ： ハル研究所' not in text or 'ニンテンドーeショップ' not in text):
            raise ValueError('The exact dated 1991 original Wii U eShop card is required')
        platform, released, quotes = 'Wii U', '2015-07-01', [heading, price, original]
    else:
        raise ValueError('Unsupported original title release source')
    return {'layout': 'nintendo-japan-metal-slader-original-virtual-console', 'originalTitle': TITLE,
            'platforms': [platform], 'releaseDates': {platform: released}, 'observedAvailableOn': observed, 'quotes': quotes}


def release_claim(texts):
    original, launch, rerelease = (texts[role] for role in SOURCES)
    if not all((
            f'{JAPANESE_TITLE}\n{JAPANESE_TITLE}\nTITLE\n' in original,
            '発売日\n1991年08月30日' in original,
            '対応ハード\nファミリーコンピュータ\n発売元\nハル研究所' in original,
            '■ 引き渡し日\n２０００年１１月２９日' in launch,
            '■ 書き換え開始\n２０００年１２月１日' in launch,
            'ファミコン版ではカットされていた戦闘時のパートナー選択の復活' in launch,
            'ディレクターズカットにより甦った幻のシーン' in launch,
            'ファミコンよりもさらに美しくなったグラフィック' in launch,
            'スーパーファミコンサウンドフル活用で一新されたＢＧＭ' in launch,
            f'{JAPANESE_TITLE}\nディレクターズカット' in rerelease,
            '2000年にスーパーファミコンのカセット書き換えシステム' in rerelease,
            f'ファミリーコンピュータ版『{JAPANESE_TITLE}』をより洗練させたリメイク版' in rerelease,
    )):
        return None
    return {'originalRelease': {'platform': 'NES', 'date': '1991-08-30', 'publisher': 'HAL Laboratory'},
            'directorsCut': {'platform': 'SNES', 'date': '2000-11-29', 'rewriteReleaseDate': '2000-12-01',
                             'changes': ['Graphics', 'Soundtrack', 'Battle partner selection', 'Restored story scenes']}}


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    try:
        original = game['consoleMetadataReview']['originalFields']
        if (not is_original(game) or article['title'] != TITLE or box['title'] != TITLE
                or game['platforms'] != PLATFORMS or original['platforms'] != SOURCE_PLATFORMS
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
                or set(artifacts) != set(SOURCES) or any(item['format'] != 'html' for item in artifacts.values())):
            return None
        claim = release_claim({role: archived_text(artifacts[role], url, root) for role, url in SOURCES.items()})
        if claim and claim == proof['releaseClaim']:
            return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['SNES'],
                    'metadataOnlyIdentitySources': [],
                    'definition': 'Publisher product and launch records distinguish the 1991 original and its verified downloads from the 2000 Super Famicom remake.'}
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return None
    return None
