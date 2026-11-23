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


if __name__=='__main__':unittest.main()
