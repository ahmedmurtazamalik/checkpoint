"""Replay exact published 1999 PlayStation and 2001 Game Boy Color evidence."""

from datetime import date, datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

from console_manual_ocr import extract_manual_ocr
from console_supplement_web import extract_supplemental_web


GAME_ID = 'wikidata-Q2355229'
NAME = 'Xena: Warrior Princess'
RIGHTS = 'Copyright/reuse terms are defined by the original source; no reuse license is inferred.'
MANUAL_URL = 'https://www.videogamemanual.com/ps1/Xena%20-%20Warrior%20Princess%20%28USA%29.pdf'
REVIEW_URL = 'https://gamefaqs.gamespot.com/gbc/576756-xena-warrior-princess/reviews/65337'
RELEASE_URL = 'https://gamefaqs.gamespot.com/gbc/576756-xena-warrior-princess/data'
PACKAGE_URL = 'https://i.ebayimg.com/images/g/xBsAAOSwjjplEOYN/s-l1600.webp'
SOURCES = {MANUAL_URL, REVIEW_URL}
ARCHIVE = Path('.cache/console-expansion-3/supplemental/raw')
ARTIFACTS = {
    MANUAL_URL: ('.pdf', '773fe520f020e3cddc283a11415aab91752b82fcc3180843e310d511547047ff'),
    REVIEW_URL: ('.web.json', '7329744a43cea9e073c0c5a3925f1edec1b43fec97bfdc73446faad9a8ae19b9'),
    RELEASE_URL: ('.web.json', 'b5dcb10c5e94499dc8a6ff3baa0010a68419f0e673f024bdf7eb515444af184a'),
    PACKAGE_URL: ('.webp', 'ccdfc557c6c732e499043af4927ca0ed1dab0e85f024f8883203b31f31834bb2'),
}
MANUAL_PAGES = [1, 4, 6, 10, 22]
MANUAL_TITLE = 'Insert the Xena: Warrior Princess™ disc'
MANUAL_HARDWARE = 'Set up your PlayStation game console'
MANUAL_YEAR = 'Software © 1999 Universal Studios Digital Arts, Inc.'
REVIEW_TITLE = 'Xena: Warrior Princess – Review'
REVIEW_HARDWARE = '### Game Boy Color'
REVIEW_DATE = 'Reviewed: 12/11/2003'
RELEASE_LINE = 'US Titus Software CGB-BXWE-USA 091493443887 08/13/01 E'


def digest(value):
    return sha256(value.encode() if isinstance(value, str) else value).hexdigest()


def raw_artifact(record, url, root):
    extension, frozen = ARTIFACTS[url]
    source_id = digest(url)[:24]
    relative = ARCHIVE / (source_id + '-scope-v3-' + frozen[:12] + extension)
    path = (root / relative).resolve()
    observed = datetime.fromisoformat(record['fetchedAt']).date()
    if (record['sourceUrl'] != url or record['finalUrl'] != url or record['sourceId'] != source_id
            or record['rawFile'] != relative.as_posix() or record['rawSha256'] != frozen
            or not path.is_relative_to((root / ARCHIVE).resolve())
            or not date(2003, 12, 11) <= observed <= datetime.now(timezone.utc).date()):
        raise ValueError('Exact Xena source pointer changed')
    raw = path.read_bytes()
    if digest(raw) != frozen:
        raise ValueError('Exact Xena source bytes changed')
    return raw


def web_artifact(record, url, root):
    raw = raw_artifact(record, url, root)
    page = extract_supplemental_web(raw)
    if (page['finalUrl'] != url or json.loads(raw)['sourceUrl'] != url
            or record['extractionVersion'] != page['toolVersion']
            or record['extractionToolVersion'] != page['toolVersion']
            or record['artifactKind'] != 'public-web-retrieval-receipt'
            or record['title'] != page['title'] or record['textSha256'] != digest(page['text'])):
        raise ValueError('Exact Xena released product retrieval changed')
    return page


def original_manual(record, root):
    page = extract_manual_ocr(raw_artifact(record, MANUAL_URL, root), MANUAL_PAGES)
    pages = page['pages']
    if (record['kind'] != 'official-product' or record['titleQuote'] != MANUAL_TITLE
            or record['hardwareQuote'] != MANUAL_HARDWARE or record['datedReleaseQuote'] != MANUAL_YEAR
            or record['extractionVersion'] != 'pdf-ocr-v1' or record['artifactKind'] != 'original-pdf-ocr'
            or record['extractionToolVersion'] != page['toolVersion'] or record['ocr'] != page['ocr']
            or record['title'] != page['title'] or record['textSha256'] != digest(page['text'])
            or 'SLUS-00977' not in pages[0].splitlines()
            or not all(quote in pages[3] for quote in (MANUAL_TITLE, MANUAL_HARDWARE))
            or not all(quote in pages[5] for quote in ('harrowing 3-D levels', 'combination attacks', 'After Gabrielle is captured by Kalabrax'))
            or 'Karma Meter' not in pages[9]
            or not all(quote in pages[21] for quote in (MANUAL_YEAR, 'Documentation © 1999 Electronic Arts.'))):
        raise ValueError('1999 EA PlayStation booklet lacks exact title, hardware, campaign or credits')
    return page['text']


def handheld_review(record, root):
    page = web_artifact(record, REVIEW_URL, root)
    release = web_artifact(record['releaseArtifact'], RELEASE_URL, root)
    package = raw_artifact(record['retailPackage'], PACKAGE_URL, root)
    if (record['kind'] != 'published-review' or record['titleQuote'] != REVIEW_TITLE
            or record['hardwareQuote'] != REVIEW_HARDWARE or record['datedReleaseQuote'] != REVIEW_DATE
            or page['headings'][:3] != [REVIEW_TITLE, 'Game Boy Color', 'Review by Alecto']
            or page['text'].splitlines().count(REVIEW_DATE) != 1
            or not all(quote in page['text'] for quote in ('dreamworld setting of Psychosia',
                    'select two items for quick selection using the A and B buttons',
                    'the game will switch into a side-scrolling mode',
                    'A much stronger fan-game (though flawed in ways of its own) is Xena: Warrior Princess for the PlayStation.'))
            or release['headings'][:2] != ['Xena: Warrior Princess – Release Details', 'Game Boy Color']
            or RELEASE_LINE not in release['text'].splitlines()
            or 'reach Darphus in his Psychosia hide out' not in release['text']
            or not (package[:4] == b'RIFF' and package[8:12] == b'WEBP')):
        raise ValueError('2001 Titus exact cartridge, package or firsthand gameplay comparison changed')
    return page['text'], release['text']


def source_sections(record, game, root, cutoff):
    """Keep both exact artifacts metadata-only in adaptation scope review."""
    if (game.get('id') != GAME_ID or game.get('name') != NAME or game.get('year') != 1999
            or record.get('metadataOnly') is not True or record.get('sourceLicense') != RIGHTS
            or not record.get('basis') or cutoff < date(2003, 12, 11)):
        raise ValueError('Xena sources belong only to the original 1999 profile review')
    url = record['sourceUrl']
    label = 'Primary metadata: ' + record['sourceId']
    devices = ['PlayStation'] if url == MANUAL_URL else ['Game Boy Color']
    if record['product'] != {'name': NAME, 'year': 1999 if url == MANUAL_URL else 2001, 'platforms': devices}:
        raise ValueError('Xena release product label changed')
    if url == MANUAL_URL:
        return {label + ' [PlayStation]': original_manual(record, root)}
    if url == REVIEW_URL:
        review, release = handheld_review(record, root)
        return {label + ' [Game Boy Color]': review, label + ' [Retail release: Game Boy Color]': release}
    raise ValueError('Unknown Xena source')
