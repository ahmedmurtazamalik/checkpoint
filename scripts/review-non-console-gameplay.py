#!/usr/bin/env python3
"""Replay exact cached source evidence for the frozen non-console gameplay queue."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import html
import json
from pathlib import Path
import re

from build_catalog import PINNED_REVISION, PINNED_SHA256, ROOT, load_catalog, plain_text, read_source_rows, split_list
from catalog_enrichment import read_reviews, source_hash
from catalog_review_queue import GAMEPLAY, QUEUE_PATH
import console_metadata_quality as quality

GAMEPLAY_RULES = quality.load_module('backlog_gameplay_rules', 'enrich-gameplay-metadata.py')
STEAM_MODES = {
    'Single-player': 'Singleplayer', 'Multi-player': 'Multiplayer', 'PvP': 'PvP',
    'Online PvP': 'PvP', 'LAN PvP': 'PvP', 'Shared/Split Screen PvP': 'PvP',
    'Co-op': 'Co-op', 'Online Co-op': 'Online Co-Op', 'LAN Co-op': 'Co-op',
    'Shared/Split Screen Co-op': 'Local Co-Op', 'MMO': 'Massively Multiplayer',
}
EXCLUDED_STYLE_TAGS = {'pixel graphics', 'hand drawn', 'isometric'}


def digest_file(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def scan_claims(game, passages, vocabulary):
    key = GAMEPLAY_RULES.key
    prior = {key(tag) for tag in game.get('tags', []) + game.get('genres', [])}
    evidence = GAMEPLAY_RULES.extract_evidence({**game, 'genres': []}, passages, [], vocabulary)
    eligible = [claim for claim in evidence if key(claim['tag']) not in GAMEPLAY_RULES.GENERAL | EXCLUDED_STYLE_TAGS]
    objectives, actions = quality.objective_facts(game, passages)
    return {
        'corroboratedTags': [claim for claim in eligible if key(claim['tag']) in prior],
        'candidateTags': [claim for claim in eligible if key(claim['tag']) not in prior],
        'objectiveCandidates': objectives, 'actionCandidates': actions,
    }


def steam_sources(game, row, vocabulary):
    year = re.search(r'\b(19\d{2}|20\d{2})\b', row['Release date'])
    if html.unescape(row['Name'].strip()) != game['name'] or (int(year[0]) if year else None) != game.get('year'):
        return {'hold': 'frozen-steam-identity-mismatch'}, []
    categories = split_list(row['Categories'])
    if categories != game.get('categories'):
        return {'hold': 'frozen-steam-category-vector-mismatch'}, []
    url = f'https://store.steampowered.com/app/{game["steamId"]}/'
    sources = {'sourceUrl': url, 'sourceDatasetRevision': PINNED_REVISION, 'sourceDatasetSha256': PINNED_SHA256}
    modes = [{'tag': STEAM_MODES[value], 'excerpt': value, 'sourceField': 'Categories',
              'sourceSha256': GAMEPLAY_RULES.sha256(row['Categories']), **sources}
             for value in categories if value in STEAM_MODES]
    raw = row['About the game']
    if not raw.strip() or plain_text(raw) != game.get('description'):
        return {'modeEvidence': modes, 'hold': 'no-bound-steam-publisher-description'}, []
    passages = [{'text': text, 'section': f'Steam About This Game: {section}', 'sourceRevision': PINNED_REVISION,
                 'sourceSha256': GAMEPLAY_RULES.sha256(raw), **sources}
                for section, text in GAMEPLAY_RULES.source_description_passages(raw)]
    claims = scan_claims(game, passages, vocabulary)
    # The common objective extractor adds Wikipedia licensing to its receipts.
    # The Steam publisher snapshots carry the original source's own terms.
    for claim in claims['objectiveCandidates'] + claims['actionCandidates']:
        for proof in (claim, claim.get('actorEvidence', {})):
            proof.pop('sourceLicense', None)
            proof.pop('licenseUrl', None)
    result = {'sourceIdentity': {'steamId': game['steamId'], **sources}, 'modeEvidence': modes, **claims}
    return result, passages


def wikipedia_sources(game, vocabulary):
    data, box, errors = quality.source_record(game, GAMEPLAY_RULES.CACHE_DIRS)
    if not data:
        return {'hold': 'missing-or-unresolved-exact-wikipedia-revision', 'sourceErrors': errors}, []
    identity = {'wikidata': data['wikidataId'], 'sourceUrl': data['sourceUrl'],
                'sourceRevision': data['lastRevisionId'], 'sourceSha256': data['revisionWikitextSha256'],
                'productSelection': data['qualityProductSelection']}
    scope = data['qualityProductSelection']
    if scope not in {'exact-product-title', 'exact-page-qid-single-untitled-infobox'}:
        return {'sourceIdentity': identity, 'hold': 'article-requires-edition-specific-gameplay-review'}, []
    passages = quality.source_passages(data)
    main_year = re.search(r'\b(?:is|was)\s+(?:an?\s+)?(19\d{2}|20\d{2})\b', passages[0]['text'][:650])
    year = game.get('year')
    if not year or quality.release_year(box) != year or (main_year and int(main_year[1]) != year):
        return {'sourceIdentity': identity, 'hold': 'unresolved-exact-product-release-year'}, []
    modes = GAMEPLAY_RULES.infobox_mode_passage(data, game)
    mode_evidence = GAMEPLAY_RULES.extract_evidence(game, [modes], [], vocabulary) if modes else []
    return {'sourceIdentity': identity, 'modeEvidence': mode_evidence, **scan_claims(game, passages, vocabulary)}, passages


def runner_input(game, passages, steam):
    fields = ('id', 'name', 'year', 'steamId', 'developer', 'publisher', 'platforms', 'tags', 'genres')
    sources = []
    for passage in passages:
        text = passage['text']
        if not text.strip():
            continue
        field = passage['section']
        kind = 'steam-store-gameplay' if steam else ('wikipedia-introduction' if field == 'Introduction' else 'wikipedia-gameplay')
        sources.append({'kind': kind, 'field': field, 'url': passage['sourceUrl'], 'text': text,
                        'sectionSha256': GAMEPLAY_RULES.sha256(text),
                        **{key: value for key, value in passage.items() if key not in ('section', 'sourceUrl', 'text')}})
    return {**{field: game.get(field) for field in fields}, 'sourceDescriptionSha256': source_hash(game),
            'sources': sources, 'sourceUrls': list(dict.fromkeys(item['url'] for item in sources)),
            'sourceText': '\n\n'.join(f"[{item['kind']}; {item['field']}; {item['url']}]\n{item['text']}" for item in sources)}


def review_sources(games, claims, steam_source, runner_dir=None):
    by_id = {game['id']: game for game in games}
    if len(by_id) != len(games) or not claims.keys() <= by_id.keys():
        raise ValueError('Gameplay review needs all frozen identities in a unique catalog')
    if digest_file(steam_source) != PINNED_SHA256:
        raise ValueError('Gameplay review needs the pinned Steam source with the published checksum')
    vocabulary = {GAMEPLAY_RULES.key(tag) for game in games for tag in game.get('tags', [])}
    steam_ids = {str(by_id[identity]['steamId']): identity for identity in claims if by_id[identity].get('steamId')}
    steam_rows = {}
    for row in read_source_rows(steam_source):
        steam_id = row['AppID']
        if steam_id in steam_ids:
            if steam_id in steam_rows:
                raise ValueError(f'Duplicate exact AppID in pinned Steam source: {steam_id}')
            steam_rows[steam_id] = steam_sources(by_id[steam_ids[steam_id]], row, vocabulary)
    results, inputs = {}, {'steam': [], 'wikipedia': []}
    prior = {entry['id']: entry for entry in read_reviews()['gameplay-reviews.json']['entries']} if runner_dir else {}
    for identity, reason in sorted(claims.items()):
        game = by_id[identity]
        steam_id = str(game['steamId']) if game.get('steamId') else None
        source, passages = steam_rows.get(steam_id, ({'hold': 'missing-pinned-steam-row'}, [])) if steam_id else wikipedia_sources(game, vocabulary)
        results[identity] = {'name': game['name'], 'year': game.get('year'), 'queueReason': reason,
                             'sourceDescriptionSha256': source_hash(game), **source}
        if runner_dir and passages and not prior.get(identity, {}).get('queueReview'):
            prepared = runner_input(game, passages, bool(steam_id))
            if prepared['sources']:
                inputs['steam' if steam_id else 'wikipedia'].append(prepared)
    if runner_dir:
        runner_dir.mkdir(parents=True, exist_ok=True)
        for rows in inputs.values():
            rows.sort(key=lambda row: (-(by_id[row['id']].get('reviewCount') or
                                        (by_id[row['id']].get('audience') or {}).get('count') or 0), row['id']))
        inputs['all'] = inputs['steam'] + inputs['wikipedia']
        paths = {kind: runner_dir / f'{kind}-gameplay-input.jsonl' for kind in inputs}
        if any(path.exists() for path in paths.values()):
            raise ValueError('The review directory already contains frozen inputs. Stage new inputs in a new directory.')
        for kind, output in paths.items():
            with output.open('x', encoding='ascii') as handle:
                for row in inputs[kind]:
                    handle.write(json.dumps(row, ensure_ascii=True, separators=(',', ':')) + '\n')
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', type=Path, default=ROOT / 'dist/data/games.json.gz')
    parser.add_argument('--backlog', type=Path, default=QUEUE_PATH)
    parser.add_argument('--steam-source', type=Path, default=ROOT / '.cache' / f'steam-games-{PINNED_REVISION[:8]}.csv')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--runner-dir', type=Path, help='Stage separate exact public-source inputs for the source-only review runner')
    args = parser.parse_args()
    backlog = json.loads(args.backlog.read_text(encoding='utf-8'))
    results = review_sources(load_catalog(args.catalog), backlog['claims'][GAMEPLAY], args.steam_source, args.runner_dir)
    counts = {'profiles': len(results), 'sourceBound': sum('sourceIdentity' in row and 'hold' not in row for row in results.values()),
              'withSupportedMode': sum(bool(row.get('modeEvidence')) for row in results.values()),
              'withCorroboratedSpecificTag': sum(bool(row.get('corroboratedTags')) for row in results.values()),
              'withCandidateSpecificTag': sum(bool(row.get('candidateTags')) for row in results.values()),
              'withObjectiveCandidate': sum(bool(row.get('objectiveCandidates')) for row in results.values()),
              'holds': dict(sorted(Counter(row['hold'] for row in results.values() if 'hold' in row).items()))}
    report = {'version': 1, 'backlogSha256': digest_file(args.backlog), 'catalogSha256': digest_file(args.catalog),
              'counts': counts, 'records': results}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(counts, indent=2))


if __name__ == '__main__':
    main()
