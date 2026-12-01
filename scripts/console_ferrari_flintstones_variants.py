"""Bind gameplay and player counts to the original Ferrari and Flintstones editions."""

FERRARI = 'wikidata-Q2604256'
FLINTSTONES = 'wikidata-Q16679554'
FERRARI_PS3 = 'https://www.gamespot.com/reviews/ferrari-challenge-trofeo-pirelli/1900-6196915/'
FERRARI_PS2 = 'https://www.videogamemanual.com/PS2/Ferrari%20Challenge%20Trofeo%20Pirelli%20%28USA%29.pdf'
FERRARI_PS2_SHA = '4452af550a4d89836349cec5c1fa26b39559295fc2abd6d0c5f78c882243fdb7'
FERRARI_WII = 'https://www.cheatcc.com/articles/ferrari-challenge-trofeo-pirelli-review-for-the-nintendo-wii-wii/'
FERRARI_DS = 'https://gamefaqs.gamespot.com/ds/942793-ferrari-challenge-trofeo-pirelli/data'
FLINTSTONES_SNES = 'https://www.notice-facile.com/en/manual/3158589/taito%2Bthe-flintstones'
FLINTSTONES_GB = 'https://gamefaqs.gamespot.com/gameboy/585715-the-flintstones/faqs/62230'
FLINTSTONES_GENESIS = 'https://gamehistory.org/segachannel/'
FLINTSTONES_GENESIS_GAME = 'https://gamesdb.launchbox-app.com/games/details/146307-the-flintstones-ocean-software'

FERRARI_PS3_NETWORK = ('You can take your pimped-out Ferrari online in the game’s multiplayer mode, '
                       'which can accommodate up to 16 racers at once either online or via LAN')
FERRARI_DS_WIRELESS = ('The DS version features wireless play for up to 4 players game sharing with only one cartridge '
                       'and up to 8 players using a cartridge in each system.')
FLINTSTONES_SNES_TWO_PLAYERS = 'Use to select a one or two-player game.'

PROFILES = {
    FERRARI: ('Ferrari Challenge: Trofeo Pirelli', 2008, {
        'PlayStation 3': (FERRARI_PS3, 'race the F430 across seasons, earning points through a qualifier and two races per meet',
                          ('Each meet consists of one qualifier and two races', FERRARI_PS3_NETWORK)),
        'PlayStation 2': (FERRARI_PS2, 'compete in regional championships and collect Ferraris for Trophy and Arcade events',
                          ('ARCADE, CHALLENGE, TROPHY, and TIME TRIAL.',)),
        'Wii': (FERRARI_WII, 'use motion steering and race F430s through Italy, Europe and North America',
                ('controlling a car or go-kart with the Wii-mote or Wii Wheel', 'all the cars in the Ferrari Challenge are F430s')),
        'Nintendo DS': (FERRARI_DS, 'unlock Ferrari tracks, collect racing cards and enter local wireless races',
                        (FERRARI_DS_WIRELESS, 'Ferrari Collector Card Battle')),
    }, 'Drive Ferrari circuits and earn cars and cards. PlayStation 3 has F430 seasons and local network or online races. '
       'PlayStation 2 has solo championships, Trophy and Arcade. Wii uses motion steering in solo F430 races. '
       'Nintendo DS has local wireless races with shared or individual cartridges and a collector-card battle.'),
    FLINTSTONES: ('The Flintstones', 1994, {
        'SNES': (FLINTSTONES_SNES, 'rescue the Flintstones and Rubbles from Cliff, using a club and thrown objects',
                 ("As Fred, you'll rescue them.", 'Use it in close combat, or to smash rocks for bonuses.')),
        'Game Boy': (FLINTSTONES_GB, 'jump through short stages and collect objects as Fred and Barney, then rescue the children',
                     ('collect the bowling balls.', 'grabbing teddy bears.', 'we need to rescue BAM BAM and Pebbles.')),
        'Sega Genesis': (FLINTSTONES_GENESIS_GAME, 'rescue the children and friends from Cliff using Fred’s club and throwables',
                         ('rescue Pebbles and Bam-Bam, Barney and Wilma from the evil Cliff Vandercave.', 'you have a club and a limited supply of bowling balls')),
    }, 'On SNES, guide Fred through Bedrock to rescue the children and friends from Cliff using a club and throwables. '
       'The Sega Genesis adaptation from Sega Channel also uses Fred’s club. '
       'On Game Boy, jump through Fred and Barney’s stages, collecting objects before rescuing the children.'),
}

MODES = {
    FERRARI: [
        (['PlayStation 3'], FERRARI_PS3, 'supplemental-published-review', FERRARI_PS3_NETWORK),
        (['Nintendo DS'], FERRARI_DS, 'supplemental-published-review', FERRARI_DS_WIRELESS),
    ],
    FLINTSTONES: [
        (['SNES'], FLINTSTONES_SNES, 'supplemental-official-manual', FLINTSTONES_SNES_TWO_PLAYERS),
    ],
}

MODE_BASES = {
    FERRARI: 'The original review tested the PlayStation 3 network mode. The published Nintendo DS product description specifies local wireless play.',
    FLINTSTONES: 'The original Ocean Super Nintendo instructions identify the selectable two-player option for this edition.',
}


def source_scope(identity, platform):
    if identity == FERRARI and platform == 'PlayStation 2':
        return 'supplemental-official-manual', [platform]
    if identity == FLINTSTONES:
        if platform == 'SNES':
            return 'supplemental-official-manual', [platform]
    return 'supplemental-published-review', [platform]


def scoped_objective(identity, value):
    if identity == FERRARI:
        return (all(term in value for term in ('wii', 'nintendo ds', 'wireless'))
                and ('ferrari' in value or 'f430' in value)
                and ('playstation 2' in value or 'ps2' in value)
                and ('playstation 3' in value or 'ps3' in value)
                and ('wheel' in value or 'motion' in value)
                and any(term in value for term in ('championship', 'season', 'circuit')))
    return (all(term in value for term in ('game boy', 'genesis', 'rescue', 'club'))
            and ('snes' in value or 'super nintendo' in value)
            and ('collect' in value or 'jump' in value))


def ferrari_manual_title(game, record, pdf):
    """Bind the exact visually inspected title when OCR misreads the Pirelli logo."""
    identity = record['identity']
    return (game.get('id') == FERRARI and game.get('name') == PROFILES[FERRARI][0] and game.get('year') == 2008
            and record.get('sourceUrl') == record.get('finalUrl') == FERRARI_PS2
            and record.get('rawSha256') == FERRARI_PS2_SHA
            and record.get('kind') == 'official-manual' and record.get('origin') == 'manual-source-review'
            and record.get('extractionVersion') == 'pdf-ocr-v1' and identity.get('platforms') == ['PlayStation 2']
            and identity.get('titleQuote') == 'Ferrari Challenge' and identity.get('titlePageNumber') == 4
            and identity.get('catalogManualIdentity') == {'method': 'visually-reviewed-exact-retail-manual'}
            and 'Insert the Ferrari Challenge disc' in pdf['pages'][3]
            and 'PlayStation®2 computer entertainment system' in pdf['pages'][3])


def flintstones_genesis_title(title, url, text):
    """Identify the archived commercial ROM among the general Sega Channel article."""
    return (title == 'The Flintstones' and url == FLINTSTONES_GENESIS
            and text.count('Fred Flintstone swinging a club at a rock.') == 1
            and text.count('This includes Garfield: Caught in the Act – The Lost Levels and The Flintstones,') == 1
            and 'repurposed as Sega Channel-exclusive content.' in text)


def original_hardware(title, url, platform, quote):
    """Read hardware from the product’s own guide, review or archival release statement."""
    if title == PROFILES[FLINTSTONES][0]:
        return (url, platform, quote) in {
            (FLINTSTONES_GB, 'Game Boy', '# The Flintstones – Walkthrough\n### Game Boy'),
            (FLINTSTONES_GENESIS, 'Sega Genesis',
             'Sega Channel offered access to a rotating library of Sega Genesis titles'),
            (FLINTSTONES_GENESIS_GAME, 'Sega Genesis', 'Platform\nSega Genesis'),
        }
    if title == PROFILES[FERRARI][0]:
        return (url, platform, quote) in {
            (FERRARI_PS3, 'PlayStation 3',
             'there are more rewarding and varied experiences to be had out there on the PlayStation 3.'),
            (FERRARI_WII, 'Wii', 'Ferrari Challenge Trofeo Pirelli Review for the Nintendo Wii'),
            (FERRARI_DS, 'Nintendo DS', '1. Platform: DS'),
        }
    return False
