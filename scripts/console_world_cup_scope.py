"""Replay the Japanese original and other released editions of Nintendo World Cup."""
import re
from datetime import date, datetime

from console_reclassified_profiles import archived_text, sha
from console_zelda_original_release import verified_bytes


GAME_ID = 'wikidata-Q1145485'
TITLE = 'Nintendo World Cup'
JAPANESE = '熱血高校ドッジボール部 サッカー編'
LOCALIZED = 'Nekketsu High School Dodgeball Club: Soccer Story'
KIND = 'exact-nintendo-world-cup-released-computer-and-playchoice-editions'
HARDWARE_PROOF = 'archived-world-cup-playable-hardware'
EXCLUSIVITY_PROOF = 'archived-world-cup-nonconsole-releases'
DEVICES = ['NES', 'Game Boy', 'Game Boy Advance', 'Sega Genesis', 'TurboGrafx-16', 'TurboGrafx-CD',
           'Wii', 'Wii U', 'Nintendo 3DS', 'PlayStation 4', 'Xbox One', 'Nintendo Switch']
SOURCE_DEVICES = DEVICES[:6]
PLATFORM_FIELD = ('[[Nintendo Entertainment System]], [[Game Boy]], [[Game Boy Advance]], [[Mega Drive]], '
                  '[[PC Engine]], [[TurboGrafx-CD|Super CD-ROM²]], [[X68000]]')
INITIAL_RELEASE = '1990-05-18'
PC_RELEASE = '2019-07-05'
RELEASE_FIELD = ("'''NES'''{{vgrelease|JP|May 18, 1990|NA|December 1990|EU|June 27, 1991}}"
                 "'''X68000'''{{vgrelease|JP|1990}}'''Game Boy'''{{vgrelease|JP|April 24, 1991|NA|June 1991|EU|1991}}"
                 "'''Super CD-ROM²'''{{vgrelease|JP|December 20, 1991}}'''PC Engine'''{{vgrelease|JP|April 13, 1992}}"
                 "'''Mega Drive'''{{vgrelease|JP|August 7, 1992}}")
NES = 'https://www.nesfiles.com/NES/World_Cup/World_Cup.pdf'
GAME_BOY = 'https://www.gamesdatabase.org/Media/SYSTEM/Nintendo_Game_Boy/manual/Formated/Nintendo_World_Cup_-_1991_-_Nintendo.pdf'
PC_LAUNCH = 'https://www.arcsystemworks.jp/portal/post-13460/'
SHARP = 'https://kan7hobby.com/item/33043/'
SHARP_COVER = 'https://kan7hobby.com/wp-content/uploads/2025/11/IMG_2734.jpeg'
SHARP_COVER_SHA256 = '2c1a97fc4e6b9a571d4dae8da4570cf0fe1349aa85409384536848e931659a3f'
PLAYCHOICE = 'https://playchoice.riemen.net/pc10_list.html'
MAME = 'https://raw.githubusercontent.com/mamedev/mame/master/src/mame/nintendo/playch10.cpp'
PS4 = 'https://store.playstation.com/ja-jp/product/JP0036-CUSA16086_00-0000000000000000'
XBOX = ('https://www.xbox.com/ja-jp/games/store/%E3%81%8F%E3%81%AB%E3%81%8A%E3%81%8F%E3%82%93-'
        '%E3%82%B6-%E3%83%AF%E3%83%BC%E3%83%AB%E3%83%89-%E7%86%B1%E8%A1%80%E9%AB%98%E6%A0%A1%E3%83%89'
        '%E3%83%83%E3%82%B8%E3%83%9C%E3%83%BC%E3%83%AB%E9%83%A8-%E3%82%B5%E3%83%83%E3%82%AB%E3%83%BC%E7%B7%A8/9ph55q943460')
SWITCH = 'https://ec.nintendo.com/AU/en/titles/70010000022214'
STRONG_ARCADE = 'https://www.museumofplay.org/app/uploads/2021/09/Guide-to-the-Arcade-flier-collection_Library-and-Archives_031119.pdf'
VARIANTS = 'https://www.ne.jp/asahi/krk/kct/misc/kunio_sports.htm'
ORIGINAL_IN_REISSUE = '当時のタイトルをオリジナルのまま収録した「オリジナル版」'
HARDWARE_BASIS = (
    'Arc System Works documents the Japanese Famicom original, licensed PC Engine HuCard and Super CD-ROM² '
    'editions, and the original-code reissues. Nintendo’s original NES and Game Boy booklets document the '
    'Western releases. The Atlus Game Boy Advance cartridge retains the Famicom game as a playable selection. '
    'Sega identifies the licensed Palsoft Mega Drive conversion. The two NEC versions and Mega Drive conversion '
    'retain the original soccer tournament and special shots with regional and hardware-specific changes. '
    'Nintendo documents the Wii, Wii U and Nintendo 3DS reissues. Exact Sony, Microsoft and Nintendo product '
    'records establish the releases on PlayStation 4, Xbox One and Nintendo Switch.'
)
RELATED = {
    'PC': (LOCALIZED, PC_RELEASE, PC_LAUNCH,
           'Arc System Works began distribution of the originally playable Famicom soccer tournament on DMM Games PC '
           'on July 5, 2019. Its optional quality-up mode is separately selectable from the preserved original.'),
    'Sharp X68000': (LOCALIZED, '1990', SHARP,
           'Sharp’s original X68000 physical release CZ-262AS(C) reproduces the playable Technōs soccer game. '
           'The original licensed package and Sharp catalog record identify the computer and matching product code.'),
    'PlayChoice-10': (TITLE, '1990', STRONG_ARCADE,
           'The Strong preserves Nintendo’s 1990 arcade flyer. Cabinet documentation and the PlayChoice-10 '
           'board record identify the licensed release of the same playable NES soccer game.'),
}
RELEASE_BASIS = 'Exact playable commercial releases exist on DMM Games PC, Sharp X68000, and Nintendo PlayChoice-10.'
SOURCES = {
    'pcLaunch': (PC_LAUNCH, 'html'),
    'originalAndNec': ('https://www.arcsystemworks.jp/technos/archive/', 'html'),
    'japanWii': ('https://www.nintendo.co.jp/wii/vc/software/08.html', 'html'),
    'japanWiiU': ('https://www.nintendo.co.jp/data/software/manual/manual_FCLJ_00.pdf', 'pdf'),
    'japan3ds': ('https://www.nintendo.co.jp/data/software/manual/TCVJ.pdf', 'pdf'),
    'originalWiiDescription': ('https://www.nintendo.co.jp/wii/vc/vc_nkds/vc_nkds_01.html', 'html'),
    'localizedRelationship': ('https://collection.rcgs.jp/page/PACKAGE0000352', 'html'),
    'westernNes': (NES, 'pdf'),
    'westernGameBoy': (GAME_BOY, 'pdf'),
    'atlusGbaPreview': ('https://www.inside-games.jp/article/2005/08/04/16788.html', 'html'),
    'atlusGbaPlayed': ('https://www.inside-games.jp/article/2005/11/03/17338.html', 'html'),
    'segaLicensed': ('https://www.sega.jp/history/hard/megadrive/software_l.html', 'openai-web'),
    'arcStandalone': ('https://www.arcsystemworks.jp/portal/post-16779/', 'html'),
    'sonyStore': (PS4, 'html'),
    'xboxStore': (XBOX, 'html'),
    'nintendoSwitchStore': (SWITCH, 'openai-web'),
    'sharpCoverPage': (SHARP, 'html'),
    'arcadeFlyerArchive': (STRONG_ARCADE, 'pdf'),
    'originalVariantComparison': (VARIANTS, 'html'),
    'playchoicePhysicalIndex': (PLAYCHOICE, 'html'),
}

RAW_SOURCES = {
    'sharpPrintedPackage': (SHARP_COVER, '.jpeg'),
    'sharpCatalog': ('https://arch.jpn.org/museum/x68k/product.html', '.html'),
    'playchoicePreservation': (MAME, '.cpp'),
    'xboxPlatformCard': (XBOX, '.html'),
}


def proof_claim(artifacts, root):
    if (set(artifacts) != set(SOURCES) | set(RAW_SOURCES)
            or any(datetime.fromisoformat(item['acquiredAt']).date() < date(2020, 5, 7) for item in artifacts.values())):
        return None
    texts = {}
    for name, (url, fmt) in SOURCES.items():
        artifact = artifacts[name]
        if artifact.get('format') != fmt:
            return None
        texts[name] = archived_text(artifact, url, root)
    toc = texts['originalAndNec']
    pc = texts['pcLaunch']
    sharp = texts['sharpCoverPage']
    verified = {name: verified_bytes(artifacts[name], url, ext, root) for name, (url, ext) in RAW_SOURCES.items()}
    sharp_catalog = verified['sharpCatalog'].decode('iso2022_jp')
    sharp_cover = verified['sharpPrintedPackage']
    mame = verified['playchoicePreservation'].decode()
    xbox_schema = verified['xboxPlatformCard'].decode()
    cabinet = texts['playchoicePhysicalIndex']
    variants = texts['originalVariantComparison']
    start = '\n1992年\n'
    sega_rows = texts['segaLicensed'].partition(start)[2].split('\n1993年\n')[0]
    original = '熱血高校ドッジボール部 ＜サッカー編＞（FC）\nFC 1990年5月18日'
    if (original not in toc or '熱血高校ドッジボール部CDサッカー編\nPCE 1991年12月20日' not in toc
            or '熱血高校ドッジボール部PCサッカー編\nPCE 1992年4月3日' not in toc
            or 'サッカーの全国大会に挑戦するアクションゲームです' not in texts['originalWiiDescription']
            or '熱血高校ドッジボール部 サッカー編\n2008.10.7 配信開始\n［アークシステムワークス］\nWii バーチャルコンソール' not in texts['japanWii']
            or not all(token in texts['japanWiiU'] for token in ('WUP-N-FCLJ-00', JAPANESE, '必殺シュート', 'Wii U本体'))
            or not all(token in texts['japan3ds'] for token in ('CTR-N-TCVJ-JPN', '熱血高校ドッジボー\nル部 サッカー編',
                'ンドー3DS上で再現したものであり、', '優勝をめざします。'))
            or 'for your Nintendo' not in texts['westernNes'] or 'Entertainment System®' not in texts['westernNes']
            or 'Pass ... Shoot ... SCORE!!!' not in texts['westernNes']
            or 'Nintendo World Cup™* Game Pak for your Nintendo R\nGame Boy R unit.' not in texts['westernGameBoy']
            or 'defeat all 12 teams in the Tournament' not in texts['westernGameBoy']
            or '任天堂より『NINTENDO WORLD CUP』として、一部の内容を改変' not in texts['localizedRelationship']
            or '各チームが世界代表に変更されている' not in texts['localizedRelationship']
            or '8月 7日 | 熱血高校ドッジボール部\nサッカー編ＭＤ | PALSOFT | スポーツ | 8,800円 | T-74033' not in sega_rows
            or 'アトラス『くにおくん熱血コレクション2』が10月27日発売決定' not in texts['atlusGbaPreview']
            or not all(quote in texts['atlusGbaPlayed'] for quote in (JAPANESE, 'GBA\n2005.11.3',
                '収録されている内容は両方とも当時のママ', 'シュートやパスのタイミングの指示をだします'))
            or JAPANESE + '\nPlayStation®4\nXbox One\nNintendo Switch™\n4月16日\n4月16日\n5月7日' not in texts['arcStandalone']
            or not all(token in texts['sonyStore'] for token in (JAPANESE, ORIGINAL_IN_REISSUE,
                'サッカーで全国大会を目指す', 'プラットフォーム:PS4発売日:2020/4/16'))
            or not all(token in texts['xboxStore'] for token in (JAPANESE, ORIGINAL_IN_REISSUE, 'サッカーで全国大会を目指す'))
            or not all(token in xbox_schema for token in ('"gamePlatform":["XBOX One","XBOX Series X|S"]',
                '"datePublished":"2020-04-16"', JAPANESE))
            or not all(token in texts['nintendoSwitchStore'] for token in ('Nintendo Switch',
                'Nekketsu High School Dodgeball Club - Soccer Story', '"original version"'))
            or 'CDサッカー編\n©ナグザット\n1991/12/20 PCエンジン SUPER CD-ROM2\nWii「バーチャルコンソール」\nファミコン版を移植' not in variants
            or 'PCサッカー編\n©ナグザット\n1992/04/03 PCエンジン\n音声が無い事と試合数が少ない事以外は' not in variants
            or 'サッカー編MD\n©パルソフト\n1992/08/07 メガドライブ\nファミコン版を移植' not in variants
            or not all(quote in pc for quote in ('2019年7月5日', 'DMM GAMES PC ゲームフロア',
                '本日より『' + JAPANESE + '』', ORIGINAL_IN_REISSUE,
                '～' + JAPANESE + '～\nhttps://dlsoft.dmm.com/detail/asw_0008/'))
            or JAPANESE + ' X68000 パソコンソフト' not in sharp or '型番CZ-262AS' not in sharp
            or '発売時期1990/10/01' not in sharp or sha(sharp_cover) != SHARP_COVER_SHA256
            or not re.search(r'CZ-262AS\(C\)\s*</td><td>熱血高校ドッジボール部サッカー編', sharp_catalog)
            or 'ソフトウェア一覧表(SHARP 発売)' not in sharp_catalog
            or not re.search(r'^GAME\( 1990, pc_wcup,\s+playch10,.*"Nintendo World Cup \(PlayChoice-10\)"', mame, re.M)
            or 'Nintendo World Cup' not in cabinet
            or 'Nintendo World Cup, 1990' not in texts['arcadeFlyerArchive']
            or 'Nintendo of America, Inc.' not in texts['arcadeFlyerArchive']):
        return None
    return {'platforms': DEVICES, 'title': TITLE, 'originalTitle': LOCALIZED, 'originalReleaseDate': INITIAL_RELEASE,
            'nonConsoleLaunches': {platform: value[1] for platform, value in RELATED.items()}}


def related_releases():
    return [{'name': title, 'platforms': [platform], 'releaseDate': release, 'released': True,
             'playableCoreGame': True, 'sourceUrl': source, 'basis': basis}
            for platform, (title, release, source, basis) in RELATED.items()]


def exact_original(game, article, box):
    return (game['id'] == GAME_ID and game['name'] == TITLE and game['year'] == 1990
            and game['platforms'] == DEVICES and box['title'] == TITLE and box['platforms'] == PLATFORM_FIELD
            and box['released'] == RELEASE_FIELD and article['title'] == TITLE
            and article['qualityProductSelection'] == 'exact-product-title')


def retained_hardware_valid(game, article, box, proof, root, digest):
    try:
        artifacts = proof['releaseSources']
        if (not exact_original(game, article, box) or proof['kind'] != HARDWARE_PROOF
                or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or proof['platforms'] != DEVICES or proof['basis'] != HARDWARE_BASIS
                or proof['sourceUrl'] != SOURCES['originalAndNec'][0]
                or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['platformFieldSha256'] != digest(PLATFORM_FIELD)
                or proof['releaseFieldSha256'] != digest(RELEASE_FIELD)):
            return False
        claim = proof_claim(artifacts, root)
        return bool(claim) and claim == proof['releaseClaim']
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return False


def verify_release(game, quality, entry, root):
    from console_coverage import classify_game
    from console_metadata_quality import DEFAULT_CACHES, source_record

    article, box, errors = source_record(game, DEFAULT_CACHES)
    identity = quality['sourceIdentity']
    if (errors or not article or not box or not exact_original(game, article, box)
            or article['lastRevisionId'] != identity['sourceRevision']
            or article['sourceUrl'] != identity['sourceUrl']
            or article['revisionWikitextSha256'] != identity['revisionWikitextSha256']
            or entry['platformFieldSha256'] != sha(PLATFORM_FIELD) or entry['releaseFieldSha256'] != sha(RELEASE_FIELD)
            or entry['releaseDate'] != PC_RELEASE):
        return False
    exclusion = game['consoleExclusivityReview']
    claim = proof_claim(entry['releaseSources'], root)
    return (bool(claim) and claim == entry['releaseClaim']
            and classify_game(game)['status'] == 'reviewed-non-console-exclusive'
            and exclusion['status'] == 'not-console-exclusive' and exclusion['reason'] == RELEASE_BASIS
            and exclusion['relatedReleases'] == related_releases())
