"""Verify the original Kirby's Adventure and its specifically released editions."""
from datetime import datetime, timezone
import re


GAME_ID = 'wikidata-Q1154059'
TITLE = "Kirby's Adventure"
KIND = 'archived-original-kirby-adventure-release-scope'
ORIGINAL_HARDWARE = ['Game Boy Advance', 'NES']
PLATFORMS = ['NES', 'Nintendo 3DS', 'Wii', 'Wii U', 'NES Classic Edition', 'Nintendo Switch']
RAW_HARDWARE = '[[Nintendo Entertainment System|NES]], [[Nintendo 3DS]]'
RAW_RELEASE = ("'''NES'''{{vgrelease|JP|March 23, 1993|NA|May 1993|PAL|September 12, 1993}}"
               "'''Nintendo 3DS'''<br />{{Video game release|NA/PAL|November 17, 2011|JP|April 25, 2012}}")
REMAKE = 'Kirby: Nightmare in Dream Land'
EXCLUDED = {'name': REMAKE, 'platforms': ['Game Boy Advance'], 'relationship': 'separate-remake'}
SOURCES = {
    'originalDeveloper': 'https://www.hallab.co.jp/eng/works/detail/002740/',
    'remakeDeveloper': 'https://www.hallab.co.jp/eng/works/detail/002722/',
    'originalVirtualConsole': 'https://www.nintendo.com/en-gb/Games/NES/Kirby-s-Adventure-277754.html',
    'original3ds': 'https://www.nintendo.com/en-gb/Games/Nintendo-3DS-download-software/3D-Classics-Kirby-s-Adventure-275141.html',
    'remakePublisher': 'https://www.nintendo.com/en-gb/Games/Game-Boy-Advance/Kirby-Nightmare-in-Dream-Land-266903.html',
    'originalMiniConsole': 'https://www.nintendo.co.jp/corporate/release/2016/160930.html',
    'originalSwitchRoster': ('https://www.nintendo.com/en-gb/Games/Nintendo-Switch-download-software/'
                            'Nintendo-Entertainment-System-Nintendo-Classics-1434614.html?nsuid=70010000013627'),
}
REMAKE_MANUAL = ('https://www.nintendo.com/eu/media/downloads/games_8/emanuals/game_boy_advance_8/'
                 'Manual_GameBoyAdvance_KirbyNightmareInDreamLand_EN_DE_FR_ES_IT.pdf')


def release_claim(texts):
    original, remake, virtual, three_ds, remake_card, mini, switch = (texts[role] for role in SOURCES)
    if not all((
        "星のカービィ 夢の泉の物語／Kirby's Adventure" in original.splitlines(),
        'Japanese Release Date\n1993-03-23\nConsole\nNintendo Entertainment System\nPublisher\nNintendo Co., Ltd.' in original,
        '星のカービィ 夢の泉デラックス／Kirby: Nightmare in Dream Land' in remake.splitlines(),
        'Japanese Release Date\n2002-10-25\nConsole\nGame Boy Advance\nPublisher\nNintendo Co., Ltd.' in remake,
        TITLE + '\nSystem: Nintendo Entertainment System, Wii, Wii U Release date: 16/02/2007' in virtual,
        'Wii U (European version)\nRelease date\n18/04/2013' in virtual,
        'comes built-in with Nintendo Classic Mini: Nintendo Entertainment System' in virtual,
        "3D Classics Kirby's Adventure\nSystem: Nintendo 3DS Release date: 17/11/2011" in three_ds,
        "Originally on NES, Kirby's Adventure introduced Kirby's copy ability" in three_ds,
        'Kirby must reassemble the pieces of the Star Rod' in three_ds and 'Players\n1\nPublisher\nNintendo' in three_ds,
        REMAKE + '\nSystem: Game Boy Advance, Wii U Release date: 26/09/2003' in remake_card,
        "as Kirby's Adventure on the NES, but the graphics have been given a complete overhaul" in remake_card,
        "the frantic Bomb Rally or the super-fast Kirby's Air Grind" in remake_card,
        'Multi-Pak Link and Single Pak Link, are not available in the Wii U Virtual Console version' in remake_card,
        '星のカービィ 夢の泉の物語\n1993/3/23\n任天堂' in mini,
        'ニンテンドークラシックミニ ファミリーコンピュータ' in mini and '2016年11月10日' in mini,
        TITLE in switch.splitlines(),
        'Nintendo Entertainment System – Nintendo Classics' in switch.splitlines(),
        'System: Nintendo Switch Release date:' in switch and 'Enjoy access to a growing library of classic NES games' in switch,
    )):
        return None
    return {'originalInitialRelease': '1993-03-23', '3dsRelease': '2011-11-17', 'wiiRelease': '2007-02-16',
            'wiiURelease': '2013-04-18', 'miniConsoleRelease': '2016-11-10', 'switchIncludedOriginal': TITLE,
            'separateRemakeRelease': '2002-10-25', 'separateRemake': EXCLUDED}


def remake_manual_valid(artifact, root):
    from console_manual_ocr import extract_manual_ocr
    from console_reclassified_profiles import ARCHIVE, sha
    raw_hash = artifact['rawSha256']
    relative = ARCHIVE / (sha(REMAKE_MANUAL)[:24] + '-' + raw_hash[:12] + '.pdf')
    path = (root / relative).resolve()
    if (artifact['url'] != REMAKE_MANUAL or artifact['format'] != 'original-pdf-ocr' or artifact['path'] != relative.as_posix()
            or datetime.fromisoformat(artifact['acquiredAt']).date() > datetime.now(timezone.utc).date()
            or not path.is_relative_to((root / ARCHIVE).resolve())):
        return False
    raw = path.read_bytes()
    review = extract_manual_ocr(raw, [1, 12])
    text = review['pages'][11]
    return (sha(raw) == raw_hash and sha(text) == artifact['reviewedPageTextSha256'] and artifact['ocr'] == review['ocr']
            and 'Two to four players can play' in text and 'or any of the SUB-GAMES together' in text
            and 'Special Rules for Multiplayer' in text and re.search(r'run into a difficult stage or a boss', text)
            and 'START GAME or SUB-GAMES' in text)


def retained_hardware_valid(game, article, box, proof, root, digest):
    from console_reclassified_profiles import archived_text
    try:
        artifacts = proof['releaseSources']
        if (game.get('id') != GAME_ID or game.get('name') != article.get('title') or game.get('name') != TITLE
                or game.get('year') != 1993 or game.get('platforms') != PLATFORMS
                or (game.get('consoleMetadataReview') or {}).get('originalFields', {}).get('platforms') != ORIGINAL_HARDWARE
                or box.get('title') != TITLE or box.get('platforms') != RAW_HARDWARE or box.get('released') != RAW_RELEASE
                or proof.get('kind') != KIND or proof.get('field') != 'platforms' or proof.get('metadataOnly') is not True
                or proof.get('sourceUrl') != SOURCES['originalVirtualConsole'] or proof.get('platforms') != PLATFORMS
                or proof.get('sourceRevision') != article.get('lastRevisionId') or proof.get('sourceSha256') != article.get('revisionWikitextSha256')
                or proof.get('platformFieldSha256') != digest(RAW_HARDWARE) or proof.get('releaseFieldSha256') != digest(RAW_RELEASE)
                or set(artifacts) != set(SOURCES) or any(item['format'] != 'html' for item in artifacts.values())):
            return False
        claims = release_claim({role: archived_text(artifacts[role], url, root) for role, url in SOURCES.items()})
        return (bool(claims) and claims == proof.get('releaseClaim')
                and remake_manual_valid(proof['excludedRemakeInstructionBooklet'], root))
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return False
