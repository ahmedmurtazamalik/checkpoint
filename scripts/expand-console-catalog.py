#!/usr/bin/env python3
"""Acquire and review additive console catalog candidates from public Wikimedia.

The source-reported platform check fails closed. It is a coverage measure, not a
claim that Wikidata or Wikipedia has an exhaustive release history. This script
never edits the baseline catalog or manufactures game-specific gameplay facts.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import threading
import time
import unicodedata
import urllib.parse

from console_coverage import classify_platforms
from refresh_wikidata import GENRES, PLATFORMS, english_label, fetch, ids, values

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache' / 'console-expansion'
EXTRA_GENRES = {
    'platform fighter': ['Fighting', 'Platformer', 'Action'],
    'sim racing': ['Racing', 'Driving', 'Simulation'],
    'fitness video game': ['Fitness', 'Sports'],
    'snowboarding video game': ['Snowboarding', 'Sports'],
    'skateboarding video game': ['Skateboarding', 'Sports'],
    'baseball video game': ['Baseball', 'Sports'],
    'tennis video game': ['Tennis', 'Sports'],
    'golf video game': ['Golf', 'Sports'],
    'American football video game': ['Football (American)', 'Sports'],
    'ice hockey video game': ['Hockey', 'Sports'],
    'wrestling video game': ['Wrestling', 'Sports', 'Fighting'],
    'professional wrestling video game': ['Wrestling', 'Sports', 'Fighting'],
    'boxing video game': ['Sports', 'Fighting'],
    'volleyball video game': ['Sports'],
    'fishing video game': ['Fishing', 'Sports'],
    'vehicle simulation game': ['Simulation', 'Driving'],
    'combat racing game': ['Combat Racing', 'Racing', 'Vehicular Combat'],
    'racing game': ['Racing', 'Driving'],
    'racing video game': ['Racing', 'Driving'],
    'tactical role-playing video game': ['Tactical RPG', 'RPG', 'Turn-Based Tactics'],
    'turn-based role-playing game': ['RPG', 'Turn-Based Combat'],
    'dungeon crawl': ['Dungeon Crawler', 'RPG'],
    'dungeon crawler': ['Dungeon Crawler', 'RPG'],
    'monster-taming game': ['Creature Collector', 'RPG'],
    'virtual pet': ['Life Sim', 'Simulation'],
    'virtual pet video game': ['Life Sim', 'Simulation'],
    'pet simulation game': ['Life Sim', 'Simulation'],
    'pet simulation video game': ['Life Sim', 'Simulation'],
    'god game': ['God Game', 'Simulation'],
    'art game': ['Experimental'],
    'educational video game': ['Education'],
    'educational game': ['Education'],
    'trivia game': ['Trivia'],
    'board video game': ['Board Game'],
    'board game': ['Board Game'],
    'card video game': ['Card Game'],
    'digital card game': ['Card Game'],
    'interactive fiction': ['Interactive Fiction', 'Story Rich'],
    'dating sim': ['Dating Sim', 'Simulation'],
    'romance game': ['Romance'],
    'pinball video game': ['Pinball'],
    'light gun shooter': ['Shooter', 'Action'],
    'light-gun shooter': ['Shooter', 'Action'],
    'light gun game': ['Shooter', 'Action'],
    'run and gun': ['Shoot Em Up', 'Action'],
    'scrolling shooter': ['Shoot Em Up', 'Action'],
    'vertical scrolling shooter': ['Shoot Em Up', 'Action'],
    'horizontal scrolling shooter': ['Shoot Em Up', 'Action'],
    'multidirectional shooter': ['Shoot Em Up', 'Action'],
    'bullet hell': ['Bullet Hell', 'Shoot Em Up', 'Action'],
    'fixed shooter': ['Shoot Em Up', 'Action'],
    'isometric video game': ['Isometric'],
    'maze video game': ['Puzzle'],
    'maze game': ['Puzzle'],
    'falling block puzzle game': ['Puzzle'],
    'tile-matching video game': ['Match 3', 'Puzzle'],
    'puzzle game': ['Puzzle'],
    'collectible card video game': ['Card Game'],
    'turn-based tactics': ['Turn-Based Tactics', 'Strategy'],
    'table tennis video game': ['Sports'],
    'futuristic racing game': ['Racing', 'Driving', 'Sci-fi'],
    'chess video game': ['Chess', 'Board Game', 'Strategy'],
    'driving video game': ['Driving'],
    'isometric platformer': ['Isometric', 'Platformer'],
    'winter sports video game': ['Sports'],
    'tower defense': ['Tower Defense', 'Strategy'],
    'turn-based Japanese role-playing game': ['JRPG', 'RPG', 'Turn-Based Combat'],
}
TAXONOMY = {**GENRES, **EXTRA_GENRES}
# Exact genre phrases from a published identity description may fill a missing
# P136 statement. Never inspect the title or generate game-specific attributes.
DESCRIPTION_GENRES = {
    'real-time pet simulation video game': ['Life Sim', 'Simulation'],
    'pet simulation video game': ['Life Sim', 'Simulation'],
    'life simulation video game': ['Life Sim', 'Simulation'],
    'racing video game': ['Racing', 'Driving'],
    'platform video game': ['Platformer'],
    'platform game': ['Platformer'],
    'fighting video game': ['Fighting', 'Action'],
    'fighting game': ['Fighting', 'Action'],
    'puzzle video game': ['Puzzle'],
    'role-playing video game': ['RPG'],
    'action role-playing video game': ['Action RPG', 'RPG', 'Action'],
    'tactical role-playing video game': ['Tactical RPG', 'RPG', 'Turn-Based Tactics'],
    'action-adventure video game': ['Action-Adventure', 'Adventure', 'Action'],
    'first-person shooter video game': ['FPS', 'Action'],
    'third-person shooter video game': ['Third-Person Shooter', 'Action'],
    'rhythm video game': ['Rhythm', 'Music'],
    'sports video game': ['Sports'],
    'party video game': ['Party Game', 'Multiplayer'],
}
NON_GAME = re.compile(r'\b(expansion pack|downloadable content|season pass|video game compilation|video game series|video game franchise|series of video games)\b', re.I)
MULTI_GAME_INTRO = re.compile(r'\b(?:are|were)\s+(?:(?:a\s+)?(?:pair|series|collection|compilation)\s+of|two|three|four)\b.{0,140}\b(?:video\s+)?games\b', re.I)
ARCADE_PLATFORM = re.compile(r'\b(?:arcade|Nintendo\s+VS\.?\s*(?:System)?|PlayChoice(?:-10)?|Nintendo Super System|NAOMI|Atomiswave|Sega\s+(?:Model\s+[123]|ST-V))\b', re.I)
EXPLICIT_REVIEW_HOLDS = {
    'Q2884198': {'reason': 'The Genesis and SNES game was cancelled; its first official release is inside a 2026 compilation, not a standalone original-console launch.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Barbie:_Vacation_Adventure'},
    'Q3013049': {'reason': 'The Game Boy Advance title was developed separately from the GameCube and PlayStation 2 versions under the same name; hold the combined identity.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/The_Adventures_of_Jimmy_Neutron_Boy_Genius:_Attack_of_the_Twonkies'},
    'Q2933418': {'reason': 'The console release is described as a port of TV Sports: Baseball for home computers, so it does not establish a console-only game.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Cal_Ripken_Jr._Baseball'},
    'Q3276282': {'reason': 'The article relates the 1996 Mega Drive revision to separate Game Gear, PC Engine and original MSX/PC-98 games; the platform scope needs a distinct source identity before a console-only count.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Mad%C5%8D_Monogatari_I'},
    'Q3334369': {'reason': 'The article distinguishes a 1993 Game Boy quarterback challenge from a new 1994 multiplatform game under the same title.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/NFL_Quarterback_Club_(video_game)'},
    'Q3421556': {'reason': 'The Game Boy Color version is identified as a separately developed game alongside the Dreamcast, PlayStation and Nintendo 64 releases; this aggregated identity needs review.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Ready_2_Rumble_Boxing'},
    'Q3772780': {'reason': 'The Game Boy release is a port of the 1985 MSX computer game Gojira-kun, so it is not console-only.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Godzilla_(1990_video_game)'},
    'Q3476003': {'reason': 'The source explicitly identifies two different 1995 games under one title, with distinct Sega Genesis and SNES gameplay.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Scooby-Doo_Mystery'},
    'Q3476647': {'reason': 'The source says the Game Boy release is completely different from the SNES and Genesis game; hold this aggregate identity.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/SeaQuest_DSV_(video_game)'},
    'Q5104837': {'reason': 'The article identifies the Game Gear title as a remake of Choplifter II rather than the SNES Choplifter III game.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Choplifter_III'},
    'Q5304288': {'reason': 'The article describes an entirely different Game Boy Advance game from the PlayStation 2, Xbox and GameCube game under this title.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Dr._Muto'},
    'Q5508636': {'reason': 'This is a compilation of minigames and the source reports an MS-DOS release of a redeveloped version.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Fun_%27n_Games'},
    'Q7580026': {'reason': 'The Game Boy game is a localized port of the prior NES game M.C. Kids rather than a new installment.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Spot:_The_Cool_Adventure'},
    'Q7880194': {'reason': 'The source explicitly describes two distinct UFC games, separating the home-console version from the Game Boy Color game.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Ultimate_Fighting_Championship_(video_game)'},
    'Q1090190': {'reason': 'One entity/article combines materially different NES and Game Boy games; hold until distinct source identities can represent them separately.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/F-1_Race'},
    'Q1773728': {'reason': 'Reported Windows Steam port; absent PC claim in the primary entity cannot establish console-only status.',
                  'sourceUrl': 'https://store.steampowered.com/app/2086370/?l=english'},
    'Q1760261': {'reason': 'Historical Windows/macOS/Linux Steam release, even though the store release was later delisted.',
                  'sourceUrl': 'https://store.steampowered.com/app/71118/Landstalker_The_Treasures_of_King_Nole/'},
    'Q1923897': {'reason': 'Included in the PC/Steam Cowabunga Collection; collection membership is a reported PC release.',
                  'sourceUrl': 'https://www.konami.com/games/eu/en/topics/16531/'},
    'Q1343411': {'reason': 'Included in the PC/Steam Cowabunga Collection; collection membership is a reported PC release.',
                  'sourceUrl': 'https://www.konami.com/games/eu/en/topics/16531/'},
    'Q2014577': {'reason': 'Article/entity aggregates 2007 original and substantial 2016 Leifthrasir remake; hold until source identities and platform scope are separated.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Odin_Sphere'},
    'Q2627892': {'reason': 'Article/entity aggregates the Nintendo DS original with the ground-up Innocence R Vita remake; hold until source identities and platform scope are separated.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Tales_of_Innocence'},
    'Q2708114': {'reason': 'One record combines distinct Eurocom Wii/Reloaded and n-Space Nintendo DS games; official Activision sources identify separate developers.',
                  'sourceUrl': 'https://investor.activision.com/static-files/adca16ef-9dcc-4043-8a3d-db7717723d9c',
                  'additionalSourceUrl': 'https://investor.activision.com/static-files/a9435111-ee63-468d-9c7d-84f20115e24f'},
    'Q5183253': {'reason': 'A compilation of the first two Crazy Taxi games, rather than a distinct installment.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Crazy_Taxi:_Fare_Wars'},
    'Q3020568': {'reason': 'A fighting-game compilation/collection of two previous installments, rather than a distinct game.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Dead_or_Alive_Ultimate'},
    'Q3091513': {'reason': 'Reported PC re-release in the Battle Network Legacy Collection; hold pending full external collection provenance.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Mega_Man_Battle_Network_3'},
    'Q3091522': {'reason': 'Reported PC re-release in the Battle Network Legacy Collection; hold pending full external collection provenance.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Mega_Man_Battle_Network_4'},
    'Q610749': {'reason': 'Mega Man 7 is included in the PC Legacy Collection 2 (games 7–10).',
                'sourceUrl': 'https://megaman.capcom.com/mmlc2.html', 'additionalSourceUrl': 'https://store.steampowered.com/app/743890/'},
    'Q2609107': {'reason': 'Battle Network 1 is included in the PC Legacy Collection Vol. 1 (games 1–3).',
                 'sourceUrl': 'https://store.steampowered.com/app/1798010/'},
    'Q2452447': {'reason': 'Star Force is included in the released PC Legacy Collection; the publisher lists all seven versions as available.',
                 'sourceUrl': 'https://us-store.captown.capcom.com/blogs/news/0000007', 'additionalSourceUrl': 'https://store.steampowered.com/app/3500390/'},
    'Q3234598': {'reason': 'Star Force 2 is included in the released PC Legacy Collection; the publisher lists all seven versions as available.',
                 'sourceUrl': 'https://us-store.captown.capcom.com/blogs/news/0000007', 'additionalSourceUrl': 'https://store.steampowered.com/app/3500390/'},
    'Q2563041': {'reason': 'Castlevania: The Adventure is included in the PC Anniversary Collection publisher title list.',
                 'sourceUrl': 'https://www.konami.com/games/us/en/topics/1254/'},
    'Q2562585': {'reason': "Castlevania II: Belmont's Revenge is included in the PC Anniversary Collection publisher title list.",
                 'sourceUrl': 'https://www.konami.com/games/us/en/topics/1254/'},
    'Q3312139': {'reason': 'One article/entity combines several materially different Taz-Mania games with different developers and hardware-specific gameplay.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/Taz-Mania_(video_game)'},
    'Q2724297': {'reason': 'One entity aggregates two separately released episodes and a later bundle; hold until distinct source identities represent the individual releases.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/One_Piece:_Unlimited_Cruise'},
    'Q3190158': {'reason': 'One entity combines materially different SNES and Game Boy games, with different objectives and gameplay.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/Jurassic_Park_2:_The_Chaos_Continues'},
    'Q2909728': {'reason': 'Ordinary port/repackaging of a previously released game; not a distinct installment for this expansion.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/Bomberman_Party_Edition'},
    'Q2639874': {'reason': 'Operation C is included in the PC Contra Anniversary Collection publisher title list.',
                 'sourceUrl': 'https://www.konami.com/games/50th/ac/contra/asia/en/'},
    'Q6754192': {'reason': 'Mappy-Land is included in Namco Museum Archives, whose publisher lists PC release and constituent games.',
                 'sourceUrl': 'https://en.bandainamcoent.eu/namco-museum/news/namco-museum-archives-coming-june-18th'},
    'Q4049949': {'reason': 'Splatterhouse: Wanpaku Graffiti is included in Namco Museum Archives, whose publisher lists PC release and constituent games.',
                 'sourceUrl': 'https://en.bandainamcoent.eu/namco-museum/news/namco-museum-archives-coming-june-18th'},
    'Q11319330': {'reason': 'Tetris Battle Gaiden is explicitly included in the released PC Tetris Forever collection.',
                  'sourceUrl': 'https://store.steampowered.com/app/3180240/Tetris_Forever/', 'additionalSourceUrl': 'https://www.digitaleclipse.com/games/tetrisforever'},
    'Q1300810': {'reason': 'The original PlayStation Special Forces is emulated in Mortal Kombat Legacy Kollection; publisher confirms PC has the same content.',
                 'sourceUrl': 'https://www.digitaleclipse.com/media/mortal-kombat-legacy-kollection-launch-faq'},
    'Q1300673': {'reason': 'The original PlayStation Mortal Kombat Mythologies: Sub-Zero is emulated in Legacy Kollection; publisher confirms PC has the same content.',
                 'sourceUrl': 'https://www.digitaleclipse.com/media/mortal-kombat-legacy-kollection-launch-faq'},
    'Q2447854': {'reason': 'The 2001 PlayStation and Game Boy Color Toy Story Racer versions are included in Retro Roundup, released for Windows on October 15, 2026.',
                 'sourceUrl': 'https://store.steampowered.com/app/4049170/DisneyPixar_Toy_Story_Retro_Roundup/',
                 'additionalSourceUrl': 'https://atari.com/products/toy-story-retro-roundup-1'},
}
PC_COLLECTION_HOLDS = [
    ('Teenage Mutant Ninja Turtles: The Cowabunga Collection', ['Q1923897', 'Q1343411', 'Q646691', 'Q936786', 'Q2704951'], 'https://www.konami.com/games/eu/en/topics/16531/'),
    ('Mega Man Battle Network Legacy Collection', ['Q2609107', 'Q3091529', 'Q3091513'], 'https://store.steampowered.com/app/1798010/'),
    ('Mega Man Battle Network Legacy Collection Vol. 2', ['Q3091522', 'Q2877093', 'Q3180498'], 'https://store.steampowered.com/app/1798020/'),
    ('Mega Man Star Force Legacy Collection', ['Q2452447', 'Q3234598', 'Q4919855'], 'https://us-store.captown.capcom.com/blogs/news/0000007'),
    ('Mega Man Legacy Collection 2', ['Q610749', 'Q2302721', 'Q1925357', 'Q2311673'], 'https://megaman.capcom.com/mmlc2.html'),
    ('Mega Man Zero/ZX Legacy Collection', ['Q2484133', 'Q2712856', 'Q3042524', 'Q2421937', 'Q2319030', 'Q2452472'], 'https://store.steampowered.com/app/999020/Mega_Man_ZeroZX_Legacy_Collection/'),
    ('Castlevania Anniversary Collection', ['Q1043375', 'Q2321832', 'Q2321818', 'Q389254', 'Q2421926', 'Q4033647', 'Q2563041', 'Q2562585'], 'https://www.konami.com/games/us/en/topics/1254/'),
    ('Castlevania Advance Collection', ['Q2562228', 'Q2698085', 'Q2291309', 'Q2607689'], 'https://www.konami.com/games/us/en/topics/1805/'),
    ('Castlevania Dominus Collection', ['Q2287853', 'Q2287900', 'Q2452886', 'Q2247931'], 'https://www.konami.com/games/us/en/topics/2611/'),
    ("Capcom Beat 'Em Up Bundle", ['Q1141946', 'Q2568609', 'Q1985746', 'Q3198012', 'Q1045002', 'Q2862348', 'Q2891790'], 'https://us-store.captown.capcom.com/products/1340551-us'),
    ('Ganbare Goemon Dai Shugou!', ['Q2882143', 'Q5412547', 'Q5520537'], 'https://www.konami.com/games/goemon/index.php'),
    ('NEOGEO POCKET COLOR SELECTION Vol. 1 Steam Edition', ['Q7391854', 'Q3282619'], 'https://store.steampowered.com/app/1586350/NEOGEO_POCKET_COLOR_SELECTION_Vol_1_Steam_Edition/'),
]
for collection, qids, source_url in PC_COLLECTION_HOLDS:
    for qid in qids:
        EXPLICIT_REVIEW_HOLDS[qid] = {'reason': 'Underlying game is included in a reported PC collection; native PC release counts even when the individual game has no separate Steam app.',
                                     'collection': collection, 'sourceUrl': source_url}
SOURCE_PLATFORM_CORRECTIONS = {
    'Q1054951': {'platforms': ['Xbox'], 'reason': 'Exact source article reports Xbox-only release; proposed PlayStation 2 port was never released.'},
    'Q2000432': {'platforms': ['PlayStation'], 'reason': 'Exact source is the 1997 PlayStation fighting game; the PSP title is a distinct 2004 game referenced by a hatnote.'},
    'Q15096795': {'platforms': ['PlayStation 3'], 'reason': 'Exact source article and platform infobox report PlayStation 3 only; the Wikidata PSP claim is unsupported by this identity.'},
}
SOURCE_NAME_CORRECTIONS = {
    'Q2101882': {'name': 'Def Jam: Fight for NY', 'sourceUrl': 'https://en.wikipedia.org/wiki/Def_Jam:_Fight_for_NY',
                 'reason': 'The generic Wikidata label truncates the exact source article and infobox game identity; reviewed correction applies only to this stable QID.'},
}
SOURCE_YEAR_CORRECTIONS = {'Q2906989': 1995, 'Q3060763': 1992, 'Q2397143': 1995, 'Q2757541': 1993}
SOURCE_PRODUCT_SCOPES = {
    'Q3099452': {'kind': 'expanded game with original modes',
                 'contentFocus': 'The new RPG Quest Mode and head-to-head battle mode distinguish Gauntlet IV from its included port of the original arcade game.',
                 'adaptedContent': 'A four-player port of the original Gauntlet arcade game.',
                 'definition': 'One expanded console game is counted for its original modes; the bundled arcade port is not counted as a second original title.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/Gauntlet_IV'},
    'Q3482220': {'kind': 'expanded game with original scenarios',
                 'contentFocus': 'Books 3 and 4 are new exclusive scenarios continuing the adapted stories.',
                 'adaptedContent': 'Books 1 and 2 adapt Shining Force Gaiden and Shining Force Gaiden II.',
                 'definition': 'One expanded game is counted for its substantial original scenarios; the adapted Game Gear games are not counted again as new titles.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/Shining_Force_CD'},
    'Q3120589': {'kind': 'original adventure with bundled prior game',
                 'contentFocus': 'The new side-scrolling single-player Judgment beat-em-up campaign.',
                 'bundledPriorGame': 'Guilty Gear X2 #Reload',
                 'definition': 'The new Judgment campaign is the console-only title counted here; the bundled existing fighting game is not counted as another game or used to infer campaign mechanics.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/Guilty_Gear_Judgment'},
}
AUXILIARY_HARDWARE_COMPATIBILITY = {
    'WiiWare': ['Wii'],
    'DSiWare': ['Nintendo DS', 'Nintendo 3DS', 'New Nintendo 3DS'],
    'Nintendo e-Reader': ['Game Boy Advance'],
    'PlayStation VR': ['PlayStation 4'],
    'PlayStation VR2': ['PlayStation 5'],
}
STEAM_TITLE_ALLOW_OVERRIDES = {
    ('Q1322309', 3032240): {'consoleYear': 2007, 'pcYear': 2024,
                           'sourceUrl': 'https://en.wikipedia.org/wiki/Warhawk_(2007_video_game)',
                           'pcSourceUrl': 'https://store.steampowered.com/app/3032240/',
                           'reason': 'The 2007 Incognito/Sony PlayStation 3 game is a different source identity from the 2024 Rusty Pixels PC renovation of the 1986 Commodore 64 game.'},
    ('Q2191335', 3032240): {'consoleYear': 1995, 'pcYear': 2024,
                           'sourceUrl': 'https://en.wikipedia.org/wiki/Warhawk_(1995_video_game)',
                           'pcSourceUrl': 'https://store.steampowered.com/app/3032240/',
                           'reason': 'The 1995 SingleTrac/Sony PlayStation game is a different source identity from the 2024 Rusty Pixels PC renovation of the 1986 Commodore 64 game.'},
}
_STEAM_REFERENCE = None
MECHANIC_RULES = [
    ('3d-platforming', r'\b(?:3[- ]?D|three[- ]dimensional)\s+(?:platformer|platform(?:ing|\s+(?:video\s+)?game))\b', ['3D Platformer', 'Platformer', '3D']),
    ('2d-platforming', r'\b(?:2[- ]?D|two[- ]dimensional)\s+(?:platformer|platform(?:ing|\s+(?:video\s+)?game))\b', ['2D Platformer', 'Platformer', '2D']),
    ('skating', r'\b(?:skating|rollerblading|roller[- ]skat(?:es?|ers?)|inline[- ]skat(?:es?|ers?))\b', ['Skating']),
    ('skateboarding', r'\bskateboarding\s+(?:(?:video\s+)?game|tricks?|courses?)\b', ['Skateboarding']),
    ('parkour', r'\bparkour\b', ['Parkour']),
    ('turn-based-combat', r'\bturn[- ]based\s+(?:tactical\s+)?(?:combat|battles?|fighting)\b', ['Turn-Based Combat']),
    ('tennis', r'\btennis\s+(?:(?:video\s+)?game|matches?|courts?|rackets?|balls?)\b', ['Tennis']),
    ('basketball', r'\bbasketball\s+(?:(?:video\s+)?game|matches?|courts?)\b', ['Basketball']),
    ('baseball', r'\bbaseball\s+(?:(?:(?:sports|video)\s+)?game|matches?|fields?|rules)\b', ['Baseball']),
    ('soccer', r'\b(?:association football(?:/soccer)?|soccer)\s+(?:video\s+)?game\b', ['Football (Soccer)', 'Sports']),
    ('snowboarding', r'\bsnowboarding\s+(?:(?:video\s+)?game|races?|courses?|events?)\b', ['Snowboarding']),
    ('fitness', r'\b(?:fitness|exergaming)\s+(?:video\s+)?game\b', ['Fitness']),
    ('3d-fighting', r'\b(?:3[- ]?D|three[- ]dimensional)\s+fighting\s+(?:video\s+)?game\b', ['3D Fighter', 'Fighting', '3D']),
    ('2d-fighting', r'\b(?:2[- ]?D|two[- ]dimensional)\s+fighting\s+(?:video\s+)?game\b', ['2D Fighter', 'Fighting', '2D']),
]
MECHANIC_NEGATION_OR_COMPARISON = re.compile(r'\b(?:not|without|lacks?|unlike|compared|rather than|instead of|whereas|similar to|resembles?|resembling|reminiscent of|in contrast|as opposed to|inspired by|as with|in the same way as|in the vein of|mimicked|the other|another game|a separate game|its predecessor|its successor|the sequel|like)\b', re.I)
CENTRAL_SPORT_RULES = {'tennis', 'basketball', 'baseball', 'soccer', 'snowboarding', 'skateboarding'}
NON_CONSOLE_TEXT = r'(?:Microsoft Windows|Windows|Linux|macOS|Macintosh|Android|iOS|personal computers?|PCs?(?![- ](?:Engine|FX)\b)|mobile)'
PORT_TEXT = re.compile(r'(?:\b(?:port(?:ed)?|remaster(?:ed)?|re-?releas(?:ed|e)|version|available|released|collection)\b.{0,150}\b' + NON_CONSOLE_TEXT + r'\b|\b' + NON_CONSOLE_TEXT + r'\b.{0,150}\b(?:port(?:ed)?|remaster(?:ed)?|re-?releas(?:ed|e)|version|available|released|collection)\b)', re.I)
# This exact revision describes an announced Windows port that never shipped.
# The exception is bound to the full article, not a generic cancellation phrase:
# changed evidence, identities, revisions, or additional scanner matches fail closed.
REVIEWED_PORT_EXCLUSIONS = {
    'Q2292272': {
        'sourceUrl': 'https://en.wikipedia.org/wiki/Skies_of_Arcadia',
        'revisionId': 1378965972,
        'fullTextSha256': 'bcc4a44ada889dd4d482cd1c047e2db925e6f04ccce4cd2a0c0b2a331966563d',
        'scannerMatches': ['port for Windows'],
        'sourceExcerpts': [
            'A port for Windows was announced in early 2004, but never released.',
            'In addition to the cancelled PlayStation 2 and PC releases a sequel was considered by Sega in the early 2000s, but did not begin full production.',
        ],
        'reason': 'Both retained source statements explicitly describe cancelled or never-released plans; they do not report an actual PC release.',
    },
}


def review_article_ports(qid, wiki, full_text, full_hash):
    """Keep unresolved scanner matches and retain narrowly reviewed exclusions."""
    indicators = list(dict.fromkeys(match.group(0) for match in PORT_TEXT.finditer(full_text)))
    reviewed = REVIEWED_PORT_EXCLUSIONS.get(qid)
    if not reviewed or not (
        wiki.get('wikidataId') == qid
        and wiki.get('sourceUrl') == reviewed['sourceUrl']
        and wiki.get('lastRevisionId') == reviewed['revisionId']
        and wiki.get('platformEvidenceRevisionId') == reviewed['revisionId']
        and full_hash == reviewed['fullTextSha256']
        and hashlib.sha256(full_text.encode()).hexdigest() == reviewed['fullTextSha256']
        and all(excerpt in full_text for excerpt in reviewed['sourceExcerpts'])
    ):
        return indicators, []
    excluded = [indicator for indicator in indicators if indicator in reviewed['scannerMatches']]
    unresolved = [indicator for indicator in indicators if indicator not in reviewed['scannerMatches']]
    exclusions = [{**reviewed, 'excludedScannerMatches': excluded}] if excluded else []
    return unresolved, exclusions


def title_key(value):
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', value).casefold())


def base_title_key(value):
    value = re.sub(r'\b(?:game of the year|goty|definitive|complete|ultimate|deluxe|anniversary|enhanced|special|legendary|remastered|remaster|director.s cut|edition|HD)\b', ' ', value, flags=re.I)
    return title_key(value)


def read_baseline(path):
    with gzip.open(path, 'rt', encoding='utf-8') as source:
        data = json.load(source)
    return data['games'] if isinstance(data, dict) else data


def steam_reference():
    """Conservative review index over the entire pinned local Steam corpus.

    A title hit causes a hold, never a guessed identity merge. An exact explicit
    source-backed exception can distinguish unrelated games with the same name.
    """
    global _STEAM_REFERENCE
    if _STEAM_REFERENCE is not None:
        return _STEAM_REFERENCE
    path = ROOT / '.cache' / 'games.sqlite'
    full, prefix = {}, {}
    reference = {'sourceUrl': 'https://huggingface.co/datasets/FronkonGames/steam-games-dataset',
                 'available': path.exists(), 'definition': 'All normalized games in the pinned local Steam corpus, not only the published popularity-selected catalog. Exact normalized title/edition or one full title against the other colon prefix triggers review, never a merge.'}
    if path.exists():
        with sqlite3.connect(f'file:{path}?mode=ro', uri=True) as connection:
            signature = connection.execute("SELECT value FROM metadata WHERE key='import_signature'").fetchone()
            reference['importSignature'] = signature[0] if signature else None
            count = 0
            for appid, payload in connection.execute('SELECT steam_id,payload FROM games'):
                game = json.loads(payload)
                if not game.get('platforms'):
                    continue
                row = {'steamId': appid, 'name': game['name'], 'year': game.get('year'),
                       'platforms': game.get('platforms'), 'sourceUrl': f'https://store.steampowered.com/app/{appid}/'}
                full.setdefault(base_title_key(game['name']), []).append(row)
                if ':' in game['name']:
                    prefix.setdefault(base_title_key(game['name'].split(':', 1)[0]), []).append(row)
                count += 1
            reference['gameCount'] = count
    _STEAM_REFERENCE = (full, prefix, reference)
    return _STEAM_REFERENCE


def steam_title_matches(name, index):
    full, prefix, _ = index
    key = base_title_key(name)
    matches = {row['steamId']: row for row in full.get(key, []) + prefix.get(key, [])}
    if ':' in name:
        # Do not compare prefix against prefix: that confuses ordinary franchise
        # siblings. At least one entire normalized title must match.
        for row in full.get(base_title_key(name.split(':', 1)[0]), []):
            matches[row['steamId']] = row
    return list(matches.values())


def source_mechanic_tags(wiki):
    """Map narrow explicit mechanics in source gameplay prose, with excerpts.

    Plot, production and review text cannot establish mechanics. Sentences with
    negation/comparison markers fail closed so another game's feature is not
    mistaken for an assertion about this game. No title or artwork is read.
    """
    passages = [('Introduction', wiki.get('introductionText') or '')]
    passages += [(section.get('heading') or 'Gameplay', section.get('text') or '')
                 for section in wiki.get('sections', []) if section.get('kind') == 'gameplay']
    found = {}
    for heading, passage in passages:
        for sentence in re.split(r'(?<=[.!?])\s+|\n+', passage):
            if MECHANIC_NEGATION_OR_COMPARISON.search(sentence):
                continue
            for rule, pattern, tags in MECHANIC_RULES:
                if rule in CENTRAL_SPORT_RULES and heading.casefold() not in {'introduction', 'gameplay'}:
                    continue
                if re.search(r'\b(?:mini[- ]?games?|bonus games?|side activities)\b', sentence, re.I):
                    continue
                match = re.search(pattern, sentence, re.I)
                if not match or rule in found:
                    continue
                start = max(0, match.start() - 100)
                end = min(len(sentence), match.end() + 180)
                found[rule] = {'rule': rule, 'tags': tags[:], 'sourceUrl': wiki.get('sourceUrl'),
                               'revisionId': wiki.get('lastRevisionId'), 'section': heading,
                               'sourceExcerpt': sentence[start:end],
                               'definition': 'Exact phrase in attributed source introduction/gameplay; comparison and negation sentences excluded.'}
    return list(found.values())


def load_entities(cache):
    result = {}
    for path in sorted((cache / 'entities').glob('*.json')):
        result.update(json.loads(path.read_text()).get('entities', {}))
    return result


def load_discovery(cache):
    main = cache / 'discovery-corrected.json'
    if not main.exists():
        main = cache / 'discovery.json'
    paths = [main] + [path for path in [cache / 'discovery-seeds.json', cache / 'discovery-sega.json'] if path.exists()]
    merged = {}
    for path in paths:
        for row in json.loads(path.read_text())['results']['bindings']:
            qid = row['game']['value'].rsplit('/', 1)[-1]
            merged[qid] = row
    return sorted(merged.values(), key=lambda row: (-int(row['sitelinks']['value']), row['game']['value'])), paths


def acquire_seed_entities(cache, seed_path):
    if not seed_path.exists() or (cache / 'STOP').exists():
        return
    config = json.loads(seed_path.read_text())
    titles = config.get('titles', [])
    if not titles:
        return
    digest = hashlib.sha256('|'.join(titles).encode()).hexdigest()[:20]
    params = {'action': 'wbgetentities', 'sites': 'enwiki', 'titles': '|'.join(titles),
              'props': 'info|labels|descriptions|claims|sitelinks', 'languages': 'en|mul', 'format': 'json'}
    data = fetch('https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode(params), cache / 'entities' / f'seeds-{digest}.json')
    rows, seeds = [], []
    for qid, entity in data.get('entities', {}).items():
        title = entity.get('sitelinks', {}).get('enwiki', {}).get('title')
        if not qid.startswith('Q') or not title:
            continue
        rows.append({'game': {'type': 'uri', 'value': 'http://www.wikidata.org/entity/' + qid},
                     'sitelinks': {'type': 'literal', 'value': str(len(entity.get('sitelinks', {})))}})
        seeds.append({'wikidataId': qid, 'wikipediaTitle': title,
                      'sourceUrl': 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(title.replace(' ', '_')),
                      'selection': config['definition'],
                      'audienceEvidence': {'method': 'Complete all-sites entity sitelink-list length returned by wbgetentities, not an editorial estimate.',
                                           'count': len(entity.get('sitelinks', {})), 'revision': entity.get('lastrevid'),
                                           'sourceUrl': 'https://www.wikidata.org/wiki/' + qid}})
    (cache / 'discovery-seeds.json').write_text(json.dumps({'definition': config['definition'], 'seeds': seeds, 'results': {'bindings': rows}}, ensure_ascii=False, indent=2) + '\n')


def load_labels(cache, entities):
    result = {}
    # Reuse the original open catalog's cached taxonomy labels without requests.
    for path in sorted((ROOT / '.cache' / 'wikidata').glob('*.json')):
        for qid, entity in json.loads(path.read_text()).get('entities', {}).items():
            if english_label(entity):
                result[qid] = {'labels': entity.get('labels', {})}
    for path in [cache / 'platform-labels.json', cache / 'related-labels.json']:
        if path.exists():
            result.update(json.loads(path.read_text()))
    for path in sorted((cache / 'related-labels').glob('*.json')):
        for qid, entity in json.loads(path.read_text()).get('entities', {}).items():
            if english_label(entity):
                result[qid] = {'labels': entity.get('labels', {})}
    result.update({qid: {'labels': entity.get('labels', {})} for qid, entity in entities.items() if english_label(entity)})
    return result


def discover(cache):
    labels = json.loads((cache / 'platform-labels.json').read_text())
    console, excluded = [], []
    for qid, entity in labels.items():
        status = classify_platforms([english_label(entity) or qid])['status']
        if status == 'reported-console-only':
            console.append(qid)
        elif status == 'non-console':
            excluded.append(qid)
    query = '''SELECT DISTINCT ?game ?sitelinks ?article WHERE {
 VALUES ?console { ''' + ' '.join('wd:' + qid for qid in console) + ''' }
 ?game wdt:P400 ?console; wdt:P31 wd:Q7889; wikibase:sitelinks ?sitelinks.
 ?article schema:about ?game; schema:isPartOf <https://en.wikipedia.org/>.
 FILTER(?sitelinks >= 1)
 FILTER NOT EXISTS { ?game wdt:P400 ?other. VALUES ?other { ''' + ' '.join('wd:' + qid for qid in excluded) + ''' } }
} ORDER BY DESC(?sitelinks) ASC(?game) LIMIT 10000'''
    (cache / 'corrected-query.sparql').write_text(query)
    return fetch('https://query.wikidata.org/sparql?' + urllib.parse.urlencode({'query': query, 'format': 'json'}), cache / 'discovery-corrected.json')


def acquire(cache, baseline, limit):
    if (cache / 'STOP').exists():
        print('Acquisition stop marker exists; using cached evidence only.', flush=True)
        return
    if not any((cache / name).exists() for name in ['discovery-corrected.json', 'discovery.json']):
        discover(cache)
    discovery, _ = load_discovery(cache)
    existing = {game.get('externalIds', {}).get('wikidata') for game in baseline}
    entities = load_entities(cache)
    qids = [row['game']['value'].rsplit('/', 1)[-1] for row in discovery]
    wanted = [qid for qid in qids if qid not in existing and qid not in entities][:limit or None]
    lock = threading.Lock()
    last_request = [0.0]

    def get(chunk, props, folder):
        if (cache / 'STOP').exists():
            return {}
        digest = hashlib.sha256('|'.join(chunk).encode()).hexdigest()[:20]
        path = cache / folder / f'{digest}.json'
        if not path.exists():
            # At most two in flight, and no more than one request starts/second.
            with lock:
                delay = 1.1 - (time.monotonic() - last_request[0])
                if delay > 0:
                    time.sleep(delay)
                last_request[0] = time.monotonic()
        params = {'action': 'wbgetentities', 'ids': '|'.join(chunk), 'props': props,
                  'languages': 'en|mul', 'sitefilter': 'enwiki', 'format': 'json'}
        return fetch('https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode(params), path).get('entities', {})

    chunks = [wanted[start:start + 50] for start in range(0, len(wanted), 50)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(get, chunk, 'info|labels|descriptions|claims|sitelinks', 'entities') for chunk in chunks]
        completed = 0
        for future in concurrent.futures.as_completed(futures):
            entities.update(future.result())
            completed += 1
            print(f'Acquired {completed}/{len(chunks)} new batches; {len(entities)} cached entities', flush=True)
            # Useful partial handoff while subsequent requests continue.
            if completed % 5 == 0:
                select(cache, baseline, cache / 'candidates.json', reviewed=False)
    labels = load_labels(cache, entities)
    related = sorted({qid for entity in entities.values() for prop in ['P400', 'P136', 'P178', 'P179'] for qid in ids(entity, prop)} - set(labels))
    chunks = [related[start:start + 50] for start in range(0, len(related), 50)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(get, chunk, 'labels', 'related-labels') for chunk in chunks]
        for future in concurrent.futures.as_completed(futures):
            labels.update(future.result())
    (cache / 'related-labels.json').write_text(json.dumps({qid: {'labels': entity.get('labels', {})} for qid, entity in labels.items()}, ensure_ascii=False))


def select(cache, baseline, output, reviewed=True, target=0):
    entities = load_entities(cache)
    labels = load_labels(cache, entities)
    discovery, discovery_paths = load_discovery(cache)
    counts = {row['game']['value'].rsplit('/', 1)[-1]: int(row['sitelinks']['value']) for row in discovery}
    seed_path = cache / 'discovery-seeds.json'
    seed_selections = {entry['wikidataId']: entry for entry in json.loads(seed_path.read_text()).get('seeds', [])} if seed_path.exists() else {}
    base_qids = {game.get('externalIds', {}).get('wikidata') for game in baseline}
    base_steam = {str(game['steamId']) for game in baseline if game.get('steamId')}
    base_igdb = {str(game.get('externalIds', {}).get('igdbSlug')) for game in baseline if game.get('externalIds', {}).get('igdbSlug')}
    base_names = {(title_key(game['name']), game.get('year')) for game in baseline}
    reference_full, reference_prefix, reference_metadata = steam_reference()
    reference_full = dict(reference_full)
    reference_prefix = dict(reference_prefix)
    for game in baseline:
        if not game.get('steamId'):
            continue
        row = {'steamId': game['steamId'], 'name': game['name'], 'year': game.get('year'),
               'platforms': game.get('platforms'), 'sourceUrl': f"https://store.steampowered.com/app/{game['steamId']}/"}
        key = base_title_key(game['name'])
        if not any(existing['steamId'] == row['steamId'] for existing in reference_full.get(key, [])):
            reference_full[key] = reference_full.get(key, []) + [row]
        if ':' in game['name']:
            key = base_title_key(game['name'].split(':', 1)[0])
            if not any(existing['steamId'] == row['steamId'] for existing in reference_prefix.get(key, [])):
                reference_prefix[key] = reference_prefix.get(key, []) + [row]
    pc_index = (reference_full, reference_prefix, reference_metadata)
    pc_holds, pc_allows = [], []
    entries, rejected, unresolved = [], {}, set()
    accepted_title_years, accepted_igdb_slugs = set(), set()
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    def reject(qid, reason):
        rejected.setdefault(reason, []).append(qid)

    for qid, entity in sorted(entities.items(), key=lambda item: (-counts.get(item[0], 0), item[0])):
        if qid in EXPLICIT_REVIEW_HOLDS:
            reject(qid, 'explicit-identity-scope-hold'); continue
        if qid in base_qids:
            reject(qid, 'baseline-wikidata-id'); continue
        original_name = english_label(entity)
        name = SOURCE_NAME_CORRECTIONS.get(qid, {}).get('name') or original_name
        if not name:
            reject(qid, 'missing-name'); continue
        platform_ids = ids(entity, 'P400')
        platforms = [english_label(labels.get(value, {})) or value for value in platform_ids]
        classification = classify_platforms(platforms)
        if classification['status'] != 'reported-console-only':
            reject(qid, 'platform-' + classification['status']); continue
        release_dates = [value for value in values(entity, 'P577') if isinstance(value, dict) and re.match(r'\+\d{4}-', value.get('time', ''))]
        years = [int(value['time'][1:5]) for value in release_dates]
        reported_year = min(years) if years else None
        year = SOURCE_YEAR_CORRECTIONS.get(qid, reported_year)
        if year is None:
            reject(qid, 'missing-release-year'); continue
        if year and year > datetime.datetime.now(datetime.timezone.utc).year:
            reject(qid, 'future-release'); continue
        if year == datetime.datetime.now(datetime.timezone.utc).year:
            today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
            known_dates = [value['time'][1:11].replace('-00', '-01') for value in release_dates]
            if known_dates and min(known_dates) > today:
                reject(qid, 'future-release-date'); continue
        if re.search(r'\b(?:upcoming|unreleased|cancelled|canceled|planned)\b', entity.get('descriptions', {}).get('en', {}).get('value', ''), re.I):
            reject(qid, 'unreleased-or-cancelled'); continue
        if (title_key(name), year) in base_names:
            reject(qid, 'uncertain-title-or-edition-duplicate'); continue
        pc_matches = steam_title_matches(name, pc_index)
        unresolved_matches, allowed_matches = [], []
        for match in pc_matches:
            override = STEAM_TITLE_ALLOW_OVERRIDES.get((qid, match['steamId']))
            if override and override['consoleYear'] == year and override['pcYear'] == match['year']:
                allowed_matches.append({'match': match, 'override': override})
            else:
                unresolved_matches.append(match)
        if unresolved_matches:
            pc_holds.append({'wikidataId': qid, 'name': name, 'year': year, 'matches': unresolved_matches})
            reject(qid, 'uncertain-title-or-edition-duplicate'); continue
        if allowed_matches:
            pc_allows.append({'wikidataId': qid, 'name': name, 'year': year, 'allowedMatches': allowed_matches})
        if (title_key(name), year) in accepted_title_years:
            reject(qid, 'new-candidate-title-year-duplicate'); continue
        if set(str(value) for value in values(entity, 'P1733')) & base_steam or set(str(value) for value in values(entity, 'P5794')) & base_igdb:
            reject(qid, 'baseline-store-identifier'); continue
        original_description = entity.get('descriptions', {}).get('en', {}).get('value', '')
        if NON_GAME.search(original_description):
            reject(qid, 'non-game-or-compilation'); continue
        title = entity.get('sitelinks', {}).get('enwiki', {}).get('title')
        if not title:
            reject(qid, 'missing-enwiki'); continue
        if qid not in SOURCE_NAME_CORRECTIONS and ':' in title and title_key(name) == title_key(title.split(':', 1)[0]) and title_key(name) != title_key(title):
            reject(qid, 'possible-truncated-source-name'); continue
        genre_labels = [english_label(labels.get(value, {})) or value for value in ids(entity, 'P136')]
        unresolved.update(value for value in ids(entity, 'P136') if not english_label(labels.get(value, {})))
        tags = list(dict.fromkeys(tag for genre in genre_labels for tag in TAXONOMY.get(genre, [])))
        description_genre = next((phrase for phrase in sorted(DESCRIPTION_GENRES, key=len, reverse=True)
                                  if re.search(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', original_description, re.I)), None) if not tags else None
        if description_genre:
            tags = DESCRIPTION_GENRES[description_genre][:]
        if not tags:
            reject(qid, 'unmapped-genre'); continue
        source_url = 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(title.replace(' ', '_'))
        game = {'id': 'wikidata-' + qid, 'steamId': None, 'name': name, 'year': year,
                'description': original_description or None,
                'genres': list(dict.fromkeys(tag for genre in genre_labels for tag in TAXONOMY.get(genre, [])[:1])) or tags[:1],
                'tags': tags, 'categories': [],
                'platforms': list(dict.fromkeys(PLATFORMS.get(value, value) for value in platforms)),
                'positive': None, 'negative': None, 'reviewCount': None, 'rating': None, 'popularity': None,
                'cover': None,
                'developer': ', '.join(english_label(labels.get(value, {})) for value in ids(entity, 'P178') if english_label(labels.get(value, {}))) or None,
                'externalIds': {'wikidata': qid}, 'wikipediaTitle': title, 'url': source_url,
                'audience': {'source': 'wikidata-sitelinks', 'count': counts.get(qid, 0), 'definition': 'Number of Wikimedia project sitelinks; encyclopedia coverage, not reviews, sales or players.', 'confidence': 'medium'},
                'source': {'name': 'Wikidata', 'url': 'https://www.wikidata.org/wiki/' + qid, 'revision': entity.get('lastrevid'), 'license': 'CC0',
                           'wikipediaUrl': source_url, 'originalGenres': genre_labels,
                           'reportedReleaseDates': release_dates,
                           'reportedPlatformClaims': [{'id': value, 'label': label} for value, label in zip(platform_ids, platforms)]}}
        if description_genre:
            game['source']['genreDescriptionEvidence'] = {'sourceUrl': game['source']['url'], 'revision': entity.get('lastrevid'),
                                                         'rawDescription': original_description, 'mappedPhrase': description_genre,
                                                         'mappedTags': tags[:], 'definition': 'Exact whitelisted genre phrase in source identity description; no title inference.'}
        if qid in SOURCE_NAME_CORRECTIONS:
            game['source']['nameCorrection'] = {**SOURCE_NAME_CORRECTIONS[qid], 'originalWikidataLabel': original_name,
                                                'wikidataRevision': entity.get('lastrevid')}
        if qid in seed_selections:
            game['source']['editorialDiscoverySeed'] = seed_selections[qid]
        if qid in SOURCE_YEAR_CORRECTIONS:
            game['source']['releaseYearCorrection'] = {'reportedWikidataYear': reported_year, 'year': year,
                                                       'sourceUrl': source_url, 'definition': 'Exact identity-checked source introduction reports the earlier original release; original P577 statements remain retained.'}
        steam_ids = [int(value) for value in values(entity, 'P1733') if str(value).isdigit()]
        if steam_ids:
            # Presence of any Steam store identifier warrants review even if it
            # is missing from the current PC snapshot.
            reject(qid, 'reported-steam-release'); continue
        if values(entity, 'P5794'):
            game['externalIds']['igdbSlug'] = str(values(entity, 'P5794')[0])
            if game['externalIds']['igdbSlug'] in accepted_igdb_slugs:
                reject(qid, 'new-candidate-igdb-duplicate'); continue
        franchises = [english_label(labels.get(value, {})) for value in ids(entity, 'P179') if english_label(labels.get(value, {}))]
        if franchises:
            game['franchise'] = franchises[0]
        if reviewed:
            wiki_path = cache / 'wikipedia' / f'{qid}.json'
            if not wiki_path.exists():
                reject(qid, 'pending-wikipedia'); continue
            wiki = json.loads(wiki_path.read_text())
            if not apply_wikipedia_review(game, wiki, now):
                reject(qid, 'wikipedia-review-gate'); continue
            game['platformReview']['pcCatalogTitleReview'] = {'sourceUrl': reference_metadata['sourceUrl'],
                                                              'checkedGameCount': reference_metadata.get('gameCount'),
                                                              'definition': reference_metadata['definition'],
                                                              'allowedUnrelatedTitleMatches': allowed_matches}
        entries.append({'game': game})
        accepted_title_years.add((title_key(name), year))
        if game['externalIds'].get('igdbSlug'):
            accepted_igdb_slugs.add(game['externalIds']['igdbSlug'])
    entries.sort(key=lambda entry: (-entry['game']['audience']['count'], entry['game']['id']))
    if target:
        entries = entries[:target]
    result = {'source': 'Wikidata and Wikipedia', 'fetchedAt': now,
              'definition': 'Additive candidates with recognized console/handheld platform claims. Final entries require identity-checked Wikipedia narrative, linked artwork, platform infobox and conservative PC/mobile port review. This is source-reported coverage, not independently verified exclusivity.',
              'reviewed': reviewed, 'acquiredEntityCount': len(entities),
              'explicitReviewHolds': EXPLICIT_REVIEW_HOLDS,
              'pcTitleReview': {**reference_metadata, 'heldCandidateCount': len(pc_holds), 'sourceBackedUnrelatedTitleAllowCount': len(pc_allows)},
              'discovery': {'cacheFilenames': [path.name for path in discovery_paths],
                            'definition': 'Broad public discovery followed by per-record platform, identity, narrative and artwork gates; discovery membership alone never establishes console status.'},
              'rejectionCounts': {reason: len(qids) for reason, qids in sorted(rejected.items())},
              'entries': entries}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    (cache / 'rejected.json').write_text(json.dumps(rejected, indent=2) + '\n')
    (cache / 'missing-genre-ids.json').write_text(json.dumps(sorted(unresolved)) + '\n')
    (cache / 'steam-title-review.json').write_text(json.dumps({'reference': reference_metadata, 'reviewHolds': pc_holds, 'sourceBackedAllows': pc_allows}, ensure_ascii=False, indent=2) + '\n')
    print(f'Wrote {len(entries):,} {"reviewed" if reviewed else "pending-review"} candidates to {output}', flush=True)
    return result


def apply_wikipedia_review(game, wiki, now):
    """Attach exact source evidence; pipeline cache schema is identity checked."""
    # Cache schema is intentionally explicit; missing evidence cannot pass.
    if wiki.get('wikidataId') != game['externalIds']['wikidata']:
        return False
    text = wiki.get('sourceText') or wiki.get('text') or ''
    if hashlib.sha256(text.encode()).hexdigest() != wiki.get('sourceTextSha256'):
        return False
    introduction = wiki.get('introductionText') or text[:2000]
    first_sentence = re.split(r'(?<=[.!?])\s+', introduction, maxsplit=1)[0]
    primary_compilation = re.search(r'\bis\s+(?:an?|the)\s+.{0,75}\b(?:(?:video[ -])?game\s+compilation|video[ -]game\s+(?:series|franchise)|compilation of|collection of\s+(?:video\s+)?games|downloadable content|expansion pack|season pass)\b', first_sentence, re.I)
    if MULTI_GAME_INTRO.search(introduction) or primary_compilation or re.search(r'(?:^|[.!?]\s+)A compilation of\b', introduction[:1200], re.I):
        return False
    if re.search(r'\b(?:is|was)\s+(?:an?|the)\s+(?:[\w-]+\s+){0,4}(?:upcoming|unreleased|cancelled|canceled|planned)\b', introduction[:800], re.I):
        return False
    evidence = wiki.get('platformEvidence') or {}
    cover = wiki.get('artwork', {}).get('cover')
    if not wiki.get('platformEvidenceChecked') or not evidence.get('found') or evidence.get('pcOrMobileIndicators'):
        return False
    # The same console-only scope also excludes arcade and historical computer
    # platforms. Inspect the retained field, including link targets/labels, rather
    # than treating a PC/mobile-only indicator list as exhaustive evidence.
    raw_platforms = re.sub(r'<!--[\s\S]*?-->|<ref\b[^>]*>[\s\S]*?</ref\s*>|<ref\b[^>]*/\s*>', '', evidence.get('raw', ''), flags=re.I)
    platform_tokens = []
    for link in re.findall(r'\[\[([^\]]+)\]\]', raw_platforms):
        platform_tokens.extend(re.sub(r'\s*\((?:console|video game console|handheld game console)\)$', '', part.strip(), flags=re.I) for part in link.split('|'))
    plain_platforms = re.sub(r'\{\{\s*(?:plainlist|flatlist|hlist|ubl|unbulleted list|unbulletedlist|nowrap)\s*\|', '', evidence.get('plainText', ''), flags=re.I)
    plain_platforms = plain_platforms.replace('}}', '')
    platform_tokens.extend(part.strip(' *#{}') for part in re.split(r'[,;\n|]|<br\s*/?>', plain_platforms, flags=re.I))
    infobox_classification = classify_platforms(platform_tokens)
    non_console = list(dict.fromkeys(infobox_classification['nonConsolePlatforms'] + ARCADE_PLATFORM.findall(evidence.get('plainText', ''))))
    if non_console:
        return False
    reported_hardware = classify_platforms(game.get('platforms'))['consolePlatforms']
    displayed_hardware = infobox_classification['consolePlatforms'][:]
    auxiliary_review = []
    if not displayed_hardware:
        for channel in infobox_classification['auxiliaryPlatforms']:
            compatible = AUXILIARY_HARDWARE_COMPATIBILITY.get(channel, [])
            supported = [platform for platform in reported_hardware if platform in compatible]
            if supported:
                displayed_hardware.extend(supported)
                auxiliary_review.append({'sourceChannelOrPeripheral': channel, 'supportedReportedHardware': supported,
                                          'definition': 'Explicit channel/peripheral compatibility plus concrete Wikidata hardware claim; the channel alone never establishes a release.'})
        if not displayed_hardware:
            return False
    if len(text.split()) < 40 or not cover:
        return False
    full_text = wiki.get('fullArticleText') or wiki.get('fullText')
    full_hash = wiki.get('fullArticleTextSha256') or wiki.get('fullTextSha256')
    if not full_text or hashlib.sha256(full_text.encode()).hexdigest() != full_hash:
        return False
    port_indicators, reviewed_port_exclusions = review_article_ports(game['externalIds']['wikidata'], wiki, full_text, full_hash)
    if port_indicators:
        return False
    source_url = wiki.get('sourceUrl') or game['source']['wikipediaUrl']
    revision = wiki.get('platformEvidenceRevisionId') or wiki.get('lastRevisionId')
    if not source_url or not revision:
        return False
    game['description'] = text
    game['cover'] = cover
    mechanic_evidence = source_mechanic_tags(wiki)
    if game['externalIds']['wikidata'] == 'Q3120589':
        mechanic_evidence = [item for item in mechanic_evidence if item['rule'] not in {'2d-fighting', '3d-fighting'}]
        game['genres'] = ['Beat em up']
        game['tags'] = [tag for tag in game.get('tags', []) if tag not in {'Fighting', '2D Fighter', '3D Fighter'}]
        game['tags'] = list(dict.fromkeys(game['tags'] + ['Beat em up', 'Action']))
    if mechanic_evidence:
        game['tags'] = list(dict.fromkeys((game.get('tags') or []) + [tag for evidence in mechanic_evidence for tag in evidence['tags']]))
        game['source']['mechanicTagEvidence'] = mechanic_evidence
    if game['source'].get('nameCorrection'):
        game['source']['nameCorrection']['sourceRevisionId'] = wiki.get('lastRevisionId')
    if game['source'].get('releaseYearCorrection'):
        game['source']['releaseYearCorrection']['sourceRevisionId'] = wiki.get('lastRevisionId')
    if game['externalIds']['wikidata'] in SOURCE_PRODUCT_SCOPES:
        game['productScope'] = {**SOURCE_PRODUCT_SCOPES[game['externalIds']['wikidata']],
                                'sourceRevisionId': wiki.get('lastRevisionId')}
    game['platforms'] = list(dict.fromkeys(displayed_hardware))
    game['source']['platformsDefinition'] = 'Conservative displayed hardware from exact recognized names in the identity-checked Wikipedia platform field. Wikidata P400 is retained separately; unsupported P400 hardware is not unioned into display. Auxiliary-only fields require an explicit compatible concrete-hardware review.'
    if game['externalIds']['wikidata'] == 'Q105959371':
        game['productScope'] = {'kind': 'separate adventure', 'includedWith': "Super Mario 3D World + Bowser's Fury",
                                'separatelySold': False,
                                'definition': "Bowser's Fury is a separate original adventure packaged with Super Mario 3D World; packaging does not make this a straightforward port or a compilation record.",
                                'sourceUrl': 'https://www.nintendo.com/us/whatsnew/super-mario-3d-world-bowsers-fury-pounces-onto-nintendo-switch/'}
    game['descriptionSource'] = {'name': 'Wikipedia', 'url': source_url, 'revisionId': wiki.get('lastRevisionId') or revision,
                                 'pageId': wiki.get('pageId'),
                                 'license': 'CC BY-SA 4.0', 'licenseUrl': 'https://creativecommons.org/licenses/by-sa/4.0/',
                                 'definition': 'Attributed source narrative retained for discovery-description authoring.'}
    game['platformReview'] = {'sourceUrl': source_url, 'revisionId': revision, 'infobox': evidence,
                              'sourcePlatformClassification': {'nonConsoleIndicators': non_console,
                                                               'recognizedConsolePlatforms': infobox_classification['consolePlatforms'],
                                                               'unresolvedPlatformTokens': infobox_classification['unknownPlatforms'],
                                                               'wikidataOnlyHardware': [platform for platform in reported_hardware if platform not in displayed_hardware],
                                                               'wikipediaOnlyHardware': [platform for platform in displayed_hardware if platform not in reported_hardware],
                                                               'auxiliaryHardwareReview': auxiliary_review},
                              'articlePortIndicators': port_indicators, 'reviewedAt': now,
                              'scope': 'Reported Wikidata platforms, identity-checked Wikipedia platform infobox, and conservative article port references; release histories may be incomplete.'}
    if reviewed_port_exclusions:
        game['platformReview']['reviewedPortExclusions'] = reviewed_port_exclusions
    correction = SOURCE_PLATFORM_CORRECTIONS.get(game['externalIds']['wikidata'])
    if correction:
        game['platformReview']['sourcePlatformCorrection'] = {**correction, 'originalReportedPlatforms': game['platforms'][:],
                                                             'sourceUrl': source_url, 'revisionId': revision}
        game['platforms'] = correction['platforms'][:]
    if wiki.get('artwork', {}).get('fileUrl'):
        game['artworkSource'] = {'name': 'Wikipedia pageimages thumbnail link', 'url': source_url, 'fileUrl': wiki['artwork']['fileUrl'],
                                 'rights': 'Linked artwork retains the respective owners’ rights. See the file page for copyright rationale/license; no image data is bundled.'}
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=CACHE)
    frozen_baseline = CACHE / 'baseline' / 'games.json.gz'
    parser.add_argument('--baseline', type=Path, default=frozen_baseline if frozen_baseline.exists() else ROOT / 'dist/data/games.json.gz')
    parser.add_argument('--output', type=Path, help='Defaults to the reviewed production source; --candidates defaults to the ignored cache')
    parser.add_argument('--acquire', action='store_true')
    parser.add_argument('--candidates', action='store_true', help='Write pending-review handoff; never suitable for production')
    parser.add_argument('--limit', type=int, default=0, help='Limit new metadata acquisitions; zero means all discovered candidates')
    parser.add_argument('--target', type=int, default=0, help='Maximum accepted records, ordered by encyclopedia coverage')
    parser.add_argument('--seed-titles', type=Path, default=ROOT / 'scripts/console-expansion-seeds.json', help='Exact editorial article-title lookup seeds; all ordinary review gates still apply')
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    baseline = read_baseline(args.baseline)
    if args.acquire:
        acquire_seed_entities(args.cache, args.seed_titles)
        acquire(args.cache, baseline, args.limit)
    output = args.output or (args.cache / 'candidates.json' if args.candidates else ROOT / 'scripts/console-expansion.json')
    select(args.cache, baseline, output, reviewed=not args.candidates, target=args.target)


if __name__ == '__main__':
    main()
