"""Replay the Game Boy Color cartridge’s printed retail description."""

from console_reclassified_profiles import ARCHIVE, sha


GAME_ID = 'wikidata-Q3133955'
TITLE = 'Hercules: The Legendary Journeys'
CATALOG = 'https://gamesdb.launchbox-app.com/games/details/21362-hercules-the-legendary-journeys'
PACKAGE = 'https://images.launchbox-app.com//8e34cf7b-2f44-4dc6-9e05-8f9fbdf8af3d.jpg'
PACKAGE_SHA256 = '0a7a41156996cc6564abe43281c2f8a40c2502ea08e1b4ac5948ea5a2088a29e'
PRODUCT_CODE = 'CGB-P-BHCP (EUR)'
PLAY_QUOTE = 'You are Hercules, son of Zeus, and you must prove you are a true God to mortal eyes.'


def package_identity():
    path = ARCHIVE / (sha(PACKAGE)[:24] + '-' + PACKAGE_SHA256[:12] + '.jpg')
    return {'url': PACKAGE, 'path': path.as_posix(), 'rawSha256': PACKAGE_SHA256, 'productCode': PRODUCT_CODE,
            'scope': 'original-titus-european-box-back'}


def package_reproduces(record, raw, extracted, root):
    package = package_identity()
    try:
        identity = record['identity']
        artifact = (root / package['path']).resolve()
        if (record['id'] != GAME_ID or record['sourceUrl'] != CATALOG or record['kind'] != 'official-product'
                or identity['canonicalTitle'] != TITLE or identity['platforms'] != ['Game Boy Color']
                or identity.get('originalRetailPackage') != package
                or not artifact.is_relative_to((root / ARCHIVE).resolve())
                or PACKAGE.rsplit('/', 1)[-1].encode() not in raw
                or b'Hercules: The Legendary Journeys - Box - Back (Europe)' not in raw
                or 'Platform Nintendo Game Boy Color' not in extracted['text']
                or PLAY_QUOTE not in extracted['text']):
            return False
        image = artifact.read_bytes()
        return image.startswith(b'\xff\xd8\xff') and sha(image) == PACKAGE_SHA256
    except (KeyError, OSError, TypeError, ValueError):
        return False
