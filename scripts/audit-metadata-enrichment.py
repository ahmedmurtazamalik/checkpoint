#!/usr/bin/env python3
"""Verify catalog changes against the saved baseline and produce a review queue."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from statistics import median

from build_catalog import ROOT, load_catalog
from catalog_enrichment import apply_catalog_enrichment, read_reviews
from console_coverage import coverage_summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, default=ROOT / '.cache/metadata-enrichment/baseline-games.json.gz')
    parser.add_argument('--catalog', type=Path, default=ROOT / 'dist/data/games.json.gz')
    parser.add_argument('--output', type=Path, default=ROOT / 'dist/data/metadata-enrichment-audit.json')
    args = parser.parse_args()
    before, after = load_catalog(args.baseline), load_catalog(args.catalog)
    expected = copy.deepcopy(before)
    reviews = read_reviews()
    stats = apply_catalog_enrichment(expected, reviews)
    old, actual, planned = ({game['id']: game for game in records} for records in (before, after, expected))
    errors = []
    if len(actual) != len(after) or set(old) != set(actual):
        errors.append('Stable catalog identities changed or became duplicated')
    for identity, game in actual.items():
        if game != planned.get(identity):
            errors.append(f'Catalog differs from the evidence-backed overlay: {identity}')
    rows = []
    for game in after:
        original = old.get(game['id'], {})
        tags = set(game.get('tags', []))
        source_tags = set(original.get('tags', []))
        platforms = set(game.get('platforms', []))
        old_platforms = set(original.get('platforms', []))
        if tags != source_tags or platforms != old_platforms:
            rows.append({'id': game['id'], 'name': game['name'], 'year': game.get('year'),
                         'addedTags': sorted(tags - source_tags),
                         'addedPlatforms': sorted(platforms - old_platforms),
                         'removedPlatforms': sorted(old_platforms - platforms)})
    def group(records, steam):
        selected = [game for game in records if bool(game.get('steamId')) == steam]
        counts = [len(game.get('tags', [])) for game in selected]
        return {'games': len(selected), 'medianTags': median(counts) if counts else 0,
                'atMostThreeTags': sum(count <= 3 for count in counts)}
    weak = [game for game in after if len(game.get('tags', [])) <= 3]
    # This is a review priority, not proof that every sparse record is inaccurate.
    weak.sort(key=lambda game: (bool(game.get('gameplayEnrichment')), -(game.get('reviewCount') or game.get('audience', {}).get('count') or 0), game['id']))
    platform_audit = reviews.get('release-platform-enrichment.json', {}).get('audit', {})
    replaced_platform_ids = {entry['id'] for entry in reviews.get('platform-reviews.json', {}).get('entries', []) if entry.get('mode') == 'replace'}
    retained_claim_queue = [entry for entry in platform_audit.get('retainedPlatformReviewQueue', []) if entry['id'] not in replaced_platform_ids]
    report = {'version': 1, 'checkedAt': stats['checkedAt'], 'passed': not errors,
              'catalogCount': len(after), 'baselineSha256': hashlib.sha256(args.baseline.read_bytes()).hexdigest(),
              'catalogSha256': hashlib.sha256(args.catalog.read_bytes()).hexdigest(),
              'enrichment': stats, 'changedGames': len(rows),
              'gameplay': {'before': {'steam': group(before, True), 'nonSteam': group(before, False)},
                           'after': {'steam': group(after, True), 'nonSteam': group(after, False)}},
              'platforms': {'gamesWithAdditions': sum(bool(row['addedPlatforms']) for row in rows),
                            'gamesWithRemovals': sum(bool(row['removedPlatforms']) for row in rows),
                            'addedClaims': sum(len(row['addedPlatforms']) for row in rows),
                            'removedClaims': sum(len(row['removedPlatforms']) for row in rows)},
              'consoleCoverage': coverage_summary(after),
              'remainingSparseRecords': len(weak),
              'researchCoverage': {name: {key: value for key, value in review.get('audit', {}).items() if key != 'unresolved'}
                                   for name, review in reviews.items() if review.get('audit')},
              'platformReviewQueue': [entry for entry in platform_audit.get('unresolved', []) if entry['id'] not in replaced_platform_ids][:200],
              'remainingRetainedPlatformClaimReviewRecords': len(retained_claim_queue),
              'retainedPlatformClaimReviewQueue': retained_claim_queue[:200],
              'gameplayReviewQueue': reviews.get('gameplay-enrichment.json', {}).get('unresolved', [])[:200],
              'reviewQueue': [{'id': game['id'], 'name': game['name'], 'year': game.get('year'),
                               'tags': game.get('tags'), 'platforms': game.get('platforms'),
                               'sourceUrl': game.get('source', {}).get('wikipediaUrl') or game.get('source', {}).get('url') or
                                            (f"https://store.steampowered.com/app/{game['steamId']}/" if game.get('steamId') else None)}
                              for game in weak[:200]],
              'changes': rows, 'errors': errors,
              'limits': ['Evidence extraction is conservative and is not a claim of exhaustive human factual review.',
                         'Sparse tags identify candidates for further research; they do not justify invented mechanics.',
                         'Unverified release claims are not added. Platform lists can remain incomplete.',
                         'Original source prose, authored summaries, measured reviews/ratings and stable IDs are preserved.']}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('passed', 'catalogCount', 'changedGames', 'enrichment', 'platforms', 'gameplay', 'remainingSparseRecords', 'errors')}, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
