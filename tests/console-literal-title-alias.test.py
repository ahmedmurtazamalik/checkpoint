import copy
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import console_metadata_quality as quality
from console_literal_title_alias import opening_japanese_alias, literal_page_title_alias
spec = importlib.util.spec_from_file_location('literal_alias_audit', ROOT / 'scripts/audit-console-expansion-3.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class LiteralOwnOpeningJapaneseAlias(unittest.TestCase):
    def fixture(self, lead=None):
        lead = lead or "{{Use mdy dates}}\n{{Infobox video game|title=Game Alpha|released=1992}}\n{{nihongo|'''''Game Alpha'''''|ゲームアルファ|Gēmu Arufa}} is a 1992 game.\n"
        raw = lead + '\n==Gameplay==\nOther aliases do not establish identity.'
        data = {'title': 'Game Alpha', 'sourceUrl': 'https://en.wikipedia.org/wiki/Game_Alpha',
                'lastRevisionId': 123, 'revisionWikitext': raw,
                'revisionWikitextSha256': quality.digest(raw)}
        game = {'id': 'wikidata-Q42', 'name': 'Game Alpha', 'year': 1992,
                'externalIds': {'wikidata': 'Q42'}}
        alias = opening_japanese_alias(game, data, quality.title_text, quality.supplemental_title_key, quality.digest)
        return game, data, alias

    def test_exact_own_opening_alias_independently_replays(self):
        game, data, alias = self.fixture()
        self.assertEqual(alias['value'], 'ゲームアルファ')
        identity = {'reviewedTitleAlias': alias, 'titleQuote': alias['value']}
        self.assertTrue(quality.approved_wikipedia_title_alias(identity, game, data, {}, alias['value'], 'manual-source-review'))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '.cache/console-expansion/wikipedia/Q42.json'
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(data))
            self.assertTrue(audit.supplemental_regional_alias(identity, game, 'manual-source-review', Path(directory)))
            for field in ['revisionId', 'sourceSha256', 'openingWikitextSha256', 'canonicalParameter', 'value']:
                stale = copy.deepcopy(identity)
                stale['reviewedTitleAlias'][field] = 'changed'
                self.assertFalse(quality.approved_wikipedia_title_alias(stale, game, data, {}, alias['value'], 'manual-source-review'))
                self.assertFalse(audit.supplemental_regional_alias(stale, game, 'manual-source-review', Path(directory)))

    def test_leading_notability_banner_preserves_only_exact_first_prose_title(self):
        for banner, accepted in [('{{Notability|1=Products|date=December 2021}}', True),
                                 ('{{Unknown identity template|Other Game}}', False),
                                 ('Other Game is a game.', False)]:
            lead = banner + '\n{{Infobox video game|title=Game Alpha|released=1992}}\n{{nihongo|Game Alpha|ゲームアルファ}} is a game.'
            game, data, alias = self.fixture(lead)
            self.assertEqual(alias is not None, accepted)
            if accepted:
                identity = {'reviewedTitleAlias':alias,'titleQuote':alias['value']}
                with tempfile.TemporaryDirectory() as directory:
                    path=Path(directory)/'.cache/console-expansion/wikipedia/Q42.json';path.parent.mkdir(parents=True)
                    path.write_text(json.dumps(data))
                    self.assertTrue(audit.supplemental_regional_alias(identity,game,'manual-source-review',Path(directory)))

    def test_later_other_game_gloss_or_nested_alias_cannot_establish_own_title(self):
        for lead in [
            '{{nihongo|Other Game|ゲームアルファ}} is a 1992 game.',
            'Game Alpha is a game. {{nihongo|Game Alpha|ゲームアルファ}} is another title.',
            '{{nihongo|Game Alpha|{{lang|ja|ゲームアルファ}}}} is a game.',
            '{{nihongo|Game Alpha|Game Translation}} is a game.',
            '{{nihongo|Game Alpha|ゲームアルファ}} and Game Beta are games.',
            '{{nihongo|Game Alpha|ゲームアルファ}} was released as a remake.',
        ]:
            with self.subTest(lead=lead):
                alias = self.fixture(lead)[2]
                if 'was released' in lead:
                    # The alias is identity only; it grants no adaptation scope or mechanics.
                    self.assertEqual(alias['role'], 'Japanese title')
                else:
                    self.assertIsNone(alias)

    def test_literal_page_title_requires_unique_exact_canonical_box_opening_and_year(self):
        game,data,_=self.fixture('{{Infobox video game|title=Game Alpha|released=1992}}\nGame Alpha is a 1992 game.')
        data['title']='Game Label'
        def derive(value, selected=game):
            return literal_page_title_alias(selected,value,quality.title_text,quality.supplemental_title_key,
                quality.digest,quality.source_passages(value)[0]['text'])
        alias=derive(data)
        self.assertEqual(alias['value'],'Game Label')
        identity={'reviewedTitleAlias':alias,'titleQuote':'Game Label'}
        self.assertTrue(quality.approved_wikipedia_title_alias(identity,game,data,{},'Game Label','manual-source-review'))
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'.cache/console-expansion/wikipedia/Q42.json';path.parent.mkdir(parents=True)
            path.write_text(json.dumps(data))
            self.assertTrue(audit.supplemental_regional_alias(identity,game,'manual-source-review',Path(directory)))
            changed=copy.deepcopy(identity);changed['reviewedTitleAlias']['openingTextSha256']='changed'
            self.assertFalse(audit.supplemental_regional_alias(changed,game,'manual-source-review',Path(directory)))
        for before,after in [('title=Game Alpha','title=Different Game'),('released=1992','released=1993'),
                             ('Game Alpha is','Game Alpha and Game Beta are'),
                             ('a 1992 game','an enhanced remake'),
                             ('==Gameplay==','{{Infobox video game|title=Other Game|released=1992}}\n==Gameplay==')]:
            changed=copy.deepcopy(data);changed['revisionWikitext']=changed['revisionWikitext'].replace(before,after)
            changed['revisionWikitextSha256']=quality.digest(changed['revisionWikitext'])
            self.assertIsNone(derive(changed))


if __name__ == '__main__':
    unittest.main()
