"""Separate the exact Chaos Tower PSP release from the Dreamcast precursor."""

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q3702771'
TITLE = 'Darkstalkers Chronicle: The Chaos Tower'
METHOD = 'darkstalkers-chronicle-psp-tower-scope-v1'
PLATFORMS = ['PSP']
SOURCE_PLATFORMS = ['Dreamcast', 'PSP']
YEAR = 2004
SOURCE_YEAR = 2000
RAW_HARDWARE = '[[Dreamcast]]<br/>[[PlayStation Portable]]'
RAW_RELEASE = ("'''Dreamcast'''<br>{{vgrelease|JP|August 10, 2000}}\n"
               "'''PlayStation Portable'''<br>{{vgrelease|JP|December 12, 2004|NA|March 17, 2005|PAL|September 1, 2005}}")
URLS = {
    'dreamcastCatalog': 'https://web.archive.org/web/20090310183307id_/http://sega.jp/dc/000811',
    'capcomPspRelease': 'https://web.archive.org/web/20051225015049id_/http://www.capcom.co.jp/vampire_cct/',
    'sonyPspStore': ('https://web.archive.org/web/20190921105148id_/'
                     'https://www.playstation.com/en-us/games/darkstalkers-chronicle-the-chaos-tower-psp/'),
    'announcedLaunch': 'https://game.watch.impress.co.jp/docs/20041125/vpc.htm',
    'releasedPspReview': 'https://game.watch.impress.co.jp/docs/20041211/p_vpc.htm',
    'vitaCompatibility': 'https://blog.playstation.com/2013/08/19/star-wars-pinball-free-on-ps-plus-this-week/',
}
ORIGINAL_SOURCES = [
    {'sourceUrl': URLS['capcomPspRelease'], 'platforms': PLATFORMS,
     'basis': 'Capcom’s own Japanese product site explicitly identifies the released Chaos Tower PSP game.'},
    {'sourceUrl': URLS['sonyPspStore'], 'platforms': PLATFORMS,
     'basis': 'Sony’s exact released product card lists the PSP gameplay and download.'},
    {'sourceUrl': URLS['announcedLaunch'], 'platforms': PLATFORMS,
     'basis': 'The contemporaneous Capcom announcement documents December 12, 2004 and the new Tower mode.'},
]
EXCLUDED = {'name': 'Vampire Chronicle for Matching Service', 'platforms': ['Dreamcast'],
            'relationship': 'separate-predecessor', 'sourceUrl': URLS['dreamcastCatalog'],
            'basis': 'Sega’s official Dreamcast card dates the separately titled GD-ROM and identifies its real-time network matchmaking.'}
SOURCE_HOLDS = ['selected-source-console-hardware-missing-from-record', 'selected-source-initial-release-year-mismatch']


def release_claim(texts):
    dreamcast, capcom, sony, announcement, review, compatibility = (texts[role] for role in URLS)
    if not all((
            'VAMPIRE CHRONICLE for Matching Service\n眠れない夜がくる。\nCAPCOM\n2000年8月10日発売' in dreamcast,
            'マッチングサービスシステムにより、リアルタイム通信対戦が可能。' in dreamcast,
            '型番\nT-1235M' in dreamcast,
            '“PSP”用ソフト\nジャンル：対戦格闘 好評発売中！' in capcom,
            sony.startswith(TITLE + '\nBuy Download\nRelease Date:\nOut Now\nGenre:\nAction\nPublisher:\nCapcom\n'),
            'gameplay modes, such as arcade, training, tower, and network. Use the wireless network capabilities of the PSP®' in sony,
            'カプコン、PSP「ヴァンパイア クロニクル ザ カオスタワー」' in announcement,
            '発売日：2004年12月12日' in announcement,
            '完全オリジナルモードとなる「TOWER」モード' in announcement,
            '「ヴァンパイア クロニクル ザ カオス タワー」\nメーカー：カプコン\n12月12日 発売' in review,
            'キャラクタ3人でチームを編成して複数のルートを選択しながら塔を攻略していくPSP版だけのオリジナルモード「タワー」' in review,
            '\n' + TITLE + ' (PSP, Compatible on PS Vita)\n' in compatibility,
    )):
        return None
    return {'namedProduct': {'name': TITLE, 'releaseDate': '2004-12-12', 'platform': 'PSP',
                             'distinctProgression': 'Select three fighters and advance through the branching Tower'},
            'precursor': {'name': EXCLUDED['name'], 'releaseDate': '2000-08-10', 'platform': 'Dreamcast', 'productCode': 'T-1235M'},
            'compatibility': {'platform': 'PS Vita', 'sourcePlatform': 'PSP'}}


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    try:
        original = game['consoleMetadataReview']['originalFields']
        if (game['id'] != GAME_ID or game['name'] != TITLE or article['title'] != TITLE or box['title'] != TITLE
                or game['year'] != YEAR or game['platforms'] != PLATFORMS or original['platforms'] != SOURCE_PLATFORMS
                or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE
                or hardware['sourceConsolePlatforms'] != SOURCE_PLATFORMS or hardware['sourceNonConsolePlatforms']
                or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms')
                or hardware['sourceInitialReleaseYear'] != SOURCE_YEAR or maintained['value'] != PLATFORMS):
            return None
        proof, = [item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD]
        artifacts = proof['primaryArtifacts']
        if (proof['kind'] != 'original-product-scope-review' or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or not proof['basis'] or proof['sourceUrl'] != article['sourceUrl'] or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['platformFieldSha256'] != digest(RAW_HARDWARE)
                or proof['releaseFieldSha256'] != digest(RAW_RELEASE) or proof['platforms'] != PLATFORMS
                or proof['originalSources'] != ORIGINAL_SOURCES or proof['excludedReleases'] != [EXCLUDED]
                or set(artifacts) != set(URLS) or any(item['format'] != 'html' for item in artifacts.values())):
            return None
        claim = release_claim({role: archived_text(artifacts[role], url, root) for role, url in URLS.items()})
        if claim and claim == proof['releaseClaim']:
            return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['Dreamcast'],
                    'metadataOnlyIdentitySources': [],
                    'definition': 'The independently titled and released PSP Chaos Tower game has its own progression and first release date.'}
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return None
    return None
