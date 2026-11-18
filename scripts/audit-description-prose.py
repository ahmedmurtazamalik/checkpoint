#!/usr/bin/env python3
"""Audit authored discovery copy without treating automated checks as fact review."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PROMOTION = re.compile(r"\b(?:add to (?:your )?(?:cart|wishlist)|buy now|pre[ -]?order now|limited[ -]time offer|winner of|game of the year (?:award|edition)|system requirements|all rights reserved|features? (?:will no longer|has been discontinued)|discount code|follow us on)\b", re.I)

def shared_word_checks(records):
    """Use the publication validator's exact count and editorial exception policy."""
    script = """
import fs from 'node:fs';
import {descriptionWordCount,discoveryDescriptionWordLimits} from './scripts/discovery-descriptions.mjs';
const checks=JSON.parse(fs.readFileSync(0,'utf8')).map(record=>{
  try{return {id:record.id,words:descriptionWordCount(record.discoveryDescription),...discoveryDescriptionWordLimits(record)};}
  catch(error){return {id:record.id,error:error.message};}
});
console.log(JSON.stringify(checks));
"""
    result = subprocess.run(['node', '--input-type=module', '-e', script], cwd=ROOT,
                            input=json.dumps(list(records.values()), ensure_ascii=False),
                            text=True, capture_output=True, check=True)
    return json.loads(result.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=ROOT/'scripts/discovery-descriptions')
    parser.add_argument('--report', type=Path, default=ROOT/'.cache/description-rewrite/prose-audit.json')
    parser.add_argument('--require-all', action='store_true')
    args = parser.parse_args()
    source = json.loads(gzip.decompress((ROOT/'dist/data/games.json.gz').read_bytes()))
    games = source if isinstance(source, list) else source['games']
    catalog = {game['id']: game for game in games}
    records, issues, duplicates = {}, [], Counter()
    for file in sorted(args.directory.glob('*.jsonl')):
        for line_number, line in enumerate(file.read_text().split('\n'), 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as error:
                issues.append({'file': file.name, 'line': line_number, 'issue': f'invalid-json: {error.msg}'})
                continue
            game_id = row.get('id')
            if row.get('status') != 'complete':
                continue
            if game_id in records:
                issues.append({'id': game_id, 'issue': 'duplicate-id'})
            records[game_id] = row
            text = str(row.get('discoveryDescription') or '').strip()
            duplicates[re.sub(r'\W+', ' ', text.casefold()).strip()] += 1
            game = catalog.get(game_id)
            if not game:
                issues.append({'id': game_id, 'issue': 'unknown-id'})
                continue
            if row.get('name') != game['name']:
                issues.append({'id': game_id, 'issue': 'title-mismatch'})
            expected = hashlib.sha256(str(game.get('description') or '').encode()).hexdigest()
            if row.get('sourceDescriptionSha256') != expected:
                issues.append({'id': game_id, 'issue': 'source-hash-mismatch'})
            if PROMOTION.search(text):
                issues.append({'id': game_id, 'issue': 'promotional-or-service-copy'})
            if re.search(r'<[^>]+>|https?://|\.{3}$|…$', text):
                issues.append({'id': game_id, 'issue': 'markup-link-or-truncation'})
            if not row.get('sources'):
                issues.append({'id': game_id, 'issue': 'missing-sources'})
    for check in shared_word_checks(records):
        if 'error' in check:
            issues.append({'id': check['id'], 'issue': 'invalid-short-form-review', 'message': check['error']})
        elif not check['minimum'] <= check['words'] <= check['maximum']:
            issues.append({'id': check['id'], 'issue': 'word-count', 'words': check['words']})
    repeated = {text: count for text, count in duplicates.items() if count > 1}
    sentence_ids = {}
    for game_id, row in records.items():
        text = row.get('discoveryDescription', '')
        if re.sub(r'\W+', ' ', text.casefold()).strip() in repeated:
            issues.append({'id': game_id, 'issue': 'duplicate-description'})
        for sentence in re.split(r'(?<=[.!?])\s+', text):
            normalized = re.sub(r'\W+', ' ', sentence.casefold()).strip()
            if len(normalized.split()) >= 10:
                sentence_ids.setdefault(normalized, set()).add(game_id)
    missing = sorted(set(catalog)-set(records))
    consoles = [game for game in games if not str(game['id']).startswith('steam-')]
    samples = [game['id'] for game in games[:25]]
    samples += [games[index]['id'] for index in range(0, len(games), max(1, len(games)//100))]
    samples += [game['id'] for game in consoles[::max(1, len(consoles)//25)]]
    report = {
        'catalogCount': len(catalog), 'complete': len(set(records)&set(catalog)),
        'missingCount': len(missing), 'missingIds': missing, 'issues': issues,
        'scope': 'Mechanical copy and coverage checks only; factual claims require source-backed authoring and review.',
        'sampleIds': list(dict.fromkeys(samples)),
        'repeatedSentenceReview': [
            {'sentence': sentence, 'ids': sorted(ids)}
            for sentence, ids in sorted(sentence_ids.items()) if len(ids) >= 3
        ],
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({key: report[key] for key in ('catalogCount', 'complete', 'missingCount')} | {'issueCount': len(issues), 'report': str(args.report)}))
    if issues or args.require_all and missing:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
