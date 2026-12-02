#!/usr/bin/env python3
"""Acceptance checks catch metadata regressions without a network dependency."""
import copy
import importlib.util
import json
import tempfile
from unittest.mock import patch
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("console3audit", ROOT / "scripts/audit-console-expansion-3.py")
AUDIT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(AUDIT)


def fixture():
    url = "https://en.wikipedia.org/wiki/Fixture_Quest"
    proof = {"sourceUrl": url, "sourceRevision": 123, "sourceSha256": "a" * 64,
             "section": "Gameplay", "basis": "explicit-source-assertion", "sourceLicense": "CC BY-SA 4.0"}
    game = {"id": "wikidata-Q42", "name": "Fixture Quest", "year": 1998, "steamId": None,
            "externalIds": {"wikidata": "Q42", "igdbSlug": "fixture-quest"},
            "platforms": ["PlayStation"], "genres": ["Puzzle"], "tags": ["Puzzle", "Singleplayer"],
            "developer": "Fixture Studio", "publisher": "Fixture Publisher", "description": "Players solve spatial puzzles.",
            "positive": None, "negative": None, "reviewCount": None, "rating": None,
            "cover": "https://upload.wikimedia.org/example.jpg",
            "descriptionSource": {"url": url, "revisionId": 123, "license": "CC BY-SA 4.0",
                                  "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/"},
            "artworkSource": {"url": url, "fileUrl": "https://en.wikipedia.org/wiki/File:Fixture.jpg", "rights": "File rationale"},
            "platformReview": {"sourceUrl": url, "revisionId": 123,
                               "infobox": {"found": True, "raw": "[[PlayStation]]", "pcOrMobileIndicators": []},
                               "articlePortIndicators": [], "sourcePlatformClassification": {
                                   "nonConsoleIndicators": [], "unresolvedPlatformTokens": []}}}
    release_source = {"sourceUrl": url, "revisionId": 123, "sourceSha256": "a" * 64, "basis": "Exact released product"}
    game["identityReview"] = {**release_source, "name": game["name"]}
    game["yearReview"] = {**release_source, "year": 1998}
    game["platformReview"]["releaseEvidence"] = [{**release_source, "platform": "PlayStation", "releaseDate": "1998-02-10",
                                                  "precision": "day", "releaseFieldSha256": "b" * 64}]
    quality = {"gameId": game["id"], "name": game["name"], "year": 1998,
               "sourceDescriptionSha256": AUDIT.digest(game["description"]),
               "sourceIdentity": {"wikidata": "Q42", "sourceUrl": url, "sourceRevision": 123, "revisionWikitextSha256": "a" * 64},
               "quality": {"readyForAuthoring": True, "holds": []},
               "reviewedGameplay": {"status": "ready"},
               "tagEvidence": [{**proof, "tag": "Puzzle"}], "playFacts": [],
               "objectiveEvidence": [proof], "modes": [{**proof, "tag": "Singleplayer"}],
               "associatedFields": {field: {"values": [value], "status": "established", "evidence": [proof]}
                                    for field, value in (("developer", "Fixture Studio"), ("publisher", "Fixture Publisher"), ("genre", "Puzzle"))}}
    quality["associatedFields"]["franchise"] = {"values": [], "evidence": [], "status": "not-established"}
    quality['sourceHardwareReview'] = {'status':'no-selected-source-contradiction','holds':[],
        'sourcePlatforms':['PlayStation'],'sourceInitialReleaseYear':1998,'sourceReleaseStatus':None,
        'evidence':[{**proof,'section':'Infobox video game.platforms','fieldSha256':'c'*64}]}
    game['metadataQuality'] = {'version':1,'status':'ready','recordId':game['id'],
                               'sourceDescriptionSha256':AUDIT.digest(game['description'])}
    return game, quality


def audit(game, quality):
    return AUDIT.audit_cohort([game], [], [quality], [{"id": game["id"], "description": "An authored useful summary."}], minimum=1)


def manual_supplement(root, game, raw, extracted, **extra):
    artifact = root / '.cache/console-expansion-3/supplemental/raw/fixture'
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_bytes(raw)
    entry = {'id':game['id'],'name':game['name'],'year':game['year'],
        'sourceDescriptionSha256':AUDIT.digest(game['description']),'sourceId':'manual-fixture',
        'sourceUrl':'https://review.example/fixture','finalUrl':'https://review.example/fixture',
        'title':extracted['title'],'kind':'official-manual','fetchedAt':'2026-11-20T00:00:00Z',
        'rawFile':str(artifact.relative_to(root)),'rawSha256':__import__('hashlib').sha256(raw).hexdigest(),
        'textSha256':AUDIT.digest(extracted['text']),'extractionVersion':'visible-html-v2',
        'scope':'gameplay-and-objective','origin':'manual-source-review',
        'identity':{'status':'exact-product','canonicalTitle':game['name'],'titleQuote':game['name'],
                    'platforms':['PlayStation'],'platformQuote':'For PlayStation',
                    'basis':'Exact original product instructions.','reviewedAt':'2026-11-20','productScope':'base-game'}, **extra}
    return {**entry,'text':extracted['text']}


def supplement_documents(record):
    entry = {key:value for key,value in record.items() if key != 'text'}
    scope = entry.get('editorialScope')
    text = record['text'][scope['start']:scope['end']] if scope else record['text']
    claim = {key:entry[key] for key in ('sourceId','sourceUrl','finalUrl','rawSha256','scope','origin')}
    claim.update(sourceKind='supplemental-'+entry['kind'],textSha256=AUDIT.digest(text),
        extractedFullTextSha256=entry['textSha256'],objectiveOnly=entry['scope']=='objective-only',
        manifestEntrySha256=AUDIT.record_digest(entry),reviewFile='scripts/console-supplemental-sources.json')
    claim.update({key:entry['identity'][key] for key in ('titlePageNumber','titlePageTextSha256','observedTitleAlias','reviewedTitleAlias') if key in entry['identity']})
    if scope: claim['editorialScope'] = copy.deepcopy(scope)
    if entry.get('artifactKind'): claim['artifactKind'] = entry['artifactKind']
    return {'eligibleSupplementalSources':[claim]}, {'version':1,'entries':[entry]}, {'version':1,'entries':[record]}


class CohortAuditTests(unittest.TestCase):
    def test_independent_primary_company_override_requires_original_official_card_and_ledger(self):
        game,review=fixture();game['publisher']='Original Publisher';source=review['sourceIdentity']
        raw='Wrong Publisher (PlayStation)<br>Other Publisher (Nintendo DS)';text='Publisher\nOriginal Publisher\nRelease date: 1998\n'
        primary={'supplementalSourceId':'official','sourceUrl':'https://publisher.example/original','sourceSha256':'b'*64,
            'manifestEntrySha256':'c'*64,'sourceTextSha256':AUDIT.digest(text),'platforms':['PlayStation'],
            'sourceMetadataLabel':'Publisher','sourceMetadataValue':'Original Publisher','excerpt':'Publisher\nOriginal Publisher',
            'releaseYearQuote':'Release date: 1998'}
        raw_proof={'field':'publisher','kind':'primary-product-company-field-review','metadataOnly':True,
            'sourceUrl':source['sourceUrl'],'sourceRevision':source['sourceRevision'],'sourceSha256':source['revisionWikitextSha256'],
            'fieldSha256':AUDIT.digest(raw),'sourceValues':['Wrong Publisher (PlayStation)','Other Publisher (Nintendo DS)'],
            'companies':['Original Publisher'],'regionalScope':'Europe','scopeBasis':'Original released manufacturer credit.',
            'primaryEvidence':primary}
        entry={'id':game['id'],'name':game['name'],'year':game['year'],'sourceDescriptionSha256':AUDIT.digest(game['description']),
            'expectedFields':{'publisher':'Wrong Publisher, Other Publisher'},'fields':{'publisher':'Original Publisher'},'evidence':[raw_proof]}
        game['consoleMetadataReview']={'reviewFile':'scripts/console-metadata-reviews.json','entryId':game['id'],
            'sourceDescriptionSha256':entry['sourceDescriptionSha256'],'originalIdentity':{'name':game['name'],'year':game['year']},
            'originalFields':entry['expectedFields']}
        proof={**raw_proof,'section':'Manual field review.publisher','manualReview':True,'reviewFile':'scripts/console-metadata-reviews.json',
            'reviewEntryId':game['id'],'reviewEntrySha256':AUDIT.record_digest(entry),'sourceDescriptionSha256':entry['sourceDescriptionSha256']}
        resolved={'official':{'claim':{'manifestEntrySha256':'c'*64,'platformScope':['PlayStation']},
            'entry':{'kind':'official-product','sourceUrl':primary['sourceUrl'],'rawSha256':'b'*64,'textSha256':AUDIT.digest(text)},'fullText':text}}
        def check(value=proof,sources=resolved,ledger=entry):
            with patch.object(AUDIT,'frozen_article',return_value={'revisionWikitext':'frozen'}), \
                    patch.object(AUDIT,'snapshot_game_boxes',return_value=[{'publisher':raw}]):
                return AUDIT.primary_company_override_valid(game,source,'publisher',{'values':['Original Publisher']},value,sources,{'entries':[ledger]})
        self.assertTrue(check())
        for changed in ('field','year','region','manifest','ledger','hardware'):
            invalid=copy.deepcopy(proof)
            if changed=='field':invalid['fieldSha256']='d'*64
            if changed=='year':invalid['primaryEvidence']['releaseYearQuote']='Release date: 2007'
            if changed=='region':invalid['regionalScope']=''
            if changed=='manifest':invalid['primaryEvidence']['manifestEntrySha256']='d'*64
            if changed=='ledger':invalid['reviewEntrySha256']='d'*64
            if changed=='hardware':invalid['primaryEvidence']['platforms']=['Nintendo DS']
            with self.subTest(changed=changed):self.assertFalse(check(invalid))
        self.assertFalse(check(sources={'official':{**resolved['official'],'entry':{**resolved['official']['entry'],'kind':'published-review'}}}))

    def test_metadata_only_adaptation_acquisition_cannot_enter_gameplay_allowlist(self):
        import console_metadata_quality as quality_module
        game,review=fixture()
        raw=('<title>Fixture Quest</title><h1>Fixture Quest</h1><p>For PlayStation</p><p>'+('Players collect keys and solve spatial puzzles in the released game. '*12)+'</p>').encode()
        extracted=quality_module.extract_supplemental_html(raw)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);record=manual_supplement(root,game,raw,extracted,scope='metadata-only')
            record['identity']['productScope']='distinct-hardware-adaptation'
            allowed,manifest,cached=supplement_documents(record)
            allowed['sourceIdentity']=review['sourceIdentity'];allowed['eligibleSupplementalSources'][0].update(metadataOnly=True,productScope='distinct-hardware-adaptation')
            self.assertTrue(AUDIT.supplemental_source_errors(game,allowed,manifest,cached,root)[0])
            errors,resolved=AUDIT.supplemental_source_errors(game,allowed,manifest,cached,root,include_metadata_only=True)
            self.assertFalse(errors);self.assertEqual(len(resolved),1)
            record['identity']['productScope']='base-game';allowed,manifest,cached=supplement_documents(record)
            allowed['sourceIdentity']=review['sourceIdentity'];allowed['eligibleSupplementalSources'][0].update(metadataOnly=True,productScope='base-game')
            self.assertTrue(AUDIT.supplemental_source_errors(game,allowed,manifest,cached,root,include_metadata_only=True)[0])

    def test_independent_company_partition_requires_applied_ledger_and_official_credit(self):
        game, review = fixture();game['developer']='Original Studio'
        source = review['sourceIdentity'];raw='Original Studio (PlayStation)<br>Remake Studio (Nintendo DS)'
        scope = {'platforms':['PlayStation'],'effectivePlatforms':['PlayStation'],'excludedReleases':[{'name':'Fixture Quest DS'}]}
        fingerprint = AUDIT.record_digest({key:scope.get(key) for key in ('sourceUrl','sourceRevision','sourceSha256',
            'platformFieldSha256','releaseFieldSha256','platforms','originalSources','excludedReleases','basis','originalProductIdentity','adaptationRelationship')})
        text='Developer\nOriginal Studio\n';info={'values':['Original Studio']}
        primary={'supplementalSourceId':'official','sourceUrl':'https://publisher.example/original','sourceSha256':'b'*64,
            'manifestEntrySha256':'c'*64,'sourceTextSha256':AUDIT.digest(text),'platforms':['PlayStation'],
            'sourceMetadataLabel':'Developer','sourceMetadataValue':'Original Studio','excerpt':text.strip()}
        raw_proof={'field':'developer','kind':'original-product-company-scope-review','metadataOnly':True,
            'sourceUrl':source['sourceUrl'],'sourceRevision':source['sourceRevision'],'sourceSha256':source['revisionWikitextSha256'],
            'fieldSha256':AUDIT.digest(raw),'originalProductScopeSha256':fingerprint,'sourceValues':['Original Studio (PlayStation)','Remake Studio (Nintendo DS)'],
            'retainedValues':[{'sourceValue':'Original Studio (PlayStation)','company':'Original Studio','primaryEvidence':primary}],
            'excludedValues':[{'sourceValue':'Remake Studio (Nintendo DS)','releaseName':'Fixture Quest DS'}],'basis':'Explicit scoped original credit.'}
        entry={'id':game['id'],'expectedFields':{'developer':'Original Studio, Remake Studio'},'fields':{'developer':'Original Studio'},'evidence':[raw_proof]}
        game['consoleMetadataReview']={'reviewFile':'scripts/console-metadata-reviews.json','originalFields':entry['expectedFields']}
        proof={**raw_proof,'section':'Manual field review.developer','manualReview':True,'reviewFile':'scripts/console-metadata-reviews.json',
            'reviewEntryId':game['id'],'reviewEntrySha256':AUDIT.record_digest(entry),'sourceDescriptionSha256':AUDIT.digest(game['description'])}
        resolved={'official':{'claim':{'manifestEntrySha256':'c'*64,'platformScope':['PlayStation']},
            'entry':{'kind':'official-product','sourceUrl':primary['sourceUrl'],'rawSha256':'b'*64,'textSha256':AUDIT.digest(text)},'fullText':text}}
        def check(value=proof, sources=resolved, ledger=entry):
            with patch.object(AUDIT,'verified_original_product_scope',return_value=True), \
                    patch.object(AUDIT,'frozen_article',return_value={'revisionWikitext':'frozen'}), \
                    patch.object(AUDIT,'snapshot_game_boxes',return_value=[{'developer':raw}]):
                return AUDIT.original_company_scope_valid(game,source,{'originalProductScopeReview':scope},'developer',info,value,sources,{'version':1,'entries':[ledger]})
        self.assertTrue(check())
        for changed in ('role','field','scope','partition','ledger','source'):
            invalid=copy.deepcopy(proof)
            if changed=='role':invalid['retainedValues'][0]['primaryEvidence']['sourceMetadataValue']='Remake Studio'
            if changed=='field':invalid['fieldSha256']='d'*64
            if changed=='scope':invalid['originalProductScopeSha256']='d'*64
            if changed=='partition':invalid['excludedValues']=[]
            if changed=='ledger':invalid['reviewEntrySha256']='d'*64
            if changed=='source':invalid['retainedValues'][0]['primaryEvidence']['manifestEntrySha256']='d'*64
            with self.subTest(changed=changed):self.assertFalse(check(invalid))
        self.assertFalse(check(sources={'official':{**resolved['official'],'entry':{**resolved['official']['entry'],'kind':'wikipedia-infobox'}}}))

    def test_independent_adaptation_scope_rechecks_primary_roles_dates_and_comparison(self):
        game, review = fixture()
        source = review['sourceIdentity']
        quote = 'For PlayStation and Game Boy Color, these are completely different games.'
        resolved, identities = {}, []
        for source_id, platforms, developer in [('original',['PlayStation'],'Original Studio'),('adaptation',['Game Boy Color'],'Portable Studio')]:
            text = 'Developer\n'+developer+'\nRelease date: 1998\n'+quote
            resolved[source_id] = {'claim':{'manifestEntrySha256':'b'*64,'platformScope':platforms},
                'entry':{'kind':'published-review','sourceUrl':'https://review.example/'+source_id,'rawSha256':'a'*64,'textSha256':AUDIT.digest(text),
                    'identity':{'productScope':'original-product-metadata' if source_id=='original' else 'distinct-hardware-adaptation'}},
                'text':text,'fullText':text}
            identities.append({'name':game['name'],'year':1998,'developer':developer,'platforms':platforms,'identitySources':[{
                'sourceId':source_id,'sourceUrl':'https://review.example/'+source_id,'rawSha256':'a'*64,'textSha256':AUDIT.digest(text),
                'manifestEntrySha256':'b'*64,'platforms':platforms,'developerQuote':'Developer\n'+developer,'releaseYearQuote':'Release date: 1998'}]})
        scope = {'platforms':['PlayStation'],'releaseFieldSha256':AUDIT.digest('1998'),
            'metadataOnlyIdentitySources':[{'sourceId':'original'},{'sourceId':'adaptation'}],
            'originalProductIdentity':identities[0],
            'excludedReleases':[{'name':game['name'],'platforms':['Game Boy Color'],'relationship':'separate-adaptation','productIdentity':identities[1]}],
            'adaptationRelationship':{'sourceId':'original','sourceUrl':'https://review.example/original','rawSha256':'a'*64,
                'manifestEntrySha256':'b'*64,'excerpt':quote,'originalPlatforms':['PlayStation'],'adaptationPlatforms':['Game Boy Color']}}
        hardware = {'originalProductScopeReview':scope,'sourceConsolePlatforms':['PlayStation','Game Boy Color']}
        def check(value=hardware, sources=resolved):
            with patch.object(AUDIT,'supplemental_source_errors',return_value=([],sources)), \
                    patch.object(AUDIT,'snapshot_game_boxes',return_value=[{'released':'1998'}]):
                return AUDIT.verified_adaptation_identities(game,source,value,{})
        self.assertTrue(check())
        for changed in ('developer','year','relationship','source','coverage'):
            invalid = copy.deepcopy(hardware);s=invalid['originalProductScopeReview']
            if changed == 'developer':s['excludedReleases'][0]['productIdentity']['developer'] = 'Original Studio'
            if changed == 'year':s['originalProductIdentity']['identitySources'][0]['releaseYearQuote'] = ''
            if changed == 'relationship':s['adaptationRelationship']['excerpt'] = 'Different developers.'
            if changed == 'source':s['adaptationRelationship']['rawSha256'] = 'c'*64
            if changed == 'coverage':s['excludedReleases'][0]['productIdentity']['identitySources'][0]['platforms'] = ['Nintendo DS']
            with self.subTest(changed=changed):self.assertFalse(check(invalid))
        self.assertFalse(check(sources={}))

    def test_core_classification_replays_selected_visible_genre_and_own_assertion(self):
        import console_metadata_quality as quality_module
        game, review = fixture()
        game['genres'] = ['Platform Fighter', 'Fighting']
        game['tags'] = ['Platform Fighter', 'Platformer', 'Fighting', 'Singleplayer']
        for genre, text in [('[[Platform fighter]]', 'Players fight for control of the arena.'),
                            ('Fighting', 'Fixture Quest is a platform fighter for up to eight players.')]:
            raw = ('{{Infobox video game|title=Fixture Quest|released=1998|genre=' + genre + '}}\n'
                   "'''Fixture Quest''' is a fighting game.\n== Gameplay ==\n" + text)
            wiki = {'wikidataId':'Q42','sourceUrl':review['sourceIdentity']['sourceUrl'],
                    'lastRevisionId':123,'revisionWikitext':raw,'revisionWikitextSha256':AUDIT.digest(raw)}
            review['sourceIdentity']['revisionWikitextSha256'] = AUDIT.digest(raw)
            box = AUDIT.snapshot_game_boxes(wiki)[0]
            review['tagEvidence'] = quality_module.platform_fighter_classification(
                game, wiki, box, quality_module.source_passages(wiki))
            review['associatedFields']['genre']['values'] = ['Platform Fighter', 'Fighting']
            with patch.object(AUDIT, 'frozen_article', return_value=wiki):
                self.assertEqual(AUDIT.core_classification_errors(game, review), [])
                for field, value in [('sourceSha256','b'*64), ('matchEnd',1),
                                     ('taxonomyRelationship','unverified-parent'), ('taxonomyRole','other')]:
                    altered = copy.deepcopy(review)
                    altered['tagEvidence'][0][field] = value
                    self.assertTrue(AUDIT.core_classification_errors(game, altered), field)
                altered = copy.deepcopy(review); altered['tagEvidence'].pop()
                self.assertTrue(AUDIT.core_classification_errors(game, altered))
                altered = copy.deepcopy(game); altered['tags'] = ['Singleplayer'] + game['tags']
                self.assertTrue(AUDIT.core_classification_errors(altered, review))

    def test_core_classification_rejects_comparisons_hidden_targets_and_scoped_assertions(self):
        import console_metadata_quality as quality_module
        game, review = fixture()
        game.update(genres=['Platform Fighter'],tags=['Platform Fighter','Platformer','Fighting'])
        review['associatedFields']['genre']['values'] = ['Platform Fighter']
        for genre, text in [('Fighting','Fixture Quest is a platform fighter for Wii only.'),
                ('Fighting','Fixture Quest is a platform fighter for its optional Challenge mode.'),
                ('Fighting','Fixture Quest is a platform fighter, but only in the sequel.'),
                ('Fighting','Another Game is a platform fighter.'),
                ('Fighting','Fixture Quest is not a platform fighter.'),
                ('Fighting','Fixture Quest plays like a platform fighter.'),
                ('[[Platform fighter|Fighting]]','Players fight for control of the arena.')]:
            raw = ('{{Infobox video game|title=Fixture Quest|released=1998|genre=' + genre + '}}\n'
                   "'''Fixture Quest''' is a fighting game.\n== Gameplay ==\n" + text)
            wiki = {'wikidataId':'Q42','sourceUrl':review['sourceIdentity']['sourceUrl'],
                    'lastRevisionId':123,'revisionWikitext':raw,'revisionWikitextSha256':AUDIT.digest(raw)}
            review['sourceIdentity']['revisionWikitextSha256'] = AUDIT.digest(raw)
            part = next(p for p in quality_module.source_passages(wiki) if p['section']=='Gameplay')
            prefix = text.split(' for ',1)[0].split(', but ',1)[0]
            fake = {**quality_module.proof(part,0,len(prefix),'explicit-own-platform-fighter-classification'),
                    'sourceKind':'wikipedia-gameplay','sourceClassification':'Platform Fighter'}
            if genre.startswith('[['):
                fake.update(section='Infobox video game.genre',sourceKind='wikipedia-infobox-genre',
                    excerpt='Platform fighter',matchStart=0,matchEnd=16,
                    sectionSha256=AUDIT.digest('Platform fighter'),fieldSha256=AUDIT.digest(genre))
            review['tagEvidence'] = [{**fake,'tag':tag,'taxonomyRole':role,
                'taxonomyRelationship':'exact-source-classification' if role=='classification' else 'parent-of-platform-fighter'}
                for tag,role in [('Platform Fighter','classification'),('Platformer','parent'),('Fighting','parent')]]
            with self.subTest(text=text,genre=genre), patch.object(AUDIT,'frozen_article',return_value=wiki):
                self.assertTrue(AUDIT.core_classification_errors(game,review))

    def test_automatic_quality_alone_is_not_a_completed_gameplay_review(self):
        game, quality = fixture()
        quality.pop('reviewedGameplay')
        self.assertIn(game['id'] + ': missing complete gameplay source review',
                      AUDIT.check_quality(game, quality))

    def test_company_metadata_uses_full_role_line_but_never_gameplay_scope(self):
        game, quality = fixture()
        source = quality['sourceIdentity']
        game['developer'] = 'Fixture Studio, Port Studio (Wii)'
        raw_field = '[[Fixture Studio]]'
        proof = {'field':'developer','kind':'additional-platform-company-credit','metadataOnly':True,
            'sourceKind':'supplemental-metadata-company-credit','sourceUrl':'https://official.example/fixture',
            'sourceSha256':'b'*64,'sourceTextSha256':AUDIT.digest('Developer\nFixture Studio, Port Studio'),
            'sectionSha256':AUDIT.digest('Developer\nFixture Studio, Port Studio'),
            'section':'Supplemental metadata: port / developer','sourceField':'Supplemental metadata: port / developer',
            'sourceMetadataLabel':'Developer','sourceMetadataValue':'Fixture Studio, Port Studio',
            'sourceCompanies':['Fixture Studio','Port Studio'],'additionalCompanies':[{'name':'Port Studio','platforms':['Wii']}],
            'excerpt':'Developer\nFixture Studio, Port Studio','selectedSourceUrl':source['sourceUrl'],
            'selectedSourceRevision':source['sourceRevision'],'selectedSourceSha256':source['revisionWikitextSha256'],
            'selectedSourceFieldSha256':AUDIT.digest(raw_field),'supplementalSourceId':'port','sourceAcquisitionId':'port',
            'manifestEntrySha256':'c'*64,'sourceLicense':'Rights remain with the original publisher.',
            'sourceArtifactKind':'original-html','platformScope':['Wii'],'reviewedScopeBasis':'Own Wii product specifications.'}
        entry = {'id':game['id'],'name':game['name'],'year':game['year'],'sourceDescriptionSha256':AUDIT.digest(game['description']),
            'expectedFields':{'developer':'Fixture Studio'},'fields':{'developer':game['developer']},'evidence':[copy.deepcopy(proof)]}
        game['consoleMetadataReview'] = {'entryId':game['id'],'reviewFile':'scripts/console-metadata-reviews.json',
            'sourceDescriptionSha256':entry['sourceDescriptionSha256'],'originalIdentity':{'name':game['name'],'year':game['year']},
            'originalFields':entry['expectedFields']}
        proof.update(reviewFile='scripts/console-metadata-reviews.json',reviewEntryId=game['id'],manualReview=True,
            sourceDescriptionSha256=entry['sourceDescriptionSha256'],reviewEntrySha256=AUDIT.record_digest(entry))
        resolved = {'port':{'entry':{'kind':'official-product','sourceUrl':proof['sourceUrl'],'rawSha256':'b'*64,
            'textSha256':proof['sourceTextSha256']},'claim':{'manifestEntrySha256':'c'*64,'platformScope':['Wii'],
            'reviewedScopeBasis':proof['reviewedScopeBasis'],'artifactKind':'original-html'},'fullText':proof['excerpt'],
            'text':'An editorial gameplay slice deliberately omitting product specifications.'}}
        info = {'values':['Fixture Studio','Port Studio (Wii)']};ledger={'version':1,'entries':[entry]}
        with patch.object(AUDIT,'frozen_article',return_value={'raw':'snapshot'}), \
                patch.object(AUDIT,'snapshot_game_boxes',return_value=[{'developer':raw_field}]):
            self.assertTrue(AUDIT.supplemental_company_credit_valid(game,source,'developer',info,proof,resolved,ledger))
            for key,value in [('metadataOnly',False),('sourceMetadataLabel','Publisher'),('reviewEntrySha256','d'*64),
                    ('selectedSourceFieldSha256','d'*64),('sourceTextSha256','d'*64),
                    ('additionalCompanies',[{'name':'Port Studio','platforms':['PlayStation']}])]:
                invalid=copy.deepcopy(proof);invalid[key]=value
                self.assertFalse(AUDIT.supplemental_company_credit_valid(game,source,'developer',info,invalid,resolved,ledger))
            self.assertFalse(AUDIT.supplemental_proof_valid(proof,resolved))

    def test_grouped_hardware_dates_require_exact_connected_own_source_span(self):
        game, _ = fixture()
        raw = "'''PlayStation 2''', '''Xbox'''{{vgrelease|NA|June 1, 2002}}"
        scope = {'headers': ['PlayStation 2', 'Xbox'], 'platforms': ['PlayStation 2', 'Xbox'],
                 'start': 0, 'end': len(raw), 'text': raw, 'sha256': AUDIT.digest(raw), 'basis': 'Own connected labels share this date.'}
        proof = {'platform': 'Xbox', 'releaseDate': '2002-06-01', 'precision': 'day',
                 'sourceUrl': 'https://en.wikipedia.org/wiki/Fixture_Quest', 'revisionId': 123,
                 'sourceSha256': 'a' * 64, 'releaseFieldSha256': AUDIT.digest(raw), 'releaseScope': [scope]}
        with patch.object(AUDIT, 'frozen_article', return_value={'raw': 'frozen'}), \
                patch.object(AUDIT, 'snapshot_game_boxes', return_value=[{'released': raw}]):
            self.assertEqual(AUDIT.grouped_release_errors(game, proof), [])
            for field, value in [('releaseDate', '2002-06-02'), ('platform', 'GameCube')]:
                invalid = copy.deepcopy(proof); invalid[field] = value
                self.assertTrue(AUDIT.grouped_release_errors(game, invalid))
            invalid = copy.deepcopy(proof); invalid['releaseScope'][0]['sha256'] = 'b' * 64
            self.assertTrue(AUDIT.grouped_release_errors(game, invalid))
        for separator in ('<br>', ' after the original release ', ' 2001 '):
            altered = raw.replace(', ', separator)
            invalid = copy.deepcopy(proof)
            invalid['releaseFieldSha256'] = AUDIT.digest(altered)
            invalid['releaseScope'][0].update(text=altered, end=len(altered), sha256=AUDIT.digest(altered))
            with patch.object(AUDIT, 'frozen_article', return_value={'raw': 'frozen'}), \
                    patch.object(AUDIT, 'snapshot_game_boxes', return_value=[{'released': altered}]):
                self.assertTrue(AUDIT.grouped_release_errors(game, invalid))

    def test_regional_source_alias_requires_literal_own_pinned_relationship(self):
        from console_metadata_quality import extract_supplemental_html,source_passages
        game,_=fixture()
        raw=b'<html><head><title>Quest Alias review</title></head><body><h1>Quest Alias</h1><p>For PlayStation</p><p>Players solve puzzles.</p></body></html>'
        extracted=extract_supplemental_html(raw)
        wiki_raw='{{Infobox video game|title=Fixture Quest}}\nFixture Quest, known as Quest Alias in North America, is a 1998 puzzle game.'
        wiki={'title':'Fixture Quest','sourceUrl':'https://en.wikipedia.org/wiki/Fixture_Quest','lastRevisionId':123,
              'revisionWikitext':wiki_raw,'revisionWikitextSha256':AUDIT.digest(wiki_raw)}
        intro=source_passages(wiki)[0]['text']
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);wiki_path=root/'.cache/console-expansion/wikipedia/Q42.json'
            wiki_path.parent.mkdir(parents=True);wiki_path.write_text(json.dumps(wiki))
            record=manual_supplement(root,game,raw,extracted)
            record['identity'].update(titleQuote='Quest Alias',reviewedTitleAlias={'value':'Quest Alias','sourceUrl':wiki['sourceUrl'],
                'revisionId':123,'sourceSha256':AUDIT.digest(wiki_raw),'introductionSha256':AUDIT.digest(intro),'excerpt':intro})
            self.assertEqual(AUDIT.supplemental_source_errors(game,*supplement_documents(record),root)[0],[])
            for key,value in [('sourceSha256','0'*64),('revisionId',124),('excerpt','Fixture Quest'),('value','Quest Alias 2')]:
                bad=copy.deepcopy(record);bad['identity']['reviewedTitleAlias'][key]=value
                self.assertTrue(AUDIT.supplemental_source_errors(game,*supplement_documents(bad),root)[0],key)

    def test_explicit_source_title_alias_can_change_accents_only(self):
        from console_metadata_quality import extract_supplemental_html
        game,_=fixture();game['name']='Fixture Quéšt'
        raw=b'<html><head><title>Fixture Quest review</title></head><body><h1>Fixture Quest</h1><p>For PlayStation</p><p>Players solve puzzles.</p><h2>Fixture Quest 2</h2></body></html>'
        extracted=extract_supplemental_html(raw)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            record=manual_supplement(root,game,raw,extracted)
            record['identity'].update(titleQuote='Fixture Quest',observedTitleAlias='Fixture Quest')
            self.assertEqual(AUDIT.supplemental_source_errors(game,*supplement_documents(record),root)[0],[])
            record['identity'].update(titleQuote='Fixture Quest 2',observedTitleAlias='Fixture Quest 2')
            self.assertTrue(AUDIT.supplemental_source_errors(game,*supplement_documents(record),root)[0])

    def test_supplement_device_context_accepts_only_exact_review_headers(self):
        check = AUDIT.supplemental_hardware_statement
        self.assertTrue(check("NDS Review - 'Fixture Quest'",'Nintendo DS','Fixture Quest'))
        self.assertTrue(check('Review\n3DS\nFixture Quest','Nintendo 3DS','Fixture Quest'))
        self.assertTrue(check('対応機種：ニンテンドー3DSTM／3DS LL','Nintendo 3DS','Fixture Quest'))
        self.assertTrue(check('PS Vita『ゲームアルファ 赤盤/青盤』','PS Vita','ゲームアルファ'))
        self.assertFalse(check('PS Vita『ゲームアルファ 赤盤/青盤』','PS Vita','ゲームベータ'))
        self.assertTrue(check('PlayStation Portable（以下，PSP）用音楽ゲーム「Fixture Quest」','PSP','Fixture Quest'))
        self.assertTrue(check('For PlayStation®3','PlayStation 3','Fixture Quest'))
        self.assertTrue(check('Platforms\nGC, PS2, XBOX','GameCube','Fixture Quest'))
        self.assertTrue(check('Platforms\nPS3, X360','Xbox 360','Fixture Quest'))
        for quote,platform in [("NDS Review - 'Fixture Quest 2'",'Nintendo DS'),('Review\n3DS\nFixture Quest','Nintendo DS'),
                               ('対応機種：ニンテンドー3DSTM／3DS LL','Nintendo DS'),
                               ('対応機種：ニンテンドー3DSTM／3DS LL 発売予定','Nintendo 3DS'),
                               ('Reader remembers a DS game.','Nintendo DS'),('For PlayStation 30','PlayStation 3'),
                               ('Platforms\nPC, GC','GameCube'),('Platforms\nImaginary Box, GC','GameCube'),
                               ('PSP用音楽ゲーム。発売予定。','PSP')]:
            self.assertFalse(check(quote,platform,'Fixture Quest'),quote)
        self.assertTrue(AUDIT.substantial_supplement_text('プレイヤーは音符に合わせてボタンを押して得点を獲得する。'*45))
        self.assertFalse(AUDIT.substantial_supplement_text('ゲームタイトル\n'*30))

    def test_editorial_scope_replays_hash_and_excludes_reader_mechanics(self):
        from console_metadata_quality import extract_supplemental_html
        game, _ = fixture()
        narrative = ' '.join(['Players solve spatial puzzles to reach an exit.']*20)
        raw = ('<html><head><title>Fixture Quest manual</title></head><body><h1>Fixture Quest</h1>'
               '<p>For PlayStation</p><p>'+narrative+'</p><p>Reader comment: this is a racing game.</p></body></html>').encode()
        extracted = extract_supplemental_html(raw)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            record = manual_supplement(root,game,raw,extracted)
            start = extracted['text'].index(narrative)
            record['editorialScope'] = {'start':start,'end':start+len(narrative),
                                       'textSha256':AUDIT.digest(narrative),'basis':'Only own editorial narrative.'}
            documents = supplement_documents(record)
            errors, resolved = AUDIT.supplemental_source_errors(game,*documents,root)
            self.assertEqual(errors,[])
            self.assertEqual(resolved['manual-fixture']['text'],narrative)
            bad = copy.deepcopy(record)
            bad['editorialScope']['start'] += 1
            self.assertTrue(AUDIT.supplemental_source_errors(game,*supplement_documents(bad),root)[0])

    def test_receipt_acquisition_preserves_origin_and_cannot_impersonate_html(self):
        from console_supplement_web import extract_supplemental_web
        game, _ = fixture()
        narrative = ' '.join(['Players solve spatial puzzles to reach an exit.']*20)
        receipt = {'provider':'openai-web','sourceUrl':'https://review.example/fixture',
            'request':{'open':[{'ref_id':'https://review.example/fixture'}]},
            'responseText':'Fixture Quest manual (https://review.example/fixture)\nSource: open({"ref_id":"https://review.example/fixture"})\nL0: # Fixture Quest\nL1: For PlayStation\nL2: '+narrative}
        raw = json.dumps(receipt).encode()
        extracted = extract_supplemental_web(raw)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            record = manual_supplement(root,game,raw,extracted,extractionVersion='openai-web-v1',
                extractionToolVersion='openai-web-v1',artifactKind='public-web-retrieval-receipt')
            self.assertEqual(AUDIT.supplemental_source_errors(game,*supplement_documents(record),root)[0],[])
            for field,value in [('artifactKind','original-html'),('extractionToolVersion','other'),('origin','cited-source')]:
                bad = copy.deepcopy(record);bad[field]=value
                self.assertTrue(AUDIT.supplemental_source_errors(game,*supplement_documents(bad),root)[0],field)

    def test_pdf_title_page_requires_exact_visible_page_and_page_hash(self):
        from console_metadata_quality import extract_supplemental_pdf
        def stream(lines, adjacent_review=False):
            body = ('BT /F1 12 Tf 50 750 Td '+' '.join('('+line+') Tj 0 -20 Td' for line in lines)+' ET').encode()
            if adjacent_review:
                body += b' BT /F1 12 Tf 420 750 Td (Unrelated Saturn Review) Tj ET'
            return b'<< /Length '+str(len(body)).encode()+b' >>\nstream\n'+body+b'\nendstream'
        objects = [b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>',
            b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 6 0 R >>',
            b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 7 0 R >>',
            b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',stream(['Legal notices']),
            stream(['Fixture Quest','For PlayStation']+['Players solve spatial puzzles to reach an exit.']*20, adjacent_review=True)]
        raw=b'%PDF-1.4\n';offsets=[0]
        for index,value in enumerate(objects,1):
            offsets.append(len(raw));raw+=str(index).encode()+b' 0 obj\n'+value+b'\nendobj\n'
        xref=len(raw);raw+=b'xref\n0 8\n0000000000 65535 f \n'+b''.join(f'{offset:010d} 00000 n \n'.encode() for offset in offsets[1:])
        raw+=b'trailer\n<< /Size 8 /Root 1 0 R >>\nstartxref\n'+str(xref).encode()+b'\n%%EOF\n'
        extracted=extract_supplemental_pdf(raw)
        game,_=fixture()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            record=manual_supplement(root,game,raw,extracted,extractionVersion='pdftotext-v1',extractionToolVersion=extracted['toolVersion'])
            record['identity'].update(titlePageNumber=2,titlePageTextSha256=AUDIT.digest(extracted['pages'][1]))
            self.assertEqual(AUDIT.supplemental_source_errors(game,*supplement_documents(record),root)[0],[])
            for key,value in [('titlePageNumber',1),('titlePageTextSha256','0'*64),('titlePageNumber',True)]:
                bad=copy.deepcopy(record);bad['identity'][key]=value
                self.assertTrue(AUDIT.supplemental_source_errors(game,*supplement_documents(bad),root)[0],key)
            region = {'pageNumber':2,'left':40,'top':30,'width':360,'height':460}
            cropped = extract_supplemental_pdf(raw, review_region=region)
            self.assertIn('Unrelated Saturn Review', extracted['pages'][1])
            self.assertNotIn('Unrelated Saturn Review', cropped['text'])
            column = manual_supplement(root,game,raw,cropped,kind='contemporary-review',
                extractionVersion='pdf-print-region-v1',extractionToolVersion=cropped['toolVersion'],
                artifactKind='original-pdf',pdfReviewRegion=region)
            column['identity'].update(titlePageNumber=2,titlePageTextSha256=AUDIT.digest(cropped['pages'][1]))
            self.assertEqual(AUDIT.supplemental_source_errors(game,*supplement_documents(column),root)[0],[])
            for change in ({'pageNumber':True},{'pageNumber':1},{'width':550},{'left':-1}):
                bad = {**column,'pdfReviewRegion':{**region,**change}}
                self.assertTrue(AUDIT.supplemental_source_errors(game,*supplement_documents(bad),root)[0],change)

    def test_supplemental_gameplay_needs_approved_source_and_replayable_frozen_bytes(self):
        from console_metadata_quality import extract_supplemental_html
        game, quality = fixture()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw_dir = root / '.cache/console-expansion-3/supplemental/raw'
            raw_dir.mkdir(parents=True)
            raw_file = raw_dir / 'fixture.html'
            raw = b'<html><head><title>Fixture Quest review</title></head><body><h1>Fixture Quest</h1><p>For PlayStation</p><p>Players solve spatial puzzles to reach an exit.</p></body></html>'
            raw_file.write_bytes(raw)
            extracted = extract_supplemental_html(raw)
            cited = '<ref>{{cite web|url=http://review.example/fixture|title=Fixture Quest review}}</ref>'
            wiki_raw = 'Fixture Quest is a 1998 game.' + cited
            wiki = {'lastRevisionId':123,'revisionWikitext':wiki_raw,'revisionWikitextSha256':AUDIT.digest(wiki_raw)}
            wiki_dir = root / '.cache/console-expansion/wikipedia'
            wiki_dir.mkdir(parents=True)
            (wiki_dir/'Q42.json').write_text(json.dumps(wiki))
            quality['sourceIdentity']['revisionWikitextSha256'] = AUDIT.digest(wiki_raw)
            entry = {'id':game['id'],'name':game['name'],'year':1998,
                'sourceDescriptionSha256':AUDIT.digest(game['description']),'sourceId':'fixture-review',
                'sourceUrl':'https://review.example/fixture','finalUrl':'https://review.example/fixture',
                'title':extracted['title'],'kind':'published-review','fetchedAt':'2026-11-20T00:00:00Z',
                'rawFile':str(raw_file.relative_to(root)), 'rawSha256':AUDIT.digest(raw.decode()),
                'textSha256':AUDIT.digest(extracted['text']),'extractionVersion':'visible-html-v2','scope':'gameplay-and-objective',
                'identity':{'status':'exact-product','canonicalTitle':game['name'],'titleQuote':game['name'],
                            'platforms':['PlayStation'],'platformQuote':'For PlayStation','basis':'Title and original hardware both present.'},
                'citation':{'wikipediaUrl':quality['sourceIdentity']['sourceUrl'],'wikipediaRevision':123,
                    'wikipediaSha256':AUDIT.digest(wiki_raw),'citedUrl':'http://review.example/fixture','citedTitle':'Fixture Quest review',
                    'citationExcerpt':cited,'citationSha256':AUDIT.digest(cited)}}
            manifest = {'version':1,'entries':[entry]}
            cached = {'version':1,'entries':[{**entry,'text':extracted['text']}]}
            claim = {key:entry[key] for key in ('sourceId','sourceUrl','finalUrl','rawSha256','textSha256','scope')}
            claim.update(sourceKind='supplemental-published-review',objectiveOnly=False,
                         manifestEntrySha256=AUDIT.record_digest(entry),reviewFile='scripts/console-supplemental-sources.json')
            quality['eligibleSupplementalSources'] = [claim]
            errors, resolved = AUDIT.supplemental_source_errors(game,quality,manifest,cached,root)
            self.assertEqual(errors,[])
            evidence = {'sourceAcquisitionId':entry['sourceId'],'supplementalSourceId':entry['sourceId'],
                'sourceUrl':entry['sourceUrl'],'sourceKind':claim['sourceKind'],'sourceSha256':entry['rawSha256'],
                'sourceTextSha256':entry['textSha256'],'manifestEntrySha256':claim['manifestEntrySha256'],
                'sourceField':'Supplemental gameplay: fixture-review','section':'Supplemental gameplay: fixture-review',
                'sectionSha256':entry['textSha256'],'excerpt':'Players solve spatial puzzles to reach an exit.',
                'basis':'Factual gameplay assertion.','sourceLicense':'No reuse license inferred from cited page.'}
            self.assertTrue(AUDIT.valid_proof(evidence))
            self.assertTrue(AUDIT.supplemental_proof_valid(evidence,resolved))
            for field,value in [('supplementalSourceId','other'),('sourceTextSha256','0'*64),
                                ('sourceRevision',999),('sourceLicense','CC BY-SA 4.0')]:
                self.assertFalse(AUDIT.supplemental_proof_valid({**evidence,field:value},resolved),field)
            resolved['fixture-review']['claim']['objectiveOnly'] = True
            self.assertFalse(AUDIT.supplemental_proof_valid(evidence,resolved))
            self.assertFalse(AUDIT.supplemental_proof_valid(evidence,resolved,objective=True))
            self.assertTrue(AUDIT.supplemental_proof_valid({**evidence,'objectiveOnly':True},resolved,objective=True))
            claim['objectiveOnly'] = False
            manual = copy.deepcopy(entry)
            manual['origin'] = 'manual-source-review'
            manual.pop('citation')
            manual['identity'].update(reviewedAt='2026-11-20',productScope='base-game')
            manual_review = copy.deepcopy(quality)
            manual_claim = manual_review['eligibleSupplementalSources'][0]
            manual_claim.update(origin='manual-source-review',manifestEntrySha256=AUDIT.record_digest(manual))
            manual_manifest = {'version':1,'entries':[manual]}
            manual_cache = {'version':1,'entries':[{**manual,'text':extracted['text']}]}
            self.assertEqual(AUDIT.supplemental_source_errors(game,manual_review,manual_manifest,manual_cache,root)[0],[])
            for target,value in [('productScope','franchise'),('reviewedAt','2027-01-01')]:
                bad = copy.deepcopy(manual)
                bad['identity'][target] = value
                bad_review = copy.deepcopy(manual_review)
                bad_review['eligibleSupplementalSources'][0]['manifestEntrySha256'] = AUDIT.record_digest(bad)
                self.assertTrue(AUDIT.supplemental_source_errors(game,bad_review,{'version':1,'entries':[bad]},
                    {'version':1,'entries':[{**bad,'text':extracted['text']}]},root)[0],target)
            raw_file.write_bytes(raw + b'Changed bytes')
            self.assertTrue(AUDIT.supplemental_source_errors(game,quality,manifest,cached,root)[0])
            self.assertTrue(AUDIT.supplemental_source_errors(game,quality,{'version':1,'entries':[]},cached,root)[0])

    def test_additional_url_identity_alone_cannot_authorize_external_gameplay(self):
        game, quality = fixture()
        quality['tagEvidence'][0]['sourceUrl'] = 'https://unapproved.example/fixture'
        quality['additionalSourceIdentities'] = [{**quality['sourceIdentity'],'sourceUrl':'https://unapproved.example/fixture'}]
        self.assertTrue(any('approved supplemental' in error for error in audit(game,quality)['errors']))

    def test_plot_can_establish_objective_but_never_gameplay_tags_or_modes(self):
        game, quality = fixture()
        plot = {**quality['objectiveEvidence'][0], 'sourceKind':'wikipedia-plot',
                'sourceField':'Plot: Story', 'section':'Plot: Story', 'sourceTextSha256':'f'*64}
        quality['objectiveEvidence'] = [plot]
        section = {'section':'Plot: Story','sectionSha256':'f'*64,'sourceKind':'wikipedia-plot','objectiveOnly':True}
        quality['eligibleObjectiveSections'] = [section]
        quality['eligibleSourceSections'] = [section]
        self.assertTrue(audit(game,quality)['passed'])
        for target in ('tagEvidence','modes'):
            bad = copy.deepcopy(quality)
            bad[target][0].update(plot)
            self.assertTrue(any('objective-only plot' in e for e in audit(game,bad)['errors']))
        quality['eligibleObjectiveSections'][0]['sectionSha256'] = 'e'*64
        self.assertTrue(any('objective plot proof' in e for e in audit(game,quality)['errors']))

    def test_objective_only_manual_requires_exact_eligible_section_and_source(self):
        from console_metadata_quality import extract_supplemental_html
        game, quality = fixture()
        excerpt = 'Guide the hero across each district to rescue every captive.'
        raw = ('<title>Fixture Quest</title><h1>Fixture Quest</h1><p>For PlayStation</p><p>'
               + excerpt + '</p>').encode()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = manual_supplement(root, game, raw, extract_supplemental_html(raw), scope='objective-only')
            claims, manifest, cache = supplement_documents(source)
            quality.update(claims)
            claim = quality['eligibleSupplementalSources'][0]
            section = 'Supplemental gameplay: ' + source['sourceId']
            quality['eligibleObjectiveSections'] = [{'section':section, 'sourceKind':claim['sourceKind'],
                'sectionSha256':claim['textSha256'], 'objectiveOnly':True}]
            quality['objectiveEvidence'] = [{'sourceUrl':source['sourceUrl'], 'sourceKind':claim['sourceKind'],
                'sourceSha256':source['rawSha256'], 'section':section, 'sourceField':section,
                'sectionSha256':claim['textSha256'], 'sourceTextSha256':claim['textSha256'],
                'basis':'exact objective excerpt', 'excerpt':excerpt, 'objectiveOnly':True,
                'sourceLicense':'Original publication terms', 'sourceAcquisitionId':source['sourceId'],
                'supplementalSourceId':source['sourceId'], 'manifestEntrySha256':claim['manifestEntrySha256']}]
            verify = AUDIT.supplemental_source_errors
            with patch.object(AUDIT, 'supplemental_source_errors',
                              lambda game, review: verify(game, review, manifest, cache, root)):
                self.assertTrue(audit(game, quality)['passed'])
                bad = copy.deepcopy(quality)
                bad['eligibleObjectiveSections'][0]['sectionSha256'] = '0' * 64
                self.assertTrue(any('objective supplemental proof' in error for error in audit(game, bad)['errors']))
                bad = copy.deepcopy(quality)
                bad['objectiveEvidence'][0]['objectiveOnly'] = False
                self.assertTrue(any('supplemental gameplay proof' in error for error in audit(game, bad)['errors']))

    def test_publisher_psp_wireless_mode_preserves_exact_hardware_scope(self):
        from console_metadata_quality import official_psp_wireless_mode
        url = 'https://ir.take2games.com/static-files/1b18ebb4-3612-4cf5-9e01-15ab0c0aeeb9'
        text = '-- PSP offers new gameplay including game sharing, and Wi-Fi\nmultiplayer racing for up to four players.'
        game = {'name':'Ghost Rider', 'platforms':['PlayStation 2', 'PSP', 'Game Boy Advance']}
        field = 'Supplemental gameplay: publisher'
        source = {'url':url, 'kind':'supplemental-official-product', 'objectiveOnly':False, 'text':text, 'field':field,
            'platformScope':['PlayStation 2','PSP'], 'reviewedScopeBasis':'scoped original press release',
            'sourceSha256':'a'*64, 'sectionSha256':AUDIT.digest(text), 'supplementalSourceId':'publisher',
            'sourceAcquisitionId':'publisher', 'manifestEntrySha256':'b'*64, 'sourceArtifactKind':'original-pdf',
            'sourceLicense':'Original publication terms'}
        resolved = {'publisher':{'text':text, 'entry':{'sourceUrl':url, 'kind':'official-product',
            'scope':'gameplay-and-objective', 'identity':{'platforms':['PlayStation 2','PSP']}}}}
        modes = [{'tag':'Singleplayer'}]
        multiplayer = official_psp_wireless_mode(game, modes, [source])
        self.assertEqual(multiplayer['modePlatformScope'], ['PSP'])
        self.assertEqual(AUDIT.official_psp_wireless_mode_errors(game, [*modes, multiplayer], resolved), [])
        self.assertTrue(AUDIT.official_psp_wireless_mode_errors(game, modes, resolved))
        self.assertTrue(AUDIT.official_psp_wireless_mode_errors(game,
            [*modes, {**multiplayer, 'modePlatformScope':['PlayStation 2','PSP']}], resolved))

    def test_multi_product_original_scope_reconstructs_own_fields_art_and_prose(self):
        from console_metadata_quality import source_passages
        game, _ = fixture()
        raw = '''{{Infobox video game
|title=Fixture Quest
|image=Fixture.jpg
|platforms=[[PlayStation]]
|released=February 10, 1998
}}
{{Infobox video game
|title=Fixture Quest Deluxe
|image=LaterRemake.jpg
|platforms=[[Nintendo Switch]]
|released=March 10, 2020
}}
''' + "'''Fixture Quest''' is a 1998 puzzle video game.\n\n" + '''The remake adds online racing.
==Gameplay==
Players arrange spatial puzzle tiles to reach an exit.
'''
        wiki = {'wikidataId':'Q42','title':'Fixture Quest','revisionWikitext':raw,
                'revisionWikitextSha256':AUDIT.digest(raw),'lastRevisionId':123,
                'sourceUrl':game['identityReview']['sourceUrl'],'sourceTextSha256':'d'*64}
        boxes = [{'title':'Fixture Quest','image':'Fixture.jpg','platforms':'[[PlayStation]]','released':'February 10, 1998'},
                 {'title':'Fixture Quest Deluxe','image':'LaterRemake.jpg','platforms':'[[Nintendo Switch]]','released':'March 10, 2020'}]
        passages = source_passages(wiki)
        original_intro, remake = passages[0]['text'].split('\n\n')
        gameplay = passages[1]['text']
        game['description'] = original_intro + '\n\n[Gameplay]\n' + gameplay
        selection = {'kind':'main-article-original','selectedInfoboxIndex':0,'infoboxCount':2,
            'canonicalTitle':game['name'],'mainIntroductionYear':1998,'sourceUrl':wiki['sourceUrl'],
            'revisionId':123,'sourceSha256':AUDIT.digest(raw),'introductionSha256':AUDIT.digest(passages[0]['text']),
            'selectedInfoboxSha256':AUDIT.digest(json.dumps(boxes[0],sort_keys=True,ensure_ascii=False)),
            'excludedInfoboxSha256':[AUDIT.digest(json.dumps(boxes[1],sort_keys=True,ensure_ascii=False))],
            'imageField':'Fixture.jpg','imageFieldSha256':AUDIT.digest('Fixture.jpg'),
            'selectedArtworkFileUrl':game['artworkSource']['fileUrl'],
            'narrative':{'sourceTextSha256':'d'*64,'selectedTextSha256':AUDIT.digest(game['description']),
                'retainedParagraphs':[{'section':'Introduction','sha256':AUDIT.digest(original_intro)},
                                      {'section':'Gameplay','sha256':AUDIT.digest(gameplay)}],
                'excludedParagraphs':[{'section':'Introduction','sha256':AUDIT.digest(remake)}]}}
        game['identityReview']['productSelection'] = selection
        game['platformReview']['productSelection'] = copy.deepcopy(selection)
        game['platformReview']['releaseEvidence'][0].update(sourceSha256=AUDIT.digest(raw),
            releaseFieldSha256=AUDIT.digest(boxes[0]['released']))
        self.assertEqual(AUDIT.scoped_original_errors(game,wiki),[])
        for punctuated, implicit in ((True,False),(False,True)):
            renamed, snapshot = copy.deepcopy(game), copy.deepcopy(wiki)
            if punctuated:
                renamed['name'] += '!'
                snapshot['title'] += '!'
                snapshot['revisionWikitext'] = snapshot['revisionWikitext'].replace('Fixture Quest','Fixture Quest!')
            else:
                snapshot['revisionWikitext'] = snapshot['revisionWikitext'].replace("'''Fixture Quest''' is",'is')
            snapshot['revisionWikitextSha256'] = AUDIT.digest(snapshot['revisionWikitext'])
            scoped = renamed['identityReview']['productSelection']
            scoped.update(canonicalTitle=renamed['name'],sourceSha256=snapshot['revisionWikitextSha256'])
            revised_boxes = copy.deepcopy(boxes)
            if punctuated:
                for box in revised_boxes: box['title'] = box['title'].replace('Fixture Quest','Fixture Quest!')
            scoped['selectedInfoboxSha256'] = AUDIT.digest(json.dumps(revised_boxes[0],sort_keys=True,ensure_ascii=False))
            scoped['excludedInfoboxSha256'] = [AUDIT.digest(json.dumps(revised_boxes[1],sort_keys=True,ensure_ascii=False))]
            revised_passages = source_passages(snapshot)
            revised_intro = revised_passages[0]['text'].split('\n\n')[0]
            scoped['introductionSha256'] = AUDIT.digest(revised_passages[0]['text'])
            renamed['description'] = revised_intro + '\n\n[Gameplay]\n' + gameplay
            scoped['narrative']['selectedTextSha256'] = AUDIT.digest(renamed['description'])
            scoped['narrative']['retainedParagraphs'][0]['sha256'] = AUDIT.digest(revised_intro)
            renamed['platformReview']['productSelection'] = copy.deepcopy(scoped)
            renamed['platformReview']['releaseEvidence'][0]['sourceSha256'] = snapshot['revisionWikitextSha256']
            self.assertEqual(AUDIT.scoped_original_errors(renamed,snapshot),[],('punctuated',punctuated))
        for mutation in ('sibling-art','sibling-release','sibling-prose','later-box','raw-hash'):
            bad = copy.deepcopy(game)
            if mutation == 'sibling-art': bad['artworkSource']['fileUrl'] = 'https://en.wikipedia.org/wiki/File:LaterRemake.jpg'
            elif mutation == 'sibling-release': bad['platformReview']['releaseEvidence'][0]['releaseFieldSha256'] = AUDIT.digest(boxes[1]['released'])
            elif mutation == 'sibling-prose': bad['description'] += '\n\n' + remake
            elif mutation == 'later-box':
                for field in ('identityReview','platformReview'): bad[field]['productSelection']['selectedInfoboxIndex'] = 1
            else:
                for field in ('identityReview','platformReview'): bad[field]['productSelection']['sourceSha256'] = '0'*64
            self.assertTrue(AUDIT.scoped_original_errors(bad,wiki),mutation)

    def test_existing_pending_source_records_are_retained_but_do_not_count_as_ready(self):
        game, quality = fixture()
        game.pop('metadataQuality')
        result = AUDIT.audit_cohort([game],[copy.deepcopy(game)],[],minimum=0)
        self.assertTrue(result['passed'],result['errors'])
        self.assertEqual(result['consoleCoverage']['reportedConsoleOnlyCount'],1)
        self.assertEqual(result['consoleCoverage']['metadataReadyConsoleCount'],0)
        self.assertEqual(result['existingConsoleRecordsPendingQuality'],[game['id']])
        self.assertFalse(AUDIT.audit_cohort([game],[copy.deepcopy(game)],[],minimum=1)['passed'])

    def test_simple_game_can_pass_with_one_specific_mechanic_and_unknown_franchise(self):
        game, quality = fixture()
        self.assertTrue(audit(game, quality)["passed"])

    def test_source_quality_holds_cannot_be_hidden_by_rich_catalog_tags(self):
        game, quality = fixture()
        quality["quality"] = {"readyForAuthoring": False, "holds": ["exact-product-source-unavailable"]}
        self.assertFalse(audit(game, quality)["passed"])

    def test_objective_and_mode_evidence_are_required_separately(self):
        for field in ("objectiveEvidence", "modes"):
            game, quality = fixture()
            quality[field] = []
            self.assertTrue(any(field in error for error in audit(game, quality)["errors"]))

    def test_source_prose_hash_is_bound_to_exact_game_and_year(self):
        for field, value in (("description", "Changed source prose."), ("name", "Another Game"), ("year", 1999)):
            game, quality = fixture()
            game[field] = value
            self.assertTrue(any("guard mismatch" in error for error in audit(game, quality)["errors"]))

    def test_evidence_for_another_frozen_source_does_not_pass(self):
        game, quality = fixture()
        quality["tagEvidence"][0]["sourceUrl"] = "https://en.wikipedia.org/wiki/Other_Game"
        self.assertTrue(any("not bound" in error or "approved supplemental" in error for error in audit(game, quality)["errors"]))

    def test_publisher_and_artwork_file_attribution_are_required(self):
        for field in ("publisher", "artworkSource"):
            game, quality = fixture()
            del game[field]
            self.assertFalse(audit(game, quality)["passed"])

    def test_existing_artwork_source_url_alias_retains_valid_file_attribution(self):
        game, quality = fixture()
        game['artworkSource']['sourceUrl'] = game['artworkSource'].pop('url')
        self.assertTrue(audit(game,quality)['passed'])

    def test_displayed_credits_and_mechanics_must_equal_actual_source_support(self):
        for field,value in [('developer','Other Studio'),('publisher','Other Publisher'),
                            ('franchise','Unsupported Series'),('tags',['Puzzle','Singleplayer','Souls-like'])]:
            game,quality = fixture()
            game[field] = value
            self.assertFalse(audit(game,quality)['passed'],field)
        game,quality = fixture()
        quality['associatedFields']['genre']['values'] = ['Kart racing']
        game['genres'] = ['Racing']
        game['tags'] = ['Racing','Driving','Singleplayer']
        # Broad taxonomy parents do not imply unrelated color or style tags.
        self.assertTrue(audit(game,quality)['passed'])
        game['tags'].append('Colorful')
        self.assertTrue(any('Colorful' in error for error in audit(game,quality)['errors']))

    def test_new_hardware_must_be_canonical_and_console_only(self):
        for platforms in (["PS1"], ["PlayStation", "Windows"], ["PlayStation", "PlayStation"], ["Virtual Console"], []):
            game, quality = fixture()
            game["platforms"] = platforms
            self.assertTrue(any("display hardware" in error for error in audit(game, quality)["errors"]))

    def test_new_cohort_cannot_accept_a_reviewed_playable_pc_counterpart(self):
        game,quality = fixture()
        game['consoleExclusivityReview'] = {'status':'not-console-exclusive','reason':'Released PC remaster.',
            'relatedReleases':[{'name':'Fixture HD','platforms':['Windows'],'released':True,'playableCoreGame':True,
                                'sourceUrl':'https://publisher.example/fixture','basis':'Playable original campaign.'}]}
        result = AUDIT.audit_cohort([game],[],[quality],[{'id':game['id']}],minimum=0)
        self.assertTrue(any('display hardware' in error for error in result['errors']))

    def test_quality_readiness_needs_scoped_hardware_and_actual_initial_year(self):
        for change in ({'sourceInitialReleaseYear':2000},{'sourceReleaseStatus':'future-release-date'},
                       {'sourcePlatforms':['PlayStation','Windows']},{'holds':['unverified-port']}):
            game,quality = fixture()
            quality['sourceHardwareReview'].update(change)
            self.assertFalse(audit(game,quality)['passed'])
        game,quality = fixture()
        game['platforms'].append('PlayStation 4')
        self.assertTrue(any('scoped release support' in error for error in audit(game,quality)['errors']))

    def test_primary_hardware_override_needs_exact_versioned_review_and_snapshot(self):
        game, quality = fixture()
        source = quality['sourceIdentity']
        primary = {'wikidataId':'Q42','mode':'replace-platforms','name':game['name'],'year':1998,
            'expectedRevision':123,'expectedWikitextSha256':'a'*64,'platforms':['PlayStation'],
            'releaseDate':'1998-02-10','sources':[{'url':'https://publisher.example/fixture','basis':'Original hardware launch.'}],
            'actualReleaseConfirmation':{'sourceUrl':source['sourceUrl'],'revisionId':123,
                'introductionSha256':'d'*64,'basis':'The exact product was released in 1998.'}}
        game['platformReview']['primaryPlatformReview'] = primary
        hardware = quality['sourceHardwareReview']
        hardware.update(status='resolved-by-exact-snapshot-primary-review',sourcePlatforms=['PlayStation 4'],
            missingFromRecord=['PlayStation 4'],sourceHoldsBeforeScopedOverride=['wrong-source-port'],
            effectivePlatforms=['PlayStation'],effectiveNonConsolePlatforms=[],effectiveInitialReleaseYear=1998,
            scopeOverride={'reviewFile':'scripts/console-expansion-3-reviews.json','reviewSha256':AUDIT.record_digest(primary),
                'wikidataId':'Q42','sourceRevision':123,'sourceSha256':'a'*64,'introductionSha256':'d'*64,
                'platforms':['PlayStation'],'releaseDate':'1998-02-10','sources':primary['sources'],
                'actualReleaseConfirmation':primary['actualReleaseConfirmation']})
        published = {'version':1,'entries':[primary]}
        with patch.object(AUDIT,'read_json',return_value=published):
            self.assertTrue(audit(game,quality)['passed'])
            for mutation in ('revision','platform','signature'):
                changed = copy.deepcopy(quality)
                override = changed['sourceHardwareReview']['scopeOverride']
                if mutation == 'revision': override['sourceRevision'] = 456
                elif mutation == 'platform': changed['sourceHardwareReview']['effectivePlatforms'] = ['PlayStation 4']
                else: override['reviewSha256'] = '0'*64
                self.assertFalse(audit(game,changed)['passed'],mutation)
        with patch.object(AUDIT,'read_json',return_value={'entries':[]}):
            self.assertFalse(audit(game,quality)['passed'])

    def test_bounded_original_review_heading_and_genesis_assertion(self):
        self.assertTrue(AUDIT.supplemental_hardware_statement("PS2 Review - 'Super Bust-a-Move 2'",'PlayStation 2','Super Bust-a-Move 2'))
        self.assertFalse(AUDIT.supplemental_hardware_statement("PS2 Review - 'Different Game'",'PlayStation 2','Super Bust-a-Move 2'))
        self.assertFalse(AUDIT.supplemental_hardware_statement("PS2 Review - 'Super Bust-a-Move 2'",'PlayStation','Super Bust-a-Move 2'))
        self.assertTrue(AUDIT.supplemental_hardware_statement('This game is a must-buy for the Genesis.','Sega Genesis','Red Zone'))
        self.assertFalse(AUDIT.supplemental_hardware_statement('Genesis is mentioned as developer history.','Sega Genesis','Red Zone'))
        self.assertFalse(AUDIT.supplemental_hardware_statement('This game is not released for the Genesis.','Sega Genesis','Red Zone'))

    def test_original_scope_requires_applied_snapshot_and_complete_primary_relationship(self):
        game, quality = fixture()
        raw = '{{Infobox video game|title=Fixture Quest|platforms=[[PlayStation]]<br>[[Nintendo Switch]]|released=1998-02-10}}'
        source = {**quality['sourceIdentity'],'revisionWikitextSha256':AUDIT.digest(raw)}
        original = {'sourceUrl':'https://publisher.example/original','platforms':['PlayStation'],'basis':'Actual original release.'}
        release = {'name':'Fixture Quest Remastered','platforms':['Nintendo Switch'],'relationship':'separate-remaster',
                   'sourceUrl':'https://publisher.example/remastered','basis':'Separately named graphical remaster.'}
        proof = {'field':'platforms','kind':'original-product-scope-review','platforms':['PlayStation'],
            'sourceUrl':source['sourceUrl'],'sourceRevision':123,'sourceSha256':AUDIT.digest(raw),
            'platformFieldSha256':AUDIT.digest('[[PlayStation]]<br>[[Nintendo Switch]]'),
            'releaseFieldSha256':AUDIT.digest('1998-02-10'),'originalSources':[original],
            'excludedReleases':[release],'basis':'Exact original scope.'}
        entry = {'id':game['id'],'name':game['name'],'year':game['year'],
            'sourceDescriptionSha256':AUDIT.digest(game['description']),'expectedFields':{'platforms':['PlayStation']},
            'fields':{'platforms':['PlayStation']},'evidence':[proof]}
        game['consoleMetadataReview'] = {'reviewFile':'scripts/console-metadata-reviews.json','entryId':game['id'],
            'sourceDescriptionSha256':AUDIT.digest(game['description']), 'originalIdentity':{'name':game['name'],'year':game['year']},
            'originalFields':{'platforms':['PlayStation']}}
        scope = {**proof,'section':'Manual field review.platforms','reviewFile':'scripts/console-metadata-reviews.json',
            'reviewEntryId':game['id'],'reviewEntrySha256':AUDIT.record_digest(entry),
            'sourceDescriptionSha256':AUDIT.digest(game['description']),'manualReview':True,
            'effectivePlatforms':['PlayStation'],'excludedSourcePlatforms':['Nintendo Switch']}
        hardware = {'originalProductScopeReview':scope,'sourceConsolePlatforms':['PlayStation','Nintendo Switch'],
            'sourceNonConsolePlatforms':[],'effectivePlatforms':['PlayStation'],'effectiveNonConsolePlatforms':[],
            'sourceHoldsBeforeOriginalProductScope':['selected-source-console-hardware-missing-from-record'],'holds':[]}
        wiki = {'revisionWikitext':raw}
        doc = {'version':1,'entries':[entry]}
        self.assertTrue(AUDIT.verified_original_product_scope(game,source,hardware,doc,wiki))
        for change in ('raw','release-hash','entry-hash','primary','unsafe-hold','description'):
            bad = copy.deepcopy(hardware); badwiki=copy.deepcopy(wiki);badgame=copy.deepcopy(game)
            if change=='raw':badwiki['revisionWikitext'] += 'changed'
            elif change=='release-hash':bad['originalProductScopeReview']['releaseFieldSha256']='0'*64
            elif change=='entry-hash':bad['originalProductScopeReview']['reviewEntrySha256']='0'*64
            elif change=='primary':bad['originalProductScopeReview']['originalSources']=[]
            elif change=='unsafe-hold':bad['sourceHoldsBeforeOriginalProductScope'].append('selected-source-release-status-unresolved')
            else:badgame['description']='changed original source'
            self.assertFalse(AUDIT.verified_original_product_scope(badgame,source,bad,doc,badwiki),change)

    def test_sony_store_header_device_proof_is_exact_and_host_bound(self):
        quote='Fixture Quest\nPublisher Games\nPS4'
        self.assertTrue(AUDIT.supplemental_hardware_statement(quote,'PlayStation 4','Fixture Quest','https://store.playstation.com/en-us/concept/42/'))
        self.assertFalse(AUDIT.supplemental_hardware_statement(quote,'PlayStation 4','Fixture Quest','https://other.example/'))
        self.assertFalse(AUDIT.supplemental_hardware_statement(quote,'PlayStation 5','Fixture Quest','https://store.playstation.com/en-us/concept/42/'))
        self.assertFalse(AUDIT.supplemental_hardware_statement(quote,'PlayStation 4','Other Game','https://store.playstation.com/en-us/concept/42/'))

    def test_governed_eligibility_hold_survives_gameplay_completion_and_stale_snapshot(self):
        game,quality=fixture();source=quality['sourceIdentity']
        entry={'id':game['id'],'name':game['name'],'year':game['year'],
            'sourceDescriptionSha256':AUDIT.digest(game['description']),'status':'research-required',
            'sourceUrl':source['sourceUrl'],'sourceRevision':source['sourceRevision'],
            'sourceSha256':source['revisionWikitextSha256'],'reason':'Same-corePCrelationship unresolved.',
            'sources':[{'sourceUrl':'https://publisher.example/game','basis':'Research trigger.'}]}
        doc={'version':1,'entries':[entry]}
        self.assertIn('unresolved',AUDIT.eligibility_research_errors(game,source,doc)[0])
        self.assertIn('stale',AUDIT.eligibility_research_errors(game,{**source,'sourceRevision':999},doc)[0])
        self.assertEqual(AUDIT.eligibility_research_errors({**game,'id':'another'},source,doc),[])

    def test_own_digitalpress_and_spanish_metadata_hardware_is_bounded(self):
        self.assertTrue(AUDIT.supplemental_hardware_statement('Fixture Quest\nSuper NES\nReview by Writer','SNES','Fixture Quest'))
        self.assertTrue(AUDIT.supplemental_hardware_statement('TEST PLAYSTATION\nTitan Wars', 'PlayStation', 'Titan Wars'))
        self.assertFalse(AUDIT.supplemental_hardware_statement('TEST PLAYSTATION\nTitan Wars', 'PlayStation 2', 'Titan Wars'))
        self.assertFalse(AUDIT.supplemental_hardware_statement('TEST PLAYSTATION\nAnother Game', 'PlayStation', 'Titan Wars'))
        from console_spirou_robot_invasion import PRINT_HARDWARE, PRINT_TITLE, REVIEW
        self.assertTrue(AUDIT.supplemental_hardware_statement(PRINT_HARDWARE, 'Game Boy Color', PRINT_TITLE, REVIEW))
        self.assertFalse(AUDIT.supplemental_hardware_statement(PRINT_HARDWARE, 'Game Boy', PRINT_TITLE, REVIEW))
        self.assertFalse(AUDIT.supplemental_hardware_statement(PRINT_HARDWARE, 'Game Boy Color', 'Spirou', REVIEW))
        self.assertFalse(AUDIT.supplemental_hardware_statement('Other Game\nSuper NES\nReview by Writer','SNES','Fixture Quest'))
        self.assertFalse(AUDIT.supplemental_hardware_statement('Fixture Quest\nSuper NES\nDownloads','SNES','Fixture Quest'))
        self.assertTrue(AUDIT.supplemental_hardware_statement('Consola: SNES','SNES','Fixture Quest'))
        self.assertTrue(AUDIT.supplemental_hardware_statement('Testé pour PSone','PlayStation','Fixture Quest'))
        self.assertTrue(AUDIT.supplemental_hardware_statement('Plataforma DS','Nintendo DS','Fixture Quest'))
        self.assertTrue(AUDIT.supplemental_hardware_statement('Plataformas: Nintendo DS, PS2','Nintendo DS','Fixture Quest'))
        for quote in ('DS','Otro juego tiene Plataforma DS','No Plataforma DS','Plataforma: no DS','Plataforma: DS, PC','Plataforma: DS, Unknown','Plataforma: 3DS','Plataforma: DS 8'):
            self.assertFalse(AUDIT.supplemental_hardware_statement(quote,'Nintendo DS','Fixture Quest'),quote)

    def test_retained_automatic_genre_analogies_are_rejected_from_frozen_context(self):
        game,quality = fixture()
        from console_metadata_quality import source_passages
        cases = [
            ('Flight','flight simulation','Movement is akin to that of a combat flight simulation, though restricted to the ground.',True),
            ('Visual Novel','visual novel','In between missions, short interactions and visual novel style dialogues may play out between the player and Vocaloids.',True),
            ('Visual Novel','visual novel','Using visual novel-styled cutscenes and gameplay, it tells a story.',True),
            ('Flight','flight simulator','Fixture Quest is a combat flight simulator.',False),
            ('Visual Novel','visual novel','Fixture Quest is a visual novel with animated cutscenes.',False)]
        for tag,excerpt,sentence,rejected in cases:
            raw = "'''Fixture Quest''' is a video game.\n== Gameplay ==\n" + sentence
            wiki = {'revisionWikitext':raw,'sourceUrl':quality['sourceIdentity']['sourceUrl'],
                'lastRevisionId':123,'revisionWikitextSha256':AUDIT.digest(raw)}
            passage = next(p for p in source_passages(wiki) if p['section'] == 'Gameplay')
            text = passage['text'];start = text.index(excerpt)
            proof = {'tag':tag,'basis':'affirmative-explicit-phrase:fixture','section':'Gameplay',
                'sectionSha256':AUDIT.digest(text),'excerpt':excerpt,'matchStart':start,'matchEnd':start+len(excerpt)}
            with patch.object(AUDIT,'frozen_article',return_value=wiki):
                result = AUDIT.automatic_genre_context_errors(game,{**quality,'tagEvidence':[proof]})
                self.assertEqual(bool(result),rejected,sentence)
                self.assertFalse(AUDIT.automatic_genre_context_errors(game,{**quality,'tagEvidence':[{**proof,'basis':'validated-structured-source-review'}]}))
                self.assertTrue(AUDIT.automatic_genre_context_errors(game,{**quality,'tagEvidence':[{**proof,'matchStart':999}]}))

    def test_manual_coop_augmentation_needs_exact_applied_source_and_preserves_modes(self):
        from console_metadata_reviews import apply_console_metadata_reviews
        from console_metadata_quality import source_passages
        game,quality = fixture()
        modes = '[[Single-player]], [[Multiplayer video game|multiplayer]]'
        text = 'One or two players can play this mode cooperatively.'
        raw = '{{Infobox video game|title=Fixture Quest|modes='+modes+'}}\n'+"'''Fixture Quest''' is a video game.\n== Gameplay ==\n"+text
        wiki = {'revisionWikitext':raw,'sourceUrl':quality['sourceIdentity']['sourceUrl'],
            'lastRevisionId':123,'revisionWikitextSha256':AUDIT.digest(raw)}
        quality['sourceIdentity']['revisionWikitextSha256'] = AUDIT.digest(raw)
        passage = next(p for p in source_passages(wiki) if p['section']=='Gameplay')
        evidence = {'field':'modes','tag':'Co-op','modes':['Co-op'],'modeScope':'same-product-narrative',
            'sourceKind':'wikipedia-gameplay','sourceUrl':wiki['sourceUrl'],'sourceRevision':123,
            'sourceSha256':AUDIT.digest(raw),'section':'Gameplay','sourceField':'Gameplay',
            'sectionSha256':AUDIT.digest(passage['text']),'sourceTextSha256':AUDIT.digest(passage['text']),
            'excerpt':text,'matchStart':0,'matchEnd':len(text),'basis':'Explicit own cooperative mode.'}
        entry = {'id':game['id'],'name':game['name'],'year':game['year'],
            'sourceDescriptionSha256':AUDIT.digest(game['description']),'expectedFields':{'modes':None},
            'fields':{'modes':['Singleplayer','Multiplayer','Co-op']},'evidence':[evidence],
            'checkedAt':'2026-11-20','reason':'Restore exact own cooperative mode.'}
        doc={'version':1,'entries':[entry]}
        apply_console_metadata_reviews([game],doc)
        proof = {**copy.deepcopy(evidence),'manualReview':True,'reviewFile':'scripts/console-metadata-reviews.json',
            'reviewEntryId':game['id'],'reviewEntrySha256':AUDIT.record_digest(entry),
            'sourceDescriptionSha256':AUDIT.digest(game['description']),
            'manualModeAugmentation':{'status':'exact-own-narrative-positive-mode','selectedFieldSha256':AUDIT.digest(modes),
                'preservedModeLabels':['Singleplayer','Multiplayer']}}
        quality['modes']=[{'tag':'Singleplayer'},{'tag':'Multiplayer'},proof]
        with patch.object(AUDIT,'frozen_article',return_value=wiki):
            self.assertTrue(AUDIT.manual_mode_augmentation_valid(game,quality,proof,doc))
            for field,value in [('sourceSha256','f'*64),('sourceTextSha256','f'*64),('excerpt','This game is not cooperative.'),
                                ('reviewEntrySha256','f'*64),('modeScope','other-edition')]:
                self.assertFalse(AUDIT.manual_mode_augmentation_valid(game,quality,{**proof,field:value},doc),field)
            for field,value in [('selectedFieldSha256','f'*64),('preservedModeLabels',['Multiplayer'])]:
                self.assertFalse(AUDIT.manual_mode_augmentation_valid(game,quality,{**proof,'manualModeAugmentation':{**proof['manualModeAugmentation'],field:value}},doc),field)
            self.assertFalse(AUDIT.manual_mode_augmentation_valid({**game,'modes':['Co-op']},quality,proof,doc))
        for bad_text,bad_modes in [('Players cannot play this mode cooperatively.',modes),
                ('Players can play this mode cooperatively only on Wii.',modes),
                ('The remake allows players to play cooperatively.',modes),
                ('Unlike the original, players can play cooperatively.',modes),
                (text,'Single-player, multiplayer (Wii only)')]:
            bad_raw=raw.replace(modes,bad_modes).replace(text,bad_text)
            bad_wiki={**wiki,'revisionWikitext':bad_raw,'revisionWikitextSha256':AUDIT.digest(bad_raw)}
            bad_entry=copy.deepcopy(entry)
            bad_evidence={**evidence,'sourceSha256':AUDIT.digest(bad_raw),'excerpt':bad_text,
                'sourceTextSha256':AUDIT.digest(bad_text),'sectionSha256':AUDIT.digest(bad_text),'matchEnd':len(bad_text)}
            bad_entry['evidence']=[bad_evidence]
            bad_proof={**proof,**bad_evidence,'reviewEntrySha256':AUDIT.record_digest(bad_entry),
                'manualModeAugmentation':{**proof['manualModeAugmentation'],'selectedFieldSha256':AUDIT.digest(bad_modes)}}
            bad_quality={**quality,'sourceIdentity':{**quality['sourceIdentity'],'revisionWikitextSha256':AUDIT.digest(bad_raw)},
                'modes':[{'tag':'Singleplayer'},{'tag':'Multiplayer'},bad_proof]}
            with patch.object(AUDIT,'frozen_article',return_value=bad_wiki):
                self.assertFalse(AUDIT.manual_mode_augmentation_valid(game,bad_quality,bad_proof,{'version':1,'entries':[bad_entry]}),bad_text)

    def test_compound_source_genres_preserve_each_explicit_primary(self):
        generic,genres=AUDIT.genre_mappings(['Puzzle-platform, sandbox'])
        self.assertIn('Sandbox',genres)
        self.assertNotIn('Sandbox',generic)
        self.assertIn('Puzzle',genres)

    def test_full_subtitle_canonical_requires_own_singleton_source_box(self):
        game,quality=fixture();identity={'canonicalTitle':'Quest: Fixture'}
        data={'revisionWikitext':'{{Infobox video game|title=Quest: Fixture|platforms=PlayStation}}'}
        with patch.object(AUDIT,'frozen_article',return_value=data):
            self.assertTrue(AUDIT.supplemental_exact_box_title(identity,game,quality['sourceIdentity']))
            self.assertFalse(AUDIT.supplemental_exact_box_title({'canonicalTitle':'Different Sequel'},game,quality['sourceIdentity']))
        with patch.object(AUDIT,'frozen_article',return_value=None):
            self.assertFalse(AUDIT.supplemental_exact_box_title(identity,game,quality['sourceIdentity']))

    def test_future_release_or_old_date_borrowed_for_modern_hardware_fails(self):
        for platform, date, precision in (("PlayStation 4", "1998-02-10", "day"), ("PlayStation", "2026-11", "month")):
            game, quality = fixture()
            game["platforms"] = [platform]
            game["platformReview"]["releaseEvidence"][0].update(platform=platform, releaseDate=date, precision=precision)
            self.assertTrue(any("scoped hardware release" in error for error in audit(game, quality)["errors"]))

    def test_dsi_release_chronology_is_separate_from_original_ds(self):
        game,_ = fixture()
        game['year'] = game['yearReview']['year'] = 2008
        game['platforms'] = ['Nintendo DSi']
        release = game['platformReview']['releaseEvidence'][0]
        release.update(platform='Nintendo DSi',releaseDate='2008-11-01',precision='day')
        self.assertEqual(AUDIT.release_errors(game),[])
        release['releaseDate'] = '2007-11-01'
        self.assertTrue(any('scoped hardware release' in e for e in AUDIT.release_errors(game)))
        release['releaseDate'] = '2008-10-31'
        self.assertTrue(any('scoped hardware release' in e for e in AUDIT.release_errors(game)))
        self.assertEqual(AUDIT.classify_platforms(['Nintendo DSi'])['consolePlatforms'],['Nintendo DSi'])
        self.assertFalse(AUDIT.supplemental_hardware_statement('Platforms: Nintendo DSi','Nintendo DS','Fixture Quest'))
        self.assertTrue(AUDIT.supplemental_hardware_statement('Platforms: Nintendo DSi','Nintendo DSi','Fixture Quest'))

    def test_existing_source_prose_and_reviews_cannot_be_overridden(self):
        old, _ = fixture()
        for field, value in (("description", "Rewritten source"), ("rating", 90)):
            new = {**old, field: value}
            update = {"id": old["id"], "name": old["name"], "year": old["year"], "sourceDescriptionSha256": AUDIT.digest(old["description"]),
                      "expectedFields": {field: old[field]}, "fields": {field: value}, "checkedAt": "2026-11-20", "reason": "Explicit test",
                      "evidence": [{"field": field, "sourceUrl": "https://example.org", "basis": "test"}]}
            errors, _ = AUDIT.preservation_errors({old["id"]: old}, {old["id"]: new}, [update])
            self.assertTrue(any("protected baseline field" in error for error in errors))

    def test_unapproved_metadata_change_does_not_pass(self):
        old, _ = fixture()
        new = {**old, "developer": "Other Studio"}
        errors, _ = AUDIT.preservation_errors({old["id"]: old}, {old["id"]: new}, [])
        self.assertTrue(errors)

    def test_exact_source_backed_metadata_patch_preserves_original(self):
        old, _ = fixture()
        update = {"id": old["id"], "name": old["name"], "year": old["year"], "sourceDescriptionSha256": AUDIT.digest(old["description"]),
                  "expectedFields": {"publisher": old["publisher"]}, "fields": {"publisher": "Corrected Publisher"},
                  "checkedAt": "2026-11-20", "reason": "Reviewed publisher credits",
                  "evidence": [{"field": "publisher", "sourceUrl": "https://example.org", "basis": "publisher credits"}]}
        from console_metadata_reviews import apply_console_metadata_reviews
        new = copy.deepcopy(old)
        apply_console_metadata_reviews([new], {"version": 1, "entries": [update]})
        before = copy.deepcopy(old)
        errors, changed = AUDIT.preservation_errors({old["id"]: old}, {old["id"]: new}, [update])
        self.assertEqual(errors, [])
        self.assertEqual(changed, [old["id"]])
        self.assertEqual(before, old)

    def test_pinned_steam_publisher_replay_rejects_candidate_or_source_edits(self):
        old = {'id': 'steam-123', 'steamId': 123, 'name': 'Fixture & Friends',
               'description': 'Original source prose', 'reviewCount': 100}
        expected = {**old, 'publisher': 'Fixture Publisher'}
        baseline = {old['id']: old}
        contents = 'AppID,Name,Publishers\n123,Fixture &amp; Friends,Fixture Publisher\n'
        with tempfile.TemporaryDirectory() as directory, patch('build_catalog.PINNED_SHA256', AUDIT.digest(contents)):
            source = Path(directory) / 'pinned.csv'
            source.write_text(contents, encoding='utf-8')
            publishers = AUDIT.pinned_steam_publishers([old], source, [{'game': expected}])
            self.assertEqual(publishers, {123: 'Fixture Publisher'})
            self.assertEqual(AUDIT.preservation_errors(baseline, {old['id']: expected}, [],
                                                       steam_publishers=publishers), ([], [old['id']]))
            forged = {**expected, 'publisher': 'Other Publisher'}
            errors, _ = AUDIT.preservation_errors(baseline, {old['id']: forged}, [], steam_publishers=publishers)
            self.assertTrue(any('without exact approval' in error for error in errors))
            with self.assertRaisesRegex(ValueError, 'supplement publisher does not match'):
                AUDIT.pinned_steam_publishers([old], source, [{'game': forged}])
            with self.assertRaisesRegex(ValueError, 'source identity changed'):
                AUDIT.pinned_steam_publishers([{**old, 'name': 'Different Game'}], source, [])
            source.write_text(contents.replace('Fixture Publisher', 'Other Publisher'), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'pinned CSV checksum'):
                AUDIT.pinned_steam_publishers([old], source, [])
        self.assertNotIn('publisher', old)

    def test_prior_authored_records_and_new_duplicate_bindings_fail(self):
        game, quality = fixture()
        old = {**game, "id": "old-id", "name": "Another Name"}
        result = AUDIT.audit_cohort([old, game], [old], [quality], [{"id": game["id"]}], [{"id": "old-id", "description": "Preserve me"}], minimum=1)
        self.assertTrue(any("authored description changed" in error for error in result["errors"]))
        self.assertTrue(any("duplicate Wikidata" in error for error in result["errors"]))

    def test_unicode_identity_does_not_collapse_to_empty_ascii(self):
        self.assertNotEqual(AUDIT.title_key("星の冒険"), "")
        self.assertNotEqual(AUDIT.title_key("星の冒険"), AUDIT.title_key("月の冒険"))

    def test_authored_identity_correction_requires_exact_original_hash_and_product_provenance(self):
        game, _ = fixture()
        old = {'id':game['id'],'name':'Wrong sequel','description':'Incorrect sequel mechanics.'}
        new = {'id':game['id'],'name':game['name'],'description':'Correct original-game mechanics.',
               'generation':{'identityCorrection':{'canonicalName':game['name'],'wikidataId':'Q42',
                   'reason':'Original and sequel were confused.','sources':['https://publisher.example/original'],
                   'reviewedAt':'2026-11-20'}}}
        correction = {'id':game['id'],'expectedRecordSha256':AUDIT.record_digest(old),'record':new,
                      'reason':'Explicit original-product correction.', 'evidence':[{
                          'sourceUrl':'https://publisher.example/original','basis':'Original-product identity.'}]}
        args = ({game['id']:old},{game['id']:new}, {'version':1,'entries':[correction]}, {game['id']:game})
        errors, accepted = AUDIT.authored_preservation_errors(*args)
        self.assertEqual(errors,[])
        self.assertEqual(accepted,[game['id']])
        for mutation in ('hash','provenance','record'):
            bad = copy.deepcopy(correction)
            if mutation == 'hash': bad['expectedRecordSha256'] = '0' * 64
            elif mutation == 'provenance': bad['record']['generation']['identityCorrection']['wikidataId'] = 'Q99'
            else: bad['record']['description'] = 'Different unapproved prose.'
            errors, accepted = AUDIT.authored_preservation_errors(args[0],args[1],[bad],args[3])
            self.assertTrue(errors)
            self.assertEqual(accepted,[])


if __name__ == "__main__":
    unittest.main()
