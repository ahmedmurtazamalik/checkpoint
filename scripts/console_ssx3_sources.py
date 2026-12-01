"""Replay original and handheld SSX 3 product and development evidence."""
from console_manual_ocr import extract_manual_ocr
from console_reclassified_profiles import archived_text, sha
from console_zelda_original_release import verified_bytes


GAME_ID = 'wikidata-Q3460038'
KIND = 'archived-ssx3-original-development-credits-v1'
PLATFORMS = ['GameCube', 'PlayStation 2', 'Xbox', 'Game Boy Advance', 'Gizmondo']
DEVELOPERS = ['EA Canada', 'Visual Impact', 'Exient Entertainment']
GBA_MANUAL = 'https://www.videogamemanual.com/gba/SSX%203%20%28USA%29.pdf'
PS2_MANUAL = 'https://www.videogamemanual.com/PS2/SSX%203%20%28USA%29.pdf'
EA_RELEASE = 'https://www.nintendoworldreport.com/pr/9067/ssx-3-now-available'
GIZMONDO_RELEASE = 'https://www.gamespot.com/articles/gizmondo-launched/1100-6136390/'
GIZMONDO_PLAY = 'https://www.gamespot.com/articles/ssx-e3-2005-hands-on-report/1100-6126548/'
GIZMONDO_PHYSICAL = 'https://collected.games/catalog/games/ssx-3-3/'


def manual_hardware_quote(quote, platform, title, url, visually_reviewed):
    # The booklet prints a trademark glyph after "Game Boy". The pinned OCR
    # reads that glyph as a curly quote.
    return (visually_reviewed and title == 'SSX 3' and url == GBA_MANUAL and platform == 'Game Boy Advance'
            and quote == 'your Nintendo Game Boy” Advance.')


def developer_scope(game, article, field, raw, values, maintained, root):
    if (game.get('id') != GAME_ID or game.get('name') != 'SSX 3' or game.get('year') != 2003
            or game.get('platforms') != PLATFORMS or field != 'developer'
            or raw != '[[EA Canada]]' or values != ['EA Canada'] or not maintained
            or maintained.get('value') != ', '.join(DEVELOPERS)):
        return None
    try:
        proof, = (item for item in maintained['evidence'] if item.get('kind') == KIND)
        if (proof['field'] != field or proof['metadataOnly'] is not True or proof['sourceUrl'] != EA_RELEASE
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['fieldSha256'] != sha(raw) or proof['sourceValues'] != values
                or proof['companies'] != DEVELOPERS or not proof['basis']):
            return None
        original = archived_text(proof['eaRelease'], EA_RELEASE, root)
        gba = verified_bytes(proof['gbaManual'], GBA_MANUAL, '.pdf', root)
        pages = extract_manual_ocr(gba, [6, 9, 10, 13, 22])['pages']
        physical = archived_text(proof['gizmondoPhysical'], GIZMONDO_PHYSICAL, root)
        sold = archived_text(proof['gizmondoRelease'], GIZMONDO_RELEASE, root)
        if ('which was developed by EA Canada' in original and 'Nintendo GameCube(TM)' in original
                and 'Insert the SSX 3 Game Pak into the slot' in pages[5]
                and 'VISUAL IMPACT PRODUCTIONS\nLEAD PROGRAMMER: CLAUDE VERSTRAETEN' in pages[21]
                and 'Gizmondo port of SSX 3 (2003, GCN, PS2, Xbox)' in physical
                and 'Exient Entertainment\nPublisher\nGizmondo Games\nPlatforms\nGizmondo\nPhysical' in physical
                and 'October 22 launch of the Gizmondo handheld' in sold
                and 'available for the American Gizmondo, though six of those (SSX 3' in sold
                and 'were sold out on the site' in sold):
            return DEVELOPERS, [proof]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    return None
