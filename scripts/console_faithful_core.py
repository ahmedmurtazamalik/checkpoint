"""Frozen evidence that a released console edition retains the original core.

These proofs are metadata only. They never admit a later edition's mechanics,
change hardware, or resolve a contradictory developer/publisher field.
"""
import datetime
import hashlib
import re
from pathlib import Path
from urllib.parse import urlsplit

KINDS = {'official-product', 'published-review', 'contemporary-review', 'published-comparison'}
OFFICIAL = {'nintendo.com', 'nintendo.co.jp', 'playstation.com', 'xbox.com', 'ea.com', 'sega.com', 'konami.com', 'capcom.com', 'atlus.com', 'hallab.co.jp'}
REVIEWS = {'gamespot.com', 'nintendoworldreport.com', 'rpgfan.com', 'nintendolife.com', 'eurogamer.net', 'ign.com', 'worthplaying.com', 'destructoid.com', 'digitallydownloaded.net'}


def own_primary_title(artifact, heading, product, kind):
    """Literal publisher wrappers around the complete related-product name."""
    host=urlsplit(artifact.get('sourceUrl','')).hostname or ''
    if artifact.get('kind')=='published-review' and (host=='digitallydownloaded.net' or host.endswith('.digitallydownloaded.net')):
        return any(heading=='Review: '+product['name']+' ('+device+') – Digitally Downloaded'
            for device in product['platforms'])
    return (artifact.get('kind')=='official-product' and kind=='includes-retained-base-game'
        and (host=='nintendo.com' or host.endswith('.nintendo.com'))
        and product['platforms']==['Nintendo Switch 2']
        and heading==product['name']+' – Nintendo Switch 2 Edition')


def edition_card_devices(text, title):
    """An exact own-product edition list, with its explicit reviewed marker."""
    result=set();labels={'PS3':'PlayStation 3','PS4':'PlayStation 4','Vita':'PS Vita'}
    if re.search(r'(?:^|\n)(?:#{1,6} )?Review Platform:\nSony PSP(?:\n|$)',text):result.add('PSP')
    for label,device in {'ファミリーコンピュータ':'NES','ゲームボーイ':'Game Boy'}.items():
        if re.fullmatch(r'対応ハード\n'+re.escape(label),text):result.add(device)
    for line in text.splitlines():
        card=re.fullmatch(re.escape(title)+r'\s*\(([^()]{1,100})\)',line)
        if not card:continue
        tokens=[re.sub(r'\s*\[reviewed\]$','',token.strip())for token in card[1].split(',')]
        if tokens and all(token in labels for token in tokens):result.update(labels[token]for token in tokens)
    return result


def primary_publication_date(artifact, quote, text, heading):
    """Parse an elapsed own release/byline date, excluding comment dates."""
    try:
        host = urlsplit(artifact['sourceUrl']).hostname or ''
        if host=='digitallydownloaded.net' or host.endswith('.digitallydownloaded.net'):
            found=re.fullmatch(r'by [^\n]{2,100}\n([A-Z][a-z]+ \d{1,2}, (?:19|20)\d{2})',quote)
            if not found or not text.startswith(quote+'\n') or heading!=artifact.get('title') or not heading.startswith('Review: '):return None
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
        if artifact.get('kind') == 'published-comparison':
            host = urlsplit(artifact['sourceUrl']).hostname or ''
            if not (host == 'nintendoworldreport.com' or host.endswith('.nintendoworldreport.com')): return None
            found = re.fullmatch(r'by [^\n]{2,100} - ([A-Z][a-z]+ \d{1,2}, (?:19|20)\d{2}), [^\n]{2,40}', quote)
            at = text.index(quote); heading_at = text.rfind(heading, 0, at)
            if not found or heading_at < 0 or at - heading_at > 300 or re.search(r'(?:^|\n)Talkback\b',text[:at]): return None
            return datetime.datetime.strptime(found[1], '%B %d, %Y').date()
        if artifact['kind'] == 'official-product':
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
        host = urlsplit(artifact['sourceUrl']).hostname or ''
        if host != 'nintendolife.com' and not host.endswith('.nintendolife.com'): return None
        found = re.fullmatch(r'[^\n]{0,100}review by [^\n]{2,100}\n(?:\*\s*)?(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) (\d{1,2})(?:st|nd|rd|th) ([A-Z][a-z]{2}) ((?:19|20)\d{2})', quote)
        if not found: return None
        at = text.index(quote); heading_at = text.rfind(heading, 0, at)
        if heading_at < 0 or at - heading_at > 1200 or 'Version Reviewed:' not in text[heading_at:at]: return None
        if re.search(r'(?:^|\n)Comments?\s+\d+', text[:at]): return None
        return datetime.datetime.strptime(' '.join(found.groups()), '%d %b %Y').date()
    except (KeyError, ValueError, TypeError):
        return None


def replay(proof, game, data, box, quality, root=None):
    if proof.get('kind') == 'selected-wikipedia-faithful-core-review':
        import console_wiki_faithful_core
        return console_wiki_faithful_core.replay(proof, game, data, box, quality)
    root = Path(root or quality.ROOT)
    if (proof.get('kind') != 'faithful-core-release-review' or proof.get('field') != 'platforms'
            or proof.get('metadataOnly') is not True or not proof.get('basis')
            or proof.get('sourceUrl') != data.get('sourceUrl')
            or proof.get('sourceRevision') != data.get('lastRevisionId')
            or proof.get('sourceSha256') != data.get('revisionWikitextSha256')
            or proof.get('platformFieldSha256') != quality.digest(box.get('platforms') or box.get('platform') or '')
            or proof.get('releaseFieldSha256') != quality.digest(box.get('released') or box.get('release') or '')
            or proof.get('platforms') != game.get('platforms')):
        return None
    original, related = proof.get('originalProduct') or {}, proof.get('relatedProduct') or {}
    hardware = set(game.get('platforms') or [])
    if (original.get('name') != game.get('name') or original.get('year') != game.get('year')
            or not original.get('platforms') or not related.get('platforms')
            or not set(original['platforms']).issubset(hardware) or not set(related['platforms']).issubset(hardware)
            or not related.get('name') or not isinstance(related.get('year'), int)
            or related['year'] < original['year'] or related['year'] > quality.PLATFORMS.CUTOFF.year
            or str(related['year']) not in (box.get('released') or box.get('release') or '')
            or related['name'] not in quality.display_prose(data.get('revisionWikitext', ''))):
        return None
    coverage = quality.load_module('faithful_core_hardware', 'console_coverage.py')
    if any(coverage.classify_platforms(product['platforms'])['status'] != 'reported-console-only' for product in (original, related)):
        return None
    artifact = proof.get('primaryEvidence') or {}
    if artifact.get('kind') not in KINDS or artifact.get('extractionVersion') not in {'visible-html-v2', 'openai-web-v1'}:
        return None
    allowed = OFFICIAL if artifact['kind'] == 'official-product' else REVIEWS
    for value in (artifact.get('sourceUrl', ''), artifact.get('finalUrl', '')):
        parts = urlsplit(value); host = parts.hostname or ''
        if (parts.scheme != 'https' or parts.username or parts.password or parts.port not in (None, 443)
                or not any(host == domain or host.endswith('.' + domain) for domain in allowed)):
            return None
    try:
        fetched = datetime.datetime.fromisoformat(artifact['fetchedAt'].replace('Z', '+00:00')).date()
        raw_path = root / artifact['rawFile']
        if (Path(artifact['rawFile']).is_absolute() or fetched > quality.PLATFORMS.CUTOFF
                or not raw_path.resolve().is_relative_to((root / '.cache/console-expansion-3/supplemental/raw').resolve())):
            return None
        raw = raw_path.read_bytes()
        if artifact['extractionVersion'] == 'openai-web-v1':
            import json
            from console_supplement_web import extract_supplemental_web
            extracted = extract_supplemental_web(raw); receipt = json.loads(raw)
            if (artifact.get('artifactKind') != 'public-web-retrieval-receipt'
                    or artifact.get('extractionToolVersion') != extracted['toolVersion']
                    or receipt.get('sourceUrl') != artifact['sourceUrl'] or extracted['finalUrl'] != artifact['finalUrl']):
                return None
        else:
            extracted = quality.extract_supplemental_html(raw)
    except (KeyError, ValueError, OSError):
        return None
    text = extracted['text']
    if (hashlib.sha256(raw).hexdigest() != artifact.get('rawSha256')
            or quality.digest(text) != artifact.get('textSha256') or extracted['title'] != artifact.get('title')
            or artifact.get('sourceId') != quality.digest(artifact['sourceUrl'])[:24]
            or len(text.split()) < 100):
        return None
    dated = proof.get('datedReleaseQuote', '')
    if not dated or dated not in text or text.count(dated) != 1:
        return None
    if artifact['kind'] == 'official-product' and str(related['year']) not in dated:
        return None
    released = primary_publication_date(artifact, dated, text, proof.get('titleQuote', ''))
    if released is None or released > quality.PLATFORMS.CUTOFF or released.year < related['year']:
        return None
    heading, quote, context = (proof.get(name, '') for name in ('titleQuote', 'hardwareQuote', 'relationshipExcerpt'))
    own_keys = {quality.supplemental_title_key(value) for value in (related['name'],related['name']+' Review','Review: '+related['name'])}
    bilingual=heading.split('／')
    bilingual_title=(len(bilingual)==2 and re.search(r'[\u3040-\u30ff\u3400-\u9fff]',bilingual[0])
        and quality.supplemental_title_key(bilingual[1])in own_keys)
    original_title_pattern=r'(?<!\w)'+r'\W+'.join(re.escape(token)for token in re.findall(r'\w+',original['name']))+r'(?!\w)'
    comparison = artifact['kind'] == 'published-comparison'
    comparison_identity = (comparison and proof.get('relationshipKind') == 'named-same-game'
        and re.search(r'(?<!\w)' + re.escape(original['name']) + r'$', heading)
        and context.startswith(related['name'] + ' came out recently for ')
        and quote == context.split('\n', 1)[0]
        and re.search(r'(?<!\w)' + re.escape(related['name']) + r' came out recently for Wii and DS,', quote)
        and set(related['platforms']) == {'Wii','Nintendo DS'})
    if (not heading or heading not in [extracted['title'], *extracted['headings']]
            or not (comparison_identity or bilingual_title or own_primary_title(artifact,heading,related,proof.get('relationshipKind')) or quality.supplemental_title_key(heading) in own_keys or any(quality.own_review_header_supports(heading, platform, related['name']) for platform in related['platforms']))
            or not quote or len(quote) > 1800 or quote not in text
            or not (comparison_identity or all(quality.hardware_quote_supports(quote, platform, coverage, related['name']) or platform in edition_card_devices(quote,related['name']) for platform in related['platforms']))
            or not context or len(context) > 3000 or text.count(context) != 1
            or not (re.search(original_title_pattern,context,re.I) or any(quality.hardware_quote_supports(context, platform, coverage, original['name']) or platform in edition_card_devices(context,related['name']) for platform in original['platforms'])
                or (proof.get('relationshipKind') == 'original-core-reference' and original['platforms'] == ['Nintendo DS']
                    and re.search(r'\boriginal DS release\b', context))
                or (proof.get('relationshipKind')=='retained-basic-system' and original['platforms']==['Game Boy']
                    and '基本システムはゲームボーイ版を踏襲しながらも'in context))
            or re.search(r'\b(?:preview|upcoming|unreleased|planned|cancelled|canceled)\b', heading, re.I)):
        return None
    if not comparison_identity and not (artifact['kind']=='official-product'and'発売日\n'in dated) and not re.search(r'\b(?:Review|Release date|Release\s+\w{3}\s+\d{1,2},?\s+\d{4})\b', text):
        return None
    assertion = proof.get('assertionQuote', '')
    if not assertion or assertion not in context or re.search(r'\b(?:not|never|no longer)\s+(?:the\s+)?(?:same|unchanged|a?\s*straight port)\b', assertion, re.I):
        return None
    offset = context.index(assertion)
    left = max(context.rfind(mark, 0, offset) for mark in '.!?\n') + 1
    ends = [context.find(mark, offset + len(assertion)) for mark in '.!?\n']
    right = min([end for end in ends if end >= 0] or [len(context)])
    sentence = context[left:right]
    if re.search(r"\b(?:not|never|no longer|cannot|can't|without)\b", sentence, re.I):
        return None
    kind = proof.get('relationshipKind')
    parent_valid=False
    if kind=='same-released-game':
        parent=proof.get('retainedCoreParent')or{}
        parent_valid=bool(not parent.get('retainedCoreParent') and parent.get('relationshipKind')!='same-released-game'
            and parent.get('originalProduct')==original and parent.get('relatedProduct')==proof.get('relationshipParent')
            and parent.get('relatedProduct',{}).get('platforms')==['PSP']
            and str(parent.get('relatedProduct',{}).get('year'))in context
            and replay(parent,game,data,box,quality,root))
    if kind=='includes-retained-base-game':
        parent=proof.get('retainedCoreParent')or{}
        parent_valid=bool(not parent.get('retainedCoreParent') and parent.get('relationshipKind')=='same-original-game'
            and parent.get('originalProduct')==original and parent.get('relatedProduct')==proof.get('relationshipParent')
            and parent.get('relatedProduct',{}).get('platforms')==['Nintendo Switch']
            and parent.get('relatedProduct',{}).get('name')==related['name']
            and parent.get('relatedProduct',{}).get('year',9999)<=related['year']
            and replay(parent,game,data,box,quality,root))
    valid = ((kind == 'original-core-reference' and original['platforms'] == ['Nintendo DS']
            and re.fullmatch(r'Of course, this was all true of the original DS release as well', assertion)
            and all(re.search(pattern, context, re.I) for pattern in [r'\bturn-based combat\b', r'\balignment system\b', r'\bdungeon crawlers\b']))
        or (kind == 'named-same-game' and comparison_identity and original['platforms'] == ['Wii']
            and re.search(r'\bit is effectively the exact same game as ' + re.escape(original['name']) + r' on WiiWare\b', assertion)
            and all(value in context for value in ('Stage Racer requires you to guide a Tetrimino', 'Field Climber is focused around guiding a little man')))
        or (kind == 'includes-original-package' and re.search(r'\bincludes everything in the original package\b',assertion)
            and 'Since the core experience hasn\'t changed all that much' in context.replace('\u2019',"'")
            and all(value in context for value in ('the main mechanics','wall, ceiling, and floor traps')))
        or (kind == 'maintained-original-core' and re.search(r'\bmaintains enough of the core gameplay of the original game\b',assertion)
            and original['name']in context and related['name']in context)
        or (kind == 'same-released-game' and re.search(r'\bessentially the same game released on PSP\b',assertion)
            and parent_valid and all(value in context for value in ('real time battles','crafting')))
        or (kind=='same-original-game' and assertion=='Improved and refined, but still fundamentally the same game'
            and original['name']in context and related['name']in context
            and all(device in context for device in original['platforms']+related['platforms']))
        or (kind=='includes-retained-base-game' and artifact['kind']=='official-product' and parent_valid
            and related['platforms']==['Nintendo Switch 2']
            and assertion=='* Nintendo Switch game: '+related['name']
            and 'Includes:\n'in context and '\n'+assertion+'\n'in context
            and related['name']+' – Nintendo Switch 2 Edition is playable only on Nintendo Switch 2.'in context
            and 'you can play the Nintendo Switch version of the game, without any of the additional features exclusive to the Nintendo Switch 2 Edition.'in context)
        or (kind=='retained-basic-system' and artifact['kind']=='official-product'and original['platforms']==['Game Boy']
            and related['platforms']==['NES']and assertion=='基本システムはゲームボーイ版を踏襲しながらも'
            and all(value in context for value in ('ステージや敵の種類を増やし','ゲーム中のアクション')))
        or (kind=='similar-core-mechanics' and re.search(r'\bthe game plays very similarly to its console counterparts\b',assertion)
            and 'minigames that are nearly identical to those found in the console versions'in context
            and all(value in context for value in ('stamina, punching power, and speed','Championship mode')))
        or (kind == 'retained-core' and re.search(r'\b(?:core game|core gameplay)\s+(?:is|remains)\s+(?:mostly\s+)?unchanged\b', assertion, re.I))
        or (kind == 'straight-port' and re.search(re.escape(related['name']) + r'\s+is\s+(?:really\s+just\s+)?a\s+straight\s+port\s+of\s+' + re.escape(original['name']) + r'(?=[.!?;,]|$)', context, re.I))
        or (kind == 'includes-original' and re.search(r'\b(?:features|includes|contains)\s+both\s+the\s+classic\s+original\b', assertion, re.I)
            and re.search(r'\b(?:original|classic)\b', context, re.I))
        or (kind == 'same-core-comparison' and re.search(r'\b(?:game\s+is\s+essentially\s+the\s+same\s+as\s+the\s+\w+\s+game|same\s+core\s+gameplay\s+design)\b', assertion, re.I))
        or (kind == 'shared-core' and all(re.search(pattern, assertion, re.I) for pattern in
            [r'level design is basically the same', r'same (?:sort of )?tactics still work', r'story still follows the same path'])))
    if not valid:
        return None
    return {**proof, 'definition': 'Exact frozen released-edition relationship only. Preserve original-core scope; exclude edition additions and all alternative-edition mechanics.'}


def reviewed(game, data, box, quality, metadata_reviews=None):
    maintained = quality.applied_field_review(game, 'platforms', metadata_reviews)
    if not maintained:
        return []
    return [value for proof in maintained['evidence'] if (value := replay(proof, game, data, box, quality))]


def source(proof):
    if proof.get('kind') == 'selected-wikipedia-faithful-core-review':
        import console_wiki_faithful_core
        return console_wiki_faithful_core.source(proof)
    artifact = proof['primaryEvidence']
    return {'url': artifact['sourceUrl'], 'field': 'faithful-core-release-relationship',
        'kind': 'faithful-core-release-metadata', 'metadataOnly': True,
        'text': proof['titleQuote'] + '\n' + proof['hardwareQuote'] + '\n' + proof['relationshipExcerpt']
            + '\nMetadata-only scope: retain the original playable core; do not use later edition additions as original-game mechanics.',
        'rawSha256': artifact['rawSha256'], 'extractedFullTextSha256': artifact['textSha256'],
        'reviewEntrySha256': proof['reviewEntrySha256'], 'evidenceReviewFile': proof['reviewFile']}
