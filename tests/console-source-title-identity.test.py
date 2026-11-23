import copy
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import console_metadata_quality as quality
spec = importlib.util.spec_from_file_location('title_identity_audit', Path(__file__).resolve().parents[1] / 'scripts/audit-console-expansion-3.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def fixture(name, page, title, prose, year=1992, extra=''):
    raw = '{{Infobox video game\n' + ('|title=' + title + '\n' if title is not None else '') + '|released=' + str(year) + '\n|platforms=SNES\n}}\n' + prose + '\n==Gameplay==\nThe player jumps over obstacles.\n' + extra
    data = {'wikidataId':'Q42', 'title':page, 'sourceUrl':'https://en.wikipedia.org/wiki/Example', 'lastRevisionId':123,
            'revisionWikitext':raw, 'revisionWikitextSha256':quality.digest(raw)}
    game = {'id':'wikidata-Q42','name':name,'year':year,'externalIds':{'wikidata':'Q42'}}
    boxes = quality.PLATFORMS.infoboxes(raw)
    return game, data, boxes


class SourceTitleIdentityTests(unittest.TestCase):
    def select(self, value):
        game, data, boxes = value
        return quality.select_product_infobox(data, boxes, game)

    def test_explicit_regional_labels_allow_break_template_and_punctuation(self):
        for value in [fixture('Game Alpha', 'Game Beta', 'Game Beta{{break}}Game Alpha',
                              'Game Beta (released in North America as Game Alpha) is a 1992 game.'),
                      fixture('All-Pro Basketball','All-Pro Basketball','All-Pro Basketball<br>Zenbei! Pro Basketball',
                              'All-Pro Basketball, known as Zenbei!! Pro Basketball in Japan, is a basketball game.')]:
            with self.subTest(name=value[0]['name']):
                box, selection = self.select(value)
                self.assertIsNotNone(box)
                self.assertEqual(selection, 'literal-title-presentation:own-opening-regional-labels')

    def test_explicit_parenthetical_gloss_does_not_ignore_release_year(self):
        value = fixture('Game Alpha','Game Alpha','Game Alpha<br><small>Game Translation</small>',
                        'Game Alpha (Game Translation) is a platform game.')
        self.assertIsNotNone(self.select(value)[0])
        value[0]['year'] += 1
        self.assertIsNone(self.select(value)[0])

    def test_first_canonical_component_cannot_discard_undocumented_remaining_label(self):
        value = fixture('Game Alpha','Game Alpha','Game Alpha<br>Literal Translation',
                        'Game Alpha, is a 1992 platform game.')
        self.assertIsNone(self.select(value)[0])
        game,data,boxes=value
        source={'productSelection':'literal-title-presentation:own-opening-first-canonical-component'}
        with patch.object(audit,'frozen_article',return_value=data):
            self.assertTrue(audit.title_presentation_identity_errors(game,source))
            wrong=copy.deepcopy(game);wrong['year']+=1
            self.assertTrue(audit.title_presentation_identity_errors(wrong,source))
        for page,prose in [('Different Page','Game Alpha is a game.'),
                           ('Game Alpha','Game Alpha and Game Beta are games.'),
                           ('Game Alpha','Game Alpha is a remake.'),
                           ('Game Alpha','Game Alpha is a game. Literal Translation is another game.')]:
            self.assertIsNone(self.select(fixture('Game Alpha',page,'Game Alpha<br>Literal Translation',prose))[0])

    def test_shared_prefix_slash_requires_literal_original_regional_relation(self):
        prose='Series: Greatest Hits (known as Series: Best Of for the PAL Wii) is a music rhythm game.'
        value=fixture('Series: Best Of','Series: Greatest Hits','Series: Best Of / Greatest Hits',prose)
        self.assertEqual(self.select(value)[1], 'literal-title-presentation:own-opening-shared-prefix-regional-labels')
        with patch.object(audit,'frozen_article',return_value=value[1]):
            self.assertEqual(audit.title_presentation_identity_errors(value[0],{'productSelection':self.select(value)[1]}),[])
        for changed in [prose.replace('known as','bundled with'),prose.replace('is a music','is an enhanced remake of a music')]:
            self.assertIsNone(self.select(fixture('Series: Best Of','Series: Greatest Hits','Series: Best Of / Greatest Hits',changed))[0])

    def test_identity_only_romanized_label_keeps_gameplay_narrative_unchanged(self):
        value = fixture("Whomp 'Em", "Whomp 'Em", "Whomp 'Em<br>Saiyuki World 2",
                        "Whomp 'Em, also known in Japan as {{nihongo3|literal gloss|Japanese|Saiyuki World 2}}, is a platform game.")
        before = quality.source_passages(value[1])
        self.assertIsNotNone(self.select(value)[0])
        self.assertEqual(before, quality.source_passages(value[1]))
        self.assertNotIn('Saiyuki World 2', before[0]['text'])

    def test_single_own_paragraph_can_establish_later_sentence_alias(self):
        value = fixture('Game Alpha','Game Beta','Game Beta',
                        'Game Beta is a game released in 1992. It was released in Japan as Game Alpha.')
        self.assertEqual(self.select(value)[1], 'literal-title-presentation:own-opening-paragraph-alias')

    def test_remake_scope_or_unestablished_alias_stays_held(self):
        for prose in ['Game Alpha is known as Other Title. Game Beta is an enhanced remake.',
                      'Game Alpha is a 1992 game. Game Beta is another game.']:
            value = fixture('Game Alpha','Game Alpha','Game Alpha<br>Game Beta',prose)
            self.assertIsNone(self.select(value)[0])

    def test_unique_main_untitled_box_requires_explicit_separate_sibling(self):
        extra = '==Other Game==\n{{Infobox video game|title=Other Game|released=1992|platforms=Wii}}'
        value = fixture('Game Alpha','Game Alpha',None,
                        'Game Alpha is a game accompanied by a separate WiiWare title, Other Game.',extra=extra)
        self.assertEqual(self.select(value)[1], 'literal-title-presentation:main-untitled-with-separate-named-sibling')
        value[1]['revisionWikitext'] = value[1]['revisionWikitext'].replace('a separate WiiWare title','a game called')
        self.assertIsNone(self.select(value)[0])

    def test_localization_requires_explicit_unchanged_mechanics(self):
        prose = ('Western Title is a fighting game.\n\nThe game was originally released in Japan in 1992 under the title Japanese Title. '
                 'When the publisher localized it as Western Title, the game mechanics were unaltered.')
        value = fixture('Japanese Title','Western Title','Western Title',prose)
        self.assertEqual(self.select(value)[1], 'literal-title-presentation:explicit-regional-localization-same-mechanics')
        for change in ['the game mechanics were changed','the visuals were unaltered']:
            value = fixture('Japanese Title','Western Title','Western Title',prose.replace('the game mechanics were unaltered',change))
            self.assertIsNone(self.select(value)[0])

    def test_independent_audit_replays_alias_and_year_instead_of_trusting_label(self):
        game, data, boxes = fixture('Game Alpha','Game Beta','Game Beta{{break}}Game Alpha',
                                    'Game Beta (released in North America as Game Alpha) is a 1992 game.')
        _, selection = quality.select_product_infobox(data, boxes, game)
        source = {'productSelection':selection}
        with patch.object(audit,'frozen_article',return_value=data):
            self.assertEqual(audit.title_presentation_identity_errors(game,source), [])
            stale = copy.deepcopy(game);stale['year'] = 1993
            self.assertTrue(audit.title_presentation_identity_errors(stale,source))
        bad = copy.deepcopy(data);bad['revisionWikitext'] = bad['revisionWikitext'].replace('Game Alpha) is','Different Title) is')
        with patch.object(audit,'frozen_article',return_value=bad):
            self.assertTrue(audit.title_presentation_identity_errors(game,source))


if __name__ == '__main__':
    unittest.main()
