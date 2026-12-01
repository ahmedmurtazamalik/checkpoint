"""Original cartridge manuals and port-role evidence for Bartman."""

from console_reclassified_profiles import archived_text, sha


GAME_ID = 'wikidata-Q2008751'
TITLE = 'The Simpsons: Bartman Meets Radioactive Man'
PLATFORMS = ['NES', 'Game Gear']
MANUALS = {
    'NES': (
        'https://www.digitpress.com/library/manuals/nes/Simpsons%20-%20Bartman%20Meets%20Radioactive%20Man.pdf',
        '6bce0748ffbfceda89887874ae9a5f6aef142fcada37b345d9e320bfc9a1823e',
        'https://www.digitpress.com/library/manuals/nes/index.html',
        'DP Library - Manuals', b'HREF="Simpsons - Bartman Meets Radioactive Man.pdf"',
        'RADIOACTIVE MAN', 4, 'described in your NINTENDO ENTERTAINMENT SYSTEM?® manual.', 4,
    ),
    'Game Gear': (
        'https://segaretro.org/images/4/42/The_Simpsons_Bart_Meets_Radioactive_Man_GG_US_Manual.pdf',
        '9d902b8c868d4383a460ad622350ad6e84300ea6235309417801241f6fa7c1f6',
        'https://rwemulator.com/es/games/gg-simpsons-the-bartman-meets-radioactive-man-us',
        'Jugar a Simpsons, The - Bartman Meets Radioactive Man online — Emulador de Sega Game Gear',
        b'href="https://segaretro.org/images/4/42/The_Simpsons_Bart_Meets_Radioactive_Man_GG_US_Manual.pdf"',
        'BARTMAN MEETS RADIOACTIVE MAN', 3, 'FOR PLAY ON THE SEGA™ GAME GEAR SYSTEM', 1,
    ),
}
MESSAGE = ('https://tcrf.tiago.zip/wiki/'
           'The_Simpsons-3a_Bartman_Meets_Radioactive_Man_%28Game_Gear%29')
STUDIO = 'https://gdri.smspower.org/wiki/index.php/Teeny_Weeny_Games'
STAFF = 'https://gdri.smspower.org/wiki/index.php/User:Idrougge/Staff_GG'
KIND = 'archived-bartman-original-console-company-roles'
COMPANIES = {'developer': ['Imagineering (NES)', 'Teeny Weeny Games (Game Gear conversion)'],
             'publisher': ['Acclaim Entertainment (NES)', 'Flying Edge (Game Gear imprint)']}
RAW_FIELDS = {'developer': '[[Imagineering (company)|Imagineering]]{{efn|Game Gear version developed by [[Teeny Weeny Games]].}}',
              'publisher': '[[Acclaim Entertainment]]{{efn|Released under the [[Flying Edge]] brand name on the Game Gear.}}'}
EXCERPTS = {'developer': "but I'm converting Bart!",
            'publisher': 'MARKETED BY FLYING EDGE™, DISTRIBUTED BY ACCLAIM DISTRIBUTION, INC.'}
BASIS = ('The exact original NES and Game Gear manuals identify their respective publisher brands. '
         'The preserved Game Gear game message identifies Nick Pelling’s port, corroborated by the original credit '
         'transcription and Teeny Weeny’s games archive. Imagineering remains the original NES development studio.')


def exact_profile(game):
    return game.get('id') == GAME_ID and game.get('name') == TITLE and game.get('year') == 1992 and game.get('platforms') == PLATFORMS


def manual_catalog_identity(game, record, pdf, root, extract_html):
    identity = record['identity']
    witness = identity['catalogManualIdentity']
    hardware = identity.get('platforms', [])
    if not exact_profile(game) or len(hardware) != 1 or hardware[0] not in MANUALS:
        return False
    url, digest, index_url, title, link, product, title_page, device, device_page = MANUALS[hardware[0]]
    pages = pdf.get('pages', [])
    if (record.get('sourceUrl') != url or record.get('finalUrl') != url or record.get('rawSha256') != digest
            or record.get('kind') != 'official-manual' or record.get('origin') != 'manual-source-review'
            or record.get('extractionVersion') != 'pdf-ocr-v1' or len(pages) < 4
            or identity.get('canonicalTitle') != TITLE or identity.get('titleQuote') != product
            or identity.get('platformQuote') != device or identity.get('titlePageNumber') != title_page
            or product not in pages[title_page - 1] or device not in pages[device_page - 1]
            or witness.get('method') != 'archived-bartman-exact-cartridge-manual-v1'
            or witness.get('format') != 'html' or witness.get('acquiredAt') != record.get('fetchedAt')):
        return False
    text = archived_text(witness, index_url, root)
    raw = (root / witness['path']).read_bytes()
    index = extract_html(raw)
    return index['text'] == text and index['title'] == title and link in raw


def field_scope(game, article, box, field, maintained, sources, root):
    try:
        if (not exact_profile(game) or field not in COMPANIES or article['title'] != TITLE
                or box[field] != RAW_FIELDS[field] or game[field] != ', '.join(COMPANIES[field])
                or maintained['value'] != game[field]):
            return None
        proof, = (entry for entry in maintained['evidence'] if entry['kind'] == KIND and entry['field'] == field)
        evidence = proof['releaseDocuments']
        message = archived_text(evidence['message'], MESSAGE, root)
        studio = archived_text(evidence['studio'], STUDIO, root)
        staff = archived_text(evidence['staff'], STAFF, root)
        gear, = (entry for entry in sources if entry['url'] == MANUALS['Game Gear'][0]
                 and entry['kind'] == 'supplemental-official-manual' and entry['platformScope'] == ['Game Gear'])
        if (proof['metadataOnly'] is not True or proof['basis'] != BASIS or proof['excerpt'] != EXCERPTS[field]
                or proof['companies'] != COMPANIES[field] or proof['fieldSha256'] != sha(RAW_FIELDS[field])
                or proof['selectedSourceUrl'] != article['sourceUrl'] or proof['selectedSourceRevision'] != article['lastRevisionId']
                or proof['selectedSourceSha256'] != article['revisionWikitextSha256']
                or proof['sourceUrl'] != (MESSAGE if field == 'developer' else MANUALS['Game Gear'][0])
                or proof['sourceSha256'] != (evidence['message']['rawSha256'] if field == 'developer' else gear['sourceSha256'])
                or '# ' + TITLE + ' (Game Gear)' not in message or EXCERPTS['developer'] not in message
                or 'programmer Nick Pelling' not in message or '\nDeveloper\nTeeny Weeny Games\n' not in message
                or TITLE + ' (US Publisher: Flying Edge)' not in studio
                or 'Bartman meets Radioactive man:\n------------------------------\nProgram: NICK PELLING' not in staff
                or gear['sourceSha256'] != MANUALS['Game Gear'][1] or EXCERPTS['publisher'] not in gear['text']):
            return None
        return COMPANIES[field], [proof]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
