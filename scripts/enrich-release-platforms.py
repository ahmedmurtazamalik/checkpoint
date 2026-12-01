#!/usr/bin/env python3
"""Audit actual release hardware from exact-identity Wikipedia infoboxes.

Wikidata is an identity/discovery index, never sufficient platform evidence.
The frozen overlay contains facts and paraphrased reasoning, not article prose.
Acquisition is explicit, cached and rate limited. Unknown hardware, future or
cancelled releases, multiple product infoboxes and mixed-version scopes fail
closed for a human review. Existing Steam desktop OS evidence is preserved.
"""
from __future__ import annotations

import argparse
import calendar
from collections import Counter
import datetime as dt
import gzip
import hashlib
import html
import json
from pathlib import Path
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

from console_coverage import CONSOLE_PLATFORMS, NON_CONSOLE_PLATFORMS, AUXILIARY_PLATFORMS, classify_game, _key

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache' / 'release-platforms'
CHECKED_AT = '2026-11-23'
CUTOFF = dt.date.fromisoformat(CHECKED_AT)
HEADERS = {'User-Agent': 'WaypointGameAtlas/1.0 (public release-platform database research)', 'Accept': 'application/json', 'Accept-Encoding': 'gzip'}
DESKTOP = {'Windows', 'macOS', 'Linux'}
NOT_RELEASE_HARDWARE = {_key(value) for value in ['ARM architecture', 'x86', 'x86-64', 'x64', 'IA-32', 'ARM64', 'AArch64', 'PowerPC architecture']}
# Hardware launch years only decide whether a separately dated later port is
# required. They never establish that any particular game was released there.
MODERN_HARDWARE_YEARS = {'PSP': 2004, 'Xbox 360': 2005, 'PlayStation 3': 2006, 'Wii': 2006, 'Nintendo DSi': 2008,
                         'Nintendo 3DS': 2011, 'PS Vita': 2011, 'Wii U': 2012, 'PlayStation 4': 2013,
                         'Xbox One': 2013, 'Nintendo Switch': 2017, 'PlayStation 5': 2020,
                         'Oculus Quest': 2019, 'Xbox Series X|S': 2020, 'Atari VCS (2021)': 2021, 'Nintendo Switch 2': 2025}
RELEASE_LABEL_ALIASES = {'PSP': ['PSP', 'PlayStation Portable'], 'PS Vita': ['PS Vita', 'PlayStation Vita', 'Vita'],
                         'Nintendo DSi': ['Nintendo DSi', 'DSi', 'DSiWare'],
                         'PlayStation 3': ['PlayStation 3', 'PS3'], 'PlayStation 4': ['PlayStation 4', 'PS4'],
                         'PlayStation 5': ['PlayStation 5', 'PS5'], 'Xbox Series X|S': ['Xbox Series', 'Series X/S', 'Series X and Series S'],
                         'Nintendo Switch': ['Nintendo Switch', 'Switch'], 'Nintendo Switch 2': ['Nintendo Switch 2', 'Switch 2'],
                         'Oculus Quest': ['Oculus Quest', 'Oculus Quest 1', 'Meta Quest 1']}
ANNOTATION_TEMPLATE = re.compile(r'\{\{\s*(?:efn|sfn|sfnp|refn|note|notelist|citation needed|cn)(?=\s*[|}])', re.I)
AMBIGUOUS_ANNOTATION = re.compile(
    r'\b(?:no release|never|not|unavailable|cancel(?:led|ed)|unreleased|upcoming|planned|'
    r'backwards?[-\s]+compatib\w*|emulat\w*|stream(?:ing|ed)|cloud(?:[-\s]+only)?|'
    r'adaptation|exclusive(?:ly)?|bundled|beta|demo|prototype|early access)\b', re.I)
CANONICAL = {**{key: value.strip() for key, value in NON_CONSOLE_PLATFORMS.items()}, **CONSOLE_PLATFORMS}
for canonical, aliases in {
    'Windows': ['Microsoft Windows', 'PC (Microsoft Windows)', 'Windows PC'],
    'macOS': ['Mac OS X', 'OS X'],
    'Classic Mac OS': ['System 7', 'Mac OS 8', 'Mac OS 9'],
    'DOS': ['MS-DOS'],
    'Arcade': ['Arcade video game machine', 'Arcade video game', 'Arcade game'],
    'Sega Genesis': ['Mega Drive/Genesis', 'Genesis', 'Mega Drive / Genesis'],
    'Sega CD': ['Sega CD/Mega-CD'],
    'Nintendo DS': ['DS'],
    'Nintendo 3DS': ['3DS'],
    'Xbox Series X|S': ['Xbox Series X/S', 'Xbox Series X and S'],
    'web browser': ['Browser', 'Browser game'],
    'Amiga': ['Commodore Amiga'],
    'Commodore 64': ['C64'],
    'Neo Geo': ['Neo Geo (system)', 'Neo Geo MVS'],
    'Nintendo Switch': ['Switch'],
    'Nintendo Switch 2': ['Switch 2'],
    'Oculus Quest': ['Oculus Quest 1', 'Meta Quest 1'],
}.items():
    for alias in [canonical, *aliases]:
        CANONICAL[_key(alias)] = canonical


def digest(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def read_catalog(path):
    if path.suffix == '.gz':
        with gzip.open(path, 'rt', encoding='utf-8') as source:
            return json.load(source)
    return json.loads(path.read_text())


def fetch(url, path):
    if path.exists():
        return json.loads(path.read_text())
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=90) as response:
                result = json.load(gzip.GzipFile(fileobj=response) if response.headers.get('Content-Encoding') == 'gzip' else response)
            if result.get('error'):
                raise RuntimeError(result['error'])
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix('.part')
            temporary.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')))
            temporary.replace(path)
            return result
        except (urllib.error.URLError, TimeoutError, RuntimeError) as error:
            if isinstance(error, urllib.error.HTTPError) and error.code == 429:
                # The public query service can request a one-minute cooldown;
                # never turn an outage into an immediate retry storm.
                if attempt == 5:
                    raise
                raw_delay = error.headers.get('Retry-After', '60')
                delay = int(raw_delay) if str(raw_delay).isdigit() else 60
                if delay > 60:
                    raise
                print(f'Public source rate limit; respecting {max(10, delay)}s cooldown', flush=True)
                time.sleep(max(10, delay))
                continue
            if attempt == 5:
                raise
            time.sleep(min(8, 2 ** attempt))


def load_entity_index():
    result = {}
    folders = [ROOT / '.cache' / 'wikidata', ROOT / '.cache' / 'console-expansion' / 'entities', CACHE / 'entities']
    for folder in folders:
        for path in sorted(folder.glob('*.json')):
            data = json.loads(path.read_text())
            for qid, entity in data.get('entities', {}).items():
                merged = result.setdefault(qid, {})
                # A labels-only response must never erase already known claims.
                merged.update(entity)
    return result


def acquire(games, discover_steam=False):
    CACHE.mkdir(parents=True, exist_ok=True)
    identities = {game.get('externalIds', {}).get('wikidata'): game for game in games if game.get('externalIds', {}).get('wikidata')}
    if discover_steam:
        # Discover broadly, then join ONLY exact Steam app IDs from the catalog.
        query = '''SELECT DISTINCT ?game ?steam ?article WHERE {
 ?game wdt:P1733 ?steam. ?article schema:about ?game; schema:isPartOf <https://en.wikipedia.org/>.
}'''
        source = fetch('https://query.wikidata.org/sparql?' + urllib.parse.urlencode({'query': query, 'format': 'json'}), CACHE / 'steam-discovery-with-wikipedia.json')
        steam = {str(game['steamId']): game for game in games if game.get('steamId')}
        candidates = {}
        for row in source.get('results', {}).get('bindings', []):
            game = steam.get(row['steam']['value'])
            if not game or game.get('externalIds', {}).get('wikidata'):
                continue
            qid = row['game']['value'].rsplit('/', 1)[-1]
            candidates.setdefault(game['id'], []).append({'wikidata': qid, 'article': row.get('article', {}).get('value')})
        # An app ID claimed by multiple entities needs a human identity review.
        discovered = {identity: rows[0] for identity, rows in candidates.items() if len({row['wikidata'] for row in rows}) == 1}
        (CACHE / 'steam-identities.json').write_text(json.dumps({'definition': 'Exact Wikidata P1733 Steam app ID join; release evidence still requires matching Wikipedia page QID and version review.', 'entries': discovered, 'ambiguous': {key: rows for key, rows in candidates.items() if key not in discovered}}, indent=2) + '\n')
        for identity, row in discovered.items():
            identities[row['wikidata']] = next(game for game in games if game['id'] == identity)
        print(f'Discovered {len(discovered)} additional exact Steam identities', flush=True)
    else:
        path = CACHE / 'steam-identities.json'
        if path.exists():
            by_id = {game['id']: game for game in games}
            for identity, row in json.loads(path.read_text()).get('entries', {}).items():
                if identity in by_id:
                    identities[row['wikidata']] = by_id[identity]
    entities = load_entity_index()
    # Discovery already supplies the authoritative English article URL. Its
    # pageprops QID is checked again below, avoiding thousands of redundant
    # entity requests merely to recover the same article title.
    discovered_path = CACHE / 'steam-identities.json'
    if discovered_path.exists():
        for row in json.loads(discovered_path.read_text()).get('entries', {}).values():
            article = row.get('article') or ''
            parsed = urllib.parse.urlsplit(article)
            if parsed.hostname == 'en.wikipedia.org' and parsed.path.startswith('/wiki/'):
                title = urllib.parse.unquote(parsed.path[len('/wiki/'):]).replace('_', ' ')
                entities.setdefault(row['wikidata'], {}).setdefault('sitelinks', {}).setdefault('enwiki', {'title': title})
    missing = sorted(qid for qid in identities if not entities.get(qid, {}).get('sitelinks', {}).get('enwiki'))
    for start in range(0, len(missing), 50):
        chunk = missing[start:start + 50]
        params = {'action': 'wbgetentities', 'ids': '|'.join(chunk), 'props': 'info|sitelinks|claims', 'sitefilter': 'enwiki', 'format': 'json'}
        data = fetch('https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode(params), CACHE / 'entities' / (digest('|'.join(chunk))[:20] + '.json'))
        entities.update(data.get('entities', {}))
        print(f'Identity lookup {min(start + 50, len(missing))}/{len(missing)}', flush=True)
        time.sleep(1.05)
    old_cache = ROOT / '.cache' / 'console-expansion' / 'wikipedia'
    priority = lambda qid: (0 if identities[qid].get('externalIds', {}).get('wikidata') and not identities[qid].get('steamId')
                            else 1 if identities[qid].get('externalIds', {}).get('wikidata') else 2, qid)
    wanted = [(qid, entities[qid]['sitelinks']['enwiki']['title']) for qid in sorted(identities, key=priority)
              if entities.get(qid, {}).get('sitelinks', {}).get('enwiki')
              and not (old_cache / (qid + '.json')).exists() and not (CACHE / 'wikipedia' / (qid + '.json')).exists()]
    batch_size = 50
    for start in range(0, len(wanted), batch_size):
        chunk = wanted[start:start + batch_size]
        titles = [title for _, title in chunk]
        params = {'action': 'query', 'titles': '|'.join(titles), 'prop': 'pageprops|revisions|info', 'ppprop': 'wikibase_item|disambiguation',
                  'inprop': 'url', 'redirects': 1, 'rvprop': 'ids|content', 'rvslots': 'main', 'format': 'json'}
        url = 'https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode(params)
        response = fetch(url, CACHE / 'responses' / (digest('|'.join(titles))[:20] + '.json'))
        expected = {qid for qid, _ in chunk}
        for page in response.get('query', {}).get('pages', {}).values():
            qid = page.get('pageprops', {}).get('wikibase_item')
            revisions = page.get('revisions', [])
            if qid not in expected or not revisions or 'disambiguation' in page.get('pageprops', {}):
                continue
            revision = revisions[0]
            text = revision.get('slots', {}).get('main', {}).get('*', '')
            if not text:
                continue
            result = {'wikidataId': qid, 'title': page['title'], 'sourceUrl': page.get('fullurl') or 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(page['title'].replace(' ', '_')),
                      'sourceApiUrl': url, 'sourceIdentityUrl': 'https://www.wikidata.org/wiki/' + qid, 'pageId': page['pageid'],
                      'lastRevisionId': revision['revid'], 'fetchedAt': CHECKED_AT, 'revisionWikitext': text, 'revisionWikitextSha256': digest(text)}
            path = CACHE / 'wikipedia' / (qid + '.json')
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix('.part')
            temporary.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')))
            temporary.replace(path)
        print(f'Article acquisition {min(start + batch_size, len(wanted))}/{len(wanted)}', flush=True)
        time.sleep(4.1)


def remove_refs(text):
    # Self-closing refs MUST match first. Otherwise a <ref name="x" /> would
    # consume everything through the next paired reference, including fields.
    return re.sub(r'<!--[\s\S]*?-->|<ref\b[^>]*/\s*>|<ref\b[^>]*>[\s\S]*?</ref\s*>', '', text, flags=re.I)


def split_top_level(text, delimiter='|'):
    """Split template arguments while preserving nested templates and links."""
    parts, start, braces, brackets, index = [], 0, 0, 0, 0
    while index < len(text):
        pair = text[index:index + 2]
        if pair in ('{{', '}}', '[[', ']]'):
            if pair == '{{': braces += 1
            elif pair == '}}': braces -= 1
            elif pair == '[[': brackets += 1
            else: brackets -= 1
            index += 2
            continue
        if text[index] == delimiter and not braces and not brackets:
            parts.append(text[start:index])
            start = index + 1
        index += 1
    return parts + [text[start:]]


def infoboxes(text):
    result = []
    for match in re.finditer(r'\{\{\s*Infobox[ _]video[ _]game\b', text, re.I):
        start, depth, index = match.start(), 1, match.end()
        while depth and index < len(text):
            pair = text[index:index + 2]
            if pair == '{{': depth += 1; index += 2
            elif pair == '}}': depth -= 1; index += 2
            else: index += 1
        if depth:
            continue
        raw = text[start + 2:index - 2]
        fields = {}
        for argument in split_top_level(raw)[1:]:
            if '=' in argument:
                key, value = argument.split('=', 1)
                fields[key.strip().lower()] = value.strip()
        result.append(fields)
    return result


def plain_wikitext(text):
    text = remove_refs(text)
    text = re.sub(r'\[\[([^\]|]+)(?:\|([^\]]+))?\]\]', lambda match: match.group(2) or match.group(1), text)
    text = re.sub(r'\[https?://[^ ]+\s+([^\]]+)\]', r'\1', text)
    text = re.sub(r'<[^>]+>', ' ', text)
    return html.unescape(re.sub(r"'{2,}", '', text))


def title_identity_key(value):
    """Only typographic normalization, not fuzzy title/edition matching."""
    value = unicodedata.normalize('NFKC', plain_wikitext(value)).casefold()
    value = re.sub(r'\s*\((?:19\d{2}|20\d{2})(?: video game)?\)\s*$', '', value)
    value = re.sub(r'\s*\(video game\)\s*$', '', value)
    value = value.replace('+', ' plus ')
    return ''.join(character for character in value if character.isalnum())


def release_product_title_key(value):
    # NFKC expands ™ and ℠ to letters; discard the marks before normalizing.
    return title_identity_key(re.sub(r'[®™℠]', '', html.unescape(value)))


def separate_release_annotations(text):
    """Extract complete annotation templates without taking facts from nested markup."""
    parts, notes, offset = [], [], 0
    while match := ANNOTATION_TEMPLATE.search(text, offset):
        depth, end = 1, match.end()
        while depth and end < len(text):
            pair = text[end:end + 2]
            if pair == '{{': depth += 1; end += 2
            elif pair == '}}': depth -= 1; end += 2
            else: end += 1
        if depth:
            break
        parts.append(text[offset:match.start()])
        notes.append(text[match.start():end])
        offset = end
    return ''.join([*parts, text[offset:]]), notes


def resolve_platform(value):
    # These are distinct operating systems whose lossy alphanumeric keys collide.
    if value.strip().casefold() == 'mac os':
        return 'Classic Mac OS'
    if value.strip().casefold() == 'macos':
        return 'macOS'
    return CANONICAL.get(_key(value))


def platform_field(raw):
    raw = remove_refs(raw)
    if re.search(r'\b(cancelled|canceled|unreleased|upcoming|planned|remake|remaster(?:ed)?)\b', raw, re.I):
        return [], [], 'version-or-release-status-in-platform-field'
    # Every link must resolve through an explicit platform alias. Linking a
    # peripheral/distribution service does not turn it into release hardware.
    recognized, auxiliary, unknown_links = [], [], []
    def replace_link(match):
        parts = match.group(1).split('|')
        target, label = parts[0].strip(), parts[-1].strip()
        clean_target = re.sub(r'\s*\([^)]*\)$', '', target)
        # A recognized link target identifies the entity. Its display label may
        # be generic, historical or simply misleading and cannot override it.
        platform = resolve_platform(clean_target)
        channel = AUXILIARY_PLATFORMS.get(_key(clean_target))
        if not platform and not channel:
            platform = resolve_platform(label)
            channel = AUXILIARY_PLATFORMS.get(_key(label))
        if platform:
            recognized.append(platform)
            return ''
        if channel:
            auxiliary.append(channel)
            return ''
        unknown_links.append(label)
        return ''
    leftover = re.sub(r'\[\[([^\]]+)\]\]', replace_link, raw)
    # Presentation templates carry no new platform facts.
    leftover = re.sub(r'\{\{\s*(?:plainlist|flatlist|hlist|ubl|unbulleted list|unbulletedlist|nowrap|Nowrap begin|Nowrap end)\s*\|?', '', leftover, flags=re.I)
    leftover = leftover.replace('}}', '')
    leftover = re.sub(r'\{\{\s*(?:efn|sfn|refn|note|notelist)\b[\s\S]*?\}\}', '', leftover, flags=re.I)
    leftover = re.sub(r'<br\s*/?>|\n|[,;|]', '\n', leftover, flags=re.I)
    unknown = unknown_links[:]
    for token in leftover.splitlines():
        token = html.unescape(token.strip(" *#{} \t\r'"))
        token = re.sub(r'\s*\((?:Japan|North America|Europe|PAL|worldwide)(?: only)?\)\s*', '', token, flags=re.I).strip()
        if not token:
            continue
        key = _key(token)
        if resolve_platform(token): recognized.append(resolve_platform(token))
        elif key in AUXILIARY_PLATFORMS: auxiliary.append(AUXILIARY_PLATFORMS[key])
        else: unknown.append(token)
    return list(dict.fromkeys(recognized)), list(dict.fromkeys(auxiliary)), ('unknown-platform-token:' + '; '.join(unknown)) if unknown else None


def release_status(raw):
    raw = remove_refs(raw)
    if re.search(r'\b(TBA|TBD|to be announced|to be determined|cancelled|canceled|unreleased|upcoming|planned)\b', raw, re.I):
        return 'unresolved-or-unreleased-date'
    years = [int(value) for value in re.findall(r'\b(19\d{2}|20\d{2})\b', raw)]
    if not years:
        return 'missing-release-date'
    if max(years) > CUTOFF.year:
        return 'future-release-date'
    # The release template's first date, and explicit ISO/English dates, are
    # checked against the actual audit date, not merely the current year.
    for year, month, day in re.findall(r'\b(20\d{2})[|/-](\d{1,2})[|/-](\d{1,2})\b', raw):
        try:
            if dt.date(int(year), int(month), int(day)) > CUTOFF:
                return 'future-release-date'
        except ValueError:
            return 'invalid-release-date'
    text = plain_wikitext(raw)
    months = '|'.join(dt.date(2020, value, 1).strftime('%B') for value in range(1, 13))
    current_year = str(CUTOFF.year)
    if CUTOFF.year in years and not (
        re.search(r'\b' + current_year + r'[|/-]\d{1,2}[|/-]\d{1,2}\b', raw)
        or re.search(r'\b(?:' + months + r')\s+(?:\d{1,2},?\s+)?' + current_year + r'\b', text, re.I)
        or re.search(r'\b\d{1,2}\s+(?:' + months + r')\s+' + current_year + r'\b', text, re.I)
    ):
        return 'current-year-release-date-insufficiently-specific'
    for value in re.findall(r'\b(?:' + months + r')\s+\d{1,2},?\s+20\d{2}\b', text, re.I):
        for format_ in ('%B %d, %Y', '%B %d %Y'):
            try:
                if dt.datetime.strptime(value, format_).date() > CUTOFF:
                    return 'future-release-date'
                break
            except ValueError:
                pass
    for value in re.findall(r'\b\d{1,2}\s+(?:' + months + r')\s+20\d{2}\b', text, re.I):
        try:
            if dt.datetime.strptime(value, '%d %B %Y').date() > CUTOFF:
                return 'future-release-date'
        except ValueError:
            pass
    for match in re.finditer(r'\b(?:' + months + r')\s+20\d{2}\b', text, re.I):
        value = match.group()
        try:
            date = dt.datetime.strptime(value, '%B %Y').date()
            if date > CUTOFF:
                return 'future-release-date'
            if (date.year == CUTOFF.year and date.month == CUTOFF.month
                    and not re.search(r'\d{1,2}\s+$', text[max(0, match.start() - 4):match.start()])):
                return 'current-month-release-date-insufficiently-specific'
        except ValueError:
            pass
    return None


def explicit_released_date(segment):
    """A bounded source release date must have elapsed by the audit date."""
    # Footnotes may mention an original game's year without dating this port.
    # Keep release/date templates, but remove nested annotation templates.
    segment, _ = separate_release_annotations(segment)
    text = plain_wikitext(segment)
    months = '|'.join(dt.date(2020, value, 1).strftime('%B') for value in range(1, 13))
    for year, month, day in re.findall(r'\b(19\d{2}|20\d{2})[|/-](\d{1,2})[|/-](\d{1,2})\b', segment):
        try:
            if dt.date(int(year), int(month), int(day)) <= CUTOFF:
                return True
        except ValueError:
            pass
    for pattern, formats in [(r'\b(?:' + months + r')\s+\d{1,2},?\s+(?:19|20)\d{2}\b', ('%B %d, %Y', '%B %d %Y')),
                             (r'\b\d{1,2}\s+(?:' + months + r')\s+(?:19|20)\d{2}\b', ('%d %B %Y',))]:
        for value in re.findall(pattern, text, re.I):
            for format_ in formats:
                try:
                    if dt.datetime.strptime(value, format_).date() <= CUTOFF:
                        return True
                    break
                except ValueError:
                    pass
    for value in re.findall(r'\b(?:' + months + r')\s+(?:19|20)\d{2}\b', text, re.I):
        parsed = dt.datetime.strptime(value, '%B %Y').date()
        if parsed.replace(day=calendar.monthrange(parsed.year, parsed.month)[1]) <= CUTOFF:
            return True
    # A historical year is a bounded interval entirely before the audit date.
    return any(int(year) < CUTOFF.year for year in re.findall(r'\b(19\d{2}|20\d{2})(?=\s*(?:[|}]|$))', text))


def platform_release_is_dated(platform, raw_release):
    aliases = RELEASE_LABEL_ALIASES.get(platform, [platform])
    suffix = r'(?!\s*2\b)' if platform == 'Nintendo Switch' else r'(?!\s*U\b)' if platform == 'Wii' else ''
    pattern = r'(?<!\w)(?:' + '|'.join(re.escape(alias) for alias in aliases) + r')(?!\w)' + suffix
    raw_release, _ = separate_release_annotations(remove_refs(raw_release))
    headers = list(re.finditer(r"'{3,}([^'\n]+)'{3,}", raw_release))
    for index, header in enumerate(headers):
        if re.search(pattern, plain_wikitext(header.group(1)), re.I):
            end = headers[index + 1].start() if index + 1 < len(headers) else len(raw_release)
            if explicit_released_date(raw_release[header.end():end]):
                return True
    # An unbolded platform must still have a date in its own line/semicolon
    # block; another platform's earlier release cannot validate an undated port.
    if not headers:
        plain = plain_wikitext(re.sub(r'<br\s*/?>', '\n', raw_release, flags=re.I))
        for block in re.split(r'[;\n]', plain):
            match = re.search(pattern, block, re.I)
            if match and explicit_released_date(block[match.end():]):
                return True
    return False


def review(game, wiki, qid, details=None, *, stage_markup=False):
    """Return a reviewed change or an explicit reason to retain existing data."""
    if wiki.get('wikidataId') != qid or not wiki.get('lastRevisionId') or not wiki.get('pageId'):
        return None, 'source-identity-unverified'
    text = wiki.get('revisionWikitext') or ''
    if not text:
        return None, 'revision-wikitext-missing'
    if wiki.get('revisionWikitextSha256') and digest(text) != wiki['revisionWikitextSha256']:
        return None, 'revision-hash-mismatch'
    boxes = infoboxes(remove_refs(text))
    if len(boxes) != 1:
        return None, 'multiple-product-infoboxes' if boxes else 'no-video-game-infobox'
    box = boxes[0]
    raw = box.get('platforms') or box.get('platform') or ''
    if not raw:
        return None, 'missing-platform-field'
    # Distinct remakes/remasters and same-name variants often share an article;
    # source qualifiers in any infobox field require a narrower manual decision.
    product_fields = ' '.join(box.get(key, '') for key in ('title', 'platforms', 'platform', 'released', 'release', 'developer'))
    edition = r'\b(?:remake|remaster(?:ed)?|original version|HD version|HD remaster|definitive edition|ultimate edition|complete edition|final cut|anniversary edition|enhanced edition|special edition|redux|touch|xbox edition|legacy of thieves|collections?|trilogy)\b'
    if re.search(edition, remove_refs(product_fields), re.I):
        return None, 'mixed-version-infobox'
    if re.search(r'\b(?:Chapter\s+[1-9]|Episode\s+[1-9])\b', remove_refs(box.get('released') or box.get('release') or ''), re.I):
        return None, 'episodic-release-platform-scope-needs-review'
    edition = r'\b(?:remaster(?:ed)?|remake|definitive edition|ultimate edition|complete edition|final cut|anniversary edition|enhanced edition|special edition|redux|game of the year edition|GOTY edition|HD|touch|xbox edition|collections?|trilogy)\b'
    if re.search(edition, game['name'], re.I) and not re.search(edition, plain_wikitext(box.get('title', '')), re.I):
        return None, 'edition-specific-record-needs-product-review'
    exact_title = False
    if game.get('steamId') or stage_markup:
        title_key = release_product_title_key if stage_markup else title_identity_key
        record_key = title_key(game['name'])
        source_key = title_key(box.get('title') or wiki.get('title', ''))
        exact_title = bool(record_key and record_key == source_key)
    if game.get('steamId'):
        # External IDs can aggregate base games and enhanced editions. A strict
        # title/infobox agreement is required for automatic platform replacement;
        # typography and a disambiguating year are the only normalizations.
        if not exact_title:
            return None, 'steam-product-title-needs-review'
    release_markup = box.get('released') or box.get('release') or ''
    platform_markup = raw
    dated_markup = release_markup
    if stage_markup and exact_title and (game.get('steamId') or classify_game(game)['status'] in {'mixed', 'non-console', 'reviewed-non-console-exclusive'}):
        platform_markup, platform_notes = separate_release_annotations(raw)
        dated_markup, release_notes = separate_release_annotations(release_markup)
        if any(AMBIGUOUS_ANNOTATION.search(note) for note in platform_notes + release_notes):
            return None, 'annotation-release-scope-needs-review'
    status = release_status(dated_markup)
    if status:
        return None, status
    release_years = [int(value) for value in re.findall(r'\b(19\d{2}|20\d{2})\b', remove_refs(dated_markup))]
    if game.get('year') and min(release_years) > game['year']:
        return None, 'article-release-after-record-year'
    platforms, auxiliary, error = platform_field(platform_markup)
    if error:
        return None, error
    if not platforms:
        return None, 'no-concrete-hardware'
    wikipedia_platforms = platforms[:]
    original_platforms = game.get('metadataEnrichment', {}).get('originalPlatforms', game.get('platforms', []))
    for platform in platforms:
        if (platform not in original_platforms and platform in MODERN_HARDWARE_YEARS
                and MODERN_HARDWARE_YEARS[platform] > min(release_years)):
            if not platform_release_is_dated(platform, dated_markup):
                return None, 'later-hardware-without-explicit-release-date:' + platform
    # Peripheral-only assertions are audited but never made into platforms.
    if game.get('steamId'):
        desktop = [value for value in game.get('platforms', []) if value in DESKTOP]
        if not desktop:
            return None, 'steam-desktop-source-missing'
        platforms = desktop + [value for value in platforms if value not in DESKTOP]
    # Preserve the existing, independently publisher-reviewed collection release
    # corrections. An absent Wikipedia infobox port is not a source retraction.
    publisher_correction = game.get('platformCorrection') or {}
    added = publisher_correction.get('addedPlatform')
    if added and added in game.get('platforms', []) and publisher_correction.get('publisherUrl'):
        platforms.append(added)
    platforms = list(dict.fromkeys(platforms))
    # Missing infobox hardware is not a retraction. Older official rereleases
    # (including unchanged originals in collections/emulation services) often
    # appear only in the article body. Preserve prior claims for separate review.
    retained, excluded = [], []
    for previous in original_platforms:
        if _key(previous) in AUXILIARY_PLATFORMS or _key(previous) in NOT_RELEASE_HARDWARE:
            excluded.append(previous)
        else:
            canonical = resolve_platform(previous)
            # Renaming an unsupported old claim would make its canonical label
            # look like a new, Wikipedia-backed addition. Normalize only when
            # this exact canonical platform is actually present in the source.
            retained.append(canonical if canonical in wikipedia_platforms else previous)
    outside_infobox = [value for value in retained if value not in wikipedia_platforms and value not in DESKTOP]
    if details is not None:
        details['retainedOutsideInfobox'] = list(dict.fromkeys(outside_infobox))
    platforms = list(dict.fromkeys(retained + platforms))
    if set(platforms) == set(original_platforms):
        return None, 'confirmed-no-change'
    entry = {'id': game['id'], 'name': game['name'], 'year': game.get('year'), 'mode': 'replace', 'platforms': platforms,
             'sources': [{'url': wiki['sourceUrl'], 'title': wiki['title'], 'platforms': wikipedia_platforms,
                          'basis': 'Identity-checked video-game infobox explicitly lists the platforms attributed to this source; release dates were checked against the audit date. Independently retained Steam desktop OS and prior publisher corrections are not attributed to Wikipedia.',
                          'accessedAt': CHECKED_AT, 'revision': wiki['lastRevisionId'], 'sha256': digest(text), 'pageId': wiki['pageId'],
                          'platformFieldSha256': digest(raw), 'releaseFieldSha256': digest(release_markup)}],
             'reason': 'Add explicitly released hardware from the exact game article while preserving earlier platform claims pending separate review; normalize known aliases and exclude distribution channels, peripherals and CPU architectures.',
             'wikidata': qid, 'steamId': game.get('steamId'), 'sourceDescriptionSha256': digest(str(game.get('description') or '')), 'expectedPlatforms': original_platforms}
    if auxiliary:
        entry['excludedChannelsOrPeripherals'] = auxiliary
    if excluded:
        entry['excludedNonHardwareClaims'] = excluded
    if outside_infobox:
        entry['retainedOutsideInfobox'] = list(dict.fromkeys(outside_infobox))
    if not game.get('externalIds', {}).get('wikidata'):
        entry['identityEvidence'] = {'kind': 'exact-steam-app-id', 'steamId': game['steamId'], 'wikidata': qid,
                                     'url': 'https://www.wikidata.org/wiki/' + qid, 'property': 'P1733'}
    return entry, 'changed'


def build_overlay(games, output, allow_partial=False, *, stage_markup=False):
    extra = CACHE / 'steam-identities.json'
    discoveries = json.loads(extra.read_text()).get('entries', {}) if extra.exists() else {}
    statuses, entries, unresolved, retained_claims = Counter(), [], [], []
    candidates, replayed = [], 0
    qid_counts = Counter(game.get('externalIds', {}).get('wikidata') or discoveries.get(game['id'], {}).get('wikidata') for game in games)
    existing_cache = ROOT / '.cache' / 'console-expansion' / 'wikipedia'
    if output.exists() and not allow_partial and not stage_markup:
        published = json.loads(output.read_text())
        by_id = {game['id']: game for game in games}
        for entry in published.get('entries', []):
            qid = entry.get('wikidata')
            if not qid or not any((folder / (qid + '.json')).exists() for folder in (existing_cache, CACHE / 'wikipedia')):
                raise ValueError('Refusing to replace published platform evidence without its source cache; run --acquire first, or use --allow-partial only for research QA.')
            game = by_id.get(entry['id'], {})
            if not game.get('externalIds', {}).get('wikidata') and discoveries.get(entry['id'], {}).get('wikidata') != qid:
                raise ValueError('Refusing to replace published platform evidence without the exact Steam identity mapping cache; run --acquire --discover-steam first.')
    for game in games:
        if stage_markup and (game.get('metadataQuality') or classify_game(game)['status'] == 'reported-console-only'):
            continue
        qid = game.get('externalIds', {}).get('wikidata') or discoveries.get(game['id'], {}).get('wikidata')
        if not qid:
            statuses['no-exact-external-identity'] += 1
            continue
        if qid_counts[qid] > 1:
            statuses['multiple-catalog-products-sharing-wikidata'] += 1
            unresolved.append({'id': game['id'], 'wikidata': qid, 'reason': 'multiple-catalog-products-sharing-wikidata'})
            continue
        path = existing_cache / (qid + '.json')
        if not path.exists():
            path = CACHE / 'wikipedia' / (qid + '.json')
        if not path.exists():
            statuses['no-exact-article-cache'] += 1
            unresolved.append({'id': game['id'], 'wikidata': qid, 'reason': 'no-exact-article-cache'})
            continue
        details = {}
        wiki = json.loads(path.read_text())
        entry, status = review(game, wiki, qid, details)
        if stage_markup:
            replayed += 1
            candidate, candidate_status = review(game, wiki, qid, stage_markup=True)
            if (status, entry) != (candidate_status, candidate):
                candidates.append({'id': game['id'], 'name': game['name'], 'wikidata': qid,
                                   'sourceUrl': wiki.get('sourceUrl'), 'revision': wiki.get('lastRevisionId'),
                                   'currentPlatforms': game.get('platforms', []),
                                   'previousStatus': status, 'candidateStatus': candidate_status,
                                   'candidateEntry': candidate})
            continue
        if details.get('retainedOutsideInfobox'):
            retained_claims.append({'id': game['id'], 'platforms': details['retainedOutsideInfobox'], 'reason': 'Prior platform claims are absent from the infobox but have not been retracted; review article-body/publisher rerelease evidence before removing.'})
        statuses[status.split(':', 1)[0]] += 1
        if entry:
            entries.append(entry)
        elif status != 'confirmed-no-change':
            unresolved.append({'id': game['id'], 'wikidata': qid, 'reason': status})
    if stage_markup:
        result = {'version': 1, 'checkedAt': CHECKED_AT, 'replayedExactIdentities': replayed,
                  'definition': 'Research candidates from frozen source markup. Product adaptations, edition-specific releases and hardware claims require independent source review before publication.',
                  'reviewCandidates': candidates}
        temporary = output.with_suffix('.part')
        temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
        temporary.replace(output)
        print(f'Staged {len(candidates)} candidate differences across {replayed} exact identities.', flush=True)
        return
    result = {'version': 1, 'checkedAt': CHECKED_AT,
              'definition': 'Exact game identities and frozen Wikipedia revision infoboxes establish reported released hardware. This audit is not proof of exhaustive release history or native support through emulation/backward compatibility.',
              'entries': sorted(entries, key=lambda entry: entry['id']),
              'audit': {'catalogRecords': len(games), 'exactIdentityRecords': len(games) - statuses['no-exact-external-identity'],
                        'sourceReviewedRecords': statuses['changed'] + statuses['confirmed-no-change'], 'changedRecords': len(entries),
                        'unresolvedRecords': len(games) - statuses['changed'] - statuses['confirmed-no-change'],
                        'confirmedUnchangedRecords': statuses['confirmed-no-change'], 'statusCounts': dict(sorted(statuses.items())), 'unresolved': unresolved,
                        'retainedPlatformReviewQueue': retained_claims,
                        'safety': ['No title matching or platform guessing.', 'Wikidata P400 is never unioned as new release evidence.', 'An absent infobox claim never retracts existing hardware; previous claims are retained and queued for review.', 'Multiple products, unresolved tokens, future/cancelled releases and version qualifiers require review.', 'Steam desktop operating systems stay anchored to the Steam source.']}}
    temporary = output.with_suffix('.part')
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    temporary.replace(output)
    print(json.dumps({key: value for key, value in result['audit'].items() if key not in {'unresolved', 'retainedPlatformReviewQueue'}}, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', type=Path, default=ROOT / 'dist' / 'data' / 'games.json.gz')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--acquire', action='store_true')
    parser.add_argument('--discover-steam', action='store_true')
    parser.add_argument('--allow-partial', action='store_true', help='Research QA only: permit replacing an output whose previous source caches are missing')
    parser.add_argument('--stage-markup', action='store_true', help='Compare conservative title and annotation normalization against existing rules. Requires a separate research output path.')
    args = parser.parse_args()
    published_output = ROOT / 'scripts' / 'release-platform-enrichment.json'
    if args.stage_markup and (args.output is None or args.output.resolve() == published_output):
        parser.error('--stage-markup requires --output outside the published release-platform overlay')
    games = read_catalog(args.catalog)
    if args.acquire:
        acquire(games, args.discover_steam)
    build_overlay(games, args.output or published_output, args.allow_partial, stage_markup=args.stage_markup)


if __name__ == '__main__':
    main()
