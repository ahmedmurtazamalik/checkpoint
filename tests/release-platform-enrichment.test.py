"""Actual source scope and release status, rather than Wikidata unions, control platforms."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
SPEC = importlib.util.spec_from_file_location('release_platforms', ROOT / 'scripts/enrich-release-platforms.py')
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)


def fixture(platforms='[[Microsoft Windows]]<br>[[Nintendo Switch]]', released='{{vgrelease|WW|2018-06-01}}', extra=''):
    text = '{{Infobox video game\n| title = Exact Game\n| platforms = ' + platforms + '\n| released = ' + released + '\n}}\n' + extra
    return {'wikidataId': 'Q123', 'pageId': 123, 'lastRevisionId': 456, 'title': 'Exact Game',
            'sourceUrl': 'https://en.wikipedia.org/wiki/Exact_Game', 'revisionWikitext': text,
            'revisionWikitextSha256': release.digest(text)}


def game():
    return {'id': 'steam-123', 'steamId': 123, 'name': 'Exact Game', 'year': 2018, 'description': 'Frozen source prose.',
            'platforms': ['Windows', 'macOS', 'Linux', 'ARM architecture', 'PlayStation 3'], 'externalIds': {'wikidata': 'Q123'}}


class SourcePlatformAudit(unittest.TestCase):
    def test_explicit_dsi_hardware_never_normalizes_to_an_original_ds_release(self):
        platforms, auxiliary, error = release.platform_field('[[Nintendo DS]], [[Nintendo DSi]], [[DSiWare]]')
        self.assertEqual(platforms, ['Nintendo DS', 'Nintendo DSi'])
        self.assertEqual(auxiliary, ['DSiWare'])
        self.assertIsNone(error)
        self.assertEqual(release.platform_field('[[Nintendo DSi]]')[0], ['Nintendo DSi'])

    def test_adds_source_platforms_preserving_desktop_and_unretracted_hardware(self):
        source = game()
        original = copy.deepcopy(source)
        entry, status = release.review(source, fixture(), 'Q123')
        self.assertEqual(status, 'changed')
        self.assertEqual(entry['platforms'], ['Windows', 'macOS', 'Linux', 'PlayStation 3', 'Nintendo Switch'])
        self.assertEqual(entry['excludedNonHardwareClaims'], ['ARM architecture'])
        self.assertEqual(entry['retainedOutsideInfobox'], ['PlayStation 3'])
        self.assertEqual(entry['expectedPlatforms'], original['platforms'])
        self.assertEqual(entry['sourceDescriptionSha256'], release.digest(original['description']))
        self.assertEqual(source, original, 'Research cannot mutate source records/prose')

    def test_missing_infobox_rereleases_are_retained_and_queued(self):
        source = game()
        source.update(id='wikidata-Q123', steamId=None, year=1994, platforms=['SNES', 'Wii', 'Wii U', 'New Nintendo 3DS'])
        details = {}
        entry, status = release.review(source, fixture('[[Super Nintendo Entertainment System]]', '1994'), 'Q123', details)
        self.assertIsNone(entry)
        self.assertEqual(status, 'confirmed-no-change')
        self.assertEqual(details['retainedOutsideInfobox'], ['Wii', 'Wii U', 'New Nintendo 3DS'])

    def test_unverified_legacy_alias_cannot_appear_as_new_source_supported_hardware(self):
        source = game()
        source['platforms'] = ['Windows', 'Commodore Amiga', 'Sega Genesis/Mega Drive']
        entry, status = release.review(source, fixture('[[Windows]]<br>[[PlayStation 4]]'), 'Q123')
        self.assertEqual(status, 'changed')
        self.assertEqual(entry['platforms'], ['Windows', 'Commodore Amiga', 'Sega Genesis/Mega Drive', 'PlayStation 4'])
        supported = {platform for item in entry['sources'] for platform in item['platforms']}
        self.assertLessEqual(set(entry['platforms']) - set(source['platforms']), supported)

    def test_identity_and_revision_hash_fail_closed(self):
        for mutate in [lambda wiki: wiki.update(wikidataId='Q999'), lambda wiki: wiki.update(pageId=None),
                       lambda wiki: wiki.update(revisionWikitextSha256='wrong')]:
            wiki = fixture()
            mutate(wiki)
            entry, status = release.review(game(), wiki, 'Q123')
            self.assertIsNone(entry)
            self.assertIn(status, {'source-identity-unverified', 'revision-hash-mismatch'})

    def test_peripherals_and_distribution_services_never_establish_hardware(self):
        platforms, auxiliary, error = release.platform_field('[[PlayStation VR]]<br>[[Virtual Console]]')
        self.assertEqual(platforms, [])
        self.assertEqual(set(auxiliary), {'PlayStation VR', 'Virtual Console'})
        self.assertIsNone(error)
        entry, status = release.review(game(), fixture('[[PlayStation VR]]'), 'Q123')
        self.assertIsNone(entry)
        self.assertEqual(status, 'no-concrete-hardware')

    def test_future_cancelled_unknown_and_mixed_product_scopes_need_review(self):
        cases = [
            (fixture(released='{{vgrelease|WW|2027-01-01}}'), 'future-release-date'),
            (fixture(released='{{vgrelease|WW|2026-12-25}}'), 'future-release-date'),
            (fixture(released='25 December 2026'), 'future-release-date'),
            (fixture(released='December 2026'), 'future-release-date'),
            (fixture(released='2018; Nintendo Switch 2: 2026'), 'current-year-release-date-insufficiently-specific'),
            (fixture(released='TBA'), 'unresolved-or-unreleased-date'),
            (fixture('[[Nintendo Switch]] (cancelled)'), 'version-or-release-status-in-platform-field'),
            (fixture('[[MysteryBox 9000]]'), 'unknown-platform-token'),
            (fixture(extra='{{Infobox video game|title=Exact Game HD|platforms=[[PlayStation 5]]|released=2024}}'), 'multiple-product-infoboxes'),
            (fixture('[[Nintendo Switch]] (remastered version)'), 'mixed-version-infobox'),
        ]
        for wiki, expected in cases:
            with self.subTest(expected=expected):
                entry, status = release.review(game(), wiki, 'Q123')
                self.assertIsNone(entry)
                self.assertTrue(status.startswith(expected), status)

    def test_platform_not_inferred_from_game_title_or_back_compatibility(self):
        source = game()
        source['name'] = 'Switch 2 Xbox Series PlayStation 5 Adventures'
        wiki = fixture('[[PlayStation 4]]')
        text = wiki['revisionWikitext'].replace('title = Exact Game', 'title = ' + source['name'])
        wiki.update(revisionWikitext=text, revisionWikitextSha256=release.digest(text))
        entry, status = release.review(source, wiki, 'Q123')
        self.assertEqual(status, 'changed')
        self.assertEqual(entry['platforms'], ['Windows', 'macOS', 'Linux', 'PlayStation 3', 'PlayStation 4'])

    def test_nested_templates_and_link_aliases_preserve_infobox_scope(self):
        wiki = fixture('{{ubl|[[Microsoft Windows|Windows]]|[[PlayStation 4|PS4]]|[[Xbox Series X and Series S|Xbox Series X/S]]}}',
                       "{{ubl|'''Windows, PS4'''|{{vgrelease|WW|June 1, 2018}}|'''Xbox Series X/S'''|{{vgrelease|WW|2024-07-01}}}}")
        entry, status = release.review(game(), wiki, 'Q123')
        self.assertEqual(status, 'changed')
        self.assertEqual(entry['platforms'], ['Windows', 'macOS', 'Linux', 'PlayStation 3', 'PlayStation 4', 'Xbox Series X|S'])

    def test_cancelled_discussion_inside_citation_does_not_change_release_status(self):
        wiki = fixture('[[Nintendo Switch]]<ref>Earlier PlayStation 3 version was cancelled.</ref>')
        entry, status = release.review(game(), wiki, 'Q123')
        self.assertEqual(status, 'changed')
        self.assertEqual(entry['platforms'], ['Windows', 'macOS', 'Linux', 'PlayStation 3', 'Nintendo Switch'])

    def test_self_closing_references_cannot_swallow_platform_and_release_fields(self):
        wiki = fixture(extra='Narrative with <ref>paired reference.</ref>')
        text = wiki['revisionWikitext'].replace('| platforms =', '| director = Example<ref name="credits" />\n| platforms =')
        wiki.update(revisionWikitext=text, revisionWikitextSha256=release.digest(text))
        entry, status = release.review(game(), wiki, 'Q123')
        self.assertEqual(status, 'changed')
        self.assertEqual(entry['platforms'], ['Windows', 'macOS', 'Linux', 'PlayStation 3', 'Nintendo Switch'])

    def test_separate_newer_same_name_game_is_not_treated_as_port(self):
        entry, status = release.review(game(), fixture(released='2020'), 'Q123')
        self.assertIsNone(entry)
        self.assertEqual(status, 'article-release-after-record-year')

    def test_base_article_never_assigns_platforms_to_different_edition(self):
        for name in ['Exact Game+', 'Exact Game DX', 'Exact Game HD', 'Exact Game GOTY Edition']:
            source = game()
            source['name'] = name
            entry, status = release.review(source, fixture(), 'Q123')
            self.assertIsNone(entry)
            self.assertIn(status, {'steam-product-title-needs-review', 'edition-specific-record-needs-product-review'})

    def test_later_hardware_requires_its_own_explicit_release_scope(self):
        source = game()
        wiki = fixture('[[Microsoft Windows]]<br>[[Nintendo Switch 2]]', 'June 1, 2018')
        entry, status = release.review(source, wiki, 'Q123')
        self.assertIsNone(entry)
        self.assertEqual(status, 'later-hardware-without-explicit-release-date:Nintendo Switch 2')
        wiki = fixture('[[Microsoft Windows]]<br>[[Nintendo Switch 2]]', "'''Windows''' June 1, 2018; '''Nintendo Switch 2''' July 3, 2026")
        entry, status = release.review(source, wiki, 'Q123')
        self.assertEqual(status, 'changed')
        self.assertIn('Nintendo Switch 2', entry['platforms'])

    def test_episode_specific_platforms_do_not_expand_base_license(self):
        wiki = fixture('[[Windows]]<br>[[Nintendo Switch 2]]', '{{Collapsible list|title=Chapter 1|Windows|2021}}{{Collapsible list|title=Chapter 4|Switch 2|2026}}')
        entry, status = release.review(game(), wiki, 'Q123')
        self.assertIsNone(entry)
        self.assertEqual(status, 'episodic-release-platform-scope-needs-review')

    def test_switch_two_release_date_does_not_establish_original_switch_port(self):
        source = game()
        source['year'] = 2010
        wiki = fixture('[[Windows]]<br>[[Nintendo Switch]]<br>[[Nintendo Switch 2]]', "'''Windows''' May 1, 2010; '''Switch 2''' July 3, 2026")
        entry, status = release.review(source, wiki, 'Q123')
        self.assertIsNone(entry)
        self.assertEqual(status, 'later-hardware-without-explicit-release-date:Nintendo Switch')

    def test_generic_pc_and_classic_mac_do_not_imply_current_desktop_os(self):
        platforms, _, error = release.platform_field('PC<br>Mac<br>[[Microsoft Windows|PC]]<br>[[Mac OS|Mac]]')
        self.assertIsNone(error)
        self.assertEqual(set(platforms), {'PC', 'Mac', 'Windows', 'Classic Mac OS'})
        self.assertEqual(release.platform_field('[[macOS]]')[0], ['macOS'])
        self.assertEqual(release.platform_field('[[Mac OS]]')[0], ['Classic Mac OS'])
        self.assertEqual(release.platform_field('[[Classic Mac OS|MacOS]]')[0], ['Classic Mac OS'])
        self.assertEqual(release.platform_field('[[macOS|Mac OS]]')[0], ['macOS'])
        self.assertEqual(release.platform_field('[[Mac OS X|Mac OS]]')[0], ['macOS'])
        self.assertEqual(release.platform_field('[[PlayStation VR2|PlayStation 5]]')[0], [])

    def test_unicode_product_names_remain_distinct(self):
        source = game()
        source['name'] = '天空'
        wiki = fixture('[[PlayStation 4]]')
        text = wiki['revisionWikitext'].replace('title = Exact Game', 'title = 海底')
        wiki.update(revisionWikitext=text, revisionWikitextSha256=release.digest(text))
        entry, status = release.review(source, wiki, 'Q123')
        self.assertIsNone(entry)
        self.assertEqual(status, 'steam-product-title-needs-review')
        self.assertNotEqual(release.title_identity_key('天空'), release.title_identity_key('海底'))

    def test_undated_later_port_cannot_borrow_another_platforms_date(self):
        for date in ["'''Windows''' June 1, 2018; '''Nintendo Switch 2'''", "'''Windows''' June 1, 2018; '''Nintendo Switch 2'''{{efn|The original appeared in 2018}}", "'''Windows''' June 1, 2018; '''Nintendo Switch 2''' date to be announced", "'''Windows''' June 1, 2018; '''Nintendo Switch 2''' November 2026"]:
            entry, status = release.review(game(), fixture('[[Windows]]<br>[[Nintendo Switch 2]]', date), 'Q123')
            self.assertIsNone(entry)
            self.assertIn(status, {'later-hardware-without-explicit-release-date:Nintendo Switch 2', 'unresolved-or-unreleased-date', 'current-month-release-date-insufficiently-specific'})

    def test_enhanced_edition_qualifiers_in_source_fields_require_review(self):
        for edition in ['Definitive Edition', 'Ultimate Edition', 'Final Cut', 'Touch', 'Legacy of Thieves Collection']:
            entry, status = release.review(game(), fixture('[[Windows]]<br>[[Nintendo Switch 2]]{{efn|' + edition + '}}'), 'Q123')
            self.assertIsNone(entry)
            self.assertEqual(status, 'mixed-version-infobox')

    def test_fresh_clone_cannot_erase_frozen_reviews_when_source_cache_is_absent(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'frozen.json'
            frozen = {'version': 1, 'entries': [{'id': 'steam-123', 'wikidata': 'Q9999999999999999999'}]}
            text = json.dumps(frozen)
            path.write_text(text)
            with self.assertRaisesRegex(ValueError, 'Refusing to replace published platform evidence'):
                release.build_overlay([game()], path)
            self.assertEqual(path.read_text(), text)

    def test_frozen_overlay_has_unique_identities_fact_provenance_and_no_article_prose(self):
        path = ROOT / 'scripts/release-platform-enrichment.json'
        if not path.exists():
            self.skipTest('Frozen overlay is generated after acquisition')
        overlay = json.loads(path.read_text())
        entries = overlay['entries']
        self.assertEqual(len(entries), len({entry['id'] for entry in entries}))
        self.assertEqual(overlay['version'], 1)
        for entry in entries:
            self.assertEqual(entry['mode'], 'replace')
            self.assertNotIn('description', entry)
            self.assertEqual(len(entry['sourceDescriptionSha256']), 64)
            self.assertTrue(entry['platforms'])
            supported = {platform for source in entry['sources'] for platform in source.get('platforms', [])}
            self.assertLessEqual(set(entry['platforms']) - set(entry['expectedPlatforms']), supported,
                                 'Every newly displayed platform, including a renamed alias, requires actual source coverage')
            for source in entry['sources']:
                self.assertTrue(source['url'].startswith('https://en.wikipedia.org/wiki/'))
                self.assertEqual(len(source['sha256']), 64)
                self.assertIsInstance(source['revision'], int)


if __name__ == '__main__':
    unittest.main()
