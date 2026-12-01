"""Resolve Castleween's one-player cartridge and disc evidence by edition."""

from console_game_boy_packages import archive_bytes, artifact_path
from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q2941476'
TITLE = 'Castleween'
KIND = 'archived-castleween-original-player-counts'
DEVICES = ['PlayStation 2', 'GameCube', 'Game Boy Advance']
RAW_MODES = '[[Single-player video game|Single-player]], [[Multiplayer video game|multiplayer]]'
GBA = 'https://gamefaqs.gamespot.com/gba/589576-spirits-and-spells/data'
PACKAGES = {
    'playstation': ('https://images.launchbox-app.com/f8519b6a-8767-499e-94c4-cdc437faa4dc.jpg',
                    '42d327362c9a8dd8618806fe4ced7c7e9c6a1c00de577d62a7bea12b4c16ec04', '1 jugador'),
    'gamecube': ('https://images.launchbox-app.com/b4438504-601f-435b-b577-83e077b5b91c.jpg',
                 '7d4ad4ce175d05aee417a227bf84d16893614add8e9d6e1b2010ff46079b7af4', '1 Player'),
    'gamecubeJapan': ('https://images.launchbox-app.com/0a34755d-a1c8-4bcd-9834-5bd7ccfab58c.jpg',
                      '29fce29073e0642e72492b46e83fc28ba5a2204c0b79e0bbf23a6af2df583f41', '1人用'),
}


def package_claims(root):
    claims = {}
    for role, (url, raw_hash, player_count) in PACKAGES.items():
        image = archive_bytes(root, url, raw_hash, 'jpg')
        if not image.startswith(b'\xff\xd8\xff'):
            raise ValueError('Castleween player counts require the inspected original case artwork')
        claims[role] = {'sourceUrl': url, 'path': artifact_path(url, raw_hash, 'jpg').as_posix(),
                        'rawSha256': raw_hash, 'playerCountQuote': player_count}
    return claims


def replay(game, article, box, maintained, *, root, digest):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 2002 or game['platforms'] != DEVICES
                or article['title'] != TITLE or box['title'] != TITLE or box['modes'] != RAW_MODES
                or maintained['value'] != ['Singleplayer']):
            return None
        proof, = [item for item in maintained['evidence'] if item.get('kind') == KIND]
        if (proof['field'] != 'modes' or proof['metadataOnly'] is not True or not proof['basis']
                or proof['sourceUrl'] != article['sourceUrl'] or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['fieldSha256'] != digest(RAW_MODES)
                or proof['modes'] != ['Singleplayer'] or proof['packages'] != package_claims(root)):
            return None
        handheld = archived_text(proof['portableRelease'], GBA, root)
        title_data = ('## Title Data\n1. Genre: Action Adventure > General\n2. Developer: Magic Pockets\n'
                      '3. ESRB Descriptor(s): No Descriptors\n4. Local Players: 1 Player\n')
        release = handheld.partition(title_data)[2].partition('## Description\n')[0]
        if (handheld.count(title_data) != 1 or '## Release Data\n' not in release
                or 'US DreamCatcher Interactive AGB-AWNE-USA 625904340900' not in release):
            return None
        return proof
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return None
