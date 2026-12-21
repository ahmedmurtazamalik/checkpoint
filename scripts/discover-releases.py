#!/usr/bin/env python3
"""Discover Steam and IGDB releases in an isolated, resumable staging queue."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from build_catalog import ROOT, NON_GAME_NAME, SOFTWARE_GENRES, load_catalog, plain_text
from release_catalog import EXCLUDED, steam_tier
import import_igdb


STORE = 'https://store.steampowered.com'
API = 'https://api.steampowered.com'
IGDB = 'https://api.igdb.com/v4/games'
UTC = timezone.utc
MIN_REVIEWS = 50
PAGE = 50


class SourceError(Exception):
    """A missing source never counts as evidence of zero reviews or a delisting."""


class RateLimited(SourceError):
    """The source is still throttling requests after bounded retries."""


def url(base, **params):
    return base + '?' + urllib.parse.urlencode(params)


def service_url(method, **params):
    return url(f'{API}/{method}/v1/', input_json=json.dumps(params, separators=(',', ':')))


def fetch(address, *, headers=None, body=None, interval=0.65):
    """Never print response bodies, headers or authentication exceptions."""
    request = urllib.request.Request(address, data=body,
        headers={'User-Agent': 'CheckpointCatalog/1.0 (+https://findmynextgame.app/)'})
    for field, value in (headers or {}).items():
        request.add_unredirected_header(field, value)
    for attempt in range(3):
        delay = 2 ** attempt
        time.sleep(interval)
        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                data = response.read().decode('utf-8')
            return json.loads(data)
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                error = RateLimited('HTTP 429')
                delay *= 15
            else:
                error = SourceError(f'HTTP {exc.code}')
            if exc.code not in (408, 429, 500, 502, 503, 504):
                break
            retry = exc.headers.get('Retry-After', '')
            if retry.isdigit():
                delay = max(delay, int(retry))
            if delay > 60:
                break
        except (ValueError, OSError) as exc:
            error = SourceError(type(exc).__name__)
        if attempt < 2:
            time.sleep(delay)
    raise error


def steam_day(value):
    for pattern in ('%b %d, %Y', '%d %b, %Y', '%B %d, %Y', '%d %b %Y', '%Y-%m-%d'):
        try:
            return datetime.strptime(value.strip(), pattern).date()
        except ValueError:
            pass
    return None


def search_page(offset, kind):
    params = dict(start=offset, count=PAGE, category1=998, infinite=1, l='english', cc='us')
    if kind != 'recent':
        params['filter'] = kind
    if kind in ('recent', 'popularnew'):
        params['sort_by'] = 'Released_DESC'
    # Space out page requests during long scans without slowing individual game checks.
    data = fetch(url(STORE + '/search/results/', **params), interval=2.5)
    if not isinstance(data, dict) or data.get('success') != 1 or data.get('start') != offset:
        raise SourceError('Steam search page mismatch')
    rows = []
    for attrs, block in re.findall(r'<a\b([^>]*)>(.*?)</a>', data['results_html'], re.S):
        item = re.search(r'data-ds-appid="([1-9]\d*)"', attrs)
        title = re.search(r'<span class="title">(.*?)</span>', block, re.S)
        if not item or not title:
            continue
        text = re.search(r'class="search_released\b[^"]*">([^<]*)', block)
        when = steam_day(text.group(1)) if text else None
        # Storefront counts can be language-specific. Use them only for scheduling.
        reviews = re.search(r'([0-9,]+) user reviews', block)
        hint = int(reviews.group(1).replace(',', '')) if reviews else 0
        rows.append((int(item.group(1)), plain_text(title.group(1)), when, hint))
    total = int(data['total_count'])
    if not rows and (offset == 0 or offset < total):
        raise SourceError('No parseable Steam games')
    return rows, total


def steam_reviews(appid):
    # https://partner.steamgames.com/doc/webapi/IUserReviewsService
    endpoint = service_url('IUserReviewsService/GetAppReviews', appid=appid,
                           languages=['all'], review_type=0, purchase_type=1, num_per_page=1)
    summary = fetch(endpoint)['response']['query_summary']
    positive, negative, total = (summary[key] for key in ('total_positive', 'total_negative', 'total_reviews'))
    if any(type(n) != int or n < 0 for n in (positive, negative, total)) or total != positive + negative:
        raise SourceError('Inconsistent review totals')
    return endpoint, dict(positive=positive, negative=negative, reviewCount=total,
                          rating=round(100 * positive / total, 1) if total else None)


@lru_cache(maxsize=1)
def steam_labels(endpoint):
    labels = fetch(endpoint)['response']['tags']
    return {item['tagid']: item['name'].strip() for item in labels if item.get('name')}


def steam_tags(appid, name, sources):
    endpoint = store_items([appid], include_tag_count=24)
    items = fetch(endpoint)['response']['store_items']
    if (len(items) != 1 or items[0].get('success') != 1 or items[0].get('appid') != appid
            or items[0].get('name') != name):
        raise SourceError('Unverified Steam tag identity')
    dictionary = service_url('IStoreService/GetTagList', language='english')
    labels = steam_labels(dictionary)
    sources.extend([endpoint, dictionary])
    return list(dict.fromkeys(labels[k] for k in items[0].get('tagids', []) if labels.get(k)))[:24]


def store_items(appids, **request):
    return service_url('IStoreBrowseService/GetItems', ids=[dict(appid=appid) for appid in appids],
                       context=dict(language='english', country_code='US'), data_request=request)


def monthly_items(appids):
    """Check up to 50 catalog identities at once before asking for review totals."""
    endpoint = store_items(appids, include_release=True)
    rows = fetch(endpoint)['response']['store_items']
    return {item['appid']: item for item in rows if item.get('success') == 1 and item.get('appid') in appids}


def steam_record(appid, today, existing=None, monthly=None):
    store = f'{STORE}/app/{appid}/?l=english&cc=us'
    patch = dict(sourceUrl=store, sources=[store])

    def state(status, reason, days=None):
        due = (today + timedelta(days=days)).isoformat() if days else None
        return dict(patch, status=status, reason=reason, nextCheck=due)

    if monthly is not None and existing:
        # Store a replayable per-game URL without duplicating the whole batch in each entry.
        patch['sources'].append(store_items([appid], include_release=True))
        item = monthly.get(appid)
        if not item:
            return state('pending', 'details-unavailable', 7)
        name = item.get('name')
        if item.get('id') != appid or item.get('appid') != appid or name != existing['name']:
            return state('held', 'identity-mismatch')
        if item.get('type') != 0 or item.get('visible') is not True:
            return state('held', 'product-unconfirmed')
        release = item.get('release', {})
        timestamp = release.get('steam_release_date')
        day = datetime.fromtimestamp(timestamp, UTC).date() if timestamp else None
        coming = release.get('is_coming_soon', False)
    else:
        details = url(STORE + '/api/appdetails', appids=appid, l='english', cc='us')
        patch['sources'].append(details)
        result = fetch(details)[str(appid)]
        if result.get('success') is not True:
            return state('pending', 'details-unavailable', 7)
        info = result['data']
        name = info['name'].strip()
        if not name or info.get('steam_appid') != appid or (existing and name != existing['name']):
            return state('held', 'identity-mismatch')
        genres = [g['description'] for g in info.get('genres', [])]
        if info.get('type') != 'game' or NON_GAME_NAME.search(name) or EXCLUDED.search(name) or SOFTWARE_GENRES.intersection(genres):
            return state('excluded', 'non-game')
        release = info.get('release_date', {})
        day = steam_day(release.get('date', ''))
        coming = release.get('coming_soon')
    patch['name'] = name
    patch['releaseDate'] = day.isoformat() if day else None
    if coming is True or (day and day > today):
        return state('upcoming', 'not-released', min(14, max(1, (day - today).days)) if day else 7)
    if not day or coming is not False:
        return state('pending', 'release-unconfirmed', 7)
    endpoint, counts = steam_reviews(appid)
    patch['sources'].append(endpoint)
    patch['reviewCount'] = counts['reviewCount']
    patch['reviewDefinition'] = 'Steam GetAppReviews, all languages and purchase types, default off-topic filtering.'
    if counts['reviewCount'] < MIN_REVIEWS:
        age = (today - day).days
        return state('pending', 'below-review-minimum', 2 if age <= 7 else 7 if age <= 30 else 30)
    game = dict(id=f'steam-{appid}', steamId=appid, name=name, **counts)
    if existing:
        if any(existing.get(k) != v for k, v in counts.items()):
            patch['game'] = game
            return state('refresh', 'verified-reviews')
        return state('unchanged', 'current-reviews')
    if not steam_tier(dict(game, genres=genres)):
        return state('pending', 'below-publication-threshold', 30)
    platforms = [label for key, label in [('windows', 'Windows'), ('mac', 'macOS'), ('linux', 'Linux')]
                 if info.get('platforms', {}).get(key) is True]
    # Some pages put image-only markup in the long description.
    description = plain_text(info.get('about_the_game')) or plain_text(info.get('short_description'))
    cover = info.get('header_image')
    if not platforms or not description or not cover or not cover.startswith('https://'):
        return state('pending', 'missing-metadata', 7)
    tags = steam_tags(appid, name, patch['sources'])
    if not tags:
        return state('pending', 'missing-tags', 7)
    patch['game'] = dict(game, year=day.year, description=description, genres=genres, tags=tags,
                         categories=list(dict.fromkeys(g['description'] for g in info.get('categories', []))),
                         platforms=platforms, popularity=None, cover=cover,
                         developer=', '.join(info.get('developers', [])) or None,
                         publisher=', '.join(info.get('publishers', [])) or None,
                         metadataSource='Official Steam Store supplement')
    return state('ready', 'verified-release')


def save_queue(path, queue):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(queue, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n',
                   encoding='utf-8')
    tmp.replace(path)


def read_queue(path):
    if not path.exists():
        return dict(version=1, entries={}, cursors={})
    queue = json.loads(path.read_text(encoding='utf-8'))
    if queue.get('version') != 1 or not isinstance(queue.get('entries'), dict) or not isinstance(queue.get('cursors'), dict):
        raise ValueError('Invalid staging queue')
    for key, entry in queue['entries'].items():
        if entry.get('id') != key or not re.fullmatch(r'(?:steam|igdb)-[1-9]\d*', key):
            raise ValueError('Invalid staging identity')
    return queue


class Discovery:
    def __init__(self, args, catalog, now):
        self.args = args
        self.today = now.date()
        self.stamp = now.isoformat(timespec='seconds')
        self.timestamp = int(now.timestamp())
        self.queue = read_queue(args.queue)
        self.entries = self.queue['entries']
        self.cursors = self.queue['cursors']
        self.known = {game['id']: game for game in catalog}
        self.names = {game['name'].casefold() for game in catalog}
        self.igdb = {game.get('externalIds', {}).get('igdb') for game in catalog}
        self.slugs = {game.get('externalIds', {}).get('igdbSlug') for game in catalog}
        if getattr(args, 'reset_backfill', False):
            for key in ('topsellers', 'recent', 'igdb-backfill'):
                self.cursors.pop(key, None)
        self.run = dict(mode=args.mode, status='running', discovered=0, checked=0, errors=[], feeds={})
        self.queue.update(updatedAt=self.stamp, lastRun=self.run)
        for key in list(self.entries):
            entry = self.entries[key]
            if key.startswith("steam-") and entry["status"] == "ready" and not steam_tier(entry.get("game", {})):
                entry.update(status="pending", reason="below-publication-threshold",
                             nextCheck=(self.today + timedelta(days=30)).isoformat())
            if key in self.known:
                if entry.get('feed') == 'monthly' and entry['status'] == 'pending':
                    continue
                if entry['status'] != 'refresh' or all(self.known[key].get(k) == v for k, v in entry['game'].items()):
                    del self.entries[key]

    def add_steam(self, appid, name, day, hint, source):
        key = f'steam-{appid}'
        if key in self.known:
            return
        if key not in self.entries:
            self.run['discovered'] += 1
            upcoming = source == 'comingsoon' or (day is not None and day > self.today)
            store = f'{STORE}/app/{appid}/'
            self.entries[key] = dict(id=key, name=name, status='upcoming' if upcoming else 'pending',
                reason='awaiting-verification', firstSeen=self.stamp, lastChecked=None,
                nextCheck=day.isoformat() if upcoming and day else self.today.isoformat(),
                releaseDate=day.isoformat() if day else None, sourceUrl=store, sources=[store], feed=source,
                backfill=self.args.mode == 'backfill')
        entry = self.entries[key]
        if source in ('recent', 'popularnew', 'comingsoon', 'topsellers') and not entry.get('lastChecked'):
            entry.update(name=name, feed=source, backfill=self.args.mode == 'backfill')
            if day:
                entry['releaseDate'] = day.isoformat()
                if day > self.today:
                    entry.update(status='upcoming', nextCheck=day.isoformat())
        if hint > entry.get('reviewHint', 0):
            entry['reviewHint'] = hint
            if hint >= MIN_REVIEWS and entry.get('reason') == 'below-review-minimum':
                entry['nextCheck'] = self.today.isoformat()
        if source in ('recent', 'popularnew', 'topsellers') and entry['status'] == 'upcoming' and day and day <= self.today:
            entry.update(nextCheck=self.today.isoformat(), status='pending', releaseDate=day.isoformat())

    def listings(self, kind, pages):
        historical = self.args.mode == 'backfill'
        cursor = self.cursors.setdefault(kind, {}) if historical else {}
        if historical and cursor.get('fromDate') != self.args.from_date.isoformat():
            cursor.clear()
            cursor['fromDate'] = self.args.from_date.isoformat()
        if cursor.get('complete'):
            return
        offset = cursor.get('offset', 0)
        self.run['feeds'][kind] = 0
        for _ in range(pages):
            rows, total = search_page(offset, kind)
            for appid, name, day, hint in rows:
                if historical and day and day < self.args.from_date:
                    continue
                self.add_steam(appid, name, day, hint, kind)
            self.run['feeds'][kind] += len(rows)
            offset += PAGE
            cursor['offset'] = offset
            if offset >= total or (historical and kind == 'recent' and rows and
                    all(row[2] and row[2] < self.args.from_date for row in rows)):
                cursor['complete'] = True
                break
            if historical and offset % (10 * PAGE) == 0:
                save_queue(self.args.queue, self.queue)

    def steam_changes(self, key):
        cursor = self.cursors.setdefault('changes', {})
        cursor.setdefault('since', self.timestamp - 2 * 86400)
        cursor.setdefault('started', self.timestamp)
        self.run['feeds']['steamChanges'] = 0
        for _ in range(self.args.pages):
            endpoint = service_url('IStoreService/GetAppList', if_modified_since=cursor['since'],
                                   last_appid=cursor.get('last', 0), include_games=True, max_results=500)
            data = fetch(endpoint, headers={'x-webapi-key': key})['response']
            items = data.get('apps', [])
            for item in items:
                appid = int(item['appid'])
                if appid <= 0:
                    raise SourceError('Invalid Steam AppID')
                self.add_steam(appid, item['name'], None, 0, 'steamChanges')
            self.run['feeds']['steamChanges'] += len(items)
            if not data.get('have_more_results'):
                self.cursors['changes'] = dict(since=cursor['started'] - 3600)
                return
            last = int(data['last_appid'])
            if last <= cursor.get('last', 0):
                raise SourceError('No progress in Steam changes')
            cursor['last'] = last

    def add_igdb(self, record):
        game_id = int(record['id'])
        key = f'igdb-{game_id}'
        if key in self.known or game_id in self.igdb or (record.get('slug') and record['slug'] in self.slugs):
            return
        if record.get('parent_game') or record.get('version_parent') or game_id <= 0:
            return
        if record.get('game_type', {}).get('type', '').lower() not in ('main game', 'remake', 'remaster'):
            return
        normalized = import_igdb.normalize(record)
        if not normalized:
            return
        game = normalized['game']
        day = datetime.fromtimestamp(record['first_release_date'], UTC).date()
        steam = game['externalIds'].get('steam', [])
        for appid in steam:
            if appid > 0:
                self.add_steam(appid, game['name'], None, 0, 'igdb')
        if steam:
            self.entries.pop(key, None)
            return
        source = game['url']
        if not source.startswith('https://www.igdb.com/games/'):
            raise SourceError('Invalid IGDB source')
        if key not in self.entries:
            self.run['discovered'] += 1
        previous = self.entries.get(key, {})
        exact_day = any(r.get('d') == day.day and r.get('date') == record['first_release_date']
                        for r in record.get('release_dates', []))
        state = record.get('game_status', {}).get('status', '').lower()
        if not exact_day:
            status, reason = 'held', 'release-unconfirmed'
        elif day > self.today and state not in ('cancelled', 'canceled'):
            status, reason = 'upcoming', 'not-released'
        elif state not in ('released', 'early access'):
            status, reason = 'held', 'release-unconfirmed'
        elif not game['description'] or not game['cover']:
            status, reason = 'pending', 'missing-metadata'
        elif game['name'].casefold() in self.names:
            status, reason = 'held', 'identity-review'
        else:
            status, reason = 'held', 'console-review'
        self.entries[key] = dict(id=key, name=game['name'], firstSeen=previous.get('firstSeen', self.stamp),
                                 status=status, reason=reason, lastChecked=self.stamp,
                                 nextCheck=day.isoformat() if status == 'upcoming' else None,
                                 releaseDate=day.isoformat() if exact_day else None,
                                 sources=[source], sourceUrl=source, game=game)

    def igdb_releases(self):
        cursor = self.cursors.setdefault('igdb-' + self.args.mode, {})
        history = self.args.mode == 'backfill'
        if history and cursor.get('fromDate') != self.args.from_date.isoformat():
            cursor.clear()
            cursor['fromDate'] = self.args.from_date.isoformat()
        if cursor.get('complete'):
            return
        headers = import_igdb.token_headers()
        start = datetime.combine(self.args.from_date, datetime.min.time(), UTC)
        lower = cursor.setdefault('start', int(start.timestamp()) if history else self.timestamp - 14 * 86400)
        upper = cursor.setdefault('end', self.timestamp + (0 if history else 14 * 86400))
        self.run['feeds']['igdb'] = 0
        for _ in range(self.args.pages):
            last = cursor.get('last', 0)
            fields = import_igdb.FIELDS + ',release_dates.date,release_dates.d,game_status.status'
            query = (f'fields {fields}; where id > {last} & first_release_date >= {lower} '
                     f'& first_release_date <= {upper} & version_parent = null & parent_game = null; '
                     'sort id asc; limit 500;')
            rows = fetch(IGDB, headers=headers, body=query.encode())
            if not isinstance(rows, list):
                raise SourceError('Invalid IGDB page')
            for record in rows:
                self.add_igdb(record)
            self.run['feeds']['igdb'] += len(rows)
            if len(rows) < 500:
                if history:
                    cursor['complete'] = True
                else:
                    cursor.clear()
                return
            cursor['last'] = int(rows[-1]['id'])
            if cursor['last'] <= last:
                raise SourceError('No progress in IGDB results')

    def candidates(self):
        if self.args.appid:
            for appid in dict.fromkeys(self.args.appid):
                self.add_steam(appid, '', None, 0, 'manual')
                yield f'steam-{appid}'
            return
        if self.args.mode == 'monthly':
            games = sorted(k for k, g in self.known.items() if g.get('steamId'))
            start = self.cursors.get('reviews', 0)
            self.monthly_order = [games[(start + i) % len(games)] for i in range(min(len(games), self.args.limit))]
            for index, key in enumerate(self.monthly_order):
                self.cursors['reviews'] = (start + index + 1) % len(games)
                yield key
            return
        due = [e for k, e in self.entries.items() if k.startswith('steam-')
               and e.get('status') in ('upcoming', 'pending')
               and e.get('nextCheck') and e['nextCheck'] <= self.today.isoformat()]

        def priority(entry):
            hint = entry.get('reviewHint', 0)
            return (hint < MIN_REVIEWS, -hint, entry['nextCheck'], entry['firstSeen'], entry['id'])

        # Keep large historical scans and price-change notifications from
        # delaying current releases. Reserve some capacity for deferred checks.
        limit = self.args.limit
        history = self.args.mode == 'backfill'
        ordered = sorted(due, key=priority)
        primary = [e for e in ordered if bool(e.get('backfill')) == history and e.get('feed') != 'steamChanges']
        retries = sorted((e for e in primary if e.get('lastChecked')), key=lambda e: e['nextCheck'])
        changes = [e for e in ordered if e.get('feed') == 'steamChanges'] if not history else []
        combined = retries[:limit // 4] + changes[:limit // 10] + primary + ordered
        yield from list(dict.fromkeys(entry['id'] for entry in combined))[:limit]

    def execute(self):
        errors = self.run['errors']
        jobs = []
        if not self.args.appid and self.args.mode != 'monthly':
            if self.args.mode == 'daily':
                jobs += [('popularnew', lambda: self.listings('popularnew', 1)),
                         ('comingsoon', lambda: self.listings('comingsoon', min(3, self.args.pages)))]
                key = os.environ.get('STEAM_WEB_API_KEY')
                if key:
                    jobs.append(('steamChanges', lambda: self.steam_changes(key)))
            else:
                jobs.append(('topsellers', lambda: self.listings('topsellers', min(4, self.args.pages))))
            jobs.append(('recent', lambda: self.listings('recent', self.args.pages)))
            if os.environ.get('IGDB_CLIENT_ID') or os.environ.get('TWITCH_CLIENT_ID'):
                jobs.append(('igdb', self.igdb_releases))
        failed = False
        history_feeds = ('topsellers', 'recent') if self.args.mode == 'backfill' else ()
        search_paused = False
        for name, job in jobs:
            if search_paused and name in history_feeds:
                continue
            try:
                job()
            except (SourceError, RuntimeError, ValueError, TypeError, AttributeError, KeyError, OSError) as exc:
                errors.append(f'{name}: {exc if isinstance(exc, SourceError) else type(exc).__name__}')
                if name in history_feeds and isinstance(exc, RateLimited):
                    # Both feeds share one endpoint. Keep completed pages and resume
                    # at the first unread offset, but never pass a total outage.
                    search_paused = True
                    if not any(self.run['feeds'].get(feed) for feed in history_feeds):
                        failed = True
                else:
                    failed = True
            save_queue(self.args.queue, self.queue)
        consecutive = 0
        monthly = None
        for index, identity in enumerate(self.candidates()):
            existing = self.known.get(identity)
            entry = self.entries.get(identity, dict(id=identity, name=self.known.get(identity, {}).get('name'),
                                                    firstSeen=self.stamp))
            if existing:
                entry['feed'] = 'monthly'
            self.run['checked'] += 1
            try:
                if self.args.mode == 'monthly' and not self.args.appid and index % PAGE == 0:
                    try:
                        monthly = monthly_items([int(key[6:]) for key in self.monthly_order[index:index + PAGE]])
                    except (SourceError, ValueError, TypeError, AttributeError, KeyError):
                        # The exact-ID appdetails path remains available if the batch API changes.
                        monthly = None
                patch = steam_record(int(identity[6:]), self.today, existing, monthly)
                consecutive = 0
            except (SourceError, ValueError, TypeError, AttributeError, KeyError) as exc:
                consecutive += 1
                errors.append(f'{identity}: {exc if isinstance(exc, SourceError) else type(exc).__name__}')
                patch = dict(status='pending', reason='source-unavailable',
                             nextCheck=(self.today + timedelta(days=1)).isoformat())
            if patch['status'] == 'ready' and patch['name'].casefold() in self.names:
                patch.update(status='held', reason='identity-review')
            if patch['status'] == 'unchanged':
                self.entries.pop(identity, None)
            else:
                entry.pop('game', None)
                entry.update(patch, lastChecked=self.stamp)
                self.entries[identity] = entry
            if self.run['checked'] % 25 == 0:
                save_queue(self.args.queue, self.queue)
            if consecutive >= 3:
                failed = True
                break
        if consecutive and consecutive == self.run['checked']:
            failed = True
        runs = self.queue.setdefault('runs', {})
        runs[self.args.mode] = dict(date=self.today.isoformat(), errors=errors)
        partial = any(r['date'] == self.today.isoformat() and r['errors'] for r in runs.values())
        self.run['status'] = 'failed' if failed else 'partial' if partial else 'ok'
        self.run['counts'] = dict(Counter(e['status'] for e in self.entries.values()))
        save_queue(self.args.queue, self.queue)
        return self.run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--queue', type=Path, default=ROOT / '.cache/releases/queue.json')
    parser.add_argument('--catalog', type=Path, default=ROOT / 'dist/data/games.json.gz')
    parser.add_argument('--mode', choices=['daily', 'backfill', 'monthly'], default='daily')
    parser.add_argument('--from-date', type=date.fromisoformat, default=date(2025, 6, 1),
                        help='Earliest release for resumable backfill (YYYY-MM-DD)')
    parser.add_argument('--reset-backfill', action='store_true',
                        help='Restart the historical listing scan without deleting staged records')
    parser.add_argument('--pages', type=int, default=4, help='Maximum pages per paginated feed per run')
    parser.add_argument('--limit', type=int, default=100, help='Maximum Steam details checks per run')
    parser.add_argument('--appid', type=int, action='append', help='Check only this Steam AppID (repeatable)')
    args = parser.parse_args()
    if args.limit < 1 or args.pages < 1 or any(x < 1 for x in args.appid or []):
        parser.error('Expected positive limits and positive Steam AppIDs')
    if args.appid and len(args.appid) > args.limit:
        parser.error('More explicit AppIDs than --limit')
    if args.reset_backfill and (args.mode != 'backfill' or args.appid):
        parser.error('--reset-backfill requires --mode backfill without explicit AppIDs')
    run = Discovery(args, load_catalog(args.catalog), datetime.now(UTC)).execute()
    print(json.dumps(run, sort_keys=True))
    return 1 if run['status'] == 'failed' else 0


if __name__ == '__main__':
    sys.exit(main())
