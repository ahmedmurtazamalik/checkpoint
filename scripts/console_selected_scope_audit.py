"""Independent raw-snapshot audit for selected-article adaptation reviews."""
import hashlib
import re


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def verify(game, source, hardware, wiki, box, classify, hardware_statement,audit=None):
    if (hardware.get('originalProductScopeReview') or {}).get('sourceMethod') in ('selected-source-adaptation-v2','selected-source-adaptation-v3'):
        return verify_v2(game, source, hardware, wiki, box, classify, hardware_statement,audit)
    from console_metadata_quality import display_prose, field_values, PLATFORMS, release_year, hardware_field
    scope = hardware.get('originalProductScopeReview') or {}
    evidence = scope.get('selectedScopeEvidence') or {}
    raw = wiki.get('revisionWikitext', '')
    fields = {name: box.get(name) or box.get({'platforms': 'platform', 'released': 'release', 'modes': 'mode'}.get(name, '')) or ''
              for name in ('platforms', 'released', 'developer', 'publisher', 'genre', 'modes')}
    allowed, reported = classify(game.get('platforms')), hardware.get('sourceConsolePlatforms', [])
    if (scope.get('sourceMethod') != 'selected-source-adaptation-v1' or scope.get('sourceUrl') != source.get('sourceUrl')
            or scope.get('sourceRevision') != source.get('sourceRevision') or sha(raw) != source.get('revisionWikitextSha256')
            or scope.get('sourceSha256') != sha(raw) or scope.get('platformFieldSha256') != sha(fields['platforms'])
            or scope.get('releaseFieldSha256') != sha(fields['released'])
            or evidence.get('fieldHashes') != {name: sha(value) for name, value in fields.items()}
            or allowed['status'] != 'reported-console-only' or game.get('platforms') != allowed['consolePlatforms']
            or evidence.get('originalIdentity') != {'name': game['name'], 'year': game.get('year'), 'platforms': game['platforms']}
            or release_year(box) != game.get('year') or hardware.get('sourceNonConsolePlatforms')
            or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms')
            or not set(game['platforms']) < set(reported)):
        return False
    headings = list(re.finditer(r'^(={2,6})\s*(.*?)\s*\1\s*$', raw, re.M))
    texts = {'Introduction': display_prose(raw[:headings[0].start()] if headings else raw)}
    stack = []
    for index, heading in enumerate(headings):
        while stack and stack[-1][0] >= len(heading[1]):
            stack.pop()
        stack.append((len(heading[1]), heading[2]))
        label = ' > '.join(name for _, name in stack)
        end = headings[index + 1].start() if index + 1 < len(headings) else len(raw)
        texts[label] = None if label in texts else display_prose(raw[heading.end():end])
    texts = {name: value for name, value in texts.items() if value and not re.search(
        r'\b(?:reception|references|external links|notes|characters|plot|synopsis|story)\b', name, re.I)}
    texts.update({'Infobox video game.' + name: '\n'.join(field_values(value)[0])
                  for name, value in fields.items() if value and name in {'developer', 'publisher', 'genre'}})
    def exact(proof):
        text = texts.get(proof.get('section'))
        lo, hi = proof.get('start'), proof.get('end')
        return (isinstance(text, str) and proof.get('sectionSha256') == sha(text)
                and type(lo) is int and type(hi) is int and 0 <= lo < hi <= len(text)
                and 15 <= hi - lo <= 2400 and proof.get('excerpt') == text[lo:hi])
    def devices(text, values):
        from console_coverage import _CONSOLE_ALIASES
        short = {'Nintendo DS': ['DS','NDS'], 'Nintendo 3DS': ['3DS'], 'GameCube': ['GC'], 'Game Boy Advance': ['GBA'],
                 'Game Boy Color': ['GBC'], 'Game Boy': ['GB'], 'Nintendo 64': ['N64'], 'PlayStation': ['PS','PS1'],
                 'PlayStation 2': ['PS2'], 'PlayStation 3': ['PS3'], 'PlayStation 4': ['PS4'], 'PlayStation 5': ['PS5']}
        for device in values:
            found = False
            for label in [device, *_CONSOLE_ALIASES.get(device, [])]:
                tail = {'PlayStation': r'(?!\s*(?:[2-5]|Portable|Vita)\b)', 'Wii': r'(?!\s+U\b)',
                        'Game Boy': r'(?!\s+(?:Color|Advance)\b)'}.get(device, '')
                if re.search(r'(?<!\w)' + r'\s*'.join(re.escape(word) for word in label.split()) + r'(?!\w)' + tail, text, re.I):
                    found = True; break
            if not found:
                found = any(re.search(r'\(\s*' + re.escape(label) + r'\s*\)|(?:^|>\s*)' + re.escape(label) + r'\s*$', text, re.I | re.M)
                            for label in short.get(device, []))
            if not found:
                return False
        return True
    original, release = evidence.get('originalGameplay') or [], evidence.get('releaseIdentity') or []
    if not original or not release or not all(exact(value) for value in original + release):
        return False
    original_text = '\n'.join(value['section'] + '\n' + value['excerpt'] for value in original)
    release_text = '\n'.join(value['excerpt'] for value in release)
    if (not devices(original_text, game['platforms']) or not devices(release_text, reported)
            or game['name'].casefold() not in release_text.casefold() or str(game['year']) not in release_text
            or not re.search(r'\breleased?\b', release_text, re.I)
            or scope.get('originalSources') != [{'sourceUrl': source['sourceUrl'], 'platforms': game['platforms'], 'basis': release_text}]):
        return False
    builds = evidence.get('excludedBuilds')
    if not isinstance(builds, list) or not builds:
        return False
    covered = set()
    for item in builds:
        platforms = item.get('platforms')
        play, contrast = item.get('gameplayEvidence') or [], item.get('contrastEvidence') or []
        if (not item.get('name') or type(item.get('year')) is not int or str(item['year']) not in PLATFORMS.remove_refs(fields['released'])
                or not isinstance(platforms, list) or not platforms or len(set(platforms)) != len(platforms)
                or set(platforms) & (set(game['platforms']) | covered) or set(platforms) - set(reported)
                or not play or not contrast or not all(exact(proof) for proof in play + contrast)
                or not devices('\n'.join(proof['section'] + '\n' + proof['excerpt'] for proof in play), platforms)
                or not 8 <= len(item.get('materialDifference', '').split()) <= 120):
            return False
        text = '\n'.join(proof['section'] + '\n' + proof['excerpt'] for proof in contrast)
        if (not devices(text, platforms) or not any(devices(text, [value]) for value in game['platforms'])
                or not re.search(r'\b(?:different\s+(?:games?|gameplay|game\s*play|format|mechanics|story|stories)|(?:gameplay|game\s*play)\s+is\s+(?:completely\s+)?different\s+from|completely\s+different|vastly\s+different|separately\s+developed|built\s+from\s+the\s+ground\s+up|not\s+(?:a\s+)?port|instead|whereas|unlike|as\s+opposed\s+to)\b', text, re.I)):
            return False
        covered.update(platforms)
    if (covered != set(reported) - set(game['platforms']) or scope.get('excludedSourcePlatforms') != sorted(covered)
            or scope.get('excludedReleases') != [{'name': value['name'], 'platforms': value['platforms'], 'relationship': 'separate-adaptation',
                 'sourceUrl': source['sourceUrl'], 'basis': value['materialDifference']} for value in builds]):
        return False
    for field in ('developer', 'publisher'):
        parsed, error = field_values(fields[field]); part = (evidence.get('companyPartitions') or {}).get(field) or {}
        kept, removed = part.get('retained') or [], part.get('excluded') or []
        all_values = [value.get('sourceValue') for value in kept + removed]
        if (error or not parsed or part.get('sourceValues') != parsed or not kept
                or len(all_values) != len(parsed) or set(all_values) != set(parsed) or len(set(all_values)) != len(all_values)):
            return False
        for value in kept:
            name, proof = value.get('company', ''), value.get('support') or {}
            label = re.fullmatch(re.escape(name) + r'(?:\s*\(([^()]{1,80})\))?', value.get('sourceValue', '')) if name else None
            if (not name or not re.fullmatch(re.escape(name) + r'(?:\s*\([^()]{1,80}\))?', value.get('sourceValue', ''))
                    or not exact(proof) or name.casefold() not in proof['excerpt'].casefold()
                    or not devices(proof['excerpt'], game['platforms'])):
                return False
            if label and label[1]:
                devices_, auxiliary, error = hardware_field(label[1])
                if error or auxiliary or not devices_ or set(devices_) - set(game['platforms']):
                    return False
        for value in removed:
            build = next((item for item in builds if item['name'] == value.get('releaseName')), None)
            proof = value.get('support') or {}
            if (not build or not exact(proof) or not devices(proof['excerpt'], build['platforms'])
                    or re.sub(r'\s*\([^()]*\)$', '', value['sourceValue']).casefold() not in proof['excerpt'].casefold()):
                return False
    return True


def company(game, source, hardware, field, info, proof, ledger, verified_scope, fingerprint):
    """Recheck field partition plus the full applied ledger, independently."""
    import json
    scope = hardware.get('originalProductScopeReview') or {}
    if not verified_scope or scope.get('sourceMethod') not in ('selected-source-adaptation-v1', 'selected-source-adaptation-v2','selected-source-adaptation-v3'):
        return False
    part = scope['selectedScopeEvidence']['companyPartitions'][field]
    expected = list(dict.fromkeys(item['company'] for item in part['retained']))
    compact = game.get('consoleMetadataReview') or {}
    entries = [item for item in (ledger or {}).get('entries', []) if item.get('id') == game['id']]
    if len(entries) != 1:
        return False
    entry = entries[0]
    stripped = {key: value for key, value in proof.items() if key not in {
        'reviewFile', 'reviewEntryId', 'reviewEntrySha256', 'sourceDescriptionSha256', 'manualReview'}}
    def checksum(value):
        return sha(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')))
    return (proof.get('kind') == 'original-product-company-scope-review' and proof.get('field') == field
            and proof.get('sourceMethod') == scope.get('sourceMethod') and proof.get('metadataOnly') is True
            and proof.get('sourceUrl') == source.get('sourceUrl') and proof.get('sourceRevision') == source.get('sourceRevision')
            and proof.get('sourceSha256') == source.get('revisionWikitextSha256')
            and proof.get('fieldSha256') == scope['selectedScopeEvidence']['fieldHashes'][field]
            and proof.get('section') == 'Infobox video game.' + field
            and proof.get('sectionSha256') == proof.get('fieldSha256')
            and isinstance(proof.get('rawField'), str) and sha(proof['rawField']) == proof.get('fieldSha256')
            and proof.get('excerpt') == proof['rawField'] and proof.get('excerptVerified') is True
            and proof.get('sourceLicense') == 'CC BY-SA 4.0'
            and proof.get('licenseUrl') == 'https://creativecommons.org/licenses/by-sa/4.0/'
            and proof.get('sourceValues') == part['sourceValues'] and proof.get('selectedPartition') == part
            and proof.get('originalProductScopeSha256') == fingerprint and info.get('values') == expected
            and game.get(field) == ', '.join(expected) and entry.get('fields', {}).get(field) == game[field]
            and field in compact.get('originalFields', {}) and entry.get('expectedFields', {}).get(field) == compact['originalFields'][field]
            and proof.get('manualReview') is True and proof.get('reviewFile') == compact.get('reviewFile')
            and proof.get('reviewEntryId') == game['id'] and proof.get('reviewEntrySha256') == checksum(entry)
            and proof.get('sourceDescriptionSha256') == entry.get('sourceDescriptionSha256') == sha(game.get('description') or '')
            and sum(stripped == value for value in entry.get('evidence', [])) == 1)


def _checksum(value):
    import json
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')))


REVIEW_PROTOCOLS = {
    'proposal-v1': ('jobs', '0cc4e2a2346598a51203087ef720beea573ff9fc5f53647878d14b0e3f717551'),
    'proposal-v2': ('jobs-v2', '121a80990bcc534a6cb5beed7c1c0892b22d98df972fc8d0ad5c6eea61fbd3dd'),
    'skeptic-v1': ('skeptic-jobs', 'ff80d17d58728150fefe9cab0af8772848a12eb33daa29ccbb9bebbfd85fa039'),
    'proposal-v3': ('jobs-v3','32bfc6999e118c1764a31232d45bf831ea12f2e12cc6888a6f914490bbdfe85c'),
    'skeptic-v3': ('skeptic-jobs-v3','3ae23ba1dfe06c0fb074243d43bb1551db6774a6c515b6ca0d6565d0be4dd670')}

def _archived_review(proof, game, role):
    """Independently read and hash the complete native review transaction."""
    import json
    from pathlib import Path
    protocols = REVIEW_PROTOCOLS
    try:
        kind = proof['protocol']; folder, prefix_sha = protocols[kind]
        if kind.startswith('skeptic-') != (role == 'skeptic'):
            return None
        jobid = proof['jobId']
        if not re.fullmatch(r'\d{8}T\d{6}Z-[0-9a-f]{16}', jobid):
            return None
        relative = '.cache/console-review-5000/selected-scopes/' + folder + '/' + jobid
        if proof.get('jobPath') != relative or proof.get('reviewedAt') != jobid[:4] + '-' + jobid[4:6] + '-' + jobid[6:8]:
            return None
        job = Path(__file__).resolve().parents[1] / relative
        artifacts = {name: (job / name).read_text() for name in ('input.json','response.json','prompt.txt','command.json','schema.json','events.jsonl','stats.json')}
        if proof.get('artifactHashes') != {name: sha(value) for name, value in artifacts.items()}:
            return None
        inputs = json.loads(artifacts['input.json']); output = json.loads(artifacts['response.json'])['records']
        if not isinstance(inputs, list) or len(inputs) != len(output) or {value['id'] for value in inputs} != set(output):
            return None
        rows = [value for value in inputs if value['id'] == game['id']]
        if len(rows) != 1 or rows[0].get('name') != game['name']:
            return None
        facts, answer = rows[0], output[game['id']]
        if proof.get('recordInputSha256') != _checksum(facts) or proof.get('recordOutputSha256') != _checksum(answer):
            return None
        prefix, encoded = artifacts['prompt.txt'].split('\nBEGIN PUBLIC FROZEN ARTICLE FACTS\n', 1)
        if sha(prefix) != prefix_sha or encoded != json.dumps(inputs, ensure_ascii=False) + '\nEND PUBLIC FROZEN ARTICLE FACTS\n':
            return None
        command = json.loads(artifacts['command.json'])
        expected = ['--config','service_tier="default"','--disable','multi_agent','--disable','apps','--config','web_search="disabled"',
                    'exec','--ephemeral','--sandbox','read-only','--json','--output-schema',str(job/'schema.json'),
                    '--output-last-message',str(job/'response.json'),'-']
        hardening = ['--disable','shell_tool','--disable','unified_exec']
        restricted = expected[:8] + hardening + expected[8:]
        if not command or Path(command[0]).name != 'codex' or command[1:] not in (expected, restricted):
            return None
        events = [json.loads(line) for line in artifacts['events.jsonl'].splitlines() if line.strip()]
        if (not any(value.get('type') == 'turn.completed' for value in events)
                or any(value.get('type') in {'turn.failed','error'} for value in events)
                or any(value.get('type','').startswith('item.') and value.get('item',{}).get('type') not in {'agent_message','reasoning'} for value in events)
                or not any(value.get('type') == 'item.completed' and value.get('item',{}).get('type') == 'agent_message'
                    and value.get('item',{}).get('text','').strip() == artifacts['response.json'].strip() for value in events)):
            return None
        stats = json.loads(artifacts['stats.json'])
        if stats.get('event') != 'scope_review_completed' or stats.get('jobId') != jobid or stats.get('records') != len(inputs):
            return None
        if answer.get('status') != ('approved' if role == 'skeptic' else 'ready') or answer.get('concerns') != [] or len(answer.get('basis','').split()) < 10:
            return None
        return facts, answer
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


def verify_v2(game, source, hardware, wiki, box, classify, hardware_statement,audit=None):
    from console_metadata_quality import display_prose, field_values, PLATFORMS, release_year, hardware_field
    scope = hardware.get('originalProductScopeReview') or {}; ev = scope.get('selectedScopeEvidence') or {}
    raw = wiki.get('revisionWikitext', '')
    fields = {name: box.get(name) or box.get({'platforms':'platform','released':'release','modes':'mode'}.get(name,'')) or ''
              for name in ('platforms','released','developer','publisher','genre','modes')}
    allowed = classify(game.get('platforms')); reported = hardware.get('sourceConsolePlatforms', [])
    if (scope.get('sourceMethod') not in ('selected-source-adaptation-v2','selected-source-adaptation-v3') or scope.get('sourceUrl') != source.get('sourceUrl')
            or scope.get('sourceRevision') != source.get('sourceRevision') or sha(raw) != source.get('revisionWikitextSha256')
            or scope.get('sourceSha256') != sha(raw) or scope.get('platformFieldSha256') != sha(fields['platforms'])
            or scope.get('releaseFieldSha256') != sha(fields['released']) or ev.get('fieldHashes') != {k:sha(v) for k,v in fields.items()}
            or allowed['status'] != 'reported-console-only' or allowed['consolePlatforms'] != game.get('platforms')
            or scope.get('platforms') != game['platforms'] or release_year(box) != game.get('year')
            or ev.get('originalIdentity') != {'name':game['name'],'year':game['year'],'platforms':game['platforms']}
            or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms') or hardware.get('sourceNonConsolePlatforms')
            or not set(game['platforms']) < set(reported)):
        return False
    # Render sections from the raw artifact independently of the producer.
    marks = list(re.finditer(r'^(={2,6})\s*(.*?)\s*\1\s*$', raw, re.M)); sections_ = {'Introduction': display_prose(raw[:marks[0].start()] if marks else raw)}; stack=[]
    for index, mark in enumerate(marks):
        while stack and stack[-1][0] >= len(mark[1]): stack.pop()
        stack.append((len(mark[1]),mark[2])); label=' > '.join(v for _,v in stack)
        text = display_prose(raw[mark.end():marks[index+1].start() if index+1<len(marks) else len(raw)])
        sections_[label] = None if label in sections_ else text
    sections_ = {key:value for key,value in sections_.items() if value and not re.search(r'\b(?:reception|references|external links|notes|characters|plot|synopsis|story)\b',key,re.I)}
    texts = dict(sections_)
    texts.update({'rawFields.'+name:value for name,value in box.items() if name in {'platforms','platform','released','release','developer','publisher','genre','modes','mode'} and value})
    texts.update({'Infobox video game.'+name:'\n'.join(field_values(box[name])[0]) for name in ('developer','publisher','genre') if box.get(name)})
    if scope.get('sourceMethod')=='selected-source-adaptation-v3':
        from console_selected_primary_audit import article_sections
        if audit is None:return False
        if game.get('id') == 'wikidata-Q20379871':
            named = {'NHL 16':['PlayStation 4','Xbox One'], 'NHL: Legacy Edition':['PlayStation 3','Xbox 360']}
            expected = ''.join("'''''" + title + "'''''<br>{{Unbulleted list||"
                               + '|'.join('[[' + device + ']]' for device in devices) + '|}}'
                               for title, devices in named.items())
            if (PLATFORMS.remove_refs(fields['platforms']) != expected
                    or hardware.get('sourceNamedEditionHardwareGroups') != named
                    or reported != named['NHL 16'] + named['NHL: Legacy Edition']
                    or game['platforms'] != named['NHL 16']):
                return False
        primary=article_sections(ev.get('primaryEvidenceSources'),game,audit)
        if primary is None or any(set(block['product']['platforms'])-set(reported)for block in ev['primaryEvidenceSources']):return False
        texts.update(primary)
    def exact(proof, narrative=False):
        text = texts.get(proof.get('section')); lo,hi=proof.get('start'),proof.get('end')
        return (isinstance(text,str) and proof.get('sectionSha256')==sha(text) and type(lo)is int and type(hi)is int
                and 0<=lo<hi<=len(text) and (1 if proof.get('section','').startswith(('rawFields.','Infobox video game.')) else 15)<=hi-lo<=2400 and text[lo:hi]==proof.get('excerpt')
                and (not narrative or not proof['section'].startswith(('rawFields.','Infobox video game.'))))
    def devices(text, platforms):
        # Explicit shorthand is allowed in hardware headings and parenthetical
        # qualifiers; broad prose matching still uses the independent audit.
        short={'Nintendo DS':['DS','NDS'],'Nintendo 3DS':['3DS'],'Game Boy Advance':['GBA'],'Game Boy Color':['GBC'],'Game Boy':['GB'],
               'GameCube':['GC'],'Nintendo 64':['N64'],'PlayStation':['PS','PS1'],'PlayStation 2':['PS2'],'PlayStation 3':['PS3'],'PlayStation 4':['PS4'],'PlayStation 5':['PS5']}
        for platform in platforms:
            from console_coverage import _CONSOLE_ALIASES
            found = False
            for label in [platform, *_CONSOLE_ALIASES.get(platform, [])]:
                tail = {'PlayStation': r'(?!\s*(?:[2-5]|Portable|Vita)\b)', 'Wii': r'(?!\s+U\b)', 'Game Boy': r'(?!\s+(?:Color|Advance)\b)'}.get(platform, '')
                if re.search(r'(?<!\w)' + r'\s*'.join(re.escape(word) for word in label.split()) + r'(?!\w)' + tail, text, re.I):
                    found = True; break
            if found: continue
            if not any(re.search(r'\(\s*'+re.escape(label)+r'\s*\)|(?:^|>\s*)'+re.escape(label)+r'\s*$|(?<!\w)'+re.escape(label)+r'\s+(?:version|release|build)\b',text,re.I|re.M) for label in short.get(platform,[])):
                return False
        return True
    genre_terms=[part.strip()for part in re.split(r',\s*(?![^()]*\))|\n','\n'.join(field_values(fields['genre'])[0]))if part.strip()]
    if scope.get('sourceMethod')=='selected-source-adaptation-v3':
        part=ev.get('genrePartition')or{};kept=part.get('retained')or[];removed=part.get('excluded')or[];names=[v.get('sourceTerm')for v in kept+removed]
        if (not kept or part.get('sourceValues')!=field_values(fields['genre'])[0]or part.get('sourceTerms')!=genre_terms
                or len(names)!=len(genre_terms)or set(names)!=set(genre_terms)or len(names)!=len(set(names))):return False
        for item in kept:
            genre=item.get('genre','');label=re.fullmatch(re.escape(genre)+r'(?:\s*\(([^()]{1,80})\))?',item.get('sourceTerm',''))if genre else None;proof=item.get('support')or{}
            if not label or not exact(proof)or item['sourceTerm']not in proof['excerpt']:return False
            suffix=re.search(r'\(([^()]{1,80})\)$',item['sourceTerm'])
            if suffix:
                scoped,aux,error=hardware_field(suffix[1])
                if not error and not aux and scoped and set(scoped)-set(game['platforms']):return False
            if label[1]:
                values,aux,error=hardware_field(label[1])
                if error or aux or not values or set(values)-set(game['platforms']):return False
        for item in removed:
            build=next((b for b in ev['excludedBuilds']if b['name']==item.get('releaseName')),None);proof=item.get('support')or{}
            if not build or not exact(proof)or item['sourceTerm']not in proof['excerpt']or not devices(proof['section']+'\n'+proof['excerpt'],build['platforms']):return False
    original, release = ev.get('originalGameplay') or [], ev.get('releaseIdentity') or []
    if not original or not release or not all(exact(p,True) for p in original) or not all(exact(p) for p in release):
        return False
    builds = ev.get('excludedBuilds'); covered=set()
    if not isinstance(builds,list) or not builds: return False
    for build in builds:
        platforms=build.get('platforms'); play=build.get('gameplayEvidence') or []; comparison=build.get('contrastEvidence') or []
        if (not build.get('name') or type(build.get('year'))is not int or str(build['year'])not in PLATFORMS.remove_refs(fields['released'])
                or not isinstance(platforms,list) or not platforms or len(platforms)!=len(set(platforms))
                or set(platforms)&(set(game['platforms'])|covered) or set(platforms)-set(reported)
                or not play or not comparison or not all(exact(p,True) for p in play+comparison)
                or not devices('\n'.join(p['section']+'\n'+p['excerpt'] for p in play),platforms)
                or not 8<=len(build.get('materialDifference','').split())<=120): return False
        covered.update(platforms)
    release_text='\n'.join(p['excerpt'] for p in release)
    if (covered!=set(reported)-set(game['platforms']) or scope.get('excludedSourcePlatforms')!=sorted(covered)
            or scope.get('originalSources')!=[{'sourceUrl':source['sourceUrl'],'platforms':game['platforms'],'basis':release_text}]
            or scope.get('excludedReleases')!=[{'name':b['name'],'platforms':b['platforms'],'relationship':'separate-adaptation','sourceUrl':source['sourceUrl'],'basis':b['materialDifference']}for b in builds]): return False
    for field in ('developer','publisher'):
        parsed,error=field_values(fields[field]); part=(ev.get('companyPartitions')or{}).get(field)or{}
        kept,removed=part.get('retained')or[],part.get('excluded')or[]; names=[p.get('sourceValue') for p in kept+removed]
        if error or not parsed or not kept or part.get('sourceValues')!=parsed or len(names)!=len(parsed) or set(names)!=set(parsed) or len(names)!=len(set(names)):return False
        for item in kept:
            company=item.get('company',''); proof=item.get('support')or{}; label=re.fullmatch(re.escape(company)+r'(?:\s*\(([^()]{1,80})\))?',item.get('sourceValue',''))if company else None
            if (not label or not exact(proof) or company.casefold()not in proof['excerpt'].casefold()
                    or proof['section']not in {'rawFields.'+field,'Infobox video game.'+field} and not devices(proof['section']+'\n'+proof['excerpt'],game['platforms'])):return False
            if label[1]:
                credit_hardware = label[1]
                if (scope['sourceMethod'] == 'selected-source-adaptation-v3'
                        and game['id'] == 'wikidata-Q2355229' and field == 'developer'
                        and item['sourceValue'] == 'Universal Studios Digital Arts (PS)'):
                    credit_hardware = 'PlayStation'
                values,aux,error=hardware_field(credit_hardware)
                if error or aux or not values or set(values)-set(game['platforms']):return False
        for item in removed:
            build=next((b for b in builds if b['name']==item.get('releaseName')),None); proof=item.get('support')or{}; company=re.sub(r'\s*\([^()]*\)$','',item.get('sourceValue',''))
            if not build or not company or not exact(proof) or company.casefold()not in proof['excerpt'].casefold() or not devices(proof['section']+'\n'+proof['excerpt'],build['platforms']):return False
    receipts=ev.get('semanticReviews')or{}; proposed=_archived_review(receipts.get('proposal')or{},game,'proposal'); checked=_archived_review(receipts.get('skeptic')or{},game,'skeptic')
    if scope.get('sourceMethod')=='selected-source-adaptation-v3'and(receipts.get('proposal',{}).get('protocol')!='proposal-v3'or receipts.get('skeptic',{}).get('protocol')!='skeptic-v3'):return False
    if not proposed or not checked:return False
    facts,answer=proposed; checked_facts,verdict=checked
    if (facts.get('sourceUrl')!=wiki.get('sourceUrl') or facts.get('revision')!=wiki.get('lastRevisionId') or facts.get('sourceSha256')!=sha(raw)
            or facts.get('year')!=game['year'] or facts.get('externalIds')!=game.get('externalIds') or facts.get('sections')!={key:value for key,value in texts.items()if not key.startswith('rawFields.')}
            or scope.get('sourceMethod')=='selected-source-adaptation-v3'and facts.get('primaryEvidenceSources')!=ev.get('primaryEvidenceSources')
            or scope.get('sourceMethod')=='selected-source-adaptation-v3'and facts.get('sourceGenreTerms')!=genre_terms
            or set(facts.get('rawFields',{}))!={'platforms','released','release','developer','publisher','genre','modes'}
            or any(box.get(field)!=value for field,value in facts.get('rawFields',{}).items())
            or facts.get('sourceValues')!={field:field_values(box.get(field,''))[0]for field in ('developer','publisher','genre')}
            or set(checked_facts)!=set(facts)|{'completeRevisionWikitext','proposal'} or any(checked_facts[key]!=value for key,value in facts.items())
            or checked_facts['completeRevisionWikitext']!=raw or checked_facts['proposal'].get('id')!=game['id'] or checked_facts['proposal'].get('name')!=game['name']
            or {k:v for k,v in checked_facts['proposal'].items()if k not in {'id','name','generation'}}!=answer
            or answer.get('platforms')!=game['platforms'] or answer.get('basis')!=scope.get('basis')):return False
    def plain(value):
        if isinstance(value,list):return [plain(v)for v in value]
        if isinstance(value,dict):return {k:plain(v)for k,v in value.items()if k not in {'sectionSha256','start','end'}}
        return value
    return all(answer.get(key)==plain(ev.get(key))for key in ('releaseIdentity','originalGameplay','excludedBuilds','companyPartitions')+(('genrePartition',)if scope.get('sourceMethod')=='selected-source-adaptation-v3'else()))


def genre(game,source,hardware,info,proof,ledger,verified_scope,fingerprint,map_genres):
    """Independent exact genre partition, taxonomy and applied-ledger replay."""
    import json
    scope=hardware.get('originalProductScopeReview')or{};compact=game.get('consoleMetadataReview')or{}
    if not verified_scope or scope.get('sourceMethod')!='selected-source-adaptation-v3':return False
    entries=[v for v in(ledger or{}).get('entries',[])if v.get('id')==game['id']]
    if len(entries)!=1:return False
    entry=entries[0];part=scope['selectedScopeEvidence'].get('genrePartition')or{};raw_genres=[v['genre']for v in part['retained']]
    stripped={k:v for k,v in proof.items()if k not in {'reviewFile','reviewEntryId','reviewEntrySha256','sourceDescriptionSha256','manualReview'}}
    checksum=lambda value:sha(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')))
    return (proof.get('kind')=='original-product-genre-scope-review'and proof.get('sourceMethod')==scope['sourceMethod']and proof.get('metadataOnly')is True
        and proof.get('sourceUrl')==source.get('sourceUrl')and proof.get('sourceRevision')==source.get('sourceRevision')and proof.get('sourceSha256')==source.get('revisionWikitextSha256')
        and proof.get('fieldSha256')==scope['selectedScopeEvidence']['fieldHashes']['genre']and isinstance(proof.get('rawField'),str)
        and sha(proof['rawField'])==proof['fieldSha256']and proof.get('excerpt')==proof['rawField']and proof.get('section')=='Infobox video game.genre'
        and proof.get('sectionSha256')==proof['fieldSha256']and proof.get('excerptVerified')is True and proof.get('sourceLicense')=='CC BY-SA 4.0'
        and proof.get('licenseUrl')=='https://creativecommons.org/licenses/by-sa/4.0/'and proof.get('sourceValues')==part['sourceValues']and proof.get('selectedPartition')==part
        and proof.get('originalProductScopeSha256')==fingerprint and info.get('values')==raw_genres and game.get('genres')==map_genres(raw_genres)
        and entry.get('fields',{}).get('genres')==game['genres']and'genres'in compact.get('originalFields',{})and entry.get('expectedFields',{}).get('genres')==compact['originalFields']['genres']
        and proof.get('manualReview')is True and proof.get('reviewFile')==compact.get('reviewFile')and proof.get('reviewEntryId')==game['id']
        and proof.get('reviewEntrySha256')==checksum(entry)and proof.get('sourceDescriptionSha256')==entry.get('sourceDescriptionSha256')==sha(game.get('description')or'')
        and sum(stripped==v for v in entry.get('evidence',[]))==1)


def original_gameplay_errors(game, review, verified_scope, wiki=None):
    """Replay child-section source slices independently, including play offsets."""
    prefix = 'Selected original gameplay: '
    labels = [value for value in review.get('eligibleSourceSections', []) if str(value.get('section','')).startswith(prefix)]
    proofs = [value for name in ('objectiveEvidence','playFacts','tagEvidence','modes') for value in review.get(name, [])
              if str(value.get('sourceField') or value.get('section','')).startswith(prefix)]
    if not labels and not proofs:
        return []
    hardware = review.get('sourceHardwareReview') or {}; scope = hardware.get('originalProductScopeReview') or {}
    if not verified_scope or scope.get('sourceMethod') not in ('selected-source-adaptation-v2','selected-source-adaptation-v3') or hardware.get('holds'):
        return ['selected original gameplay lacks independently replayed adaptation scope']
    if wiki is None:
        return ['selected original gameplay lacks frozen raw article']
    from console_metadata_quality import display_prose
    raw = wiki.get('revisionWikitext','')
    if sha(raw) != scope.get('sourceSha256'):
        return ['selected original gameplay raw article hash mismatch']
    marks=list(re.finditer(r'^(={2,6})\s*(.*?)\s*\1\s*$',raw,re.M)); texts={}; stack=[]
    for index,mark in enumerate(marks):
        while stack and stack[-1][0]>=len(mark[1]):stack.pop()
        stack.append((len(mark[1]),mark[2])); name=' > '.join(value for _,value in stack)
        text=display_prose(raw[mark.end():marks[index+1].start()if index+1<len(marks)else len(raw)])
        texts[name]=None if name in texts else text
    expected={}
    for proof in (scope.get('selectedScopeEvidence')or{}).get('originalGameplay',[]):
        section=proof.get('section',''); text=texts.get(section); lo,hi=proof.get('start'),proof.get('end')
        if not re.match(r'^Game\s*play\s*>\s*',section,re.I):continue
        if (not isinstance(text,str) or sha(text)!=proof.get('sectionSha256') or type(lo)is not int or type(hi)is not int
                or not 0<=lo<hi<=len(text) or text[lo:hi]!=proof.get('excerpt')):
            return ['selected original gameplay excerpt lacks exact raw section coordinates']
        label=prefix+section+' ['+str(lo)+':'+str(hi)+']'; expected[label]=proof['excerpt']
    if len(labels)!=len(expected) or {value.get('section')for value in labels}!=set(expected):
        return ['selected original gameplay eligible source partition mismatch']
    for value in labels:
        if value.get('sourceKind')!='wikipedia-gameplay' or value.get('objectiveOnly')is not False or value.get('sectionSha256')!=sha(expected[value['section']]):
            return ['selected original gameplay source kind/hash mismatch']
    for proof in proofs:
        field=proof.get('sourceField')or proof.get('section');text=expected.get(field);lo,hi=proof.get('matchStart'),proof.get('matchEnd')
        if (not isinstance(text,str) or proof.get('sourceKind')!='wikipedia-gameplay' or proof.get('objectiveOnly') or proof.get('metadataOnly')
                or proof.get('sourceUrl')!=scope['sourceUrl'] or proof.get('sourceRevision')!=scope['sourceRevision'] or proof.get('sourceSha256')!=sha(raw)
                or proof.get('sectionSha256')!=sha(text) or proof.get('sourceTextSha256',sha(text))!=sha(text)
                or type(lo)is not int or type(hi)is not int or not 0<=lo<hi<=len(text) or text[lo:hi]!=proof.get('excerpt')):
            return ['selected original gameplay proof lacks exact eligible source slice/offsets']
    return []
