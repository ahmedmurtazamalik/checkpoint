#!/usr/bin/env python3
"""Acquire and review additive console catalog candidates from public Wikimedia.

The source-reported platform check fails closed. It is a coverage measure, not a
claim that Wikidata or Wikipedia has an exhaustive release history. This script
never edits the baseline catalog or manufactures game-specific gameplay facts.
"""
from __future__ import annotations

import argparse
import calendar
import concurrent.futures
import copy
import datetime
import gzip
import hashlib
import html
import importlib.util
import json
from pathlib import Path
import re
import sqlite3
import threading
import time
import unicodedata
import urllib.parse

from console_coverage import classify_platforms
from refresh_wikidata import GENRES, PLATFORMS, english_label, fetch, ids, values

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache' / 'console-expansion'
AS_OF = datetime.date(2026, 11, 20)
HARDWARE_YEARS = {'NES': 1983, 'Famicom Disk System': 1986, 'SNES': 1990, 'Nintendo 64': 1996, 'GameCube': 2001,
                  'Wii': 2006, 'Wii U': 2012, 'Nintendo Switch': 2017, 'Nintendo Switch 2': 2025,
                  'Game Boy': 1989, 'Game Boy Color': 1998, 'Game Boy Advance': 2001, 'Nintendo DS': 2004, 'Nintendo DSi': 2008,
                  'Nintendo 3DS': 2011, 'New Nintendo 3DS': 2014, 'Game & Watch series': 1980, 'iQue Player': 2003,
                  'NES Classic Edition': 2016, 'Super NES Classic Edition': 2017,
                  'PlayStation': 1994, 'PlayStation 2': 2000, 'PlayStation 3': 2006, 'PlayStation 4': 2013,
                  'PlayStation 5': 2020, 'PSP': 2004, 'PS Vita': 2011, 'Xbox': 2001, 'Xbox 360': 2005,
                  'Xbox One': 2013, 'Xbox Series X|S': 2020, 'Sega Genesis': 1988, 'Sega Master System': 1985,
                  'Sega Saturn': 1994, 'Dreamcast': 1998, 'Sega CD': 1991, 'Sega 32X': 1994, 'Game Gear': 1990,
                  'SG-1000': 1983, 'Atari 2600': 1977, 'Atari 5200': 1982, 'Atari 7800': 1986,
                  'Atari Lynx': 1989, 'Atari Jaguar': 1993, 'Atari Jaguar CD': 1995, 'TurboGrafx-16': 1987,
                  'PC Engine SuperGrafx': 1989, 'TurboGrafx-CD': 1988, '3DO': 1993, 'Philips CD-i': 1991,
                  'ColecoVision': 1982, 'Intellivision': 1979, 'Magnavox Odyssey': 1972, 'Magnavox Odyssey 2': 1978,
                  'Amiga CD32': 1993, 'WonderSwan': 1999, 'WonderSwan Color': 2000, 'Neo Geo AES': 1990,
                  'Neo Geo CD': 1994, 'Neo Geo Pocket': 1998, 'Neo Geo Pocket Color': 1999,
                  'Super Cassette Vision': 1984, 'Entex Adventure Vision': 1982, 'Ouya': 2013, 'Zeebo': 2009, 'Gamate': 1990}
HARDWARE_YEARS['Nvidia Shield TV'] = 2015
HARDWARE_YEARS.update({'PC-FX': 1994, 'PV-1000': 1983, 'TurboDuo': 1992, 'PlayStation Classic': 2018,
                       'Philips Videopac+ G7400': 1983, 'PC Engine Super CD-ROM²': 1991,
                       'Nuon': 2000, 'Nex Playground': 2023, 'Vectrex': 1982})
# Nintendo's actual follow-up release confirms the first DSi launch date:
# https://www.nintendo.co.jp/corporate/release/2009/090225.html
HARDWARE_EARLIEST_DATES = {'Nintendo DSi': datetime.date(2008, 11, 1)}
_RELEASE_PARSER = None


def release_parser():
    global _RELEASE_PARSER
    if _RELEASE_PARSER is None:
        spec = importlib.util.spec_from_file_location('console_expansion_release_parser', ROOT / 'scripts/enrich-release-platforms.py')
        _RELEASE_PARSER = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_RELEASE_PARSER)
    return _RELEASE_PARSER


def strip_source_notes(text):
    """Discard annotation children before treating source links as hardware."""
    text = release_parser().remove_refs(text)
    ranges = []
    for match in re.finditer(r'\{\{\s*(?:efn|sfn|sfnp|refn|note|notelist|citation needed|cn|#tag\s*:\s*ref)\b', text, re.I):
        depth, index = 1, match.end()
        while depth and index < len(text):
            pair = text[index:index + 2]
            if pair == '{{': depth += 1; index += 2
            elif pair == '}}': depth -= 1; index += 2
            else: index += 1
        if not depth:
            ranges.append((match.start(), index))
    for start, end in reversed(ranges):
        text = text[:start] + text[end:]
    return text


def source_dates(raw):
    """Return source dates with interval precision; future intervals fail closed."""
    raw = strip_source_notes(raw)
    plain = release_parser().plain_wikitext(raw)
    months = '|'.join(datetime.date(2000, month, 1).strftime('%B') for month in range(1, 13))
    dates = []
    for year, month, day in re.findall(r'\b(19\d{2}|20\d{2})[|/-](\d{1,2})[|/-](\d{1,2})\b', raw):
        try:
            date = datetime.date(int(year), int(month), int(day))
            dates.append((date, date, 'day', date.isoformat()))
        except ValueError:
            pass
    for year, month in re.findall(r'\b(19\d{2}|20\d{2})[|/-](\d{1,2})(?!\d|[|/-]\d)', raw):
        try:
            date = datetime.date(int(year), int(month), 1)
            end = date.replace(day=calendar.monthrange(date.year, date.month)[1])
            dates.append((date, end, 'month', date.strftime('%Y-%m')))
        except ValueError:
            pass
    patterns = [(r'\b(?:' + months + r')\s+\d{1,2},?\s+(?:19|20)\d{2}\b', ['%B %d, %Y', '%B %d %Y']),
                (r'\b\d{1,2}\s+(?:' + months + r')\s+(?:19|20)\d{2}\b', ['%d %B %Y'])]
    for pattern, formats in patterns:
        for value in re.findall(pattern, plain, re.I):
            for format_ in formats:
                try:
                    date = datetime.datetime.strptime(value, format_).date()
                    dates.append((date, date, 'day', date.isoformat()))
                    break
                except ValueError:
                    pass
    for match in re.finditer(r'\b(?:' + months + r')\s+(?:19|20)\d{2}\b', plain, re.I):
        if re.search(r'\d{1,2}\s+$', plain[max(0, match.start() - 4):match.start()]):
            continue
        value = match.group()
        if value:
            date = datetime.datetime.strptime(value, '%B %Y').date()
            end = date.replace(day=calendar.monthrange(date.year, date.month)[1])
            dates.append((date, end, 'month', date.strftime('%Y-%m')))
    for match in re.finditer(r'\b(19\d{2}|20\d{2})(?=\s*(?:[|}]|$))', plain):
        before = plain[max(0, match.start() - 20):match.start()]
        after = plain[match.end():]
        if re.search(r'(?:\d{1,2},?\s+|(?:' + months + r')\s+)$', before, re.I) or re.match(r'[|/-]\d{1,2}[|/-]\d{1,2}\b', after):
            continue
        year = int(match.group())
        dates.append((datetime.date(year, 1, 1), datetime.date(year, 12, 31), 'year', str(year)))
    return sorted(set(dates))


def release_header_pattern(platform):
    from console_coverage import _CONSOLE_ALIASES
    aliases = [platform, *_CONSOLE_ALIASES.get(platform, [])]
    aliases += {'GameCube': ['GC', 'GCN', 'NGC'], 'Nintendo DS': ['DS', 'NDS'], 'Nintendo DSi': ['DSi', 'DSiWare'],
                'Wii': ['WiiWare'], 'Game Boy Advance': ['GBA'],
                'Game Boy': ['GB'], 'Game Boy Color': ['GBC'], 'SNES': ['SFC'], 'Nintendo 64': ['N64'],
                'Sega Genesis': ['MD', 'Genesis', 'Mega Drive/Genesis'], 'PS Vita': ['Vita'],
                'Xbox Series X|S': ['Xbox Series', 'Series X/S', 'Series X and Series S']}.get(platform, [])
    suffix = {'Nintendo Switch': r'(?!\s*2\b)', 'Wii': r'(?!\s*U\b)',
              'Xbox': r'(?!\s*(?:360|One|Series)\b)',
              'PlayStation': r'(?!\s*(?:[2-5]|Portable|Vita|VR)\b)',
              'Game Boy': r'(?!\s*(?:Color|Advance|Micro)\b)'}.get(platform, '')
    prefix = r'(?<!New )' if platform == 'Nintendo 3DS' else ''
    return prefix + r'(?<!\w)(?:' + '|'.join(re.escape(value) for value in sorted(set(aliases), key=len, reverse=True)) + r')(?!\w)' + suffix


def release_hardware_groups(released, platforms):
    """Adjacent explicit hardware labels can share the following release dates."""
    parser = release_parser()
    headers = [header for header in re.finditer(r"'{3,}([^'\n]+)'{3,}", released)
               if any(re.search(release_header_pattern(platform), parser.plain_wikitext(header.group(1)), re.I)
                      for platform in platforms)]
    groups = []
    for header in headers:
        gap = released[groups[-1]['headers'][-1].end():header.start()] if groups else None
        # Only literal punctuation/list separators join labels. A date, prose,
        # annotation or edition heading between labels begins a new scope.
        connector = re.sub(r'<br\s*/?>', '', gap or '', flags=re.I)
        if (groups and re.fullmatch(r'(?:\s|[,/&;+*]|&amp;|\band\b|<br\s*/?>)*', gap, re.I)
                and re.search(r'[,/&+]|\band\b', connector, re.I)):
            groups[-1]['headers'].append(header)
        else:
            groups.append({'headers': [header]})
    for index, group in enumerate(groups):
        group['start'] = group['headers'][0].start()
        group['dateStart'] = group['headers'][-1].end()
        group['end'] = groups[index + 1]['headers'][0].start() if index + 1 < len(groups) else len(released)
        group['platforms'] = [platform for platform in platforms if any(
            re.search(release_header_pattern(platform), parser.plain_wikitext(header.group(1)), re.I)
            for header in group['headers'])]
    return groups


def product_infoboxes(raw):
    # These are Wikipedia template redirects, not product-name aliases.
    normalized = re.sub(r'(\{\{\s*)Infobox[ _](?:VG|videogame)\b', r'\1Infobox video game', raw, flags=re.I)
    return release_parser().infoboxes(normalized)


def product_platform_field(raw):
    parser = release_parser()
    for alias, canonical in {'Nintendo Wii': 'Wii', 'Family Computer Disk System': 'Famicom Disk System',
                             'Sega Mega Drive/Genesis': 'Sega Genesis', 'Sega Mega-CD': 'Sega CD',
                             'PC Engine/TurboGrafx-16': 'TurboGrafx-16'}.items():
        parser.CANONICAL[parser._key(alias)] = canonical
    for alias, canonical in {'PlayStation Network': 'PlayStation Store', 'PSN': 'PlayStation Store',
                             'Nintendo eShop': 'Nintendo eShop', 'Xbox Live': 'Xbox Network', 'XBLA': 'Xbox Live Arcade'}.items():
        parser.AUXILIARY_PLATFORMS[parser._key(alias)] = canonical
    raw = re.sub(r'</?(?:small|sup|sub|span)\b[^>]*>', '', html.unescape(raw), flags=re.I)
    # The comma-separated-list template is presentation-equivalent to hlist;
    # retain every parameter so unknown qualifiers still fail closed.
    raw = re.sub(r'\{\{\s*cslist\s*\|', '{{hlist|', raw, flags=re.I)
    platforms, auxiliary, error = parser.platform_field(raw)
    if error and re.fullmatch(r'unknown-platform-token:[\s()/;,]+', error):
        # A source such as "Virtual Console (Wii, Wii U)" leaves punctuation
        # after every explicit link is recognized. Strip punctuation only when
        # it is the entire unresolved remainder, keeping linked names intact.
        links = []
        def protect_link(match):
            links.append(match[0])
            return '\x00' + str(len(links) - 1) + '\x00'
        presentation = re.sub(r'\[\[[^\]]+\]\]', protect_link, raw)
        presentation = re.sub(r'[()/]', ',', presentation)
        presentation = re.sub(r'\x00(\d+)\x00', lambda match: links[int(match[1])], presentation)
        platforms, auxiliary, error = parser.platform_field(presentation)
    return platforms, auxiliary, error


def own_opening_sentence(introduction, title):
    # An exclamation mark or abbreviation inside the exact title is not the
    # end of its opening assertion (Start the Party!, Vs.).
    prefix = len(title) if introduction.casefold().startswith(title.casefold()) else 0
    return introduction[:prefix] + re.split(r'(?<=[.!?])\s+', introduction[prefix:], maxsplit=1)[0]


def selected_original_product(wiki, boxes, raw_boxes):
    """Select only a uniquely dated main original, never a sibling remake."""
    if len(boxes) != len(raw_boxes) or not boxes:
        return None, None, None, 'multiple-or-missing-product-infoboxes'
    if len(boxes) == 1:
        return boxes[0], raw_boxes[0], None, None
    from console_metadata_quality import PRODUCT_SCOPE, select_product_infobox, source_passages, title_text, release_year
    canonical = re.sub(r'\s*\((?:(?:19|20)\d{2} )?(?:(?:Nintendo|Sega|Atari|PlayStation|Xbox)[^)]* )?video game\)\s*$', '', wiki.get('title', ''))
    passages = source_passages(wiki)
    intro = passages[0]['text']
    first = own_opening_sentence(intro, canonical)
    opening_year = re.search(r'\b(?:is|was)\s+(?:an?\s+)?(19\d{2}|20\d{2})\b', first[:650])
    opening_name = re.match(r'\s*' + re.escape(canonical) + r'(?=\s*(?:\(|,|is\b|was\b))', first, re.I) if canonical else None
    implicit_page_name = re.match(r'\s*(?:is|was)\s+(?:an?\s+)?(?:19|20)\d{2}\b', first, re.I)
    if not opening_year or not (opening_name or implicit_page_name) or PRODUCT_SCOPE.search(first):
        return None, None, None, 'multi-product-main-original-not-established'
    year = int(opening_year[1])
    selected, basis = select_product_infobox(wiki, boxes, {'name': canonical, 'year': year})
    if selected is None or release_year(selected) != year:
        return None, None, None, 'multi-product-main-original-not-unique'
    index = next(index for index, box in enumerate(boxes) if box is selected)
    original = raw_boxes[index]
    selected_title = title_text(selected.get('title') or selected.get('name') or '')
    if title_key(selected_title) != title_key(canonical):
        return None, None, None, 'multi-product-selected-title-mismatch'
    if re.search(r'\b(?:remake|remaster(?:ed)?|definitive|enhanced|HD|deluxe|ultimate|complete edition)\b', selected_title, re.I):
        return None, None, None, 'multi-product-later-edition-held'
    image = strip_source_notes(original.get('image') or '').strip()
    if image.startswith('[[') and image.endswith(']]'):
        image = image[2:-2].split('|', 1)[0]
    image = re.sub(r'^(?:File|Image):', '', image, flags=re.I).strip()
    actual = urllib.parse.unquote(wiki.get('artwork', {}).get('fileUrl', '').rsplit('/', 1)[-1])
    actual = re.sub(r'^(?:File|Image):', '', actual, flags=re.I).strip()
    normalize_file = lambda value: unicodedata.normalize('NFC', value.replace('_', ' '))
    if not image or not actual or normalize_file(image) != normalize_file(actual):
        return None, None, None, 'multi-product-selected-artwork-not-established'
    sibling_titles = [title_text(box.get('title') or box.get('name') or '') for i, box in enumerate(boxes) if i != index]
    retained, discarded, narrative = [], [], []
    for passage in passages:
        own = []
        for paragraph in re.split(r'\n\s*\n', passage['text']):
            if not paragraph.strip():
                continue
            sha = hashlib.sha256(paragraph.encode()).hexdigest()
            if PRODUCT_SCOPE.search(paragraph) or any(title and title_key(title) != title_key(canonical)
                    and re.search(r'(?<!\w)' + re.escape(title) + r'(?!\w)', paragraph, re.I) for title in sibling_titles):
                discarded.append({'section': passage['section'], 'sha256': sha})
                continue
            own.append(paragraph)
            retained.append({'section': passage['section'], 'sha256': sha})
        if own:
            narrative.append({'section': passage['section'], 'text': '\n\n'.join(own)})
    if not narrative or narrative[0]['section'] != 'Introduction' or not narrative[0]['text'].startswith(first):
        return None, None, None, 'multi-product-own-introduction-not-established'
    description = '\n\n'.join((('[' + item['section'] + ']\n') if item['section'] != 'Introduction' else '') + item['text'] for item in narrative)
    selection = {'kind': 'main-article-original', 'selectedInfoboxIndex': index, 'infoboxCount': len(boxes),
                 'canonicalTitle': canonical, 'mainIntroductionYear': year, 'basis': basis,
                 'sourceUrl': wiki['sourceUrl'], 'revisionId': wiki['lastRevisionId'],
                 'sourceSha256': wiki['revisionWikitextSha256'], 'introductionSha256': hashlib.sha256(intro.encode()).hexdigest(),
                 'selectedInfoboxSha256': hashlib.sha256(json.dumps(original, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
                 'excludedInfoboxSha256': [hashlib.sha256(json.dumps(box, sort_keys=True, ensure_ascii=False).encode()).hexdigest() for i, box in enumerate(raw_boxes) if i != index],
                 'imageField': original.get('image'), 'imageFieldSha256': hashlib.sha256((original.get('image') or '').encode()).hexdigest(),
                 'selectedArtworkFileUrl': wiki['artwork']['fileUrl'],
                 'narrative': {'sourceTextSha256': wiki.get('sourceTextSha256'), 'selectedTextSha256': hashlib.sha256(description.encode()).hexdigest(),
                               'retainedParagraphs': retained, 'excludedParagraphs': discarded},
                 'definition': 'Exact main-page title and opening original year select one original-product infobox. Sibling fields/artwork are excluded; release/remake/DLC narrative scopes remain excluded. Full article port/core review still applies.'}
    return selected, original, {'selection': selection, 'description': description, 'introduction': narrative[0]['text']}, None


def utility_identity_hold(wiki, box):
    """Creative/reference tools need actual game scope, not console packaging."""
    genre = release_parser().plain_wikitext(strip_source_notes(box.get('genre') or box.get('genres') or ''))
    if re.search(r'\b(?:non[- ]game|utility|dictionary|web browser)\b', genre, re.I):
        return 'source-utility-game-activity-not-established'
    introduction = wiki.get('introductionText') or ''
    first = re.split(r'(?<=[.!?])\s+', introduction, maxsplit=1)[0]
    predicate = re.split(r'\b(?:developed|published|written|produced|by)\b', first, maxsplit=1, flags=re.I)[0]
    assertion = re.split(r'\b(?:is|was)\b', predicate, maxsplit=1, flags=re.I)
    if len(assertion) == 2 and re.search(r'\b(?:software|application|utility|browser|dictionary|music creation program|music sequencer)\b', assertion[1], re.I):
        return 'source-utility-game-activity-not-established'
    return None


def canonical_regional_title(wiki, box):
    """Resolve explicit regional aliases; never truncate a subtitle wrap."""
    raw = box.get('title') or ''
    clean = strip_source_notes(raw)
    title = release_parser().plain_wikitext(clean).strip()
    if not re.search(r'<br\s*/?>', clean, re.I):
        return title, None, None
    canonical = re.sub(r'\s*\((?:(?:19|20)\d{2} )?(?:(?:Nintendo|Sega|Atari|PlayStation|Xbox)[^)]* )?video game\)\s*$', '', wiki.get('title', ''))
    if title_key(title) == title_key(canonical):
        return title, None, None
    parts = [release_parser().plain_wikitext(part).strip() for part in re.split(r'<br\s*/?>', clean, flags=re.I)]
    region = r'(?:NA|PAL|JP|US|USA|UK|EU|JPN|North America|Europe|Japan|United States|Australia)'
    aliases = [re.sub(r'\s*\(' + region + r'\)\s*$', '', part, flags=re.I).strip() for part in parts if part]
    if not any(title_key(alias) == title_key(canonical) for alias in aliases):
        return title, None, None
    from console_metadata_quality import source_passages
    intro = source_passages(wiki)[0]['text']
    opening = intro[:1500]
    cue = re.search(r'\b(?:known|released|titled|named|called|marketed)\b[^.!?\n]{0,100}\b(?:as|in)\b', opening, re.I)
    explicit_regions = any(re.search(r'\(' + region + r'\)', part, re.I) for part in parts)
    if not cue:
        return (None, None, 'source-regional-title-alias-not-established') if explicit_regions else (title, None, None)
    if not all(re.search(r'(?<!\w)' + re.escape(alias) + r'(?!\w)', opening, re.I) for alias in aliases):
        return (None, None, 'source-regional-title-alias-not-established') if explicit_regions else (title, None, None)
    proof = {'canonicalTitle': canonical, 'aliases': aliases, 'sourceUrl': wiki['sourceUrl'],
             'revisionId': wiki['lastRevisionId'], 'sourceSha256': wiki['revisionWikitextSha256'],
             'rawTitleField': raw, 'titleFieldSha256': hashlib.sha256(raw.encode()).hexdigest(),
             'revisionIntroductionSha256': hashlib.sha256(intro.encode()).hexdigest(),
             'basis': 'An exact regional-title component equals the canonical page title; the own opening explicitly identifies the source title alternatives as aliases. This is not first-line truncation or fuzzy title matching.'}
    return canonical, proof, None


def new_product_source(wiki, qid):
    """Positive exact-product and dated-hardware evidence for the new batch."""
    parser = release_parser()
    if wiki.get('wikidataId') != qid or not wiki.get('lastRevisionId'):
        return None, 'source-identity-unverified'
    raw = wiki.get('revisionWikitext') or ''
    sha = hashlib.sha256(raw.encode()).hexdigest()
    if not raw or wiki.get('revisionWikitextSha256', sha) != sha:
        return None, 'missing-or-changed-source-revision'
    reviews_path = ROOT / 'scripts/console-expansion-3-reviews.json'
    manual, artwork_review = None, None
    if reviews_path.exists():
        document = json.loads(reviews_path.read_text())
        if any(entry.get('wikidataId') == qid for entry in document.get('holds', [])):
            return None, 'manual-platform-or-product-scope-hold'
        manual = next((entry for entry in document.get('entries', []) if entry.get('wikidataId') == qid), None)
        artwork_review = next((entry for entry in document.get('artworkReviews', []) if entry.get('wikidataId') == qid), None)
        if artwork_review and (artwork_review.get('expectedRevision') != wiki['lastRevisionId']
                               or artwork_review.get('expectedWikitextSha256') != sha
                               or artwork_review.get('expectedFileUrl') != wiki.get('artwork', {}).get('fileUrl')
                               or artwork_review.get('kind') not in {'box-art', 'screenshot'} or not artwork_review.get('basis')):
            return None, 'manual-artwork-review-source-changed'
        if manual:
            confirmation = manual.get('actualReleaseConfirmation', {})
            if (manual.get('mode') != 'replace-platforms' or manual.get('expectedRevision') != wiki['lastRevisionId']
                    or manual.get('expectedWikitextSha256') != sha or confirmation.get('revisionId') != wiki['lastRevisionId']
                    or not wiki.get('introductionText') or not confirmation.get('basis')
                    or confirmation.get('sourceUrl') != wiki.get('sourceUrl')
                    or confirmation.get('introductionSha256') != hashlib.sha256(wiki['introductionText'].encode()).hexdigest()
                    or not manual.get('sources') or not all(source.get('basis') and str(source.get('url', '')).startswith('https://') for source in manual['sources'])):
                return None, 'manual-platform-review-source-changed'
    raw_boxes = product_infoboxes(parser.remove_refs(raw))
    boxes = product_infoboxes(strip_source_notes(raw))
    box, original, scoped, selection_error = selected_original_product(wiki, boxes, raw_boxes)
    if selection_error:
        return None, selection_error
    if utility_identity_hold(wiki, box):
        return None, 'source-utility-game-activity-not-established'
    product_scope = ' '.join(original.get(key, '') for key in ('title', 'platforms', 'platform', 'released', 'release'))
    if re.search(r'\b(?:compilation|collections?|trilogy|definitive edition|ultimate edition|complete edition|HD remaster|remastered version|original version)\b', product_scope, re.I):
        return None, 'mixed-product-or-collection-scope'
    raw_platforms = box.get('platforms') or box.get('platform') or ''
    platforms, auxiliary, error = product_platform_field(raw_platforms)
    if error:
        return None, error
    wikipedia_platforms = platforms[:]
    if manual:
        platforms = manual['platforms'][:]
    if platforms and classify_platforms(platforms)['status'] != 'reported-console-only':
        return None, 'source-non-console-hardware'
    if not platforms:
        return None, 'source-no-concrete-hardware'
    released = box.get('released') or box.get('release') or ''
    status = parser.release_status(released)
    if status:
        return None, status
    all_dates = source_dates(released)
    if not all_dates or any(date[1] > AS_OF for date in all_dates):
        return None, 'missing-future-or-imprecise-release-date'
    title, title_alias_review, title_error = canonical_regional_title(wiki, original)
    if title_error:
        return None, title_error
    if scoped:
        title = scoped['selection']['canonicalTitle']
    if not title or '{{' in title:
        title = re.sub(r'\s*\((?:(?:19|20)\d{2} )?(?:video game|Nintendo DS video game|Sega video game)\)\s*$', '', wiki.get('title', ''))
    if not title or not any(character.isalnum() for character in title):
        return None, 'source-product-name-unresolved'
    for header in re.finditer(r"'{3,}([^'\n]+)'{3,}", released):
        label = parser.plain_wikitext(header.group(1)).strip()
        hardware, _, _ = product_platform_field(header.group(1))
        if (classify_platforms(hardware)['nonConsolePlatforms']
                or re.fullmatch(r'(?:Mobile|Mobile phones?|Java ME|J2ME|Feature phones?)', label, re.I)):
            return None, 'source-non-console-release-block'
    hardware_groups = release_hardware_groups(released, platforms)
    proofs = []
    for platform in platforms:
        if manual:
            date = datetime.date.fromisoformat(manual['releaseDate'])
            if date > AS_OF or date.year < HARDWARE_YEARS.get(platform, 0) or date < HARDWARE_EARLIEST_DATES.get(platform, datetime.date.min):
                return None, 'manual-platform-release-date-conflict'
            proofs.append({'platform': platform, 'releaseDate': date.isoformat(), 'precision': 'day',
                           'sourceUrl': manual['sources'][0]['url'], 'supportingSources': manual['sources'],
                           'actualReleaseConfirmation': manual['actualReleaseConfirmation'],
                           'basis': 'Primary platform/date announcement plus exact-revision confirmation of actual release; contradictory source infobox hardware is withheld.'})
            continue
        matches = []
        matched_groups = [group for group in hardware_groups if platform in group['platforms']]
        for group in matched_groups:
            matches.extend(source_dates(released[group['dateStart']:group['end']]))
        if not hardware_groups:
            matches = all_dates
        if not matches:
            return None, 'undated-platform:' + platform
        date = min(matches)
        if date[1] > AS_OF or date[0].year < HARDWARE_YEARS.get(platform, 0) or date[0] < HARDWARE_EARLIEST_DATES.get(platform, datetime.date.min):
            return None, 'platform-release-date-conflict:' + platform
        proofs.append({'platform': platform, 'releaseDate': date[3], 'precision': date[2],
                       'sourceUrl': wiki['sourceUrl'], 'revisionId': wiki['lastRevisionId'],
                       'sourceSha256': sha, 'releaseFieldSha256': hashlib.sha256(released.encode()).hexdigest(),
                       'basis': 'Exact product platform infobox plus its scoped released-date block; the entire date interval has elapsed by the audit date.'})
        grouped = [group for group in matched_groups if len(group['headers']) > 1]
        if grouped:
            proofs[-1]['releaseScope'] = [{'headers': [header.group(1) for header in group['headers']],
                                           'platforms': group['platforms'],
                                           'start': group['start'], 'end': group['end'],
                                           'text': released[group['start']:group['end']],
                                           'sha256': hashlib.sha256(released[group['start']:group['end']].encode()).hexdigest(),
                                           'basis': 'Consecutive explicit hardware labels, separated only by punctuation or list formatting, share the following dated release block.'}
                                          for group in grouped]
    return {'name': title, 'year': min(int(proof['releaseDate'][:4]) for proof in proofs), 'platforms': platforms, 'auxiliary': auxiliary,
            'box': box, 'originalBox': original, 'releaseEvidence': proofs, 'sha256': sha,
            'wikipediaPlatforms': wikipedia_platforms, 'manualPlatformReview': manual, 'artworkReview': artwork_review,
            'scopedOriginal': scoped, 'titleAliasReview': title_alias_review}, None


def source_genres(field):
    parser = release_parser()
    aliases = {re.sub(r'\s+(?:video )?game$', '', key, flags=re.I).casefold(): tags for key, tags in TAXONOMY.items()}
    aliases.update({'action': ['Action'], 'adventure': ['Adventure'], 'platform': ['Platformer'], 'platformer': ['Platformer'],
                    'action-adventure': ['Action-Adventure', 'Adventure', 'Action'], 'role-playing': ['RPG'],
                    'action role-playing': ['Action RPG', 'RPG', 'Action'], 'simulation': ['Simulation'], 'sports': ['Sports']})
    # These are literal genre equivalents, not evidence of additional controls,
    # visual styles, settings or modes. The final metadata gate still requires
    # each game's own objective, specific gameplay, companies and mode proof.
    aliases.update({name: ['Shooter'] for name in (
        'vertically scrolling shooter', 'vertically scrolling shooters',
        'horizontal-scrolling shooter', 'horizontally scrolling shooter',
        'tube shooter', 'top-down shooter', "shoot 'em ups", "shoot'em up",
        'shooting gallery', 'shooting gallery game')})
    aliases.update({name: ['Simulation'] for name in (
        'space combat simulator', 'space combat simulation', 'combat flight simulation',
        'air combat simulation', 'flight simulator', 'train simulator',
        'government simulation', 'pet-raising simulation', 'virtual life',
        'amateur flight simulator')})
    aliases.update({name: ['Sports'] for name in (
        'cue sports', 'horse racing', 'minigolf', 'ten pin bowling', 'bowling',
        'sports simulation', 'extreme sports')})
    aliases.update({name: ['Casino'] for name in ('casino', 'gambling', 'slot machine')})
    aliases.update({name: ['Puzzle'] for name in ('breakout clone', 'block breaker')})
    aliases.update({name: ['Minigames'] for name in ('mini-game', 'mini-games', 'minigame', 'minigames', 'minigame collection')})
    aliases.update({'karaoke': ['Music'], 'quiz': ['Trivia'], 'quiz game': ['Trivia'],
                    'game show': ['Game Show'], 'digital tabletop': ['Board Game'],
                    'card and board': ['Board Game'], 'mahjong': ['Board Game'],
                    'card game video game': ['Card Game'], 'photography': ['Photography'],
                    'pub games': ['Pub Games'], 'versus fighting game': ['Fighting'],
                    'real time strategy': ['Strategy'], 'turn-based strategy rpg': ['Strategy', 'RPG'],
                    'puzzle-adventure': ['Puzzle', 'Adventure'], 'puzzle-platform': ['Puzzle', 'Platformer']})
    values_ = []
    for link in re.findall(r'\[\[([^\]]+)\]\]', field):
        values_.extend(link.split('|'))
    plain = parser.plain_wikitext(strip_source_notes(field))
    plain = re.sub(r'\{\{\s*(?:plainlist|flatlist|hlist|ubl|unbulleted list)\s*\|?', '', plain, flags=re.I).replace('}}', '')
    values_.extend(re.split(r'[,;\n|/]', plain))
    mapped, labels = [], []
    for value in values_:
        value = value.strip(" *#{}'")
        key = re.sub(r'\s+(?:video )?game$', '', value, flags=re.I).casefold()
        if key in aliases:
            labels.append(value)
            mapped.extend(aliases[key])
    return list(dict.fromkeys(labels)), list(dict.fromkeys(mapped))


BROAD_GENRE_TAGS = {'Action', 'Adventure', 'RPG', 'Strategy', 'Simulation', 'Fighting', 'Racing', 'Driving',
                    'Sports', 'Puzzle', 'Platformer', 'Shooter', 'Music', 'Party Game', 'Horror'}


def finalize_new_tags(game, quality, product):
    """Display proven annotations, retaining broad discovery mappings as history."""
    game['source'].setdefault('originalMappedTags', game.get('tags', [])[:])
    game['source'].setdefault('originalMappedGenres', game.get('genres', [])[:])
    raw_genre = product['box'].get('genre') or product['box'].get('genres') or ''
    literal_genres = quality.get('associatedFields', {}).get('genre', {}).get('values', [])
    mapped = list(dict.fromkeys(tag for genre in literal_genres for tag in source_genres(genre)[1]))
    broad = list(dict.fromkeys(tag for tag in literal_genres + mapped if tag in BROAD_GENRE_TAGS))
    evidence = quality.get('tagEvidence', [])
    core = [item['tag'] for item in evidence if item.get('sourceClassification') == 'Platform Fighter']
    proven = [item['tag'] for item in evidence]
    modes = [item['tag'] for item in quality.get('modes', [])]
    game['tags'] = list(dict.fromkeys(core + broad + proven + modes))
    game['genres'] = list(dict.fromkeys(literal_genres))
    game['categories'] = list(dict.fromkeys({'Singleplayer': 'Single-player', 'Multiplayer': 'Multi-player', 'Co-op': 'Co-op'}.get(tag, tag) for tag in modes))
    game['source']['genericGenreTagEvidence'] = {'sourceUrl': game['identityReview']['sourceUrl'],
                                                'revisionId': game['identityReview']['revisionId'],
                                                'sourceSha256': product['sha256'],
                                                'field': raw_genre, 'fieldSha256': hashlib.sha256(raw_genre.encode()).hexdigest(),
                                                'sourceGenreValues': literal_genres,
                                                'tags': broad,
                                                'basis': 'Broad genre parents of the source-established display genre labels. Hidden link-target classifications and original discovery mappings are not display proof. Styles, themes and extra mechanics require their own gameplay tag evidence.'}


def apply_established_fields(game, quality):
    game.setdefault('source', {}).setdefault('originalAssociatedFields', {field: game.get(field) for field in ('developer', 'publisher', 'franchise')})
    for field in ('developer', 'publisher', 'franchise'):
        associated = quality.get('associatedFields', {}).get(field, {})
        game[field] = ', '.join(associated['values']) if associated.get('status') == 'established' and associated.get('values') else None


EXTRA_GENRES = {
    'platform fighter': ['Platform Fighter', 'Fighting', 'Platformer'],
    'platform fighting': ['Platform Fighter', 'Fighting', 'Platformer'],
    'sim racing': ['Racing', 'Driving', 'Simulation'],
    'fitness video game': ['Fitness', 'Sports'],
    'snowboarding video game': ['Snowboarding', 'Sports'],
    'skateboarding video game': ['Skateboarding', 'Sports'],
    'baseball video game': ['Baseball', 'Sports'],
    'tennis video game': ['Tennis', 'Sports'],
    'golf video game': ['Golf', 'Sports'],
    'American football video game': ['Football (American)', 'Sports'],
    'ice hockey video game': ['Hockey', 'Sports'],
    'wrestling video game': ['Wrestling', 'Sports', 'Fighting'],
    'professional wrestling video game': ['Wrestling', 'Sports', 'Fighting'],
    'boxing video game': ['Sports', 'Fighting'],
    'volleyball video game': ['Sports'],
    'fishing video game': ['Fishing', 'Sports'],
    'vehicle simulation game': ['Simulation', 'Driving'],
    'combat racing game': ['Combat Racing', 'Racing', 'Vehicular Combat'],
    'racing game': ['Racing', 'Driving'],
    'racing video game': ['Racing', 'Driving'],
    'tactical role-playing video game': ['Tactical RPG', 'RPG', 'Turn-Based Tactics'],
    'turn-based role-playing game': ['RPG', 'Turn-Based Combat'],
    'dungeon crawl': ['Dungeon Crawler', 'RPG'],
    'dungeon crawler': ['Dungeon Crawler', 'RPG'],
    'monster-taming game': ['Creature Collector', 'RPG'],
    'virtual pet': ['Life Sim', 'Simulation'],
    'virtual pet video game': ['Life Sim', 'Simulation'],
    'pet simulation game': ['Life Sim', 'Simulation'],
    'pet simulation video game': ['Life Sim', 'Simulation'],
    'god game': ['God Game', 'Simulation'],
    'art game': ['Experimental'],
    'educational video game': ['Education'],
    'educational game': ['Education'],
    'trivia game': ['Trivia'],
    'board video game': ['Board Game'],
    'board game': ['Board Game'],
    'card video game': ['Card Game'],
    'digital card game': ['Card Game'],
    'interactive fiction': ['Interactive Fiction', 'Story Rich'],
    'dating sim': ['Dating Sim', 'Simulation'],
    'romance game': ['Romance'],
    'pinball video game': ['Pinball'],
    'light gun shooter': ['Shooter', 'Action'],
    'light-gun shooter': ['Shooter', 'Action'],
    'light gun game': ['Shooter', 'Action'],
    'run and gun': ['Shoot Em Up', 'Action'],
    'scrolling shooter': ['Shoot Em Up', 'Action'],
    'vertical scrolling shooter': ['Shoot Em Up', 'Action'],
    'horizontal scrolling shooter': ['Shoot Em Up', 'Action'],
    'multidirectional shooter': ['Shoot Em Up', 'Action'],
    'bullet hell': ['Bullet Hell', 'Shoot Em Up', 'Action'],
    'fixed shooter': ['Shoot Em Up', 'Action'],
    'isometric video game': ['Isometric'],
    'maze video game': ['Puzzle'],
    'maze game': ['Puzzle'],
    'falling block puzzle game': ['Puzzle'],
    'tile-matching video game': ['Match 3', 'Puzzle'],
    'puzzle game': ['Puzzle'],
    'collectible card video game': ['Card Game'],
    'turn-based tactics': ['Turn-Based Tactics', 'Strategy'],
    'table tennis video game': ['Sports'],
    'futuristic racing game': ['Racing', 'Driving', 'Sci-fi'],
    'chess video game': ['Chess', 'Board Game', 'Strategy'],
    'driving video game': ['Driving'],
    'isometric platformer': ['Isometric', 'Platformer'],
    'winter sports video game': ['Sports'],
    'tower defense': ['Tower Defense', 'Strategy'],
    'turn-based Japanese role-playing game': ['JRPG', 'RPG', 'Turn-Based Combat'],
}
TAXONOMY = {**GENRES, **EXTRA_GENRES}
# Exact genre phrases from a published identity description may fill a missing
# P136 statement. Never inspect the title or generate game-specific attributes.
DESCRIPTION_GENRES = {
    'real-time pet simulation video game': ['Life Sim', 'Simulation'],
    'pet simulation video game': ['Life Sim', 'Simulation'],
    'life simulation video game': ['Life Sim', 'Simulation'],
    'racing video game': ['Racing', 'Driving'],
    'platform video game': ['Platformer'],
    'platform game': ['Platformer'],
    'fighting video game': ['Fighting', 'Action'],
    'fighting game': ['Fighting', 'Action'],
    'puzzle video game': ['Puzzle'],
    'role-playing video game': ['RPG'],
    'action role-playing video game': ['Action RPG', 'RPG', 'Action'],
    'tactical role-playing video game': ['Tactical RPG', 'RPG', 'Turn-Based Tactics'],
    'action-adventure video game': ['Action-Adventure', 'Adventure', 'Action'],
    'first-person shooter video game': ['FPS', 'Action'],
    'third-person shooter video game': ['Third-Person Shooter', 'Action'],
    'rhythm video game': ['Rhythm', 'Music'],
    'sports video game': ['Sports'],
    'party video game': ['Party Game', 'Multiplayer'],
}
NON_GAME = re.compile(r'\b(expansion pack|downloadable content|season pass|video game compilation|video game series|video game franchise|series of video games)\b', re.I)
MULTI_GAME_INTRO = re.compile(r'\b(?:are|were)\s+(?:(?:a\s+)?(?:pair|series|collection|compilation)\s+of|two|three|four)\b.{0,140}\b(?:video\s+)?games\b', re.I)
ARCADE_PLATFORM = re.compile(r'\b(?:arcade|Nintendo\s+VS\.?\s*(?:System)?|PlayChoice(?:-10)?|Nintendo Super System|NAOMI|Atomiswave|Sega\s+(?:Model\s+[123]|ST-V))\b', re.I)
EXPLICIT_REVIEW_HOLDS = {
    'Q2884198': {'reason': 'The Genesis and SNES game was cancelled; its first official release is inside a 2026 compilation, not a standalone original-console launch.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Barbie:_Vacation_Adventure'},
    'Q3013049': {'reason': 'The Game Boy Advance title was developed separately from the GameCube and PlayStation 2 versions under the same name; hold the combined identity.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/The_Adventures_of_Jimmy_Neutron_Boy_Genius:_Attack_of_the_Twonkies'},
    'Q2933418': {'reason': 'The console release is described as a port of TV Sports: Baseball for home computers, so it does not establish a console-only game.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Cal_Ripken_Jr._Baseball'},
    'Q3276282': {'reason': 'The article relates the 1996 Mega Drive revision to separate Game Gear, PC Engine and original MSX/PC-98 games; the platform scope needs a distinct source identity before a console-only count.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Mad%C5%8D_Monogatari_I'},
    'Q3334369': {'reason': 'The article distinguishes a 1993 Game Boy quarterback challenge from a new 1994 multiplatform game under the same title.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/NFL_Quarterback_Club_(video_game)'},
    'Q3421556': {'reason': 'The Game Boy Color version is identified as a separately developed game alongside the Dreamcast, PlayStation and Nintendo 64 releases; this aggregated identity needs review.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Ready_2_Rumble_Boxing'},
    'Q3772780': {'reason': 'The Game Boy release is a port of the 1985 MSX computer game Gojira-kun, so it is not console-only.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Godzilla_(1990_video_game)'},
    'Q3476003': {'reason': 'The source explicitly identifies two different 1995 games under one title, with distinct Sega Genesis and SNES gameplay.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Scooby-Doo_Mystery'},
    'Q3476647': {'reason': 'The source says the Game Boy release is completely different from the SNES and Genesis game; hold this aggregate identity.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/SeaQuest_DSV_(video_game)'},
    'Q5104837': {'reason': 'The article identifies the Game Gear title as a remake of Choplifter II rather than the SNES Choplifter III game.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Choplifter_III'},
    'Q5304288': {'reason': 'The article describes an entirely different Game Boy Advance game from the PlayStation 2, Xbox and GameCube game under this title.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Dr._Muto'},
    'Q5508636': {'reason': 'This is a compilation of minigames and the source reports an MS-DOS release of a redeveloped version.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Fun_%27n_Games'},
    'Q7580026': {'reason': 'The Game Boy game is a localized port of the prior NES game M.C. Kids rather than a new installment.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Spot:_The_Cool_Adventure'},
    'Q7880194': {'reason': 'The source explicitly describes two distinct UFC games, separating the home-console version from the Game Boy Color game.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Ultimate_Fighting_Championship_(video_game)'},
    'Q1090190': {'reason': 'One entity/article combines materially different NES and Game Boy games; hold until distinct source identities can represent them separately.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/F-1_Race'},
    'Q1773728': {'reason': 'Reported Windows Steam port; absent PC claim in the primary entity cannot establish console-only status.',
                  'sourceUrl': 'https://store.steampowered.com/app/2086370/?l=english'},
    'Q1760261': {'reason': 'Historical Windows/macOS/Linux Steam release, even though the store release was later delisted.',
                  'sourceUrl': 'https://store.steampowered.com/app/71118/Landstalker_The_Treasures_of_King_Nole/'},
    'Q1923897': {'reason': 'Included in the PC/Steam Cowabunga Collection; collection membership is a reported PC release.',
                  'sourceUrl': 'https://www.konami.com/games/eu/en/topics/16531/'},
    'Q1343411': {'reason': 'Included in the PC/Steam Cowabunga Collection; collection membership is a reported PC release.',
                  'sourceUrl': 'https://www.konami.com/games/eu/en/topics/16531/'},
    'Q2014577': {'reason': 'Article/entity aggregates 2007 original and substantial 2016 Leifthrasir remake; hold until source identities and platform scope are separated.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Odin_Sphere'},
    'Q2627892': {'reason': 'Article/entity aggregates the Nintendo DS original with the ground-up Innocence R Vita remake; hold until source identities and platform scope are separated.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Tales_of_Innocence'},
    'Q2708114': {'reason': 'One record combines distinct Eurocom Wii/Reloaded and n-Space Nintendo DS games; official Activision sources identify separate developers.',
                  'sourceUrl': 'https://investor.activision.com/static-files/adca16ef-9dcc-4043-8a3d-db7717723d9c',
                  'additionalSourceUrl': 'https://investor.activision.com/static-files/a9435111-ee63-468d-9c7d-84f20115e24f'},
    'Q5183253': {'reason': 'A compilation of the first two Crazy Taxi games, rather than a distinct installment.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Crazy_Taxi:_Fare_Wars'},
    'Q3020568': {'reason': 'A fighting-game compilation/collection of two previous installments, rather than a distinct game.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Dead_or_Alive_Ultimate'},
    'Q3091513': {'reason': 'Reported PC re-release in the Battle Network Legacy Collection; hold pending full external collection provenance.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Mega_Man_Battle_Network_3'},
    'Q3091522': {'reason': 'Reported PC re-release in the Battle Network Legacy Collection; hold pending full external collection provenance.',
                  'sourceUrl': 'https://en.wikipedia.org/wiki/Mega_Man_Battle_Network_4'},
    'Q610749': {'reason': 'Mega Man 7 is included in the PC Legacy Collection 2 (games 7–10).',
                'sourceUrl': 'https://megaman.capcom.com/mmlc2.html', 'additionalSourceUrl': 'https://store.steampowered.com/app/743890/'},
    'Q2609107': {'reason': 'Battle Network 1 is included in the PC Legacy Collection Vol. 1 (games 1–3).',
                 'sourceUrl': 'https://store.steampowered.com/app/1798010/'},
    'Q2452447': {'reason': 'Star Force is included in the released PC Legacy Collection; the publisher lists all seven versions as available.',
                 'sourceUrl': 'https://us-store.captown.capcom.com/blogs/news/0000007', 'additionalSourceUrl': 'https://store.steampowered.com/app/3500390/'},
    'Q3234598': {'reason': 'Star Force 2 is included in the released PC Legacy Collection; the publisher lists all seven versions as available.',
                 'sourceUrl': 'https://us-store.captown.capcom.com/blogs/news/0000007', 'additionalSourceUrl': 'https://store.steampowered.com/app/3500390/'},
    'Q2563041': {'reason': 'Castlevania: The Adventure is included in the PC Anniversary Collection publisher title list.',
                 'sourceUrl': 'https://www.konami.com/games/us/en/topics/1254/'},
    'Q2562585': {'reason': "Castlevania II: Belmont's Revenge is included in the PC Anniversary Collection publisher title list.",
                 'sourceUrl': 'https://www.konami.com/games/us/en/topics/1254/'},
    'Q3312139': {'reason': 'One article/entity combines several materially different Taz-Mania games with different developers and hardware-specific gameplay.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/Taz-Mania_(video_game)'},
    'Q2724297': {'reason': 'One entity aggregates two separately released episodes and a later bundle; hold until distinct source identities represent the individual releases.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/One_Piece:_Unlimited_Cruise'},
    'Q3190158': {'reason': 'One entity combines materially different SNES and Game Boy games, with different objectives and gameplay.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/Jurassic_Park_2:_The_Chaos_Continues'},
    'Q2909728': {'reason': 'Ordinary port/repackaging of a previously released game; not a distinct installment for this expansion.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/Bomberman_Party_Edition'},
    'Q2639874': {'reason': 'Operation C is included in the PC Contra Anniversary Collection publisher title list.',
                 'sourceUrl': 'https://www.konami.com/games/50th/ac/contra/asia/en/'},
    'Q6754192': {'reason': 'Mappy-Land is included in Namco Museum Archives, whose publisher lists PC release and constituent games.',
                 'sourceUrl': 'https://en.bandainamcoent.eu/namco-museum/news/namco-museum-archives-coming-june-18th'},
    'Q4049949': {'reason': 'Splatterhouse: Wanpaku Graffiti is included in Namco Museum Archives, whose publisher lists PC release and constituent games.',
                 'sourceUrl': 'https://en.bandainamcoent.eu/namco-museum/news/namco-museum-archives-coming-june-18th'},
    'Q11319330': {'reason': 'Tetris Battle Gaiden is explicitly included in the released PC Tetris Forever collection.',
                  'sourceUrl': 'https://store.steampowered.com/app/3180240/Tetris_Forever/', 'additionalSourceUrl': 'https://www.digitaleclipse.com/games/tetrisforever'},
    'Q1300810': {'reason': 'The original PlayStation Special Forces is emulated in Mortal Kombat Legacy Kollection; publisher confirms PC has the same content.',
                 'sourceUrl': 'https://www.digitaleclipse.com/media/mortal-kombat-legacy-kollection-launch-faq'},
    'Q1300673': {'reason': 'The original PlayStation Mortal Kombat Mythologies: Sub-Zero is emulated in Legacy Kollection; publisher confirms PC has the same content.',
                 'sourceUrl': 'https://www.digitaleclipse.com/media/mortal-kombat-legacy-kollection-launch-faq'},
    'Q2447854': {'reason': 'The 2001 PlayStation and Game Boy Color Toy Story Racer versions are included in Retro Roundup, released for Windows on October 15, 2026.',
                 'sourceUrl': 'https://store.steampowered.com/app/4049170/DisneyPixar_Toy_Story_Retro_Roundup/',
                 'additionalSourceUrl': 'https://atari.com/products/toy-story-retro-roundup-1'},
}
PC_COLLECTION_HOLDS = [
    ('Teenage Mutant Ninja Turtles: The Cowabunga Collection', ['Q1923897', 'Q1343411', 'Q646691', 'Q936786', 'Q2704951'], 'https://www.konami.com/games/eu/en/topics/16531/'),
    ('Mega Man Battle Network Legacy Collection', ['Q2609107', 'Q3091529', 'Q3091513'], 'https://store.steampowered.com/app/1798010/'),
    ('Mega Man Battle Network Legacy Collection Vol. 2', ['Q3091522', 'Q2877093', 'Q3180498'], 'https://store.steampowered.com/app/1798020/'),
    ('Mega Man Star Force Legacy Collection', ['Q2452447', 'Q3234598', 'Q4919855'], 'https://us-store.captown.capcom.com/blogs/news/0000007'),
    ('Mega Man Legacy Collection 2', ['Q610749', 'Q2302721', 'Q1925357', 'Q2311673'], 'https://megaman.capcom.com/mmlc2.html'),
    ('Mega Man Zero/ZX Legacy Collection', ['Q2484133', 'Q2712856', 'Q3042524', 'Q2421937', 'Q2319030', 'Q2452472'], 'https://store.steampowered.com/app/999020/Mega_Man_ZeroZX_Legacy_Collection/'),
    ('Castlevania Anniversary Collection', ['Q1043375', 'Q2321832', 'Q2321818', 'Q389254', 'Q2421926', 'Q4033647', 'Q2563041', 'Q2562585'], 'https://www.konami.com/games/us/en/topics/1254/'),
    ('Castlevania Advance Collection', ['Q2562228', 'Q2698085', 'Q2291309', 'Q2607689'], 'https://www.konami.com/games/us/en/topics/1805/'),
    ('Castlevania Dominus Collection', ['Q2287853', 'Q2287900', 'Q2452886', 'Q2247931'], 'https://www.konami.com/games/us/en/topics/2611/'),
    ("Capcom Beat 'Em Up Bundle", ['Q1141946', 'Q2568609', 'Q1985746', 'Q3198012', 'Q1045002', 'Q2862348', 'Q2891790'], 'https://us-store.captown.capcom.com/products/1340551-us'),
    ('Ganbare Goemon Dai Shugou!', ['Q2882143', 'Q5412547', 'Q5520537'], 'https://www.konami.com/games/goemon/index.php'),
    ('NEOGEO POCKET COLOR SELECTION Vol. 1 Steam Edition', ['Q7391854', 'Q3282619'], 'https://store.steampowered.com/app/1586350/NEOGEO_POCKET_COLOR_SELECTION_Vol_1_Steam_Edition/'),
]
for collection, qids, source_url in PC_COLLECTION_HOLDS:
    for qid in qids:
        EXPLICIT_REVIEW_HOLDS[qid] = {'reason': 'Underlying game is included in a reported PC collection; native PC release counts even when the individual game has no separate Steam app.',
                                     'collection': collection, 'sourceUrl': source_url}
SOURCE_PLATFORM_CORRECTIONS = {
    'Q1054951': {'platforms': ['Xbox'], 'reason': 'Exact source article reports Xbox-only release; proposed PlayStation 2 port was never released.'},
    'Q2000432': {'platforms': ['PlayStation'], 'reason': 'Exact source is the 1997 PlayStation fighting game; the PSP title is a distinct 2004 game referenced by a hatnote.'},
    'Q15096795': {'platforms': ['PlayStation 3'], 'reason': 'Exact source article and platform infobox report PlayStation 3 only; the Wikidata PSP claim is unsupported by this identity.'},
}
SOURCE_NAME_CORRECTIONS = {
    'Q2101882': {'name': 'Def Jam: Fight for NY', 'sourceUrl': 'https://en.wikipedia.org/wiki/Def_Jam:_Fight_for_NY',
                 'reason': 'The generic Wikidata label truncates the exact source article and infobox game identity; reviewed correction applies only to this stable QID.'},
}
SOURCE_YEAR_CORRECTIONS = {'Q2906989': 1995, 'Q3060763': 1992, 'Q2397143': 1995, 'Q2757541': 1993}
SOURCE_PRODUCT_SCOPES = {
    'Q3099452': {'kind': 'expanded game with original modes',
                 'contentFocus': 'The new RPG Quest Mode and head-to-head battle mode distinguish Gauntlet IV from its included port of the original arcade game.',
                 'adaptedContent': 'A four-player port of the original Gauntlet arcade game.',
                 'definition': 'One expanded console game is counted for its original modes; the bundled arcade port is not counted as a second original title.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/Gauntlet_IV'},
    'Q3482220': {'kind': 'expanded game with original scenarios',
                 'contentFocus': 'Books 3 and 4 are new exclusive scenarios continuing the adapted stories.',
                 'adaptedContent': 'Books 1 and 2 adapt Shining Force Gaiden and Shining Force Gaiden II.',
                 'definition': 'One expanded game is counted for its substantial original scenarios; the adapted Game Gear games are not counted again as new titles.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/Shining_Force_CD'},
    'Q3120589': {'kind': 'original adventure with bundled prior game',
                 'contentFocus': 'The new side-scrolling single-player Judgment beat-em-up campaign.',
                 'bundledPriorGame': 'Guilty Gear X2 #Reload',
                 'definition': 'The new Judgment campaign is the console-only title counted here; the bundled existing fighting game is not counted as another game or used to infer campaign mechanics.',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/Guilty_Gear_Judgment'},
}
AUXILIARY_HARDWARE_COMPATIBILITY = {
    'WiiWare': ['Wii'],
    'DSiWare': ['Nintendo DSi', 'Nintendo 3DS', 'New Nintendo 3DS'],
    'Nintendo e-Reader': ['Game Boy Advance'],
    'PlayStation VR': ['PlayStation 4'],
    'PlayStation VR2': ['PlayStation 5'],
}
STEAM_TITLE_ALLOW_OVERRIDES = {
    ('Q1322309', 3032240): {'consoleYear': 2007, 'pcYear': 2024,
                           'sourceUrl': 'https://en.wikipedia.org/wiki/Warhawk_(2007_video_game)',
                           'pcSourceUrl': 'https://store.steampowered.com/app/3032240/',
                           'reason': 'The 2007 Incognito/Sony PlayStation 3 game is a different source identity from the 2024 Rusty Pixels PC renovation of the 1986 Commodore 64 game.'},
    ('Q2191335', 3032240): {'consoleYear': 1995, 'pcYear': 2024,
                           'sourceUrl': 'https://en.wikipedia.org/wiki/Warhawk_(1995_video_game)',
                           'pcSourceUrl': 'https://store.steampowered.com/app/3032240/',
                           'reason': 'The 1995 SingleTrac/Sony PlayStation game is a different source identity from the 2024 Rusty Pixels PC renovation of the 1986 Commodore 64 game.'},
}
_STEAM_REFERENCE = None
MECHANIC_RULES = [
    ('3d-platforming', r'\b(?:3[- ]?D|three[- ]dimensional)\s+(?:platformer|platform(?:ing|\s+(?:video\s+)?game))\b', ['3D Platformer', 'Platformer', '3D']),
    ('2d-platforming', r'\b(?:2[- ]?D|two[- ]dimensional)\s+(?:platformer|platform(?:ing|\s+(?:video\s+)?game))\b', ['2D Platformer', 'Platformer', '2D']),
    ('skating', r'\b(?:skating|rollerblading|roller[- ]skat(?:es?|ers?)|inline[- ]skat(?:es?|ers?))\b', ['Skating']),
    ('skateboarding', r'\bskateboarding\s+(?:(?:video\s+)?game|tricks?|courses?)\b', ['Skateboarding']),
    ('parkour', r'\bparkour\b', ['Parkour']),
    ('turn-based-combat', r'\bturn[- ]based\s+(?:tactical\s+)?(?:combat|battles?|fighting)\b', ['Turn-Based Combat']),
    ('tennis', r'\btennis\s+(?:(?:video\s+)?game|matches?|courts?|rackets?|balls?)\b', ['Tennis']),
    ('basketball', r'\bbasketball\s+(?:(?:video\s+)?game|matches?|courts?)\b', ['Basketball']),
    ('baseball', r'\bbaseball\s+(?:(?:(?:sports|video)\s+)?game|matches?|fields?|rules)\b', ['Baseball']),
    ('soccer', r'\b(?:association football(?:/soccer)?|soccer)\s+(?:video\s+)?game\b', ['Football (Soccer)', 'Sports']),
    ('snowboarding', r'\bsnowboarding\s+(?:(?:video\s+)?game|races?|courses?|events?)\b', ['Snowboarding']),
    ('fitness', r'\b(?:fitness|exergaming)\s+(?:video\s+)?game\b', ['Fitness']),
    ('3d-fighting', r'\b(?:3[- ]?D|three[- ]dimensional)\s+fighting\s+(?:video\s+)?game\b', ['3D Fighter', 'Fighting', '3D']),
    ('2d-fighting', r'\b(?:2[- ]?D|two[- ]dimensional)\s+fighting\s+(?:video\s+)?game\b', ['2D Fighter', 'Fighting', '2D']),
]
MECHANIC_NEGATION_OR_COMPARISON = re.compile(r'\b(?:not|without|lacks?|unlike|compared|rather than|instead of|whereas|similar to|resembles?|resembling|reminiscent of|in contrast|as opposed to|inspired by|as with|in the same way as|in the vein of|mimicked|the other|another game|a separate game|its predecessor|its successor|the sequel|like)\b', re.I)
CENTRAL_SPORT_RULES = {'tennis', 'basketball', 'baseball', 'soccer', 'snowboarding', 'skateboarding'}
NON_CONSOLE_TEXT = r'(?:Microsoft Windows|Windows|Linux|macOS|Macintosh|Android|iOS|personal computers?|PCs?(?![- ](?:Engine|FX)\b)|mobile|Steam|GOG(?:\.com)?)'
PORT_TEXT = re.compile(r'(?:\b(?:port(?:ed)?|remaster(?:ed)?|re-?releas(?:ed|e)|version|available|released|collection)\b.{0,150}\b' + NON_CONSOLE_TEXT + r'\b|\b' + NON_CONSOLE_TEXT + r'\b.{0,150}\b(?:port(?:ed)?|remaster(?:ed)?|re-?releas(?:ed|e)|version|available|released|collection)\b)', re.I)
CORE_COUNTERPART = re.compile(r'\b(?:remaster(?:ed)?|compilation|collections?|antholog(?:y|ies)|bundl(?:e|ed))\b', re.I)
NON_CONSOLE_COUNTERPART = re.compile(r'\b' + NON_CONSOLE_TEXT + r'\b', re.I)
ARCADE_RELEASE_TEXT = re.compile(r'\barcade\s+(?:versions?|releases?|ports?|cabinets?|hardware)\b|'
                                 r'\b(?:released|ported|published|launched)\b[^.!?\n]{0,75}\b(?:for|in|to|from)\s+(?:the\s+)?arcades?\b|'
                                 r'\boriginally\b[^.!?\n]{0,40}\barcade\s+(?:video\s+)?game\b', re.I)
# This exact revision describes an announced Windows port that never shipped.
# The exception is bound to the full article, not a generic cancellation phrase:
# changed evidence, identities, revisions, or additional scanner matches fail closed.
REVIEWED_PORT_EXCLUSIONS = {
    'Q2292272': {
        'sourceUrl': 'https://en.wikipedia.org/wiki/Skies_of_Arcadia',
        'revisionId': 1378965972,
        'fullTextSha256': 'bcc4a44ada889dd4d482cd1c047e2db925e6f04ccce4cd2a0c0b2a331966563d',
        'scannerMatches': ['port for Windows'],
        'sourceExcerpts': [
            'A port for Windows was announced in early 2004, but never released.',
            'In addition to the cancelled PlayStation 2 and PC releases a sequel was considered by Sega in the early 2000s, but did not begin full production.',
        ],
        'reason': 'Both retained source statements explicitly describe cancelled or never-released plans; they do not report an actual PC release.',
    },
}


def review_article_ports(qid, wiki, full_text, full_hash):
    """Keep unresolved scanner matches and retain narrowly reviewed exclusions."""
    indicators = list(dict.fromkeys(match.group(0) for pattern in (PORT_TEXT, ARCADE_RELEASE_TEXT) for match in pattern.finditer(full_text)))
    # A differently named PC collection/remaster may contain the same playable
    # core while not being a native port of this exact original edition. Such a
    # release still prevents console exclusivity. Co-occurrence only queues a
    # source review; it never assigns the other product's release hardware.
    for paragraph in re.split(r'\n+', full_text):
        if CORE_COUNTERPART.search(paragraph) and NON_CONSOLE_COUNTERPART.search(paragraph):
            indicator = 'possible non-console core-game counterpart: ' + paragraph.strip()
            if indicator not in indicators:
                indicators.append(indicator)
    reviewed = REVIEWED_PORT_EXCLUSIONS.get(qid)
    path = ROOT / 'scripts/console-expansion-3-reviews.json'
    if path.exists():
        matches = [entry for entry in json.loads(path.read_text()).get('portExclusions', []) if entry.get('wikidataId') == qid]
        if (len(matches) == 1 and matches[0].get('reason') and matches[0].get('scannerMatches')
                and matches[0].get('sourceExcerpts') and matches[0].get('sources')
                and all(isinstance(value, str) and value for key in ('scannerMatches', 'sourceExcerpts') for value in matches[0][key])
                and all(source.get('basis') and str(source.get('url', '')).startswith('https://') for source in matches[0]['sources'])):
            reviewed = matches[0]
    if not reviewed or not (
        wiki.get('wikidataId') == qid
        and wiki.get('sourceUrl') == reviewed['sourceUrl']
        and wiki.get('lastRevisionId') == reviewed['revisionId']
        and wiki.get('platformEvidenceRevisionId') == reviewed['revisionId']
        and full_hash == reviewed['fullTextSha256']
        and hashlib.sha256(full_text.encode()).hexdigest() == reviewed['fullTextSha256']
        and all(excerpt in full_text for excerpt in reviewed['sourceExcerpts'])
    ):
        return indicators, []
    excluded = [indicator for indicator in indicators if indicator in reviewed['scannerMatches']]
    unresolved = [indicator for indicator in indicators if indicator not in reviewed['scannerMatches']]
    exclusions = [{**reviewed, 'excludedScannerMatches': excluded}] if excluded else []
    return unresolved, exclusions


def title_key(value):
    return ''.join(character for character in unicodedata.normalize('NFKC', value).casefold() if character.isalnum())


def base_title_key(value):
    value = re.sub(r'\b(?:game of the year|goty|definitive|complete|ultimate|deluxe|anniversary|enhanced|special|legendary|remastered|remaster|director.s cut|edition|HD)\b', ' ', value, flags=re.I)
    return title_key(value)


def read_baseline(path):
    with gzip.open(path, 'rt', encoding='utf-8') as source:
        data = json.load(source)
    return data['games'] if isinstance(data, dict) else data


def steam_reference():
    """Conservative review index over the entire pinned local Steam corpus.

    A title hit causes a hold, never a guessed identity merge. An exact explicit
    source-backed exception can distinguish unrelated games with the same name.
    """
    global _STEAM_REFERENCE
    if _STEAM_REFERENCE is not None:
        return _STEAM_REFERENCE
    path = ROOT / '.cache' / 'games.sqlite'
    full, prefix = {}, {}
    reference = {'sourceUrl': 'https://huggingface.co/datasets/FronkonGames/steam-games-dataset',
                 'available': path.exists(), 'definition': 'All normalized games in the pinned local Steam corpus, not only the published popularity-selected catalog. Exact normalized title/edition or one full title against the other colon prefix triggers review, never a merge.'}
    if path.exists():
        with sqlite3.connect(f'file:{path}?mode=ro', uri=True) as connection:
            signature = connection.execute("SELECT value FROM metadata WHERE key='import_signature'").fetchone()
            reference['importSignature'] = signature[0] if signature else None
            count = 0
            for appid, payload in connection.execute('SELECT steam_id,payload FROM games'):
                game = json.loads(payload)
                if not game.get('platforms'):
                    continue
                row = {'steamId': appid, 'name': game['name'], 'year': game.get('year'),
                       'platforms': game.get('platforms'), 'sourceUrl': f'https://store.steampowered.com/app/{appid}/'}
                full.setdefault(base_title_key(game['name']), []).append(row)
                if ':' in game['name']:
                    prefix.setdefault(base_title_key(game['name'].split(':', 1)[0]), []).append(row)
                count += 1
            reference['gameCount'] = count
    _STEAM_REFERENCE = (full, prefix, reference)
    return _STEAM_REFERENCE


def steam_title_matches(name, index):
    full, prefix, _ = index
    key = base_title_key(name)
    matches = {row['steamId']: row for row in full.get(key, []) + prefix.get(key, [])}
    if ':' in name:
        # Do not compare prefix against prefix: that confuses ordinary franchise
        # siblings. At least one entire normalized title must match.
        for row in full.get(base_title_key(name.split(':', 1)[0]), []):
            matches[row['steamId']] = row
    return list(matches.values())


def source_mechanic_tags(wiki):
    """Map narrow explicit mechanics in source gameplay prose, with excerpts.

    Plot, production and review text cannot establish mechanics. Sentences with
    negation/comparison markers fail closed so another game's feature is not
    mistaken for an assertion about this game. No title or artwork is read.
    """
    passages = [('Introduction', wiki.get('introductionText') or '')]
    passages += [(section.get('heading') or 'Gameplay', section.get('text') or '')
                 for section in wiki.get('sections', []) if section.get('kind') == 'gameplay']
    found = {}
    for heading, passage in passages:
        for sentence in re.split(r'(?<=[.!?])\s+|\n+', passage):
            if MECHANIC_NEGATION_OR_COMPARISON.search(sentence):
                continue
            for rule, pattern, tags in MECHANIC_RULES:
                if rule in CENTRAL_SPORT_RULES and heading.casefold() not in {'introduction', 'gameplay'}:
                    continue
                if re.search(r'\b(?:mini[- ]?games?|bonus games?|side activities)\b', sentence, re.I):
                    continue
                match = re.search(pattern, sentence, re.I)
                if not match or rule in found:
                    continue
                start = max(0, match.start() - 100)
                end = min(len(sentence), match.end() + 180)
                found[rule] = {'rule': rule, 'tags': tags[:], 'sourceUrl': wiki.get('sourceUrl'),
                               'revisionId': wiki.get('lastRevisionId'), 'section': heading,
                               'sourceExcerpt': sentence[start:end],
                               'definition': 'Exact phrase in attributed source introduction/gameplay; comparison and negation sentences excluded.'}
    return list(found.values())


def load_entities(cache):
    result = {}
    for path in sorted((cache / 'entities').glob('*.json')):
        for qid, entity in json.loads(path.read_text()).get('entities', {}).items():
            previous = result.get(qid)
            if previous is None or entity.get('lastrevid', 0) > previous.get('lastrevid', 0):
                result[qid] = entity
    return result


def load_discovery(cache):
    main = cache / 'discovery-corrected.json'
    if not main.exists():
        main = cache / 'discovery.json'
    additional = ['discovery-seeds.json', 'discovery-sega.json', 'discovery-subtypes.json',
                  'discovery-missing-platforms.json', 'discovery-missing-platforms-subtypes.json',
                  'discovery-untyped-missing-platforms.json', 'discovery-added-hardware.json']
    paths = [main] + [cache / name for name in additional if (cache / name).exists()]
    merged = {}
    for path in paths:
        for row in json.loads(path.read_text())['results']['bindings']:
            qid = row['game']['value'].rsplit('/', 1)[-1]
            merged[qid] = row
    return sorted(merged.values(), key=lambda row: (-int(row['sitelinks']['value']), row['game']['value'])), paths


def acquire_seed_entities(cache, seed_path):
    if not seed_path.exists() or (cache / 'STOP').exists():
        return
    config = json.loads(seed_path.read_text())
    titles = config.get('titles', [])
    if not titles:
        return
    digest = hashlib.sha256('|'.join(titles).encode()).hexdigest()[:20]
    params = {'action': 'wbgetentities', 'sites': 'enwiki', 'titles': '|'.join(titles),
              'props': 'info|labels|descriptions|claims|sitelinks', 'languages': 'en|mul', 'format': 'json'}
    data = fetch('https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode(params), cache / 'entities' / f'seeds-{digest}.json')
    rows, seeds = [], []
    for qid, entity in data.get('entities', {}).items():
        title = entity.get('sitelinks', {}).get('enwiki', {}).get('title')
        if not qid.startswith('Q') or not title:
            continue
        rows.append({'game': {'type': 'uri', 'value': 'http://www.wikidata.org/entity/' + qid},
                     'sitelinks': {'type': 'literal', 'value': str(len(entity.get('sitelinks', {})))}})
        seeds.append({'wikidataId': qid, 'wikipediaTitle': title,
                      'sourceUrl': 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(title.replace(' ', '_')),
                      'selection': config['definition'],
                      'audienceEvidence': {'method': 'Complete all-sites entity sitelink-list length returned by wbgetentities, not an editorial estimate.',
                                           'count': len(entity.get('sitelinks', {})), 'revision': entity.get('lastrevid'),
                                           'sourceUrl': 'https://www.wikidata.org/wiki/' + qid}})
    (cache / 'discovery-seeds.json').write_text(json.dumps({'definition': config['definition'], 'seeds': seeds, 'results': {'bindings': rows}}, ensure_ascii=False, indent=2) + '\n')


def load_labels(cache, entities):
    result = {}
    # Reuse the original open catalog's cached taxonomy labels without requests.
    for path in sorted((ROOT / '.cache' / 'wikidata').glob('*.json')):
        for qid, entity in json.loads(path.read_text()).get('entities', {}).items():
            if english_label(entity):
                result[qid] = {'labels': entity.get('labels', {})}
    for path in [cache / 'platform-labels.json', cache / 'related-labels.json']:
        if path.exists():
            result.update(json.loads(path.read_text()))
    for path in sorted((cache / 'related-labels').glob('*.json')):
        for qid, entity in json.loads(path.read_text()).get('entities', {}).items():
            if english_label(entity):
                result[qid] = {'labels': entity.get('labels', {})}
    result.update({qid: {'labels': entity.get('labels', {})} for qid, entity in entities.items() if english_label(entity)})
    return result


def prepare_source_acquisition(cache, baseline, output, *, include_platform_disagreements=False):
    """Skip frozen successes and cache-proven wrong-identity redirects offline."""
    if output.name in {'console-expansion.json', 'console-expansion-3.json'}:
        raise ValueError('A source acquisition plan cannot overwrite a published cohort')
    entities = load_entities(cache)
    labels = load_labels(cache, entities)
    discovery, _ = load_discovery(cache)
    discovered = {row['game']['value'].rsplit('/', 1)[-1] for row in discovery}
    existing = {game.get('externalIds', {}).get('wikidata') for game in baseline}
    wanted = {}
    for qid, entity in entities.items():
        title = entity.get('sitelinks', {}).get('enwiki', {}).get('title')
        classification = classify_platforms([english_label(labels.get(value, {})) or value for value in ids(entity, 'P400')])
        status = classification['status']
        disagreement = include_platform_disagreements and bool(classification['consolePlatforms'])
        if ((qid not in discovered and not disagreement) or qid in existing or not title
                or (status not in {'reported-console-only', 'missing'} and not disagreement) or values(entity, 'P1733')):
            continue
        path = cache / 'wikipedia' / (qid + '.json')
        if path.exists():
            source = json.loads(path.read_text())
            if (source.get('wikidataId') == qid and source.get('sourceTextSha256') == hashlib.sha256(source.get('sourceText', '').encode()).hexdigest()
                    and source.get('artworkChecked') and source.get('platformEvidenceChecked') and source.get('narrativeSectionsChecked')
                    and source.get('extractorVersion') == 3 and source.get('fullText') and source.get('revisionWikitext')
                    and source.get('revisionWikitextSha256') == hashlib.sha256(source['revisionWikitext'].encode()).hexdigest()):
                continue
        wanted[title] = {'id': 'wikidata-' + qid, 'name': english_label(entity) or title,
                         'externalIds': {'wikidata': qid}, 'wikipediaTitle': title}
        if status not in {'reported-console-only', 'missing'}:
            wanted[title]['platformDisagreementResearch'] = {'reportedPlatformClassification': classification,
                                                            'wikidataRevision': entity.get('lastrevid'),
                                                            'definition': 'Research-only source acquisition. A conflicting structured platform is never silently discarded by production selection.'}
    holds = {}
    for path in sorted((cache / 'wikipedia/requests').glob('revision-art-platforms-v1-*.json'), key=lambda path: path.stat().st_mtime):
        raw = path.read_bytes()
        query = json.loads(raw).get('query', {})
        aliases = {item['from']: item['to'] for item in query.get('normalized', []) + query.get('redirects', [])}
        pages = {page.get('title'): page for page in query.get('pages', {}).values()}
        for title in set(pages) | set(aliases):
            if title not in wanted:
                continue
            target, seen = title, set()
            while target in aliases and target not in seen:
                seen.add(target)
                target = aliases[target]
            page = pages.get(target)
            if not page:
                continue
            qid = wanted[title]['externalIds']['wikidata']
            actual = page.get('pageprops', {}).get('wikibase_item')
            if actual == qid and 'disambiguation' not in page.get('pageprops', {}):
                holds.pop(qid, None)
                continue
            holds[qid] = {'wikidataId': qid, 'expectedArticleTitle': title, 'returnedArticleTitle': target,
                          'returnedWikidataId': actual, 'revisionId': page.get('lastrevid'),
                          'sourceUrl': page.get('fullurl') or 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(target.replace(' ', '_')),
                          'responseCacheFilename': path.name, 'responseSha256': hashlib.sha256(raw).hexdigest(),
                          'basis': 'The exact Wikidata English sitelink resolves to a different page identity, a missing page or disambiguation. It cannot establish this product metadata.'}
    pending = [game for game in wanted.values() if game['externalIds']['wikidata'] not in holds]
    write_json_atomic(output, pending)
    write_json_atomic(cache / 'source-identity-holds.json', {'version': 1, 'checkedAt': AS_OF.isoformat(), 'entries': list(holds.values())})
    print(f'Wrote {len(pending):,} unresolved exact source requests; {len(holds):,} cached identity failures held; frozen valid sources skipped.', flush=True)
    return pending


def discover(cache):
    labels = json.loads((cache / 'platform-labels.json').read_text())
    console, excluded = [], []
    for qid, entity in labels.items():
        status = classify_platforms([english_label(entity) or qid])['status']
        if status == 'reported-console-only':
            console.append(qid)
        elif status == 'non-console':
            excluded.append(qid)
    query = '''SELECT DISTINCT ?game ?sitelinks ?article WHERE {
 VALUES ?console { ''' + ' '.join('wd:' + qid for qid in console) + ''' }
 ?game wdt:P400 ?console; wdt:P31 wd:Q7889; wikibase:sitelinks ?sitelinks.
 ?article schema:about ?game; schema:isPartOf <https://en.wikipedia.org/>.
 FILTER(?sitelinks >= 1)
 FILTER NOT EXISTS { ?game wdt:P400 ?other. VALUES ?other { ''' + ' '.join('wd:' + qid for qid in excluded) + ''' } }
} ORDER BY DESC(?sitelinks) ASC(?game) LIMIT 10000'''
    (cache / 'corrected-query.sparql').write_text(query)
    return fetch('https://query.wikidata.org/sparql?' + urllib.parse.urlencode({'query': query, 'format': 'json'}), cache / 'discovery-corrected.json')


def acquire(cache, baseline, limit):
    if (cache / 'STOP').exists():
        print('Acquisition stop marker exists; using cached evidence only.', flush=True)
        return
    if not any((cache / name).exists() for name in ['discovery-corrected.json', 'discovery.json']):
        discover(cache)
    discovery, _ = load_discovery(cache)
    existing = {game.get('externalIds', {}).get('wikidata') for game in baseline}
    entities = load_entities(cache)
    qids = [row['game']['value'].rsplit('/', 1)[-1] for row in discovery]
    wanted = [qid for qid in qids if qid not in existing and qid not in entities][:limit or None]
    lock = threading.Lock()
    last_request = [0.0]

    def get(chunk, props, folder):
        if (cache / 'STOP').exists():
            return {}
        digest = hashlib.sha256('|'.join(chunk).encode()).hexdigest()[:20]
        path = cache / folder / f'{digest}.json'
        if not path.exists():
            # At most two in flight, and no more than one request starts/second.
            with lock:
                delay = 1.1 - (time.monotonic() - last_request[0])
                if delay > 0:
                    time.sleep(delay)
                last_request[0] = time.monotonic()
        params = {'action': 'wbgetentities', 'ids': '|'.join(chunk), 'props': props,
                  'languages': 'en|mul', 'sitefilter': 'enwiki', 'format': 'json'}
        return fetch('https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode(params), path).get('entities', {})

    chunks = [wanted[start:start + 50] for start in range(0, len(wanted), 50)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(get, chunk, 'info|labels|descriptions|claims|sitelinks', 'entities') for chunk in chunks]
        completed = 0
        for future in concurrent.futures.as_completed(futures):
            entities.update(future.result())
            completed += 1
            print(f'Acquired {completed}/{len(chunks)} new batches; {len(entities)} cached entities', flush=True)
            # Useful partial handoff while subsequent requests continue.
            if completed % 5 == 0:
                select(cache, baseline, cache / 'candidates.json', reviewed=False)
    labels = load_labels(cache, entities)
    related = sorted({qid for entity in entities.values() for prop in ['P400', 'P136', 'P178', 'P179'] for qid in ids(entity, prop)} - set(labels))
    chunks = [related[start:start + 50] for start in range(0, len(related), 50)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(get, chunk, 'labels', 'related-labels') for chunk in chunks]
        for future in concurrent.futures.as_completed(futures):
            labels.update(future.result())
    (cache / 'related-labels.json').write_text(json.dumps({qid: {'labels': entity.get('labels', {})} for qid, entity in labels.items()}, ensure_ascii=False))


def read_jsonl_by_id(path, revisions=False):
    if path is None:
        return {}
    result = {}
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        if not entry.get('id') or (entry['id'] in result and not revisions):
            raise ValueError('Missing or duplicate structured review ID')
        # The shared review ledger is append-only. The latest review of an ID
        # supersedes earlier trials; its own immutable job input is still
        # required and checked against the current source below.
        result[entry['id']] = entry
    return result


def frozen_gameplay_input(review, review_path, explicit_inputs):
    if review['id'] in explicit_inputs:
        return explicit_inputs[review['id']]
    job = review.get('generation', {}).get('jobId', '')
    if not re.fullmatch(r'[A-Za-z0-9_-]+', job):
        raise ValueError('Missing or unsafe structured gameplay job ID')
    document = json.loads((review_path.parent / 'gameplay-jobs' / job / 'input.json').read_text())
    matches = [entry for entry in document.get('games', []) if entry.get('id') == review['id']]
    if len(matches) != 1:
        raise ValueError('Structured gameplay job lacks one exact frozen input: ' + review['id'])
    return matches[0]


def review_snapshot_differences(frozen, current, review):
    differences = [field for field in ('id', 'name', 'year', 'wikidataId', 'sourceDescriptionSha256', 'fieldSnapshot')
                   if frozen.get(field) != current.get(field)]
    # New Plot/release/alternate-heading sources do not change a previously
    # cited proof. Check its current text and role instead of the whole array.
    for index, item in enumerate([review.get('objectiveEvidence')] + review.get('tagEvidence', [])):
        if not item:
            continue
        matches = [source for source in current.get('sources', [])
                   if source.get('url') == item.get('sourceUrl') and source.get('field') == item.get('sourceField')
                   and source.get('kind') == item.get('sourceKind')
                   and hashlib.sha256(source.get('text', '').encode()).hexdigest() == item.get('sourceTextSha256')
                   and not source.get('metadataOnly') and not (index and source.get('objectiveOnly'))]
        if not matches:
            differences.append('cited-source-scope:' + str(item.get('sourceField')))
    return differences


def write_json_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.part')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    temporary.replace(path)


def validate_production_refresh(output, baseline, cache):
    if output.name != 'console-expansion-3.json' or not output.exists():
        return
    previous = json.loads(output.read_text()).get('entries', [])
    baseline_ids = {game['id'] for game in baseline}
    if any(entry['game']['id'] in baseline_ids for entry in previous):
        raise ValueError('The refresh baseline already includes the published third cohort; use its pre-expansion baseline')
    unavailable = []
    for entry in previous:
        game = entry['game']
        qid = game['externalIds']['wikidata']
        path = cache / 'wikipedia' / (qid + '.json')
        if not path.exists():
            unavailable.append(game['id']); continue
        source = json.loads(path.read_text())
        raw = source.get('revisionWikitext') or ''
        revision = game.get('identityReview', {}).get('revisionId') or game.get('descriptionSource', {}).get('revisionId')
        sha = hashlib.sha256(raw.encode()).hexdigest()
        if (source.get('wikidataId') != qid or not raw or source.get('revisionWikitextSha256') != sha
                or (revision and source.get('lastRevisionId') != revision)):
            unavailable.append(game['id'])
    if unavailable:
        raise ValueError('Published third-cohort source caches are missing or changed; refusing a partial refresh: ' + ', '.join(unavailable[:5]))


NEW_METADATA_REVIEW_FILE = 'scripts/console-expansion-3-metadata-reviews.json'
NEW_ID_REVIEW_FILE = 'scripts/console-expansion-3-reviews.json'


def platform_qualification_snapshot(game):
    """Stable positive release qualification, excluding acquisition timestamps."""
    review = game.get('platformReview', {})
    return {'platforms': game.get('platforms'),
            'sourcePlatformClassification': review.get('sourcePlatformClassification'),
            'platformFieldSha256': review.get('platformFieldSha256'),
            'releaseEvidence': review.get('releaseEvidence'),
            'articlePortIndicators': review.get('articlePortIndicators')}


def platform_qualification_sha256(game):
    serialized = json.dumps(platform_qualification_snapshot(game), ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(serialized.encode()).hexdigest()


def apply_new_external_id_reviews(game, wiki, product, document=None):
    """Clear only a reviewed foreign slug; never change the selected product."""
    if document is None:
        path = ROOT / NEW_ID_REVIEW_FILE
        document = json.loads(path.read_text()) if path.exists() else {'version': 1}
    matching = [entry for entry in document.get('externalIdReviews', []) if entry.get('id') == game['id']]
    if not matching:
        return
    if document.get('version') != 1 or len(matching) != 1:
        raise ValueError('Invalid or duplicate new-cohort external-ID review')
    entry = matching[0]
    allowed = {'id', 'name', 'year', 'mode', 'field', 'sourceDescriptionSha256', 'expectedExternalIds',
               'expectedRevision', 'expectedWikitextSha256', 'expectedPlatformQualificationSha256',
               'sources', 'reason', 'reviewedAt'}
    if set(entry) - allowed or entry.get('mode') != 'clear-external-id' or entry.get('field') != 'igdbSlug':
        raise ValueError('New-cohort external-ID review may only clear igdbSlug')
    qid = game.get('externalIds', {}).get('wikidata')
    expected_ids = entry.get('expectedExternalIds', {})
    raw = wiki.get('revisionWikitext', '')
    raw_sha = hashlib.sha256(raw.encode()).hexdigest()
    if (not qid or game['id'] != 'wikidata-' + qid or any(entry.get(key) != game.get(key) for key in ('id', 'name', 'year'))
            or entry.get('sourceDescriptionSha256') != hashlib.sha256(game.get('description', '').encode()).hexdigest()
            or not expected_ids.get('igdbSlug') or expected_ids.get('wikidata') != qid
            or game.get('externalIds') != expected_ids
            or wiki.get('wikidataId') != qid or not raw or wiki.get('revisionWikitextSha256') != raw_sha
            or entry.get('expectedRevision') != wiki.get('lastRevisionId')
            or entry.get('expectedWikitextSha256') != raw_sha
            or game.get('identityReview', {}).get('revisionId') != wiki.get('lastRevisionId')
            or game.get('identityReview', {}).get('sourceSha256') != raw_sha):
        raise ValueError('New-cohort external-ID review source identity changed')
    snapshot = platform_qualification_snapshot(game)
    classification = snapshot['sourcePlatformClassification'] or {}
    platforms = snapshot['platforms'] or []
    releases = snapshot['releaseEvidence'] or []
    try:
        positive_dates = bool(releases) and all(datetime.date.fromisoformat(item.get('releaseDate', '')) <= AS_OF for item in releases)
    except (TypeError, ValueError):
        positive_dates = False
    if (entry.get('expectedPlatformQualificationSha256') != platform_qualification_sha256(game)
            or not product or product.get('platforms') != platforms
            or product.get('name') != game['name'] or product.get('year') != game['year']
            or product.get('sha256') != raw_sha or product.get('releaseEvidence') != releases
            or classify_platforms(platforms)['status'] != 'reported-console-only'
            or classification.get('nonConsoleIndicators') or classification.get('unresolvedPlatformTokens')
            or set(classification.get('recognizedConsolePlatforms', [])) != set(platforms)
            or snapshot['articlePortIndicators'] or not snapshot['platformFieldSha256']
            or {item.get('platform') for item in releases} != set(platforms)
            or not positive_dates
            or any(item.get('sourceSha256') != raw_sha or item.get('revisionId') != wiki['lastRevisionId']
                   or not item.get('releaseDate') or item['releaseDate'] > AS_OF.isoformat() for item in releases)):
        raise ValueError('New-cohort external-ID review console qualification changed')
    sources = entry.get('sources', [])
    own_url = wiki.get('sourceUrl')
    foreign_url = 'https://www.igdb.com/games/' + expected_ids['igdbSlug']
    if (not entry.get('reason') or entry.get('reviewedAt') != AS_OF.isoformat()
            or not sources or any(not item.get('basis') or not str(item.get('url', '')).startswith('https://') for item in sources)
            or not any(item['url'] == own_url for item in sources)
            or not any(item['url'] in (foreign_url, foreign_url + '/presskit') for item in sources)):
        raise ValueError('New-cohort external-ID review lacks exact own and foreign source evidence')
    source = game.get('source', {})
    if source.get('originalExternalIds', expected_ids) != expected_ids:
        raise ValueError('New-cohort external-ID review original claims changed')
    game.setdefault('source', {})['originalExternalIds'] = copy.deepcopy(expected_ids)
    game['source']['externalIdReviews'] = [{'reviewFile': NEW_ID_REVIEW_FILE, **copy.deepcopy(entry)}]
    game['externalIds'] = {key: value for key, value in expected_ids.items() if key != 'igdbSlug'}


def read_new_metadata_reviews():
    """New-cohort field corrections remain separate from the frozen old cohort."""
    path = ROOT / NEW_METADATA_REVIEW_FILE
    if not path.exists():
        return {'version': 1, 'entries': []}
    document = json.loads(path.read_text())
    if document.get('version') != 1 or not isinstance(document.get('entries'), list):
        raise ValueError('Invalid new-cohort metadata review ledger')
    identities = [entry.get('id') for entry in document['entries']]
    if len(identities) != len(set(identities)) or any(not str(identity).startswith('wikidata-Q') for identity in identities):
        raise ValueError('New-cohort metadata reviews require unique exact Wikidata IDs')
    return document


def apply_new_metadata_reviews(game, document):
    """Apply only this exact game's review; the common applier checks all guards."""
    matching = [entry for entry in document.get('entries', []) if entry.get('id') == game['id']]
    if not matching:
        return
    from console_metadata_reviews import apply_console_metadata_reviews
    apply_console_metadata_reviews([game], {**document, 'entries': matching}, review_file=NEW_METADATA_REVIEW_FILE)


def select(cache, baseline, output, reviewed=True, target=0, complete_metadata=False,
           gameplay_reviews=None, gameplay_review_input=None):
    if output.resolve() == (ROOT / 'scripts/console-expansion.json').resolve() and output.exists():
        raise ValueError('The original published expansion cohort is frozen; choose a separate output path')
    validate_production_refresh(output, baseline, cache)
    entities = load_entities(cache)
    labels = load_labels(cache, entities)
    discovery, discovery_paths = load_discovery(cache)
    counts = {row['game']['value'].rsplit('/', 1)[-1]: int(row['sitelinks']['value']) for row in discovery}
    seed_path = cache / 'discovery-seeds.json'
    seed_selections = {entry['wikidataId']: entry for entry in json.loads(seed_path.read_text()).get('seeds', [])} if seed_path.exists() else {}
    base_qids = {game.get('externalIds', {}).get('wikidata') for game in baseline}
    base_steam = {str(game['steamId']) for game in baseline if game.get('steamId')}
    base_igdb = {str(game.get('externalIds', {}).get('igdbSlug')) for game in baseline if game.get('externalIds', {}).get('igdbSlug')}
    base_names = {(title_key(game['name']), game.get('year')) for game in baseline}
    reference_full, reference_prefix, reference_metadata = steam_reference()
    reference_full = dict(reference_full)
    reference_prefix = dict(reference_prefix)
    for game in baseline:
        if not game.get('steamId'):
            continue
        row = {'steamId': game['steamId'], 'name': game['name'], 'year': game.get('year'),
               'platforms': game.get('platforms'), 'sourceUrl': f"https://store.steampowered.com/app/{game['steamId']}/"}
        key = base_title_key(game['name'])
        if not any(existing['steamId'] == row['steamId'] for existing in reference_full.get(key, [])):
            reference_full[key] = reference_full.get(key, []) + [row]
        if ':' in game['name']:
            key = base_title_key(game['name'].split(':', 1)[0])
            if not any(existing['steamId'] == row['steamId'] for existing in reference_prefix.get(key, [])):
                reference_prefix[key] = reference_prefix.get(key, []) + [row]
    pc_index = (reference_full, reference_prefix, reference_metadata)
    pc_holds, pc_allows = [], []
    entries, rejected, unresolved = [], {}, set()
    quality_reports, quality_candidates = [], []
    new_metadata_reviews = read_new_metadata_reviews() if complete_metadata else {'version': 1, 'entries': []}
    identity_hold_path = cache / 'source-identity-holds.json'
    source_identity_holds = {entry['wikidataId'] for entry in json.loads(identity_hold_path.read_text()).get('entries', [])} if identity_hold_path.exists() else set()
    accepted_title_years, accepted_igdb_slugs = set(), set()
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    structured_reviews = read_jsonl_by_id(gameplay_reviews, revisions=True)
    frozen_review_inputs = read_jsonl_by_id(gameplay_review_input)
    invalid_structured_reviews = []

    def reject(qid, reason):
        rejected.setdefault(reason, []).append(qid)

    for qid, entity in sorted(entities.items(), key=lambda item: (-counts.get(item[0], 0), item[0])):
        if qid in EXPLICIT_REVIEW_HOLDS:
            reject(qid, 'explicit-identity-scope-hold'); continue
        if qid in base_qids:
            reject(qid, 'baseline-wikidata-id'); continue
        original_name = english_label(entity)
        name = SOURCE_NAME_CORRECTIONS.get(qid, {}).get('name') or original_name
        platform_ids = ids(entity, 'P400')
        platforms = [english_label(labels.get(value, {})) or value for value in platform_ids]
        classification = classify_platforms(platforms)
        if classification['status'] != 'reported-console-only' and not (complete_metadata and classification['status'] == 'missing'):
            reject(qid, 'platform-' + classification['status']); continue
        wiki, product = None, None
        if complete_metadata:
            wiki_path = cache / 'wikipedia' / f'{qid}.json'
            if not wiki_path.exists():
                reject(qid, 'cached-source-identity-hold' if qid in source_identity_holds else 'pending-wikipedia'); continue
            wiki = json.loads(wiki_path.read_text())
            product, product_hold = new_product_source(wiki, qid)
            if product_hold:
                reject(qid, 'product-review:' + product_hold); continue
            name = product['name']
        if not name:
            reject(qid, 'missing-name'); continue
        release_dates = [value for value in values(entity, 'P577') if isinstance(value, dict) and re.match(r'\+\d{4}-', value.get('time', ''))]
        years = [int(value['time'][1:5]) for value in release_dates]
        reported_year = min(years) if years else None
        year = SOURCE_YEAR_CORRECTIONS.get(qid, reported_year)
        if product:
            year = product['year']
        if year is None:
            reject(qid, 'missing-release-year'); continue
        if year and year > datetime.datetime.now(datetime.timezone.utc).year:
            reject(qid, 'future-release'); continue
        if year == datetime.datetime.now(datetime.timezone.utc).year:
            today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
            known_dates = [value['time'][1:11].replace('-00', '-01') for value in release_dates]
            if known_dates and min(known_dates) > today:
                reject(qid, 'future-release-date'); continue
        if re.search(r'\b(?:upcoming|unreleased|cancelled|canceled|planned)\b', entity.get('descriptions', {}).get('en', {}).get('value', ''), re.I):
            reject(qid, 'unreleased-or-cancelled'); continue
        if (title_key(name), year) in base_names:
            reject(qid, 'uncertain-title-or-edition-duplicate'); continue
        pc_matches = steam_title_matches(name, pc_index)
        unresolved_matches, allowed_matches = [], []
        for match in pc_matches:
            override = STEAM_TITLE_ALLOW_OVERRIDES.get((qid, match['steamId']))
            if override and override['consoleYear'] == year and override['pcYear'] == match['year']:
                allowed_matches.append({'match': match, 'override': override})
            else:
                unresolved_matches.append(match)
        if unresolved_matches:
            pc_holds.append({'wikidataId': qid, 'name': name, 'year': year, 'matches': unresolved_matches})
            reject(qid, 'uncertain-title-or-edition-duplicate'); continue
        if allowed_matches:
            pc_allows.append({'wikidataId': qid, 'name': name, 'year': year, 'allowedMatches': allowed_matches})
        if (title_key(name), year) in accepted_title_years:
            reject(qid, 'new-candidate-title-year-duplicate'); continue
        if set(str(value) for value in values(entity, 'P1733')) & base_steam or set(str(value) for value in values(entity, 'P5794')) & base_igdb:
            reject(qid, 'baseline-store-identifier'); continue
        original_description = entity.get('descriptions', {}).get('en', {}).get('value', '')
        if NON_GAME.search(original_description):
            reject(qid, 'non-game-or-compilation'); continue
        title = entity.get('sitelinks', {}).get('enwiki', {}).get('title')
        if not title:
            reject(qid, 'missing-enwiki'); continue
        if qid not in SOURCE_NAME_CORRECTIONS and ':' in title and title_key(name) == title_key(title.split(':', 1)[0]) and title_key(name) != title_key(title):
            reject(qid, 'possible-truncated-source-name'); continue
        genre_labels = [english_label(labels.get(value, {})) or value for value in ids(entity, 'P136')]
        unresolved.update(value for value in ids(entity, 'P136') if not english_label(labels.get(value, {})))
        tags = list(dict.fromkeys(tag for genre in genre_labels for tag in TAXONOMY.get(genre, [])))
        description_genre = next((phrase for phrase in sorted(DESCRIPTION_GENRES, key=len, reverse=True)
                                  if re.search(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', original_description, re.I)), None) if not tags else None
        if description_genre:
            tags = DESCRIPTION_GENRES[description_genre][:]
        infobox_genres, infobox_tags = source_genres(product['box'].get('genre') or product['box'].get('genres') or '') if product else ([], [])
        if infobox_tags:
            tags = list(dict.fromkeys(tags + infobox_tags))
        if not tags:
            reject(qid, 'unmapped-genre'); continue
        source_url = 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(title.replace(' ', '_'))
        game = {'id': 'wikidata-' + qid, 'steamId': None, 'name': name, 'year': year,
                'description': original_description or None,
                'genres': list(dict.fromkeys(tag for genre in genre_labels for tag in TAXONOMY.get(genre, [])[:1])) or tags[:1],
                'tags': tags, 'categories': [],
                'platforms': list(dict.fromkeys(PLATFORMS.get(value, value) for value in platforms)),
                'positive': None, 'negative': None, 'reviewCount': None, 'rating': None, 'popularity': None,
                'cover': None,
                'developer': ', '.join(english_label(labels.get(value, {})) for value in ids(entity, 'P178') if english_label(labels.get(value, {}))) or None,
                'externalIds': {'wikidata': qid}, 'wikipediaTitle': title, 'url': source_url,
                'audience': {'source': 'wikidata-sitelinks', 'count': counts.get(qid, 0), 'definition': 'Number of Wikimedia project sitelinks; encyclopedia coverage, not reviews, sales or players.', 'confidence': 'medium'},
                'source': {'name': 'Wikidata', 'url': 'https://www.wikidata.org/wiki/' + qid, 'revision': entity.get('lastrevid'), 'license': 'CC0',
                           'wikipediaUrl': source_url, 'originalGenres': genre_labels,
                           'reportedReleaseDates': release_dates,
                           'reportedPlatformClaims': [{'id': value, 'label': label} for value, label in zip(platform_ids, platforms)]}}
        if description_genre:
            game['source']['genreDescriptionEvidence'] = {'sourceUrl': game['source']['url'], 'revision': entity.get('lastrevid'),
                                                         'rawDescription': original_description, 'mappedPhrase': description_genre,
                                                         'mappedTags': tags[:], 'definition': 'Exact whitelisted genre phrase in source identity description; no title inference.'}
        if qid in SOURCE_NAME_CORRECTIONS:
            game['source']['nameCorrection'] = {**SOURCE_NAME_CORRECTIONS[qid], 'originalWikidataLabel': original_name,
                                                'wikidataRevision': entity.get('lastrevid')}
        if qid in seed_selections:
            game['source']['editorialDiscoverySeed'] = seed_selections[qid]
        if qid in SOURCE_YEAR_CORRECTIONS:
            game['source']['releaseYearCorrection'] = {'reportedWikidataYear': reported_year, 'year': year,
                                                       'sourceUrl': source_url, 'definition': 'Exact identity-checked source introduction reports the earlier original release; original P577 statements remain retained.'}
        if product:
            if classification['status'] == 'missing':
                game['source']['structuredPlatformsAbsent'] = {'definition': 'No P400 claims were present. Console hardware and release dates are established positively by the exact identity-checked product infobox; absence of structured claims is not used as release evidence.'}
            game['identityReview'] = {'originalWikidataLabel': original_name, 'name': name, 'sourceTitle': wiki['title'],
                                      'sourceInfoboxTitle': product['box'].get('title'), 'sourceUrl': wiki['sourceUrl'],
                                      'revisionId': wiki['lastRevisionId'], 'sourceSha256': product['sha256'],
                                      'basis': 'Exact Wikidata-linked one-product article and its product infobox establish the displayed identity.'}
            if product.get('scopedOriginal'):
                game['identityReview']['productSelection'] = product['scopedOriginal']['selection']
                game['identityReview']['basis'] = 'Exact main-page title and original opening year select one unique original-product infobox; sibling products are not merged.'
            if product.get('titleAliasReview'):
                game['identityReview']['titleAliasReview'] = product['titleAliasReview']
            game['yearReview'] = {'reportedWikidataYear': reported_year, 'year': year, 'sourceUrl': wiki['sourceUrl'],
                                  'revisionId': wiki['lastRevisionId'], 'sourceSha256': product['sha256'],
                                  'releaseField': product['box'].get('released') or product['box'].get('release'),
                                  'basis': 'Earliest source-reported actual release date across the positively dated product hardware.'}
            if infobox_genres:
                game['source']['genreInfoboxEvidence'] = {'sourceUrl': wiki['sourceUrl'], 'revisionId': wiki['lastRevisionId'],
                                                         'field': product['box'].get('genre') or product['box'].get('genres'),
                                                         'labels': infobox_genres, 'mappedTags': infobox_tags}
                if not game['genres']:
                    game['genres'] = infobox_tags[:1]
        steam_ids = [int(value) for value in values(entity, 'P1733') if str(value).isdigit()]
        if steam_ids:
            # Presence of any Steam store identifier warrants review even if it
            # is missing from the current PC snapshot.
            reject(qid, 'reported-steam-release'); continue
        if values(entity, 'P5794'):
            game['externalIds']['igdbSlug'] = str(values(entity, 'P5794')[0])
            if game['externalIds']['igdbSlug'] in accepted_igdb_slugs:
                reject(qid, 'new-candidate-igdb-duplicate'); continue
        franchises = [english_label(labels.get(value, {})) for value in ids(entity, 'P179') if english_label(labels.get(value, {}))]
        if franchises:
            game['franchise'] = franchises[0]
        if reviewed:
            wiki_path = cache / 'wikipedia' / f'{qid}.json'
            if not wiki_path.exists():
                reject(qid, 'pending-wikipedia'); continue
            wiki = wiki or json.loads(wiki_path.read_text())
            review_wiki = wiki
            if product:
                review_wiki = copy.deepcopy(wiki)
                cleaned = strip_source_notes(product['originalBox'].get('platforms') or product['originalBox'].get('platform') or '')
                review_wiki['platformEvidence'] = {**wiki.get('platformEvidence', {}), 'raw': cleaned,
                                                   'plainText': release_parser().plain_wikitext(cleaned), 'pcOrMobileIndicators': []}
                if product.get('scopedOriginal'):
                    scoped = product['scopedOriginal']
                    review_wiki['sourceText'] = scoped['description']
                    review_wiki['sourceTextSha256'] = hashlib.sha256(scoped['description'].encode()).hexdigest()
                    review_wiki['introductionText'] = scoped['introduction']
            if not apply_wikipedia_review(game, review_wiki, now):
                reject(qid, 'wikipedia-review-gate'); continue
            if product:
                if product.get('artworkReview'):
                    artwork_review = product['artworkReview']
                    if any(artwork_review.get(key) != game.get(key) for key in ('name', 'year')) or artwork_review.get('gameId') != game['id']:
                        reject(qid, 'manual-artwork-review-product-changed'); continue
                    game['artworkSource']['kind'] = artwork_review['kind']
                    game['artworkSource']['productScopeReview'] = artwork_review
                game['platforms'] = product['platforms'][:]
                game['platformReview']['releaseEvidence'] = product['releaseEvidence']
                if product.get('scopedOriginal'):
                    selection = product['scopedOriginal']['selection']
                    game['platformReview']['productSelection'] = selection
                    game['descriptionSource']['productSelection'] = selection['narrative']
                game['platformReview']['platformFieldSha256'] = hashlib.sha256((product['originalBox'].get('platforms') or product['originalBox'].get('platform') or '').encode()).hexdigest()
                game['platformReview']['annotationPolicy'] = 'Citation, efn, note and #tag:ref children excluded before hardware extraction; original revision retained by hash.'
                legacy_classification = game['platformReview']['sourcePlatformClassification']
                game['platformReview']['legacyParserClassification'] = legacy_classification
                game['platformReview']['sourcePlatformClassification'] = {**legacy_classification,
                                                                         'recognizedConsolePlatforms': product['wikipediaPlatforms'],
                                                                         'unresolvedPlatformTokens': [], 'nonConsoleIndicators': []}
                if product.get('manualPlatformReview'):
                    game['platformReview']['primaryPlatformReview'] = product['manualPlatformReview']
                apply_new_external_id_reviews(game, wiki, product)
                apply_new_metadata_reviews(game, new_metadata_reviews)
                from console_metadata_quality import assess_game
                quality = assess_game(game, cache_directories=[cache / 'wikipedia', ROOT / '.cache/release-platforms/wikipedia'],
                                      metadata_reviews=new_metadata_reviews)
                if game['id'] in structured_reviews:
                    from console_metadata_quality import merge_validated_review, prepare_review_input
                    try:
                        frozen_input = frozen_gameplay_input(structured_reviews[game['id']], gameplay_reviews, frozen_review_inputs)
                        # Reconstruct the precise reviewer snapshot after its
                        # source-established fields and automatic tags were filled.
                        current_snapshot = copy.deepcopy(game)
                        apply_established_fields(current_snapshot, quality)
                        current_snapshot['tags'] = list(dict.fromkeys(current_snapshot['tags'] + [item['tag'] for item in quality.get('tagEvidence', []) + quality.get('modes', [])]))
                        expected_input = prepare_review_input(current_snapshot, [cache / 'wikipedia', ROOT / '.cache/release-platforms/wikipedia'],
                                                              metadata_reviews=new_metadata_reviews)
                        differences = review_snapshot_differences(frozen_input, expected_input, structured_reviews[game['id']])
                        if differences:
                            raise ValueError('frozen-review-input-changed:' + ','.join(differences))
                        quality = merge_validated_review(quality, structured_reviews[game['id']], frozen_input)
                    except (ValueError, OSError) as error:
                        reason = str(error)
                        invalid_structured_reviews.append({'id': game['id'], 'name': game['name'], 'reason': reason,
                                                           'generation': structured_reviews[game['id']].get('generation', {})})
                        quality['reviewedGameplay'] = {'status': 'invalid-review', 'concerns': [reason],
                                                       'generation': structured_reviews[game['id']].get('generation', {})}
                        quality['quality']['holds'] = list(dict.fromkeys(quality['quality']['holds'] + ['structured-review-validation:' + reason]))
                        quality['quality']['readyForAuthoring'] = False
                if quality.get('reviewedGameplay', {}).get('status') != 'ready':
                    # Automatic extraction supplies candidate facts. Published
                    # readiness additionally requires a complete source review.
                    if not quality.get('reviewedGameplay'):
                        quality['reviewedGameplay'] = {'status': 'not-reviewed', 'concerns': []}
                        quality['quality']['holds'] = list(dict.fromkeys(quality['quality']['holds'] + ['structured-gameplay-review-required']))
                    quality['quality']['readyForAuthoring'] = False
                quality_reports.append(quality)
                game['metadataQuality'] = quality
                apply_established_fields(game, quality)
                finalize_new_tags(game, quality, product)
                quality_candidates.append({'game': copy.deepcopy(game)})
                if not quality.get('quality', {}).get('readyForAuthoring'):
                    reject(qid, 'metadata-quality-hold'); continue
            game['platformReview']['pcCatalogTitleReview'] = {'sourceUrl': reference_metadata['sourceUrl'],
                                                              'checkedGameCount': reference_metadata.get('gameCount'),
                                                              'definition': reference_metadata['definition'],
                                                              'allowedUnrelatedTitleMatches': allowed_matches}
        entries.append({'game': game})
        accepted_title_years.add((title_key(name), year))
        if game['externalIds'].get('igdbSlug'):
            accepted_igdb_slugs.add(game['externalIds']['igdbSlug'])
    entries.sort(key=lambda entry: (-entry['game']['audience']['count'], entry['game']['id']))
    if target:
        entries = entries[:target]
    result = {'source': 'Wikidata and Wikipedia', 'fetchedAt': now,
              'definition': 'Additive candidates with recognized console/handheld platform claims. Final entries require identity-checked Wikipedia narrative, linked artwork, platform infobox and conservative PC/mobile port review. This is source-reported coverage, not independently verified exclusivity.',
              'reviewed': reviewed, 'acquiredEntityCount': len(entities),
              'completeMetadata': complete_metadata,
              'invalidStructuredReviews': invalid_structured_reviews,
              'explicitReviewHolds': EXPLICIT_REVIEW_HOLDS,
              'pcTitleReview': {**reference_metadata, 'heldCandidateCount': len(pc_holds), 'sourceBackedUnrelatedTitleAllowCount': len(pc_allows)},
              'discovery': {'cacheFilenames': [path.name for path in discovery_paths],
                            'definition': 'Broad public discovery followed by per-record platform, identity, narrative and artwork gates; discovery membership alone never establishes console status.'},
              'rejectionCounts': {reason: len(qids) for reason, qids in sorted(rejected.items())},
              'entries': entries}
    if output.name == 'console-expansion-3.json' and output.exists():
        previous = {entry['game']['id']: entry['game'] for entry in json.loads(output.read_text()).get('entries', [])}
        current = {entry['game']['id']: entry['game'] for entry in entries}
        manual_holds = json.loads((ROOT / 'scripts/console-expansion-3-reviews.json').read_text()).get('holds', [])
        explicitly_held = {'wikidata-' + entry['wikidataId'] for entry in manual_holds}
        missing = set(previous) - set(current) - explicitly_held
        if missing:
            raise ValueError('Published third-cohort records were not reproduced; write a cache review output before publishing removals: ' + ', '.join(sorted(missing)[:5]))
        changed = [identity for identity in set(previous) & set(current)
                   if any(previous[identity].get(field) != current[identity].get(field) for field in ('name', 'year', 'description'))]
        if changed:
            raise ValueError('Published third-cohort source identities/prose changed; review separately before publishing: ' + ', '.join(sorted(changed)[:5]))
    write_json_atomic(output, result)
    (cache / 'rejected.json').write_text(json.dumps(rejected, indent=2) + '\n')
    (cache / 'missing-genre-ids.json').write_text(json.dumps(sorted(unresolved)) + '\n')
    (cache / 'steam-title-review.json').write_text(json.dumps({'reference': reference_metadata, 'reviewHolds': pc_holds, 'sourceBackedAllows': pc_allows}, ensure_ascii=False, indent=2) + '\n')
    if complete_metadata:
        write_json_atomic(output.parent / 'metadata-quality-review.json', {'asOf': AS_OF.isoformat(), 'reports': quality_reports})
        write_json_atomic(output.parent / 'quality-candidates.json', {'version': 1, 'productionReady': False,
                                                                     'definition': 'Positive product/platform/art/source gates passed; metadata objective or specific-fact holds still require independent source review.',
                                                                     'entries': quality_candidates})
    print(f'Wrote {len(entries):,} {"reviewed" if reviewed else "pending-review"} candidates to {output}', flush=True)
    return result


def primary_compilation_identity(first_sentence):
    """Distinguish a collection/series from a game belonging to a series."""
    assertion = re.search(r'\bis\s+(?:an?|the)\s+', first_sentence, re.I)
    if not assertion:
        return False
    predicate = first_sentence[assertion.end():]
    kind = re.search(r'\b(?:(?:video[ -])?game\s+compilation|video[ -]game\s+(?:series|franchise)|compilation of|collection of\s+(?:video\s+)?games|downloadable content|expansion pack|season pass)\b', predicate, re.I)
    if not kind or kind.start() > 75:
        return False
    # "is the fourth installment of the ... video game series" identifies
    # one game. A second "is" after its developer cannot change that identity.
    before_kind = predicate[:kind.start()]
    if re.search(r'\b(?:installment|instalment|entry|edition|sequel|prequel|developed|published|created|produced)\b|\band\s+is\b', before_kind, re.I):
        return False
    return True


def apply_wikipedia_review(game, wiki, now):
    """Attach exact source evidence; pipeline cache schema is identity checked."""
    # Cache schema is intentionally explicit; missing evidence cannot pass.
    if wiki.get('wikidataId') != game['externalIds']['wikidata']:
        return False
    text = wiki.get('sourceText') or wiki.get('text') or ''
    if hashlib.sha256(text.encode()).hexdigest() != wiki.get('sourceTextSha256'):
        return False
    introduction = wiki.get('introductionText') or text[:2000]
    first_sentence = re.split(r'(?<=[.!?])\s+', introduction, maxsplit=1)[0]
    primary_compilation = primary_compilation_identity(first_sentence)
    if MULTI_GAME_INTRO.search(introduction) or primary_compilation or re.search(r'(?:^|[.!?]\s+)A compilation of\b', introduction[:1200], re.I):
        return False
    if re.search(r'\b(?:is|was)\s+(?:an?|the)\s+(?:[\w-]+\s+){0,4}(?:upcoming|unreleased|cancelled|canceled|planned)\b', introduction[:800], re.I):
        return False
    evidence = wiki.get('platformEvidence') or {}
    cover = wiki.get('artwork', {}).get('cover')
    if not wiki.get('platformEvidenceChecked') or not evidence.get('found') or evidence.get('pcOrMobileIndicators'):
        return False
    # The same console-only scope also excludes arcade and historical computer
    # platforms. Inspect the retained field, including link targets/labels, rather
    # than treating a PC/mobile-only indicator list as exhaustive evidence.
    raw_platforms = re.sub(r'<!--[\s\S]*?-->|<ref\b[^>]*/\s*>|<ref\b[^>]*>[\s\S]*?</ref\s*>', '', evidence.get('raw', ''), flags=re.I)
    platform_tokens = []
    for link in re.findall(r'\[\[([^\]]+)\]\]', raw_platforms):
        platform_tokens.extend(re.sub(r'\s*\((?:console|video game console|handheld game console)\)$', '', part.strip(), flags=re.I) for part in link.split('|'))
    plain_platforms = re.sub(r'\{\{\s*(?:plainlist|flatlist|hlist|ubl|unbulleted list|unbulletedlist|nowrap)\s*\|', '', evidence.get('plainText', ''), flags=re.I)
    plain_platforms = plain_platforms.replace('}}', '')
    platform_tokens.extend(part.strip(' *#{}') for part in re.split(r'[,;\n|]|<br\s*/?>', plain_platforms, flags=re.I))
    infobox_classification = classify_platforms(platform_tokens)
    non_console = list(dict.fromkeys(infobox_classification['nonConsolePlatforms'] + ARCADE_PLATFORM.findall(evidence.get('plainText', ''))))
    if non_console:
        return False
    reported_hardware = classify_platforms(game.get('platforms'))['consolePlatforms']
    displayed_hardware = infobox_classification['consolePlatforms'][:]
    auxiliary_review = []
    if not displayed_hardware:
        for channel in infobox_classification['auxiliaryPlatforms']:
            compatible = AUXILIARY_HARDWARE_COMPATIBILITY.get(channel, [])
            supported = [platform for platform in reported_hardware if platform in compatible]
            if supported:
                displayed_hardware.extend(supported)
                auxiliary_review.append({'sourceChannelOrPeripheral': channel, 'supportedReportedHardware': supported,
                                          'definition': 'Explicit channel/peripheral compatibility plus concrete Wikidata hardware claim; the channel alone never establishes a release.'})
        if not displayed_hardware:
            return False
    if len(text.split()) < 40 or not cover:
        return False
    full_text = wiki.get('fullArticleText') or wiki.get('fullText')
    full_hash = wiki.get('fullArticleTextSha256') or wiki.get('fullTextSha256')
    if not full_text or hashlib.sha256(full_text.encode()).hexdigest() != full_hash:
        return False
    port_indicators, reviewed_port_exclusions = review_article_ports(game['externalIds']['wikidata'], wiki, full_text, full_hash)
    if port_indicators:
        return False
    source_url = wiki.get('sourceUrl') or game['source']['wikipediaUrl']
    revision = wiki.get('platformEvidenceRevisionId') or wiki.get('lastRevisionId')
    if not source_url or not revision:
        return False
    game['description'] = text
    game['cover'] = cover
    mechanic_evidence = source_mechanic_tags(wiki)
    if game['externalIds']['wikidata'] == 'Q3120589':
        mechanic_evidence = [item for item in mechanic_evidence if item['rule'] not in {'2d-fighting', '3d-fighting'}]
        game['genres'] = ['Beat em up']
        game['tags'] = [tag for tag in game.get('tags', []) if tag not in {'Fighting', '2D Fighter', '3D Fighter'}]
        game['tags'] = list(dict.fromkeys(game['tags'] + ['Beat em up', 'Action']))
    if mechanic_evidence:
        game['tags'] = list(dict.fromkeys((game.get('tags') or []) + [tag for evidence in mechanic_evidence for tag in evidence['tags']]))
        game['source']['mechanicTagEvidence'] = mechanic_evidence
    if game['source'].get('nameCorrection'):
        game['source']['nameCorrection']['sourceRevisionId'] = wiki.get('lastRevisionId')
    if game['source'].get('releaseYearCorrection'):
        game['source']['releaseYearCorrection']['sourceRevisionId'] = wiki.get('lastRevisionId')
    if game['externalIds']['wikidata'] in SOURCE_PRODUCT_SCOPES:
        game['productScope'] = {**SOURCE_PRODUCT_SCOPES[game['externalIds']['wikidata']],
                                'sourceRevisionId': wiki.get('lastRevisionId')}
    game['platforms'] = list(dict.fromkeys(displayed_hardware))
    game['source']['platformsDefinition'] = 'Conservative displayed hardware from exact recognized names in the identity-checked Wikipedia platform field. Wikidata P400 is retained separately; unsupported P400 hardware is not unioned into display. Auxiliary-only fields require an explicit compatible concrete-hardware review.'
    if game['externalIds']['wikidata'] == 'Q105959371':
        game['productScope'] = {'kind': 'separate adventure', 'includedWith': "Super Mario 3D World + Bowser's Fury",
                                'separatelySold': False,
                                'definition': "Bowser's Fury is a separate original adventure packaged with Super Mario 3D World; packaging does not make this a straightforward port or a compilation record.",
                                'sourceUrl': 'https://www.nintendo.com/us/whatsnew/super-mario-3d-world-bowsers-fury-pounces-onto-nintendo-switch/'}
    game['descriptionSource'] = {'name': 'Wikipedia', 'url': source_url, 'revisionId': wiki.get('lastRevisionId') or revision,
                                 'pageId': wiki.get('pageId'),
                                 'license': 'CC BY-SA 4.0', 'licenseUrl': 'https://creativecommons.org/licenses/by-sa/4.0/',
                                 'definition': 'Attributed source narrative retained for discovery-description authoring.'}
    game['platformReview'] = {'sourceUrl': source_url, 'revisionId': revision, 'infobox': evidence,
                              'sourcePlatformClassification': {'nonConsoleIndicators': non_console,
                                                               'recognizedConsolePlatforms': infobox_classification['consolePlatforms'],
                                                               'unresolvedPlatformTokens': infobox_classification['unknownPlatforms'],
                                                               'wikidataOnlyHardware': [platform for platform in reported_hardware if platform not in displayed_hardware],
                                                               'wikipediaOnlyHardware': [platform for platform in displayed_hardware if platform not in reported_hardware],
                                                               'auxiliaryHardwareReview': auxiliary_review},
                              'articlePortIndicators': port_indicators, 'reviewedAt': now,
                              'scope': 'Reported Wikidata platforms, identity-checked Wikipedia platform infobox, and conservative article port references; release histories may be incomplete.'}
    if reviewed_port_exclusions:
        game['platformReview']['reviewedPortExclusions'] = reviewed_port_exclusions
    correction = SOURCE_PLATFORM_CORRECTIONS.get(game['externalIds']['wikidata'])
    if correction:
        game['platformReview']['sourcePlatformCorrection'] = {**correction, 'originalReportedPlatforms': game['platforms'][:],
                                                             'sourceUrl': source_url, 'revisionId': revision}
        game['platforms'] = correction['platforms'][:]
    if wiki.get('artwork', {}).get('fileUrl'):
        game['artworkSource'] = {'name': 'Wikipedia pageimages thumbnail link', 'url': source_url, 'fileUrl': wiki['artwork']['fileUrl'],
                                 'rights': 'Linked artwork retains the respective owners’ rights. See the file page for copyright rationale/license; no image data is bundled.'}
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=CACHE)
    third_baseline = ROOT / '.cache/console-expansion-3/baseline/games.json.gz'
    frozen_baseline = third_baseline if third_baseline.exists() else CACHE / 'baseline' / 'games.json.gz'
    parser.add_argument('--baseline', type=Path, default=frozen_baseline if frozen_baseline.exists() else ROOT / 'dist/data/games.json.gz')
    parser.add_argument('--output', type=Path, help='Defaults to the reviewed production source; --candidates defaults to the ignored cache')
    parser.add_argument('--acquire', action='store_true')
    parser.add_argument('--candidates', action='store_true', help='Write pending-review handoff; never suitable for production')
    parser.add_argument('--limit', type=int, default=0, help='Limit new metadata acquisitions; zero means all discovered candidates')
    parser.add_argument('--target', type=int, default=0, help='Maximum accepted records, ordered by encyclopedia coverage')
    parser.add_argument('--complete-metadata', action='store_true', help='New cohort only: require positively dated product hardware, corrected source identity/year and complete metadata quality')
    parser.add_argument('--gameplay-reviews', type=Path, help='Validated structured gameplay reviews, JSONL; cannot clear identity/modes/associated-field holds')
    parser.add_argument('--gameplay-review-input', type=Path, help='Exact frozen JSONL input used by the structured gameplay reviewer')
    parser.add_argument('--prepare-source-acquisition', action='store_true', help='Write only unresolved source-fetch inputs, excluding valid caches and exact cached identity failures')
    parser.add_argument('--include-platform-disagreements', action='store_true', help='Source acquisition only: also research console claims with conflicting/unknown P400 labels; does not permit production selection')
    parser.add_argument('--seed-titles', type=Path, default=ROOT / 'scripts/console-expansion-seeds.json', help='Exact editorial article-title lookup seeds; all ordinary review gates still apply')
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    baseline = read_baseline(args.baseline)
    if args.prepare_source_acquisition:
        prepare_source_acquisition(args.cache, baseline, args.output or args.cache / 'source-acquisition-games.json',
                                   include_platform_disagreements=args.include_platform_disagreements)
        return
    if args.acquire:
        acquire_seed_entities(args.cache, args.seed_titles)
        acquire(args.cache, baseline, args.limit)
    output = args.output or (args.cache / 'candidates.json' if args.candidates else ROOT / 'scripts' / ('console-expansion-3.json' if args.complete_metadata else 'console-expansion.json'))
    if output.resolve() == (ROOT / 'scripts/console-expansion.json').resolve() and output.exists():
        raise ValueError('The original published expansion cohort is frozen; choose a separate output path')
    if output.name == 'console-expansion-3.json' and (args.candidates or not args.complete_metadata):
        raise ValueError('The third production cohort requires reviewed --complete-metadata selection')
    select(args.cache, baseline, output, reviewed=not args.candidates, target=args.target, complete_metadata=args.complete_metadata,
           gameplay_reviews=args.gameplay_reviews, gameplay_review_input=args.gameplay_review_input)


if __name__ == '__main__':
    main()
