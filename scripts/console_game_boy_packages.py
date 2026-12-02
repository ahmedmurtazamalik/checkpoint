"""Replay inspected artwork and printed gameplay from original Game Boy products."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path


METHOD = 'reviewed-original-game-boy-package-v1'
ARCHIVE = Path('.cache/console-expansion-3/supplemental/raw')
DOMAIN = 'https://www.game-boy-database.com/'
MR_NUTZ = 'wikidata-Q2757541'
MR_NUTZ_ADVANCE_BOX = 'https://images.launchbox-app.com/28a9148c-fc29-4563-9440-1552524f4c38.jpg'
MR_NUTZ_ADVANCE_CART = 'https://images.launchbox-app.com/a3849f19-1991-4111-a89f-587eabb41b95.png'
MR_NUTZ_ADVANCE_INDEX = 'https://gamesdb.launchbox-app.com/games/images/24696-mr-nutz'
MR_NUTZ_ADVANCE_BOX_SHA = '1fef20289201eb78c50fa2ead1de2bd5c5968a4d7e733b30be2af78e93743f0b'
MR_NUTZ_ADVANCE_CART_SHA = 'eed7f39ed45d34eb7c18d5f0a748298aaa0b3c2228c27cc130b726742bbc3180'
MR_NUTZ_ADVANCE_HARDWARE = 'GAME BOY ADVANCE GAME PAK (AGB-002)\nAGB-AZRP-EUR'


@dataclass(frozen=True)
class Product:
    title: str
    year: int
    scan: str
    index: str
    index_label: str
    cartridge_code: str
    back_hash: str
    cartridge_hash: str
    text: str

    @property
    def url(self):
        return DOMAIN + f'back/{self.scan}.jpg'

    @property
    def hardware(self):
        return f'Nintendo GAME BOY\n{self.cartridge_code}'


PRODUCTS = {
    'wikidata-Q2705249': Product(
        "The Addams Family: Pugsley's Scavenger Hunt", 1992, '38', 'game-A8-38-NOE.html',
        "Addams Family Pugsley's Scavenger Hunt (the) NOE", 'DMG-A8-NOE',
        'fbd9b3f1c935b90357ec6f80812b5d11792c4a3f9abd3751959e6a4dd6c6f456',
        '2c0be7f8004c554210a96fc652a823b8ab1dc974f3de2a718aa8b15f6babfdce',
        'Only loveable little Pugsley can rescue them by hunting for delightfully strange items '
        'located in secret spots within their weird mansion.'),
    'wikidata-Q2827341': Product(
        'Aguri Suzuki F-1 Super Driving', 1992, '3085', 'game-FQJ-3085-JPN.html',
        'Aguri Suzuki F-1 Super Driving JPN', 'DMG-FQJ',
        '627a35d3c44c205d4a1e804e5267358051c4481acf17104c74c6c18ca8187b46',
        'fe0b2d3bfc295db216431aeb96748da9ae2d7a807f38b8c1605ee79da5d4e2c5',
        '迫力のF-1戦とカート戦が楽しめる\nレースアクション＆シミュレーション！'),
    'wikidata-Q2749049': Product(
        'Goal!', 1988, '4648', 'game-JV-4648-USA.html', 'Goal! USA', 'DMG-JV-USA',
        'b54fdb7353c19ceb7467cc41897073a3de913c6f63c954b834bfc9d509b31c7a',
        'd76c45c176f817b015d0aab1347cb286f8b2b5dff2a480c1600cce26b5003d82',
        'Match Play (1-or-2- player), Super Cup (1-player in round-robin\n'
        'tournament), and Penalty Kick Shootout\nchoose from 4 defensive\nformations'),
    MR_NUTZ: Product(
        'Mr. Nutz', 1993, '3915', 'game-AN8P-3915-NOE.html', 'Mr Nutz NOE', 'DMG-AN8P-NOE',
        '230c1b51c5bb867fda6413a257af361a0d2ea7acb4d5dffa0d1cd42f51eca748',
        'f27470a5c880d8ef8c8c16b2ffe87e0bd772b9cc194370f0c4e6abf02539f6b4',
        'Er hat die Absicht, hier auf der\nErde ein neues eisiges Königreich zu schaffen und zu\nregieren.'),
}


def digest(raw):
    return sha256(raw.encode('utf-8') if isinstance(raw, str) else raw).hexdigest()


def artifact_path(url, raw_hash, extension):
    return ARCHIVE / f'{digest(url)[:24]}-{raw_hash[:12]}.{extension}'


def package_hardware(quote, platform, title, url):
    if url == MR_NUTZ_ADVANCE_BOX:
        return (quote, platform, title) == (MR_NUTZ_ADVANCE_HARDWARE, 'Game Boy Advance', 'Mr. Nutz')
    return platform == 'Game Boy' and any(
        (quote, title, url) == (product.hardware, product.title, product.url) for product in PRODUCTS.values())


def archive_bytes(root, url, raw_hash, extension):
    path = (root / artifact_path(url, raw_hash, extension)).resolve()
    if not path.is_relative_to((root / ARCHIVE).resolve()):
        raise ValueError('Original Game Boy package pointer escapes the frozen source cache')
    raw = path.read_bytes()
    if digest(raw) != raw_hash:
        raise ValueError('Original Game Boy package provenance bytes changed')
    return raw


def extract(raw, game, record, root):
    if record.get('sourceUrl') == MR_NUTZ_ADVANCE_BOX:
        return extract_mr_nutz_advance(raw, game, record, root)
    product = PRODUCTS.get(game['id'])
    identity = record['identity']
    if (not product or game['name'] != product.title or game['year'] != product.year
            or record['kind'] != 'official-product' or record['origin'] != 'manual-source-review'
            or record['scope'] != 'objective-only' or record['artifactKind'] != 'original-retail-package-jpeg'
            or record['extractionToolVersion'] != METHOD or identity['platforms'] != ['Game Boy']
            or record['sourceUrl'] != product.url or record['finalUrl'] != product.url
            or identity['titleQuote'] != product.title or identity['platformQuote'] != product.hardware
            or record['rawFile'] != artifact_path(product.url, product.back_hash, 'jpg').as_posix()
            or digest(raw) != product.back_hash or not raw.startswith(b'\xff\xd8\xff')):
        raise ValueError('The exact inspected Game Boy package and hardware identity are required')
    cartridge_url = DOMAIN + f'cartridges/{product.scan}.jpg'
    cartridge = archive_bytes(root, cartridge_url, product.cartridge_hash, 'jpg')
    index = archive_bytes(root, DOMAIN + product.index, identity['packageIndexSha256'], 'html')
    if (not cartridge.startswith(b'\xff\xd8\xff') or product.cartridge_code.encode() not in index
            or product.index_label.encode() not in index
            or f'src="back/{product.scan}.jpg"'.encode() not in index
            or f'src="cartridges/{product.scan}.jpg"'.encode() not in index):
        raise ValueError('The preserved product index must identify the exact printed box and cartridge')
    text = '\n'.join((product.title, product.hardware, product.text))
    return {'title': product.title, 'headings': [product.title], 'text': text, 'toolVersion': METHOD}


def extract_mr_nutz_advance(raw, game, record, root):
    title = 'Mr. Nutz'
    identity = record['identity']
    if (game['id'] != MR_NUTZ or game['name'] != title or game['year'] != 1993
            or record['kind'] != 'official-product' or record['origin'] != 'manual-source-review'
            or record['scope'] != 'objective-only' or record['artifactKind'] != 'original-retail-package-jpeg'
            or record['extractionToolVersion'] != METHOD or identity['platforms'] != ['Game Boy Advance']
            or record['sourceUrl'] != MR_NUTZ_ADVANCE_BOX or record['finalUrl'] != MR_NUTZ_ADVANCE_BOX
            or identity['titleQuote'] != title or identity['platformQuote'] != MR_NUTZ_ADVANCE_HARDWARE
            or record['rawFile'] != artifact_path(MR_NUTZ_ADVANCE_BOX, MR_NUTZ_ADVANCE_BOX_SHA, 'jpg').as_posix()
            or digest(raw) != MR_NUTZ_ADVANCE_BOX_SHA or not raw.startswith(b'\xff\xd8\xff')):
        raise ValueError('The exact inspected Game Boy Advance packaging is required')
    cartridge = archive_bytes(root, MR_NUTZ_ADVANCE_CART, MR_NUTZ_ADVANCE_CART_SHA, 'png')
    index = archive_bytes(root, MR_NUTZ_ADVANCE_INDEX, identity['packageIndexSha256'], 'html')
    if (not cartridge.startswith(b'\x89PNG\r\n\x1a\n') or b'Nintendo Game Boy Advance' not in index
            or any(url.encode() not in index for url in (MR_NUTZ_ADVANCE_BOX, MR_NUTZ_ADVANCE_CART))):
        raise ValueError('The Game Boy Advance retail scans must match the preserved package index')
    text = '\n'.join((title, MR_NUTZ_ADVANCE_HARDWARE, 'Time to turn up the heat in Nutzville…',
                      'Developed by DREAM ON Studio', 'Published and Distributed by Atari Europe SASU'))
    return {'title': title, 'headings': [title], 'text': text, 'toolVersion': METHOD}
