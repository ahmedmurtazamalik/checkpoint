"""Cross-source identity and evidence invariants, using synthetic fixtures only."""
from pathlib import Path
import copy
import gzip
import json
import tempfile
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build_catalog import merge_multiplatform, load_catalog
from import_igdb import normalize


def steam():
    return {'id':'steam-123','steamId':123,'name':'Fixture Game','year':2020,
            'description':'Original store description','tags':['Metroidvania'],
            'genres':['Action'],'platforms':['Windows'],'positive':900,'negative':100,
            'reviewCount':1000,'rating':90,'popularity':.7,'franchise':'Original Series'}


def external(steam_ids=None):
    return {'game':{'id':'wikidata-Q123','steamId':None,'name':'Fixture Game',
        'year':2020,'description':'External description','tags':['Exploration'],
        'genres':['Adventure'],'platforms':['PlayStation 4'],'positive':None,
        'negative':None,'reviewCount':None,'rating':None,'popularity':None,
        'franchise':'Broad external franchise','externalIds':{'wikidata':'Q123',**({'steam':steam_ids} if steam_ids else {})},
        'audience':{'source':'wikidata-sitelinks','count':35,'confidence':'medium'}}}


class CatalogInvariants(unittest.TestCase):
    def test_catalog_reader_supports_a_gzip_only_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'games.json'
            records=[steam()]
            compressed=gzip.compress(json.dumps(records).encode('utf-8'),mtime=0)
            path.with_suffix('.json.gz').write_bytes(compressed)
            self.assertFalse(path.exists())
            self.assertEqual(load_catalog(path),records)
            self.assertEqual(load_catalog(path.with_suffix('.json.gz')),records)
            # Ignored development JSON may be stale after pulling a new snapshot.
            path.write_text('[]')
            self.assertEqual(load_catalog(path),records)

    def test_exact_store_identity_enriches_platforms_without_overwriting_evidence(self):
        original=steam(); catalog=[copy.deepcopy(original)]
        stats=merge_multiplatform(catalog,[external([123])])
        self.assertEqual(len(catalog),1)
        self.assertEqual(stats['enrichedSteamGames'],1)
        for field in ['id','steamId','description','positive','negative','reviewCount','rating','franchise']:
            self.assertEqual(catalog[0][field],original[field],field)
        self.assertIn('PlayStation 4',catalog[0]['platforms'])
        self.assertIn('Metroidvania',catalog[0]['tags'])

    def test_external_desktop_claims_cannot_override_steam_os_support(self):
        for match_by_store_id in [True, False]:
            with self.subTest(match_by_store_id=match_by_store_id):
                original=steam()
                if not match_by_store_id:
                    original['externalIds']={'wikidata':'Q123'}
                catalog=[original]
                extra=external([123] if match_by_store_id else None)
                extra['game']['platforms']=['PlayStation 4','Windows','macOS','Linux']
                merge_multiplatform(catalog,[extra])
                self.assertEqual(len(catalog),1)
                self.assertEqual(catalog[0]['platforms'],['Windows','PlayStation 4'])
        original=steam(); original['platforms']=['Windows','Linux']
        catalog=[original]
        extra=external([123]); extra['game']['platforms']=['macOS','PlayStation 4']
        merge_multiplatform(catalog,[extra])
        self.assertEqual(catalog[0]['platforms'],['Windows','Linux','PlayStation 4'])

    def test_missing_store_id_does_not_merge_by_title_or_invent_reviews(self):
        catalog=[steam()]
        merge_multiplatform(catalog,[external()])
        self.assertEqual(len(catalog),2)
        console=catalog[1]
        for field in ['positive','negative','reviewCount','rating']:
            self.assertIsNone(console[field],field)
        self.assertIsInstance(console['popularity'],(int,float))
        self.assertGreater(console['popularity'],0)
        self.assertEqual(console['audience']['score'],.5)
        self.assertEqual(console['audience']['confidence'],'low')

    def test_external_store_ids_do_not_bypass_catalog_review_threshold(self):
        catalog=[steam()]
        stats=merge_multiplatform(catalog,[external([999])])
        self.assertEqual(len(catalog),1)
        self.assertEqual(stats['skippedIneligibleSteamGames'],1)

    def test_igdb_reception_remains_distinct_from_steam_positive_percentage(self):
        entry=normalize({'id':42,'name':'Fixture Console Game','slug':'fixture-console-game',
            'game_type':{'type':'Main Game'},'genres':[{'name':'Role-playing (RPG)'}],
            'platforms':[{'name':'PlayStation 4'}],'rating':93,'rating_count':100,
            'external_games':[{'uid':'123','external_game_source':{'name':'Steam'}}]})
        self.assertEqual(entry['game']['externalIds']['steam'],[123])
        self.assertIsNone(entry['game']['rating'])
        self.assertIsNone(entry['game']['reviewCount'])
        self.assertEqual(entry['game']['reception']['score'],93)
        self.assertEqual(entry['game']['audience']['count'],100)


if __name__=='__main__':
    unittest.main()
