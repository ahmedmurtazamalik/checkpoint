"""Guard console profiles whose own product is documented by first parties.

The original artifacts are the product identity. No Wikipedia revision or
infobox is derived from the publisher material.
"""
from datetime import date
import json

import console_persona_moonlight_profile as moonlight
import console_pokemon_red_blue_profile as red_blue
import console_super_robot_wars_profiles as robot_wars
import console_f1_hero_md_profile as f1_hero
import console_robopon_profile as robopon
from console_reclassified_profiles import ARCHIVE, archived_text, sha


KIND = 'archived-primary-product-profile-v1'
GAME_ID = 'wikidata-Q1988120'
TITLE = 'Pokémon Yellow'
PUBLIC_TITLE = 'Pokémon Yellow Version: Special Pikachu Edition'
JAPANESE_TITLE = 'ポケットモンスター ピカチュウ'
SOURCES = {
    'englishProduct': 'https://www.nintendo.com/en-gb/Games/Game-Boy/Pokemon-Yellow-Version-Special-Pikachu-Edition-266142.html',
    'developerCredit': 'https://press.pokemon.com/en/products/Pokemon-Yellow',
    'developerRoster': 'https://www.gamefreak.co.jp/works/page/3/',
    'originalRelease': 'https://www.pokemon.co.jp/game/other/gb-pikachu/',
    'virtualConsole': 'https://www.pokemon.co.jp/ex/VCAMAP/game/',
    'westernCartridge': 'https://gbhwdb.gekkio.fi/cartridges/DMG-APSE-0/',
}
PLATFORMS = ['Game Boy', 'Nintendo 3DS family']
ORIGINAL_PLATFORMS = ['Game Boy', 'Game Boy Color', 'Super Game Boy', 'Nintendo 3DS family']
VIRTUAL_CONSOLE_CARD = 'Virtual Console (Nintendo 3DS)\nSystem\nNintendo 3DS (European version)\nRelease date\n27/02/2016'
WESTERN_CARTRIDGE = 'Pokemon - Yellow Version - Special Pikachu Edition (USA, Europe) (CGB+SGB Enhanced)'
ORIGINAL_COMPATIBILITY = '対応ハード\nゲームボーイ、ゲームボーイカラー、ゲームボーイアドバンス'
MODE_CAPACITY = 'プレイ人数\n1人（対戦・交換など2人）'
COVER_URL = 'https://www.pokemon.co.jp/img/game/gb-pikachu/pho_main.jpg'
COVER_FILE = '/img/game/gb-pikachu/pho_main.jpg'
ARTWORK = {'sourceUrl': SOURCES['originalRelease'], 'fileUrl': COVER_URL,
           'rights': '©1995,1996,1998 Nintendo /Creatures inc. /GAME FREAK inc.'}
PLAY_SOURCES = {SOURCES['englishProduct']: 'supplemental-official-product',
    'https://www.thegameisafootarcade.com/wp-content/uploads/2017/06/Pokemon-Yellow-Version-Game-Manual.pdf':
        'supplemental-official-manual'}


def applicable(game):
    return (game.get('id') in robot_wars.PROFILES
            or game.get('id') in {GAME_ID, moonlight.GAME_ID, red_blue.GAME_ID, robopon.GAME_ID, f1_hero.GAME_ID})


def play_sources(game):
    if game['id'] == f1_hero.GAME_ID:
        return f1_hero.PLAY_SOURCES
    if game['id'] in robot_wars.PROFILES:
        return robot_wars.PROFILES[game['id']]['playSources']
    if game['id'] == robopon.GAME_ID:
        return robopon.PLAY_SOURCES
    if game['id'] == red_blue.GAME_ID:
        return red_blue.PLAY_SOURCES
    return moonlight.PLAY_SOURCES if game['id'] == moonlight.GAME_ID else PLAY_SOURCES


def record_digest(value):
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')))


def source_documents(game, applied, root):
    if game.get('id') == f1_hero.GAME_ID:
        return f1_hero.source_documents(game, applied, root, KIND)
    if game.get('id') in robot_wars.PROFILES:
        return robot_wars.source_documents(game, applied, root, KIND)
    if game.get('id') == robopon.GAME_ID:
        return robopon.source_documents(game, applied, root, KIND)
    if game.get('id') == red_blue.GAME_ID:
        return red_blue.source_documents(game, applied, root, KIND)
    if game.get('id') == moonlight.GAME_ID:
        return moonlight.source_documents(game, applied, root, KIND)
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 1998
            or game.get('externalIds', {}).get('wikidata') != 'Q1988120' or game.get('platforms') != PLATFORMS
            or (game.get('consoleMetadataReview') or {}).get('originalFields', {}).get('platforms') != ORIGINAL_PLATFORMS
            or not applied or applied.get('value') != PLATFORMS):
        raise ValueError('Original product identity or applied platform partition changed')
    entries = [item for item in applied['evidence'] if item.get('kind') == KIND]
    if len(entries) != 1:
        raise ValueError('Exactly one applied first-party product identity is required')
    receipt = entries[0]
    artifacts = receipt['artifacts']
    if (receipt.get('metadataOnly') is not True or receipt.get('sourceUrl') != SOURCES['englishProduct']
            or receipt.get('sourceDescriptionSha256') != sha(game.get('description') or '')
            or receipt.get('platforms') != PLATFORMS or set(artifacts) != set(SOURCES)
            or any(item.get('format') != 'html' for item in artifacts.values())):
        raise ValueError('Publisher artifact set or exact product binding changed')
    texts = {role: archived_text(artifacts[role], url, root) for role, url in SOURCES.items()}
    cover = receipt['coverArtwork']
    relative = ARCHIVE / (sha(COVER_URL)[:24] + '-' + cover['rawSha256'][:12] + '.jpg')
    path = (root / relative).resolve()
    original_html = (root / artifacts['originalRelease']['path']).read_bytes()
    if (game.get('cover') != COVER_URL or game.get('artworkSource') != ARTWORK or cover['url'] != COVER_URL
            or cover['path'] != relative.as_posix() or not path.is_relative_to((root / ARCHIVE).resolve())
            or f'<figure class="game-detail__main-image"><img src="{COVER_FILE}"'.encode() not in original_html
            or ARTWORK['rights'] not in texts['originalRelease']):
        raise ValueError('The displayed cover does not reproduce the original publisher product artwork')
    raw = path.read_bytes()
    if not raw.startswith(b'\xff\xd8\xff') or sha(raw) != cover['rawSha256']:
        raise ValueError('Original publisher cover bytes changed')
    return receipt, texts


def metadata(receipt, texts, cutoff):
    if receipt.get('productId') == f1_hero.GAME_ID:
        return f1_hero.metadata(receipt, texts, cutoff, KIND, record_digest)
    if receipt.get('productId') in robot_wars.PROFILES:
        return robot_wars.metadata(receipt, texts, cutoff, KIND, record_digest)
    if receipt.get('productId') == robopon.GAME_ID:
        return robopon.metadata(receipt, texts, cutoff, KIND, record_digest)
    if receipt.get('productId') == red_blue.GAME_ID:
        return red_blue.metadata(receipt, texts, cutoff, KIND, record_digest)
    if receipt.get('productId') == moonlight.GAME_ID:
        return moonlight.metadata(receipt, texts, cutoff, KIND, record_digest)
    english_card = PUBLIC_TITLE + '\nSystem: Game Boy, Nintendo 3DS Release date: 16/06/2000'
    developer = 'Product information\n' + TITLE + '\nTitle' + TITLE + '\nAvailable platformsGame Boy, Virtual Console'
    japanese_release = JAPANESE_TITLE + '\n発売元\n任天堂株式会社\n発売日\n1998年9月12日（土）'
    developer_roster = (JAPANESE_TITLE + '\nGB\nVC(3DS)\n'
                        '©1995,1996,1998 Nintendo /Creatures inc. /GAME FREAK inc.\n1998年9月12日発売')
    reissue = '対応機種\nニンテンドー3DS バーチャルコンソール'
    requirements = {
        'englishProduct': [english_card, VIRTUAL_CONSOLE_CARD, 'Publisher\nNintendo'],
        'developerCredit': [developer, 'DeveloperGAME FREAK inc.'],
        'developerRoster': [developer_roster],
        'originalRelease': [japanese_release, ORIGINAL_COMPATIBILITY, 'ジャンル\nRPG'],
        'virtualConsole': ['『' + JAPANESE_TITLE + '』', reissue, MODE_CAPACITY,
                           '『ポケットモンスター』シリーズ', '通信機能\nローカルプレイ対応', '配信日\n2016年2月27日（土）'],
        'westernCartridge': [WESTERN_CARTRIDGE],
    }
    if (cutoff < date(2016, 2, 27) or any(quote not in texts[role]
            for role, quotes in requirements.items() for quote in quotes)):
        raise ValueError('First-party original release, compatibility or exact product credit cannot be reproduced')
    if texts['virtualConsole'].count('『' + JAPANESE_TITLE + '』') < 2:
        raise ValueError('Virtual Console product lacks its own localized edition and published roster')

    def fact(role, section, excerpt, basis):
        artifact = receipt['artifacts'][role]
        return {'kind': KIND, 'sourceUrl': artifact['url'], 'sourceSha256': artifact['rawSha256'],
                'section': section, 'sectionSha256': artifact['textSha256'], 'excerpt': excerpt,
                'basis': basis, 'sourceLicense': 'Original published source. No reuse license is inferred.'}

    credits = {
        'developer': (['Game Freak'], fact('developerCredit', 'Developer', 'DeveloperGAME FREAK inc.',
                                          'The Pokémon Company’s original-product developer credit.')),
        'publisher': (['Nintendo'], fact('originalRelease', 'Publisher', '発売元\n任天堂株式会社',
                                         'The Pokémon Company’s Japanese original-product publisher credit.')),
        'franchise': (['Pokémon'], fact('virtualConsole', 'Series and original editions', '『ポケットモンスター』シリーズ',
                                        'Official reissue page places the exact Pikachu title in the Pokémon series.')),
        'genre': (['RPG'], fact('originalRelease', 'Genre', 'ジャンル\nRPG', 'Exact official original RPG genre.')),
    }
    mode = fact('virtualConsole', 'Player count', MODE_CAPACITY,
                'The exact 3DS Virtual Console edition supports a one-player adventure and two-person battles and trades.')
    identity = {'sourceType': KIND, 'wikidata': 'Q1988120', 'sourceUrl': SOURCES['englishProduct'],
                'canonicalTitle': TITLE, 'publishedTitle': PUBLIC_TITLE, 'localizedTitle': JAPANESE_TITLE,
                'sourceArtifactSha256': receipt['artifacts']['englishProduct']['rawSha256'],
                'sourceArtifactsSha256': record_digest(receipt['artifacts']),
                'coverArtifactSha256': receipt['coverArtwork']['rawSha256']}
    hardware = {'status': 'archived-primary-product-platforms', 'effectivePlatforms': PLATFORMS,
                'releaseDates': {'Game Boy': '1998-09-12', 'Nintendo 3DS family': '2016-02-27'}, 'holds': [],
                'compatibility': [{'platform': 'Game Boy Color', 'relationship': 'original-cartridge-enhanced-compatibility',
                    'evidence': [fact('originalRelease', 'Original cartridge compatible hardware', ORIGINAL_COMPATIBILITY,
                                      'The original product supports Game Boy Color and Game Boy Advance.'),
                                 fact('westernCartridge', 'Western Game Boy cartridge', WESTERN_CARTRIDGE,
                                      'Western Game Boy cartridge documentation identifies custom CGB and SGB support.')]},
                    {'platform': 'Super Game Boy', 'relationship': 'peripheral-enhancement',
                     'evidence': [fact('westernCartridge', 'Western Game Boy cartridge', WESTERN_CARTRIDGE,
                                       'Original Game Boy cartridge hardware documentation identifies Super Game Boy enhancement.')]}],
                'evidence': [fact('originalRelease', 'Japanese Game Boy original', japanese_release,
                                  'Exact original product and September 12, 1998 release.'),
                             fact('developerRoster', 'Original Game Boy and Virtual Console release roster', developer_roster,
                                  'Developer independently lists the Japanese title on Game Boy and 3DS Virtual Console.'),
                             fact('englishProduct', 'Nintendo 3DS Virtual Console release', VIRTUAL_CONSOLE_CARD,
                                  'Nintendo records the exact commercial 3DS Virtual Console release.')],
                'reviewEntrySha256': receipt['reviewEntrySha256']}
    fields = {field: {'values': values, 'status': 'established', 'evidence': [proof]}
              for field, (values, proof) in credits.items()}
    return identity, hardware, fields, [{**mode, 'tag': label} for label in ('Singleplayer', 'Multiplayer')]


def replay(game, applied, root, cutoff):
    try:
        receipt, texts = source_documents(game, applied, root)
        if game.get('id') == GAME_ID:
            developer = receipt['artifacts']['developerRoster']
            if SOURCES['originalRelease'].encode() not in (root / developer['path']).read_bytes():
                raise ValueError('Developer roster does not link the same exact Japanese original')
        return metadata(receipt, texts, cutoff)
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None


def assessed_sources(game, q, metadata_reviews, sources, manifest):
    applied = q.applied_field_review(game, 'platforms', metadata_reviews)
    publisher = replay(game, applied, q.ROOT, q.PLATFORMS.CUTOFF)
    if not publisher:
        return None
    supplemental, failures = q.validated_supplemental_sources(game, {}, {}, sources, manifest)
    required = play_sources(game)
    if ({row['url']: row['kind'] for row in supplemental} != required
            or len(supplemental) != len(required) or any(row['objectiveOnly'] for row in supplemental)):
        failures.append('primary-product-gameplay-requires-exact-archived-gameplay-sources')
    return (*publisher, supplemental, failures)


def field_snapshot(game, fields=None):
    snapshot = {key: game.get(key) for key in
                ('id', 'name', 'year', 'developer', 'publisher', 'franchise', 'platforms', 'externalIds')}
    if fields is not None:
        for field in ('developer', 'publisher', 'franchise'):
            values = fields[field]['values']
            snapshot[field] = ', '.join(values) if values else None
    return snapshot


def review_input(game, assessed, q):
    _, hardware, fields, _, supplemental, failures = assessed
    snapshot = field_snapshot(game, fields)
    sources = [{key: value for key, value in row.items() if key != 'identity'} for row in supplemental]
    if game['id'] in robot_wars.PROFILES:
        sources.extend(robot_wars.review_context(game, hardware, fields))
    elif game['id'] == f1_hero.GAME_ID:
        sources.extend(f1_hero.review_context(hardware, fields))
    return {'id': game['id'], 'name': game['name'], 'year': game['year'],
            'sourceDescriptionSha256': sha(game.get('description') or ''),
            'sourceText': '\n\n'.join(f"[{row['kind']}; {row['field']}; {row['url']}]\n{row['text']}" for row in sources),
            'sourceUrls': list(dict.fromkeys(row['url'] for row in sources)), 'sources': sources,
            'tags': game.get('tags', []), 'genres': game.get('genres', []),
            'developer': snapshot['developer'], 'publisher': snapshot['publisher'], 'platforms': game['platforms'],
            'wikidataId': q.GAMEPLAY.wikidata_id(game), 'sourceErrors': failures,
            'fieldSnapshot': snapshot, 'originalFieldSnapshot': field_snapshot(game)}


def assess(game, assessed):
    identity, hardware, fields, modes, supplemental, failures = assessed
    holds = ['concrete-player-objective-not-established', 'specific-gameplay-not-established']
    if not supplemental or failures:
        holds.append('primary-profile-gameplay-sources-unavailable')
    if (game.get('consoleExclusivityReview') or {}).get('status') == 'not-console-exclusive':
        holds.append('proven-nonconsole-core-release')
    return {'gameId': game['id'], 'name': game['name'], 'year': game['year'],
            'sourceDescriptionSha256': sha(game.get('description') or ''),
            'discoveryDescriptionSha256': sha(game.get('discoveryDescription') or ''),
            'sourceIdentity': identity, 'sourceHardwareReview': hardware, 'associatedFields': fields,
            'modes': modes, 'tagEvidence': [], 'playFacts': [], 'objectiveEvidence': [],
            'fieldSnapshot': field_snapshot(game, fields), 'currentManualReviewSourceUrls': [],
            'eligibleSupplementalSources': [row['identity'] for row in supplemental],
            'eligibleSourceSections': [{'section': row['field'], 'sectionSha256': row['sectionSha256'],
                                        'sourceKind': row['kind'], 'objectiveOnly': row['objectiveOnly'],
                                        'supplementalSourceId': row['supplementalSourceId']} for row in supplemental],
            'eligibleObjectiveSections': [], 'supplementalSourceErrors': failures,
            'supportedTags': [mode['tag'] for mode in modes],
            'quality': {'readyForAuthoring': False, 'holds': holds, 'sourceErrors': [],
                        'sourceSpecificFactCount': 0, 'sourceSpecificTagFactCount': 0,
                        'objectiveFactCount': 0, 'explicitModeCount': len(modes)}}
