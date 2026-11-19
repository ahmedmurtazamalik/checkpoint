"""Apply narrowly reviewed release-platform evidence to frozen source records."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

CORRECTIONS_PATH = Path(__file__).with_name('catalog-corrections.json')


def read_catalog_corrections():
    return json.loads(CORRECTIONS_PATH.read_text(encoding='utf-8'))


def _public_https(value):
    try:
        url = urlsplit(value)
        return url.scheme == 'https' and bool(url.hostname) and '.' in url.hostname and not url.username and not url.password
    except (TypeError, ValueError):
        return False


def correction_fields(entry):
    if not all(_public_https(entry.get(key)) for key in ('publisherUrl', 'publisherEnglishUrl', 'storeUrl')):
        raise ValueError(f"Reviewed platform correction has invalid sources: {entry.get('id')}")
    if not all(isinstance(entry.get(key), str) and entry[key].strip() for key in ('basis', 'publisherTitle', 'collection', 'collectionReleased')):
        raise ValueError(f"Reviewed platform correction lacks publisher evidence: {entry.get('id')}")
    return {
        'kind': 'included-in-publisher-windows-collection',
        'addedPlatform': entry['addPlatform'],
        'publisherTitle': entry['publisherTitle'],
        'collection': entry['collection'],
        'collectionReleased': entry['collectionReleased'],
        'basis': entry['basis'],
        'publisherUrl': entry['publisherUrl'],
        'publisherEnglishUrl': entry['publisherEnglishUrl'],
        'storeUrl': entry['storeUrl'],
    }


def apply_catalog_corrections(games, corrections=None):
    """Require exact original identity/prose/platforms; support auditing a corrected baseline."""
    corrections = corrections if corrections is not None else read_catalog_corrections()
    if corrections.get('version') != 1 or not isinstance(corrections.get('entries'), list):
        raise ValueError('Invalid catalog corrections file')
    by_id = {game['id']: game for game in games}
    if len(by_id) != len(games):
        raise ValueError('Catalog corrections require unique game IDs')
    seen, corrected = set(), 0
    for entry in corrections['entries']:
        identity = entry.get('id')
        if identity in seen:
            raise ValueError(f'Duplicate catalog correction: {identity}')
        seen.add(identity)
        game = by_id.get(identity)
        if (not game or game.get('name') != entry.get('name') or game.get('year') != entry.get('year')
                or game.get('externalIds', {}).get('wikidata') != entry.get('wikidata')
                or game.get('source', {}).get('revision') != entry.get('sourceRevision')
                or hashlib.sha256(str(game.get('description') or '').encode('utf-8')).hexdigest() != entry.get('sourceDescriptionSha256')):
            raise ValueError(f'Reviewed platform correction source identity changed: {identity}')
        expected = entry.get('expectedPlatforms')
        addition = entry.get('addPlatform')
        if not isinstance(expected, list) or not expected or addition != 'Windows' or addition in expected:
            raise ValueError(f'Invalid reviewed platform correction: {identity}')
        after = expected + [addition]
        provenance = correction_fields(entry)
        if game.get('platforms') == after and game.get('platformCorrection') == provenance:
            continue
        if game.get('platforms') != expected or game.get('platformCorrection') is not None:
            raise ValueError(f'Reviewed platform correction source platforms changed: {identity}')
        game['platforms'] = after
        game['platformCorrection'] = provenance
        corrected += 1
    return {'reviewedCorrections': len(seen), 'appliedCorrections': corrected, 'gameIds': sorted(seen), 'definition': corrections['definition']}
