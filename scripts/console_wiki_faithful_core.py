"""Metadata-only retained-core relationships in an exact selected article.

This branch preserves the complete hardware field. It cannot supply gameplay,
remove a release hold, correct company credits, or infer equivalence from a
remake label, a developer, or graphics alone.
"""
import copy
import re

KIND = 'selected-wikipedia-faithful-core-review'
METHOD = 'selected-wikipedia-retained-core-v1'


def positive_relationship(kind, assertion):
    if (not isinstance(assertion, str) or not 15 <= len(assertion) <= 2400
            or re.search(r"\b(?:not|never|no longer|cannot|can't|without|unreleased|upcoming|planned|scheduled)\b", assertion, re.I)):
        return False
    return bool((kind == 'port' and re.search(r'\b(?:port(?:ed)?(?:\s+later)?\s+(?:to|for|of)|(?:original|nearly identical|faithful|enhanced)\s+\w*\s*port|port\s+of|(?:handheld|Game Boy|Game Gear)\s+ports?\s+(?:features?|includes?|retains?))\b', assertion, re.I))
        or (kind == 'same-gameplay' and re.search(r'\b(?:(?:nearly|almost|largely)\s+identical\s+gameplay|same\s+(?:(?:basic|core)\s+)?(?:gameplay|format|mechanics)|core\s+(?:game|gameplay)\s+(?:is|remains)\s+(?:mostly\s+)?unchanged)\b', assertion, re.I))
        or (kind == 'shared-play' and re.search(r'\b(?:both|all)\s+versions\b', assertion, re.I)
            and re.search(r'\b(?:single.player\s+campaign|multiplayer\s+modes|playable\s+tracks|core\s+gameplay)\b', assertion, re.I))
        or (kind == 'includes-original' and re.search(r'\b(?:both\s+versions\s+of\s+this\s+game|original\s+game)\b.{0,160}\b(?:included|contained|re.releas)', assertion, re.I))
        or (kind == 'limited-changes' and re.search(r'\b(?:has|have)\s+few\s+differences\s+compared\s+to\s+the\s+original\b', assertion, re.I))
        or (kind == 'retained-original-modes' and re.search(r'\b(?:features|retains|includes)\s+the\s+(?:challenge|quest|survival|puzzle|time trial)\s+and\s+(?:challenge|quest|survival|puzzle|time trial)\s+modes\s+of\s+the\s+(?:Nintendo\s+)?DS\s+version\b', assertion, re.I)))


def replay(proof, game, data, box, q):
    import console_selected_scope as selected
    raw_platforms = box.get('platforms') or box.get('platform') or ''
    raw_release = box.get('released') or box.get('release') or ''
    fields = {field: box.get(field) or box.get({'platforms': 'platform', 'released': 'release', 'modes': 'mode'}.get(field, '')) or ''
              for field in ('platforms', 'released', 'developer', 'publisher', 'genre', 'modes')}
    ev = proof.get('selectedScopeEvidence') or {}
    coverage = q.load_module('wiki_faithful_hardware', 'console_coverage.py')
    actual = coverage.classify_platforms(game.get('platforms'))
    if (proof.get('kind') != KIND or proof.get('sourceMethod') != METHOD or proof.get('field') != 'platforms'
            or proof.get('metadataOnly') is not True or proof.get('platforms') != game.get('platforms')
            or not proof.get('basis') or proof.get('sourceUrl') != data.get('sourceUrl')
            or proof.get('sourceRevision') != data.get('lastRevisionId')
            or proof.get('sourceSha256') != data.get('revisionWikitextSha256')
            or q.digest(data.get('revisionWikitext', '')) != proof.get('sourceSha256')
            or proof.get('platformFieldSha256') != q.digest(raw_platforms)
            or proof.get('releaseFieldSha256') != q.digest(raw_release)
            or ev.get('fieldHashes') != {key: q.digest(value) for key, value in fields.items()}
            or ev.get('originalIdentity') != {'name': game['name'], 'year': game['year'], 'platforms': game['platforms']}
            or actual['status'] != 'reported-console-only' or actual['consolePlatforms'] != game['platforms']
            or q.release_year(box) != game['year'] or q.PLATFORMS.release_status(raw_release)
            or ev.get('excludedBuilds') != []):
        return None
    texts = selected.selected_texts(data, box, q)
    releases, gameplay = ev.get('releaseIdentity') or [], ev.get('originalGameplay') or []
    if (not releases or not gameplay or not all(selected.quote_valid(value, texts, typed=True) for value in releases)
            or not all(selected.quote_valid(value, texts) and not value['section'].startswith(('rawFields.', 'Infobox video game.')) for value in gameplay)):
        return None
    # Keep metadata fields as metadata. They establish hardware and dates, not
    # equivalence. A separately reviewed literal narrative supplies that fact.
    relationships = proof.get('relationshipEvidence') or []
    candidates = releases + gameplay
    if not relationships:
        return None
    for relationship in relationships:
        support = relationship.get('support') or {}
        assertion = relationship.get('assertionQuote', '')
        if (support not in candidates or support.get('section', '').startswith(('rawFields.', 'Infobox video game.'))
                or not selected.quote_valid(support, texts) or assertion not in support['excerpt']
                or not positive_relationship(relationship.get('relationshipKind'), assertion)):
            return None
    if not selected.semantic_reviews_valid(proof, game, data, box, q):
        return None
    return {**copy.deepcopy(proof), 'definition': 'Exact selected-article released-port/shared-core relationship, metadata only. Preserve every current hardware value, original identity and release holds. Later additions never become original mechanics; a fresh gameplay review is required.'}


def source(proof):
    text = '\n'.join(item['support']['section'] + '\n' + item['support']['excerpt'] for item in proof['relationshipEvidence'])
    return {'url': proof['sourceUrl'], 'field': 'selected-wikipedia-retained-core-relationship',
        'kind': 'selected-wikipedia-retained-core-metadata', 'metadataOnly': True, 'text': text +
        '\nMetadata-only relationship: retain the original playable core and all current hardware; edition additions are not original-game mechanics.',
        'sourceRevision': proof['sourceRevision'], 'rawSha256': proof['sourceSha256'],
        'reviewEntrySha256': proof['reviewEntrySha256'], 'evidenceReviewFile': proof['reviewFile']}
