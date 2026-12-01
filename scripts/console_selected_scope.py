"""Explicit, frozen-article metadata reviews for distinct hardware games.

This is an alternative to primary-card scope evidence, not a source of play
annotations. A fresh source-only gameplay assessment remains mandatory.
"""
import copy
import hashlib
import json
import re

METHOD = 'selected-source-adaptation-v1'
METHOD_V2 = 'selected-source-adaptation-v2'
METHOD_V3 = 'selected-source-adaptation-v3'
METHODS = (METHOD, METHOD_V2, METHOD_V3)
BATMAN_GENRE_METHOD = 'selected-batman-qualified-genre-v1'
BATMAN_RAW_GENRE = '[[Run and gun video game|Run and gun]]<br>[[Platform game|Platform]] (Game Boy)'
BATMAN_GENRE_VALUES = ['Run and gun', 'Platform (Game Boy)']


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def sections(data, render):
    raw = data['revisionWikitext']
    headings = list(re.finditer(r'^(={2,6})\s*(.*?)\s*\1\s*$', raw, re.M))
    result = {'Introduction': render(raw[:headings[0].start()] if headings else raw)}
    parents = []
    for i, match in enumerate(headings):
        while parents and parents[-1][0] >= len(match[1]):
            parents.pop()
        parents.append((len(match[1]), match[2]))
        name = ' > '.join(value for _, value in parents)
        end = headings[i + 1].start() if i + 1 < len(headings) else len(raw)
        # Ambiguous repeated headings are deliberately unavailable for review.
        result[name] = None if name in result else render(raw[match.end():end])
    return {name: text for name, text in result.items() if text and not re.search(
        r'\b(?:reception|references|external links|notes|characters|plot|synopsis|story)\b', name, re.I)}


def quote_valid(proof, texts, *, typed=False):
    text = texts.get(proof.get('section'))
    start, end = proof.get('start'), proof.get('end')
    return (isinstance(text, str) and proof.get('sectionSha256') == digest(text)
            and type(start) is int and type(end) is int and 0 <= start < end <= len(text)
            and (1 if typed and proof.get('section', '').startswith(('rawFields.', 'Infobox video game.')) else 15) <= end - start <= 2400 and text[start:end] == proof.get('excerpt'))


def hardware_in(text, platforms, q):
    coverage = q.load_module('selected_scope_hardware', 'console_coverage.py')
    shorthand = {'Nintendo DS': ('DS', 'NDS'), 'Nintendo 3DS': ('3DS',), 'GameCube': ('GC',),
                 'Game Boy Advance': ('GBA',), 'Game Boy Color': ('GBC',), 'Game Boy': ('GB',),
                 'Nintendo 64': ('N64',), 'PlayStation': ('PS', 'PS1'), 'PlayStation 2': ('PS2',),
                 'PlayStation 3': ('PS3',), 'PlayStation 4': ('PS4',), 'PlayStation 5': ('PS5',)}
    for value in platforms:
        found = False
        for alias in [value, *coverage._CONSOLE_ALIASES.get(value, [])]:
            suffix = {'PlayStation': r'(?!\s*(?:[2-5]|Portable|Vita)\b)', 'Wii': r'(?!\s+U\b)',
                      'Game Boy': r'(?!\s+(?:Color|Advance)\b)'}.get(value, '')
            if re.search(r'(?<!\w)' + r'\s*'.join(re.escape(part) for part in alias.split()) + r'(?!\w)' + suffix, text, re.I):
                found = True; break
        if not found:
            found = any(re.search(r'\(\s*' + re.escape(alias) + r'\s*\)|(?:^|>\s*)' + re.escape(alias) + r'\s*$|(?<!\w)' + re.escape(alias) + r'\s+(?:version|release|build)\b', text, re.I | re.M)
                        for alias in shorthand.get(value, ()))
        if not found:
            return False
    return True


def replay(scope, game, data, box, source_hardware, q):
    """Return a reproducible original scope, or None for any incomplete proof."""
    if scope.get('sourceMethod') in (METHOD_V2,METHOD_V3):
        return replay_v2(scope, game, data, box, source_hardware, q)
    if scope.get('sourceMethod') != METHOD:
        return None
    evidence = scope.get('selectedScopeEvidence') or {}
    fields = ('platforms', 'released', 'developer', 'publisher', 'genre', 'modes')
    raw = {field: box.get(field) or box.get({'platforms': 'platform', 'released': 'release', 'modes': 'mode'}.get(field, '')) or '' for field in fields}
    current = q.load_module('selected_scope_current_hardware', 'console_coverage.py').classify_platforms(game.get('platforms'))
    original = evidence.get('originalIdentity') or {}
    builds = evidence.get('excludedBuilds')
    source_platforms = source_hardware.get('sourceConsolePlatforms', [])
    if (scope.get('sourceUrl') != data['sourceUrl'] or scope.get('sourceRevision') != data['lastRevisionId']
            or scope.get('sourceSha256') != data['revisionWikitextSha256'] or digest(data['revisionWikitext']) != scope['sourceSha256']
            or scope.get('platformFieldSha256') != digest(raw['platforms']) or scope.get('releaseFieldSha256') != digest(raw['released'])
            or evidence.get('fieldHashes') != {field: digest(value) for field, value in raw.items()}
            or current['status'] != 'reported-console-only' or current['consolePlatforms'] != game.get('platforms')
            or scope.get('platforms') != game['platforms'] or original != {'name': game['name'], 'year': game.get('year'), 'platforms': game['platforms']}
            or q.release_year(box) != game.get('year') or source_hardware.get('sourceFieldError')
            or source_hardware.get('sourceUnknownPlatforms') or source_hardware.get('sourceNonConsolePlatforms')
            or not set(game['platforms']) < set(source_platforms) or not isinstance(builds, list) or not builds):
        return None
    texts = sections(data, q.display_prose)
    texts.update({'Infobox video game.' + field: '\n'.join(q.field_values(value)[0])
                  for field, value in raw.items() if value and field in {'developer', 'publisher', 'genre'}})
    original_quotes = evidence.get('originalGameplay') or []
    if (not original_quotes or not all(quote_valid(item, texts) for item in original_quotes)
            or not hardware_in('\n'.join(item['section'] + '\n' + item['excerpt'] for item in original_quotes), game['platforms'], q)):
        return None
    # An exact own-game release passage must tie every retained/excluded device
    # to a released year. A shared unqualified release field is accepted only
    # when an own introduction explicitly lists all those hardware builds.
    identity = evidence.get('releaseIdentity') or []
    if not identity or not all(quote_valid(item, texts) for item in identity):
        return None
    identity_text = '\n'.join(item['excerpt'] for item in identity)
    if (game['name'].casefold() not in identity_text.casefold() or str(game['year']) not in identity_text
            or not re.search(r'\breleased?\b', identity_text, re.I)):
        return None
    explained = set()
    for build in builds:
        platforms, quotations = build.get('platforms'), build.get('gameplayEvidence') or []
        contrast = build.get('contrastEvidence') or []
        if (not build.get('name') or type(build.get('year')) is not int
                or str(build['year']) not in q.PLATFORMS.remove_refs(raw['released'])
                or not isinstance(platforms, list) or not platforms or len(set(platforms)) != len(platforms)
                or set(platforms) & set(game['platforms']) or explained & set(platforms)
                or set(platforms) - set(source_platforms) or not quotations or not contrast
                or not all(quote_valid(item, texts) for item in quotations + contrast)
                or not hardware_in('\n'.join(item['section'] + '\n' + item['excerpt'] for item in quotations), platforms, q)
                or not 8 <= len(build.get('materialDifference', '').split()) <= 120):
            return None
        comparison = '\n'.join(item['section'] + '\n' + item['excerpt'] for item in contrast)
        if (not hardware_in(comparison, platforms, q)
                or not any(hardware_in(comparison, [platform], q) for platform in game['platforms'])
                or not re.search(r'\b(?:different\s+(?:games?|gameplay|game\s*play|format|mechanics|story|stories)|(?:gameplay|game\s*play)\s+is\s+(?:completely\s+)?different\s+from|completely\s+different|vastly\s+different|separately\s+developed|built\s+from\s+the\s+ground\s+up|not\s+(?:a\s+)?port|instead|whereas|unlike|as\s+opposed\s+to)\b', comparison, re.I)):
            return None
        explained.update(platforms)
    if explained != set(source_platforms) - set(game['platforms']):
        return None
    if (not hardware_in(identity_text, source_platforms, q)
            or scope.get('originalSources') != [{'sourceUrl': data['sourceUrl'], 'platforms': game['platforms'], 'basis': identity_text}]
            or scope.get('excludedReleases') != [{'name': item['name'], 'platforms': item['platforms'], 'relationship': 'separate-adaptation',
                'sourceUrl': data['sourceUrl'], 'basis': item['materialDifference']} for item in builds]):
        return None
    # Full company partitions prevent excluded-build credits leaking into the
    # maintained original, and preserve every old parsed value in evidence.
    for field in ('developer', 'publisher'):
        values, error = q.field_values(raw[field])
        part = (evidence.get('companyPartitions') or {}).get(field) or {}
        kept, removed = part.get('retained') or [], part.get('excluded') or []
        if error or not values or part.get('sourceValues') != values or not kept:
            return None
        all_values = [item.get('sourceValue') for item in kept + removed]
        if len(all_values) != len(values) or set(all_values) != set(values) or len(set(all_values)) != len(all_values):
            return None
        for item in kept:
            value, company = item.get('sourceValue', ''), item.get('company', '')
            label = re.fullmatch(re.escape(company) + r'(?:\s*\(([^()]{1,80})\))?', value) if company else None
            if (not company or not re.fullmatch(re.escape(company) + r'(?:\s*\([^()]{1,80}\))?', value)
                    or not quote_valid(item.get('support') or {}, texts)
                    or company.casefold() not in item['support']['excerpt'].casefold()
                    or not hardware_in(item['support']['excerpt'], game['platforms'], q)):
                return None
            if label and label[1]:
                devices, auxiliary, error = q.hardware_field(label[1])
                if error or auxiliary or not devices or set(devices) - set(game['platforms']):
                    return None
        for item in removed:
            build = next((build for build in builds if build['name'] == item.get('releaseName')), None)
            if (not build or not quote_valid(item.get('support') or {}, texts)
                    or not hardware_in(item['support']['excerpt'], build['platforms'], q)
                    or re.sub(r'\s*\([^()]*\)$', '', item['sourceValue']).casefold() not in item['support']['excerpt'].casefold()):
                return None
    return {**copy.deepcopy(scope), 'effectivePlatforms': game['platforms'], 'excludedSourcePlatforms': sorted(explained),
            'definition': 'Exact frozen selected-article review separates explicitly different hardware games; all source fields and company partitions remain preserved. Fresh scoped gameplay review is required.'}


def company_credit(game, data, field, raw_field, values, maintained, hardware, q):
    scope = hardware.get('originalProductScopeReview') or {}
    if scope.get('sourceMethod') not in METHODS or hardware.get('holds') or not maintained:
        return None
    part = scope['selectedScopeEvidence']['companyPartitions'][field]
    companies = list(dict.fromkeys(item['company'] for item in part['retained']))
    for proof in maintained['evidence']:
        if (proof.get('kind') == 'original-product-company-scope-review' and proof.get('sourceMethod') == scope.get('sourceMethod')
                and proof.get('metadataOnly') is True and proof.get('field') == field
                and proof.get('sourceUrl') == data['sourceUrl'] and proof.get('sourceRevision') == data['lastRevisionId']
                and proof.get('sourceSha256') == data['revisionWikitextSha256'] and proof.get('fieldSha256') == digest(raw_field)
                and proof.get('section') == 'Infobox video game.' + field
                and proof.get('sectionSha256') == digest(raw_field) and proof.get('rawField') == raw_field
                and proof.get('excerpt') == raw_field and proof.get('excerptVerified') is True
                and proof.get('sourceLicense') == 'CC BY-SA 4.0'
                and proof.get('licenseUrl') == 'https://creativecommons.org/licenses/by-sa/4.0/'
                and proof.get('sourceValues') == values == part['sourceValues']
                and proof.get('selectedPartition') == part
                and proof.get('originalProductScopeSha256') == q.original_product_scope_fingerprint(scope)
                and maintained['value'] == ', '.join(companies)):
            return companies, [copy.deepcopy(proof)]
    return None


def genre_terms(values):
    return [part.strip()for part in re.split(r',\s*(?![^()]*\))|\n','\n'.join(values))if part.strip()]


def mapped_genres(values,q):
    importer=q.load_module('selected_scope_genre_mapping','expand-console-catalog.py');result=[]
    for value in values:
        labels,_=importer.source_genres(value)
        for label in labels or [value]:
            _,mapped=importer.source_genres(label);result.extend(mapped[:1]or[label])
    return list(dict.fromkeys(result))


def genre_partition_valid(scope,box,game,q,texts):
    part=scope['selectedScopeEvidence'].get('genrePartition')or{};values,error=q.field_values(box.get('genre',''))
    terms=genre_terms(values);kept=part.get('retained')or[];removed=part.get('excluded')or[]
    assigned=[item.get('sourceTerm')for item in kept+removed]
    if (error or not kept or part.get('sourceValues')!=values or part.get('sourceTerms')!=terms
            or len(assigned)!=len(terms)or set(assigned)!=set(terms)or len(set(assigned))!=len(assigned)):return False
    builds=scope['selectedScopeEvidence']['excludedBuilds']
    for item in kept:
        value=item.get('genre','');label=re.fullmatch(re.escape(value)+r'(?:\s*\(([^()]{1,80})\))?',item.get('sourceTerm',''))if value else None;proof=item.get('support')or{}
        if (not label or not quote_valid(proof,texts,typed=True)or item['sourceTerm']not in proof['excerpt']):return False
        suffix=re.search(r'\(([^()]{1,80})\)$',item['sourceTerm'])
        if suffix:
            devices,aux,error=q.hardware_field(suffix[1])
            if not error and not aux and devices and set(devices)-set(game['platforms']):return False
        if label[1]:
            devices,aux,error=q.hardware_field(label[1])
            if error or aux or not devices or set(devices)-set(game['platforms']):return False
    for item in removed:
        build=next((b for b in builds if b['name']==item.get('releaseName')),None);proof=item.get('support')or{}
        if (not build or not quote_valid(proof,texts,typed=True)or item['sourceTerm']not in proof['excerpt']
                or not hardware_in(proof['section']+'\n'+proof['excerpt'],build['platforms'],q)):return False
    return True


def genre_credit(game,data,raw_field,values,maintained,hardware,q):
    scope=hardware.get('originalProductScopeReview')or{}
    if scope.get('sourceMethod')!=METHOD_V3 or hardware.get('holds')or not maintained:return None
    part=scope['selectedScopeEvidence']['genrePartition'];genres=[v['genre']for v in part['retained']]
    for proof in maintained['evidence']:
        if (proof.get('kind')=='original-product-genre-scope-review'and proof.get('sourceMethod')==METHOD_V3 and proof.get('metadataOnly')is True
                and proof.get('sourceUrl')==data['sourceUrl']and proof.get('sourceRevision')==data['lastRevisionId']and proof.get('sourceSha256')==data['revisionWikitextSha256']
                and proof.get('fieldSha256')==digest(raw_field)and proof.get('rawField')==raw_field and proof.get('excerpt')==raw_field
                and proof.get('section')=='Infobox video game.genre'and proof.get('sectionSha256')==digest(raw_field)and proof.get('excerptVerified')is True
                and proof.get('sourceLicense')=='CC BY-SA 4.0'and proof.get('licenseUrl')=='https://creativecommons.org/licenses/by-sa/4.0/'
                and proof.get('sourceValues')==values==part['sourceValues']and proof.get('selectedPartition')==part
                and proof.get('originalProductScopeSha256')==q.original_product_scope_fingerprint(scope)
                and maintained['value']==mapped_genres(genres,q)):
            return genres,[copy.deepcopy(proof)]
    return None


def batman_genre_credit(game, data, raw_field, values, maintained, hardware, q):
    """Remove the explicitly Game Boy-only genre from the original console profile."""
    scope = hardware.get('originalProductScopeReview') or {}
    if (game['id'] != 'wikidata-Q555897' or game['name'] != 'Batman: Return of the Joker' or game['year'] != 1991
            or scope.get('sourceMethod') != METHOD_V2 or hardware.get('holds')
            or scope.get('platforms') != game.get('platforms') or scope['platforms'] != ['NES', 'Sega Genesis']
            or not any(item.get('platforms') == ['Game Boy'] and item.get('relationship') == 'separate-adaptation'
                       for item in scope.get('excludedReleases', []))
            or raw_field != BATMAN_RAW_GENRE or values != BATMAN_GENRE_VALUES or maintained['value'] != ['Shoot Em Up']):
        return None
    for item in maintained['evidence']:
        if (item.get('kind') == 'original-product-genre-scope-review'
                and item.get('sourceMethod') == BATMAN_GENRE_METHOD and item.get('metadataOnly') is True
                and item.get('sourceUrl') == data['sourceUrl'] and item.get('sourceRevision') == data['lastRevisionId']
                and item.get('sourceSha256') == data['revisionWikitextSha256']
                and item.get('section') == 'Infobox video game.genre' and item.get('excerpt') == raw_field
                and item.get('fieldSha256') == digest(raw_field) and item.get('sourceValues') == values
                and item.get('originalProductScopeSha256') == q.original_product_scope_fingerprint(scope)):
            return ['Run and gun'], [copy.deepcopy(item)]
    return None


def canonical_hash(value):
    return digest(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')))


def selected_texts(data, box, q, primary=None):
    result = sections(data, q.display_prose)
    result.update({'rawFields.' + field: value for field, value in box.items()
                   if field in {'platforms', 'platform', 'released', 'release', 'developer', 'publisher', 'genre', 'modes', 'mode'} and value})
    result.update({'Infobox video game.' + field: '\n'.join(q.field_values(box.get(field, ''))[0])
                   for field in ('developer', 'publisher', 'genre') if box.get(field)})
    result.update(primary or {})
    return result


# Exact prompt versions of the archived public-source-only reviewers. The
# separate skeptical review is required even when the first proposal is v1.
REVIEW_PROTOCOLS = {
    'proposal-v1': ('jobs', '0cc4e2a2346598a51203087ef720beea573ff9fc5f53647878d14b0e3f717551'),
    'proposal-v2': ('jobs-v2', '121a80990bcc534a6cb5beed7c1c0892b22d98df972fc8d0ad5c6eea61fbd3dd'),
    'skeptic-v1': ('skeptic-jobs', 'ff80d17d58728150fefe9cab0af8772848a12eb33daa29ccbb9bebbfd85fa039'),
    'proposal-v3': ('jobs-v3','32bfc6999e118c1764a31232d45bf831ea12f2e12cc6888a6f914490bbdfe85c'),
    'skeptic-v3': ('skeptic-jobs-v3','3ae23ba1dfe06c0fb074243d43bb1551db6774a6c515b6ca0d6565d0be4dd670'),
}


def review_receipt(receipt, game, *, expected_role):
    """Replay exact archived native-CLI request and response, never a bare vote."""
    from pathlib import Path
    try:
        protocol = receipt['protocol']; folder, prompt_hash = REVIEW_PROTOCOLS[protocol]
        if (expected_role == 'skeptic') != protocol.startswith('skeptic-'):
            return None
        jobid = receipt['jobId']
        if not re.fullmatch(r'\d{8}T\d{6}Z-[0-9a-f]{16}', jobid):
            return None
        root = Path(__file__).resolve().parents[1]
        relative = '.cache/console-review-5000/selected-scopes/' + folder + '/' + jobid
        if receipt.get('jobPath') != relative or receipt.get('reviewedAt') != jobid[:4] + '-' + jobid[4:6] + '-' + jobid[6:8]:
            return None
        job = root / relative
        blobs = {name: (job / name).read_text() for name in ('input.json', 'response.json', 'prompt.txt', 'command.json', 'schema.json', 'events.jsonl', 'stats.json')}
        if receipt.get('artifactHashes') != {name: digest(value) for name, value in blobs.items()}:
            return None
        batch = json.loads(blobs['input.json']); records = json.loads(blobs['response.json'])['records']
        if not isinstance(batch, list) or {row['id'] for row in batch} != set(records) or len(batch) != len(records):
            return None
        selected = [row for row in batch if row['id'] == game['id']]
        if len(selected) != 1 or selected[0].get('name') != game['name']:
            return None
        row, answer = selected[0], records[game['id']]
        if receipt.get('recordInputSha256') != canonical_hash(row) or receipt.get('recordOutputSha256') != canonical_hash(answer):
            return None
        separator = '\nBEGIN PUBLIC FROZEN ARTICLE FACTS\n'
        prefix, payload = blobs['prompt.txt'].split(separator, 1)
        if digest(prefix) != prompt_hash or payload != json.dumps(batch, ensure_ascii=False) + '\nEND PUBLIC FROZEN ARTICLE FACTS\n':
            return None
        command = json.loads(blobs['command.json'])
        controls = ['--config', 'service_tier="default"', '--disable', 'multi_agent', '--disable', 'apps',
                    '--config', 'web_search="disabled"']
        invocation = ['exec', '--ephemeral', '--sandbox', 'read-only', '--json',
                      '--output-schema', str(job / 'schema.json'), '--output-last-message', str(job / 'response.json'), '-']
        shell_controls = ['--disable', 'shell_tool', '--disable', 'unified_exec']
        if (not isinstance(command, list) or not command or Path(command[0]).name != 'codex'
                or '--search' in command or '-m' in command or '--model' in command
                or command[1:] not in (controls + invocation, controls + shell_controls + invocation)):
            return None
        events = [json.loads(line) for line in blobs['events.jsonl'].splitlines() if line.strip()]
        if (not any(event.get('type') == 'turn.completed' for event in events)
                or any(event.get('type') in {'turn.failed', 'error'} for event in events)
                or any(event.get('type', '').startswith('item.') and event.get('item', {}).get('type') not in {'agent_message', 'reasoning'} for event in events)
                or not any(event.get('type') == 'item.completed' and event.get('item', {}).get('type') == 'agent_message'
                    and event.get('item', {}).get('text', '').strip() == blobs['response.json'].strip() for event in events)):
            return None
        stats = json.loads(blobs['stats.json'])
        if stats.get('event') != 'scope_review_completed' or stats.get('jobId') != jobid or stats.get('records') != len(batch):
            return None
        if (answer.get('status') != ('approved' if expected_role == 'skeptic' else 'ready')
                or answer.get('concerns') != [] or len(answer.get('basis', '').split()) < 10):
            return None
        return row, answer
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def proposal_evidence(evidence):
    def plain(value):
        if isinstance(value, list):
            return [plain(item) for item in value]
        if isinstance(value, dict):
            return {key: plain(item) for key, item in value.items() if key not in {'sectionSha256', 'start', 'end'}}
        return value
    return {key: plain(evidence[key]) for key in ('releaseIdentity', 'originalGameplay', 'excludedBuilds', 'companyPartitions')+(('genrePartition',)if 'genrePartition'in evidence else())}


def semantic_reviews_valid(scope, game, data, box, q):
    evidence = scope['selectedScopeEvidence']; receipts = evidence.get('semanticReviews') or {}
    extra={}
    if scope.get('sourceMethod')==METHOD_V3:
        from console_selected_primary import article_sections
        extra=article_sections(evidence.get('primaryEvidenceSources'),game,q)
        if (extra is None or receipts.get('proposal',{}).get('protocol')!='proposal-v3'
                or receipts.get('skeptic',{}).get('protocol')!='skeptic-v3'):return False
    proposal = review_receipt(receipts.get('proposal') or {}, game, expected_role='proposal')
    skeptic = review_receipt(receipts.get('skeptic') or {}, game, expected_role='skeptic')
    if not proposal or not skeptic:
        return False
    facts, answer = proposal; checked, verdict = skeptic
    if (facts.get('sourceUrl') != data['sourceUrl'] or facts.get('revision') != data['lastRevisionId']
            or facts.get('sourceSha256') != data['revisionWikitextSha256'] or facts.get('year') != game['year']
            or facts.get('externalIds') != game.get('externalIds')
            or facts.get('sections') != {key: value for key, value in selected_texts(data, box, q,extra).items() if not key.startswith('rawFields.')}
            or scope.get('sourceMethod')==METHOD_V3 and facts.get('primaryEvidenceSources')!=evidence.get('primaryEvidenceSources')
            or scope.get('sourceMethod')==METHOD_V3 and facts.get('sourceGenreTerms')!=genre_terms(q.field_values(box.get('genre',''))[0])
            or any(facts.get('rawFields', {}).get(field) != box.get(field) for field in facts.get('rawFields', {}))
            or set(facts.get('rawFields', {})) != {'platforms', 'released', 'release', 'developer', 'publisher', 'genre', 'modes'}
            or facts.get('sourceValues') != {field: q.field_values(box.get(field, ''))[0] for field in ('developer', 'publisher', 'genre')}
            or set(checked) != set(facts) | {'completeRevisionWikitext', 'proposal'}
            or any(checked[key] != value for key, value in facts.items())
            or checked['completeRevisionWikitext'] != data['revisionWikitext']
            or {key: value for key, value in checked['proposal'].items() if key not in {'id', 'name', 'generation'}} != answer
            or checked['proposal'].get('id') != game['id'] or checked['proposal'].get('name') != game['name']
            or answer.get('platforms') != game['platforms'] or answer.get('basis') != scope.get('basis')
            or any(answer.get(key) != value for key, value in proposal_evidence(evidence).items())):
        return False
    return True


def replay_v2(scope, game, data, box, source_hardware, q):
    """Typed metadata plus positive incompatible mechanics, with two receipts."""
    fields = ('platforms', 'released', 'developer', 'publisher', 'genre', 'modes')
    raw = {field: box.get(field) or box.get({'platforms': 'platform', 'released': 'release', 'modes': 'mode'}.get(field, '')) or '' for field in fields}
    evidence = scope.get('selectedScopeEvidence') or {}; builds = evidence.get('excludedBuilds')
    current = q.load_module('selected_scope_v2_hardware', 'console_coverage.py').classify_platforms(game.get('platforms'))
    reported = source_hardware.get('sourceConsolePlatforms', [])
    if (scope.get('sourceMethod') not in (METHOD_V2,METHOD_V3) or scope.get('sourceUrl') != data['sourceUrl']
            or scope.get('sourceRevision') != data['lastRevisionId'] or scope.get('sourceSha256') != digest(data['revisionWikitext'])
            or data.get('revisionWikitextSha256') != scope.get('sourceSha256')
            or scope.get('platformFieldSha256') != digest(raw['platforms']) or scope.get('releaseFieldSha256') != digest(raw['released'])
            or evidence.get('fieldHashes') != {field: digest(value) for field, value in raw.items()}
            or current['status'] != 'reported-console-only' or current['consolePlatforms'] != game.get('platforms')
            or scope.get('platforms') != game['platforms'] or q.release_year(box) != game.get('year')
            or evidence.get('originalIdentity') != {'name': game['name'], 'year': game['year'], 'platforms': game['platforms']}
            or source_hardware.get('sourceFieldError') or source_hardware.get('sourceUnknownPlatforms') or source_hardware.get('sourceNonConsolePlatforms')
            or not set(game['platforms']) < set(reported) or not isinstance(builds, list) or not builds):
        return None
    primary={}
    if scope.get('sourceMethod')==METHOD_V3:
        from console_selected_primary import article_sections
        primary=article_sections(evidence.get('primaryEvidenceSources'),game,q)
        if primary is None or any(set(block['product']['platforms'])-set(reported)for block in evidence['primaryEvidenceSources']):return None
    texts = selected_texts(data, box, q,primary)
    if scope.get('sourceMethod')==METHOD_V3 and not genre_partition_valid(scope,box,game,q,texts):return None
    def narrative(proof):
        return quote_valid(proof, texts, typed=True) and not proof.get('section', '').startswith(('rawFields.', 'Infobox video game.'))
    original = evidence.get('originalGameplay') or []; release = evidence.get('releaseIdentity') or []
    if (not original or not all(narrative(value) for value in original) or not release
            or not all(quote_valid(value, texts, typed=True) for value in release)):
        return None
    covered = set()
    for build in builds:
        platforms = build.get('platforms'); play = build.get('gameplayEvidence') or []; contrast = build.get('contrastEvidence') or []
        if (not build.get('name') or type(build.get('year')) is not int
                or str(build['year']) not in q.PLATFORMS.remove_refs(raw['released'])
                or not isinstance(platforms, list) or not platforms or len(platforms) != len(set(platforms))
                or set(platforms) & (set(game['platforms']) | covered) or set(platforms) - set(reported)
                or not play or not contrast or not all(narrative(value) for value in play + contrast)
                or not hardware_in('\n'.join(value['section'] + '\n' + value['excerpt'] for value in play), platforms, q)
                or not 8 <= len(build.get('materialDifference', '').split()) <= 120):
            return None
        covered.update(platforms)
    identity = '\n'.join(value['excerpt'] for value in release)
    if (covered != set(reported) - set(game['platforms'])
            or scope.get('originalSources') != [{'sourceUrl': data['sourceUrl'], 'platforms': game['platforms'], 'basis': identity}]
            or scope.get('excludedReleases') != [{'name': build['name'], 'platforms': build['platforms'], 'relationship': 'separate-adaptation',
                'sourceUrl': data['sourceUrl'], 'basis': build['materialDifference']} for build in builds]):
        return None
    for field in ('developer', 'publisher'):
        values, error = q.field_values(raw[field]); part = (evidence.get('companyPartitions') or {}).get(field) or {}
        kept, removed = part.get('retained') or [], part.get('excluded') or []
        all_values = [value.get('sourceValue') for value in kept + removed]
        if (error or not values or part.get('sourceValues') != values or not kept
                or len(all_values) != len(values) or set(all_values) != set(values) or len(set(all_values)) != len(all_values)):
            return None
        for item in kept:
            name = item.get('company', ''); proof = item.get('support') or {}
            label = re.fullmatch(re.escape(name) + r'(?:\s*\(([^()]{1,80})\))?', item.get('sourceValue', '')) if name else None
            if (not label or not quote_valid(proof, texts, typed=True) or name.casefold() not in proof['excerpt'].casefold()
                    or proof.get('section') not in {'rawFields.' + field, 'Infobox video game.' + field}
                        and not hardware_in(proof['section'] + '\n' + proof['excerpt'], game['platforms'], q)):
                return None
            if label[1]:
                company_hardware = label[1]
                if (scope['sourceMethod'] == METHOD_V3 and game['id'] == 'wikidata-Q2355229'
                        and field == 'developer' and item['sourceValue'] == 'Universal Studios Digital Arts (PS)'):
                    company_hardware = 'PlayStation'
                devices, auxiliary, error = q.hardware_field(company_hardware)
                if error or auxiliary or not devices or set(devices) - set(game['platforms']):
                    return None
        for item in removed:
            build = next((value for value in builds if value['name'] == item.get('releaseName')), None)
            proof = item.get('support') or {}; name = re.sub(r'\s*\([^()]*\)$', '', item.get('sourceValue', ''))
            if (not build or not name or not quote_valid(proof, texts, typed=True) or name.casefold() not in proof['excerpt'].casefold()
                    or not hardware_in(proof['section'] + '\n' + proof['excerpt'], build['platforms'], q)):
                return None
    if not semantic_reviews_valid(scope, game, data, box, q):
        return None
    return {**copy.deepcopy(scope), 'effectivePlatforms': game['platforms'], 'excludedSourcePlatforms': sorted(covered),
            'definition': 'Frozen typed metadata and positive hardware-scoped incompatible core gameplay reviewed twice with archived source-only CLI receipts; fresh scoped gameplay review remains required.'}


def original_gameplay_passages(data, hardware, q):
    """Expose reviewed exact own excerpts as raw sources for a NEW play review.

    This never turns the metadata interpretation into gameplay assertions. It
    supplies original frozen article words with reproducible child-section
    coordinates, only after the full adaptation proof has already replayed.
    """
    scope = hardware.get('originalProductScopeReview') or {}
    if hardware.get('holds') or scope.get('sourceMethod') not in (METHOD_V2,METHOD_V3):
        return []
    available = sections(data, q.display_prose); result = []
    for proof in (scope.get('selectedScopeEvidence') or {}).get('originalGameplay', []):
        if proof.get('section','').startswith('Primary metadata: '):continue
        if not quote_valid(proof, available):
            return []
        if not re.match(r'^Game\s*play\s*>\s*', proof['section'], re.I):
            continue
        label = 'Selected original gameplay: ' + proof['section'] + ' [' + str(proof['start']) + ':' + str(proof['end']) + ']'
        result.append({'sourceUrl': data['sourceUrl'], 'sourceRevision': data['lastRevisionId'],
            'sourceSha256': data['revisionWikitextSha256'], 'section': label, 'text': proof['excerpt'],
            'rawSection': proof['section'], 'rawSectionSha256': proof['sectionSha256'],
            'rawStart': proof['start'], 'rawEnd': proof['end'],
            'sourceLicense': 'CC BY-SA 4.0', 'licenseUrl': 'https://creativecommons.org/licenses/by-sa/4.0/'})
    return result
