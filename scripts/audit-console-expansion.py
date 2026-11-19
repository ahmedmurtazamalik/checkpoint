#!/usr/bin/env python3
"""Check expansion coverage, source evidence and preservation before publication."""
from __future__ import annotations

import argparse
import copy
import gzip
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

from build_catalog import load_catalog
from catalog_corrections import apply_catalog_corrections, read_catalog_corrections
from console_coverage import classify_platforms, coverage_summary

ROOT = Path(__file__).resolve().parents[1]


def public_url(value):
    try:
        url = urlsplit(value or "")
        return url.scheme == "https" and bool(url.hostname) and not url.username and not url.password
    except (TypeError, ValueError):
        return False


def snapshot_hash(path):
    # Match load_catalog's gzip precedence, including gzip-only checkouts.
    compressed = path if path.suffix == '.gz' else path.with_suffix(path.suffix + '.gz')
    return hashlib.sha256((compressed if compressed.exists() else path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', type=Path, default=ROOT/'dist/data/games.json.gz')
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--min-console-only', type=int, default=2000)
    parser.add_argument('--description-baseline', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT/'.cache/console-expansion/release-audit.json')
    args = parser.parse_args()
    games, baseline = load_catalog(args.catalog), load_catalog(args.baseline)
    by_id = {game['id']: game for game in games}
    old = {game['id']: game for game in baseline}
    errors = []
    corrections = read_catalog_corrections()
    allowed_correction_ids = {'wikidata-Q4707360', 'wikidata-Q796643'}
    correction_entries = {entry['id']: entry for entry in corrections['entries']}
    if set(correction_entries) != allowed_correction_ids or len(corrections['entries']) != len(allowed_correction_ids):
        errors.append('Baseline platform correction exceptions changed without audit review')
    approved_corrections = []
    if len(by_id) != len(games):
        errors.append('Duplicate stable catalog IDs')
    required_corrections = set()
    for identity, game in old.items():
        if identity in allowed_correction_ids and identity in correction_entries:
            expected = copy.deepcopy(game)
            try:
                result = apply_catalog_corrections([expected], {'version': 1, 'definition': corrections['definition'],
                                                                 'entries': [correction_entries[identity]]})
            except ValueError as error:
                errors.append(f'Baseline platform correction invalid for {identity}: {error}')
                continue
            if result['appliedCorrections']:
                required_corrections.add(identity)
            if by_id.get(identity) == expected and result['appliedCorrections']:
                approved_corrections.append(identity)
                continue
            if by_id.get(identity) == expected:
                continue
        elif by_id.get(identity) == game:
            continue
        errors.append(f'Baseline record changed or missing: {identity}')
    if set(approved_corrections) != required_corrections:
        errors.append('Required reviewed baseline platform corrections did not all apply')
    added = [game for game in games if game['id'] not in old]
    for game in added:
        prefix = game['id'] + ': '
        if classify_platforms(game.get('platforms'))['status'] != 'reported-console-only':
            errors.append(prefix + 'not source-reported console/handheld-only')
        if game.get('steamId') or game.get('externalIds', {}).get('steam'):
            errors.append(prefix + 'has a Steam identity')
        for field in ('positive', 'negative', 'reviewCount', 'rating'):
            if game.get(field) is not None:
                errors.append(prefix + f'invented Steam field {field}')
        if not game.get('tags') or not game.get('year'):
            errors.append(prefix + 'missing gameplay metadata or release year')
        if not public_url(game.get('cover')):
            errors.append(prefix + 'missing external artwork link')
        if not public_url(game.get('source', {}).get('url')):
            errors.append(prefix + 'missing original source link')
        review = game.get('platformReview') or {}
        infobox = review.get('infobox') or {}
        platform_source = review.get('sourcePlatformClassification') or {}
        if (not public_url(review.get('sourceUrl')) or not review.get('revisionId') or
                not infobox.get('found') or not infobox.get('raw') or
                infobox.get('pcOrMobileIndicators') != [] or review.get('articlePortIndicators') != [] or
                platform_source.get('nonConsoleIndicators') != []):
            errors.append(prefix + 'missing or conflicting article platform/port evidence')
        prose = game.get('descriptionSource') or {}
        if not public_url(prose.get('url')) or not prose.get('revisionId') or not prose.get('license'):
            errors.append(prefix + 'missing source narrative attribution')
        if len(str(game.get('description') or '').split()) < 40:
            errors.append(prefix + 'insufficient source narrative')
    coverage = coverage_summary(games)
    if coverage['reportedConsoleOnlyCount'] < args.min_console_only:
        errors.append(f"Console coverage {coverage['reportedConsoleOnlyCount']} is below {args.min_console_only}")
    preserved_descriptions = None
    if args.description_baseline:
        current = {}
        for shard in sorted((ROOT/'scripts/discovery-descriptions').glob('*.jsonl')):
            for line in shard.read_text().splitlines():
                if line.strip():
                    record = json.loads(line)
                    current[record['id']] = record
        with gzip.open(args.description_baseline, 'rt') as handle:
            previous = [json.loads(line) for line in handle if line.strip()]
        preserved_descriptions = len(previous)
        for record in previous:
            if current.get(record['id']) != record:
                errors.append(f"Baseline authored description changed or missing: {record['id']}")
    report = {
        'passed': not errors, 'catalogCount': len(games), 'preservedBaselineRecords': len(old)-len(approved_corrections),
        'approvedBaselinePlatformCorrections': sorted(approved_corrections),
        'addedRecords': len(added), 'consoleCoverage': coverage,
        'preservedAuthoredDescriptions': preserved_descriptions,
        'catalogSha256': snapshot_hash(args.catalog),
        'baselineSha256': snapshot_hash(args.baseline), 'errors': errors,
        'limits': 'Validates source-reported platform coverage, source links and unchanged baseline data except exact reviewed publisher-backed platform corrections; does not prove exhaustive release histories, factual accuracy or image availability.',
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('passed','catalogCount','preservedBaselineRecords','addedRecords')}, indent=2))
    print(f"Reported console/handheld-only: {coverage['reportedConsoleOnlyCount']}")
    if errors:
        print('\n'.join(errors[:20]))
        raise SystemExit(1)


if __name__ == '__main__':
    main()
