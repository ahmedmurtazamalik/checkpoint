#!/usr/bin/env python3
"""Freeze a complete, authored console cohort and its lossless evidence sidecar.

No catalog files are built here. A failed size/quality target writes no accepted
source. Original records stay under guarded maintained-field overlays.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import gzip
import importlib.util
import json
from pathlib import Path

from catalog_enrichment import source_hash
from console_coverage import classify_game, coverage_summary
from console_metadata_reviews import apply_console_metadata_reviews

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('console_metadata_maintenance', ROOT / 'scripts/maintain-console-metadata.py')
MAINTENANCE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MAINTENANCE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, default=ROOT / '.cache/console-expansion-3/baseline/games.json.gz')
    parser.add_argument('--accepted', type=Path, required=True)
    parser.add_argument('--metadata-reviews', type=Path, required=True)
    parser.add_argument('--baseline-quality', type=Path, required=True)
    parser.add_argument('--authored', action='append', type=Path, required=True)
    parser.add_argument('--target', type=int, default=5000)
    parser.add_argument('--output', type=Path, default=ROOT / 'scripts/console-expansion-3.json')
    parser.add_argument('--quality-output', type=Path, default=ROOT / 'scripts/console-metadata-quality.json.gz')
    parser.add_argument('--report', type=Path, default=ROOT / '.cache/console-expansion-3/final-selection-report.json')
    parser.add_argument('--allow-partial', action='store_true', help='Only for an explicitly staged preflight, never final publication')
    args = parser.parse_args()
    games = MAINTENANCE.read(args.baseline)
    existing = {game['id'] for game in games}
    updates = MAINTENANCE.read(args.metadata_reviews)
    apply_console_metadata_reviews(games, updates)
    before = coverage_summary(games)
    authored = {}
    for path in args.authored:
        for line in path.read_text().splitlines():
            row = json.loads(line)
            authored.setdefault(row['id'], []).append(row)
    source = MAINTENANCE.read(args.accepted)
    accepted, held, new_quality, seen = [], [], [], set()
    needed = max(0, args.target - before['metadataReadyConsoleCount'])
    for entry in source['entries']:
        game = entry['game']
        identity = game['id']
        if identity in existing or identity in seen:
            raise ValueError(f'New source contains an existing/duplicate stable identity: {identity}')
        seen.add(identity)
        quality = game.get('metadataQuality') or {}
        draft = next((row for row in reversed(authored.get(identity, []))
                      if row.get('name') == game['name']
                      and row.get('sourceDescriptionSha256') == source_hash(game)), {})
        reason = None
        if (classify_game(game)['status'] != 'reported-console-only'
                or not quality.get('quality', {}).get('readyForAuthoring') or quality['quality'].get('holds')):
            reason = 'unresolved-product-or-metadata-proof'
        elif quality.get('reviewedGameplay', {}).get('status') != 'ready':
            reason = 'missing-complete-gameplay-source-review'
        elif (draft.get('status') != 'complete' or draft.get('name') != game['name']
              or draft.get('sourceDescriptionSha256') != source_hash(game)):
            reason = 'missing-complete-exact-source-authored-summary'
        elif not game.get('cover') or not game.get('artworkSource'):
            reason = 'missing-attributed-artwork'
        if reason:
            held.append({'id': identity, 'reason': reason})
            continue
        if len(accepted) >= needed:
            continue
        revised = copy.deepcopy(entry)
        revised['game']['metadataQuality'] = MAINTENANCE.compact_quality(game, quality)
        accepted.append(revised)
        new_quality.append(quality)
    actual = before['metadataReadyConsoleCount'] + len(accepted)
    report = {'target': args.target, 'readyExisting': before['metadataReadyConsoleCount'],
              'neededNew': needed, 'readyNew': len(accepted), 'readyTotal': actual,
              'held': held, 'pendingExisting': before.get('pendingConsoleMetadataReviewCount', 0)}
    MAINTENANCE.write(args.report, report)
    if actual < args.target and not args.allow_partial:
        raise ValueError(f'Complete console metadata target not reached: {actual}/{args.target}; see {args.report}')
    output = {key: value for key, value in source.items() if key != 'entries'}
    output.update(reviewed=actual >= args.target, completeMetadata=True, metadataReadyTarget=args.target,
                  acceptedExistingMetadataReadyCount=before['metadataReadyConsoleCount'],
                  frozenAt=datetime.now(timezone.utc).isoformat(timespec='seconds'), entries=accepted)
    data = (json.dumps(output, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
    if len(data) > 32 * 1024 * 1024 and args.output.suffix != '.gz':
        raise ValueError('New accepted source exceeds32MiB; use a gzip source and configure the builder')
    qualities = MAINTENANCE.read(args.baseline_quality)
    qualities.update(checkedAt=MAINTENANCE.STAMP,
                     definition='Frozen exact-product source proofs for the reviewed console collection. Unresolved legacy records remain explicitly held and do not contribute to the ready milestone.',
                     entries=qualities['entries'] + new_quality)
    MAINTENANCE.write(args.output, output)
    MAINTENANCE.write(args.quality_output, qualities)
    print(json.dumps(report | {'held': len(held), 'sourceBytes': len(data)}))


if __name__ == '__main__':
    main()
