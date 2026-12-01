from pathlib import Path
import importlib.util
import sys
import json
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from console_metadata_quality import load_module

spec = importlib.util.spec_from_file_location('console_gameplay_reviewer', ROOT / 'scripts/review-console-gameplay.py')
MODULE = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = MODULE
spec.loader.exec_module(MODULE)


def source():
    text = 'Players lead a squad through turn-based combat to protect the city.'
    return {'id': 'wikidata-Q42', 'name': 'Example', 'year': 2001,
            'sourceDescriptionSha256': 'a' * 64,
            'sourceUrls': ['https://example.com/game', 'https://example.com/other'],
            'sources': [{'url': 'https://example.com/game', 'text': text, 'kind': 'official-manual', 'field': 'Gameplay'}],
            'sourceText': text}


def review():
    return {'status': 'ready', 'objective': 'Lead a squad through tactical encounters to protect the city.',
            'objectiveQuote': 'Players lead a squad through turn-based combat to protect the city.',
            'objectiveSourceUrl': 'https://example.com/game',
            'evidence': [{'tag': 'Turn-Based Combat', 'quote': 'turn-based combat', 'sourceUrl': 'https://example.com/game'}],
            'concerns': []}


class ConsoleGameplayReviewTests(unittest.TestCase):
    def test_exact_same_source_excerpts_retain_identity_and_proof(self):
        value = MODULE.validate_review(review(), source(), ['Turn-Based Combat'])
        self.assertEqual(value['id'], 'wikidata-Q42')
        self.assertEqual(value['sourceDescriptionSha256'], 'a' * 64)
        self.assertTrue(value['tagEvidence'][0]['excerptVerified'])
        self.assertEqual(value['tagEvidence'][0]['sourceTextSha256'], MODULE.digest(source()['sourceText']))

    def test_a_quote_from_a_different_source_or_invented_quote_fails(self):
        for field, value in [('sourceUrl', 'https://example.com/other'), ('quote', 'real-time combat'), ('sourceUrl', 'https://invented.example/game')]:
            candidate = review(); candidate['evidence'][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                MODULE.validate_review(candidate, source(), ['Turn-Based Combat'])

    def test_unsegmented_japanese_requires_a_complete_literal_excerpt(self):
        row = source()
        phrase = '旅の仲間とともに故郷の街を守るため戦う。'
        row['sources'][0]['text'] = phrase
        proof = MODULE.source_proof(row, row['sourceUrls'][0], phrase, minimum_words=5, narrative=True)
        self.assertEqual(proof['excerpt'], phrase)
        for excerpt in ('故郷', phrase.replace('故郷', '未来')):
            with self.subTest(excerpt=excerpt), self.assertRaises(ValueError):
                MODULE.source_proof(row, row['sourceUrls'][0], excerpt, minimum_words=5, narrative=True)

    def test_concerns_unknown_labels_and_duplicate_labels_cannot_be_ready(self):
        values = []
        value = review(); value['concerns'] = ['The article describes two different games.']; values.append(value)
        value = review(); value['evidence'][0]['tag'] = 'Invented mechanic'; values.append(value)
        value = review(); value['evidence'] *= 2; values.append(value)
        for value in values:
            with self.assertRaises(ValueError):
                MODULE.validate_review(value, source(), ['Turn-Based Combat'])

    def test_identity_only_text_cannot_establish_gameplay(self):
        row = source(); row['sources'][0]['identityOnly'] = True
        with self.assertRaises(ValueError):
            MODULE.validate_review(review(), row, ['Turn-Based Combat'])

    def test_release_history_and_prior_metadata_reviews_cannot_supply_gameplay(self):
        for kind in ('wikipedia-release-history', 'prior-primary-release-review'):
            row = source(); row['sources'][0].update(kind=kind, metadataOnly=True)
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                MODULE.validate_review(review(), row, ['Turn-Based Combat'])

    def test_plot_can_support_an_objective_but_never_a_mechanic(self):
        row = source()
        row['sources'][0].update(kind='wikipedia-plot', objectiveOnly=True)
        proof = MODULE.source_proof(row, row['sourceUrls'][0], review()['objectiveQuote'],
                                    minimum_words=5, narrative=True)
        self.assertTrue(proof['objectiveOnly'])
        with self.assertRaises(ValueError):
            MODULE.source_proof(row, row['sourceUrls'][0], 'turn-based combat')

    def test_invalid_draft_is_quarantined_and_foreign_response_identity_is_fatal(self):
        value = review(); value['evidence'][0]['quote'] = 'Not in the source'
        rows = MODULE.validate_response({'records': {'wikidata-Q42': value}}, [source()], ['Turn-Based Combat'])
        self.assertEqual(rows[0]['status'], 'needs_research')
        self.assertEqual(rows[0]['tagEvidence'], [])
        with self.assertRaises(ValueError):
            MODULE.validate_response({'records': {'wikidata-Q99': value}}, [source()], ['Turn-Based Combat'])

    def test_primary_quote_replay_hold_does_not_hide_receipt_mismatch(self):
        importer = load_module('test_gameplay_source_importer', 'import-gameplay-source-review.py')
        row = source()
        job_id = 'example'
        fingerprint = {'promptSha256': 'a' * 64}
        ready = {'id': row['id'], 'status': 'ready', 'objective': 'Published objective',
                 'generation': {'jobId': job_id, 'provider': 'codex-cli', 'method': importer.REVIEW.VERSION,
                                'observedToolCalls': 0, 'searchEnabled': False, 'appToolsEnabled': False,
                                'internalSubagentsEnabled': False,
                                'sourceInputHash': importer.RUNNER.source_input_hash(row), **fingerprint}}
        hold = {'status': 'needs_research', 'concerns': ['A bounded, exact factual excerpt is required']}
        with self.assertRaisesRegex(importer.NonReadyGameplayReplay, 'bounded, exact factual excerpt'):
            importer.match_validated_output(ready, hold, row, job_id, fingerprint)
        with self.assertRaisesRegex(ValueError, 'source-only receipt'):
            importer.match_validated_output(ready, hold, row, 'wrong-job', fingerprint)
        with self.assertRaisesRegex(ValueError, 'differs from the replayed primary response'):
            importer.match_validated_output(ready, {'status': 'ready', 'objective': 'Changed objective'},
                                            row, job_id, fingerprint)

    def test_cli_retains_configured_model_and_requests_standard(self):
        command = MODULE.RUNNER.codex_command('codex', search=False, schema_path=Path('schema.json'), response_path=Path('response.json'))
        self.assertIn('service_tier="default"', command)
        self.assertNotIn('--model', command)
        self.assertNotIn('-m', command)
        self.assertIn('web_search="disabled"', command)
        self.assertIn('read-only', command)

    def test_shared_schema_keeps_large_batches_within_property_limits(self):
        rows = [{**source(), 'id': f'wikidata-Q{index + 1}'} for index in range(64)]
        schema = MODULE.response_schema(rows, ['Turn-Based Combat'])
        self.assertEqual(len(schema['properties']['records']['required']), 64)
        self.assertEqual(schema['properties']['records']['properties'][rows[0]['id']], {'$ref': '#/$defs/review'})
        def properties(value):
            if isinstance(value, dict):
                return len(value.get('properties', {})) + sum(properties(item) for item in value.values())
            return sum(properties(item) for item in value) if isinstance(value, list) else 0
        self.assertLess(properties(schema), 100)

    def test_external_tool_events_cannot_be_recorded_as_source_only_review(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'events.jsonl'
            path.write_text(json.dumps({'type': 'item.completed', 'item': {'type': 'agent_message'}}) + '\n')
            MODULE.audit_source_only_events(path)
            for kind in ('command_execution', 'web_search', 'mcp_tool_call', 'collab_tool_call'):
                path.write_text(json.dumps({'type': 'item.completed', 'item': {'type': kind}}) + '\n')
                with self.subTest(kind=kind), self.assertRaises(ValueError):
                    MODULE.audit_source_only_events(path)

    def test_unicode_separators_inside_jsonl_source_text_are_not_record_boundaries(self):
        row = source()
        text = 'Players lead a squad.\u2028They defend the city.\u0085They use turns.'
        row['sources'][0]['text'] = text
        row['sourceText'] = text
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.jsonl'
            path.write_text(json.dumps(row, ensure_ascii=False) + '\n', encoding='utf-8')
            self.assertEqual(MODULE.load_inputs(path), [row])

    def test_equivalent_proof_verdicts_keep_the_first_receipt_and_conflicts_hold(self):
        proof = load_module('test_gameplay_proof', 'review-gameplay-proof.py')
        row = source()
        identity = row['id']
        approved = {'objectiveAccepted': True, 'acceptedTags': ['Puzzle', 'Logic'], 'holds': [],
                    'objectiveExcerpt': 'Players lead a squad through turn-based combat'}
        equivalent = {**approved, 'acceptedTags': ['Logic', 'Puzzle']}
        rejected = {'objectiveAccepted': False, 'acceptedTags': [], 'holds': ['Objective is not supported'],
                    'objectiveExcerpt': ''}
        first = {'jobId': 'first'}
        second = {'jobId': 'second'}
        third = {'jobId': 'third'}
        archives = [([row], {identity: approved}, first), ([row], {identity: equivalent}, second)]
        key = identity, MODULE.RUNNER.source_input_hash(row)
        decisions, conflicts = proof.merge_decisions(archives)
        self.assertEqual(decisions[key], (approved, first))
        self.assertEqual(conflicts, {})
        decisions, conflicts = proof.merge_decisions([*archives, ([row], {identity: rejected}, third)])
        self.assertNotIn(key, decisions)
        self.assertEqual([entry['receipt'] for entry in conflicts[key]], [first, second, third])

    def test_cjk_independent_proof_accepts_literal_clauses_and_replays_old_rule(self):
        proof = load_module('test_cjk_gameplay_proof', 'review-gameplay-proof.py')
        passage = '旅の仲間とともに故郷の街を守るため戦う。'
        row = {**source(), 'objectiveProof': {'excerpt': passage}, 'tagProofs': [{'tag': 'Combat'}]}
        identity = row['id']
        response = {'objectiveAccepted': True, 'objectiveExcerpt': passage,
                    'acceptedTags': ['Combat'], 'holds': []}
        payload = {'records': {identity: response}}
        self.assertFalse(proof.validate_response([row], payload)[identity]['objectiveAccepted'])
        localized = {**row, 'objectiveExcerptUnits': proof.CJK_UNITS}
        self.assertEqual(proof.validate_response([localized], payload), payload['records'])
        for invalid in ('故郷', passage.replace('故郷', '未来')):
            with self.subTest(invalid=invalid):
                altered = {'records': {identity: {**response, 'objectiveExcerpt': invalid}}}
                self.assertFalse(proof.validate_response([localized], altered)[identity]['objectiveAccepted'])


if __name__ == '__main__':
    unittest.main()
