"""Verify the original Somari cartridge's title and year without inventing a day."""

from console_reclassified_profiles import archived_text
from console_zelda_original_release import verified_bytes


GAME_ID = 'wikidata-Q887292'
TITLE = 'Somari'
BOX_TITLE = 'Somari the Adventurer'
YEAR = 1994
PLATFORMS = ['NES']
HARDWARE = '[[Family Computer]]'
TITLE_METHOD = 'literal-title-presentation:somari-original-cartridge'
KIND = 'archived-somari-original-year'
MUSEUM = 'https://www.computinghistory.org.uk/det/64063/Somari-the-Adventurer/'
LABEL = 'https://www.computinghistory.org.uk/userdata/images/large/53/68/product-125368.jpg'
LABEL_SHA = 'f07254b415a0c670983c5f305aee1caf721ccb43bd87959e8dc51dcb7c66df08'
BROADCAST = 'https://www.novaya-realnost.ru/2x2/11'
BROADCAST_VIDEO = 'https://www.youtube.com/embed/yqp5A8nx2ao'
MUSEUM_ENTRY = ('Platform :\nNintendo Famicom\nFormat :\nCartridge\nPublisher :\nGe De Industry Co\n'
                'Authors :\nHummer Team\nDate :\n1994')
BROADCAST_ENTRY = 'Канал: 2x2, Выпуск: 11, Дата выхода: 26 ноября 1994'
BROADCAST_GAMES = 'Dendy:\nЭмулятор\n1. Indiana Jones and the Temple of Doom\n2. Somari'
ALIAS = "'''''Somari the Adventurer''''' (commonly known as simply '''''Somari'''''"
REVIEW = 'https://bonusstagemagazine.wordpress.com/2020/09/14/made-in-china-somari-juegos-piratas-de-mario-parte-1/'
REVIEW_HARDWARE = 'a las consolas piratas basadas en la Famicom de Nintendo'


def review_hardware(quote, platform, title, url):
    return (quote, platform, title, url) == (REVIEW_HARDWARE, 'NES', TITLE, REVIEW)


def exact_game(game, wiki, box, digest):
    raw = wiki.get('revisionWikitext', '')
    return (game.get('id') == GAME_ID and game.get('externalIds', {}).get('wikidata') == 'Q887292'
            and game.get('name') == wiki.get('title') == TITLE and game.get('year') == YEAR
            and game.get('platforms') == PLATFORMS and wiki.get('wikidataId') == 'Q887292'
            and wiki.get('pageId') == 8572878 and digest(raw) == wiki.get('revisionWikitextSha256')
            and box.get('title') == BOX_TITLE and box.get('platforms') == HARDWARE
            and not (box.get('released') or box.get('release')) and box.get('developer') == '[[Hummer Team]]'
            and raw.split('\n==', 1)[0].count(ALIAS) == 1)


def article_claim(game, wiki, box, digest):
    if not exact_game(game, wiki, box, digest) or game.get('releaseDate') is not None:
        return None
    return {'originalTitle': BOX_TITLE, 'shortTitle': TITLE, 'ownOpeningAliasSha256': digest(ALIAS),
            'selectedHardwareFieldSha256': digest(HARDWARE), 'selectedReleaseFieldSha256': digest(''),
            'initialReleaseYear': YEAR, 'precision': 'year'}


def catalog_claim(artifacts, root, cutoff):
    if (set(artifacts) != {'museum', 'cartridge', 'broadcast'} or cutoff.year <= YEAR
            or any(artifacts[role].get('format') != 'html' for role in ('museum', 'broadcast'))):
        return None
    cartridge = artifacts['cartridge']
    if (cartridge.get('rawSha256') != LABEL_SHA or cartridge.get('visibleTitle') != BOX_TITLE.upper()
            or not verified_bytes(cartridge, LABEL, '.jpg', root).startswith(b'\xff\xd8\xff')):
        return None
    museum = archived_text(artifacts['museum'], MUSEUM, root)
    broadcast = archived_text(artifacts['broadcast'], BROADCAST, root)
    if (MUSEUM_ENTRY not in museum or 'This exhibit has a reference ID of CH64063.' not in museum
            or BOX_TITLE not in museum or LABEL.removeprefix('https://www.computinghistory.org.uk').encode()
            not in (root / artifacts['museum']['path']).read_bytes()
            or BROADCAST_ENTRY not in broadcast or BROADCAST_GAMES not in broadcast
            or BROADCAST_VIDEO.encode() not in (root / artifacts['broadcast']['path']).read_bytes()):
        return None
    return {'name': BOX_TITLE, 'shortName': TITLE, 'platform': 'Nintendo Famicom', 'year': YEAR,
            'precision': 'year', 'publisher': 'Ge De Industry Co.', 'developer': 'Hummer Team',
            'museumReference': 'CH64063', 'cartridgeSha256': LABEL_SHA,
            'museumQuote': MUSEUM_ENTRY, 'periodBroadcastQuote': BROADCAST_ENTRY + '\n' + BROADCAST_GAMES}
