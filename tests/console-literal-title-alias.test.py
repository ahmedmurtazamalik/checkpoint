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
from console_literal_title_alias import footnote_japanese_alias, opening_japanese_alias, literal_page_title_alias
from console_literal_title_alias import BERSERK_JAPANESE, BERSERK_ROMANIZED, BERSERK_RUBY
from console_literal_title_alias import cookie_cream_ds_alias
spec = importlib.util.spec_from_file_location('literal_alias_audit', ROOT / 'scripts/audit-console-expansion-3.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class LiteralOwnOpeningJapaneseAlias(unittest.TestCase):
    def test_bass_rush_publisher_alias_and_hardware_require_exact_original_card(self):
        import console_bass_rush_sources as bass

        text = (f'{bass.DREAMCAST_TITLE}\nハマる、ビッグファイト！！\nＶＩＳＣＯ\n2000年12月21日発売\n'
                'ジャンル\n釣りシミュレーション\nプレイ人数\n1Ｐ\nメディア\nGD-ROM1枚組\n'
                'JANコード\n4959359-00901-0\n' + bass.DREAMCAST_HARDWARE)
        self.assertTrue(quality.own_review_brand_title(bass.TITLE, bass.DREAMCAST_TITLE, bass.DREAMCAST_URL, text))
        for changed in (text.replace('T-5801M', 'T-5802M'), text.replace('2000年', '2001年'),
                        text.replace('GD-ROM1枚組', 'CD-ROM1枚組')):
            self.assertFalse(quality.own_review_brand_title(bass.TITLE, bass.DREAMCAST_TITLE, bass.DREAMCAST_URL, changed))
        self.assertFalse(quality.own_review_brand_title(bass.TITLE, bass.DREAMCAST_TITLE, bass.DREAMCAST_URL + 'other', text))
        self.assertTrue(audit.supplemental_hardware_statement(
            bass.DREAMCAST_HARDWARE, 'Dreamcast', bass.DREAMCAST_TITLE, bass.DREAMCAST_URL))
        self.assertFalse(audit.supplemental_hardware_statement(
            bass.DREAMCAST_HARDWARE, 'Nintendo 64', bass.DREAMCAST_TITLE, bass.DREAMCAST_URL))
        self.assertTrue(audit.supplemental_hardware_statement(
            bass.N64_HARDWARE, 'Nintendo 64', bass.TITLE, bass.N64_PDF, visually_reviewed_manual=True))
        self.assertFalse(audit.supplemental_hardware_statement(
            bass.N64_HARDWARE, 'Nintendo 64', bass.TITLE, bass.N64_PDF))

    def test_cookie_cream_title_alias_is_bound_to_the_ds_port(self):
        title = 'The Adventures of Cookie & Cream'
        game = {'id': 'wikidata-Q7712517', 'name': title, 'year': 2000, 'platforms': ['PlayStation 2', 'Nintendo DS'],
                'externalIds': {'wikidata': 'Q7712517'}}
        raw = ("'''''The Adventures of Cookie & Cream''''' is a 2000 PlayStation 2 game. "
               "In 2007, it was ported to the [[Nintendo DS]] as '''''Cookie & Cream'''''.\n==Gameplay==\n")
        article = {'title': title, 'sourceUrl': 'https://en.wikipedia.org/wiki/The_Adventures_of_Cookie_%26_Cream',
                   'lastRevisionId': 1, 'revisionWikitext': raw, 'revisionWikitextSha256': quality.digest(raw)}
        alias = cookie_cream_ds_alias(game, article, quality.digest)
        self.assertIsNotNone(alias)
        identity = {'reviewedTitleAlias': alias, 'titleQuote': 'Cookie & Cream', 'platforms': ['Nintendo DS']}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '.cache/console-expansion/wikipedia/Q7712517.json'
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(article))
            self.assertTrue(quality.approved_wikipedia_title_alias(identity, game, article, {}, 'Cookie & Cream', 'manual-source-review'))
            self.assertTrue(audit.supplemental_regional_alias(identity, game, 'manual-source-review', Path(directory)))
            wrong = {**identity, 'platforms': ['PlayStation 2']}
            self.assertFalse(quality.approved_wikipedia_title_alias(wrong, game, article, {}, 'Cookie & Cream', 'manual-source-review'))
            self.assertFalse(audit.supplemental_regional_alias(wrong, game, 'manual-source-review', Path(directory)))
        changed = {**article, 'revisionWikitext': raw.replace('it was ported', 'it was followed')}
        self.assertIsNone(cookie_cream_ds_alias(game, changed, quality.digest))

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

    def test_exact_berserk_opening_preserves_the_japanese_ruby_presentation(self):
        game = {'id': 'wikidata-Q2365251', 'name': BERSERK_ROMANIZED, 'year': 2004,
                'externalIds': {'wikidata': 'Q2365251'}}
        raw = ("{{Infobox video game|title=Berserk Millennium Empire Arc: Chapter of the Holy Demon War"
               "|platforms=[[PlayStation 2]]|released={{vgrelease|JP|7 October 2004}}}}\n"
               "{{nihongo|'''''Berserk Millennium Falcon Arc: Chapter of the Holy Demon War'''''|"
               + BERSERK_JAPANESE + "|Beruseruku Millenium Falcon Hen Seima Senki no Shō}} is an action video game.")
        data = {'title': BERSERK_ROMANIZED, 'sourceUrl': 'https://en.wikipedia.org/wiki/Berserk',
                'lastRevisionId': 123, 'revisionWikitext': raw, 'revisionWikitextSha256': quality.digest(raw)}
        alias = opening_japanese_alias(game, data, quality.title_text, quality.supplemental_title_key, quality.digest)
        self.assertEqual(alias['value'], BERSERK_JAPANESE)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / '.cache/console-expansion/wikipedia/Q2365251.json'
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(data))
            identity = {'reviewedTitleAlias': alias, 'titleQuote': BERSERK_RUBY}
            self.assertTrue(quality.approved_wikipedia_title_alias(identity, game, data, {}, BERSERK_RUBY, 'manual-source-review'))
            self.assertTrue(audit.supplemental_regional_alias(identity, game, 'manual-source-review', root))
            other = BERSERK_RUBY.replace('聖魔戦記の章', '別の章')
            self.assertFalse(quality.approved_wikipedia_title_alias(identity, game, data, {}, other, 'manual-source-review'))
            self.assertFalse(audit.supplemental_regional_alias({**identity, 'titleQuote': other}, game, 'manual-source-review', root))

    def test_leading_article_header_preserves_only_exact_first_prose_title(self):
        for banner, accepted in [('{{Notability|1=Products|date=December 2021}}', True),
                                 ('{{for|the TV season|Game Alpha (TV series)}}', True),
                                 ('{{About|the 1992 game|the television programme|Game Alpha (TV series)}}', True),
                                 ('{{more citations|date=November 2024}}', True),
                                 ('{{More citations needed|date=July 2010}}\n{{One source|date=May 2007}}', True),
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

    def test_japanese_title_ruby_only_preserves_literal_kanji(self):
        lead = "{{nihongo foot|Game Alpha|ゲーム{{ruby|大|だい}}{{ruby|吟|ぎん}}}} is a game."
        game, data, alias = self.fixture(lead)
        self.assertEqual(alias['value'], 'ゲーム大吟')
        identity = {'reviewedTitleAlias': alias, 'titleQuote': 'ゲーム 大吟'}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '.cache/console-expansion/wikipedia/Q42.json'
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(data))
            self.assertTrue(audit.supplemental_regional_alias(identity, game, 'manual-source-review', Path(directory)))
        self.assertIsNone(self.fixture(lead.replace('|だい}}', '|だい|other=別}}'))[2])

    def test_repeated_exact_title_in_regional_intro_keeps_the_own_nihongo_alias(self):
        lead = "{{nihongo|Game Alpha|ゲームアルファ}}, known in Europe as '''''Game Alpha''''', is a 1992 game."
        game, data, alias = self.fixture(lead)
        self.assertEqual(alias['value'], 'ゲームアルファ')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '.cache/console-expansion/wikipedia/Q42.json'
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(data))
            identity = {'reviewedTitleAlias':alias,'titleQuote':alias['value']}
            self.assertTrue(audit.supplemental_regional_alias(identity,game,'manual-source-review',Path(directory)))
        self.assertIsNone(self.fixture(lead.replace("'''''Game Alpha'''''", "'''''Game Beta'''''"))[2])

    def test_konami_jleague_localized_title_requires_exact_own_archive_and_mode_header(self):
        from console_literal_title_alias import (KONAMI_JLEAGUE_LOCALIZED, KONAMI_JLEAGUE_MODE,
                                                KONAMI_JLEAGUE_TITLE, konami_jleague_presentation)
        text = ('KONAMI\nPlayStation2\nJリーグウイニングイレブン2010クラブチャンピオンシップ\nHOME\n'
                'HOME > モード紹介 > Jプレイヤー\n©2010 Konami Digital Entertainment')
        self.assertTrue(konami_jleague_presentation(KONAMI_JLEAGUE_TITLE,KONAMI_JLEAGUE_LOCALIZED,KONAMI_JLEAGUE_MODE,text))
        self.assertFalse(konami_jleague_presentation(KONAMI_JLEAGUE_TITLE,KONAMI_JLEAGUE_LOCALIZED,KONAMI_JLEAGUE_MODE,text.replace('PlayStation2','Xbox 360')))
        self.assertFalse(konami_jleague_presentation(KONAMI_JLEAGUE_TITLE,KONAMI_JLEAGUE_LOCALIZED,KONAMI_JLEAGUE_MODE.replace('mode_j-player','other'),text))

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

    def test_own_title_can_omit_a_literal_presentation_credit(self):
        lead = ("{{Infobox video game|title=Game Alpha Presented by Company Beta|released=1992}}\n"
                "{{nihongo|Game Alpha Presented by Company Beta|ゲームアルファPresented by 会社ベータ}} is a game.")
        game, data, alias = self.fixture(lead)
        self.assertEqual(alias['value'], 'ゲームアルファ')
        identity = {'reviewedTitleAlias': alias, 'titleQuote': alias['value']}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '.cache/console-expansion/wikipedia/Q42.json'
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(data))
            self.assertTrue(audit.supplemental_regional_alias(identity, game, 'manual-source-review', Path(directory)))
        self.assertIsNone(self.fixture(lead.replace('Presented by 会社ベータ', 'Stage 2'))[2])
        self.assertIsNone(self.fixture(lead.replace('title=Game Alpha Presented by Company Beta', 'title=Other Game'))[2])
        self.assertIsNone(self.fixture(lead.replace('Game Alpha Presented by Company Beta', 'Game Alpha 2 Presented by Company Beta'))[2])

    def test_literal_own_name_can_use_an_immediate_japanese_title_footnote(self):
        lead = "{{Infobox video game|title=Game Alpha|released=1992}}\n'''''Game Alpha'''''{{efn| Known in Japan as {{Nihongo|Game Alpha|ゲームアルファ|Gēmu Arufa}}}} is a 1992 game."
        game, data, _ = self.fixture(lead)
        derive = lambda value: footnote_japanese_alias(game, value, quality.title_text, quality.supplemental_title_key, quality.digest)
        alias = derive(data)
        self.assertEqual(alias['value'], 'ゲームアルファ')
        identity = {'reviewedTitleAlias': alias, 'titleQuote': alias['value']}
        self.assertTrue(quality.approved_wikipedia_title_alias(identity, game, data, {}, alias['value'], 'manual-source-review'))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '.cache/console-expansion/wikipedia/Q42.json'
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(data))
            self.assertTrue(audit.supplemental_regional_alias(identity, game, 'manual-source-review', Path(directory)))
        wrong_context = lead.replace("\n'''''", "\nAnother game is named here.\n'''''", 1)
        self.assertIsNone(derive(self.fixture(wrong_context)[1]))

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
