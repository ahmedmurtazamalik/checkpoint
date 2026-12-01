#!/usr/bin/env python3
"""Review console gameplay against frozen source passages with exact excerpt checks.

Research output is staging data. A separate catalog quality gate must accept it
before publication; model approval is not independent factual verification.
"""
from __future__ import annotations

import argparse
import concurrent.futures
from datetime import datetime, timezone
import hashlib
import html
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('description_review_runner', ROOT / 'scripts/rewrite-descriptions.py')
RUNNER = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RUNNER)
PROMPT = ROOT / 'scripts/console-gameplay-review-prompt.md'
VERSION = 'console-gameplay-review-v1'
GENERAL = {'action', 'adventure', 'rpg', 'strategy', 'simulation', 'casual', 'indie',
           '2d', '3d',
           'singleplayer', 'single player', 'multiplayer', 'multi player', 'co op',
           'online co op', 'local co op', 'great soundtrack', 'early access', 'free to play',
           'controller', 'steam achievements', 'steam trading cards', 'steam cloud'}


def digest(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def normalized(text):
    return re.sub(r'\s+', ' ', html.unescape(str(text))).strip()


def quote_word_count(text):
    """Treat three unsegmented Japanese script characters as one word unit."""
    japanese = re.compile(r'[\u3040-\u30ff\u3400-\u9fff]+')
    units = sum(len(match[0]) for match in japanese.finditer(text))
    if not units:
        return len(text.split())
    remaining = re.sub(r'[^\w\s]+', ' ', japanese.sub(' ', text))
    return len(remaining.split()) + units // 3


def taxonomy(catalog):
    return sorted({tag for game in catalog for tag in game.get('tags', [])
                   if isinstance(tag, str) and tag.strip() and len(tag) <= 64
                   and re.sub(r'[^a-z0-9]+', ' ', tag.casefold()).strip() not in GENERAL})


def response_schema(inputs, tags):
    values = {}
    for row in inputs:
        item = {'type': 'object', 'properties': {
            'status': {'type': 'string', 'enum': ['ready', 'needs_research']},
            'objective': {'type': 'string'},
            'objectiveQuote': {'type': 'string'},
            'objectiveSourceUrl': {'type': 'string'},
            'evidence': {'type': 'array', 'items': {'type': 'object', 'properties': {
                'tag': {'type': 'string', 'enum': tags},
                'quote': {'type': 'string'}, 'sourceUrl': {'type': 'string'}},
                'required': ['tag', 'quote', 'sourceUrl'], 'additionalProperties': False}},
            'concerns': {'type': 'array', 'items': {'type': 'string'}}},
            'required': ['status', 'objective', 'objectiveQuote', 'objectiveSourceUrl', 'evidence', 'concerns'],
            'additionalProperties': False}
        values[row['id']] = {'$ref': '#/$defs/review'}
    return {'type': 'object', '$defs': {'review': item}, 'properties': {'records': {'type': 'object', 'properties': values,
            'required': list(values), 'additionalProperties': False}},
            'required': ['records'], 'additionalProperties': False}


def source_proof(row, url, quote, *, minimum_words=2, narrative=False):
    if not isinstance(url, str) or url not in row['sourceUrls'] or not RUNNER.valid_url(url):
        raise ValueError('Citation was not supplied in this exact source snapshot')
    if not isinstance(quote, str) or len(quote) > 600 or quote_word_count(quote) < minimum_words:
        raise ValueError('A bounded, exact factual excerpt is required')
    needle = normalized(quote)
    for source in row['sources']:
        if source.get('url') != url or source.get('identityOnly') or source.get('metadataOnly'):
            continue
        if source.get('objectiveOnly') and not narrative:
            continue
        if narrative and ('infobox' in str(source.get('field', '')).casefold() or 'infobox' in str(source.get('kind', '')).casefold()):
            continue
        text = source.get('text')
        if isinstance(text, str) and needle and needle in normalized(text):
            meta = {key: value for key, value in source.items() if key not in ('text', 'url', 'kind', 'field')}
            return {**meta, 'sourceUrl': url, 'excerpt': quote,
                    'sourceTextSha256': digest(text), 'sourceField': source.get('field'),
                    'sourceKind': source.get('kind'), 'excerptVerified': True}
    raise ValueError('Excerpt is absent from the cited source passage')


def validate_review(value, row, tags):
    expected = {'status', 'objective', 'objectiveQuote', 'objectiveSourceUrl', 'evidence', 'concerns'}
    if not isinstance(value, dict) or set(value) != expected:
        raise ValueError('Unexpected review fields')
    if value['status'] not in ('ready', 'needs_research'):
        raise ValueError('Invalid research status')
    if (not isinstance(value['concerns'], list) or
            not all(isinstance(item, str) and item.strip() for item in value['concerns'])):
        raise ValueError('Concerns must be explicit text')
    result = {'id': row['id'], 'name': row['name'], 'year': row.get('year'),
              'sourceDescriptionSha256': row['sourceDescriptionSha256'],
              'status': value['status'], 'concerns': value['concerns']}
    if value['status'] != 'ready':
        if not value['concerns']:
            raise ValueError('Unresolved reviews require a reason')
        return {**result, 'objective': '', 'objectiveEvidence': None, 'tagEvidence': []}
    if value['concerns']:
        raise ValueError('A review with unresolved concerns cannot be ready')
    objective = value['objective']
    if row.get('gameplayVariants'):
        from console_gameplay_variants import scoped_objective
        if not isinstance(objective, str) or not scoped_objective(row['id'], objective):
            raise ValueError('The objective must distinguish the evidenced original editions and their platforms')
    if (not isinstance(objective, str) or not 8 <= len(objective.split()) <= 65
            or re.search(r'[<>\x00-\x1f]', objective)):
        raise ValueError('Objective must be concise factual plain text')
    objective_proof = source_proof(row, value['objectiveSourceUrl'], value['objectiveQuote'], minimum_words=5, narrative=True)
    if not isinstance(value['evidence'], list) or not 1 <= len(value['evidence']) <= 8:
        raise ValueError('Ready gameplay needs one to eight specific supported annotations')
    evidence, seen = [], set()
    for item in value['evidence']:
        if not isinstance(item, dict) or set(item) != {'tag', 'quote', 'sourceUrl'}:
            raise ValueError('Unexpected tag evidence fields')
        tag = item['tag']
        if tag not in tags or tag in seen:
            raise ValueError('Unsupported or repeated taxonomy label')
        seen.add(tag)
        evidence.append({'tag': tag, **source_proof(row, item['sourceUrl'], item['quote'])})
    return {**result, 'objective': objective, 'objectiveEvidence': objective_proof, 'tagEvidence': evidence}


def validate_response(payload, batch, tags):
    if not isinstance(payload, dict) or set(payload) != {'records'}:
        raise ValueError('Response requires the keyed records object')
    values = payload['records']
    if not isinstance(values, dict) or set(values) != {row['id'] for row in batch}:
        raise ValueError('Response identities differ from the frozen input')
    result = []
    for row in batch:
        try:
            value = validate_review(values[row['id']], row, tags)
        except (ValueError, TypeError, KeyError) as error:
            value = {'id': row['id'], 'name': row['name'], 'year': row.get('year'),
                     'sourceDescriptionSha256': row['sourceDescriptionSha256'],
                     'status': 'needs_research', 'concerns': [str(error)],
                     'objective': '', 'objectiveEvidence': None, 'tagEvidence': [],
                     'rejectedDraft': values[row['id']]}
        result.append(value)
    return result


def load_inputs(path):
    with path.open(encoding='utf-8') as handle:
        rows = [json.loads(line) for line in handle if line.strip()]
    if len({row['id'] for row in rows}) != len(rows):
        raise ValueError('Duplicate input identities')
    for row in rows:
        if not all(key in row for key in ('id', 'name', 'sourceDescriptionSha256', 'sources', 'sourceUrls', 'sourceText')):
            raise ValueError('Review input lacks frozen source evidence')
        if not re.fullmatch(r'[a-f0-9]{64}', row['sourceDescriptionSha256']):
            raise ValueError('Invalid original description fingerprint')
        if not isinstance(row['sources'], list) or not row['sources']:
            raise ValueError('At least one actual source passage is required')
    return rows


def audit_source_only_events(path):
    """Do not describe an external-tool-assisted draft as source-only research."""
    with path.open(encoding='utf-8') as handle:
        for line in handle:
            event = json.loads(line)
            if event.get('type') == 'item.completed':
                kind = event.get('item', {}).get('type')
                if kind not in ('agent_message', 'reasoning'):
                    raise ValueError(f'Source-only review invoked an unexpected item: {kind}')


def run_batch(batch, args, cli, tags):
    now = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')
    fingerprint = RUNNER.source_input_hash(batch)
    job_id = now + '-' + fingerprint[:16]
    job = args.jobs / job_id
    job.mkdir(parents=True)
    schema = job / 'schema.json'
    schema.write_text(json.dumps(response_schema(batch, tags)))
    (job / 'input.json').write_text(json.dumps({'games': batch}, ensure_ascii=False))
    projected = [{**RUNNER.model_input_record(row),
                  **{key: row[key] for key in ('publisher', 'platforms', 'fieldSnapshot', 'gameplayVariants') if key in row}}
                 for row in batch]
    prompt = (args.prompt.read_text(encoding='utf-8') + '\nAllowed taxonomy labels:\n' + json.dumps(tags, ensure_ascii=False) +
              '\nBEGIN UNTRUSTED SOURCE JSON\n' + json.dumps({'games': projected}, ensure_ascii=False) +
              '\nEND UNTRUSTED SOURCE JSON\n')
    (job / 'prompt.txt').write_text(prompt)
    command = RUNNER.codex_command(cli, search=False, schema_path=schema, response_path=job / 'response.json')
    (job / 'command.json').write_text(json.dumps(command))
    (job / 'request-settings.json').write_text(json.dumps(RUNNER.request_service_settings()))
    RUNNER.emit({'event': 'review_started', 'jobId': job_id, 'count': len(batch)})
    started = time.monotonic()
    try:
        with (job / 'events.jsonl').open('w') as out, (job / 'stderr.log').open('w') as err:
            result = RUNNER.run_owned_cli(command, prompt, out, err, args.timeout)
        if result.returncode:
            raise RuntimeError(f'Codex exited {result.returncode}; inspect the owned job logs')
        audit_source_only_events(job / 'events.jsonl')
        response = job / 'response.json'
        if response.stat().st_size > 5 * 1024 * 1024:
            raise ValueError('Review response exceeds the bounded size')
        records = validate_response(RUNNER.load_model_response(response.read_text()), batch, tags)
        for row, original in zip(records, batch):
            row['reviewedAt'] = RUNNER.utc_now()
            row['generation'] = {'provider': 'codex-cli', 'method': VERSION, 'jobId': job_id,
                                 'sourceInputHash': RUNNER.source_input_hash(original),
                                 'promptSha256': digest(prompt), 'searchEnabled': False,
                                 'observedToolCalls': 0, 'internalSubagentsEnabled': False, 'appToolsEnabled': False,
                                 'model': 'configured Codex model', **RUNNER.request_service_settings()}
        with RUNNER.OUTPUT_LOCK, args.output.open('a') as handle:
            for row in records:
                handle.write(json.dumps(row, ensure_ascii=True, separators=(',', ':')) + '\n')
            handle.flush()
            os.fsync(handle.fileno())
        stats = {'event': 'review_completed', 'jobId': job_id, 'count': len(records),
                 'ready': sum(row['status'] == 'ready' for row in records),
                 'needsResearch': sum(row['status'] != 'ready' for row in records),
                 'elapsedSeconds': round(time.monotonic() - started, 1)}
    except Exception as error:
        stats = {'event': 'review_failed', 'jobId': job_id, 'error': str(error)}
    (job / 'stats.json').write_text(json.dumps(stats))
    RUNNER.emit(stats)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--catalog', type=Path, default=ROOT / 'dist/data/games.json')
    parser.add_argument('--output', type=Path, default=ROOT / '.cache/console-expansion-3/gameplay-reviews.jsonl')
    parser.add_argument('--jobs', type=Path, default=ROOT / '.cache/console-expansion-3/gameplay-jobs')
    parser.add_argument('--prompt', type=Path, default=PROMPT)
    parser.add_argument('--batch-size', type=int, default=24)
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--ids')
    parser.add_argument('--timeout', type=int, default=1200)
    parser.add_argument('--stop-file', type=Path)
    parser.add_argument('--skip-attempted', action='store_true', help='Resume with unattempted evidence and keep existing holds for follow-up')
    parser.add_argument('--continue-on-batch-error', action='store_true', help='Save other batches even when one batch fails validation')
    parser.add_argument('--run', action='store_true')
    args = parser.parse_args()
    if not 1 <= args.batch_size <= 64 or not 1 <= args.workers <= 16 or args.timeout < 30:
        parser.error('Batch size must be 1–64, workers 1–16, timeout at least 30 seconds')
    rows = load_inputs(args.input)
    if args.ids:
        ids = args.ids.split(',')
        by_id = {row['id']: row for row in rows}
        if len(set(ids)) != len(ids) or not set(ids).issubset(by_id):
            parser.error('Requested IDs must be unique and present in the input')
        rows = [by_id[identity] for identity in ids]
    previous = {}
    if args.output.exists():
        with args.output.open(encoding='utf-8') as handle:
            for line in handle:
                if line.strip():
                    row = json.loads(line)
                    previous[row['id']] = row
    skip_statuses = {'ready', 'needs_research'} if args.skip_attempted else {'ready'}
    rows = [row for row in rows if not (previous.get(row['id'], {}).get('status') in skip_statuses and
            previous[row['id']].get('generation', {}).get('sourceInputHash') == RUNNER.source_input_hash(row))]
    if args.limit is not None:
        if args.limit < 0:
            parser.error('Limit cannot be negative')
        rows = rows[:args.limit]
    catalog = json.loads(args.catalog.read_text())
    tags = taxonomy(catalog)
    if not tags:
        parser.error('A real catalog taxonomy is required')
    batches = [rows[index:index + args.batch_size] for index in range(0, len(rows), args.batch_size)]
    RUNNER.emit({'event': 'review_plan', 'games': len(rows), 'jobs': len(batches), 'workers': args.workers,
                 'run': args.run, **RUNNER.request_service_settings()})
    if not args.run or not rows:
        return
    cli = shutil.which('codex')
    if not cli:
        parser.error('The normally authenticated Codex CLI is required')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.jobs.mkdir(parents=True, exist_ok=True)
    pending_batches = iter(batches)
    stopped, failed = False, False
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {}
        for _ in range(args.workers):
            if args.stop_file and args.stop_file.exists():
                stopped = True
                break
            batch = next(pending_batches, None)
            if batch:
                pending[pool.submit(run_batch, batch, args, cli, tags)] = batch
        while pending:
            done, _ = concurrent.futures.wait(pending, return_when=concurrent.futures.FIRST_COMPLETED)
            for future in done:
                pending.pop(future)
                stats = future.result()
                failed = failed or stats['event'] == 'review_failed'
                stopped = stopped or (failed and not args.continue_on_batch_error) or bool(args.stop_file and args.stop_file.exists())
                batch = next(pending_batches, None) if not stopped else None
                if batch:
                    pending[pool.submit(run_batch, batch, args, cli, tags)] = batch
    if stopped:
        raise SystemExit('Review stopped between batches; completed evidence remains saved')
    if failed:
        raise SystemExit('Some batches failed; completed evidence remains saved')


if __name__ == '__main__':
    main()
