"""Reproduce the first Robopon Game Boy cartridge family from primary artifacts."""

from datetime import date

from console_reclassified_profiles import archived_text, sha
from console_zelda_original_release import verified_bytes


GAME_ID = 'wikidata-Q7353296'
TITLE = 'Robopon Sun, Star, and Moon Versions'
JAPANESE = 'ロボットポンコッツ'
PLATFORMS = ['Game Boy', 'Game Boy Color']
ORIGINAL_PLATFORMS = ['Game Boy Color']
RED = 'https://red-entertainment.co.jp/gallery/cat02/663.html'
ATLUS_RELEASE = 'https://web.archive.org/web/20080506035539id_/http://www.rpgamer.com/news/Q4-2000/121000a.html'
ATLUS_MANUAL = 'https://cgru.net/archive/robopon/Robopon%20Sun%20Version%20Game%20Boy%20Color%20Instruction%20Booklet.pdf'
PACKED_FAMILY = 'ゲームボーイ用ソフト「ロボットポンコッツ」 サン・スター・ムーン・ボンボンバージョンの4種類から始まり'
PLAY_SOURCES = {RED: 'supplemental-official-product'}
SOURCES = {'creative': (RED, 'html'),
           'publisher': ('https://red-entertainment.co.jp/corp/history', 'html'),
           'developer': ('https://www.will-net.co.jp/results/', 'html'),
           'originalSunStar': ('https://www.famitsu.com/game/title/21133/page/1', 'html'),
           'originalMoon': ('https://www.famitsu.com/game/title/12902/page/1', 'html'),
           'westernRelease': (ATLUS_RELEASE, 'html'), 'westernManual': (ATLUS_MANUAL, 'pdf')}
ARTWORK_FILE = 'https://en.wikipedia.org/wiki/File:Robot_Ponkottsu%2C_Sun%2C_Star_and_Moon_Versions.JPG'
ARTWORK = 'https://upload.wikimedia.org/wikipedia/en/c/c9/Robot_Ponkottsu%2C_Sun%2C_Star_and_Moon_Versions.JPG?utm_source=en.wikipedia.org&utm_campaign=api&utm_content=thumbnail_unscaled'
LABEL = 'ゲームボーイ＆カラー共通カートリッジ'
JP_MATCHES = '5つの対戦ゲームでベルトの取りあいだ！'
MOON_MATCHES = '通信対戦「バトルジェネシス5」!!'
ARTIFACTS = {
    'sunFront': ('https://images.launchbox-app.com/582270ea-10b1-43b6-a76c-f41faab083cd.jpg',
                 '53e11d53b9970f9b69c265525c4635435afe9cc70a4fc2a3201ab7372430ce1d', LABEL),
    'starFront': ('https://images.launchbox-app.com/df06a801-0c61-4f6f-af0c-3fd8023f9951.jpg',
                  '182298f361d8fdd8d2165c4d2357078c8ab0eb76eb166b91900c89a7455a0ff4', LABEL),
    'moonFront': ('https://images.launchbox-app.com/50deb9b2-e9eb-466a-81e3-3627e4643b97.jpg',
                  '00c590dfa6d18521119872bc3704b5bfe409536c398547cc6497d46459538ec4', LABEL),
    'sunBack': ('https://images.launchbox-app.com/0dac5d86-6f1e-4c53-8ff4-60f401187ebd.jpg',
                '8037c5aa0ae056eef8a099003155ea873d459442944fbf31fadc55d0bf8febb4', JP_MATCHES),
    'starBack': ('https://images.launchbox-app.com/0252c24f-92c5-4c41-a492-e669ebc8302f.jpg',
                 '2b9bb06f381632812e3e5a319bf8d6f1a8179a0162cb13a7044f6968e620d78a', JP_MATCHES),
    'moonBattle': ('https://cdn-ak.f.st-hatena.com/images/fotolife/j/jackallsasaki/20241225/20241225225310.jpg',
                   '406239a8a025a69041ba019cf6a78aed06f96ecb036eeb383b2033ac926c8867', MOON_MATCHES),
    'cover': (ARTWORK, '965a78d784cc848c3a96393428a0855c4cd81e5a89d84d17ac0064dc4ef1091a', 'Sun / Star / Moon'),
}
ORIGINAL_DATES = {'Sun': '1998-12-04', 'Star': '1998-12-04', 'Moon': '1999-12-24', 'North American Sun': '2000-12'}
WESTERN_MATCHES = ('Battle Genesis 5 is a battle mode that can be\nplayed between two Game Boys using the Game\n'
                   'Link® Cable. There are a total of 5 games and')
ORIGINAL_COMPATIBILITY = 'Robopon: Sun Version is available now, and has a suggested retail price of $34.99. The game is compatible with all versions of the GameBoy system.'


def publisher_title(title, observed, url, text):
    return (title, observed, url) == (TITLE, JAPANESE, RED) and PACKED_FAMILY in text


def publisher_hardware(quote, platform, title, url):
    return (quote, platform, title, url) == (PACKED_FAMILY, 'Game Boy', JAPANESE, RED)


def source_documents(game, applied, root, kind):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 1998
            or game.get('externalIds', {}).get('wikidata') != 'Q7353296' or game.get('platforms') != PLATFORMS
            or game.get('cover') != ARTWORK or game.get('artworkSource', {}).get('fileUrl') != ARTWORK_FILE
            or game.get('consoleMetadataReview', {}).get('originalFields', {}).get('platforms') != ORIGINAL_PLATFORMS
            or not applied or applied.get('value') != PLATFORMS):
        raise ValueError('Original Robopon profile identity, artwork or hardware mismatch')
    receipt, = (item for item in applied['evidence'] if item.get('kind') == kind)
    artifacts = receipt['artifacts']
    packages = receipt['printedArtifacts']
    if (receipt.get('productId') != GAME_ID or receipt.get('metadataOnly') is not True or receipt.get('sourceUrl') != RED
            or receipt.get('sourceDescriptionSha256') != sha(game.get('description') or '')
            or receipt['platforms'] != PLATFORMS or set(artifacts) != set(SOURCES) or set(packages) != set(ARTIFACTS)):
        raise ValueError('Robopon first-party source bindings changed')
    for role, (url, digest, quote) in ARTIFACTS.items():
        artifact = packages[role]
        if (artifact.get('rawSha256') != digest or artifact.get('visibleQuote') != quote
                or not verified_bytes(artifact, url, '.jpg', root).startswith(b'\xff\xd8\xff')):
            raise ValueError('Robopon physical edition or cover proof changed')
    texts = {}
    for role, (url, expected_format) in SOURCES.items():
        artifact = artifacts[role]
        if artifact.get('format') != expected_format:
            raise ValueError('Robopon original source format changed')
        texts[role] = archived_text(artifact, url, root)
    return receipt, texts


def metadata(receipt, texts, cutoff, kind, record_digest):
    date_requirements = {'originalSunStar': ['ロボットポンコッツ 星バージョン/太陽バージョン', '発売日1998年12月4日', '対応機種ゲームボーイ', 'ジャンルRPG', 'メーカーハドソン'],
                         'originalMoon': ['ロボットポンコッツ 月バージョン', '発売日1999年12月24日', '対応機種ゲームボーイ', 'メーカーハドソン']}
    roster = 'GAME BOY\nロボットポンコッツ SUNバージョン\nハドソン\nGAME BOY\nロボットポンコッツ STARバージョン\nハドソン'
    moon = 'GAME BOY\nロボットポンコッツ MOON バージョン\nハドソン'
    west = 'GAME BOY\nROBOPON （ロボットポンコッツ／米国版）\nハドソン／アトラスUSA'
    requirements = {**date_requirements, 'developer': [roster, moon, west],
                    'publisher': [f'株式会社ハドソンよりGAME BOY COLOR向け「ロボットポンコッツ {variant} VERSION」発売'
                                  for variant in ('SUN', 'STAR', 'MOON')],
                    'creative': [PACKED_FAMILY, 'トータルデザイン：下田 敦、キャラクターデザイン：水谷 謙之介',
                                 '「グレイテスト1」の称号を手に入れよう！', 'NINTENDO64用ソフト', 'ゲームボーイアドバンス用ソフト'],
                    'westernRelease': [ORIGINAL_COMPATIBILITY, 'Atlus has announced the release', 'Source: [Atlus]'],
                    'westernManual': [WESTERN_MATCHES]}
    if cutoff < date(2000, 12, 31) or any(quote not in texts[role] for role, quotes in requirements.items() for quote in quotes):
        raise ValueError('Robopon original development, regional release or gameplay proof missing')

    def fact(role, section, quote, basis):
        artifact = receipt['artifacts'][role]
        return {'kind': kind, 'sourceUrl': artifact['url'], 'sourceSha256': artifact['rawSha256'],
                'section': section, 'sectionSha256': artifact['textSha256'], 'excerpt': quote,
                'basis': basis, 'sourceLicense': 'Original published source. No reuse license is inferred.'}

    def printed(role, section, basis):
        url, digest, quote = ARTIFACTS[role]
        return {'kind': kind, 'sourceUrl': url, 'sourceSha256': digest, 'section': section,
                'sectionSha256': digest, 'excerpt': quote, 'basis': basis,
                'sourceLicense': 'Original published source. No reuse license is inferred.'}

    credits = {
        'developer': (['Will', 'Red Company (design)'], [fact('developer', 'Original Sun and Star development', roster,
            'Will’s work history establishes its development of the original Sun and Star cartridges.'),
            fact('developer', 'Original Moon development', moon, 'Will independently credits its work on the later Moon cartridge.'),
            fact('creative', 'Original design credits', 'トータルデザイン：下田 敦、キャラクターデザイン：水谷 謙之介',
                 'The original Red design team and exact title are documented together.')]),
        'publisher': (['Hudson Soft (Japan)', 'Atlus USA (North American Sun)'], [fact('publisher', 'Japanese cartridge releases',
            requirements['publisher'][0], 'Red’s exact title records credit Hudson’s original Japanese publication.'),
            fact('westernRelease', 'North American Sun release', ORIGINAL_COMPATIBILITY,
                 'Atlus documents its released and specifically named North American Sun cartridge.')]),
        'franchise': (['Robopon'], [fact('creative', 'Original series', PACKED_FAMILY, 'Red identifies these original variants as the start of the Robopon series.')]),
        'genre': (['RPG'], [fact('originalSunStar', 'Original genre', 'ジャンルRPG', 'The precise original Game Boy catalog lists RPG.')]),
    }
    identity = {'sourceType': kind, 'wikidata': 'Q7353296', 'sourceUrl': RED, 'canonicalTitle': TITLE,
                'publishedTitle': 'Robot Ponkottsu', 'localizedTitle': JAPANESE,
                'sourceArtifactSha256': receipt['artifacts']['creative']['rawSha256'],
                'sourceArtifactsSha256': record_digest(receipt['artifacts']),
                'coverArtifactSha256': ARTIFACTS['cover'][1]}
    hardware = {'status': 'archived-primary-product-platforms', 'effectivePlatforms': PLATFORMS,
                'releaseDates': dict.fromkeys(PLATFORMS, '1998-12-04'), 'editionReleaseDates': ORIGINAL_DATES,
                'holds': [], 'compatibility': [], 'reviewEntrySha256': receipt['reviewEntrySha256'],
                'evidence': [printed(role, 'Original dual-platform cartridge', 'Hudson explicitly marketed one cartridge for Game Boy and Game Boy Color.')
                             for role in ('sunFront', 'starFront', 'moonFront')]
                            + [fact('originalSunStar', 'Japanese first release', '発売日1998年12月4日', 'Exact Sun and Star release on December 4, 1998.'),
                               fact('originalMoon', 'Japanese Moon release', '発売日1999年12月24日', 'Exact Moon release on December 24, 1999.')]}
    modes = [{**fact('creative', 'Solo campaign', '「グレイテスト1」の称号を手に入れよう！',
                     'The shared solo campaign follows the player training Robopon to earn Greatest 1.'), 'tag': 'Singleplayer'},
             {**fact('westernManual', 'Link cable battles', WESTERN_MATCHES,
                     'Atlus’s original Sun manual and Hudson’s Japanese Sun, Star and Moon materials establish two-player link battles.'),
              'tag': 'Multiplayer', 'editionEvidence': [printed(role, 'Original linked battles', 'Exact printed ability to play competitive matches.')
                                                       for role in ('sunBack', 'starBack', 'moonBattle')]}]
    fields = {field: {'values': values, 'status': 'established', 'evidence': proof} for field, (values, proof) in credits.items()}
    return identity, hardware, fields, modes
