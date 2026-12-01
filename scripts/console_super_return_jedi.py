"""Replay the linked, graphically titled Super Return of the Jedi handheld manuals."""

from console_reclassified_profiles import archived_text, sha
from console_zelda_original_release import verified_bytes


GAME_ID = 'wikidata-Q54335'
TITLE = 'Super Star Wars: Return of the Jedi'
GAME_BOY_INDEX = 'https://www.retrogames.cz/download_GameBoy_manual.php?id=1155'
GAME_GEAR_INDEX = 'https://rwemulator.com/games/gg-super-return-of-the-jedi-us'
PAL_ORIGINAL = 'https://ogdb.eu/index.php?gameid=3773&section=game'
PAL_REISSUE = 'https://ogdb.eu/index.php?gameid=16376&section=game'
PAL_PACKAGE = 'https://i.ebayimg.com/images/g/Cy4AAeSw3P1qwghB/s-l500.webp'
PAL_PACKAGE_SHA = 'fa16650b78e2fdfe3879eea4bc8e052cec152ce245bd741c460af156ee97add2'
PUBLISHER_KIND = 'archived-super-return-jedi-original-and-reissue-publishers'
RAW_PUBLISHER = ('[[JVC Kenwood Victor Entertainment|JVC Musical Industries]] <small>(SNES)</small><br>'
                 '[[JVC Kenwood Victor Entertainment|Victor Entertainment]] <small>(Super Famicom)</small><br>'
                 '[[THQ]]{{efn|Released under the Black Pearl Software brand name on Game Boy and Game Gear}}'
                 '<small>(GB/GG/NA SNES Re-release)</small><br>LucasArts <small>(Virtual Console)</small>')
PUBLISHERS = ['JVC Musical Industries (SNES)', 'Victor Entertainment (Super Famicom)',
              'THQ (GB/GG and SNES reissues)', 'LucasArts (Virtual Console)']
PUBLISHER_PROOF_QUOTE = 'Zu erkennen am THQ-Logo anstelle von JVC'
PUBLISHER_BASIS = ('The original PAL printing SNSP-ARJP-EUR names JVC Musical Industries Europe. '
                   'The later PAL printing SNSP-ARJP-EUR-1 displays THQ on both the original box and cartridge. '
                   'THQ therefore applies to the retained handheld games and the Super Nintendo reissues, including Europe.')
MANUALS = {
    'Game Boy': (
        'https://www.retrogames.cz/manualy/GameBoy/Super_Star_Wars-Return_of_the_Jedi_-_GameBoy_-_Manual.pdf',
        'e5f37c9e8fc867825c30d5b9241d7c68f2a0703742d866d07d6d8313b3d7f71b', GAME_BOY_INDEX,
        'Download: Super Star Wars: Return of the Jedi (Game Boy) - manual',
        b'href="manualy/GameBoy/Super_Star_Wars-Return_of_the_Jedi_-_GameBoy_-_Manual.pdf"',
        'Star Wars: Return of the Jedi', 2, 'USING THE SUPER GAME BOY ADAPTER', 12,
    ),
    'Game Gear': (
        'https://segaretro.org/images/b/b4/Super_Star_Wars_Return_of_the_Jedi_GG_US_Manual.pdf',
        'ceb2e951505dc1f872af57e38e8dc5851bc80fe52a1715de68a6be8e6431b3df', GAME_GEAR_INDEX,
        'Play Super Return of the Jedi Online — Game Gear Emulator',
        b'href="https://segaretro.org/images/b/b4/Super_Star_Wars_Return_of_the_Jedi_GG_US_Manual.pdf"',
        'Return of the\nJedi', 4, 'Jedi Cartridge into the Game Gear and turn the Power Switch', 4,
    ),
}


def manual_catalog_identity(game, record, pdf, root, extract_html):
    """Bind each licensed handheld cartridge booklet to its exact public download."""
    identity = record['identity']
    witness = identity['catalogManualIdentity']
    platforms = identity.get('platforms', [])
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 1994
            or not {'SNES', 'Game Boy', 'Game Gear'}.issubset(game.get('platforms', []))
            or len(platforms) != 1 or platforms[0] not in MANUALS):
        return False
    url, digest, index_url, index_title, link, title, title_page, hardware, hardware_page = MANUALS[platforms[0]]
    pages = pdf.get('pages', [])
    if (record.get('sourceUrl') != url or record.get('finalUrl') != url or record.get('rawSha256') != digest
            or record.get('kind') != 'official-manual' or record.get('origin') != 'manual-source-review'
            or record.get('extractionVersion') != 'pdf-ocr-v1' or identity.get('canonicalTitle') != TITLE
            or identity.get('titleQuote') != title or identity.get('titlePageNumber') != title_page
            or identity.get('platformQuote') != hardware or len(pages) < max(title_page, hardware_page)
            or title not in pages[title_page - 1] or hardware not in pages[hardware_page - 1]
            or witness.get('method') != 'archived-super-return-jedi-handheld-manual-link-v1'
            or witness.get('format') != 'html' or witness.get('acquiredAt') != record.get('fetchedAt')):
        return False
    text = archived_text(witness, index_url, root)
    raw = (root / witness['path']).read_bytes()
    index = extract_html(raw)
    return index['text'] == text and index['title'] == index_title and link in raw


def publisher_scope(game, article, box, maintained, root):
    """Keep the original JVC release and exact THQ regional reissue separate."""
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 1994
                or 'SNES' not in game['platforms'] or article['title'] != TITLE or box['title'] != TITLE
                or box['publisher'] != RAW_PUBLISHER or maintained['value'] != game['publisher']
                or game['publisher'] != ', '.join(PUBLISHERS)):
            return None
        proof, = (item for item in maintained['evidence'] if item['kind'] == PUBLISHER_KIND)
        original, reissue, package = (proof['releaseDocuments'][role] for role in ('original', 'reissue', 'package'))
        original_text = archived_text(original, PAL_ORIGINAL, root)
        reissue_text = archived_text(reissue, PAL_REISSUE, root)
        package_bytes = verified_bytes(package, PAL_PACKAGE, '.webp', root)
        if (proof['field'] != 'publisher' or proof['metadataOnly'] is not True or proof['sourceUrl'] != PAL_REISSUE
                or proof['sourceSha256'] != reissue['rawSha256'] or proof['fieldSha256'] != sha(RAW_PUBLISHER)
                or proof['selectedSourceUrl'] != article['sourceUrl'] or proof['selectedSourceRevision'] != article['lastRevisionId']
                or proof['selectedSourceSha256'] != article['revisionWikitextSha256']
                or proof['companies'] != PUBLISHERS or proof['basis'] != PUBLISHER_BASIS
                or proof['excerpt'] != PUBLISHER_PROOF_QUOTE
                or 'Publisher: JVC Musical Industries Europe, Ltd.' not in ' '.join(original_text.split())
                or 'SNSP-ARJP-EUR' not in original_text or 'SNSP-ARJP-EUR-1' not in reissue_text
                or 'Publisher: THQ International, Ltd.' not in ' '.join(reissue_text.split())
                or PUBLISHER_PROOF_QUOTE not in reissue_text or sha(package_bytes) != PAL_PACKAGE_SHA):
            return None
        return PUBLISHERS, [proof]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
