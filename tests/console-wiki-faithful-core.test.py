"""Retained ports require positive relationships and two bound decisions."""
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import unittest
from unittest.mock import patch
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import console_metadata_quality as Q
import console_faithful_core as F
import console_faithful_core_audit as I
import console_wiki_faithful_core as W
import console_selected_scope as S
import console_selected_scope_audit as SA
spec = importlib.util.spec_from_file_location('wiki_core_test_audit', ROOT / 'scripts/audit-console-expansion-3.py')
A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)
spec = importlib.util.spec_from_file_location('wiki_core_test_gameplay', ROOT / 'scripts/review-console-gameplay.py')
G = importlib.util.module_from_spec(spec); spec.loader.exec_module(G)


class WikiFaithfulCoreTests(unittest.TestCase):
    def fixture(self, phrase='The game was ported to Game Boy Color in 2001.', verdict='approved', kind='port'):
        box = {'title': 'Example', 'platforms': '[[PlayStation]]<br>[[Game Boy Color]]',
            'released': 'PlayStation 2000; Game Boy Color 2001', 'developer': 'Studio', 'publisher': 'Publisher',
            'genre': 'Action', 'modes': 'Single-player'}
        intro = 'Example is a 2000 action game released for PlayStation, with a Game Boy Color release in 2001.'
        play = 'Players explore the maze, collect keys, avoid enemies and reach the exit to complete each level.'
        raw = '{{Infobox video game|' + '|'.join(key + '=' + value for key, value in box.items()) + '}}\n' + intro
        raw += '\n==Gameplay==\n' + play + '\n==Ports==\n' + phrase
        data = {'sourceUrl': 'https://en.wikipedia.org/wiki/Example', 'wikidataId': 'Q42', 'lastRevisionId': 123,
            'revisionWikitext': raw, 'revisionWikitextSha256': Q.digest(raw)}
        game = {'id': 'wikidata-Q42', 'name': 'Example', 'year': 2000, 'description': 'Preserved source prose.',
            'externalIds': {'wikidata': 'Q42'}, 'platforms': ['PlayStation', 'Game Boy Color']}
        texts = S.selected_texts(data, box, Q)
        def quote(section, excerpt):
            text = texts[section]; start = text.index(excerpt)
            return {'section': section, 'sectionSha256': Q.digest(text), 'start': start, 'end': start + len(excerpt), 'excerpt': excerpt}
        relationship = quote('Ports', phrase)
        ev = {'originalIdentity': {key: game[key] for key in ('name', 'year', 'platforms')},
            'fieldHashes': {field: Q.digest(box[field]) for field in ('platforms', 'released', 'developer', 'publisher', 'genre', 'modes')},
            'releaseIdentity': [quote('Introduction', intro), relationship], 'originalGameplay': [quote('Gameplay', play)],
            'excludedBuilds': [], 'companyPartitions': {}}
        basis = 'The complete frozen article positively identifies a released port of the original game, preserving all hardware.'
        proof = {'kind': W.KIND, 'sourceMethod': W.METHOD, 'field': 'platforms', 'metadataOnly': True,
            'platforms': game['platforms'], 'sourceUrl': data['sourceUrl'], 'sourceRevision': 123,
            'sourceSha256': data['revisionWikitextSha256'], 'platformFieldSha256': Q.digest(box['platforms']),
            'releaseFieldSha256': Q.digest(box['released']), 'basis': basis, 'selectedScopeEvidence': ev,
            'relationshipEvidence': [{'relationshipKind': kind, 'assertionQuote': phrase, 'support': relationship}]}
        facts = {'id': game['id'], 'name': game['name'], 'year': game['year'], 'platforms': game['platforms'],
            'externalIds': game['externalIds'], 'rawFields': {name: box.get(name) for name in ('platforms', 'released', 'release', 'developer', 'publisher', 'genre', 'modes')},
            'sourceValues': {name: Q.field_values(box.get(name, ''))[0] for name in ('developer', 'publisher', 'genre')},
            'sections': {key: value for key, value in texts.items() if not key.startswith('rawFields.')},
            'sourceUrl': data['sourceUrl'], 'revision': 123, 'sourceSha256': data['revisionWikitextSha256']}
        answer = {'status': 'ready', 'basis': basis, 'platforms': game['platforms'], **S.proposal_evidence(ev), 'concerns': []}
        prefix = 'Test protocol for separate source-only retention decisions, with complete public frozen article evidence.'
        protocols = {'proposal-v2': ('jobs-v2', Q.digest(prefix)), 'skeptic-v1': ('skeptic-jobs', Q.digest(prefix))}
        self.addCleanup(patch.stopall)
        patch.dict(S.REVIEW_PROTOCOLS, protocols).start(); patch.dict(SA.REVIEW_PROTOCOLS, protocols).start()
        def receipt(protocol, own, output):
            jobid = '20260101T000000Z-' + uuid.uuid4().hex[:16]
            relative = '.cache/console-review-5000/selected-scopes/' + protocols[protocol][0] + '/' + jobid
            job = ROOT / relative; job.mkdir(parents=True); self.addCleanup(shutil.rmtree, job)
            command = ['codex', '--config', 'service_tier="default"', '--disable', 'multi_agent', '--disable', 'apps',
                '--config', 'web_search="disabled"', 'exec', '--ephemeral', '--sandbox', 'read-only', '--json',
                '--output-schema', str(job / 'schema.json'), '--output-last-message', str(job / 'response.json'), '-']
            blobs = {'input.json': json.dumps([own], ensure_ascii=False), 'response.json': json.dumps({'records': {game['id']: output}}, ensure_ascii=False),
                'prompt.txt': prefix + '\nBEGIN PUBLIC FROZEN ARTICLE FACTS\n' + json.dumps([own], ensure_ascii=False) + '\nEND PUBLIC FROZEN ARTICLE FACTS\n',
                'command.json': json.dumps(command), 'schema.json': '{}'}
            for name, text in blobs.items(): (job / name).write_text(text)
            blobs['stats.json'] = json.dumps({'event': 'scope_review_completed', 'jobId': jobid, 'records': 1})
            blobs['events.jsonl'] = json.dumps({'type': 'item.completed', 'item': {'type': 'agent_message', 'text': blobs['response.json']}}) + '\n' + json.dumps({'type': 'turn.completed'}) + '\n'
            (job / 'stats.json').write_text(blobs['stats.json'])
            (job / 'events.jsonl').write_text(blobs['events.jsonl'])
            return {'protocol': protocol, 'jobId': jobid, 'jobPath': relative, 'reviewedAt': '2026-01-01',
                'artifactHashes': {name: Q.digest(value) for name, value in blobs.items()},
                'recordInputSha256': S.canonical_hash(own), 'recordOutputSha256': S.canonical_hash(output)}
        first = receipt('proposal-v2', facts, answer)
        checked = {**facts, 'completeRevisionWikitext': raw, 'proposal': {'id': game['id'], 'name': game['name'], **answer}}
        second = receipt('skeptic-v1', checked, {'status': verdict,
            'basis': 'The complete article and exact selected release field support the released original port relationship.',
            'concerns': [] if verdict == 'approved' else ['No positive retained-core relationship is established.']})
        ev['semanticReviews'] = {'proposal': first, 'skeptic': second}
        source = {'sourceUrl': data['sourceUrl'], 'sourceRevision': 123, 'revisionWikitextSha256': data['revisionWikitextSha256']}
        return game, data, source, box, proof

    def both(self, values):
        game, data, source, box, proof = values
        return bool(F.replay(proof, game, data, box, Q)), I.valid(proof, game, source, data, box, A)

    def test_released_port_preserves_all_hardware_and_original_identity(self):
        values = self.fixture(); before = copy.deepcopy(values[0])
        self.assertEqual(self.both(values), (True, True))
        self.assertEqual(values[0], before)
        self.assertEqual(self.both(self.fixture('The game received an adapted port later for Game Boy Color in 2001.')), (True, True))

    def test_unknown_remake_graphics_negation_and_future_do_not_establish_core(self):
        for phrase in ['A remake has new graphics and a different developer.',
                'The game was not ported to Game Boy Color in 2001.',
                'The game was scheduled to be ported to Game Boy Color in 2027.']:
            with self.subTest(phrase=phrase): self.assertEqual(self.both(self.fixture(phrase)), (False, False))

    def test_named_handheld_port_and_retained_original_modes_require_positive_wording(self):
        for phrase in ['The Game Gear port features two exclusive wrestlers.',
                'The handheld ports retain the original wrestlers.']:
            with self.subTest(phrase=phrase): self.assertEqual(self.both(self.fixture(phrase)), (True, True))
        phrase = 'The game features the challenge and quest modes of the DS version, but omits the puzzle mode.'
        self.assertEqual(self.both(self.fixture(phrase, kind='retained-original-modes')), (True, True))
        for phrase, kind in [('The network port features new graphics.', 'port'),
                ('The Game Gear port does not retain the original gameplay.', 'port'),
                ('The game includes new challenge and quest modes.', 'retained-original-modes'),
                ('The game does not include the challenge and quest modes of the DS version.', 'retained-original-modes')]:
            with self.subTest(phrase=phrase): self.assertEqual(self.both(self.fixture(phrase, kind=kind)), (False, False))

    def test_source_fields_quotes_platforms_and_separate_decisions_are_bound(self):
        for mutation in ['raw', 'field', 'offset', 'hardware', 'missing-review', 'rejected-review', 'typed-relationship', 'future-date']:
            values = self.fixture(verdict='needs_research' if mutation == 'rejected-review' else 'approved')
            game, data, source, box, proof = values
            if mutation == 'raw': data['revisionWikitext'] += ' changed'
            if mutation == 'field': box['released'] += ' changed'
            if mutation == 'offset': proof['relationshipEvidence'][0]['support']['start'] += 1
            if mutation == 'hardware': proof['platforms'] = ['PlayStation']
            if mutation == 'missing-review': del proof['selectedScopeEvidence']['semanticReviews']['skeptic']
            if mutation == 'typed-relationship': proof['relationshipEvidence'][0]['support']['section'] = 'rawFields.platforms'
            if mutation == 'future-date': box['released'] += '; 2027'
            with self.subTest(mutation=mutation): self.assertEqual(self.both(values), (False, False))

    def test_relationship_source_cannot_supply_gameplay_tags(self):
        game, data, source, box, proof = self.fixture()
        proof.update(reviewEntrySha256='1' * 64, reviewFile='scripts/console-metadata-reviews.json')
        prepared = F.source(proof); self.assertTrue(prepared['metadataOnly'])
        with self.assertRaisesRegex(ValueError, 'absent'):
            G.source_proof({'sourceUrls': [prepared['url']], 'sources': [prepared]}, prepared['url'], proof['relationshipEvidence'][0]['assertionQuote'])


if __name__ == '__main__':
    unittest.main()
