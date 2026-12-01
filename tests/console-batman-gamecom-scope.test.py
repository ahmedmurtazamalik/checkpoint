"""The original PlayStation software and Tiger cartridge need separate proof."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import console_batman_gamecom_scope as scope


class BatmanGamecomScopeTests(unittest.TestCase):
    def setUp(self):
        playstation = [''] * 7
        playstation[2] = ('PlayStation’ game console\n'
                          'You have three nights to unlock the puzzle that threatens Gotham City')
        playstation[6] = ('Allows you to view the clues you have collected so far. '
                          'You may analyze, combine, enhance or zoom in on')
        self.playstation = {'pages': playstation}

        gamecom = [''] * 9
        gamecom[3] = ('AT THE MAIN BATMAN & ROBIN SCREEN\n'
                      'ROBIN CARTRIDGE INTO CARTRIDGE SLOT I. TURN ON GAME.COM.')
        gamecom[4] = 'YOU CAN PLAY AS EITHER BATMAN OR ROBIN!'
        gamecom[5] = 'EACH LEVEL OF THE GAME IS BROKEN\nFEATED A CERTAIN NUMBER OF\n' + scope.TIGER_CORE
        gamecom[8] = 'TIGER ELECTRONICS REPAIR CENTER'
        self.gamecom = {'pages': gamecom}

    def test_actual_gameplay_difference_is_required_on_both_hardware_targets(self):
        self.assertTrue(scope.distinct_play(self.playstation, self.gamecom))
        self.assertFalse(scope.distinct_play(self.gamecom, self.playstation))
        self.gamecom['pages'][5] = 'THE CITY OF GOTHAM'
        self.assertFalse(scope.distinct_play(self.playstation, self.gamecom))

    def test_literal_press_title_alias_requires_the_exact_archive_and_playstation_release(self):
        text = '\n'.join([
            scope.SHIP_HEADING, scope.PS_HARDWARE,
            'GLEN COVE, N.Y., August 4, 1998 -- Acclaim Entertainment, Inc.',
        ])
        self.assertTrue(scope.acclaim_alias(scope.TITLE, 'Batman And Robin', scope.SHIP, text))
        self.assertFalse(scope.acclaim_alias(scope.TITLE, 'Batman And Robin', scope.TIGER_MANUAL, text))
        self.assertFalse(scope.acclaim_alias(scope.TITLE, 'Batman And Robin', scope.SHIP, text.replace(
            scope.PS_HARDWARE, 'Planned for the Sony PlayStation')))


if __name__ == '__main__':
    unittest.main()
