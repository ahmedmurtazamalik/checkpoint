"""Evidence for original Nicktoons and SpongeBob platform-specific campaigns."""

import re

NICKTOONS = 'wikidata-Q2907894'
ATLANTIS = 'wikidata-Q7578968'
MONSTERS = 'wikidata-Q6902876'
MONSTERS_TITLE = 'Monsters, Inc.'
MONSTERS_GBC_MANUAL = 'https://www.thegameisafootarcade.com/wp-content/uploads/2017/05/Monsters-Inc.-Game-Manual.pdf'
MONSTERS_GBA = 'https://www.nintendoworldreport.com/news/6648/monsters-inc-on-store-shelves'
MONSTERS_PS2 = ('https://sony.mediaroom.com/2002-03-20-Academy-Award-Nominated-Feature-'
                'Disney-Pixars-Monsters-Inc.-Comes-to-Life-on-PlayStation-2')
NICK_TITLE = 'Nicktoons Unite!'
ATLANTIS_TITLE = "SpongeBob's Atlantis SquarePantis"
NICK_HOME = ['PlayStation 2', 'GameCube']
NICK_SHIP = 'https://www.awn.com/news/nicktoons-characters-unite-thq-videogame'
NICK_SHIP_TITLE = 'NICKTOONS UNITE!'
NICK_SHIP_HARDWARE = ('THQ Inc. and Nickelodeon announced NICKTOONS UNITE! for the PlayStation 2, Nintendo GameCube and '
                      'Game Boy Advance has shipped to retail outlets throughout North America.')
NICK_MODE = 'NICKTOONS UNITE! is a 1-4 player cooperative, 15 level videogame'
NICK_DS = 'https://www.gamespot.com/reviews/nicktoons-unite-review/1900-6142912/'
NICK_GBA = 'https://www.videogamemanual.com/gba/Nicktoons%20Unite%21%20%28USA%29.pdf'
NICK_GBA_INDEX = 'https://www.videogamemanual.com/gba/'
NICK_GBA_MANUAL_SHA = 'd8a09a794f01eb97dfe8134723ccbf09bd2ebd47854db80bd45e2f1d357f334b'
ATLANTIS_PS2 = 'https://www.videogamemanual.com/PS2/SpongeBob%27s%20Atlantis%20SquarePantis%20%28USA%29.pdf'
ATLANTIS_WII = 'https://www.gamevortex.com/gamevortex/soft_rev.php/3924'
ATLANTIS_DS = 'https://www.worthplaying.com/article/2008/10/12/reviews/55661-nds-review-spongebobs-atlantis-squarepantis/'
ATLANTIS_GBA = 'https://www.videogamemanual.com/gba/SpongeBob%27s%20Atlantis%20SquarePantis%20%28USA%29.pdf'
ALTRON_ROSTER = 'https://www.altron.co.jp/nickelodeon-games.html'
ALTRON_CREDIT = 'archived-altron-atlantis-handheld-development'
ALTRON_SECTION = 'Nickelodeon works and licensed Nintendo DS and Game Boy Advance retail covers'
ALTRON_LICENSE = 'Copyright/reuse terms are defined by the original source; no reuse license is inferred.'
ALTRON_COVER_TITLE = "SPONGEBOB'S - ATLANTIS SQUAREPANTIS"
ALTRON_COVERS = {
    'ds': '99734d830248f3b1611b00380823b6bf6e2532d694a16415d8e8c46086e4e9a6',
    'gba': '23683dfb6e65f0c6d762fe1a86154ac2868bc94946c0f0d916f810fceaa18997',
}
ALTRON_COMPANIES = ['Blitz Games (Wii, PlayStation 2)', 'Altron (Nintendo DS, Game Boy Advance)']
ATLANTIS_RAW_DEVELOPER = '[[Blitz Games Studios|Blitz Games]] (Wii, PS2)<br />Altron (DS, GBA)'

PROFILES = {
    NICKTOONS: (NICK_TITLE, 2005, {
        **dict.fromkeys(NICK_HOME, (NICK_SHIP, 'join up to four heroes to defeat the Evil Syndicate and its Doomsday device', (
            NICK_MODE, 'to take out The Evil Syndicate, along with the devastating Doomsday device',
        ))),
        'Nintendo DS': (NICK_DS, 'drag hero icons on the touch screen and trace patterns for special moves', (
            'Each hero occupies a corner of the touch screen',
            'move the stylus on the touch screen in a specific pattern to pull off the special',
        )),
        'Game Boy Advance': (NICK_GBA, 'collect Nano-Chips and shut down Calamitous portals to pass stages', (
            'Nano-Chips', 'Calamitous Portals',
        )),
    }, 'The Nicktoons oppose the Evil Syndicate across the original releases. GameCube and PlayStation 2 support up to '
       'four cooperating players. On Nintendo DS, drag hero icons on the touch screen to switch characters and trace '
       'patterns for specials. On Game Boy Advance, collect Nano-Chips and destroy Calamitous portals to finish levels. '
       'Preserve each platform-specific action. The contemporary PlayStation 2 and Game Boy Advance reviews and '
       'the Nintendo DS review corroborate platforming. Only the Nintendo DS and home editions are 3D.'),
    ATLANTIS: (ATLANTIS_TITLE, 2007, {
        'PlayStation 2': (ATLANTIS_PS2, 'escape mazes by switching characters and drive the ice cream cannon tank', (
            'including an Atlantean tank with an ice cream cannon', 'Switch between pairs of characters to maneuver your way through the puzzles',
        )),
        'Wii': (ATLANTIS_WII, 'use character abilities in platform stages and the Wii Remote in vehicles and shooting stages', (
            'fire the ice cream cannon in the tank', 'point the Wii-mote to aim',
        )),
        'Nintendo DS': (ATLANTIS_DS, 'solve platforming puzzles by choosing two characters with the touch screen', (
            'switching out these characters by using the touch-screen, but you can only use two at a time',
        )),
        'Game Boy Advance': (ATLANTIS_GBA, 'use two characters’ abilities and collect melody shells to increase health', (
            'must use specific character combinations', 'Collect melody shells to fill your EXP gauge',
        )),
    }, 'Guide SpongeBob and his friends to Atlantis. On Wii and PlayStation 2, swap characters in mazes and drive '
       'the ice cream cannon tank. On Nintendo DS, select a duo with the touch screen to solve platforming puzzles. '
       'On Game Boy Advance, collect melody shells to improve the duo’s shared Rainbow Power. The objective should '
       'preserve the home vehicle action, Nintendo DS touch-screen selection and Game Boy Advance melody shells.'),
    MONSTERS: (MONSTERS_TITLE, 2001, {
        'Game Boy Color': (MONSTERS_GBC_MANUAL, 'switch between characters to shepherd Boo home', (
            'SELECT Switch between characters', 'You will take control of Sulley, Mike and Boo',
        )),
        'Game Boy Advance': (MONSTERS_GBA, 'guide Sulley through Monstropolis and defend him with a laugh launcher', (
            "Using Sulley's laugh launcher to defend themselves", 'to return her home safely',
        )),
        'PlayStation 2': (MONSTERS_PS2, 'lead Boo home as Sulley while evading the Child Detection Agency', (
            'Players must lead Boo back to her home, avoiding the CDA (Child Detection Agency)',
        )),
    }, 'Return Boo to the human world across three separate adaptations of the film. On Game Boy Color, switch between '
       'Sulley, Mike and Boo. On Game Boy Advance, use Sulley’s laugh launcher. On PlayStation 2, guide Boo as Sulley '
       'while evading the Child Detection Agency. The PlayStation Scream Team and Scare Island releases are distinct products.'),
}

MODES = {
    NICKTOONS: ((NICK_HOME, NICK_SHIP, 'supplemental-contemporary-review', NICK_MODE),),
    ATLANTIS: (
        (['PlayStation 2'], ATLANTIS_PS2, 'supplemental-official-manual', 'a second player in the Amoeba'),
        (['Wii'], ATLANTIS_WII, 'supplemental-published-review', 'Players: 1 - 2'),
        (['Nintendo DS'], ATLANTIS_DS, 'supplemental-published-review',
         'two players can locally join in with a little co-op, with the second player taking control of your partner instead of the game AI'),
    ),
}
MODE_BASES = {NICKTOONS: 'thq-nicktoons-original-home-cooperative-campaign',
              ATLANTIS: 'thq-atlantis-original-edition-player-count'}


def nicktoons_title(canonical, observed, url, text):
    return (canonical == NICK_TITLE and observed == NICK_SHIP_TITLE and url == NICK_SHIP
            and text.count(NICK_SHIP_HARDWARE) == 1 and text.count(NICK_MODE) == 1
            and sum(line.removeprefix('# ') == 'Nicktoons Characters Unite for THQ Videogame'
                    for line in text.splitlines()) == 1)


def nicktoons_manual_identity(game, record, pdf, root):
    """Bind the partially recognized graphic title to the exact linked scan."""
    from console_zelda_original_release import verified_bytes
    identity = record.get('identity', {})
    witness = identity.get('catalogManualIdentity', {})
    if (game.get('id') != NICKTOONS or game.get('name') != NICK_TITLE or game.get('year') != 2005
            or record.get('sourceUrl') != NICK_GBA or record.get('finalUrl') != NICK_GBA
            or record.get('rawSha256') != NICK_GBA_MANUAL_SHA or record.get('extractionVersion') != 'pdf-ocr-v1'
            or identity.get('platforms') != ['Game Boy Advance'] or identity.get('titlePageNumber') != 20
            or identity.get('titleQuote') != 'Nicktoons' or witness.get('method') != 'exact-nicktoons-gba-manual-index'
            or witness.get('bookletCode') != 'AGB-BNUE-USA' or len(pdf.get('pages', [])) != 20
            or 'Nickelodeon, Nicktoons,' not in pdf['pages'][19] or 'Developed by Climax Group, Inc.' not in pdf['pages'][19]):
        return False
    try:
        index = verified_bytes(witness, NICK_GBA_INDEX, '.html', root)
    except (KeyError, TypeError, ValueError, OSError, AttributeError):
        return False
    anchor = (b'<A HREF="https://www.videogamemanual.com/gba/Nicktoons Unite! (USA).pdf" style="color: #0EE341">'
              b'Nicktoons Unite! (USA)</A>')
    return index.count(anchor) == 1


def monsters_booklet_hardware(title, url, platform, quote, visually_reviewed_manual):
    """Recognize the product manual's visually checked OCR trademark artifact."""
    return (visually_reviewed_manual and title == 'Monsters, Inc.' and url == MONSTERS_GBC_MANUAL
            and platform == 'Game Boy Color' and quote == 'power to your Game Boy, Color')


def source_scope(identity, platform):
    if identity == NICKTOONS and platform in NICK_HOME:
        return 'supplemental-contemporary-review', NICK_HOME
    if identity == MONSTERS:
        kind = {'Game Boy Color': 'official-manual', 'Game Boy Advance': 'contemporary-review',
                'PlayStation 2': 'official-product'}[platform]
        return 'supplemental-' + kind, [platform]
    if platform == 'Game Boy Advance' or identity == ATLANTIS and platform == 'PlayStation 2':
        return 'supplemental-official-manual', [platform]
    return 'supplemental-published-review', [platform]


def scoped_objective(identity, value):
    if identity == MONSTERS:
        return (all(term in value for term in ('boo', 'game boy color', 'game boy advance', 'playstation 2', 'laugh launcher'))
                and any(term in value for term in ('switch', 'swap', 'alternate'))
                and any(term in value for term in ('child detection', 'cda')))
    touch = any(word in value for word in ('touch screen', 'touchscreen', 'touch-screen', 'stylus'))
    if not touch or not all(word in value for word in ('nintendo ds', 'game boy advance', 'playstation 2')):
        return False
    if identity == NICKTOONS:
        return ('gamecube' in value and any(term in value for term in ('nano-chip', 'nano chip', 'calamitous portal'))
                and any(term in value for term in ('syndicate', 'doomsday')))
    return ('wii' in value and 'tank' in value and any(term in value for term in ('melody shell', 'rainbow power')))


def atlantis_developer_credit(game, article, box, maintained, root, digest):
    """Replay Altron’s development heading and the two exact handheld covers."""
    if (game.get('id') != ATLANTIS or game.get('name') != ATLANTIS_TITLE or game.get('year') != 2007
            or set(game.get('platforms', [])) != set(PROFILES[ATLANTIS][2]) or box.get('title') != ATLANTIS_TITLE
            or box.get('developer') != ATLANTIS_RAW_DEVELOPER or not maintained
            or maintained.get('value') != ', '.join(ALTRON_COMPANIES)):
        return None
    proofs = [item for item in maintained['evidence'] if item.get('kind') == ALTRON_CREDIT]
    if len(proofs) != 1:
        return None
    proof = proofs[0]
    from console_zelda_original_release import source_text, verified_bytes
    try:
        roster = proof['developerRoster']
        if (proof.get('sourceUrl') != ALTRON_ROSTER or proof.get('metadataOnly') is not True or proof.get('field') != 'developer'
                or proof.get('section') != ALTRON_SECTION or proof.get('sourceLicense') != ALTRON_LICENSE
                or proof.get('sourceRevision') != article['lastRevisionId'] or proof.get('sourceSha256') != article['revisionWikitextSha256']
                or proof.get('fieldSha256') != digest(ATLANTIS_RAW_DEVELOPER) or roster.get('format') != 'html-with-image-labels'
                or proof.get('values') != ALTRON_COMPANIES):
            return None
        text = source_text(roster, ALTRON_ROSTER, root)
        body = verified_bytes(roster, ALTRON_ROSTER, '.html', root)
        if (text.splitlines().count('開発・制作： 株式会社アルトロン') != 1
                or text.splitlines().count(ALTRON_COVER_TITLE) != 2):
            return None
        if set(proof['retailCovers']) != set(ALTRON_COVERS):
            return None
        for device, expected_hash in ALTRON_COVERS.items():
            filename = f'spongebob-atlantis-squarepants-{device}-s.jpg'.encode()
            image = rb'<img\b[^>]*\bsrc="nick[\\/]' + re.escape(filename) + rb'"[^>]*\balt="' + re.escape(ALTRON_COVER_TITLE.encode()) + rb'"[^>]*>'
            full_filename = filename.decode().replace('-s.jpg', '.jpg')
            full = proof['retailCovers'][device]
            if (len(re.findall(image, body)) != 1 or body.count(('src="nick\\' + full_filename + '"').encode()) != 1
                    or full.get('rawSha256') != expected_hash
                    or not verified_bytes(full, 'https://www.altron.co.jp/nick/' + full_filename, '.jpg', root).startswith(b'\xff\xd8')):
                return None
        return ALTRON_COMPANIES, [proof]
    except (KeyError, TypeError, ValueError, OSError, AttributeError):
        return None
