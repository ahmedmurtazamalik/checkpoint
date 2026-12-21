"""Offline checks for the release staging queue and public-source adapters."""
from datetime import datetime, date, timezone
import importlib.util
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse


scripts = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(scripts))
spec = importlib.util.spec_from_file_location('discovery', scripts / 'discover-releases.py')
discovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(discovery)
NOW = datetime(2026, 12, 16, tzinfo=timezone.utc)


def details(appid=123):
    return dict(steam_appid=appid, name='Orbit', type='game', platforms={'windows': True},
                release_date=dict(coming_soon=False, date='Dec 13, 2026'),
                about_the_game='Explore <b>worlds</b> &amp; moons.',
                genres=[dict(description='Early Access'), dict(description='Indie')], developers=['Fixture'],
                header_image='https://fixture.steamstatic.com/cover.jpg')


def responses(info=None, positive=45, negative=5, total=50):
    return [{'123': {'success': True, 'data': info or details()}},
            {'response': {'query_summary': dict(total_positive=positive, total_negative=negative, total_reviews=total)}},
            {'response': {'store_items': [dict(success=1, appid=123, name='Orbit', tagids=[10, 1, 10])]}},
            {'response': {'tags': [dict(tagid=1, name='Action'), dict(tagid=10, name='Adventure')]}}]


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.args = SimpleNamespace(queue=Path(directory.name) / 'queue.json', mode='daily', pages=1,
                                    from_date=date(2025, 6, 1), limit=1, appid=[])
        patcher = patch.dict(os.environ, {}, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        discovery.steam_labels.cache_clear()

    def test_steam_released_and_verified(self):
        with patch.object(discovery, 'fetch', side_effect=responses()) as get:
            row = discovery.steam_record(123, NOW.date())
        self.assertEqual(row['status'], 'ready')
        self.assertEqual(row['game']['reviewCount'], 50)
        self.assertEqual(row['game']['rating'], 90)
        self.assertEqual(row['game']['tags'], ['Adventure', 'Action'])
        self.assertEqual(row['game']['platforms'], ['Windows'])
        self.assertEqual(row['releaseDate'], '2026-12-13')
        url = get.call_args_list[1].args[0]
        query = json.loads(parse_qs(urlparse(url).query)['input_json'][0])
        self.assertIn('/IUserReviewsService/GetAppReviews/', url)
        self.assertEqual((query['appid'], query['purchase_type'], query['languages']), (123, 1, ['all']))
        self.assertIn(url, row['sources'])

    def test_recheck_after_release_date_or_minimum(self):
        for fields, expected in [
            ({'type': 'dlc'}, 'excluded'), ({'name': 'Orbit Demo'}, 'excluded'), ({'name': 'Orbit: Prologue'}, 'excluded'),
            ({'steam_appid': 999}, 'held'),
            ({'release_date': dict(coming_soon=False, date='Dec 19, 2026')}, 'upcoming'),
            ({'release_date': dict(coming_soon=True, date='Dec 10, 2026')}, 'upcoming'),
            ({'release_date': dict(coming_soon=False, date='Q4 2026')}, 'pending')]:
            with self.subTest(fields=fields), patch.object(discovery, 'fetch', side_effect=responses(details() | fields)) as get:
                row = discovery.steam_record(123, NOW.date())
                self.assertEqual(expected, row['status'])
                self.assertNotIn('game', row)
                self.assertEqual(get.call_count, 1)
        with patch.object(discovery, 'fetch', side_effect=responses(positive=44, total=49)):
            pending = discovery.steam_record(123, NOW.date())
        self.assertEqual(pending['reason'], 'below-review-minimum')
        self.assertEqual(pending['nextCheck'], '2026-12-18')

    def test_unreliable_source_is_not_eligible(self):
        for data in (responses(total=58), responses()[:2] + [{'response': {'store_items': []}}]):
            with patch.object(discovery, 'fetch', side_effect=data), self.assertRaises(discovery.SourceError):
                discovery.steam_record(123, NOW.date())
        with patch.object(discovery, 'fetch', side_effect=responses()[:3] + [{'response': {'tags': []}}]):
            self.assertEqual('missing-tags', discovery.steam_record(123, NOW.date())['reason'])

    def test_image_only_long_description_uses_supplied_short_text(self):
        info = dict(details(), about_the_game='<img src="cover.jpg">', short_description='Sail to the moon.')
        with patch.object(discovery, 'fetch', side_effect=responses(info)):
            self.assertEqual(discovery.steam_record(123, NOW.date())['game']['description'], 'Sail to the moon.')

    def test_listing_parser(self):
        sample = ('<a href="#" data-ds-appid="123"><span class="title">Sun &amp; Sea</span>'
                  '<div class="search_released responsive_secondrow"> Dec 15, 2026 </div>'
                  '<span data-tooltip-html="1,245 user reviews"></span></a>')
        with patch.object(discovery, 'fetch', return_value=dict(results_html=sample, success=1, start=50, total_count=51)):
            rows, total = discovery.search_page(50, 'recent')
            self.assertEqual(rows, [(123, 'Sun & Sea', date(2026, 12, 15), 1245)])
            self.assertEqual(total, 51)
            with self.assertRaises(discovery.SourceError):
                discovery.search_page(0, 'recent')

    def test_daily_priority_resume_and_duplicate_handling(self):
        high = (123, 'Orbit', NOW.date(), 100)
        low = (456, 'Other', NOW.date(), 3)
        future = (789, 'TBA', date(2027, 1, 1), 0)
        pages = [([high], 1), ([future], 1), ([low, high], 2)]
        with patch.object(discovery, 'search_page', side_effect=pages), patch.object(discovery, 'fetch', side_effect=responses()):
            run = discovery.Discovery(self.args, [], NOW).execute()
        self.assertEqual(run['counts'], {'pending': 1, 'upcoming': 1, 'ready': 1})
        job = discovery.Discovery(self.args, [], NOW)
        self.assertEqual(list(job.candidates()), ['steam-456'])
        self.assertEqual(job.entries['steam-123']['game']['name'], 'Orbit')
        game = job.entries['steam-123']['game']
        self.assertNotIn('steam-123', discovery.Discovery(self.args, [game], NOW).entries)
        self.args.appid = [123]
        with patch.object(discovery, 'fetch', side_effect=responses()):
            job = discovery.Discovery(self.args, [{'id': 'wikidata-Q123', 'name': 'Orbit'}], NOW)
            job.execute()
            self.assertEqual(job.entries['steam-123']['reason'], 'identity-review')

    def test_backfill_resume_at_last_page(self):
        self.args.mode = 'backfill'
        first = [(123, 'Orbit', NOW.date(), 100)]
        before = [(321, 'Before', date(2025, 5, 31), 200)]
        with patch.object(discovery, 'search_page', side_effect=[(first, 1), (first, 500), (before, 500)]) as search, \
                patch.object(discovery, 'fetch', side_effect=responses()):
            for _ in range(3):
                job = discovery.Discovery(self.args, [], NOW)
                job.execute()
        self.assertEqual([c.args for c in search.call_args_list], [(0, 'topsellers'), (0, 'recent'), (50, 'recent')])
        self.assertTrue(job.cursors['recent']['complete'])
        self.assertEqual(set(job.entries), {'steam-123'})

    def test_throttled_backfill_keeps_verified_games_and_retries_the_missing_page(self):
        self.args.mode = 'backfill'
        self.args.pages = 2
        html = '<a data-ds-appid="123"><span class="title">Orbit</span></a>'

        def page(start, total):
            return BytesIO(json.dumps(dict(success=1, start=start, total_count=total, results_html=html)).encode())

        limited = HTTPError('https://example.com', 429, 'Too Many Requests', {'Retry-After': '35'}, None)
        replies = [page(0, 1), page(0, 100), limited, limited, limited]
        replies.extend(BytesIO(json.dumps(data).encode()) for data in responses())
        with patch.object(discovery.urllib.request, 'urlopen', side_effect=replies), \
                patch.object(discovery.time, 'sleep') as sleep:
            run = discovery.Discovery(self.args, [], NOW).execute()
        self.assertEqual(run['status'], 'partial')
        self.assertEqual(run['errors'], ['recent: HTTP 429'])
        self.assertEqual(run['counts'], {'ready': 1})
        sleep.assert_any_call(35)
        resumed = discovery.Discovery(self.args, [], NOW)
        self.assertEqual(resumed.cursors['recent']['offset'], 50)
        self.assertFalse(resumed.cursors['recent'].get('complete'))
        with patch.object(discovery.urllib.request, 'urlopen', return_value=page(50, 100)) as get, \
                patch.object(discovery.time, 'sleep'):
            self.assertEqual(resumed.execute()['status'], 'ok')
        self.assertEqual(get.call_count, 1)
        self.assertEqual(parse_qs(urlparse(get.call_args.args[0].full_url).query)['start'], ['50'])
        self.assertTrue(resumed.cursors['recent']['complete'])

    def test_throttled_backfill_without_progress_fails_and_stops_searching(self):
        self.args.mode = 'backfill'
        limited = HTTPError('https://example.com', 429, 'Too Many Requests', {'Retry-After': '120'}, None)
        with patch.object(discovery.urllib.request, 'urlopen', side_effect=limited) as get, \
                patch.object(discovery.time, 'sleep'):
            self.assertEqual(discovery.Discovery(self.args, [], NOW).execute()['status'], 'failed')
        self.assertEqual(get.call_count, 1)

    def test_progress_cannot_mask_invalid_backfill_pages(self):
        self.args.mode = 'backfill'
        self.args.pages = 2
        first = [(123, 'Orbit', NOW.date(), 100)]
        pages = [(first, 1), (first, 100), discovery.SourceError('Steam search page mismatch')]
        with patch.object(discovery, 'search_page', side_effect=pages), patch.object(discovery, 'fetch', side_effect=responses()):
            self.assertEqual(discovery.Discovery(self.args, [], NOW).execute()['status'], 'failed')

    def test_throttled_daily_feed_still_fails_after_progress(self):
        page = ([(123, 'Orbit', NOW.date(), 100)], 1)
        pages = [page, page, discovery.RateLimited('HTTP 429')]
        with patch.object(discovery, 'search_page', side_effect=pages), patch.object(discovery, 'fetch', side_effect=responses()):
            self.assertEqual(discovery.Discovery(self.args, [], NOW).execute()['status'], 'failed')

    def test_monthly_rotation_and_strict_identity(self):
        self.args.mode = 'monthly'
        known = [dict(id=f'steam-{n}', steamId=n, name='Orbit') for n in (123, 456)]
        batch = dict(response=dict(store_items=[dict(id=123, appid=123, name='Orbit', type=0, success=1,
                    visible=True, release=dict(steam_release_date=int(NOW.timestamp())))]))
        with patch.object(discovery, 'fetch', side_effect=[batch, responses()[1]]):
            job = discovery.Discovery(self.args, known, NOW)
            job.execute()
        self.assertEqual(job.entries['steam-123']['status'], 'refresh')
        self.assertEqual(set(job.entries['steam-123']['game']),
                         {'id', 'name', 'steamId', 'positive', 'negative', 'reviewCount', 'rating'})
        self.assertEqual(list(discovery.Discovery(self.args, known, NOW).candidates()), ['steam-456'])
        with patch.object(discovery, 'fetch', side_effect=responses()):
            row = discovery.steam_record(123, NOW.date(), {'name': 'Other'})
            self.assertEqual(row['status'], 'held')
        row = discovery.steam_record(123, NOW.date(), {'name': 'Other'}, {123: batch['response']['store_items'][0]})
        self.assertEqual(row['status'], 'held')

    def test_failure_resumes_without_claiming_success(self):
        with patch.object(discovery, 'search_page', side_effect=discovery.SourceError('HTTP 429')):
            run = discovery.Discovery(self.args, [], NOW).execute()
        self.assertEqual(run['status'], 'failed')
        self.args.appid = [123]
        with patch.object(discovery, 'fetch', side_effect=discovery.SourceError('HTTP 503')):
            job = discovery.Discovery(self.args, [], NOW)
            self.assertEqual(job.execute()['status'], 'failed')
        self.assertNotIn('game', job.entries['steam-123'])
        with patch.object(discovery, 'fetch', side_effect=responses()):
            run = discovery.Discovery(self.args, [], NOW).execute()
        self.assertEqual(run['counts'], {'ready': 1})

    def test_steam_cursor_and_secret_handling(self):
        data = [{'response': {'apps': [dict(appid=123, name='Orbit')], 'have_more_results': True, 'last_appid': 123}},
                {'response': {'apps': [], 'have_more_results': False}}]
        job = discovery.Discovery(self.args, [], NOW)
        with patch.object(discovery, 'fetch', side_effect=data) as get:
            job.steam_changes('private-test-key')
            self.assertEqual(job.cursors['changes']['last'], 123)
            job.steam_changes('private-test-key')
        self.assertNotIn('private-test-key', json.dumps(job.queue))
        self.assertNotIn('private-test-key', get.call_args.args[0])
        query = json.loads(parse_qs(urlparse(get.call_args.args[0]).query)['input_json'][0])
        self.assertEqual(query['last_appid'], 123)
        self.assertLess(query['if_modified_since'], NOW.timestamp())
        self.assertNotIn('last', job.cursors['changes'])

    def test_igdb_query_is_bounded_and_credentials_are_not_staged(self):
        job = discovery.Discovery(self.args, [], NOW)
        with patch.object(discovery.import_igdb, 'token_headers', return_value={'Authorization': 'private-token'}), \
                patch.object(discovery, 'fetch', return_value=[]) as get:
            job.igdb_releases()
        request = get.call_args.kwargs
        self.assertEqual(request['headers']['Authorization'], 'private-token')
        query = request['body'].decode()
        self.assertIn(f'first_release_date >= {int(NOW.timestamp()) - 14 * 86400}', query)
        self.assertIn(f'first_release_date <= {int(NOW.timestamp()) + 14 * 86400}', query)
        self.assertIn('limit 500;', query)
        self.assertNotIn('private-token', json.dumps(job.queue))

    def test_same_day_backfill_preserves_partial_discovery_warning(self):
        self.args.appid = [123, 456]
        self.args.limit = 2
        with patch.object(discovery, 'fetch', side_effect=responses() + [discovery.SourceError('HTTP 503')]):
            self.assertEqual(discovery.Discovery(self.args, [], NOW).execute()['status'], 'partial')
        self.args.appid = []
        self.args.mode = 'backfill'
        with patch.object(discovery, 'search_page', return_value=([(123, 'Orbit', NOW.date(), 100)], 1)):
            job = discovery.Discovery(self.args, [], NOW)
            self.assertEqual(job.execute()['status'], 'partial')
            self.assertEqual(job.queue['runs']['daily']['errors'], ['steam-456: HTTP 503'])

    def test_igdb_never_bypasses_console_review_or_steam_threshold(self):
        game = dict(id=1, slug='orbit', name='Orbit', summary='Fly.', cover={'image_id': 'test'},
                    first_release_date=int(NOW.timestamp()) - 3600,
                    release_dates=[dict(date=int(NOW.timestamp()) - 3600, d=15)],
                    game_type=dict(type='Main Game'), game_status=dict(status='Released'),
                    platforms=[{'name': 'Nintendo Switch'}], genres=[{'name': 'Adventure'}])
        job = discovery.Discovery(self.args, [], NOW)
        job.add_igdb(game)
        self.assertEqual(job.entries['igdb-1']['reason'], 'console-review')
        self.assertIsNone(job.entries['igdb-1']['game']['reviewCount'])
        job.add_igdb(dict(game, external_games=[dict(uid='123', external_game_source={'name': 'Steam'})]))
        self.assertEqual(set(job.entries), {'steam-123'})
        self.assertEqual(job.entries['steam-123']['status'], 'pending')
        job.add_igdb(dict(game, release_dates=[]))
        self.assertEqual(job.entries['igdb-1']['reason'], 'release-unconfirmed')
        upcoming = int(NOW.timestamp()) + 86400
        job.add_igdb(dict(game, first_release_date=upcoming, release_dates=[dict(date=upcoming, d=17)]))
        self.assertEqual(job.entries['igdb-1']['status'], 'upcoming')


if __name__ == '__main__':
    unittest.main()
