"""Replay the October 1993 Astérix retail catalogue for the three PAL games."""

from datetime import date

from console_licensed_print_variants import ASTERIX as GAME_ID
from console_manual_ocr import extract_manual_ocr


KIND = 'archived-asterix-1993-pal-release-catalogue'
YEAR = 1993
TITLE = 'Asterix'
PLATFORMS = ['NES', 'SNES', 'Game Boy']
RELEASE_FIELD = '{{vgrelease|EU|1993|NA|Cancelled}}'
HARDWARE_FIELD = '[[Nintendo Entertainment System]], [[Super Nintendo Entertainment System]], [[Game Boy]]'
CATALOG = 'https://game-boy-database.com/ad-catalog/France-1993.pdf'
CATALOG_SHA = '543cfb57709d9c4b464163b883b8716f181caca2d04f979d632d411babed6c99'
PAGE_QUOTES = {
    1: 'Infogrames pour AstéRX {tous formats),',
    3: 'Une entrée gratuite au parc Astérix est offerte\ntout acquéreur sur simple présentation de la boite.',
    9: 'Astérix est offerte a tout acquéreur sur simple\nprésentation de la boite.',
    13: 'Une entrée gratuite au parc Astérix est offerte\na tout acquéreur sur simple présentation de la boite.',
}


def exact_game(game, article, box):
    return (game.get('id') == GAME_ID and game.get('name') == box.get('title') == TITLE
            and game.get('year') == YEAR and game.get('platforms') == PLATFORMS
            and article.get('title') == 'Asterix (1993 video game)'
            and box.get('platforms') == HARDWARE_FIELD
            and (box.get('released') or box.get('release')) == RELEASE_FIELD)


def article_claim(game, article, box, digest):
    if not exact_game(game, article, box) or digest(article['revisionWikitext']) != article['revisionWikitextSha256']:
        raise ValueError('Expected the original European Astérix and its separately marked canceled region')
    return {'releaseFieldSha256': digest(RELEASE_FIELD), 'initialReleaseYear': YEAR,
            'releasedRegions': ['EU'], 'canceledRegion': 'NA'}


def catalog_claim(artifact, root, cutoff, digest):
    from console_zelda_original_release import verified_bytes

    if artifact['rawSha256'] != CATALOG_SHA or cutoff < date(1993, 10, 31):
        return None
    raw = verified_bytes(artifact, CATALOG, '.pdf', root)
    extracted = extract_manual_ocr(raw, list(PAGE_QUOTES))
    if (digest(extracted['text']) != artifact['textSha256'] or extracted['ocr'] != artifact['ocr']
            or any(quote not in extracted['pages'][page - 1] for page, quote in PAGE_QUOTES.items())
            or any(extracted['pages'][page - 1].count('ASTERIX\nPLATE-FORME') != 1 for page in (3, 9, 13))):
        return None
    return {'catalogueDate': '1993-10', 'dateBasis': 'The physical cover bears the October 1993 imprint.',
            'region': 'EU', 'platforms': PLATFORMS,
            'quotes': [{'pageNumber': page, 'text': quote} for page, quote in PAGE_QUOTES.items()]}
