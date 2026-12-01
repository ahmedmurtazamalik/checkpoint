"""Own-product evidence for Persona 3: Dancing in Moonlight."""
from datetime import date
import re

from console_reclassified_profiles import ARCHIVE, archived_text, sha


GAME_ID = 'wikidata-Q47473998'
TITLE = 'Persona 3: Dancing in Moonlight'
JAPANESE_TITLE = 'ペルソナ3 ダンシング・ムーンナイト'
PLATFORMS = ['PlayStation 4', 'PS Vita']
SOURCES = {
    'englishProduct': 'https://atlus.com/atlus-titles/persona3dancing/',
    'launch': 'https://p-ch.jp/news/938/',
    'japanesePublisher': 'https://www.playstation.com/ja-jp/games/persona-3-dancing-in-moonlight/',
    'americanPublisher': 'https://store.playstation.com/en-us/product/UP2611-CUSA12636_00-PERSONA3DUS00000',
}
PLAY_SOURCES = {SOURCES['englishProduct']: 'supplemental-official-product'}
COVER_URL = 'https://atlus.com/wp-content/uploads/2018/08/p3d_th.jpg'
ARTWORK = {'sourceUrl': SOURCES['englishProduct'], 'fileUrl': COVER_URL,
           'rights': '© ATLUS. © SEGA. All rights reserved.'}
PLATFORM_LINE = '対応機種：PlayStation®4 / PlayStation®Vita'
RELEASE_LINE = 'リリース：2018年5月24日'
MODE_LINE = 'Number of Players\n1 Player'
GENRE_LINE = 'Genre\nMusic/Rhythm'
DEVELOPER_LINE = '【アトラス開発より②】プロデューサー和田和久'
PUBLISHERS = {'japanesePublisher': 'メーカー:（株）アトラス',
              'americanPublisher': 'Publisher:SEGA of America, Inc.'}


def source_documents(game, applied, root, kind):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 2018
            or game.get('externalIds', {}).get('wikidata') != 'Q47473998' or game.get('platforms') != PLATFORMS
            or (game.get('consoleMetadataReview') or {}).get('originalFields', {}).get('platforms') != PLATFORMS
            or not applied or applied.get('value') != PLATFORMS):
        raise ValueError('Moonlight exact original hardware or product mismatch')
    receipt, = (item for item in applied['evidence'] if item.get('kind') == kind and item.get('productId') == GAME_ID)
    artifacts = receipt['artifacts']
    if (receipt.get('metadataOnly') is not True or receipt.get('sourceUrl') != SOURCES['englishProduct']
            or receipt.get('sourceDescriptionSha256') != sha(game.get('description') or '')
            or receipt.get('platforms') != PLATFORMS or set(artifacts) != set(SOURCES)
            or any(item.get('format') != 'html' for item in artifacts.values())):
        raise ValueError('Moonlight exact product artifact set changed')
    texts = {role: archived_text(artifacts[role], url, root) for role, url in SOURCES.items()}
    cover = receipt['coverArtwork']
    relative = ARCHIVE / (sha(COVER_URL)[:24] + '-' + cover['rawSha256'][:12] + '.jpg')
    path = (root / relative).resolve()
    source = (root / artifacts['englishProduct']['path']).read_bytes()
    product_art = (rb'<img\b[^>]*\bsrc=(["\']?)' + re.escape(COVER_URL.encode())
                   + rb'\1\s+alt=["\']' + re.escape((TITLE + ' Image').encode()) + rb'["\']')
    if (game.get('cover') != COVER_URL or game.get('artworkSource') != ARTWORK or cover['url'] != COVER_URL
            or cover['path'] != relative.as_posix() or not path.is_relative_to((root / ARCHIVE).resolve())
            or not re.search(product_art, source, re.I)):
        raise ValueError('Moonlight artwork lacks the exact English publisher association')
    raw = path.read_bytes()
    if not raw.startswith(b'\xff\xd8\xff') or sha(raw) != cover['rawSha256']:
        raise ValueError('Moonlight publisher artwork bytes changed')
    return receipt, texts


def metadata(receipt, texts, cutoff, kind, record_digest):
    requirements = {
        'englishProduct': [TITLE, 'December 4, 2018\nPlatform\nPlayStation®4\nPlaystation®Vita', MODE_LINE, GENRE_LINE],
        'launch': [JAPANESE_TITLE, DEVELOPER_LINE, PLATFORM_LINE, RELEASE_LINE, 'ジャンル：サウンドアクション'],
        'japanesePublisher': [JAPANESE_TITLE.replace('3', '３'), PUBLISHERS['japanesePublisher']],
        'americanPublisher': [TITLE, 'Platform:PS4Release:12/4/2018', PUBLISHERS['americanPublisher'], 'PS VR headset enabled'],
    }
    if cutoff < date(2018, 12, 4) or any(quote not in texts[role] for role, quotes in requirements.items() for quote in quotes):
        raise ValueError('Moonlight released dates, sold platforms or original credits could not be reproduced')

    def fact(role, section, excerpt, basis):
        artifact = receipt['artifacts'][role]
        return {'kind': kind, 'sourceUrl': artifact['url'], 'sourceSha256': artifact['rawSha256'],
                'section': section, 'sectionSha256': artifact['textSha256'], 'excerpt': excerpt,
                'basis': basis, 'sourceLicense': 'Original published source. No reuse license is inferred.'}

    credit_fields = {
        'developer': (['Atlus'], [fact('launch', 'Original development team', DEVELOPER_LINE,
                                      'Atlus identifies its producer and development team at the exact original launch.')]),
        'publisher': (['Atlus', 'Sega of America'], [fact(role, 'Original regional publisher', quote,
                                                        'Sony identifies the publisher of this exact regional commercial product.')
                                                    for role, quote in PUBLISHERS.items()]),
        'franchise': (['Persona'], [fact('englishProduct', 'Original Persona product', TITLE,
                                         'Atlus’s product names the exact Persona 3 rhythm title and its returning SEES cast.')]),
        'genre': (['Music', 'Rhythm'], [fact('englishProduct', 'Genre', GENRE_LINE,
                                         'Atlus classifies the exact full game as a music/rhythm game.')]),
    }
    mode = fact('englishProduct', 'Player count', MODE_LINE, 'Atlus specifies one player across both original releases.')
    identity = {'sourceType': kind, 'wikidata': 'Q47473998', 'sourceUrl': SOURCES['englishProduct'],
                'canonicalTitle': TITLE, 'publishedTitle': TITLE, 'localizedTitle': JAPANESE_TITLE,
                'sourceArtifactSha256': receipt['artifacts']['englishProduct']['rawSha256'],
                'sourceArtifactsSha256': record_digest(receipt['artifacts']),
                'coverArtifactSha256': receipt['coverArtwork']['rawSha256']}
    hardware = {'status': 'archived-primary-product-platforms', 'effectivePlatforms': PLATFORMS,
                'releaseDates': dict.fromkeys(PLATFORMS, '2018-05-24'), 'holds': [],
                'compatibility': [{'platform': 'PlayStation VR', 'relationship': 'peripheral-enhancement',
                    'evidence': [fact('americanPublisher', 'PS4 peripheral content', 'PS VR headset enabled',
                                      'The original PS4 game includes supported headset content.')]}],
                'evidence': [fact('launch', 'Japanese original launch', PLATFORM_LINE + '\nジャンル：サウンドアクション\n' + RELEASE_LINE,
                                  'Atlus dates the Japanese PS4 and Vita releases to May 24, 2018.'),
                             fact('englishProduct', 'English commercial release', 'December 4, 2018\nPlatform\nPlayStation®4\nPlaystation®Vita',
                                  'Atlus records both December 2018 Western products.')],
                'reviewEntrySha256': receipt['reviewEntrySha256']}
    fields = {field: {'values': values, 'status': 'established', 'evidence': proofs}
              for field, (values, proofs) in credit_fields.items()}
    return identity, hardware, fields, [{**mode, 'tag': 'Singleplayer'}]
