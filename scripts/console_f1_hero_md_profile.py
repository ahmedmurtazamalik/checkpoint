"""Replay the exact Mega Drive production and its Ferrari localization."""
from datetime import date

from console_reclassified_profiles import archived_text, sha


GAME_ID = 'wikidata-Q376785'
TITLE = 'Nakajima Satoru Kanshū F1 Hero MD'
WESTERN_TITLE = 'Ferrari Grand Prix Challenge'
MANUAL = 'https://segaretro.org/images/f/f7/FGPC_MD_US_Manual.pdf'
PLATFORMS = ['Sega Genesis']
SOURCES = {
    'sega': 'https://www.sega.jp/history/hard/megadrive/software_l.html',
    'developer': 'https://web.archive.org/web/20041214094838id_/http://www.ai-town.co.jp/aisystem/company.html',
    'western': 'https://www.computinghistory.org.uk/det/48322/Ferrari-Grand-Prix-Challenge/',
    'nes': 'https://museodelvideojuego.com/juegos/nes/pal/ferrari-grand-prix-challenge',
    'gameboy': 'https://www.game-boy-database.com/game-XPA-3341-JPN.html',
}
PLAY_SOURCES = {MANUAL: 'supplemental-official-manual'}
SEGA_ROW = '5月15日 | 中島悟監修 F1 HERO MD | バリエ | レース | 7,800円 | T-72023 | ８Ｍ |'
DEVELOPER_ROW = 'Ｆ１ヒーローＭＤ\nﾒｶﾞﾄﾞﾗｲﾌﾞＧＥＮＥＳＩＳ\n1992/05'
WESTERN_ROW = 'Platform :\nSega Mega Drive\nFormat :\nCartridge\nPublisher :\nFlying Edge'
FERRARI_MODE = ('Pick the real thing, the championship race,\nor pick practice runs anywhere in the world.\n'
                'Or how about some break-neck, head-to-\nhead competition with your friends?')
MANUAL_TITLE = 'Ferrari Grand Prix Challenge'
MANUAL_HARDWARE = 'Start your GENESIS™ System as described'


def title_alias(canonical, observed, url, text):
    return (canonical == TITLE and observed == WESTERN_TITLE and url == MANUAL
            and WESTERN_TITLE in text and MANUAL_HARDWARE in text and FERRARI_MODE in text)


def hardware_quote(quote, platform, title, url):
    return (url == MANUAL and title == WESTERN_TITLE and platform == 'Sega Genesis' and quote == MANUAL_HARDWARE)


def source_documents(game, applied, root, kind):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 1992
            or game.get('externalIds', {}).get('wikidata') != 'Q376785' or game.get('platforms') != PLATFORMS
            or (game.get('consoleMetadataReview') or {}).get('originalFields', {}).get('platforms') != ['Sega Genesis', 'Game Boy', 'NES']
            or not applied or applied.get('value') != PLATFORMS):
        raise ValueError('F1 Hero MD original product identity or platform scope changed')
    receipt, = [item for item in applied['evidence'] if item.get('kind') == kind]
    if (receipt.get('metadataOnly') is not True or receipt.get('productId') != GAME_ID
            or receipt.get('sourceUrl') != SOURCES['sega'] or receipt.get('platforms') != PLATFORMS
            or receipt.get('sourceDescriptionSha256') != sha(game.get('description') or '')
            or set(receipt['artifacts']) != set(SOURCES)):
        raise ValueError('F1 Hero MD issuer evidence does not bind the exact product')
    texts = {role: archived_text(receipt['artifacts'][role], url, root) for role, url in SOURCES.items()}
    supplemental = receipt['manual']
    from console_manual_ocr import extract_manual_ocr
    from console_reclassified_profiles import ARCHIVE
    raw = (root / ARCHIVE / (sha(MANUAL)[:24] + '-' + supplemental['rawSha256'][:12] + '.pdf')).read_bytes()
    if (sha(raw) != supplemental['rawSha256'] or supplemental['url'] != MANUAL
            or supplemental['pages'] != [2, 3, 16]):
        raise ValueError('F1 Hero MD original Genesis manual changed')
    manual = extract_manual_ocr(raw, supplemental['pages'])
    if sha(manual['text']) != supplemental['textSha256']:
        raise ValueError('F1 Hero MD issued manual text changed')
    return receipt, {**texts, 'manual': manual['text']}


def metadata(receipt, texts, cutoff, kind, digest):
    required = {'sega': (SEGA_ROW,), 'developer': ('株式会社アイシステム東京', DEVELOPER_ROW),
                'western': (WESTERN_TITLE, WESTERN_ROW),
                'nes': (WESTERN_TITLE, 'System 3', 'NES-FG'),
                'gameboy': ('DMG-XPA', 'The NMS Software logo appears on the title screen artwork'),
                'manual': (FERRARI_MODE, MANUAL_HARDWARE, 'Flying Edge Hotline')}
    if cutoff < date(1992, 5, 15) or any(quote not in texts[role] for role, quotes in required.items() for quote in quotes):
        raise ValueError('F1 Hero MD exact original releases, ports, companies or modes cannot be replayed')

    def fact(role, quote, basis):
        artifact = receipt['manual'] if role == 'manual' else receipt['artifacts'][role]
        return {'kind': kind, 'sourceUrl': artifact['url'], 'sourceSha256': artifact['rawSha256'],
                'sectionSha256': artifact['textSha256'], 'section': role, 'excerpt': quote, 'basis': basis,
                'sourceLicense': 'Original published source. No reuse license is inferred.'}

    sega = fact('sega', SEGA_ROW, 'Sega identifies the Japanese cartridge T-72023, Varie and the launch and racing genre.')
    western = fact('western', WESTERN_ROW, 'The museum preserves Flying Edge’s original licensed 1992 Mega Drive cartridge CH48322.')
    developer = fact('developer', DEVELOPER_ROW, 'The original Aisystem Tokyo company portfolio names this exact Mega Drive and Genesis development.')
    excluded = [fact('nes', 'NES-FG', 'The museum documents a separately developed System 3 Nintendo cartridge under the Ferrari title.'),
                fact('gameboy', 'The NMS Software logo appears on the title screen artwork',
                     'The exact Japanese Game Boy product DMG-XPA has its own cartridge and software branding.')]
    modes = [dict(fact('manual', FERRARI_MODE, 'The issued Genesis manual covers solo racing and playing head to head.'), tag=tag)
             for tag in ('Singleplayer', 'Multiplayer')]
    identity = {'sourceType': kind, 'wikidata': 'Q376785', 'canonicalTitle': TITLE, 'publishedTitle': '中島悟監修 F1 HERO MD',
                'regionalTitle': WESTERN_TITLE, 'sourceUrl': SOURCES['sega'],
                'sourceArtifactSha256': receipt['artifacts']['sega']['rawSha256'],
                'sourceArtifactsSha256': digest({**receipt['artifacts'], 'manual': receipt['manual']})}
    hardware = {'status': 'archived-primary-product-platforms', 'effectivePlatforms': PLATFORMS, 'holds': [],
                'releaseDates': {'Sega Genesis': '1992-05-15'}, 'reviewEntrySha256': receipt['reviewEntrySha256'],
                'evidence': [sega, western], 'excludedReleases': [{'name': WESTERN_TITLE, 'relationship': 'distinct-product',
                    'platforms': ['NES', 'Game Boy'], 'evidence': excluded}]}
    fields = {'developer': {'values': ['Aisystem Tokyo'], 'status': 'established', 'evidence': [developer]},
              'publisher': {'values': ['Varie', 'Flying Edge'], 'status': 'established', 'evidence': [sega, western]},
              'genre': {'values': ['Racing'], 'status': 'established', 'evidence': [sega]},
              'franchise': {'values': [], 'status': 'not-established', 'evidence': []}}
    return identity, hardware, fields, modes


def review_context(hardware, fields):
    evidence = hardware['evidence'] + fields['developer']['evidence']
    sources = [{'url': SOURCES['sega'], 'field': 'Exact original product metadata', 'kind': 'prior-primary-release-review',
                'text': ('Sega lists the Japanese Mega Drive game released on May 15, 1992 by Varie as T-72023. '
                         'The Aisystem Tokyo portfolio names this exact Mega Drive and Genesis game. The original 1992 '
                         'Flying Edge localized Genesis cartridge has the Ferrari Grand Prix Challenge title. '
                         'The separately produced Nintendo releases are distinct. The original records establish no franchise label.'),
                'metadataOnly': True}]
    for index, proof in enumerate(evidence, start=1):
        sources.append({'url': proof['sourceUrl'], 'field': f'Exact release evidence {index}',
                        'kind': 'prior-primary-release-review', 'text': proof['excerpt'], 'metadataOnly': True})
    return sources
