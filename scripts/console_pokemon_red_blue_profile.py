"""Verify the paired western Game Boy releases and their 3DS reissue."""
from datetime import date

from console_reclassified_profiles import ARCHIVE, archived_text, sha


GAME_ID = 'wikidata-Q637137'
TITLE = 'Pokémon Red and Blue'
PUBLISHED_TITLE = 'Pokémon Red and Pokémon Blue'
ORIGINAL_PLATFORMS = ['Game Boy']
PLATFORMS = [*ORIGINAL_PLATFORMS, 'Nintendo 3DS family']
SOURCES = {
    'pairedProduct': 'https://press.pokemon.com/en/products/Pokemon-Blue',
    'red': 'https://www.nintendo.com/en-gb/Games/Game-Boy/Pokemon-Red-Version-266109.html',
    'blue': 'https://www.nintendo.com/en-gb/Games/Game-Boy/Pokemon-Blue-Version-266054.html',
    'redCartridge': 'https://gbhwdb.gekkio.fi/cartridges/DMG-APAE-0/',
    'blueCartridge': 'https://gbhwdb.gekkio.fi/cartridges/DMG-APEE-0/',
    'laterRemakes': ('https://en-americas-support.nintendo.com/app/answers/detail/a_id/71365/~/'
                     'pok%C3%A9mon-firered-version%2Fpok%C3%A9mon-leafgreen-version-faq'),
}
PLAY_SOURCES = {SOURCES[version]: 'supplemental-official-product' for version in ('red', 'blue')}
COVER_URL = ('https://www.nintendo.com/eu/media/images/10_share_images/games_15/game_boy_4/'
             'H2x1_GB_PokemonBlue_enGB_image1280w.jpg')
RIGHTS = '©1995–2016 Nintendo Co., Ltd. / Creatures Inc. / GAME FREAK inc.'
ARTWORK = {'sourceUrl': SOURCES['blue'], 'fileUrl': COVER_URL, 'rights': RIGHTS}
HARDWARE = 'System: Game Boy, Nintendo 3DS Release date: 05/10/1999'
THREE_DS = 'Virtual Console (Nintendo 3DS)\nSystem\nNintendo 3DS (European version)\nRelease date\n27/02/2016'
NINTENDO_PAIR = 'Pokémon Red Version and Pokémon Blue Version introduce legions of gamers to the world of Kanto'
CARTRIDGES = {version: f'Pokemon - {version.title()} Version (USA, Europe) (SGB Enhanced)' for version in ('red', 'blue')}


def publisher_title(canonical, observed, url, text):
    if canonical != TITLE or url not in PLAY_SOURCES:
        return False
    version = 'Red' if url == SOURCES['red'] else 'Blue'
    return (observed == f'Pokémon {version} Version' and f'{observed}\n{HARDWARE}' in text
            and NINTENDO_PAIR in text and THREE_DS in text)


def source_documents(game, applied, root, kind):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 1998
            or game.get('externalIds', {}).get('wikidata') != 'Q637137' or game.get('platforms') != PLATFORMS
            or (game.get('consoleMetadataReview') or {}).get('originalFields', {}).get('platforms') != ORIGINAL_PLATFORMS
            or not applied or applied.get('value') != PLATFORMS):
        raise ValueError('Paired Pokémon identity or audited platform list changed')
    receipt, = (item for item in applied['evidence'] if item.get('kind') == kind)
    artifacts = receipt['artifacts']
    if (receipt.get('productId') != GAME_ID or receipt.get('metadataOnly') is not True
            or receipt.get('sourceUrl') != SOURCES['pairedProduct'] or receipt.get('platforms') != PLATFORMS
            or receipt.get('sourceDescriptionSha256') != sha(game.get('description') or '')
            or set(artifacts) != set(SOURCES) or any(item.get('format') != 'html' for item in artifacts.values())):
        raise ValueError('Unrecognized paired Pokémon issuer receipt')
    texts = {role: archived_text(artifacts[role], url, root) for role, url in SOURCES.items()}
    cover = receipt['coverArtwork']
    relative = ARCHIVE / (sha(COVER_URL)[:24] + '-' + cover['rawSha256'][:12] + '.jpg')
    path = (root / relative).resolve()
    blue = (root / artifacts['blue']['path']).read_bytes()
    if (game.get('cover') != COVER_URL or game.get('artworkSource') != ARTWORK or cover['url'] != COVER_URL
            or cover['path'] != relative.as_posix() or not path.is_relative_to((root / ARCHIVE).resolve())
            or COVER_URL.encode() not in blue or RIGHTS not in texts['blue']):
        raise ValueError('Nintendo’s published Blue Version artwork is unlinked')
    raw = path.read_bytes()
    if not raw.startswith(b'\xff\xd8\xff') or sha(raw) != cover['rawSha256']:
        raise ValueError('Nintendo Blue Version image bytes changed')
    return receipt, texts


def metadata(receipt, texts, cutoff, kind, record_digest):
    publisher_fields = ('Title' + PUBLISHED_TITLE, 'Available platformsGame Boy, Virtual Console',
                        'Release date\nSeptember 28, 1998', 'DeveloperGAME FREAK inc.')
    player_count = 'Multiplayer mode\nSimultaneous\nPlayers\n1 - 2'
    version_fields = ('Categories\nAdventure, RPG', 'Publisher\nNintendo', player_count)
    if (cutoff < date(2016, 2, 27) or not all(value in texts['pairedProduct'] for value in publisher_fields)
            or not all(publisher_title(TITLE, f'Pokémon {version.title()} Version', SOURCES[version], texts[version])
                       and all(value in texts[version] for value in version_fields)
                       and CARTRIDGES[version] in texts[version + 'Cartridge'] for version in ('red', 'blue'))
            or 'the original Pokémon Blue Version and Pokémon Red Version games' not in texts['laterRemakes']
            or 'Pokémon FireRed Version and Pokémon LeafGreen Version are available as digital software' not in texts['laterRemakes']):
        raise ValueError('Original pair, authorized 3DS distribution, or role evidence changed')

    def fact(role, section, excerpt, basis):
        artifact = receipt['artifacts'][role]
        return {'kind': kind, 'sourceUrl': artifact['url'], 'sourceSha256': artifact['rawSha256'],
                'section': section, 'sectionSha256': artifact['textSha256'], 'excerpt': excerpt,
                'basis': basis, 'sourceLicense': 'Original published source. No reuse license is inferred.'}

    field_proofs = {
        'developer': (['Game Freak'], fact('pairedProduct', 'Developer', 'DeveloperGAME FREAK inc.',
                                          'The Pokémon Company credits Game Freak for the paired 1998 releases.')),
        'publisher': (['Nintendo'], fact('blue', 'Publisher', 'Publisher\nNintendo',
                                         'Nintendo names itself as publisher of each edition.')),
        'franchise': (['Pokémon'], fact('pairedProduct', 'Official paired product', 'Title' + PUBLISHED_TITLE,
                                        'The Pokémon Company identifies the pair in its official franchise product catalog.')),
        'genre': (['RPG'], fact('red', 'Categories', 'Categories\nAdventure, RPG',
                               'Nintendo classifies the paired role-playing adventures as RPGs.')),
    }
    mode = fact('blue', 'Player count', player_count,
                'Nintendo documents a one-player campaign and local two-player battles and trades.')
    identity = {'sourceType': kind, 'wikidata': 'Q637137', 'sourceUrl': SOURCES['pairedProduct'],
                'canonicalTitle': TITLE, 'publishedTitle': PUBLISHED_TITLE,
                'sourceArtifactSha256': receipt['artifacts']['pairedProduct']['rawSha256'],
                'sourceArtifactsSha256': record_digest(receipt['artifacts']),
                'coverArtifactSha256': receipt['coverArtwork']['rawSha256']}
    hardware = {'status': 'archived-primary-product-platforms', 'effectivePlatforms': PLATFORMS,
                'releaseDates': {'Game Boy': '1998-09-28', 'Nintendo 3DS family': '2016-02-27'}, 'holds': [],
                'compatibility': [{'platform': 'Super Game Boy', 'relationship': 'peripheral-enhancement',
                    'evidence': [fact(version + 'Cartridge', 'Cartridge electronics', CARTRIDGES[version],
                                      'Physical cartridge research confirms enhanced Super Game Boy operation.')
                                 for version in ('red', 'blue')]}],
                'evidence': [fact('pairedProduct', 'North American first release', publisher_fields[2],
                                  'The Pokémon Company dates both Game Boy products to September 28, 1998.'),
                             *[fact(version, 'Nintendo 3DS release', THREE_DS, 'Nintendo dates each exact Virtual Console release.')
                               for version in ('red', 'blue')],
                             fact('laterRemakes', 'Release scope', 'the original Pokémon Blue Version and Pokémon Red Version games',
                                  'Nintendo identifies FireRed and LeafGreen as the separate software released on Switch.')],
                'reviewEntrySha256': receipt['reviewEntrySha256']}
    fields = {name: {'values': values, 'status': 'established', 'evidence': [proof]}
              for name, (values, proof) in field_proofs.items()}
    return identity, hardware, fields, [{**mode, 'tag': tag} for tag in ('Singleplayer', 'Multiplayer')]
