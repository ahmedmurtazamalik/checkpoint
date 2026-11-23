"""Released-edition relationship evidence never becomes gameplay proof."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import console_metadata_quality as Q
import console_faithful_core as F
import console_faithful_core_audit as I
spec = importlib.util.spec_from_file_location('faithful_test_audit', ROOT / 'scripts/audit-console-expansion-3.py')
A = importlib.util.module_from_spec(spec);spec.loader.exec_module(A)
spec = importlib.util.spec_from_file_location('faithful_test_gameplay', ROOT / 'scripts/review-console-gameplay.py')
G = importlib.util.module_from_spec(spec);spec.loader.exec_module(G)


class FaithfulCoreTests(unittest.TestCase):
    def setUp(self):
        directory = ROOT / '.cache/console-expansion-3/supplemental/raw'
        directory.mkdir(parents=True, exist_ok=True)
        self.directory = tempfile.TemporaryDirectory(prefix='faithful-proof-test-', dir=directory)
        self.addCleanup(self.directory.cleanup)

    def fixture(self, kind='retained-core', body=None, heading='Example DS Review', dated='By Reviewer on June 22, 2007'):
        phrases = {'retained-core': 'The core game is mostly unchanged.',
            'straight-port': 'Example DS is a straight port of Example.',
            'includes-original': 'This title features both the classic original and a new story.',
            'same-core-comparison': 'The game is essentially the same as the N64 game.',
            'shared-core': 'The level design is basically the same; the same sort of tactics still work; and the story still follows the same path.',
            'similar-core-mechanics':'the game plays very similarly to its console counterparts'}
        assertion = phrases[kind]
        relation = body or ('Example was released on Nintendo 64 in 1997. ' + assertion)
        raw = ('<html><head><title>' + heading + '</title></head><body><article><h1>' + heading
            + '</h1><p>' + dated + '</p><p>Platforms</p><p>DS</p><p>' + relation + '</p><p>'
            + 'This published review describes the released edition and its own features in an original factual account. ' * 12
            + '</p></article></body></html>').encode()
        path = Path(self.directory.name) / 'page.html';path.write_bytes(raw)
        extracted = Q.extract_supplemental_html(raw);url = 'https://www.gamespot.com/reviews/example-ds/'
        wiki_text = 'Example is the original 1997 Nintendo 64 game. Example DS was released in 2007.'
        game = {'id': 'wikidata-Q42', 'name': 'Example', 'year': 1997, 'description': 'Preserved source prose.',
            'platforms': ['Nintendo 64', 'Nintendo DS'], 'externalIds': {'wikidata': 'Q42'}}
        box = {'platforms': '[[Nintendo 64]], [[Nintendo DS]]', 'released': 'Nintendo 64 1997; Nintendo DS 2007'}
        data = {'sourceUrl': 'https://en.wikipedia.org/wiki/Example', 'lastRevisionId': 123,
            'revisionWikitext': wiki_text, 'revisionWikitextSha256': Q.digest(wiki_text)}
        source = {'sourceUrl': data['sourceUrl'], 'sourceRevision': 123, 'revisionWikitextSha256': data['revisionWikitextSha256']}
        proof = {'kind': 'faithful-core-release-review', 'field': 'platforms', 'metadataOnly': True, 'platforms': game['platforms'],
            'sourceUrl': data['sourceUrl'], 'sourceRevision': 123, 'sourceSha256': data['revisionWikitextSha256'],
            'platformFieldSha256': Q.digest(box['platforms']), 'releaseFieldSha256': Q.digest(box['released']),
            'originalProduct': {'name': 'Example', 'year': 1997, 'platforms': ['Nintendo 64']},
            'relatedProduct': {'name': 'Example DS', 'year': 2007, 'platforms': ['Nintendo DS']},
            'primaryEvidence': {'kind': 'published-review', 'sourceId': Q.digest(url)[:24], 'sourceUrl': url, 'finalUrl': url,
                'fetchedAt': '2026-11-23T02:00:00Z', 'rawFile': str(path.relative_to(ROOT)),
                'rawSha256': hashlib.sha256(raw).hexdigest(), 'textSha256': Q.digest(extracted['text']),
                'title': extracted['title'], 'extractionVersion': 'visible-html-v2'},
            'titleQuote': heading, 'hardwareQuote': 'Platforms\nDS', 'datedReleaseQuote': dated,
            'relationshipExcerpt': relation, 'assertionQuote': assertion, 'relationshipKind': kind,
            'basis': 'An exact released-edition account explicitly retains the original core; additions are excluded.'}
        return game, data, source, box, proof

    def both(self, fixture):
        game, data, source, box, proof = fixture
        return bool(F.replay(proof, game, data, box, Q)), I.valid(proof, game, source, data, box, A)

    def test_explicit_core_relationship_forms_replay_on_both_sides(self):
        for kind in ['retained-core', 'straight-port', 'includes-original', 'shared-core', 'same-core-comparison']:
            with self.subTest(kind=kind):
                self.assertEqual(self.both(self.fixture(kind)), (True, True))

    def test_changed_artifact_identity_release_or_selected_field_is_held(self):
        for mutation in ['bytes', 'text', 'source', 'scope', 'title', 'device', 'year', 'release', 'metadata-role', 'method', 'domain', 'future']:
            with self.subTest(mutation=mutation):
                values = self.fixture();game, data, source, box, proof = values
                if mutation == 'bytes': proof['primaryEvidence']['rawSha256'] = '0' * 64
                if mutation == 'text': proof['primaryEvidence']['textSha256'] = '0' * 64
                if mutation == 'source': proof['sourceSha256'] = '0' * 64
                if mutation == 'scope': proof['platformFieldSha256'] = '0' * 64
                if mutation == 'title': proof['titleQuote'] = 'Example Sequel Review'
                if mutation == 'device': proof['relatedProduct']['platforms'] = ['Wii']
                if mutation == 'year': proof['relatedProduct']['year'] = 2008
                if mutation == 'release': proof['releaseFieldSha256'] = '0' * 64
                if mutation == 'metadata-role': proof['metadataOnly'] = False
                if mutation == 'method': proof['primaryEvidence']['extractionVersion'] = 'unrecorded-transcription'
                if mutation == 'domain': proof['primaryEvidence']['sourceUrl'] = 'https://private.example/source'
                if mutation == 'future': proof['primaryEvidence']['fetchedAt'] = '2030-01-01T00:00:00Z'
                self.assertEqual(self.both(values), (False, False))

    def test_substring_heading_and_negated_assertion_do_not_establish_core(self):
        for values in [self.fixture(heading='Example DS 2 Review'),
                self.fixture(body='Example was released on Nintendo 64. It is not true that The core game is mostly unchanged.'),
                self.fixture('straight-port', body='Example DS is a straight port of Example Sequel.'),
                self.fixture(heading='Example DS Preview'),
                self.fixture(dated='By Reviewer on December 22, 2026')]:
            with self.subTest(proof=values[-1]['titleQuote']):
                self.assertEqual(self.both(values), (False, False))

    def test_source_is_metadata_only_and_cannot_supply_a_gameplay_tag(self):
        game, data, source, box, proof = self.fixture()
        proof.update(reviewEntrySha256='1' * 64, reviewFile='scripts/console-metadata-reviews.json')
        prepared = F.source(proof)
        self.assertTrue(prepared['metadataOnly'])
        row = {'sourceUrls': [prepared['url']], 'sources': [prepared]}
        with self.assertRaisesRegex(ValueError, 'absent'):
            G.source_proof(row, prepared['url'], proof['assertionQuote'])

    def receipt_fixture(self, *, date='Tue 29th May 2018', comments=False, core=True):
        from console_supplement_web import extract_supplemental_web
        game,data,source,box,proof=self.fixture()
        game['year']=2009;game['platforms']=['Nintendo DS','Nintendo 3DS']
        wiki='Example is the original 2009 Nintendo DS game. Example Redux was released for Nintendo 3DS in 2018.'
        data.update(revisionWikitext=wiki,revisionWikitextSha256=Q.digest(wiki));source['revisionWikitextSha256']=Q.digest(wiki)
        box={'platforms':'Nintendo DS, Nintendo 3DS','released':'DS 2009; 3DS 2018'}
        heading='Example Redux Review (3DS)';byline='* Image: writerreview by Reviewer\n* '+date
        assertion='Of course, this was all true of the original DS release as well'
        context=('Example has turn-based combat and an alignment system, with dynamic maps that challenge dungeon crawlers. '
                 'Players recruit allies, plan magical attacks and develop their party through expedition rewards. ' if core else
                 'Example features redrawn pictures and additional story scenes. ')+assertion
        lines=['# '+heading,'Version Reviewed: European']+(['Comments 1']if comments else[])+byline.splitlines()+[context,
            'The reviewer describes the released original adventure and compares its retained systems with the later release. '*12]
        url='https://www.nintendolife.com/reviews/3ds/example_redux'
        response=heading+' | Nintendo Life ('+url+')\nSource: open('+json.dumps({'ref_id':url,'lineno':None})+')\n'+'\n'.join('L'+str(i)+': '+line for i,line in enumerate(lines))
        receipt={'provider':'openai-web','sourceUrl':url,'request':{'open':[{'ref_id':url}]},'responseText':response}
        raw=json.dumps(receipt).encode();path=Path(self.directory.name)/'source.web.json';path.write_bytes(raw);page=extract_supplemental_web(raw)
        proof.update(platforms=game['platforms'],sourceSha256=Q.digest(wiki),platformFieldSha256=Q.digest(box['platforms']),releaseFieldSha256=Q.digest(box['released']),
            originalProduct={'name':'Example','year':2009,'platforms':['Nintendo DS']},relatedProduct={'name':'Example Redux','year':2018,'platforms':['Nintendo 3DS']},
            titleQuote=heading,hardwareQuote=heading,datedReleaseQuote=byline,relationshipKind='original-core-reference',relationshipExcerpt=context,assertionQuote=assertion)
        proof['primaryEvidence'].update(sourceId=Q.digest(url)[:24],sourceUrl=url,finalUrl=url,rawFile=str(path.relative_to(ROOT)),rawSha256=hashlib.sha256(raw).hexdigest(),
            textSha256=Q.digest(page['text']),title=page['title'],extractionVersion='openai-web-v1',extractionToolVersion='openai-web-v1',artifactKind='public-web-retrieval-receipt')
        return game,data,source,box,proof

    def test_exact_public_receipt_and_original_core_reference_replay(self):
        self.assertEqual(self.both(self.receipt_fixture()),(True,True))

    def test_receipt_identity_publication_and_noncore_reference_fail_closed(self):
        for mutation in ('tool-version','artifact-kind','title','device','raw-hash','comments','future','noncore','other-original-hardware'):
            values=self.receipt_fixture(comments=mutation=='comments',date='Fri 29th May 2027'if mutation=='future'else'Tue 29th May 2018',core=mutation!='noncore')
            game,data,source,box,proof=values
            if mutation=='tool-version':proof['primaryEvidence']['extractionToolVersion']='unverified'
            if mutation=='artifact-kind':proof['primaryEvidence']['artifactKind']='original-html'
            if mutation=='title':proof['titleQuote']='Example Redux Sequel Review (3DS)'
            if mutation=='device':proof['relatedProduct']['platforms']=['Nintendo DS']
            if mutation=='raw-hash':proof['primaryEvidence']['rawSha256']='0'*64
            if mutation=='other-original-hardware':proof['originalProduct']['platforms']=['Nintendo 3DS']
            with self.subTest(mutation=mutation):self.assertEqual(self.both(values),(False,False))

    def comparison_fixture(self, *, phrase='it is effectively the exact same game as Example on WiiWare', date='July 12, 2010', comments=False, mechanics=True):
        game,data,source,box,proof=self.fixture()
        game['year']=2008;game['platforms']=['Wii','Nintendo DS']
        wiki='Example was released on Wii in 2008. Example Deluxe was released on Wii and Nintendo DS in 2010.'
        data.update(revisionWikitext=wiki,revisionWikitextSha256=Q.digest(wiki));source['revisionWikitextSha256']=Q.digest(wiki)
        box={'platforms':'Wii, Nintendo DS','released':'Wii 2008; Wii and Nintendo DS 2010'}
        heading='Genre Bending in Example';byline='by Reviewer - '+date+', 2:45 pm EDT'
        hardware='Example Deluxe came out recently for Wii and DS, and while '+phrase+', it still has the interesting modes from that game.'
        context=hardware+'\n'+('Stage Racer requires you to guide a Tetrimino through courses. Field Climber is focused around guiding a little man by laying blocks.'if mechanics else'The cover art is brighter and the characters have new costumes.')
        raw=('<html><title>'+heading+'</title><body><h1>'+heading+'</h1>'+('<p>Talkback</p>'if comments else'')+'<p>'+byline+'</p><p>Reviews</p><p>'+context.replace('\n','</p><p>')+'</p><p>'+'This is an editorial comparison of the released game and its original game systems. '*15+'</p></body></html>').encode()
        path=Path(self.directory.name)/'comparison.html';path.write_bytes(raw);page=Q.extract_supplemental_html(raw);url='https://www.nintendoworldreport.com/blog/12345/genre-bending-in-example'
        proof.update(platforms=game['platforms'],sourceSha256=Q.digest(wiki),platformFieldSha256=Q.digest(box['platforms']),releaseFieldSha256=Q.digest(box['released']),
            originalProduct={'name':'Example','year':2008,'platforms':['Wii']},relatedProduct={'name':'Example Deluxe','year':2010,'platforms':['Wii','Nintendo DS']},
            titleQuote=heading,hardwareQuote=hardware,datedReleaseQuote=byline,relationshipKind='named-same-game',relationshipExcerpt=context,assertionQuote=phrase)
        proof['primaryEvidence'].update(kind='published-comparison',sourceId=Q.digest(url)[:24],sourceUrl=url,finalUrl=url,rawFile=str(path.relative_to(ROOT)),
            rawSha256=hashlib.sha256(raw).hexdigest(),textSha256=Q.digest(page['text']),title=page['title'])
        return game,data,source,box,proof

    def test_postrelease_named_comparison_requires_exact_devices_and_retained_activities(self):
        self.assertEqual(self.both(self.comparison_fixture()),(True,True))
        for mutation in ('negated','different-original','unknown-core','future','comment-date','wrong-device','wrong-name'):
            values=self.comparison_fixture(phrase=('it is not effectively the exact same game as Example on WiiWare'if mutation=='negated'else
                'it is effectively the exact same game as Example Sequel on WiiWare'if mutation=='different-original'else
                'it is effectively the exact same game as Example on WiiWare'),date='July 12, 2027'if mutation=='future'else'July 12, 2010',comments=mutation=='comment-date',mechanics=mutation!='unknown-core')
            game,data,source,box,proof=values
            if mutation=='wrong-device':proof['relatedProduct']['platforms']=['Wii']
            if mutation=='wrong-name':proof['relatedProduct']['name']='Example Deluxe 2'
            with self.subTest(mutation=mutation):self.assertEqual(self.both(values),(False,False))

    def package_fixture(self, *, core=True, comments=False, future=False):
        from console_supplement_web import extract_supplemental_web
        game,data,source,box,proof=self.fixture()
        heading='Review: Example DS';byline='Author Name | Reviews Director\nPublished: Jun 22, '+('2027'if future else'2007')+' 8:00 am'
        phrase='includes everything in the original package'
        relation='Example is the original adventure. '+("Since the core experience hasn't changed all that much, the main mechanics still involve wall, ceiling, and floor traps. "if core else'The cover and voice actors are unchanged. ')+'Example DS '+phrase+'.'
        lines=['# '+heading]+(['Comments 1']if comments else[])+byline.splitlines()+['Platforms','DS',relation,'This published released-edition review describes the actual original retained systems and distinct additions. '*15]
        url='https://www.destructoid.com/reviews/review-example-ds/'
        response=heading+' | Destructoid ('+url+')\nSource: open('+json.dumps({'ref_id':url,'lineno':None})+')\n'+'\n'.join('L'+str(i)+': '+line for i,line in enumerate(lines))
        raw=json.dumps({'provider':'openai-web','sourceUrl':url,'request':{'open':[{'ref_id':url}]},'responseText':response}).encode();path=Path(self.directory.name)/'package.web.json';path.write_bytes(raw);page=extract_supplemental_web(raw)
        proof.update(titleQuote=heading,datedReleaseQuote=byline,relationshipKind='includes-original-package',relationshipExcerpt=relation,assertionQuote=phrase)
        proof['primaryEvidence'].update(sourceId=Q.digest(url)[:24],sourceUrl=url,finalUrl=url,rawFile=str(path.relative_to(ROOT)),rawSha256=hashlib.sha256(raw).hexdigest(),
            textSha256=Q.digest(page['text']),title=page['title'],extractionVersion='openai-web-v1',extractionToolVersion='openai-web-v1',artifactKind='public-web-retrieval-receipt')
        return game,data,source,box,proof

    def test_entire_original_package_still_requires_actual_unchanged_mechanics(self):
        self.assertEqual(self.both(self.package_fixture()),(True,True))
        for values in [self.package_fixture(core=False),self.package_fixture(comments=True),self.package_fixture(future=True)]:
            self.assertEqual(self.both(values),(False,False))

    def test_exact_compound_review_card_devices_reject_aliases_and_unknown_tokens(self):
        valid='Example Deluxe (PS3, PS4 [reviewed], Vita)'
        expected={'PlayStation 3','PlayStation 4','PS Vita'}
        self.assertEqual(F.edition_card_devices(valid,'Example Deluxe'),expected)
        self.assertEqual(I.own_edition_devices(valid,'Example Deluxe'),expected)
        for card in ['Other Game (PS3, PS4 [reviewed], Vita)','Example Deluxe Sequel (PS3, PS4, Vita)',
                     'Example Deluxe (PS3, PC, Vita)','Example Deluxe (PS3, PS4 [planned], Vita)',
                     'Upcoming Example Deluxe (PS3, PS4, Vita)']:
            self.assertEqual(F.edition_card_devices(card,'Example Deluxe'),set())
            self.assertEqual(I.own_edition_devices(card,'Example Deluxe'),set())

    def chain_fixture(self):
        game={'id':'wikidata-Q42','name':'Example','year':1997,'platforms':['SNES','PSP','Nintendo Switch','PlayStation 4']}
        wiki='Example was released on SNES in 1997. Example: First Departure was released on PSP in 2007. Example Redux was released on Nintendo Switch and PlayStation 4 in 2019.'
        data={'sourceUrl':'https://en.wikipedia.org/wiki/Example','lastRevisionId':123,'revisionWikitext':wiki,'revisionWikitextSha256':Q.digest(wiki)}
        source={'sourceUrl':data['sourceUrl'],'sourceRevision':123,'revisionWikitextSha256':Q.digest(wiki)}
        box={'platforms':'SNES, PSP, Nintendo Switch, PlayStation 4','released':'1997; 2007; 2019'}
        common={'kind':'faithful-core-release-review','field':'platforms','metadataOnly':True,'platforms':game['platforms'],
            'sourceUrl':data['sourceUrl'],'sourceRevision':123,'sourceSha256':Q.digest(wiki),'platformFieldSha256':Q.digest(box['platforms']),
            'releaseFieldSha256':Q.digest(box['released']),'originalProduct':{'name':'Example','year':1997,'platforms':['SNES']},'basis':'Exact original-core chain.'}
        def page(name,url,heading,date,hardware,context):
            body=heading+'\n'+date+'\nGame Review\n'+hardware+'\n'+context+'\n'+('This full released-edition review describes actual player activities and distinguishes retained original systems from later additions. '*14)
            raw=('<html><head><title>'+heading+'</title></head><body><h1>'+heading+'</h1>'+''.join('<p>'+line+'</p>'for line in body.splitlines()[1:])+'</body></html>').encode()
            path=Path(self.directory.name)/name;path.write_bytes(raw);parsed=Q.extract_supplemental_html(raw)
            return {'kind':'published-review','sourceId':Q.digest(url)[:24],'sourceUrl':url,'finalUrl':url,'fetchedAt':'2026-11-23T02:00:00Z','rawFile':str(path.relative_to(ROOT)),
                'rawSha256':hashlib.sha256(raw).hexdigest(),'textSha256':Q.digest(parsed['text']),'title':parsed['title'],'extractionVersion':'visible-html-v2'}
        parent=copy.deepcopy(common);heading='Example: First Departure';dated='Review by Reviewer Name · April 6, 2008';hardware='Review Platform:\nSony PSP';assertion='The game maintains enough of the core gameplay of the original game'
        relation='Example: First Departure is an expanded Example remake. '+assertion+' to keep its original fans engaged.'
        parent.update(relatedProduct={'name':'Example: First Departure','year':2007,'platforms':['PSP']},titleQuote=heading,datedReleaseQuote=dated,hardwareQuote=hardware,
            relationshipKind='maintained-original-core',relationshipExcerpt=relation,assertionQuote=assertion,
            primaryEvidence=page('parent.html','https://www.rpgfan.com/review/example-first-departure/',heading,dated,hardware,relation))
        child=copy.deepcopy(common);heading='Example Redux Review (Switch eShop)';dated='By Reviewer on December 5, 2019';hardware='Example Redux is released on Nintendo Switch and PlayStation 4.';assertion='essentially the same game released on PSP';relation='Example was remade on PSP in 2007. Example Redux is '+assertion+', retaining real time battles and crafting.'
        child.update(relatedProduct={'name':'Example Redux','year':2019,'platforms':['Nintendo Switch','PlayStation 4']},titleQuote=heading,datedReleaseQuote=dated,hardwareQuote=hardware,
            relationshipKind='same-released-game',relationshipExcerpt=relation,assertionQuote=assertion,relationshipParent=parent['relatedProduct'],retainedCoreParent=parent,
            primaryEvidence=page('child.html','https://www.nintendolife.com/reviews/switch-eshop/example_redux',heading,dated,hardware,relation))
        return game,data,source,box,child

    def test_original_core_chain_replays_each_parent_and_all_devices(self):
        self.assertEqual(self.both(self.chain_fixture()),(True,True))
        for mutation in ('missing-parent','parent-source','wrong-parent-year','wrong-original','nested-parent','missing-device'):
            values=self.chain_fixture();game,data,source,box,proof=values
            if mutation=='missing-parent':proof.pop('retainedCoreParent')
            if mutation=='parent-source':proof['retainedCoreParent']['primaryEvidence']['rawSha256']='0'*64
            if mutation=='wrong-parent-year':proof['relationshipParent']={**proof['relationshipParent'],'year':2008}
            if mutation=='wrong-original':proof['retainedCoreParent']['originalProduct']['platforms']=['PSP']
            if mutation=='nested-parent':proof['retainedCoreParent']['retainedCoreParent']={'unreplayed':True}
            if mutation=='missing-device':proof['relatedProduct']['platforms'].append('PS Vita')
            with self.subTest(mutation=mutation):self.assertEqual(self.both(values),(False,False))

    def switch_package_fixture(self, *, parent_phrase='Improved and refined, but still fundamentally the same game', comment_date=False, package=True):
        game,data,source,box,_=self.fixture()
        game.update(year=2015,platforms=['Wii U','Nintendo Switch','Nintendo Switch 2'])
        wiki='Example was released on Wii U in 2015. Example: Definitive Edition was released for Nintendo Switch in 2025 and Nintendo Switch 2 in 2026.'
        data.update(revisionWikitext=wiki,revisionWikitextSha256=Q.digest(wiki));source['revisionWikitextSha256']=Q.digest(wiki)
        box={'platforms':'Wii U, Nintendo Switch, Nintendo Switch 2','released':'Wii U 2015; Nintendo Switch 2025; Nintendo Switch 2 2026'}
        common={'kind':'faithful-core-release-review','field':'platforms','metadataOnly':True,'platforms':game['platforms'],
            'sourceUrl':data['sourceUrl'],'sourceRevision':123,'sourceSha256':Q.digest(wiki),'platformFieldSha256':Q.digest(box['platforms']),
            'releaseFieldSha256':Q.digest(box['released']),'originalProduct':{'name':'Example','year':2015,'platforms':['Wii U']},'basis':'Exact released base-game relationship; edition additions are metadata only.'}
        def artifact(name,url,title,body,kind):
            raw=('<html><head><title>'+title+'</title></head><body><h1>'+title+'</h1><article>'+''.join('<p>'+line+'</p>'for line in body.splitlines())
                +'<p>'+'This released-edition review describes actual play and distinguishes the original campaign and combat from later additions. '*14+'</p></article></body></html>').encode()
            path=Path(self.directory.name)/name;path.write_bytes(raw);parsed=Q.extract_supplemental_html(raw)
            return {'kind':kind,'sourceId':Q.digest(url)[:24],'sourceUrl':url,'finalUrl':url,'fetchedAt':'2026-11-23T02:00:00Z',
                'rawFile':str(path.relative_to(ROOT)),'rawSha256':hashlib.sha256(raw).hexdigest(),'textSha256':Q.digest(parsed['text']),'title':parsed['title'],'extractionVersion':'visible-html-v2'}
        parent=copy.deepcopy(common);heading='Review: Example: Definitive Edition (Nintendo Switch) – Digitally Downloaded';dated='by Reviewer\nMarch 18, 2025'
        relation='Example was the original Wii U game. Example: Definitive Edition on Nintendo Switch is that game. '+parent_phrase+'.'
        body=(('Comments\n' if comment_date else '')+dated+'\n'+relation+'\nSwitch Review')
        parent.update(relatedProduct={'name':'Example: Definitive Edition','year':2025,'platforms':['Nintendo Switch']},titleQuote=heading,
            datedReleaseQuote=dated,hardwareQuote=relation,relationshipKind='same-original-game',relationshipExcerpt=relation,assertionQuote=parent_phrase,
            primaryEvidence=artifact('switch.html','https://www.digitallydownloaded.net/2025/03/review-example.html',heading,body,'published-review'))
        child=copy.deepcopy(common);heading='Example: Definitive Edition – Nintendo Switch 2 Edition';dated='System: Nintendo Switch 2 Release date: 19/02/2026'
        assertion='* Nintendo Switch game: Example: Definitive Edition'
        relation=('Includes:\n' if package else 'Graphics:\n')+'* Supports enhanced resolutions up to 4K\n'+assertion+'\nExample: Definitive Edition – Nintendo Switch 2 Edition is playable only on Nintendo Switch 2. If inserted into a Nintendo Switch console, you can play the Nintendo Switch version of the game, without any of the additional features exclusive to the Nintendo Switch 2 Edition.'
        child.update(relatedProduct={'name':'Example: Definitive Edition','year':2026,'platforms':['Nintendo Switch 2']},titleQuote=heading,
            datedReleaseQuote=dated,hardwareQuote=dated,relationshipKind='includes-retained-base-game',relationshipExcerpt=relation,assertionQuote=assertion,
            relationshipParent=copy.deepcopy(parent['relatedProduct']),retainedCoreParent=parent,
            primaryEvidence=artifact('switch2.html','https://www.nintendo.com/en-gb/Games/Nintendo-Switch-2-Edition/example.html',heading,dated+'\n'+relation,'official-product'))
        return game,data,source,box,child

    def test_included_switch_base_game_requires_replayed_original_core(self):
        self.assertEqual(self.both(self.switch_package_fixture()),(True,True))
        for values in [self.switch_package_fixture(parent_phrase='The graphics are much sharper'),
                       self.switch_package_fixture(comment_date=True),self.switch_package_fixture(package=False)]:
            self.assertEqual(self.both(values),(False,False))
        for mutation in ('missing-parent','parent-source','different-base-title','different-parent-year','nested-parent','wrong-title','unknown-device'):
            values=self.switch_package_fixture();proof=values[-1]
            if mutation=='missing-parent':proof.pop('retainedCoreParent')
            if mutation=='parent-source':proof['retainedCoreParent']['primaryEvidence']['rawSha256']='0'*64
            if mutation=='different-base-title':proof['relationshipParent']['name']='Example: Definitive Edition Sequel'
            if mutation=='different-parent-year':proof['relationshipParent']['year']=2024
            if mutation=='nested-parent':proof['retainedCoreParent']['retainedCoreParent']={'unreplayed':True}
            if mutation=='wrong-title':proof['titleQuote']='Example: Definitive Edition Sequel – Nintendo Switch 2 Edition'
            if mutation=='unknown-device':proof['relatedProduct']['platforms']=['Nintendo Switch']
            with self.subTest(mutation=mutation):self.assertEqual(self.both(values),(False,False))

    def japanese_official_fixture(self, *, positive=True):
        game,data,source,box,proof=self.fixture();game.update(year=1990,platforms=['Game Boy','NES']);wiki='Example was released for Game Boy and NES in 1990.';data.update(revisionWikitext=wiki,revisionWikitextSha256=Q.digest(wiki));source['revisionWikitextSha256']=Q.digest(wiki);box={'platforms':'Game Boy, NES','released':'Game Boy 1990; NES 1990'}
        heading='テスト／EXAMPLE';hardware='対応ハード\nファミリーコンピュータ';dated='発売日\n1990年12月26日';assertion='基本システムはゲームボーイ版を踏襲しながらも'
        context=(assertion if positive else'基本システムはゲームボーイ版から変更されました')+'、グラフィックを全編にわたってブラッシュアップ。ステージや敵の種類を増やし、ゲーム中のアクションもパワーアップ。'
        raw=('<html><title>'+heading+'</title><body><h1>'+heading+'</h1><p>'+hardware.replace('\n','</p><p>')+'</p><p>'+dated.replace('\n','</p><p>')+'</p><p>'+context+'</p><p>'+'This is the original developer official released product information and its precise date, supported hardware and retained game-system statement. '*15+'</p></body></html>').encode();path=Path(self.directory.name)/'official.html';path.write_bytes(raw);page=Q.extract_supplemental_html(raw);url='https://www.hallab.co.jp/works/detail/000001/'
        proof.update(platforms=game['platforms'],sourceSha256=Q.digest(wiki),platformFieldSha256=Q.digest(box['platforms']),releaseFieldSha256=Q.digest(box['released']),originalProduct={'name':'Example','year':1990,'platforms':['Game Boy']},relatedProduct={'name':'Example','year':1990,'platforms':['NES']},titleQuote=heading,hardwareQuote=hardware,datedReleaseQuote=dated,relationshipKind='retained-basic-system',relationshipExcerpt=context,assertionQuote=assertion)
        proof['primaryEvidence'].update(kind='official-product',sourceId=Q.digest(url)[:24],sourceUrl=url,finalUrl=url,rawFile=str(path.relative_to(ROOT)),rawSha256=hashlib.sha256(raw).hexdigest(),textSha256=Q.digest(page['text']),title=page['title'])
        return game,data,source,box,proof

    def test_literal_bilingual_official_card_and_retained_system(self):
        self.assertEqual(self.both(self.japanese_official_fixture()),(True,True))
        self.assertEqual(self.both(self.japanese_official_fixture(positive=False)),(False,False))
        for key,value in [('titleQuote','テスト／EXAMPLE 2'),('hardwareQuote','対応ハード\nゲームボーイ'),('datedReleaseQuote','発売日\n2027年12月26日')]:
            values=self.japanese_official_fixture();values[-1][key]=value
            with self.subTest(key=key):self.assertEqual(self.both(values),(False,False))

    def test_similar_core_requires_concrete_retained_training_and_progression(self):
        body=('Example has Championship mode and minigames that are nearly identical to those found in the console versions. '
              'Training raises stamina, punching power, and speed; the game plays very similarly to its console counterparts.')
        self.assertEqual(self.both(self.fixture('similar-core-mechanics',body=body)),(True,True))
        for text in [body.replace('minigames that are nearly identical to those found in the console versions','new character portraits'),
                     body.replace('the game plays very similarly','the game does not play very similarly')]:
            self.assertEqual(self.both(self.fixture('similar-core-mechanics',body=text)),(False,False))

    def test_independent_full_ledger_binding_and_missing_claim(self):
        game, data, source, box, proof = self.fixture()
        ledger = {'id': game['id'], 'name': game['name'], 'year': game['year'],
            'sourceDescriptionSha256': Q.digest(game['description']), 'expectedFields': {'platforms': game['platforms']},
            'fields': {'platforms': game['platforms']}, 'evidence': [proof]}
        game['consoleMetadataReview'] = {'reviewFile': 'scripts/console-metadata-reviews.json', 'entryId': game['id'],
            'originalIdentity': {'name': game['name'], 'year': game['year']},
            'sourceDescriptionSha256': ledger['sourceDescriptionSha256'], 'originalFields': ledger['expectedFields']}
        document = {'version': 1, 'entries': [ledger]}
        maintained = Q.applied_field_review(game, 'platforms', document)
        claim = F.replay(maintained['evidence'][0], game, data, box, Q)
        review = {'sourceIdentity': source, 'faithfulCoreReleaseReviews': [claim]}
        with patch.object(A, 'frozen_article', return_value=data), patch.object(A, 'snapshot_game_boxes', return_value=[box]):
            self.assertEqual(I.errors(game, review, document, A), [])
            self.assertTrue(I.errors(game, {'sourceIdentity': source}, document, A))
            changed = copy.deepcopy(document);changed['entries'][0]['reason'] = 'Changed ledger'
            self.assertTrue(I.errors(game, review, changed, A))


if __name__ == '__main__':
    unittest.main()
