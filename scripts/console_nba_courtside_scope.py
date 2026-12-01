"""Replay Nintendo's separate Nintendo 64 and Game Boy Color basketball releases."""

from console_manual_ocr import extract_manual_ocr
from console_reclassified_profiles import archived_text, sha
from console_zelda_original_release import verified_bytes


GAME_ID = 'wikidata-Q2389716'
TITLE = 'NBA Courtside 2: Featuring Kobe Bryant'
SOURCE_TITLE = 'NBA Courtside 2 Featuring Kobe Bryant'
METHOD = 'nintendo-courtside-and-nba-3-on-3-original-cartridges'
PLATFORMS = ['Nintendo 64']
RAW_PLATFORMS = ['Nintendo 64', 'Game Boy Color']
RAW_HARDWARE = '[[Nintendo 64]], [[Game Boy Color]]'
RAW_RELEASE = ("'''Nintendo 64'''<br />{{vgrelease|NA|November 8, 1999}}"
               "'''Game Boy Color'''<br />{{vgrelease|NA|December 7, 1999}}")
N64_MANUAL = ('https://www.emulation64.net/pdf/N64%20-%20NBA%20Courtside%202%20-%20Featuring%20'
              'Kobe%20Bryant%20%28Anglais%29.pdf')
COLOR_MANUAL = ('https://www.thegameisafootarcade.com/wp-content/uploads/2017/05/'
                'NBA-3-on-3-Featuring-Kobe-Bryant-Game-Manual.pdf')
PRESS_DISC = 'https://library.gamehistory.org/repositories/2/archival_objects/21316'
MANUALS = {
    'n64': (N64_MANUAL, '543f0cb86d6252acac09e8309abd32d1d00721b1bf4a7096d022c8e14a2b6899', [1, 4, 6]),
    'gameBoyColor': (COLOR_MANUAL, '1a4e36359f2ec44a9a076a942a545a1152e8f4d534ef0c590f4f0406d015cf1a', [1, 3, 7]),
}
BASIS = (
    'Nintendo’s 1999 press disc identifies NBA Courtside 2 and NBA 3 on 3 as separately named releases. Their exact '
    'original booklets show different products. Nintendo 64 NBA Courtside 2 uses the Nintendo 64 controller with '
    'separate pass, shoot and defensive controls and supports up to four controllers. The Game Boy Color companion '
    'has its own cartridge, three-on-three rules and two-system Link Cable modes.'
)
ORIGINAL_SOURCES = [
    {'sourceUrl': N64_MANUAL, 'platforms': PLATFORMS,
     'basis': 'The Nintendo 64 instruction booklet identifies its own game, Nintendo 64 controls and up to four players.'},
    {'sourceUrl': PRESS_DISC, 'platforms': PLATFORMS,
     'basis': 'Nintendo submitted NBA Courtside 2 and NBA 3 on 3 as separate titles on September 1999 press disc.'},
]
EXCLUDED = {'name': 'NBA 3 on 3 Featuring Kobe Bryant', 'platforms': ['Game Boy Color'],
            'relationship': 'separate-adaptation', 'sourceUrl': COLOR_MANUAL,
            'basis': 'Nintendo’s distinct NBA 3 on 3 cartridge uses three-on-three basketball and linked two-player pickup games.'}


def manual_text(artifact, role, root):
    url, fingerprint, pages = MANUALS[role]
    if artifact['rawSha256'] != fingerprint or artifact['format'] != 'pdf-ocr-v1':
        raise ValueError('The original Nintendo instruction booklet fingerprint differs')
    proof = extract_manual_ocr(verified_bytes(artifact, url, '.pdf', root), pages)
    if proof['ocr'] != artifact['ocr'] or sha(proof['text']) != artifact['textSha256']:
        raise ValueError('The reviewed Nintendo booklet pages differ')
    return ' '.join(proof['text'].split())


def release_claim(artifacts, root):
    if set(artifacts) != {*MANUALS, 'pressDisc'} or artifacts['pressDisc']['format'] != 'html':
        return None
    n64 = manual_text(artifacts['n64'], 'n64', root)
    gbc = manual_text(artifacts['gameBoyColor'], 'gameBoyColor', root)
    disc = archived_text(artifacts['pressDisc'], PRESS_DISC, root)
    if (not all(token in disc.splitlines() for token in (
            'CD 294, Nintendo Image CD, September 1999', 'Identifier: GAMEPRO-CDS.294',
            'NBA 3 on 3 featuring Kobe Bryant', SOURCE_TITLE, 'Nintendo of America Inc'))
            or not all(token in n64 for token in ('NBA Courtside 2', 'Nintendo 64 Controller', 'OFFENSE CONTROLS'))
            or not all(token in gbc for token in ('ACVE-USA',
                'Correctly insert the NBA 3 On 3: Featuring Kobe Bryant Game Pak into your Game Boy Color system.',
                'Choose Two Player to play a 3.0n 3 pickup game against a friend'))):
        return None
    return {'original': {'name': TITLE, 'hardware': 'Nintendo 64', 'productCode': 'NUS-NCKE-USA'},
            'companion': {'name': EXCLUDED['name'], 'hardware': 'Game Boy Color', 'productCode': 'ACVE-USA',
                          'scope': 'Different named game with three-on-three pickup and cable-linked play'}}


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 1999 or game['platforms'] != PLATFORMS
                or game['consoleMetadataReview']['originalFields']['platforms'] != RAW_PLATFORMS
                or article['title'] != SOURCE_TITLE
                or box['title'] != SOURCE_TITLE or box['caption'] != 'Cover art of the Nintendo 64 version'
                or box['image'] != 'nbacourtside2.jpg' or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE
                or hardware['sourceConsolePlatforms'] != RAW_PLATFORMS or hardware['sourceNonConsolePlatforms']
                or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms') or maintained['value'] != PLATFORMS):
            return None
        proof, = (item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD)
        if (proof['kind'] != 'original-product-scope-review' or proof['field'] != 'platforms'
                or proof['metadataOnly'] is not True or proof['basis'] != BASIS or proof['platforms'] != PLATFORMS
                or proof['sourceUrl'] != article['sourceUrl'] or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['platformFieldSha256'] != digest(RAW_HARDWARE) or proof['releaseFieldSha256'] != digest(RAW_RELEASE)
                or proof['originalSources'] != ORIGINAL_SOURCES or proof['excludedReleases'] != [EXCLUDED]):
            return None
        claims = release_claim(proof['primaryArtifacts'], root)
        if claims and claims == proof['releaseClaim']:
            return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': EXCLUDED['platforms'],
                    'metadataOnlyIdentitySources': [],
                    'definition': 'Nintendo’s original instruction booklets and press disc distinguish the named N64 and handheld games.'}
    except (KeyError, AttributeError, TypeError, ValueError, OSError):
        return None

