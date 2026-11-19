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
from console_coverage import classify_platforms, coverage_summary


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

    def test_console_expansion_calibrates_without_mutating_overlap_catalog(self):
        catalog=[]; overlap=[]
        for index in range(20):
            record=steam(); record['id']=f'steam-{index+100}'; record['steamId']=index+100
            record['reviewCount']=1000*(index+1); record['popularity']=.4+index/100
            catalog.append(record)
            entry=external([index+100]); entry['game']['audience']['count']=20+index
            overlap.append(entry)
        before=copy.deepcopy(catalog)
        console=external(); console['game']['id']='wikidata-Q999'
        console['game']['externalIds']={'wikidata':'Q999'}
        stats=merge_multiplatform(catalog,[console],calibration_entries=overlap)
        self.assertEqual(catalog[:20],before)
        self.assertEqual(len(catalog),21)
        self.assertEqual(stats['audienceCalibration']['overlapGames'],20)
        self.assertEqual(catalog[-1]['audience']['overlapGames'],20)
        self.assertEqual(catalog[-1]['audience']['confidence'],'medium')
        self.assertNotEqual(catalog[-1]['audience']['score'],.5)
        for field in ['positive','negative','reviewCount','rating']:
            self.assertIsNone(catalog[-1][field],field)


class ConsoleCoverageInvariants(unittest.TestCase):
    def test_cross_console_releases_and_known_aliases_qualify(self):
        result=classify_platforms(['PlayStation 3','Xbox 360','PlayStation Portable','PSP'])
        self.assertEqual(result['status'],'reported-console-only')
        self.assertEqual(result['consolePlatforms'],['PlayStation 3','Xbox 360','PSP'])
        self.assertEqual(classify_platforms(['Sega Genesis/Mega Drive'])['consolePlatforms'],['Sega Genesis'])
        self.assertEqual(classify_platforms(['Super NES'])['consolePlatforms'],['SNES'])
        self.assertEqual(classify_platforms(['Bitcorp Gamate'])['consolePlatforms'],['Gamate'])
        self.assertEqual(classify_platforms(['PlayStation (console)','Xbox (console)'])['consolePlatforms'],['PlayStation','Xbox'])

    def test_pc_mobile_browser_and_arcade_claims_prevent_console_only_count(self):
        for platform in ['Windows','PC (Microsoft Windows)','Classic Mac OS','DOS','Android',
                         'iOS','N-Gage','web browser','arcade video game machine','Nintendo Super System']:
            with self.subTest(platform=platform):
                self.assertEqual(classify_platforms(['PlayStation 4',platform])['status'],'mixed')
                self.assertEqual(classify_platforms([platform])['status'],'non-console')

    def test_all_unknown_claims_remain_visible_and_fail_closed(self):
        result=classify_platforms(['Nintendo Switch','New unrecognized platform','ARM architecture'])
        self.assertEqual(result['status'],'unknown')
        self.assertEqual(result['unknownPlatforms'],['New unrecognized platform','ARM architecture'])
        self.assertEqual(len(result['reportedPlatforms']),3)
        # Names resembling a supported manufacturer are not positive evidence.
        self.assertEqual(classify_platforms(['PlayStation Something'])['status'],'unknown')
        self.assertEqual(classify_platforms(['cross-platform'])['status'],'unknown')
        self.assertEqual(classify_platforms(['dedicated console'])['status'],'unknown')

    def test_channels_and_peripherals_require_concrete_hardware(self):
        for platform in ['Virtual Console','WiiWare','DSiWare','Nintendo e-Reader',
                         'PlayStation Store','Xbox Network','Super Game Boy','PlayStation VR2']:
            with self.subTest(platform=platform):
                self.assertEqual(classify_platforms([platform])['status'],'unknown')
                result=classify_platforms(['Nintendo 3DS',platform])
                self.assertEqual(result['status'],'reported-console-only')
                self.assertEqual(result['auxiliaryPlatforms'],[platform])
        self.assertEqual(classify_platforms(['PlayStation 5','Windows','PlayStation VR2'])['status'],'mixed')

    def test_missing_platforms_and_non_string_claims_do_not_qualify(self):
        for platforms in [None,[],['','  ']]:
            self.assertEqual(classify_platforms(platforms)['status'],'missing')
        self.assertEqual(classify_platforms(['Nintendo Switch',None])['status'],'unknown')

    def test_summary_counts_only_distinct_non_steam_records_without_guessing_from_titles(self):
        records=[
            {'id':'console','name':'PC Simulator','platforms':['Nintendo Switch']},
            {'id':'console','platforms':['Nintendo Switch','Virtual Console']},
            {'id':'pc','name':'Nintendo Adventure','platforms':['Windows']},
            {'id':'mobile','platforms':['iOS']},
            {'id':'mixed','platforms':['PlayStation 4','Android']},
            {'id':'unknown','platforms':['Nintendo Switch','Unrecognized system']},
            {'id':'missing','platforms':[]},
            {'id':'steam-123','steamId':123,'platforms':['PlayStation 4']},
            {'id':'steam-456','platforms':['Nintendo Switch']},
            {'name':'Missing identity','platforms':['Nintendo Switch']},
        ]
        before=copy.deepcopy(records)
        summary=coverage_summary(records)
        self.assertEqual(records,before)
        self.assertEqual(summary['nonSteamRecordCount'],6)
        self.assertEqual(summary['reportedConsoleOnlyCount'],1)
        self.assertEqual(summary['mixedPlatformCount'],1)
        self.assertEqual(summary['nonConsoleCount'],2)
        self.assertEqual(summary['unresolvedPlatformCount'],1)
        self.assertEqual(summary['missingPlatformCount'],1)
        self.assertEqual(summary['consolePlatformCounts'],{'Nintendo Switch':1})
        self.assertEqual(summary['unknownPlatformCounts'],{'Unrecognized system':1})
        self.assertEqual(summary['duplicateStableIds'],['console'])
        self.assertEqual(summary['missingIdentityRecordCount'],1)

    def test_duplicate_identity_combines_negative_evidence(self):
        summary=coverage_summary([
            {'id':'same','platforms':['PlayStation 4']},
            {'id':'same','platforms':['Windows']},
        ])
        self.assertEqual(summary['nonSteamRecordCount'],1)
        self.assertEqual(summary['reportedConsoleOnlyCount'],0)
        self.assertEqual(summary['mixedPlatformCount'],1)


if __name__=='__main__':
    unittest.main()
