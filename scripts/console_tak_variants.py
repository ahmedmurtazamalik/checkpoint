"""Keep the licensed Tak handheld campaigns and home console play distinct."""

POWER = 'wikidata-Q4189720'
DREAMS = 'wikidata-Q7676937'
CHALLENGE = 'wikidata-Q7676936'
POWER_HOME = ['GameCube', 'PlayStation 2']
DREAMS_HOME = ['GameCube', 'PlayStation 2', 'Xbox']
HANDHELD = 'Game Boy Advance'
POWER_DEVELOPER_INTERVIEW = 'https://www.gamespot.com/articles/tak-and-the-power-of-juju-qanda/1100-6077001/'
POWER_GBA_REVIEW = 'https://www.worthplaying.com/article/2003/11/20/reviews/13854-gba-review-tak-and-the-power-of-juju/'
POWER_MANUAL = 'https://www.videogamemanual.com/gba/Tak%20and%20the%20Power%20of%20Juju%20%28USA%29.pdf'
DREAMS_PUBLISHER_SHIP = 'https://www.nintendoworldreport.com/pr/9991/thq-ships-tak-2-the-staff-of-dreams'
DREAMS_MANUAL = 'https://www.videogamemanual.com/gba/Tak%202%20-%20The%20Staff%20of%20Dreams%20%28USA%29.pdf'
DREAMS_HOME_REVIEW = 'https://www.gamespot.com/reviews/tak-2-the-staff-of-dreams-review/1900-6111261/'
DREAMS_HOME_REVIEW_ID = 'f9a6c2ab6a4850b1eb03fa76'
DREAMS_MULTIPLAYER = 'tak-2-original-home-console-minigames'
DREAMS_MULTIPLAYER_QUOTE = 'you can unlock several single- and multiplayer minigames over the course of the story'
DREAMS_COMPARISON = 'The GameCube, PlayStation 2, and Xbox versions of the game are roughly identical'
DREAMS_PS3_POST = 'https://blog.playstation.com/2011/11/29/playstation-store-update-215/'
CHALLENGE_PS3_POST = 'https://blog.playstation.com/archive/2012/03/21/heads-up-game-store-update-21st-march-2012/'
CHALLENGE_HOME_REVIEW = 'https://www.gamespot.com/reviews/tak-the-great-juju-challenge-review/1900-6134705/'
CHALLENGE_HOME_REVIEW_ID = '226d0973c29cee241947abea'
CHALLENGE_DS_REVIEW = 'https://www.gamespot.com/reviews/tak-the-great-juju-challenge-review/1900-6135560/'
CHALLENGE_MANUAL = 'https://www.videogamemanual.com/gba/Tak%20-%20The%20Great%20Juju%20Challenge%20%28USA%29.pdf'
CHALLENGE_MULTIPLAYER = 'tak-3-original-home-console-cooperative-campaign'
CHALLENGE_MULTIPLAYER_QUOTE = 'you can play split-screen cooperative mode with another player'
CHALLENGE_COMPARISON = 'the cutscenes in all three versions often look poorly compressed'
PS3_POSTS = frozenset({DREAMS_PS3_POST, CHALLENGE_PS3_POST})
DEVICES_WITH_REISSUE = {DREAMS: {*DREAMS_HOME, HANDHELD, 'PlayStation 3'},
                        CHALLENGE: {*DREAMS_HOME, HANDHELD, 'Nintendo DS', 'PlayStation 3'}}
HOME_MODES = {DREAMS: (DREAMS_HOME_REVIEW, DREAMS_HOME_REVIEW_ID, DREAMS_MULTIPLAYER, DREAMS_MULTIPLAYER_QUOTE, DREAMS_COMPARISON),
              CHALLENGE: (CHALLENGE_HOME_REVIEW, CHALLENGE_HOME_REVIEW_ID, CHALLENGE_MULTIPLAYER,
                          CHALLENGE_MULTIPLAYER_QUOTE, CHALLENGE_COMPARISON)}

PROFILES = {
    POWER: ('Tak and the Power of Juju', 2003, {
        **dict.fromkeys(POWER_HOME, (POWER_DEVELOPER_INTERVIEW, 'save the cursed village by solving animal puzzles with Juju magic', (
            'whose entire village has fallen under an evil curse',
            'The animals in the game are the puzzle system',
        ))),
        HANDHELD: (POWER_GBA_REVIEW, 'recover the Moonstones in side-scrolling stages using a blowgun and spirit rattle', (
            'Tak moves along at a brisk pace through sidescrolling, multi-leveled environments',
            'Tak will receive a spirit rattle',
        )),
    }, 'Tak tries to undo the curse on his village in both originals. On GameCube and PlayStation 2, use Juju magic '
       'and learn how animals interact to solve puzzles. On Game Boy Advance, recover Moonstones in side-scrolling '
       'stages by jumping and using the blowgun or spirit rattle.'),
    DREAMS: ('Tak 2: The Staff of Dreams', 2004, {
        **dict.fromkeys(DREAMS_HOME, (DREAMS_PUBLISHER_SHIP, 'recover the Nightmare Scepter and defeat Tlaloc using Juju artifacts', (
            'recover the Nightmare Scepter and defeat the evil shaman, Tlaloc',
            'affords him the power to close dream rifts',
        ))),
        HANDHELD: (DREAMS_MANUAL, 'seal the Dream World rifts and recover the stolen Staff of Dreams', (
            'Only then will you be able to bring back the Staff of Dreams.',
            'Seal off the dream rifts',
        )),
    }, 'Tak must close dream rifts in both originals. On GameCube, PlayStation 2 and Xbox, learn animal transformations '
       'and use the Dream Shaker to close rifts while pursuing the Nightmare Scepter and Tlaloc. On Game Boy Advance, '
       'enter the Dream World, seal the rifts and recover the stolen Staff of Dreams.'),
    CHALLENGE: ('Tak: The Great Juju Challenge', 2005, {
        **dict.fromkeys(DREAMS_HOME, (CHALLENGE_HOME_REVIEW, 'win the Moon Juju’s favor by scoring points in timed stages', (
            'beating the clock, and scoring the maximum number of points',
            CHALLENGE_MULTIPLAYER_QUOTE,
        ))),
        HANDHELD: (CHALLENGE_MANUAL, 'qualify for a Great Race by clearing levels and defeating a Juju boss', (
            "you'll qualify for the Great Race",
            'Tiki Puzzle',
        )),
        'Nintendo DS': (CHALLENGE_DS_REVIEW, 'switch characters on the touch screen to solve puzzles and finish go-cart races', (
            'you can swap characters any time you like just by tapping the touch screen',
            'a go-cart race marks the end of one world and the beginning of the next',
        )),
    }, 'Tak and Lok compete for their tribe in all three original campaigns. On GameCube, PlayStation 2 and Xbox, '
       'score points in timed stages with a split-screen co-op option. On Game Boy Advance, clear levels and beat each '
       'Juju boss to reach a Great Race, with hidden Tiki Puzzles for race power-ups. On Nintendo DS, switch characters on the touch screen, solve puzzles and '
       'complete go-cart races between worlds. The shared objective needs to name touch-screen switching for Nintendo DS '
       'alongside the specific Game Boy Advance race qualification or Tiki Puzzles.'),
}


def source_scope(identity, platform):
    if identity == POWER:
        return 'supplemental-published-review', [HANDHELD] if platform == HANDHELD else POWER_HOME
    if platform == HANDHELD:
        return 'supplemental-official-manual', [HANDHELD]
    if identity == CHALLENGE:
        return 'supplemental-published-review', [platform] if platform == 'Nintendo DS' else DREAMS_HOME
    return 'supplemental-official-product', DREAMS_HOME


def scoped_objective(identity, value):
    if ('gamecube' not in value and 'home console' not in value
            or ('game boy advance' not in value and 'gba' not in value)):
        return False
    if identity == POWER:
        return (all(word in value for word in ('animal', 'moonstone'))
                and any(word in value for word in ('side-scroll', 'sidescroll', 'blowgun', 'spirit rattle')))
    if identity == DREAMS:
        return all(word in value for word in ('nightmare scepter', 'staff of dreams', 'rift'))
    return ('nintendo ds' in value and any(word in value for word in ('juju boss', 'tiki puzzle'))
            and any(word in value for word in ('touch screen', 'touchscreen', 'touch-screen'))
            and any(word in value for word in ('timed', 'clock', 'points')))
