"""Retained Stardust releases and similarly named products stay distinct."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import console_stardust_scope as scope


class StardustScopeTests(unittest.TestCase):
    def setUp(self):
        def card(heading, text):
            return {'headings': [heading], 'title': heading, 'text': text}

        self.cards = {
            'original': card(scope.TITLE, 'July 7, 2007\n' + scope.ORIGINAL_DEVELOPER + '\n' + scope.ORIGINAL_OBJECTIVE),
            'chronology': card('Super Stardust HD Celebrates It’s Two Year Anniversary',
                               'Game Designer, Housemarque\n'
                               'released as the first globally launched PSN game on 28th of June, 2007'),
            'portable': card('Super Stardust Portable Coming Soon',
                             'the programming lead for Housemarque on Super Stardust Portable\n'
                             + '\n'.join([scope.PSP_RELATION, scope.PSP_GEOMETRY, scope.PSP_OBJECTIVE])),
            'psp-launch': card('PlayStation Store Update',
                               'December 4, 2008\nPlayStation Store for PSP\nDownloadable Games\n'
                               '* Super Stardust Portable ($9.99)\nGame Videos (free)'),
            'converted': card(scope.PORTABLE, '\n'.join([scope.CONVERSION, scope.SHARED_OBJECTIVE,
                              'Platform:PS4, PS5Release:22/6/2022Publisher:Sony Interactive EntertainmentGenres:Shooter'])),
            'ultra': card('SUPER STARDUST ULTRA – IP REBOOT AND HD REMAKE',
                          scope.ULTRA_IDENTITY + '\nre-authoring all the in-game assets'),
            'ultra-launch': card('Super Stardust Ultra Launching on PS4 February 10th',
                                 'February 6, 2015\nfrom five newly designed planets'),
            'cloud': card('PlayStation Plus game lineup',
                          'Original PS3 Games (via streaming)\n' + scope.STREAMING + '\n'
                          + scope.STREAMED_GAME + '\nThird Party Partners'),
        }

    def test_native_release_and_streaming_client_are_distinct(self):
        claim = scope.release_claim(self.cards)
        self.assertEqual(claim['originalRelease']['date'], '2007-06-28')
        self.assertEqual(claim['portableRelease']['verifiedNorthAmericanDate'], '2008-12-04')
        self.assertEqual(claim['convertedRelease']['platforms'], ['PlayStation 4', 'PlayStation 5'])
        self.assertEqual(claim['convertedRelease']['date'], '2022-06-22')
        self.assertEqual(claim['separateRemake']['date'], '2015-02-10')
        self.assertEqual(claim['originalCloudAccess']['nativePlatform'], 'PlayStation 3')
        self.assertIn('PC', claim['originalCloudAccess']['streamingClients'])

    def test_current_conversion_cannot_use_the_remake_date_or_a_cloud_label(self):
        original = self.cards['converted']['text']
        for actual, changed in [('22/6/2022', '10/2/2015'), (scope.CONVERSION, scope.STREAMING)]:
            with self.subTest(changed=changed):
                self.cards['converted']['text'] = original.replace(actual, changed)
                self.assertIsNone(scope.release_claim(self.cards))

    def test_portable_requires_its_released_store_slot_and_exact_core(self):
        original = self.cards['psp-launch']['text']
        self.cards['psp-launch']['text'] = original.replace('Downloadable Games', 'Game Videos')
        self.assertIsNone(scope.release_claim(self.cards))
        self.cards['psp-launch']['text'] = original
        original = self.cards['portable']['text']
        self.cards['portable']['text'] = original.replace(scope.PSP_OBJECTIVE, 'An entirely different game')
        self.assertIsNone(scope.release_claim(self.cards))


if __name__ == '__main__':
    unittest.main()
