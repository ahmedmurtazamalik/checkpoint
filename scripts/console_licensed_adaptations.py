"""Replay studio credits and gameplay across licensed console adaptations."""

import console_azure_dreams_sources as azure_dreams
import console_licensed_print_variants as print_variants

SURMA = 'wikidata-Q2057458'
SIMPSONS = 'wikidata-Q1139044'
JUSTICE = 'wikidata-Q2312016'
BULLETPROOF = 'wikidata-Q2308021'
CROUCHING_TIGER = 'wikidata-Q264736'
LEGENDS_WRESTLING_II = 'wikidata-Q290981'
WWF_WAR_ZONE = 'wikidata-Q2484999'
WWF_ATTITUDE = 'wikidata-Q2015773'
KILLER_TOMATOES = 'wikidata-Q2068615'
ROCKY = 'wikidata-Q593897'
HERCULES = 'wikidata-Q3133955'
PUGSLEY = 'wikidata-Q2705249'
AGURI = 'wikidata-Q2827341'
BATMAN_JOKER = 'wikidata-Q555897'
CASTLEWEEN = 'wikidata-Q2941476'
SURMA_TITLE = 'Mission: Impossible – Operation Surma'
SIMPSONS_TITLE = 'The Simpsons Game'
JUSTICE_TITLE = 'Justice League Heroes'
BULLETPROOF_TITLE = '50 Cent: Bulletproof'
CROUCHING_TIGER_TITLE = 'Crouching Tiger, Hidden Dragon'
LEGENDS_WRESTLING_TITLE = 'Legends of Wrestling II'
WWF_WAR_ZONE_TITLE = 'WWF War Zone'
WWF_ATTITUDE_TITLE = 'WWF Attitude'
KILLER_TOMATOES_TITLE = 'Attack of the Killer Tomatoes'
ROCKY_TITLE = 'Rocky'
HERCULES_TITLE = 'Hercules: The Legendary Journeys'
PUGSLEY_TITLE = "The Addams Family: Pugsley's Scavenger Hunt"
AGURI_TITLE = 'Aguri Suzuki F-1 Super Driving'
BATMAN_JOKER_TITLE = 'Batman: Return of the Joker'
CASTLEWEEN_TITLE = 'Castleween'
SURMA_HOME = ['Xbox', 'PlayStation 2']
SURMA_GBA = 'https://www.gamespot.com/reviews/mission-impossible-operation-surma-review/1900-6085980/'
SURMA_GC = 'https://www.maniac.de/tests/mission-impossible-operation-surma-im-klassik-test-gc/'
SURMA_CONSOLE_REVIEW = 'https://www.gamespot.com/reviews/mission-impossible-operation-surma-review/1900-6085307/'
SURMA_LAUNCH = 'https://www.nintendoworldreport.com/pr/9201/mission-impossible-gba-ships'
SURMA_LAUNCH_TITLE = 'MISSION: IMPOSSIBLE® - OPERATION SURMA'
SURMA_MANUAL = 'https://www.videogamemanual.com/gba/Mission%20Impossible%20-%20Operation%20Surma%20%28USA%29.pdf'
SIMPSONS_HIGH = ['Xbox 360', 'PlayStation 3']
SIMPSONS_REBELLION = ['Wii', 'PlayStation 2', 'PSP']
SIMPSONS_HIGH_REVIEW = 'https://www.gamespot.com/reviews/the-simpsons-game-review/1900-6181996/'
SIMPSONS_REBELLION_LAYOUT = 'https://worthplaying.com/article/2007/9/19/news/45211-the-simpsons-game-all-9-screens/'
SIMPSONS_DS = 'https://www.nintendo.com/en-gb/Games/Nintendo-DS/The-Simpsons-Game-273344.html'
SIMPSONS_LAUNCH = 'https://s204.q4cdn.com/701424631/files/doc_news/2007/10/1/313881.pdf'
SIMPSONS_TRADE = 'https://www.waste.org/lostchocolatelab/SAMPLE/Dev80_web.pdf'
SIMPSONS_STAFF = 'https://www.gamedeveloper.com/production/five-years-20-lessons-20-ds-games'
JUSTICE_PUBLISHER = 'https://www.superherohype.com/news/92021-justice-league-heroes-hits-stores-oct-17'
JUSTICE_HANDHELDS = 'https://www.awn.com/news/wb-interactive-brings-justice-league-heroes-games-gameboy-ds'
JUSTICE_GROUP = 'https://worthplaying.com/article/2006/10/2/news/36665-justice-league-heroes-all-10-new-screens/'
JUSTICE_PS2 = 'https://worthplaying.com/article/2006/11/3/reviews/37496-ps2-review-justice-league-heroes/'
JUSTICE_XBOX = 'https://www.gamespot.com/reviews/justice-league-heroes-review/1900-6160457/'
JUSTICE_PSP = 'https://www.gamespot.com/reviews/justice-league-heroes-review/1900-6162815/'
JUSTICE_DS = 'https://www.gamespot.com/reviews/justice-league-heroes-review/1900-6160794/'
BULLET_HOME = ['PlayStation 2', 'Xbox']
BULLET_HOME_REVIEW = 'https://www.gamespot.com/reviews/50-cent-bulletproof-review/1900-6140474/'
BULLET_PSP = 'https://www.gamespot.com/reviews/50-cent-bulletproof-review/1900-6156822/'
BULLET_HOME_LAUNCH = 'https://www.gamespot.com/articles/50-cent-cashes-in-early/1100-6140110/'
BULLET_HOME_GUIDE = 'https://www.ogxbox.co.uk/media/com_eshop/attachments/50_Cent_Bulletproof_Strategy_Guide_Book.pdf'
BULLET_STUDIO_PORTFOLIO = 'https://www.high-voltage.com/our-games-cat/2005/'
CROUCHING_TIGER_HOME = ['PlayStation 2', 'Xbox']
CROUCHING_TIGER_HOME_REVIEW = 'https://www.gamespot.com/reviews/crouching-tiger-hidden-dragon-review/1900-6085964/'
CROUCHING_TIGER_HOME_REVIEW_ID = '67cd3c81454ea2012b4dc4be'
CROUCHING_TIGER_GBA = 'https://www.worthplaying.com/article/2004/2/19/reviews/15345-gba-review-crouching-tiger-hidden-dragon/'
CROUCHING_TIGER_ESP = ('https://web.archive.org/web/20040216064759id_/'
                      'http://www.esp-web.co.jp:80/products/cthd/index.html')
CROUCHING_TIGER_UBISOFT = 'https://www.nintendoworldreport.com/news/9045/crouch-and-hide-on-gba'
CROUCHING_TIGER_GBA_STUDIO = 'https://www.gamespot.com/articles/first-look-crouching-tiger-hidden-dragon/1100-6075688/'
CROUCHING_TIGER_GBA_CREDITS = 'https://www.mobygames.com/game/18940/crouching-tiger-hidden-dragon/credits/gameboy-advance/'
LEGENDS_GBA_MANUAL = 'https://www.videogamemanual.com/gba/Legends%20of%20Wrestling%20II%20%28USA%29.pdf'
LEGENDS_MANUAL_TITLE = 'LEGENDS OF WRESTLING™ 2'
LEGENDS_HOME_GUIDE = 'https://www.ogxbox.co.uk/media/com_eshop/attachments/Legends_Of_Wrestling_2p_Strategy_Guide_2004_Book.pdf'
LEGENDS_HOME_GUIDE_TITLE = 'Legends of Wrestling™ 2'
LEGENDS_HOME_GUIDE_HARDWARE = 'move (for example: The Triangle Button for PS2; the Y Button for GameCube and X-Box).'
LEGENDS_HOME = ['PlayStation 2', 'GameCube', 'Xbox']
LEGENDS_PS2_REVIEW = 'https://www.gamespot.com/reviews/legends-of-wrestling-ii-review/1900-2901145/'
LEGENDS_XBOX_REVIEW = 'https://www.gamespot.com/reviews/legends-of-wrestling-ii-review/1900-2901152/'
LEGENDS_GC_REVIEW = 'https://www.nintendoworldreport.com/review/4038/legends-of-wrestling-ii-gamecube'
WWF_WAR_ZONE_PS = 'https://www.gamespot.com/reviews/wwf-war-zone-review/1900-2546112/'
WWF_WAR_ZONE_N64 = 'https://www.gamespot.com/reviews/wwf-war-zone-review/1900-2543723/'
WWF_WAR_ZONE_GB = 'https://www.videogamemanual.com/gameboy/WWF%20War%20Zone%20%28USA%29.pdf'
WWF_WAR_ZONE_PS_LAUNCH = ('https://web.archive.org/web/20040826001706id_/'
                          'http://www.acclaim.com/company/pressReleases/product/WWFWarzonePSXRocks.html')
WWF_WAR_ZONE_N64_LAUNCH = ('https://web.archive.org/web/20040826001231id_/'
                           'http://www.acclaim.com/company/pressReleases/product/WWFWarZone64Ships.html')
WWF_WAR_ZONE_GB_CREDITS = 'https://www.mobygames.com/game/52125/wwf-war-zone/credits/gameboy/?autoplatform=true'
WWF_WAR_ZONE_N64_CREDITS = 'https://www.mobygames.com/game/4598/wwf-war-zone/credits/n64/'
WWF_ATTITUDE_PS = 'https://www.gamespot.com/reviews/wwf-attitude-review/1900-2546697/'
WWF_ATTITUDE_N64 = 'https://www.gamespot.com/reviews/wwf-attitude-review/1900-2544076/'
WWF_ATTITUDE_DC = 'https://www.gamespot.com/reviews/wwf-attitude-review/1900-2540043/'
WWF_ATTITUDE_GBC = 'https://www.videogamemanual.com/gbc/WWF%20Attitude%20%28USA%29.pdf'
WWF_ATTITUDE_DC_LAUNCH = ('https://web.archive.org/web/20040826001659id_/'
                          'http://www.acclaim.com/company/pressReleases/product/WWFAttitudeDCShips.html')
WWF_ATTITUDE_GBC_CREDITS = 'https://www.mobygames.com/game/62779/wwf-attitude/credits/gameboy-color/'
WWF_ATTITUDE_N64_MANUAL = 'https://nintendo64.pl/wp-content/uploads/WWF-Attitude-AUS.pdf'
WWF_WAR_ZONE_MANUAL_TITLE = 'WAR ZONE™'
WWF_WAR_ZONE_MANUAL_HARDWARE = 'WAR ZONE™Game Pak as described in your\nNINTENDO®GAME BOY® instruction manual.'
WWF_ATTITUDE_MANUAL_TITLE = 'Do you have an Attitude?'
WWF_ATTITUDE_MANUAL_HARDWARE = 'GAME BOY® COLOR VIDEO GAME SYSTEM.'
KILLER_TOMATOES_NES_MANUAL = 'https://www.digitpress.com/library/manuals/nes/Attack%20of%20the%20Killer%20Tomatoes.pdf'
KILLER_TOMATOES_GB_MANUAL = 'https://www.videogamemanual.com/gameboy/Attack%20of%20the%20Killer%20Tomatoes%20%28USA%29.pdf'
KILLER_TOMATOES_GB_CREDITS = 'https://www.mobygames.com/game/55380/attack-of-the-killer-tomatoes/credits/gameboy/'
ROCKY_PS2 = 'https://worthplaying.com/article/2003/1/10/reviews/7671-ps2-review-rocky/'
ROCKY_XBOX = 'https://www.worthplaying.com/article/2002/12/11/reviews/7315-xbox-review-rocky/'
ROCKY_GC = 'https://www.nintendoworldreport.com/review/4032/rocky-gamecube'
ROCKY_GBA = 'https://www.videogamemanual.com/gba/Rocky%20%28USA%29.pdf'
ROCKY_LICENSE = 'https://news.cision.com/rage-software/r/re-agreement%2Ce60239'
ROCKY_PORTS = 'https://www.gamespot.com/articles/rage-enters-into-developer-agreement/1100-2860331/'
ROCKY_STUDIO_RELEASE = 'https://n-europe.com/news/news-2-new-games-announced/'
ROCKY_XBOX_SHIPMENT = 'https://www.gamespot.com/articles/rocky-fights-his-way-onto-the-xbox/1100-2897358/'
HERCULES_N64 = 'https://www.gamespot.com/reviews/hercules-the-legendary-journey-review/1900-2685360/'
HERCULES_N64_REVIEW_ID = '3b747dccee8e8ceeb666abc4'
HERCULES_N64_MANUAL = 'https://www.videogamemanual.com/n64/Hercules%20-%20The%20Legendary%20Journeys%20%28USA%29.pdf'
HERCULES_N64_STUDIO = 'https://www.gamespot.com/articles/hercules-the-legendary-journeys-first-impressions/1100-2544528/'
HERCULES_GBC = 'https://gamesdb.launchbox-app.com/games/details/21362-hercules-the-legendary-journeys'
HERCULES_GBC_CREDITS = 'https://www.mobygames.com/game/149123/hercules-the-legendary-journeys/credits/gameboy-color/'
PUGSLEY_NES = ('https://www.thegameisafootarcade.com/wp-content/uploads/2017/02/'
               'The-Addams-Family-Pugsleys-Scavenger-Hunt-Game-Manual.pdf')
PUGSLEY_SNES = ('https://archive.org/download/addams-family-the-pugsleys-scavenger-hunt-usa/'
                'Addams%20Family%2C%20The%20-%20Pugsley%27s%20Scavenger%20Hunt%20%28USA%29.pdf')
PUGSLEY_GB = 'https://www.game-boy-database.com/back/38.jpg'
PUGSLEY_NES_PRODUCTION = 'https://www.gamesthatwerent.com/2025/05/the-addams-family-pugsleys-scavenger-hunt-nes-prototypes/'
PUGSLEY_GB_STAFF = 'https://gamefaqs.gamespot.com/gameboy/585599-the-addams-family-pugsleys-scavenger-hunt/credit'
PUGSLEY_SNES_STAFF = 'https://www.nintendolife.com/reviews/2010/10/addams_family_pugsleys_scavenger_hunt_retro'
AGURI_SNES = ('https://archive.org/download/aguri-suzuki-super-f-1-driving/'
              'Aguri%20Suzuki%20Super%20F-1%20Driving%20%28%20PAL%20%29.pdf')
AGURI_GB = 'https://www.game-boy-database.com/back/3085.jpg'
AGURI_GB_STAFF = 'https://gdri.smspower.org/wiki/index.php/Pixel_(credits)'
AGURI_GB_ROLE = 'https://gamefaqs.gamespot.com/gameboy/569803-suzuki-aguri-no-f-1-super-driving/data'
AGURI_SNES_STAFF = 'https://www.mobygames.com/game/23137/redline-f1-racer/credits/snes/'
AGURI_SNES_ROLE = 'https://www.mobygames.com/game/23137/redline-f1-racer/'
AGURI_SNES_SHA = 'dc939fe5a8cfadbdfb947f2ef41cb5b0bc03812f40cb17f1312ed0844df964f8'
PUGSLEY_MANUAL_TITLES = {
    PUGSLEY_NES: ('NES', '8e03e4f5c2a8fd60b370f677aff732f520cf5e4d905da884afdda22a27c76eee', 'Pugsley’s Scavenger Hunt'),
    PUGSLEY_SNES: ('SNES', 'f04ff1875be7350243901296161d245d5d3a63baf4abc3fb4f3bba7b4afcc21d', 'PUGSLEY’S SCAVENGER HUNT'),
}
BATMAN_NES = 'https://www.retrogames.cz/manualy/NES/Batman-Return_of_the_Joker_-_NES_-_Manual.pdf'
BATMAN_GENESIS = 'https://www.retrogames.cz/manualy/Genesis/Batman-Revenge_of_the_Joker_-_Genesis_-_Manual.pdf'
BATMAN_NES_SHA = '64b72967d87439baf32b0c12051c566b3b45f44183173620e9d0953219287915'
BATMAN_GENESIS_SHA = '3053df5817447115e7cb0dfd2cc8df0d23eff6860706a22c7876e24c1a0cf1f2'
CASTLEWEEN_PRESS = ('https://web.archive.org/web/20030611121126id_/'
                    'http://www.wanadoo-edition.com/uk/presse/presse/DPCastleweenUK.pdf')
CASTLEWEEN_PRESS_SHA = '90eb10bf9061ed540341183b6d57eaec8c8efb739f746940c7ed595c563094a5'
CASTLEWEEN_GBA = 'https://www.videogamemanual.com/gba/Spirits%20%26%20Spells%20%28USA%29.pdf'
CASTLEWEEN_GBA_SHA = '1def3f74ef9dbf192e685071172a6cf57506ab2d32c119cbdde1969f790ae179'
CASTLEWEEN_HOME = ['PlayStation 2', 'GameCube']
BEAST_WARS_STUDIOS = 'archived-beast-wars-transmetals-development-credits'
BEAST_WARS_N64_CREDITS = 'https://raido.moe/staff/n64/n64_transformers_beast_wars_metals_64.html'
BEAST_WARS_PS_CREDITS = 'https://raido.moe/staff/ps1/ps1_transformers_beast_wars_metals.html'
ASTERIX_STUDIOS = 'archived-asterix-original-development-credits'
ASTERIX_PROGRAMMER = 'https://threadreaderapp.com/thread/1013518900640837633.html'
ASTERIX_INTERVIEW = ('https://www.3djuegos.com/game-boy/noticias/'
                     'aventuras-nintendo-uno-mejores-desconocidos-estudios-espanoles')
ASTERIX_TRADE = 'https://retrocdn.net/images/2/22/MAN%21AC_DE_1993-11.pdf'
MR_NUTZ = 'wikidata-Q2757541'
MR_NUTZ_STUDIOS = 'archived-mr-nutz-original-development-credits'
MR_NUTZ_PUBLISHER = 'archived-mr-nutz-regional-publishing-credits'
MR_NUTZ_HARDWARE = ['SNES', 'Sega Genesis', 'Game Boy', 'Game Boy Color', 'Game Boy Advance']
MR_NUTZ_ADANE = 'https://grospixels.com/site/interadane.php'
MR_NUTZ_DJAN = 'https://codetapper.com/amiga/interviews/marc-djan/'
MR_NUTZ_MICROIDS = 'https://mb.cision.com/Main/13674/2679915/950112.pdf'
MR_NUTZ_BRIMBLE = 'https://allisterbrimble.com/works/'
MR_NUTZ_PORT_RECORD = 'https://www.mobygames.com/game/12494/mr-nutz/releases/'
MR_NUTZ_SOFEL_HISTORY = 'https://www.sofel.co.jp/company/history.html'
MR_NUTZ_PUBLISHER_FIELD = 'Ocean<br>[[Atari SA|Infogrames]] (GBC, GBA)'
MR_NUTZ_SOURCE_PUBLISHERS = ['Ocean', 'Infogrames (GBC, GBA)']
MR_NUTZ_PUBLISHERS = ['Ocean Software', 'Infogrames (Game Boy Color, Game Boy Advance)', 'SOFEL (Japan SNES)']
SURMA_STUDIOS = 'archived-operation-surma-platform-development'
SIMPSONS_STUDIOS = 'archived-simpsons-game-platform-development'
JUSTICE_STUDIOS = 'archived-justice-league-heroes-platform-development'
BULLET_STUDIOS = 'archived-bulletproof-platform-development'
CROUCHING_TIGER_STUDIOS = 'archived-crouching-tiger-original-edition-studio-credits'
WWF_WAR_ZONE_STUDIOS = 'archived-wwf-war-zone-original-edition-studio-credits'
WWF_ATTITUDE_STUDIOS = 'archived-wwf-attitude-original-edition-studio-credits'
KILLER_TOMATOES_STUDIOS = 'archived-killer-tomatoes-original-edition-studio-credits'
ROCKY_STUDIOS = 'archived-rocky-2002-original-edition-studio-credits'
HERCULES_STUDIOS = 'archived-hercules-legendary-journeys-original-edition-studio-credits'
PUGSLEY_STUDIOS = 'archived-pugsley-scavenger-hunt-original-edition-studio-credits'
AGURI_STUDIOS = 'archived-aguri-suzuki-f1-original-edition-studio-credits'
BATMAN_JOKER_STUDIOS = 'archived-batman-return-of-the-joker-native-developers'
CASTLEWEEN_STUDIOS = 'archived-castleween-original-edition-developers'
SURMA_MANUAL_SHA = '3ec39845769b9e3fe720fd3ced78e9128c4d2d3268d52977c80edd405e7ac3d6'
JUSTICE_PSP_SOURCE_ID = 'c874c9bec506f79c4e200d26'
JUSTICE_XBOX_SOURCE_ID = 'eab22d6bf4457bed43f03464'
WWF_RELEASED_REVIEW_IDS = {WWF_WAR_ZONE_PS: '0e93c8dc13d29a215b61bd80',
                          WWF_WAR_ZONE_N64: '382e1f5d4a415eaa80628b90',
                          WWF_ATTITUDE_DC: 'c77b813b4dc44b85dce7f070'}
MODES = {
    JUSTICE: ((['PlayStation 2'], JUSTICE_PS2, 'supplemental-published-review', 'if you play cooperatively with a friend'),
              (['Xbox'], JUSTICE_XBOX, 'supplemental-published-review', 'The game is designed for two players')),
    BULLETPROOF: ((['PSP'], BULLET_PSP, 'supplemental-published-review', 'Adding friends to the mix via ad hoc'),),
}
MODE_BASES = {JUSTICE: 'original-justice-league-home-cooperative-modes',
              BULLETPROOF: 'bulletproof-g-unit-edition-psp-ad-hoc'}

DEVELOPMENT = {
    SURMA: (SURMA_STUDIOS, ('[[Paradigm Entertainment]]<br/>M4 Limited{{small| (GBA)}}'),
            ['Paradigm Entertainment', 'M4 Limited', '(GBA)'],
            ['Paradigm Entertainment (Xbox, PlayStation 2, GameCube)', 'M4 Limited (Game Boy Advance)'],
            SURMA_LAUNCH),
    SIMPSONS: (SIMPSONS_STUDIOS, ('[[Visceral Games|EA Redwood Shores]]{{efn|name=ab|'
               '[[Rebellion Developments]] co-developed the PS2, PSP and Wii version. '
               '[[Amaze Entertainment]] developed the Nintendo DS version.}}'), ['EA Redwood Shores'],
               ['EA Redwood Shores (Xbox 360, PlayStation 3, Wii, PlayStation 2, PSP)',
                'Rebellion Developments (Wii, PlayStation 2, PSP)', 'Amaze Entertainment (Nintendo DS)'],
               SIMPSONS_LAUNCH),
    JUSTICE: (JUSTICE_STUDIOS, '[[Snowblind Studios]]<br/>[[Sensory Sweep Studios]] {{small|(DS)}}',
              ['Snowblind Studios', 'Sensory Sweep Studios'],
              ['Snowblind Studios (PlayStation 2, Xbox, PSP)', 'Sensory Sweep Studios (Nintendo DS)'],
              JUSTICE_PUBLISHER),
    BULLETPROOF: (BULLET_STUDIOS, 'Genuine Games', ['Genuine Games'],
                  ['Genuine Games (PlayStation 2, Xbox)', 'High Voltage Software (PSP)'], BULLET_STUDIO_PORTFOLIO),
    CROUCHING_TIGER: (CROUCHING_TIGER_STUDIOS, '[[Bergsala Lightweight]] <br> [[Genki (company)|Genki]]',
                       ['Bergsala Lightweight', 'Genki'],
                       ['Lightweight (PlayStation 2, Xbox)', 'Genki (PlayStation 2, Xbox)',
                        'Ubisoft Shanghai (Game Boy Advance)'], CROUCHING_TIGER_ESP),
    WWF_WAR_ZONE: (WWF_WAR_ZONE_STUDIOS, ('[[Iguana West]]<br>[[Crawfish Interactive]]<small>(GB)</small>'
                   '{{efn|Additional work by [[Probe Entertainment]]}}'), ['Iguana West', 'Crawfish Interactive (GB)'],
                   ['Iguana West (PlayStation, Nintendo 64)', 'Crawfish Interactive (Game Boy)'], WWF_WAR_ZONE_PS_LAUNCH),
    WWF_ATTITUDE: (WWF_ATTITUDE_STUDIOS, ('[[Sculptured Software|Acclaim Studios Salt Lake City]]<br/>'
                   '[[Crawfish Interactive]]<small> (GBC)</small>'), ['Acclaim Studios Salt Lake City', 'Crawfish Interactive (GBC)'],
                   ['Acclaim Studios Salt Lake City (PlayStation, Nintendo 64, Dreamcast)',
                    'Crawfish Interactive (Game Boy Color)'], WWF_ATTITUDE_DC_LAUNCH),
    KILLER_TOMATOES: (KILLER_TOMATOES_STUDIOS, '[[Imagineering (company)|Imagineering]]<br>Equilibrium (GB)',
                      ['Imagineering', 'Equilibrium (GB)'], ['Imagineering (NES)', 'Equilibrium (Game Boy)'],
                      KILLER_TOMATOES_GB_MANUAL),
    ROCKY: (ROCKY_STUDIOS, ('[[Rage Software|Rage Newcastle]]<small> (PS2, Xbox)</small><br/>'
            'Steel Monkeys<small> (GCN)</small><br />Virtucraft<small> (GBA)</small>'),
            ['Rage Newcastle (PS2, Xbox)', 'Steel Monkeys (GCN)', 'Virtucraft (GBA)'],
            ['Rage Newcastle (PlayStation 2, Xbox)', 'Steel Monkeys (GameCube)', 'Virtucraft Studios (Game Boy Advance)'],
            ROCKY_PORTS),
    HERCULES: (HERCULES_STUDIOS, 'Player 1{{Efn|[[Game Boy Color]] version developed and published by Titus Interactive in 2001.}}',
               ['Player 1'], ['Player 1 (Nintendo 64)', 'Titus Interactive Studio (Game Boy Color)'], HERCULES_N64_STUDIO),
    PUGSLEY: (PUGSLEY_STUDIOS, '[[Ocean Software|Ocean]]<br>Enigma Variations (Game Boy, NES)',
              ['Ocean', 'Enigma Variations (Game Boy, NES)'],
              ['Ocean Software (SNES)', 'Enigma Variations (Game Boy, NES)'], PUGSLEY_NES_PRODUCTION),
    AGURI: (AGURI_STUDIOS, '[[Genki (company)|Genki]]', ['Genki'], ['Genki (SNES)', 'Pixel (Game Boy)'], AGURI_GB_ROLE),
    BATMAN_JOKER: (BATMAN_JOKER_STUDIOS, '[[Sunsoft]]{{efn|Genesis version developed by Ringler Studios}}',
                   ['Sunsoft'], ['Sunsoft (NES)', 'Ringler Studios (Sega Genesis)'], BATMAN_GENESIS),
    CASTLEWEEN: (CASTLEWEEN_STUDIOS, '[[Wanadoo Edition]]{{efn|The Game Boy Advance version was developed by Magic Pockets.}}',
                 ['Wanadoo Edition'], ['Wanadoo Edition (PlayStation 2, GameCube)', 'Magic Pockets (Game Boy Advance)'], CASTLEWEEN_PRESS),
    print_variants.BEAST_WARS: (BEAST_WARS_STUDIOS, '{{ubl|Locomotive (N64)|WAVEDGE (PS1)}}',
                               ['Locomotive (N64)', 'WAVEDGE (PS1)'],
                               ['Locomotive (Nintendo 64)', 'WAVEDGE (PlayStation)'], BEAST_WARS_N64_CREDITS),
    print_variants.ASTERIX: (ASTERIX_STUDIOS, '[[Bit Managers]] <small>(NES, GB)</small> <br>[[Atari SA|Infogrames]] <small>(SNES)</small>',
                            ['Bit Managers (NES, GB)', 'Infogrames (SNES)'],
                            ['New Frontier (NES, Game Boy)', 'Infogrames (SNES)'], ASTERIX_PROGRAMMER),
    MR_NUTZ: (MR_NUTZ_STUDIOS, '[[Ocean Software|Ocean]]<br>Planet Interactive Development (GBC)<br>DreamOn Studio (GBA)',
              ['Ocean', 'Planet Interactive Development (GBC)', 'DreamOn Studio (GBA)'],
              ['Pierre Adane and Philippe Dessoly (original game)', 'Planet Interactive Development (Game Boy Color)',
               'DreamOn Studio (Game Boy Advance)'], MR_NUTZ_ADANE),
    azure_dreams.GAME_ID: (azure_dreams.STUDIOS, '[[Konami Computer Entertainment Tokyo|KCET]]', ['KCET'],
                          azure_dreams.COMPANIES, azure_dreams.GBC_STUDIO),
}

PROFILES = {
    SURMA: (SURMA_TITLE, 2003, {
        **dict.fromkeys(SURMA_HOME, (SURMA_CONSOLE_REVIEW,
            'infiltrate enemy compounds as Ethan Hunt using shadows and gadgets', (
                'You creep around all manner of enemy compounds, sticking to the shadows to avoid being seen',
                'between the PlayStation 2 and Xbox versions of the game',
            ))),
        'GameCube': (SURMA_GC, 'infiltrate guarded buildings in six regions with spy gadgets', (
            'In sechs großen Regionen infiltrieren er und sein Team meist gut bewachte Gebäude.',
            'schleicht und hangelt der Superagent unbemerkt an Wachen vorbei.',
        )),
        'Game Boy Advance': (SURMA_GBA, 'take on separate overhead missions using disguises and gadgets', (
            'taking control of Ethan Hunt in a series of overhead secret missions',
            'pick up disguises off of some enemies',
        )),
    }, 'As Ethan Hunt, stop the Surma Corporation. The Xbox, PlayStation 2 and GameCube versions use third-person '
       'infiltration with shadows and spy gadgets. The separate Game Boy Advance campaign uses overhead missions '
       'with its own disguises and gadgets. Preserve the difference in the shared player objective.'),
    SIMPSONS: (SIMPSONS_TITLE, 2007, {
        **dict.fromkeys(SIMPSONS_HIGH, (SIMPSONS_HIGH_REVIEW,
            'use the family’s special powers in parody episodes and explore Springfield between them', (
                'use her Buddhist powers to bring a giant arm down',
                'wandering around Springfield and taking in the various re-created sights or sounds',
            ))),
        **dict.fromkeys(SIMPSONS_REBELLION, (SIMPSONS_REBELLION_LAYOUT,
            'select parody episodes from the Simpsons’ house and use family powers to clear them', (
                'Wii / PS2 / PSP', 'Jump directly from The Simpsons House from one episode to the next',
            ))),
        'Nintendo DS': (SIMPSONS_DS, 'solve puzzles with the stylus as Marge and Lisa in the original handheld adaptation', (
            'use the stylus to solve puzzles and defeat enemies with Marge and Lisa',
            '4 distinct acts, 12 episodes',
        )),
    }, 'Save Springfield using the Simpsons’ powers in parody episodes. On Xbox 360 and PlayStation 3, explore '
       'Springfield between episodes. On Wii, PlayStation 2 and PSP, choose episodes from the Simpsons’ house. On '
       'Nintendo DS, solve puzzles and defeat enemies with Marge and Lisa using the stylus.'),
    JUSTICE: (JUSTICE_TITLE, 2006, {
        'PlayStation 2': (JUSTICE_PS2, 'upgrade pairs of superheroes to thwart Brainiac', (
            'Defeating the various henchmen that Brainiac sends your way', 'boosts can be equipped',
        )),
        'Xbox': (JUSTICE_XBOX, 'team up in pairs to stop Brainiac’s attacks', (
            'a series of attacks orchestrated by Brainiac', 'The game is designed for two players',
        )),
        'PSP': (JUSTICE_PSP, 'switch between and develop paired heroes to stop Brainiac', (
            'a series of attacks orchestrated by Brainiac', 'switch which character you’re controlling on the fly',
        )),
        'Nintendo DS': (JUSTICE_DS, 'switch heroes with touch controls and fight robots in a separate prequel', (
            'a two-pronged attack of killer robots and mind-controlled superbeings',
            'swap between your two chosen characters at any time by tapping an icon on the touch screen',
        )),
    }, 'Stop Brainiac by pairing and upgrading superheroes on PlayStation 2, Xbox and PSP. On Nintendo DS, '
       'switch heroes on the touch screen and fight robots in the separate prequel. PlayStation 2 and Xbox support '
       'cooperative play. The PSP campaign uses an AI partner, and Justice League Heroes: The Flash on GBA is separate.'),
    BULLETPROOF: (BULLETPROOF_TITLE, 2005, {
        **dict.fromkeys(BULLET_HOME, (BULLET_HOME_REVIEW, 'investigate what happened to K-Dog in third-person New York missions', (
            'This third-person action game', 'your friend K-Dog has been caught up in some serious drama',
        ))),
        'PSP': (BULLET_PSP, 'investigate the same crime in the top-down missions of G Unit Edition', (
            'G Unit Edition shirks the third-person perspective of the console games for a top-down, isometric viewpoint',
            '50 Cent’s hunt to find out who killed his homie K-Dog',
        )),
    }, 'Investigate what happened to K-Dog through third-person missions on PlayStation 2 and Xbox. The same '
       'story plays out in new top-down missions in the 2006 PSP G Unit Edition. Its ad hoc multiplayer applies only to PSP.'),
    CROUCHING_TIGER: (CROUCHING_TIGER_TITLE, 2003, {
        **dict.fromkeys(CROUCHING_TIGER_HOME, (CROUCHING_TIGER_HOME_REVIEW,
            'play through the 3D martial arts chapters as Li Mu Bai, Shu Lien and Jen', (
                'Throughout the game, you’ll play as Li Mu Bai, Shu Lien, and Jen.',
                'it’s mostly identical to the previously-released PlayStation 2 version',
            ))),
        'Game Boy Advance': (CROUCHING_TIGER_GBA, 'fight through Jen’s separate side-scrolling retelling using chi', (
            'You play as Jen, a young girl who is extremely talented in Kung Fu', 'Chi is gained by defeating enemies.',
        )),
    }, 'The shared campaign goal concerns the Green Destiny sword. Identify the sword and explain both original editions '
       'in the objective. On PlayStation 2 and Xbox, fight through chapters about the Green Destiny as Li Mu Bai, '
       'Shu Lien and Jen. On Game Boy Advance, guide Jen through side-scrolling stages after she takes the sword, '
       'gaining chi for special attacks.'),
    LEGENDS_WRESTLING_II: (LEGENDS_WRESTLING_TITLE, 2002, {
        'PlayStation 2': (LEGENDS_PS2_REVIEW, 'build popularity with regional promoters by competing in wrestling matches', (
            'select one of five regions', 'your overall popularity in the region will increase',
        )),
        'GameCube': (LEGENDS_GC_REVIEW, 'wrestle in five regional promotions for their championships', (
            'challenge for the championship in 5 different regional wrestling promotions',
        )),
        'Xbox': (LEGENDS_XBOX_REVIEW, 'compete across five wrestling regions and increase your popularity', (
            'select one of five regions', 'your overall popularity in the region will increase',
        )),
        'Game Boy Advance': (LEGENDS_GBA_MANUAL, 'win regional titles then the world belt using timed wrestling reversals', (
            'the World Championship Belt', 'the reversal meter will appear under your health meter',
        )),
    }, 'The original Acclaim Game Boy Advance booklet and licensed PlayStation 2, GameCube and Xbox guide independently '
       'give the career goal: choose a wrestler, win the regional championships, then compete for the world title. '
       'Include the world title as the career endpoint. The GBA booklet also confirms timed reversals. '
       'Home-console roster, character creation and extra match types remain scoped to those releases.'),
    WWF_WAR_ZONE: (WWF_WAR_ZONE_TITLE, 1998, {
        'PlayStation': (WWF_WAR_ZONE_PS, 'win and defend the Challenge championship in the home console release', (
            'quest to win the championship belt', 'defending the belt against various challengers',
        )),
        'Nintendo 64': (WWF_WAR_ZONE_N64, 'win and defend the Challenge championship in the home console release', (
            'quest to win the championship belt', 'defending the belt against various challengers',
        )),
        'Game Boy': (WWF_WAR_ZONE_GB, 'climb the handheld’s four-stage Challenge ladder toward the World Championship', (
            'World Wrestling Federation Champion-if', 'There are four stages in all.',
        )),
    }, 'Pick a wrestler and climb the Challenge rankings to win the championship. On PlayStation and Nintendo 64, '
       'win the belt and then defend it against challengers. On Game Boy, win through the four-stage Challenge '
       'ladder, including grudge matches, to reach the World Championship.'),
    WWF_ATTITUDE: (WWF_ATTITUDE_TITLE, 1999, {
        'PlayStation': (WWF_ATTITUDE_PS, 'rise from the bottom of the ranks in a dated event calendar', (
            'Here you pick a wrestler and start out at the bottom of the ranks.', 'in your quest for the European belt',
        )),
        'Nintendo 64': (WWF_ATTITUDE_N64, 'wrestle calendar matches and earn a shot at the European belt', (
            'Here you pick a wrestler and start out at the bottom of the ranks.', 'in your quest for the European belt',
        )),
        'Dreamcast': (WWF_ATTITUDE_DC, 'wrestle through the original PlayStation game’s campaign in a direct conversion', (
            'the Dreamcast version is, essentially, a cleaned-up clone of the PlayStation version',
            'Momentum also comes into play here',
        )),
        'Game Boy Color': (WWF_ATTITUDE_GBC, 'win the WWF title in Challenge or face every other wrestler in Career mode', (
            'You begin at the bottom and work your way up to title matches.',
            'In Career mode, you must defeat every other wrestler',
        )),
    }, 'Choose a wrestler and win matches to reach title fights. On PlayStation, Nintendo 64 and Dreamcast, '
       'advance through the calendar-based career and contend for the European belt along the way. On Game Boy '
       'Color, the separate Challenge mode leads to the WWF Championship, while Career mode has you defeat every other wrestler.'),
    KILLER_TOMATOES: (KILLER_TOMATOES_TITLE, 1991, {
        'NES': (KILLER_TOMATOES_NES_MANUAL, 'stop Dr. Gangrene’s Doomsday Tomato as Chad Finletter', (
            'Tomato Stomper Supreme', 'launching the dreaded Doomsday',
        )),
        'Game Boy': (KILLER_TOMATOES_GB_MANUAL, 'help Wilbur Finletter collect tomato juice cans and defeat Dr. Gangrene', (
            'Join Wilbur on his mission', 'Tomato Juice Can - Wilbur must', 'find this to escape each level.',
        )),
    }, 'On NES, guide Chad Finletter through side-scrolling stages to stop the Doomsday Tomato. On Game Boy, '
       'guide Wilbur Finletter through San Zucchini, collect tomato juice cans to exit levels, and defeat Dr. Gangrene. '
       'Use the original manual for each separate playable campaign.'),
    ROCKY: (ROCKY_TITLE, 2002, {
        'Xbox': (ROCKY_XBOX, 'train Rocky between bouts and defeat boxers in movie order', (
            'you fight boxers in the order that Rocky did throughout the movies', 'you can participate in training exercises',
        )),
        'PlayStation 2': (ROCKY_PS2, 'advance through the five movies and unlock defeated contenders', (
            'it is split up into five parts to distinguish each movie', 'Apollo Creed (Rocky I & II)',
        )),
        'GameCube': (ROCKY_GC, 'train between fights as young Rocky and progress through the five films', (
            'You start off as young, determined Rocky I', 'Rocky has time to get in two training sessions',
        )),
        'Game Boy Advance': (ROCKY_GBA, 'train and fight through the movie storyline in the handheld conversion', (
            'progression through the storyline', 'Before any one fight',
        )),
    }, 'As Rocky Balboa, train between fights and box through opponents from the five original Rocky films. This movie career '
       'exists on PlayStation 2, Xbox, GameCube and Game Boy Advance. For the handheld, focus on the exact original cartridge '
       'manual and keep its portable training and versus play separate from the 3D home versions.'),
    HERCULES: (HERCULES_TITLE, 2000, {
        'Nintendo 64': (HERCULES_N64, 'rescue Zeus as Hercules, Iolaus and Serena in the 3D adventure', (
            'Ares seeks to overthrow your father Zeus', 'you also tackle some quests as Hercules’ friends Iolaus and Serena',
        )),
        'Game Boy Color': (HERCULES_GBC, 'prove Hercules’ godhood to mortals on the original handheld missions', (
            'you must prove you are a true God to mortal eyes', 'several missions and pitfalls',
        )),
    }, 'On Nintendo 64, play as Hercules, Iolaus and Serena to free Zeus and restore order. On Game Boy Color, '
       'guide Hercules through the separate adventure to prove his godhood to mortals. Use the original Titus '
       'retail box for the handheld’s objective and keep Xena character exchange scoped to its linked cartridge.'),
    PUGSLEY: (PUGSLEY_TITLE, 1992, {
        'SNES': (PUGSLEY_SNES, 'find the six strange items hidden by Wednesday', ('Wednesday has hidden six wonderfully strange items',)),
        'NES': (PUGSLEY_NES, 'explore the mansion and rescue the Addams family', ('Pugsley must fully explore the Addams Mansion and rescue Gomez',)),
        'Game Boy': (PUGSLEY_GB, 'rescue the Addams family by finding items hidden in the mansion', ('can rescue them by hunting for delightfully strange items',)),
    }, 'On SNES, guide Pugsley through Wednesday’s six-item scavenger hunt. On NES and Game Boy, rescue the kidnapped Addams family '
       'by exploring the mansion. The two Ocean manuals describe their respective objectives separately, and the original Game Boy box '
       'states the rescue mission. Keep the six-item objective specific to SNES.'),
    AGURI: (AGURI_TITLE, 1992, {
        'SNES': (AGURI_SNES, 'race the championship across sixteen Formula One circuits', ('You race continuously in all 16 F-1 courses',)),
        'Game Boy': (AGURI_GB, 'compete in Formula One and kart races', ('迫力のF-1戦とカート戦が楽しめる',)),
    }, 'On SNES, race in the Formula One championship across sixteen circuits. On Game Boy, compete in Formula One and kart races. '
       'The original Game Boy package explicitly identifies both forms of racing. Keep the SNES championship layout and simultaneous versus mode scoped to SNES.'),
    BATMAN_JOKER: (BATMAN_JOKER_TITLE, 1991, {
        'NES': (BATMAN_NES, 'fight through the Joker’s henchmen and reach his hideaway', ('which leads to The Joker\'s hideaway',)),
        'Sega Genesis': (BATMAN_GENESIS, 'follow the Joker to his hideaway in the retained Sega remake', ('Batman must follow the trail leading to the location of The Joker',)),
    }, 'In the NES release and the Sega Genesis remake, follow the Joker’s trail to his secret hideaway and fight his henchmen using Batman’s wrist projector. '
       'The Genesis manual names its edition Revenge of the Joker. The separately scoped Game Boy game remains outside this profile.'),
    CASTLEWEEN: (CASTLEWEEN_TITLE, 2002, {
        'PlayStation 2': (CASTLEWEEN_PRESS, 'switch between Alicia and Greg with collected sparks to rescue their friends', ('sparks which allow him to swap characters', 'find their friends’ souls')),
        'GameCube': (CASTLEWEEN_PRESS, 'switch between Alicia and Greg with collected sparks to rescue their friends', ('sparks which allow him to swap characters', 'find their friends’ souls')),
        'Game Boy Advance': (CASTLEWEEN_GBA, 'switch between the two children at designated points and rescue their friends’ souls', ('rescue the souls of their friends', 'change character')),
    }, 'Help Alicia and Greg rescue their friends’ souls. On PlayStation 2 and GameCube, collect sparks to change characters at will. '
       'On Game Boy Advance, change characters at designated meeting points. Use Wanadoo’s original home-console press kit and DreamCatcher’s separate portable manual.'),
    azure_dreams.GAME_ID: (azure_dreams.TITLE, 1997, {
        'PlayStation': (azure_dreams.PS_PRESS, 'train familiars from monster eggs to climb the tower, and spend money on town buildings',
                        ('collect monster eggs throughout the game and then hatch and grow them', 'earn money to build workshops')),
        **dict.fromkeys(azure_dreams.PORTABLE, (azure_dreams.GBC_MANUAL,
            'train familiars and climb the tower to follow the protagonist’s father, with link-cable monster exchanges',
            ('follow his father\'s trail', 'Use a Game Link Cable (sold separately) to exchange monsters'))),
    }, 'Explain the shared goal of climbing the Monster Tower and using hatched or trained familiars. Scope constructing '
       'buildings to PlayStation and exchanging monsters with a link cable to the Game Boy and Game Boy Color edition.'),
}


def source_scope(identity, platform):
    if identity == SURMA:
        return 'supplemental-published-review', SURMA_HOME if platform in SURMA_HOME else [platform]
    if identity == JUSTICE:
        return 'supplemental-published-review', [platform]
    if identity == BULLETPROOF:
        return 'supplemental-published-review', BULLET_HOME if platform in BULLET_HOME else [platform]
    if identity == CROUCHING_TIGER:
        return 'supplemental-published-review', CROUCHING_TIGER_HOME if platform in CROUCHING_TIGER_HOME else [platform]
    if identity == LEGENDS_WRESTLING_II:
        return ('supplemental-official-manual' if platform == 'Game Boy Advance' else 'supplemental-published-review'), [platform]
    if identity in {WWF_WAR_ZONE, WWF_ATTITUDE}:
        return ('supplemental-official-manual' if platform in {'Game Boy', 'Game Boy Color'}
                else 'supplemental-published-review'), [platform]
    if identity == KILLER_TOMATOES:
        return 'supplemental-official-manual', [platform]
    if identity == ROCKY:
        return ('supplemental-official-manual' if platform == 'Game Boy Advance' else 'supplemental-published-review'), [platform]
    if identity == HERCULES:
        return ('supplemental-official-product' if platform == 'Game Boy Color' else 'supplemental-published-review'), [platform]
    if identity in {PUGSLEY, AGURI}:
        return ('supplemental-official-product' if platform == 'Game Boy' else 'supplemental-official-manual'), [platform]
    if identity == BATMAN_JOKER:
        return 'supplemental-official-manual', [platform]
    if identity == CASTLEWEEN:
        return ('supplemental-official-product', CASTLEWEEN_HOME) if platform in CASTLEWEEN_HOME else ('supplemental-official-manual', [platform])
    if identity == azure_dreams.GAME_ID:
        return ('supplemental-official-manual', azure_dreams.PORTABLE) if platform in azure_dreams.PORTABLE else ('supplemental-official-product', [platform])
    if platform in SIMPSONS_HIGH:
        return 'supplemental-published-review', SIMPSONS_HIGH
    if platform in SIMPSONS_REBELLION:
        return 'supplemental-contemporary-review', SIMPSONS_REBELLION
    return 'supplemental-official-product', ['Nintendo DS']


def surma_launch_title(canonical, observed, url, text):
    return (canonical == SURMA_TITLE and observed == SURMA_LAUNCH_TITLE and url == SURMA_LAUNCH
            and text.splitlines().count('ATARI RELEASES ' + observed) == 1
            and 'Infiltrating stores nationwide today, Atari\'s' in text
            and 'plans of the Surma Corporation.' in text)


def legends_manual_title(canonical, observed, url, text):
    if canonical != LEGENDS_WRESTLING_TITLE:
        return False
    if url == LEGENDS_GBA_MANUAL:
        return (observed == LEGENDS_MANUAL_TITLE
                and 'Insert the ' + LEGENDS_MANUAL_TITLE + ' Game Pak into the Game Boy® Advance' in text
                and 'the World Championship Belt.' in text)
    return (url == LEGENDS_HOME_GUIDE and observed == LEGENDS_HOME_GUIDE_TITLE
            and LEGENDS_HOME_GUIDE_TITLE + ' and Acclaim® & © 2002 Acclaim Entertainment, Inc.' in text
            and 'Developed by Acclaim Studios Salt Lake City.' in text
            and LEGENDS_HOME_GUIDE_HARDWARE in text)


def legends_guide_hardware(quote, platform, title, url):
    return ((quote, title, url) == (LEGENDS_HOME_GUIDE_HARDWARE, LEGENDS_HOME_GUIDE_TITLE, LEGENDS_HOME_GUIDE)
            and platform in LEGENDS_HOME)


def wwf_manual_title(canonical, observed, url, text):
    if (canonical, observed, url) == (WWF_WAR_ZONE_TITLE, WWF_WAR_ZONE_MANUAL_TITLE, WWF_WAR_ZONE_GB):
        return (WWF_WAR_ZONE_MANUAL_HARDWARE in text and 'World Wrestling Federation Champion-if' in text
                and 'There are four stages in all.' in text)
    return ((canonical, observed, url) == (WWF_ATTITUDE_TITLE, WWF_ATTITUDE_MANUAL_TITLE, WWF_ATTITUDE_GBC)
            and WWF_ATTITUDE_MANUAL_HARDWARE in text and 'the elite athletes of the World Wrestling Federation' in text
            and 'In Career mode, you must defeat every other wrestler' in text)


def wwf_manual_hardware(quote, platform, title, url):
    return (quote, platform, title, url) in {
        (WWF_WAR_ZONE_MANUAL_HARDWARE, 'Game Boy', WWF_WAR_ZONE_MANUAL_TITLE, WWF_WAR_ZONE_GB),
        (WWF_ATTITUDE_MANUAL_HARDWARE, 'Game Boy Color', WWF_ATTITUDE_MANUAL_TITLE, WWF_ATTITUDE_GBC),
    }


def pugsley_manual_title(game, entry, identity):
    """Confirm the shortened heading from the inspected licensed manuals."""
    platform, raw_hash, alias = PUGSLEY_MANUAL_TITLES.get(entry.get('sourceUrl'), (None, None, None))
    return (game.get('id') == PUGSLEY and game.get('name') == PUGSLEY_TITLE and game.get('year') == 1992
            and entry.get('kind') == 'official-manual' and entry.get('extractionVersion') == 'pdf-ocr-v1'
            and platform is not None and identity.get('platforms') == [platform]
            and entry.get('rawSha256') == raw_hash and identity.get('observedTitleAlias') == alias)


def aguri_manual_title(game, entry, identity, text):
    """Bind the original printed cover code and interior title reference."""
    return (game.get('id') == AGURI and game.get('name') == AGURI_TITLE and game.get('year') == 1992
            and entry.get('sourceUrl') == AGURI_SNES and entry.get('kind') == 'official-manual'
            and entry.get('extractionVersion') == 'pdf-ocr-v1' and entry.get('rawSha256') == AGURI_SNES_SHA
            and identity.get('platforms') == ['SNES'] and identity.get('observedTitleAlias') == 'vs Aguri'
            and 'SNSP-GF-UKV' in text and 'This is the Championship Grand Prix race.' in text)


def aguri_manual_hardware(quote, platform, title, url):
    return (quote, platform, title, url) == ('SNSP-GF-UKV', 'SNES', 'vs Aguri', AGURI_SNES)


def edition_printed_title(game, entry, identity, text):
    """Validate exact branded headings whose artwork is absent from its text layer."""
    url, raw = entry.get('sourceUrl'), entry.get('rawSha256')
    alias, devices = identity.get('observedTitleAlias'), identity.get('platforms')
    if game.get('id') == BATMAN_JOKER and game.get('name') == BATMAN_JOKER_TITLE and game.get('year') == 1991:
        return (entry.get('kind') == 'official-manual' and entry.get('extractionVersion') == 'pdf-ocr-v1'
                and (url, raw, alias, devices) in (
                    (BATMAN_NES, BATMAN_NES_SHA, 'Return of The Joker™', ['NES']),
                    (BATMAN_GENESIS, BATMAN_GENESIS_SHA, 'BATMAN Revenge of The Joker', ['Sega Genesis']))
                and "The Joker's hideaway" in ' '.join(text.split()).replace('secret hideaway', 'hideaway'))
    if game.get('id') == CASTLEWEEN and game.get('name') == CASTLEWEEN_TITLE and game.get('year') == 2002:
        return ((url == CASTLEWEEN_PRESS and raw == CASTLEWEEN_PRESS_SHA and alias == 'Wanadoo presents'
                 and devices == CASTLEWEEN_HOME and entry.get('kind') == 'official-product'
                 and 'sparks which allow him to swap characters.' in text)
                or (url == CASTLEWEEN_GBA and raw == CASTLEWEEN_GBA_SHA and alias == 'Spirits & Spells™'
                    and devices == ['Game Boy Advance'] and entry.get('kind') == 'official-manual'
                    and 'rescue the souls of their friends' in text))
    return False


def edition_printed_hardware(quote, platform, title, url):
    if url == CASTLEWEEN_PRESS:
        return (platform in CASTLEWEEN_HOME and title == 'Wanadoo presents'
                and quote == 'Platforms: ............................. PS2 / GameCube / GBA')
    return (quote, platform, title, url) == ('Nintendo® and Mintendo Entertainment Sysiem®', 'NES', 'Return of The Joker™', BATMAN_NES)


def scoped_objective(identity, value):
    if identity == SURMA:
        return (all(term in value for term in ('surma', 'game boy advance', 'xbox', 'gamecube', 'playstation 2'))
                and any(term in value for term in ('overhead', 'top-down'))
                and any(term in value for term in ('infiltrat', 'stealth', 'sneak')))
    if identity == JUSTICE:
        return (all(term in value for term in ('brainiac', 'playstation 2', 'xbox', 'nintendo ds', 'robot'))
                and ('psp' in value or 'playstation portable' in value)
                and any(term in value for term in ('touch screen', 'touch-screen', 'touchscreen', 'stylus')))
    if identity == BULLETPROOF:
        return (all(term in value for term in ('k-dog', 'playstation 2', 'xbox', 'third-person'))
                and ('psp' in value or 'playstation portable' in value)
                and any(term in value for term in ('top-down', 'overhead', 'isometric')))
    if identity == CROUCHING_TIGER:
        return (all(term in value for term in ('green destiny', 'jen', 'game boy advance', 'playstation 2', 'xbox'))
                and any(term in value for term in ('side-scroll', 'side scroll'))
                and any(term in value for term in ('li mu bai', 'shu lien', 'three characters')))
    if identity == LEGENDS_WRESTLING_II:
        return (all(term in value for term in ('region', 'world', 'wrestl'))
                and any(term in value for term in ('champion', 'title', 'belt')))
    if identity == WWF_WAR_ZONE:
        return (all(term in value for term in ('playstation', 'nintendo 64', 'game boy', 'defend'))
                and any(term in value for term in ('four-stage', 'four stage', 'four stages'))
                and any(term in value for term in ('champion', 'title', 'belt')))
    if identity == WWF_ATTITUDE:
        return (all(term in value for term in ('playstation', 'nintendo 64', 'dreamcast', 'game boy color', 'challenge'))
                and 'every other wrestler' in value and any(term in value for term in ('champion', 'title', 'belt')))
    if identity == KILLER_TOMATOES:
        return all(term in value for term in ('nes', 'game boy', 'chad', 'wilbur', 'doomsday tomato', 'tomato juice can'))
    if identity == ROCKY:
        return (all(term in value for term in ('rocky', 'train')) and any(term in value for term in ('films', 'movies'))
                and any(term in value for term in ('box', 'bout', 'fight')))
    if identity == HERCULES:
        return (all(term in value for term in ('nintendo 64', 'game boy color', 'zeus', 'hercules', 'prove'))
                and any(term in value for term in ('godhood', 'a god', 'divinity')))
    if identity == PUGSLEY:
        return ('game boy' in value and ('snes' in value or 'super nintendo' in value)
                and any(word in value.split() for word in ('nes', 'nes,', 'nes;'))
                and all(term in value for term in ('wednesday', 'rescue', 'family'))
                and any(term in value for term in ('six', '6')))
    if identity == AGURI:
        return ('game boy' in value and ('snes' in value or 'super nintendo' in value)
                and all(term in value for term in ('championship', 'kart', 'race')))
    if identity == BATMAN_JOKER:
        return all(term in value for term in ('joker', 'hideaway', 'nes', 'genesis'))
    if identity == CASTLEWEEN:
        return (all(term in value for term in ('alicia', 'greg', 'sparks', 'rescue', 'playstation 2', 'gamecube', 'game boy advance'))
                and any(term in value for term in ('flagstone', 'point')))
    if identity == azure_dreams.GAME_ID:
        return (all(term in value for term in ('tower', 'playstation', 'game boy', 'game boy color', 'link cable'))
                and any(term in value for term in ('familiar', 'monster', 'egg'))
                and any(term in value for term in ('build', 'workshop')) and any(term in value for term in ('exchange', 'trade')))
    return (all(term in value for term in ('springfield', 'xbox 360', 'playstation 3', 'wii', 'playstation 2',
                                          'nintendo ds', 'house', 'stylus', 'episode'))
            and ('psp' in value or 'playstation portable' in value))


def developer_scope(game, article, field, raw, values, maintained, *, root):
    from console_reclassified_profiles import sha
    identity = game.get('id')
    config = DEVELOPMENT.get(identity)
    if not config or field != 'developer' or not maintained:
        return None
    kind, original_field, source_values, companies, source_url = config
    if identity == MR_NUTZ:
        title, year, platforms = 'Mr. Nutz', 1993, MR_NUTZ_HARDWARE
    else:
        title, year, platforms, _ = PROFILES.get(identity) or print_variants.PROFILES[identity]
    if (game.get('name') != title or game.get('year') != year or set(game.get('platforms', [])) != set(platforms)
            or raw != original_field or values != source_values or maintained.get('value') != ', '.join(companies)):
        return None
    proofs = [item for item in maintained['evidence'] if item.get('kind') == kind]
    if len(proofs) != 1:
        return None
    proof, = proofs
    if (proof.get('field') != field or proof.get('metadataOnly') is not True or proof.get('sourceUrl') != source_url
            or proof.get('fieldSha256') != sha(raw) or proof.get('sourceRevision') != article['lastRevisionId']
            or proof.get('sourceSha256') != article['revisionWikitextSha256'] or proof.get('companies') != companies):
        return None
    try:
        replay = {SURMA: surma_development, SIMPSONS: simpsons_development, JUSTICE: justice_development,
                  BULLETPROOF: bulletproof_development, CROUCHING_TIGER: crouching_tiger_development,
                  WWF_WAR_ZONE: wwf_war_zone_development, WWF_ATTITUDE: wwf_attitude_development,
                  KILLER_TOMATOES: killer_tomatoes_development, ROCKY: rocky_development,
                  HERCULES: hercules_development, PUGSLEY: pugsley_development, AGURI: aguri_development,
                  BATMAN_JOKER: batman_joker_development, CASTLEWEEN: castleween_development,
                  print_variants.BEAST_WARS: beast_wars_development,
                  print_variants.ASTERIX: asterix_development,
                  MR_NUTZ: mr_nutz_development,
                  azure_dreams.GAME_ID: azure_dreams.studio_documents}[identity]
        valid = replay(proof['productionDocuments'], root)
    except (KeyError, TypeError, ValueError, OSError, AttributeError):
        return None
    return (companies, [proof]) if valid else None


def beast_wars_development(artifacts, root):
    from console_reclassified_profiles import archived_text

    n64 = archived_text(artifacts['nintendo64Credits'], BEAST_WARS_N64_CREDITS, root)
    ps = archived_text(artifacts['playStationCredits'], BEAST_WARS_PS_CREDITS, root)
    manual = archived_text(artifacts['northAmericanManual'], print_variants.BEAST_WARS_N64, root)
    return ('Transformers Beast Wars Metals 64\nトランスフォーマー ビーストウォーズ メタルス 64' in n64
            and 'Credits from the Japan N64 release.' in n64
            and 'Locomotive STAFF\nPROGRAMMER\nTOSHIO YAKUWA\nAKIMASA KONISHI' in n64
            and 'DIRECTOR\nAKIMASA KONISHI\nAKIRA TOBA' in n64
            and 'TAKARA STAFF\nSENIOR EXECUTIVE PRODUCER\nHIROHISA SATO' in n64
            and 'Transformers Beast Wars Metals: Gekitotsu! Gangan Battle' in ps
            and 'Credits from the Japan PS1 release.' in ps
            and 'ウェイヴエッジスタッフ\nチーフ プランナー\n西川 勝之' in ps
            and 'チーフ プログラマー\n松木 治' in ps
            and 'チーフ デザイナー\n川越 勝美' in ps
            and 'タカラスタッフ\nシニア エグゼクティブ プロデューサー' in ps
            and 'GENAZEA-Producer: Erik Suzuki' in manual
            and 'Manufactured under license\nfrom Takara Co., Ltd.' in manual)


def asterix_development(artifacts, root):
    from console_manual_ocr import extract_manual_ocr
    from console_reclassified_profiles import archived_text, sha
    from console_zelda_original_release import verified_bytes

    programmer = archived_text(artifacts['programmer'], ASTERIX_PROGRAMMER, root)
    interview = archived_text(artifacts['interview'], ASTERIX_INTERVIEW, root)
    trade = artifacts['snesTradeReview']
    raw = verified_bytes(trade, ASTERIX_TRADE, '.pdf', root)
    page = extract_manual_ocr(raw, [43])
    return ('Después de Astérix de GameBoy empecé Astérix de NES.' in programmer
            and 'Astérix de NES se volvió a programar desde cero.' in programmer
            and 'para llevárnoslo todo a Santa Coloma y crear Bit Managers.' in programmer
            and 'fue el último proyecto de New Frontier' in interview
            and 'para fundar Bit Managers' in interview
            and trade['rawSha256'] == '14e83ada4eb9e02b155b5f3e61291b45d4809b351c1989d696bf53b28e59a2ca'
            and trade['textSha256'] == sha(page['text']) and trade['ocr'] == page['ocr']
            and 'Produzent: Bruno Bonnell' in page['text']
            and "te von Infogrames ein Jump'n'Run alter" in page['text']
            and 'Obelix geschnappt. Asterix' in page['text'])


def mr_nutz_development(artifacts, root):
    from console_reclassified_profiles import archived_text

    adane = archived_text(artifacts['programmerInterview'], MR_NUTZ_ADANE, root)
    djan = archived_text(artifacts['publisherInterview'], MR_NUTZ_DJAN, root)
    microids = archived_text(artifacts['microidsBiographies'], MR_NUTZ_MICROIDS, root)
    brimble = archived_text(artifacts['composerPortfolio'], MR_NUTZ_BRIMBLE, root)
    preserved = archived_text(artifacts['handheldReleaseRecords'], MR_NUTZ_PORT_RECORD, root)
    gbc = preserved.partition('#### Game Boy Color\n')[2].partition('\n#### ')[0]
    return ('travailler sur Mr. Nutz ?' in adane
            and 'du design et de la programmation' in adane and 'Philippe Dessoly' in adane
            and 'Yes except for external developments as Mr Nutz .' in djan
            and '1990, he went freelance and, with Philippe Dessoly, worked on the game “Mr.Nutz”.' in microids
            and 'Mr Nutz\nGameboy Advance\nDream On' in brimble
            and 'Ported by: | Planet Interactive Development' in gbc and 'Infogrames' in gbc)


def publisher_scope(game, article, field, raw, values, maintained, *, root):
    from console_reclassified_profiles import archived_text, sha

    if (game.get('id') != MR_NUTZ or game.get('name') != 'Mr. Nutz' or game.get('year') != 1993
            or game.get('platforms') != MR_NUTZ_HARDWARE or field != 'publisher' or raw != MR_NUTZ_PUBLISHER_FIELD
            or values != MR_NUTZ_SOURCE_PUBLISHERS or not maintained
            or maintained.get('value') != ', '.join(MR_NUTZ_PUBLISHERS)):
        return None
    try:
        proof, = (item for item in maintained['evidence'] if item.get('kind') == MR_NUTZ_PUBLISHER)
        if (proof['field'] != field or proof['metadataOnly'] is not True or proof['sourceUrl'] != MR_NUTZ_SOFEL_HISTORY
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['fieldSha256'] != sha(raw) or proof['sourceValues'] != values
                or proof['companies'] != MR_NUTZ_PUBLISHERS or not proof['basis']):
            return None
        history = archived_text(proof['sofelCompanyHistory'], MR_NUTZ_SOFEL_HISTORY, root)
        release = archived_text(proof['releaseArchive'], MR_NUTZ_PORT_RECORD, root)
        section = history.partition('\n## 1994\n')[2].partition('\n## 1995\n')[0]
        if ('10月\nスーパーファミコン用「ミスターナッツ」発売。' not in section
                or 'Oct 7, 1994 Release\nPublished by: | SOFEL Co., Ltd.' not in release
                or 'Published by: | Infogrames Europe SA\nPorted by: | DreamOn Studio' not in release
                or 'Published by: | Ocean Software Ltd.' not in release
                or 'Published by: | Infogrames Europe SA\nPorted by: | Planet Interactive Development' not in release):
            return None
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    return MR_NUTZ_PUBLISHERS, [proof]


def pugsley_development(artifacts, root):
    from console_reclassified_profiles import archived_text

    nes = archived_text(artifacts['nes'], PUGSLEY_NES_PRODUCTION, root)
    handheld = archived_text(artifacts['handheld'], PUGSLEY_GB_STAFF, root)
    super_nintendo = archived_text(artifacts['superNintendo'], PUGSLEY_SNES_STAFF, root)
    return ('This was a game developed by Enigma Variations for Ocean Software back in 1993.' in nes
            and 'Mark Greenshields for allowing the prototypes to be added to the site.' in nes
            and '3. Developer: Enigma Variations' in handheld and '3. Stephen Hey' in handheld
            and 'Developer\nOcean Software' in super_nintendo
            and 'Ocean Software’s programmer, James Higgins' in super_nintendo)


def aguri_development(artifacts, root):
    from console_reclassified_profiles import archived_text

    snes_staff = archived_text(artifacts['superNintendoStaff'], AGURI_SNES_STAFF, root)
    snes_role = archived_text(artifacts['superNintendoRole'], AGURI_SNES_ROLE, root)
    handheld_staff = archived_text(artifacts['handheldStaff'], AGURI_GB_STAFF, root)
    handheld_role = archived_text(artifacts['handheldRole'], AGURI_GB_ROLE, root)
    return ('## SNES credits (1992)' in snes_staff and 'Main Programmer Tomoharu Kimura' in snes_staff
            and 'aka: Aguri Suzuki F-1 Super Driving' in snes_staff
            and 'July 17, 1992 on SNES' in snes_role and 'Developers\n* Genki Co., Ltd.' in snes_role
            and 'Suzuki Aguri no F1 Super Driving (GB)\nGame Design' in handheld_staff
            and 'Programmer\nHideaki Kagami' in handheld_staff
            and 'DMG-FQJ 4935880393019 05/28/93' in handheld_role
            and 'Developer: Pixel (Legacy)' in handheld_role)


def batman_joker_development(artifacts, root):
    from console_manual_ocr import extract_manual_ocr
    from console_reclassified_profiles import sha
    from console_zelda_original_release import verified_bytes

    nes = extract_manual_ocr(verified_bytes(artifacts['nes'], BATMAN_NES, '.pdf', root), [1, 3, 4])
    genesis = extract_manual_ocr(verified_bytes(artifacts['genesis'], BATMAN_GENESIS, '.pdf', root), [2, 3, 5, 9])
    return (artifacts['nes']['rawSha256'] == BATMAN_NES_SHA and artifacts['genesis']['rawSha256'] == BATMAN_GENESIS_SHA
            and artifacts['nes']['textSha256'] == sha(nes['text']) and artifacts['genesis']['textSha256'] == sha(genesis['text'])
            and 'Sun Corporation of America.' in nes['pages'][0] and '©1991 ALL RIGHTS RESERVED.' in nes['pages'][0]
            and 'for purchasing the Sunsoft BATMAN Revenge of The Joker' in genesis['pages'][1]
            and 'Program Code and Data © 1992 RINGLER STUDIOS.' in genesis['pages'][8]
            and 'Programming by Chris Oke' in genesis['pages'][8])


def castleween_development(artifacts, root):
    from console_manual_ocr import extract_manual_ocr
    from console_reclassified_profiles import archived_text, sha
    from console_zelda_original_release import verified_bytes

    press = archived_text(artifacts['press'], CASTLEWEEN_PRESS, root)
    portable = extract_manual_ocr(verified_bytes(artifacts['portable'], CASTLEWEEN_GBA, '.pdf', root), [7, 19])
    return (artifacts['press']['rawSha256'] == CASTLEWEEN_PRESS_SHA and artifacts['portable']['rawSha256'] == CASTLEWEEN_GBA_SHA
            and artifacts['portable']['textSha256'] == sha(portable['text'])
            and 'Platforms: ............................. PS2 / GameCube / GBA' in press
            and 'Original idea and\ndevelopment: ........................ Wanadoo' in press
            and 'Spirits & Spells' in portable['pages'][6]
            and 'MAGIC POCKETS\nTechnical Director:' in portable['pages'][18]
            and 'Lead Programmer:' in portable['pages'][18])


def surma_development(artifacts, root):
    from console_manual_ocr import extract_manual_ocr
    from console_reclassified_profiles import archived_text
    from console_zelda_original_release import verified_bytes
    launch = archived_text(artifacts['launch'], SURMA_LAUNCH, root)
    gamecube = archived_text(artifacts['gamecube'], SURMA_GC, root)
    manual = artifacts['manual']
    if manual['rawSha256'] != SURMA_MANUAL_SHA:
        return False
    pages = extract_manual_ocr(verified_bytes(manual, SURMA_MANUAL, '.pdf', root), [1, 4, 7, 10, 30, 31])['pages']
    return ('ATARI RELEASES MISSION: IMPOSSIBLE® - OPERATION SURMA' in launch
            and "Developed by Atari's Paradigm Entertainment" in launch
            and 'Developer:Paradigm\nGenre:Action-Adventure\nGetestet für:GC\nErhältlich für:GC, PS2, Xbox' in gamecube
            and 'Operation Surma\nINSTRUCTION BOOKLET sy\nAGB-AIHE-USA' in pages[0]
            and 'GAME BOY® ADVANCE VIDEO GAME SYSTEM.' in pages[3]
            and 'mu LTO\nExecutive Producers\nTim Hull\nJames Cox\nGame Designer\nTim Hull\nLead Programmer\nKieron Wheeler' in pages[29])


def simpsons_development(artifacts, root):
    from console_metadata_quality import extract_supplemental_pdf
    from console_reclassified_profiles import archived_text
    from console_zelda_original_release import verified_bytes
    launch = archived_text(artifacts['launch'], SIMPSONS_LAUNCH, root)
    report = extract_supplemental_pdf(verified_bytes(artifacts['trade'], SIMPSONS_TRADE, '.pdf', root))['pages'][22]
    developer = archived_text(artifacts['developer'], SIMPSONS_STAFF, root)
    nintendo = archived_text(artifacts['nintendo'], SIMPSONS_DS, root)
    return ("Under development by EA's Redwood Shores Studio, THE SIMPSONS GAME" in launch
            and 'Rebellion\n7 The Simpsons Game\nPS2, WII,\nPSP' in report
            and 'DS\nAmaze Entertainment\n13 LAST\nMONTH 11 The Simpsons Game' in report
            and 'The Simpsons Game\nEA, 2007\nBuilt very closely with the awesome console version at EA, our DS team' in developer
            and 'The Simpsons Game\nSystem: Nintendo DS Release date: 02/11/2007' in nintendo
            and 'Publisher\nElectronic Arts\nDeveloper\nEA Redwood Shores' in nintendo)


def justice_development(artifacts, root):
    from console_reclassified_profiles import archived_text
    publisher = archived_text(artifacts['publisher'], JUSTICE_PUBLISHER, root)
    handhelds = archived_text(artifacts['handhelds'], JUSTICE_HANDHELDS, root)
    full = archived_text(artifacts['group'], JUSTICE_GROUP, root)
    return ('distributed by Eidos Interactive and developed by Snowblind Studios' in publisher
            and 'system version based on the console game will be available in November' in publisher
            and 'JUSTICE LEAGUE HEROES for the Nintendo DS, developed by Sensory Sweep Studios as a prequel' in handhelds
            and 'Platform(s): PSP, PlayStation 2, Xbox' in full and 'developed by Snowblind Studios' in full)


def bulletproof_development(artifacts, root):
    from console_reclassified_profiles import archived_text
    from console_zelda_original_release import verified_bytes
    from console_metadata_quality import extract_supplemental_pdf
    studio = archived_text(artifacts['studio'], BULLET_STUDIO_PORTFOLIO, root)
    guide = extract_supplemental_pdf(verified_bytes(artifacts['guide'], BULLET_HOME_GUIDE, '.pdf', root))
    home = archived_text(artifacts['home'], BULLET_HOME_REVIEW, root)
    return ('50 Cent – Bulletproof – G Unit Edition\nPublisher: VUG\nPlatform: PSP' in studio
            and 'Developed by Genuine\nGames, Inc.' in guide['pages'][0]
            and '50 CENT: BULLETPROOF PRIMA OFFICIAL GAME GUIDE' in guide['pages'][0]
            and 'The Xbox version of the game looks slightly better than its PS2 counterpart' in home)


def crouching_tiger_development(artifacts, root):
    from console_reclassified_profiles import archived_text
    urls = {'esp': CROUCHING_TIGER_ESP, 'ubisoft': CROUCHING_TIGER_UBISOFT, 'home': CROUCHING_TIGER_HOME_REVIEW,
            'preview': CROUCHING_TIGER_GBA_STUDIO, 'gbaCredits': CROUCHING_TIGER_GBA_CREDITS}
    if set(artifacts) != urls.keys():
        return False
    esp, ubisoft, home, preview, credits = (archived_text(artifacts[role], url, root) for role, url in urls.items())
    return ('2004年1月22日' in esp and '品 番\nSLPS-25308' in esp
            and '開 発 元\n元気株式会社/株式会社ライトウェイト' in esp
            and 'Licensed from Ubi Soft Entertainment\nby Entertainment Software Publishing Inc.' in esp
            and 'today announced that the Crouching Tiger, Hidden Dragon action/adventure game is now available' in ubisoft
            and 'Developed by Genki Co., Ltd.' in ubisoft
            and 'it’s mostly identical to the previously-released PlayStation 2 version' in home
            and 'Ubisoft’s Shanghai studio is currently working on the Game Boy Advance version of Crouching Tiger, Hidden Dragon.' in preview
            and 'Game Boy Advance credits (2003)' in credits and 'Ubi Soft Game Development Team' in credits
            and 'Game Design and Lead Level Design | Sun Wei' in credits
            and 'Lead Programming and Lead Info Design | Ma Zhen' in credits)


def wwf_war_zone_development(artifacts, root):
    from console_reclassified_profiles import archived_text
    urls = {'playstation': WWF_WAR_ZONE_PS_LAUNCH, 'nintendo64': WWF_WAR_ZONE_N64_LAUNCH,
            'handheld': WWF_WAR_ZONE_GB_CREDITS, 'nintendo64Credits': WWF_WAR_ZONE_N64_CREDITS}
    if set(artifacts) != urls.keys():
        return False
    playstation, nintendo64, handheld, credits = (archived_text(artifacts[role], url, root) for role, url in urls.items())
    return ("Developed by Acclaim Entertainment's Iguana West Studios" in playstation
            and 'the PlayStation® version of WWF War Zone' in playstation
            and 'WWF War Zone for the Nintendo 64 is shipping today' in nintendo64
            and 'WWF War Zone for Game Boy is also currently available' in nintendo64
            and '## Nintendo 64 credits (1998)' in credits and '#### Iguana West' in credits
            and 'Engine Programming | John Lund' in credits
            and '## Game Boy credits (1998)' in handheld and '#### Probe\n---\nExecutive Producer' in handheld
            and 'SFX and Sound Arrangement | Andrew Brock' in handheld
            and '#### Crawfish\n---\nProducer | Tim Bradstock' in handheld
            and 'Artist | Terry Ford\nProgrammer | David Theodore' in handheld)


def wwf_attitude_development(artifacts, root):
    from console_manual_ocr import extract_manual_ocr
    from console_reclassified_profiles import archived_text, sha
    from console_zelda_original_release import verified_bytes
    urls = {'dreamcast': WWF_ATTITUDE_DC_LAUNCH, 'dreamcastReview': WWF_ATTITUDE_DC,
            'handheld': WWF_ATTITUDE_GBC_CREDITS}
    if set(artifacts) != (urls.keys() | {'nintendo64Manual'}):
        return False
    dreamcast, review, handheld = (archived_text(artifacts[role], url, root) for role, url in urls.items())
    manual = artifacts['nintendo64Manual']
    book = extract_manual_ocr(verified_bytes(manual, WWF_ATTITUDE_N64_MANUAL, '.pdf', root), [1, 14])
    return ('WWF Attitude for the Sega Dreamcast has shipped to\nretail.' in dreamcast
            and 'Developed by Acclaim Studios Salt Lake City, WWF Attitude' in dreamcast
            and 'been a top-seller on PlayStation®, Nintendo 64 and GameBoy Color' in dreamcast
            and 'the Dreamcast version is, essentially, a cleaned-up clone of the PlayStation version' in review
            and manual['textSha256'] == sha(book['text']) and 'NUS-NTIP-AUS' in book['pages'][0]
            and 'World Wrestling Federation® and its logos are trademarks of Titan Sports' in book['pages'][13]
            and 'Developed by Acclaim Studios Salt Lake\nCity.' in book['pages'][13]
            and '## Game Boy Color credits (1999)' in handheld and '# WWF Attitude' in handheld
            and '#### Crawfish\nSenior Producer Tim Bradstock' in handheld
            and 'Artist Terry Ford\nProgrammer David Theodore' in handheld)


def killer_tomatoes_development(artifacts, root):
    from console_manual_ocr import extract_manual_ocr
    from console_reclassified_profiles import archived_text, sha
    from console_zelda_original_release import verified_bytes
    if set(artifacts) != {'nesManual', 'gameBoyCredits', 'gameBoyManual'}:
        return False
    nes_artifact = artifacts['nesManual']
    nes = extract_manual_ocr(verified_bytes(nes_artifact, KILLER_TOMATOES_NES_MANUAL, '.pdf', root), [2, 4, 7])
    handheld = archived_text(artifacts['gameBoyCredits'], KILLER_TOMATOES_GB_CREDITS, root)
    artifact = artifacts['gameBoyManual']
    book = extract_manual_ocr(verified_bytes(artifact, KILLER_TOMATOES_GB_MANUAL, '.pdf', root), [2, 7])
    return (nes_artifact['textSha256'] == sha(nes['text']) and 'Developed by Imagineering Inc.' in nes['pages'][6]
            and 'Rob Harris' in nes['pages'][6] and 'Tomato Stomper Supreme' in nes['pages'][1]
            and '## Game Boy credits (1992)' in handheld
            and 'Attack of the Killer Tomatoes was brought to you by Team Equilibrium' in handheld
            and 'Programming | Daniel Filner (Dan Filner)' in handheld
            and artifact['textSha256'] == sha(book['text'])
            and 'Thank you for purchasing Attack of the Killer Tomatoes for the Game\nBoy.' in book['pages'][1]
            and 'Attack of the Killer Tomatoes\nwas brought to you by\nTeam Equilibrium' in book['pages'][6])


def rocky_development(artifacts, root):
    from console_manual_ocr import extract_manual_ocr
    from console_reclassified_profiles import archived_text, sha
    from console_zelda_original_release import verified_bytes
    urls = {'publisher': ROCKY_LICENSE, 'ports': ROCKY_PORTS, 'studioRelease': ROCKY_STUDIO_RELEASE, 'xbox': ROCKY_XBOX_SHIPMENT,
            'playstation': ROCKY_PS2, 'gamecube': ROCKY_GC}
    if set(artifacts) != (urls.keys() | {'handheld'}):
        return False
    publisher, ports, studios, xbox, playstation, gamecube = (archived_text(artifacts[role], url, root) for role, url in urls.items())
    handheld = artifacts['handheld']
    book = extract_manual_ocr(verified_bytes(handheld, ROCKY_GBA, '.pdf', root), [6, 24])
    return ('AMERICAN PUBLISHING DEAL WITH UBI SOFT' in publisher
            and 'Steel Monkeys, which will port Rage’s upcoming Rocky game to the GameCube' in ports
            and 'Virtucraft will handle a port of Rocky to the Game Boy Advance' in ports
            and 'Xbox\uf0d4 video game system from Microsoft versions, which are currently under development at Rage’s Newcastle-based studio' in studios
            and 'Ubi Soft has shipped the Xbox version of Rocky' in xbox
            and 'which was developed by UK-based Rage Software' in xbox
            and "PS2 Review - 'Rocky'" in playstation and 'Publisher: UbiSoft' in playstation
            and 'Rocky has time to get in two training sessions' in gamecube
            and handheld['textSha256'] == sha(book['text']) and 'FOR VIRTUGRAFT STUDIOS\nPROGRAMMING' in book['pages'][23]
            and 'DAVID MAY\nTRAVIS WALTON' in book['pages'][23])


def hercules_development(artifacts, root):
    from console_manual_ocr import extract_manual_ocr
    from console_reclassified_profiles import archived_text, sha
    from console_zelda_original_release import verified_bytes
    if set(artifacts) != {'n64Studio', 'n64Manual', 'gameBoyColorCredits'}:
        return False
    studio = archived_text(artifacts['n64Studio'], HERCULES_N64_STUDIO, root)
    handheld = archived_text(artifacts['gameBoyColorCredits'], HERCULES_GBC_CREDITS, root)
    artifact = artifacts['n64Manual']
    book = extract_manual_ocr(verified_bytes(artifact, HERCULES_N64_MANUAL, '.pdf', root), [5, 11])
    return ('Titus’ Hercules: The Legendary Journeys' in studio and 'a 3D adventure developed by Player 1' in studio
            and 'Nintendo 64' in studio and '## Game Boy Color credits (2001)' in handheld
            and '#### Titus Interactive Studio' in handheld
            and "Programmers | Raphaël Grouchetzky ('Stuffy'), Hervé Trisson" in handheld
            and artifact['textSha256'] == sha(book['text'])
            and 'Hercules: The Legendary Journeys' in book['pages'][4]
            and 'Game Pak into your Nintendo 64 System' in book['pages'][4]
            and 'TITUS SOFTWARE CORP.' in book['pages'][10])
