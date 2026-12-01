"""Replay the original Puyo Puyo~n releases and the separate phone adaptation."""

from console_reclassified_profiles import ARCHIVE, archived_text, sha


GAME_ID = 'wikidata-Q3411120'
TITLE = 'Puyo Puyo~n'
JAPANESE = 'ぷよぷよ〜ん'
DREAMCAST = 'https://web.archive.org/web/20080120151503id_/http://sega.jp:80/dc/990107/'
SEGA_SERIES = 'https://puyo.sega.jp/portal/series/PuyopuYo-n.html'
SEGA_ARCHIVES = 'https://puyo.sega.jp/portal/topics/info/20171025_001465/'
GBC_RELEASE = 'https://www.famitsu.com/game/title/12664/page/1'
MOBILE_REPORT = 'https://game.watch.impress.co.jp/docs/20061012/docomo.htm'
MOBILE_PLAY = 'https://www.ne.jp/asahi/root/inoue/p03_110.htm'
HARDWARE_QUOTE = 'JANコード\n4974365-50014-6\n型番\nHDR-0014'
METHOD = 'puyo-puyon-native-and-archives-v1'
SOURCE_PLATFORMS = ['Dreamcast', 'Nintendo 64', 'PlayStation', 'Game Boy Color']
DOWNLOAD_PLATFORMS = ['PlayStation 3', 'PSP', 'PS Vita']
PLATFORMS = SOURCE_PLATFORMS + DOWNLOAD_PLATFORMS
RAW_HARDWARE = '[[Dreamcast]], [[Nintendo 64]], [[PlayStation (console)|PlayStation]], [[Game Boy Color]]'
RAW_RELEASE = ("'''Dreamcast'''{{vgrelease|JP|March 4, 1999}}'''Nintendo 64'''{{vgrelease|JP|December 3, 1999}}"
               "'''PlayStation'''{{vgrelease|JP|December 16, 1999}}'''Game Boy Color'''{{vgrelease|JP|September 22, 2000}}")
SCOPE_SOURCES = {'dreamcast': DREAMCAST, 'series': SEGA_SERIES, 'archives': SEGA_ARCHIVES, 'portableRelease': GBC_RELEASE,
                 'mobileReport': MOBILE_REPORT, 'mobilePlay': MOBILE_PLAY}
BOOKLET = 'https://cdn-ak.f.st-hatena.com/images/fotolife/j/jackallsasaki/'
PRINTED = {
    'nintendo64Cover': (BOOKLET + '20220331/20220331001949.jpg', 'f3bda6934738736a96786b259d19b531f2d79b0d657e24e67454caedb23159cd',
                        'NUS-NP7J-JPN. Developed by COMPILE 1999.'),
    'colorCover': (BOOKLET + '20251229/20251229225053.jpg', 'fe599be64ffaeb6f38bbf70200fd6d2f485789486f7481c121076cda158ddc37',
                   'CGB-BPYJ-JPN. Developed by COMPILE 2000. Game Boy Color only.'),
    'colorStory': (BOOKLET + '20251229/20251229225101.jpg', '82d177407d7fc3e2bccfb0c8923bc3347424fa877199da2f10d02ec24960f21c',
                   'Arle follows Carbuncle into the circus tent.'),
    'colorRules': (BOOKLET + '20251229/20251229225108.jpg', '9aefd18ab0c5c35760e194fa63c0cdd5f8f0268dfce601b297a5e847cf3a8325',
                   'Connect at least four Puyo of the same color. Chains send more nuisance Puyo to opponents.'),
}
ORIGINAL_SOURCES = [
    {'sourceUrl': DREAMCAST, 'platforms': ['Dreamcast'], 'basis': 'The archived original Sega card dates and identifies HDR-0014.'},
    {'sourceUrl': SEGA_SERIES, 'platforms': ['Nintendo 64', 'PlayStation'], 'basis': 'Sega dates both original console variants and identifies the PlayStation version as the original with additions.'},
    {'sourceUrl': GBC_RELEASE, 'platforms': ['Game Boy Color'], 'basis': 'The dated original release and Compile manual identify Pocket Puyo Puyo~n and its retained core.'},
    {'sourceUrl': SEGA_ARCHIVES, 'platforms': DOWNLOAD_PLATFORMS, 'basis': 'Sega dates the original PlayStation edition’s three-platform digital reissue.'},
]
EXCLUDED = {'name': 'Puyo Puyo~n & Columns', 'platforms': ['Mobile'], 'relationship': 'separate-adaptation',
            'sourceUrl': MOBILE_REPORT, 'basis': 'The phone app combines two games. Its Puyo mode omits the console specials and stage rules and uses the earlier Tsu rules.'}


def is_original(game):
    return game.get('id') == GAME_ID and game.get('name') == TITLE and game.get('year') == 1999


def publisher_title(canonical, observed, url, text):
    return ((canonical, observed, url) == (TITLE, JAPANESE, DREAMCAST)
            and JAPANESE in text.splitlines() and HARDWARE_QUOTE in text and '1999年3月4日発売' in text.splitlines())


def source_hardware(quote, platform, title, url):
    return (quote, platform, title, url) == (HARDWARE_QUOTE, 'Dreamcast', JAPANESE, DREAMCAST)


def archives_claim(extracted, url, game, observed):
    date = '2017年10月25日（水）'
    title = 'ぷよぷよ～ん カーくんといっしょ'
    announcement = date + 'に、PS3/PSVITA/PSPでプレイ可能なゲームアーカイブス、PS版『' + title + '』のダウンロード販売を開始いたしました。'
    format_card = 'フォーマット\nPS3®\nPS Vita\nPS Vita TV\nPSP®'
    if (not is_original(game) or url != SEGA_ARCHIVES or not extracted['title'].startswith('ゲームアーカイブス『' + title + '』')
            or any(quote not in extracted['text'] for quote in (announcement, format_card, '配信日\n' + date))):
        raise ValueError('Expected Sega’s exact distributed PlayStation edition')
    return {'layout': 'sega-japan-puyo-puyon-game-archives', 'originalTitle': TITLE, 'platforms': DOWNLOAD_PLATFORMS,
            'releaseDates': dict.fromkeys(DOWNLOAD_PLATFORMS, '2017-10-25'), 'observedAvailableOn': observed,
            'quotes': [announcement, '配信日\n' + date, format_card]}


def printed_manuals():
    return {role: {'url': url, 'rawSha256': digest,
                   'path': (ARCHIVE / (sha(url)[:24] + '-' + digest[:12] + '.jpg')).as_posix(),
                   'observedText': text} for role, (url, digest, text) in PRINTED.items()}


def edition_claim(texts):
    required = {
        'dreamcast': (HARDWARE_QUOTE, '1999年3月4日発売', 'サーカスから始まるストーリーモード', 'ぷよキャラたちがそれぞれ特技を備えて'),
        'series': ('NINTENDO 64（『ぷよぷよ～んパーティー』）\n発売日：1999年12月3日',
                   'プレイステーション（『ぷよぷよ～ん カーくんといっしょ』）\n発売日：1999年12月16日', '『ぷよぷよ～ん』に追加要素を加えた作品'),
        'archives': ('PS3/PSVITA/PSPでプレイ可能', '2017年10月25日（水）に、'),
        'portableRelease': ('ぽけっと ぷよぷよ〜ん', '発売日2000年9月22日', 'メーカーコンパイル'),
        'mobileReport': ('P903i', '「ぷよぷよ～ん」と「コラムス」を1本にまとめたアプリ'),
        'mobilePlay': ('ルールは「ぷよぷよ通」ベース', '特徴である特技・ステージに関しては移植されていません。'),
    }
    if not all(quote in texts[role] for role, quotes in required.items() for quote in quotes):
        return None
    return {'initial': {'platform': 'Dreamcast', 'date': '1999-03-04', 'code': 'HDR-0014'},
            'consoleVariants': {'Nintendo 64': '1999-12-03', 'PlayStation': '1999-12-16', 'Game Boy Color': '2000-09-22'},
            'playstationArchive': dict.fromkeys(DOWNLOAD_PLATFORMS, '2017-10-25'),
            'separateMobileAdaptation': 'Puyo Puyo~n & Columns'}


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    try:
        if (not is_original(game) or game['platforms'] != PLATFORMS or box['title'] != TITLE
                or game['consoleMetadataReview']['originalFields']['platforms'] != SOURCE_PLATFORMS
                or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE
                or hardware['sourceConsolePlatforms'] != SOURCE_PLATFORMS or hardware['sourceNonConsolePlatforms']
                or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms')
                or hardware['unsupportedRecordOnlyConsolePlatforms'] or hardware['reviewedRecordOnlyConsolePlatforms'] != DOWNLOAD_PLATFORMS
                or maintained['value'] != PLATFORMS):
            return None
        proof, = [item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD]
        artifacts = proof['primaryArtifacts']
        scans = printed_manuals()
        if (proof['kind'] != 'original-product-scope-review' or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or not proof['basis'] or proof['sourceUrl'] != article['sourceUrl'] or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['platformFieldSha256'] != digest(RAW_HARDWARE)
                or proof['releaseFieldSha256'] != digest(RAW_RELEASE) or proof['platforms'] != PLATFORMS
                or proof['originalSources'] != ORIGINAL_SOURCES or proof['excludedReleases'] != [EXCLUDED]
                or set(artifacts) != set(SCOPE_SOURCES) or any(item['format'] != 'html' for item in artifacts.values())
                or proof['printedManuals'] != scans
                or any(sha((root / scan['path']).read_bytes()) != scan['rawSha256'] for scan in scans.values())):
            return None
        claim = edition_claim({role: archived_text(artifacts[role], url, root) for role, url in SCOPE_SOURCES.items()})
        if claim and proof['editionClaim'] == claim:
            return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': [], 'metadataOnlyIdentitySources': [],
                    'definition': 'The original console editions and PlayStation software downloads share the original gameplay. The combined phone adaptation removes signature rules and remains separate.'}
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return None
    return None
