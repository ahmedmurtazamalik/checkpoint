"""Replay allowlisted source-only reviews before merging gameplay evidence."""
from __future__ import annotations

import argparse
from collections import defaultdict
import copy
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import tempfile

from build_catalog import ROOT, load_catalog
from catalog_enrichment import apply_catalog_enrichment, read_reviews, source_hash, validate_identity
from catalog_review_queue import GAMEPLAY, QUEUE_PATH, gameplay_support
from console_metadata_quality import GAMEPLAY as RULES, load_module

DIRECTORY = ROOT / '.cache' / 'metadata-review'
REVIEW = load_module('source_review_importer', 'review-console-gameplay.py')
RUNNER = REVIEW.RUNNER
JOB_ID = re.compile(r'^\d{8}T\d{12}-[a-f0-9]{16}$')


class NonReadyGameplayReplay(ValueError):
    """An authenticated primary response no longer passes exact quote validation."""


def read_json(path):
    return RUNNER.load_model_response(path.read_text(encoding='utf-8'))


def completed_result_rows(path):
    with path.open(encoding='utf-8') as handle:
        for line in handle:
            if not line.endswith('\n'):
                break  # The source runner can still be appending this row.
            if line.strip():
                yield RUNNER.load_model_response(line)


def indexed(rows, field):
    records = {row[field]: row for row in rows}
    if len(records) != len(rows):
        raise ValueError(f'Duplicate {field} in frozen input')
    return records


def validate_source_only_command(command, job_id):
    disabled = {command[index + 1] for index, value in enumerate(command[:-1]) if value == '--disable'}
    if ('--ephemeral' not in command or 'read-only' not in command or '--search' in command
            or 'web_search="disabled"' not in command or not {'apps', 'multi_agent'} <= disabled):
        raise ValueError(f'Job was not source-only: {job_id}')


def replay_job(jobs, job_id, prepared):
    if not JOB_ID.fullmatch(job_id):
        raise ValueError(f'Malformed source-review job ID: {job_id}')
    job = jobs / job_id
    batch = read_json(job / 'input.json')['games']
    source_hash_for_job = RUNNER.source_input_hash(batch)
    if source_hash_for_job[:16] != job_id.rsplit('-', 1)[1]:
        raise ValueError(f'Batch fingerprint disagrees with its name: {job_id}')
    rows = indexed(batch, 'id')
    for identity, row in rows.items():
        if prepared.get(identity) != row:
            raise ValueError(f'Staged source input changed: {identity}')
    validate_source_only_command(read_json(job / 'command.json'), job_id)
    stats = read_json(job / 'stats.json')
    if stats.get('jobId') != job_id or stats.get('event') != 'review_completed' or stats.get('count') != len(batch):
        raise ValueError(f'Job did not publish completed validation: {job_id}')
    REVIEW.audit_source_only_events(job / 'events.jsonl')
    schema = read_json(job / 'schema.json')
    tags = schema['$defs']['review']['properties']['evidence']['items']['properties']['tag']['enum']
    if schema != REVIEW.response_schema(batch, tags):
        raise ValueError(f'Job schema differs from the runner schema: {job_id}')
    fingerprints = {name: hashlib.sha256((job / path).read_bytes()).hexdigest() for name, path in (
        ('promptSha256', 'prompt.txt'), ('responseSha256', 'response.json'),
        ('eventsSha256', 'events.jsonl'), ('schemaSha256', 'schema.json'))}
    fingerprints['batchInputSha256'] = source_hash_for_job
    records = REVIEW.validate_response(read_json(job / 'response.json'), batch, tags)
    return rows, indexed(records, 'id'), fingerprints


def bind_excerpt(row, validated, *, objective=False):
    quote = validated['excerpt']
    sources = [source for source in row['sources'] if source['url'] == validated['sourceUrl']
               and source['field'] == validated['sourceField'] and source['kind'] == validated['sourceKind']
               and REVIEW.digest(source['text']) == validated['sourceTextSha256']]
    if len(sources) != 1:
        raise ValueError(f'Quote lacks one exact source passage: {row["id"]}')
    source = sources[0]
    text = source['text']
    if source.get('sectionSha256') != REVIEW.digest(text) or not source.get('sourceSha256'):
        raise ValueError(f'Missing exact frozen-source hashes: {row["id"]}')
    if objective and (source.get('metadataOnly') or source.get('identityOnly') or 'infobox' in source['kind']):
        raise ValueError(f'Objective lacks narrative gameplay evidence: {row["id"]}')
    match = re.search(r'\s+'.join(re.escape(word) for word in quote.strip().split()), text)
    if not match or REVIEW.normalized(match[0]) != REVIEW.normalized(quote):
        raise ValueError(f'Quote cannot be replayed at a literal offset: {row["id"]}')
    return {**validated, 'excerpt': match[0], 'matchStart': match.start(), 'matchEnd': match.end()}


def match_validated_output(ready, replayed, input_row, job_id, fingerprints):
    generation = ready.get('generation', {})
    if (generation.get('jobId') != job_id or generation.get('provider') != 'codex-cli'
            or generation.get('method') != REVIEW.VERSION or generation.get('observedToolCalls') != 0
            or generation.get('searchEnabled') is not False or generation.get('appToolsEnabled') is not False
            or generation.get('internalSubagentsEnabled') is not False
            or generation.get('sourceInputHash') != RUNNER.source_input_hash(input_row)
            or generation.get('promptSha256') != fingerprints['promptSha256']):
        raise ValueError(f'Result does not match the source-only receipt: {ready["id"]}')
    if replayed.get('status') != 'ready':
        reasons = '; '.join(replayed.get('concerns', []))
        raise NonReadyGameplayReplay(f'Result does not replay as ready: {ready["id"]}. {reasons}')
    if any(ready.get(field) != value for field, value in replayed.items()):
        raise ValueError(f'Result differs from the replayed primary response: {ready["id"]}')
    return {**generation, **fingerprints}


def prepare_entry(game, prior, row, validated, approval, generation):
    identity = game['id']
    original = {'id': identity, 'name': game['name'], 'year': game['year'], 'sourceDescriptionSha256': source_hash(game)}
    if any(validated.get(key) != value for key, value in original.items()):
        raise ValueError(f'Current catalog identity or source description changed: {identity}')
    if game.get('steamId'):
        original['steamId'] = game['steamId']
    elif game.get('externalIds', {}).get('wikidata'):
        original['wikidata'] = game['externalIds']['wikidata']
    validate_identity(game, original)
    checked_at = validated['reviewedAt'][:10]
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', checked_at):
        raise ValueError(f'Invalid completed review date: {identity}')
    entry = copy.deepcopy(prior) if prior else {**original, 'checkedAt': checked_at, 'evidence': [], 'addTags': []}
    validate_identity(game, entry)
    proofs = indexed(validated['tagEvidence'], 'tag')
    allowed_tags = approval['tags']
    if (not isinstance(allowed_tags, list) or not allowed_tags or len(set(allowed_tags)) != len(allowed_tags)
            or not set(allowed_tags) <= proofs.keys()):
        raise ValueError(f'Allowlisted tags must be the reviewed specific proposals: {identity}')
    visible = {RULES.key(tag): tag for tag in game['tags'] + entry['addTags']}
    genres = {RULES.key(genre) for genre in game.get('genres', [])}
    objective_proof = validated['objectiveEvidence']
    if 'objectiveExcerpt' in approval:
        excerpt = approval['objectiveExcerpt']
        if not isinstance(excerpt, str) or REVIEW.quote_word_count(excerpt) < 5 or excerpt not in objective_proof['excerpt']:
            raise ValueError(f'Approved objective excerpt must be a literal subquote: {identity}')
        objective_proof = {**objective_proof, 'excerpt': excerpt}
    objective = bind_excerpt(row, objective_proof, objective=True)
    confirmed = []
    for tag in allowed_tags:
        key = RULES.key(tag)
        tag_name = visible.get(key, tag)
        evidence = {**bind_excerpt(row, proofs[tag]), 'tag': tag_name}
        if tag_name != visible.get(key):
            if key in genres:
                raise ValueError(f'Adding a redundant genre as a tag: {identity} {tag}')
            visible[key] = tag_name
            entry['addTags'].append(tag_name)
        elif tag_name not in entry['addTags']:
            confirmed.append(tag_name)
        if evidence not in entry['evidence']:
            entry['evidence'].append(evidence)
    word_counts = defaultdict(set)
    for item in [objective, *entry['evidence']]:
        if item.get('excerpt'):
            word_counts[item['sourceUrl']].add(item['excerpt'])
    if any(sum(REVIEW.quote_word_count(excerpt) for excerpt in quotes) > 25 for quotes in word_counts.values()):
        raise ValueError(f'Accepted quotes exceed 25 words from one source: {identity}')
    entry['queueReview'] = {'scope': GAMEPLAY, 'objective': validated['objective'],
                            'objectiveSourceUrl': objective['sourceUrl'], 'objectiveEvidence': objective['excerpt'],
                            **{key: value for key, value in objective.items() if key not in ('sourceUrl', 'excerpt')},
                            'confirmedTags': list(dict.fromkeys(confirmed)), 'generation': generation}
    return entry


@lru_cache(maxsize=128)
def load_independent_job(path):
    reviewer = load_module('imported_independent_gameplay_proof', 'review-gameplay-proof.py')
    rows, verdicts, receipt = reviewer.saved_decisions(path)
    return reviewer, indexed(rows, 'id'), verdicts, receipt


def replay_independent_proof(approval, source_row, source_output, source_generation, proof_jobs):
    identity = source_row['id']
    supplied = approval['semanticReview']
    proof_id = supplied.get('jobId', '')
    if not re.fullmatch(r'proof-[a-f0-9]{20}', proof_id):
        raise ValueError(f'Invalid independent proof job: {identity}')
    reviewer, rows, verdicts, receipt = load_independent_job(proof_jobs / proof_id)
    frozen = rows[identity]
    verdict = verdicts[identity]
    objective = reviewer.excerpt_context(source_row, source_output['objectiveEvidence'])
    tags = [{'tag': tag['tag'], **reviewer.excerpt_context(source_row, tag)} for tag in source_output['tagEvidence']]
    if (supplied != receipt or frozen['sourceJobId'] != source_generation['jobId']
            or frozen['sourceInputSha256'] != source_generation['sourceInputHash']
            or frozen['objective'] != source_output['objective'] or frozen['objectiveProof'] != objective
            or frozen['tagProofs'] != tags
            or not verdict['objectiveAccepted'] or verdict['holds']
            or approval.get('objectiveExcerpt') != verdict['objectiveExcerpt']
            or not set(approval['tags']) <= set(verdict['acceptedTags'])):
        raise ValueError(f'Independent proof does not approve the accepted claims: {identity}')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allowlist', required=True, type=Path, help='JSON mapping ID to the independently approved jobId and explicit tags')
    parser.add_argument('--input', type=Path, default=DIRECTORY / 'all-gameplay-input.jsonl')
    parser.add_argument('--results', type=Path, action='append', help='Validated source results JSONL; may be repeated')
    parser.add_argument('--jobs', type=Path, default=DIRECTORY / 'gameplay-jobs')
    parser.add_argument('--proof-jobs', type=Path, default=DIRECTORY / 'gameplay-proof-jobs')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    approval = read_json(args.allowlist)
    required = {'jobId', 'tags'}
    if not isinstance(approval, dict) or not approval or any(
            not isinstance(item, dict) or not required <= item.keys() <= required | {'objectiveExcerpt', 'semanticReview'}
            for item in approval.values()):
        raise ValueError('Supply a nonempty explicit mapping of IDs to jobId and approved tags')
    prepared = indexed(REVIEW.load_inputs(args.input), 'id')
    queue = read_json(QUEUE_PATH)['claims'][GAMEPLAY]
    if not approval.keys() <= queue.keys():
        raise ValueError('Allowlist contains an ID outside the frozen gameplay backlog')
    outputs = {}
    for path in args.results or [DIRECTORY / 'gameplay-reviews.jsonl']:
        for item in completed_result_rows(path):
            key = (item['id'], item.get('generation', {}).get('jobId'))
            if key in outputs:
                raise ValueError(f'Duplicate validated job result: {key}')
            outputs[key] = item
    actual = indexed(load_catalog(ROOT / 'dist/data/games.json.gz'), 'id')
    published = ROOT / 'scripts/gameplay-reviews.json'
    original_text = published.read_text(encoding='utf-8')
    previous = RUNNER.load_model_response(original_text)
    entries = indexed(previous['entries'], 'id')
    jobs = {}
    replacements = {}
    for identity, item in sorted(approval.items()):
        job_id = item['jobId']
        if job_id not in jobs:
            jobs[job_id] = replay_job(args.jobs, job_id, prepared)
        rows, results, fingerprints = jobs[job_id]
        result = outputs[identity, job_id]
        generation = match_validated_output(result, results[identity], rows[identity], job_id, fingerprints)
        if 'semanticReview' in item:
            generation['independentReview'] = replay_independent_proof(item, rows[identity], result, generation, args.proof_jobs)
        if entries.get(identity, {}).get('queueReview'):
            continue
        replacements[identity] = prepare_entry(actual[identity], entries.get(identity), rows[identity], result, item, generation)
    all_entries = {**entries, **replacements}
    reviews = read_reviews()
    reviews['gameplay-reviews.json'] = {**previous, 'entries': list(all_entries.values())}
    frozen = load_catalog(ROOT / '.cache/metadata-enrichment/baseline-games.json.gz')
    converted = indexed(frozen, 'id')
    apply_catalog_enrichment(frozen, reviews)
    for identity, entry in replacements.items():
        if not gameplay_support(converted[identity], entry):
            raise ValueError(f'Accepted evidence does not close the exact frozen claim: {identity}')
    if args.apply and replacements:
        with tempfile.NamedTemporaryFile(mode='w', dir=published.parent, prefix='.gameplay-', encoding='utf-8', delete=False) as handle:
            stage = Path(handle.name)
            handle.write(json.dumps(reviews['gameplay-reviews.json'], ensure_ascii=False, indent=2) + '\n')
        try:
            if published.read_text(encoding='utf-8') != original_text:
                raise ValueError('Gameplay ledger changed during validation; rerun against new state')
            stage.chmod(published.stat().st_mode)
            stage.replace(published)
        finally:
            stage.unlink(missing_ok=True)
    print(json.dumps({'validated': sorted(replacements), 'unchangedAlreadyClosed': sorted(approval.keys() - replacements.keys()),
                      'applied': bool(args.apply and replacements)}, indent=2))


if __name__ == '__main__':
    main()
