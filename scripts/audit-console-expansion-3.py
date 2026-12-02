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
from html import unescape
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
    from console_nba_original_sources import hardware_quote as nba_original_hardware
    if nba_original_hardware(quote, platform, title, source_url):
        return True
    from console_konami_football_sources import hardware_quote as konami_football_hardware
    from console_metal_max_scope import source_hardware as metal_max_hardware
    from console_puyo_puyon_scope import source_hardware as puyo_puyon_hardware
    from console_azure_dreams_sources import konami_compatibility as azure_hardware
    from console_ys_mask_of_sun import manual_hardware as ys_manual_hardware
    from console_tengai_makyo_ii import source_hardware as tengai_ii_hardware
    from console_robopon_profile import publisher_hardware as robopon_hardware
    from console_somari_release import review_hardware as somari_hardware
    from console_super_robot_wars_profiles import hardware_quote as robot_wars_hardware
    from console_f1_hero_md_profile import hardware_quote as f1_hero_hardware
    from console_game_boy_packages import package_hardware
    from console_licensed_adaptations import aguri_manual_hardware, edition_printed_hardware
    if (konami_football_hardware(quote, platform, title, source_url)
            or metal_max_hardware(quote, platform, title, source_url)
            or puyo_puyon_hardware(quote, platform, title, source_url)
            or azure_hardware(quote, platform, title, source_url)
            or ys_manual_hardware(quote, platform, title, source_url)
            or tengai_ii_hardware(quote, platform, title, source_url)
            or robopon_hardware(quote, platform, title, source_url)
            or somari_hardware(quote, platform, title, source_url)
            or robot_wars_hardware(quote, platform, title, source_url)
            or f1_hero_hardware(quote, platform, title, source_url)
            or package_hardware(quote, platform, title, source_url)):
        return True
    if aguri_manual_hardware(quote, platform, title, source_url) or edition_printed_hardware(quote, platform, title, source_url):
        return True
    from console_armorines_variants import typed_hardware_quote
    from console_bass_rush_sources import hardware_quote as bass_rush_hardware
    from console_ssx3_sources import manual_hardware_quote as ssx3_hardware
    from console_transformers_prime_sources import developer_platform as transformers_hardware
    from console_goemon_original_scope import playstation_hardware as goemon_hardware
    from console_shiren_gb2_scope import system_hardware as shiren_gb2_hardware
    from console_carrot_patch_release import review_hardware as carrot_patch_hardware
    from console_licensed_adaptations import legends_guide_hardware, wwf_manual_hardware
    from console_licensed_print_variants import dragon_master_playthrough_hardware, jackass_ds_review_hardware
    from console_steel_cage_scope import hardware_quote as steel_cage_hardware
    from console_ferrari_flintstones_variants import original_hardware as ferrari_flintstones_hardware
    from console_thq_adaptations import monsters_booklet_hardware
    if wwf_manual_hardware(quote, platform, title, source_url) or steel_cage_hardware(quote, platform, title, source_url):
        return True
    if jackass_ds_review_hardware(quote, platform, title, source_url):
        return True
    if dragon_master_playthrough_hardware(quote, platform, title, source_url):
        return True
    if monsters_booklet_hardware(title, source_url, platform, quote, visually_reviewed_manual):
        return True
    if typed_hardware_quote(title, source_url, platform, quote, visually_reviewed_manual):
        return True
    if ssx3_hardware(quote, platform, title, source_url, visually_reviewed_manual):
        return True
    if bass_rush_hardware(quote, platform, title, source_url, visually_reviewed_manual):
        return True
    if transformers_hardware(quote, platform, title, source_url):
        return True
    if goemon_hardware(quote, platform, title, source_url):
        return True
    if shiren_gb2_hardware(quote, platform, title, source_url):
        return True
    if ferrari_flintstones_hardware(title, source_url, platform, quote):
        return True
    if carrot_patch_hardware(quote, platform, title, source_url):
        return True
    if legends_guide_hardware(quote, platform, title, source_url):
        return True
    """Own-product device evidence, with bounded display conventions."""
    from console_coverage import _CONSOLE_ALIASES
    from console_formula_one_06_reviews import original_review_hardware
    import console_fu_un_bakumatsu as bakumatsu
    if source_url in {bakumatsu.PS3_URL, bakumatsu.PS2_EVENT, bakumatsu.PSP_MANUAL}:
        return bakumatsu.source_hardware(source_url, platform, title, quote)
    from console_spirou_robot_invasion import REVIEW as spirou_review, review_hardware as spirou_hardware
    if source_url == spirou_review:
        return spirou_hardware(quote, platform, title, source_url)
    from console_literal_title_alias import (A_RANK_THUNDER_REVIEW, COBRA_MEGA_CD, COBRA_PC_ENGINE, EVANDER_BOXING_REVIEWS,
                                             GENJIN_LAND_REVIEW, a_rank_thunder_review_hardware,
                                             cobra_review_hardware, evander_boxing_review_hardware, genjin_land_review_hardware)
    if source_url == GENJIN_LAND_REVIEW:
        return genjin_land_review_hardware(quote, platform, title, source_url)
    if source_url == A_RANK_THUNDER_REVIEW:
        return a_rank_thunder_review_hardware(quote, platform, title, source_url)
    if source_url in EVANDER_BOXING_REVIEWS:
        return evander_boxing_review_hardware(quote, platform, title, source_url)
    if source_url in {COBRA_PC_ENGINE, COBRA_MEGA_CD}:
        return cobra_review_hardware(quote, platform, title, source_url)
    import console_yakochu_sources as yakochu
    if source_url in {yakochu.SFC_URL, yakochu.GBC_URL}:
        return yakochu.exact_hardware(quote, platform, title, source_url)
    import console_motoko_credits as motoko
    if source_url in {motoko.WALKTHROUGH_URL, motoko.FIRSTHAND_URL}:
        return motoko.exact_review_hardware(quote, platform, title, source_url)
    if source_url == ('https://web.archive.org/web/20010304004041id_/'
                      'http://www.dailyradar.com/reviews/game_review_1191.html'):
        return (platform == 'Game Boy Color' and title == 'Test Drive 2001'
                and quote == ("Of the proliferation of racing games for the GBC, there are those that raise the bar a notch, "
                              "and those that fall flat. And then there's Test Drive 2001."))
    if re.search(r'\b(?:not|unreleased|cancelled|canceled|planned|upcoming)\b|非対応|未発売|発売予定|中止',quote,re.I):
        return False
    if original_review_hardware(quote, platform, title, source_url):
        return True
    clean = re.sub(r'[®™]|\((?:R|TM)\)', '', quote, flags=re.I)
    if (platform == 'Nintendo 3DS' and re.fullmatch(r'Testé par\s*\n[^\n]{1,60}\s+sur\s*\n3DS', clean)
            or platform == 'Nintendo DS' and re.fullmatch(r'プレイ人数：[０-９0-9]+人\s*（DSワイヤレスプレイ時※：[０-９0-9]+人）', clean)
            or platform == 'Wii' and re.fullmatch(r'(?:プレイヤーは右手にWiiリモコンを持って、\s*画面に映し出されるダンサーの振りつけと同じように、'
                                                  r'|Wiiリモコンを右手に持って、音楽に合わせて画面の「お手本」と同じように身体を動かすだけで、'
                                                  r'誰もが簡単にアーティストになりきってダンスが楽しめます。)', clean)
            or platform == 'Game Boy Advance' and re.search(r'\bturn off the GBA and start all over again\b', clean)
            or platform == 'SNES' and re.search(r'\bThis Super Famicom cart(?:ridge)?\s+transports you to\b', clean)
            or platform == 'PSP' and re.search(r'\bleave in your PSP and play at any time\b', clean)
            or platform == 'Wii U' and re.fullmatch(r'The Wii U GamePad and Wii U Pro Controller have\s+the same button functionality[.]?', clean)):
        if not re.search(r"\b(?:not|never|cannot|can't|unreleased|planned|upcoming)\b", clean, re.I):
            return True
    if platform == 'GameCube' and re.fullmatch(r'\s*プラットフォーム\s*\n\s*ゲームキューブ\s*', clean):
        return True
    if platform == 'NES' and re.fullmatch(r'\s*(?:ファミリーコンピュータ専用ソフト|対応ハード\s*\n\s*ファミリーコンピュータ)\s*', clean):
        return True
    if platform == 'Sega Genesis' and re.fullmatch(r'\s*(?:このたびは)?メガドライブ用ロムカートリッジ\s*', clean):
        return True
    if platform == 'PlayStation 2' and re.fullmatch(r'\s*(?:対応機種\s*\n\s*プレイステーション\s*2|ゲーム機\s*\n\s*PS2)\s*', clean):
        return True
    if (platform == 'PlayStation 2'
            and clean == 'KONAMI\nPlayStation2\nJリーグウイニングイレブン2010クラブチャンピオンシップ'):
        return True
    if platform == 'PSP' and re.fullmatch(r'\s*(?:\*\s*)?対応機種:\s*\n\s*PSP\s*', clean):
        return True
    if (platform == 'Nintendo 3DS'
            and (re.fullmatch(r'\s*(?:対応機種：ニンテンドー3DS(?:TM)?／3DS LL|対応ハード：ニンテンドー3DS)\s*', clean)
                 or re.fullmatch(r'ニンテンドー3DS用ソフト『[^』\n]{3,100}』', clean))):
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
            and (re.search(r'(?<!\w)Set up your Genesis System as described in its\s+instruction manual\.', clean)
                 or re.fullmatch(r'Set up the Genesis [Ss]ystem and plug in Control Pad 1\.', clean))):
        return True
    if visually_reviewed_manual and platform == 'NES' and 'ファミリーコンピュータ' in re.sub(r'\s+', '', clean):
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
    if (len(lines) == 2 and supplement_title_key(title) and lines[0].startswith('TEST ') and lines[0][5:] in labels
            and supplement_title_key(lines[1]) == supplement_title_key(title)):
        return True
    if len(lines) == 1:
        paired_vita = re.fullmatch(r'PS Vita『([^』]+?) 赤盤[/／]青盤』', lines[0])
        if (platform == 'PS Vita' and paired_vita and supplement_title_key(title)
                and supplement_title_key(paired_vita[1]) == supplement_title_key(title)):
            return True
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
        parenthetical = re.fullmatch(r'(.+?)\s*\(([^()]+?)(?:\s+Review)?\)', lines[0], re.I)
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
            or datetime.date.fromisoformat(visual['reviewedAt']) > datetime.datetime.now(datetime.timezone.utc).date()):
        raise ValueError('OCR original-PDF/tool/options/visual-review binding differs')
    actual_pages = extracted['ocr']['pages']
    viewed = visual.get('pages')
    if not isinstance(viewed,list) or [p.get('pageNumber') for p in viewed] != [p['pageNumber'] for p in actual_pages]:
        raise ValueError('OCR selected page lacks explicit visual inspection')
    required = {'title','hardware','objective','mechanics'}
    found = set()
    japanese = extracted['ocr']['options']['language'] == 'jpn'
    for proof,page in zip(viewed,actual_pages):
        roles,quotes = proof.get('roles'),proof.get('quotes')
        if (any(proof.get(k) != page.get(k) for k in ('pageNumber','imageSha256','textSha256','ocrImageSha256'))
                or not isinstance(roles,list) or not roles or len(set(roles)) != len(roles)
                or not set(roles).issubset(required) or not isinstance(quotes,dict) or set(quotes) != set(roles)):
            raise ValueError('OCR visual page hash/role rule differs')
        page_text = extracted['pages'][page['pageNumber']-1]
        for role in roles:
            quote = quotes[role]
            if (not isinstance(quote,str) or not quote or quote not in page_text
                    or (role in {'objective','mechanics'} and (len(re.findall(r'[\u3040-\u30ff\u3400-\u9fff]', quote)) < 16
                        if japanese else len(quote.split()) < 8))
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
    japanese_footnote = alias.get('method') == 'literal-own-opening-japanese-footnote-v1'
    literal_page = alias.get('method') == 'literal-own-page-title-canonical-product-v1'
    import console_fu_un_bakumatsu as bakumatsu
    bakumatsu_alias = alias.get('method') == bakumatsu.ALIAS_METHOD
    if not value or (not (literal_japanese or bakumatsu_alias) and value not in identity.get('titleQuote','')) or (not literal_page and not excerpt):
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
        from console_literal_title_alias import COOKIE_CREAM_DS_METHOD, COOKIE_CREAM_DS_TITLE, cookie_cream_ds_alias
        if bakumatsu_alias:
            return (alias == bakumatsu.title_alias(game, wiki, identity.get('platforms'), digest)
                    and supplement_title_key(value) == supplement_title_key(identity.get('titleQuote')))
        if alias.get('method') == COOKIE_CREAM_DS_METHOD:
            return (alias == cookie_cream_ds_alias(game, wiki, digest) and identity.get('platforms') == ['Nintendo DS']
                    and identity.get('titleQuote') == COOKIE_CREAM_DS_TITLE)
        if japanese_footnote:
            import mwparserfromhell
            lead = re.split(r'(?m)^==', wiki['revisionWikitext'], maxsplit=1)[0]
            names = list(re.finditer(r"(?m)^'''''([^\n']+)'''''" + re.escape(excerpt) + r'\s+(?:is|was)\s+', lead))
            notes = mwparserfromhell.parse(excerpt).filter_templates(recursive=False)
            if (len(names) != 1 or names[0][1] != alias.get('canonicalTitleWikitext')
                    or supplement_title_key(names[0][1]) != supplement_title_key(game['name'])
                    or len(notes) != 1 or str(notes[0].name).strip() != 'efn'
                    or len(notes[0].params) != 1 or not notes[0].has(1)):
                return False
            opening = mwparserfromhell.parse(lead[:names[0].start()])
            known_headers = {'use mdy dates', 'use dmy dates', 'short description', 'italic title', 'notability',
                             'infobox video game', 'infobox videogame', 'infobox vg'}
            for node in opening.nodes:
                if isinstance(node, mwparserfromhell.nodes.Comment) or not str(node).strip():
                    continue
                if not isinstance(node, mwparserfromhell.nodes.Template) or re.sub(r'[ _]+', ' ', str(node.name).strip()).casefold() not in known_headers:
                    return False
            parts = notes[0].get(1).value.nodes
            if (len(parts) != 2 or str(parts[0]).strip() != 'Known in Japan as'
                    or not isinstance(parts[1], mwparserfromhell.nodes.Template)
                    or str(parts[1].name).strip().casefold() != 'nihongo' or not parts[1].has(2)):
                return False
            japanese = str(parts[1].get(2).value).strip()
            return (alias.get('role') == 'Japanese title' and digest(lead) == alias.get('openingWikitextSha256')
                    and japanese == value and bool(re.search(r'[\u3040-\u30ff]', japanese))
                    and bool(re.fullmatch(r'[\u3040-\u30ff\u3400-\u9fffA-Za-z0-9 /・：ー()]+', japanese)))
        if literal_japanese:
            import mwparserfromhell
            from console_literal_title_alias import berserk_opening_title, opening_title_matches
            lead = re.split(r'(?m)^==', wiki['revisionWikitext'], maxsplit=1)[0]
            nodes = list(mwparserfromhell.parse(lead).nodes)
            skipped = {'use mdy dates', 'use dmy dates', 'short description', 'italic title', 'notability',
                       'about', 'for', 'more citations', 'more citations needed', 'one source',
                       'distinguish', 'refimprove',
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
                following = ''.join(str(part) for part in nodes[index+1:])
                repeated_name = r",\s*known in Europe as '''''" + re.escape(game['name']) + r"''''',"
                if (name not in {'nihongo', 'nihongo foot'} or not node.has(1) or not node.has(2)
                        or not re.match(r'^\s*(?:' + repeated_name + r'\s*)?(?:is|was)\s+', following)):
                    return False
                chosen = node
                break
            if chosen is None:
                return False
            english = str(chosen.get(1).value)
            japanese = re.sub(r'\{\{ruby\|([\u3400-\u9fff])\|[\u3040-\u30ff]+\}\}', r'\1',
                              str(chosen.get(2).value).strip())
            canonical = str(mwparserfromhell.parse(english).strip_code()).strip(" '")
            canonical_key = supplement_title_key(game['name'])
            if supplement_title_key(canonical) != canonical_key:
                credited_name = re.fullmatch(r'(.+?) Presented by (\S[^\n]*)', canonical)
                credited_alias = re.fullmatch(r'(.+?)\s*Presented by (\S[^\n]*)', japanese)
                found_boxes = [node for node in nodes if isinstance(node, mwparserfromhell.nodes.Template)
                               and str(node.name).strip().casefold() in {'infobox video game', 'infobox videogame', 'infobox vg'}]
                strip_title = lambda value: str(mwparserfromhell.parse(value).strip_code()).strip(" '")
                if not berserk_opening_title(game, wiki, chosen, canonical, japanese, found_boxes, strip_title):
                    if (not credited_name or not credited_alias or wiki.get('title') != game['name']
                            or supplement_title_key(credited_name[1]) != canonical_key
                            or len(found_boxes) != 1 or not found_boxes[0].has('title')
                            or supplement_title_key(str(found_boxes[0].get('title').value).strip()) != supplement_title_key(canonical)):
                        return False
                    japanese = credited_alias[1].strip()
            required = {'method': 'literal-own-opening-nihongo-v1', 'role': 'Japanese title',
                'value': japanese, 'excerpt': str(chosen), 'templateName': str(chosen.name).strip(),
                'canonicalParameter': 1, 'canonicalTitleWikitext': english, 'aliasParameter': 2,
                'sourceUrl': wiki['sourceUrl'], 'revisionId': wiki['lastRevisionId'],
                'sourceSha256': wiki['revisionWikitextSha256'], 'openingWikitextSha256': digest(lead)}
            return bool(alias == required and not re.search(r'\{\{|<|\n', english)
                and canonical_key and re.search(r'[\u3040-\u30ff\u3400-\u9fff]', japanese)
                and not re.search(r'\{\{|\[\[|<|\n', japanese)
                and opening_title_matches(game, japanese, identity.get('titleQuote', ''), supplement_title_key))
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
    from console_licensed_print_variants import DRAGON_PLAYTHROUGH_METHOD, dragon_master_playthrough
    import console_game_boy_packages as game_boy_package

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
                or entry.get('extractionVersion') not in {'visible-html-v2','visible-html-with-image-labels-v1','pdftotext-v1','pdf-print-region-v1','pdf-ocr-v1','openai-web-v1','openai-search-v1',DRAGON_PLAYTHROUGH_METHOD,game_boy_package.METHOD}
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
            observed_through = datetime.datetime.now(datetime.timezone.utc).date()
            if datetime.datetime.fromisoformat(entry['fetchedAt'].replace('Z','+00:00')).date() > observed_through:
                raise ValueError('supplemental acquisition stamp is in the future')
            from console_metadata_quality import extract_supplemental_html, extract_supplemental_pdf
            if entry['extractionVersion'] == 'pdftotext-v1':
                extracted = extract_supplemental_pdf(raw)
                if (not entry.get('extractionToolVersion') or entry['extractionToolVersion'] != extracted.get('toolVersion')
                        or not substantial_supplement_text(extracted.get('text',''))):
                    raise ValueError('supplemental PDF extraction tool/readable-word guard mismatch')
            elif entry['extractionVersion'] == 'pdf-print-region-v1':
                region = entry.get('pdfReviewRegion')
                if (entry.get('kind') != 'contemporary-review' or origin != 'manual-source-review'
                        or entry.get('artifactKind') != 'original-pdf' or not isinstance(region, dict)
                        or identity.get('titlePageNumber') != region.get('pageNumber')):
                    raise ValueError('printed editorial review lacks original exact physical page and region')
                extracted = extract_supplemental_pdf(raw, review_region=region)
                if (entry.get('extractionToolVersion') != extracted.get('toolVersion')
                        or not substantial_supplement_text(extracted.get('text', ''))):
                    raise ValueError('printed editorial review extraction tool/readable-word guard mismatch')
            elif entry['extractionVersion'] == 'pdf-ocr-v1':
                from console_manual_ocr import extract_manual_ocr
                ocr_receipt = entry.get('ocr') or {}
                extracted = extract_manual_ocr(raw, ocr_receipt.get('pageNumbers'),
                                               language=(ocr_receipt.get('options') or {}).get('language', 'eng'))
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
            elif entry['extractionVersion'] == DRAGON_PLAYTHROUGH_METHOD:
                if (origin != 'manual-source-review' or entry.get('kind') != 'published-review'
                        or entry.get('finalUrl') != entry['sourceUrl'] or entry.get('artifactKind') != 'original-html'
                        or entry.get('extractionToolVersion') != DRAGON_PLAYTHROUGH_METHOD):
                    raise ValueError('supplemental playthrough identity or extraction mismatch')
                extracted = dragon_master_playthrough(raw, game, entry['sourceUrl'])
            elif entry['extractionVersion'] == game_boy_package.METHOD:
                extracted = game_boy_package.extract(raw, game, entry, root)
            else:
                extracted = extract_supplemental_html(raw, include_image_labels=entry['extractionVersion'] == 'visible-html-with-image-labels-v1')
            import console_hercules_package as hercules_package
            if entry['sourceUrl'] == hercules_package.CATALOG and not hercules_package.package_reproduces(entry, raw, extracted, root):
                raise ValueError('Hercules’ original handheld package does not reproduce')
            text = acquisition.get('text','')
            title_context = [extracted['title'], *extracted['headings']]
            observed_alias = identity.get('observedTitleAlias')
            editorial_alias = False
            if (observed_alias and game['name'].startswith("Disney's ") and observed_alias == game['name'].removeprefix("Disney's ")
                    and urlsplit(entry['sourceUrl']).hostname in {'nintendoworldreport.com', 'www.nintendoworldreport.com'}):
                lines = extracted['text'].splitlines()
                headings = [index for index, line in enumerate(lines) if line == observed_alias
                            and index >= 2 and lines[index - 2:index] == ['Review', 'GC']]
                if len(headings) == 1:
                    index = headings[0]
                    first_sentences = lines[index + 2:index + 6]
                    named = game['name'].replace("'", '’').replace(' and ', ' & ')
                    editorial_alias = lines[index + 1].startswith('by ') and any(line.startswith(named + ',') for line in first_sentences)
            exact_name = game['name']
            from console_literal_title_alias import (cheese_cat_astrophe_manual_title, cobra_original_title_alias, genjin_land_review_title,
                                                     konami_jleague_presentation, world_series_95_print_review_title)
            from console_batman_gamecom_scope import acclaim_alias
            from console_spirou_robot_invasion import review_title as spirou_title
            import console_yakochu_sources as yakochu
            from console_motoko_credits import original_title_alias as motoko_title
            from console_armorines_variants import publisher_title as armorines_title
            from console_bass_rush_sources import dreamcast_title as bass_rush_title
            from console_transformers_prime_sources import publisher_title as transformers_title
            from console_goemon_original_scope import publisher_title as goemon_title
            from console_shiren_gb2_scope import system_title as shiren_gb2_title
            from console_carrot_patch_release import review_title as carrot_patch_title
            from console_licensed_adaptations import legends_manual_title, wwf_manual_title
            from console_steel_cage_scope import reviewed_title as steel_cage_title
            from console_konami_football_sources import cube_title as konami_cube_title
            from console_thq_adaptations import nicktoons_title
            from console_metal_max_2_scope import publisher_title as metal_max_2_title
            from console_puyo_puyon_scope import publisher_title as puyo_puyon_title
            from console_super_robot_wars_profiles import title_alias as robot_wars_title
            from console_f1_hero_md_profile import title_alias as f1_hero_title
            from console_pokemon_red_blue_profile import publisher_title as pokemon_red_blue_title
            from console_robopon_profile import publisher_title as robopon_title
            publisher_alias = (konami_jleague_presentation(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or acclaim_alias(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or spirou_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or genjin_land_review_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or yakochu.own_product_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or motoko_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or armorines_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or bass_rush_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or transformers_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or goemon_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or shiren_gb2_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or carrot_patch_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or legends_manual_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or wwf_manual_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or steel_cage_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or konami_cube_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or nicktoons_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or metal_max_2_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or puyo_puyon_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or robot_wars_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or f1_hero_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or pokemon_red_blue_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or robopon_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or cheese_cat_astrophe_manual_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or world_series_95_print_review_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                               or cobra_original_title_alias(exact_name, observed_alias, entry['sourceUrl'], extracted['text']))
            literal_press_body = re.search(r'\bannounced that ' + re.escape(exact_name) + r' for [^.!?\n]+? is now available\b', text)
            released_as_own_title = bool(' & ' in exact_name and observed_alias == exact_name.replace(' & ', ' and ') and literal_press_body)
            from console_licensed_original_variants import jet_fusion_release_title, robocop_manual_title, wacky_sports_manual_title
            from console_licensed_adaptations import aguri_manual_title, edition_printed_title, pugsley_manual_title
            from console_licensed_print_variants import aragorn_launch_title, batman_cd_review_title, wrestlemania_n64_manual_title
            from console_ys_mask_of_sun import manual_title as ys_manual_title
            from console_tengai_makyo_ii import title_alias as tengai_ii_alias
            alias_valid = bool(observed_alias and observed_alias in identity['titleQuote']
                               and (editorial_alias or publisher_alias or released_as_own_title
                                    or supplemental_presentation_title_key(observed_alias) == supplemental_presentation_title_key(exact_name)
                                    or robocop_manual_title(game, entry, identity)
                                    or jet_fusion_release_title(game, entry, identity, text)
                                    or wacky_sports_manual_title(game, entry, identity, text)
                                    or batman_cd_review_title(exact_name, observed_alias, entry['sourceUrl'], text)
                                    or pugsley_manual_title(game, entry, identity)
                                    or aguri_manual_title(game, entry, identity, extracted['text'])
                                    or ys_manual_title(game, entry, identity)
                                    or tengai_ii_alias(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                                    or edition_printed_title(game, entry, identity, extracted['text'])
                                    or wrestlemania_n64_manual_title(game, entry, identity)))
            if observed_alias is not None and not alias_valid:
                raise ValueError('supplemental title alias lacks exact presentation evidence')
            if yakochu.own_athena_header(exact_name, observed_alias, entry['sourceUrl'], extracted['text']):
                title_context.append(yakochu.GBC_HEADER)
            from console_licensed_adaptations import surma_launch_title
            if (armorines_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                    or nicktoons_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])
                    or surma_launch_title(exact_name, observed_alias, entry['sourceUrl'], extracted['text'])):
                title_context.append(observed_alias)
            from console_ferrari_flintstones_variants import flintstones_genesis_title
            from console_super_robot_wars_profiles import hardware_in_header as robot_wars_hardware_in_header
            if flintstones_genesis_title(exact_name, entry['sourceUrl'], extracted['text']):
                title_context.append(exact_name)
            if aragorn_launch_title(exact_name, entry['sourceUrl'], extracted['text']):
                title_context.append(exact_name)
            regional_alias_valid = supplemental_regional_alias(identity,game,origin,root)
            if identity.get('reviewedTitleAlias') is not None and not regional_alias_valid:
                raise ValueError('supplemental regional alias lacks exact own snapshot/explicit title relation')
            catalog_title_valid = False
            if identity.get('catalogManualIdentity') is not None:
                from console_printed_manual_catalog import exact_title
                catalog_title_valid = exact_title(game,entry,extracted,root,extract_supplemental_html)
                if not catalog_title_valid:
                    raise ValueError('supplemental PDF title and archived exact catalog link do not reproduce')
            page_number = identity.get('titlePageNumber')
            if page_number is not None:
                pages = extracted.get('pages',[])
                if (entry['extractionVersion'] not in {'pdftotext-v1','pdf-print-region-v1','pdf-ocr-v1'} or origin != 'manual-source-review'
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
                    or (identity['platformQuote'] not in text
                        and not robot_wars_hardware_in_header(entry['sourceUrl'], identity['platformQuote'], extracted['title']))
                    or not any(identity['titleQuote'] in heading for heading in title_context)):
                raise ValueError('frozen bytes/extracted text/identity excerpts/citation differ')
            if origin == 'manual-source-review':
                reviewed_at = datetime.datetime.fromisoformat(identity.get('reviewedAt','').replace('Z','+00:00')).date()
                title_context = '\n'.join(title_context)
                expected_scopes = {'distinct-hardware-adaptation','original-product-metadata'} if entry.get('scope') == 'metadata-only' else {'base-game'}
                if (reviewed_at > observed_through or identity.get('productScope') not in expected_scopes
                        or not supplement_title_key(game['name'])
                        or not (supplement_title_key(identity['canonicalTitle']) in supplement_title_key(title_context)
                                or alias_valid or regional_alias_valid or catalog_title_valid)):
                    raise ValueError('manual supplement lacks dated exact base-product title/header review')
            hardware = classify_platforms(identity.get('platforms'))
            hardware_title = (identity['reviewedTitleAlias']['value'] if regional_alias_valid
                              else observed_alias if alias_valid else identity['canonicalTitle'])
            from console_f1_circus_manual import famicom_hardware
            from console_crackout_manual import manual_hardware as crackout_disk_hardware
            from console_buzz_junior_scope import original_review_hardware as buzz_review_hardware
            if (hardware['status'] != 'reported-console-only'
                    or not set(hardware['consolePlatforms']).issubset(set(classify_platforms(game.get('platforms'))['consolePlatforms']))
                    or not all(famicom_hardware(entry,platform)
                               or crackout_disk_hardware(entry, platform)
                               or buzz_review_hardware(entry['sourceUrl'], identity['titleQuote'], identity['platformQuote'], platform)
                               or supplemental_hardware_statement(identity['platformQuote'],platform,hardware_title,entry['sourceUrl'],visually_reviewed_manual=entry['extractionVersion']=='pdf-ocr-v1')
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
        and (proof.get('objectiveOnly') is True) == (claim.get('objectiveOnly') is True)
        and proof.get('manifestEntrySha256') == claim['manifestEntrySha256']
        and proof.get('sourceRevision') is None and 'cc by-sa' not in str(proof.get('sourceLicense','')).casefold()
        and (entry.get('artifactKind') not in {'public-web-retrieval-receipt','public-web-search-retrieval-receipt'} or proof.get('sourceArtifactKind') == entry['artifactKind'])
        and all(key not in claim or proof.get(key) == claim[key] for key in ('platformScope','reviewedScopeBasis'))
        and (proof.get('sourceField') or proof.get('section')) == section
        and proof.get('section') == section and proof.get('sectionSha256') == claim['textSha256']
        and bool(excerpt) and re.sub(r'\s+',' ',excerpt).strip() in re.sub(r'\s+',' ',text).strip()
        and (objective or claim.get('objectiveOnly') is not True))


def official_ds_wireless_mode_errors(game, modes, supplemental):
    if game.get('platforms') != ['Nintendo DS']:
        return []
    expected = set()
    for source_id, source in supplemental.items():
        entry, text = source['entry'], source['text']
        url = urlsplit(entry['sourceUrl'])
        if (entry['kind'] != 'official-product' or entry['scope'] != 'gameplay-and-objective'
                or entry['identity']['platforms'] != ['Nintendo DS'] or url.hostname != 'www.nintendo.co.jp'
                or not re.fullmatch(r'/ds/software/[a-z0-9]+/index\.html', url.path)
                or not re.search(r'(?m)^プレイ人数：[１1]人\n（DSワイヤレスプレイ時※：[２2]人）$', text)):
            continue
        expected.update((source_id, line[0], line.start(), line.end()) for line in
            re.finditer(r'(?m)^プレイヤー同士の通信プレイでは、[^\n]+?対戦も可能です。$', text))
    claims = [mode for mode in modes if mode.get('basis') == 'nintendo-ds-own-card-two-player-wireless-battles']
    if claims and (len(claims) != 1 or claims[0].get('tag') != 'Multiplayer'
            or tuple(claims[0].get(field) for field in ('supplementalSourceId', 'excerpt', 'matchStart', 'matchEnd')) not in expected):
        return ['Nintendo DS wireless multiplayer lacks the exact original released battle evidence']
    if expected and any(mode.get('tag') == 'Singleplayer' for mode in modes) and not any(mode.get('tag') == 'Multiplayer' for mode in modes):
        return ['original Nintendo DS card establishes an omitted wireless multiplayer mode']
    return []


def official_psp_wireless_mode_errors(game, modes, supplemental):
    claims = [mode for mode in modes if mode.get('basis') == 'publisher-psp-wifi-racing']
    if game.get('name') != 'Ghost Rider' or 'PSP' not in game.get('platforms', []):
        return ['PSP wireless racing requires the exact published Ghost Rider PSP release'] if claims else []
    expected = set()
    for source_id, source in supplemental.items():
        entry, text = source['entry'], source['text']
        if (entry['kind'] != 'official-product' or entry['scope'] != 'gameplay-and-objective'
                or entry['identity']['platforms'] != ['PlayStation 2', 'PSP']
                or entry['sourceUrl'] != 'https://ir.take2games.com/static-files/1b18ebb4-3612-4cf5-9e01-15ab0c0aeeb9'):
            continue
        expected.update((source_id, line[0], line.start(), line.end()) for line in re.finditer(
            r'(?m)^-- PSP offers new gameplay including game sharing, and Wi-Fi\nmultiplayer racing for up to four players\.$', text))
    if claims and (len(claims) != 1 or claims[0].get('modePlatformScope') != ['PSP'] or claims[0].get('tag') != 'Multiplayer'
            or tuple(claims[0].get(field) for field in ('supplementalSourceId', 'excerpt', 'matchStart', 'matchEnd')) not in expected):
        return ['PSP wireless racing lacks its exact platform-scoped publisher evidence']
    if expected and any(mode.get('tag') == 'Singleplayer' for mode in modes) and not any(mode.get('tag') == 'Multiplayer' for mode in modes):
        return ['the original Ghost Rider release announcement establishes an omitted PSP multiplayer mode']
    return []


def original_titan_wireless_mode_errors(game, modes, supplemental):
    from console_attack_titan_original import GAME_ID, OFFICIAL, LOCAL_RELEASE_CARD, MODE_QUOTE, MODE_BASIS
    claims = [mode for mode in modes if mode.get('basis') == MODE_BASIS]
    if game.get('id') != GAME_ID or game.get('platforms') != ['Nintendo 3DS']:
        return ['original 3DS communication play requires the exact 2013 release'] if claims else []
    exact = set()
    for source_id, source in supplemental.items():
        entry, text = source['entry'], source['text']
        if (entry['sourceUrl'] == OFFICIAL and entry['kind'] == 'official-product'
                and entry['scope'] == 'gameplay-and-objective' and entry['identity']['platforms'] == ['Nintendo 3DS']
                and text.splitlines().count(LOCAL_RELEASE_CARD) == 1):
            begin = text.index(MODE_QUOTE)
            exact.add((source_id,MODE_QUOTE,begin,begin + len(MODE_QUOTE)))
    if claims and (len(claims) != 1 or claims[0].get('tag') != 'Multiplayer'
            or tuple(claims[0].get(key) for key in ('supplementalSourceId','excerpt','matchStart','matchEnd')) not in exact):
        return ['Attack on Titan multiplayer lacks exact original communication-play proof']
    if exact and any(mode.get('tag') == 'Singleplayer' for mode in modes) and not any(mode.get('tag') == 'Multiplayer' for mode in modes):
        return ['the original 2013 Attack on Titan publisher card establishes omitted multiplayer']
    return []


def sitio_original_mode_errors(game, source, modes, supplemental):
    import console_sitio_release as sitio
    claims = [mode for mode in modes if mode.get('basis') == sitio.MODE_BASIS]
    if game.get('id') != sitio.GAME_ID:
        return ['Tec Toy alternating mode proof belongs to another product'] if claims else []
    article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
    boxes = snapshot_game_boxes(article) if article else []
    expected = set()
    for source_id, record in supplemental.items():
        entry, text = record['entry'], record['text']
        if (entry.get('sourceUrl') != sitio.MANUAL or entry.get('kind') != 'official-manual'
                or entry.get('scope') != 'gameplay-and-objective' or entry.get('identity', {}).get('platforms') != sitio.PLATFORMS
                or sitio.MODE_SELECTION not in text or text.count(sitio.MODE_QUOTE) != 1):
            continue
        start = text.index(sitio.MODE_QUOTE)
        expected.add((source_id, sitio.MODE_QUOTE, start, start + len(sitio.MODE_QUOTE)))
    if (len(boxes) != 1 or not sitio.exact_game(game, article, boxes[0], digest) or len(claims) != 1
            or game.get('modes') != sitio.MODES or [item.get('tag') for item in modes] != sitio.MODES
            or tuple(claims[0].get(key) for key in ('supplementalSourceId', 'excerpt', 'matchStart', 'matchEnd')) not in expected):
        return ['exact original Tec Toy Master System alternating two-player mode is unresolved']
    return []


def bakumatsu_edition_mode_errors(game, source, modes, supplemental, metadata_reviews=None):
    import console_fu_un_bakumatsu as bakumatsu
    claims = [mode for mode in modes if mode.get('basis') == bakumatsu.MODE_BASIS]
    if game.get('id') != bakumatsu.GAME_ID:
        return ['Fu-un Bakumatsu-den player-count proof belongs to another product'] if claims else []
    from console_metadata_quality import applied_field_review
    maintained = applied_field_review(game, 'modes', metadata_reviews) or {}
    ledger = [proof for proof in maintained.get('evidence', []) if proof.get('kind') == bakumatsu.MODE_KIND]
    if len(claims) == len(ledger) == 1 and game.get('platforms') == bakumatsu.PLATFORMS:
        claim, proof = claims[0], ledger[0]
        resolved = supplemental.get(claim.get('supplementalSourceId')) or {}
        entry, text = resolved.get('entry') or {}, resolved.get('text') or ''
        try:
            counts = bakumatsu.mode_claim(proof['primaryArtifacts'], ROOT)
            index = text.index(bakumatsu.PS3_MODE)
            if (counts and proof['editionPlayerCounts'] == counts and proof['metadataOnly'] is True
                    and proof['sourceRevision'] == source['sourceRevision']
                    and proof['sourceSha256'] == source['revisionWikitextSha256']
                    and proof['modeFieldSha256'] == digest('[[Single-player]]')
                    and maintained['value'] == proof['modes'] == ['Singleplayer', 'Multiplayer']
                    and entry['sourceUrl'] == proof['sourceUrl'] == claim['sourceUrl'] == bakumatsu.PS3_URL
                    and entry['kind'] == 'official-product' and entry['identity']['platforms'] == ['PlayStation 3']
                    and claim['tag'] == 'Multiplayer' and claim['modePlatformScope'] == ['PlayStation 2', 'PlayStation 3']
                    and claim['excerpt'] == bakumatsu.PS3_MODE and claim['matchStart'] == index
                    and claim['matchEnd'] == index + len(bakumatsu.PS3_MODE)):
                return []
        except (AttributeError, KeyError, OSError, TypeError, ValueError):
            pass
    return ['Fu-un Bakumatsu-den player counts lack exact Genki, Sony and FromSoftware evidence']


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
    from console_selected_scope import BATMAN_GENRE_METHOD, BATMAN_GENRE_VALUES, BATMAN_RAW_GENRE, METHOD_V2
    if proof.get('sourceMethod') == BATMAN_GENRE_METHOD:
        from console_metadata_quality import applied_field_review, field_values
        scope = hardware.get('originalProductScopeReview') or {}
        article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        applied = applied_field_review(game, 'genres', metadata_reviews)
        fingerprint = record_digest({key: scope.get(key) for key in (
            'sourceUrl', 'sourceRevision', 'sourceSha256', 'platformFieldSha256', 'releaseFieldSha256', 'platforms',
            'originalSources', 'excludedReleases', 'basis', 'originalProductIdentity', 'adaptationRelationship',
            'sourceMethod', 'selectedScopeEvidence')})
        return bool(game['id'] == 'wikidata-Q555897' and game['name'] == 'Batman: Return of the Joker' and game['year'] == 1991
            and verified_original_product_scope(game, source, hardware, metadata_reviews) and not hardware.get('holds')
            and scope.get('sourceMethod') == METHOD_V2 and scope.get('platforms') == game.get('platforms') == ['NES', 'Sega Genesis']
            and any(item.get('platforms') == ['Game Boy'] and item.get('relationship') == 'separate-adaptation'
                    for item in scope.get('excludedReleases', []))
            and len(boxes) == 1 and boxes[0].get('genre') == BATMAN_RAW_GENRE
            and field_values(BATMAN_RAW_GENRE) == (BATMAN_GENRE_VALUES, None)
            and proof.get('metadataOnly') is True and proof.get('sourceUrl') == source.get('sourceUrl')
            and proof.get('sourceRevision') == source.get('sourceRevision') and proof.get('sourceSha256') == source.get('revisionWikitextSha256')
            and proof.get('section') == 'Infobox video game.genre' and proof.get('excerpt') == BATMAN_RAW_GENRE
            and proof.get('fieldSha256') == digest(BATMAN_RAW_GENRE) and proof.get('sourceValues') == BATMAN_GENRE_VALUES
            and proof.get('originalProductScopeSha256') == fingerprint and info.get('evidence') == [proof]
            and info.get('values') == ['Run and gun'] and game.get('genres') == ['Shoot Em Up']
            and applied and applied['evidence'] == [proof])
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
    labels.update(title_key(value) for value in ('Genesis/Mega Drive', 'Jaguar', 'Genesis and 32X', 'Super CD-ROM²',
                                                 'Wii U, Nintendo 3DS'))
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
        alias_map.update({'gc': 'GameCube', 'gcn': 'GameCube', 'gb': 'Game Boy', 'gbc': 'Game Boy Color',
                          'gba': 'Game Boy Advance', 'nds': 'Nintendo DS'})
        qualified_pattern = re.compile(r'(?P<link>\[\[(?P<target>[^\[\]|\n]+)(?:\|(?P<label>[^\[\]|\n]+))?\]\])[ \t]*'
                                       r'(?:(?P<wiki_small>\{\{small\|)|(?P<html_small>(?:<br[ \t]*/?>[ \t]*)?<small>))?'
                                       r'[ \t]*\((?P<hardware>[^()\n]{1,80})\)'
                                       r'(?(wiki_small)[ \t]*\}\})(?(html_small)[ \t]*</small>)')
        observed = []
        for match in qualified_pattern.finditer(raw):
            target = match['target'].strip()
            label = (match['label'] or match['target']).strip()
            hardware_label = match['hardware'].strip()
            platforms = [alias_map.get(' '.join(part.split()).casefold()) for part in hardware_label.split(',')]
            if (not all(platforms) or len(set(platforms)) != len(platforms) or not target or not label
                    or any(re.search(r'[<>{};]', value) for value in (target, label))
                    or ' '.join(target.split()).casefold() in alias_map
                    or ' '.join(label.split()).casefold() in alias_map):
                return False
            observed.append({'raw': match[0], 'rawStart': match.start(), 'rawEnd': match.end(),
                             'target': target, 'label': label, 'hardwareLabel': hardware_label,
                             'platforms': platforms})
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
    credit_format = primary.get('creditFormat','role-line')
    dated_release = re.search(r'\b(?:release(?:d|\s+date)?|published)\b.{0,100}\b' + str(game['year']) + r'\b', year, re.I | re.S)
    from console_attack_titan_original import ROLE_FORMAT, publisher_roster_matches
    import console_n_plus_credits
    import console_ragnarok_ds_credits
    import console_rock_band_credits
    import console_dreamworks_original_variants as dreamworks
    if credit_format == ROLE_FORMAT:
        from console_metadata_quality import extract_supplemental_pdf
        excerpt = primary.get('excerpt','')
        dated_release = publisher_roster_matches(game, field, values, companies, primary, text, ROOT, extract_supplemental_pdf)
    elif credit_format == console_n_plus_credits.ROLE_FORMAT:
        from console_metadata_quality import extract_supplemental_html, extract_supplemental_pdf
        excerpt = primary.get('excerpt','')
        dated_release = console_n_plus_credits.matches(game, field, values, companies, primary, text, ROOT,
                                                       extract_supplemental_html, extract_supplemental_pdf)
    elif credit_format == console_rock_band_credits.ROLE_FORMAT:
        excerpt = primary.get('excerpt','')
        dated_release = console_rock_band_credits.matches(game, field, boxes[0][field], values, companies, primary,
                                                          text, ROOT, audit_indexed_public_document)
    elif credit_format == console_ragnarok_ds_credits.ROLE_FORMAT:
        from console_metadata_quality import extract_supplemental_html
        excerpt = primary.get('excerpt','')
        dated_release = console_ragnarok_ds_credits.matches(game, field, values, companies, primary,
            text, ROOT, extract_supplemental_html, audit_indexed_public_document)
    elif credit_format == dreamworks.FLUSHED_DEVELOPER_FORMAT:
        excerpt = primary.get('excerpt','')
        dated_release = dreamworks.flushed_developer_credit(game, field, boxes[0][field], values, companies,
                                                            primary, text)
    elif credit_format == 'release-notice-retained-developer':
        excerpt = primary.get('excerpt','')
        title = re.escape(game['name'])
        released_credit = re.fullmatch(r'Developed by ' + re.escape(value) + r', ' + title + r'\b[^\n]+?\bis available now\b[^\n]*', excerpt)
        if field != 'developer' or companies != values or not released_credit:
            return False
        dated_release = re.search(r'\b' + str(game['year']) + r'\b.{0,220}?\bannounced that ' + title + r' for [^.!?\n]+? is now available\b', year)
    elif credit_format != 'role-line':
        return False
    hardware=classify_platforms(primary.get('platforms'))
    if (entry.get('kind') not in {'official-product','official-manual'}
            or primary.get('sourceUrl')!=entry.get('sourceUrl') or primary.get('sourceSha256')!=entry.get('rawSha256')
            or primary.get('manifestEntrySha256')!=claim.get('manifestEntrySha256')
            or primary.get('sourceTextSha256')!=entry.get('textSha256') or digest(text)!=entry.get('textSha256')
            or primary.get('sourceMetadataLabel')!=label or primary.get('sourceMetadataValue')!=value
            or primary.get('excerpt')!=excerpt or text.count(excerpt)!=1
            or not re.search(r'(?m)^'+re.escape(excerpt)+r'(?:\n|$)',text)
            or not dated_release or year not in text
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
    import console_daffy_marvin_scope as daffy
    if proof.get('sourceMethod') == daffy.METHOD:
        from console_metadata_quality import applied_field_review, field_values
        article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == daffy.TITLE] if article else []
        if len(boxes) != 1 or not verified_original_product_scope(game, source, hardware, metadata_reviews, article):
            return False
        raw = boxes[0].get(field, '')
        values, error = field_values(raw)
        return (not error and daffy.developer_scope(game, article, field, raw, values,
                applied_field_review(game, field, metadata_reviews), hardware, digest) == (info['values'], [proof]))
    import console_buzz_junior_scope as buzz
    if proof.get('sourceMethod') == buzz.METHOD:
        from console_metadata_quality import applied_field_review, field_values
        article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        if len(boxes) != 1 or not verified_original_product_scope(game, source, hardware, metadata_reviews, article):
            return False
        raw = boxes[0].get(field, '')
        values, error = field_values(raw)
        return (not error and buzz.developer_scope(game, article, field, raw, values,
                    applied_field_review(game, field, metadata_reviews), hardware, digest) == (info['values'], [proof]))
    import console_omega_labyrinth_scope as omega
    import console_shiren_gb2_scope as shiren_gb2
    import console_midnight_club_la_scope as midnight_club
    company_scope = {omega.METHOD: omega.publisher_scope, shiren_gb2.METHOD: shiren_gb2.publisher_scope,
                     midnight_club.METHOD: midnight_club.company_scope}.get(proof.get('sourceMethod'))
    if company_scope:
        from console_metadata_quality import applied_field_review, field_values
        article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        if len(boxes) != 1 or not verified_original_product_scope(game, source, hardware, metadata_reviews, article):
            return False
        raw = boxes[0].get(field, '')
        values, error = field_values(raw)
        return (not error and company_scope(game, article, field, raw, values,
                    applied_field_review(game, field, metadata_reviews), hardware, digest) == (info['values'], [proof]))
    import console_kingdom_hearts_com_scope as chain_of_memories
    if proof.get('sourceMethod') == chain_of_memories.METHOD:
        from console_metadata_quality import applied_field_review, field_values
        article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == chain_of_memories.BOX_TITLE] if article else []
        if len(boxes) != 1 or not verified_original_product_scope(game, source, hardware, metadata_reviews, article):
            return False
        raw = boxes[0].get(field, '')
        values, error = field_values(raw)
        return (not error and chain_of_memories.publisher_scope(game, article, field, raw, values,
                    applied_field_review(game, field, metadata_reviews), hardware, digest) == (info['values'], [proof]))
    import console_maken_x_scope as maken_x
    if proof.get('sourceMethod') == maken_x.METHOD:
        from console_metadata_quality import applied_field_review, field_values
        article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == maken_x.TITLE] if article else []
        if len(boxes) != 1 or not verified_original_product_scope(game, source, hardware, metadata_reviews, article):
            return False
        raw = boxes[0].get(field, '')
        values, error = field_values(raw)
        return (not error and maken_x.publisher_scope(game, article, field, raw, values,
                    applied_field_review(game, field, metadata_reviews), hardware, digest) == (info['values'], [proof]))
    import console_tales_destiny_scope as tales_destiny
    if proof.get('sourceMethod') == tales_destiny.METHOD:
        from console_metadata_quality import applied_field_review, field_values
        article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == tales_destiny.TITLE] if article else []
        if len(boxes) != 1 or not verified_original_product_scope(game, source, hardware, metadata_reviews, article):
            return False
        raw = boxes[0].get(field, '')
        values, error = field_values(raw)
        return (not error and tales_destiny.company_scope(game, article, field, raw, values,
                    applied_field_review(game, field, metadata_reviews), hardware, digest) == (info['values'], [proof]))
    import console_lunar_gakuen_scope as lunar_gakuen
    if proof.get('sourceMethod') == lunar_gakuen.METHOD:
        from console_metadata_quality import applied_field_review, field_values, original_product_scope_fingerprint
        article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        if len(boxes) != 1 or not verified_original_product_scope(game, source, hardware, metadata_reviews, article):
            return False
        raw = boxes[0].get(field, '')
        values, error = field_values(raw)
        return (not error and lunar_gakuen.company_scope(game, article, field, raw, values,
                    applied_field_review(game, field, metadata_reviews), hardware, digest=digest,
                    fingerprint=original_product_scope_fingerprint) == (info['values'], [proof]))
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


def pinned_steam_publishers(baseline, source, supplements):
    """Read Steam credits independently of the catalog being audited."""
    from build_catalog import PINNED_SHA256, integer, publisher_credit, read_source_rows

    with source.open('rb') as handle:
        if hashlib.file_digest(handle, 'sha256').hexdigest() != PINNED_SHA256:
            raise ValueError('Steam publisher replay requires the original pinned CSV checksum')
    games = {}
    for game in baseline:
        if app_id := game.get('steamId'):
            if app_id in games or game['id'] != f'steam-{app_id}':
                raise ValueError(f'Ambiguous baseline Steam identity: {app_id}')
            games[app_id] = game
    publishers = {}
    for row in read_source_rows(source):
        app_id = integer(row.get('AppID'))
        if app_id not in games:
            continue
        name = unescape((row.get('Name') or '').strip())
        if app_id in publishers or name != games[app_id]['name']:
            raise ValueError(f'Pinned Steam publisher source identity changed: {app_id}')
        publishers[app_id] = publisher_credit(row.get('Publishers'))
    if missing := sorted(games.keys() - publishers.keys()):
        raise ValueError(f'Pinned Steam publisher source missing {len(missing)} baseline AppIDs: {missing[:5]}')
    for entry in supplements:
        game = entry['game']
        if (app_id := game['steamId']) in games:
            if (game['id'] != games[app_id]['id'] or game['name'] != games[app_id]['name']
                    or game.get('publisher') != publishers[app_id]):
                raise ValueError(f'Steam supplement publisher does not match pinned product evidence: {app_id}')
    return publishers


def preservation_errors(baseline, current, approved_updates, *, catalog_reviews=None, steam_publishers=None):
    """Replay the same versioned, guarded metadata reviews on frozen baseline."""
    from catalog_enrichment import apply_catalog_enrichment
    from console_metadata_reviews import apply_console_metadata_reviews
    from steam_product_reviews import apply_steam_product_reviews, IMPORTED_RECEPTION
    errors, changed = [], []
    expected_records = copy.deepcopy(list(baseline.values()))
    document = approved_updates if isinstance(approved_updates, dict) else {"version": 1, "entries": list(approved_updates)}
    try:
        if steam_publishers is not None:
            for game in expected_records:
                if app_id := game.get('steamId'):
                    game['publisher'] = steam_publishers[app_id]
        if catalog_reviews is not None:
            apply_catalog_enrichment(expected_records, catalog_reviews, allow_missing=True)
        apply_console_metadata_reviews(expected_records, document)
        if steam_publishers is not None:
            apply_steam_product_reviews(expected_records, allow_missing=True)
    except (ValueError, KeyError, TypeError) as error:
        errors.append(f"Approved baseline metadata replay failed: {error}")
    expected_by_id = {game["id"]: game for game in expected_records}
    for identity, old in baseline.items():
        expected = expected_by_id[identity]
        if current.get(identity) != expected:
            errors.append(f"Baseline record changed without exact approval or missing: {identity}")
        elif expected != old:
            changed.append(identity)
        if identity in current:
            product_review = current[identity].get('steamProductReview') or {}
            verified_product_review = product_review == expected.get('steamProductReview')
            for field in PROTECTED:
                retained = current[identity].get(field)
                if verified_product_review and product_review and field in IMPORTED_RECEPTION and retained is None:
                    retained = product_review['originalFields'].get(field)
                if retained != old.get(field):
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
        product_review = game.get('steamProductReview')
        if product_review:
            configuration_sources = [url for url in product_review.get('sourceUrls', []) if url != game.get('cover')]
            configuration_bound = (identity == 'steam-33229' and game.get('productType') == 'Config'
                                   and game.get('parentSteamId') == 33220
                                   and product_review.get('kind') == 'configuration-alias'
                                   and (product_review.get('productRoleEvidence') or {}).get('appId') == 33229
                                   and len(configuration_sources) == 4
                                   and isinstance(revised, dict) and revised.get('sources') == configuration_sources
                                   and provenance.get('sources') == configuration_sources
                                   and all(isinstance(item, dict) and item.get('sourceUrl') in configuration_sources
                                           for item in evidence))
            product_bound = (provenance.get('steamId') == game.get('steamId')
                             and provenance.get('parentSteamId') == game.get('parentSteamId')
                             and original and isinstance(revised, dict)
                             and product_review.get('sourceDescriptionSha256') == original.get('sourceDescriptionSha256')
                             and (revised.get('discoveryDescription') == original.get('discoveryDescription') or configuration_bound
                                  or (product_review.get('kind') == 'bundled-standalone-game'
                                      and product_review['playEvidence']['url'] in revised.get('sources', [])
                                      and set(provenance.get('sources') or []) <= set(product_review['sourceUrls']))))
        else:
            product_bound = provenance.get('wikidataId') == game.get('externalIds', {}).get('wikidata')
        valid = (original is not None and correction.get("expectedRecordSha256") == record_digest(original)
                 and isinstance(revised, dict) and revised.get("id") == identity
                 and revised.get('name') == game.get('name')
                 and revised.get('sourceDescriptionSha256') == original.get('sourceDescriptionSha256')
                 and after.get(identity) == revised and revised != original
                 and bool(correction.get("reason")) and bool(evidence)
                 and all(isinstance(item, dict) and public_url(item.get("sourceUrl")) and item.get("basis") for item in evidence)
                 and provenance.get("canonicalName") == game.get("name")
                 and product_bound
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
    import console_tecmo_super_bowl_scope as tecmo_super_bowl
    if scope.get('sourceMethod') == tecmo_super_bowl.METHOD:
        from console_metadata_quality import applied_field_review, display_prose, extract_supplemental_html
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        if len(boxes) != 1:
            return False
        rebuilt = tecmo_super_bowl.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT,
            extract=extract_supplemental_html, render=display_prose, digest=digest)
        return (rebuilt is not None and scope == rebuilt
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == tecmo_super_bowl.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_mystic_heroes_scope as mystic
    if scope.get('sourceMethod') == mystic.METHOD:
        from console_metadata_quality import applied_field_review, extract_supplemental_html
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        if len(boxes) != 1:
            return False
        rebuilt = mystic.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT,
            extract=extract_supplemental_html, digest=digest)
        return (rebuilt is not None and scope == rebuilt
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == mystic.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_steel_cage_scope as steel_cage
    if scope.get('sourceMethod') == steel_cage.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        if len(boxes) != 1:
            return False
        replayed = steel_cage.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-platform-scope-unresolved']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == steel_cage.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    from console_batman_gamecom_scope import METHOD as BATMAN_GAMECOM_METHOD, supporting_proof as batman_product_scope
    if scope.get('sourceMethod') == BATMAN_GAMECOM_METHOD:
        from console_metadata_quality import applied_field_review, extract_supplemental_html
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        if len(boxes) != 1:
            return False
        replayed = batman_product_scope(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT,
            extract=extract_supplemental_html, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-platform-scope-unresolved']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == ['PlayStation']
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_bubble_bath_babes_scope as bubble_bath_babes
    if scope.get('sourceMethod') == bubble_bath_babes.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        if len(boxes) != 1:
            return False
        replayed = bubble_bath_babes.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), ROOT)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == bubble_bath_babes.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    from console_balloon_kid_scope import METHOD as BALLOON_KID_METHOD, supporting_proof as balloon_kid_scope
    if scope.get('sourceMethod') == BALLOON_KID_METHOD:
        from console_metadata_quality import applied_field_review, extract_supplemental_html, extract_supplemental_pdf
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        if len(boxes) != 1:
            return False
        replayed = balloon_kid_scope(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, extract_html=extract_supplemental_html,
            extract_pdf=extract_supplemental_pdf, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == game['platforms']
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_omega_labyrinth_scope as omega
    import console_shiren_gb2_scope as shiren_gb2
    import console_midnight_club_la_scope as midnight_club
    product = {item.METHOD: item for item in (omega, shiren_gb2, midnight_club)}.get(scope.get('sourceMethod'))
    if product:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        if len(boxes) != 1:
            return False
        replayed = product.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == product.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_kingdom_hearts_com_scope as chain_of_memories
    if scope.get('sourceMethod') == chain_of_memories.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == chain_of_memories.BOX_TITLE] if article else []
        if len(boxes) != 1:
            return False
        replayed = chain_of_memories.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == chain_of_memories.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_maken_x_scope as maken_x
    if scope.get('sourceMethod') == maken_x.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == maken_x.TITLE] if article else []
        if len(boxes) != 1:
            return False
        replayed = maken_x.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), applied_field_review(game, 'year', review_document),
            root=ROOT, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == maken_x.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_tales_destiny_scope as tales_destiny
    if scope.get('sourceMethod') == tales_destiny.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == tales_destiny.TITLE] if article else []
        if len(boxes) != 1:
            return False
        replayed = tales_destiny.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == tales_destiny.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_lunar_gakuen_scope as lunar_gakuen
    if scope.get('sourceMethod') == lunar_gakuen.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        if len(boxes) != 1:
            return False
        replayed = lunar_gakuen.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == lunar_gakuen.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_metal_slader_scope as metal_slader
    if scope.get('sourceMethod') == metal_slader.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == metal_slader.TITLE] if article else []
        if len(boxes) != 1:
            return False
        replayed = metal_slader.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == metal_slader.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_puyo_puyon_scope as puyo_puyon
    if scope.get('sourceMethod') == puyo_puyon.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        if len(boxes) != 1:
            return False
        replayed = puyo_puyon.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest)
        return (replayed is not None and scope == replayed and hardware.get('sourceHoldsBeforeOriginalProductScope') == []
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == puyo_puyon.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_metal_max_scope as metal_max
    import console_metal_max_2_scope as metal_max_2
    if metal_max_case := {metal_max.METHOD: metal_max, metal_max_2.METHOD: metal_max_2}.get(scope.get('sourceMethod')):
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == metal_max_case.TITLE] if article else []
        if len(boxes) != 1:
            return False
        replayed = metal_max_case.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == metal_max_case.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_darkstalkers_tower_scope as darkstalkers_tower
    if scope.get('sourceMethod') == darkstalkers_tower.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == darkstalkers_tower.TITLE] if article else []
        if len(boxes) != 1:
            return False
        replayed = darkstalkers_tower.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == darkstalkers_tower.SOURCE_HOLDS
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == darkstalkers_tower.PLATFORMS
                and hardware.get('effectiveInitialReleaseYear') == darkstalkers_tower.YEAR
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_stuntman_scope as stuntman
    if scope.get('sourceMethod') == stuntman.SCOPE_METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == stuntman.TITLE] if article else []
        if len(boxes) != 1:
            return False
        replayed = stuntman.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == stuntman.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_ys_mask_of_sun as ys_mask
    if scope.get('sourceMethod') == ys_mask.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        replayed = ys_mask.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest) if len(boxes) == 1 else None
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == ys_mask.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_tengai_makyo_ii as tengai_ii
    if scope.get('sourceMethod') == tengai_ii.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        replayed = tengai_ii.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest) if len(boxes) == 1 else None
        return (replayed is not None and scope == replayed and hardware.get('holds') == []
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == tengai_ii.SOURCE_HOLDS
                and hardware.get('effectivePlatforms') == tengai_ii.PLATFORMS and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_daffy_marvin_scope as daffy
    if scope.get('sourceMethod') == daffy.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == daffy.TITLE] if article else []
        if len(boxes) != 1:
            return False
        replayed = daffy.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == daffy.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_goemon_original_scope as goemon
    if scope.get('sourceMethod') == goemon.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == goemon.TITLE] if article else []
        if len(boxes) != 1:
            return False
        replayed = goemon.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == goemon.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_nba_courtside_scope as courtside
    if scope.get('sourceMethod') == courtside.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == courtside.SOURCE_TITLE] if article else []
        if len(boxes) != 1:
            return False
        replayed = courtside.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == courtside.PLATFORMS
                and hardware.get('effectiveNonConsolePlatforms') == [])
    import console_buzz_junior_scope as buzz
    if scope.get('sourceMethod') == buzz.METHOD:
        from console_metadata_quality import applied_field_review
        article = wiki or frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = snapshot_game_boxes(article) if article else []
        if len(boxes) != 1 or game['id'] not in buzz.PRODUCTS:
            return False
        replayed = buzz.supporting_proof(game, article, boxes[0], hardware,
            applied_field_review(game, 'platforms', review_document), root=ROOT, digest=digest)
        return (replayed is not None and scope == replayed
                and hardware.get('sourceHoldsBeforeOriginalProductScope') == ['selected-source-console-hardware-missing-from-record']
                and hardware.get('holds') == [] and hardware.get('effectivePlatforms') == buzz.PS2
                and hardware.get('effectiveNonConsolePlatforms') == [])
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
    resolved = {'selected-source-console-hardware-missing-from-record', 'selected-source-reports-nonconsole-hardware'}
    if scope.get('sourceMethod') == 'nintendo-scheduled-edition-v1':
        from console_metadata_quality import extract_supplemental_html
        from console_retained_editions import scheduled_edition_is_separate
        if (hardware.get('sourceReleaseStatus') != 'future-release-date'
                or not scheduled_edition_is_separate(game, boxes[0], scope, AS_OF, root=ROOT,
                                                     extract=extract_supplemental_html, digest=digest)):
            return False
        resolved.add('selected-source-release-status-unresolved')
    if not isinstance(before, list) or hardware.get('holds') != [hold for hold in before if hold not in resolved]:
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


def eligibility_research_errors(game, source, document=None, *, verified_scope=False):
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
    if bound and verified_scope:
        from console_dsi_subset_scope import required
        from console_dragonbone_campaign_scope import required as dragonbone_required
        if required(game) or dragonbone_required(game):
            return []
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
    import console_bomberman_jetters_credits as bomberman_jetters
    candidates = [proof for proof in review.get('tagEvidence', [])
                  if str(proof.get('basis', '')).startswith('affirmative-explicit-phrase:')
                  and (proof.get('tag') in {'Flight', 'Visual Novel'}
                       or (game.get('id') == bomberman_jetters.GAME_ID and proof.get('tag') == 'Nonlinear'))]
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
        if bomberman_jetters.predecessor_nonlinear(game, proof, text):
            errors.append('automatic gameplay proof describes earlier Bomberman Generation: ' + proof['tag'])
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


def audited_classic_post_claim(extracted, url, title, observed):
    from console_primary_release_artifact import (COOKIE_CREAM_PS3_ROSTER, CTR, CTR_PS1_CHART, MIDNIGHT_CLUB_PS3_ROSTER,
                                                  PS_CLASSIC_FAQ, R4, R4_PS1_DOWNLOADS, VITA_PS1_ROSTER)
    text = extracted['text']
    lines = text.splitlines()
    heading = (extracted['headings'] or [''])[0]
    if url == VITA_PS1_ROSTER and title in {CTR,R4}:
        row = ['CTR: Crash Team Racing','SCEE'] if title == CTR else ['Ridge Racer Type 4','NAMCO BANDAI GAMES EUROPE S.A.S.']
        opening = 'Here is a list of PSone Classics titles that will be available for download on 29th August:'
        index = lines.index(opening)
        end = lines.index('Latest News',index)
        if (heading != 'PS Vita System Software Update (v1.80) – The Full PSone Classics Line-up'
                or lines[0] != 'August 27, 2012'
                or 'available for download directly on your PS Vita via PlayStation Store' not in '\n'.join(lines[:index])
                or sum(lines[i:i+2] == row for i in range(index+1,end-1)) != 1):
            return None
        platforms, dates, layout, quotes = ['PS Vita'], {'PS Vita':'2012-08-29'}, 'playstation-vita-dated-psone-roster', [opening,'\n'.join(row)]
    elif url == CTR_PS1_CHART and title == CTR:
        publication = 'December 11, 2014'
        row = ['10','CTR: Crash Team Racing (PS3/PSP)']
        begin = lines.index('PS Classics')
        end = lines.index('Did you like this?', begin)
        if (heading != 'PlayStation Store: November’s Top Sellers' or not lines[0].startswith(publication)
                or sum(lines[i:i+2] == row for i in range(begin+1,end-1)) != 1
                or not datetime.date(2014,12,11) <= min(observed, AS_OF)):
            return None
        platforms, dates = ['PlayStation 3','PSP'], {}
        layout, quotes = 'playstation-dated-psone-sales', [publication,'PS Classics','\n'.join(row)]
    elif url == R4_PS1_DOWNLOADS and title == R4:
        section = 'Classici PSone (PS3 e PSP)'
        row = 'Ridge Racer Type 4 (€4.99) Rating: PEGI 3'
        index = lines.index(section)
        if (heading != 'Aggiornamento del PlayStation Store del 6 Giugno 2011'
                or lines[0] != '6 Giugno, 2011' or section not in extracted['headings']
                or lines[index+1:index+3] != [row,'Add-On (PS3)'] or lines.count(section) != 1):
            return None
        platforms, dates = ['PlayStation 3','PSP'], {'PlayStation 3':'2011-06-06','PSP':'2011-06-06'}
        layout, quotes = 'playstation-italy-dated-psone-download', ['6 Giugno, 2011',section,row]
    elif url == PS_CLASSIC_FAQ and title == R4:
        source = lines.index('Q: Which games are pre-loaded on PlayStation Classic?')
        end = lines.index('*Denotes a title based on the PAL version',source)
        row = 'R4 Ridge Racer Type 4'
        when = 'will be available December 3, 2018'
        lead = '\n'.join(lines[:source])
        if (heading != 'PlayStation Classic: The (Miniature) Ultimate FAQ' or when not in lead
                or 'is preloaded with 20 games' not in lead or lines[source+1:end].count(row) != 1):
            return None
        platforms, dates = ['PlayStation Classic'], {'PlayStation Classic':'2018-12-03'}
        layout, quotes = 'playstation-classic-included-original', [when,row]
    elif url == MIDNIGHT_CLUB_PS3_ROSTER and title == 'Midnight Club: Street Racing':
        stamp = 'May 22, 2013'
        section = 'PS2 Classics Available on PSN:'
        device = 'another Rockstar Games PS2 Classic coming up for you to download to your PS3.'
        service = 'our latest PS2 Classics release on PlayStation Network'
        index = lines.index(section)
        lead = '\n'.join(lines[:index])
        if (heading != 'The Warriors Coming Next Week to PSN' or not lines[0].startswith(stamp)
                or lines.count(section) != 1 or not all(value in lead for value in (device, service))
                or lines[index+1].split(' | ').count(title) != 1
                or not datetime.date(2013,5,22) <= min(observed, AS_OF)):
            return None
        platforms, dates = ['PlayStation 3'], {}
        layout, quotes = 'playstation-dated-ps2-ps3-roster', [stamp, device, service, section, title]
    elif url == COOKIE_CREAM_PS3_ROSTER and title == 'The Adventures of Cookie & Cream':
        stamp, section = 'November 5, 2013', 'PS2 Classic'
        row = title + ' ($9.99)'
        own_play = 'Players must guide the two cartoonish, bunny-like characters (Cookie and Cream) through parallel courses'
        index = lines.index(section)
        if (heading != 'PlayStation Store Update' or not lines[0].startswith(stamp)
                or lines[:index].count('PS3 Full Games') != 1 or lines.count(section) != 1
                or index + 2 >= len(lines)
                or lines[index+1] != row or own_play not in lines[index+2]):
            return None
        platforms, dates = ['PlayStation 3'], {'PlayStation 3': '2013-11-05'}
        layout, quotes = 'playstation-dated-cookie-cream-ps2-classic', [stamp, section, row, own_play]
    elif url == 'https://blog.playstation.com/2011/11/29/playstation-store-update-215/' and title == 'Tak 2: The Staff of Dreams':
        stamp, section, row = 'November 29, 2011', 'PS2 Classics', 'Tak 2 Staff Of Dreams ($9.99)'
        release = 'Tak is back! It’s time to bravely venture outside the pupanunu tribe and discover adventure!'
        index = lines.index(section)
        if (heading != 'PlayStation Store Update' or not lines[0].startswith(stamp)
                or lines[:index].count('PS3 Full Games') != 1 or lines.count(section) != 1
                or lines[index+1:index+3] != [row, release] or observed < datetime.date(2011, 11, 29)):
            return None
        platforms, dates = ['PlayStation 3'], {'PlayStation 3': '2011-11-29'}
        layout, quotes = 'playstation-dated-tak-2-ps2-classic', [stamp, section, row, release]
    elif (url == 'https://blog.playstation.com/archive/2012/03/21/heads-up-game-store-update-21st-march-2012/'
          and title == 'Tak: The Great Juju Challenge'):
        stamp, section = 'March 21, 2012', 'PS2 Games'
        row = [title, 'Prices: £7.99, €9.99, AU$15.95', 'PEGI: 3', 'Availability: All']
        index = lines.index(section)
        if (heading != '‘Heads-Up’ Game Store Update 21st March 2012' or lines[0] != stamp
                or not any(line.startswith('For PlayStation 3 ') for line in lines[:index]) or lines.count(section) != 1
                or lines[index+1:index+6] != [*row, 'PS3 Downloadable Content'] or observed < datetime.date(2012, 3, 21)):
            return None
        platforms, dates = ['PlayStation 3'], {'PlayStation 3': '2012-03-21'}
        layout, quotes = 'playstation-dated-great-juju-ps2-classic', [stamp, section, '\n'.join(row)]
    else:
        return None
    return {'layout':layout,'originalTitle':title,'platforms':platforms,'releaseDates':dates,
            'observedAvailableOn':observed.isoformat(),'quotes':quotes}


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
        import console_crash_bash_release
        import console_evercade_release
        import console_fu_un_bakumatsu as bakumatsu
        import console_metal_slader_scope as metal_slader
        import console_metal_max_scope as metal_max
        import console_puyo_puyon_scope as puyo_puyon
        from console_primary_release_artifact import (CLASSIC_POSTS, CLAY_FIGHTER_WII, JAK_COLLECTION_LAUNCHES, LANGRISSER_IV_ARCHIVES, LOST_LEVELS_GBA,
                                                       LOST_LEVELS_SOURCES, R4, R4_STORE, SEGA_ARCHIVE_LAUNCH,
                                                       SHADOW_PS2_ARCHIVE, SUPER_RETURN_JEDI_WII, VERONICA_PS4,
                                                       lost_levels_claim, release_claim)
        sly_vita_launch = '/2014/05/27/the-sly-cooper-collection-arrives-on-ps-vita-today/'
        sly_ps3_store = '/2011/11/29/playstation-store-update-215/'
        later_observation = (url.hostname == 'store.playstation.com' and url.path.startswith('/en-us/concept/')
                             or url.hostname == 'blog.playstation.com'
                             and url.path in {sly_vita_launch, sly_ps3_store, *JAK_COLLECTION_LAUNCHES}
                             or proof['sourceUrl'] in CLASSIC_POSTS
                             or proof['sourceUrl'] in {SHADOW_PS2_ARCHIVE, bakumatsu.PS3_URL, LANGRISSER_IV_ARCHIVES}
                             or proof['sourceUrl'] in {console_crash_bash_release.LAUNCH, console_crash_bash_release.VITA_ROSTER}
                             or proof['sourceUrl'] in {CLAY_FIGHTER_WII, SUPER_RETURN_JEDI_WII, VERONICA_PS4}
                             or proof['sourceUrl'] in console_evercade_release.RELEASES
                             or (metal_slader.is_original(game) and proof['sourceUrl'] in metal_slader.VIRTUAL_CONSOLE_URLS)
                             or metal_max.virtual_console_game(game, proof['sourceUrl'])
                             or (puyo_puyon.is_original(game) and proof['sourceUrl'] == puyo_puyon.SEGA_ARCHIVES)
                             or (game.get('id') == 'wikidata-Q631331' and proof['sourceUrl'] in LOST_LEVELS_SOURCES))
        latest_observation = datetime.datetime.now(datetime.timezone.utc).date() if later_observation else AS_OF
        image_labels = proof['sourceUrl'] == LOST_LEVELS_GBA
        extraction = 'visible-html-with-image-labels-v1' if image_labels else 'visible-html-v2'
        if (not public_url(proof['sourceUrl']) or url.port is not None or observed > latest_observation
                or artifact.get('sourceId') != source_id or artifact.get('sourceUrl') != proof['sourceUrl']
                or artifact.get('finalUrl') != proof['sourceUrl'] or artifact.get('extractionVersion') != extraction
                or artifact.get('rawFile') != '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'):
            return False
        path = (ROOT / artifact['rawFile']).resolve()
        if not path.is_relative_to((ROOT / '.cache/console-expansion-3/supplemental/raw').resolve()):
            return False
        raw = path.read_bytes()
        from console_metadata_quality import extract_supplemental_html
        extracted = extract_supplemental_html(raw, include_image_labels=image_labels)
        if (hashlib.sha256(raw).hexdigest() != artifact.get('rawSha256')
                or digest(extracted['text']) != artifact.get('textSha256') or extracted['title'] != artifact.get('title')):
            return False
        text, title, dates, quotes = extracted['text'], game['name'], {}, []
        if proof['sourceUrl'] in {CLAY_FIGHTER_WII, SUPER_RETURN_JEDI_WII}:
            from console_metadata_quality import supplemental_title_key
            expected = release_claim(extracted, proof['sourceUrl'], game, observed.isoformat(), supplemental_title_key)
            return (artifact.get('releaseClaim') == expected and proof.get('platforms') == expected['platforms']
                    and 'Wii' in game.get('platforms', [])
                    and datetime.date.fromisoformat(expected['releaseDates']['Wii']) <= min(observed, AS_OF))
        if url.hostname == 'www.nintendo.com' and url.path.startswith('/en-gb/Games/'):
            if title in extracted['headings'] and title in extracted['title']:
                for device in ['Wii', 'Wii U', 'New Nintendo 3DS', 'Nintendo 3DS']:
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
        elif proof['sourceUrl'] in LOST_LEVELS_SOURCES:
            expected = lost_levels_claim(extracted, proof['sourceUrl'], game, observed.isoformat())
            return (artifact.get('releaseClaim') == expected and proof.get('platforms') == expected['platforms']
                    and set(expected['platforms']).issubset(game.get('platforms', []))
                    and all(game['year'] <= int(value[:4]) and datetime.date.fromisoformat(value) <= min(observed, AS_OF)
                            for value in expected['releaseDates'].values()))
        elif proof['sourceUrl'] in metal_slader.VIRTUAL_CONSOLE_URLS:
            expected = metal_slader.virtual_console_claim(extracted, proof['sourceUrl'], game, observed.isoformat())
            return (artifact.get('releaseClaim') == expected and proof.get('platforms') == expected['platforms']
                    and set(expected['platforms']).issubset(game.get('platforms', []))
                    and all(game['year'] <= int(value[:4]) and datetime.date.fromisoformat(value) <= min(observed, AS_OF)
                            for value in expected['releaseDates'].values()))
        elif proof['sourceUrl'] in metal_max.VIRTUAL_CONSOLE_URLS:
            expected = metal_max.virtual_console_claim(extracted, proof['sourceUrl'], game, observed.isoformat())
            return (artifact.get('releaseClaim') == expected and proof.get('platforms') == expected['platforms']
                    and set(expected['platforms']).issubset(game.get('platforms', []))
                    and all(game['year'] <= int(value[:4]) and datetime.date.fromisoformat(value) <= min(observed, AS_OF)
                            for value in expected['releaseDates'].values()))
        elif proof['sourceUrl'] == puyo_puyon.SEGA_ARCHIVES:
            expected = puyo_puyon.archives_claim(extracted, proof['sourceUrl'], game, observed.isoformat())
            return (artifact.get('releaseClaim') == expected and proof.get('platforms') == expected['platforms']
                    and set(expected['platforms']).issubset(game.get('platforms', []))
                    and all(game['year'] <= int(value[:4]) and datetime.date.fromisoformat(value) <= min(observed, AS_OF)
                            for value in expected['releaseDates'].values()))
        elif proof['sourceUrl'] == bakumatsu.PS3_URL:
            expected = bakumatsu.release_claim(extracted, game, observed.isoformat())
            return (artifact.get('releaseClaim') == expected and proof.get('platforms') == expected['platforms']
                    and 'PlayStation 3' in game.get('platforms', [])
                    and datetime.date.fromisoformat(expected['releaseDates']['PlayStation 3']) <= min(observed, AS_OF))
        elif proof['sourceUrl'] == VERONICA_PS4:
            expected = release_claim(extracted, VERONICA_PS4, game, observed.isoformat(), supplement_title_key)
            return (artifact.get('releaseClaim') == expected == {
                        'layout': 'playstation-dated-code-veronica-x-ps4-conversion',
                        'originalTitle': 'Resident Evil – Code: Veronica', 'platforms': ['PlayStation 4'],
                        'releaseDates': {'PlayStation 4': '2017-05-09'}, 'observedAvailableOn': observed.isoformat(),
                        'quotes': ['Resident Evil Code: Veronica X',
                                   'Plattform:PS4Veröffentlichung:9.5.2017Herausgeber:CE EUROPE LIMITEDGenres:Horror, Horror, Action',
                                   'Dieser Titel wurde von der Original-PlayStation®2-Version für das PS4™-System umgewandelt.'],
                    } and proof.get('platforms') == ['PlayStation 4'] and 'PlayStation 4' in game.get('platforms', [])
                    and datetime.date(2017, 5, 9) <= min(observed, AS_OF))
        elif proof['sourceUrl'] == LANGRISSER_IV_ARCHIVES:
            product = 'ラングリッサーIV＆V FINAL EDITION'
            release = product + '\n(株)エクストリーム\n配信日\n2009年11月25日'
            own_campaign = ('シリーズ中、最も完成された「V」のゲームシステムを「IV」にも導入。'
                            '快適なゲーム環境で「IV」「V」をプレイできます。')
            devices = 'この作品は、PS3®／PS Vita／PS Vita TV／PSP®で楽しめます。'
            format_card = 'フォーマット\nPS3®\nPS Vita\nPS Vita TV\nPSP®'
            if (game.get('id') != 'wikidata-Q1989010' or title != 'Langrisser IV' or game.get('year') != 1997
                    or product not in extracted['headings'] or not extracted['title'].startswith(product + ' |')
                    or not all(text.count(value) == 1 for value in (release, own_campaign, devices, format_card))
                    or '販売形態\nダウンロード' not in text or 'ゲームアーカイブスの種類\nPS1' not in text
                    or not datetime.date(2019, 12, 13) <= min(observed, AS_OF)):
                return False
            platforms, dates = ['PlayStation 3', 'PSP', 'PS Vita'], {'PlayStation 3': '2009-11-25', 'PSP': '2009-11-25'}
            quotes, layout = [release, own_campaign, devices, format_card], 'playstation-japan-released-langrisser-iv-bundle'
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
        elif proof['sourceUrl'] == SHADOW_PS2_ARCHIVE:
            launch = artifact['launchArtifact']
            launch_id = digest(SEGA_ARCHIVE_LAUNCH)[:24]
            launch_file = '.cache/console-expansion-3/supplemental/raw/' + launch_id + '.html'
            launch_path = (ROOT / launch_file).resolve()
            launch_observed = datetime.datetime.fromisoformat(launch['fetchedAt']).date()
            if (launch['sourceUrl'] != SEGA_ARCHIVE_LAUNCH or launch['finalUrl'] != SEGA_ARCHIVE_LAUNCH
                    or launch['sourceId'] != launch_id or launch['rawFile'] != launch_file
                    or launch['extractionVersion'] != 'visible-html-v2'
                    or not datetime.date(2013,6,19) <= launch_observed <= latest_observation
                    or not launch_path.is_relative_to((ROOT / '.cache/console-expansion-3/supplemental/raw').resolve())
                    or b'jp0177npjd00041_000000000000000000.html' not in raw):
                return False
            launch_raw = launch_path.read_bytes()
            announcement = extract_supplemental_html(launch_raw)
            lines = announcement['text'].splitlines()
            index = lines.index('2013年6月19日(水)')
            headline = '・【PS2アーカイブス】『シャドウ・ザ・ヘッジホッグ』本日より配信開始！'
            own_card_row = 'ＰＳ３\nシャドウ・ザ・ヘッジホッグ'
            statement = 'PS3®ユーザーの皆様は、セガのPS2®向けタイトルをダウンロード販売でお楽しみいただけます。'
            if (game['id'] != 'wikidata-Q1140411' or title != 'Shadow the Hedgehog' or game['year'] != 2005
                    or hashlib.sha256(launch_raw).hexdigest() != launch['rawSha256']
                    or digest(announcement['text']) != launch['textSha256']
                    or announcement['title'] != launch['title'] or announcement['title'] != 'セガ アーカイブス｜ＳＥＧＡ'
                    or headline not in lines[index+1:index+5] or statement not in text
                    or text.count('\n' + own_card_row + '\n') != 1 or extracted['title'] != 'セガ ＰＳ２(R)アーカイブス｜ＳＥＧＡ'):
                return False
            row = lines.index(headline,index+1)
            platforms, dates = ['PlayStation 3'], {'PlayStation 3':'2013-06-19'}
            quotes, layout = [statement,own_card_row,'\n'.join(lines[index:row+1])], 'sega-ps2-archive-dated-ps3-download'
        elif proof['sourceUrl'] == console_crash_bash_release.LAUNCH:
            crash = console_crash_bash_release
            if (game.get('id') != 'wikidata-Q597808' or title != 'Crash Bash' or game.get('year') != 2000
                    or proof.get('sourceMethod') != crash.SOURCE_METHOD):
                return False
            alias, _ = crash.read_archived_document(artifact['localizedTitleArtifact'], crash.ALIAS, root=ROOT,
                through=latest_observation, extract=extract_supplemental_html)
            shell, shell_bytes = crash.read_archived_document(artifact['sonyProductShell'], crash.SONY, root=ROOT,
                through=latest_observation, extract=extract_supplemental_html, final=crash.SONY_ERROR)
            card = crash.archived_card(crash.read_archived_document(artifact['preservedStoreCopy'], crash.STORE_COPY,
                root=ROOT, through=latest_observation))
            lines = text.splitlines()
            date = '(2008年3月21日)'
            section = '【「ゲームアーカイブス」3月21日販売開始タイトル(PS3・PSPでプレイ可能)】'
            index = lines.index(section)
            card_title = 'クラッシュ・バンディクー カーニバル'
            row = f'「{card_title}」(SCEJ)※'
            alias_row = 'Crash Bash (aka Crash Bandicoot Carnival)'
            report = [line for line in lines if line.startswith('株式会社ソニー・コンピュータエンタテインメント(SCEJ)は、')
                      and line.endswith('PS3・PSPでプレイ可能なプレイステーション規格のタイトルを、3月21日に追加した。価格は各600円。')]
            author, _, announcement, roster, *_ = alias['text'].split('Six PS1 games hit Japanese PSN\n', 1)[1].splitlines()
            if (lines.count(date) != 1 or len(report) != 1
                    or extracted['headings'] != ['SCEJ、「ゲームアーカイブス」「METAL GEAR SOLID」など6タイトル追加']
                    or lines[index+1:index+7].count(row) != 1 or roster != 'Atelier Elie'
                    or author != 'Posted Mar 21st 2008 12:30PM by Majed Athab'
                    or not announcement.startswith('Several PS1 games have hit the Japanese PSN today.')
                    or alias['text'].splitlines().count(alias_row) != 1
                    or shell['title'] != 'PlayStationPlayStation'
                    or b'"productId":"JP9000-NPJI00061_00-0000000000000002"' not in shell_bytes
                    or b'game-title is required but is empty with status code 204' not in shell_bytes
                    or (card.get(167, '').replace('　', ' '), card.get(168), card.get(182), card.get(173))
                    != (card_title, '## Description', crash.OWN_HARDWARE, crash.PSP_SOLO)
                    or (card.get(154), card.get(163), card.get(176), card.get(189))
                    != ('2008/03/21', '【46†Sony Interactive Entertainment】', '■発売年月日：2000年12月14日',
                        'Crash Bandicoot Carnival TM & ©2000 Universal Interactive Studios, Inc.')
                    or 'npji00061_7.png†j.dl.playstation.net' not in card.get(169, '')):
                return False
            platforms = ['PlayStation 3', 'PSP']
            dates = dict.fromkeys(platforms, '2008-03-21')
            quotes = [date, report[0], section, row, alias_row, crash.OWN_HARDWARE, crash.PSP_SOLO]
            layout = 'playstation-japan-localized-original-download'
        elif proof['sourceUrl'] == console_crash_bash_release.VITA_ROSTER:
            crash = console_crash_bash_release
            if (game.get('id') != 'wikidata-Q597808' or title != 'Crash Bash' or game.get('year') != 2000
                    or proof.get('sourceMethod') != crash.VITA_METHOD):
                return False
            alias, _ = crash.read_archived_document(artifact['localizedTitleArtifact'], crash.ALIAS, root=ROOT,
                through=latest_observation, extract=extract_supplemental_html)
            index, index_bytes = crash.read_archived_document(artifact['publisherIndexArtifact'], crash.VITA_INDEX, root=ROOT,
                through=latest_observation, extract=extract_supplemental_html)
            document_title = 'PlayStation®Vita 我が青春・ダウンロード 600タイトル以上！'
            heading = '2012/8/28公開 タイトル一覧'
            marked_title = 'クラッシュ・バンディクー® カーニバル'
            rights = '©2012 Sony Computer Entertainment Inc. All Rights Reserved.'
            alias_row = 'Crash Bash (aka Crash Bandicoot Carnival)'
            lines = text.splitlines()
            start, stop = lines.index(heading), lines.index(rights)
            products = lines[start:stop]
            if (extracted['title'] != document_title or index['title'] != document_title
                    or extracted['headings'] != [heading] or rights not in index['text']
                    or b'<a href="lineup01.html">' not in index_bytes
                    or products.count(marked_title) != 1 or products.index(marked_title) < products.index('販売価格（円）')
                    or products[products.index(marked_title)+1] != '600'
                    or alias['headings'][:1] != ['Six PS1 games hit Japanese PSN']
                    or alias['text'].splitlines().count(alias_row) != 1):
                return False
            platforms, dates = ['PS Vita'], {'PS Vita':'2012-08-28'}
            quotes, layout = [document_title, heading, marked_title + '\n600', alias_row], 'playstation-japan-vita-dated-localized-roster'
        elif proof['sourceUrl'] in console_evercade_release.RELEASES:
            expected = console_evercade_release.replay(extracted, proof['sourceUrl'], game, observed.isoformat(), artifact, ROOT)
            platforms, dates, quotes, layout = (expected[key] for key in ('platforms', 'releaseDates', 'quotes', 'layout'))
        elif proof['sourceUrl'] in CLASSIC_POSTS and (url.path != sly_ps3_store or title == 'Tak 2: The Staff of Dreams'):
            expected = audited_classic_post_claim(extracted, proof['sourceUrl'], title, observed)
            if expected is None:
                return False
            platforms, dates, quotes, layout = (expected[key] for key in ('platforms','releaseDates','quotes','layout'))
        elif url.hostname == 'store.playstation.com' and url.path.startswith('/en-us/concept/'):
            heading = extracted['headings'][0] if extracted['headings'] else ''
            numbered_console = proof['sourceUrl'] != R4_STORE or title != R4
            if not numbered_console:
                heading = heading.removesuffix(' PS4 & PS5')
            console = 'PlayStation®2' if numbered_console else 'PlayStation®'
            original = 'Experience ' + heading + ' originally released on the ' + console + ' console'
            conversion = 'This title has been converted from the ' + console + ' version to the PlayStation®4 and PlayStation®5 consoles'
            card = re.search(r'(?m)^Platform:PS4, PS5Release:(\d{1,2}/\d{1,2}/\d{4})Publisher:', text)
            if (supplement_title_key(heading) != supplement_title_key(title) or not heading
                    or original not in text or conversion not in text or not card):
                return False
            released = datetime.datetime.strptime(card[1], '%m/%d/%Y').date()
            if released > observed:
                return False
            platforms = ['PlayStation 4', 'PlayStation 5']
            dates = dict.fromkeys(platforms, released.isoformat())
            layout = 'playstation-dated-ps2-classic-download' if numbered_console else 'playstation-dated-ps1-classic-download'
            quotes = [original, conversion, card[0]]
        elif url.hostname == 'blog.playstation.com' and url.path == sly_vita_launch:
            heading = 'The Sly Cooper Collection Arrives on PS Vita Today'
            quotes = ['May 27, 2014', 'The Sly Collection is launching today on PS Vita!',
                      ('The Sly Collection is a single purchase that features the original Sly Cooper, '
                       'Sly 2: Band of Thieves, and Sly 3: Honor Among Thieves'),
                      'All three games have been remastered in widescreen HD']
            if (title != 'Sly 3: Honor Among Thieves' or extracted['headings'][:1] != [heading]
                    or text.split('\n', 1)[0] != quotes[0] or any(text.count(quote) != 1 for quote in quotes[1:])):
                return False
            platforms, dates, layout = ['PS Vita'], {'PS Vita': '2014-05-27'}, 'playstation-vita-released-sly-collection'
        elif url.hostname == 'blog.playstation.com' and url.path in JAK_COLLECTION_LAUNCHES:
            platform, released, publication, heading, *assertions = JAK_COLLECTION_LAUNCHES[url.path]
            if (title != 'Jak and Daxter: The Precursor Legacy' or extracted['headings'][:1] != [heading]
                    or not text.split('\n', 1)[0].startswith(publication)
                    or any(text.count(assertion) != 1 for assertion in assertions)):
                return False
            platforms, dates = [platform], {platform: released}
            quotes, layout = [publication, *assertions], 'playstation-released-jak-collection'
        elif url.hostname == 'blog.playstation.com' and url.path == sly_ps3_store:
            publication = 'November 29, 2011'
            quote = (title + ' ($9.99)\n'
                     'The Thieving Gang Returns for their Greatest Heist Ever! Now Remastered in HD for the PS3 system!')
            if (title != 'Sly 3: Honor Among Thieves' or extracted['headings'][:1] != ['PlayStation Store Update']
                    or not text.split('\n', 1)[0].startswith(publication) or text.count(quote) != 1):
                return False
            platforms, dates = ['PlayStation 3'], {'PlayStation 3': '2011-11-29'}
            quotes, layout = [publication, quote], 'playstation-ps3-sly-dated-store-download'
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
                and all(game['year'] <= int(date[:4]) and datetime.date.fromisoformat(date) <= min(observed, AS_OF)
                        for date in dates.values()))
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
    import console_kingdom_hearts_coded_profile as coded
    if identity == coded.GAME_ID:
        return [] if coded.valid(game, review, metadata_reviews, ROOT) else [
            prefix + 'original i-mode profile lacks reproducible release and gameplay proofs']
    from console_primary_product_profile import KIND as PRIMARY_PRODUCT_PROFILE
    if (review.get('sourceIdentity') or {}).get('sourceType') == PRIMARY_PRODUCT_PROFILE:
        from console_primary_product_profile_audit import errors as primary_product_errors
        from types import SimpleNamespace
        return primary_product_errors(game, review, metadata_reviews, SimpleNamespace(**globals()))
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
    if (source.get("wikidata") != qid or not public_url(source.get("sourceUrl"))
            or not source.get("sourceRevision") or not HASH.fullmatch(source.get("revisionWikitextSha256", ""))):
        errors.append(prefix + "missing frozen exact-product quality source")
    hardware = review.get('sourceHardwareReview') or {}
    hardware_proof = hardware.get('evidence') or []
    import console_retained_remaster_audit
    from types import SimpleNamespace
    remaster_context = SimpleNamespace(**globals())
    if (hardware.get('retainedRemasterHardwareReview') or console_retained_remaster_audit.required(game, source, remaster_context)):
        if not console_retained_remaster_audit.valid(game, source, hardware, metadata_reviews, remaster_context):
            errors.append(prefix + 'retained remaster hardware lacks independently replayable publisher evidence')
    from console_retained_editions import required as edition_review_required, supporting_proof as retained_console_edition_proof
    import console_dsi_subset_scope
    import console_stardust_scope
    requires_dsi_scope = console_dsi_subset_scope.required(game)
    requires_stardust_scope = console_stardust_scope.required(game)
    verified_dsi_scope = verified_stardust_scope = False
    stardust_release_ledger_proof = None
    if (hardware.get('retainedConsoleEditionReview') or requires_dsi_scope or requires_stardust_scope
            or edition_review_required(game)):
        from console_metadata_quality import applied_field_review, extract_supplemental_html
        article = frozen_article(source, qid)
        boxes = snapshot_game_boxes(article) if article else []
        applied = applied_field_review(game, 'platforms', metadata_reviews)
        proof = console_stardust_scope.supporting_proof if requires_stardust_scope else retained_console_edition_proof
        if requires_dsi_scope:
            proof = console_dsi_subset_scope.supporting_proof
        expected = proof(game, article, boxes[0], applied, root=ROOT,
                         extract=extract_supplemental_html, digest=digest) if len(boxes) == 1 else None
        if expected is None or hardware.get('retainedConsoleEditionReview') != expected:
            errors.append(prefix + 'retained console editions lack the exact dated manufacturer product chain')
        elif requires_dsi_scope:
            verified_dsi_scope = (review.get('eligibilityResearchReview') or {}).get('resolution') == console_dsi_subset_scope.KIND
        elif requires_stardust_scope:
            verified_stardust_scope = True
            stardust_release_ledger_proof = {key: value for key, value in expected.items() if key not in {
                'section', 'reviewFile', 'reviewEntryId', 'reviewEntrySha256', 'sourceDescriptionSha256', 'manualReview'}}
            developer = review.get('associatedFields', {}).get('developer') or {}
            if (developer.get('values') != ['Housemarque']
                    or sum(item.get('kind') == console_stardust_scope.CREDIT_KIND for item in developer.get('evidence', [])) != 1):
                errors.append(prefix + 'Stardust exact developer partition is missing')
    import console_dragonbone_campaign_scope as dragonbone
    verified_dragonbone_scope = False
    if dragonbone.required(game):
        from console_metadata_quality import applied_field_review
        article = frozen_article(source, qid)
        boxes = snapshot_game_boxes(article) if article else []
        recorded = review.get('eligibilityResearchReview') or {}
        if len(boxes) == 1:
            evidence = dragonbone.supporting_proof(game, article, boxes[0],
                applied_field_review(game, 'platforms', metadata_reviews), root=ROOT, digest=digest)
            verified_dragonbone_scope = (evidence is not None and recorded.get('resolution') == dragonbone.KIND
                                         and recorded.get('resolutionEvidence') == evidence)
    errors += [prefix + message for message in eligibility_research_errors(game, source,
                verified_scope=verified_dsi_scope or verified_dragonbone_scope)]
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
    scheduled_edition = (original_scoped and hardware.get('originalProductScopeReview', {}).get('sourceMethod')
                         == 'nintendo-scheduled-edition-v1')
    import console_darkstalkers_tower_scope as darkstalkers_tower
    separated_precursor_chronology = (original_scoped and hardware.get('originalProductScopeReview', {}).get('sourceMethod')
                                     == darkstalkers_tower.METHOD)
    chronology = False
    import console_release_chronology_audit
    from types import SimpleNamespace
    chronology_context = SimpleNamespace(**globals())
    chronology_required = not primary_scoped and console_release_chronology_audit.required(game, source, chronology_context)
    if hardware.get('initialReleaseChronologyReview') or chronology_required:
        chronology = console_release_chronology_audit.valid(game, source, hardware, metadata_reviews, chronology_context)
        if not chronology:
            errors.append(prefix + 'release chronology lacks exact independent release proof')
    import console_f1_sensation_release as f1_sensation
    import console_asterix_release as asterix
    import console_somari_release as somari
    regional_release = chronology and hardware['initialReleaseChronologyReview']['kind'] in {f1_sensation.KIND, asterix.KIND, somari.KIND}
    if game.get('id') == f1_sensation.GAME_ID:
        from console_metadata_quality import applied_field_review
        article = frozen_article(source, qid)
        boxes = snapshot_game_boxes(article) if article else []
        scope = (f1_sensation.singleplayer_review(game, article, boxes[0], hardware,
                    applied_field_review(game, 'modes', metadata_reviews), digest) if regional_release and len(boxes) == 1 else None)
        if (not scope or review.get('originalPlayerCountReview') != scope or game.get('modes') != ['Singleplayer']
                or [item.get('tag') for item in review.get('modes', [])] != ['Singleplayer']):
            errors.append(prefix + 'original licensed NES player-count proof is incomplete')
    import console_castleween_modes as castleween_modes
    if game.get('id') == castleween_modes.GAME_ID:
        from console_metadata_quality import applied_field_review
        article = frozen_article(source, qid)
        boxes = snapshot_game_boxes(article) if article else []
        scope = (castleween_modes.replay(game, article, boxes[0], applied_field_review(game, 'modes', metadata_reviews),
                                       root=ROOT, digest=digest) if len(boxes) == 1 else None)
        if (not scope or review.get('originalPlayerCountReview') != scope or game.get('modes') != ['Singleplayer']
                or [item.get('tag') for item in review.get('modes', [])] != ['Singleplayer']):
            errors.append(prefix + 'original Castleween player-count evidence is incomplete')
    import console_selected_scope_audit
    import console_tengai_makyo_ii as tengai_ii
    if game.get('id') == tengai_ii.GAME_ID:
        from console_metadata_quality import applied_field_review
        article = frozen_article(source, qid)
        boxes = snapshot_game_boxes(article) if article else []
        scope = (tengai_ii.modes_scope(game, article, boxes[0], applied_field_review(game, 'modes', metadata_reviews),
                                      hardware, ROOT, digest) if original_scoped and len(boxes) == 1 else None)
        if (not scope or review.get('originalPlayerCountReview') != scope or game.get('modes') != tengai_ii.SOLO
                or [item.get('tag') for item in review.get('modes', [])] != tengai_ii.SOLO):
            errors.append(prefix + 'Tengai original campaign player count did not reproduce')
    selected_play = any(str(item.get('section', '')).startswith('Selected original gameplay: ')
                        for item in review.get('eligibleSourceSections', [])) or any(
        str(item.get('sourceField') or item.get('section', '')).startswith('Selected original gameplay: ')
        for field in ('objectiveEvidence', 'playFacts', 'tagEvidence', 'modes') for item in review.get(field, []))
    if selected_play:
        errors += [prefix + message for message in console_selected_scope_audit.original_gameplay_errors(
            game, review, original_scoped, frozen_article(source, game.get('externalIds', {}).get('wikidata')))]
    if ((hardware.get('status') != 'no-selected-source-contradiction' and not scoped) or hardware.get('holds')
            or (not primary_scoped and ((hardware.get('sourceReleaseStatus') is not None and not (scheduled_edition or regional_release))
                or (hardware.get('sourceInitialReleaseYear') != game.get('year') and not (chronology or separated_precursor_chronology))))
            or not hardware_proof or not all(valid_proof(item) and HASH.fullmatch(item.get('fieldSha256','')) for item in hardware_proof)):
        errors.append(prefix + 'missing or unresolved exact-product hardware/release assessment')
    claimed = classify_platforms(hardware.get('effectivePlatforms') if scoped else hardware.get('sourcePlatforms'))
    displayed = classify_platforms(game.get('platforms'))
    manual = hardware.get('recordOnlyPlatformEvidence') or {}
    import console_kirby_adventure_release as kirby_adventure
    import console_zelda_original_release as zelda_original
    import console_crackout_manual as crackout
    import console_roadsters_dual_mode as roadsters
    import console_wrestlemania_dual_mode as wrestlemania
    import console_azure_dreams_sources as azure_dreams
    exact_hardware_reviewers = {kirby_adventure.GAME_ID: kirby_adventure, zelda_original.GAME_ID: zelda_original,
                                crackout.GAME_ID: crackout, roadsters.GAME_ID: roadsters,
                                wrestlemania.GAME_ID: wrestlemania, azure_dreams.GAME_ID: azure_dreams}
    exact_hardware_kinds = {module.KIND for module in exact_hardware_reviewers.values()}
    exact_release_proof = None
    if exact_case := exact_hardware_reviewers.get(game.get('id')):
        from console_metadata_quality import applied_field_review
        article = frozen_article(source, qid)
        boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == exact_case.TITLE] if article else []
        if exact_case is azure_dreams:
            home_box = azure_dreams.select_home_box(boxes)
            boxes = [home_box] if home_box else []
        applied = applied_field_review(game, 'platforms', metadata_reviews) or {}
        proofs = [proof for proof in applied.get('evidence', []) if proof.get('kind') == exact_case.KIND]
        if (len(boxes) == len(proofs) == 1
                and exact_case.retained_hardware_valid(game, article, boxes[0], proofs[0], ROOT, digest)):
            exact_release_proof = {key: value for key, value in proofs[0].items() if key not in {
                'section', 'reviewEntryId', 'sourceDescriptionSha256', 'manualReview'}}
        else:
            errors.append(prefix + 'original hardware lacks its exact released-edition evidence')
    supported_extras = {platform for platform,proofs in manual.items() if proofs and all(
        public_url(proof.get('sourceUrl')) and proof.get('basis')
        and (proof.get('kind') != 'archived-primary-release-proof' or archived_primary_release_valid(game, proof, metadata_reviews))
        and (proof.get('kind') != console_stardust_scope.KIND or (verified_stardust_scope and {
            key: value for key, value in proof.items() if key not in {'reviewFile', 'entryId', 'checkedAt', 'reviewEntrySha256'}
        } == stardust_release_ledger_proof))
        and (proof.get('kind') not in exact_hardware_kinds or ({
            key: value for key, value in proof.items() if key not in {'entryId', 'checkedAt'}
        } == exact_release_proof and proof.get('entryId') == game['id']))
        for proof in proofs)}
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
        kind = str(proof.get('sourceKind', ''))
        if kind == 'wikipedia-plot' or section.startswith('Plot: ') or proof.get('objectiveOnly'):
            expected_kind = kind if kind.startswith('supplemental-') and section.startswith('Supplemental gameplay: ') else 'wikipedia-plot'
            if not any(item.get('section') == section and item.get('sourceKind') == expected_kind
                    and item.get('objectiveOnly') is True and item.get('sectionSha256') ==
                    (proof.get('sourceTextSha256') or proof.get('sectionSha256')) for item in objective_sections):
                label = 'objective supplemental proof' if expected_kind != 'wikipedia-plot' else 'objective plot proof'
                errors.append(prefix + label + ' lacks exact eligible original-product section')
                break
    # Evidence must resolve to the declared frozen exact-product source, or to
    # an explicit additional source binding; unrelated URLs cannot establish it.
    bindings = [source, *review.get("additionalSourceIdentities", [])]
    supplemental_errors, supplemental = supplemental_source_errors(game, review)
    errors.extend(supplemental_errors)
    from console_gameplay_variants import PROFILES, verified_variants, scoped_objective
    if identity in PROFILES:
        variants = verified_variants(game, [
            {'kind': item['claim']['sourceKind'], 'url': item['claim']['sourceUrl'],
             'platformScope': item['claim']['platformScope'], 'sourceSha256': item['claim']['rawSha256'],
             'manifestEntrySha256': item['claim']['manifestEntrySha256'], 'text': item['text'],
             'supplementalSourceId': item['entry'].get('sourceId')}
            for item in supplemental.values()
        ])
        if (not variants or review.get('gameplayVariants') != variants
                or not scoped_objective(identity, review.get('objective') or '')):
            errors.append(prefix + 'the original variants require separate gameplay objectives and verified sources')
    from console_gameplay_variants import BUBBLE_BOBBLE_PART_2, BUBBLE_BOBBLE_NES_MULTIPLAYER
    bubble_modes = [mode for mode in review.get('modes', []) if mode.get('basis') == BUBBLE_BOBBLE_NES_MULTIPLAYER]
    if identity == BUBBLE_BOBBLE_PART_2:
        if (len(bubble_modes) != 1 or bubble_modes[0].get('tag') != 'Multiplayer'
                or bubble_modes[0].get('modePlatformScope') != ['NES']
                or bubble_modes[0].get('platformScope') != ['NES']
                or game.get('modes') != ['Singleplayer', 'Multiplayer']
                or not re.fullmatch(r'In 2-Player mode, each', bubble_modes[0].get('excerpt', ''))):
            errors.append(prefix + 'the original Taito multiplayer evidence must be scoped to NES')
    elif bubble_modes:
        errors.append(prefix + 'the original Taito multiplayer evidence belongs to Bubble Bobble Part 2')
    from console_gameplay_variants import (SMUGGLERS_RUN, SMUGGLERS_GBA_MANUAL, SMUGGLERS_PS2_MANUAL,
                                          SMUGGLERS_PLAYSTATION_MULTIPLAYER, SMUGGLERS_PLAYSTATION_MODE_QUOTE, normalized)
    smugglers_modes = [mode for mode in review.get('modes', []) if mode.get('basis') == SMUGGLERS_PLAYSTATION_MULTIPLAYER]
    if identity == SMUGGLERS_RUN:
        gba_sources = [item for item in supplemental.values() if item['claim']['sourceUrl'] == SMUGGLERS_GBA_MANUAL
                       and item['claim']['platformScope'] == ['Game Boy Advance']]
        if (len(smugglers_modes) != 1 or smugglers_modes[0].get('tag') != 'Multiplayer'
                or smugglers_modes[0].get('sourceUrl') != SMUGGLERS_PS2_MANUAL
                or smugglers_modes[0].get('modePlatformScope') != ['PlayStation 2']
                or smugglers_modes[0].get('platformScope') != ['PlayStation 2']
                or smugglers_modes[0].get('excerpt') != SMUGGLERS_PLAYSTATION_MODE_QUOTE
                or len(gba_sources) != 1 or "Smuggler's Run™ is a single player game." not in normalized(gba_sources[0]['text'])
                or game.get('modes') != ['Singleplayer', 'Multiplayer']):
            errors.append(prefix + 'the original Smuggler’s Run modes must reflect each hardware manual')
    elif smugglers_modes:
        errors.append(prefix + 'the original Smuggler’s Run player count belongs to its own profile')
    from console_gameplay_variants import (YELLOW_AVENGER, YELLOW_AVENGER_PSP_MODE, YELLOW_AVENGER_PSP_MODE_QUOTE,
                                          YELLOW_AVENGER_PSP_RELEASE)
    yellow_modes = [mode for mode in review.get('modes', []) if mode.get('basis') == YELLOW_AVENGER_PSP_MODE]
    if identity == YELLOW_AVENGER:
        if (len(yellow_modes) != 1 or yellow_modes[0].get('tag') != 'Multiplayer'
                or yellow_modes[0].get('sourceUrl') != YELLOW_AVENGER_PSP_RELEASE
                or yellow_modes[0].get('modePlatformScope') != ['PSP']
                or yellow_modes[0].get('platformScope') != ['PSP']
                or yellow_modes[0].get('excerpt') != YELLOW_AVENGER_PSP_MODE_QUOTE
                or game.get('modes') != ['Singleplayer', 'Multiplayer']):
            errors.append(prefix + 'the original THQ multiplayer evidence must be scoped to the Yellow Avenger PSP release')
    elif yellow_modes:
        errors.append(prefix + 'the original THQ multiplayer evidence belongs to the Yellow Avenger')
    from console_licensed_print_variants import (TERMINATOR, TERMINATOR_GBA, TERMINATOR_GBA_MODE,
                                                 TERMINATOR_GBA_MODE_QUOTE)
    terminator_modes = [mode for mode in review.get('modes', []) if mode.get('basis') == TERMINATOR_GBA_MODE]
    if identity == TERMINATOR:
        if (len(terminator_modes) != 1 or terminator_modes[0].get('tag') != 'Multiplayer'
                or terminator_modes[0].get('sourceUrl') != TERMINATOR_GBA
                or terminator_modes[0].get('modePlatformScope') != ['Game Boy Advance']
                or terminator_modes[0].get('platformScope') != ['Game Boy Advance']
                or terminator_modes[0].get('excerpt') != TERMINATOR_GBA_MODE_QUOTE
                or game.get('modes') != ['Singleplayer', 'Multiplayer']):
            errors.append(prefix + 'Terminator 3 multiplayer must be scoped to the original Game Boy Advance release')
    elif terminator_modes:
        errors.append(prefix + 'Terminator 3 Game Link proof belongs to its own profile')
    from console_licensed_print_variants import ARAGORN, ARAGORN_HOME, ARAGORN_LAUNCH, ARAGORN_MODE, ARAGORN_MODE_QUOTE
    aragorn_modes = [mode for mode in review.get('modes', []) if mode.get('basis') == ARAGORN_MODE]
    if identity == ARAGORN:
        if (len(aragorn_modes) != 1 or aragorn_modes[0].get('tag') != 'Multiplayer'
                or aragorn_modes[0].get('sourceUrl') != ARAGORN_LAUNCH
                or aragorn_modes[0].get('modePlatformScope') != ARAGORN_HOME
                or aragorn_modes[0].get('platformScope') != ARAGORN_HOME
                or aragorn_modes[0].get('excerpt') != ARAGORN_MODE_QUOTE
                or game.get('modes') != ['Singleplayer', 'Multiplayer']):
            errors.append(prefix + 'Aragorn’s Quest Gandalf co-op must be scoped to Wii and PlayStation 3')
    elif aragorn_modes:
        errors.append(prefix + 'Aragorn’s Quest Gandalf co-op proof belongs to its own profile')
    from console_licensed_print_variants import DRAGON, DRAGON_MODE, DRAGON_MODES
    dragon_modes = [mode for mode in review.get('modes', []) if mode.get('basis') == DRAGON_MODE]
    if identity == DRAGON:
        expected = [([device], [device], url, kind, quote, 'Multiplayer')
                    for device, url, kind, quote in DRAGON_MODES]
        keys = ('platformScope', 'modePlatformScope', 'sourceUrl', 'sourceKind', 'excerpt', 'tag')
        if ([tuple(mode.get(key) for key in keys) for mode in dragon_modes] != expected
                or game.get('modes') != ['Singleplayer', 'Multiplayer']):
            errors.append(prefix + 'Dragon multiplayer must match the four distinct positive release proofs')
    elif dragon_modes:
        errors.append(prefix + 'Dragon multiplayer proof belongs to its own profile')
    from console_licensed_print_variants import ORIGINAL_MODE_PROOFS as booklet_modes
    booklet_bases = {basis for basis, _ in booklet_modes.values()}
    original_booklet_modes = [mode for mode in review.get('modes', []) if mode.get('basis') in booklet_bases]
    if identity in booklet_modes:
        basis, specs = booklet_modes[identity]
        expected = [([platform], [platform], url, 'supplemental-official-manual', quote, 'Multiplayer', basis)
                    for platform, url, quote in specs]
        keys = ('platformScope', 'modePlatformScope', 'sourceUrl', 'sourceKind', 'excerpt', 'tag', 'basis')
        if ([tuple(mode.get(key) for key in keys) for mode in original_booklet_modes] != expected
                or game.get('modes') != ['Singleplayer', 'Multiplayer']):
            errors.append(prefix + 'original booklet multiplayer evidence is missing a distinct supported platform')
    elif original_booklet_modes:
        errors.append(prefix + 'original booklet multiplayer evidence belongs to a different profile')
    import console_moonwalker_home as moonwalker
    moonwalker_modes = [mode for mode in review.get('modes', []) if mode.get('basis') == moonwalker.GENESIS_MODE]
    if identity == moonwalker.GAME_ID:
        article = frozen_article(source, qid)
        boxes = snapshot_game_boxes(article) if article else []
        master_system = [item for item in supplemental.values()
                         if item['claim']['sourceUrl'] == moonwalker.MASTER_SYSTEM_MANUAL
                         and item['claim']['platformScope'] == ['Sega Master System']]
        if (not article or not moonwalker.selected_box(game, article, boxes, digest)
                or source.get('productSelection') != moonwalker.SELECTION
                or game.get('platforms') != moonwalker.PLATFORMS
                or len(master_system) != 1 or moonwalker.MASTER_SYSTEM_SOLO_QUOTE not in master_system[0]['text']
                or len(moonwalker_modes) != 1 or moonwalker_modes[0].get('tag') != 'Multiplayer'
                or moonwalker_modes[0].get('sourceUrl') != moonwalker.GENESIS_MANUAL
                or moonwalker_modes[0].get('platformScope') != ['Sega Genesis']
                or moonwalker_modes[0].get('modePlatformScope') != ['Sega Genesis']
                or moonwalker_modes[0].get('excerpt') != moonwalker.GENESIS_MODE_QUOTE
                or game.get('modes') != ['Singleplayer', 'Multiplayer']):
            errors.append(prefix + 'Moonwalker’s original home release and player counts require separate proof')
    elif moonwalker_modes:
        errors.append(prefix + 'Moonwalker’s original Genesis two-player option belongs to its home profile')
    import console_transformers_prime_sources as transformers
    transformers_modes = [mode for mode in review.get('modes', []) if mode.get('basis') == transformers.MULTIPLAYER]
    if identity == transformers.GAME_ID:
        if (len(transformers_modes) != 1 or transformers_modes[0].get('tag') != 'Multiplayer'
                or transformers_modes[0].get('sourceUrl') != transformers.ACTIVISION_RELEASE
                or transformers_modes[0].get('modePlatformScope') != transformers.NOW_PRODUCTION_EDITIONS
                or set(transformers_modes[0].get('platformScope') or ()) != set(transformers.EDITIONS)
                or transformers_modes[0].get('excerpt') != transformers.MULTIPLAYER_QUOTE
                or game.get('modes') != ['Singleplayer', 'Multiplayer']):
            errors.append(prefix + 'the original Activision multiplayer evidence must match the three Now Production versions')
    elif transformers_modes:
        errors.append(prefix + 'the original Activision multiplayer evidence belongs to Transformers Prime')
    import console_rodea_variants as rodea
    rodea_modes = [mode for mode in review.get('modes', []) if mode.get('basis') == rodea.MULTIPLAYER]
    if identity == rodea.GAME_ID:
        if (len(rodea_modes) != 1 or rodea_modes[0].get('tag') != 'Multiplayer'
                or rodea_modes[0].get('sourceUrl') != rodea.WII_NOTICE or rodea_modes[0].get('modePlatformScope') != ['Wii']
                or rodea_modes[0].get('platformScope') != ['Wii'] or rodea_modes[0].get('excerpt') != rodea.MULTIPLAYER_QUOTE
                or game.get('modes') != ['Singleplayer', 'Multiplayer']):
            errors.append(prefix + 'the original Rodea multiplayer mode must be scoped to the original Wii disc')
    elif rodea_modes:
        errors.append(prefix + 'the original NIS Wii multiplayer evidence belongs to Rodea the Sky Soldier')
    import console_tak_variants as tak
    tak_bases = {configuration[2] for configuration in tak.HOME_MODES.values()}
    tak_modes = [mode for mode in review.get('modes', []) if mode.get('basis') in tak_bases]
    if identity in tak.HOME_MODES:
        url, source_id, basis, excerpt, comparison = tak.HOME_MODES[identity]
        sources = [item for item in supplemental.values()
                   if item['entry'].get('sourceId') == source_id]
        if (len(tak_modes) != 1 or tak_modes[0].get('tag') != 'Multiplayer'
                or tak_modes[0].get('sourceUrl') != url or tak_modes[0].get('basis') != basis
                or tak_modes[0].get('supplementalSourceId') != source_id
                or tak_modes[0].get('modePlatformScope') != tak.DREAMS_HOME or tak_modes[0].get('platformScope') != tak.DREAMS_HOME
                or tak_modes[0].get('excerpt') != excerpt or len(sources) != 1
                or comparison not in sources[0]['text'] or game.get('modes') != ['Singleplayer', 'Multiplayer']):
            errors.append(prefix + 'original Tak multiplayer must be scoped to the three reviewed home consoles')
    elif tak_modes:
        errors.append(prefix + 'the original Tak multiplayer evidence belongs to its own profile')
    import console_thq_adaptations as thq
    import console_licensed_adaptations as licensed
    family_modes, family_bases = thq.MODES | licensed.MODES, thq.MODE_BASES | licensed.MODE_BASES
    scoped_modes = [mode for mode in review.get('modes', []) if mode.get('basis') in family_bases.values()]
    if identity in family_modes:
        expected = [(devices, devices, url, kind, quote, 'Multiplayer', family_bases[identity])
                    for devices, url, kind, quote in family_modes[identity]]
        keys = ('platformScope', 'modePlatformScope', 'sourceUrl', 'sourceKind', 'excerpt', 'tag', 'basis')
        if [tuple(mode.get(key) for key in keys) for mode in scoped_modes] != expected or game.get('modes') != ['Singleplayer', 'Multiplayer']:
            errors.append(prefix + 'original multiplayer must be scoped by its verified licensed console editions')
    elif scoped_modes:
        errors.append(prefix + 'the original multiplayer evidence belongs to its own licensed profile')
    from console_kawasaki_modes import GAME_ID as kawasaki_id, MODE_BASIS as kawasaki_basis, MODES as kawasaki_modes
    racing_modes = [mode for mode in review.get('modes', []) if mode.get('basis') == kawasaki_basis]
    if identity == kawasaki_id:
        expected = [([platform], [platform], url, kind, excerpt, 'Multiplayer')
                    for platform, (url, kind, excerpt) in kawasaki_modes.items()]
        keys = ('platformScope', 'modePlatformScope', 'sourceUrl', 'sourceKind', 'excerpt', 'tag')
        if ([tuple(mode.get(key) for key in keys) for mode in racing_modes] != expected
                or game.get('modes') != ['Singleplayer', 'Multiplayer']):
            errors.append(prefix + 'exact Kawasaki competitive multiplayer must be proved on each original console')
    elif racing_modes:
        errors.append(prefix + 'the original Kawasaki competitive multiplayer evidence belongs to its own profile')
    all_proof = facts + review.get("objectiveEvidence", []) + review.get("modes", []) + hardware_proof
    all_proof += [item for info in review.get("associatedFields", {}).values() for item in info.get("evidence", [])]
    if identity == thq.ATLANTIS and sum(item.get('kind') == thq.ALTRON_CREDIT for item in all_proof) != 1:
        errors.append(prefix + 'the Atlantis developer credit must cite Altron’s original handheld product portfolio')
    if identity in licensed.DEVELOPMENT and sum(item.get('kind') == licensed.DEVELOPMENT[identity][0]
                                                for item in all_proof) != 1:
        errors.append(prefix + 'developer credits must cite the original licensed edition studio roles')
    from console_contemporary_genre import KIND as contemporary_genre_kind, FAMICOM_KIND, supporting_proof as contemporary_genre_proof
    for item in all_proof:
        if item.get('kind') in {contemporary_genre_kind, FAMICOM_KIND}:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, qid)
            boxes = snapshot_game_boxes(article) if article else []
            genre = review.get('associatedFields', {}).get('genre', {})
            applied = applied_field_review(game, 'genres', metadata_reviews)
            if (len(boxes) != 1 or item not in genre.get('evidence', []) or genre.get('values') != game.get('genres')
                    or item != contemporary_genre_proof(game, article, boxes[0], applied, ROOT)):
                errors.append(prefix + 'contemporary genre lacks exact-product archived publication evidence')
                break
            continue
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
        if item.get('kind') == console_stardust_scope.CREDIT_KIND:
            from console_metadata_quality import applied_field_review, field_values
            info = review.get('associatedFields', {}).get('developer') or {}
            credit = None
            if verified_stardust_scope and item in info.get('evidence', []):
                raw_credit = boxes[0].get('developer', '')
                values, error = field_values(raw_credit)
                if not error:
                    credit = console_stardust_scope.developer_proof(game, article, 'developer', raw_credit,
                        values, applied_field_review(game, 'developer', metadata_reviews), expected, digest)
            if not credit or credit != (info.get('values'), [item]) or game.get('developer') != 'Housemarque':
                errors.append(prefix + 'Stardust developer scope lacks the exact original and separate remake credits')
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
        import console_mystic_heroes_scope as mystic
        if item.get('kind') == mystic.CREDIT:
            from console_metadata_quality import LICENSE, applied_field_review
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            company = review.get('associatedFields', {}).get('developer') or {}
            maintained = applied_field_review(game, 'developer', metadata_reviews)
            if (len(boxes) != 1 or company.get('evidence') != [item]
                    or mystic.developer_scope(game, article, 'developer', boxes[0].get('developer'), maintained,
                                              hardware, digest, LICENSE) != (company.get('values'), [item])):
                errors.append(prefix + 'Mystic Heroes requires the home developer credit with the linked RPG excluded')
                break
            continue
        import console_steel_cage_scope as steel_cage
        if item.get('kind') == steel_cage.COMPANY_KIND:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            field = item.get('field')
            company = review.get('associatedFields', {}).get(field) or {}
            maintained = applied_field_review(game, field, metadata_reviews)
            if (len(boxes) != 1 or company.get('evidence') != [item]
                    or steel_cage.company_scope(game, article, boxes[0], field, maintained, hardware, digest)
                    != (company.get('values'), [item])):
                errors.append(prefix + 'Steel Cage original company credits or scope did not reproduce')
                break
            continue
        import console_kurokishi_credits as kurokishi
        import console_black_manta_release as black_manta
        import console_ys_mask_of_sun as ys_mask
        if item.get('kind') == ys_mask.COMPANY_PROOF:
            from console_metadata_quality import applied_field_review, field_values
            article = frozen_article(source, qid)
            boxes = snapshot_game_boxes(article) if article else []
            field = item.get('field')
            company = review.get('associatedFields', {}).get(field) or {}
            maintained = applied_field_review(game, field, metadata_reviews)
            raw = boxes[0].get(field, '') if len(boxes) == 1 else ''
            values, field_error = field_values(raw)
            if (len(boxes) != 1 or field_error or company.get('evidence') != [item]
                    or ys_mask.company_scope(game, article, field, raw, values, maintained, hardware, digest)
                    != (company.get('values'), [item])):
                errors.append(prefix + 'Ys Super Famicom original creative credits did not reproduce')
                break
            continue
        if item.get('kind') == tengai_ii.DEVELOPER_KIND:
            from console_metadata_quality import applied_field_review, field_values
            article = frozen_article(source, qid)
            boxes = snapshot_game_boxes(article) if article else []
            company = review.get('associatedFields', {}).get('developer') or {}
            maintained = applied_field_review(game, 'developer', metadata_reviews)
            raw = boxes[0].get('developer', '') if len(boxes) == 1 else ''
            values, field_error = field_values(raw)
            if (not original_scoped or len(boxes) != 1 or field_error or company.get('evidence') != [item]
                    or tengai_ii.developer_scope(game, article, raw, values, maintained, hardware, ROOT, digest)
                    != (company.get('values'), [item])):
                errors.append(prefix + 'Tengai original programming and development credits did not reproduce')
                break
            continue
        import console_metal_max_scope as metal_max
        import console_metal_max_2_scope as metal_max_2
        if item.get('kind') == metal_max_2.COMPANY_KIND:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            field = item.get('field')
            company = review.get('associatedFields', {}).get(field) or {}
            maintained = applied_field_review(game, field, metadata_reviews)
            if (len(boxes) != 1 or company.get('evidence') != [item]
                    or metal_max_2.company_scope(game, article, field, boxes[0].get(field), maintained, hardware, digest)
                    != (company.get('values'), [item])):
                errors.append(prefix + 'Metal Max 2 original and portable credits did not reproduce')
                break
            continue
        if item.get('kind') == metal_max.COMPANY_KIND:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = [box for box in snapshot_game_boxes(article) if box.get('title') == metal_max.TITLE] if article else []
            company = review.get('associatedFields', {}).get('developer') or {}
            maintained = applied_field_review(game, 'developer', metadata_reviews)
            if (len(boxes) != 1 or company.get('evidence') != [item]
                    or metal_max.company_scope(game, article, boxes[0].get('developer'), maintained, hardware,
                                               root=ROOT, digest=digest) != (company.get('values'), [item])):
                errors.append(prefix + 'Metal Max original development studios did not reproduce')
                break
            continue
        if item.get('kind') == black_manta.PUBLISHER_KIND:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            company = review.get('associatedFields', {}).get('publisher') or {}
            applied = applied_field_review(game, 'publisher', metadata_reviews)
            if (not chronology or len(boxes) != 1 or company.get('evidence') != [item]
                    or black_manta.publisher_scope(game, article, boxes[0], hardware.get('initialReleaseChronologyReview'),
                                                  applied, digest) != (company.get('values'), [item])):
                errors.append(prefix + 'Black Manta publisher lacks the exact Nintendo NES licensee and region proof')
                break
            continue
        if item.get('kind') == kurokishi.KIND:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            field = item.get('field', '')
            company = review.get('associatedFields', {}).get(field) or {}
            applied = applied_field_review(game, field, metadata_reviews)
            if (len(boxes) != 1 or not applied or kurokishi.company_scope(game, article, field,
                    boxes[0].get(field, ''), applied, ROOT) != (company.get('values'), [item])
                    or company.get('evidence') != [item]):
                errors.append(prefix + 'Kurokishi original company roles lack exact case and manual proof')
                break
            continue
        import console_spirou_robot_invasion as spirou
        if item.get('kind') == spirou.KIND:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            company = review.get('associatedFields', {}).get('publisher') or {}
            applied = applied_field_review(game, 'publisher', metadata_reviews)
            if (len(boxes) != 1 or not applied or spirou.publisher_scope(game, article, boxes[0], applied, ROOT)
                    != (company.get('values'), [item]) or company.get('evidence') != [item]):
                errors.append(prefix + 'Spirou publisher lacks the original Planet Interactive card')
                break
            continue
        import console_yakochu_sources as yakochu
        if item.get('kind') == yakochu.KIND:
            from console_metadata_quality import applied_field_review, extract_supplemental_html, extract_supplemental_pdf
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            company = review.get('associatedFields', {}).get('publisher') or {}
            applied = applied_field_review(game, 'publisher', metadata_reviews)
            if (len(boxes) != 1 or not applied
                    or yakochu.publisher_scope(game, article, boxes[0], applied, ROOT,
                        extract_supplemental_html, extract_supplemental_pdf) != (company.get('values'), [item])
                    or company.get('evidence') != [item]):
                errors.append(prefix + 'Yakōchū publisher lacks Nintendo product guide and Athena self-publication proof')
                break
            continue
        import console_chakan_credits as chakan
        import console_motoko_credits as motoko
        import console_armorines_variants as armorines
        import console_freekstyle_credits as freekstyle
        import console_bartman_radioactive_man as bartman
        import console_super_return_jedi as jedi
        if item.get('kind') == transformers.DEVELOPER_KIND:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, qid)
            boxes = snapshot_game_boxes(article) if article else []
            company = review.get('associatedFields', {}).get('developer') or {}
            applied = applied_field_review(game, 'developer', metadata_reviews)
            original_sources = [
                {'kind': entry['claim']['sourceKind'], 'url': entry['claim']['sourceUrl'],
                 'platformScope': entry['claim']['platformScope'], 'sourceSha256': entry['claim']['rawSha256'],
                 'manifestEntrySha256': entry['claim']['manifestEntrySha256'],
                 'supplementalSourceId': source_id, 'text': entry['text']}
                for source_id, entry in supplemental.items()
            ]
            if (len(boxes) != 1 or not applied or company.get('evidence') != [item]
                    or transformers.reviewed_developers(game, article, boxes[0], applied, original_sources)
                        != (company.get('values'), [item])):
                errors.append(prefix + 'Transformers Prime developer credits require the original Activision platform roles')
                break
            continue
        if item.get('kind') == thq.ALTRON_CREDIT:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, qid)
            boxes = snapshot_game_boxes(article) if article else []
            company = review.get('associatedFields', {}).get('developer') or {}
            applied = applied_field_review(game, 'developer', metadata_reviews)
            if (len(boxes) != 1 or not applied or company.get('evidence') != [item]
                    or thq.atlantis_developer_credit(game, article, boxes[0], applied, ROOT, digest) != (company.get('values'), [item])):
                errors.append(prefix + 'Atlantis developer credits require the exact archived Altron work and hardware marks')
                break
            continue
        if item.get('kind') == bartman.KIND:
            from console_metadata_quality import applied_field_review
            field = item.get('field')
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            company = review.get('associatedFields', {}).get(field) or {}
            applied = applied_field_review(game, field, metadata_reviews) if field in bartman.COMPANIES else None
            original_sources = [
                {'kind': entry['claim']['sourceKind'], 'url': entry['claim']['sourceUrl'],
                 'platformScope': entry['claim']['platformScope'], 'sourceSha256': entry['claim']['rawSha256'],
                 'text': entry['text']} for entry in supplemental.values()
            ]
            if (len(boxes) != 1 or not applied or company.get('evidence') != [item]
                    or bartman.field_scope(game, article, boxes[0], field, applied, original_sources, ROOT)
                        != (company.get('values'), [item])):
                errors.append(prefix + 'Bartman publisher or conversion credit does not reproduce exact original evidence')
                break
            continue
        if item.get('kind') == jedi.PUBLISHER_KIND:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            company = review.get('associatedFields', {}).get('publisher') or {}
            applied = applied_field_review(game, 'publisher', metadata_reviews)
            if (len(boxes) != 1 or not applied or company.get('evidence') != [item]
                    or jedi.publisher_scope(game, article, boxes[0], applied, ROOT) != (company.get('values'), [item])):
                errors.append(prefix + 'Super Return of the Jedi original and reissue publisher evidence differs')
                break
            continue
        if (field := freekstyle.FIELDS.get(item.get('kind'))) is not None:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            info = review.get('associatedFields', {}).get(field) or {}
            applied = applied_field_review(game, field, metadata_reviews)
            if (len(boxes) != 1 or not applied or info.get('evidence') != [item]
                    or freekstyle.field_scope(game, article, boxes[0], field, applied, ROOT) != (info.get('values'), [item])):
                errors.append(prefix + 'Freekstyle credit scopes do not reproduce the original releases and roles')
                break
            continue
        if (field := armorines.KINDS.get(item.get('kind'))) is not None:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            info = review.get('associatedFields', {}).get(field) or {}
            applied = applied_field_review(game, 'genres' if field == 'genre' else field, metadata_reviews)
            if (len(boxes) != 1 or not applied or info.get('evidence') != [item]
                    or armorines.field_scope(game, article, boxes[0], field, applied, ROOT) != (info.get('values'), [item])):
                errors.append(prefix + 'Armorines lacks exact original developer or shooter scope evidence for its three releases')
                break
            continue
        if item.get('kind') == chakan.KIND:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            company = review.get('associatedFields', {}).get('developer') or {}
            applied = applied_field_review(game, 'developer', metadata_reviews)
            if (len(boxes) != 1 or not applied or company.get('evidence') != [item]
                    or chakan.developer_scope(game, article, boxes[0], applied, ROOT) != (company.get('values'), [item])):
                errors.append(prefix + 'Chakan original developer interviews fail to reproduce the Genesis and Game Gear roles')
                break
            continue
        if item.get('kind') == motoko.KIND:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            company = review.get('associatedFields', {}).get('developer') or {}
            applied = applied_field_review(game, 'developer', metadata_reviews)
            if (len(boxes) != 1 or not applied
                    or motoko.developer_scope(game, article, boxes[0], applied, ROOT) != (company.get('values'), [item])
                    or company.get('evidence') != [item]):
                errors.append(prefix + 'Motoko joint development lacks the exact original Famitsu page')
                break
            continue
        import console_bubble_bath_babes_scope as bubble_bath_babes
        if item.get('kind') == bubble_bath_babes.CREDIT_KIND:
            from console_metadata_quality import applied_field_review, field_values
            article = frozen_article(source, qid)
            boxes = snapshot_game_boxes(article) if article else []
            company = review.get('associatedFields', {}).get('publisher', {})
            applied = applied_field_review(game, 'publisher', metadata_reviews)
            if len(boxes) != 1:
                errors.append(prefix + 'Panesian publisher lacks the exact selected NES article')
                break
            raw = boxes[0].get('publisher', '')
            values, parse_error = field_values(raw)
            if (parse_error or company.get('evidence') != [item]
                    or bubble_bath_babes.publisher_scope(game, article, raw, values, applied, hardware)
                    != (company.get('values'), [item])):
                errors.append(prefix + 'Panesian NES publisher proof did not reproduce')
                break
            continue
        import console_godzilla_game_gear_credits as godzilla_game_gear
        if item.get('kind') == godzilla_game_gear.KIND:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, qid)
            boxes = snapshot_game_boxes(article) if article else []
            applied = applied_field_review(game, 'developer', metadata_reviews)
            company = review.get('associatedFields', {}).get('developer', {})
            if (len(boxes) != 1 or not applied or item not in applied['evidence']
                    or company.get('evidence') != [item] or company.get('values') != godzilla_game_gear.COMPANIES
                    or not godzilla_game_gear.replay(game, article, boxes[0].get('developer', ''), item, ROOT)):
                errors.append(prefix + 'SIMS Game Gear developer portfolio did not reproduce')
                break
            continue
        from console_mercenary_force_credits import KIND as MERCENARY_CREDITS, replay as replay_mercenary_credits
        if item.get('kind') == MERCENARY_CREDITS:
            from console_metadata_quality import applied_field_review
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            field = item.get('field', '')
            fields = review.get('associatedFields', {})
            applied = applied_field_review(game, field, metadata_reviews)
            if (len(boxes) != 1 or not applied or item not in applied['evidence']
                    or fields.get(field, {}).get('evidence') != [item]
                    or fields[field].get('values') != item.get('companies')
                    or not replay_mercenary_credits(game, article, field, boxes[0].get(field, ''), item, root=ROOT)):
                errors.append(prefix + 'original Mercenary Force credit sources did not reproduce')
                break
            continue
        import console_power_blade_2_credits as power_blade
        if item.get('kind') == power_blade.KIND:
            from console_metadata_quality import applied_field_review, extract_supplemental_pdf
            article = frozen_article(source, qid)
            boxes = snapshot_game_boxes(article) if article else []
            company = review.get('associatedFields', {}).get('developer') or {}
            applied = applied_field_review(game, 'developer', metadata_reviews)
            if (len(boxes) != 1 or not applied or item not in applied['evidence']
                    or company.get('evidence') != [item] or company.get('values') != power_blade.COMPANIES
                    or not power_blade.replay(game, article, boxes[0].get('developer', ''), item, ROOT,
                                              extract_supplemental_pdf)):
                errors.append(prefix + 'Power Blade 2 Natsume programming requires its exact original-game documents')
                break
            continue
        import console_tamagotchi_world_credits as tamagotchi_credits
        import console_tmnt_mutant_nightmare_credits as tmnt_credits
        import console_bomberman_jetters_credits as bomberman_credits
        import console_ssx3_sources as ssx3_credits
        import console_gameplay_variants as variant_credits
        import console_licensed_original_variants as licensed_original
        import console_licensed_print_variants as licensed_print
        import console_beckham_soccer as beckham
        studio_review = {tamagotchi_credits.KIND: tamagotchi_credits, tmnt_credits.KIND: tmnt_credits,
                         bomberman_credits.KIND: bomberman_credits, variant_credits.KIND: variant_credits,
                         licensed.SURMA_STUDIOS: licensed, licensed.SIMPSONS_STUDIOS: licensed,
                         licensed.JUSTICE_STUDIOS: licensed, licensed.BULLET_STUDIOS: licensed,
                         licensed.CROUCHING_TIGER_STUDIOS: licensed,
                         licensed.WWF_WAR_ZONE_STUDIOS: licensed, licensed.WWF_ATTITUDE_STUDIOS: licensed,
                         licensed.KILLER_TOMATOES_STUDIOS: licensed,
                         licensed.ROCKY_STUDIOS: licensed, licensed.HERCULES_STUDIOS: licensed,
                         licensed.PUGSLEY_STUDIOS: licensed, licensed.AGURI_STUDIOS: licensed,
                         licensed.BATMAN_JOKER_STUDIOS: licensed, licensed.CASTLEWEEN_STUDIOS: licensed,
                         licensed.BEAST_WARS_STUDIOS: licensed,
                         licensed.ASTERIX_STUDIOS: licensed,
                         licensed.MR_NUTZ_STUDIOS: licensed,
                         licensed.MR_NUTZ_PUBLISHER: licensed,
                         azure_dreams.STUDIOS: licensed,
                         ssx3_credits.KIND: ssx3_credits,
                         variant_credits.PINK_STUDIO_CREDITS: variant_credits,
                         variant_credits.BUBBLE_BOBBLE_STUDIO: variant_credits,
                         variant_credits.URBAN_STRIKE_STUDIO: variant_credits,
                         licensed_original.JET_FUSION_DEVELOPER: licensed_original,
                         wrestlemania.DEVELOPER_KIND: wrestlemania,
                         licensed_original.ROBOCOP_PUBLISHER: licensed_original,
                         beckham.DEVELOPMENT: beckham, beckham.PUBLISHING: beckham,
                         licensed_print.ROCKY_BULLWINKLE_PUBLISHER: licensed_print}.get(item.get('kind'))
        if studio_review:
            from console_metadata_quality import applied_field_review, field_values
            article = frozen_article(source, game.get('externalIds', {}).get('wikidata'))
            boxes = snapshot_game_boxes(article) if article else []
            if item.get('kind') == azure_dreams.STUDIOS:
                home_box = azure_dreams.select_home_box(boxes)
                boxes = [home_box] if home_box else []
            field = ('publisher' if item.get('kind') in {licensed_original.ROBOCOP_PUBLISHER,
                                                     licensed_print.ROCKY_BULLWINKLE_PUBLISHER,
                                                     licensed.MR_NUTZ_PUBLISHER, beckham.PUBLISHING} else 'developer')
            raw = boxes[0].get(field, '') if len(boxes) == 1 else ''
            values, error = field_values(raw)
            company = review.get('associatedFields', {}).get(field, {})
            applied = applied_field_review(game, field, metadata_reviews)
            if studio_review is beckham:
                verify = beckham.company_scope
            else:
                verify = studio_review.publisher_scope if field == 'publisher' else studio_review.developer_scope
            if (not article or error or not company or not applied
                    or verify(game, article, field, raw, values, applied, root=ROOT)
                    != (company.get('values'), [item])):
                errors.append(prefix + 'original studio credits did not reproduce')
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
    errors += [prefix + message for message in official_ds_wireless_mode_errors(game, review.get('modes', []), supplemental)]
    errors += [prefix + message for message in official_psp_wireless_mode_errors(game, review.get('modes', []), supplemental)]
    errors += [prefix + message for message in original_titan_wireless_mode_errors(game, review.get('modes', []), supplemental)]
    errors += [prefix + message for message in sitio_original_mode_errors(game, source, review.get('modes', []), supplemental)]
    errors += [prefix + message for message in bakumatsu_edition_mode_errors(game, source, review.get('modes', []), supplemental, metadata_reviews)]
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
    import console_sitio_release as sitio
    if selection == sitio.TITLE_METHOD:
        return ([] if len(boxes) == 1 and sitio.exact_game(game, data, boxes[0], digest)
                else ['original Tec Toy title and literal English gloss do not reproduce'])
    import console_black_manta_release as black_manta
    if selection == black_manta.TITLE_METHOD:
        return ([] if len(boxes) == 1 and black_manta.exact_game(game, data, boxes[0], digest)
                else ['Black Manta’s western title and combined regional infobox do not reproduce'])
    import console_boxing_legends_sources as boxing_legends
    if selection == boxing_legends.TITLE_METHOD:
        return ([] if len(boxes) == 1 and boxing_legends.exact_game(game, data, boxes[0], digest)
                else ['Boxing Legends’ original title and combined regional infobox do not reproduce'])
    import console_somari_release as somari
    if selection == somari.TITLE_METHOD:
        return ([] if len(boxes) == 1 and somari.exact_game(game, data, boxes[0], digest)
                else ['Somari’s exact original cartridge title and short title do not reproduce'])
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
                 approved_updates=(), minimum=5000, checked_year=2026, authored_corrections=(), *,
                 catalog_reviews=None, steam_publishers=None):
    errors = []
    current = index(catalog, "id", "catalog", errors)
    old = index(baseline, "id", "baseline", errors)
    qualities = index(quality_entries, "gameId", "metadata quality", errors)
    descriptions = index(authored, "id", "authored descriptions", errors)
    before_descriptions = index(prior_authored, "id", "baseline authored descriptions", errors)
    preservation, approved = preservation_errors(old, current, approved_updates,
                                                 catalog_reviews=catalog_reviews, steam_publishers=steam_publishers)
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
    parser.add_argument("--replay-catalog-updates", action="store_true",
                        help="Replay maintained catalog enrichment and publisher credits from the pinned Steam CSV cache")
    parser.add_argument("--authored-corrections", type=Path, default=ROOT / "scripts/console-description-corrections.json")
    parser.add_argument("--description-baseline", type=Path, default=ROOT / ".cache/console-expansion-3/baseline/descriptions.jsonl.gz")
    parser.add_argument("--min-console-only", type=int, default=5000)
    parser.add_argument("--output", type=Path, default=ROOT / ".cache/console-expansion-3/release-audit.json")
    args = parser.parse_args()
    entries = [entry for path in args.quality_report for entry in read_json(path)["entries"]]
    updates = read_json(args.approved_baseline_updates) if args.approved_baseline_updates else []
    corrections = read_json(args.authored_corrections) if args.authored_corrections.exists() else []
    baseline = read_json(args.baseline)
    replay = {}
    if args.replay_catalog_updates:
        from build_catalog import PINNED_REVISION
        from catalog_enrichment import read_reviews
        source = ROOT / f'.cache/steam-games-{PINNED_REVISION[:8]}.csv'
        supplements = read_json(ROOT / 'scripts/catalog-supplements.json')['entries']
        try:
            replay = {'catalog_reviews': read_reviews(),
                      'steam_publishers': pinned_steam_publishers(baseline, source, supplements)}
        except (OSError, ValueError, KeyError, TypeError) as error:
            parser.error(f'Cannot replay catalog updates from {source}: {error}')
    report = audit_cohort(read_json(args.catalog), baseline, entries,
                          read_jsonl(sorted((ROOT / "scripts/discovery-descriptions").glob("*.jsonl"))),
                          read_jsonl([args.description_baseline]), updates, args.min_console_only,
                          authored_corrections=corrections, **replay)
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
