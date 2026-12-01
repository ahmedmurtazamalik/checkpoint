"""Exact edition evidence for two original DreamWorks adaptation families."""

FLUSHED_AWAY = 'wikidata-Q8564088'
HOW_TO_TRAIN_YOUR_DRAGON = 'wikidata-Q858935'
FLUSHED_HOME = ['PlayStation 2', 'GameCube']
DRAGON_HD = ['PlayStation 3', 'Xbox 360']
FLUSHED_SHIP = 'https://nintendoworldreport.com/pr/12300/flushed-away-now-available-on-gamecube-ds-and-gba'
FLUSHED_DS = 'https://www.gamespot.com/reviews/flushed-away-review/1900-6161133/'
FLUSHED_GBA = 'https://www.gamespot.com/reviews/flushed-away-review/1900-6161162/'
FLUSHED_DEVELOPER_FORMAT = 'd3-original-flushed-away-ship-notice'
FLUSHED_RAW_DEVELOPER = ("[[Vicious Cycle Software]]{{efn|As '''Monkey Bar Games'''}} "
                         '<br />Art Co., Ltd (NDS)<br />Altron (GBA)')
FLUSHED_SOURCE_DEVELOPERS = ['Vicious Cycle Software', 'Art Co., Ltd (NDS)', 'Altron (GBA)']
FLUSHED_DEVELOPERS = ['Monkey Bar Games (PlayStation 2, GameCube)',
                      'Art Co. Ltd. (Nintendo DS)', 'Altron Corporation (Game Boy Advance)']
FLUSHED_CREDIT = ('Flushed Away was developed for the PlayStation®2 computer entertainment system and Nintendo GameCube™ '
                  'platforms by Monkey Bar Games™; for Nintendo DS™ by Art Co. Ltd.; and for the Game Boy® Advance by Altron Corporation.')
FLUSHED_SHIP_DATE = 'October 25, 2006, 12:44 am EDT'
DRAGON_DS = 'https://www.esrb.org/ratings/28212/how-to-train-your-dragon/'
DRAGON_WII = 'https://www.esrb.org/ratings/28471/how-to-train-your-dragon/'
DRAGON_HD_RATING = 'https://www.esrb.org/ratings/28516/how-to-train-your-dragon/'

REAL_TIME = 'it is real-time fighting in which dragons ram and swing at other dragons until health bars are depleted'

PROFILES = {
    FLUSHED_AWAY: ('Flushed Away', 2006, {
        **dict.fromkeys(FLUSHED_HOME, (FLUSHED_SHIP, 'stop the Toad, use a cocktail sword and take the Jammy Dodger through the sewers',
                        ('thwart the villainous Toad and his evil plans', 'rat trap catapult, a dashing cocktail sword'))),
        'Nintendo DS': (FLUSHED_DS, 'swap between Roddy and Rita to collect parts in interconnected stages and repair the boat',
                        ('necessary to repair Rita’s boat', 'the levels are interconnected', 'system’s built-in touch screen and microphone')),
        'Game Boy Advance': (FLUSHED_GBA, 'find switches to open doors in twelve side-scrolling stages and fight through boat shooting sections',
                             ('12 main levels just swatting countless enemies and flipping an interminable number of switches',
                              'switches that will unlock the doors', 'boat-themed shoot-’em-up stages')),
    }, 'On PlayStation 2 and GameCube, use a sword and catapult while guiding Roddy and Rita through the sewers to stop the Toad. '
       'On Nintendo DS, switch characters and search interconnected stages for parts to repair Rita’s boat. '
       'On Game Boy Advance, find switches that open doors in side-scrolling stages and fight through boat shooting sections.'),
    HOW_TO_TRAIN_YOUR_DRAGON: ('How to Train Your Dragon', 2010, {
        'Wii': (DRAGON_WII, 'train dragons and fight in real time in one-on-one arenas', (REAL_TIME,)),
        **dict.fromkeys(DRAGON_HD, (DRAGON_HD_RATING, 'train dragons and fight in real time in one-on-one arenas', (REAL_TIME,))),
        'Nintendo DS': (DRAGON_DS, 'forge armor and choose attacks in turn-based dragon duels',
                        ('making armor for dragons to wear in battle', 'one-on-one turn-based combat')),
    }, 'Train dragons and compete in tournaments around Berk. On Wii, PlayStation 3 and Xbox 360, use attack commands in real-time '
       'arena fights. On Nintendo DS, forge armor and choose attacks in turn-based dragon duels.'),
}


def source_scope(identity, platform):
    if identity == FLUSHED_AWAY:
        if platform in FLUSHED_HOME:
            return 'supplemental-official-product', FLUSHED_HOME
        return 'supplemental-published-review', [platform]
    return 'supplemental-official-product', DRAGON_HD if platform in DRAGON_HD else [platform]


def flushed_developer_credit(game, field, raw, source_companies, credited_companies, primary, text):
    """Read the developer assignments from the original D3 retail statement."""
    return (game.get('id') == FLUSHED_AWAY and game.get('name') == 'Flushed Away' and game.get('year') == 2006
            and set(game.get('platforms') or ()) == {*FLUSHED_HOME, 'Nintendo DS', 'Game Boy Advance'}
            and field == 'developer' and raw == FLUSHED_RAW_DEVELOPER
            and source_companies == FLUSHED_SOURCE_DEVELOPERS and credited_companies == FLUSHED_DEVELOPERS
            and primary.get('sourceUrl') == FLUSHED_SHIP and primary.get('platforms') == FLUSHED_HOME
            and primary.get('excerpt') == FLUSHED_CREDIT and primary.get('releaseYearQuote') == FLUSHED_SHIP_DATE
            and text.splitlines().count(FLUSHED_CREDIT) == text.splitlines().count(FLUSHED_SHIP_DATE) == 1
            and 'D3Publisher of America’s Video Game Flushed Away™ Available Now in Retail Stores Nationwide' in text
            and 'LOS ANGELES--(BUSINESS WIRE)--' in text)


def scoped_objective(identity, value):
    if identity == FLUSHED_AWAY:
        return (all(word in value for word in ('gamecube', 'nintendo ds', 'switch', 'boat', 'toad'))
                and ('playstation 2' in value or 'ps2' in value)
                and ('game boy advance' in value or 'gba' in value)
                and any(word in value for word in ('interconnected', 'repair', 'parts', 'map')))
    home = all(hw in value for hw in ('wii', 'xbox 360')) and ('playstation 3' in value or 'ps3' in value)
    return (home and 'nintendo ds' in value and ('real-time' in value or 'real time' in value)
            and ('turn-based' in value or 'turn based' in value) and 'dragon' in value
            and ('armor' in value or 'armour' in value)
            and any(word in value for word in ('tournament', 'arena', 'battle', 'duel')))
