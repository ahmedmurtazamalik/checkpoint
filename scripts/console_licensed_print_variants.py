"""Replay original gameplay scope for the separately built licensed releases."""

import json
import re

ARMY = 'wikidata-Q2436570'
WWF = 'wikidata-Q2016181'
SPIDER_MAN = 'wikidata-Q3493433'
MADAGASCAR = 'wikidata-Q2328977'
JACKASS = 'wikidata-Q2331727'
TERMINATOR = 'wikidata-Q3984434'
ARAGORN = 'wikidata-Q2157919'
DRAGON = 'wikidata-Q2358727'
BATMAN_ROBIN = 'wikidata-Q890852'
POWER_RANGERS_MOVIE = 'wikidata-Q2748662'
PINOCCHIO = 'wikidata-Q3388790'
CYBERTIGER = 'wikidata-Q3008121'
BEAST_WARS = 'wikidata-Q920886'
FOREMAN = 'wikidata-Q3101570'
ROCKY_BULLWINKLE = 'wikidata-Q2473951'
ASTERIX = 'wikidata-Q2442526'
GOAL = 'wikidata-Q2749049'
ARMY_TITLE = 'Army of Two: The 40th Day'
WWF_TITLE = 'WWF WrestleMania 2000'
ARMY_HOME = ['PlayStation 3', 'Xbox 360']
WWF_PORTABLE = ['Game Boy Color', 'Game Boy']
MADAGASCAR_HOME = ['PlayStation 3', 'Wii', 'Xbox 360']
TERMINATOR_HOME = ['PlayStation 2', 'Xbox']
ARMY_LAUNCH = 'https://s204.q4cdn.com/701424631/files/doc_news/2010/01/1/436922.pdf'
ARMY_PS3 = ('https://eaassets-a.akamaihd.net/eahelp/manuals/'
            'army-of-two-the-40th-day-manuals_Sony%20Playstation%203.pdf')
ARMY_PSP = 'https://www.ign.com/articles/2010/01/12/army-of-two-the-40th-day-review'
WWF_LAUNCH = 'https://web.archive.org/web/20000819140723id_/http://www.thq.com/About/PressReleases/press-156.asp'
WWF_N64 = 'https://emulation64.fr/pdf/N64%20-%20WWF%20WrestleMania%202000%20%28Anglais%29.pdf'
WWF_GBC = 'https://www.videogamemanual.com/gbc/WWF%20WrestleMania%202000%20%28USA%29.pdf'
SPIDER_SNES = 'https://www.retrogames.cz/manualy/SNES/Spider-Man_The_Animated_Series_-_SNES_-_Manual.pdf'
SPIDER_GENESIS = 'https://www.retrogames.cz/manualy/Genesis/Spider-Man_Animated_Series_-_Genesis_-_Manual.pdf'
MADAGASCAR_LAUNCH = ('https://www.ign.com/articles/2009/10/09/'
                     'dreamworks-animations-madagascar-kartz-videogame-coming-october-27-from-activision')
MADAGASCAR_DS = 'https://web.archive.org/web/20091101160842id_/http://ds.ign.com/articles/104/1040874p1.html'
JACKASS_PS2 = 'https://www.gamespot.com/reviews/jackass-the-game-review/1900-6180198/'
JACKASS_PSP = 'https://worthplaying.com/article/2007/10/22/reviews/46050-psp-review-jackass-the-game/'
JACKASS_DS = 'https://www.pocketgamer.com/jackass-the-game/review-5668/'
JACKASS_DS_REVIEW_HEADER = 'Jan 30, 2008\nDS\n|\nJackass: The Game'
TERMINATOR_GUIDE = 'https://www.ogxbox.co.uk/media/com_eshop/attachments/Terminator_3_Rise_of_the_Machines_Guide_Book.pdf'
TERMINATOR_GBA = 'https://www.gamespot.com/reviews/terminator-3-rise-of-the-machines-review/1900-6085907/'
TERMINATOR_GBA_MODE = 'terminator-3-original-gba-link-multiplayer'
TERMINATOR_GBA_MODE_QUOTE = 'Using the GBA link cable, you can play a two-player co-op game'
ARAGORN_TITLE = "The Lord of the Rings: Aragorn's Quest"
ARAGORN_HOME = ['Wii', 'PlayStation 3']
ARAGORN_OVERHEAD = ['Nintendo DS', 'PlayStation 2', 'PSP']
ARAGORN_LAUNCH = 'https://worthplaying.com/article/2010/9/14/news/76912-tuesday-september-14-2010-shipping-announcements/'
ARAGORN_REVIEW = 'https://www.ign.com/articles/2010/09/21/the-lord-of-the-rings-aragorns-quest-review'
ARAGORN_MODE = 'aragorn-original-wii-ps3-gandalf-coop'
ARAGORN_MODE_QUOTE = 'Both the PlayStation 3 system and Wii versions include two-player co-op gameplay featuring Gandalf'
DRAGON_TITLE = 'Dragon: The Bruce Lee Story'
DRAGON_GENESIS = 'https://www.sega-16.com/2010/11/dragon-the-bruce-lee-story/comment-page-1/'
DRAGON_JAGUAR = 'https://www.digitpress.com/library/manuals/jaguar/dragon.pdf'
DRAGON_GAME_GEAR = 'https://segaretro.org/images/7/71/Dragon_The_Bruce_Lee_Story_GG_US_Manual.pdf'
DRAGON_MASTER_SYSTEM = 'https://naysgamereviews.blogspot.com/2014/11/master-system-celebrity-based-game.html'
DRAGON_SNES = 'https://www.gamesdatabase.org/Media/SYSTEM/Nintendo_SNES/Manual/formated/Dragon_-_The_Bruce_Lee_Story_-_1995_-_Acclaim.pdf'
DRAGON_PLAYTHROUGH = 'https://www.youtube.com/watch?v=gG0glCznmrg'
DRAGON_PLAYTHROUGH_METHOD = 'dragon-master-system-playthrough-description-v1'
DRAGON_PLAYTHROUGH_TITLE = DRAGON_TITLE + ' Sega Master System 2 player'
DRAGON_MODE = 'dragon-original-released-multiplayer'
DRAGON_MODES = (
    ('Atari Jaguar', DRAGON_JAGUAR, 'supplemental-official-manual', 'between two Bruce characters (controlled by you and a\nfriend) and a Jaguar controlled opponent.'),
    ('Sega Genesis', DRAGON_GENESIS, 'supplemental-published-review', 'You can play story mode with two players at once'),
    ('SNES', DRAGON_SNES, 'supplemental-official-manual', 'enable combat between two Bruce characters'),
    ('Sega Master System', DRAGON_PLAYTHROUGH, 'supplemental-published-review', "I'm player 1 and Mark is player 2."),
)
BATMAN_ROBIN_TITLE = 'The Adventures of Batman & Robin'
BATMAN_ROBIN_SNES = 'https://www.retrogames.cz/manualy/SNES/The_Adventures_of_Batman_and_Robin_-_SNES_-_Manual.pdf'
BATMAN_ROBIN_GENESIS = 'https://www.retrogames.cz/manualy/Genesis/The_Adventures_of_Batman_and_Robin_-_Genesis_-_Manual.pdf'
BATMAN_ROBIN_GAME_GEAR = 'https://segaretro.org/images/d/de/The_Adventures_of_Batman_&_Robin_GG_US_Manual.pdf'
BATMAN_ROBIN_CD = 'https://www.sega-16.com/2007/01/adventures-of-batman-robin/'
BATMAN_ROBIN_CD_HEADING = 'Adventures of Batman & Robin (CD)'
POWER_RANGERS_TITLE = 'Mighty Morphin Power Rangers: The Movie'
POWER_RANGERS_SNES = ('https://archive.org/download/mighty-morphin-power-rangers-the-movie-pal/'
                      'Mighty%20Morphin%20Power%20Rangers%20The%20Movie%20%28%20PAL%20%29_text.pdf')
POWER_RANGERS_GENESIS = ('https://archive.org/download/retrokit-manuals/megadrive/megadrive-original.zip/'
                         'Mighty%20Morphin%20Power%20Rangers%20-%20The%20Movie%20%28en-gb%2Cde%2Ces%2Cfr%2Cit%2Cnl%2Csv%29.pdf')
POWER_RANGERS_GAME_BOY = 'https://gbdbstorage.s3.amazonaws.com/manuals/dmg/DMG-A2RE-USA_En_0.pdf'
POWER_RANGERS_GAME_GEAR = 'https://segaretro.org/images/5/55/Mighty_Morphin_Power_Rangers_The_Movie_GG_US_Manual.pdf'
PINOCCHIO_SNES = 'https://www.videogamemanual.com/snes/Pinocchio%20%28USA%29.pdf'
PINOCCHIO_GENESIS = ('https://archive.org/download/retrokit-manuals/megadrive/megadrive-original.zip/'
                     'Pinocchio%20%28en%29.pdf')
PINOCCHIO_GAME_BOY = 'https://gbdbstorage.s3.amazonaws.com/manuals/dmg/DMG-ACGP-AUS_En_0.pdf'
CYBERTIGER_PS = 'https://www.videogamemanual.com/ps1/CyberTiger%20%28USA%29.pdf'
CYBERTIGER_N64 = 'https://www.emulation64.net/pdf/N64%20-%20CyberTiger%20%28Anglais%29.pdf'
CYBERTIGER_GBC = 'https://www.ign.com/articles/2000/11/23/cybertiger'
BEAST_WARS_TITLE = 'Transformers: Beast Wars Transmetals'
BEAST_WARS_N64 = 'https://nintendo64.pl/wp-content/uploads/Transformers-Beast-Wars-USA.pdf'
BEAST_WARS_PS = 'https://www.videogamemanual.com/ps1/Transformers%20-%20Beast%20Wars%20Transmetals%20%28USA%29.pdf'
FOREMAN_TITLE = "George Foreman's KO Boxing"
FOREMAN_GG = ('https://archive.org/download/retrokit-manuals/gamegear/gamegear-original.zip/'
              'George%20Foreman%27s%20KO%20Boxing%20%28en%29.pdf')
FOREMAN_SMS = 'https://gamefaqs.gamespot.com/sms/651105-george-foremans-ko-boxing/faqs/64584'
FOREMAN_GB = 'https://gbdbstorage.s3.amazonaws.com/manuals/dmg/DMG-JK-USA_En_0.pdf'
FOREMAN_SNES = 'https://www.videogamemanual.com/snes/George%20Foreman%27s%20KO%20Boxing%20%28USA%29.pdf'
FOREMAN_NES = 'https://www.digitpress.com/library/manuals/nes/George%20Foreman%27s%20KO%20Boxing.pdf'
FOREMAN_GENESIS = ('https://archive.org/download/retrokit-manuals/megadrive/megadrive-original.zip/'
                   'George%20Foreman%27s%20KO%20Boxing%20%28en%29.pdf')
ROCKY_BULLWINKLE_TITLE = 'The Adventures of Rocky and Bullwinkle and Friends'
ROCKY_BULLWINKLE_NES = 'https://www.digitpress.com/library/manuals/nes/Adventures%20of%20Rocky%20And%20Bullwinkle%20And%20Friends.pdf'
ROCKY_BULLWINKLE_GB = ('https://www.thegameisafootarcade.com/wp-content/uploads/2017/03/'
                       'The-Adventures-of-Rocky-and-Bullwinkle-and-Friends-Game-Manual.pdf')
ROCKY_BULLWINKLE_SNES = 'https://www.videogamemanual.com/snes/Adventures%20of%20Rocky%20and%20Bullwinkle%20and%20Friends%2C%20The%20%28USA%29.pdf'
ROCKY_BULLWINKLE_GENESIS = ('https://www.gamesdatabase.org/Media/SYSTEM/Sega_Genesis/Manual/formated/'
                            'Adventures_Of_Rocky_And_Bullwinkle_And_Friends%2C_The_-_Imagineer.pdf')
ROCKY_BULLWINKLE_PUBLISHER = 'rocky-bullwinkle-original-platform-publishers'
ROCKY_BULLWINKLE_RAW_PUBLISHER = '[[THQ|T•HQ Software]]<br/>[[Absolute Entertainment]] (SNES, MD/GEN)'
ROCKY_BULLWINKLE_SOURCE_PUBLISHERS = ['T•HQ Software', 'Absolute Entertainment (SNES, MD/GEN)']
ROCKY_BULLWINKLE_PUBLISHERS = ['T•HQ Software (Game Boy, NES, SNES)', 'Absolute Entertainment (Sega Genesis)']
ROCKY_BULLWINKLE_PUBLISHING_BOOKLETS = {
    'nes': (ROCKY_BULLWINKLE_NES, '8636abcc78fa8077987938fcce6d21f317a6dba61efe19d7b6a38f3ede8f2de4', {
        1: 'Software Distributed by T*HQ, Inc, (Toy Headquarters)',
        2: 'Thank you for adding Rocky & Bullwinkle &',
    }),
    'gameBoy': (ROCKY_BULLWINKLE_GB, 'f737f48a94365a74438782670d50c7a217508a9633503b17b0e2305eec35dd50', {
        2: 'Bullwinkle for the Game Boy handheld system.',
        8: 'T+HQ, Inc. Toy Headquarters) warrants to the original',
    }),
    'superNintendo': (ROCKY_BULLWINKLE_SNES, '287fb68ef8928fe21deb6c1465f12734f13dbbf2c466213691a350d844da0c84', {
        1: 'SNS-RZ-USA',
        2: 'Rocky & Bullwinkle & Friends™',
        12: 'TeHQ Software Inc. warrants to the original consumer purchaser that this Game Pak',
    }),
    'genesis': (ROCKY_BULLWINKLE_GENESIS, '4f843ae15d9a44bb106b636b75d7949cd57ee84579603fbebad3208701cf2fe3', {
        14: 'Absolute Entertainment, Inc. warrants to the original retail purchaser',
        15: 'GENESIS™ PROOF OF PURCHASE',
        16: '© 1993 Absolute Entertainment, Inc. All Rights Reserved.',
    }),
}
ASTERIX_NES = 'https://drive.usercontent.google.com/download?id=1FH9zz0_5WzFdFyOYx_MfLW69m_vWFJ-A&export=download'
ASTERIX_GB = 'https://drive.usercontent.google.com/download?id=1oAsktdWqrpxSZonkGsDyfZZIX99oElMw&export=download'
ASTERIX_SNES = 'https://www.gamesdatabase.org/Media/SYSTEM/Nintendo_SNES/Manual/formated/Ast%C3%A9rix_-_1993_-_Infogrames.pdf'
ASTERIX_SNES_MULTIPLAYER = 'In the options menu you can choose between one-\nplayer and two-player mode.'
GOAL_NES = 'https://www.digitpress.com/library/manuals/nes/Goal.pdf'
GOAL_GAME_BOY = 'https://www.game-boy-database.com/back/4648.jpg'
ORIGINAL_MODE_PROOFS = {
    BATMAN_ROBIN: ('batman-robin-original-genesis-team-play', (
        ('Sega Genesis', BATMAN_ROBIN_GENESIS, 'You can activate a second character at any time during\nplay by plugging in a second controller'),
    )),
    POWER_RANGERS_MOVIE: ('power-rangers-movie-original-multiplayer', (
        ('SNES', POWER_RANGERS_SNES, 'enter the game at any time by pressing the START Button on the\nsecond controller.'),
        ('Sega Genesis', POWER_RANGERS_GENESIS, 'A second player can join a game in progress by'),
        ('Game Gear', POWER_RANGERS_GAME_GEAR, 'Take on a friend to find out who is the best fighter.'),
    )),
    ASTERIX: ('asterix-original-snes-two-player', (
        ('SNES', ASTERIX_SNES, ASTERIX_SNES_MULTIPLAYER),
    )),
}
PRINTED_BOOKLETS = {
    BATMAN_ROBIN: {
        'SNES': (BATMAN_ROBIN_SNES, '7487392624898b3e3784d68572ce51706552421cdd1080b5277dbcb90350ee4e',
                 'The Adventures of Batman and Robin', 2),
        'Sega Genesis': (BATMAN_ROBIN_GENESIS, '160bf809fdb9c4fba96540cd3ba38e9eccef861553291e96651e887808496fc0',
                         '1535', 1),
        'Game Gear': (BATMAN_ROBIN_GAME_GEAR, '5c2230ade279013dc27afd4c76038c40250b4d19ddbcff61c3a8e57c0449b3a7',
                      '2552', 1),
    },
    POWER_RANGERS_MOVIE: {
        'Sega Genesis': (POWER_RANGERS_GENESIS, '6beac6fdc9c6d1b88d88793346cccc2f26c2e0242f0c2ffb8e8254cfbf81df5c',
                         '672-2748-50', 48),
    },
    BEAST_WARS: {
        'PlayStation': (BEAST_WARS_PS, 'eff58b496e7d8a0e047f0755a0727ca054d95f26dfcc7d6101063555e39cbba0',
                        'BEAST WARS: TRANSMETALS disc', 4),
    },
    ROCKY_BULLWINKLE: {
        'Game Boy': (ROCKY_BULLWINKLE_GB, 'f737f48a94365a74438782670d50c7a217508a9633503b17b0e2305eec35dd50',
                     'The Adventures of Rocky &\nBullwinkle', 2),
        'NES': (ROCKY_BULLWINKLE_NES, '8636abcc78fa8077987938fcce6d21f317a6dba61efe19d7b6a38f3ede8f2de4',
                'Thank you for adding Rocky & Bullwinkle &', 2),
        'SNES': (ROCKY_BULLWINKLE_SNES, '287fb68ef8928fe21deb6c1465f12734f13dbbf2c466213691a350d844da0c84',
                 'SNS-RZ-USA', 1),
    },
    ASTERIX: {
        'NES': (ASTERIX_NES, '6d82cfab1f0fa1b20dce01e0df18e24cfed9316a1b2c6c102fe3db6b594c4883',
                "Entrez dans le monde d'Astérix", 7),
        'Game Boy': (ASTERIX_GB, '3dc64d13f642d5a6cd8350c09a2be5d38ae1604692a46502c7799ab4f9dc62e0',
                     "Entrez dans le monde d'Astérix", 7),
    },
    GOAL: {
        'NES': (GOAL_NES, '4c4d4cc844c0b88fb4723108bbb5164a0bb43e948ff2be0e717986aa17475755', 'NES-JG-USA', 1),
    },
}


def publisher_scope(game, article, field, raw, values, maintained, *, root):
    """Verify the publisher assignments against each issued Rocky and Bullwinkle booklet."""
    from console_manual_ocr import extract_manual_ocr
    from console_reclassified_profiles import sha
    from console_zelda_original_release import verified_bytes

    if (game.get('id') != ROCKY_BULLWINKLE or game.get('name') != ROCKY_BULLWINKLE_TITLE or game.get('year') != 1992
            or game.get('platforms') != ['Game Boy', 'NES', 'SNES', 'Sega Genesis']
            or field != 'publisher' or raw != ROCKY_BULLWINKLE_RAW_PUBLISHER or values != ROCKY_BULLWINKLE_SOURCE_PUBLISHERS
            or not maintained or maintained.get('value') != ', '.join(ROCKY_BULLWINKLE_PUBLISHERS)):
        return None
    try:
        proof, = (item for item in maintained['evidence'] if item.get('kind') == ROCKY_BULLWINKLE_PUBLISHER)
        booklets = proof['productionDocuments']
        if (proof['field'] != field or proof['metadataOnly'] is not True or proof['sourceUrl'] != ROCKY_BULLWINKLE_SNES
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['fieldSha256'] != sha(raw) or proof['sourceValues'] != values
                or proof['companies'] != ROCKY_BULLWINKLE_PUBLISHERS or not proof['basis']
                or set(booklets) != set(ROCKY_BULLWINKLE_PUBLISHING_BOOKLETS)):
            return None
        for label, (url, raw_hash, quotes) in ROCKY_BULLWINKLE_PUBLISHING_BOOKLETS.items():
            artifact = booklets[label]
            if artifact['rawSha256'] != raw_hash or artifact['format'] != 'pdf':
                return None
            extracted = extract_manual_ocr(verified_bytes(artifact, url, '.pdf', root), sorted(quotes))
            if (artifact['ocr'] != extracted['ocr'] or artifact['textSha256'] != sha(extracted['text'])
                    or any(quote not in extracted['pages'][page - 1] for page, quote in quotes.items())):
                return None
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    return ROCKY_BULLWINKLE_PUBLISHERS, [proof]


def issued_booklet_title(game, record, pdf):
    """Verify a visually read graphical title using the exact original issued booklet."""
    identity = record['identity']
    field = identity['catalogManualIdentity']
    platforms = identity.get('platforms') or []
    if len(platforms) != 1:
        return False
    expected = PRINTED_BOOKLETS.get(game['id'], {}).get(platforms[0])
    if not expected:
        return False
    url, raw_hash, mark, page = expected
    return (record.get('kind') == 'official-manual' and record.get('origin') == 'manual-source-review'
            and len(pdf.get('pages', [])) >= page
            and identity.get('titlePageNumber') == page and mark in pdf['pages'][page - 1]
            and identity.get('titleQuote') == mark and record.get('sourceUrl') == url
            and record.get('rawSha256') == raw_hash
            and field == {'method': 'exact-original-licensed-booklet', 'printedMark': mark, 'page': page})


def batman_cd_review_title(title, observed, url, text):
    return (title == BATMAN_ROBIN_TITLE and observed == BATMAN_ROBIN_CD_HEADING and url == BATMAN_ROBIN_CD
            and observed in text and 'The Adventures of Batman and Robin for the Sega CD is unlike its Genesis counterpart.' in text)


def original_booklet_modes(game, sources):
    from console_gameplay_variants import source_multiplayer

    identity = game['id']
    title, year, devices, _ = PROFILES[identity]
    if game.get('name') != title or game.get('year') != year or set(game.get('platforms') or ()) != set(devices):
        return None
    basis, specs = ORIGINAL_MODE_PROOFS[identity]
    claims = []
    for device, url, quote in specs:
        matches = [source for source in sources if source.get('kind') == 'supplemental-official-manual'
                   and source.get('url') == url and source.get('objectiveOnly') is False
                   and source.get('platformScope') == [device] and source['text'].count(quote) == 1]
        if len(matches) != 1:
            return None
        claims.append(source_multiplayer(matches[0], quote, [device], basis))
    return claims


def dragon_master_playthrough(raw, game, url):
    """Recover the named players and actual stage order from the uploader’s exact playthrough."""
    if game.get('id') != DRAGON or game.get('name') != DRAGON_TITLE or game.get('year') != 1994 or url != DRAGON_PLAYTHROUGH:
        raise ValueError('Playthrough must be the original Dragon Master System release')
    html = raw.decode()
    marker = re.search(r'\bvar ytInitialPlayerResponse\s*=\s*', html)
    if not marker:
        raise ValueError('Missing original playthrough metadata')
    parsed, _ = json.JSONDecoder().raw_decode(html[marker.end():])
    details = parsed['videoDetails']
    description = details['shortDescription']
    if (details['videoId'] != 'gG0glCznmrg' or details['title'] != DRAGON_PLAYTHROUGH_TITLE
            or details['author'] != 'arronmunroe' or not description.startswith(DRAGON_MODES[-1][3] + '\n')
            or any(heading not in description for heading in (
                'The Steamer Section Three', 'The Icehouse Section Three',
                'Victoria Harbour Section Three', 'The Graveyard Section Three', 'Ending'))):
        raise ValueError('Exact Master System two-player recording metadata changed')
    return {'title': details['title'], 'headings': [details['title']],
            'text': details['title'] + '\n' + description.strip(), 'toolVersion': DRAGON_PLAYTHROUGH_METHOD}


def dragon_master_playthrough_hardware(quote, platform, title, url):
    return (quote == DRAGON_PLAYTHROUGH_TITLE and platform == 'Sega Master System'
            and title == DRAGON_TITLE and url == DRAGON_PLAYTHROUGH)


def dragon_multiplayer(game, sources):
    """Match each released multiplayer edition to its own positive evidence."""
    from console_gameplay_variants import source_multiplayer

    if (game.get('id') != DRAGON or game.get('name') != DRAGON_TITLE or game.get('year') != 1994
            or set(game.get('platforms') or ()) != set(PROFILES[DRAGON][2])):
        return None
    claims = []
    for device, url, kind, quote in DRAGON_MODES:
        matches = [source for source in sources if source.get('kind') == kind and source.get('url') == url
                   and source.get('objectiveOnly') is False and source.get('platformScope') == [device]
                   and source['text'].count(quote) == 1]
        if len(matches) != 1:
            return None
        claims.append(source_multiplayer(matches[0], quote, [device], DRAGON_MODE))
    return claims


def aragorn_launch_title(title, url, text):
    """Find the separately headed original Warner Bros. launch statement."""
    return (title == ARAGORN_TITLE and url == ARAGORN_LAUNCH
            and f'\n{ARAGORN_TITLE} (NDS/Wii/PSP/PS2/PS3)\n'
                f'{ARAGORN_TITLE} empowers parents and families' in text
            and ARAGORN_MODE_QUOTE in text)


def wrestlemania_n64_manual_title(game, record, identity):
    """Recognize the original WWF monogram placed beside the printed title."""
    return (game['id'] == WWF and game['name'] == WWF_TITLE and game['year'] == 1999
            and record['sourceUrl'] == WWF_N64 and record['extractionVersion'] == 'pdf-ocr-v1'
            and record['rawSha256'] == 'db609d47dbb972f1a740dc892e4a3b2be623076f27cbc27a862baba5acc11ce6'
            and identity.get('observedTitleAlias') == identity.get('titleQuote') == 'WRESTLEMANIA® 2000'
            and identity.get('titlePageNumber') == 3 and identity.get('platforms') == ['Nintendo 64'])


def jackass_ds_review_hardware(quote, platform, title, url):
    """Recognize the review’s dated DS device badge above the original game."""
    return (url == JACKASS_DS and title == 'Jackass: The Game' and platform == 'Nintendo DS'
            and quote == JACKASS_DS_REVIEW_HEADER)


def terminator_gba_multiplayer(game, sources):
    """Apply the Game Link modes specifically to the released Game Boy Advance adaptation."""
    from console_gameplay_variants import source_multiplayer

    if (game.get('id'), game.get('name'), game.get('year'), game.get('platforms')) != (
            TERMINATOR, 'Terminator 3: Rise of the Machines', 2003, [*TERMINATOR_HOME, 'Game Boy Advance']):
        return None
    for source in sources:
        if (source.get('kind') == 'supplemental-published-review' and source.get('objectiveOnly') is False
                and source.get('url') == TERMINATOR_GBA and source.get('platformScope') == ['Game Boy Advance']
                and source['text'].count(TERMINATOR_GBA_MODE_QUOTE) == 1
                and 'capture-the-flag mode for up to four players' in source['text']):
            return source_multiplayer(source, TERMINATOR_GBA_MODE_QUOTE, ['Game Boy Advance'], TERMINATOR_GBA_MODE)
    return None


def aragorn_multiplayer(game, sources):
    """Scope Gandalf’s cooperative campaign to the two issued home builds."""
    from console_gameplay_variants import source_multiplayer

    if (game.get('id'), game.get('name'), game.get('year'), game.get('platforms')) != (
            ARAGORN, ARAGORN_TITLE, 2010, ['Wii', 'Nintendo DS', 'PlayStation 2', 'PlayStation 3', 'PSP']):
        return None
    for source in sources:
        if (source.get('kind') == 'supplemental-official-product' and source.get('objectiveOnly') is False
                and source.get('url') == ARAGORN_LAUNCH and source.get('platformScope') == ARAGORN_HOME
                and source['text'].count(ARAGORN_MODE_QUOTE) == 1):
            return source_multiplayer(source, ARAGORN_MODE_QUOTE, ARAGORN_HOME, ARAGORN_MODE)
    return None


PROFILES = {
    ARMY: (ARMY_TITLE, 2010, {
        'PlayStation 3': (ARMY_PS3, 'cooperate through the Shanghai campaign using aggro to pull enemies away from a partner',
                          ('Split-Screen Co-Op team up locally with a friend you can rely on.',
                           'builds your Aggro, drawing the enemy’s attention')),
        'Xbox 360': (ARMY_LAUNCH, 'use paired cover tactics and weapon customization as Salem and Rios fight to escape Shanghai',
                     ('Salem and Rios, to survive and escape the city of Shanghai',
                      'mix and match weapon parts found in the world')),
        'PSP': (ARMY_PSP, 'fight through enemy waves from a fixed top-down view with a partner who can revive you',
                ('The locked, top-down perspective of the game', 'only your partner can revive you when you go down')),
    }, 'Fight to escape Shanghai as Salem and Rios. Use cover and draw enemy fire to open a flank for your partner on '
       'PlayStation 3 and Xbox 360. On PSP, fight waves from a fixed top-down view and rely on your partner for revivals.'),
    WWF: (WWF_TITLE, 1999, {
        'Nintendo 64': (WWF_N64, 'win titles during a multi-event wrestling season and create wrestlers',
                        ('make your way through the ranks of the top superstars', 'You can create and save up to 16 unique wrestlers')),
        **dict.fromkeys(WWF_PORTABLE, (WWF_GBC, 'learn grapples and defeat successive wrestlers to win the Championship',
                         ('In Championship mode, defeat every opponent', 'uses a unique Grapple system'))),
    }, 'Win belts and climb the ranks in Nintendo 64’s Road to WrestleMania season. On Game Boy and Game Boy Color, '
       'use the handheld grapple system to defeat a series of opponents in Championship mode.'),
    SPIDER_MAN: ('Spider-Man', 1995, {
        'Sega Genesis': (SPIDER_GENESIS, 'defeat the Kingpin’s six villains for keys to his bomb and take photos for web fluid',
                         ('Your goal is to defeat all six of the Kingpin’s villains, and the Kingpin himself.',
                          'defeat one, you gain a key to the Kingpin’s Ultimate Bomb.')),
        'SNES': (SPIDER_SNES, 'fight through six stages and find four colored key cards to enter the reactor in Ravencroft',
                 ('has to battle through 6 levels', 'four color-coded key cards')),
    }, 'Swing and climb through Spider-Man’s side-scrolling stages. On Sega Genesis, defeat the Kingpin’s villains for '
       'keys to deactivate his bomb. On Super Nintendo, fight through six stages and recover four colored cards to enter Ravencroft’s reactor.'),
    MADAGASCAR: ('Madagascar Kartz', 2009, {
        'Nintendo DS': (MADAGASCAR_DS, 'race using powerslides for turbo and connect up to four players with separate cards',
                        ('earn turbo power for powersliding around corners', 'a copy of the game per system')),
        **dict.fromkeys(MADAGASCAR_HOME, (MADAGASCAR_LAUNCH, 'win kart races with aerial tricks, pickups and local split-screen play',
                         ('perform zany jumps, outlandish flips, and radical rolls', 'split-screen head-to-head multiplayer action'))),
    }, 'Race as the Madagascar characters. On Nintendo DS, build turbo with powerslides and connect separate cards for '
       'local wireless races. Use aerial tricks and race in local split-screen on PlayStation 3, Wii and Xbox 360.'),
    JACKASS: ('Jackass: The Game', 2007, {
        'PlayStation 2': (JACKASS_PS2, 'complete sets of stunt minigames to produce the episodes in a new season of the show',
                          ('The season consists of seven episodes', 'produce five stunts')),
        'PSP': (JACKASS_PSP, 'complete sets of five minigames and edit saved replays into episodes in Director Mode',
                ('Five mini-games are presented in a menu.', 'included "Director Mode"')),
        'Nintendo DS': (JACKASS_DS, 'create a character and earn the crew’s respect in an open series of stunt areas',
                        ('create your own Jackass character', 'needs to earn the respect', 'progress through the six environments')),
    }, 'Complete sets of stunt minigames to film episodes on PlayStation 2 and PSP. On Nintendo DS, create a performer, '
       'explore the environments and earn the crew’s respect by completing their challenges.'),
    TERMINATOR: ('Terminator 3: Rise of the Machines', 2003, {
        **dict.fromkeys(TERMINATOR_HOME, (TERMINATOR_GUIDE, 'reach mission objectives using first-person combat, infrared vision and different weapons',
                         ('Mission Objectives/Status Updates', 'Benefits of Infrared View'))),
        'Game Boy Advance': (TERMINATOR_GBA, 'protect John Connor in isometric missions and scan for hidden people and objects',
                             ('played with an isometric camera view', 'detect otherwise hidden people and objects',
                              'Using the GBA link cable, you can play a two-player co-op game')),
    }, 'Take control of the Terminator and help protect John Connor. Follow mission objectives in first-person on PlayStation 2 and '
       'Xbox. On Game Boy Advance, fight through isometric missions and scan for hidden people or objects.'),
    ARAGORN: (ARAGORN_TITLE, 2010, {
        **dict.fromkeys(ARAGORN_HOME, (ARAGORN_LAUNCH, 'relive Aragorn’s battles with sword, shield, bow or spear, alongside a second player as Gandalf',
                         ('embark upon his most valiant battles', 'Wielding a sword, shield, bow or spear', ARAGORN_MODE_QUOTE))),
        **dict.fromkeys(ARAGORN_OVERHEAD, (ARAGORN_REVIEW, 'clear consecutive quests from a fixed overhead perspective and earn special abilities',
                         ('working your way through the quests one after the other', 'fixed overhead perspective',
                          'earned special abilities'))),
    }, 'Relive Aragorn’s battles with sword, bow and spear. A second player can join as Gandalf on Wii and PlayStation 3. '
       'On Nintendo DS, PlayStation 2 and PSP, work through quests from a fixed overhead view and earn special abilities.'),
    DRAGON: (DRAGON_TITLE, 1994, {
        'Atari Jaguar': (DRAGON_JAGUAR, 'fight through the film’s encounters in story mode or challenge a friend in a versus match',
                         ('TWO PLAYER STORY GAME', 'between two Bruce characters', 'clash to the finish')),
        'Game Gear': (DRAGON_GAME_GEAR, 'follow the direction pointer, defeat enemies and clear the sections of four areas',
                      ('reach the end of the level', 'There are four levels, each comprising three sections.')),
        'Sega Master System': (DRAGON_MASTER_SYSTEM, 'fight and jump through twelve scrolling stages in four areas',
                               ('goal of each is to get to the end, defeating enemies as you encounter them',
                                "The game's 12 levels over 4 areas")),
        'Sega Genesis': (DRAGON_GENESIS, 'win film-inspired bouts and build chi to use additional fighting stances',
                         ('Each fighting stage corresponds to a certain episode in the martial artist’s life',
                          'switch between the “fighter” (Y) and the “nunchucks” (Z) fighting stance')),
        'SNES': (DRAGON_SNES, 'win fights in the film’s storyline and charge chi to unlock Fighter and Nunchaku stances',
                 ('progressive match following the film’s storyline', 'Fighter and Nunchaku mode are available')),
    }, 'Win bouts from Bruce Lee’s film story on Sega Genesis, Super Nintendo and Atari Jaguar. On Game Gear and '
       'Sega Master System, jump and fight through scrolling areas, clearing three sections in each of four locations.'),
    BATMAN_ROBIN: (BATMAN_ROBIN_TITLE, 1994, {
        'SNES': (BATMAN_ROBIN_SNES, 'pick equipment from the Batcave and clear eight stages by defeating bosses',
                 ('This is a single-player game of eight stages', 'by defeating the boss that appears at the end of the stage')),
        'Sega Genesis': (BATMAN_ROBIN_GENESIS, 'foil Mr. Freeze with thrown weapons and a second player as the other hero',
                         ('a Two Player team game', 'Move Batman or Robin right/left.')),
        'Game Gear': (BATMAN_ROBIN_GAME_GEAR, 'rescue Robin from the Joker with Batarangs and heavier weapons',
                      ('and rush to Robin’s rescue', 'Batman is always armed with his Batarang. Heavier weapons')),
        'Sega CD': (BATMAN_ROBIN_CD, 'chase criminals through Gotham with the Batmobile and fly the Batwing in vehicular stages',
                    ('Batmobile', 'Batwing')),
    }, 'Choose Batman’s equipment and defeat stage bosses on Super Nintendo. Fight Mr. Freeze’s scheme as Batman and '
       'Robin on Sega Genesis, chase villains with the Batmobile and Batwing on Sega CD, and rescue Robin on Game Gear.'),
    POWER_RANGERS_MOVIE: (POWER_RANGERS_TITLE, 1995, {
        'SNES': (POWER_RANGERS_SNES, 'collect lightning bolts for morphing power and brawl through the film’s stages',
                 ('Power Meter is full and flashing', 'they will drop lightning', 'enter the game at any time')),
        'Sega Genesis': (POWER_RANGERS_GENESIS, 'join a coordinated two-Ranger campaign and fight with each Zord’s own attacks',
                         ('A second player can join a game in progress by', 'ZORD MOVES')),
        'Game Boy': (POWER_RANGERS_GAME_BOY, 'choose the order of the first five solo stages and unlock the sixth by defeating bosses',
                     ('You can select any of the first 5 stages', 'If you defeat this monster, you can advance to the next stage')),
        'Game Gear': (POWER_RANGERS_GAME_GEAR, 'win Ranger and Megazord bouts and challenge a friend via the Gear-to-Gear cable',
                      ('Each stage consists of two levels', 'Take on a friend to find out who is the best fighter.')),
    }, 'Build morphing power in Super Nintendo’s brawls. Fight through the Sega Genesis campaign with Ranger and Zord '
       'moves, select stages on Game Boy, or win individual Ranger and Megazord bouts on Game Gear.'),
    PINOCCHIO: ('Pinocchio', 1996, {
        'SNES': (PINOCCHIO_SNES, 'earn three badges for the Blue Fairy and copy the puppets in the marionette show',
                 ('Earn the Red Badge', 'Copy the other puppets moves exactly')),
        'Sega Genesis': (PINOCCHIO_GENESIS, 'help Pinocchio earn his badges and copy the puppets onstage',
                         ('MARIONETTE SHOW', 'the other puppets moves')),
        'Game Boy': (PINOCCHIO_GAME_BOY, 'fend off pests with Jiminy’s umbrella before escaping across balloons and a roller coaster',
                     ('B = SWING UMBRELLA', 'LEVEL THREE:', 'jump from string to string')),
    }, 'Guide Pinocchio and Jiminy through the story and earn the Blue Fairy’s badges. Copy the puppets’ dance on '
       'Super Nintendo and Sega Genesis. On Game Boy, head to Pleasure Island after Jiminy’s umbrella fight.'),
    CYBERTIGER: ('CyberTiger', 1999, {
        'PlayStation': (CYBERTIGER_PS, 'advance from the Junior Tour to the Amateur and Pro Tours over multiple tournaments',
                        ('you start off on the Junior Tour as a young golfer', 'events and you may qualify for the Pro Tour')),
        'Nintendo 64': (CYBERTIGER_N64, 'win rounds with the fewest strokes and earn power-up balls',
                        ('one to four players', 'Power-Up Balls')),
        'Game Boy Color': (CYBERTIGER_GBC, 'collect fairway power-ups over three courses or race a linked opponent to the hole',
                           ('three 18-hole courses', 'link cable play', 'racing for the hole')),
    }, 'Climb the golf career and unlock courses on PlayStation. Earn power-up balls and compete in stroke play on '
       'Nintendo 64. On Game Boy Color, collect fairway power-ups or race a friend to the hole over a link cable.'),
    BEAST_WARS: (BEAST_WARS_TITLE, 1999, {
        'Nintendo 64': (BEAST_WARS_N64, 'defeat successive opponents with transformations or fight through opposing teams',
                        ('Defeat all of the opponents', 'Energon Resistance Gauge')),
        'PlayStation': (BEAST_WARS_PS, 'lead a faction through planetary sectors towards the enemy base by winning battles',
                        ('various sectors of the planet', 'advancing toward the enemy', 'enemy that must be defeated in order to')),
    }, 'Defeat successive opponents on Nintendo 64 and manage the energon gauge while switching forms. '
       'On PlayStation, choose a faction and fight through planetary sectors to reach the opposing base.'),
    FOREMAN: (FOREMAN_TITLE, 1992, {
        'Game Gear': (FOREMAN_GG, 'box forward through the contender series and use post-bout power improvements',
                      ('STRATEGY: POWER METERS', 'After each BOUT, the POWER UPS SCREEN will appear.')),
        'Sega Master System': (FOREMAN_SMS, 'defeat four opponents and allocate earned points to boxing attributes',
                               ('You will fight against four opponents', 'to earn more to add to his stats')),
        'Game Boy': (FOREMAN_GB, 'win three championship belts through successive matches and use earned super punches',
                     ('winning all three Championship belts', 'Superpunches')),
        'SNES': (FOREMAN_SNES, 'win three championship belts through ranked matches and use passwords between sessions',
                 ('winning all three Championship belts', 'Passwords are obtained')),
        'NES': (FOREMAN_NES, 'beat ranked contenders to win three championship belts, retaining progress with passwords',
                ('winning all three Championship belts', 'Passwords are obtained')),
        'Sega Genesis': (FOREMAN_GENESIS, 'win four championship belts through a sequence of short bouts and continue via passwords',
                         ('winning all four Championship', 'PASSWORD screen')),
    }, 'Win three championship belts on NES, SNES and Game Boy and four belts on Genesis. On Game Gear and Sega Master System, '
       'defeat successive contenders and spend the points you earn to build up boxing attributes.'),
    ROCKY_BULLWINKLE: (ROCKY_BULLWINKLE_TITLE, 1992, {
        'Game Boy': (ROCKY_BULLWINKLE_GB, 'recover stolen museum treasures in stages that alternate rescuing Rocky and Bullwinkle',
                     ('rescue the stolen treasures', 'same for Bullwinkle. Only this time - on the Moon!')),
        'NES': (ROCKY_BULLWINKLE_NES, 'reach Abominable Mansion to claim Bullwinkle’s inheritance, switching heroes and collecting bombs and keys',
                ('Your mission is to get from Frostbite Falls', 'Switch between Rocky and Bullwinkle when')),
        'SNES': (ROCKY_BULLWINKLE_SNES, 'recover stolen museum treasures, throwing acorns or mooseberries according to the character',
                 ('Rocky & Bullwinkle Museum', 'Makes Rocky throw acorns.', 'Makes Bullwinkle throw Mooseberries.')),
        'Sega Genesis': (ROCKY_BULLWINKLE_GENESIS, 'recover stolen museum treasures using character-specific attacks and vehicle sections',
                         ('bring back the loot', 'Makes Bullwinkle throw collected mooseberries.')),
    }, 'On NES, get Bullwinkle’s inheritance by switching between Rocky and Bullwinkle and collecting bombs and keys. '
       'Recover stolen museum treasures on SNES and Genesis using acorns and mooseberries. On Game Boy, follow a separate '
       'rescue campaign where the two heroes take turns rescuing each other.'),
    ASTERIX: ('Asterix', 1993, {
        'NES': (ASTERIX_NES, 'rescue Obelix by traversing Roman lands, recovering wings and collecting stars before time runs out',
                ('Pour retrouver Obélix il vous faudra traverser la Gaule', 'Chaque aile correspond')),
        'Game Boy': (ASTERIX_GB, 'rescue Obelix, earn new lives by collecting stars and race the timer',
                     ('Pour retrouver Obélix il vous faudra traverser la Gaule', 'Lorsque vous en avez collecté 50')),
        'SNES': (ASTERIX_SNES, 'rescue Obelix in a separate campaign with conditional flight and drivable waggon sequences',
                 ('To find Obelix, you will have to travel throughout', 'To drive the waggon')),
    }, 'Rescue Obelix by fighting through Gaul and Roman lands on NES and Game Boy, collecting stars for extra lives. '
       'On SNES, rescue Obelix in its own stages, driving waggons and using flight potions to traverse gaps.'),
    GOAL: ('Goal!', 1988, {
        'NES': (GOAL_NES, 'win the World Cup solo or with a friend, or dribble past defenders in the shoot competition',
                ('THE WORLD CUP (1 or 2 players)', 'You get five tries to dribble the ball past')),
        'Game Boy': (GOAL_GAME_BOY, 'win the round-robin Super Cup alone or compete in two-player Match Play',
                     ('Super Cup (1-player in round-robin', 'Penalty Kick Shootout', '4 defensive formations')),
    }, 'Lead a national team through the World Cup on NES, playing alone or with a teammate. On Game Boy, contest the Super Cup '
       'round-robin tournament or play a two-player exhibition match.'),
}


def source_scope(identity, platform):
    if identity == ARMY and platform == 'Xbox 360':
        return 'supplemental-official-product', ARMY_HOME
    if identity == ARMY and platform == 'PSP':
        return 'supplemental-published-review', [platform]
    if identity == WWF and platform in WWF_PORTABLE:
        return 'supplemental-official-manual', WWF_PORTABLE
    if identity == MADAGASCAR:
        return ('supplemental-official-product', MADAGASCAR_HOME) if platform in MADAGASCAR_HOME else ('supplemental-published-review', [platform])
    if identity == JACKASS:
        return 'supplemental-published-review', [platform]
    if identity == TERMINATOR:
        return ('supplemental-official-manual', TERMINATOR_HOME) if platform in TERMINATOR_HOME else ('supplemental-published-review', [platform])
    if identity == ARAGORN:
        return (('supplemental-official-product', ARAGORN_HOME) if platform in ARAGORN_HOME
                else ('supplemental-published-review', ARAGORN_OVERHEAD))
    if identity == DRAGON and platform in {'Sega Genesis', 'Sega Master System'}:
        return 'supplemental-published-review', [platform]
    if identity == BATMAN_ROBIN and platform == 'Sega CD':
        return 'supplemental-published-review', [platform]
    if identity == CYBERTIGER and platform == 'Game Boy Color':
        return 'supplemental-published-review', [platform]
    if identity == FOREMAN and platform == 'Sega Master System':
        return 'supplemental-published-review', [platform]
    if identity == GOAL and platform == 'Game Boy':
        return 'supplemental-official-product', [platform]
    return 'supplemental-official-manual', [platform]


def scoped_objective(identity, value):
    if identity == ARMY:
        return ('shanghai' in value and ('playstation 3' in value or 'ps3' in value) and 'xbox 360' in value
                and 'psp' in value and any(shot in value for shot in ('top-down', 'top down', 'overhead'))
                and any(tactic in value for tactic in ('cover', 'aggro', 'flank')))
    if identity == SPIDER_MAN:
        return ('genesis' in value and ('snes' in value or 'super nintendo' in value or 'super nes' in value)
                and ('kingpin' in value or 'villain' in value) and ('ravencroft' in value or 'reactor' in value)
                and ('key' in value or 'card' in value))
    if identity == MADAGASCAR:
        return ('nintendo ds' in value and ('playstation 3' in value or 'ps3' in value) and 'wii' in value and 'xbox 360' in value
                and ('race' in value or 'racing' in value) and 'split-screen' in value
                and any(term in value for term in ('wireless', 'game card', 'copies', 'systems')))
    if identity == JACKASS:
        return (('playstation 2' in value or 'ps2' in value) and 'psp' in value and ('nintendo ds' in value or 'on ds' in value)
                and 'episode' in value and any(term in value for term in ('respect', 'reputation', 'environment', 'free-roam')))
    if identity == TERMINATOR:
        return (('playstation 2' in value or 'ps2' in value) and 'xbox' in value and ('game boy advance' in value or 'gba' in value)
                and ('first-person' in value or 'first person' in value) and ('isometric' in value or 'overhead' in value)
                and any(term in value for term in ('connor', 'mission', 'scan')))
    if identity == ARAGORN:
        return ('wii' in value and ('playstation 3' in value or 'ps3' in value) and 'gandalf' in value
                and 'nintendo ds' in value and ('playstation 2' in value or 'ps2' in value) and 'psp' in value
                and any(term in value for term in ('overhead', 'top-down', 'top down', 'isometric'))
                and any(term in value for term in ('quest', 'battle', 'ability', 'abilities')))
    if identity == DRAGON:
        return (all(term in value for term in ('genesis', 'jaguar', 'game gear', 'master system'))
                and any(term in value for term in ('snes', 'super nintendo', 'super nes'))
                and any(term in value for term in ('scrolling', 'platform', 'sections'))
                and any(term in value for term in ('bout', 'fight', 'combat')))
    if identity == BATMAN_ROBIN:
        return (all(term in value for term in ('genesis', 'sega cd', 'game gear', 'robin', 'batmobile', 'batwing'))
                and any(term in value for term in ('snes', 'super nintendo', 'super nes'))
                and any(term in value for term in ('gadget', 'equipment', 'boss')))
    if identity == POWER_RANGERS_MOVIE:
        return (all(term in value for term in ('genesis', 'game boy', 'game gear', 'zord', 'morph'))
                and any(term in value for term in ('snes', 'super nintendo', 'super nes'))
                and any(term in value for term in ('stage', 'duel', 'bout', 'one-on-one')))
    if identity == PINOCCHIO:
        return (all(term in value for term in ('genesis', 'game boy', 'jiminy'))
                and any(term in value for term in ('snes', 'super nintendo', 'super nes'))
                and any(term in value for term in ('puppet', 'marionette', 'dance'))
                and any(term in value for term in ('umbrella', 'balloon', 'pleasure island')))
    if identity == CYBERTIGER:
        return (all(term in value for term in ('playstation', 'game boy color'))
                and ('career' in value or all(term in value for term in ('amateur', 'pro tour', 'tournament')))
                and any(term in value for term in ('nintendo 64', 'n64'))
                and any(term in value for term in ('power-up', 'power up', 'powerup'))
                and any(term in value for term in ('link cable', 'linked', 'rapid fire')))
    if identity == BEAST_WARS:
        return ('playstation' in value and any(term in value for term in ('nintendo 64', 'n64'))
                and any(term in value for term in ('sector', 'base', 'campaign', 'map'))
                and any(term in value for term in ('faction', 'maximal', 'predacon'))
                and any(term in value for term in ('energon', 'team battle', 'arcade', 'successive')))
    if identity == FOREMAN:
        return (all(term in value for term in ('genesis', 'game boy', 'game gear', 'master system'))
                and any(term in value for term in ('snes', 'super nintendo', 'super nes')) and re.search(r'\bnes\b', value)
                and any(term in value for term in ('four', 'quadruple')) and 'three' in value and 'belt' in value
                and any(term in value for term in ('stats', 'points', 'attribute', 'power-ups')))
    if identity == ROCKY_BULLWINKLE:
        return (all(term in value for term in ('game boy', 'genesis', 'museum', 'rescu'))
                and any(term in value for term in ('inheritance', 'abominable mansion'))
                and re.search(r'\bnes\b', value) and any(term in value for term in ('snes', 'super nintendo', 'super nes'))
                and any(term in value for term in ('acorn', 'mooseberr')))
    if identity == ASTERIX:
        return ('game boy' in value and any(name in value for name in ('obelix', 'obélix')) and re.search(r'\bnes\b', value)
                and any(term in value for term in ('snes', 'super nintendo', 'super nes'))
                and ('stars' in value or 'wings' in value)
                and any(term in value for term in ('wagon', 'waggon', 'flight')))
    if identity == GOAL:
        return ('game boy' in value and re.search(r'\bnes\b', value) and 'world cup' in value
                and 'super cup' in value and any(term in value for term in ('exhibition', 'match play', 'round-robin', 'penalty')))
    return (identity == WWF and ('nintendo 64' in value or 'n64' in value)
            and 'game boy color' in value and 'game boy' in value.replace('game boy color', '')
            and any(term in value for term in ('gauntlet', 'championship', 'grapple')))
