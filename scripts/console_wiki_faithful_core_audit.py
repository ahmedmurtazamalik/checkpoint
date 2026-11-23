"""Independent pinned-article audit of retained-console-core metadata."""
import hashlib
import json
import re


def valid(proof, game, source, wiki, box, audit):
    from console_metadata_quality import display_prose, field_values, release_year, PLATFORMS
    from console_selected_scope_audit import _archived_review
    sha = lambda value: hashlib.sha256(value.encode()).hexdigest()
    raw = wiki.get('revisionWikitext', '')
    fields = {name: box.get(name) or box.get({'platforms': 'platform', 'released': 'release', 'modes': 'mode'}.get(name, '')) or ''
              for name in ('platforms', 'released', 'developer', 'publisher', 'genre', 'modes')}
    ev = proof.get('selectedScopeEvidence') or {}
    allowed = audit.classify_platforms(game.get('platforms'))
    if (proof.get('kind') != 'selected-wikipedia-faithful-core-review'
            or proof.get('sourceMethod') != 'selected-wikipedia-retained-core-v1'
            or proof.get('field') != 'platforms' or proof.get('metadataOnly') is not True or not proof.get('basis')
            or proof.get('sourceUrl') != source.get('sourceUrl') or proof.get('sourceRevision') != source.get('sourceRevision')
            or sha(raw) != source.get('revisionWikitextSha256') or proof.get('sourceSha256') != sha(raw)
            or proof.get('platformFieldSha256') != sha(fields['platforms'])
            or proof.get('releaseFieldSha256') != sha(fields['released'])
            or proof.get('platforms') != game.get('platforms')
            or ev.get('fieldHashes') != {key: sha(value) for key, value in fields.items()}
            or ev.get('originalIdentity') != {'name': game['name'], 'year': game['year'], 'platforms': game['platforms']}
            or allowed['status'] != 'reported-console-only' or allowed['consolePlatforms'] != game['platforms']
            or release_year(box) != game['year'] or PLATFORMS.release_status(fields['released'])
            or ev.get('excludedBuilds') != []):
        return False
    marks = list(re.finditer(r'^(={2,6})\s*(.*?)\s*\1\s*$', raw, re.M))
    texts = {'Introduction': display_prose(raw[:marks[0].start()] if marks else raw)}
    stack = []
    for index, mark in enumerate(marks):
        while stack and stack[-1][0] >= len(mark[1]):
            stack.pop()
        stack.append((len(mark[1]), mark[2])); label = ' > '.join(value for _, value in stack)
        rendered = display_prose(raw[mark.end():marks[index + 1].start() if index + 1 < len(marks) else len(raw)])
        texts[label] = None if label in texts else rendered
    texts = {key: value for key, value in texts.items() if value and not re.search(
        r'\b(?:reception|references|external links|notes|characters|plot|synopsis|story)\b', key, re.I)}
    texts.update({'rawFields.' + name: value for name, value in box.items()
        if name in {'platforms', 'platform', 'released', 'release', 'developer', 'publisher', 'genre', 'modes', 'mode'} and value})
    texts.update({'Infobox video game.' + name: '\n'.join(field_values(box[name])[0])
                  for name in ('developer', 'publisher', 'genre') if box.get(name)})
    def exact(item, narrative=False):
        text = texts.get(item.get('section')); start, end = item.get('start'), item.get('end')
        typed = item.get('section', '').startswith(('rawFields.', 'Infobox video game.'))
        return (isinstance(text, str) and item.get('sectionSha256') == sha(text)
            and type(start) is int and type(end) is int and 0 <= start < end <= len(text)
            and (1 if typed else 15) <= end - start <= 2400 and text[start:end] == item.get('excerpt')
            and (not narrative or not typed))
    releases, play = ev.get('releaseIdentity') or [], ev.get('originalGameplay') or []
    if not releases or not play or not all(exact(item) for item in releases) or not all(exact(item, True) for item in play):
        return False
    relations = proof.get('relationshipEvidence') or []
    if not relations:
        return False
    for relation in relations:
        support = relation.get('support') or {}; phrase = relation.get('assertionQuote', ''); kind = relation.get('relationshipKind')
        if (support not in releases + play or not exact(support, True) or phrase not in support['excerpt']
                or not isinstance(phrase, str) or not 15 <= len(phrase) <= 2400
                or re.search(r"\b(?:not|never|no longer|cannot|can't|without|unreleased|upcoming|planned|scheduled)\b", phrase, re.I)):
            return False
        affirmative = ((kind == 'port' and re.search(r'\b(?:port(?:ed)?(?:\s+later)?\s+(?:to|for|of)|(?:original|nearly identical|faithful|enhanced)\s+\w*\s*port|port\s+of|(?:handheld|Game Boy|Game Gear)\s+ports?\s+(?:features?|includes?|retains?))\b', phrase, re.I))
            or (kind == 'same-gameplay' and re.search(r'\b(?:(?:nearly|almost|largely)\s+identical\s+gameplay|same\s+(?:(?:basic|core)\s+)?(?:gameplay|format|mechanics)|core\s+(?:game|gameplay)\s+(?:is|remains)\s+(?:mostly\s+)?unchanged)\b', phrase, re.I))
            or (kind == 'shared-play' and re.search(r'\b(?:both|all)\s+versions\b', phrase, re.I)
                and re.search(r'\b(?:single.player\s+campaign|multiplayer\s+modes|playable\s+tracks|core\s+gameplay)\b', phrase, re.I))
            or (kind == 'includes-original' and re.search(r'\b(?:both\s+versions\s+of\s+this\s+game|original\s+game)\b.{0,160}\b(?:included|contained|re.releas)', phrase, re.I))
            or (kind == 'limited-changes' and re.search(r'\b(?:has|have)\s+few\s+differences\s+compared\s+to\s+the\s+original\b', phrase, re.I))
            or (kind == 'retained-original-modes' and re.search(r'\b(?:features|retains|includes)\s+the\s+(?:challenge|quest|survival|puzzle|time trial)\s+and\s+(?:challenge|quest|survival|puzzle|time trial)\s+modes\s+of\s+the\s+(?:Nintendo\s+)?DS\s+version\b', phrase, re.I)))
        if not affirmative:
            return False
    receipts = ev.get('semanticReviews') or {}
    proposal = _archived_review(receipts.get('proposal') or {}, game, 'proposal')
    skeptic = _archived_review(receipts.get('skeptic') or {}, game, 'skeptic')
    if not proposal or not skeptic:
        return False
    facts, answer = proposal; checked, verdict = skeptic
    if (facts.get('sourceUrl') != wiki.get('sourceUrl') or facts.get('revision') != wiki.get('lastRevisionId')
            or facts.get('sourceSha256') != sha(raw) or facts.get('year') != game['year']
            or facts.get('externalIds') != game.get('externalIds')
            or facts.get('sections') != {key: value for key, value in texts.items() if not key.startswith('rawFields.')}
            or set(facts.get('rawFields', {})) != {'platforms', 'released', 'release', 'developer', 'publisher', 'genre', 'modes'}
            or any(box.get(field) != value for field, value in facts.get('rawFields', {}).items())
            or facts.get('sourceValues') != {field: field_values(box.get(field, ''))[0] for field in ('developer', 'publisher', 'genre')}
            or set(checked) != set(facts) | {'completeRevisionWikitext', 'proposal'}
            or any(checked[key] != value for key, value in facts.items())
            or checked['completeRevisionWikitext'] != raw or checked['proposal'].get('id') != game['id']
            or checked['proposal'].get('name') != game['name']
            or {key: value for key, value in checked['proposal'].items() if key not in {'id', 'name', 'generation'}} != answer
            or answer.get('platforms') != game['platforms'] or answer.get('basis') != proof.get('basis')):
        return False
    def plain(value):
        if isinstance(value, list):
            return [plain(item) for item in value]
        if isinstance(value, dict):
            return {key: plain(item) for key, item in value.items() if key not in {'sectionSha256', 'start', 'end'}}
        return value
    return all(answer.get(key) == plain(ev.get(key)) for key in ('releaseIdentity', 'originalGameplay', 'excludedBuilds', 'companyPartitions'))
