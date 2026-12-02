"""Mixed original/adaptation genres require complete frozen primary evidence."""
import copy
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import console_metadata_quality as Q
import console_omega_labyrinth_scope as OMEGA
spec=importlib.util.spec_from_file_location('genre_scope_independent_audit',ROOT/'scripts/audit-console-expansion-3.py')
A=importlib.util.module_from_spec(spec);spec.loader.exec_module(A)


def fixture():
    game={'id':'wikidata-Q42','name':'Example','year':2000,'description':'Preserved.','externalIds':{'wikidata':'Q42'},
        'platforms':['Nintendo 64'],'genres':['Sports','Tennis']}
    data={'sourceUrl':'https://en.wikipedia.org/wiki/Example','lastRevisionId':123,'revisionWikitextSha256':'a'*64}
    source={'sourceUrl':data['sourceUrl'],'sourceRevision':123,'revisionWikitextSha256':'a'*64}
    raw='[[Sports]] ([[Tennis]]), [[Role-playing]]';values,error=Q.field_values(raw);assert not error
    texts={'original':'Categories\nTennis, Sports\n','adaptation':'The Game Boy Color product features rich RPG-style gameplay.'}
    claims=[];records=[];resolved={}
    for identity,role,platform in [('original','base-game','Nintendo 64'),('adaptation','distinct-hardware-adaptation','Game Boy Color')]:
        text=texts[identity];url='https://publisher.example/'+identity
        claim={'sourceId':identity,'sourceUrl':url,'rawSha256':'b'*64,'extractedFullTextSha256':Q.digest(text),
            'manifestEntrySha256':'c'*64,'sourceKind':'supplemental-official-product','platformScope':[platform],'productScope':role}
        claims.append(claim);record={'sourceId':identity,'id':game['id'],'text':text};records.append(record)
        resolved[identity]={'claim':claim,'entry':{'kind':'official-product','identity':{'productScope':role},'sourceUrl':url,
            'rawSha256':'b'*64,'textSha256':Q.digest(text)},'fullText':text}
    scope={'platforms':['Nintendo 64'],'effectivePlatforms':['Nintendo 64'],'excludedReleases':[{'name':'Example GBC','platforms':['Game Boy Color']}],
        'metadataOnlyIdentitySources':claims}
    def primary(identity):
        claim=next(c for c in claims if c['sourceId']==identity)
        return {'supplementalSourceId':identity,'sourceUrl':claim['sourceUrl'],'sourceSha256':'b'*64,
            'sourceTextSha256':claim['extractedFullTextSha256'],'manifestEntrySha256':'c'*64,'excerpt':texts[identity].strip()}
    proof={'field':'genres','kind':'original-product-genre-scope-review','metadataOnly':True,'sourceUrl':data['sourceUrl'],
        'sourceRevision':123,'sourceSha256':'a'*64,'fieldSha256':Q.digest(raw),'sourceValues':values,
        'originalProductScopeSha256':Q.original_product_scope_fingerprint(scope),'sourceGenreTerms':['Sports','Tennis','Role-playing'],
        'retainedSourceTerms':[{'sourceTerm':'Sports'},{'sourceTerm':'Tennis'}],
        'excludedSourceTerms':[{'sourceTerm':'Role-playing','releaseName':'Example GBC','primaryEvidence':primary('adaptation')}],
        'primaryEvidence':{**primary('original'),'sourceMetadataValue':'Tennis, Sports'},'basis':'Complete genre partition against primary cards.'}
    ledger={'id':game['id'],'name':game['name'],'year':game['year'],'sourceDescriptionSha256':Q.digest(game['description']),
        'expectedFields':{'genres':['Sports','RPG']},'fields':{'genres':game['genres']},'evidence':[copy.deepcopy(proof)]}
    game['consoleMetadataReview']={'reviewFile':'scripts/console-metadata-reviews.json','entryId':game['id'],
        'sourceDescriptionSha256':ledger['sourceDescriptionSha256'],'originalIdentity':{'name':game['name'],'year':game['year']},
        'originalFields':ledger['expectedFields']}
    proof.update(section='Manual field review.genres',manualReview=True,reviewFile='scripts/console-metadata-reviews.json',
        reviewEntryId=game['id'],reviewEntrySha256=A.record_digest(ledger),sourceDescriptionSha256=ledger['sourceDescriptionSha256'])
    return game,data,source,raw,values,scope,proof,ledger,records,resolved


class OriginalGenreScopeTests(unittest.TestCase):
    def check(self,change=None):
        game,data,source,raw,values,scope,proof,ledger,records,resolved=fixture()
        if change=='raw':proof['fieldSha256']='d'*64
        if change=='partition':proof['excludedSourceTerms']=[]
        if change=='scope':proof['originalProductScopeSha256']='d'*64
        if change=='unreviewed-release':proof['excludedSourceTerms'][0]['releaseName']='Other'
        if change=='role':scope['metadataOnlyIdentitySources'][1]['productScope']='base-game';resolved['adaptation']['entry']['identity']['productScope']='base-game'
        if change=='quote':proof['excludedSourceTerms'][0]['primaryEvidence']['excerpt']='This game is not an RPG.'
        if change=='source':proof['primaryEvidence']['manifestEntrySha256']='d'*64
        maintained={'value':game['genres'],'evidence':[proof]};hardware={'holds':[],'originalProductScopeReview':scope}
        quality=Q.original_product_genre_credit(game,data,raw,values,maintained,hardware,{'entries':records})
        with patch.object(A,'verified_original_product_scope',return_value=True),patch.object(A,'frozen_article',return_value={'revisionWikitext':'frozen'}), \
                patch.object(A,'snapshot_game_boxes',return_value=[{'genre':raw}]),patch.object(A,'supplemental_source_errors',return_value=([],resolved)):
            audited=A.original_genre_scope_valid(game,source,hardware,{'values':game['genres']},proof,{'entries':[ledger]})
        return quality,audited

    def test_primary_genre_partition_replays_independently(self):
        result,audited=self.check();self.assertEqual(result[0],['Sports','Tennis']);self.assertTrue(audited)

    def test_missing_partition_changed_primary_or_wrong_edition_fails_closed(self):
        for change in ['raw','partition','scope','unreviewed-release','role','quote','source']:
            with self.subTest(change=change):
                result,audited=self.check(change);self.assertIsNone(result);self.assertFalse(audited)


class OmegaLabyrinthScopeTests(unittest.TestCase):
    def test_exact_regional_sequel_credit_cannot_be_applied_to_the_original(self):
        sources = {
            'originalDeveloper': (
                'オメガラビリンス（ωLabyrinth）\n対応機種\nplaystation® Vita / playstation® Vita TV\n'
                '発売日\n2015年11月19日\n発売元\n株式会社ディースリー・パブリッシャー'),
            'releasedCatalog': (
                'オメガラビリンス\nPS Vita\n発売日\n2015年11月19日\n'
                'オメガラビリンス - ダウンロード版\nPS Vitaダウンロード\n発売日\n2015年11月19日\n'
                'オメガラビリンスZ\nPS4\n発売日\n2017年07月06日'),
            'sequelDeveloper': (
                'オメガラビリンスZ（ωLabyrinth Z）\nplaystation® Vita / playstation® Vita TV / playstation® 4\n'
                '【通常版】2017年7月6日\n【オメガラビリンス】のその後を描く完全新作の続編。'),
            'regionalKorea': '오메가 라비린스 Z (한국어판)\n플랫폼:PS4출시:2017/8/30퍼블리셔:H2 Interactive Co., Ltd.',
            'regionalTaiwan': 'Omega Labyrinth Z (中日韓文版)\n平台:PS4推出日:2017/8/30發行商:H2 Interactive Co., Ltd.',
            'regionalDistributor': '由 H2 INTERACTIVE 發行\n《ω 迷宮 Z (ω Labyrinth Z)》繁體中文版\n發售日期：2017 年 8月31 日',
        }
        claim = OMEGA.release_claim(sources)
        self.assertEqual(claim['original']['platform'], 'PS Vita')
        self.assertEqual(claim['original']['publisher'], 'D3 Publisher')
        self.assertEqual(claim['sequel']['regionalPublisher'], 'H2 Interactive')
        changes = (
            ('originalDeveloper', '2015年11月19日', '2017年6月21日'),
            ('releasedCatalog', 'オメガラビリンスZ\nPS4', 'オメガラビリンス\nPS4'),
            ('sequelDeveloper', '完全新作の続編', '移植'),
            ('regionalTaiwan', 'Omega Labyrinth Z', 'Omega Labyrinth'),
            ('regionalDistributor', 'H2 INTERACTIVE', 'D3 PUBLISHER'),
        )
        for role, original, replacement in changes:
            with self.subTest(role=role):
                self.assertIsNone(OMEGA.release_claim({**sources, role: sources[role].replace(original, replacement)}))


if __name__=='__main__':unittest.main()
