#!/usr/bin/env python3
"""Independent publication checks for the third console cohort.

Passing proves the declared evidence/preservation contract, not exhaustive
exclusivity. Source-reported hardware lists can omit historical releases.
"""
from __future__ import annotations

import argparse
import calendar
import copy
import datetime
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit
from urllib.parse import unquote

from console_coverage import classify_game, classify_platforms, coverage_summary, metadata_ready

ROOT = Path(__file__).resolve().parents[1]
PROTECTED = {"description", "descriptionSource", "discoveryDescription", "positive", "negative", "reviewCount", "rating"}
HASH = re.compile(r"[a-f0-9]{64}\Z")
AS_OF = datetime.date(2026, 11, 23)
HARDWARE_YEARS = {"PlayStation 2": 2000, "PlayStation 3": 2006, "PlayStation 4": 2013, "PlayStation 5": 2020,
                  "Xbox 360": 2005, "Xbox One": 2013, "Xbox Series X|S": 2020,
                  "Wii": 2006, "Wii U": 2012, "Nintendo Switch": 2017, "Nintendo Switch 2": 2025,
                  "Nintendo DS": 2004, "Nintendo DSi": 2008, "Nintendo 3DS": 2011, "New Nintendo 3DS": 2014,
                  "PSP": 2004, "PS Vita": 2011, "Nvidia Shield TV": 2015,
                  "SNES": 1990, "PlayStation": 1994, "PlayStation Classic": 2018,
                  "PC-FX": 1994, "PV-1000": 1983, "TurboDuo": 1992, "Philips Videopac+ G7400": 1983,
                  "Magnavox Odyssey 2": 1978, "PC Engine Super CD-ROM²": 1991, "Nuon": 2000, "Nex Playground": 2023,
                  "Vectrex": 1982}
# Nintendo's published launch and subsequent IR release table both identify
# 2008-11-01; a later model cannot inherit an earlier DS cartridge date.
HARDWARE_EARLIEST_DATES = {"Nintendo DSi": datetime.date(2008, 11, 1)}
GENRE_IMPORTER = None
BROAD_GENRES = {'Action','Adventure','RPG','Strategy','Simulation','Casual','Fighting','Racing','Driving',
                'Sports','Puzzle','Platformer','Shooter','Music','Party Game','Horror'}


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def record_digest(value):
    return digest(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def read_json(path):
    with (gzip.open(path, "rt") if str(path).endswith(".gz") else Path(path).open()) as handle:
        return json.load(handle)


def read_jsonl(paths):
    records = []
    for path in paths:
        with (gzip.open(path, "rt") if str(path).endswith(".gz") else Path(path).open()) as handle:
            records.extend(json.loads(line) for line in handle if line.strip())
    return records


def public_url(value):
    try:
        url = urlsplit(value or "")
        return url.scheme == "https" and bool(url.hostname) and not url.username and not url.password
    except (TypeError, ValueError):
        return False


def title_key(value):
    # Preserve non-Latin identities. Empty ASCII normalization is not identity.
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


def genre_mappings(values):
    """Taxonomy equivalences can establish broad parents, never extra mechanics."""
    global GENRE_IMPORTER
    if GENRE_IMPORTER is None:
        spec = importlib.util.spec_from_file_location('console3audit_genres', ROOT / 'scripts/expand-console-catalog.py')
        GENRE_IMPORTER = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(GENRE_IMPORTER)
    mapped, primary = set(), set(values)
    for value in values:
        literals, tags = GENRE_IMPORTER.source_genres(value)
        mapped.update(tags)
        for literal in literals:
            _, literal_tags = GENRE_IMPORTER.source_genres(literal)
            primary.update(literal_tags[:1])
    return (mapped | set(values)) & BROAD_GENRES, primary


def valid_proof(item):
    acquired = (isinstance(item, dict) and str(item.get('sourceKind','')).startswith('supplemental-')
                and bool(item.get('sourceAcquisitionId')) and item.get('supplementalSourceId') == item.get('sourceAcquisitionId'))
    return (isinstance(item, dict) and public_url(item.get("sourceUrl")) and bool(item.get("basis"))
            and bool(item.get("section")) and bool(HASH.fullmatch(item.get("sourceSha256", "")))
            and (bool(item.get("sourceRevision")) or acquired)
            and bool(item.get("sourceLicense")))


def supplemental_hardware_statement(quote, platform, title, source_url=None, *, visually_reviewed_manual=False):
    """Own-product device evidence, with bounded display conventions."""
    from console_coverage import _CONSOLE_ALIASES
    if re.search(r'\b(?:not|unreleased|cancelled|canceled|planned|upcoming)\b|非対応|未発売|発売予定|中止',quote,re.I):
        return False
    clean = re.sub(r'[®™]|\((?:R|TM)\)', '', quote, flags=re.I)
    if (platform == 'Nintendo 3DS' and re.fullmatch(r'Testé par\s*\n[^\n]{1,60}\s+sur\s*\n3DS', clean)
            or platform == 'Game Boy Advance' and re.search(r'\bturn off the GBA and start all over again\b', clean)
            or platform == 'PSP' and re.search(r'\bleave in your PSP and play at any time\b', clean)
            or platform == 'Wii U' and re.fullmatch(r'The Wii U GamePad and Wii U Pro Controller have\s+the same button functionality[.]?', clean)):
        if not re.search(r"\b(?:not|never|cannot|can't|unreleased|planned|upcoming)\b", clean, re.I):
            return True
    if platform == 'GameCube' and re.fullmatch(r'\s*プラットフォーム\s*\n\s*ゲームキューブ\s*', clean):
        return True
    original_spanish = re.fullmatch(r'Lanzado originalmente para ([^.\n]+)\. Este producto es compatible con sistemas ([^.\n]+)\.', clean)
    if original_spanish:
        original = classify_platforms([original_spanish[1].strip()])
        device_tokens = [value.strip() for value in original_spanish[2].split('/')]
        devices = classify_platforms(['Sega Genesis' if value == 'Genesis' else value for value in device_tokens])
        if (original['status'] == devices['status'] == 'reported-console-only'
                and set(original['consolePlatforms']) == set(devices['consolePlatforms']) == {platform}):
            return True
    if title and not re.search(r'\b(?:pas|jamais|annul[ée]|pr[ée]vu|prochainement)\b',clean,re.I):
        for alias in [platform,*_CONSOLE_ALIASES.get(platform,[])]:
            token=r'\s*'.join(re.escape(part) for part in alias.split())
            statement=re.search(r'\bdans la ludoth[èe]que\s+'+token+r'\s+avec\s+([^,.!?\n]+)(?=[,.!?])',clean,re.I)
            if statement and supplement_title_key(statement[1]) == supplement_title_key(title):
                return True
    if (visually_reviewed_manual and platform == 'Sega Genesis'
            and re.search(r'(?<!\w)Set up your Genesis System as described in its\s+instruction manual\.', clean)):
        return True
    if platform == 'Game Boy Advance' and re.search(r'\b(?:for|on)\s+the\s+GBA\b',clean):
        return True
    shorthand = {'DS':'Nintendo DS','NDS':'Nintendo DS','3DS':'Nintendo 3DS','GC':'GameCube',
        'GBA':'Game Boy Advance','GBC':'Game Boy Color','GB':'Game Boy','N64':'Nintendo 64',
        'PS':'PlayStation','PS2':'PlayStation 2','PS3':'PlayStation 3','PS4':'PlayStation 4',
        'PS5':'PlayStation 5','X360':'Xbox 360','XONE':'Xbox One','NS':'Nintendo Switch','XBSX':'Xbox Series X|S',
        'DC':'Dreamcast','SAT':'Sega Saturn','VITA':'PS Vita','SUPER NES':'SNES','SNES':'SNES','GENESIS':'Sega Genesis'}
    if re.search(r'\b(?:Getestet|Erhältlich)\s+für\s*:', clean, re.I):
        parts = [re.fullmatch(r'(Getestet|Erhältlich)\s+für\s*:\s*([^\n]{1,160})', line.strip(), re.I)
                 for line in clean.splitlines() if line.strip()]
        if (not 1 <= len(parts) <= 2 or not all(parts)
                or len(parts) == 2 and [part[1].casefold() for part in parts] != ['getestet', 'erhältlich']):
            return False
        devices = set()
        for part in parts:
            for token in part[2].split(','):
                token = token.strip()
                if token.upper() == 'MD':
                    devices.add('Sega Genesis')
                elif token.upper() in shorthand:
                    devices.add(shorthand[token.upper()])
                else:
                    classification = classify_platforms([token])
                    if classification['status'] != 'reported-console-only':
                        return False
                    devices.update(classification['consolePlatforms'])
        return platform in devices
    spanish_card = re.fullmatch(r'\s*(?:(?:[*-]\s*)?Plataformas?\s*:?[ \t]*(?:\n[ \t]*)?|(?:Getestet|Erhältlich)\s+für\s*:\s*)([^\n]{1,160})\s*',clean,re.I)
    if spanish_card:
        consoles = set()
        for token in spanish_card[1].split(','):
            token = token.strip()
            if token.upper() in shorthand:
                consoles.add(shorthand[token.upper()])
            else:
                classification = classify_platforms([token])
                if classification['status'] != 'reported-console-only':
                    break
                consoles.update(classification['consolePlatforms'])
        else:
            if platform in consoles:
                return True
    host = (urlsplit(source_url or '').hostname or '').casefold()
    if (host == 'bandainamcoent.eu' or host.endswith('.bandainamcoent.eu')) and platform == 'PlayStation 3':
        parts = [line.strip() for line in clean.splitlines() if line.strip()]
        if (len(parts) == 2 and parts[1].endswith(' PS3')
                and supplement_title_key(parts[1][:-4]) == supplement_title_key(title)):
            try:
                return datetime.datetime.strptime(parts[0], '%d/%m/%Y').date() <= AS_OF
            except ValueError:
                return False
    card_label = {'PlayStation 4':'PS4','PlayStation 5':'PS5'}.get(platform)
    store_lines = [line.strip() for line in clean.splitlines() if line.strip()]
    if (host == 'playstation.com' or host.endswith('.playstation.com')) and card_label:
        for i,line in enumerate(store_lines[:-2]):
            if (supplement_title_key(line) == supplement_title_key(title) and 1 <= len(store_lines[i+1]) <= 80
                    and store_lines[i+2].upper() == card_label):
                return True
    labels = {token for token,console in shorthand.items() if console == platform}
    if classify_platforms([platform])['status'] == 'reported-console-only':
        labels.update(value.upper() for value in [platform,*_CONSOLE_ALIASES.get(platform,[])])
    if platform == 'Nintendo Switch':
        labels.update({'SWITCH', 'SWITCH ESHOP'})
    lines = [line.strip() for line in clean.splitlines() if line.strip()]
    if (len(lines) == 2 and supplement_title_key(title) and supplement_title_key(lines[0]) == supplement_title_key(title)
            and lines[1].upper() in labels):
        return True
    if len(lines) == 1:
        port_sentence = re.fullmatch(r'[^.!?\n]{1,80} has repurposed the (.+) code from the (.+) to the (.+)\.', lines[0])
        if (port_sentence and supplement_title_key(port_sentence[1]) == supplement_title_key(title) and supplement_title_key(title)
                and port_sentence[3].upper() in labels
                and classify_platforms([port_sentence[2]])['status'] == 'reported-console-only'):
            return True
        named_entry = re.fullmatch(r'(.+?) is (the latest|a|an) (.+?) entry[.]?', lines[0], re.I)
        if (named_entry and named_entry[3].upper() in labels and supplement_title_key(title)
                and supplement_title_key(named_entry[1].replace('&', ' and ')) == supplement_title_key(title.replace('&', ' and '))):
            return True
        dated_heading = re.fullmatch(r'(?:#{1,6}\s+)?(.+?)\s+[-–—]\s+([^()]+)\s+\(((?:19|20)\d{2})\)', lines[0])
        if dated_heading:
            named = re.sub(r'\s+\([\u3040-\u30ff\u3400-\u9fff\u3000 ・、。]+\)$', '', dated_heading[1])
            literal_japanese = re.search(r'\(([\u3040-\u30ff\u3400-\u9fff\u3000 ・、。]+)\)$', dated_heading[1])
            titles = [named] + ([literal_japanese[1]] if literal_japanese else [])
            if (supplement_title_key(title) in {supplement_title_key(value) for value in titles} and supplement_title_key(title)
                    and dated_heading[2].strip().upper() in labels and int(dated_heading[3]) <= AS_OF.year):
                return True
        parenthetical = re.fullmatch(r'(.+?)\s*\(([^()]+)\)', lines[0])
        if (parenthetical and supplement_title_key(title) and supplement_title_key(parenthetical[1]) == supplement_title_key(title)
                and parenthetical[2].upper() in labels):
            return True
    if (4 <= len(lines) <= 40 and lines[0].upper() in labels and lines[1] == 'Game Profile'
            and lines.count('Worldwide Releases') == 1):
        release_index = lines.index('Worldwide Releases')
        if (release_index + 4 == len(lines) and lines[release_index+2] == 'Release'
                and supplement_title_key(lines[release_index+1]) == supplement_title_key(title)
                and supplement_title_key(title)):
            try:
                card_date = datetime.datetime.strptime(lines[release_index+3], '%b %d, %Y').date()
            except ValueError:
                pass
            else:
                if card_date <= AS_OF:
                    return True
    for index,line in enumerate(lines):
        device_pattern = '|'.join(re.escape(label) for label in sorted(labels,key=len,reverse=True))
        imported = re.fullmatch(r'\(([^()]+)\)\s+(.+?)\s+import review', line, re.I)
        if (imported and imported[1].upper() in labels and supplement_title_key(title)
                and supplement_title_key(imported[2]) == supplement_title_key(title)):
            return True
        suffix = re.fullmatch(r'(.+?)\s+(?:\((' + device_pattern + r')\)\s+Review|(' + device_pattern
                              + r')\s+Review|Review\s*\((' + device_pattern + r')\))', line, re.I) if labels else None
        if (suffix and supplement_title_key(suffix[1]) == supplement_title_key(title)
                and supplement_title_key(title)
                and next(value for value in suffix.groups()[1:] if value is not None).upper() in labels):
            return True
        header = re.fullmatch(r'(' + '|'.join(re.escape(label) for label in sorted(labels,key=len,reverse=True)) + r')\s+Review\s*[-–—:]\s*(.+)',line,re.I) if labels else None
        if header and header[1].upper() in labels and supplement_title_key(header[2]) == supplement_title_key(title) and supplement_title_key(title):
            return True
        if (line.casefold() == 'review' and index + 2 < len(lines) and lines[index+1].upper() in labels
                and supplement_title_key(lines[index+2]) == supplement_title_key(title) and supplement_title_key(title)):
            return True
        if (supplement_title_key(line) == supplement_title_key(title) and index+2 < len(lines)
                and lines[index+1].upper() in labels and re.fullmatch(r'Review(?:\s+by\b.*)?',lines[index+2],re.I)):
            return True
    if platform == 'Sega Genesis' and re.search(r'\b(?:for|on)\s+(?:the\s+)?Genesis\b',clean,re.I):
        return True
    for metadata in re.finditer(r'\b(?:platforms?|formats?|reviewed\s+on|test[ée]\s+(?:pour|sur)|consola|console)\s*:?\s*([^\n]{1,160})',clean,re.I):
        tokens = [token.strip() for token in metadata[1].split(',')]
        consoles = set()
        for token in tokens:
            if token.upper() in shorthand:
                consoles.add(shorthand[token.upper()])
            else:
                classification = classify_platforms([token])
                if classification['status'] != 'reported-console-only':
                    break
                consoles.update(classification['consolePlatforms'])
        else:
            if tokens and platform in consoles:
                return True
    positive = visually_reviewed_manual or bool(re.search(r'\b(?:platforms?|systems?|formats?|versions?|releases?|exclusive|reviewed\s+on|test[ée]\s+(?:pour|sur)|consola|console|for|on)\b',clean,re.I))
    for alias in [platform,*_CONSOLE_ALIASES.get(platform,[])]:
        pattern = r'\s*'.join(re.escape(part) for part in alias.split())
        if (positive and re.search(r'(?<!\w)' + pattern + r'(?!\w)',clean,re.I)) or re.search(
                pattern+r'(?:（以下[，,][^）]{1,20}）)?用[\u3040-\u30ff\u3400-\u9fff]{0,12}ゲーム',clean,re.I):
            return True
    return False


def substantial_supplement_text(text):
    return len(text.split()) >= 100 or (len(text) >= 1000 and len(re.findall(r'[\u3040-\u30ff\u3400-\u9fff]',text)) >= 500)


def audit_manual_ocr_pages(entry, extracted):
    """Independently bind viewed original manual pages to OCR and identity."""
    identity = entry.get('identity') or {}
    visual = identity.get('ocrVisualReview') or {}
    if (entry.get('kind') != 'official-manual' or entry.get('origin') != 'manual-source-review'
            or entry.get('artifactKind') != 'original-pdf-ocr'
            or entry.get('ocr') != extracted.get('ocr')
            or entry.get('rawSha256') != extracted['ocr']['rawSha256']
            or entry.get('extractionToolVersion') != extracted.get('toolVersion')
            or visual.get('method') != 'rendered-original-pdf-page-inspection'
            or visual.get('reviewedBy') != 'Codex'
            or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',visual.get('reviewedAt',''))
            or datetime.date.fromisoformat(visual['reviewedAt']) > AS_OF):
        raise ValueError('OCR original-PDF/tool/options/visual-review binding differs')
    actual_pages = extracted['ocr']['pages']
    viewed = visual.get('pages')
    if not isinstance(viewed,list) or [p.get('pageNumber') for p in viewed] != [p['pageNumber'] for p in actual_pages]:
        raise ValueError('OCR selected page lacks explicit visual inspection')
    required = {'title','hardware','objective','mechanics'}
    found = set()
    for proof,page in zip(viewed,actual_pages):
        roles,quotes = proof.get('roles'),proof.get('quotes')
        if (any(proof.get(k) != page[k] for k in ('pageNumber','imageSha256','textSha256'))
                or not isinstance(roles,list) or not roles or len(set(roles)) != len(roles)
                or not set(roles).issubset(required) or not isinstance(quotes,dict) or set(quotes) != set(roles)):
            raise ValueError('OCR visual page hash/role rule differs')
        page_text = extracted['pages'][page['pageNumber']-1]
        for role in roles:
            quote = quotes[role]
            if (not isinstance(quote,str) or not quote or quote not in page_text
                    or (role in {'objective','mechanics'} and len(quote.split()) < 8)
                    or (role == 'title' and (quote != identity.get('titleQuote')
                        or page['pageNumber'] != identity.get('titlePageNumber')
                        or page['textSha256'] != identity.get('titlePageTextSha256')))
                    or (role == 'hardware' and quote != identity.get('platformQuote'))):
                raise ValueError('OCR visually inspected title/hardware/narrative quote differs')
            found.add(role)
    if found != required:
        raise ValueError('OCR requires viewed title, hardware, objective and mechanics pages')


def supplement_title_key(text):
    return title_key(re.sub(r'[®™]|\((?:R|TM)\)','',text,flags=re.I))


def supplemental_presentation_title_key(value):
    value = re.sub(r'[®™]|\((?:R|TM)\)', '', value, flags=re.I)
    for before, after in [('Æ','AE'),('æ','ae'),('Œ','OE'),('œ','oe')]:
        value = value.replace(before, after)
    return title_key(''.join(c for c in unicodedata.normalize('NFKD', value) if not unicodedata.combining(c)))


def supplemental_regional_alias(identity, game, origin, root):
    """Replay an explicit regional-name relationship in the own pinned article."""
    alias = identity.get('reviewedTitleAlias')
    if not isinstance(alias,dict) or origin != 'manual-source-review':
        return False
    value, excerpt = alias.get('value',''), alias.get('excerpt','')
    literal_japanese = alias.get('method') == 'literal-own-opening-nihongo-v1'
    literal_page = alias.get('method') == 'literal-own-page-title-canonical-product-v1'
    if not value or (not literal_japanese and value not in identity.get('titleQuote','')) or (not literal_page and not excerpt):
        return False
    qid = game.get('externalIds',{}).get('wikidata')
    for directory in ('.cache/console-expansion/wikipedia','.cache/release-platforms/wikipedia'):
        path = root / directory / (str(qid)+'.json')
        if not path.exists():
            continue
        wiki = read_json(path)
        if (wiki.get('sourceUrl') != alias.get('sourceUrl') or wiki.get('lastRevisionId') != alias.get('revisionId')
                or wiki.get('revisionWikitextSha256') != alias.get('sourceSha256')
                or digest(wiki.get('revisionWikitext','')) != alias.get('sourceSha256')):
            continue
        if literal_japanese:
            import mwparserfromhell
            lead = re.split(r'(?m)^==', wiki['revisionWikitext'], maxsplit=1)[0]
            nodes = list(mwparserfromhell.parse(lead).nodes)
            skipped = {'use mdy dates', 'use dmy dates', 'short description', 'italic title', 'notability',
                       'infobox video game', 'infobox videogame', 'infobox vg'}
            chosen = None
            for index, node in enumerate(nodes):
                if isinstance(node, mwparserfromhell.nodes.Comment) or not str(node).strip():
                    continue
                if not isinstance(node, mwparserfromhell.nodes.Template):
                    return False
                name = re.sub(r'[ _]+', ' ', str(node.name).strip()).casefold()
                if name in skipped:
                    continue
                if (name not in {'nihongo', 'nihongo foot'} or not node.has(1) or not node.has(2)
                        or not re.match(r'^\s*(?:is|was)\s+', ''.join(str(part) for part in nodes[index+1:]))):
                    return False
                chosen = node
                break
            if chosen is None:
                return False
            english = str(chosen.get(1).value)
            japanese = str(chosen.get(2).value).strip()
            canonical = str(mwparserfromhell.parse(english).strip_code()).strip(" '")
            required = {'method': 'literal-own-opening-nihongo-v1', 'role': 'Japanese title',
                'value': japanese, 'excerpt': str(chosen), 'templateName': str(chosen.name).strip(),
                'canonicalParameter': 1, 'canonicalTitleWikitext': english, 'aliasParameter': 2,
                'sourceUrl': wiki['sourceUrl'], 'revisionId': wiki['lastRevisionId'],
                'sourceSha256': wiki['revisionWikitextSha256'], 'openingWikitextSha256': digest(lead)}
            return bool(alias == required and not re.search(r'\{\{|<|\n', english)
                and supplement_title_key(canonical) == supplement_title_key(game['name'])
                and supplement_title_key(game['name']) and re.search(r'[\u3040-\u30ff\u3400-\u9fff]', japanese)
                and not re.search(r'\{\{|\[\[|<|\n', japanese)
                and supplement_title_key(japanese) == supplement_title_key(identity.get('titleQuote', '')))
        if literal_page:
            from console_metadata_quality import source_passages, title_text
            boxes=snapshot_game_boxes(wiki)
            if len(boxes)!=1:
                return False
            raw_title=boxes[0].get('title') or boxes[0].get('name') or ''
            raw_year=boxes[0].get('released') or boxes[0].get('release') or ''
            page=re.sub(r'\s*\((?:(?:19|20)\d{2} )?video game\)\s*$','',wiki.get('title',''))
            opening=source_passages(wiki)[0]['text'].split('\n\n',1)[0]
            required={'method':'literal-own-page-title-canonical-product-v1','role':'Own article page title',
                'value':page,'pageTitle':wiki['title'],'canonicalInfoboxTitleWikitext':raw_title,
                'releaseYearWikitext':raw_year,'openingTextSha256':digest(opening),'sourceUrl':wiki['sourceUrl'],
                'revisionId':wiki['lastRevisionId'],'sourceSha256':wiki['revisionWikitextSha256']}
            return bool(alias==required and supplement_title_key(page)
                and supplement_title_key(page)!=supplement_title_key(game['name'])
                and supplement_title_key(title_text(raw_title))==supplement_title_key(game['name'])
                and re.fullmatch(r'(?:19|20)\d{2}',raw_year) and int(raw_year)==game.get('year')
                and re.match(r'\s*'+re.escape(game['name'])+r'\s+(?:is|was)\s+(?:an?\s+)?',opening,re.I)
                and not re.search(r'\b(?:DLC|expansions?|remakes?|remasters?|enhanced|editions?|versions?|ports?|compilations?|collections?)\b',opening,re.I)
                and supplement_title_key(page)==supplement_title_key(identity.get('titleQuote','')))
        from console_metadata_quality import source_passages
        intro = source_passages(wiki)[0]['text']
        if digest(intro) != alias.get('introductionSha256') or excerpt not in intro:
            return False
        canonical, observed, passage = map(supplement_title_key,(game['name'],value,excerpt))
        relation = bool(canonical and observed and canonical in passage and observed in passage and re.search(
            r'\b(?:known|released|titled|named|called|marketed)\b[^.!?\n]{0,100}\b(?:as|in)\b|\bretitled\s+(?:simply\s+)?',excerpt,re.I))
        if relation:
            return True
        # A single exact box can explicitly list regional presentation titles.
        # Never combine components from different original/remake boxes.
        import mwparserfromhell
        for template in mwparserfromhell.parse(wiki['revisionWikitext']).filter_templates():
            if re.sub(r'[ _]+',' ',str(template.name).strip()).casefold() not in {'infobox video game','infobox videogame','infobox vg'}:
                continue
            raw_title = next((str(parameter.value) for parameter in template.params if str(parameter.name).strip().casefold() in {'title','name'}),'')
            parts = {supplement_title_key(re.sub(r'\s*\((?:NA|PAL|JP|US|USA|UK|EU|JPN)\)\s*$','',
                str(mwparserfromhell.parse(part).strip_code()),flags=re.I)) for part in re.split(r'<br\s*/?>',raw_title,flags=re.I)}
            if len(parts)>1 and {canonical,observed}.issubset(parts):
                return True
        return False
    return False


def audit_indexed_public_document(raw):
    """Replay one indexed document without the producer's receipt parser."""
    receipt = json.loads(raw)
    url = receipt.get('sourceUrl', '')
    parsed = urlsplit(url)
    request = receipt.get('request', {})
    queries = request.get('search_query')
    if (receipt.get('provider') != 'openai-web' or not public_url(url)
            or parsed.scheme != 'https' or parsed.username or parsed.password
            or set(request) != {'search_query'} or not isinstance(queries, list) or len(queries) != 1
            or not isinstance(queries[0], dict) or set(queries[0]) != {'q', 'domains'}
            or queries[0]['q'] != url
            or queries[0]['domains'] not in [[parsed.hostname], [parsed.hostname.removeprefix('www.')]]
            or not isinstance(receipt.get('responseText'), str)):
        raise ValueError('Indexed public-document request binding differs')
    lines = receipt['responseText'].splitlines()
    results = []
    for index, line in enumerate(lines[:-1]):
        header = re.fullmatch(r'(.+) \((https?://[^\s]+)\)\s*', line)
        if header and re.match(r'(?:cite[^\n]*search\d+|【turn\d+search\d+】)', lines[index + 1]):
            results.append((index, header[1], header[2]))
    selected = [i for i, result in enumerate(results) if result[2] == url]
    if len(selected) != 1:
        raise ValueError('Indexed receipt exact document is absent or ambiguous')
    position = selected[0]
    start, title, _ = results[position]
    stop = results[position + 1][0] if position + 1 < len(results) else len(lines)
    body = lines[start + 1:stop]
    heading = next((i for i, line in enumerate(body) if re.match(r'^#{1,6}\s+\S', line)), None)
    if heading is None:
        raise ValueError('Indexed search snippet has no headed source narrative')
    narrative = [' '.join(line.split()) for line in body[heading:]
                 if line.strip() and not re.fullmatch(r'-{12,}', line.strip())]
    text = '\n'.join(narrative)
    if len(text.split()) < 100:
        raise ValueError('Indexed own source has insufficient narrative')
    headings = [re.sub(r'^#{1,6}\s+', '', line) for line in narrative if re.match(r'^#{1,6}\s+', line)]
    return {'title': title, 'text': text, 'headings': headings, 'finalUrl': url, 'toolVersion': 'openai-search-v1'}


def supplemental_source_errors(game, review, manifest=None, cached=None, root=ROOT, *, include_metadata_only=False):
    """Resolve only approved exact-game supplements, replaying acquired bytes.

    External pages cannot become gameplay sources merely by appearing under
    additionalSourceIdentities. A reviewed ledger entry and its exact frozen
    acquisition must establish every source in the supplemental allowlist.
    """
    prefix, errors, resolved = game['id'] + ': ', [], {}
    allowed = review.get('eligibleSupplementalSources') or []
    if not allowed:
        return [], {}
    if manifest is None:
        path = root / 'scripts/console-supplemental-sources.json'
        manifest = read_json(path) if path.exists() else {}
    if cached is None:
        path = root / '.cache/console-expansion-3/supplemental-sources.json'
        cached = read_json(path) if path.exists() else {}
    if manifest.get('version') != 1 or cached.get('version') != 1:
        return [prefix + 'supplemental sources lack approved manifest/frozen acquisition'], {}
    for claim in allowed:
        source_id = claim.get('sourceId')
        published = [entry for entry in manifest.get('entries',[]) if entry.get('sourceId') == source_id]
        acquisitions = [entry for entry in cached.get('entries',[]) if entry.get('sourceId') == source_id]
        if not source_id or source_id in resolved or len(published) != 1 or len(acquisitions) != 1:
            errors.append(prefix + 'supplemental source has missing/duplicate approved identity')
            continue
        entry, acquisition = published[0], acquisitions[0]
        projection = {key:value for key,value in acquisition.items() if key != 'text'}
        source = review.get('sourceIdentity') or {}
        identity, citation = entry.get('identity') or {}, entry.get('citation') or {}
        origin = entry.get('origin','cited-source')
        signature = record_digest(entry)
        cited_url = urlsplit(citation.get('citedUrl',''))
        acquisition_url = urlsplit(entry.get('sourceUrl',''))
        same_citation = (citation.get('citedUrl') == entry.get('sourceUrl') or
            (cited_url.scheme == 'http' and acquisition_url.scheme == 'https'
             and cited_url._replace(scheme='https') == acquisition_url))
        if (entry != projection or claim.get('manifestEntrySha256') != signature
                or claim.get('reviewFile') != 'scripts/console-supplemental-sources.json'
                or entry.get('id') != game['id'] or entry.get('name') != game.get('name') or entry.get('year') != game.get('year')
                or entry.get('sourceDescriptionSha256') != digest(game.get('description') or '')
                or entry.get('extractionVersion') not in {'visible-html-v2','pdftotext-v1','pdf-ocr-v1','openai-web-v1','openai-search-v1'}
                or entry.get('kind') not in {'official-product','official-manual','published-review','contemporary-review'}
                or entry.get('scope') not in ({'gameplay-and-objective','objective-only','metadata-only'} if include_metadata_only else {'gameplay-and-objective','objective-only'})
                or claim.get('objectiveOnly') is not (entry.get('scope') == 'objective-only')
                or (entry.get('scope') == 'metadata-only' and claim.get('metadataOnly') is not True)
                or (entry.get('scope') == 'metadata-only' and claim.get('productScope') != identity.get('productScope'))
                or identity.get('status') != 'exact-product' or not supplemental_exact_box_title(identity,game,source)
                or not identity.get('basis') or not identity.get('titleQuote') or not identity.get('platformQuote')
                or not entry.get('title') or not re.match(r'\d{4}-\d{2}-\d{2}T',entry.get('fetchedAt',''))
                or not public_url(entry.get('sourceUrl')) or not public_url(entry.get('finalUrl'))
                or 'cc by-sa' in str(entry.get('sourceLicense','')).casefold()
                or 'creativecommons.org/licenses/by-sa' in str(entry.get('licenseUrl',''))
                or origin not in {'cited-source','manual-source-review'}
                or (entry.get('scope') == 'metadata-only' and origin != 'manual-source-review')
                or claim.get('origin','cited-source') != origin
                or (origin == 'cited-source' and (
                    citation.get('wikipediaUrl') != source.get('sourceUrl')
                    or citation.get('wikipediaRevision') != source.get('sourceRevision')
                    or citation.get('wikipediaSha256') != source.get('revisionWikitextSha256')
                    or not same_citation or not citation.get('citedTitle') or not citation.get('citationExcerpt')
                    or citation.get('citationSha256') != digest(citation.get('citationExcerpt',''))))):
            errors.append(prefix + 'supplemental source exact-product/manifest/citation guard mismatch')
            continue
        try:
            if not isinstance(entry.get('rawFile'),str) or Path(entry['rawFile']).is_absolute():
                raise ValueError('raw artifact path must be relative')
            raw_path = (root / entry.get('rawFile','')).resolve()
            raw_root = (root / '.cache/console-expansion-3/supplemental/raw').resolve()
            if not raw_path.is_relative_to(raw_root) or not raw_path.is_file():
                raise ValueError('raw artifact outside constrained acquisition directory')
            raw = raw_path.read_bytes()
            if datetime.datetime.fromisoformat(entry['fetchedAt'].replace('Z','+00:00')).date() > AS_OF:
                raise ValueError('supplemental acquisition stamp is in the future')
            from console_metadata_quality import extract_supplemental_html, extract_supplemental_pdf
            if entry['extractionVersion'] == 'pdftotext-v1':
                extracted = extract_supplemental_pdf(raw)
                if (not entry.get('extractionToolVersion') or entry['extractionToolVersion'] != extracted.get('toolVersion')
                        or not substantial_supplement_text(extracted.get('text',''))):
                    raise ValueError('supplemental PDF extraction tool/readable-word guard mismatch')
            elif entry['extractionVersion'] == 'pdf-ocr-v1':
                from console_manual_ocr import extract_manual_ocr
                extracted = extract_manual_ocr(raw,(entry.get('ocr') or {}).get('pageNumbers'))
                audit_manual_ocr_pages(entry,extracted)
                if not substantial_supplement_text(extracted.get('text','')):
                    raise ValueError('OCR manual selected pages lack readable narrative')
            elif entry['extractionVersion'] in {'openai-web-v1','openai-search-v1'}:
                from console_supplement_web import extract_supplemental_web
                extracted = (audit_indexed_public_document(raw) if entry['extractionVersion']=='openai-search-v1'
                             else extract_supplemental_web(raw))
                receipt = json.loads(raw)
                artifact_kind = ('public-web-search-retrieval-receipt' if entry['extractionVersion']=='openai-search-v1'
                                 else 'public-web-retrieval-receipt')
                if (origin != 'manual-source-review' or entry.get('artifactKind') != artifact_kind
                        or receipt.get('sourceUrl') != entry['sourceUrl'] or extracted.get('finalUrl') != entry['finalUrl']
                        or entry.get('extractionVersion') != extracted.get('toolVersion')
                        or entry.get('extractionToolVersion') != extracted.get('toolVersion')):
                    raise ValueError('supplemental public-web receipt origin/URL/version mismatch')
            else:
                extracted = extract_supplemental_html(raw)
            text = acquisition.get('text','')
            title_context = [extracted['title'], *extracted['headings']]
            observed_alias = identity.get('observedTitleAlias')
            alias_valid = bool(observed_alias and observed_alias in identity['titleQuote']
                               and supplemental_presentation_title_key(observed_alias) == supplemental_presentation_title_key(game['name']))
            if observed_alias is not None and not alias_valid:
                raise ValueError('supplemental title alias differs beyond literal accent presentation')
            regional_alias_valid = supplemental_regional_alias(identity,game,origin,root)
            if identity.get('reviewedTitleAlias') is not None and not regional_alias_valid:
                raise ValueError('supplemental regional alias lacks exact own snapshot/explicit title relation')
            page_number = identity.get('titlePageNumber')
            if page_number is not None:
                pages = extracted.get('pages',[])
                if (entry['extractionVersion'] not in {'pdftotext-v1','pdf-ocr-v1'} or origin != 'manual-source-review'
                        or not isinstance(page_number,int) or isinstance(page_number,bool) or not 1 <= page_number <= len(pages)
                        or digest(pages[page_number-1]) != identity.get('titlePageTextSha256')
                        or identity['titleQuote'] not in pages[page_number-1]):
                    raise ValueError('supplemental approved visible PDF title page mismatch')
                title_context.append(pages[page_number-1])
            wiki = None
            qid = game.get('externalIds',{}).get('wikidata')
            for directory in (() if origin == 'manual-source-review' else ('.cache/console-expansion/wikipedia','.cache/release-platforms/wikipedia')):
                path = root / directory / (str(qid) + '.json')
                if path.exists():
                    candidate = read_json(path)
                    if (candidate.get('lastRevisionId') == citation['wikipediaRevision']
                            and candidate.get('revisionWikitextSha256') == citation['wikipediaSha256']):
                        wiki = candidate
                        break
            if ((origin == 'cited-source' and (not wiki or digest(wiki.get('revisionWikitext','')) != citation['wikipediaSha256']
                    or citation['citationExcerpt'] not in wiki['revisionWikitext']
                    or citation['citedUrl'] not in citation['citationExcerpt']
                    or citation['citedTitle'] not in citation['citationExcerpt']))
                    or hashlib.sha256(raw).hexdigest() != entry.get('rawSha256')
                    or not text or extracted['text'] != text or extracted['title'] != entry['title']
                    or digest(text) != entry.get('textSha256')
                    or (identity['titleQuote'] not in text and identity['titleQuote'] not in extracted['title'])
                    or identity['platformQuote'] not in text
                    or not any(identity['titleQuote'] in heading for heading in title_context)):
                raise ValueError('frozen bytes/extracted text/identity excerpts/citation differ')
            if origin == 'manual-source-review':
                reviewed_at = datetime.datetime.fromisoformat(identity.get('reviewedAt','').replace('Z','+00:00')).date()
                title_context = '\n'.join(title_context)
                expected_scopes = {'distinct-hardware-adaptation','original-product-metadata'} if entry.get('scope') == 'metadata-only' else {'base-game'}
                if (reviewed_at > AS_OF or identity.get('productScope') not in expected_scopes
                        or not supplement_title_key(game['name'])
                        or not (supplement_title_key(identity['canonicalTitle']) in supplement_title_key(title_context) or alias_valid or regional_alias_valid)):
                    raise ValueError('manual supplement lacks dated exact base-product title/header review')
            hardware = classify_platforms(identity.get('platforms'))
            if (hardware['status'] != 'reported-console-only'
                    or not set(hardware['consolePlatforms']).issubset(set(classify_platforms(game.get('platforms'))['consolePlatforms']))
                    or not all(supplemental_hardware_statement(identity['platformQuote'],platform,identity['reviewedTitleAlias']['value'] if regional_alias_valid else identity['canonicalTitle'],entry['sourceUrl'],visually_reviewed_manual=entry['extractionVersion']=='pdf-ocr-v1')
                               for platform in hardware['consolePlatforms'])):
                raise ValueError('supplemental identity hardware does not match original product')
            header = '\n'.join([extracted['title'],*extracted['headings'][:1]])
            header = re.sub(re.escape(identity['canonicalTitle']),'',header,flags=re.I)
            if re.search(r'\b(?:remakes?|remaster(?:ed)?|HD|deluxe|definitive|anniversary|collection|compilation|expansion|DLC)\b',header,re.I):
                raise ValueError('supplemental header has unresolved related-edition scope')
            full_text = text
            editorial_scope = entry.get('editorialScope')
            if editorial_scope is not None:
                start, end = editorial_scope.get('start'), editorial_scope.get('end')
                if (not isinstance(start,int) or isinstance(start,bool) or not isinstance(end,int) or isinstance(end,bool)
                        or not 0 <= start < end <= len(text) or not editorial_scope.get('basis')
                        or digest(text[start:end]) != editorial_scope.get('textSha256') or not substantial_supplement_text(text[start:end])
                        or claim.get('editorialScope') != editorial_scope):
                    raise ValueError('supplemental approved editorial scope mismatch')
                text = text[start:end]
            artifact_kind = entry.get('artifactKind', 'original-pdf' if entry['extractionVersion'] == 'pdftotext-v1' else 'original-html')
            if (claim.get('sourceUrl') != entry['sourceUrl'] or claim.get('finalUrl') != entry['finalUrl']
                    or claim.get('sourceKind') != 'supplemental-' + entry.get('kind','')
                    or claim.get('rawSha256') != entry['rawSha256'] or claim.get('textSha256') != digest(text)
                    or claim.get('extractedFullTextSha256', entry['textSha256']) != entry['textSha256']
                    or claim.get('artifactKind', artifact_kind) != artifact_kind
                    or claim.get('platformScope',hardware['consolePlatforms']) != hardware['consolePlatforms']
                    or claim.get('reviewedScopeBasis',identity['basis']) != identity['basis']
                    or (entry['extractionVersion'] == 'pdf-ocr-v1' and (claim.get('ocr') != entry.get('ocr') or claim.get('ocrVisualReview') != identity.get('ocrVisualReview')))
                    or any(claim.get(key) != identity.get(key) for key in ('titlePageNumber','titlePageTextSha256','observedTitleAlias','reviewedTitleAlias'))
                    or claim.get('scope') != entry.get('scope') or not entry.get('scope')):
                raise ValueError('supplemental proof allowlist differs from approved source')
            resolved[source_id] = {'claim':claim,'entry':entry,'text':text,'fullText':full_text}
        except (OSError, TypeError, ValueError, KeyError) as error:
            errors.append(prefix + 'supplemental frozen source validation failed: ' + str(error))
    return errors, resolved


def supplemental_proof_valid(proof, resolved, *, objective=False):
    if proof.get('metadataOnly'):
        return False
    source_id = proof.get('supplementalSourceId')
    source = resolved.get(source_id)
    if not source:
        return False
    claim, entry, text = source['claim'], source['entry'], source['text']
    section = 'Supplemental gameplay: ' + source_id
    excerpt = proof.get('excerpt') or ''
    # Exact excerpts remain bound to the deterministic text. A whole article's
    # title cannot establish an unrelated game, sequel, platform, or feature.
    return (proof.get('sourceAcquisitionId') == source_id
        and proof.get('sourceUrl') == claim['sourceUrl'] and proof.get('sourceKind') == claim['sourceKind']
        and proof.get('sourceSha256') == claim['rawSha256']
        and proof.get('sourceTextSha256') == claim['textSha256']
        and proof.get('manifestEntrySha256') == claim['manifestEntrySha256']
        and proof.get('sourceRevision') is None and 'cc by-sa' not in str(proof.get('sourceLicense','')).casefold()
        and (entry.get('artifactKind') not in {'public-web-retrieval-receipt','public-web-search-retrieval-receipt'} or proof.get('sourceArtifactKind') == entry['artifactKind'])
        and all(key not in claim or proof.get(key) == claim[key] for key in ('platformScope','reviewedScopeBasis'))
        and (proof.get('sourceField') or proof.get('section')) == section
        and proof.get('section') == section and proof.get('sectionSha256') == claim['textSha256']
        and bool(excerpt) and re.sub(r'\s+',' ',excerpt).strip() in re.sub(r'\s+',' ',text).strip()
        and (objective or claim.get('objectiveOnly') is not True))


def supplemental_company_credit_valid(game, source, field, info, proof, resolved, metadata_reviews=None):
    """An applied official role line may add a platform-scoped company only."""
    source_id = proof.get('supplementalSourceId')
    acquired = resolved.get(source_id) or {}
    claim, entry, text = acquired.get('claim', {}), acquired.get('entry', {}), acquired.get('fullText', '')
    if (field not in {'developer','publisher'} or proof.get('kind') != 'additional-platform-company-credit'
            or proof.get('metadataOnly') is not True or proof.get('sourceKind') != 'supplemental-metadata-company-credit'
            or entry.get('kind') != 'official-product' or not text or digest(text) != entry.get('textSha256')
            or proof.get('sourceAcquisitionId') != source_id or proof.get('sourceUrl') != entry.get('sourceUrl')
            or proof.get('sourceSha256') != entry.get('rawSha256') or proof.get('sourceRevision') is not None
            or proof.get('manifestEntrySha256') != claim.get('manifestEntrySha256')
            or proof.get('sourceTextSha256') != entry.get('textSha256') or proof.get('sectionSha256') != entry.get('textSha256')
            or proof.get('platformScope') != claim.get('platformScope')
            or proof.get('reviewedScopeBasis') != claim.get('reviewedScopeBasis')
            or 'cc by-sa' in str(proof.get('sourceLicense','')).casefold()
            or proof.get('sourceArtifactKind') != claim.get('artifactKind')):
        return False
    section = 'Supplemental metadata: ' + str(source_id) + ' / ' + field
    companies, additions = proof.get('sourceCompanies'), proof.get('additionalCompanies')
    if (proof.get('section') != section or proof.get('sourceField') != section
            or proof.get('sourceMetadataLabel') != field.title() or not isinstance(companies,list) or not companies
            or not all(isinstance(value,str) and value for value in companies)
            or len(set(companies)) != len(companies) or not isinstance(additions,list) or not 1 <= len(additions) <= 8
            or proof.get('sourceMetadataValue') != ', '.join(companies)
            or proof.get('excerpt') != field.title() + '\n' + ', '.join(companies)
            or not re.search(r'(?m)^' + re.escape(proof['excerpt']) + r'(?:\n|$)',text)
            or proof.get('selectedSourceUrl') != source.get('sourceUrl')
            or proof.get('selectedSourceRevision') != source.get('sourceRevision')
            or proof.get('selectedSourceSha256') != source.get('revisionWikitextSha256')):
        return False
    wiki = frozen_article(source,game.get('externalIds',{}).get('wikidata'))
    boxes = [box for box in snapshot_game_boxes(wiki) if digest(box.get(field,'')) == proof.get('selectedSourceFieldSha256')] if wiki else []
    if len(boxes) != 1:
        return False
    from console_metadata_quality import field_values
    originals, error = field_values(boxes[0].get(field,''))
    if error or not originals or not set(originals).issubset(companies):
        return False
    values, added = list(originals), set()
    for addition in additions:
        name, platforms = addition.get('name'), addition.get('platforms')
        hardware = classify_platforms(platforms)
        if (name not in companies or name in originals or name in added or hardware['status'] != 'reported-console-only'
                or platforms != hardware['consolePlatforms'] or not set(platforms).issubset(claim.get('platformScope') or [])):
            return False
        added.add(name)
        values.append(name + ' (' + ', '.join(platforms) + ')')
    if set(companies) != set(originals) | added or info.get('values') != values or game.get(field) != ', '.join(values):
        return False
    compact = game.get('consoleMetadataReview') or {}
    if compact.get('reviewFile') not in {'scripts/console-metadata-reviews.json','scripts/console-expansion-3-metadata-reviews.json'}:
        return False
    if metadata_reviews is None:
        path = ROOT / compact['reviewFile']
        metadata_reviews = read_json(path) if path.exists() else {}
    candidates = [item for item in metadata_reviews.get('entries',[]) if item.get('id') == game['id']]
    if metadata_reviews.get('version') != 1 or len(candidates) != 1:
        return False
    ledger, original = candidates[0], compact.get('originalIdentity') or {}
    raw_proof = {key:value for key,value in proof.items() if key not in {
        'reviewFile','reviewEntryId','reviewEntrySha256','sourceDescriptionSha256','manualReview'}}
    return (compact.get('entryId') == game['id'] and ledger.get('name') == original.get('name')
        and ledger.get('year') == original.get('year') and ledger.get('sourceDescriptionSha256') == digest(game.get('description') or '')
        and compact.get('sourceDescriptionSha256') == ledger['sourceDescriptionSha256']
        and field in compact.get('originalFields',{}) and ledger.get('expectedFields',{}).get(field) == compact['originalFields'][field]
        and ledger.get('fields',{}).get(field) == game.get(field) and proof.get('manualReview') is True
        and proof.get('reviewFile') == compact['reviewFile'] and proof.get('reviewEntryId') == game['id']
        and proof.get('reviewEntrySha256') == record_digest(ledger)
        and proof.get('sourceDescriptionSha256') == ledger['sourceDescriptionSha256']
        and sum(raw_proof == item for item in ledger.get('evidence',[])) == 1)


def original_genre_scope_valid(game, source, hardware, info, proof, metadata_reviews=None):
    """Independently replay complete mixed genre partition and official category."""
    if proof.get('sourceMethod')=='selected-source-adaptation-v3':
        import console_selected_scope_audit
        scope=hardware.get('originalProductScopeReview')or{}
        fingerprint=record_digest({key:scope.get(key)for key in ('sourceUrl','sourceRevision','sourceSha256','platformFieldSha256','releaseFieldSha256',
            'platforms','originalSources','excludedReleases','basis','originalProductIdentity','adaptationRelationship','sourceMethod','selectedScopeEvidence')})
        if metadata_reviews is None:
            path=ROOT/(game.get('consoleMetadataReview',{}).get('reviewFile')or'missing');metadata_reviews=read_json(path)if path.is_file()else{}
        def mapped_genres(values):
            genre_mappings(values);result=[]
            for value in values:
                labels,_=GENRE_IMPORTER.source_genres(value)
                for label in labels or[value]:
                    _,tags=GENRE_IMPORTER.source_genres(label);result.extend(tags[:1]or[label])
            return list(dict.fromkeys(result))
        return console_selected_scope_audit.genre(game,source,hardware,info,proof,metadata_reviews,
            verified_original_product_scope(game,source,hardware,metadata_reviews),fingerprint,mapped_genres)
    if (proof.get('kind')!='original-product-genre-scope-review' or proof.get('metadataOnly') is not True
            or not verified_original_product_scope(game,source,hardware,metadata_reviews)):
        return False
    scope=hardware['originalProductScopeReview'];wiki=frozen_article(source,game.get('externalIds',{}).get('wikidata'))
    boxes=[box for box in snapshot_game_boxes(wiki) if digest(box.get('genre',''))==proof.get('fieldSha256')] if wiki else []
    from console_metadata_quality import field_values, display_prose
    if len(boxes)!=1:
        return False
    values,error=field_values(boxes[0]['genre']);terms=[term.strip() for term in re.split(r'[(),;\n]',display_prose(boxes[0]['genre'])) if term.strip()]
    fingerprint=record_digest({key:scope.get(key) for key in ('sourceUrl','sourceRevision','sourceSha256','platformFieldSha256',
        'releaseFieldSha256','platforms','originalSources','excludedReleases','basis','originalProductIdentity','adaptationRelationship') + (('sourceMethod','selectedScopeEvidence') if scope.get('sourceMethod') else ())})
    retained=proof.get('retainedSourceTerms',[]);excluded=proof.get('excludedSourceTerms',[]);genres=[item.get('sourceTerm') for item in retained]
    if (error or proof.get('sourceUrl')!=source.get('sourceUrl') or proof.get('sourceRevision')!=source.get('sourceRevision')
            or proof.get('sourceSha256')!=source.get('revisionWikitextSha256') or proof.get('originalProductScopeSha256')!=fingerprint
            or proof.get('sourceValues')!=values or proof.get('sourceGenreTerms')!=terms or not retained or not excluded
            or [item.get('sourceTerm') for item in retained+excluded]!=terms or len(set(terms))!=len(terms)
            or info.get('values')!=genres or game.get('genres')!=genres):
        return False
    wide={**game,'platforms':list(dict.fromkeys(hardware.get('sourceConsolePlatforms',[])+hardware.get('sourceNonConsolePlatforms',[])+game['platforms']))}
    failures,resolved=supplemental_source_errors(wide,{'sourceIdentity':source,'eligibleSupplementalSources':scope.get('metadataOnlyIdentitySources',[])},include_metadata_only=True)
    if failures:
        return False
    primary=proof.get('primaryEvidence') or {};acquired=resolved.get(primary.get('supplementalSourceId'),{})
    claim,entry,text=acquired.get('claim',{}),acquired.get('entry',{}),acquired.get('fullText','');category=primary.get('sourceMetadataValue','')
    if (entry.get('identity',{}).get('productScope','base-game') not in {'base-game','original-product-metadata'}
            or entry.get('kind') not in {'official-product','official-manual'}
            or primary.get('sourceUrl')!=entry.get('sourceUrl') or primary.get('sourceSha256')!=entry.get('rawSha256')
            or primary.get('manifestEntrySha256')!=claim.get('manifestEntrySha256') or primary.get('sourceTextSha256')!=entry.get('textSha256')
            or digest(text)!=entry.get('textSha256') or primary.get('excerpt')!='Categories\n'+category
            or not re.search(r'(?m)^'+re.escape(primary.get('excerpt',''))+r'(?:\n|$)',text) or set(re.split(r',\s*',category))!=set(genres)):
        return False
    releases={release['name']:release for release in scope['excludedReleases']}
    for term in excluded:
        release=releases.get(term.get('releaseName'),{});evidence=term.get('primaryEvidence') or {};acquired=resolved.get(evidence.get('supplementalSourceId'),{})
        claim,entry,text=acquired.get('claim',{}),acquired.get('entry',{}),acquired.get('fullText','');quote=evidence.get('excerpt','')
        pattern=r'\b(?:role[- ]playing|RPG)(?:[- ]style)?\b' if term['sourceTerm'].casefold()=='role-playing' else r'(?<!\w)'+re.escape(term['sourceTerm'])+r'(?!\w)'
        if (entry.get('identity',{}).get('productScope')!='distinct-hardware-adaptation' or not release
                or not set(claim.get('platformScope',[])).intersection(release['platforms'])
                or evidence.get('sourceUrl')!=entry.get('sourceUrl') or evidence.get('sourceSha256')!=entry.get('rawSha256')
                or evidence.get('manifestEntrySha256')!=claim.get('manifestEntrySha256') or evidence.get('sourceTextSha256')!=entry.get('textSha256')
                or digest(text)!=entry.get('textSha256') or not quote or quote not in text or not re.search(pattern,quote,re.I)
                or re.search(r'\b(?:not|no|without|unlike|except)\b',quote,re.I)):
            return False
    compact=game.get('consoleMetadataReview') or {}
    if compact.get('reviewFile') not in {'scripts/console-metadata-reviews.json','scripts/console-expansion-3-metadata-reviews.json'}:
        return False
    if metadata_reviews is None:
        path=ROOT/compact['reviewFile'];metadata_reviews=read_json(path) if path.exists() else {}
    entries=[entry for entry in metadata_reviews.get('entries',[]) if entry.get('id')==game['id']]
    if len(entries)!=1:
        return False
    ledger=entries[0];original=compact.get('originalIdentity') or {}
    raw={key:value for key,value in proof.items() if key not in {'reviewFile','reviewEntryId','reviewEntrySha256','sourceDescriptionSha256','manualReview'}}
    matches=[item for item in ledger.get('evidence',[]) if {**item,'section':item.get('section') or 'Manual field review.genres'}==raw]
    return (compact.get('entryId')==game['id'] and ledger.get('name')==original.get('name') and ledger.get('year')==original.get('year')
        and ledger.get('sourceDescriptionSha256')==digest(game.get('description') or '')==compact.get('sourceDescriptionSha256')
        and 'genres' in compact.get('originalFields',{}) and ledger.get('expectedFields',{}).get('genres')==compact['originalFields']['genres']
        and ledger.get('fields',{}).get('genres')==game.get('genres') and proof.get('manualReview') is True
        and proof.get('reviewFile')==compact['reviewFile'] and proof.get('reviewEntryId')==game['id']
        and proof.get('reviewEntrySha256')==record_digest(ledger) and proof.get('sourceDescriptionSha256')==ledger['sourceDescriptionSha256'] and len(matches)==1)


def company_display_parse_valid(game, source, field, info, proof, metadata_reviews=None):
    """Independently replay reviewed hardware headers and linked credit labels."""
    if (field not in {'developer', 'publisher'} or proof.get('kind') != 'reviewed-company-display-parse'
            or proof.get('metadataOnly') is not True
            or proof.get('sourceUrl') != source.get('sourceUrl')
            or proof.get('sourceRevision') != source.get('sourceRevision')
            or proof.get('sourceSha256') != source.get('revisionWikitextSha256')):
        return False
    wiki = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
    boxes = [box for box in snapshot_game_boxes(wiki) if digest(box.get(field, '')) == proof.get('fieldSha256')] if wiki else []
    if len(boxes) != 1:
        return False
    raw = boxes[0][field]
    if (proof.get('excerpt') != raw or proof.get('section') != 'Infobox video game.' + field
            or proof.get('sectionSha256') != digest(raw)):
        return False
    from console_metadata_quality import field_values
    from console_coverage import _CONSOLE_ALIASES
    import mwparserfromhell
    original, error = field_values(raw)
    if error or original != proof.get('sourceValues'):
        return False
    matches = list(re.finditer(r"'''([^'\n]+)'''", raw))
    headings = [match[1] for match in matches]
    if headings != proof.get('ignoredHardwareHeadings') or len(set(headings)) != len(headings):
        return False
    labels = {title_key(value) for value in _CONSOLE_ALIASES}
    labels.update(title_key(value) for value in ('Genesis/Mega Drive', 'Jaguar', 'Genesis and 32X'))
    for match in matches:
        previous = raw[:match.start()].rstrip()
        following = raw[match.end():]
        if (title_key(match[1]) not in labels
                or not re.match(r'\s*(?:<br\s*/?>|\{\{vgrelease\|)', following, re.I)
                or (previous and not previous.endswith('}}') and not re.search(r'<br\s*/?>$', previous, re.I))):
            return False
    cleaned = raw
    qualified = proof.get('qualifiedCompanyCredits')
    if qualified is not None:
        # Independently read literal company links and their hardware labels;
        # a console label alone never establishes its manufacturer's credit.
        alias_map = {' '.join(label.split()).casefold(): canonical
                     for canonical, names in _CONSOLE_ALIASES.items()
                     for label in [canonical, *names]}
        qualified_pattern = re.compile(r'(?P<link>\[\[(?P<target>[^\[\]|\n]+)(?:\|(?P<label>[^\[\]|\n]+))?\]\])[ \t]*\((?P<hardware>[^()\n]{1,80})\)')
        observed = []
        for match in qualified_pattern.finditer(raw):
            target = match['target'].strip()
            label = (match['label'] or match['target']).strip()
            hardware_label = match['hardware'].strip()
            platform = alias_map.get(' '.join(hardware_label.split()).casefold())
            if (not platform or not target or not label
                    or any(re.search(r'[<>{};]', value) for value in (target, label))
                    or ' '.join(target.split()).casefold() in alias_map
                    or ' '.join(label.split()).casefold() in alias_map):
                return False
            observed.append({'raw': match[0], 'rawStart': match.start(), 'rawEnd': match.end(),
                             'target': target, 'label': label, 'hardwareLabel': hardware_label,
                             'platforms': [platform]})
        if not observed or qualified != observed:
            return False
        for match in reversed(list(qualified_pattern.finditer(cleaned))):
            cleaned = cleaned[:match.start()] + match['link'] + cleaned[match.end():]
    # Re-find headings after exact qualified-credit substitutions changed offsets.
    matches = list(re.finditer(r"'''([^'\n]+)'''", cleaned))
    for match in reversed(matches):
        cleaned = cleaned[:match.start()] + '\n' + cleaned[match.end():]
    code = mwparserfromhell.parse(cleaned)
    joined = []
    for link in code.filter_wikilinks(recursive=True):
        if link.text is None or not re.search(r'<br\s*/?>', str(link.text), re.I):
            continue
        original_label = str(link.text)
        pieces = re.split(r'<br\s*/?>', original_label, flags=re.I)
        if (any(not part.strip() for part in pieces) or re.search(r'\[\[|\{\{|;|\n', original_label)
                or re.search(r'<(?!(?:br\s*/?>))', original_label, re.I)):
            return False
        label = ' '.join(' '.join(pieces).split())
        joined.append({'target': str(link.title), 'originalLabel': original_label, 'label': label})
        link.text = label
    retained, error = field_values(str(code))
    if (error or not retained or (not matches and not joined and not qualified)
            or joined != proof.get('joinedLinkLabels') or retained != proof.get('retainedValues')
            or info.get('values') != retained or game.get(field) != ', '.join(retained)):
        return False
    compact = game.get('consoleMetadataReview') or {}
    if compact.get('reviewFile') not in {'scripts/console-metadata-reviews.json', 'scripts/console-expansion-3-metadata-reviews.json'}:
        return False
    if metadata_reviews is None:
        path = ROOT / compact['reviewFile']
        metadata_reviews = read_json(path) if path.exists() else {}
    entries = [entry for entry in metadata_reviews.get('entries', []) if entry.get('id') == game['id']]
    if len(entries) != 1:
        return False
    ledger = entries[0]
    identity = compact.get('originalIdentity') or {}
    raw_proof = {key: value for key, value in proof.items() if key not in {
        'reviewFile', 'reviewEntryId', 'reviewEntrySha256', 'sourceDescriptionSha256', 'manualReview'}}
    exact = [item for item in ledger.get('evidence', []) if {**item, 'section': item.get('section') or 'Manual field review.' + field} == raw_proof]
    return (compact.get('entryId') == game['id'] and ledger.get('name') == identity.get('name')
        and ledger.get('year') == identity.get('year') and ledger.get('sourceDescriptionSha256') == digest(game.get('description') or '') == compact.get('sourceDescriptionSha256')
        and field in compact.get('originalFields', {}) and ledger.get('expectedFields', {}).get(field) == compact['originalFields'][field]
        and ledger.get('fields', {}).get(field) == game.get(field) and proof.get('manualReview') is True
        and proof.get('reviewFile') == compact['reviewFile'] and proof.get('reviewEntryId') == game['id']
        and proof.get('reviewEntrySha256') == record_digest(ledger) and proof.get('sourceDescriptionSha256') == ledger['sourceDescriptionSha256']
        and len(exact) == 1)


def primary_company_override_valid(game, source, field, info, proof, resolved, metadata_reviews=None):
    """Replay an exact original official credit correcting a frozen Wiki field."""
    if (field not in {'developer','publisher'} or proof.get('kind') != 'primary-product-company-field-review'
            or proof.get('metadataOnly') is not True or not proof.get('regionalScope') or not proof.get('scopeBasis')
            or proof.get('sourceUrl') != source.get('sourceUrl') or proof.get('sourceRevision') != source.get('sourceRevision')
            or proof.get('sourceSha256') != source.get('revisionWikitextSha256')):
        return False
    wiki=frozen_article(source,game.get('externalIds',{}).get('wikidata'))
    boxes=[box for box in snapshot_game_boxes(wiki) if digest(box.get(field,''))==proof.get('fieldSha256')] if wiki else []
    if len(boxes)!=1:
        return False
    from console_metadata_quality import field_values
    values,error=field_values(boxes[0][field]);companies=proof.get('companies')
    if (error or not values or values!=proof.get('sourceValues') or not isinstance(companies,list) or not companies
            or not all(isinstance(value,str) and value for value in companies) or len(set(companies))!=len(companies)
            or info.get('values')!=companies or game.get(field)!=', '.join(companies)):
        return False
    primary=proof.get('primaryEvidence') or {};acquired=resolved.get(primary.get('supplementalSourceId')) or {}
    claim,entry,text=acquired.get('claim',{}),acquired.get('entry',{}),acquired.get('fullText','')
    label,value=field.title(),', '.join(companies);excerpt=label+'\n'+value;year=primary.get('releaseYearQuote','')
    hardware=classify_platforms(primary.get('platforms'))
    if (entry.get('kind') not in {'official-product','official-manual'}
            or primary.get('sourceUrl')!=entry.get('sourceUrl') or primary.get('sourceSha256')!=entry.get('rawSha256')
            or primary.get('manifestEntrySha256')!=claim.get('manifestEntrySha256')
            or primary.get('sourceTextSha256')!=entry.get('textSha256') or digest(text)!=entry.get('textSha256')
            or primary.get('sourceMetadataLabel')!=label or primary.get('sourceMetadataValue')!=value
            or primary.get('excerpt')!=excerpt or text.count(excerpt)!=1
            or not re.search(r'(?m)^'+re.escape(excerpt)+r'(?:\n|$)',text)
            or not year or year not in text or not re.search(r'\b(?:release(?:d|\s+date)?|published)\b.{0,100}\b'+str(game['year'])+r'\b',year,re.I|re.S)
            or hardware['status']!='reported-console-only' or not hardware['consolePlatforms']
            or set(hardware['consolePlatforms'])-set(classify_platforms(game.get('platforms'))['consolePlatforms'])
            or set(hardware['consolePlatforms'])-set(claim.get('platformScope') or [])):
        return False
    compact=game.get('consoleMetadataReview') or {}
    if compact.get('reviewFile') not in {'scripts/console-metadata-reviews.json','scripts/console-expansion-3-metadata-reviews.json'}:
        return False
    if metadata_reviews is None:
        path=ROOT/compact['reviewFile'];metadata_reviews=read_json(path) if path.exists() else {}
    entries=[entry for entry in metadata_reviews.get('entries',[]) if entry.get('id')==game['id']]
    if len(entries)!=1:
        return False
    ledger=entries[0];original=compact.get('originalIdentity') or {}
    raw={key:value for key,value in proof.items() if key not in {'reviewFile','reviewEntryId','reviewEntrySha256','sourceDescriptionSha256','manualReview'}}
    matches=[item for item in ledger.get('evidence',[]) if {**item,'section':item.get('section') or 'Manual field review.'+field}==raw]
    return (compact.get('entryId')==game['id'] and ledger.get('name')==original.get('name') and ledger.get('year')==original.get('year')
        and ledger.get('sourceDescriptionSha256')==digest(game.get('description') or '')==compact.get('sourceDescriptionSha256')
        and field in compact.get('originalFields',{}) and ledger.get('expectedFields',{}).get(field)==compact['originalFields'][field]
        and ledger.get('fields',{}).get(field)==game.get(field) and proof.get('manualReview') is True
        and proof.get('reviewFile')==compact['reviewFile'] and proof.get('reviewEntryId')==game['id']
        and proof.get('reviewEntrySha256')==record_digest(ledger) and proof.get('sourceDescriptionSha256')==ledger['sourceDescriptionSha256']
        and len(matches)==1)


def original_company_scope_valid(game, source, hardware, field, info, proof, resolved, metadata_reviews=None):
    """Independently replay a complete company partition for excluded remakes."""
    if proof.get('sourceMethod') in ('selected-source-adaptation-v1', 'selected-source-adaptation-v2', 'selected-source-adaptation-v3'):
        import console_selected_scope_audit
        scope = hardware.get('originalProductScopeReview') or {}
        fingerprint = record_digest({key: scope.get(key) for key in (
            'sourceUrl','sourceRevision','sourceSha256','platformFieldSha256','releaseFieldSha256',
            'platforms','originalSources','excludedReleases','basis','originalProductIdentity','adaptationRelationship','sourceMethod','selectedScopeEvidence')})
        if metadata_reviews is None:
            path=ROOT/(game.get('consoleMetadataReview',{}).get('reviewFile') or 'missing')
            metadata_reviews=read_json(path) if path.is_file() else {}
        return console_selected_scope_audit.company(game, source, hardware, field, info, proof, metadata_reviews,
            verified_original_product_scope(game, source, hardware, metadata_reviews), fingerprint)
    if (field not in {'developer','publisher'} or proof.get('kind') != 'original-product-company-scope-review'
            or proof.get('metadataOnly') is not True
            or not verified_original_product_scope(game,source,hardware,metadata_reviews)):
        return False
    scope = hardware['originalProductScopeReview']
    if scope.get('metadataOnlyIdentitySources'):
        wide={**game,'platforms':list(dict.fromkeys(hardware.get('sourceConsolePlatforms',[])+hardware.get('sourceNonConsolePlatforms',[])+game['platforms']))}
        failures,metadata_sources=supplemental_source_errors(wide,{'sourceIdentity':source,
            'eligibleSupplementalSources':scope['metadataOnlyIdentitySources']},include_metadata_only=True)
        if failures:
            return False
        resolved={**resolved,**metadata_sources}
    fingerprint = record_digest({key:scope.get(key) for key in (
        'sourceUrl','sourceRevision','sourceSha256','platformFieldSha256','releaseFieldSha256',
        'platforms','originalSources','excludedReleases','basis','originalProductIdentity','adaptationRelationship') + (('sourceMethod','selectedScopeEvidence') if scope.get('sourceMethod') else ())})
    wiki = frozen_article(source,game.get('externalIds',{}).get('wikidata'))
    boxes = [box for box in snapshot_game_boxes(wiki) if digest(box.get(field,'')) == proof.get('fieldSha256')] if wiki else []
    if (len(boxes) != 1 or proof.get('originalProductScopeSha256') != fingerprint
            or proof.get('sourceUrl') != source.get('sourceUrl') or proof.get('sourceRevision') != source.get('sourceRevision')
            or proof.get('sourceSha256') != source.get('revisionWikitextSha256')):
        return False
    from console_metadata_quality import field_values
    values, error = field_values(boxes[0][field])
    retained, excluded = proof.get('retainedValues'), proof.get('excludedValues')
    if (error or values != proof.get('sourceValues') or not isinstance(retained,list) or not retained
            or not isinstance(excluded,list) or not excluded or any(not isinstance(part,dict) for part in retained + excluded)):
        return False
    partition = [part.get('sourceValue') for part in retained + excluded]
    companies = [part.get('company') for part in retained]
    if (not all(isinstance(value,str) for value in partition) or len(partition) != len(values)
            or set(partition) != set(values) or len(set(partition)) != len(partition)
            or not all(isinstance(company,str) and company for company in companies)
            or len(set(companies)) != len(companies) or info.get('values') != companies
            or game.get(field) != ', '.join(companies)
            or any(part.get('releaseName') not in {release['name'] for release in scope['excludedReleases']} for part in excluded)):
        return False
    for part in retained:
        company = part['company']
        if not re.fullmatch(re.escape(company) + r'(?:\s*\([^()]{1,80}\))?',part['sourceValue']):
            return False
        primary = part.get('primaryEvidence') or {}
        acquired = resolved.get(primary.get('supplementalSourceId')) or {}
        claim, entry, text = acquired.get('claim',{}), acquired.get('entry',{}), acquired.get('fullText','')
        excerpt = field.title() + '\n' + company
        format = primary.get('creditFormat','role-line')
        if format == 'narrative':
            excerpt = primary.get('excerpt','')
            role = r'developed(?:\s+and\s+published)?' if field == 'developer' else r'(?:developed\s+and\s+)?published'
            if (not excerpt or re.search(r'\b(?:DLC|expansions?|remakes?|remaster(?:ed|s)?|enhanced|versions?|editions?|ports?|compilations?|collections?|unknown|unreleased|cancelled|canceled|planned|TBA|TBD)\b',excerpt,re.I)
                    or not re.search(r'\b'+role+r'\s+by\s+'+re.escape(company)+r'(?!\w)',excerpt,re.I)):
                return False
        elif format != 'role-line':
            return False
        declared = classify_platforms(primary.get('platforms'))
        if (entry.get('kind') not in {'official-product','official-manual','published-review','contemporary-review'} or primary.get('sourceUrl') != entry.get('sourceUrl')
                or primary.get('sourceSha256') != entry.get('rawSha256')
                or primary.get('manifestEntrySha256') != claim.get('manifestEntrySha256')
                or primary.get('sourceMetadataLabel') != field.title() or primary.get('sourceMetadataValue') != company
                or primary.get('excerpt') != excerpt or primary.get('sourceTextSha256') != entry.get('textSha256')
                or digest(text) != entry.get('textSha256')
                or (format == 'role-line' and not re.search(r'(?m)^' + re.escape(excerpt) + r'(?:\n|$)',text))
                or (format == 'narrative' and excerpt not in text)
                or declared['status'] != 'reported-console-only' or not declared['consolePlatforms']
                or set(declared['consolePlatforms']) - set(scope['effectivePlatforms'])
                or set(declared['consolePlatforms']) - set(claim.get('platformScope') or [])):
            return False
    compact = game.get('consoleMetadataReview') or {}
    if metadata_reviews is None:
        path = ROOT / compact.get('reviewFile','missing-ledger')
        metadata_reviews = read_json(path) if path.is_file() else {}
    entries = [entry for entry in metadata_reviews.get('entries',[]) if entry.get('id') == game['id']]
    if len(entries) != 1:
        return False
    ledger = entries[0]
    raw = {key:value for key,value in proof.items() if key not in {
        'section','reviewFile','reviewEntryId','reviewEntrySha256','sourceDescriptionSha256','manualReview'}}
    return (proof.get('manualReview') is True and proof.get('reviewFile') == compact.get('reviewFile')
        and proof.get('reviewEntryId') == game['id'] and proof.get('reviewEntrySha256') == record_digest(ledger)
        and proof.get('sourceDescriptionSha256') == digest(game.get('description') or '')
        and field in compact.get('originalFields',{})
        and ledger.get('expectedFields',{}).get(field) == compact['originalFields'][field]
        and ledger.get('fields',{}).get(field) == game.get(field)
        and sum(raw == item for item in ledger.get('evidence',[])) == 1)


def index(records, field, label, errors):
    result = {}
    for row in records:
        identity = row.get(field)
        if not identity or identity in result:
            errors.append(f"{label}: missing or duplicate {field}: {identity}")
        else:
            result[identity] = row
    return result


def preservation_errors(baseline, current, approved_updates):
    """Replay the same versioned, guarded metadata reviews on frozen baseline."""
    from console_metadata_reviews import apply_console_metadata_reviews
    errors, changed = [], []
    expected_records = copy.deepcopy(list(baseline.values()))
    document = approved_updates if isinstance(approved_updates, dict) else {"version": 1, "entries": list(approved_updates)}
    try:
        apply_console_metadata_reviews(expected_records, document)
    except (ValueError, KeyError, TypeError) as error:
        errors.append(f"Approved baseline metadata replay failed: {error}")
    expected_by_id = {game["id"]: game for game in expected_records}
    for identity, old in baseline.items():
        expected = expected_by_id[identity]
        if current.get(identity) != expected:
            errors.append(f"Baseline record changed without exact approval or missing: {identity}")
        elif expected != old:
            changed.append(identity)
        # Protected source prose and original reviews survive every approval.
        if identity in current:
            for field in PROTECTED:
                if current[identity].get(field) != old.get(field):
                    errors.append(f"{identity}: protected baseline field changed: {field}")
    return errors, changed


def authored_preservation_errors(before, after, corrections, games):
    """Allow only a hash-bound, explicitly reviewed original-product correction."""
    errors, accepted = [], []
    document = corrections if isinstance(corrections, dict) else {"version": 1, "entries": list(corrections)}
    if document.get("version") != 1:
        return ["Unsupported authored identity-correction version"], []
    entries = index(document.get("entries", []), "id", "authored identity corrections", errors)
    for identity, correction in entries.items():
        original = before.get(identity)
        revised = correction.get("record")
        provenance = (revised or {}).get("generation", {}).get("identityCorrection", {})
        game = games.get(identity, {})
        evidence = correction.get("evidence") or []
        valid = (original is not None and correction.get("expectedRecordSha256") == record_digest(original)
                 and isinstance(revised, dict) and revised.get("id") == identity
                 and revised.get('name') == game.get('name')
                 and revised.get('sourceDescriptionSha256') == original.get('sourceDescriptionSha256')
                 and after.get(identity) == revised and revised != original
                 and bool(correction.get("reason")) and bool(evidence)
                 and all(isinstance(item, dict) and public_url(item.get("sourceUrl")) and item.get("basis") for item in evidence)
                 and provenance.get("canonicalName") == game.get("name")
                 and provenance.get("wikidataId") == game.get("externalIds", {}).get("wikidata")
                 and bool(provenance.get("reason")) and bool(provenance.get("sources"))
                 and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(provenance.get("reviewedAt", "")))))
        if valid:
            accepted.append(identity)
        else:
            errors.append(f"Invalid authored identity correction or baseline hash: {identity}")
    for identity, record in before.items():
        if after.get(identity) != record and identity not in accepted:
            errors.append(f"Baseline authored description changed or missing: {identity}")
    return errors, accepted


def frozen_article(source, qid):
    """Resolve a declared exact snapshot; a cache filename alone is no proof."""
    from console_metadata_quality import DEFAULT_CACHES
    for directory in DEFAULT_CACHES:
        path = directory / (str(qid) + '.json')
        if not path.exists():
            continue
        data = read_json(path)
        raw = data.get('revisionWikitext','')
        if (data.get('wikidataId') == qid and data.get('sourceUrl') == source.get('sourceUrl')
                and data.get('lastRevisionId') == source.get('sourceRevision')
                and data.get('revisionWikitextSha256') == source.get('revisionWikitextSha256') == digest(raw)):
            return data
    return None


def snapshot_game_boxes(data):
    import mwparserfromhell
    from console_metadata_quality import PLATFORMS
    return [{str(param.name).strip().lower():str(param.value).strip() for param in template.params}
            for template in mwparserfromhell.parse(PLATFORMS.remove_refs(data['revisionWikitext'])).filter_templates(recursive=True)
            if str(template.name).strip().casefold().replace('_',' ') in {'infobox video game','infobox vg','infobox videogame'}]


def supplemental_exact_box_title(identity, game, source):
    """Allow a full subtitle only when the exact own singleton box supplies it."""
    if not isinstance(identity.get('canonicalTitle'),str) or not identity['canonicalTitle'].strip():
        return False
    if identity['canonicalTitle'] == game.get('name'):
        return True
    data = frozen_article(source,game.get('externalIds',{}).get('wikidata'))
    if not data:
        return False
    from console_metadata_quality import title_text
    boxes = snapshot_game_boxes(data)
    return (len(boxes) == 1 and bool(supplement_title_key(identity.get('canonicalTitle','')))
            and supplement_title_key(identity.get('canonicalTitle','')) == supplement_title_key(title_text(boxes[0].get('title') or boxes[0].get('name') or '')))


def verified_adaptation_identities(game, source, hardware, wiki):
    """Recheck metadata-only primary release identities for different builds."""
    scope = hardware.get('originalProductScopeReview') or {}
    releases = [release for release in scope.get('excludedReleases',[]) if release.get('relationship') == 'separate-adaptation']
    if not releases:
        return not scope.get('metadataOnlyIdentitySources')
    original = scope.get('originalProductIdentity') or {}
    if (original.get('name') != game['name'] or original.get('year') != game.get('year')
            or original.get('platforms') != game.get('platforms')
            or not isinstance(original.get('developer'),str) or not original['developer']):
        return False
    claims = scope.get('metadataOnlyIdentitySources') or []
    wide = {**game,'platforms':list(dict.fromkeys(hardware.get('sourceConsolePlatforms',[]) + hardware.get('sourceNonConsolePlatforms',[]) + game['platforms']))}
    errors, resolved = supplemental_source_errors(wide,{'sourceIdentity':source,'eligibleSupplementalSources':claims},include_metadata_only=True)
    if errors or not resolved:
        return False
    boxes = [box for box in snapshot_game_boxes(wiki)
        if digest(box.get('released') or box.get('release') or '') == scope.get('releaseFieldSha256')]
    if len(boxes) != 1:
        return False
    years = {int(value) for value in re.findall(r'\b(?:19|20)\d{2}\b',boxes[0].get('released') or boxes[0].get('release') or '')}
    identities = [original]
    for release in releases:
        identity = release.get('productIdentity') or {}
        if (identity.get('name') != release.get('name') or identity.get('year') not in years
                or identity.get('platforms') != release.get('platforms') or not isinstance(identity.get('developer'),str)
                or not identity['developer']):
            return False
        identities.append(identity)
    used = set()
    for identity in identities:
        proofs = identity.get('identitySources')
        if not isinstance(proofs,list) or not proofs:
            return False
        supported = set()
        for proof in proofs:
            acquired = resolved.get(proof.get('sourceId')) or {}
            claim, entry, text = acquired.get('claim',{}), acquired.get('entry',{}), acquired.get('fullText','')
            developer, year = proof.get('developerQuote',''), proof.get('releaseYearQuote','')
            if (entry.get('kind') not in {'official-product','official-manual','published-review','contemporary-review'}
                    or entry.get('identity',{}).get('productScope','base-game') not in
                        ({'base-game','original-product-metadata'} if identity is original else {'distinct-hardware-adaptation'})
                    or proof.get('sourceUrl') != entry.get('sourceUrl') or proof.get('rawSha256') != entry.get('rawSha256')
                    or proof.get('manifestEntrySha256') != claim.get('manifestEntrySha256')
                    or proof.get('textSha256') != entry.get('textSha256') or not isinstance(proof.get('platforms'),list) or not proof['platforms']
                    or not set(proof['platforms']).issubset(identity['platforms'])
                    or not developer or developer not in text
                    or not re.search(r'\b(?:developer\s*:?\s*|(?:developed|created)\s+by\s+)' + re.escape(identity['developer']) + r'(?!\w)',developer,re.I)
                    or not year or year not in text
                    or not re.search(r'\b(?:release(?:d|\s+date)?|published)\b.{0,100}\b' + str(identity['year']) + r'\b',year,re.I|re.S)):
                return False
            if not set(proof['platforms']).issubset(claim.get('platformScope') or []):
                hardware_quote=proof.get('hardwareQuote','')
                card=proof.get('metadataIdentityQuote','')
                if (not hardware_quote or hardware_quote not in text
                        or re.search(r'\b(?:not|no|without|except|excluding|cancelled|canceled|planned|unreleased|upcoming)\b',hardware_quote,re.I)
                        or not card or len(card)>1600 or card not in text
                        or not all(value in card for value in (game['name'],hardware_quote,developer,year))
                        or not all(supplemental_hardware_statement(hardware_quote,platform,game['name']) for platform in proof['platforms'])):
                    return False
            used.add(proof['sourceId']);supported.update(proof['platforms'])
        if not supported or (identity is not original and supported != set(identity['platforms'])):
            return False
    relation = scope.get('adaptationRelationship') or {}
    acquired = resolved.get(relation.get('sourceId')) or {}
    claim, entry, text = acquired.get('claim',{}), acquired.get('entry',{}), acquired.get('text','')
    quote = relation.get('excerpt','')
    adaptation_hardware = list(dict.fromkeys(platform for release in releases for platform in release['platforms']))
    if (relation.get('sourceUrl') != entry.get('sourceUrl') or relation.get('rawSha256') != entry.get('rawSha256')
            or relation.get('manifestEntrySha256') != claim.get('manifestEntrySha256')
            or not quote or quote not in text or not re.search(
                r'\b(?:separately\s+developed|different\s+games?|completely\s+different|built\s+from\s+the\s+ground\s+up|not\s+(?:a\s+)?port)\b',quote,re.I)
            or relation.get('originalPlatforms') != original['platforms'] or relation.get('adaptationPlatforms') != adaptation_hardware
            or not any(supplemental_hardware_statement(quote,platform,game['name']) for platform in original['platforms'])
            or not all(supplemental_hardware_statement(quote,platform,game['name']) for platform in adaptation_hardware)):
        return False
    used.add(relation['sourceId'])
    return used == set(resolved)


def verified_original_product_scope(game, source, hardware, review_document=None, wiki=None):
    """An applied exact ledger may separate named remasters from original ports."""
    scope = hardware.get('originalProductScopeReview') or {}
    compact = game.get('consoleMetadataReview') or {}
    review_file = compact.get('reviewFile')
    if review_file not in {'scripts/console-metadata-reviews.json','scripts/console-expansion-3-metadata-reviews.json'}:
        return False
    if review_document is None:
        path = ROOT / review_file
        review_document = read_json(path) if path.exists() else {}
    entries = [entry for entry in review_document.get('entries',[]) if entry.get('id') == game['id']]
    if review_document.get('version') != 1 or len(entries) != 1:
        return False
    entry = entries[0]
    original = compact.get('originalIdentity') or {}
    if (compact.get('entryId') != game['id'] or entry.get('name') != original.get('name') or entry.get('year') != original.get('year')
            or entry.get('sourceDescriptionSha256') != compact.get('sourceDescriptionSha256')
            or compact.get('sourceDescriptionSha256') != digest(game.get('description') or '')
            or 'platforms' not in compact.get('originalFields',{})
            or entry.get('expectedFields',{}).get('platforms') != compact['originalFields']['platforms']
            or entry.get('fields',{}).get('platforms') != game.get('platforms')):
        return False
    declared = classify_platforms(game.get('platforms'))
    if declared['status'] != 'reported-console-only' or scope.get('platforms') != game.get('platforms'):
        return False
    effective = set(declared['consolePlatforms'])
    excluded = set(hardware.get('sourceConsolePlatforms',[]) + hardware.get('sourceNonConsolePlatforms',[])) - effective
    if (not excluded or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms')
            or scope.get('reviewFile') != review_file or scope.get('reviewEntryId') != game['id']
            or scope.get('reviewEntrySha256') != record_digest(entry) or scope.get('manualReview') is not True
            or scope.get('sourceDescriptionSha256') != compact['sourceDescriptionSha256']
            or scope.get('kind') != 'original-product-scope-review' or not scope.get('basis')
            or scope.get('sourceUrl') != source.get('sourceUrl') or scope.get('sourceRevision') != source.get('sourceRevision')
            or scope.get('sourceSha256') != source.get('revisionWikitextSha256')
            or scope.get('effectivePlatforms') != declared['consolePlatforms']
            or scope.get('excludedSourcePlatforms') != sorted(excluded)
            or hardware.get('effectivePlatforms') != declared['consolePlatforms'] or hardware.get('effectiveNonConsolePlatforms') != []):
        return False
    raw_scope = {key:value for key,value in scope.items() if key not in {'section','reviewFile','reviewEntryId','reviewEntrySha256','sourceDescriptionSha256','manualReview','effectivePlatforms','excludedSourcePlatforms','metadataOnlyIdentitySources','definition'}}
    if sum(raw_scope == item for item in entry.get('evidence',[])) != 1:
        return False
    wiki = wiki or frozen_article(source,game.get('externalIds',{}).get('wikidata'))
    if not wiki or digest(wiki.get('revisionWikitext','')) != source['revisionWikitextSha256']:
        return False
    boxes = [box for box in snapshot_game_boxes(wiki)
             if digest(box.get('platforms') or box.get('platform') or '') == scope.get('platformFieldSha256')
             and digest(box.get('released') or box.get('release') or '') == scope.get('releaseFieldSha256')]
    if len(boxes) != 1:
        return False
    before = hardware.get('sourceHoldsBeforeOriginalProductScope')
    if (not isinstance(before,list) or hardware.get('holds') != [hold for hold in before if hold not in {
            'selected-source-console-hardware-missing-from-record','selected-source-reports-nonconsole-hardware'}]):
        return False
    if scope.get('sourceMethod') in ('selected-source-adaptation-v1', 'selected-source-adaptation-v2', 'selected-source-adaptation-v3'):
        import console_selected_scope_audit
        from types import SimpleNamespace
        context=SimpleNamespace(ROOT=ROOT,AS_OF=AS_OF,digest=digest,classify_platforms=classify_platforms,
            supplement_title_key=supplement_title_key,supplemental_hardware_statement=supplemental_hardware_statement)
        return console_selected_scope_audit.verify(game, source, hardware, wiki, boxes[0], classify_platforms, supplemental_hardware_statement,context)
    def primary(proof):
        return (isinstance(proof,dict) and public_url(proof.get('sourceUrl'))
                and urlsplit(proof['sourceUrl']).hostname != 'en.wikipedia.org' and bool(proof.get('basis')))
    originals, releases = scope.get('originalSources') or [], scope.get('excludedReleases') or []
    if not originals or not releases or not all(primary(proof) for proof in originals + releases):
        return False
    supported = set()
    for proof in originals:
        cls = classify_platforms(proof.get('platforms'))
        if cls['status'] != 'reported-console-only' or not set(cls['consolePlatforms']).issubset(effective):
            return False
        supported.update(cls['consolePlatforms'])
    explained = set()
    for release in releases:
        cls = classify_platforms(release.get('platforms'))
        values = set(cls['consolePlatforms'] + cls['nonConsolePlatforms'])
        relationship = release.get('relationship')
        if (not release.get('name') or (supplement_title_key(release['name']) == supplement_title_key(game['name']) and relationship != 'separate-adaptation')
                or relationship not in {'separate-remaster','separate-remake','separate-adaptation'}
                or cls['unknownPlatforms'] or cls['auxiliaryPlatforms'] or not values or not values.issubset(excluded)
                or (cls['nonConsolePlatforms'] and release['relationship'] == 'separate-remaster'
                    and not classify_game(game)['reviewedCoreReleaseExclusion'])):
            return False
        explained.update(values)
    return supported == effective and explained == excluded and verified_adaptation_identities(game,source,hardware,wiki)


def verified_hardware_override(game, source, hardware, review_document=None):
    """Accept only a published primary correction for this frozen product.

    Raw article contradictions remain visible in the sidecar. A status string
    alone cannot authorize replacing them with a more convenient platform set.
    """
    primary = game.get('platformReview', {}).get('primaryPlatformReview')
    override = hardware.get('scopeOverride') or {}
    if not isinstance(primary, dict):
        return False
    if review_document is None:
        path = ROOT / 'scripts/console-expansion-3-reviews.json'
        review_document = read_json(path) if path.exists() else {}
    confirmation = primary.get('actualReleaseConfirmation') or {}
    declared = classify_platforms(primary.get('platforms'))
    date = primary.get('releaseDate', '')
    sources = primary.get('sources') or []
    try:
        elapsed = datetime.date.fromisoformat(date) <= AS_OF
    except (TypeError, ValueError):
        elapsed = False
    return (sum(item == primary for item in review_document.get('entries', [])) == 1
        and primary.get('mode') == 'replace-platforms'
        and primary.get('wikidataId') == game.get('externalIds', {}).get('wikidata') == source.get('wikidata')
        and primary.get('name') == game.get('name') and primary.get('year') == game.get('year')
        and primary.get('expectedRevision') == source.get('sourceRevision')
        and primary.get('expectedWikitextSha256') == source.get('revisionWikitextSha256')
        and confirmation.get('sourceUrl') == source.get('sourceUrl')
        and confirmation.get('revisionId') == source.get('sourceRevision')
        and bool(HASH.fullmatch(confirmation.get('introductionSha256', '')))
        and bool(confirmation.get('basis')) and elapsed and int(date[:4]) == game.get('year')
        and declared['status'] == 'reported-console-only'
        and set(primary['platforms']) == set(declared['consolePlatforms']) == set(game.get('platforms', []))
        and bool(sources) and all(public_url(item.get('url')) and item.get('basis')
            and urlsplit(item['url']).hostname != 'en.wikipedia.org' for item in sources)
        and override.get('reviewFile') == 'scripts/console-expansion-3-reviews.json'
        and override.get('reviewSha256') == record_digest(primary)
        and override.get('wikidataId') == primary['wikidataId']
        and override.get('sourceRevision') == source.get('sourceRevision')
        and override.get('sourceSha256') == source.get('revisionWikitextSha256')
        and override.get('introductionSha256') == confirmation['introductionSha256']
        and override.get('platforms') == declared['consolePlatforms']
        and override.get('releaseDate') == date and override.get('sources') == sources
        and override.get('actualReleaseConfirmation') == confirmation
        and hardware.get('effectivePlatforms') == declared['consolePlatforms']
        and hardware.get('effectiveNonConsolePlatforms') == []
        and hardware.get('effectiveInitialReleaseYear') == game.get('year')
        and isinstance(hardware.get('sourceHoldsBeforeScopedOverride'), list))


def eligibility_research_errors(game, source, document=None):
    """Factual gameplay completion cannot clear governed eligibility research."""
    if document is None:
        path = ROOT / 'scripts/console-eligibility-research-holds.json'
        document = read_json(path) if path.exists() else {}
    entries = [entry for entry in document.get('entries',[]) if entry.get('id') == game['id']]
    if not entries:
        return []
    if len(entries) != 1 or document.get('version') != 1:
        return ['duplicate or invalid governed console eligibility research']
    entry = entries[0]
    bound = (entry.get('status') == 'research-required' and entry.get('name') == game.get('name')
        and entry.get('year') == game.get('year') and entry.get('sourceDescriptionSha256') == digest(game.get('description') or '')
        and entry.get('sourceUrl') == source.get('sourceUrl') and entry.get('sourceRevision') == source.get('sourceRevision')
        and entry.get('sourceSha256') == source.get('revisionWikitextSha256')
        and bool(entry.get('reason')) and bool(entry.get('sources'))
        and all(public_url(item.get('sourceUrl')) and item.get('basis') for item in entry['sources']))
    return ['unresolved console core-release eligibility research' if bound else 'stale or invalid governed console eligibility research binding']


def non_mode_source_field_valid(game, review, proof, metadata_reviews=None):
    """Independently reject the literal genre misfiled as a play mode."""
    claim=proof.get('nonModeSourceFieldReview') or {}
    source=review.get('sourceIdentity') or {};compact=game.get('consoleMetadataReview') or {}
    wiki=frozen_article(source,game.get('externalIds',{}).get('wikidata'))
    boxes=snapshot_game_boxes(wiki) if wiki else []
    if len(boxes)!=1 or (boxes[0].get('modes') or boxes[0].get('mode')) != '[[Role Playing Game]]' or proof.get('manualReview') is not True:
        return False
    raw='[[Role Playing Game]]'
    expected={'method':'literal-genre-in-mode-field-v1','sourceUrl':wiki['sourceUrl'],
        'sourceRevision':wiki['lastRevisionId'],'sourceSha256':wiki['revisionWikitextSha256'],
        'sourceField':'Infobox video game.modes','rawValue':raw,'fieldSha256':digest(raw),
        'classification':'genre-label-not-play-mode'}
    if claim!=expected or compact.get('reviewFile') not in {'scripts/console-metadata-reviews.json','scripts/console-expansion-3-metadata-reviews.json'}:
        return False
    if metadata_reviews is None:
        path=ROOT/compact['reviewFile'];metadata_reviews=read_json(path) if path.exists() else {}
    entries=[entry for entry in metadata_reviews.get('entries',[]) if entry.get('id')==game['id']]
    if metadata_reviews.get('version')!=1 or len(entries)!=1:
        return False
    ledger=entries[0];identity=compact.get('originalIdentity') or {};original=compact.get('originalFields') or {}
    stripped={key:value for key,value in proof.items() if key not in {'tag','modeScopeReview','reviewFile','reviewEntryId','reviewEntrySha256','sourceDescriptionSha256','manualReview'}}
    return bool(compact.get('entryId')==game['id'] and ledger.get('name')==identity.get('name')
        and ledger.get('year')==identity.get('year') and ledger.get('sourceDescriptionSha256')==digest(game.get('description') or '')
        and compact.get('sourceDescriptionSha256')==ledger['sourceDescriptionSha256']
        and 'modes' in original and ledger.get('expectedFields',{}).get('modes')==original['modes']
        and ledger.get('fields',{}).get('modes')==game.get('modes')
        and proof.get('reviewFile')==compact['reviewFile'] and proof.get('reviewEntryId')==game['id']
        and proof.get('reviewEntrySha256')==record_digest(ledger)
        and proof.get('sourceDescriptionSha256')==ledger['sourceDescriptionSha256']
        and sum(stripped==item for item in ledger.get('evidence',[]))==1)


def manual_mode_augmentation_valid(game, review, proof, metadata_reviews=None):
    """Only an applied, exact own-play review can add a missing Co-op mode."""
    augment = proof.get('manualModeAugmentation') or {}
    source = review.get('sourceIdentity') or {}
    compact = game.get('consoleMetadataReview') or {}
    if (augment.get('status') != 'exact-own-narrative-positive-mode' or proof.get('tag') != 'Co-op'
            or proof.get('modeScope') != 'same-product-narrative' or proof.get('manualReview') is not True
            or proof.get('metadataOnly') or proof.get('objectiveOnly')
            or proof.get('sourceKind') != 'wikipedia-gameplay' or proof.get('sourceUrl') != source.get('sourceUrl')
            or proof.get('sourceRevision') != source.get('sourceRevision')
            or proof.get('sourceSha256') != source.get('revisionWikitextSha256')
            or compact.get('reviewFile') not in {'scripts/console-metadata-reviews.json','scripts/console-expansion-3-metadata-reviews.json'}):
        return False
    if metadata_reviews is None:
        path = ROOT / compact['reviewFile']
        metadata_reviews = read_json(path) if path.exists() else {}
    entries = [entry for entry in metadata_reviews.get('entries', []) if entry.get('id') == game['id']]
    if metadata_reviews.get('version') != 1 or len(entries) != 1:
        return False
    ledger, identity = entries[0], compact.get('originalIdentity') or {}
    original_fields = compact.get('originalFields') or {}
    raw_proof = {key:value for key,value in proof.items() if key not in {
        'manualModeAugmentation','reviewFile','reviewEntryId','reviewEntrySha256','sourceDescriptionSha256','manualReview'}}
    if (compact.get('entryId') != game['id'] or ledger.get('name') != identity.get('name')
            or ledger.get('year') != identity.get('year') or ledger.get('sourceDescriptionSha256') != digest(game.get('description') or '')
            or compact.get('sourceDescriptionSha256') != ledger['sourceDescriptionSha256']
            or 'modes' not in original_fields or ledger.get('expectedFields',{}).get('modes') != original_fields['modes']
            or ledger.get('fields',{}).get('modes') != game.get('modes')
            or proof.get('reviewFile') != compact['reviewFile'] or proof.get('reviewEntryId') != game['id']
            or proof.get('reviewEntrySha256') != record_digest(ledger)
            or proof.get('sourceDescriptionSha256') != ledger['sourceDescriptionSha256']
            or sum(raw_proof == item for item in ledger.get('evidence',[])) != 1):
        return False
    wiki = frozen_article(source,game.get('externalIds',{}).get('wikidata'))
    boxes = [box for box in snapshot_game_boxes(wiki) if digest(box.get('modes') or box.get('mode') or '') == augment.get('selectedFieldSha256')] if wiki else []
    if len(boxes) != 1:
        return False
    from console_metadata_quality import PLATFORMS, source_passages
    raw_modes = boxes[0].get('modes') or boxes[0].get('mode')
    # Qualified/negative labels cannot be widened by the narrative exception.
    mode_text = PLATFORMS.plain_wikitext(raw_modes)
    labels = []
    for token in re.split(r'[,;/]',mode_text):
        if re.fullmatch(r'\s*single[- ]player\s*',token,re.I): labels.append('Singleplayer')
        elif re.fullmatch(r'\s*multi[- ]?player\s*',token,re.I): labels.append('Multiplayer')
        else: return False
    if (not labels or len(set(labels)) != len(labels) or augment.get('preservedModeLabels') != labels
            or not set(labels + ['Co-op']).issubset(game.get('modes') or [])
            or [item.get('tag') for item in review.get('modes',[]) if not item.get('manualModeAugmentation')] != labels):
        return False
    field = proof.get('sourceField') or proof.get('section')
    passages = [p for p in source_passages(wiki) if p['section'] == field and field != 'Introduction'
                and digest(p['text']) == proof.get('sourceTextSha256') == proof.get('sectionSha256')]
    if len(passages) != 1 or re.search(r'\b(?:plot|story|DLC|expansion|remake|remaster|versions?|editions?|ports?)\b',field,re.I):
        return False
    text,excerpt = passages[0]['text'],proof.get('excerpt') or ''
    start,end = proof.get('matchStart'),proof.get('matchEnd')
    if (not isinstance(start,int) or isinstance(start,bool) or not isinstance(end,int) or isinstance(end,bool)
            or not 0 <= start < end <= len(text) or text[start:end] != excerpt or not excerpt):
        return False
    sentence = next((m for m in re.finditer(r'[^.!?\n]+(?:[.!?]+|$)',text) if m.start() <= start < end <= m.end()),None)
    if not sentence:
        return False
    context = re.sub(r'\b(?:Xbox Live|System Link|a single console)\b','connection',sentence[0],flags=re.I)
    before,after = text.rfind('\n\n',0,sentence.start()),text.find('\n\n',sentence.end())
    paragraph = text[before+2 if before >= 0 else 0:after if after >= 0 else len(text)]
    return (not re.search(r'\b(?:DLC|expansions?|add[- ]?ons?|remakes?|remaster(?:ed)?|versions?|editions?|ports?|collections?)\b',paragraph,re.I)
        and not re.search(r'\b(?:not|no|never|without|cannot|can.t|could|would|may|only|exclusive(?:ly)?|unsupported|unavailable|unreleased|planned|cancelled|canceled|removed|discontinued|formerly|unlike|compared|similar|akin)\b',sentence[0],re.I)
        and not re.search(r'\b(?:Windows|macOS|Linux|PC|Wii|PlayStation|PS[1-5]|Xbox|Nintendo|Switch|Game Boy|GameCube|PSP|Vita|Dreamcast|Genesis|Saturn|Sega|SNES|NES|GBA|DS|3DS|iOS|Android|consoles?)\b',context,re.I)
        and bool(re.search(r'\b(?:co[- ]?op(?:erative(?:ly)?)?|cooperatively)\b',excerpt,re.I))
        and bool(re.search(r'\b(?:can|supports?|allows?|features?|includes?|offers?|is available)\b',sentence[0],re.I)))


def automatic_genre_context_errors(game, review):
    """Replay risky automatic snippets; a quoted analogy is not a genre."""
    candidates = [proof for proof in review.get('tagEvidence', [])
                  if str(proof.get('basis', '')).startswith('affirmative-explicit-phrase:')
                  and proof.get('tag') in {'Flight', 'Visual Novel'}]
    if not candidates:
        return []
    source = review.get('sourceIdentity', {})
    wiki = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
    if not wiki:
        return ['automatic genre proof lacks reproducible frozen context']
    from console_metadata_quality import source_passages
    passages = source_passages(wiki)
    errors = []
    for proof in candidates:
        matches = [passage for passage in passages if passage['section'] == proof.get('section')
                   and digest(passage['text']) == proof.get('sectionSha256')]
        if len(matches) != 1:
            errors.append('automatic genre proof lacks exact eligible section context')
            continue
        text = matches[0]['text']
        start, end = proof.get('matchStart'), proof.get('matchEnd')
        if (not isinstance(start, int) or isinstance(start, bool) or not isinstance(end, int) or isinstance(end, bool)
                or not 0 <= start < end <= len(text) or text[start:end] != proof.get('excerpt')):
            errors.append('automatic genre proof lacks exact source offsets')
            continue
        sentence = next((part for part in re.finditer(r'[^.!?\n]+(?:[.!?]+|$)', text)
                         if part.start() <= start < end <= part.end()), None)
        if sentence is None:
            errors.append('automatic genre proof lacks a complete source assertion')
            continue
        before, after = text[sentence.start():start], text[end:sentence.end()]
        analogy = proof['tag'] == 'Flight' and re.search(r'\bakin\s+to\b', before, re.I)
        presentation = proof['tag'] == 'Visual Novel' and re.match(
            r'[- ](?:style|styled)\s+(?:(?:short|voiced|animated|story|narrative|cinematic)\s+){0,3}'
            r'(?:dialogues?|cutscenes?|sequences?|interactions?|format|presentation)\b', after, re.I)
        if analogy or presentation:
            errors.append('automatic genre proof is a comparison or presentation analogy: ' + proof['tag'])
    return errors


def core_classification_errors(game, review):
    """Replay the exact platform-fighter leaf before accepting its parents."""
    tagged = [item for item in review.get('tagEvidence', [])
              if item.get('sourceClassification') or item.get('basis') == 'explicit-own-platform-fighter-classification']
    genre = review.get('associatedFields', {}).get('genre', {})
    declared = ('Platform Fighter' in game.get('tags', []) or 'Platform Fighter' in game.get('genres', [])
                or 'Platform Fighter' in genre.get('values', []))
    if not tagged and not declared:
        return []
    expected = {'Platform Fighter': ('classification', 'exact-source-classification'),
                'Platformer': ('parent', 'parent-of-platform-fighter'),
                'Fighting': ('parent', 'parent-of-platform-fighter')}
    if len(tagged) != 3 or {item.get('tag') for item in tagged} != set(expected):
        return ['core genre lacks its exact classification and parent proofs']
    source = review.get('sourceIdentity', {})
    wiki = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
    if not wiki:
        return ['core genre lacks reproducible frozen product context']
    from console_metadata_quality import field_values, select_product_infobox, source_passages
    box, _ = select_product_infobox(wiki, snapshot_game_boxes(wiki), game)
    if box is None:
        return ['core genre lacks an exact selected product infobox']
    passages = source_passages(wiki)
    for item in tagged:
        if (item.get('sourceClassification') != 'Platform Fighter'
                or (item.get('taxonomyRole'), item.get('taxonomyRelationship')) != expected[item['tag']]
                or item.get('basis') != 'explicit-own-platform-fighter-classification'
                or item.get('metadataOnly') or item.get('objectiveOnly')
                or item.get('sourceUrl') != source.get('sourceUrl')
                or item.get('sourceRevision') != source.get('sourceRevision')
                or item.get('sourceSha256') != source.get('revisionWikitextSha256')):
            return ['core genre has invalid classification or frozen-source binding']
        section = item.get('section')
        if section == 'Infobox video game.genre':
            raw = box.get('genre') or ''
            values, error = field_values(raw)
            text = '\n'.join(values)
            valid = (not error and item.get('sourceKind') == 'wikipedia-infobox-genre'
                     and item.get('fieldSha256') == digest(raw)
                     and item.get('excerpt') in values
                     and bool(re.fullmatch(r'platform (?:fighter|fighting game)', item.get('excerpt', ''), re.I)))
        else:
            matches = [part for part in passages if part['section'] == section
                       and digest(part['text']) == item.get('sectionSha256')
                       and not part.get('objectiveOnly') and not part.get('metadataOnly')]
            if section not in {'Introduction', 'Gameplay'} or len(matches) != 1:
                return ['core genre is outside eligible own-product classification scope']
            text = matches[0]['text']
            expected_kind = 'wikipedia-introduction' if section == 'Introduction' else 'wikipedia-gameplay'
            valid = item.get('sourceKind') == expected_kind
        start, end = item.get('matchStart'), item.get('matchEnd')
        if (not valid or item.get('sectionSha256') != digest(text)
                or not isinstance(start, int) or isinstance(start, bool)
                or not isinstance(end, int) or isinstance(end, bool)
                or not 0 <= start < end <= len(text) or text[start:end] != item.get('excerpt')):
            return ['core genre lacks exact selected-field or narrative offsets']
        if section != 'Infobox video game.genre':
            paragraph = next((part for part in re.finditer(r'[^\n]+', text)
                              if part.start() <= start < end <= part.end()), None)
            if paragraph is None:
                return ['core genre lacks a complete own-product assertion']
            assertion = re.match(r'^\s*' + re.escape(game['name']) + r'\s+(?:is|was)\s+(?:an?\s+)?'
                r'(?:(?:19|20)\d{2}\s+)?(?:crossover\s+)?platform (?:fighter|fighting game)\b(?![-\w])'
                r'(?=$|[,.;!?]|\s+(?:for|in which|that|with|where|featuring|developed|released|published)\b)', paragraph[0], re.I)
            if (not assertion or start != paragraph.start() + assertion.start()
                    or end != paragraph.start() + assertion.end()):
                return ['core genre is not a direct exact-own-title classification']
            tail = re.split(r'[.!?]\s|\n', paragraph[0][assertion.end():], maxsplit=1)[0]
            if re.search(r'\b(?:not|never|without|instead|rather|only|optional|modes?|mini[- ]?games?|sequels?|'
                         r'spin[- ]?offs?|follow[- ]?ups?|DLC|downloadable content|expansions?|add[- ]?ons?|standalone|'
                         r'remakes?|remaster(?:ed|s)?|enhanced|versions?|editions?|ports?|compilations?|collections?)\b', tail, re.I):
                return ['core genre classification is qualified to another product or optional mode']
    if (not game.get('tags') or game['tags'][0] != 'Platform Fighter'
            or not set(expected) <= set(game['tags'])
            or not game.get('genres') or game['genres'][0] != 'Platform Fighter'
            or not genre.get('values') or genre['values'][0] != 'Platform Fighter'):
        return ['proven core genre or its parents are missing from primary catalog metadata']
    return []


def archived_primary_release_valid(game, proof, metadata_reviews=None):
    """Replay an exact publisher release artifact and its applied field ledger."""
    try:
        compact = game.get('consoleMetadataReview') or {}
        if compact.get('reviewFile') not in {'scripts/console-metadata-reviews.json', 'scripts/console-expansion-3-metadata-reviews.json'}:
            return False
        if metadata_reviews is None:
            metadata_reviews = read_json(ROOT / compact['reviewFile'])
        entries = [entry for entry in metadata_reviews.get('entries', []) if entry.get('id') == game['id']]
        if metadata_reviews.get('version') != 1 or len(entries) != 1:
            return False
        ledger = entries[0]
        original = compact.get('originalIdentity') or {}
        raw_proof = {key: value for key, value in proof.items() if key not in {'reviewFile', 'entryId', 'checkedAt', 'reviewEntrySha256'}}
        if (proof.get('kind') != 'archived-primary-release-proof' or proof.get('metadataOnly') is not True
                or proof.get('field') != 'platforms' or not proof.get('basis')
                or compact.get('entryId') != game['id'] or ledger.get('name') != original.get('name')
                or ledger.get('year') != original.get('year') or 'platforms' not in compact.get('originalFields', {})
                or ledger.get('sourceDescriptionSha256') != digest(game.get('description') or '')
                or compact.get('sourceDescriptionSha256') != ledger.get('sourceDescriptionSha256')
                or ledger.get('expectedFields', {}).get('platforms') != compact['originalFields']['platforms']
                or ledger.get('fields', {}).get('platforms') != game.get('platforms')
                or proof.get('reviewFile') != compact['reviewFile'] or proof.get('entryId') != game['id']
                or proof.get('checkedAt') != (ledger.get('checkedAt') or metadata_reviews.get('checkedAt'))
                or proof.get('reviewEntrySha256') != record_digest(ledger)
                or sum(item == raw_proof for item in ledger.get('evidence', [])) != 1):
            return False
        artifact = proof['primaryReleaseArtifact']
        url = urlsplit(proof['sourceUrl'])
        source_id = digest(proof['sourceUrl'])[:24]
        observed = datetime.datetime.fromisoformat(artifact['fetchedAt'].replace('Z', '+00:00')).date()
        if (not public_url(proof['sourceUrl']) or url.port is not None or observed > AS_OF
                or artifact.get('sourceId') != source_id or artifact.get('sourceUrl') != proof['sourceUrl']
                or artifact.get('finalUrl') != proof['sourceUrl'] or artifact.get('extractionVersion') != 'visible-html-v2'
                or artifact.get('rawFile') != '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'):
            return False
        path = (ROOT / artifact['rawFile']).resolve()
        if not path.is_relative_to((ROOT / '.cache/console-expansion-3/supplemental/raw').resolve()):
            return False
        raw = path.read_bytes()
        from console_metadata_quality import extract_supplemental_html
        extracted = extract_supplemental_html(raw)
        if (hashlib.sha256(raw).hexdigest() != artifact.get('rawSha256')
                or digest(extracted['text']) != artifact.get('textSha256') or extracted['title'] != artifact.get('title')):
            return False
        text, title, dates, quotes = extracted['text'], game['name'], {}, []
        if url.hostname == 'www.nintendo.com' and url.path.startswith('/en-gb/Games/'):
            if title in extracted['headings'] and title in extracted['title']:
                for device in ['Wii', 'Wii U', 'New Nintendo 3DS']:
                    pattern = r'(?m)^Virtual Console \(' + re.escape(device) + r'\)\nSystem\n' + re.escape(device) + r'(?: \(European version\))?\nRelease date\n(\d{2}/\d{2}/\d{4})(?=\n|$)'
                    found = re.search(pattern, text)
                    if found:
                        dates[device] = datetime.datetime.strptime(found[1], '%d/%m/%Y').date().isoformat()
                        quotes.append(found[0])
                if not dates:
                    return False
                platforms, layout = list(dates), 'nintendo-own-title-virtual-console-cards'
            else:
                combined = title + ' & Four Swords'
                found = re.search(r'(?m)^' + re.escape(combined) + r'\nSystem: Game Boy Advance Release date: (\d{2}/\d{2}/\d{4})(?=\n|$)', text)
                relation = title + ' is the complete Super Nintendo classic in portable form.'
                if not found or combined not in extracted['headings'] or combined not in extracted['title'] or relation not in text:
                    return False
                dates = {'Game Boy Advance': datetime.datetime.strptime(found[1], '%d/%m/%Y').date().isoformat()}
                platforms, quotes, layout = ['Game Boy Advance'], [found[0], relation], 'nintendo-gba-explicit-included-original'
        elif url.hostname == 'www.nintendo.com' and url.path == '/us/store/products/super-nintendo-entertainment-system-nintendo-classics-switch/':
            found = re.search(r'(?ms)^Included games:\n(.+?)\nPick up and play\n', text)
            rows = [line for line in found[1].splitlines() if supplement_title_key(line) == supplement_title_key(title)] if found else []
            if len(rows) != 1 or '\nSystem\nNintendo Switch\n' not in text or 'Super Nintendo Entertainment System' not in extracted['title']:
                return False
            platforms, quotes, layout = ['Nintendo Switch'], [rows[0], 'System\nNintendo Switch'], 'nintendo-switch-current-included-original'
        elif url.hostname == 'en-americas-support.nintendo.com' and url.path.startswith('/app/answers/detail/'):
            heading = 'Which Games Are Included in the Super NES Classic Edition?'
            roster = text.split('\nGame List\n')
            if (heading not in extracted['headings'] or heading not in extracted['title'] or len(roster) != 2
                    or not text.startswith(heading + '\nSuper NES Classic Edition\n')
                    or not any(supplement_title_key(line) == supplement_title_key(title) for line in roster[1].splitlines())):
                return False
            platforms, quotes, layout = ['Super NES Classic Edition'], [heading, title], 'nintendo-classic-current-included-original'
        elif url.hostname == 'my.nintendo.com':
            import console_nintendo_reward_release_audit
            from types import SimpleNamespace
            expected = console_nintendo_reward_release_audit.expected(game, proof, raw, extracted, observed, SimpleNamespace(**globals()))
            return (expected is not None and artifact.get('releaseClaim') == expected
                    and proof.get('platforms') == expected['platforms']
                    and set(expected['platforms']).issubset(game.get('platforms', [])))
        elif url.hostname == 'www.xbox.com':
            import console_xbox_included_release_audit
            from types import SimpleNamespace
            expected = console_xbox_included_release_audit.expected(game, proof, artifact, extracted, SimpleNamespace(**globals()))
            return (expected is not None and artifact.get('releaseClaim') == expected
                    and proof.get('platforms') == expected['platforms']
                    and set(expected['platforms']).issubset(game.get('platforms', [])))
        elif url.hostname == 'blog.playstation.com':
            stamp = re.match(r'([A-Z][a-z]+ \d{1,2}, \d{4})', text)
            sections = list(re.finditer(r'(?m)^PS ?one Classics(?: for| [–—-])? PS3 / PSP(?=\n|$)', text))
            quote = None
            if sections:
                section = sections[0]
                start = section.end() + 1
                body = text[start:]
                if section[0] in extracted['headings']:
                    stops = [match.start() for label in extracted['headings']
                             for match in re.finditer(r'(?m)^' + re.escape(label) + r'(?=\n|$)', body)]
                    body = body[:min(stops)] if stops else body
                else:
                    body = body.split('\n', 1)[0]
                games = [match for match in re.finditer(r'(?m)^(.+?) \(\$\d+\.\d{2}\)(?=\n|$)', body)
                         if supplement_title_key(match[1]) == supplement_title_key(title) and supplement_title_key(title)]
                if len(games) == 1:
                    quote = text[section.start():start + games[0].end()]
            if not stamp or not quote or 'PlayStation Store Update' not in extracted['headings']:
                return False
            date = datetime.datetime.strptime(stamp[1], '%B %d, %Y').date().isoformat()
            dates = {'PlayStation 3': date, 'PSP': date}
            platforms, quotes, layout = ['PlayStation 3', 'PSP'], [stamp[1], quote], 'playstation-dated-psone-classic-download'
        else:
            return False
        expected = {'layout': layout, 'originalTitle': title, 'platforms': platforms, 'releaseDates': dates,
                    'observedAvailableOn': observed.isoformat(), 'quotes': quotes}
        return (artifact.get('releaseClaim') == expected and proof.get('platforms') == platforms
                and set(platforms).issubset(game.get('platforms', []))
                and all(game['year'] <= int(date[:4]) and datetime.date.fromisoformat(date) <= AS_OF for date in dates.values()))
    except (ValueError, KeyError, TypeError, OSError, AttributeError):
        return False


def verified_primary_wii_hardware(game, source, hardware, metadata_reviews=None):
    """Independently verify positive Wii release bytes for an auxiliary-only box."""
    try:
        if (game.get('platforms') != ['Wii'] or hardware.get('sourcePlatforms') != []
                or hardware.get('sourceConsolePlatforms') != [] or hardware.get('sourceNonConsolePlatforms') != []
                or hardware.get('sourceUnknownPlatforms') != [] or hardware.get('sourceAuxiliaryPlatforms') != ['WiiWare']
                or hardware.get('recordOnlyConsolePlatforms') != ['Wii']
                or hardware.get('reviewedRecordOnlyConsolePlatforms') != ['Wii']
                or hardware.get('unsupportedRecordOnlyConsolePlatforms') != []):
            return False
        wiki = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(wiki) if wiki else []
        if len(boxes) != 1:
            return False
        raw_field = boxes[0].get('platforms') or boxes[0].get('platform') or ''
        if not re.fullmatch(r'\s*(?:\[\[WiiWare\]\]|WiiWare)\s*', raw_field):
            return False
        selected_proofs = hardware.get('evidence', [])
        if len(selected_proofs) != 1 or selected_proofs[0].get('fieldSha256') != digest(raw_field):
            return False
        compact = game.get('consoleMetadataReview') or {}
        if compact.get('reviewFile') not in {'scripts/console-metadata-reviews.json', 'scripts/console-expansion-3-metadata-reviews.json'}:
            return False
        if metadata_reviews is None:
            metadata_reviews = read_json(ROOT / compact['reviewFile'])
        ledgers = [entry for entry in metadata_reviews.get('entries', []) if entry.get('id') == game['id']]
        if metadata_reviews.get('version') != 1 or len(ledgers) != 1:
            return False
        ledger = ledgers[0]
        identity = compact.get('originalIdentity') or {}
        if (compact.get('entryId') != game['id'] or ledger.get('name') != identity.get('name')
                or ledger.get('year') != identity.get('year')
                or ledger.get('sourceDescriptionSha256') != digest(game.get('description') or '')
                or compact.get('sourceDescriptionSha256') != ledger.get('sourceDescriptionSha256')
                or 'platforms' not in compact.get('originalFields', {})
                or ledger.get('expectedFields', {}).get('platforms') != compact['originalFields']['platforms']
                or ledger.get('fields', {}).get('platforms') != game['platforms']):
            return False
        proofs = (hardware.get('recordOnlyPlatformEvidence') or {}).get('Wii', [])
        if not proofs:
            return False
        from console_metadata_quality import extract_supplemental_html
        for proof in proofs:
            raw_proof = {key: value for key, value in proof.items() if key not in {'reviewFile', 'entryId', 'checkedAt', 'reviewEntrySha256'}}
            if (proof.get('kind') != 'primary-released-hardware-proof' or proof.get('metadataOnly') is not True
                    or proof.get('field') != 'platforms' or proof.get('platforms') != ['Wii'] or not proof.get('basis')
                    or proof.get('reviewFile') != compact['reviewFile'] or proof.get('entryId') != game['id']
                    or proof.get('checkedAt') != (ledger.get('checkedAt') or metadata_reviews.get('checkedAt'))
                    or proof.get('reviewEntrySha256') != record_digest(ledger)
                    or sum(item == raw_proof for item in ledger.get('evidence', [])) != 1):
                return False
            artifact = proof.get('primaryArtifact') or {}
            url = urlsplit(proof.get('sourceUrl', ''))
            source_id = digest(proof['sourceUrl'])[:24]
            if (not public_url(proof.get('sourceUrl')) or url.port is not None
                    or artifact.get('sourceUrl') != proof['sourceUrl'] or artifact.get('finalUrl') != proof['sourceUrl']
                    or artifact.get('sourceId') != source_id or artifact.get('extractionVersion') != 'visible-html-v2'
                    or artifact.get('rawFile') != '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'
                    or datetime.datetime.fromisoformat(artifact['fetchedAt'].replace('Z', '+00:00')).date() > AS_OF):
                return False
            path = (ROOT / artifact['rawFile']).resolve()
            if not path.is_relative_to((ROOT / '.cache/console-expansion-3/supplemental/raw').resolve()):
                return False
            raw = path.read_bytes()
            extracted = extract_supplemental_html(raw)
            if (hashlib.sha256(raw).hexdigest() != artifact.get('rawSha256')
                    or digest(extracted['text']) != artifact.get('textSha256') or extracted['title'] != artifact.get('title')):
                return False
            card = artifact['releaseCard']
            title, text = card['productTitle'], extracted['text']
            if url.hostname == 'www.nintendo.com' and url.path.startswith('/en-gb/Games/WiiWare/'):
                if title not in extracted['headings']:
                    return False
                found = re.search(r'(?m)^' + re.escape(title) + r'\nSystem: Wii Release date: (\d{2}/\d{2}/\d{4})(?=\n|$)', text)
                released = datetime.datetime.strptime(found[1], '%d/%m/%Y').date() if found else None
                layout = 'nintendo-title-system-release-card'
            elif url.hostname == 'www.konami.com' and url.path.startswith('/games/castlevania/'):
                found = re.match(re.escape(title) + r'\n[^\n]{1,180}\nRelease date[：:]([A-Z][a-z]{2} \d{1,2}, \d{4})\nPlatform[：:]Wii(?:®)? \(WiiWare\)(?=\n|$)', text)
                released = datetime.datetime.strptime(found[1], '%b %d, %Y').date() if found and title in extracted['title'] else None
                layout = 'konami-title-platform-release-card'
            elif url.hostname == 'www.nintendo.com' and url.path.startswith('/en-gb/News/') and extracted['headings']:
                found = re.search(r'(?m)^' + re.escape(extracted['headings'][0]) + r'\n(\d{2}/\d{2}/\d{4})\nThe following WiiWare releases will be available in the Wii Shop Channel from tomorrow:\n' + re.escape(title) + r'(?=\n|$)', text)
                released = datetime.datetime.strptime(found[1], '%d/%m/%Y').date() + datetime.timedelta(days=1) if found else None
                layout = 'nintendo-dated-wii-shop-release-roster'
            else:
                return False
            if (not released or released > AS_OF or released.year != game.get('year')
                    or card != {'layout': layout, 'productTitle': title, 'platform': 'Wii', 'releaseDate': released.isoformat(), 'quote': found[0]}):
                return False
            alias = artifact.get('reviewedTitleAlias')
            if supplement_title_key(title) == supplement_title_key(game['name']) and supplement_title_key(game['name']):
                if alias is not None:
                    return False
            elif not (alias and supplemental_regional_alias({'reviewedTitleAlias': alias, 'titleQuote': title}, game, 'manual-source-review', ROOT)):
                return False
        return True
    except (ValueError, KeyError, TypeError, OSError, AttributeError):
        return False


def collapsed_hardware_field_valid(raw, hardware):
    """Independently account for every displayed collapsed-list value."""
    import mwparserfromhell
    nodes = [node for node in mwparserfromhell.parse(raw).nodes if str(node).strip()]
    if (len(nodes) != 1 or not isinstance(nodes[0], mwparserfromhell.nodes.Template)
            or str(nodes[0].name).strip().casefold().replace('_', ' ') != 'collapsible list'):
        return False
    values = []
    for param in nodes[0].params:
        if param.showkey and str(param.name).strip().casefold() != 'title':
            return False
        values.append(str(param.value))
    platforms, channels = [], []
    def add(value):
        value = value.strip()
        if value.casefold() == 'wii virtual console':
            channels.append('Virtual Console'); return True
        parsed = classify_platforms([value])
        if parsed['unknownPlatforms'] or not parsed['reportedPlatforms']:
            return False
        platforms.extend(parsed['consolePlatforms'] + parsed['nonConsolePlatforms'])
        channels.extend(parsed['auxiliaryPlatforms'])
        return True
    for value in values:
        code = mwparserfromhell.parse(value)
        for link in list(code.filter_wikilinks()):
            if not add(str(link.title)) and (link.text is None or not add(str(link.text))):
                return False
            code.replace(link, '')
        for token in re.split(r'[,;\n]|<br\s*/?>', str(code), flags=re.I):
            token = token.strip(" *#'\t\r")
            if token and not add(token):
                return False
    return (hardware.get('sourcePlatforms') == list(dict.fromkeys(platforms))
        and hardware.get('sourceAuxiliaryPlatforms') == list(dict.fromkeys(channels))
        and hardware.get('sourceFieldError') is None)


def check_quality(game, review, metadata_reviews=None):
    errors = []
    identity = game["id"]
    prefix = identity + ": "
    if not review:
        return [prefix + "missing independent metadata quality review"]
    if (review.get("name") != game.get("name") or review.get("year") != game.get("year")
            or review.get("sourceDescriptionSha256") != digest(game.get("description") or "")):
        errors.append(prefix + "metadata quality identity/year/source-prose guard mismatch")
    quality = review.get("quality", {})
    if quality.get("readyForAuthoring") is not True or quality.get("holds"):
        errors.append(prefix + "unresolved metadata quality holds: " + ", ".join(quality.get("holds") or []))
    if review.get('reviewedGameplay', {}).get('status') != 'ready':
        errors.append(prefix + 'missing complete gameplay source review')
    source = review.get("sourceIdentity", {})
    errors += [prefix + message for message in title_presentation_identity_errors(game, source)]
    errors += [prefix + message for message in automatic_genre_context_errors(game, review)]
    errors += [prefix + message for message in core_classification_errors(game, review)]
    import console_faithful_core_audit
    from types import SimpleNamespace
    errors += console_faithful_core_audit.errors(game, review, metadata_reviews,
        SimpleNamespace(**globals()))
    qid = game.get("externalIds", {}).get("wikidata")
    errors += [prefix + message for message in eligibility_research_errors(game,source)]
    if (source.get("wikidata") != qid or not public_url(source.get("sourceUrl"))
            or not source.get("sourceRevision") or not HASH.fullmatch(source.get("revisionWikitextSha256", ""))):
        errors.append(prefix + "missing frozen exact-product quality source")
    hardware = review.get('sourceHardwareReview') or {}
    hardware_proof = hardware.get('evidence') or []
    if (hardware.get('status') == 'no-selected-source-contradiction'
            and any(re.match(r'\s*\{\{\s*collapsible[ _]list\b', item.get('excerpt', ''), re.I)
                    for item in hardware_proof)):
        wiki = frozen_article(source, qid)
        boxes = [box for box in snapshot_game_boxes(wiki) if any(
            digest(box.get('platforms') or box.get('platform') or '') == item.get('fieldSha256')
            for item in hardware_proof)] if wiki else []
        if (len(boxes) != 1 or not collapsed_hardware_field_valid(
                boxes[0].get('platforms') or boxes[0].get('platform') or '', hardware)):
            errors.append(prefix + 'collapsed hardware values lack complete independent raw-field accounting')
    primary_scoped = (hardware.get('status') == 'resolved-by-exact-snapshot-primary-review'
                      and verified_hardware_override(game, source, hardware))
    original_scoped = (hardware.get('status') == 'resolved-by-exact-original-product-scope-review'
                       and verified_original_product_scope(game,source,hardware,review_document=metadata_reviews))
    scoped = primary_scoped or original_scoped
    chronology = False
    import console_release_chronology_audit
    from types import SimpleNamespace
    chronology_context = SimpleNamespace(**globals())
    chronology_required = not primary_scoped and console_release_chronology_audit.required(game, source, chronology_context)
    if hardware.get('initialReleaseChronologyReview') or chronology_required:
        chronology = console_release_chronology_audit.valid(game, source, hardware, metadata_reviews, chronology_context)
        if not chronology:
            errors.append(prefix + 'digital-first retail-later chronology lacks exact independent release proof')
    import console_selected_scope_audit
    selected_play = any(str(item.get('section', '')).startswith('Selected original gameplay: ')
                        for item in review.get('eligibleSourceSections', [])) or any(
        str(item.get('sourceField') or item.get('section', '')).startswith('Selected original gameplay: ')
        for field in ('objectiveEvidence', 'playFacts', 'tagEvidence', 'modes') for item in review.get(field, []))
    if selected_play:
        errors += [prefix + message for message in console_selected_scope_audit.original_gameplay_errors(
            game, review, original_scoped, frozen_article(source, game.get('externalIds', {}).get('wikidata')))]
    if ((hardware.get('status') != 'no-selected-source-contradiction' and not scoped) or hardware.get('holds')
            or (not primary_scoped and (hardware.get('sourceReleaseStatus') is not None
                or (hardware.get('sourceInitialReleaseYear') != game.get('year') and not chronology)))
            or not hardware_proof or not all(valid_proof(item) and HASH.fullmatch(item.get('fieldSha256','')) for item in hardware_proof)):
        errors.append(prefix + 'missing or unresolved exact-product hardware/release assessment')
    claimed = classify_platforms(hardware.get('effectivePlatforms') if scoped else hardware.get('sourcePlatforms'))
    displayed = classify_platforms(game.get('platforms'))
    manual = hardware.get('recordOnlyPlatformEvidence') or {}
    supported_extras = {platform for platform,proofs in manual.items() if proofs and all(
        public_url(proof.get('sourceUrl')) and proof.get('basis')
        and (proof.get('kind') != 'archived-primary-release-proof' or archived_primary_release_valid(game, proof, metadata_reviews)) for proof in proofs)}
    primary_wii = verified_primary_wii_hardware(game, source, hardware, metadata_reviews) if not claimed['consolePlatforms'] else False
    if (claimed['nonConsolePlatforms'] or claimed['unknownPlatforms'] or (not claimed['consolePlatforms'] and not primary_wii)
            or set(claimed['consolePlatforms']) - set(displayed['consolePlatforms'])
            or set(displayed['consolePlatforms']) - set(claimed['consolePlatforms']) - supported_extras
            or (not scoped and (hardware.get('unsupportedRecordOnlyConsolePlatforms') or hardware.get('missingFromRecord')
                or hardware.get('sourceNonConsolePlatforms') or hardware.get('sourceFieldError')))):
        errors.append(prefix + 'displayed hardware lacks complete scoped release support')
    for label in ("objectiveEvidence", "modes"):
        if not review.get(label) or not all(valid_proof(item) for item in review[label]):
            errors.append(prefix + f"missing/invalid source-backed {label}")
    facts = review.get("playFacts", []) + review.get("tagEvidence", [])
    if not facts or not all(valid_proof(item) for item in facts):
        errors.append(prefix + "missing/invalid specific gameplay evidence")
    objective_sections = review.get('eligibleObjectiveSections', [])
    for proof in facts + review.get('modes', []):
        section = proof.get('sourceField') or proof.get('section', '')
        if (proof.get('sourceKind') == 'wikipedia-plot' or proof.get('objectiveOnly')
                or section.startswith('Plot: ')
                or any(item.get('section') == section and item.get('objectiveOnly')
                       for item in review.get('eligibleSourceSections', []))):
            errors.append(prefix + 'objective-only plot source cannot establish gameplay tags or modes')
            break
    if any(item.get('metadataOnly') for item in facts + review.get('objectiveEvidence',[]) + review.get('modes',[])):
        errors.append(prefix + 'metadata-only evidence cannot establish gameplay, objectives or modes')
    for proof in review.get('objectiveEvidence', []):
        section = proof.get('sourceField') or proof.get('section', '')
        if proof.get('sourceKind') == 'wikipedia-plot' or section.startswith('Plot: ') or proof.get('objectiveOnly'):
            if not any(item.get('section') == section and item.get('sourceKind') == 'wikipedia-plot'
                    and item.get('objectiveOnly') is True and item.get('sectionSha256') ==
                    (proof.get('sourceTextSha256') or proof.get('sectionSha256')) for item in objective_sections):
                errors.append(prefix + 'objective plot proof lacks exact eligible original-product section')
                break
    # Evidence must resolve to the declared frozen exact-product source, or to
    # an explicit additional source binding; unrelated URLs cannot establish it.
    bindings = [source, *review.get("additionalSourceIdentities", [])]
    supplemental_errors, supplemental = supplemental_source_errors(game, review)
    errors.extend(supplemental_errors)
    all_proof = facts + review.get("objectiveEvidence", []) + review.get("modes", []) + hardware_proof
    all_proof += [item for info in review.get("associatedFields", {}).values() for item in info.get("evidence", [])]
    for item in all_proof:
        if item.get('kind') == 'reviewed-company-display-parse':
            fields = [(field, info) for field, info in review.get('associatedFields', {}).items() if item in info.get('evidence', [])]
            if len(fields) != 1 or not company_display_parse_valid(game, source, *fields[0], item, metadata_reviews):
                errors.append(prefix + 'company display parse lacks exact applied field and presentation proof')
                break
            continue
        if item.get('kind') == 'original-product-genre-scope-review':
            if not original_genre_scope_valid(game,source,hardware,review.get('associatedFields',{}).get('genre',{}),item,metadata_reviews):
                errors.append(prefix+'original genre scope lacks complete applied partition and primary category proof')
                break
            continue
        if item.get('kind') == 'primary-product-company-field-review':
            fields=[(field,info) for field,info in review.get('associatedFields',{}).items() if item in info.get('evidence',[])]
            if len(fields)!=1 or not primary_company_override_valid(game,source,*fields[0],item,supplemental,metadata_reviews):
                errors.append(prefix+'primary company correction lacks exact applied original official credit')
                break
            continue
        if item.get('kind') == 'original-product-company-scope-review':
            fields = [(field,info) for field,info in review.get('associatedFields',{}).items() if item in info.get('evidence',[])]
            if len(fields) != 1 or not original_company_scope_valid(game,source,hardware,*fields[0],item,supplemental,metadata_reviews):
                errors.append(prefix + 'original company scope lacks complete applied partition and primary role proof')
                break
            continue
        if item.get('kind') == 'additional-platform-company-credit' or item.get('sourceKind') == 'supplemental-metadata-company-credit':
            fields = [(field,info) for field,info in review.get('associatedFields',{}).items() if item in info.get('evidence',[])]
            if len(fields) != 1 or not supplemental_company_credit_valid(game,source,*fields[0],item,supplemental,metadata_reviews):
                errors.append(prefix + 'supplemental company credit lacks exact applied official role/platform proof')
                break
            continue
        is_supplemental = (str(item.get('sourceKind','')).startswith('supplemental-')
                           or item.get('supplementalSourceId') or item.get('sourceAcquisitionId'))
        if is_supplemental:
            if not supplemental_proof_valid(item, supplemental, objective=item in review.get('objectiveEvidence',[])):
                errors.append(prefix + 'supplemental gameplay proof lacks exact approved acquisition/manifest scope')
                break
            continue
        if (item in facts + review.get('objectiveEvidence',[]) + review.get('modes',[])
                and item.get('sourceUrl') != source.get('sourceUrl')):
            errors.append(prefix + 'external gameplay/objective/mode source requires approved supplemental acquisition')
            break
        if not any(item.get("sourceUrl") == binding.get("sourceUrl")
                   and item.get("sourceRevision") == binding.get("sourceRevision")
                   and item.get("sourceSha256") == binding.get("revisionWikitextSha256") for binding in bindings):
            errors.append(prefix + "evidence is not bound to a declared frozen product source")
            break
    for mode in review.get("modes", []):
        if mode.get('nonModeSourceFieldReview') and not non_mode_source_field_valid(game,review,mode,metadata_reviews):
            errors.append(prefix+'non-mode field rejection lacks its exact source field and applied review')
        if mode.get('manualModeAugmentation') and not manual_mode_augmentation_valid(game, review, mode, metadata_reviews):
            errors.append(prefix + 'manual mode augmentation lacks exact applied own-narrative proof')
        if mode.get("tag") not in game.get("tags", []):
            errors.append(prefix + "supported play mode absent from catalog: " + str(mode.get("tag")))
    fields = review.get("associatedFields", {})
    for field in ("developer", "publisher", "franchise", "genre"):
        info = fields.get(field, {})
        values = info.get("values", [])
        if field in {"developer", "publisher", "genre"}:
            if not values or info.get("status") != "established":
                errors.append(prefix + f"{field} not source-established")
        elif info.get("status") not in {"established", "not-established"}:
            errors.append(prefix + "franchise unresolved rather than explicitly unestablished")
        if values and (not info.get("evidence") or not all(valid_proof(p) for p in info["evidence"])):
            errors.append(prefix + f"invalid {field} evidence")
        target = "genres" if field == "genre" else field
        if values and not game.get(target):
            errors.append(prefix + f"supported {field} absent from catalog")
        if field in {'developer','publisher','franchise'} and info.get('status') == 'established':
            if not values or game.get(target) != ', '.join(values):
                errors.append(prefix + f'displayed {field} differs from source-established values')
        elif field == 'franchise' and info.get('status') == 'not-established' and game.get('franchise'):
            errors.append(prefix + 'displayed franchise lacks source-established values')
    generic_tags, genres = genre_mappings(fields.get('genre', {}).get('values', []))
    proven_tags = {item.get('tag') for label in ('tagEvidence','modes') for item in review.get(label, [])}
    unsupported = set(game.get('tags') or []) - proven_tags - generic_tags
    if unsupported:
        errors.append(prefix + 'displayed gameplay tags lack exact source evidence: ' + ', '.join(sorted(unsupported)))
    unsupported_genres = set(game.get('genres') or []) - genres - generic_tags
    if unsupported_genres:
        errors.append(prefix + 'displayed genres differ from source genre equivalents: ' + ', '.join(sorted(unsupported_genres)))
    return errors


def title_presentation_identity_errors(game, source):
    """Independently replay newly supported literal title presentations."""
    selection = source.get('productSelection', '')
    if not str(selection).startswith('literal-title-presentation:'):
        return []
    data = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
    if not data:
        return ['title presentation lacks its exact frozen article']
    import mwparserfromhell
    from console_metadata_quality import PLATFORMS, display_prose, title_text, PRODUCT_SCOPE
    boxes = snapshot_game_boxes(data)
    raw_opening = re.split(r'(?m)^={2,6}', data['revisionWikitext'], maxsplit=1)[0]
    tree = mwparserfromhell.parse(raw_opening)
    for template in reversed(list(tree.filter_templates(recursive=True))):
        if str(template.name).strip().casefold().replace('_',' ') == 'nihongo3' and template.has('3'):
            tree.replace(template, str(template.get('3').value))
    intro = display_prose(str(tree))
    opening = intro.split('\n\n', 1)[0]
    expected = title_key(game['name'])
    page = re.sub(r'\s*\((?:(?:19|20)\d{2} )?(?:(?:Nintendo|Sega|Atari|PlayStation|Xbox)[^)]* )?video game\)\s*$', '', data.get('title',''))
    def year(box):
        values = re.findall(r'(?<!\d)(?:19\d{2}|20\d{2})(?!\d)', PLATFORMS.remove_refs(box.get('released') or box.get('release') or ''))
        return min(map(int,values)) if values else None
    valid = False
    if selection.endswith(':main-untitled-with-separate-named-sibling'):
        valid = (len(boxes) > 1 and title_key(page) == expected
            and not (boxes[0].get('title') or boxes[0].get('name'))
            and sum(not (box.get('title') or box.get('name')) for box in boxes) == 1
            and year(boxes[0]) == game.get('year')
            and re.match(r'\s*' + re.escape(game['name']) + r'(?=\W|$)', opening, re.I)
            and re.search(r'\bseparate\b[^.!?\n]{0,45}\btitle\b', opening, re.I)
            and all(title_text(box.get('title') or box.get('name') or '') for box in boxes[1:]))
    elif len(boxes) == 1 and year(boxes[0]) == game.get('year'):
        raw_title = PLATFORMS.remove_refs(boxes[0].get('title') or boxes[0].get('name') or '')
        raw_title = re.sub(r'\{\{\s*(?:break|br)\s*\}\}', '<br>', raw_title, flags=re.I)
        parts = [title_text(part).strip() for part in re.split(r'<br\s*/?>', raw_title, flags=re.I) if part.strip()]
        keys = [title_key(part) for part in parts]
        actual, opening_key = title_text(raw_title), title_key(opening)
        relation = re.search(r'\b(?:known|released|titled|named|called|marketed)\b[^.!?\n]{0,100}\b(?:as|in)\b', opening, re.I)
        if selection.endswith(':own-opening-shared-prefix-regional-labels'):
            labels=[title_text(part).strip() for part in raw_title.split(' / ')]
            if len(labels)==2 and ':' in labels[0] and ':' not in labels[1]:
                expanded=labels[0].split(':',1)[0]+': '+labels[1]
                valid=(title_key(labels[0])==expected and title_key(expanded)==title_key(page)
                    and re.match(r'\s*'+re.escape(expanded)+r'\s*\(known as\s+'+re.escape(game['name'])
                        +r'\s+for\s+[^)]{1,80}\)\s+is\s+',opening,re.I)
                    and not re.search(r'\b(?:remake|remaster|enhanced|expansion|DLC)\b',opening,re.I))
        elif selection.endswith(':own-opening-regional-labels'):
            gloss = (len(parts) == 2 and re.match(r'\s*'+re.escape(parts[0])+r'\s*\('+re.escape(parts[1])+r'\)\s+(?:is|was)\b', opening,re.I))
            valid = (len(parts) > 1 and all(keys) and expected in keys and title_key(page) in keys
                and all(key in opening_key for key in keys) and not PRODUCT_SCOPE.search(opening)
                and (relation or gloss))
        elif selection.endswith(':own-opening-paragraph-alias'):
            valid = (actual and expected in opening_key and title_key(actual) in opening_key and relation
                and not PRODUCT_SCOPE.search(opening) and re.match(r'\s*'+re.escape(actual)+r'(?=\W|$)',opening,re.I))
        elif selection.endswith(':explicit-regional-localization-same-mechanics'):
            valid = (actual and re.match(r'\s*'+re.escape(actual)+r'(?=\W|$)',intro,re.I)
                and re.search(r'\boriginally released\b[^.!?\n]{0,140}\bunder the title\s+'+re.escape(game['name'])+r'(?=\W|$)',intro[:2000],re.I)
                and re.search(r'\blocalized it as\s+'+re.escape(actual)+r'(?=\W|$)',intro[:2000],re.I)
                and re.search(r'\bgame mechanics were unaltered\b',intro[:2000],re.I))
    return [] if valid else ['literal title presentation or regional relationship does not reproduce']


def artwork_errors(game):
    prefix = game["id"] + ": "
    errors = []
    if not public_url(game.get("cover")):
        errors.append(prefix + "missing public artwork link")
    art = game.get("artworkSource", {})
    if not public_url(art.get("url") or art.get('sourceUrl')) or not public_url(art.get("fileUrl")) or not (art.get("rights") or art.get("license")):
        errors.append(prefix + "missing artwork file identity/rights attribution")
    return errors


def scoped_original_errors(game, wiki=None):
    """Reconstruct a declared original-product selection from the frozen article.

    Sibling remake fields, artwork and prose must never establish the original.
    The producer's declared hashes alone are insufficient without the snapshot.
    """
    selection = game.get('identityReview', {}).get('productSelection')
    other = game.get('platformReview', {}).get('productSelection')
    if selection is None and other is None:
        return []
    prefix = game['id'] + ': '
    if not isinstance(selection, dict) or selection != other:
        return [prefix + 'inconsistent scoped original-product selection']
    from console_metadata_quality import DEFAULT_CACHES, PRODUCT_SCOPE, source_passages, title_text
    import mwparserfromhell
    if wiki is None:
        qid = game.get('externalIds', {}).get('wikidata')
        for directory in reversed(DEFAULT_CACHES):
            path = directory / (str(qid) + '.json')
            if path.exists():
                candidate = read_json(path)
                if (candidate.get('lastRevisionId') == selection.get('revisionId')
                        and candidate.get('revisionWikitextSha256') == selection.get('sourceSha256')):
                    wiki = candidate
                    break
    if not wiki:
        return [prefix + 'scoped original-product frozen article unavailable']
    raw = wiki.get('revisionWikitext', '')
    if (wiki.get('wikidataId') != game.get('externalIds', {}).get('wikidata')
            or selection.get('kind') != 'main-article-original'
            or selection.get('sourceUrl') != wiki.get('sourceUrl')
            or selection.get('revisionId') != wiki.get('lastRevisionId')
            or not raw or selection.get('sourceSha256') != digest(raw)):
        return [prefix + 'scoped original-product source identity/hash mismatch']
    # Parse the actual template tree independently of the importer selector.
    from console_metadata_quality import PLATFORMS
    boxes = []
    for template in mwparserfromhell.parse(PLATFORMS.remove_refs(raw)).filter_templates(recursive=True):
        name = str(template.name).strip().casefold().replace('_', ' ')
        if name in {'infobox video game', 'infobox vg', 'infobox videogame'}:
            boxes.append({str(param.name).strip().lower(): str(param.value).strip() for param in template.params})
    index = selection.get('selectedInfoboxIndex')
    if (not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < len(boxes)
            or len(boxes) < 2 or selection.get('infoboxCount') != len(boxes)):
        return [prefix + 'scoped original-product infobox index/count mismatch']
    selected = boxes[index]
    box_hash = lambda box: digest(json.dumps(box, sort_keys=True, ensure_ascii=False))
    if (selection.get('selectedInfoboxSha256') != box_hash(selected)
            or selection.get('excludedInfoboxSha256') != [box_hash(box) for i,box in enumerate(boxes) if i != index]):
        return [prefix + 'scoped original-product raw infobox hash mismatch']
    canonical = re.sub(r'\s*\((?:(?:19|20)\d{2} )?(?:(?:Nintendo|Sega|Atari|PlayStation|Xbox)[^)]* )?video game\)\s*$', '', wiki.get('title', ''))
    title = title_text(selected.get('title') or selected.get('name') or '')
    passages = source_passages(wiki)
    intro = passages[0]['text']
    # Punctuation within a canonical title ("Start the Party!", "Dr.")
    # cannot terminate the article's first assertion about that same product.
    named = re.match(r'\s*' + re.escape(canonical) + r'(?=\s*(?:\(|,|is\b|was\b))', intro, re.I) if canonical else None
    assertion_start = named.end() if named else 0
    end = re.search(r'(?<=[.!?])\s+', intro[assertion_start:])
    first = intro[:assertion_start + end.start()] if end else intro
    opening = named or re.match(r'\s*(?:is|was)\s+(?:an?\s+)?(?:19|20)\d{2}\b', first, re.I)
    year = re.search(r'\b(?:is|was)\s+(?:an?\s+)?(19\d{2}|20\d{2})\b', first[:650])
    box_years = [int(value) for value in re.findall(r'(?<!\d)(?:19\d{2}|20\d{2})(?!\d)', selected.get('released') or selected.get('release') or '')]
    if (not opening or not year or int(year[1]) != game.get('year') or not box_years
            or min(box_years) != game.get('year') or PRODUCT_SCOPE.search(first)
            or not title_key(canonical) or title_key(canonical) != title_key(title)
            or title_key(game.get('name','')) != title_key(canonical)
            or selection.get('canonicalTitle') != canonical
            or selection.get('mainIntroductionYear') != game.get('year')
            or selection.get('introductionSha256') != digest(intro)
            or re.search(r'\b(?:remake|remaster(?:ed)?|definitive|enhanced|HD|deluxe|ultimate|complete edition)\b', title, re.I)):
        return [prefix + 'scoped selection is not the exact main-article original']
    # Require the selected box's own illustration, never a page thumbnail
    # silently borrowed from a later edition.
    image_field = selected.get('image') or ''
    image = title_text(image_field)
    image = re.sub(r'^(?:File|Image):', '', image, flags=re.I).strip()
    file_url = game.get('artworkSource', {}).get('fileUrl', '')
    filename = re.sub(r'^(?:File|Image):', '', unquote(file_url.rsplit('/',1)[-1]), flags=re.I)
    normalize_file = lambda value: unicodedata.normalize('NFC', value.replace('_',' ')).strip()
    if (not image or not filename or normalize_file(image) != normalize_file(filename)
            or selection.get('selectedArtworkFileUrl') != file_url
            or selection.get('imageField') != image_field
            or selection.get('imageFieldSha256') != digest(image_field)):
        return [prefix + 'scoped original-product artwork is not its own infobox file']
    sibling_titles = [title_text(box.get('title') or box.get('name') or '') for i,box in enumerate(boxes) if i != index]
    retained, excluded, narrative = [], [], []
    for passage in passages:
        own = []
        for paragraph in re.split(r'\n\s*\n', passage['text']):
            if not paragraph.strip():
                continue
            item = {'section':passage['section'],'sha256':digest(paragraph)}
            if PRODUCT_SCOPE.search(paragraph) or any(sibling and title_key(sibling) != title_key(canonical)
                    and re.search(r'(?<!\w)' + re.escape(sibling) + r'(?!\w)', paragraph, re.I) for sibling in sibling_titles):
                excluded.append(item)
            else:
                retained.append(item)
                own.append(paragraph)
        if own:
            narrative.append({'section':passage['section'],'text':'\n\n'.join(own)})
    description = '\n\n'.join((('[' + item['section'] + ']\n') if item['section'] != 'Introduction' else '') + item['text'] for item in narrative)
    scope = selection.get('narrative') or {}
    if (not narrative or narrative[0]['section'] != 'Introduction' or not narrative[0]['text'].startswith(first)
            or game.get('description') != description
            or scope.get('selectedTextSha256') != digest(description)
            or scope.get('sourceTextSha256') != wiki.get('sourceTextSha256')
            or scope.get('retainedParagraphs') != retained or scope.get('excludedParagraphs') != excluded):
        return [prefix + 'scoped original-product narrative includes unselected or changed prose']
    release_field = selected.get('released') or selected.get('release') or ''
    if any(proof.get('sourceUrl') != wiki.get('sourceUrl') or proof.get('revisionId') != wiki.get('lastRevisionId')
           or proof.get('sourceSha256') != digest(raw) or proof.get('releaseFieldSha256') != digest(release_field)
           for proof in game.get('platformReview',{}).get('releaseEvidence',[])):
        return [prefix + 'scoped original-product release proof uses a sibling source field']
    return []


def grouped_release_errors(game, proof):
    """Replay explicit shared-date label spans without borrowing a later port."""
    scopes = proof.get('releaseScope')
    if scopes is None:
        return []
    source = {'sourceUrl': proof.get('sourceUrl'), 'sourceRevision': proof.get('revisionId'),
              'revisionWikitextSha256': proof.get('sourceSha256')}
    wiki = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
    boxes = snapshot_game_boxes(wiki) if wiki else []
    fields = [box.get('released') or box.get('release') or '' for box in boxes
              if digest(box.get('released') or box.get('release') or '') == proof.get('releaseFieldSha256')]
    valid = bool(isinstance(scopes, list) and scopes and len(fields) == 1)
    for scope in scopes if isinstance(scopes, list) else []:
        raw = fields[0] if fields else ''
        start, end = scope.get('start'), scope.get('end')
        if (not isinstance(start, int) or isinstance(start, bool) or not isinstance(end, int) or isinstance(end, bool)
                or not 0 <= start < end <= len(raw) or raw[start:end] != scope.get('text')
                or digest(raw[start:end]) != scope.get('sha256') or not scope.get('basis')):
            valid = False
            continue
        text, claimed = raw[start:end], scope.get('headers')
        headers = list(re.finditer(r"'{3,}([^'\n]+)'{3,}", text))
        if not isinstance(claimed, list) or len(claimed) < 2 or len(headers) < len(claimed):
            valid = False
            continue
        headers = headers[:len(claimed)]
        supported = set()
        for i, header in enumerate(headers):
            cls = classify_platforms([re.sub(r'\[\[(?:[^]|]+\|)?([^]]+)\]\]', r'\1', header[1]).strip()])
            if header[1] != claimed[i] or cls['status'] != 'reported-console-only':
                valid = False
            supported.update(cls['consolePlatforms'])
            if i:
                gap = text[headers[i-1].end():header.start()]
                connector = re.sub(r'<br\s*/?>', '', gap, flags=re.I)
                if (not re.fullmatch(r'(?:\s|[,/&;+*]|&amp;|\band\b|<br\s*/?>)*', gap, re.I)
                        or not re.search(r'[,/&+]|\band\b', connector, re.I)):
                    valid = False
        if (headers[0].start() != 0 or supported != set(scope.get('platforms') or [])
                or proof.get('platform') not in supported):
            valid = False
        # The claimed positive date must occur after every grouped label in
        # this exact source span; an earlier/later product date cannot qualify.
        tail = text[headers[-1].end():]
        try:
            value, precision = proof['releaseDate'], proof['precision']
            if precision == 'day':
                date = datetime.date.fromisoformat(value)
                expressions = [rf'\b{date.year}[|/-]0?{date.month}[|/-]0?{date.day}\b',
                    rf'\b{date.strftime("%B")}\s+0?{date.day},?\s+{date.year}\b',
                    rf'\b0?{date.day}\s+{date.strftime("%B")}\s+{date.year}\b']
            elif precision == 'month':
                date = datetime.date.fromisoformat(value + '-01')
                expressions = [rf'\b{date.year}[|/-]0?{date.month}(?!\d)', rf'\b{date.strftime("%B")}\s+{date.year}\b']
            elif precision == 'year':
                expressions = [rf'(?<!\d){int(value)}(?!\d)']
            else:
                raise ValueError('unknown date precision')
            if not any(re.search(pattern, tail, re.I) for pattern in expressions):
                valid = False
        except (KeyError, TypeError, ValueError):
            valid = False
    return [] if valid else [game['id'] + ': invalid shared-date hardware source span: ' + str(proof.get('platform'))]


def release_errors(game):
    """Check independently declared positive identity/year/hardware evidence."""
    errors, years = [], []
    prefix = game["id"] + ": "
    identity, year = game.get("identityReview", {}), game.get("yearReview", {})
    for label, review in (("identity", identity), ("year", year)):
        if (not public_url(review.get("sourceUrl")) or not review.get("revisionId")
                or not HASH.fullmatch(review.get("sourceSha256", "")) or not review.get("basis")):
            errors.append(prefix + f"missing positive {label} source review")
    if identity.get("name") != game.get("name") or year.get("year") != game.get("year"):
        errors.append(prefix + "positive identity/year review does not match displayed product")
    proofs = game.get("platformReview", {}).get("releaseEvidence", [])
    platforms = [item.get("platform") for item in proofs]
    if len(set(platforms)) != len(platforms) or set(platforms) != set(game.get("platforms", [])):
        errors.append(prefix + "missing/duplicate positive released-platform proof")
    for proof in proofs:
        errors.extend(grouped_release_errors(game, proof))
        try:
            value, precision = proof["releaseDate"], proof["precision"]
            if precision == "day":
                start = end = datetime.date.fromisoformat(value)
            elif precision == "month":
                start = datetime.date.fromisoformat(value + "-01")
                end = start.replace(day=calendar.monthrange(start.year, start.month)[1])
            elif precision == "year":
                start, end = datetime.date(int(value), 1, 1), datetime.date(int(value), 12, 31)
            else:
                raise ValueError("unknown precision")
            if (end > AS_OF or start.year < HARDWARE_YEARS.get(proof.get("platform"), 1947)
                    or start < HARDWARE_EARLIEST_DATES.get(proof.get("platform"), datetime.date.min)):
                raise ValueError("future or predates hardware")
            years.append(start.year)
            if (not public_url(proof.get("sourceUrl")) or not proof.get("revisionId")
                    or not HASH.fullmatch(proof.get("sourceSha256", ""))
                    or not HASH.fullmatch(proof.get("releaseFieldSha256", "")) or not proof.get("basis")):
                raise ValueError("missing frozen scoped release source")
        except (KeyError, TypeError, ValueError):
            errors.append(prefix + "invalid or future scoped hardware release evidence: " + str(proof.get("platform")))
    if years and min(years) != game.get("year"):
        errors.append(prefix + "first source release year conflicts with display year")
    errors.extend(scoped_original_errors(game))
    return errors


def audit_cohort(catalog, baseline, quality_entries, authored=(), prior_authored=(),
                 approved_updates=(), minimum=5000, checked_year=2026, authored_corrections=()):
    errors = []
    current = index(catalog, "id", "catalog", errors)
    old = index(baseline, "id", "baseline", errors)
    qualities = index(quality_entries, "gameId", "metadata quality", errors)
    descriptions = index(authored, "id", "authored descriptions", errors)
    before_descriptions = index(prior_authored, "id", "baseline authored descriptions", errors)
    preservation, approved = preservation_errors(old, current, approved_updates)
    errors.extend(preservation)
    preservation, corrected_descriptions = authored_preservation_errors(
        before_descriptions, descriptions, authored_corrections, current)
    errors.extend(preservation)
    added = [game for game in catalog if game.get("id") not in old]
    added_ids = {game['id'] for game in added}
    selected = [game for game in catalog if game.get('id') in added_ids
                or (isinstance(game.get('metadataQuality'), dict) and game['metadataQuality'].get('status') == 'ready')]
    for game in selected:
        if not metadata_ready(game):
            errors.append(game['id'] + ': compact metadata quality identity/source-prose guard mismatch')
        metadata_document = approved_updates if isinstance(approved_updates,dict) else {"version":1,"entries":list(approved_updates)}
        errors.extend(check_quality(game, qualities.get(game["id"]),metadata_document if metadata_document.get("entries") else None))
        errors.extend(artwork_errors(game))
    qids, slugs, titles = {}, {}, {}
    for game in catalog:
        for label, value, seen in (("Wikidata identity", game.get("externalIds", {}).get("wikidata"), qids),
                                   ("IGDB slug", game.get("externalIds", {}).get("igdbSlug"), slugs),
                                   ("normalized title/year", (title_key(game.get("name", "")), game.get("year")), titles)):
            if value and value in seen and (game.get("id") not in old or seen[value] not in old):
                errors.append(f"New duplicate {label}: {game.get('id')} and {seen[value]}")
            seen[value] = game.get("id")
    for game in added:
        prefix = game["id"] + ": "
        qid = game.get("externalIds", {}).get("wikidata")
        errors.extend(release_errors(game))
        if not re.fullmatch(r"Q[1-9][0-9]*", qid or "") or game["id"] != "wikidata-" + str(qid):
            errors.append(prefix + "new record lacks stable exact Wikidata identity")
        if not title_key(game.get("name", "")):
            errors.append(prefix + "empty title identity")
        if game.get("steamId") or game.get("externalIds", {}).get("steam"):
            errors.append(prefix + "new console-only record has Steam identity")
        classification = classify_platforms(game.get("platforms"))
        if (classify_game(game)['status'] != 'reported-console-only' or classification["auxiliaryPlatforms"]
                or game.get("platforms") != classification["consolePlatforms"]):
            errors.append(prefix + "noncanonical, duplicate, absent or non-console display hardware")
        if not isinstance(game.get("year"), int) or not 1947 <= game["year"] <= checked_year:
            errors.append(prefix + "invalid/released-in-future year")
        for field in ("positive", "negative", "reviewCount", "rating"):
            if field not in game or game[field] is not None:
                errors.append(prefix + f"new non-Steam record must explicitly retain null {field}")
        if not game.get("genres") or not game.get("tags") or not game.get("developer") or not game.get("publisher"):
            errors.append(prefix + "missing required gameplay/associated fields")
        if classification["status"] != "reported-console-only":
            errors.extend(artwork_errors(game))
        prose = game.get("descriptionSource", {})
        if (not game.get("description") or not public_url(prose.get("url")) or not prose.get("revisionId")
                or not prose.get("license") or not public_url(prose.get("licenseUrl"))):
            errors.append(prefix + "missing licensed frozen narrative source")
        platform = game.get("platformReview", {})
        info = platform.get("infobox", {})
        claims = platform.get("sourcePlatformClassification", {})
        if (not public_url(platform.get("sourceUrl")) or not platform.get("revisionId") or not info.get("found")
                or not info.get("raw") or info.get("pcOrMobileIndicators") != []
                or platform.get("articlePortIndicators") != [] or claims.get("nonConsoleIndicators") != []
                or claims.get("unresolvedPlatformTokens") != []):
            errors.append(prefix + "missing/conflicting exact-product platform/port evidence")
        if game["id"] not in descriptions:
            errors.append(prefix + "missing authored discovery description")
    coverage = coverage_summary(catalog)
    if coverage["metadataReadyConsoleCount"] < minimum:
        errors.append(f"Metadata-ready source-reported console-only count {coverage['metadataReadyConsoleCount']} below target {minimum}")
    return {"passed": not errors, "catalogCount": len(catalog), "baselineCount": len(old),
            "addedRecords": len(added), "approvedBaselineMetadataChanges": approved,
            "metadataQualityReviewedConsoleCount": sum(game["id"] in qualities and classify_game(game)['status'] == 'reported-console-only' for game in selected),
            "existingConsoleRecordsPendingQuality": [identity for identity in coverage['pendingConsoleMetadataReviewIds'] if identity in old],
            "preservedAuthoredDescriptions": len(before_descriptions) - len(corrected_descriptions),
            "approvedAuthoredIdentityCorrections": corrected_descriptions, "consoleCoverage": coverage,
            "errorCount": len(errors), "errors": errors,
            "limits": "Checks exact preservation and declared source-bound metadata evidence. An infobox's omission of PC/mobile/arcade is not independently verified exclusivity; publisher collections and mixed editions require separate source review."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=ROOT / "dist/data/games.json.gz")
    parser.add_argument("--baseline", type=Path, default=ROOT / ".cache/console-expansion-3/baseline/games.json.gz")
    parser.add_argument("--quality-report", type=Path, action="append", required=True)
    parser.add_argument("--approved-baseline-updates", type=Path)
    parser.add_argument("--authored-corrections", type=Path, default=ROOT / "scripts/console-description-corrections.json")
    parser.add_argument("--description-baseline", type=Path, default=ROOT / ".cache/console-expansion-3/baseline/descriptions.jsonl.gz")
    parser.add_argument("--min-console-only", type=int, default=5000)
    parser.add_argument("--output", type=Path, default=ROOT / ".cache/console-expansion-3/release-audit.json")
    args = parser.parse_args()
    entries = [entry for path in args.quality_report for entry in read_json(path)["entries"]]
    updates = read_json(args.approved_baseline_updates) if args.approved_baseline_updates else []
    corrections = read_json(args.authored_corrections) if args.authored_corrections.exists() else []
    report = audit_cohort(read_json(args.catalog), read_json(args.baseline), entries,
                          read_jsonl(sorted((ROOT / "scripts/discovery-descriptions").glob("*.jsonl"))),
                          read_jsonl([args.description_baseline]), updates, args.min_console_only,
                          authored_corrections=corrections)
    report.update(catalogSha256=hashlib.sha256(args.catalog.read_bytes()).hexdigest(),
                  baselineSha256=hashlib.sha256(args.baseline.read_bytes()).hexdigest())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("passed", "catalogCount", "addedRecords", "errorCount")}, indent=2))
    for error in report["errors"][:20]:
        print(error)
    raise SystemExit(not report["passed"])


if __name__ == "__main__":
    main()
