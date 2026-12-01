"""Replay exact licensed game inclusions in released Evercade cartridges."""
from datetime import date


GAME_ID = 'wikidata-Q4353810'
TITLE = 'Blaster Master Boy'
PRODUCT_URL = 'https://evercade.co.uk/cartridges/sunsoft-collection-1/'
RETAIL_URL = 'https://songbird-productions.com/product/evercade-sunsoft-collection-1/'
RELEASED = date(2023, 10, 6)
LAYOUT = 'evercade-exact-titled-physical-collection'

ZERO_PRODUCT_URL = 'https://evercade.co.uk/cartridges/sunsoft-collection-2/'
ZERO_RETAIL_URL = 'https://songbird-productions.com/product/evercade-sunsoft-collection-2/'
CLAY_PRODUCT_URL = 'https://www.evercade.co.uk/interplay-collection-1-cartridge/'
CLAY_RETAIL_URL = ('https://www.spelochsant.se/produkt/retroaldretv-spel/evercade/spel/'
                   'evercademultigamecartridge04-interplaycollection1?set_language=sv')
RELEASES = {
    PRODUCT_URL: {
        'id': GAME_ID, 'title': TITLE, 'year': 1991, 'cartridge': 'Sunsoft Collection 1',
        'count': 6, 'genre': 'Action', 'description': 'In Blaster Master Boy for Evercade,',
        'retailer': RETAIL_URL, 'released': RELEASED, 'releaseLine': 'Released October 6, 2023.',
        'support': 'Playable on all Evercade hardware.', 'number': 31,
        'retailDescription': 'The Sunsoft Collection 1 cartridge brings 6 exciting games to the Evercade!',
    },
    ZERO_PRODUCT_URL: {
        'id': 'wikidata-Q1965664', 'title': 'Zero the Kamikaze Squirrel', 'year': 1994,
        'cartridge': 'Sunsoft Collection 2', 'count': 7, 'genre': 'Platformer',
        'description': "Zero the Kamikaze Squirrel sees Aero's greatest rival",
        'retailer': ZERO_RETAIL_URL, 'released': date(2024, 4, 30), 'releaseLine': 'Release date: April 30, 2024',
        'support': 'This cartridge is compatible with all Evercade systems running the latest available firmware.',
        'number': 38, 'retailDescription': 'The Sunsoft Collection #2 cartridge brings 7 exciting new games to the Evercade!',
    },
    CLAY_PRODUCT_URL: {
        'id': 'wikidata-Q2634403', 'title': 'ClayFighter', 'year': 1993, 'retailer': CLAY_RETAIL_URL,
        'format': 'openai-web', 'released': date(2020, 6, 8),
    },
}


def claim(extracted, url, game, observed, retail):
    spec = RELEASES.get(url)
    if not spec or (game.get('id'), game.get('name'), game.get('year')) != (spec['id'], spec['title'], spec['year']):
        raise ValueError('Evercade release proof must match the exact original product')
    if url == CLAY_PRODUCT_URL:
        return interplay_claim(extracted, retail, observed, spec)
    product, title = spec['cartridge'], spec['title']
    launch, support = spec['releaseLine'], spec['support']
    games_heading = f"Including {spec['count']} Games"
    item = f"\n{title}\nGenre: {spec['genre']}\nPlayers: 1\n{spec['description']}"
    text = extracted['text']
    retail_header = f"{support}\nCollectible cartridge number: {spec['number']}\nGames\n"
    retail_game_list = retail.split(retail_header, 1)[-1].split('\nWeight\n', 1)[0].splitlines()
    if (extracted['headings'][:2] != [product, product] or extracted['title'] != 'Cartridges and Games - Evercade'
            or f'Buy Now\n{games_heading}\n' not in text or text.count(item) != 1
            or launch not in retail.splitlines() or support not in retail.splitlines()
            or retail.count(retail_header) != 1 or retail_game_list.count(title) != 1
            or spec['retailDescription'] not in retail or spec['released'] > date.fromisoformat(observed)):
        raise ValueError('Official Evercade roster and actual authorized physical retail release required')
    return {'layout': LAYOUT, 'originalTitle': title, 'platforms': ['Evercade'],
            'releaseDates': {'Evercade': spec['released'].isoformat()}, 'observedAvailableOn': observed,
            'quotes': [product, games_heading, title, launch, support]}


def interplay_claim(extracted, retail, observed, spec):
    product = 'Interplay Collection 1'
    availability = 'Buy Now\nAvailable Now!\n' + product
    item = '\nClay Fighter\nGenre: Fighting\nPlayers: 1-2\nVisual Concepts have constantly pushed the bar'
    retail_item = '\nClay Fighter\nGenre: Fighting\nPlayers: 2\nVisual Concepts have constantly pushed the bar'
    regional = 'Release:\n2020-06-08\nVårt artikelnummer:\n40928'
    license_title = 'Evercade Multi Game Cartridge 04 - ' + product
    if (extracted['title'] != product + ' - Evercade'
            or extracted['headings'][:3] != [product, 'Interplay 1', product]
            or availability not in extracted['text'] or extracted['text'].count(item) != 1
            or license_title not in retail or regional not in retail or retail.count(retail_item) != 1
            or spec['released'] > date.fromisoformat(observed)):
        raise ValueError('Released Interplay Collection 1 and its exact original Clay Fighter entry are required')
    return {'layout': LAYOUT, 'originalTitle': spec['title'], 'platforms': ['Evercade'],
            'releaseDates': {'Evercade': spec['released'].isoformat()}, 'observedAvailableOn': observed,
            'quotes': [availability, item.strip(), license_title, regional]}


def replay(extracted, url, game, observed, record, root):
    from console_reclassified_profiles import archived_text
    retail = record['retailAvailability']
    spec = RELEASES.get(url)
    if not spec or retail['format'] != spec.get('format', 'html') or retail['acquiredAt'][:10] != observed:
        raise ValueError('Exact physical cartridge retail observation required')
    return claim(extracted, url, game, observed, archived_text(retail, spec['retailer'], root))
