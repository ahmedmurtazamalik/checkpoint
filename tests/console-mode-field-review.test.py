import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import console_metadata_quality as quality
import console_fu_un_bakumatsu as bakumatsu
from console_metadata_reviews import apply_console_metadata_reviews
from console_mode_field_review import genre_label_rejection
spec=importlib.util.spec_from_file_location('mode_field_audit',ROOT/'scripts/audit-console-expansion-3.py')
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)


class ReviewedGenreInModeField(unittest.TestCase):
    def fixture(self, directory, raw_mode='[[Role Playing Game]]'):
        game={'id':'wikidata-Q42','name':'Example','year':2000,'description':'Original prose.',
              'genres':['Action'],'tags':['Action'],'platforms':['Nintendo DS'],'externalIds':{'wikidata':'Q42'}}
        raw=('{{Infobox video game|title=Example|released=2000|developer=Studio|publisher=Publisher|genre=Action|platforms=Nintendo DS|modes='+raw_mode+'}}\n'
             "'''Example''' is a game.\n==Gameplay==\nThe game supports multiplayer battles. Players collect keys to rescue captives.")
        data={'wikidataId':'Q42','title':'Example','sourceUrl':'https://en.wikipedia.org/wiki/Example','lastRevisionId':123,
              'revisionWikitext':raw,'revisionWikitextSha256':quality.digest(raw)}
        (Path(directory)/'Q42.json').write_text(json.dumps(data))
        passage=next(p for p in quality.source_passages(data) if p['section']=='Gameplay')
        proof={'field':'modes','modes':['Multiplayer'],'sourceUrl':data['sourceUrl'],'sourceRevision':123,
               'sourceSha256':data['revisionWikitextSha256'],'sourceField':'Gameplay','section':'Gameplay',
               'sectionSha256':quality.digest(passage['text']),'sourceTextSha256':quality.digest(passage['text']),
               'sourceKind':'wikipedia-gameplay','excerpt':'The game supports multiplayer battles.',
               'basis':'A reviewed positive original-game narrative assertion independently establishes multiplayer.',
               'nonModeSourceFieldReview':genre_label_rejection(data,raw_mode),**quality.LICENSE}
        entry={'id':game['id'],'name':game['name'],'year':game['year'],'sourceDescriptionSha256':quality.digest(game['description']),
               'checkedAt':'2026-11-23','reason':'The source field contains a literal genre, not a mode; use its separate explicit positive mode assertion.',
               'fields':{'modes':['Multiplayer']},'expectedFields':{'modes':None},'evidence':[proof]}
        return game,data,{'version':1,'checkedAt':'2026-11-23','entries':[entry]}

    def test_applied_field_rejection_and_positive_mode_independently_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            game,data,manual=self.fixture(directory)
            apply_console_metadata_reviews([game],manual)
            result=quality.assess_game(game,[Path(directory)],metadata_reviews=manual,supplemental_sources={'version':1,'entries':[]},supplemental_manifest={'version':1,'entries':[]})
            self.assertEqual([m['tag']for m in result['modes']],['Multiplayer'])
            with patch.object(audit,'frozen_article',return_value=data):
                self.assertTrue(audit.non_mode_source_field_valid(game,result,result['modes'][0],manual))
                changed=copy.deepcopy(result['modes'][0]);changed['nonModeSourceFieldReview']['fieldSha256']='changed'
                self.assertFalse(audit.non_mode_source_field_valid(game,result,changed,manual))
                self.assertFalse(audit.non_mode_source_field_valid(game,result,result['modes'][0],{'version':1,'entries':[]}))

    def test_unreviewed_or_actual_qualified_negative_mode_cannot_use_genre_exception(self):
        for raw in ['Single-player','Multiplayer (Wii only)','No multiplayer','Unknown','[[Role Playing Game]] (Wii only)']:
            self.assertIsNone(genre_label_rejection({'sourceUrl':'x','lastRevisionId':1,'revisionWikitextSha256':'x'},raw))
        with tempfile.TemporaryDirectory() as directory:
            game,data,manual=self.fixture(directory)
            manual['entries'][0]['evidence'][0]['nonModeSourceFieldReview']['fieldSha256']='changed'
            apply_console_metadata_reviews([game],manual)
            result=quality.assess_game(game,[Path(directory)],metadata_reviews=manual,supplemental_sources={'version':1,'entries':[]},supplemental_manifest={'version':1,'entries':[]})
            self.assertFalse(result['modes'])


class EditionPlayerCountReview(unittest.TestCase):
    def test_bakumatsu_playstation_counts_cannot_be_applied_to_psp(self):
        texts = {
            'ps2': bakumatsu.PS2_PROOF + '\n品番\nSLPM-65813',
            'ps3': bakumatsu.PS3_CARD + '\n' + bakumatsu.PS3_MODE,
            'ps3Store': '本コンテンツ及び解説書は、PlayStation®2版発売当時の内容を再現しております。\n'
                        '・このソフトウェアは、PlayStation®3でお楽しみいただけます。',
            'psp': '配信元\nフロム・ソフトウェア\n元気株式会社より2005年1月20日にPlayStation2で発売された\n'
                   '対応機種\nＰＳＰ\nジャンル\n本格歴史アクション\nプレイヤー人数\n１名\n'
                   '発売日：2009/12/10\nプレイ人数：1人\n',
        }
        artifacts = {role: {'format': 'html', 'role': role} for role in texts}
        with patch.object(bakumatsu, 'archived_text', side_effect=lambda artifact, url, root: texts[artifact['role']]):
            self.assertEqual(bakumatsu.mode_claim(artifacts, ROOT),
                {'PlayStation 2': [1, 2], 'PlayStation 3': [1, 2], 'PSP': [1]})
            self.assertIsNone(bakumatsu.mode_claim({role: artifacts[role] for role in ('ps2', 'ps3', 'psp')}, ROOT))
            texts['psp'] = texts['psp'].replace('１名', '２名')
            self.assertIsNone(bakumatsu.mode_claim(artifacts, ROOT))


if __name__=='__main__':unittest.main()
