"""Establish separate, source-bound mechanics for a catalog profile with multiple original games."""
from __future__ import annotations

import re

import console_armorines_variants as armorines
import console_rodea_variants as rodea
import console_tak_variants as tak
import console_dreamworks_original_variants as dreamworks
import console_ferrari_flintstones_variants as ferrari_flintstones
import console_thq_adaptations as thq
import console_licensed_adaptations as licensed
import console_licensed_original_variants as licensed_original
import console_licensed_print_variants as licensed_print
import console_racing_port_variants as racing_ports
import console_transformers_prime_sources as transformers
from console_reclassified_profiles import archived_text, sha

ANIMANIACS = 'wikidata-Q2709518'
DR_FRANKEN = 'wikidata-Q5304099'
PINK_HOLLYWOOD = 'wikidata-Q10349861'
BUBBLE_BOBBLE_PART_2 = 'wikidata-Q4982197'
TOM_JERRY = 'wikidata-Q22019772'
SCOOBY_CREEP_CAPERS = 'wikidata-Q1860996'
SCOOBY_CYBER_CHASE = 'wikidata-Q7434364'
CYBER_CHASE_GBA_MANUAL = 'https://www.videogamemanual.com/gba/Scooby-Doo%20and%20the%20Cyber%20Chase%20%28USA%29.pdf'
CYBER_CHASE_PLAYSTATION = 'https://psxdatacenter.com/games/U/S/SLUS-01396.html'
AVATAR_BURNING_EARTH = 'wikidata-Q2599198'
AVATAR_BURNING_HOME = ['PlayStation 2', 'Wii']
LAST_AIRBENDER = 'wikidata-Q3234659'
XMEN_DESTINY = 'wikidata-Q3078082'
X_MEN_HOME = ['PlayStation 3', 'Wii', 'Xbox 360']
THOR = 'wikidata-Q1057317'
THOR_HOME = ['PlayStation 3', 'Wii', 'Xbox 360']
THOR_LAUNCH = 'https://www.actionfigureinsider.com/sega-thor-god-of-thunder-video-game-5-platforms/'
THOR_DS = 'https://www.nintendolife.com/reviews/2011/06/thor_god_of_thunder_ds'
THOR_3DS = 'https://www.nintendolife.com/reviews/2011/10/thor_god_of_thunder_3ds'
DINO_THUNDER = 'wikidata-Q11888796'
DINO_THUNDER_HOME = ['GameCube', 'PlayStation 2']
DINO_THUNDER_HOME_SOURCE = 'https://www.gamespot.com/articles/power-rangers-dino-thunder-e3-2004-preshow-first-look/1100-6096583/'
DINO_THUNDER_GBA = 'https://rwemulator.com/games/power-rangers-dino-thunder-us'
SPONGEBOB_DUTCHMAN = 'wikidata-Q7578980'
YELLOW_AVENGER = 'wikidata-Q2907892'
YELLOW_AVENGER_PSP_RELEASE = (
    'https://web.archive.org/web/20230326042029id_/https://www.finanzen.at/nachrichten/aktien/'
    'spongebob-squarepantstm-comes-to-the-psptm-system-for-the-first-time-with-the-debut-of-thqs-'
    'spongebob-squarepantstm-the-yellow-avenger-1000086058'
)
YELLOW_AVENGER_PSP_MODE = 'thq-yellow-avenger-psp-multiplayer'
YELLOW_AVENGER_PSP_MODE_QUOTE = (
    'The game features a robust single-player experience in addition to a multiplayer mode '
    'that takes advantage of the unique multiplayer capabilities of the PSP.'
)
SMUGGLERS_RUN = 'wikidata-Q2311323'
URBAN_STRIKE = 'wikidata-Q1854477'
URBAN_STRIKE_STUDIO = 'archived-urban-strike-original-development-credits-v1'
URBAN_STRIKE_PLATFORMS = ['SNES', 'Game Gear', 'Game Boy', 'Sega Genesis']
URBAN_STRIKE_RAW_DEVELOPER = 'Granite Bay Software<br>Foley Hi-Tech<br>[[THQ]] (ports)'
URBAN_STRIKE_DEVELOPERS = ['Granite Bay Software', 'Foley Hi-Tech', 'Borta (Game Gear, Game Boy)']
URBAN_STRIKE_GENESIS = 'https://bdjogos.com.br/manuais/807-urban-strike-the-sequel-to-jungle-strike-mega-drive-manual-usa.pdf'
URBAN_STRIKE_SNES = 'https://www.gamesdatabase.org/Media/SYSTEM/Nintendo_SNES/manual/Formated/Urban_Strike_-_1995_-_Electronic_Arts.pdf'
URBAN_STRIKE_GEAR_CREDITS = 'https://www.smspower.org/Credits/UrbanStrike-GG'
URBAN_STRIKE_BOY_CREDITS = 'https://www.mobygames.com/game/5780/urban-strike/credits/gameboy/'
KIND = 'archived-dr-franken-studio-credit-v1'
PINK_STUDIO_CREDITS = 'archived-pink-hollywood-studio-credits-v1'
BUBBLE_BOBBLE_STUDIO = 'archived-bubble-bobble-part-2-developer-v1'
STUDIO_HISTORY = 'https://gdri.smspower.org/wiki/index.php/Motivetime'
SNES_CREDIT = 'https://snescentral.com/article.php?id=0188'
PINK_GENESIS_CREDIT = 'https://backlodge.games/games/pink-goes-to-hollywood'
PINK_SNES_CREDIT = 'https://openretro.org/snes/pink-goes-to-hollywood'
BUBBLE_BOBBLE_NES_CREDIT = 'https://www.gamesdatabase.org/game/nintendo-nes/bubble-bobble-part-2'
BUBBLE_BOBBLE_GB_CREDIT = 'https://www.gamesdatabase.org/game/nintendo-game-boy/bubble-bobble-part-2'
BUBBLE_BOBBLE_ITL_HISTORY = 'https://gdri.smspower.org/wiki/index.php/ITL'
_DR_FRANKEN_RAW_DEVELOPER = '[[Elite Systems]] <br> MotiveTime (SNES)'
_PINK_RAW_DEVELOPER = '{{plainlist}}\n* HeadGames (Genesis)\n* [[Manley & Associates]] (SNES)\n{{endplainlist}}'
_BUBBLE_BOBBLE_RAW_DEVELOPER = 'ITL Co., Ltd.<br>[[OLM, Inc.|OLM]]{{efn|Game Boy version developed by Taito and OLM}}'
BUBBLE_BOBBLE_NES_MULTIPLAYER = 'taito-original-nes-two-player-mode'
_BUBBLE_BOBBLE_NES_MODE_QUOTE = 'In 2-Player mode, each'
SMUGGLERS_PS2_MANUAL = 'https://www.videogamemanual.com/PS2/Smuggler%27s%20Run%20%28USA%29.pdf'
SMUGGLERS_GBA_MANUAL = 'https://www.videogamemanual.com/gba/Smuggler%27s%20Run%20%28USA%29.pdf'
SMUGGLERS_PLAYSTATION_MULTIPLAYER = 'rockstar-playstation-2-turf-war-player-count'
SMUGGLERS_PLAYSTATION_MODE_QUOTE = 'AVAILABLE FOR ONE PLAYER OR TWO.'
_ANIMANIACS_MANUALS = {
    'SNES': (
        'https://www.gamesdatabase.org/Media/SYSTEM/Nintendo_SNES/manual/Formated/Animaniacs_-_1994_-_Konami.pdf',
        'script recovery', (
            'find and deliver the completed script to him pronto',
            'rescue them from the Water Tower during the Warner Bros. Studio screen',
        ),
    ),
    'Sega Genesis': (
        'https://www.gamesdatabase.org/Media/SYSTEM/Sega_Genesis/Manual/formated/Animaniacs_-_Konami.pdf',
        'movie memorabilia', (
            'various items used in movies from Warner Bros.',
            'YAKKO: Pushes and pulls movable wooden boxes.',
            'This is a single-player game.',
        ),
    ),
    'Game Boy': (
        'https://www.thegameisafootarcade.com/wp-content/uploads/2017/03/Animaniacs-Game-Manual.pdf',
        'movie memorabilia', (
            'items used in movies from the Warner Bros. Studio',
            'Yakko: Move an object, such as a box.',
        ),
    ),
}
_DR_FRANKEN_MANUALS = {
    'Game Boy': (
        'https://www.thegameisafootarcade.com/wp-content/uploads/2017/03/Dr.-Franken-Game-Manual.pdf',
        'castle recovery', (
            'take them to the Doctor’s abandoned laboratory',
            'The castle’s 230 rooms are laid out on seven differ-',
        ),
    ),
    'SNES': (
        'https://www.gamesdatabase.org/Media/SYSTEM/Nintendo_SNES/Manual/formated/Adventures_Of_Dr._Franken,_The_-_1993_-_DTMC.pdf',
        'worldwide parcel recovery', (
            'Franky must piece together the misdirected parcels',
            'When all four sections have been collected, Franky must head towards',
            'Each level is played against the clock.',
        ),
    ),
}
_PINK_MANUALS = {
    'SNES': (
        'https://www.gamesdatabase.org/Media/SYSTEM/Nintendo_SNES/Manual/formated/Pink_Goes_To_Hollywood_-_1993_-_Tecmagik.pdf',
        'house with mice and movie sets', (
            'other movie sets, while avoiding the huge, snarly mice.',
            'Jump on surly cast members',
        ),
    ),
    'Sega Genesis': (
        'https://segaretro.org/images/9/93/Pink_Goes_to_Hollywood_MD_US_Manual.pdf',
        'seven movie sets with sound stages', (
            'Explore a giant room for the hidden doors to seven',
            'trapped in a tricky sound stage.',
            'Floats you up to a higher stage.',
        ),
    ),
}
_BUBBLE_BOBBLE_MANUALS = {
    'NES': (
        'https://www.gamesdatabase.org/Media/SYSTEM/Nintendo_NES/Manual/formated/Bubble_Bobble_-_Part_2_-_1993_-_Taito.pdf',
        'rescue Judy from the Skull Brothers', (
            'kidnapped by the Skull Brothers',
            'defeat all enemies on a stage before you can move to a new one',
            'Blow bubbles at foes to trap them inside',
        ),
    ),
    'Game Boy': (
        'https://www.thegameisafootarcade.com/wp-content/uploads/2017/03/Bubble-Bobble-Part-2-Game-Manual.pdf',
        'clear four groups of stages with passwords', (
            'Password option with the Select button',
            'a new stage until all enemies in the current stage are defeated.',
            'You can trap an enemy in a bubble, then pop it with your spines to defeat him.',
        ),
    ),
}
_TOM_JERRY_MANUALS = {
    'Sega Master System': (
        'https://www.gamesdatabase.org/Media/SYSTEM/Sega_Master_System/Manual/formated/Tom_And_Jerry_-_The_Movie_-_Sega.pdf',
        'catch Jerry through six stages', ('em 6 fases do jogo, cada uma com seus perigos.', 'Fase 5: Montanha Escarpada'),
    ),
    'Game Gear': (
        'https://www.gamesdatabase.org/Media/SYSTEM/Sega_Game_Gear/Manual/formated/Tom_And_Jerry_-_The_Movie_-_1993_-_Sega.pdf',
        'recover the treasure map through five stages', ('Tom has to chase Jerry through five', 'Stage 5: The Labyrinth'),
    ),
}
_SCOOBY_CREEP_CAPERS_RELEASES = {
    'Nintendo 64': (
        'https://web.archive.org/web/20010210235911id_/http://www.thq.com/About/PressReleases/press-247.asp',
        'four episodes including the Black Knight',
        ('The Black Knight and The Snow Ghost', 'classic episodes plus one never before seen adventure'),
    ),
    'Game Boy Color': (
        'https://web.archive.org/web/20040416010548id_/http://www.thq.com/Corporate/PressReleases/press-265.asp',
        'solve the jewel theft in the Jekyll mansion',
        ('Daphne on the trail of a jewel thief', 'friends through a creepy mansion and Jekyl Labs'),
    ),
}
_CYBER_CHASE_RELEASES = {
    'Game Boy Advance': (
        CYBER_CHASE_GBA_MANUAL,
        'find the snack boxes, identify the culprit and assemble the Magna Bar in the arcade',
        ('figure out who unleashed the Phantom Virus.',
         'Escape each level by finding the box of Scooby Snacks',
         'looking for the four pieces of the Magna Bar.'),
    ),
    'PlayStation': (
        CYBER_CHASE_PLAYSTATION,
        'advance through stages from the control room and defeat the Phantom Virus at the amusement park',
        ('Each area alternates between Shaggy and Scooby as the character being controlled.',
         'defending themselves by collecting and flinging pies at their enemies.',
         'the final stage where the ultimate showdown with the Phantom Virus takes place.'),
    ),
}
_SPONGEBOB_DUTCHMAN_RELEASES = {
    'PlayStation 2': (
        'https://web.archive.org/web/20040416015149id_/http://www.thq.com/Corporate/PressReleases/press-510.asp',
        'seek treasure by completing challenges across six worlds',
        ('SpongeBob must seek out lost treasures that have been scattered throughout Bikini Bottom',
         'six worlds with multiple challenges per level'),
    ),
    'GameCube': (
        'https://web.archive.org/web/20040416011403id_/http://www.thq.com/Corporate/PressReleases/press-523.asp',
        'seek treasure across worlds with multiple challenges per level',
        ('players must seek out lost treasures that have been scattered throughout Bikini Bottom in order to lift the curse',
         'huge worlds with multiple challenges per level'),
    ),
    'Game Boy Advance': (
        ('https://www.nintendo.com/en-gb/Games/Game-Boy-Advance/'
         'SpongeBob-SquarePants-Revenge-of-the-Flying-Dutchman-267332.html'),
        'use bubble abilities and find keys to the pirate’s treasure across eleven levels',
        ("track down the keys to the ghostly pirate's treasure", 'trek across 11 levels',
         'Float Bubbles to reach up high; Strong Bubbles to bash down walls'),
    ),
}
_AVATAR_BURNING_RELEASES = {
    **dict.fromkeys(AVATAR_BURNING_HOME, (
        'https://www.einpresswire.com/article/56324342/the-number-one-nickelodeon-video-game-in-2006-a-returns-in-thq-s-avatar-the-last-airbender-the-burning-earth',
        'defend the Earth Kingdom city against the Fire Nation in the second-season campaign',
        ('restore balance in the war-torn Earth Kingdom city', 'new flying levels while playing as Momo and Appa'),
    )),
    'Xbox 360': (
        'https://manuals.plus/m/18af0a390453e81de468f649a29d888450bc8474c7fb68d0d4a858cf7547656d',
        'seek an earthbending teacher and switch characters to fight enemies and solve puzzles',
        ('Aang can find a Master Earthbender to teach him', 'Try switching characters when fighting enemies and when completing puzzles.'),
    ),
    'Nintendo DS': (
        'https://www.honestgamers.com/6590/ds/avatar-the-last-airbender-the-burning-earth/review.html',
        'set out to train in earthbending and fight in separate encounter arenas',
        ('off to train in the ways of Earthbending', 'you’ll be warped to a ‘fighting arena’'),
    ),
    'Game Boy Advance': (
        'https://www.familyfriendlygaming.com/Reviews/2007/Review%20Avatar%20the%20Last%20Airbender%20The%20Burning%20Earth%20GBA.html',
        'fight enemies and solve puzzles with character-specific powers to clear levels and earn better times',
        ('The faster a level is beaten the better score.', 'The solution to the puzzles are one of the special'),
    ),
}
_LAST_AIRBENDER_RELEASES = {
    'Wii': (
        'https://www.awn.com/news/thq-brings-m-night-shyamalans-last-airbender-nintendo',
        'pursue the Avatar as Zuko alongside playable Blue Spirit and Aang stages with motion-controlled bending',
        ('embarks on a personal quest to capture the Avatar', 'Utilizing the Wii Remote and Nunchuk'),
    ),
    'Nintendo DS': (
        'https://www.cheatcc.com/articles/the-last-airbender-review-for-nintendo-ds-ds/',
        'alternate between capturing the Avatar and protecting Aang’s community, using stylus-controlled bending puzzles',
        ('His goal is to avoid being captured and protect his community',
         'the entire game is played with the stylus and the L button'),
    ),
}
_XMEN_RELEASES = {
    **dict.fromkeys(X_MEN_HOME, (
        'https://investor.activision.com/news-releases/news-release-details/take-control-your-mutant-fate-x-mentm-destiny',
        'choose one of three young mutants and develop powers while taking sides in the mutant conflict',
        ('X-Men Destiny gives players three all-new mutants from which to pick',
         'alliances they forge determine which side of the mutant cause will reign supreme'),
    )),
    'Nintendo DS': (
        'https://www.mobygames.com/game/90544/x-men-destiny/',
        'develop Samuel Kamerhe’s mutant powers and choose his side in the conflict',
        ('players control the fate of Samuel Kamerhe', 'customize the path and powers of their character'),
    ),
}
_THOR_RELEASES = {
    **dict.fromkeys(('PlayStation 3', 'Xbox 360'), (
        THOR_LAUNCH, 'save Asgard with hammer combos, ranged throws and grappling attacks',
        ('players battle to save Thor’s home world of Asgard from destruction',
         'with melee combos, ranged hammer throws', 'Using grappling points and multiple strategies'),
    )),
    'Wii': (
        THOR_LAUNCH, 'command elemental attacks with motion controls and clear dedicated flight levels',
        ('controllers to command Thor’s hammer and elemental powers', 'dedicated flight levels'),
    ),
    'Nintendo DS': (
        THOR_DS, 'battle through side-scrolling levels to stop the invasion and the awakened Mangog',
        ('destroy the source of the invasion, Frostgrinder', 'powerful demon, Mangog'),
    ),
    'Nintendo 3DS': (
        THOR_3DS, 'fight across five worlds using button combos and touchscreen storm powers',
        ('travelling through 16 levels and five of the nine Norse worlds',
         'opens up touch screen ‘Storm Powers’', 'Circle Pad and tap A to summon lightning'),
    ),
}
_DINO_THUNDER_RELEASES = {
    **dict.fromkeys(DINO_THUNDER_HOME, (
        DINO_THUNDER_HOME_SOURCE, 'pilot Dino Zords through free-roaming missions to stop Mesogog',
        ('developing the game for the PlayStation 2 and GameCube', 'free-roaming worlds',
         'control 18 different zords'),
    )),
    'Game Boy Advance': (
        DINO_THUNDER_GBA, 'play individual Rangers in side-scrolling battles and collect Dino Claws to summon their Zords',
        ('the objective of defeating five Red T-Drones', 'Collect ten Dino Claws to fill the counter',
         'the first Black Ranger route puzzle'),
    ),
}
PROFILES = {
    **dreamworks.PROFILES,
    **ferrari_flintstones.PROFILES,
    **licensed_original.PROFILES,
    **licensed_print.PROFILES,
    **racing_ports.PROFILES,
    **tak.PROFILES,
    **thq.PROFILES,
    **licensed.PROFILES,
    armorines.GAME_ID: (armorines.TITLE, 1999, armorines.VARIANTS, armorines.DESCRIPTION),
    transformers.GAME_ID: (transformers.TITLE, 2012, transformers.EDITIONS, transformers.DESCRIPTION),
    rodea.GAME_ID: (rodea.TITLE, 2015, rodea.EDITIONS, rodea.DESCRIPTION),
    AVATAR_BURNING_EARTH: ('Avatar: The Last Airbender – The Burning Earth', 2007, _AVATAR_BURNING_RELEASES,
        'In the home-console campaign, help defend the Earth Kingdom city from the Fire Nation while Aang learns '
        'earthbending. The Xbox 360 manual documents switching characters during fights and puzzles. On Nintendo DS, '
        'pursue earthbending training and fight in separate encounter arenas. On Game Boy Advance, use different '
        'characters’ powers to solve puzzles and clear stages quickly for a better grade.'),
    LAST_AIRBENDER: ('The Last Airbender', 2010, _LAST_AIRBENDER_RELEASES,
        'On Wii, pursue the Avatar as Zuko while playing Aang and Blue Spirit levels with motion-controlled '
        'airbending and firebending. On Nintendo DS, play both Zuko’s capture mission and Aang’s defense against '
        'the Fire Nation, using the stylus for movement and bending puzzles.'),
    XMEN_DESTINY: ('X-Men: Destiny', 2011, _XMEN_RELEASES,
        'Select one of three young mutants on PlayStation 3, Xbox 360 or Wii and build their powers while choosing '
        'allegiances. On Nintendo DS, play as Samuel Kamerhe, develop either close-range or ranged attacks, and '
        'complete missions while choosing between the X-Men and the Brotherhood.'),
    THOR: ('Thor: God of Thunder', 2011, _THOR_RELEASES,
        'On PlayStation 3 and Xbox 360, save Asgard with hammer throws, combos and grappling attacks. On Wii, '
        'use motion controls to wield the hammer and fly through dedicated stages. On Nintendo DS, fight through '
        'side-scrolling stages to stop Mangog. On Nintendo 3DS, fight across five worlds and trigger storm powers '
        'on the touchscreen.'),
    DINO_THUNDER: ('Power Rangers Dino Thunder', 2004, _DINO_THUNDER_RELEASES,
        'On PlayStation 2 and GameCube, pilot Dino Zords through open missions to stop Mesogog. On Game Boy '
        'Advance, fight as the individual Rangers, collect Dino Claws to call their Zords, and solve route puzzles '
        'with the Black Ranger.'),
    ANIMANIACS: ('Animaniacs', 1994, _ANIMANIACS_MANUALS,
        'The catalog profile intentionally spans both original games released under the exact name Animaniacs. '
        'The SNES script-recovery game and the Sega Genesis movie-memorabilia game have distinct objectives. '
        'The Game Boy cartridge adapts the movie-memorabilia game.'),
    DR_FRANKEN: ('Dr. Franken', 1992, _DR_FRANKEN_MANUALS,
        'The catalog profile intentionally spans Dr. Franken for Game Boy and The Adventures of Dr. Franken for SNES. '
        'On Game Boy, Franky searches a castle for Bitsy’s parts and brings them to the laboratory. '
        'On SNES, he collects four pieces of each missing parcel in timed stages around the world before returning to Transylvania.'),
    PINK_HOLLYWOOD: ('Pink Goes to Hollywood', 1993, _PINK_MANUALS,
        'TecMagik published separate Pink Goes to Hollywood cartridges. On SNES, Pink avoids mice in the house '
        'while finding doors into movie sets and jumps on cast members there. On Sega Genesis, he finds seven movie sets '
        'and dodges sandbags and moving cameras on their sound stages. Both manuals describe solo play and Pink’s audition.'),
    BUBBLE_BOBBLE_PART_2: ('Bubble Bobble Part 2', 1993, _BUBBLE_BOBBLE_MANUALS,
        'Taito sold distinct NES and Game Boy cartridges under the same English title. Both require defeating the enemies '
        'in each stage using bubbles. On NES, Bubby and Bobby rescue Judy from the Skull Brothers. The Game Boy '
        'manual documents its own four groups of stages and password progression.'),
    TOM_JERRY: ('Tom and Jerry: The Movie', 1992, _TOM_JERRY_MANUALS,
        'The Sega Master System game sends Tom after Jerry across six stages while avoiding Jerry’s traps. '
        'On Game Gear, Tom chases Jerry through five stages to reclaim a stolen treasure map and reach the treasure first.'),
    SCOOBY_CREEP_CAPERS: ('Scooby-Doo! Classic Creep Capers', 2000, _SCOOBY_CREEP_CAPERS_RELEASES,
        'THQ released two different games as Scooby-Doo! Classic Creep Capers. The Nintendo 64 cartridge includes '
        'three episodes and an original adventure, featuring opponents such as the Black Knight and Snow Ghost. '
        'The Game Boy Color cartridge follows a jewel thief to a mansion and Jekyl Labs in an adaptation of Nowhere to Hyde.'),
    SCOOBY_CYBER_CHASE: ('Scooby-Doo and the Cyber Chase', 2001, _CYBER_CHASE_RELEASES,
        'Both releases send the gang into cyberspace to stop the Phantom Virus. On Game Boy Advance, collect snack boxes '
        'to clear levels, gather clues to identify the culprit and rebuild the Magna Bar in an arcade. On PlayStation, '
        'alternate Scooby and Shaggy across platforming stages, throw pies at enemies and confront the virus in an amusement park.'),
    SPONGEBOB_DUTCHMAN: ('SpongeBob SquarePants: Revenge of the Flying Dutchman', 2002, _SPONGEBOB_DUTCHMAN_RELEASES,
        'THQ released the BigSky Interactive home-console game and the Vicarious Visions Game Boy Advance game with the same title and overarching treasure hunt. '
        'On PlayStation 2 and GameCube, search Bikini Bottom for lost treasures to lift the curse, completing several challenges per world. '
        'In the Game Boy Advance game, find keys to the ghost pirate’s treasure across eleven levels by using bubble abilities. '
        'Keep the original home console challenges separate from the handheld keys and bubble mechanics.'),
}


def normalized(text):
    return ' '.join(text.split())


def verified_variants(game, sources):
    """Bind each cartridge manual to its own normalized hardware and gameplay excerpts."""
    profile = PROFILES.get(game.get('id'))
    if not profile:
        return None
    name, year, hardware_sources, _ = profile
    expected_hardware = tak.DEVICES_WITH_REISSUE.get(game.get('id'), set(hardware_sources))
    if (game.get('name') != name or game.get('year') != year
            or set(game.get('platforms') or ()) != expected_hardware):
        return None
    original = []
    for platform, (url, gameplay, excerpts) in hardware_sources.items():
        source_scope = [platform]
        if game['id'] == armorines.GAME_ID:
            source_kind = armorines.known_source_kind(platform)
        elif game['id'] == transformers.GAME_ID:
            source_kind = 'supplemental-published-review'
            if platform in transformers.NOW_PRODUCTION_EDITIONS:
                source_scope = transformers.NOW_PRODUCTION_EDITIONS
        elif game['id'] == rodea.GAME_ID:
            source_kind = 'supplemental-official-product' if platform == 'Wii' else 'supplemental-published-review'
            if platform in rodea.UPDATED_DEVICES:
                source_scope = rodea.UPDATED_DEVICES
        elif game['id'] in tak.PROFILES:
            source_kind, source_scope = tak.source_scope(game['id'], platform)
        elif game['id'] in thq.PROFILES:
            source_kind, source_scope = thq.source_scope(game['id'], platform)
        elif game['id'] in licensed.PROFILES:
            source_kind, source_scope = licensed.source_scope(game['id'], platform)
        elif game['id'] in dreamworks.PROFILES:
            source_kind, source_scope = dreamworks.source_scope(game['id'], platform)
        elif game['id'] in ferrari_flintstones.PROFILES:
            source_kind, source_scope = ferrari_flintstones.source_scope(game['id'], platform)
        elif game['id'] in licensed_original.PROFILES:
            source_kind, source_scope = licensed_original.source_scope(game['id'], platform)
        elif game['id'] in licensed_print.PROFILES:
            source_kind, source_scope = licensed_print.source_scope(game['id'], platform)
        elif game['id'] in racing_ports.PROFILES:
            source_kind, source_scope = racing_ports.source_scope(game['id'], platform)
        elif game['id'] == AVATAR_BURNING_EARTH:
            if platform in AVATAR_BURNING_HOME:
                source_kind, source_scope = 'supplemental-official-product', AVATAR_BURNING_HOME
            else:
                source_kind = 'supplemental-official-manual' if platform == 'Xbox 360' else 'supplemental-published-review'
        elif game['id'] == LAST_AIRBENDER:
            source_kind = 'supplemental-official-product' if platform == 'Wii' else 'supplemental-published-review'
        elif game['id'] == XMEN_DESTINY:
            source_kind = 'supplemental-official-product'
            if platform in X_MEN_HOME:
                source_scope = X_MEN_HOME
        elif game['id'] == THOR:
            source_kind = 'supplemental-published-review'
            if platform in THOR_HOME:
                source_kind, source_scope = 'supplemental-official-product', THOR_HOME
        elif game['id'] == DINO_THUNDER:
            source_kind = 'supplemental-published-review'
            if platform in DINO_THUNDER_HOME:
                source_scope = DINO_THUNDER_HOME
        elif game['id'] in {SCOOBY_CREEP_CAPERS, SPONGEBOB_DUTCHMAN}:
            source_kind = 'supplemental-official-product'
        elif game['id'] == SCOOBY_CYBER_CHASE and platform == 'PlayStation':
            source_kind = 'supplemental-published-review'
        else:
            source_kind = 'supplemental-official-manual'
        matches = [source for source in sources if source.get('kind') == source_kind
                   and source.get('url') == url and source.get('platformScope') == source_scope]
        if url == tak.CHALLENGE_HOME_REVIEW:
            matches = [source for source in matches if source.get('supplementalSourceId') == tak.CHALLENGE_HOME_REVIEW_ID]
        if url == licensed_original.VAN_HOME_REVIEW:
            matches = [source for source in matches if source.get('supplementalSourceId') == licensed_original.VAN_HOME_SOURCE_ID]
        if url == licensed.SIMPSONS_HIGH_REVIEW:
            matches = [source for source in matches if source.get('supplementalSourceId') == 'bbbbafae33955a239fe9172d']
        if url == licensed.CROUCHING_TIGER_HOME_REVIEW:
            matches = [source for source in matches if source.get('supplementalSourceId') == licensed.CROUCHING_TIGER_HOME_REVIEW_ID]
        if url == licensed.HERCULES_N64:
            matches = [source for source in matches if source.get('supplementalSourceId') == licensed.HERCULES_N64_REVIEW_ID]
        if url in licensed.WWF_RELEASED_REVIEW_IDS:
            matches = [source for source in matches if source.get('supplementalSourceId') == licensed.WWF_RELEASED_REVIEW_IDS[url]]
        if url in {licensed.JUSTICE_PSP, licensed.JUSTICE_XBOX}:
            source_id = licensed.JUSTICE_PSP_SOURCE_ID if url == licensed.JUSTICE_PSP else licensed.JUSTICE_XBOX_SOURCE_ID
            matches = [source for source in matches if source.get('supplementalSourceId') == source_id]
        if len(matches) != 1:
            return None
        source, = matches
        digest = source.get('sourceSha256') or ''
        proof = source.get('manifestEntrySha256') or ''
        if (not re.fullmatch(r'[0-9a-f]{64}', digest) or not re.fullmatch(r'[0-9a-f]{64}', proof)
                or not all(excerpt in normalized(source['text']) for excerpt in excerpts)):
            return None
        original.append({'platform': platform, 'gameplay': gameplay, 'sourceUrl': url,
                         'sourceSha256': digest, 'manifestEntrySha256': proof, 'excerpts': list(excerpts)})
    return original


def description(identity, variants):
    """Summarize the verified variant relationship for the structured reviewer."""
    return {'url': variants[0]['sourceUrl'], 'field': 'Verified scope of original game variants',
            'kind': 'prior-reviewed-variant-scope', 'metadataOnly': True, 'text': PROFILES[identity][3]}


def scoped_objective(identity, objective):
    """Require the distinct release scope to survive in the shared database annotation."""
    value = normalized(objective).casefold()
    snes = 'snes' in value or 'super nintendo' in value
    if identity == DR_FRANKEN:
        return snes and all(word in value for word in ('game boy', 'castle', 'parcel', 'bitsy'))
    if identity == PINK_HOLLYWOOD:
        return snes and 'genesis' in value and ('mice' in value or 'mouse' in value) and 'sound stage' in value
    if identity == BUBBLE_BOBBLE_PART_2:
        return ('nes' in value and 'game boy' in value and 'judy' in value and 'bubble' in value
                and ('stage' in value or 'password' in value))
    if identity == TOM_JERRY:
        describes_map = 'treasure map' in value or ('stolen map' in value and 'treasure' in value)
        return describes_map and all(part in value for part in ('master system', 'game gear', 'jerry'))
    if identity == SCOOBY_CREEP_CAPERS:
        return (('nintendo 64' in value or 'n64' in value) and 'game boy color' in value and 'jewel' in value
                and any(part in value for part in ('black knight', 'snow ghost', 'episode', 'four adventures', '4 adventures')))
    if identity == SPONGEBOB_DUTCHMAN:
        return (('playstation 2' in value or 'ps2' in value) and 'gamecube' in value
                and ('game boy advance' in value or 'gba' in value)
                and all(word in value for word in ('treasure', 'curse', 'keys', 'challenge')))
    if identity == SCOOBY_CYBER_CHASE:
        return (('game boy advance' in value or 'gba' in value) and 'playstation' in value
                and 'phantom virus' in value and any(word in value for word in ('snack', 'clue', 'magna bar', 'culprit'))
                and any(word in value for word in ('pie', 'amusement park', 'control room', 'platform')))
    if identity == AVATAR_BURNING_EARTH:
        return (('game boy advance' in value or 'gba' in value) and 'nintendo ds' in value
                and 'earth kingdom' in value and 'puzzle' in value
                and ('arena' in value or 'separate encounter' in value)
                and ('home console' in value or ('wii' in value and ('playstation 2' in value or 'ps2' in value)))
                and ('xbox 360' in value or 'home console' in value)
                and any(word in value for word in ('time', 'quick', 'speed', 'grade', 'score')))
    if identity == LAST_AIRBENDER:
        return (all(word in value for word in ('wii', 'nintendo ds', 'aang', 'zuko', 'avatar', 'stylus'))
                and any(word in value for word in ('blue spirit', 'motion', 'remote', 'nunchuk')))
    if identity == XMEN_DESTINY:
        return ('nintendo ds' in value and 'samuel' in value and 'brotherhood' in value
                and any(word in value for word in ('three', 'trio'))
                and any(word in value for word in ('home console', 'wii', 'xbox 360', 'playstation 3')))
    if identity == THOR:
        return (all(word in value for word in ('asgard', 'wii', 'nintendo ds', '3ds'))
                and any(word in value for word in ('playstation 3', 'ps3', 'xbox 360'))
                and any(word in value for word in ('motion', 'remote', 'nunchuk'))
                and any(word in value for word in ('side-scroll', 'mangog'))
                and any(word in value for word in ('touchscreen', 'touch screen', 'circle pad')))
    if identity == DINO_THUNDER:
        return (('game boy advance' in value or 'gba' in value) and 'gamecube' in value
                and ('playstation 2' in value or 'ps2' in value)
                and 'zord' in value and any(word in value for word in ('dino claw', 'black ranger', 'side-scroll')))
    if identity == transformers.GAME_ID:
        return (re.search(r'\bwii\b(?!\s+u)', value) is not None
                and all(word in value for word in ('wii u', '3ds', 'nintendo ds', 'robot', 'vehicle'))
                and any(word in value for word in ('megatron', 'decepticon')))
    if identity == rodea.GAME_ID:
        return (re.search(r'\bwii\b(?!\s+u)', value) is not None
                and all(word in value for word in ('wii u', '3ds', 'remote'))
                and any(word in value for word in ('upgrade', 'improve', 'power up', 'power-up', 'enhance', 'explor'))
                and any(word in value for word in ('garuda', 'naga')))
    if identity in tak.PROFILES:
        return tak.scoped_objective(identity, value)
    if identity in thq.PROFILES:
        return thq.scoped_objective(identity, value)
    if identity in licensed.PROFILES:
        return licensed.scoped_objective(identity, value)
    if identity in dreamworks.PROFILES:
        return dreamworks.scoped_objective(identity, value)
    if identity in ferrari_flintstones.PROFILES:
        return ferrari_flintstones.scoped_objective(identity, value)
    if identity in licensed_original.PROFILES:
        return licensed_original.scoped_objective(identity, value)
    if identity in licensed_print.PROFILES:
        return licensed_print.scoped_objective(identity, value)
    if identity in racing_ports.PROFILES:
        return racing_ports.scoped_objective(identity, value)
    if identity == armorines.GAME_ID:
        return armorines.scoped_objective(value)
    return (identity == ANIMANIACS and snes and 'script' in value
            and ('memorabilia' in value or 'movie props' in value)
            and 'genesis' in value and 'game boy' in value)


def bubble_bobble_nes_multiplayer(game, source):
    """Bind the two-player rules to the original NES manual."""
    nes_url = _BUBBLE_BOBBLE_MANUALS['NES'][0]
    if (game.get('id') != BUBBLE_BOBBLE_PART_2 or game.get('name') != 'Bubble Bobble Part 2'
            or game.get('year') != 1993 or game.get('platforms') != ['NES', 'Game Boy']
            or source.get('url') != nes_url or source.get('kind') != 'supplemental-official-manual'
            or source.get('platformScope') != ['NES'] or source.get('objectiveOnly') is not False):
        return None
    excerpt = _BUBBLE_BOBBLE_NES_MODE_QUOTE
    text = source['text']
    if text.count(excerpt) != 1 or 'defeat all enemies on a stage before you can move to a new one' not in text:
        return None
    return source_multiplayer(source, excerpt, ['NES'], BUBBLE_BOBBLE_NES_MULTIPLAYER)


def smugglers_playstation_multiplayer(game, sources):
    """Scope Turf War multiplayer to PlayStation 2 using both original manuals."""
    if (game.get('id'), game.get('name'), game.get('year'), game.get('platforms')) != (
            SMUGGLERS_RUN, "Smuggler's Run", 2000, ['PlayStation 2', 'Game Boy Advance']):
        return None
    by_platform = {tuple(source['platformScope']): source for source in sources
                   if source.get('kind') == 'supplemental-official-manual' and source.get('objectiveOnly') is False
                   and source.get('url') in {SMUGGLERS_PS2_MANUAL, SMUGGLERS_GBA_MANUAL}}
    ps2 = by_platform.get(('PlayStation 2',), {})
    gba = by_platform.get(('Game Boy Advance',), {})
    if (ps2.get('url') != SMUGGLERS_PS2_MANUAL or gba.get('url') != SMUGGLERS_GBA_MANUAL
            or ps2['text'].count(SMUGGLERS_PLAYSTATION_MODE_QUOTE) != 1
            or 'TURF WAR' not in ps2['text']
            or "Smuggler's Run™ is a single player game." not in normalized(gba['text'])):
        return None
    return source_multiplayer(ps2, SMUGGLERS_PLAYSTATION_MODE_QUOTE, ['PlayStation 2'], SMUGGLERS_PLAYSTATION_MULTIPLAYER)


def yellow_avenger_multiplayer(game, sources):
    """Scope the original THQ multiplayer announcement to the PSP version."""
    if (game.get('id'), game.get('name'), game.get('year'), game.get('platforms')) != (
            YELLOW_AVENGER, 'SpongeBob SquarePants: The Yellow Avenger', 2005, ['Nintendo DS', 'PSP']):
        return None
    for source in sources:
        if (source.get('kind') == 'supplemental-official-product' and source.get('objectiveOnly') is False
                and source.get('url') == YELLOW_AVENGER_PSP_RELEASE and source.get('platformScope') == ['PSP']
                and source['text'].count(YELLOW_AVENGER_PSP_MODE_QUOTE) == 1):
            return source_multiplayer(source, YELLOW_AVENGER_PSP_MODE_QUOTE, ['PSP'], YELLOW_AVENGER_PSP_MODE)
    return None


def transformers_prime_multiplayer(game, sources):
    """Use the publisher's exact list of versions with multiplayer."""
    if (game.get('id') != transformers.GAME_ID or game.get('name') != transformers.TITLE
            or game.get('year') != 2012 or set(game.get('platforms') or ()) != set(transformers.EDITIONS)):
        return None
    for source in sources:
        if (source.get('kind') == 'supplemental-official-product' and source.get('objectiveOnly') is False
                and source.get('url') == transformers.ACTIVISION_RELEASE
                and set(source.get('platformScope') or ()) == set(transformers.EDITIONS)
                and source['text'].count(transformers.MULTIPLAYER_QUOTE) == 1):
            return source_multiplayer(source, transformers.MULTIPLAYER_QUOTE, transformers.NOW_PRODUCTION_EDITIONS,
                                      transformers.MULTIPLAYER)
    return None


def rodea_wii_multiplayer(game, sources):
    """Scope the publisher's player count to the physically released Wii disc."""
    if (game.get('id') != rodea.GAME_ID or game.get('name') != rodea.TITLE
            or game.get('year') != 2015 or set(game.get('platforms') or ()) != set(rodea.EDITIONS)):
        return None
    for source in sources:
        if (source.get('kind') == 'supplemental-official-product' and source.get('objectiveOnly') is False
                and source.get('url') == rodea.WII_NOTICE and source.get('platformScope') == ['Wii']
                and source['text'].count(rodea.MULTIPLAYER_QUOTE) == 1):
            return source_multiplayer(source, rodea.MULTIPLAYER_QUOTE, ['Wii'], rodea.MULTIPLAYER)
    return None


def tak_multiplayer(game, sources):
    """Scope confirmed Tak multiplayer to the tested home console editions."""
    identity = game.get('id')
    if identity not in tak.HOME_MODES:
        return None
    name, year, _, _ = tak.PROFILES[identity]
    if (game.get('name') != name or game.get('year') != year
            or set(game.get('platforms') or ()) != tak.DEVICES_WITH_REISSUE[identity]):
        return None
    url, source_id, basis, excerpt, comparison = tak.HOME_MODES[identity]
    for source in sources:
        if (source.get('kind') == 'supplemental-published-review' and source.get('objectiveOnly') is False
                and source.get('url') == url and source.get('platformScope') == tak.DREAMS_HOME
                and source.get('supplementalSourceId') == source_id
                and source['text'].count(excerpt) == 1 and comparison in source['text']):
            return source_multiplayer(source, excerpt, tak.DREAMS_HOME, basis)
    return None


def variant_multiplayer(game, sources):
    identity = game['id']
    family = next(group for group in (thq, licensed, ferrari_flintstones) if identity in group.MODES)
    name, year, variants, _ = family.PROFILES[identity]
    if game.get('name') != name or game.get('year') != year or set(game.get('platforms', [])) != set(variants):
        return None
    result = []
    for devices, url, kind, quote in family.MODES[identity]:
        matches = [source for source in sources if source.get('kind') == kind and source.get('objectiveOnly') is False
                   and source.get('url') == url and source.get('platformScope') == devices and source['text'].count(quote) == 1]
        if url == licensed.JUSTICE_XBOX:
            matches = [source for source in matches if source.get('supplementalSourceId') == licensed.JUSTICE_XBOX_SOURCE_ID]
        if len(matches) != 1:
            return None
        result.append(source_multiplayer(matches[0], quote, devices, family.MODE_BASES[identity]))
    return result


def source_multiplayer(source, excerpt, devices, basis):
    text = source['text']
    start = text.index(excerpt)
    keys = ('sourceSha256', 'sectionSha256', 'supplementalSourceId', 'sourceAcquisitionId',
            'manifestEntrySha256', 'platformScope', 'reviewedScopeBasis', 'sourceArtifactKind', 'sourceLicense')
    return {**{key: source[key] for key in keys}, 'tag': 'Multiplayer', 'sourceUrl': source['url'],
            'section': source['field'], 'sourceField': source['field'], 'sourceKind': source['kind'],
            'sourceTextSha256': source['sectionSha256'], 'excerpt': excerpt, 'modePlatformScope': devices,
            'matchStart': start, 'matchEnd': start + len(excerpt), 'basis': basis}


def developer_scope(game, article, field, raw, values, maintained, *, root):
    """Check the development credits against the individual original products."""
    if game.get('id') == PINK_HOLLYWOOD:
        return pink_developer_scope(game, article, field, raw, values, maintained, root=root)
    if game.get('id') == BUBBLE_BOBBLE_PART_2:
        return bubble_bobble_developer_scope(game, article, field, raw, values, maintained, root=root)
    if game.get('id') == URBAN_STRIKE:
        return urban_strike_developer_scope(game, article, field, raw, values, maintained, root)
    if (game.get('id') != DR_FRANKEN or game.get('name') != 'Dr. Franken' or game.get('year') != 1992
            or game.get('platforms') != ['Game Boy', 'SNES'] or field != 'developer'
            or raw != _DR_FRANKEN_RAW_DEVELOPER or values != ['Elite Systems', 'MotiveTime (SNES)']
            or not maintained or maintained.get('value') != 'MotiveTime'):
        return None
    try:
        proof, = (item for item in maintained['evidence'] if item.get('kind') == KIND)
        if (proof['field'] != field or proof['metadataOnly'] is not True or proof['sourceUrl'] != STUDIO_HISTORY
                or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['fieldSha256'] != sha(raw)
                or proof['sourceValues'] != values or proof['companies'] != ['MotiveTime'] or not proof['basis']):
            return None
        history = archived_text(proof['studioHistory'], STUDIO_HISTORY, root)
        snes = archived_text(proof['snesCredit'], SNES_CREDIT, root)
        if ('Motivetime Limited is an associate company of British publisher Elite' in history
                and 'Game Boy\nDr. Franken (JP/US Publisher: Kemco; EU Publisher: Elite)' in history
                and 'The Adventures of Dr. Franken (US Publisher: DTMC; EU Publisher: Elite)' in history
                and 'Adventures of Dr. Franken, The\nGame Code:\n6F' in snes
                and 'Developer:\nMotivetime\nPlayers:\n1-2 (alternating)' in snes):
            return ['MotiveTime'], [proof]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    return None


def pink_developer_scope(game, article, field, raw, values, maintained, *, root):
    companies = ['HeadGames', 'Manley & Associates']
    if (game.get('name') != 'Pink Goes to Hollywood' or game.get('year') != 1993
            or game.get('platforms') != ['SNES', 'Sega Genesis'] or field != 'developer'
            or raw != _PINK_RAW_DEVELOPER or values != ['HeadGames (Genesis)', 'Manley & Associates (SNES)']
            or not maintained or maintained.get('value') != ', '.join(companies)):
        return None
    try:
        proof, = (item for item in maintained['evidence'] if item.get('kind') == PINK_STUDIO_CREDITS)
        if (proof['field'] != field or proof['metadataOnly'] is not True or proof['sourceUrl'] != PINK_GENESIS_CREDIT
                or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['fieldSha256'] != sha(raw)
                or proof['sourceValues'] != values or proof['companies'] != companies or not proof['basis']):
            return None
        genesis = archived_text(proof['genesisCredit'], PINK_GENESIS_CREDIT, root)
        snes = archived_text(proof['snesCredit'], PINK_SNES_CREDIT, root)
        if ('Available on\nSega Mega Drive/Genesis' in genesis and 'Developers\nHeadGames\nPublishers' in genesis
                and 'Pink Goes to Hollywood Super Nintendo' in snes
                and 'Developer:Manley & Associates\nPlayers:1' in snes):
            return companies, [proof]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    return None


def bubble_bobble_developer_scope(game, article, field, raw, values, maintained, *, root):
    companies = ['ITL Co., Ltd.', 'Taito']
    if (game.get('name') != 'Bubble Bobble Part 2' or game.get('year') != 1993
            or game.get('platforms') != ['NES', 'Game Boy'] or field != 'developer'
            or raw != _BUBBLE_BOBBLE_RAW_DEVELOPER or values != ['ITL Co., Ltd.', 'OLM']
            or not maintained or maintained.get('value') != ', '.join(companies)):
        return None
    try:
        proof, = (item for item in maintained['evidence'] if item.get('kind') == BUBBLE_BOBBLE_STUDIO)
        if (proof['field'] != field or proof['metadataOnly'] is not True
                or proof['sourceUrl'] != BUBBLE_BOBBLE_ITL_HISTORY
                or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['fieldSha256'] != sha(raw) or proof['sourceValues'] != values
                or proof['companies'] != companies or not proof['basis']):
            return None
        studio_history = archived_text(proof['studioHistory'], BUBBLE_BOBBLE_ITL_HISTORY, root)
        nes = archived_text(proof['nesCredit'], BUBBLE_BOBBLE_NES_CREDIT, root)
        gb = archived_text(proof['gameBoyCredit'], BUBBLE_BOBBLE_GB_CREDIT, root)
        if ('Bubble Bobble 2 / Bubble Bobble Part 2 (programming, graphics)' in studio_history
                and 'Game Boy\nBubble Bobble Junior / Bubble Bobble Part 2' in studio_history
                and 'Bubble Bobble - Part 2 - Nintendo NES\nPublisher:Taito Info\nDeveloper:ITL Info' in nes
                and 'Bubble Bobble - Part 2 - Nintendo Game Boy\nPublisher:Taito Info\nDeveloper:Taito Info' in gb):
            return companies, [proof]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    return None


def urban_strike_developer_scope(game, article, field, raw, values, maintained, root):
    from console_manual_ocr import extract_manual_ocr
    from console_zelda_original_release import verified_bytes

    if (game.get('name') != 'Urban Strike' or game.get('year') != 1994
            or game.get('platforms') != URBAN_STRIKE_PLATFORMS or field != 'developer'
            or raw != URBAN_STRIKE_RAW_DEVELOPER or values != ['Granite Bay Software', 'Foley Hi-Tech', 'THQ (ports)']
            or not maintained or maintained.get('value') != ', '.join(URBAN_STRIKE_DEVELOPERS)):
        return None
    try:
        proof, = (item for item in maintained['evidence'] if item.get('kind') == URBAN_STRIKE_STUDIO)
        if (proof['field'] != field or proof['metadataOnly'] is not True or proof['sourceUrl'] != URBAN_STRIKE_GEAR_CREDITS
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['fieldSha256'] != sha(raw) or proof['sourceValues'] != values
                or proof['companies'] != URBAN_STRIKE_DEVELOPERS or not proof['basis']):
            return None
        genesis = verified_bytes(proof['genesisManual'], URBAN_STRIKE_GENESIS, '.pdf', root)
        snes = verified_bytes(proof['snesManual'], URBAN_STRIKE_SNES, '.pdf', root)
        if (sha(genesis) != 'ed14709b941f6c057a1c003ffcb1da7bef17d20e555f9e7c1d7d91d3d1761983'
                or sha(snes) != '621b2cd32a4c9673258f8db058edfc528974be030cce9ca8343baa3e52368939'):
            return None
        ea_credits = extract_manual_ocr(genesis, [1, 2, 3, 4, 6, 12])['pages'][11]
        black_pearl_credits = extract_manual_ocr(snes, [1, 2, 3, 4, 5, 6, 20, 21, 22, 23, 24])['pages'][23]
        gear_credits = archived_text(proof['gameGearCredit'], URBAN_STRIKE_GEAR_CREDITS, root)
        boy_credits = archived_text(proof['gameBoyCredit'], URBAN_STRIKE_BOY_CREDITS, root)
        if all((
            'Urban Strike is a product from The Edge by Foley Hi Tech' in ea_credits,
            'Software © 1994 Electronic Arts and Granite Bay Software.' in ea_credits,
            'Black Pearl Software is a trademark\nof T-HQ. Inc.' in black_pearl_credits,
            'Urban Strike' in gear_credits,
            'Borta credits shown at the end of the game.' in gear_credits,
            '## Game Boy credits (1996)' in boy_credits,
            'Programming (Borta) | Michelle Elliott, Ed Kieckhefer' in boy_credits,
            'Graphics (Borta) | Melissa McGowan' in boy_credits,
        )):
            return URBAN_STRIKE_DEVELOPERS, [proof]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    return None
