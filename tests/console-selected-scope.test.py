"""Selected-source scope reviews retain all raw facts and fail closed."""
import copy
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import console_metadata_quality as Q
import console_selected_scope as S
import console_selected_scope_audit as SA
from console_metadata_reviews import apply_console_metadata_reviews
spec = importlib.util.spec_from_file_location('selected_scope_audit_test', ROOT / 'scripts/audit-console-expansion-3.py')
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)


def fixture():
    box = {'title': 'Example', 'platforms': '[[PlayStation]]<br>[[Game Boy Color]]', 'released': '2000',
           'developer': '[[Studio One]] (PlayStation)<br>[[Studio Two]] (Game Boy Color)',
           'publisher': '[[Publisher]]', 'genre': '[[Action]]', 'modes': 'Single-player'}
    intro = ('Example was released in 2000 for PlayStation and Game Boy Color. '
             'Studio One developed the PlayStation game, while Studio Two developed the Game Boy Color game. '
             'Publisher published both PlayStation and Game Boy Color releases.')
    original = 'In the PlayStation game, players explore three-dimensional levels and collect keys to rescue animals.'
    alternate = ('Unlike the PlayStation game, the Game Boy Color release has different gameplay: '
                 'players rotate tiles to complete two-dimensional picture puzzles.')
    faithful = 'The PlayStation and Game Boy Color ports preserve the same original playable core.'
    raw = '{{Infobox video game|' + '|'.join(key + '=' + value for key, value in box.items()) + '}}\n' + intro
    raw += '\n==Gameplay==\n===PlayStation===\n' + original + '\n===Game Boy Color===\n' + alternate + '\n' + faithful
    data = {'wikidataId': 'Q42', 'sourceUrl': 'https://en.wikipedia.org/wiki/Example', 'lastRevisionId': 123,
            'revisionWikitext': raw, 'revisionWikitextSha256': Q.digest(raw)}
    original_game = {'id': 'wikidata-Q42', 'name': 'Example', 'year': 2000, 'description': 'Preserved source.',
                     'externalIds': {'wikidata': 'Q42'}, 'platforms': ['PlayStation', 'Game Boy Color'],
                     'developer': 'Studio One, Studio Two', 'publisher': 'Publisher'}
    available = S.sections(data, Q.display_prose)
    available.update({'Infobox video game.' + field: '\n'.join(Q.field_values(box[field])[0])
                      for field in ('developer', 'publisher', 'genre')})
    def quote(section, excerpt):
        text = available[section]; start = text.index(excerpt)
        return {'section': section, 'sectionSha256': Q.digest(text), 'start': start, 'end': start + len(excerpt), 'excerpt': excerpt}
    introduction = quote('Introduction', intro)
    developer = quote('Infobox video game.developer', available['Infobox video game.developer'])
    parts = {
        'developer': {'sourceValues': Q.field_values(box['developer'])[0],
                      'retained': [{'sourceValue': 'Studio One (PlayStation)', 'company': 'Studio One', 'support': introduction}],
                      'excluded': [{'sourceValue': 'Studio Two (Game Boy Color)', 'releaseName': 'Example (Game Boy Color)', 'support': developer}]},
        'publisher': {'sourceValues': ['Publisher'], 'retained': [{'sourceValue': 'Publisher', 'company': 'Publisher', 'support': introduction}], 'excluded': []}}
    evidence = {'originalIdentity': {'name': 'Example', 'year': 2000, 'platforms': ['PlayStation']},
                'fieldHashes': {field: Q.digest(box[field]) for field in ('platforms', 'released', 'developer', 'publisher', 'genre', 'modes')},
                'releaseIdentity': [introduction], 'originalGameplay': [quote('Gameplay > PlayStation', original)],
                'excludedBuilds': [{'name': 'Example (Game Boy Color)', 'year': 2000, 'platforms': ['Game Boy Color'],
                                   'gameplayEvidence': [quote('Gameplay > Game Boy Color', alternate)],
                                   'contrastEvidence': [quote('Gameplay > Game Boy Color', alternate)],
                                   'materialDifference': 'The handheld game uses rotating picture tiles instead of the original three-dimensional exploration and animal rescues.'}],
                'companyPartitions': parts}
    scope = {'field': 'platforms', 'kind': 'original-product-scope-review', 'sourceMethod': S.METHOD,
             'platforms': ['PlayStation'], 'sourceUrl': data['sourceUrl'], 'sourceRevision': 123,
             'sourceSha256': data['revisionWikitextSha256'], 'platformFieldSha256': Q.digest(box['platforms']),
             'releaseFieldSha256': Q.digest(box['released']), 'selectedScopeEvidence': evidence,
             'originalSources': [{'sourceUrl': data['sourceUrl'], 'platforms': ['PlayStation'], 'basis': intro}],
             'excludedReleases': [{'name': 'Example (Game Boy Color)', 'platforms': ['Game Boy Color'],
                                   'relationship': 'separate-adaptation', 'sourceUrl': data['sourceUrl'],
                                   'basis': evidence['excludedBuilds'][0]['materialDifference']}],
             'basis': 'Explicit own-article comparison of materially different released hardware games.'}
    entry = {'id': original_game['id'], 'name': 'Example', 'year': 2000, 'sourceDescriptionSha256': Q.digest(original_game['description']),
             'checkedAt': '2026-11-23', 'expectedFields': {'platforms': original_game['platforms'], 'developer': original_game['developer'], 'publisher': 'Publisher'},
             'fields': {'platforms': ['PlayStation'], 'developer': 'Studio One', 'publisher': 'Publisher'}, 'evidence': [scope], 'reason': scope['basis']}
    for field in ('developer', 'publisher'):
        entry['evidence'].append({'field': field, 'kind': 'original-product-company-scope-review', 'sourceMethod': S.METHOD,
            'metadataOnly': True, 'sourceUrl': data['sourceUrl'], 'sourceRevision': 123, 'sourceSha256': data['revisionWikitextSha256'],
            'section':'Infobox video game.'+field,'sectionSha256':Q.digest(box[field]),
            'rawField':box[field],'excerpt':box[field],'excerptVerified':True,**Q.LICENSE,
            'fieldSha256': Q.digest(box[field]), 'sourceValues': parts[field]['sourceValues'], 'selectedPartition': parts[field],
            'originalProductScopeSha256': Q.original_product_scope_fingerprint(scope), 'basis': scope['basis']})
    document = {'version': 1, 'checkedAt': '2026-11-23', 'entries': [entry]}
    game = copy.deepcopy(original_game)
    apply_console_metadata_reviews([game], document)
    hardware = Q.source_hardware_review(data, game, box, document)
    source = {'wikidata': 'Q42', 'sourceUrl': data['sourceUrl'], 'sourceRevision': 123, 'revisionWikitextSha256': data['revisionWikitextSha256']}
    return game, data, box, scope, hardware, source, document, quote('Gameplay > Game Boy Color', faithful)


class SelectedScopeTests(unittest.TestCase):
    def test_full_scope_and_credit_replay(self):
        game, data, box, scope, hardware, source, document, _ = fixture()
        self.assertEqual(hardware['holds'], [])
        self.assertTrue(A.verified_original_product_scope(game, source, hardware, document, wiki=data))
        for field in ('developer', 'publisher'):
            result = S.company_credit(game, data, field, box[field], Q.field_values(box[field])[0],
                                      Q.applied_field_review(game, field, document), hardware, Q)
            self.assertIsNotNone(result)
            self.assertTrue(A.valid_proof(result[1][0]))
            from unittest.mock import patch
            with patch.object(A, 'frozen_article', return_value=data):
                self.assertTrue(A.original_company_scope_valid(game, source, hardware, field, {'values': result[0]}, result[1][0], {}, document))

    def test_company_projection_preserves_exact_field_and_license(self):
        from unittest.mock import patch
        for key,value in [('rawField','Changed'),('section','Gameplay'),('sectionSha256','0'*64),
                          ('excerpt','Changed'),('excerptVerified',False),('sourceLicense',''),('licenseUrl','')]:
            game,data,box,scope,hardware,source,document,_=fixture()
            proof=next(v for v in document['entries'][0]['evidence']if v.get('field')=='developer')
            proof[key]=value
            maintained=Q.applied_field_review(game,'developer',document)
            with self.subTest(key=key),patch.object(A,'frozen_article',return_value=data):
                self.assertIsNone(S.company_credit(game,data,'developer',box['developer'],Q.field_values(box['developer'])[0],maintained,hardware,Q))
                self.assertFalse(A.original_company_scope_valid(game,source,hardware,'developer',{'values':['Studio One']},maintained['evidence'][0],{},document))

    def test_changed_source_quote_field_or_partition_is_rejected(self):
        for change in ('raw', 'offset', 'field', 'partition', 'extra-hardware', 'wrong-credit-hardware'):
            game, data, box, scope, hardware, source, document, _ = fixture()
            if change == 'raw': data['revisionWikitext'] += '\nchanged'
            if change == 'offset': scope['selectedScopeEvidence']['originalGameplay'][0]['start'] += 1
            if change == 'field': scope['selectedScopeEvidence']['fieldHashes']['developer'] = 'a' * 64
            if change == 'partition': scope['selectedScopeEvidence']['companyPartitions']['developer']['excluded'] = []
            if change == 'extra-hardware': scope['selectedScopeEvidence']['excludedBuilds'][0]['platforms'].append('Nintendo DS')
            if change == 'wrong-credit-hardware':
                part = scope['selectedScopeEvidence']['companyPartitions']['developer']
                part['retained'][0].update(sourceValue='Studio Two (Game Boy Color)', company='Studio Two')
                part['excluded'][0].update(sourceValue='Studio One (PlayStation)')
            changed = {**hardware, 'originalProductScopeReview': {**scope, 'excludedSourcePlatforms': ['Game Boy Color']}}
            with self.subTest(change=change):
                self.assertIsNone(S.replay(scope, game, data, box, hardware, Q))
                self.assertFalse(SA.verify(game, source, changed, data, box, A.classify_platforms, A.supplemental_hardware_statement))

    def test_faithful_port_is_not_a_separate_game(self):
        game, data, box, scope, hardware, source, _, faithful = fixture()
        scope['selectedScopeEvidence']['excludedBuilds'][0]['contrastEvidence'] = [faithful]
        hardware['originalProductScopeReview'] = {**scope, 'excludedSourcePlatforms': ['Game Boy Color']}
        self.assertIsNone(S.replay(scope, game, data, box, hardware, Q))
        self.assertFalse(SA.verify(game, source, hardware, data, box, A.classify_platforms, A.supplemental_hardware_statement))

    def test_applied_ledger_cannot_be_omitted_or_tampered(self):
        game, data, box, scope, hardware, source, document, _ = fixture()
        changed = copy.deepcopy(document); changed['entries'][0]['fields']['publisher'] = 'Other'
        self.assertFalse(A.verified_original_product_scope(game, source, hardware, changed, wiki=data))
        self.assertFalse(A.verified_original_product_scope(game, source, hardware, {'version': 1, 'entries': []}, wiki=data))



class SelectedScopeV2Tests(unittest.TestCase):
    """Two source-only decisions are evidence artifacts, never bare booleans."""
    def make_v2(self, *, skeptical_status='approved', strict_shell=False):
        import json
        import shutil
        import uuid
        from unittest.mock import patch
        game, data, box, scope, old_hardware, source, document, faithful = fixture()
        old_alternate = scope['selectedScopeEvidence']['excludedBuilds'][0]['gameplayEvidence'][0]['excerpt']
        alternate = 'The Game Boy Color game has players rotate tiles to complete two-dimensional picture puzzles.'
        data['revisionWikitext'] = data['revisionWikitext'].replace(old_alternate, alternate).replace(faithful['excerpt'], '')
        data['revisionWikitextSha256'] = Q.digest(data['revisionWikitext'])
        source['revisionWikitextSha256'] = data['revisionWikitextSha256']
        texts = S.selected_texts(data, box, Q)
        def ref(section, excerpt):
            text = texts[section]; start = text.index(excerpt)
            return {'section':section,'sectionSha256':Q.digest(text),'start':start,'end':start+len(excerpt),'excerpt':excerpt}
        def rebind(value):
            if isinstance(value, list): return [rebind(item) for item in value]
            if isinstance(value, dict):
                if 'sectionSha256' in value:
                    return ref(value['section'], alternate if value['excerpt'] == old_alternate else value['excerpt'])
                return {key:rebind(item) for key,item in value.items()}
            return value
        scope = rebind(scope); scope['basis'] = 'The exact own-article comparison positively establishes materially different released hardware games and preserves source credits.'; scope['sourceMethod'] = S.METHOD_V2; scope['sourceSha256'] = data['revisionWikitextSha256']
        ev = scope['selectedScopeEvidence']
        ev['companyPartitions']['developer']['retained'][0]['support'] = ref('Infobox video game.developer','Studio One (PlayStation)')
        ev['companyPartitions']['publisher']['retained'][0]['support'] = ref('Infobox video game.publisher','Publisher')
        # The literal contrast words have disappeared. The positive paired
        # exploration/picture-puzzle mechanics plus independent judgment remain.
        ev['excludedBuilds'][0]['contrastEvidence'] = ev['originalGameplay'] + ev['excludedBuilds'][0]['gameplayEvidence']
        proposal = {'status':'ready','basis':scope['basis'],'platforms':scope['platforms'],**S.proposal_evidence(ev),'concerns':[]}
        facts = {'id':game['id'],'name':game['name'],'year':game['year'], 'platforms':['PlayStation','Game Boy Color'],
                 'externalIds':game['externalIds'], 'rawFields':{field:box.get(field) for field in ('platforms','released','release','developer','publisher','genre','modes')},
                 'sourceValues':{field:Q.field_values(box.get(field,''))[0] for field in ('developer','publisher','genre')},
                 'sections':{key:value for key,value in texts.items() if not key.startswith('rawFields.')},
                 'sourceUrl':data['sourceUrl'],'revision':data['lastRevisionId'],'sourceSha256':data['revisionWikitextSha256']}
        prefix = 'Test-only source-only reviewer protocol. Judge the complete frozen article facts independently.'
        protocols = {'proposal-v2':('jobs-v2',Q.digest(prefix)),'skeptic-v1':('skeptic-jobs',Q.digest(prefix)),
                     'proposal-v3':('jobs-v3',Q.digest(prefix)),'skeptic-v3':('skeptic-jobs-v3',Q.digest(prefix))}
        self.addCleanup(patch.stopall)
        patch.dict(S.REVIEW_PROTOCOLS, protocols).start();patch.dict(SA.REVIEW_PROTOCOLS, protocols).start()
        def archived(protocol, own, answer):
            jobid='20260101T000000Z-'+uuid.uuid4().hex[:16]; relative='.cache/console-review-5000/selected-scopes/'+protocols[protocol][0]+'/'+jobid; job=ROOT/relative;job.mkdir(parents=True)
            self.addCleanup(shutil.rmtree,job)
            batch=[own]; command=['codex','--config','service_tier="default"','--disable','multi_agent','--disable','apps','--config','web_search="disabled"','exec','--ephemeral','--sandbox','read-only','--json','--output-schema',str(job/'schema.json'),'--output-last-message',str(job/'response.json'),'-']
            if strict_shell:
                command[9:9] = ['--disable','shell_tool','--disable','unified_exec']
            blobs={'input.json':json.dumps(batch,ensure_ascii=False),'response.json':json.dumps({'records':{game['id']:answer}},ensure_ascii=False),
                   'prompt.txt':prefix+'\nBEGIN PUBLIC FROZEN ARTICLE FACTS\n'+json.dumps(batch,ensure_ascii=False)+'\nEND PUBLIC FROZEN ARTICLE FACTS\n',
                   'command.json':json.dumps(command),'schema.json':'{}'}
            blobs['events.jsonl'] = json.dumps({'type':'item.completed','item':{'type':'agent_message','text':blobs['response.json']}}) + '\n' + json.dumps({'type':'turn.completed'}) + '\n'
            blobs['stats.json'] = json.dumps({'event':'scope_review_completed','jobId':jobid,'records':1})
            for key,value in blobs.items():(job/key).write_text(value)
            return {'protocol':protocol,'jobId':jobid,'jobPath':relative,'reviewedAt':'2026-01-01','artifactHashes':{key:Q.digest(value)for key,value in blobs.items()},
                    'recordInputSha256':S.canonical_hash(own),'recordOutputSha256':S.canonical_hash(answer)}
        self.archive_source_review=archived
        first = archived('proposal-v2',facts,proposal)
        second_facts = {**facts,'completeRevisionWikitext':data['revisionWikitext'],'proposal':{'id':game['id'],'name':game['name'],**proposal}}
        verdict={'status':skeptical_status,'basis':'The full article positively establishes exploration and picture puzzle games on separately named hardware.',
                 'concerns':[] if skeptical_status=='approved' else ['The same original playable core is retained; this hardware must not be excluded.']}
        second=archived('skeptic-v1',second_facts,verdict)
        ev['semanticReviews']={'proposal':first,'skeptic':second}
        entry=document['entries'][0];entry['evidence']=[scope]
        for field,part in ev['companyPartitions'].items():
            entry['evidence'].append({'field':field,'kind':'original-product-company-scope-review','sourceMethod':S.METHOD_V2,'metadataOnly':True,
                'sourceUrl':data['sourceUrl'],'sourceRevision':123,'sourceSha256':data['revisionWikitextSha256'],'fieldSha256':Q.digest(box[field]),
                'sourceValues':part['sourceValues'],'selectedPartition':part,'originalProductScopeSha256':Q.original_product_scope_fingerprint(scope),'basis':scope['basis']})
        original={'id':game['id'],'name':game['name'],'year':game['year'],'description':game['description'],'externalIds':game['externalIds'],
                  'platforms':['PlayStation','Game Boy Color'],'developer':'Studio One, Studio Two','publisher':'Publisher'}
        apply_console_metadata_reviews([original],document)
        hardware=Q.source_hardware_review(data,original,box,document)
        return original,data,box,scope,hardware,source,document

    def test_paired_incompatible_mechanics_and_typed_credits_replay(self):
        game,data,box,scope,hardware,source,document=self.make_v2()
        self.assertEqual(hardware['holds'],[])
        self.assertTrue(SA.verify(game,source,hardware,data,box,A.classify_platforms,A.supplemental_hardware_statement))
        self.assertTrue(A.verified_original_product_scope(game,source,hardware,document,wiki=data))

    def test_restricted_native_review_receipts_replay_with_both_shell_tools_disabled(self):
        game,data,box,scope,hardware,source,document=self.make_v2(strict_shell=True)
        self.assertEqual(hardware['holds'],[])
        self.assertTrue(A.verified_original_product_scope(game,source,hardware,document,wiki=data))

    def test_literal_nhl_edition_labels_stay_outside_the_hardware_groups(self):
        from console_nhl_edition_sources import named_hardware_groups
        raw = "'''''NHL 16'''''<br>{{Unbulleted list||[[PlayStation 4]]|[[Xbox One]]|}}"
        raw += "'''''NHL: Legacy Edition'''''<br>{{Unbulleted list||[[PlayStation 3]]|[[Xbox 360]]|}}"
        self.assertEqual(named_hardware_groups(raw), {
            'NHL 16':['PlayStation 4','Xbox One'], 'NHL: Legacy Edition':['PlayStation 3','Xbox 360']})
        for altered in (raw.replace('Legacy Edition','17'), raw.replace('Xbox 360','Windows'), raw + '[[PSP]]'):
            self.assertIsNone(named_hardware_groups(altered))

    def test_skeptical_rejection_or_missing_receipt_never_passes(self):
        game,data,box,scope,hardware,source,document=self.make_v2(skeptical_status='needs_research')
        hardware['originalProductScopeReview']={**scope,'excludedSourcePlatforms':['Game Boy Color']}
        self.assertIsNone(S.replay(scope,game,data,box,hardware,Q))
        self.assertFalse(SA.verify(game,source,hardware,data,box,A.classify_platforms,A.supplemental_hardware_statement))
        del scope['selectedScopeEvidence']['semanticReviews']
        self.assertIsNone(S.replay(scope,game,data,box,hardware,Q))

    def test_selected_child_passages_expose_only_exact_original_words(self):
        game,data,box,scope,hardware,source,document=self.make_v2()
        values=S.original_gameplay_passages(data,hardware,Q)
        self.assertEqual(len(values),1)
        self.assertIn('Gameplay > PlayStation',values[0]['section'])
        self.assertNotIn('picture puzzles',values[0]['text'])
        self.assertEqual(values[0]['text'],scope['selectedScopeEvidence']['originalGameplay'][0]['excerpt'])
        passage=values[0];text=passage['text'];proof={'sourceUrl':data['sourceUrl'],'sourceRevision':123,'sourceSha256':data['revisionWikitextSha256'],
            'sourceKind':'wikipedia-gameplay','section':passage['section'],'sectionSha256':Q.digest(text),'matchStart':0,'matchEnd':len(text),'excerpt':text}
        review={'sourceHardwareReview':hardware,'eligibleSourceSections':[{'section':passage['section'],'sectionSha256':Q.digest(text),'sourceKind':'wikipedia-gameplay','objectiveOnly':False}],
                'playFacts':[proof]}
        self.assertEqual(SA.original_gameplay_errors(game,review,True,data),[])
        self.assertTrue(SA.original_gameplay_errors(game,review,False,data))
        proof['matchStart']=1
        self.assertTrue(SA.original_gameplay_errors(game,review,True,data))
        bad=copy.deepcopy(hardware);bad['holds']=['unresolved']
        self.assertEqual(S.original_gameplay_passages(data,bad,Q),[])

    def test_reviewer_input_command_artifacts_and_source_are_bound(self):
        for mutation in ('input','response','command','forbidden-tool','different-input-rehashed','receipt-date','raw-source','company-partition','gameplay-offset','alternate-hardware'):
            game,data,box,scope,hardware,source,document=self.make_v2()
            proof=scope['selectedScopeEvidence']['semanticReviews']['skeptic']; job=ROOT/proof['jobPath']
            if mutation in ('input','response','command'):
                name={'input':'input.json','response':'response.json','command':'command.json'}[mutation]
                (job/name).write_text((job/name).read_text()+' ')
            if mutation=='forbidden-tool':
                name='events.jsonl'; (job/name).write_text((job/name).read_text()+'{\"type\":\"item.completed\",\"item\":{\"type\":\"command_execution\"}}\n'); proof['artifactHashes'][name]=Q.digest((job/name).read_text())
            if mutation=='different-input-rehashed':
                import json
                batch=json.loads((job/'input.json').read_text());batch[0]['completeRevisionWikitext']+='A different article context.'
                (job/'input.json').write_text(json.dumps(batch,ensure_ascii=False))
                prefix=(job/'prompt.txt').read_text().split('\nBEGIN PUBLIC FROZEN ARTICLE FACTS\n')[0]
                (job/'prompt.txt').write_text(prefix+'\nBEGIN PUBLIC FROZEN ARTICLE FACTS\n'+json.dumps(batch,ensure_ascii=False)+'\nEND PUBLIC FROZEN ARTICLE FACTS\n')
                for name in ('input.json','prompt.txt'):proof['artifactHashes'][name]=Q.digest((job/name).read_text())
                proof['recordInputSha256']=S.canonical_hash(batch[0])
            if mutation=='receipt-date':proof['reviewedAt']='2000-01-01'
            if mutation=='raw-source':data['revisionWikitext']+='changed'
            if mutation=='company-partition':scope['selectedScopeEvidence']['companyPartitions']['developer']['excluded']=[]
            if mutation=='gameplay-offset':scope['selectedScopeEvidence']['originalGameplay'][0]['start']+=1
            if mutation=='alternate-hardware':scope['selectedScopeEvidence']['excludedBuilds'][0]['platforms']=['Nintendo DS']
            changed={**hardware,'originalProductScopeReview':{**scope,'excludedSourcePlatforms':['Game Boy Color']}}
            with self.subTest(mutation=mutation):
                self.assertIsNone(S.replay(scope,game,data,box,hardware,Q))
                self.assertFalse(SA.verify(game,source,changed,data,box,A.classify_platforms,A.supplemental_hardware_statement))

    def make_v3(self):
        import json,tempfile
        from console_selected_primary import article_sections,RIGHTS
        game,data,box,scope,hardware,source,document=self.make_v2()
        raw_directory=ROOT/'.cache/console-expansion-3/supplemental/raw'
        raw_directory.mkdir(parents=True,exist_ok=True)
        directory=tempfile.TemporaryDirectory(prefix='selected-primary-test-',dir=raw_directory)
        self.addCleanup(directory.cleanup)
        heading='Example Review';dated='By Reviewer on June 2, 2000';hardware_quote='Platforms\nGBC'
        alternate='The Game Boy Color version is a different game: players rotate tiles to complete picture puzzles instead of exploring the original PlayStation levels.'
        raw=('<html><title>'+heading+'</title><body><h1>'+heading+'</h1><p>'+dated+'</p><p>Platforms</p><p>GBC</p><p>'+alternate+'</p><p>'+'The published review records the released product and compares actual original player activities with the separate handheld game. '*15+'</p></body></html>').encode()
        path=Path(directory.name)/'source.html';path.write_bytes(raw);page=Q.extract_supplemental_html(raw);url='https://www.gamespot.com/reviews/example-handheld/'
        block={'metadataOnly':True,'sourceLicense':RIGHTS,'kind':'published-review','product':{'name':'Example','year':2000,'platforms':['Game Boy Color']},'basis':'Exact released handheld title, device and own dated review.',
            'sourceId':Q.digest(url)[:24],'sourceUrl':url,'finalUrl':url,'fetchedAt':'2026-01-01T00:00:00Z','rawFile':str(path.relative_to(ROOT)),
            'rawSha256':__import__('hashlib').sha256(raw).hexdigest(),'textSha256':Q.digest(page['text']),'title':page['title'],'extractionVersion':'visible-html-v2',
            'titleQuote':heading,'hardwareQuote':hardware_quote,'datedReleaseQuote':dated}
        primary=article_sections([block],game,Q);self.assertIsNotNone(primary);label=next(iter(primary));text=primary[label];start=text.index(alternate)
        reference={'section':label,'sectionSha256':Q.digest(text),'start':start,'end':start+len(alternate),'excerpt':alternate}
        ev=scope['selectedScopeEvidence'];scope['sourceMethod']=S.METHOD_V3;ev['primaryEvidenceSources']=[block]
        genre='Infobox video game.genre';genre_text=S.selected_texts(data,box,Q)[genre]
        ev['genrePartition']={'sourceValues':['Action'],'sourceTerms':['Action'],'retained':[{'sourceTerm':'Action','genre':'Action','support':{'section':genre,'sectionSha256':Q.digest(genre_text),'start':0,'end':len(genre_text),'excerpt':genre_text}}],'excluded':[]}
        ev['excludedBuilds'][0]['gameplayEvidence']=[reference];ev['excludedBuilds'][0]['contrastEvidence']=ev['originalGameplay']+[reference]
        oldfacts=json.loads((ROOT/ev['semanticReviews']['proposal']['jobPath']/'input.json').read_text())[0]
        facts={**oldfacts,'primaryEvidenceSources':[block],'sourceGenreTerms':['Action'],'sections':{**oldfacts['sections'],**primary}}
        proposal={'status':'ready','basis':scope['basis'],'platforms':scope['platforms'],**S.proposal_evidence(ev),'concerns':[]}
        first=self.archive_source_review('proposal-v3',facts,proposal)
        checked={**facts,'completeRevisionWikitext':data['revisionWikitext'],'proposal':{'id':game['id'],'name':game['name'],**proposal}}
        verdict={'status':'approved','basis':'The complete published handheld review explicitly establishes incompatible picture puzzles and preserves all original identity and credit facts.','concerns':[]}
        ev['semanticReviews']={'proposal':first,'skeptic':self.archive_source_review('skeptic-v3',checked,verdict)}
        entry=document['entries'][0];entry['evidence']=[scope]
        for field,part in ev['companyPartitions'].items():
            entry['evidence'].append({'field':field,'kind':'original-product-company-scope-review','sourceMethod':S.METHOD_V3,'metadataOnly':True,
                'sourceUrl':data['sourceUrl'],'sourceRevision':123,'sourceSha256':data['revisionWikitextSha256'],'fieldSha256':Q.digest(box[field]),
                'section':'Infobox video game.'+field,'sectionSha256':Q.digest(box[field]),'rawField':box[field],'excerpt':box[field],'excerptVerified':True,**Q.LICENSE,
                'sourceValues':part['sourceValues'],'selectedPartition':part,'originalProductScopeSha256':Q.original_product_scope_fingerprint(scope),'basis':scope['basis']})
        part=ev['genrePartition'];entry['expectedFields']['genres']=None;entry['fields']['genres']=['Action']
        entry['evidence'].append({'field':'genres','kind':'original-product-genre-scope-review','sourceMethod':S.METHOD_V3,'metadataOnly':True,
            'sourceUrl':data['sourceUrl'],'sourceRevision':123,'sourceSha256':data['revisionWikitextSha256'],'fieldSha256':Q.digest(box['genre']),
            'section':'Infobox video game.genre','sectionSha256':Q.digest(box['genre']),'rawField':box['genre'],'excerpt':box['genre'],'excerptVerified':True,**Q.LICENSE,
            'sourceValues':part['sourceValues'],'selectedPartition':part,'originalProductScopeSha256':Q.original_product_scope_fingerprint(scope),'basis':scope['basis']})
        original={'id':game['id'],'name':game['name'],'year':game['year'],'description':game['description'],'externalIds':game['externalIds'],'platforms':['PlayStation','Game Boy Color'],'developer':'Studio One, Studio Two','publisher':'Publisher'}
        apply_console_metadata_reviews([original],document);hardware=Q.source_hardware_review(data,original,box,document)
        return original,data,box,scope,hardware,source,document

    def test_acquired_counterpart_context_has_two_separate_v3_reviews(self):
        game,data,box,scope,hardware,source,document=self.make_v3()
        self.assertEqual(hardware['holds'],[])
        self.assertTrue(SA.verify(game,source,hardware,data,box,A.classify_platforms,A.supplemental_hardware_statement,A))
        self.assertTrue(A.verified_original_product_scope(game,source,hardware,document,wiki=data))
        self.assertTrue(all(value['sourceUrl']==data['sourceUrl']for value in S.original_gameplay_passages(data,hardware,Q)))
        result=S.genre_credit(game,data,box['genre'],Q.field_values(box['genre'])[0],Q.applied_field_review(game,'genres',document),hardware,Q)
        self.assertIsNotNone(result)
        from unittest.mock import patch
        with patch.object(A,'frozen_article',return_value=data):
            self.assertTrue(A.original_genre_scope_valid(game,source,hardware,{'values':result[0]},result[1][0],document))

    def test_primary_artifact_frame_and_receipt_mutations_fail_both_replays(self):
        for mutation in ('raw','title','hardware','date','rights','metadata-role','missing-parent-context','old-protocol','extraction'):
            game,data,box,scope,hardware,source,document=self.make_v3();ev=scope['selectedScopeEvidence'];block=ev['primaryEvidenceSources'][0]
            if mutation=='raw':block['rawSha256']='0'*64
            if mutation=='title':block['titleQuote']='Example Sequel Review'
            if mutation=='hardware':block['product']['platforms']=['Nintendo DS']
            if mutation=='date':block['datedReleaseQuote']='By Reviewer on June 2, 2027'
            if mutation=='rights':block['sourceLicense']='CC BY-SA 4.0'
            if mutation=='metadata-role':block['metadataOnly']=False
            if mutation=='missing-parent-context':ev.pop('primaryEvidenceSources')
            if mutation=='old-protocol':ev['semanticReviews']['skeptic']['protocol']='skeptic-v1'
            if mutation=='extraction':block['extractionVersion']='unrecorded-copy'
            changed={**hardware,'originalProductScopeReview':{**scope,'excludedSourcePlatforms':['Game Boy Color']}}
            with self.subTest(mutation=mutation):
                self.assertIsNone(S.replay(scope,game,data,box,hardware,Q))
                self.assertFalse(SA.verify(game,source,changed,data,box,A.classify_platforms,A.supplemental_hardware_statement,A))

    def test_genre_partition_preserves_every_source_term_without_invention(self):
        for mutation in ('missing-term','duplicate-term','invented-genre','wrong-original-hardware'):
            game,data,box,scope,hardware,source,document=self.make_v3()
            part=scope['selectedScopeEvidence']['genrePartition']
            if mutation=='missing-term':part['retained']=[]
            if mutation=='duplicate-term':part['retained'].append(copy.deepcopy(part['retained'][0]))
            if mutation=='invented-genre':part['retained'][0]['genre']='Action-adventure'
            if mutation=='wrong-original-hardware':game['platforms']=['Game Boy Color']
            primary=S.selected_texts(data,box,Q)
            if mutation!='wrong-original-hardware':
                self.assertFalse(S.genre_partition_valid(scope,box,game,Q,primary))
            changed={**hardware,'originalProductScopeReview':{**scope,'excludedSourcePlatforms':['Game Boy Color']}}
            with self.subTest(mutation=mutation):
                self.assertIsNone(S.replay(scope,game,data,box,hardware,Q))
                self.assertFalse(SA.verify(game,source,changed,data,box,A.classify_platforms,A.supplemental_hardware_statement,A))

    def test_dated_worthplaying_own_review_heading_is_exactly_device_scoped(self):
        from console_selected_primary import article_sections
        from console_selected_primary_audit import article_sections as independent
        import hashlib
        game,data,box,scope,hardware,source,document=self.make_v3()
        block=copy.deepcopy(scope['selectedScopeEvidence']['primaryEvidenceSources'][0])
        path=ROOT/block['rawFile'];heading="NDS Review - 'Example'";dated='by Reviewer on Jun. 2, 2000 @ 3:20 a.m. PST'
        raw=('<html><head><title>Worthplaying | '+heading+'</title></head><body><h1>'+heading+'</h1><h2>'+dated+'</h2><p>'+'This complete published review describes the actual released handheld game and its player activities with clear product identity. '*20+'</p></body></html>').encode()
        path.write_bytes(raw);page=Q.extract_supplemental_html(raw);url='https://worthplaying.com/article/2000/6/2/reviews/example/'
        block.update(sourceUrl=url,finalUrl=url,sourceId=Q.digest(url)[:24],rawSha256=hashlib.sha256(raw).hexdigest(),textSha256=Q.digest(page['text']),title=page['title'],titleQuote=heading,hardwareQuote=heading,datedReleaseQuote=dated)
        block['product']['platforms']=['Nintendo DS']
        self.assertIsNotNone(article_sections([block],game,Q));self.assertEqual(article_sections([block],game,Q),independent([block],game,A))
        for field,value in [('titleQuote',"NDS Review - 'Example Sequel'"),('hardwareQuote','NDS'),('datedReleaseQuote','by Reviewer on Jun. 2, 2027 @ 3:20 a.m. PST')]:
            bad=copy.deepcopy(block);bad[field]=value
            self.assertIsNone(article_sections([bad],game,Q));self.assertIsNone(independent([bad],game,A))
        bad=copy.deepcopy(block);bad['product']['platforms']=['Wii']
        self.assertIsNone(article_sections([bad],game,Q));self.assertIsNone(independent([bad],game,A))
        # A dated reader comment cannot become an own review publication date.
        altered=raw.replace(('<h2>'+dated+'</h2>').encode(),('<h2>Comments</h2><p>'+dated+'</p>').encode());path.write_bytes(altered);page=Q.extract_supplemental_html(altered)
        block.update(rawSha256=hashlib.sha256(altered).hexdigest(),textSha256=Q.digest(page['text']))
        self.assertIsNone(article_sections([block],game,Q));self.assertIsNone(independent([block],game,A))

    def test_unstripped_foreign_hardware_genre_is_not_an_original_genre(self):
        game,data,box,scope,hardware,source,document=self.make_v3()
        raw='[[Action]] (Nintendo DS)';box['genre']=raw;values=Q.field_values(raw)[0];text='\n'.join(values);section='Infobox video game.genre'
        scope['selectedScopeEvidence']['genrePartition']={'sourceValues':values,'sourceTerms':values,'retained':[{'sourceTerm':values[0],'genre':values[0],'support':{'section':section,'sectionSha256':Q.digest(text),'start':0,'end':len(text),'excerpt':text}}],'excluded':[]}
        self.assertFalse(S.genre_partition_valid(scope,box,game,Q,{section:text}))


if __name__ == '__main__':
    unittest.main()
