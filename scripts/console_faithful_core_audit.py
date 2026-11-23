"""Independent ledger/raw-byte audit for metadata-only faithful-core relations."""
import datetime
import hashlib
import re
from pathlib import Path
from urllib.parse import urlsplit


def own_primary_heading(record, heading, product, relation_kind):
    host=urlsplit(record.get('sourceUrl','')).hostname or ''
    if record.get('kind')=='published-review' and (host=='digitallydownloaded.net' or host.endswith('.digitallydownloaded.net')):
        expected={'Review: '+product['name']+' ('+device+') – Digitally Downloaded' for device in product['platforms']}
        return heading in expected
    return (record.get('kind')=='official-product' and relation_kind=='includes-retained-base-game'
        and (host=='nintendo.com' or host.endswith('.nintendo.com'))
        and product['platforms']==['Nintendo Switch 2']
        and heading==product['name']+' – Nintendo Switch 2 Edition')


def own_edition_devices(text,title):
    devices=set();labels={'PS3':'PlayStation 3','PS4':'PlayStation 4','Vita':'PS Vita'}
    if re.search(r'(?:^|\n)(?:#{1,6} )?Review Platform:\nSony PSP(?:\n|$)',text):devices.add('PSP')
    for label,device in {'ファミリーコンピュータ':'NES','ゲームボーイ':'Game Boy'}.items():
        if re.fullmatch(r'対応ハード\n'+re.escape(label),text):devices.add(device)
    for line in text.splitlines():
        match=re.fullmatch(re.escape(title)+r'\s*\(([^()]{1,100})\)',line)
        if not match:continue
        tokens=[re.sub(r'\s*\[reviewed\]$','',value.strip())for value in match[1].split(',')]
        if tokens and all(value in labels for value in tokens):devices.update(labels[value]for value in tokens)
    return devices


def publication_date(record, quote, text, heading):
    """Parse an elapsed own release/byline date, excluding comment dates."""
    try:
        host = urlsplit(record['sourceUrl']).hostname or ''
        if host=='digitallydownloaded.net' or host.endswith('.digitallydownloaded.net'):
            found=re.fullmatch(r'by [^\n]{2,100}\n([A-Z][a-z]+ \d{1,2}, (?:19|20)\d{2})',quote)
            if not found or text.splitlines()[:2]!=quote.splitlines() or heading!=record.get('title') or not heading.startswith('Review: '):return None
            return datetime.datetime.strptime(found[1],'%B %d, %Y').date()
        if host == 'worthplaying.com' or host.endswith('.worthplaying.com'):
            found=re.fullmatch(r'by [^\n]{2,100} on ([A-Z][a-z]{2})\. (\d{1,2}), ((?:19|20)\d{2}) @ \d{1,2}:\d{2} [ap]\.m\. [A-Z]{2,4}',quote)
            at=text.index(quote);heading_at=text.rfind(heading,0,at)
            if not found or heading_at<0 or at-heading_at>300 or re.search(r'(?:^|\n)Comments?\b',text[heading_at:at]):return None
            return datetime.datetime.strptime(' '.join(found.groups()),'%b %d %Y').date()
        if host == 'rpgfan.com' or host.endswith('.rpgfan.com'):
            found=re.fullmatch(r'Review by [^\n]{2,100} · ([A-Z][a-z]+ \d{1,2}, (?:19|20)\d{2})',quote)
            if found:
                at=text.index(quote);heading_at=text.rfind(heading,0,at)
                if heading_at < 0 or at-heading_at > 500 or 'Game Review'not in text[at:at+160]:return None
                return datetime.datetime.strptime(found[1],'%B %d, %Y').date()
        if host == 'destructoid.com' or host.endswith('.destructoid.com'):
            found = re.fullmatch(r'[^\n]{2,100} \| [^\n]{2,100}\nPublished: ([A-Z][a-z]{2} \d{1,2}, (?:19|20)\d{2}) \d{1,2}:\d{2} (?:am|pm)',quote)
            if found:
                at=text.index(quote);heading_at=text.rfind(heading,0,at)
                if heading_at < 0 or at-heading_at > 1800 or re.search(r'(?:^|\n)(?:Comments?|Related posts)\b',text[:at]):return None
                return datetime.datetime.strptime(found[1],'%b %d, %Y').date()
        if record.get('kind') == 'published-comparison':
            host = urlsplit(record['sourceUrl']).hostname or ''
            if not (host == 'nintendoworldreport.com' or host.endswith('.nintendoworldreport.com')): return None
            found = re.fullmatch(r'by [^\n]{2,100} - ([A-Z][a-z]+ \d{1,2}, (?:19|20)\d{2}), [^\n]{2,40}', quote)
            at = text.index(quote); heading_at = text.rfind(heading, 0, at)
            if not found or heading_at < 0 or at - heading_at > 300 or re.search(r'(?:^|\n)Talkback\b',text[:at]): return None
            return datetime.datetime.strptime(found[1], '%B %d, %Y').date()
        if record['kind'] == 'official-product':
            japanese=re.fullmatch(r'発売日\n((?:19|20)\d{2})年(\d{1,2})月(\d{1,2})日',quote)
            if japanese:return datetime.date(*map(int,japanese.groups()))
            if not re.search(r'\bRelease date\s*:', quote, re.I): return None
            found = re.search(r'\b(\d{1,2}/\d{1,2}/(?:19|20)\d{2})\b', quote)
            return datetime.datetime.strptime(found[1], '%d/%m/%Y').date() if found else None
        if re.match(r'By\s+\S', quote, re.I):
            at=text.index(quote);heading_at=text.rfind(heading,0,at)
            if heading_at<0 or at-heading_at>1800 or re.search(r'(?:^|\n)(?:Comments?|Talkback)\b',text[heading_at:at]):return None
            found = re.search(r'\b((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+(?:19|20)\d{2})\b', quote, re.I)
            return datetime.datetime.strptime(found[1].replace(',', ''), '%B %d %Y').date() if found else None
        host = urlsplit(record['sourceUrl']).hostname or ''
        if host != 'nintendolife.com' and not host.endswith('.nintendolife.com'): return None
        found = re.fullmatch(r'[^\n]{0,100}review by [^\n]{2,100}\n(?:\*\s*)?(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) (\d{1,2})(?:st|nd|rd|th) ([A-Z][a-z]{2}) ((?:19|20)\d{2})', quote)
        if not found: return None
        at = text.index(quote); heading_at = text.rfind(heading, 0, at)
        if heading_at < 0 or at - heading_at > 1200 or 'Version Reviewed:' not in text[heading_at:at]: return None
        if re.search(r'(?:^|\n)Comments?\s+\d+', text[:at]): return None
        return datetime.datetime.strptime(' '.join(found.groups()), '%d %b %Y').date()
    except (KeyError, ValueError, TypeError):
        return None


def valid(proof, game, source, wiki, box, audit, root=None):
    if proof.get('kind') == 'selected-wikipedia-faithful-core-review':
        import console_wiki_faithful_core_audit
        return console_wiki_faithful_core_audit.valid(proof, game, source, wiki, box, audit)
    root = Path(root or audit.ROOT)
    if (proof.get('kind') != 'faithful-core-release-review' or proof.get('field') != 'platforms'
            or proof.get('metadataOnly') is not True or not proof.get('basis')
            or proof.get('sourceUrl') != source.get('sourceUrl') or proof.get('sourceRevision') != source.get('sourceRevision')
            or proof.get('sourceSha256') != source.get('revisionWikitextSha256')
            or audit.digest(wiki.get('revisionWikitext', '')) != source.get('revisionWikitextSha256')
            or proof.get('platformFieldSha256') != audit.digest(box.get('platforms') or box.get('platform') or '')
            or proof.get('releaseFieldSha256') != audit.digest(box.get('released') or box.get('release') or '')
            or proof.get('platforms') != game.get('platforms')):
        return False
    original, related = proof.get('originalProduct') or {}, proof.get('relatedProduct') or {}
    platforms = set(game.get('platforms') or [])
    if (original.get('name') != game.get('name') or original.get('year') != game.get('year')
            or not original.get('platforms') or not related.get('platforms')
            or not set(original['platforms']) <= platforms or not set(related['platforms']) <= platforms
            or not related.get('name') or not isinstance(related.get('year'), int)
            or not game['year'] <= related['year'] <= audit.AS_OF.year
            or str(related['year']) not in (box.get('released') or box.get('release') or '')
            or related['name'] not in wiki.get('revisionWikitext', '')
            or any(audit.classify_platforms(product['platforms'])['status'] != 'reported-console-only' for product in (original, related))):
        return False
    record = proof.get('primaryEvidence') or {}
    official = {'nintendo.com', 'nintendo.co.jp', 'playstation.com', 'xbox.com', 'ea.com', 'sega.com', 'konami.com', 'capcom.com', 'atlus.com', 'hallab.co.jp'}
    editorial = {'gamespot.com', 'nintendoworldreport.com', 'rpgfan.com', 'nintendolife.com', 'eurogamer.net', 'ign.com', 'worthplaying.com', 'destructoid.com', 'digitallydownloaded.net'}
    if record.get('kind') not in {'official-product', 'published-review', 'contemporary-review', 'published-comparison'} or record.get('extractionVersion') not in {'visible-html-v2', 'openai-web-v1'}:
        return False
    allowed = official if record['kind'] == 'official-product' else editorial
    for url in (record.get('sourceUrl', ''), record.get('finalUrl', '')):
        parsed = urlsplit(url); host = parsed.hostname or ''
        if (parsed.scheme != 'https' or parsed.username or parsed.password or parsed.port not in {None, 443}
                or not any(host == domain or host.endswith('.' + domain) for domain in allowed)):
            return False
    try:
        acquired = datetime.datetime.fromisoformat(record['fetchedAt'].replace('Z', '+00:00')).date()
        path = root / record['rawFile']
        if (Path(record['rawFile']).is_absolute() or acquired > audit.AS_OF
                or not path.resolve().is_relative_to((root / '.cache/console-expansion-3/supplemental/raw').resolve())):
            return False
        raw = path.read_bytes()
        from console_metadata_quality import extract_supplemental_html
        if record['extractionVersion'] == 'openai-web-v1':
            import json
            from console_supplement_web import extract_supplemental_web
            page = extract_supplemental_web(raw); receipt = json.loads(raw)
            if (record.get('artifactKind') != 'public-web-retrieval-receipt'
                    or record.get('extractionToolVersion') != page['toolVersion']
                    or receipt.get('sourceUrl') != record['sourceUrl'] or page['finalUrl'] != record['finalUrl']):
                return False
        else:
            page = extract_supplemental_html(raw)
    except (KeyError, ValueError, OSError):
        return False
    text = page['text']
    if (hashlib.sha256(raw).hexdigest() != record.get('rawSha256') or audit.digest(text) != record.get('textSha256')
            or record.get('sourceId') != audit.digest(record['sourceUrl'])[:24] or page['title'] != record.get('title')
            or len(text.split()) < 100):
        return False
    dated = proof.get('datedReleaseQuote', '')
    if not dated or dated not in text or text.count(dated) != 1:
        return False
    if record['kind'] == 'official-product' and str(related['year']) not in dated:
        return False
    elapsed = publication_date(record, dated, text, proof.get('titleQuote', ''))
    if elapsed is None or elapsed > audit.AS_OF or elapsed.year < related['year']:
        return False
    heading, hardware, relation = (proof.get(key, '') for key in ('titleQuote', 'hardwareQuote', 'relationshipExcerpt'))
    own_keys = {audit.supplement_title_key(value) for value in (related['name'],related['name']+' Review','Review: '+related['name'])}
    bilingual=heading.split('／')
    bilingual_title=(len(bilingual)==2 and re.search(r'[\u3040-\u30ff\u3400-\u9fff]',bilingual[0])
        and audit.supplement_title_key(bilingual[1])in own_keys)
    original_title_pattern=r'(?<!\w)'+r'\W+'.join(re.escape(token)for token in re.findall(r'\w+',original['name']))+r'(?!\w)'
    comparison_identity = (record['kind'] == 'published-comparison' and proof.get('relationshipKind') == 'named-same-game'
        and re.search(r'(?<!\w)' + re.escape(original['name']) + r'$', heading)
        and relation.startswith(related['name'] + ' came out recently for ')
        and hardware == relation.split('\n', 1)[0]
        and re.search(r'(?<!\w)' + re.escape(related['name']) + r' came out recently for Wii and DS,', hardware)
        and set(related['platforms']) == {'Wii','Nintendo DS'})
    if (not heading or heading not in [page['title'], *page['headings']]
            or not (comparison_identity or bilingual_title or own_primary_heading(record,heading,related,proof.get('relationshipKind')) or audit.supplement_title_key(heading) in own_keys or (re.fullmatch(re.escape(related['name']) + r'\s+Review\s*\([^()]{1,80}\)', heading, re.I)
                    and any(audit.supplemental_hardware_statement(heading, platform, related['name'], record['sourceUrl']) for platform in related['platforms'])))
            or not hardware or len(hardware) > 1800 or hardware not in text
            or not (comparison_identity or all(audit.supplemental_hardware_statement(hardware, platform, related['name'], record['sourceUrl']) or platform in own_edition_devices(hardware,related['name']) for platform in related['platforms']))
            or not relation or len(relation) > 3000 or text.count(relation) != 1
            or not (re.search(original_title_pattern,relation,re.I) or any(audit.supplemental_hardware_statement(relation, platform, original['name'], record['sourceUrl']) or platform in own_edition_devices(relation,related['name']) for platform in original['platforms'])
                or (proof.get('relationshipKind') == 'original-core-reference' and original['platforms'] == ['Nintendo DS']
                    and re.search(r'\boriginal DS release\b', relation))
                or (proof.get('relationshipKind')=='retained-basic-system' and original['platforms']==['Game Boy']
                    and '基本システムはゲームボーイ版を踏襲しながらも'in relation))
            or re.search(r'\b(?:preview|upcoming|unreleased|planned|cancelled|canceled)\b', heading, re.I)
            or (not comparison_identity and not(record['kind']=='official-product'and'発売日\n'in dated) and not re.search(r'\b(?:Review|Release date|Release\s+\w{3}\s+\d{1,2},?\s+\d{4})\b', text))):
        return False
    phrase = proof.get('assertionQuote', '')
    if not phrase or phrase not in relation or re.search(r'\b(?:not|never|no longer)\s+(?:the\s+)?(?:same|unchanged|a?\s*straight port)\b', phrase, re.I):
        return False
    offset = relation.index(phrase)
    left = max(relation.rfind(mark, 0, offset) for mark in '.!?\n') + 1
    ends = [relation.find(mark, offset + len(phrase)) for mark in '.!?\n']
    right = min([end for end in ends if end >= 0] or [len(relation)])
    if re.search(r"\b(?:not|never|no longer|cannot|can't|without)\b", relation[left:right], re.I):
        return False
    kind = proof.get('relationshipKind')
    parent_valid=False
    if kind=='same-released-game':
        parent=proof.get('retainedCoreParent')or{}
        parent_valid=bool(not parent.get('retainedCoreParent') and parent.get('relationshipKind')!='same-released-game'
            and parent.get('originalProduct')==original and parent.get('relatedProduct')==proof.get('relationshipParent')
            and parent.get('relatedProduct',{}).get('platforms')==['PSP']
            and str(parent.get('relatedProduct',{}).get('year'))in relation
            and valid(parent,game,source,wiki,box,audit,root))
    if kind=='includes-retained-base-game':
        parent=proof.get('retainedCoreParent')or{}
        parent_valid=bool(not parent.get('retainedCoreParent') and parent.get('relationshipKind')=='same-original-game'
            and parent.get('originalProduct')==original and parent.get('relatedProduct')==proof.get('relationshipParent')
            and parent.get('relatedProduct',{}).get('platforms')==['Nintendo Switch']
            and parent.get('relatedProduct',{}).get('name')==related['name']
            and parent.get('relatedProduct',{}).get('year',9999)<=related['year']
            and valid(parent,game,source,wiki,box,audit,root))
    return bool((kind == 'original-core-reference' and original['platforms'] == ['Nintendo DS']
            and re.fullmatch(r'Of course, this was all true of the original DS release as well', phrase)
            and all(re.search(pattern, relation, re.I) for pattern in [r'\bturn-based combat\b', r'\balignment system\b', r'\bdungeon crawlers\b']))
        or (kind == 'named-same-game' and comparison_identity and original['platforms'] == ['Wii']
            and re.search(r'\bit is effectively the exact same game as ' + re.escape(original['name']) + r' on WiiWare\b', phrase)
            and all(value in relation for value in ('Stage Racer requires you to guide a Tetrimino', 'Field Climber is focused around guiding a little man')))
        or (kind == 'includes-original-package' and re.search(r'\bincludes everything in the original package\b',phrase)
            and 'Since the core experience hasn\'t changed all that much' in relation.replace('\u2019',"'")
            and all(value in relation for value in ('the main mechanics','wall, ceiling, and floor traps')))
        or (kind == 'maintained-original-core' and re.search(r'\bmaintains enough of the core gameplay of the original game\b',phrase)
            and original['name']in relation and related['name']in relation)
        or (kind == 'same-released-game' and re.search(r'\bessentially the same game released on PSP\b',phrase)
            and parent_valid and all(value in relation for value in ('real time battles','crafting')))
        or (kind=='same-original-game' and phrase=='Improved and refined, but still fundamentally the same game'
            and original['name']in relation and related['name']in relation
            and all(device in relation for device in original['platforms']+related['platforms']))
        or (kind=='includes-retained-base-game' and record['kind']=='official-product' and parent_valid
            and related['platforms']==['Nintendo Switch 2']
            and phrase=='* Nintendo Switch game: '+related['name']
            and 'Includes:\n'in relation and '\n'+phrase+'\n'in relation
            and related['name']+' – Nintendo Switch 2 Edition is playable only on Nintendo Switch 2.'in relation
            and 'you can play the Nintendo Switch version of the game, without any of the additional features exclusive to the Nintendo Switch 2 Edition.'in relation)
        or (kind=='retained-basic-system' and record['kind']=='official-product'and original['platforms']==['Game Boy']
            and related['platforms']==['NES']and phrase=='基本システムはゲームボーイ版を踏襲しながらも'
            and all(value in relation for value in ('ステージや敵の種類を増やし','ゲーム中のアクション')))
        or (kind=='similar-core-mechanics' and re.search(r'\bthe game plays very similarly to its console counterparts\b',phrase)
            and 'minigames that are nearly identical to those found in the console versions'in relation
            and all(value in relation for value in ('stamina, punching power, and speed','Championship mode')))
        or (kind == 'retained-core' and re.search(r'\b(?:core game|core gameplay)\s+(?:is|remains)\s+(?:mostly\s+)?unchanged\b', phrase, re.I))
        or (kind == 'straight-port' and re.search(re.escape(related['name']) + r'\s+is\s+(?:really\s+just\s+)?a\s+straight\s+port\s+of\s+' + re.escape(original['name']) + r'(?=[.!?;,]|$)', relation, re.I))
        or (kind == 'includes-original' and re.search(r'\b(?:features|includes|contains)\s+both\s+the\s+classic\s+original\b', phrase, re.I)
            and re.search(r'\b(?:original|classic)\b', relation, re.I))
        or (kind == 'same-core-comparison' and re.search(r'\b(?:game\s+is\s+essentially\s+the\s+same\s+as\s+the\s+\w+\s+game|same\s+core\s+gameplay\s+design)\b', phrase, re.I))
        or (kind == 'shared-core' and all(re.search(pattern, phrase, re.I) for pattern in
            [r'level design is basically the same', r'same (?:sort of )?tactics still work', r'story still follows the same path'])))


def errors(game, review, metadata_reviews, audit, root=None):
    claims = review.get('faithfulCoreReleaseReviews') or []
    compact = game.get('consoleMetadataReview') or {}
    if metadata_reviews is None and compact.get('reviewFile') in {'scripts/console-metadata-reviews.json', 'scripts/console-expansion-3-metadata-reviews.json'}:
        path = Path(root or audit.ROOT) / compact['reviewFile']
        metadata_reviews = audit.read_json(path) if path.exists() else {}
    entries = [entry for entry in (metadata_reviews or {}).get('entries', []) if entry.get('id') == game['id']]
    expected = [proof for entry in entries for proof in entry.get('evidence', []) if proof.get('kind') in {'faithful-core-release-review', 'selected-wikipedia-faithful-core-review'}]
    if not claims and not expected:
        return []
    failure = [game['id'] + ': invalid or missing metadata-only faithful-core relationship proof']
    if len(entries) != 1 or len(claims) != len(expected):
        return failure
    entry = entries[0]; original = compact.get('originalIdentity') or {}
    if (compact.get('reviewFile') not in {'scripts/console-metadata-reviews.json', 'scripts/console-expansion-3-metadata-reviews.json'}
            or compact.get('entryId') != game['id'] or entry.get('name') != original.get('name') or entry.get('year') != original.get('year')
            or compact.get('sourceDescriptionSha256') != audit.digest(game.get('description') or '')
            or entry.get('sourceDescriptionSha256') != compact.get('sourceDescriptionSha256')
            or 'platforms' not in compact.get('originalFields', {})
            or entry.get('expectedFields', {}).get('platforms') != compact['originalFields']['platforms']
            or entry.get('fields', {}).get('platforms') != game.get('platforms')):
        return failure
    source = review.get('sourceIdentity') or {}
    wiki = audit.frozen_article(source, game.get('externalIds', {}).get('wikidata'))
    if not wiki:
        return failure
    for claim in claims:
        raw = {key: value for key, value in claim.items() if key not in {'definition', 'section', 'reviewFile', 'reviewEntryId', 'reviewEntrySha256', 'sourceDescriptionSha256', 'manualReview'}}
        boxes = [box for box in audit.snapshot_game_boxes(wiki)
            if audit.digest(box.get('platforms') or box.get('platform') or '') == claim.get('platformFieldSha256')
            and audit.digest(box.get('released') or box.get('release') or '') == claim.get('releaseFieldSha256')]
        if (sum(raw == proof for proof in expected) != 1 or len(boxes) != 1
                or claim.get('manualReview') is not True or claim.get('reviewFile') != compact['reviewFile']
                or claim.get('reviewEntryId') != game['id'] or claim.get('reviewEntrySha256') != audit.record_digest(entry)
                or claim.get('sourceDescriptionSha256') != entry['sourceDescriptionSha256']
                or not valid(claim, game, source, wiki, boxes[0], audit, root)):
            return failure
    return []
