import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import console_metadata_reviews as reviews
from catalog_enrichment import source_hash


def sha(value):
    return hashlib.sha256(value.encode()).hexdigest()


def fixture():
    game = {'id':'wikidata-Q42','name':'Original Game','year':1992,'description':'Original factual prose.',
            'externalIds':{'wikidata':'Q42','igdbSlug':'different-sequel','mobygames':'123'},
            'rating':None,'platforms':['SNES'],'audience':{'count':20}}
    raw = '{{Infobox video game|title=Original Game|released=1992|platforms=SNES}}\nOriginal Game is a 1992 game.'
    source = {'wikidataId':'Q42','sourceUrl':'https://en.wikipedia.org/wiki/Original_Game',
              'lastRevisionId':123,'revisionWikitext':raw,'revisionWikitextSha256':sha(raw)}
    receipt = {'version':1,'method':'public-web-document-title-retrieval','contentScope':'document-title-only',
               'sourceUrl':'https://www.igdb.com/games/different-sequel','documentTitle':'Different Sequel (1999) | IGDB.com',
               'retrievedAt':'2026-11-23T03:00:00Z','humanVerified':False}
    document = {'version':1,'checkedAt':'2026-11-23','entries':[{
        'id':game['id'],'name':game['name'],'year':game['year'],'sourceDescriptionSha256':source_hash(game),
        'reason':'Remove a locator identifying a separate sequel; preserve the stable original.',
        'expectedFields':{'externalIds':copy.deepcopy(game['externalIds'])},
        'fields':{'externalIds':{'wikidata':'Q42','mobygames':'123'}},
        'evidence':[
            {'field':'externalIds','kind':'exact-own-wikipedia-identity','sourceUrl':source['sourceUrl'],
             'wikidataId':'Q42','recordName':game['name'],'recordYear':1992,'sourceRevision':123,
             'sourceSha256':source['revisionWikitextSha256'],'basis':'Own exact original identity.'},
            {'field':'externalIds','kind':'foreign-igdb-product-locator','sourceUrl':receipt['sourceUrl'],
             'namespace':'igdbSlug','expectedValue':'different-sequel','productTitle':'Different Sequel','releaseYear':1999,
             'retrievalReceipt':receipt,'receiptSha256':sha(json.dumps(receipt,ensure_ascii=False,sort_keys=True,separators=(',',':'))),
             'basis':'The linked IGDB locator explicitly names a different 1999 sequel.'}]}]}
    return game, source, document


class ExternalIdMaintenanceTests(unittest.TestCase):
    def apply(self, game, source, document):
        with patch.object(reviews,'external_id_source',return_value=source):
            return reviews.apply_console_metadata_reviews([game],document)

    def test_only_the_reviewed_slug_is_removed_and_original_claim_is_retained(self):
        game, source, document = fixture();before=copy.deepcopy(game)
        self.apply(game,source,document)
        self.assertEqual(game['externalIds'],{'wikidata':'Q42','mobygames':'123'})
        self.assertEqual(game['consoleMetadataReview']['originalFields']['externalIds'],before['externalIds'])
        for field in ('id','name','year','description','rating','platforms','audience'):
            self.assertEqual(game[field],before[field])
        once=copy.deepcopy(game);self.apply(game,source,document);self.assertEqual(game,once)

    def test_replacement_or_other_namespace_changes_are_refused_atomically(self):
        for value in [{'wikidata':'Q42','mobygames':'123','igdbSlug':'correct-game'},
                      {'wikidata':'Q99','mobygames':'123'}, {'wikidata':'Q42'}, {}]:
            game,source,document=fixture();before=copy.deepcopy(game)
            document['entries'][0]['fields']['externalIds']=value
            with self.subTest(value=value),self.assertRaises(ValueError):self.apply(game,source,document)
            self.assertEqual(game,before)

    def test_stale_own_identity_or_raw_source_cannot_clear_a_locator(self):
        mutations=[lambda p:p.update(wikidataId='Q99'),lambda p:p.update(sourceRevision=124),
                   lambda p:p.update(sourceSha256='0'*64),lambda p:p.update(recordName='Another Game'),
                   lambda p:p.update(recordYear=1993),lambda p:p.update(sourceUrl='https://en.wikipedia.org/wiki/Another_Game')]
        for mutation in mutations:
            game,source,document=fixture();before=copy.deepcopy(game);mutation(document['entries'][0]['evidence'][0])
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):self.apply(game,source,document)
            self.assertEqual(game,before)
        game,source,document=fixture();source['revisionWikitext']+=' Changed.'
        with self.assertRaises(ValueError):self.apply(game,source,document)

    def test_foreign_namespace_url_year_and_receipt_are_all_bound(self):
        mutations=[lambda p:p.update(sourceUrl='https://www.igdb.com/games/another-game'),
                   lambda p:p.update(namespace='wikidata'),lambda p:p.update(expectedValue='another-game'),
                   lambda p:p.update(releaseYear=1992),lambda p:p.update(productTitle='Original Game'),
                   lambda p:p.update(receiptSha256='0'*64),
                   lambda p:p['retrievalReceipt'].update(documentTitle='Invented title'),
                   lambda p:p['retrievalReceipt'].update(retrievedAt='2027-01-01T00:00:00Z')]
        for mutation in mutations:
            game,source,document=fixture();before=copy.deepcopy(game);mutation(document['entries'][0]['evidence'][1])
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):self.apply(game,source,document)
            self.assertEqual(game,before)

    def test_missing_one_side_of_identity_evidence_is_not_a_review(self):
        for remove in (0,1):
            game,source,document=fixture();document['entries'][0]['evidence'].pop(remove)
            with self.assertRaises(ValueError):self.apply(game,source,document)

    def test_new_dated_proof_remains_valid_after_merging_an_older_disjoint_review(self):
        game,source,document=fixture()
        older=copy.deepcopy(document);entry=older['entries'][0]
        older['checkedAt']=entry['checkedAt']='2026-11-20'
        entry['fields']={'publisher':'Example Publisher'};entry['expectedFields']={'publisher':None}
        entry['evidence']=[{'field':'publisher','sourceUrl':source['sourceUrl'],'basis':'Original company credit.'}]
        spec=importlib.util.spec_from_file_location('dated_maintenance',Path(__file__).resolve().parents[1]/'scripts/maintain-console-metadata.py')
        maintenance=importlib.util.module_from_spec(spec);spec.loader.exec_module(maintenance)
        combined=maintenance.merge_documents([older,document])
        self.assertEqual(combined['entries'][0]['checkedAt'],'2026-11-23')
        self.apply(game,source,combined)
        self.assertEqual(game['externalIds'],{'wikidata':'Q42','mobygames':'123'})
        self.assertEqual(game['publisher'],'Example Publisher')

    def test_atomic_name_correction_resolves_own_source_using_final_guarded_identity(self):
        game,source,document=fixture();entry=document['entries'][0]
        game['name']=entry['name']='Erroneous Sequel Label'
        # Keep externalIds first to exercise independence of field ordering.
        entry['fields']['name']='Original Game'
        entry['expectedFields']['name']='Erroneous Sequel Label'
        entry['evidence'].append({'field':'name','sourceUrl':source['sourceUrl'],
                                  'excerpt':'Original Game','basis':'Exact original title.'})
        def exact_source(candidate):
            self.assertEqual(candidate['name'],'Original Game')
            return source
        with patch.object(reviews,'external_id_source',side_effect=exact_source):
            reviews.apply_console_metadata_reviews([game],document)
        self.assertEqual(game['name'],'Original Game')
        self.assertEqual(game['consoleMetadataReview']['originalIdentity']['name'],'Erroneous Sequel Label')
        self.assertEqual(game['externalIds'],{'wikidata':'Q42','mobygames':'123'})


if __name__=='__main__':unittest.main()
