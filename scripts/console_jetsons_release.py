"""Exact month-precision original NES shipment for The Jetsons."""
from calendar import monthrange
from datetime import date, datetime, timezone
import hashlib
from pathlib import Path


KIND = 'archived-original-nes-regional-release-chronology'
GAME_ID = 'wikidata-Q2944565'
TITLE = "The Jetsons: Cogswell's Caper!"
RELEASE_FIELD = '{{vgrelease|NA|December 1992|JP|April 23, 1993|EU|August 26, 1993}}'
HARDWARE_FIELD = '[[Nintendo Entertainment System|NES/Family Computer]]'
LEAD_YEAR = 'is a 1993 [[video game]] based on the animated sitcom'
LEAD_REGIONS = 'was released in the United States in 1992 and in other territories in 1993.'
CATALOG = 'https://web.archive.org/web/20140611225644id_/http://www.nintendo.com/consumer/downloads/nes_games.pdf'
ROW = "Jetsons: Cogswell's Caper, The Taito Software December 1992"
RELEASE_MONTH = '1992-12'


def exact_game(game, wiki, box):
    opening = wiki['revisionWikitext'].split('\n==', 1)[0]
    return (game.get('id') == GAME_ID and game.get('name') == wiki.get('title') == box.get('title') == TITLE
            and game.get('year') == 1992 and game.get('platforms') == ['NES']
            and box.get('platforms') == HARDWARE_FIELD and (box.get('released') or box.get('release')) == RELEASE_FIELD
            and opening.count(LEAD_YEAR) == 1 and opening.count(LEAD_REGIONS) == 1)


def article_claim(game, wiki, box, digest):
    if not exact_game(game, wiki, box) or digest(wiki['revisionWikitext']) != wiki['revisionWikitextSha256']:
        raise ValueError('Exact Jetsons regional release dates and original lead differ')
    return {'releaseFieldSha256': digest(RELEASE_FIELD), 'selectedOpeningYear': 1993,
            'initialReleaseMonth': RELEASE_MONTH, 'laterRegions': ['JP', 'EU'],
            'literalReleaseRelationship': LEAD_REGIONS}


def published_claim(extracted):
    pages = extracted['pages']
    if (extracted['title'] != 'NES Games' or len(pages) < 7
            or pages[6].splitlines().count(ROW) != 1 or not pages[6].startswith('NES Games\nTitle: Licensee Released\n')
            or sum(page.splitlines().count(ROW) for page in pages) != 1):
        raise ValueError('Exact NES catalog row lacks first-party North American release month')
    return {'role': 'manufacturerCatalog', 'title': TITLE, 'platform': 'NES',
            'region': 'NA', 'releaseMonth': RELEASE_MONTH, 'quotes': [ROW]}


def catalog_release_valid(artifact, root, cutoff, extract_pdf, digest, *,
                          release_month=RELEASE_MONTH, published=published_claim):
    source_id = digest(CATALOG)[:24]
    relative = Path('.cache/console-expansion-3/supplemental/raw') / (source_id + '.pdf')
    path = (root / relative).resolve()
    acquired = datetime.fromisoformat(artifact['fetchedAt'].replace('Z', '+00:00')).date()
    year, month = map(int, release_month.split('-'))
    latest_possible = date(year, month, monthrange(year, month)[1])
    if (artifact['sourceId'] != source_id or artifact['sourceUrl'] != CATALOG or artifact['finalUrl'] != CATALOG
            or artifact['rawFile'] != relative.as_posix() or artifact['extractionVersion'] != 'pdftotext-v1'
            or acquired > datetime.now(timezone.utc).date() or latest_possible > min(cutoff, acquired)
            or not path.is_relative_to((root / relative.parent).resolve())):
        return False
    raw = path.read_bytes()
    extracted = extract_pdf(raw)
    return (artifact['rawSha256'] == hashlib.sha256(raw).hexdigest() and artifact['textSha256'] == digest(extracted['text'])
            and artifact['extractionToolVersion'] == extracted['toolVersion'] and artifact['title'] == extracted['title']
            and artifact['releaseClaim'] == published(extracted))
