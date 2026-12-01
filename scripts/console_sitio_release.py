"""Original Tec Toy Master System release menu and alternating player count."""
import re

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q15215500'
TITLE = 'Sítio do Picapau Amarelo'
PLATFORMS = ['Sega Master System']
MODES = ['Singleplayer', 'Multiplayer']
TITLE_METHOD = 'literal-title-presentation:sitio-own-title-and-english-gloss'
KIND = 'tec-toy-archived-master-system-release-month'
RELEASE_MONTH = '1998-08'
RAW_TITLE = TITLE + ' <br> Yellow Woodpecker Ranch'
RAW_RELEASE = '{{Video game release|BRA|1997}}'
RAW_MODES = '[[Single-player]]'
PRODUCT_URL = ('https://web.archive.org/web/20000419052356id_/'
               'http://www.tectoy.com.br/games/0898_sitio.htm')
SOURCES = {
    'yearMenu': 'https://web.archive.org/web/20000131062224id_/http://www.tectoy.com.br/games/op_ms.htm',
    'monthMenu': 'https://web.archive.org/web/20000309193023id_/http://www.tectoy.com.br/games/t0898_ms.htm',
    'product': PRODUCT_URL,
}
MANUAL = 'https://bdjogos.com.br/manuais/710-s%C3%ADtio-do-picapau-amarelo-master-system-manual-bra.pdf'
MODE_BASIS = 'publisher-original-master-system-alternating-players'
MODE_QUOTE = ('Na opcao para 2 jogadores, ambos irao utilizar o joystick 1,\n'
              'alternadamente, para controlar seu personagem.')
MODE_SELECTION = '1. Selecione nesta primeira tela a forma de jogo (1 ou 2\njogadores).'


def exact_game(game, wiki, box, digest):
    raw = wiki.get('revisionWikitext', '')
    lead = raw.split('\n==', 1)[0]
    opening = "'''''" + TITLE + "''''', is a 1997 [[platform game]] developed by [[Tectoy|Tec Toy]] for the [[Master System]]."
    return (game.get('id') == GAME_ID and game.get('name') == TITLE and game.get('year') in {1997, 1998}
            and game.get('platforms') == PLATFORMS and wiki.get('title') == TITLE + ' (video game)'
            and wiki.get('wikidataId') == 'Q15215500' and wiki.get('pageId') == 41129368
            and digest(raw) == wiki.get('revisionWikitextSha256') and lead.count(opening) == 1
            and box.get('title') == RAW_TITLE and box.get('released') == RAW_RELEASE
            and box.get('platforms') == '[[Master System]]' and box.get('modes') == RAW_MODES)


def article_claim(game, wiki, box, digest):
    if not exact_game(game, wiki, box, digest) or game.get('year') != 1998 or game.get('releaseDate') != RELEASE_MONTH:
        raise ValueError('Exact Brazilian Master System release month and old game article required')
    return {'selectedOpeningYear': 1997, 'selectedReleaseFieldSha256': digest(RAW_RELEASE),
            'initialOriginalReleaseMonth': RELEASE_MONTH}


def catalog_claim(artifacts, root, cutoff):
    if set(artifacts) != set(SOURCES) or RELEASE_MONTH > cutoff.isoformat()[:7]:
        return None
    texts, pages = {}, {}
    for role, url in SOURCES.items():
        artifact = artifacts[role]
        if artifact.get('format') != 'html':
            return None
        texts[role] = archived_text(artifact, url, root)
        pages[role] = (root / artifact['path']).read_bytes().decode('latin-1')
    year = re.search(r'<a target="contents" href="t0898_ms\.htm">agosto</a>\s+'
                     r'<a href="t0998_ms\.htm" target="contents">setembro</a>\s+'
                     r'<a href="t1198_ms\.htm">novembro</a>\s+98(?:&nbsp;)+\s*</strong>', pages['yearMenu'])
    month = re.search(r'<a target="main" href="0898_sitio\.htm"><img src="master/sitio\.jpg"(?:\s|>)', pages['monthMenu'])
    product_title = 'SÍTIO\nDO PICAPAU AMARELO'
    if (texts['yearMenu'] != 'agosto setembro novembro\n98' or not year or not month
            or '<title>Master System</title>' not in pages['yearMenu']
            or '<title>Master System</title>' not in pages['monthMenu'] or texts['monthMenu'] != 'Agosto'
            or '<title>Sitio do Pica-Pau Amarelo</title>' not in pages['product']
            or not texts['product'].startswith(product_title + '\nCategoria:ação\nNúmero de Jogadores: 1 a 2\n')
            or 'escolher entre Pedrinho e Emília' not in texts['product']
            or 'cinco ingredientes' not in texts['product']):
        return None
    return {'title': TITLE, 'platform': PLATFORMS[0], 'region': 'BR', 'releaseMonth': RELEASE_MONTH,
            'yearMenuQuote': texts['yearMenu'], 'monthMenuQuote': texts['monthMenu'],
            'monthMenuLink': 't0898_ms.htm', 'productLink': '0898_sitio.htm', 'productQuote': product_title}


def mode_evidence(game, box, modes, supplemental):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 1998
            or game.get('platforms') != PLATFORMS or box.get('modes') != RAW_MODES
            or [item['tag'] for item in modes] != ['Singleplayer']):
        return None
    for source in supplemental:
        text = source['text']
        if (source['kind'] != 'supplemental-official-manual' or source['objectiveOnly']
                or source['url'] != MANUAL or source['platformScope'] != PLATFORMS
                or MODE_SELECTION not in text or text.count(MODE_QUOTE) != 1):
            continue
        start = text.index(MODE_QUOTE)
        keys = ('sourceSha256', 'sectionSha256', 'supplementalSourceId', 'sourceAcquisitionId',
                'manifestEntrySha256', 'platformScope', 'reviewedScopeBasis', 'sourceArtifactKind', 'sourceLicense')
        return {**{key: source[key] for key in keys}, 'tag': 'Multiplayer', 'sourceUrl': source['url'],
                'section': source['field'], 'sourceField': source['field'], 'sourceKind': source['kind'],
                'sourceTextSha256': source['sectionSha256'], 'excerpt': MODE_QUOTE,
                'matchStart': start, 'matchEnd': start + len(MODE_QUOTE), 'basis': MODE_BASIS}
    return None
