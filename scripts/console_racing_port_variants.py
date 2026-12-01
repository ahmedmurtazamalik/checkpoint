"""Original racing campaigns and the exact differently implemented handheld releases."""

import console_roadsters_dual_mode as roadsters

DRIVEN = 'wikidata-Q5307958'
DRIVEN_GAMECUBE = 'https://www.ign.com/articles/2002/04/04/driven'
DRIVEN_PLAYSTATION = 'https://www.gamespot.com/reviews/driven-review/1900-2830991/'
DRIVEN_GBA = 'https://www.ign.com/articles/2002/01/16/driven-3'
ROADSTERS_N64 = 'https://www.ign.com/articles/2000/01/07/roadsters-6'
ROADSTERS_PLAYSTATION = 'https://www.ign.com/articles/2000/05/02/roadsters'
ROADSTERS_DREAMCAST = ('https://www.gamesdatabase.org/Media/SYSTEM/Sega_Dreamcast//Manual/formated/'
                       'Roadsters_-_2000_-_Titus.pdf')

PROFILES = {
    DRIVEN: ('Driven', 2001, {
        'GameCube': (DRIVEN_GAMECUBE, 'race for the lead or block other cars for a teammate in the home racing campaign',
                     ('two different perspectives -- blocker and racer for pole position', '14 objective-based racing situations')),
        'PlayStation 2': (DRIVEN_PLAYSTATION, 'win races, block rivals for the lead driver, and stop a teammate in a city scenario',
                          ('win some races outright, block for the leader in others', 'stop a rampaging teammate in a crowded city')),
        'Game Boy Advance': (DRIVEN_GBA, 'race from a fixed elevated angle and unlock cars and tracks through championship wins',
                             ('The perspective is fixed at an angle above the vehicles', 'Unlock cars and tracks with your Championship wins')),
    }, 'Race for the lead or block rivals for a teammate during the GameCube and PlayStation 2 story races. '
       'On Game Boy Advance, drive from a fixed elevated view and win championship races to unlock cars and tracks.'),
    roadsters.GAME_ID: (roadsters.TITLE, 1999, {
        'Nintendo 64': (ROADSTERS_N64, 'manage entry fees and race earnings to buy and upgrade cars in career mode',
                        ('buy and upgrade your vehicles', 'other expenses like entry fees')),
        'PlayStation': (ROADSTERS_PLAYSTATION, 'race on tracks with changing weather and upgrade engines, gearboxes and tires',
                        ('Weather can play a big part in races', 'gearbox, suspension, and multiple types of tires')),
        'Dreamcast': (ROADSTERS_DREAMCAST, 'win money for entry fees and compete in three progressively unlocked divisions',
                      ('you must place in the top 6 in order to win any money', 'Cars come in three classes: Basic, Sports, and Formula')),
        **dict.fromkeys(roadsters.PORTABLE, (roadsters.REVIEW_URL, 'avoid traffic in twelve races and spend prize money repairing or upgrading a car',
                        ('a total of 12 races', 'awarded cash based on your position',
                         'upgrades for your vehicle'))),
    }, 'Race for prize money. On Nintendo 64, budget for entry fees and car upgrades. Choose tires and handle changing weather on PlayStation '
       'and race across vehicle classes on Dreamcast. On Game Boy and Game Boy Color, pass traffic in twelve races and spend winnings on repairs or upgrades.'),
}


def source_scope(identity, platform):
    if identity == roadsters.GAME_ID and platform == 'Dreamcast':
        return 'supplemental-official-manual', [platform]
    scope = roadsters.PORTABLE if identity == roadsters.GAME_ID and platform in roadsters.PORTABLE else [platform]
    return 'supplemental-published-review', scope


def scoped_objective(identity, value):
    if identity == DRIVEN:
        return (('playstation 2' in value or 'ps2' in value) and 'gamecube' in value
                and ('game boy advance' in value or 'gba' in value)
                and 'rac' in value and any(word in value for word in ('elevated', 'overhead', 'angled', 'isometric', 'above'))
                and any(word in value for word in ('training', 'block', 'team', 'story')))
    return (identity == roadsters.GAME_ID and all(word in value for word in ('nintendo 64', 'playstation', 'dreamcast', 'game boy color'))
            and 'game boy' in value.replace('game boy color', '').replace('game boy advance', '')
            and any(word in value for word in ('repair', 'traffic', 'twelve races', '12 races'))
            and any(word in value for word in ('upgrad', 'entry fee', 'vehicle class', 'weather')))
