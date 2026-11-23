"""Own device cards must bind exact products and already released dates."""
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import console_metadata_quality as quality

spec = importlib.util.spec_from_file_location('release_card_audit', ROOT / 'scripts/audit-console-expansion-3.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class ReleasedProductCards(unittest.TestCase):
    def test_original_spanish_release_and_same_console_cartridge_compatibility(self):
        import console_coverage
        text='Lanzado originalmente para Mega Drive. Este producto es compatible con sistemas Mega Drive / Genesis.'
        self.assertTrue(quality.spanish_metadata_hardware_supports(text,'Sega Genesis',console_coverage))
        self.assertTrue(audit.supplemental_hardware_statement(text,'Sega Genesis','Vixen 357'))
        self.assertEqual(console_coverage.classify_platforms(['Genesis'])['status'],'unknown')
        for wrong in ['No '+text,text.replace('Lanzado originalmente','Planeado'),
                      text.replace('Mega Drive / Genesis','Mega Drive / Windows'),
                      text.replace('Mega Drive / Genesis','Mega Drive / Nintendo Switch'),
                      text.replace('Mega Drive.','Windows.'),text.replace('compatible','no compatible')]:
            self.assertFalse(quality.spanish_metadata_hardware_supports(wrong,'Sega Genesis',console_coverage))
            self.assertFalse(audit.supplemental_hardware_statement(wrong,'Sega Genesis','Vixen 357'))

    def test_exact_named_released_code_port_statement(self):
        text = 'Acclaim has repurposed the Headhunter code from the Dreamcast to the PlayStation 2.'
        self.assertEqual(self.accepts(text,'PlayStation 2','Headhunter'),(True,True))
        for wrong in [text.replace('Headhunter','Headhunter 2'),text.replace('has repurposed','will repurpose'),
                      text.replace('has repurposed','has not repurposed'),text.replace('Dreamcast','Windows'),
                      text.replace('PlayStation 2','Unknown Device')]:
            self.assertEqual(self.accepts(wrong,'PlayStation 2','Headhunter'),(False,False))

    def test_named_released_entry_and_own_physical_controller_statement(self):
        text = 'Cooking Mama 3: Shop and Chop is the latest DS entry'
        title = 'Cooking Mama 3: Shop & Chop'
        self.assertEqual(self.accepts(text,'Nintendo DS',title),(True,True))
        for wrong in [text.replace('latest','forthcoming'),text.replace('DS','GBA'),
                      text.replace('Mama 3','Mama 4'),'A reader hoped '+text]:
            self.assertEqual(self.accepts(wrong,'Nintendo DS',title),(False,False))
        import console_coverage
        controls = 'The Wii U GamePad and Wii U Pro Controller have\nthe same button functionality.'
        self.assertTrue(quality.hardware_quote_supports(controls,'Wii U',console_coverage,'Xenoblade Chronicles X'))
        self.assertTrue(audit.supplemental_hardware_statement(controls,'Wii U','Xenoblade Chronicles X'))
        for wrong in ['not '+controls,controls.replace('have','do not have'),controls.replace('Wii U','Wii')]:
            self.assertFalse(quality.own_device_play_statement(wrong,'Wii U'))
            self.assertFalse(audit.supplemental_hardware_statement(wrong,'Wii U','Xenoblade Chronicles X'))

    def test_literal_ligature_and_trademark_aliases_keep_title_words(self):
        for canonical, observed, valid in [('Æon Flux','Aeon Flux',True),('Æon Flux','Aeon Flux 2',False),
                ('Æon Flux','Aeon Flux Remastered',False),('Game','Game™',True),('Game','GameTM',False),
                ('Musashi no Bōken','Musashi no Bouken',False),('Pokémon','Pocket Monsters',False)]:
            self.assertEqual(quality.diacritic_title_alias(canonical,observed),valid)
            self.assertEqual(audit.supplemental_presentation_title_key(canonical)==audit.supplemental_presentation_title_key(observed),valid)

    def test_exact_import_review_prefix_device(self):
        text = '(Vita) Miracle Girls Festival import review'
        self.assertEqual(self.accepts(text, 'PS Vita', 'Miracle Girls Festival'), (True, True))
        for wrong in ['(Vita) Miracle Girls Festival 2 import review', '(PC) Miracle Girls Festival import review',
                      '(Vita) Miracle Girls Festival import preview', 'Related: ' + text,
                      '(Vita) Miracle Girls Festival announced import review']:
            self.assertEqual(self.accepts(wrong, 'PS Vita', 'Miracle Girls Festival'), (False, False))

    def test_exact_dated_japanese_product_headings(self):
        examples = [('Yume Penguin Monogatari', 'NES', 'Yume Penguin Monogatari (夢ペンギン物語) - Famicom (1991)'),
                    ('Space Hunter', 'NES', 'Space Hunter (スペースハンター) - Famicom (1986)'),
                    ('Giftpia', 'GameCube', 'GiFTPiA (ギフトピア) - GameCube (2003)')]
        for title, platform, heading in examples:
            self.assertEqual(self.accepts(heading, platform, title), (True, True))
            for wrong in [heading.replace(' - ', ' unreleased - '), 'Other game' + heading[heading.index(' ('):],
                          heading.rsplit('(',1)[0]+'(2027)', heading.replace('Famicom','Windows').replace('GameCube','Windows'),
                          heading.replace(' - ', ' (Deluxe) - ')]:
                with self.subTest(wrong=wrong):
                    self.assertEqual(self.accepts(wrong, platform, title), (False, False))
        japanese_heading='Musashi no Bouken (ムサシの冒険) - Famicom (1990)'
        self.assertEqual(self.accepts(japanese_heading,'NES','ムサシの冒険'),(True,True))
        self.assertEqual(self.accepts(japanese_heading,'NES','別の冒険'),(False,False))

    def card(self, title='Animal Paradise', device='DS', date='Sep 23, 2008'):
        return '\n'.join([device, 'Game Profile', 'Reviews (1)', 'Screens (12)',
                          'Genre', 'Simulation', 'Developer', 'Worldwide Releases',
                          title, 'Release', date])

    def accepts(self, text, platform='Nintendo DS', title='Animal Paradise'):
        return (quality.own_review_header_supports(text, platform, title),
                audit.supplemental_hardware_statement(text, platform, title))

    def test_exact_elapsed_own_product_cards(self):
        self.assertEqual(self.accepts(self.card()), (True, True))
        title = 'Naruto: Ninja Council 2'
        self.assertEqual(self.accepts(self.card(title, 'GBA', 'Oct 10, 2006'),
                                     'Game Boy Advance', title), (True, True))

    def test_other_product_device_or_unreleased_card_cannot_establish_hardware(self):
        for text in [self.card(title='Other Game'), self.card(device='GBA'),
                     self.card(date='Dec 25, 2027'), self.card(date='TBA'),
                     self.card().replace('Release\nSep 23, 2008', 'Announced\nSep 23, 2008')]:
            with self.subTest(text=text):
                self.assertEqual(self.accepts(text), (False, False))

    def test_navigation_and_multiple_product_cards_are_not_own_cards(self):
        for text in ['Navigation\n' + self.card(), self.card() + '\nRelated Games',
                     self.card() + '\n' + self.card()]:
            with self.subTest(text=text):
                self.assertEqual(self.accepts(text), (False, False))

    def test_short_current_device_labels_only_in_explicit_device_cards(self):
        from console_coverage import classify_platforms
        import console_coverage
        card = 'Platforms\nNS, PS4, PS5, XONE, XBSX'
        for platform in ['Nintendo Switch', 'Xbox Series X|S']:
            self.assertTrue(quality.hardware_quote_supports(card, platform, console_coverage, 'MLB The Show 22'))
            self.assertTrue(audit.supplemental_hardware_statement(card, platform, 'MLB The Show 22'))
            self.assertFalse(quality.hardware_quote_supports('A reader mentioned NS and XBSX.', platform,
                                                           console_coverage, 'MLB The Show 22'))
            self.assertFalse(audit.supplemental_hardware_statement('A reader mentioned NS and XBSX.', platform,
                                                                  'MLB The Show 22'))
        self.assertTrue(classify_platforms(['NS'])['unknownPlatforms'])

    def test_exact_own_review_suffix_identifies_its_device(self):
        for title, platform, heading in [
            ('Saint Seiya: Sanctuary Battle', 'PlayStation 3', 'Saint Seiya: Sanctuary Battle PS3 Review'),
            ('Golf Story', 'Nintendo Switch', 'Golf Story Review (Switch eShop)'),
            ('Example', 'PlayStation 2', 'Example (PS2) Review'),
            ('Spartacus Legends', 'Xbox 360', 'Spartacus Legends Review (Xbox 360)'),
            ('Example', 'Wii', 'Example Review (Wii)'),
            ('Example', 'PS Vita', 'Example PlayStation Vita Review'),
        ]:
            with self.subTest(heading=heading):
                self.assertEqual(self.accepts(heading, platform, title), (True, True))
                self.assertEqual(self.accepts(heading, platform, 'Other Game'), (False, False))
                self.assertEqual(self.accepts('Players discuss ' + heading, platform, title), (False, False))

    def test_german_tested_device_is_a_literal_positive_field(self):
        import console_coverage
        for field in ['Getestet für:PS2', 'Erhältlich für:PS2']:
            self.assertTrue(quality.german_metadata_hardware_supports(field, 'PlayStation 2', console_coverage))
            self.assertTrue(audit.supplemental_hardware_statement(field, 'PlayStation 2', 'Example'))
        for field in ['Nicht getestet für:PS2', 'Erhältlich für:PC', 'Ein Leser sagte Getestet für:PS2']:
            self.assertFalse(quality.german_metadata_hardware_supports(field, 'PlayStation 2', console_coverage))
            self.assertFalse(audit.supplemental_hardware_statement(field, 'PlayStation 2', 'Example'))

    def test_two_adjacent_german_own_card_fields_require_unique_labels_and_known_values(self):
        import console_coverage
        card = 'Getestet für:SNES\nErhältlich für:MD, SNES'
        for platform in ['SNES', 'Sega Genesis']:
            self.assertTrue(quality.german_metadata_hardware_supports(card, platform, console_coverage))
            self.assertTrue(audit.supplemental_hardware_statement(card, platform, 'Example'))
        for invalid in ['Getestet für:SNES\nErhältlich für:PC, SNES',
                        'Getestet für:SNES\nGetestet für:SNES',
                        'Erhältlich für:SNES\nGetestet für:SNES',
                        'A reader said Getestet für:SNES',
                        'Getestet für:SNES\nRelated games']:
            self.assertFalse(quality.german_metadata_hardware_supports(invalid, 'SNES', console_coverage))
            self.assertFalse(audit.supplemental_hardware_statement(invalid, 'SNES', 'Example'))

    def test_genesis_startup_instruction_requires_visually_reviewed_original_manual(self):
        import console_coverage
        quote = 'Set up your Genesis System as described in its\ninstruction manual.'
        for reviewed in [False, True]:
            self.assertEqual(quality.hardware_quote_supports(quote, 'Sega Genesis', console_coverage,
                'TaleSpin', visually_reviewed_manual=reviewed), reviewed)
            self.assertEqual(audit.supplemental_hardware_statement(quote, 'Sega Genesis', 'TaleSpin',
                visually_reviewed_manual=reviewed), reviewed)
        self.assertFalse(quality.hardware_quote_supports(quote, 'Game Gear', console_coverage,
            'TaleSpin', visually_reviewed_manual=True))
        self.assertFalse(audit.supplemental_hardware_statement(quote, 'Game Gear', 'TaleSpin',
            visually_reviewed_manual=True))
        for unrelated in ['Genesis System', 'A reader mentioned Genesis System.',
                          'Set up your Genesis System tomorrow.']:
            self.assertFalse(quality.hardware_quote_supports(unrelated, 'Sega Genesis', console_coverage,
                'TaleSpin', visually_reviewed_manual=True))
            self.assertFalse(audit.supplemental_hardware_statement(unrelated, 'Sega Genesis', 'TaleSpin',
                visually_reviewed_manual=True))

    def test_french_own_release_sentence_binds_exact_title_and_device(self):
        import console_coverage
        text = "L'univers fait un nouveau détour dans la ludothèque Playstation avec Digimon World 2003, un jeu de rôle."
        def accepts(value, title='Digimon World 2003', platform='PlayStation'):
            return (quality.french_own_library_release_supports(value, platform, title, console_coverage),
                    audit.supplemental_hardware_statement(value, platform, title))
        self.assertEqual(accepts(text), (True, True))
        self.assertEqual(accepts(text, title='Digimon World 2'), (False, False))
        self.assertEqual(accepts(text, platform='PlayStation 2'), (False, False))
        for value in [text.replace('avec Digimon World 2003,', 'avec un autre jeu,'),
                      'Le jeu ne sera jamais dans la ludothèque Playstation avec Digimon World 2003.',
                      'Navigation Playstation, Digimon World 2003.',
                      text.replace('dans la ludothèque', 'à côté de')]:
            self.assertEqual(accepts(value), (False, False))

    def test_gba_release_prose_requires_positive_device_relationship(self):
        import console_coverage
        text = 'The sequences are a treat to see on the GBA.'
        self.assertTrue(quality.hardware_quote_supports(text,'Game Boy Advance',console_coverage,'Example'))
        self.assertTrue(audit.supplemental_hardware_statement(text,'Game Boy Advance','Example'))
        self.assertFalse(quality.hardware_quote_supports('Navigation GBA game list','Game Boy Advance',console_coverage,'Example'))
        self.assertFalse(audit.supplemental_hardware_statement('Navigation GBA game list','Game Boy Advance','Example'))
        self.assertFalse(quality.hardware_quote_supports(text,'Game Boy',console_coverage,'Example'))
        self.assertFalse(audit.supplemental_hardware_statement(text,'Game Boy','Example'))

    def test_exact_compact_title_device_headers_keep_other_titles_and_devices_out(self):
        for text, platform, title in [('Formula One 2000 (PSone)', 'PlayStation', 'Formula One 2000'),
                ('Buzz Junior: Jungle Party\nPS2', 'PlayStation 2', 'Buzz! Junior: Jungle Party')]:
            self.assertEqual(self.accepts(text, platform, title), (True, True))
            self.assertEqual(self.accepts(text, platform, 'Other Game'), (False, False))
            self.assertEqual(self.accepts('Navigation\n' + text, platform, title), (False, False))
        self.assertEqual(self.accepts('Formula One 2000 (Unknown device)', 'PlayStation', 'Formula One 2000'), (False, False))

    def test_tested_author_card_and_physical_play_statements_are_literal(self):
        import console_coverage
        for text, platform in [('Testé par\nGriffith sur\n3DS', 'Nintendo 3DS'),
                ("you'll have to turn off the GBA and start all over again, entering your password", 'Game Boy Advance'),
                ('I’ve found it’s a wonderful game to leave in your PSP and play at any time.', 'PSP'),
                ('the PS2 release is best left untouched.', 'PlayStation 2')]:
            self.assertTrue(quality.hardware_quote_supports(text, platform, console_coverage, 'Example'))
            self.assertTrue(audit.supplemental_hardware_statement(text, platform, 'Example'))
            self.assertFalse(quality.hardware_quote_supports(text, 'Game Boy Color', console_coverage, 'Example'))
            self.assertFalse(audit.supplemental_hardware_statement(text, 'Game Boy Color', 'Example'))
        for text in ['A reader said Testé par\nGriffith sur\n3DS', 'Testé par\nGriffith sur\nUnknown Device']:
            self.assertFalse(quality.hardware_quote_supports(text, 'Nintendo 3DS', console_coverage, 'Example'))
            self.assertFalse(audit.supplemental_hardware_statement(text, 'Nintendo 3DS', 'Example'))

    def test_manufacturer_elapsed_date_title_device_card_binds_its_host(self):
        text = '22/08/2014\nTALES OF XILLIA 2 PS3'; title = 'Tales of Xillia 2'
        url = 'https://en.bandainamcoent.eu/tales-of/tales-of-xillia-2'
        self.assertTrue(quality.own_store_header_supports(text, 'PlayStation 3', title, url))
        self.assertTrue(audit.supplemental_hardware_statement(text, 'PlayStation 3', title, url))
        for value, name, host in [(text, 'Tales of Xillia', url),
                (text.replace('2014', '2027'), title, url),
                (text.replace('22/08/2014', 'TBA'), title, url),
                (text, title, 'https://example.com/product')]:
            self.assertFalse(quality.own_store_header_supports(value, 'PlayStation 3', name, host))
            self.assertFalse(audit.supplemental_hardware_statement(value, 'PlayStation 3', name, host))


if __name__ == '__main__':
    unittest.main()
