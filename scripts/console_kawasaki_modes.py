"""Replay the original Kawasaki Superbike Challenge hardware and player counts."""

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q3194351'
TITLE = 'Kawasaki Superbike Challenge'
MODE_BASIS = 'original-kawasaki-superbike-competitive-two-player'
GEAR_URL = 'https://segaretro.org/images/8/8f/Kawasaki_Superbike_Challenge_GG_US_Manual.pdf'
GEAR_SHA = '40a7389fbf3f1b4a3596e531f0482a98dca22e83fe5ea7380919a7d9d1abd736'
GEAR_INDEX = 'https://rwemulator.com/games/gg-kawasaki-superbike-challenge-us'
GEAR_HARDWARE = 'PLAY ON THE SEGA™ GAME GEAR™ SYSTEM'
GENESIS_URL = 'https://www.sega-16.com/2010/03/kawasaki-super-bike-challenge/'
SNES_URL = 'https://www.videogamemanual.com/snes/Kawasaki%20Superbike%20Challenge%20(USA).pdf'
MODES = {
    'Sega Genesis': (GENESIS_URL, 'supplemental-published-review',
                     'You can choose to race individual tracks or a two-player mode'),
    'SNES': (SNES_URL, 'supplemental-official-manual',
             'race against each other and the rest of the\nCPU controlled field of racers.'),
    'Game Gear': (GEAR_URL, 'supplemental-official-manual',
                  'a Gear-to-Gear Link you can play Kawasaki\nhead to head against a friend.'),
}


def exact_profile(game):
    return (game.get('id') == GAME_ID and game.get('name') == TITLE and game.get('year') == 1995
            and game.get('platforms') == list(MODES))


def manual_catalog_identity(game, record, pdf, root, extract_html):
    """Bind the graphically lettered Game Gear cover to the direct manual link."""
    identity = record['identity']
    witness = identity['catalogManualIdentity']
    pages = pdf['pages']
    if (not exact_profile(game) or record.get('sourceUrl') != GEAR_URL or record.get('finalUrl') != GEAR_URL
            or record.get('rawSha256') != GEAR_SHA or record.get('kind') != 'official-manual'
            or record.get('origin') != 'manual-source-review' or record.get('extractionVersion') != 'pdf-ocr-v1'
            or identity.get('canonicalTitle') != TITLE or identity.get('titleQuote') != 'SUPER BIKE CHALLENGE'
            or identity.get('titlePageNumber') != 1 or identity.get('platforms') != ['Game Gear']
            or identity.get('platformQuote') != GEAR_HARDWARE or not pages or GEAR_HARDWARE not in pages[0]
            or 'TIME WARNER INTERACTIVE, INC.' not in pages[0]
            or witness.get('method') != 'archived-kawasaki-game-gear-manual-index-link-v1'
            or witness.get('format') != 'html' or witness.get('acquiredAt') != record.get('fetchedAt')):
        return False
    text = archived_text(witness, GEAR_INDEX, root)
    raw = (root / witness['path']).read_bytes()
    index = extract_html(raw)
    link = f'href="{GEAR_URL}"'.encode()
    return (index['text'] == text and index['title'] == 'Play Kawasaki Superbike Challenge Online — Game Gear Emulator'
            and index['headings'][0] == 'Play Kawasaki Superbike Challenge (US edition) Online'
            and 'Kawasaki Superbike Challenge Game manuals' in index['headings']
            and 'Kawasaki_Superbike_Challenge_GG_US_Manual.pdf' in text and link in raw)


def reviewed_modes(game, box, current, sources):
    """Require direct competitive play evidence for every retained platform."""
    if (not exact_profile(game) or box.get('modes') != '[[Single-player video game|Single-player]]'
            or [p['tag'] for p in current] != ['Singleplayer']):
        return []
    keys = ('sourceSha256', 'sectionSha256', 'supplementalSourceId', 'sourceAcquisitionId',
            'manifestEntrySha256', 'platformScope', 'reviewedScopeBasis', 'sourceArtifactKind', 'sourceLicense')
    found = []
    for platform, (url, kind, excerpt) in MODES.items():
        proof = next((source for source in sources if source['url'] == url and source['kind'] == kind
                      and source['platformScope'] == [platform] and source['objectiveOnly'] is False
                      and source['text'].count(excerpt) == 1), None)
        if proof is None:
            return []
        start = proof['text'].index(excerpt)
        found.append({**{key: proof[key] for key in keys}, 'tag': 'Multiplayer', 'sourceUrl': url,
                      'section': proof['field'], 'sourceField': proof['field'], 'sourceKind': kind,
                      'sourceTextSha256': proof['sectionSha256'], 'excerpt': excerpt, 'modePlatformScope': [platform],
                      'matchStart': start, 'matchEnd': start + len(excerpt), 'basis': MODE_BASIS})
    return found
