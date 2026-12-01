"""Archived release scope for the 1989 console campaign and its Project EGG edition."""
from datetime import date, datetime, timezone
import re


GAME_ID = 'wikidata-Q20874773'
TITLE = 'Double Dragon II: The Revenge'
RELATED_KIND = 'exact-released-windows-project-egg-reissue'
WINDOWS_PROOF = 'archived-exact-project-egg-release'
HARDWARE_PROOF = 'archived-double-dragon-ii-console-release-scope'
RELEASE_DATE = '2010-04-13'
RAW_HARDWARE = '[[Nintendo Entertainment System|NES]], [[PC Engine Super CD-ROM²]]'
RAW_RELEASE = "'''NES'''{{vgrelease|JP|December 22, 1989|NA|January 1990|PAL|1990}} '''Super CD-ROM²'''{{vgrelease|JP|March 12, 1993}}"
RAW_PLATFORMS = ['NES', 'PC Engine Super CD-ROM²']
PLATFORMS = RAW_PLATFORMS + ['Wii', 'Nintendo 3DS', 'Wii U', 'NES Classic Edition', 'Nintendo Switch', 'PlayStation 4', 'Xbox One']
WINDOWS_URLS = {
    'launch': 'https://d4e.co.jp/20100413/170',
    'launchBulletin': 'https://www.d4e.co.jp/info/media/20100413_d4e_newsrelease.pdf',
    'desktopClient': 'https://www.amusement-center.com/project/egg/introduction/launcher/spec.php',
    'catalog': 'https://www.amusement-center.com/project/egg/landing/year.php?y=1989',
}
CONSOLE_URLS = {
    'nintendoOriginal': 'https://www.nintendo.co.jp/corporate/release/2016/160930.html',
    'pcEngineComparison': 'https://www.pcengine.co.uk/HTML_Games/Double_Dragon_II.htm',
    'pcEngineReview': 'https://doubledragon.kontek.net/games/dd2/rdd2pce.html',
    'virtualConsole': 'https://www.nintendo.com/en-gb/Games/NES/Double-Dragon-II-The-Revenge-523877.html',
    'switchCollection': 'https://www.arcsystemworks.jp/dd_collection/',
    'playstationDownload': 'https://store.playstation.com/en-us/product/UP0036-CUSA16919_00-0000000000000000',
    'xboxDownload': 'https://www.xbox.com/en-US/games/store/double-dragon-the-revenge/9NJJC0WJ3RBT',
}
MAGAZINE_URL = 'https://archive.org/download/gekkan-pc-engine-issue-55-april-1993/page/n156.jpg'
MAGAZINE_SHA = '4a90e4718bfc737641b404e69508eb3daa3d75503e0d8e87d3914cc32d12a0a5'
JP_TITLE = 'ダブルドラゴンⅡ ザ・リベンジ'
PACKAGE_TITLE = 'DOUBLE DRAGON Ⅱ: The Revenge'
PROJECT_EGG_TITLE = 'ダブルドラゴン2 ザ・リベンジ'


def exact_game(game, article, box):
    return (game.get('id') == GAME_ID and game.get('name') == box.get('title') == TITLE
            and game.get('year') == 1989 and article.get('title') == TITLE + ' (NES video game)'
            and box.get('platforms') == RAW_HARDWARE and box.get('released') == RAW_RELEASE
            and box.get('series') == "''[[Double Dragon]]''")


def windows_distribution_valid(texts):
    launch, bulletin, launcher, catalog = (texts[role] for role in WINDOWS_URLS)
    bulletin = re.sub(r'\s+', '', bulletin)
    return all((
        '2010/04/13' in launch.splitlines(),
        f'家庭用ゲーム機向けタイトル『{PROJECT_EGG_TITLE}』など旧テクノスジャパンのタイトル3本の配信を開始しました。' in launch,
        'contcode=7&product_id=834' in launch,
        '2010年4月13日' in bulletin and '旧テクノスジャパンのタイトル3本の配信を開始しました。' in bulletin,
        PROJECT_EGG_TITLE.replace(' ', '') in bulletin and 'product_id=834' in bulletin,
        '過去の名作をWindows上に復刻し' in bulletin,
        'ランチャーおよびプロジェクトEGGのゲームコンテンツはデスクトップモード専用のアプリケーション' in launcher,
        'FC\n2010年3月から\nXP SP3\nVista\n7' in launcher,
        PROJECT_EGG_TITLE + '\n￥550\nCS1989\nアークシステムワークス（テクノスジャパン）' in catalog,
    ))


def console_releases_valid(texts):
    original, comparison, pc_engine, virtual, switch, sony, xbox = (texts[role] for role in CONSOLE_URLS)
    return all((
        JP_TITLE + '\n1989/12/22\nテクノスジャパン' in original,
        'ニンテンドークラシックミニ ファミリーコンピュータ' in original and '2016年11月10日' in original,
        'Gameplay is identical to the NES version, with some retouched hit detection and timing,' in comparison,
        'MAKER: NAXAT\nRELEASE DATE: 12 MARCH 1993' in comparison and 'FORMAT: SUPER CD-ROM' in comparison,
        TITLE + '\nConsole: PC Engine Super CD-ROM\nDeveloper: Naxat Soft\nPublisher: Naxat Soft' in pc_engine,
        'Release Date: March 12, 1993' in pc_engine and 'the same as the NES version' in pc_engine,
        '1P Play, 2P Play A and 2P Play B.' in pc_engine,
        TITLE + '\nSystem: Nintendo Entertainment System, Wii, Nintendo 3DS, Wii U Release date: 19/07/2012' in virtual,
        TITLE + ' on Wii U Virtual Console is the US version of the game.' in virtual,
        'Wii U (European version)\nRelease date\n21/08/2014' in virtual,
        'Nintendo 3DS (European version)\nRelease date\n22/05/2014' in virtual,
        f'『{PACKAGE_TITLE}』\n（英語版）' in switch,
        '2023年11月9日（木）' in switch and 'Nintendo Switch™（パッケージ版のみ）' in switch,
        PACKAGE_TITLE in sony.splitlines() and 'Platform:PS4Release:4/17/2020Publisher:Arc System Works Co., Ltd.' in sony,
        'Hyper uppercut' in sony and 'Toggle quality-up/original graphics' in sony,
        PACKAGE_TITLE in xbox.splitlines() and 'Developed by\nI.T.L., Inc.\nRelease date\n4/16/2020\nPlay with\nXBOX One' in xbox,
        'Hyper uppercut' in xbox and 'Quality-up version changes' in xbox,
    ))


def magazine_valid(artifact, root):
    from console_reclassified_profiles import ARCHIVE, sha
    expected = ARCHIVE / (sha(MAGAZINE_URL)[:24] + '-' + MAGAZINE_SHA[:12] + '.jpg')
    location = (root / expected).resolve()
    return (artifact.get('url') == MAGAZINE_URL and artifact.get('path') == expected.as_posix()
            and artifact.get('rawSha256') == MAGAZINE_SHA and artifact.get('format') == 'printed-review-page'
            and artifact.get('title') == '月刊PCエンジン 1993年4月号'
            and artifact.get('pageNumber') == 163 and artifact.get('quotes') == [
                'ダブルドラゴン2 ～THE REVENGE～', '3月12日発売／7800円', 'ナグザット']
            and date(1993, 4, 1) <= datetime.fromisoformat(artifact['acquiredAt']).date() <= datetime.now(timezone.utc).date()
            and location.is_relative_to((root / ARCHIVE).resolve()) and sha(location.read_bytes()) == MAGAZINE_SHA)


def retained_hardware_valid(game, article, box, proof, root, digest):
    from console_reclassified_profiles import archived_text
    try:
        artifacts = proof['releaseSources']
        return (exact_game(game, article, box) and game['platforms'] == PLATFORMS
                and proof.get('kind') == HARDWARE_PROOF and proof.get('field') == 'platforms'
                and proof.get('sourceUrl') == CONSOLE_URLS['nintendoOriginal']
                and proof.get('metadataOnly') is True and proof.get('platforms') == PLATFORMS
                and proof.get('selectedSourceUrl') == article['sourceUrl']
                and proof.get('sourceRevision') == article['lastRevisionId']
                and proof.get('sourceSha256') == article['revisionWikitextSha256']
                and proof.get('platformFieldSha256') == digest(RAW_HARDWARE)
                and proof.get('releaseFieldSha256') == digest(RAW_RELEASE)
                and set(artifacts) == {*CONSOLE_URLS, 'pcEnginePrintedReview'}
                and all(artifacts[role]['format'] == 'html' for role in CONSOLE_URLS)
                and magazine_valid(artifacts['pcEnginePrintedReview'], root)
                and console_releases_valid({role: archived_text(artifacts[role], url, root) for role, url in CONSOLE_URLS.items()}))
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return False


def verify_release(game, sidecar, entry, root):
    from console_reclassified_profiles import archived_text, sha
    from console_metadata_quality import DEFAULT_CACHES, source_record
    source, box, failures = source_record(game, DEFAULT_CACHES)
    identity = sidecar['sourceIdentity']
    artifacts = entry['releaseSources']
    if (failures or not source or not exact_game(game, source, box)
            or game['platforms'] != PLATFORMS or entry['releaseDate'] != RELEASE_DATE
            or source['sourceUrl'] != identity['sourceUrl'] or source['lastRevisionId'] != identity['sourceRevision']
            or source['revisionWikitextSha256'] != identity['revisionWikitextSha256']
            or entry['platformFieldSha256'] != sha(RAW_HARDWARE) or entry['releaseFieldSha256'] != sha(RAW_RELEASE)
            or set(artifacts) != set(WINDOWS_URLS)
            or any(artifact['format'] != ('pdf' if role == 'launchBulletin' else 'html')
                   or datetime.fromisoformat(artifact['acquiredAt']).date() < date.fromisoformat(RELEASE_DATE)
                   for role, artifact in artifacts.items())
            or not windows_distribution_valid({role: archived_text(artifacts[role], url, root) for role, url in WINDOWS_URLS.items()})):
        return False
    release, = game['consoleExclusivityReview']['relatedReleases']
    return (release['name'] == TITLE and release['platforms'] == ['Windows'] and release['releaseDate'] == RELEASE_DATE
            and release['sourceUrl'] == WINDOWS_URLS['launch'] and release['released'] is True and release['playableCoreGame'] is True)
