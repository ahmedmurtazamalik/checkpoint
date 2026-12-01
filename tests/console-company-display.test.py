import copy
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import console_metadata_quality as quality
from console_company_display import parse_company_display, linked_company_hardware_credits
from console_metadata_reviews import apply_console_metadata_reviews

spec = importlib.util.spec_from_file_location('company_display_audit', Path(__file__).resolve().parents[1] / 'scripts/audit-console-expansion-3.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def fixture(raw, headings, field='publisher', qualified=None):
    retained, joined = parse_company_display(raw, headings, quality.field_values, quality.hardware_field, qualified)
    wiki = '{{Infobox video game|' + field + '=' + raw + '}}'
    data = {'sourceUrl': 'https://en.wikipedia.org/wiki/Example', 'lastRevisionId': 123,
            'revisionWikitext': wiki, 'revisionWikitextSha256': quality.digest(wiki)}
    game = {'id': 'wikidata-Q42', 'name': 'Example', 'year': 1994, 'description': 'Original prose.',
            'externalIds': {'wikidata': 'Q42'}, field: None}
    proof = {'field': field, 'kind': 'reviewed-company-display-parse', 'metadataOnly': True,
             'sourceUrl': data['sourceUrl'], 'sourceRevision': 123, 'sourceSha256': data['revisionWikitextSha256'],
             'section': 'Infobox video game.' + field, 'sectionSha256': quality.digest(raw),
             'fieldSha256': quality.digest(raw), 'excerpt': raw, 'sourceValues': quality.field_values(raw)[0],
             'ignoredHardwareHeadings': headings, 'retainedValues': retained, 'joinedLinkLabels': joined,
             'basis': 'Preserve all companies while distinguishing literal hardware headings and linked company typography.',
             **quality.LICENSE}
    if qualified is not None:
        proof['qualifiedCompanyCredits'] = qualified
    ledger = {'version': 1, 'checkedAt': '2026-11-23', 'entries': [
        {'id': game['id'], 'name': game['name'], 'year': game['year'],
         'sourceDescriptionSha256': quality.digest(game['description']), 'checkedAt': '2026-11-23',
         'fields': {field: ', '.join(retained)}, 'expectedFields': {field: None},
         'reason': proof['basis'], 'evidence': [proof]}]}
    apply_console_metadata_reviews([game], ledger)
    maintained = quality.applied_field_review(game, field, ledger)
    return game, data, ledger, maintained, retained


class CompanyDisplayTests(unittest.TestCase):
    def check_both(self, raw, headings, expected, field='publisher', qualified=None):
        game, data, ledger, maintained, retained = fixture(raw, headings, field, qualified)
        self.assertEqual(retained, expected)
        result = quality.reviewed_company_display_parse(game, data, field, raw, quality.field_values(raw)[0], maintained)
        self.assertEqual(result[0], expected)
        source = {'sourceUrl': data['sourceUrl'], 'sourceRevision': 123,
                  'revisionWikitextSha256': data['revisionWikitextSha256']}
        with patch.object(audit, 'frozen_article', return_value=data):
            self.assertTrue(audit.company_display_parse_valid(game, source, field, {'values': retained}, result[1][0], ledger))
            bad = copy.deepcopy(result[1][0]); bad['retainedValues'] = ['Invented Company']
            self.assertFalse(audit.company_display_parse_valid(game, source, field, {'values': retained}, bad, ledger))
            self.assertFalse(audit.company_display_parse_valid(game, source, field, {'values': retained}, result[1][0], {'version': 1, 'entries': []}))
        stale = copy.deepcopy(data); stale['lastRevisionId'] = 124
        self.assertIsNone(quality.reviewed_company_display_parse(game, stale, field, raw, quality.field_values(raw)[0], maintained))

    def test_turbografx_and_genesis_headings_retain_every_regional_publisher(self):
        self.check_both("'''TurboGrafx-16'''{{vgrelease|JP|[[Naxat Soft]]|NA|[[NEC]]}} '''Genesis/Mega Drive'''{{vgrelease|JP|[[Technosoft]]|NA/PAL|[[Tengen (company)|Tengen]]}}",
                        ['TurboGrafx-16', 'Genesis/Mega Drive'], ['Naxat Soft', 'NEC', 'Technosoft', 'Tengen'])

    def test_jaguar_heading_does_not_remove_linked_companies(self):
        self.check_both("[[Tradewest]]<br />'''Jaguar'''{{vgrelease|[[North America|NA]]/[[Europe|EU]]|[[Williams Entertainment]]|JP|[[:ja:メッセサンオー|Messe Sansao, Inc.]]}}",
                        ['Jaguar'], ['Tradewest', 'Williams Entertainment', 'Messe Sansao, Inc.'])

    def test_linebreak_inside_one_company_link_is_one_label(self):
        self.check_both('{{vgrelease|EU|[[Infogrames|Infogrames<br>United Kingdom]]|NA|[[Ocean Software|Ocean of America]]|JP|Imagineer}}',
                        [], ['Infogrames United Kingdom', 'Ocean of America', 'Imagineer'])

    def test_combined_hardware_heading_and_negative_company_heading(self):
        self.check_both("'''Game Gear'''<br>ITL<br>'''Genesis and 32X'''<br>[[BlueSky Software]]",
                        ['Game Gear', 'Genesis and 32X'], ['ITL', 'BlueSky Software'], 'developer')
        for raw, headings in [("'''Company'''<br>Another", ['Company']),
                              ("[[Company]] '''Jaguar'''{{vgrelease|NA|Other}}", ['Jaguar']),
                              ("'''Jaguar'''{{vgrelease|NA|Other}}", []),
                              ('[[Company|One<br>Two;Three]]', [])]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_company_display(raw, headings, quality.field_values, quality.hardware_field)

    def test_explicit_linked_company_with_hardware_is_opt_in_and_preserves_all_credits(self):
        raw = '{{vgrelease|EU|[[Sega]] (Dreamcast)|EU|[[Sony Computer Entertainment]] (PS2)|NA|[[Acclaim Entertainment]]}}'
        credits = linked_company_hardware_credits(raw)
        self.check_both(raw, [], ['Sega', 'Sony Computer Entertainment', 'Acclaim Entertainment'], qualified=credits)
        self.assertEqual(quality.field_values(raw)[0], ['Sony Computer Entertainment (PS2)', 'Acclaim Entertainment'])
        with self.assertRaises(ValueError):
            parse_company_display(raw, [], quality.field_values, quality.hardware_field)

    def test_literal_multiple_hardware_labels_preserve_both_developers(self):
        raw = ('{{Unbulleted list|[[Toys for Bob]] (PlayStation 2, GameCube, Xbox)'
               '|[[Vicarious Visions]] (Game Boy Advance)}}')
        credits = linked_company_hardware_credits(raw)
        self.assertEqual([credit['platforms'] for credit in credits],
                         [['PlayStation 2', 'GameCube', 'Xbox'], ['Game Boy Advance']])
        self.check_both(raw, [], ['Toys for Bob', 'Vicarious Visions'], 'developer', qualified=credits)
        for mixed in ('PlayStation 2, PC', 'PlayStation 2, Xbox, Xbox', 'GameCube,'):
            with self.subTest(mixed=mixed), self.assertRaises(ValueError):
                linked_company_hardware_credits(raw.replace('PlayStation 2, GameCube, Xbox', mixed))

    def test_literal_small_hardware_qualifier_is_recognized_in_the_existing_credit_guard(self):
        raw = '{{ubl|[[Acclaim Studios Salt Lake City]]|[[Crawfish Interactive]] {{small|(GBC)}}}}'
        credits = linked_company_hardware_credits(raw)
        self.assertEqual([credit['platforms'] for credit in credits], [['Game Boy Color']])
        self.check_both(raw, [], ['Acclaim Studios Salt Lake City', 'Crawfish Interactive'], 'developer', qualified=credits)
        self.assertEqual(linked_company_hardware_credits(raw.replace('small', 'efn')), [])

    def test_small_html_hardware_scope_follows_the_linked_developer(self):
        raw = ('[[Avalanche Software]]<br /><small>(GC, PS2, Xbox)</small><br />'
               '[[Altron]] <small>(Nintendo DS)</small><br />[[WayForward|WayForward Technologies]] <small>(Game Boy Advance) </small>')
        credits = linked_company_hardware_credits(raw)
        self.assertEqual([credit['platforms'] for credit in credits],
                         [['GameCube', 'PlayStation 2', 'Xbox'], ['Nintendo DS'], ['Game Boy Advance']])
        self.check_both(raw, [], ['Avalanche Software', 'Altron', 'WayForward Technologies'], 'developer', qualified=credits)
        self.assertEqual(len(linked_company_hardware_credits(raw.replace('</small>', '</i>', 1))), 2)

    def test_plainlist_nds_and_ps2_credits_bind_their_hardware(self):
        raw = '{{Plainlist|\n* [[Firebrand Games]] (NDS)\n* [[Eutechnyx]] (PS2)\n}}'
        credits = linked_company_hardware_credits(raw)
        self.assertEqual([credit['platforms'] for credit in credits], [['Nintendo DS'], ['PlayStation 2']])
        self.check_both(raw, [], ['Firebrand Games', 'Eutechnyx'], 'developer', qualified=credits)

    def test_qualified_credit_rejects_rehashed_wrong_company_platform_and_offsets(self):
        raw = '{{vgrelease|EU|[[Sega]] (Dreamcast)|EU|[[Sony Computer Entertainment]] (PS2)|NA|[[Acclaim Entertainment]]}}'
        credits = linked_company_hardware_credits(raw)
        for key, value in [('label', 'Invented Company'), ('target', 'Sony'),
                           ('hardwareLabel', 'PS2'), ('platforms', ['PlayStation 2']),
                           ('rawStart', credits[0]['rawStart'] + 1)]:
            with self.subTest(key=key):
                game, data, ledger, _, retained = fixture(raw, [], qualified=credits)
                ledger['entries'][0]['evidence'][0]['qualifiedCompanyCredits'][0][key] = value
                game['publisher'] = None
                game.pop('consoleMetadataReview', None)
                apply_console_metadata_reviews([game], ledger)
                maintained = quality.applied_field_review(game, 'publisher', ledger)
                self.assertIsNone(quality.reviewed_company_display_parse(game, data, 'publisher', raw,
                    quality.field_values(raw)[0], maintained))
                source = {'sourceUrl': data['sourceUrl'], 'sourceRevision': 123,
                          'revisionWikitextSha256': data['revisionWikitextSha256']}
                with patch.object(audit, 'frozen_article', return_value=data):
                    self.assertFalse(audit.company_display_parse_valid(game, source, 'publisher',
                        {'values': retained}, maintained['evidence'][0], ledger))
                credits = linked_company_hardware_credits(raw)

    def test_plain_hardware_unknown_qualifier_and_disguised_hardware_never_infer_company(self):
        positive = '{{vgrelease|EU|[[Sega]] (Dreamcast)}}'
        for raw, label, target, qualifier in [
                ('Dreamcast', 'Sega', 'Sega', 'Dreamcast'),
                ('[[Dreamcast]] (Dreamcast)', 'Dreamcast', 'Dreamcast', 'Dreamcast'),
                ('[[Dreamcast|Sega]] (Dreamcast)', 'Sega', 'Dreamcast', 'Dreamcast'),
                ('[[Sega]] (unreleased Dreamcast)', 'Sega', 'Sega', 'unreleased Dreamcast'),
                ('[[Sega]] (Windows)', 'Sega', 'Sega', 'Windows')]:
            with self.subTest(raw=raw):
                forged = [{'raw': raw, 'rawStart': 0, 'rawEnd': len(raw), 'target': target,
                           'label': label, 'hardwareLabel': qualifier, 'platforms': ['Dreamcast']}]
                with self.assertRaises(ValueError):
                    parse_company_display(raw, [], quality.field_values, quality.hardware_field, forged)
                game, data, ledger, _, _ = fixture(positive, [], qualified=linked_company_hardware_credits(positive))
                data['revisionWikitext'] = '{{Infobox video game|publisher=' + raw + '}}'
                data['revisionWikitextSha256'] = quality.digest(data['revisionWikitext'])
                proof = ledger['entries'][0]['evidence'][0]
                proof.update(sourceSha256=data['revisionWikitextSha256'], excerpt=raw,
                    sectionSha256=quality.digest(raw), fieldSha256=quality.digest(raw),
                    sourceValues=quality.field_values(raw)[0], qualifiedCompanyCredits=forged)
                game['publisher'] = None
                game.pop('consoleMetadataReview', None)
                apply_console_metadata_reviews([game], ledger)
                maintained = quality.applied_field_review(game, 'publisher', ledger)
                source = {'sourceUrl': data['sourceUrl'], 'sourceRevision': 123,
                          'revisionWikitextSha256': data['revisionWikitextSha256']}
                with patch.object(audit, 'frozen_article', return_value=data):
                    self.assertFalse(audit.company_display_parse_valid(game, source, 'publisher',
                        {'values': ['Sega']}, maintained['evidence'][0], ledger))


if __name__ == '__main__':
    unittest.main()
