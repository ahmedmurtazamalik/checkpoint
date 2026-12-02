"""Independently check primary console provenance and allowlisted gameplay."""
import re
from urllib.parse import urlsplit

from console_primary_product_profile import GAME_ID, KIND, field_snapshot, metadata, play_sources, source_documents
from console_reclassified_profiles import sha


def errors(game, review, metadata_reviews, audit):
    from console_metadata_quality import applied_field_review

    prefix = game['id'] + ': '
    applied = applied_field_review(game, 'platforms', metadata_reviews)
    try:
        receipt, texts = source_documents(game, applied, audit.ROOT)
        identity, hardware, fields, modes = metadata(receipt, texts, audit.AS_OF)
        # Check the canonical product relation without relying on runtime's
        # substring check against the surrounding developer archive HTML.
        if game['id'] == GAME_ID:
            role = receipt['artifacts']['originalRelease']['url']
            developer = receipt['artifacts']['developerRoster']
            raw = (audit.ROOT / developer['path']).read_text(encoding='utf-8')
            link = re.search(r'<a\b[^>]*href=["\']' + re.escape(role) + r'["\'][^>]*>', raw, re.I)
            if not link or urlsplit(role).hostname != 'www.pokemon.co.jp':
                raise ValueError('Missing linked original Japanese product')
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return [prefix + 'unreplayable exact primary product identity and platform scope']

    ready = review.get('quality') or {}
    native = review.get('reviewedGameplay') or {}
    compact = game.get('metadataQuality') or {}
    if (review.get('gameId') != game.get('id') or review.get('name') != game.get('name')
            or review.get('year') != game.get('year')
            or review.get('sourceDescriptionSha256') != sha(game.get('description') or '')
            or review.get('sourceIdentity') != identity or review.get('sourceHardwareReview') != hardware
            or review.get('associatedFields') != fields or review.get('modes') != modes
            or review.get('fieldSnapshot') != field_snapshot(game, fields)
            or ready.get('readyForAuthoring') is not True or ready.get('holds')
            or review.get('supplementalSourceErrors') or native.get('status') != 'ready'
            or compact.get('sourceType') != KIND or compact.get('sourceUrl') != identity['sourceUrl']
            or compact.get('sourceArtifactSha256') != identity['sourceArtifactSha256']
            or compact.get('sourceRevision') is not None
            or not review.get('objective') or review['objective'] != native.get('objective')
            or compact.get('objective') != review['objective']):
        return [prefix + 'primary product quality, applied metadata or native review does not reproduce']

    found_errors, resolved = audit.supplemental_source_errors(game, review)
    if found_errors:
        return found_errors
    claims = {item['claim']['sourceUrl']: item['claim']['sourceKind'] for item in resolved.values()}
    required = play_sources(game)
    if claims != required or len(resolved) != len(required):
        return [prefix + 'primary product lacks its exact archived gameplay sources']

    objective = review.get('objectiveEvidence') or []
    tags = review.get('tagEvidence') or []
    if (len(objective) != 1 or not tags or review.get('playFacts')
            or not all(audit.valid_proof(proof) and audit.supplemental_proof_valid(proof, resolved, objective=proof in objective)
                       for proof in objective + tags)):
        return [prefix + 'primary product native gameplay lacks approved exact gameplay and objective excerpts']

    job = (native.get('generation') or {}).get('jobId')

    def normalized(proof):
        return {**proof, 'section': proof.get('sourceField'), 'sectionSha256': proof.get('sourceTextSha256'),
                'basis': 'validated-structured-source-review', 'reviewJobId': job}

    if (not job or not native.get('objectiveEvidence') or not native.get('tagEvidence')
            or objective != [normalized(native['objectiveEvidence'])]
            or tags != [normalized(proof) for proof in native['tagEvidence']]):
        return [prefix + 'primary product gameplay does not match its native review proof']

    generic_tags, genres = audit.genre_mappings(fields['genre']['values'])
    published_genre_tags = {'Action', 'Adventure', 'RPG', 'Strategy', 'Simulation', 'Casual', 'Sports', 'Puzzle', 'Racing'}
    expected_tags = (generic_tags & published_genre_tags) | {item['tag'] for item in modes + tags}
    expected_modes = {item['tag'] for item in modes}
    if (game.get('developer') != ', '.join(fields['developer']['values'])
            or game.get('publisher') != ', '.join(fields['publisher']['values'])
            or game.get('franchise') != (', '.join(fields['franchise']['values']) or None)
            or set(game.get('genres') or []) != genres or set(game.get('tags') or []) != expected_tags
            or set(game.get('modes') or []) != expected_modes or set(game.get('categories') or []) != expected_modes):
        return [prefix + 'primary product display includes unproved associated fields, gameplay or modes']
    return []
