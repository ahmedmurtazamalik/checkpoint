"""Apply exact-identity, evidence-backed catalog improvements after source imports.

Source descriptions, review measurements and stable identities remain intact.
Original tag/platform arrays and each improvement's evidence remain inspectable.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
FILES = ('gameplay-enrichment.json', 'gameplay-reviews.json', 'release-platform-enrichment.json', 'platform-reviews.json')
DESKTOP = {'Windows', 'macOS', 'Linux'}
MODE_TAGS = {'Singleplayer', 'Multiplayer', 'Co-op', 'Online Co-Op', 'Local Co-Op'}


def public_url(value):
    try:
        parsed = urlsplit(value)
        return (parsed.scheme == 'https' and bool(parsed.hostname) and '.' in parsed.hostname
                and not parsed.username and not parsed.password)
    except (TypeError, ValueError):
        return False


def source_hash(game):
    return hashlib.sha256(str(game.get('description') or '').encode('utf-8')).hexdigest()


def read_reviews(directory=None):
    directory = Path(directory) if directory else Path(__file__).parent
    result = {}
    for filename in FILES:
        path = directory / filename
        if path.exists():
            result[filename] = json.loads(path.read_text(encoding='utf-8'))
    return result


def validate_identity(game, entry):
    identity = entry.get('id')
    if not game or game.get('name') != entry.get('name') or game.get('year') != entry.get('year'):
        raise ValueError(f'Enrichment source identity changed: {identity}')
    for field, actual in [('steamId', game.get('steamId')),
                          ('wikidata', game.get('externalIds', {}).get('wikidata'))]:
        if field in entry and entry[field] != actual:
            identity_evidence = entry.get('identityEvidence') or {}
            if (field == 'wikidata' and actual is None and game.get('steamId')
                    and identity_evidence.get('kind') == 'exact-steam-app-id'
                    and identity_evidence.get('steamId') == game['steamId']
                    and identity_evidence.get('wikidata') == entry[field]
                    and identity_evidence.get('property') == 'P1733'
                    and identity_evidence.get('url') == f"https://www.wikidata.org/wiki/{entry[field]}"):
                continue
            raise ValueError(f'Enrichment source identity changed: {identity} ({field})')
    if entry.get('sourceDescriptionSha256') and entry['sourceDescriptionSha256'] != source_hash(game):
        raise ValueError(f'Enrichment source description changed: {identity}')


def apply_catalog_enrichment(games, reviews=None, *, allow_missing=False):
    """Validate the entire overlay before mutating any catalog record."""
    reviews = read_reviews() if reviews is None else reviews
    by_id = {game['id']: game for game in games}
    if len(by_id) != len(games):
        raise ValueError('Catalog enrichment requires unique stable IDs')
    changes = {}
    tag_ids, platform_ids = set(), set()
    for filename in FILES:
        document = reviews.get(filename)
        if document is None:
            continue
        if document.get('version') != 1 or not isinstance(document.get('entries'), list):
            raise ValueError(f'Invalid enrichment document: {filename}')
        seen = set()
        for entry in document['entries']:
            identity = entry.get('id')
            if identity in seen:
                raise ValueError(f'Duplicate enrichment identity in {filename}: {identity}')
            seen.add(identity)
            original = by_id.get(identity)
            if original is None and allow_missing:
                continue
            validate_identity(original, entry)
            game = changes.setdefault(identity, copy.deepcopy(original))
            checked = entry.get('checkedAt') or document.get('checkedAt')
            if not isinstance(checked, str) or len(checked) < 10:
                raise ValueError(f'Enrichment requires a review date: {identity}')
            if filename.startswith('gameplay-'):
                tags, evidence = entry.get('addTags'), entry.get('evidence')
                if (not isinstance(tags, list) or not tags or len(set(tags)) != len(tags)
                        or not all(isinstance(tag, str) and tag.strip() for tag in tags)
                        or not isinstance(evidence, list) or not evidence
                        or not entry.get('sourceDescriptionSha256')):
                    raise ValueError(f'Invalid gameplay enrichment: {identity}')
                supported = set()
                for item in evidence:
                    if not public_url(item.get('sourceUrl')):
                        raise ValueError(f'Gameplay enrichment lacks a public source: {identity}')
                    supported.update(item.get('tags', [item.get('tag')]))
                    if not (item.get('excerpt') or item.get('sourceExcerpt') or item.get('basis') or item.get('match')):
                        raise ValueError(f'Gameplay enrichment lacks factual evidence: {identity}')
                if not set(tags).issubset(supported):
                    raise ValueError(f'Unsupported gameplay tag: {identity}')
                before = entry.get('originalTags', game.get('gameplayEnrichment', {}).get('originalTags', game.get('tags', [])))
                if not isinstance(before, list):
                    raise ValueError(f'Invalid original gameplay tags: {identity}')
                if identity not in tag_ids:
                    previous = game.get('gameplayEnrichment') or {}
                    expected_tags = list(dict.fromkeys(before + previous.get('addedTags', [])))
                    if game.get('tags', []) != expected_tags:
                        raise ValueError(f'Enrichment source tags changed: {identity}')
                    game['gameplayEnrichment'] = {'checkedAt': checked, 'sourceDescriptionSha256': entry['sourceDescriptionSha256'],
                                                 'originalTags': before, 'addedTags': [], 'evidence': [], 'reviewFiles': []}
                provenance = game['gameplayEnrichment']
                if before != provenance['originalTags']:
                    raise ValueError(f'Enrichment original tag evidence conflicts: {identity}')
                provenance['checkedAt'] = max(checked, provenance['checkedAt'])
                provenance['addedTags'] = list(dict.fromkeys(provenance['addedTags'] + tags))
                provenance['evidence'].extend(item for item in evidence if item not in provenance['evidence'])
                provenance['reviewFiles'].append(filename)
                game['tags'] = list(dict.fromkeys(before + provenance['addedTags']))
                tag_ids.add(identity)
                continue
            platforms, sources, mode = entry.get('platforms'), entry.get('sources'), entry.get('mode')
            if (not isinstance(platforms, list) or not platforms or len(set(platforms)) != len(platforms)
                    or not all(isinstance(value, str) and value.strip() for value in platforms)
                    or mode not in ('add', 'replace') or not entry.get('reason')
                    or not isinstance(sources, list) or not sources):
                raise ValueError(f'Invalid platform enrichment: {identity}')
            supported = set()
            for item in sources:
                if not public_url(item.get('url')) or not item.get('basis'):
                    raise ValueError(f'Platform enrichment lacks factual evidence: {identity}')
                supported.update(item.get('platforms', []))
            before = game.get('platforms', [])
            expected = entry.get('expectedPlatforms')
            source_before = original.get('metadataEnrichment', {}).get('originalPlatforms', original.get('platforms', []))
            if expected is not None and expected not in (source_before, original.get('platforms', []), before):
                raise ValueError(f'Enrichment source platforms changed: {identity}')
            after = list(dict.fromkeys(before + platforms)) if mode == 'add' else platforms[:]
            # A rerun can temporarily restore an original imported claim before
            # a later curated replacement removes it again. Retaining that
            # original claim is not a newly researched release assertion.
            additions = set(after) - (set(before) | set(source_before))
            # Existing Steam desktop support comes from the storefront snapshot.
            if original.get('steamId') and (set(after) & DESKTOP) != (set(source_before) & DESKTOP):
                raise ValueError(f'Enrichment cannot change Steam desktop OS support: {identity}')
            if not additions.issubset(supported):
                raise ValueError(f'Unsupported platform addition: {identity}')
            provenance = game.setdefault('metadataEnrichment', {'checkedAt': checked, 'originalPlatforms': source_before, 'platformReviews': []})
            provenance['checkedAt'] = max(checked, provenance.get('checkedAt', checked))
            record = {'reviewFile': filename, 'mode': mode, 'platforms': platforms, 'sources': sources,
                      'reason': entry['reason'], 'checkedAt': checked}
            if entry.get('identityEvidence'):
                record['identityEvidence'] = entry['identityEvidence']
            if record not in provenance['platformReviews']:
                provenance['platformReviews'].append(record)
            game['platforms'] = after
            if after != source_before:
                platform_ids.add(identity)
    for identity, game in changes.items():
        by_id[identity].clear()
        by_id[identity].update(game)
    added_tags = sum(len(set(by_id[identity]['tags']) - set(by_id[identity]['gameplayEnrichment']['originalTags'])) for identity in tag_ids)
    mode_ids = {identity for identity in tag_ids if set(by_id[identity]['gameplayEnrichment']['addedTags']) & MODE_TAGS}
    mechanic_ids = {identity for identity in tag_ids if set(by_id[identity]['gameplayEnrichment']['addedTags']) - MODE_TAGS}
    added_modes = sum(len(set(by_id[identity]['gameplayEnrichment']['addedTags']) & MODE_TAGS) for identity in tag_ids)
    platform_ids = {identity for identity, game in changes.items() if game.get('metadataEnrichment') and game['platforms'] != game['metadataEnrichment']['originalPlatforms']}
    return {'checkedAt': max((doc.get('checkedAt', '') for doc in reviews.values()), default=''),
            'gameplayEnrichedGames': len(tag_ids), 'addedGameplayTags': added_tags,
            'mechanicsOrStyleEnrichedGames': len(mechanic_ids), 'playModeEnrichedGames': len(mode_ids), 'addedPlayModeTags': added_modes,
            'platformCorrectedGames': len(platform_ids), 'reviewedPlatformGames': len({identity for identity, game in changes.items() if game.get('metadataEnrichment')}),
            'definition': 'Exact-identity source-backed gameplay and released-platform improvements; source prose, review measurements, stable IDs and original tag/platform arrays are retained.'}
