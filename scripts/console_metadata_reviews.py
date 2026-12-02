"""Apply guarded console catalog corrections without changing original prose.

Full proofs stay in versioned research files; runtime records retain compact
source references, original field values and the accepted quality assessment.
"""
from __future__ import annotations

import copy
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

from catalog_enrichment import public_url, source_hash
from console_coverage import classify_platforms

PATH = Path(__file__).with_name('console-metadata-reviews.json')
FIELDS = {'name', 'year', 'developer', 'publisher', 'franchise', 'genres', 'tags', 'categories',
          'platforms', 'modes', 'releaseDate', 'cover', 'artworkSource', 'metadataQuality',
          'consoleExclusivityReview', 'externalIds', 'url'}
LIST_FIELDS = {'genres', 'tags', 'platforms', 'modes', 'categories'}


def read_console_metadata_reviews(path=PATH):
    return json.loads(Path(path).read_text()) if Path(path).exists() else {'version': 1, 'entries': [], 'checkedAt': ''}


def validate_field(field, value, game):
    if field in LIST_FIELDS:
        if (not isinstance(value, list) or not value
                or not all(isinstance(item, str) and item.strip() for item in value)
                or len(value) != len(set(value))):
            raise ValueError(f'Invalid console metadata array: {game["id"]} ({field})')
    elif field == 'year':
        if not isinstance(value, int) or isinstance(value, bool) or not 1970 <= value <= 2100:
            raise ValueError(f'Invalid release year: {game["id"]}')
    elif field in {'name', 'developer', 'publisher', 'franchise'}:
        if field == 'franchise' and value is None:
            return
        if field == 'developer' and value is None:
            from console_uncanny_x_men_publisher import GAME_ID
            if game.get('id') == GAME_ID:
                return
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f'Invalid console metadata text: {game["id"]} ({field})')
    elif field == 'url':
        from console_kingdom_hearts_coded_profile import GAME_ID, PROFILE_URL
        if game.get('id') != GAME_ID or value != PROFILE_URL:
            raise ValueError(f'Invalid exact original game URL: {game["id"]}')
    elif field == 'cover':
        if not public_url(value):
            raise ValueError(f'Invalid console artwork URL: {game["id"]}')
    elif field == 'artworkSource':
        if not isinstance(value, dict) or not any(public_url(value.get(key)) for key in ('fileUrl', 'sourceUrl', 'url', 'gameUrl')):
            raise ValueError(f'Artwork attribution needs an actual public source: {game["id"]}')
    elif field == 'releaseDate':
        if not isinstance(value, str) or not re.fullmatch(r'\d{4}(?:-\d{2}(?:-\d{2})?)?', value):
            raise ValueError(f'Invalid console release date: {game["id"]}')
    elif field == 'metadataQuality':
        if (not isinstance(value, dict) or value.get('version') != 1 or value.get('status') != 'ready'
                or value.get('sourceDescriptionSha256') != source_hash(game)
                or value.get('recordId') != game['id'] or not value.get('checkedAt')
                or not isinstance(value.get('objective'), str) or not value['objective'].strip()
                or not isinstance(value.get('sourceUrls'), list) or not value['sourceUrls']
                or not all(public_url(url) for url in value['sourceUrls'])
                or value.get('qualityFile') != 'scripts/console-metadata-quality.json.gz'):
            raise ValueError(f'Incomplete console quality reference: {game["id"]}')
    elif field == 'consoleExclusivityReview':
        if (not isinstance(value, dict) or value.get('status') != 'not-console-exclusive'
                or not value.get('reason') or not value.get('checkedAt')
                or not isinstance(value.get('relatedReleases'), list) or not value['relatedReleases']):
            raise ValueError(f'Incomplete core-game release review: {game["id"]}')
        for release in value['relatedReleases']:
            if (not isinstance(release, dict) or not release.get('name') or not release.get('basis')
                    or not public_url(release.get('sourceUrl')) or release.get('released') is not True
                    or release.get('playableCoreGame') is not True
                    or not classify_platforms(release.get('platforms'))['nonConsolePlatforms']):
                raise ValueError(f'Core-game exclusion needs an actual playable non-console release: {game["id"]}')
            if release.get('releaseDate') and (not re.fullmatch(r'\d{4}(?:-\d{2}(?:-\d{2})?)?', release['releaseDate'])
                    or release['releaseDate'] > value['checkedAt'][:len(release['releaseDate'])]):
                raise ValueError(f'Core-game exclusion cannot depend on a future release: {game["id"]}')
    elif field == 'externalIds':
        original = (game.get('consoleMetadataReview', {}).get('originalFields', {}).get('externalIds')
                    or game.get('externalIds'))
        if (not isinstance(original, dict) or not isinstance(value, dict)
                or not isinstance(original.get('igdbSlug'), str) or not original['igdbSlug']
                or not re.fullmatch(r'Q[1-9]\d*', str(original.get('wikidata', '')))
                or game.get('id') != 'wikidata-' + original['wikidata']
                or value != {key: item for key, item in original.items() if key != 'igdbSlug'}):
            raise ValueError(f'Console external-ID review may only remove igdbSlug: {game["id"]}')


def external_id_source(game):
    """Resolve the existing exact product through its immutable Wikidata ID."""
    import console_metadata_quality as quality
    data, _, errors = quality.source_record(game, quality.DEFAULT_CACHES)
    if data is None or errors:
        raise ValueError(f'Console external-ID review lacks exact own product source: {game["id"]}')
    return data


def validate_external_id_clear(game, expected, value, proofs, checked):
    """A foreign locator can be removed; this cannot establish a replacement."""
    validate_field('externalIds', value, game)
    own = [proof for proof in proofs if proof.get('kind') == 'exact-own-wikipedia-identity']
    foreign = [proof for proof in proofs if proof.get('kind') == 'foreign-igdb-product-locator']
    if len(own) != 1 or len(foreign) != 1 or len(proofs) != 2:
        raise ValueError(f'Console external-ID clear needs own and foreign identity proofs: {game["id"]}')
    own, foreign = own[0], foreign[0]
    data = external_id_source(game)
    raw = data.get('revisionWikitext', '')
    raw_sha = hashlib.sha256(raw.encode()).hexdigest()
    qid = expected.get('wikidata') if isinstance(expected, dict) else None
    if (not qid or game.get('id') != 'wikidata-' + qid or data.get('wikidataId') != qid
            or not raw or data.get('revisionWikitextSha256') != raw_sha
            or own.get('sourceUrl') != data.get('sourceUrl')
            or own.get('wikidataId') != qid or own.get('recordName') != game.get('name')
            or own.get('recordYear') != game.get('year')
            or own.get('sourceRevision') != data.get('lastRevisionId')
            or own.get('sourceSha256') != raw_sha):
        raise ValueError(f'Console external-ID own identity snapshot changed: {game["id"]}')
    receipt = foreign.get('retrievalReceipt')
    expected_url = 'https://www.igdb.com/games/' + expected['igdbSlug']
    foreign_title, foreign_year = foreign.get('productTitle'), foreign.get('releaseYear')
    try:
        receipt_date = datetime.fromisoformat(receipt['retrievedAt'].replace('Z', '+00:00')).date().isoformat()
    except (TypeError, KeyError, ValueError):
        raise ValueError(f'Console external-ID foreign retrieval date is invalid: {game["id"]}')
    title_key = lambda title: re.sub(r'[^a-z0-9]', '', str(title).casefold())
    if (foreign.get('sourceUrl') not in {expected_url, expected_url + '/presskit'}
            or foreign.get('namespace') != 'igdbSlug' or foreign.get('expectedValue') != expected['igdbSlug']
            or not isinstance(foreign_title, str) or not foreign_title.strip()
            or title_key(foreign_title) == title_key(game.get('name'))
            or not isinstance(foreign_year, int) or isinstance(foreign_year, bool)
            or not 1970 <= foreign_year <= 2100 or foreign_year == game.get('year')
            or not isinstance(receipt, dict) or receipt.get('version') != 1
            or receipt.get('method') != 'public-web-document-title-retrieval'
            or receipt.get('contentScope') != 'document-title-only'
            or receipt.get('sourceUrl') != foreign['sourceUrl']
            or receipt.get('documentTitle') not in {f'{foreign_title} ({foreign_year})',
                                                  f'{foreign_title} ({foreign_year}) | IGDB.com'}
            or receipt.get('humanVerified') is not False or receipt_date > checked[:10]
            or foreign.get('receiptSha256') != hashlib.sha256(json.dumps(receipt, ensure_ascii=False,
                    sort_keys=True, separators=(',', ':')).encode()).hexdigest()):
        raise ValueError(f'Console external-ID foreign product evidence changed: {game["id"]}')


def apply_console_metadata_reviews(games, reviews=None, *, allow_missing=False,
                                   review_file='scripts/console-metadata-reviews.json'):
    if review_file not in {'scripts/console-metadata-reviews.json', 'scripts/console-expansion-3-metadata-reviews.json'}:
        raise ValueError('Unknown versioned console metadata review ledger')
    reviews = read_console_metadata_reviews() if reviews is None else reviews
    if reviews.get('version') != 1 or not isinstance(reviews.get('entries'), list):
        raise ValueError('Invalid maintained console metadata document')
    by_id = {game['id']: game for game in games}
    if len(by_id) != len(games):
        raise ValueError('Console metadata review requires unique stable IDs')
    staged, seen, changed_fields = {}, set(), {}
    for entry in reviews['entries']:
        identity = entry.get('id')
        if identity in seen:
            raise ValueError(f'Duplicate console metadata review: {identity}')
        seen.add(identity)
        original = by_id.get(identity)
        if original is None and allow_missing:
            continue
        if original is None or original.get('steamId') or str(identity).startswith('steam-'):
            raise ValueError(f'Console review is not an exact non-Steam identity: {identity}')
        prior = original.get('consoleMetadataReview') or {}
        original_identity = prior.get('originalIdentity') or {'name': original.get('name'), 'year': original.get('year')}
        if (entry.get('name') != original_identity['name'] or entry.get('year') != original_identity['year']
                or entry.get('sourceDescriptionSha256') != source_hash(original)):
            raise ValueError(f'Console metadata source identity changed: {identity}')
        fields, expected, evidence = entry.get('fields'), entry.get('expectedFields'), entry.get('evidence')
        if (not isinstance(fields, dict) or not fields or not set(fields).issubset(FIELDS)
                or not isinstance(expected, dict) or set(expected) != set(fields)
                or not isinstance(evidence, list) or not evidence or not entry.get('reason')):
            raise ValueError(f'Invalid console metadata correction: {identity}')
        checked = entry.get('checkedAt') or reviews.get('checkedAt')
        if not isinstance(checked, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', checked[:10]):
            raise ValueError(f'Console review date is required: {identity}')
        for item in evidence:
            if (item.get('field') not in fields or not public_url(item.get('sourceUrl'))
                    or not (item.get('basis') or item.get('excerpt'))):
                raise ValueError(f'Console correction lacks field-specific public evidence: {identity}')
        game = copy.deepcopy(original)
        previous_values = prior.get('originalFields') or {}
        source_values = {}
        for field, value in fields.items():
            before = previous_values.get(field, original.get(field))
            if field == 'platforms' and field not in previous_values and before == value:
                enrichment = original.get('metadataEnrichment') or {}
                original_platforms = enrichment.get('originalPlatforms')
                if original_platforms == expected[field] and any(
                    review.get('reviewFile') == 'platform-reviews.json' and review.get('mode') == 'replace'
                    and review.get('platforms') == value for review in enrichment.get('platformReviews', [])
                ):
                    before = original_platforms
            if expected[field] != before:
                raise ValueError(f'Console metadata original field changed: {identity} ({field})')
            if original.get(field) not in (expected[field], value):
                raise ValueError(f'Console metadata field changed outside its review: {identity} ({field})')
            validate_field(field, value, original)
            if field == 'developer' and value is None:
                from console_uncanny_x_men_publisher import cleared_developer
                if not cleared_developer(original, before, entry, Path(__file__).resolve().parents[1]):
                    raise ValueError(f'Console developer clear lacks exact original role evidence: {identity}')
            proofs = [item for item in evidence if item['field'] == field]
            if not proofs:
                raise ValueError(f'Unsupported console metadata field: {identity} ({field})')
            if field == 'tags':
                supported = {tag for item in proofs for tag in item.get('tags', [item.get('tag')])}
                if not (set(value) - set(expected[field] or [])).issubset(supported):
                    raise ValueError(f'Unsupported console gameplay annotation: {identity}')
            elif field == 'platforms':
                supported = {platform for item in proofs for platform in item.get('platforms', [])}
                if not (set(value) - set(expected[field] or [])).issubset(supported):
                    raise ValueError(f'Unsupported console platform addition: {identity}')
            elif field == 'consoleExclusivityReview':
                urls = {item['sourceUrl'] for item in proofs}
                if any(item['sourceUrl'] not in urls for item in value['relatedReleases']):
                    raise ValueError(f'Uncited related release exclusion: {identity}')
            elif field == 'externalIds':
                # The same atomic ledger can correct the product's name or
                # year before clearing a locator for a different product.
                # Resolve the frozen own source against that guarded final
                # identity, independent of dictionary field order.
                identity_game = copy.deepcopy(original)
                for identity_field in ('name', 'year'):
                    if identity_field in fields:
                        identity_game[identity_field] = fields[identity_field]
                validate_external_id_clear(identity_game, expected[field], value, proofs, checked)
            source_values[field] = before
            game[field] = copy.deepcopy(value)
            if value != before:
                changed_fields[field] = changed_fields.get(field, 0) + 1
        game['consoleMetadataReview'] = {
            'checkedAt': checked, 'reviewFile': review_file,
            'entryId': identity, 'sourceDescriptionSha256': entry['sourceDescriptionSha256'],
            'originalIdentity': original_identity, 'originalFields': source_values,
            'sourceUrls': list(dict.fromkeys(item['sourceUrl'] for item in evidence))}
        staged[identity] = game
    for identity, game in staged.items():
        by_id[identity].clear()
        by_id[identity].update(game)
    return {'version': 1, 'checkedAt': reviews.get('checkedAt'), 'reviewedGames': len(staged),
            'changedFields': changed_fields,
            'definition': 'Exact-identity, source-backed console metadata corrections and compact quality references; original source prose, measured reviews and stable IDs are preserved.'}
