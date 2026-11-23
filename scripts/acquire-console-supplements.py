#!/usr/bin/env python3
"""Cache cited gameplay research pages; never approve or publish their facts.

The discovery input comes from exact pinned own-game Wikipedia citations.
Successful fetches are proposals only. A separate identity review must approve
the manifest before console_metadata_quality can use any external gameplay.
"""
from __future__ import annotations

import argparse
import concurrent.futures
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import threading
import time
import unicodedata
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

import console_metadata_quality as QUALITY
from console_coverage import _CONSOLE_ALIASES

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache/console-expansion-3/supplemental'
DOMAINS = {
    'ign.com', 'gamespot.com', 'eurogamer.net', 'nintendolife.com',
    'nintendoworldreport.com', 'gamesradar.com', 'gamerevolution.com',
    'destructoid.com', 'rpgfan.com', 'rpgamer.com', 'gamezone.com',
    'gaming-age.com', 'gamingnexus.com', 'videogamer.com', 'pushsquare.com',
    'purexbox.com', 'hardcoregaming101.net', 'hardcoregamer.com',
    'worthplaying.com', 'timeextension.com', 'cubed3.com', 'nintendojo.com',
    'nintendo.com', 'nintendo.co.jp', 'nintendo.co.uk', 'playstation.com',
    'ea.com', 'easports.com', 'xbox.com', 'konami.com', 'sega.com',
    'capcom.com', 'bandainamcoent.com', 'atlus.com', 'square-enix-games.com',
    'videogamemanual.com', 'manuals.plus', 'atariage.com', 'digitpress.com',
    'mediaroom.com', 'take2games.com', '4gamer.net', 'gamekult.com', 'psu.com',
    'gamesdatabase.org', 'replacementdocs.com', 'segaretro.org', 'sega-16.com',
    'smspower.org', 'gamefaqs.com', 'mobygames.com', 'hardcoregaming101.net',
    'cgmagonline.com', 'jeuxvideo.com', 'rpgsite.net', 'impulsegamer.com',
    'world-of-nintendo.com', 'everyeye.it', 'darkzero.co.uk',
}
OFFICIAL = {'nintendo.com', 'nintendo.co.jp', 'nintendo.co.uk', 'playstation.com',
            'ea.com', 'easports.com', 'xbox.com', 'konami.com', 'sega.com',
            'capcom.com', 'bandainamcoent.com', 'atlus.com', 'square-enix-games.com'}
_LOCK, _NEXT = threading.Lock(), {}


def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def key(value):
    return ''.join(c for c in unicodedata.normalize('NFKC', value).casefold() if c.isalnum())


def contains_title(title, text):
    def words(value):
        return re.sub(r'[\W_]+', ' ', unicodedata.normalize('NFKC', value).casefold()).strip()
    needle, haystack = words(title), words(text)
    return bool(needle and re.search(r'(?<!\w)' + re.escape(needle) + r'(?!\w)', haystack))


def domain(url):
    host = (urlsplit(url).hostname or '').lower()
    return next((name for name in DOMAINS if host == name or host.endswith('.' + name)), None)


def safe_url(url):
    parts = urlsplit(url)
    return parts.scheme in {'http', 'https'} and not parts.username and not parts.password and parts.port in {None, 80, 443} and domain(url)


class PublicRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        if not safe_url(newurl):
            raise ValueError('Redirect outside the reviewed public-source domains')
        return super().redirect_request(request, fp, code, msg, headers, newurl)


def context_quotes(game, extracted):
    heading = next((line for line in extracted['headings'] if contains_title(game['name'], line)), None)
    if not heading and len(extracted['title']) < 300 and contains_title(game['name'], extracted['title']):
        heading = extracted['title']
    if not heading:
        return None, None, []
    hardware = []
    for platform in game.get('platforms', []):
        for alias in [platform, *_CONSOLE_ALIASES.get(platform, [])]:
            if len(alias) >= 3:
                hardware.append((platform, alias))
    lines = extracted['text'].splitlines()
    for index, line in enumerate(lines):
        if len(line) > 1600:
            continue
        for platform, alias in hardware:
            pattern = re.compile(r'\b' + re.escape(alias) + r'\b', re.I)
            found = pattern.search(line)
            if not found:
                continue
            before, after = line[max(0, found.start()-65):found.start()], line[found.end():found.end()+65]
            if index and re.fullmatch(r'(?:Platforms?|Systems?|Reviewed on)\s*:?\s*', lines[index-1], re.I):
                return heading, lines[index-1] + '\n' + line, [platform]
            if not (re.search(r'\b(?:for|on|platforms?|systems?|reviewed|version|release)\b', before, re.I)
                    or re.search(r'\b(?:version|review|game|exclusive|release)\b', after, re.I)):
                continue
            quote = line[max(0, found.start()-110):min(len(line), found.end()+140)]
            return heading, quote, [platform]
    return heading, None, []


def fetch_page(citation):
    cited = citation['url']
    parts = urlsplit(cited)
    url = urlunsplit(('https', parts.netloc, parts.path, parts.query, parts.fragment))
    if not safe_url(url):
        return {'error': 'unsupported-public-source-domain', 'sourceUrl': url}
    source_id = sha(url)[:24]
    meta_path = CACHE / 'fetches' / (source_id + '.json')
    def extract(raw):
        if raw.startswith(b'%PDF'):
            value = QUALITY.extract_supplemental_pdf(raw)
            return value, {'extractionVersion': 'pdftotext-v1', 'extractionToolVersion': value['toolVersion']}
        return QUALITY.extract_supplemental_html(raw), {'extractionVersion': 'visible-html-v2'}
    if meta_path.exists():
        meta = json.loads(meta_path.read_text())
        raw_path = ROOT / meta['rawFile']
        if raw_path.is_file():
            raw = raw_path.read_bytes()
            if sha(raw) == meta['rawSha256']:
                extracted, version = extract(raw)
                meta.update(textSha256=sha(extracted['text']), **version)
                meta_path.write_text(json.dumps(meta, ensure_ascii=False) + '\n')
                return {**meta, **extracted}
    host = domain(url)
    with _LOCK:
        delay = max(0, _NEXT.get(host, 0) - time.monotonic())
        _NEXT[host] = time.monotonic() + delay + .8
    if delay:
        time.sleep(delay)
    try:
        request = Request(url, headers={'User-Agent': 'WaypointCatalogResearch/1.0 (source-linked metadata review)', 'Accept': 'text/html,application/pdf', 'Accept-Encoding': 'identity'})
        with build_opener(PublicRedirects()).open(request, timeout=25) as response:
            mime = response.headers.get('Content-Type', '').lower()
            if 'html' not in mime and 'pdf' not in mime and 'octet-stream' not in mime:
                raise ValueError('Not an HTML or PDF research page')
            raw = response.read(24 * 1024 * 1024 + 1)
            if len(raw) > 24 * 1024 * 1024:
                raise ValueError('Research page exceeds the acquisition bound')
            final = response.geturl()
        extracted, version = extract(raw)
        if len(extracted['text'].split()) < 100:
            raise ValueError('Missing readable source narrative')
        raw_path = CACHE / 'raw' / (source_id + ('.pdf' if raw.startswith(b'%PDF') else '.html'))
        meta = {'sourceId': source_id, 'sourceUrl': url, 'finalUrl': final,
                'fetchedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                'rawFile': str(raw_path.relative_to(ROOT)), 'rawSha256': sha(raw),
                'textSha256': sha(extracted['text']), **version}
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        meta_path.parent.mkdir(parents=True, exist_ok=True)
        raw_path.write_bytes(raw)
        meta_path.write_text(json.dumps(meta, ensure_ascii=False) + '\n')
        return {**meta, **extracted}
    except Exception as error:
        return {'sourceUrl': url, 'error': str(error)}


def proposals(discovery, per_game):
    result = []
    for row in discovery['entries']:
        game = row['game']
        choices = []
        for citation in row['citations']:
            if not safe_url(citation['url']):
                continue
            # A cited review of another game is not this game's source.
            if not contains_title(game['name'], citation['title']):
                continue
            review = bool(re.search(r'review|preview|hands.on|impressions', citation['title'] + ' ' + citation['url'], re.I))
            official = domain(citation['url']) in OFFICIAL
            if not review and not official:
                continue
            choices.append((not official, not review, citation['url'], citation))
        seen = set()
        for _, _, url, citation in sorted(choices, key=lambda item: item[:3]):
            if url in seen:
                continue
            if len(seen) >= per_game:
                break
            seen.add(url)
            result.append((row, citation))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT / '.cache/console-expansion-3/supplemental-source-discovery.json')
    parser.add_argument('--output', type=Path, default=ROOT / '.cache/console-expansion-3/supplemental-acquisition-proposals.json')
    parser.add_argument('--workers', type=int, default=6)
    parser.add_argument('--per-game', type=int, default=2)
    parser.add_argument('--limit', type=int, default=0)
    parser.add_argument('--research-briefs', type=Path, help='Candidate URLs from separate native research briefs; every source still requires explicit identity review')
    parser.add_argument('--exclude-proposals', action='append', type=Path, default=[], help='Skip exact game/URL pairs already attempted in an earlier acquisition wave')
    args = parser.parse_args()
    if not 1 <= args.workers <= 8 or not 1 <= args.per_game <= 4:
        parser.error('workers must be1–8; per-game1–4')
    discovery = json.loads(args.input.read_text())
    if args.research_briefs:
        lookup = {row['game']['id']: row for row in discovery['entries']}
        work, seen = [], set()
        for line in args.research_briefs.read_text().splitlines():
            brief = json.loads(line)
            if brief.get('status') != 'complete' or brief['id'] not in lookup:
                continue
            for url in brief.get('sources', []):
                if safe_url(url) and (brief['id'], url) not in seen:
                    seen.add((brief['id'], url))
                    work.append((lookup[brief['id']], {'url': url, 'origin': 'manual-source-review',
                                 'researchJobId': brief.get('generation', {}).get('jobId')}))
    else:
        work = proposals(discovery, args.per_game)
    attempted = set()
    for path in args.exclude_proposals:
        prior = json.loads(path.read_text())
        attempted.update((entry['id'], entry['sourceUrl']) for entry in prior.get('entries', []) + prior.get('failures', []))
    if attempted:
        def https_url(url):
            parts = urlsplit(url)
            return urlunsplit(('https', parts.netloc, parts.path, parts.query, parts.fragment))
        work = [(row, citation) for row, citation in work if (row['game']['id'], https_url(citation['url'])) not in attempted]
    if args.limit:
        work = work[:args.limit]
    unique = {citation['url']: citation for _, citation in work}
    pages = {}
    print(json.dumps({'event': 'acquisition_plan', 'gameSources': len(work), 'uniquePages': len(unique)}), flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(fetch_page, citation): url for url, citation in unique.items()}
        for future in concurrent.futures.as_completed(pending):
            url = pending[future]
            pages[url] = future.result()
            if len(pages) % 25 == 0:
                print(json.dumps({'event': 'fetched', 'done': len(pages), 'readable': sum('error' not in page for page in pages.values())}), flush=True)
    entries, failures = [], []
    for row, citation in work:
        page = pages[citation['url']]
        if 'error' in page:
            failures.append({'id': row['game']['id'], **page})
            continue
        game = row['game']
        title_quote, platform_quote, platforms = context_quotes(game, page)
        entry = {key: page[key] for key in ('sourceId', 'sourceUrl', 'finalUrl', 'title', 'fetchedAt', 'rawFile', 'rawSha256', 'text', 'textSha256', 'extractionVersion')}
        if page.get('extractionToolVersion'):
            entry['extractionToolVersion'] = page['extractionToolVersion']
        entry.update(id=game['id'], name=game['name'], year=game.get('year'), sourceDescriptionSha256=sha(game.get('description') or ''),
                     kind=('official-manual' if page['extractionVersion'] == 'pdftotext-v1' else 'official-product' if domain(page['sourceUrl']) in OFFICIAL else 'published-review'), scope='gameplay-and-objective',
                     identity={'status': 'needs-source-identity-review', 'canonicalTitle': game['name'], 'titleQuote': title_quote,
                               'platforms': platforms, 'platformQuote': platform_quote, 'basis': 'Unapproved source-citation and literal title/hardware-context proposal; requires independent exact-product scope review.'},
                     origin=citation.get('origin', 'cited-source'))
        if entry['origin'] == 'cited-source':
            entry['citation'] = {'wikipediaUrl': row['sourceIdentity'], 'wikipediaRevision': row['sourceRevision'], 'wikipediaSha256': row['sourceSha256'],
                                 'citedUrl': citation['url'], 'citedTitle': citation['title'], 'citationExcerpt': citation['citationExcerpt'], 'citationSha256': sha(citation['citationExcerpt'])}
        else:
            entry['discovery'] = {'method': 'native-web-source-research', 'researchJobId': citation.get('researchJobId'), 'definition': 'Returned source locator only; actual bytes/text and exact-product identity require separate verification.'}
        entries.append(entry)
    document = {'version': 1, 'approved': False, 'entries': entries, 'failures': failures}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(document, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(json.dumps({'event': 'acquisition_completed', 'readableSources': len(entries), 'sourceIdentityProposals': sum(bool(e['identity']['titleQuote'] and e['identity']['platformQuote']) for e in entries), 'failures': len(failures)}), flush=True)


if __name__ == '__main__':
    main()
