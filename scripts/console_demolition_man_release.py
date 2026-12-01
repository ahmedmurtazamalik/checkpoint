"""Replay the Acclaim catalog profile’s release year independently of the 3DO game."""
from datetime import date, datetime, timezone
from hashlib import sha256

from console_reclassified_profiles import ARCHIVE


GAME_ID = 'wikidata-Q3022202'
TITLE = 'Demolition Man'
YEAR = 1995
KIND = 'archived-demolition-man-acclaim-release-chronology'
PLATFORMS = ['Sega Genesis', 'SNES', 'Sega CD']
ARTICLE_URL = 'https://en.wikipedia.org/wiki/Demolition_Man_(video_game)'
ARTICLE_SHA = 'f09cb041e5408d0cb3555b3849d2de10bdded0fbdd15128822691bf7bf02a8e3'
HARDWARE_FIELD = '[[Sega Genesis|Genesis]], [[SNES]], [[Sega CD]]'
RELEASE_FIELD = ("'''Genesis'''<br />{{vgrelease|NA/EU|September 1995}}"
                 "'''SNES'''<br />{{vgrelease|NA|September 1995|EU|September 28, 1995}}"
                 "'''Sega CD'''<br />{{vgrelease|NA|November 15, 1995}}")
OTHER_HARDWARE_FIELD = '[[3DO Interactive Multiplayer|3DO]]'
OTHER_RELEASE_FIELD = '{{vgrelease|JP|December 9, 1994|NA|1995}}'
NINTENDO = 'https://www.digitpress.com/lists/nintendo_oldgames.pdf'
NINTENDO_ROW = 'Demolition Man Acclaim August 1995'
NINTENDO_SHA = '85a9f766719c1047cdc259909dd061316c12c63383d5b0a46424e73de23dc084'
VIRGIN_MANUAL = 'https://www.digitpress.com/library/manuals/3do/demolition_man.pdf'
VIRGIN_MANUAL_SHA = 'e8ab43a2761fe664d33942130f9858a26c0b3a91a54df4b419f0f4887af3536b'


def article_claim(game, article, boxes, digest):
    """Require the exact existing Acclaim cover and both separately boxed games."""
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != YEAR
            or game.get('platforms') != PLATFORMS or game.get('externalIds', {}).get('wikidata') != 'Q3022202'
            or '/d/d5/Demolition_Man_Coverart.png' not in (game.get('cover') or '')
            or article.get('pageId') != 5083558 or article.get('lastRevisionId') != 1373680862
            or article.get('sourceUrl') != ARTICLE_URL or article.get('revisionWikitextSha256') != ARTICLE_SHA
            or digest(article['revisionWikitext']) != ARTICLE_SHA or len(boxes) != 2):
        return None
    own, other = boxes
    if (own.get('title') != TITLE or own.get('image') != 'Demolition Man Coverart.png'
            or own.get('platforms') != HARDWARE_FIELD or own.get('released') != RELEASE_FIELD
            or own.get('developer') != 'Alexandria' or own.get('publisher') != '[[Acclaim Entertainment]]'
            or other.get('title') != TITLE or other.get('platforms') != OTHER_HARDWARE_FIELD
            or other.get('released') != OTHER_RELEASE_FIELD
            or other.get('publisher') != 'Virgin Interactive Entertainment'):
        return None
    return {'selectedPlatforms': PLATFORMS, 'selectedReleaseYear': YEAR,
            'selectedHardwareSha256': digest(HARDWARE_FIELD), 'selectedReleaseSha256': digest(RELEASE_FIELD),
            'excludedPlatform': '3DO', 'excludedInitialReleaseYear': 1994,
            'excludedHardwareSha256': digest(OTHER_HARDWARE_FIELD),
            'excludedReleaseSha256': digest(OTHER_RELEASE_FIELD)}


def archived_pdf(artifact, url, root, cutoff, digest):
    relative = ARCHIVE / (digest(url)[:24] + '-' + artifact['rawSha256'][:12] + '.pdf')
    path = (root / relative).resolve()
    acquired = datetime.fromisoformat(artifact['acquiredAt']).date()
    if (artifact.get('url') != url or artifact.get('format') != 'pdf' or artifact.get('path') != relative.as_posix()
            or not path.is_relative_to((root / ARCHIVE).resolve())
            or date(YEAR, 8, 31) > min(acquired, cutoff) or acquired > datetime.now(timezone.utc).date()):
        raise ValueError('Exact catalog or manual artifact identity changed')
    raw = path.read_bytes()
    if not raw.startswith(b'%PDF-') or sha256(raw).hexdigest() != artifact['rawSha256']:
        raise ValueError('Original catalog or manual PDF changed')
    return raw


def primary_claim(artifacts, root, cutoff, extract_pdf, digest):
    """Bind Nintendo’s released product row and Virgin’s distinct gameplay manual."""
    from console_manual_ocr import extract_manual_ocr

    if set(artifacts) != {'nintendoCatalog', 'distinctVirginManual'}:
        return None
    catalog = artifacts['nintendoCatalog']
    if catalog.get('rawSha256') != NINTENDO_SHA:
        return None
    page = extract_pdf(archived_pdf(catalog, NINTENDO, root, cutoff, digest))['pages'][29]
    if (not page.startswith('Super NES Games\nTitle: Licensee Released\n') or page.count(NINTENDO_ROW) != 1
            or catalog.get('page') != 30 or catalog.get('pageTextSha256') != digest(page)):
        return None
    manual = artifacts['distinctVirginManual']
    if manual.get('rawSha256') != VIRGIN_MANUAL_SHA:
        return None
    pages = extract_manual_ocr(archived_pdf(manual, VIRGIN_MANUAL, root, cutoff, digest), [2, 3])
    quote = 'There are four different modes of play in DEMOLITION MAN.'
    if (manual.get('ocr') != pages['ocr'] or manual.get('textSha256') != digest(pages['text'])
            or 'THE 300 COMPANY, AND VIRGIN INTER-' not in pages['pages'][1] or quote not in pages['pages'][2]):
        return None
    return {'releaseYear': YEAR, 'nintendoReleaseRow': NINTENDO_ROW,
            'separateProduct': {'publisher': 'Virgin Interactive Entertainment', 'platform': '3DO',
                                'manualQuote': quote}}
