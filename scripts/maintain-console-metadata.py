#!/usr/bin/env python3
"""Assemble guarded existing-console corrections and the full research sidecar.

This is a source-only staging step. It does not edit catalog output, original
source prose, authored summaries, reviews, ratings or stable identities.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import sys

from catalog_enrichment import source_hash
from console_coverage import classify_game
import console_metadata_quality as QUALITY
from console_metadata_reviews import apply_console_metadata_reviews

ROOT = Path(__file__).resolve().parents[1]
STAMP = datetime.now(timezone.utc).date().isoformat()
IMPORTER = None
DEFAULT_QUALITY_UNIVERSE = object()


def read(path):
    text = gzip.decompress(path.read_bytes()).decode() if path.suffix == '.gz' else path.read_text()
    return json.loads(text)


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
    if path.suffix == '.gz':
        path.write_bytes(gzip.compress(data, compresslevel=9, mtime=0))
    else:
        path.write_bytes(data)


def merge_documents(documents):
    """Combine disjoint field corrections, refusing conflicting research."""
    result = {}
    for document in documents:
        for entry in document.get('entries', []):
            identity = entry['id']
            entry_date = entry.get('checkedAt') or document.get('checkedAt')
            if identity not in result:
                result[identity] = copy.deepcopy(entry)
                if entry_date:
                    result[identity]['checkedAt'] = entry_date
                continue
            target = result[identity]
            for field in ('name', 'year', 'sourceDescriptionSha256'):
                if target[field] != entry[field]:
                    raise ValueError(f'Conflicting review identity {identity}: {field}')
            for field, value in entry['fields'].items():
                if field in target['fields'] and (target['fields'][field] != value or target['expectedFields'][field] != entry['expectedFields'][field]):
                    raise ValueError(f'Conflicting review field {identity}: {field}')
                target['fields'][field] = copy.deepcopy(value)
                target['expectedFields'][field] = copy.deepcopy(entry['expectedFields'][field])
            target['evidence'] += [item for item in entry['evidence'] if item not in target['evidence']]
            target['reason'] += ' ' + entry['reason']
            # A later disjoint field review must not inherit an earlier date
            # from the first ledger entry; its dated proofs are checked below.
            dates = [value for value in (target.get('checkedAt'), entry_date) if value]
            if dates:
                target['checkedAt'] = max(dates)
    return {'version': 1, 'checkedAt': STAMP, 'entries': list(result.values())}


def compact_quality(game, quality):
    identity = quality['sourceIdentity']
    sources = [identity['sourceUrl']]
    sources += [item['sourceUrl'] for label in ('tagEvidence', 'objectiveEvidence', 'modes') for item in quality.get(label, [])]
    objective = quality.get('objective') or quality['objectiveEvidence'][0]['excerpt']
    return {'version': 1, 'status': 'ready', 'recordId': game['id'],
            'sourceDescriptionSha256': source_hash(game), 'checkedAt': STAMP,
            'sourceUrl': identity['sourceUrl'], 'sourceRevision': identity.get('sourceRevision'),
            **({key: identity[key] for key in ('sourceType', 'sourceArtifactSha256')} if identity.get('sourceType') else {}),
            'objective': objective, 'sourceUrls': list(dict.fromkeys(sources)),
            'qualityFile': 'scripts/console-metadata-quality.json.gz'}


def require_gameplay_completion(quality):
    """Extraction can prepare research; completion needs an actual source review."""
    if quality.get('reviewedGameplay', {}).get('status') != 'ready':
        quality['quality']['holds'] = list(dict.fromkeys(
            quality['quality']['holds'] + ['full-gameplay-source-review-required']))
        quality['quality']['readyForAuthoring'] = False
    return quality


def quality_game_ids(games, universe=DEFAULT_QUALITY_UNIVERSE):
    """Optionally retain an exact frozen research universe after exclusions."""
    if universe is DEFAULT_QUALITY_UNIVERSE:
        return {game['id'] for game in games if not game.get('steamId')
                and classify_game(game)['status'] == 'reported-console-only'}
    identities = universe.get('gameIds') if isinstance(universe, dict) else None
    if (not isinstance(universe, dict) or universe.get('version') != 1
            or not isinstance(identities, list) or not identities
            or any(not isinstance(identity, str) or not identity for identity in identities)
            or len(set(identities)) != len(identities)):
        raise ValueError('Quality universe requires version 1 and unique nonempty gameIds')
    unknown = set(identities) - {game['id'] for game in games}
    if unknown:
        raise ValueError('Quality universe contains unknown baseline IDs: ' + ', '.join(sorted(unknown)))
    return set(identities)


def require_console_eligibility(game, quality):
    """Retained research rows cannot turn an excluded PC game into a ready one."""
    classification = classify_game(game)
    if game.get('steamId') or classification['status'] != 'reported-console-only':
        quality['quality']['holds'] = list(dict.fromkeys(
            quality['quality']['holds'] + ['record-not-console-only']))
        quality['quality']['readyForAuthoring'] = False
        quality['consoleEligibilityReview'] = {'status': 'ineligible',
            'classification': classification, 'steamIdentity': bool(game.get('steamId'))}
    return quality


def corrections_from_quality(original, game, quality):
    """Populate exact product fields; retain full evidence in the review file."""
    global IMPORTER
    if IMPORTER is None:
        IMPORTER = QUALITY.load_module('console_metadata_genre_mapping', 'expand-console-catalog.py')
    fields, evidence = {}, []
    source = quality['sourceIdentity']['sourceUrl']
    associated = quality['associatedFields']
    for field in ('developer', 'publisher', 'franchise'):
        values = associated[field]['values']
        value = ', '.join(values) if values else None
        if field != 'franchise' and not value:
            raise ValueError(f'Missing required {field}: {game["id"]}')
        if game.get(field) == value:
            continue
        fields[field] = value
        proof = associated[field].get('evidence', [])
        evidence += [{**item, 'field': field} for item in proof] or [
            {'field': field, 'sourceUrl': source, 'basis': 'The exact selected product source does not establish a franchise; unverified association is cleared.'}]
    genres = []
    for value in associated['genre']['values']:
        labels, _ = IMPORTER.source_genres(value)
        # Each explicitly supplied genre has its own primary equivalent. A
        # compound field must not drop a second genre such as sandbox merely
        # because puzzle-platform expands to several taxonomy equivalents.
        for label in labels or [value]:
            _, mapped = IMPORTER.source_genres(label)
            genres.extend(mapped[:1] or [label])
    genres = list(dict.fromkeys(genres))
    if game.get('genres') != genres:
        fields['genres'] = genres
        evidence += [{**item, 'field': 'genres'} for item in associated['genre']['evidence']]
    modes = list(dict.fromkeys(item['tag'] for item in quality['modes']))
    # Broad source-import genre categories remain; every other displayed tag
    # requires an exact own-game proof rather than a taxonomy mapping side effect.
    broad = {'Action', 'Adventure', 'RPG', 'Strategy', 'Simulation', 'Casual', 'Sports', 'Puzzle', 'Racing'}
    core = [item['tag'] for item in quality['tagEvidence'] if item.get('sourceClassification') == 'Platform Fighter']
    tags = list(dict.fromkeys(core + [tag for tag in genres if tag in broad]
                              + [item['tag'] for item in quality['tagEvidence']] + modes))
    if tags != game.get('tags'):
        fields['tags'] = tags
        evidence += [{**item, 'field': 'tags'} for item in quality['tagEvidence'] + quality['modes']]
        evidence += [{**item, 'field': 'tags', 'tags': [tag for tag in genres if tag in broad]}
                     for item in associated['genre']['evidence']]
        evidence.append({'field': 'tags', 'sourceUrl': source, 'basis': 'Remove annotations without current own-product gameplay or genre evidence; original tags remain in the guarded correction history.', 'tags': []})
    for field in ('modes', 'categories'):
        if game.get(field) != modes:
            fields[field] = modes
            evidence += [{**item, 'field': field} for item in quality['modes']]
    fields['metadataQuality'] = compact_quality(game, quality)
    evidence.append({'field': 'metadataQuality', 'sourceUrl': source,
                     'basis': 'Full exact-product identity, gameplay, explicit modes and associated-field assessment in scripts/console-metadata-quality.json.gz.'})
    return {'id': original['id'], 'name': original['name'], 'year': original.get('year'),
            'sourceDescriptionSha256': source_hash(original), 'checkedAt': STAMP,
            'expectedFields': {field: original.get(field) for field in fields},
            'fields': fields, 'evidence': evidence,
            'reason': 'Complete source-bound console gameplay and associated metadata; retain original prose, measurements and stable identities.'}


def without_ledger_hashes(value):
    if isinstance(value, dict):
        # These fields are regenerated from the combined ledger. Its latest
        # field review date can advance after unrelated metadata is added;
        # acquisition/release/identity dates remain factual and are compared.
        derived_date = (value.get('reviewFile') in QUALITY.METADATA_REVIEW_FILES
                        and bool(value.get('entryId') or value.get('reviewEntryId')))
        return {key: without_ledger_hashes(item) for key, item in value.items()
                if key != 'reviewEntrySha256' and not (derived_date and key == 'checkedAt')}
    if isinstance(value, list):
        return [without_ledger_hashes(item) for item in value]
    return value


def rebind_final_hardware_reviews(games, qualities, reviews):
    """Reproduce scoped hardware proofs against the ledger actually published.

    Gameplay assessments were made against the manual ledger before generated
    metadata fields were merged. The complete entry has a different digest.
    Re-derive only deterministic hardware provenance, refusing any change to
    source facts or the approved product scope. Model inputs remain untouched.
    """
    current = {game['id']: game for game in games}
    rebound = []

    for quality in qualities:
        previous = quality.get('sourceHardwareReview') or {}
        primary_artifact = any(item.get('primaryArtifact') or item.get('primaryReleaseArtifact')
            for proofs in previous.get('recordOnlyPlatformEvidence', {}).values() for item in proofs)
        if not (previous.get('originalProductScopeReview') or primary_artifact
                or previous.get('initialReleaseChronologyReview') or previous.get('retainedRemasterHardwareReview')
                or previous.get('retainedConsoleEditionReview')):
            continue
        game = current[quality['gameId']]
        data, box, errors = QUALITY.source_record(game, QUALITY.DEFAULT_CACHES)
        identity = quality.get('sourceIdentity') or {}
        if (data is None or data.get('sourceUrl') != identity.get('sourceUrl')
                or data.get('lastRevisionId') != identity.get('sourceRevision')
                or data.get('revisionWikitextSha256') != identity.get('revisionWikitextSha256')
                or data.get('qualityProductSelection') != identity.get('productSelection')):
            raise ValueError(f'Cannot rebind changed hardware source {game["id"]}: {errors}')
        updated = QUALITY.source_hardware_review(data, game, box, metadata_reviews=reviews)
        if without_ledger_hashes(previous) != without_ledger_hashes(updated):
            raise ValueError(f'Final ledger changes assessed hardware facts: {game["id"]}')
        quality['sourceHardwareReview'] = copy.deepcopy(updated)
        rebound.append(game['id'])
    return rebound


def rebind_final_company_reviews(games, qualities, reviews):
    """Rebind deterministic metadata-only credits; never rewrite model facts."""
    from console_contemporary_genre import KIND as contemporary_genre_kind
    from console_stardust_scope import CREDIT_KIND as stardust_credit_kind
    current = {game['id']: game for game in games}
    rebound = []
    for quality in qualities:
        fields = [field for field, info in quality.get('associatedFields', {}).items()
                  if any(item.get('kind') in {'additional-platform-company-credit', 'original-product-company-scope-review', 'primary-product-company-field-review', 'original-product-genre-scope-review', 'reviewed-company-display-parse', contemporary_genre_kind, stardust_credit_kind}
                         for item in info.get('evidence', []))]
        if not fields:
            continue
        game = current[quality['gameId']]
        fresh = QUALITY.assess_game(game, metadata_reviews=reviews)
        if fresh.get('sourceIdentity') != quality.get('sourceIdentity'):
            raise ValueError(f'Cannot rebind changed company-credit source: {game["id"]}')
        for field in fields:
            previous, updated = quality['associatedFields'][field], fresh.get('associatedFields', {}).get(field)
            if without_ledger_hashes(previous) != without_ledger_hashes(updated):
                raise ValueError(f'Final ledger changes assessed company credit: {game["id"]} {field}')
            quality['associatedFields'][field] = copy.deepcopy(updated)
            rebound.append(game['id'] + ':' + field)
    return rebound


def rebind_final_mode_reviews(games, qualities, reviews):
    """Keep reviewed mode facts identical while binding the final ledger."""
    current = {game['id']: game for game in games}
    rebound = []
    for quality in qualities:
        if not any(item.get('manualModeAugmentation') or item.get('nonModeSourceFieldReview')
                   for item in quality.get('modes', [])):
            continue
        game = current[quality['gameId']]
        fresh = QUALITY.assess_game(game, metadata_reviews=reviews)
        if fresh.get('sourceIdentity') != quality.get('sourceIdentity'):
            raise ValueError(f'Cannot rebind changed mode source: {game["id"]}')
        if without_ledger_hashes(quality['modes']) != without_ledger_hashes(fresh['modes']):
            raise ValueError(f'Final ledger changes assessed mode facts: {game["id"]}')
        quality['modes'] = copy.deepcopy(fresh['modes'])
        rebound.append(game['id'])
    return rebound


def rebind_final_faithful_reviews(games, qualities, reviews):
    """Bind unchanged release relationships to the final metadata ledger."""
    import console_faithful_core
    current = {game['id']: game for game in games}
    rebound = []
    for quality in qualities:
        previous = quality.get('faithfulCoreReleaseReviews') or []
        if not previous:
            continue
        game = current[quality['gameId']]
        data, box, errors = QUALITY.source_record(game, QUALITY.DEFAULT_CACHES)
        identity = quality.get('sourceIdentity') or {}
        if (data is None or data.get('sourceUrl') != identity.get('sourceUrl')
                or data.get('lastRevisionId') != identity.get('sourceRevision')
                or data.get('revisionWikitextSha256') != identity.get('revisionWikitextSha256')
                or data.get('qualityProductSelection') != identity.get('productSelection')):
            raise ValueError(f'Cannot rebind changed faithful-core source {game["id"]}: {errors}')
        updated = console_faithful_core.reviewed(game, data, box, QUALITY, reviews)
        if without_ledger_hashes(previous) != without_ledger_hashes(updated):
            raise ValueError(f'Final ledger changes assessed faithful-core facts: {game["id"]}')
        quality['faithfulCoreReleaseReviews'] = copy.deepcopy(updated)
        rebound.append(game['id'])
    return rebound


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, default=ROOT / '.cache/console-expansion-3/baseline/games.json.gz')
    parser.add_argument('--review', action='append', type=Path, default=[])
    parser.add_argument('--gameplay-reviews', type=Path, default=ROOT / '.cache/console-expansion-3/gameplay-reviews.jsonl')
    parser.add_argument('--jobs', type=Path, default=ROOT / '.cache/console-expansion-3/gameplay-jobs')
    parser.add_argument('--quality-universe', type=Path,
                        help='Optional version-1 gameIds document retaining the exact baseline research IDs, including later excluded records')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--quality-output', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    baseline = read(args.baseline)
    originals = {game['id']: game for game in baseline}
    games = copy.deepcopy(baseline)
    manual = merge_documents([read(path) for path in args.review])
    apply_console_metadata_reviews(games, manual)
    quality_ids = (quality_game_ids(games, read(args.quality_universe)) if args.quality_universe
                   else quality_game_ids(games))
    reviews, frozen_inputs = {}, {}
    if args.gameplay_reviews.exists():
        for line in args.gameplay_reviews.read_text().splitlines():
            row = json.loads(line)
            reviews.setdefault(row['id'], []).append(row)
    qualities, accepted, pending, failed, entries = [], [], [], [], []
    for game in games:
        if game['id'] not in quality_ids:
            continue
        quality = QUALITY.assess_game(game, metadata_reviews=manual)
        # A later deterministic source fix may resolve a phrase hold. A model
        # concern still remains a review hold until an explicit fix is supplied.
        for review in reversed(reviews.get(game['id'], [])):
            job = args.jobs / review['generation']['jobId'] / 'input.json'
            if job not in frozen_inputs:
                frozen_inputs[job] = {row['id']: row for row in read(job)['games']}
            try:
                merged = QUALITY.merge_validated_review(quality, review, frozen_inputs[job][game['id']])
            except ValueError as error:
                failed.append({'id': game['id'], 'reason': str(error), 'jobId': review['generation']['jobId']})
                continue
            quality = merged
            break
        require_gameplay_completion(quality)
        require_console_eligibility(game, quality)
        qualities.append(quality)
        if not quality['quality']['readyForAuthoring']:
            pending.append({'id': game['id'], 'name': game['name'], 'holds': quality['quality']['holds'],
                            'concerns': quality.get('reviewedGameplay', {}).get('concerns', [])})
            continue
        accepted.append(game['id'])
        entries.append(corrections_from_quality(originals[game['id']], game, quality))
    automatic = {'version': 1, 'checkedAt': STAMP, 'entries': entries}
    combined = merge_documents([manual, automatic])
    # Recheck every guard against the frozen source catalog before writing.
    final_games = copy.deepcopy(baseline)
    apply_console_metadata_reviews(final_games, combined)
    rebind_final_hardware_reviews(final_games, qualities, combined)
    rebind_final_company_reviews(final_games, qualities, combined)
    rebind_final_mode_reviews(final_games, qualities, combined)
    rebind_final_faithful_reviews(final_games, qualities, combined)
    write(args.output, combined)
    write(args.quality_output, {'version': 1, 'checkedAt': STAMP, 'entries': qualities})
    write(args.report, {'reviewedConsoleGames': len(qualities), 'ready': len(accepted),
                        'pending': pending, 'rejectedReviewBindings': failed, 'acceptedIds': accepted,
                        'retainedIneligibleIds': [quality['gameId'] for quality in qualities
                            if quality.get('consoleEligibilityReview', {}).get('status') == 'ineligible']})
    print(json.dumps({'reviewed': len(qualities), 'ready': len(accepted), 'pending': len(pending),
                      'rejectedReviewBindings': len(failed), 'output': str(args.output)}))


if __name__ == '__main__':
    main()
