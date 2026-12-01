"""Source-bound gameplay for separately implemented licensed releases."""

TRUTH_OR_SQUARE = 'wikidata-Q5730841'
VAN_HELSING = 'wikidata-Q7913391'
BLADE = 'wikidata-Q4923687'
WACKY_SPORTS = 'wikidata-Q4051520'
WACKY_SPORTS_TITLE = 'Tiny Toon Adventures: Wacky Sports Challenge'
WACKY_SPORTS_SNES = ('https://www.videogamemanual.com/snes/'
                     'Tiny%20Toon%20Adventures%20-%20Wacky%20Sports%20Challenge%20(USA).pdf')
WACKY_SPORTS_GB = ('https://www.videogamemanual.com/gameboy/'
                   'Tiny%20Toon%20Adventures%20-%20Wacky%20Sports%20(USA).pdf')
WACKY_SPORTS_MANUALS = {
    WACKY_SPORTS_SNES: ('SNES', '12f7f3381775f080a4f16834ac5fb3ab3ede83cbcb3a3f232634267114695d86',
                       'Wacky Sports Challenge™'),
    WACKY_SPORTS_GB: ('Game Boy', '2f264490e132f9285b9b5d1b14d51703ff4d59e86bd509cc4ae5445103a14fe9',
                     'Tiny Toon Adventures™ Wacky Sports™'),
}
WOLVERINE = 'wikidata-Q3569743'
WOLVERINE_GENESIS_MANUAL = 'https://bdjogos.com.br/manuais/840-wolverine-adamantium-rage-mega-drive-manual-usa.pdf'
WOLVERINE_SNES_MANUAL = 'https://www.videogamemanual.com/snes/Wolverine%20-%20Adamantium%20Rage%20(USA).pdf'
JET_FUSION = 'wikidata-Q3519713'
JET_FUSION_TITLE = 'The Adventures of Jimmy Neutron Boy Genius: Jet Fusion'
JET_FUSION_HOME = ('https://www.worthplaying.com/article/2003/9/18/news/'
                   '12546-thq-ships-jimmy-neutron-jet-fusion-for-ps2-ngc/')
JET_FUSION_PS2_MANUAL = 'https://www.videogamemanual.com/PS2/Jimmy%20Neutron%20Boy%20Genius-%20Jet%20Fusion%20(USA).pdf'
JET_FUSION_GBA_MANUAL = ('https://www.videogamemanual.com/gba/Adventures%20of%20Jimmy%20Neutron%20Boy%20Genius,'
                         '%20The%20-%20Jet%20Fusion%20(USA).pdf')
JET_FUSION_SHORT_TITLE = 'Jimmy Neutron: Jet Fusion'
JET_FUSION_DEVELOPER = 'jet-fusion-original-manual-developer-credits'
JET_FUSION_RAW_DEVELOPER = '[[Krome Studios]]{{efn|[[Helixe]] developed the Game Boy Advance version.}}'
JET_FUSION_DEVELOPERS = ['Krome Studios (GameCube, PlayStation 2)', 'Helixe (Game Boy Advance)']
JET_FUSION_CREDIT_MANUALS = (
    ('gameBoyAdvance', JET_FUSION_GBA_MANUAL, '2fa488940db664d65beee0b1dc0505a2669c57074d207c84c5cc86ee9258514e',
     6, 33, 'Genius™: Jet Fusion into the slot on the Game Boy® Advance.', 'HELIXE\nProgrammers\nRafael Baptista'),
    ('playStation2', JET_FUSION_PS2_MANUAL, '804b80f3d14a6a98838f610fd1846a913b48b939ae1da235c82f36351586f0c5',
     4, 32, 'BOY GENIUS™: JET FUSION disc on the disc tray', 'KROME STUDIOS'),
)
ROBOCOP = 'wikidata-Q2444666'
ROBOCOP_TITLE = 'RoboCop Versus The Terminator'
ROBOCOP_GENESIS_MANUAL = 'https://classicreload.com/sites/default/files/genesis-robocop-versus-the-terminator_us_manual.pdf'
ROBOCOP_SNES_MANUAL = 'https://www.videogamemanual.com/snes/RoboCop%20versus%20The%20Terminator%20(USA).pdf'
ROBOCOP_GB_MANUAL = 'https://www.videogamemanual.com/gameboy/RoboCop%20versus%20The%20Terminator%20(USA).pdf'
ROBOCOP_GG_MANUAL = ('https://www.gamesdatabase.org/Media/SYSTEM/Sega_Game_Gear//Manual/formated/'
                     'Robocop_Versus_The_Terminator_-_1993_-_Virgin.pdf')
ROBOCOP_SMS_MANUAL = ('https://www.gamesdatabase.org/Media/SYSTEM/Sega_Master_System//Manual/formated/'
                      'Robocop_Versus_The_Terminator_-_Virgin.pdf')
ROBOCOP_PUBLISHER = 'robocop-original-game-boy-publisher'
ROBOCOP_RAW_PUBLISHER = '[[Virgin Interactive Entertainment]]'
ROBOCOP_PUBLISHERS = ['Virgin Interactive Entertainment', 'Interplay Productions (North American Game Boy)']
ROBOCOP_GAME_BOY_PUBLISHER_QUOTE = 'Copyright 1994 Interplay Productions, Inc.'
ROBOCOP_ABBREVIATED_MANUALS = {
    ROBOCOP_GENESIS_MANUAL: ('Sega Genesis', 'bf0b20170d5c48fc23ca89ffb7984e1b609c3bea4166b09835654b24917c699b'),
    ROBOCOP_SNES_MANUAL: ('SNES', 'd790d9ac3a53fb0520373d14883536e9bdec2a9b3d8d34731573dab12bcf9ba7'),
    ROBOCOP_GB_MANUAL: ('Game Boy', '618d15fcf03dcf11710ae1553b8ed51426132b48cfa4340d28a61874b1aababb'),
    ROBOCOP_GG_MANUAL: ('Game Gear', 'aa28d2318b270c279275f701d124c101e148f50b6a5c4cfe534ed742baa462e4'),
}

SPONGEBOB_HOME = ['Wii', 'Xbox 360']
SPONGEBOB_HOME_RATING = 'https://www.esrb.org/ratings/27247/spongebobs-truth-or-square/'
SPONGEBOB_DS_REVIEW = 'https://www.denofgeek.com/games/spongebobs-truth-or-square-nintendo-ds-review/'
SPONGEBOB_PSP_RATING = 'https://www.esrb.org/ratings/27592/spongebobs-truth-or-square-psp/'
VAN_HOME = ['PlayStation 2', 'Xbox']
VAN_HOME_REVIEW = 'https://www.gamespot.com/reviews/van-helsing-review/1900-6098719/'
VAN_HOME_SOURCE_ID = 'aaa07809accdbdffc34874c5'
VAN_GBA_REVIEW = 'https://www.gamespot.com/reviews/van-helsing-review/1900-6098953/'
BLADE_PS_REVIEW = 'https://www.gamespot.com/reviews/blade-review/1900-2657803/'
BLADE_GBC_REVIEW = 'https://www.ign.com/articles/2000/11/30/blade'

SPONGEBOB_PUZZLES = 'solve navigation puzzles and defeat robots and mini-bosses'

def robocop_manual_title(game, entry, identity):
    """Bind the printed 'vs.' spelling to these original licensed manuals."""
    platform, raw_sha = ROBOCOP_ABBREVIATED_MANUALS.get(entry.get('sourceUrl'), (None, None))
    alias = identity.get('observedTitleAlias') or ''
    rendered = ' '.join(alias.translate({ord('™'): None, ord('®'): None}).casefold().split())
    return (game.get('id') == ROBOCOP and game.get('name') == ROBOCOP_TITLE and game.get('year') == 1993
            and entry.get('kind') == 'official-manual' and entry.get('extractionVersion') == 'pdf-ocr-v1'
            and platform is not None and identity.get('platforms') == [platform]
            and entry.get('rawSha256') == raw_sha and rendered == 'robocop vs. the terminator')


def wacky_sports_manual_title(game, entry, identity, text):
    """Bind both printed Konami titles to the exact issued game family."""
    platform, raw_sha, title = WACKY_SPORTS_MANUALS.get(entry.get('sourceUrl'), (None, None, None))
    return (game.get('id') == WACKY_SPORTS and game.get('name') == WACKY_SPORTS_TITLE and game.get('year') == 1994
            and entry.get('kind') == 'official-manual' and entry.get('extractionVersion') == 'pdf-ocr-v1'
            and platform is not None and identity.get('platforms') == [platform] and entry.get('rawSha256') == raw_sha
            and identity.get('observedTitleAlias') == title and 'Tiny Toon Adventures™' in text
            and (platform != 'SNES' or 'SNS-5Z-USA' in text))


def jet_fusion_release_title(game, entry, identity, text):
    """Bind THQ's shortened launch title to its dated GameCube release notice."""
    return (game.get('id') == JET_FUSION and game.get('name') == JET_FUSION_TITLE and game.get('year') == 2003
            and entry.get('sourceUrl') == JET_FUSION_HOME and entry.get('kind') == 'official-product'
            and entry.get('rawSha256') == '2e0257ae1f9db4d9cef99a57495b779c16a7caf7e5c4fdfdcc5b5b856e1c8a3a'
            and identity.get('platforms') == ['GameCube'] and identity.get('observedTitleAlias') == JET_FUSION_SHORT_TITLE
            and text.count('THQ and Nickelodeon today announced that Jimmy Neutron: Jet Fusion is now available') == 1
            and text.count('In Jimmy Neutron: Jet Fusion for PlayStation 2 and GameCube') == 1)


def developer_scope(game, article, field, raw, values, maintained, *, root):
    """Replay the two manual credit pages and the exact catalog hardware scope."""
    from console_manual_ocr import extract_manual_ocr
    from console_reclassified_profiles import sha
    from console_zelda_original_release import verified_bytes

    if (game.get('id') != JET_FUSION or game.get('name') != JET_FUSION_TITLE or game.get('year') != 2003
            or set(game.get('platforms') or []) != {'GameCube', 'PlayStation 2', 'Game Boy Advance'}
            or field != 'developer' or raw != JET_FUSION_RAW_DEVELOPER or values != ['Krome Studios']
            or not maintained or maintained.get('value') != ', '.join(JET_FUSION_DEVELOPERS)):
        return None
    try:
        proof, = (item for item in maintained['evidence'] if item.get('kind') == JET_FUSION_DEVELOPER)
        if (proof['field'] != field or proof['metadataOnly'] is not True or proof['sourceUrl'] != JET_FUSION_GBA_MANUAL
                or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['fieldSha256'] != sha(raw)
                or proof['sourceValues'] != values or proof['companies'] != JET_FUSION_DEVELOPERS or not proof['basis']):
            return None
        for key, url, expected_sha, identity_page, credit_page, title, credit in JET_FUSION_CREDIT_MANUALS:
            artifact = proof[key]
            if artifact['rawSha256'] != expected_sha or artifact['excerpt'] != credit or artifact['creditPage'] != credit_page:
                return None
            extracted = extract_manual_ocr(verified_bytes(artifact, url, '.pdf', root), [identity_page, credit_page])
            if (title not in extracted['pages'][identity_page-1] or credit not in extracted['pages'][credit_page-1]
                    or extracted['ocr']['pages'][-1] != artifact['reviewedCreditPage']):
                return None
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    return JET_FUSION_DEVELOPERS, [proof]


def publisher_scope(game, article, field, raw, values, maintained, *, root):
    """Keep the original publisher and credit Interplay for its Game Boy release."""
    from console_manual_ocr import extract_manual_ocr
    from console_reclassified_profiles import sha
    from console_zelda_original_release import verified_bytes

    if (game.get('id') != ROBOCOP or game.get('name') != ROBOCOP_TITLE or game.get('year') != 1993
            or set(game.get('platforms') or []) != {'Sega Genesis', 'SNES', 'Game Gear', 'Sega Master System', 'Game Boy'}
            or field != 'publisher' or raw != ROBOCOP_RAW_PUBLISHER or values != ['Virgin Interactive Entertainment']
            or not maintained or maintained.get('value') != ', '.join(ROBOCOP_PUBLISHERS)):
        return None
    try:
        proof, = (item for item in maintained['evidence'] if item.get('kind') == ROBOCOP_PUBLISHER)
        artifact = proof['gameBoyManual']
        if (proof['field'] != field or proof['metadataOnly'] is not True or proof['sourceUrl'] != ROBOCOP_GB_MANUAL
                or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['fieldSha256'] != sha(raw)
                or proof['sourceValues'] != values or proof['companies'] != ROBOCOP_PUBLISHERS or not proof['basis']
                or artifact['rawSha256'] != ROBOCOP_ABBREVIATED_MANUALS[ROBOCOP_GB_MANUAL][1]
                or artifact['creditPage'] != 12 or artifact['excerpt'] != ROBOCOP_GAME_BOY_PUBLISHER_QUOTE):
            return None
        extracted = extract_manual_ocr(verified_bytes(artifact, ROBOCOP_GB_MANUAL, '.pdf', root), [2, 12])
        if ('RoboCop™ vs. The Terminator™ Manual\nGame Boy® Version' not in extracted['pages'][1]
                or ROBOCOP_GAME_BOY_PUBLISHER_QUOTE not in extracted['pages'][11]
                or 'Interplay 17922 Fitch Ave., Irvine, CA 92714' not in extracted['pages'][11]
                or 'Game code ©1994 Interplay Productions.' not in extracted['pages'][11]
                or extracted['ocr']['pages'][-1] != artifact['reviewedCreditPage']):
            return None
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    return ROBOCOP_PUBLISHERS, [proof]


PROFILES = {
    TRUTH_OR_SQUARE: ("SpongeBob's Truth or Square", 2009, {
        **dict.fromkeys(SPONGEBOB_HOME, (
            SPONGEBOB_HOME_RATING, 'recover the formula by solving navigation puzzles and defeating robots with oversized weapons',
            (SPONGEBOB_PUZZLES, 'assortment of giant mallets, clarinets, bubbles'))),
        'PSP': (SPONGEBOB_PSP_RATING, 'find the missing formula through underwater navigation puzzles and robot fights',
                ('as he traverses underwater environments', SPONGEBOB_PUZZLES)),
        'Nintendo DS': (SPONGEBOB_DS_REVIEW, 'revisit memories in side-scrolling stages and use buttons or touch gestures to attack',
                        ('2D sideways scrolling platform game', 'gestures on the touch screen', 'playing through Spongebob’s memories')),
    }, 'Find the missing Krabby Patty formula. On Wii, Xbox 360 and PSP, navigate underwater puzzles and fight robots and mini-bosses '
       'using giant mallets, bubbles and spin attacks. The Nintendo DS game uses side-scrolling stages with attacks also available through touch gestures.'),
    VAN_HELSING: ('Van Helsing', 2004, {
        **dict.fromkeys(VAN_HOME, (VAN_HOME_REVIEW, 'hunt monsters and switch among dual pistols, blades and other weapons midbattle',
                                  ('Van Helsing has dual pistols', 'tojo blades', 'switch weapons in midbattle'))),
        'Game Boy Advance': (VAN_GBA_REVIEW, 'stop Dracula by exploring isometric stages, collecting crucifixes and choosing weapons for bosses',
                             ('an isometric beat-’em-up', 'boss fights at the end of each level',
                              'scattered all over the place')),
    }, 'Hunt supernatural creatures as Van Helsing. On PlayStation 2 and Xbox, swap weapons midbattle and fight with dual pistols and blades. '
       'On Game Boy Advance, explore isometric stages, collect crucifixes and choose weapons for encounters with bosses such as Dracula.'),
    BLADE: ('Blade', 2000, {
        'PlayStation': (BLADE_PS_REVIEW, 'hunt vampires in 3D as Blade and switch between swords and firearms to deal with different enemies',
                        ('vowed to destroy the vampire menace', 'you have a samurai sword', 'third-person action games')),
        'Game Boy Color': (BLADE_GBC_REVIEW, 'fight vampires through brawling, shooting and sword duels in distinct handheld stages',
                           ('Fierce and bloody combat with guns, swords, and fists',
                            "There's also a shooting game and a swordsmanship test.")),
    }, 'On PlayStation, hunt vampires in 3D and switch between a sword and firearms to handle different enemies. '
       'On Game Boy Color, fight bosses in seven side-scrolling stages using three fighting styles.'),
    WACKY_SPORTS: (WACKY_SPORTS_TITLE, 1994, {
        'SNES': (WACKY_SPORTS_SNES, 'qualify in a series of events including the Ice Cream Toss, with up to four players',
                 ('The Qualifying score for each event', 'Hit the targets with ice cream cones!',
                  'Ports #2, #3, and #4 respectively of the SNES')),
        'Game Boy': (WACKY_SPORTS_GB, 'play six Sports Festival events or try two Carnival games, with optional alternating two-player scores',
                     ('This game has two play modes: the Sports Festival and the Carnival',
                      'In 2P play, two players take turns trying for the highest score.')),
    }, 'Qualify in an Olympic-style event circuit including the Ice Cream Toss on SNES. '
       'On Game Boy, compete in six Sports Festival games or try the two Carnival water games.'),
    WOLVERINE: ('Wolverine: Adamantium Rage', 1994, {
        'Sega Genesis': (WOLVERINE_GENESIS_MANUAL, 'follow the clue in a photograph and target a helicopter’s weak points in the Arctic stage',
                         ('helicopter, choose one of its four vulnerable areas', 'photograph--and your hidden past')),
        'SNES': (WOLVERINE_SNES_MANUAL, 'find the Weapon X computer and defeat a required number of enemies to unlock the way forward',
                 ('minimum number of foes', 'get to the laboratory’s central computer')),
    }, 'Investigate Wolverine’s past. On Sega Genesis, follow a clue in a photograph and fight a helicopter in the Arctic. '
       'On SNES, find the laboratory computer and meet minimum enemy counts to unlock the next level.'),
    JET_FUSION: (JET_FUSION_TITLE, 2003, {
        'GameCube': (JET_FUSION_HOME, 'travel through altered versions of Retroville to rescue Jet Fusion and restore the town',
                     ('Retroville is accidentally converted into an Asian village', 'through these worlds to rescue Jet Fusion')),
        'PlayStation 2': (JET_FUSION_PS2_MANUAL, 'work through five virtual worlds to save the captured Jet Fusion',
                          ('complete goals across five different virtual worlds', 'Create the Pulse Light Ray')),
        'Game Boy Advance': (JET_FUSION_GBA_MANUAL, 'help Jet Fusion stop Calamitous and find three parts per world to unlock the minigame and boss',
                             ('help Jet Fusion stop the evil Professor Calamitous',
                              'Jimmy must find three Invention Parts in each of the four worlds')),
    }, 'On GameCube and PlayStation 2, explore virtual worlds to rescue Jet Fusion and restore Retroville. '
       'On Game Boy Advance, team up with Jet, gather three invention parts per world, and clear the minigame and boss.'),
    ROBOCOP: (ROBOCOP_TITLE, 1993, {
        'Sega Genesis': (ROBOCOP_GENESIS_MANUAL, 'rescue hostages and glide between buildings to reach the OCP computer',
                         ('Prime Directive: Rescue the hostages', 'Use the wires to glide from building to building')),
        'SNES': (ROBOCOP_SNES_MANUAL, 'fight through stages, gather temporary power-ups, and use Smart Bombs to clear enemies',
                 ('Some power-ups only appear after you destroy', 'will remove all of RoboCop’s enemies on the screen')),
        'Game Gear': (ROBOCOP_GG_MANUAL, 'collect shields and weapons through stages leading to Skynet’s core',
                      ('destroy Skynet’s CPU core and save mankind', 'RoboCop will be invulnerable as long')),
        'Sega Master System': (ROBOCOP_SMS_MANUAL, 'climb ladders and chains and travel along overhead cables to reach Skynet',
                               ('movimentar pelos cabos superiores', 'quiser salvar a humanidade, ele devera destruir o CPU de Skynet')),
        'Game Boy': (ROBOCOP_GB_MANUAL, 'time jumps through laser walls and shoot wall targets to open floors',
                     ('jump through the walls when they blink off', 'shoot the target on the nearby wall')),
    }, 'Destroy Skynet. Rescue hostages on Sega Genesis, collect Smart Bombs on SNES, collect shields on Game Gear, '
       'climb chains and use overhead cables on Sega Master System, and time jumps through laser walls on Game Boy.'),
}


def source_scope(identity, platform):
    if identity in {WOLVERINE, ROBOCOP, WACKY_SPORTS}:
        return 'supplemental-official-manual', [platform]
    if identity == JET_FUSION:
        return ('supplemental-official-product' if platform == 'GameCube' else 'supplemental-official-manual'), [platform]
    if identity != TRUTH_OR_SQUARE or platform == 'Nintendo DS':
        return 'supplemental-published-review', VAN_HOME if identity == VAN_HELSING and platform in VAN_HOME else [platform]
    return 'supplemental-official-product', SPONGEBOB_HOME if platform in SPONGEBOB_HOME else [platform]


def scoped_objective(identity, value):
    if identity == TRUTH_OR_SQUARE:
        return (all(device in value for device in ('wii', 'xbox 360', 'psp', 'nintendo ds'))
                and 'formula' in value
                and any(word in value for word in ('side-scroll', 'side scroll', 'touch', 'stylus')))
    if identity == VAN_HELSING:
        return (('playstation 2' in value or 'ps2' in value) and 'xbox' in value
                and ('game boy advance' in value or 'gba' in value) and 'isometric' in value
                and any(word in value for word in ('monster', 'dracula', 'boss'))
                and any(word in value for word in ('weapon', 'pistols', 'blades')))
    if identity == WOLVERINE:
        return ('genesis' in value and any(hw in value for hw in ('snes', 'super nes', 'super nintendo'))
                and any(word in value for word in ('arctic', 'helicopter', 'photograph', 'dead man’s land'))
                and any(word in value for word in ('enemy count', 'number of enemies', 'required number', 'minimum', 'enough enemies')))
    if identity == JET_FUSION:
        return ('gamecube' in value and ('playstation 2' in value or 'ps2' in value)
                and ('game boy advance' in value or 'gba' in value) and 'rescue jet' in value
                and ('invention part' in value or 'invention pieces' in value)
                and any(word in value for word in ('minigame', 'mini-game', 'mini game')))
    if identity == ROBOCOP:
        return (all(word in value for word in ('genesis', 'game gear', 'master system', 'game boy', 'skynet'))
                and ('snes' in value or 'super nintendo' in value) and 'hostage' in value and 'laser' in value
                and any(word in value for word in ('smart bomb', 'power-up', 'powerup'))
                and any(word in value for word in ('cable', 'chain', 'ladder')))
    if identity == WACKY_SPORTS:
        return (('snes' in value or 'super nes' in value or 'super nintendo' in value)
                and 'game boy' in value and 'event' in value and 'carnival' in value
                and any(word in value for word in ('ice cream', 'four courses', 'olympic')))
    return (identity == BLADE and ('playstation' in value or 'ps1' in value)
            and ('game boy color' in value or 'gbc' in value) and 'vampir' in value
            and ('side-scroll' in value or 'side scroll' in value or ('brawl' in value and 'duel' in value))
            and any(word in value for word in ('3d', 'third-person', 'sword', 'weapon')))
