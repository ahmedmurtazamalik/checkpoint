#!/usr/bin/env python3
"""Source-bound gameplay/associated-field contract for console collection QA.

This helper reads frozen sources and returns a review sidecar. It never changes
catalog records, descriptions, author-written summaries or existing overlays.
Use the project .venv: raw Wikipedia proof requires mwparserfromhell.
"""
from __future__ import annotations

import argparse
import copy
from collections import Counter
import datetime as dt
import hashlib
import html
from html.parser import HTMLParser
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CACHES = (ROOT / ".cache/release-platforms/wikipedia", ROOT / ".cache/console-expansion/wikipedia")
LICENSE = {"sourceLicense": "CC BY-SA 4.0", "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/"}


def load_module(name, filename):
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


GAMEPLAY = load_module("console_quality_gameplay", "enrich-gameplay-metadata.py")
PLATFORMS = load_module("console_quality_platforms", "enrich-release-platforms.py")
CORPUS = None
TAG_VOCABULARY = None
DEFAULT_SUPPLEMENTAL = ROOT / ".cache/console-expansion-3/supplemental-sources.json"
SUPPLEMENTAL_MANIFEST = ROOT / "scripts/console-supplemental-sources.json"
METADATA_REVIEW_FILES = {"scripts/console-metadata-reviews.json", "scripts/console-expansion-3-metadata-reviews.json"}
ELIGIBILITY_RESEARCH_REVIEWS = ROOT / "scripts/console-eligibility-research-holds.json"
JSON_CACHE = {}
SIBLING_TITLE_CACHE = {}


def substantial_source_text(text):
    """Require prose volume without treating Japanese whitespace as words."""
    return (len(text.split()) >= 100 or (len(text) >= 1000
            and len(re.findall(r"[\u3040-\u30ff\u3400-\u9fff]", text)) >= 500))


def diacritic_title_alias(canonical, observed):
    """Allow only literal accent, Latin ligature and trademark presentation."""
    def folded(value):
        value = re.sub(r"[®™]|\((?:R|TM)\)", "", value, flags=re.I)
        value = value.translate(str.maketrans({"Æ":"AE", "æ":"ae", "Œ":"OE", "œ":"oe"}))
        value = "".join(character for character in unicodedata.normalize("NFKD", value)
                        if not unicodedata.combining(character))
        return PLATFORMS.title_identity_key(value)
    return bool(canonical and observed and folded(canonical) == folded(observed))


def supplemental_title_key(value):
    """Trademark marks are source-title typography, never identity tokens."""
    return PLATFORMS.title_identity_key(re.sub(r"[®™]|\((?:R|TM)\)", "", value, flags=re.I))


def extract_supplemental_html(raw_bytes, *, include_image_labels=False):
    """Deterministic visible-html-v2 extraction shared with acquisition.

    Substantial article/main containers take precedence over surrounding page
    navigation. The document title is identity metadata, never gameplay text.
    A separate extraction version includes visible images' accessibility labels.
    """
    class VisibleHTML(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.stack, self.body, self.title, self.headings = [], [], [], []
            self.heading_parts = None
            self.regions, self.active_regions = [], []
        def append(self, value):
            self.body.append(value)
            for region in self.active_regions:
                region["parts"].append(value)
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            hidden = (self.stack and self.stack[-1][1]) or tag in {"head", "script", "style", "noscript", "svg", "template"} or "hidden" in attrs or attrs.get("aria-hidden") == "true" or bool(re.search(r"(?:display\s*:\s*none|visibility\s*:\s*hidden)", attrs.get("style", ""), re.I))
            if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
                self.stack.append((tag, bool(hidden)))
            if tag in {"main", "article"} and not hidden:
                region = {"tag": tag, "depth": len(self.stack), "parts": [], "headings": []}
                self.regions.append(region);self.active_regions.append(region)
            if tag in {"p", "div", "section", "article", "li", "br", "tr", "h1", "h2", "h3", "h4"} and not hidden:
                self.append("\n")
            if tag in {"h1", "h2", "h3"} and not hidden:
                self.heading_parts = []
            if include_image_labels and tag == 'img' and not hidden and attrs.get('alt'):
                self.append('\n' + attrs['alt'] + '\n')
                if self.heading_parts is not None:
                    self.heading_parts.append(attrs['alt'])
        def handle_endtag(self, tag):
            was_hidden = bool(self.stack and self.stack[-1][1])
            for index in range(len(self.stack) - 1, -1, -1):
                if self.stack[index][0] == tag:
                    del self.stack[index:]
                    break
            if tag in {"h1", "h2", "h3"} and self.heading_parts is not None:
                heading = re.sub(r"\s+", " ", "".join(self.heading_parts)).strip()
                self.headings.append(heading)
                for region in self.active_regions:
                    region["headings"].append(heading)
                self.heading_parts = None
            if tag in {"p", "div", "section", "article", "li", "tr", "h1", "h2", "h3", "h4"} and not was_hidden:
                self.append("\n")
            self.active_regions = [region for region in self.active_regions if region["depth"] <= len(self.stack)]
        def handle_data(self, value):
            if any(tag == "title" for tag, _ in self.stack):
                self.title.append(value)
            if not self.stack or not self.stack[-1][1]:
                self.append(value)
                if self.heading_parts is not None:
                    self.heading_parts.append(value)
    if isinstance(raw_bytes, str):
        raw_bytes = raw_bytes.encode("utf-8")
    charset = re.search(br"charset\s*=\s*['\"]?\s*([A-Za-z0-9_-]+)", raw_bytes[:8192], re.I)
    encoding = charset[1].decode("ascii") if charset else "utf-8"
    try:
        decoded = raw_bytes.decode(encoding, errors="replace")
    except LookupError:
        decoded = raw_bytes.decode("utf-8", errors="replace")
    parser = VisibleHTML();parser.feed(decoded);parser.close()
    def normalized(parts):
        return "\n".join(value for line in "".join(parts).splitlines() if (value := re.sub(r"\s+", " ", line).strip()))
    candidates = [{**region, "text": normalized(region["parts"])} for region in parser.regions]
    substantial = [region for region in candidates if len(region["text"].split()) >= 100]
    preferred = [region for region in substantial if region["tag"] == "article"] or [region for region in substantial if region["tag"] == "main"]
    selected = max(preferred, key=lambda region: len(region["text"])) if preferred else None
    text, headings = (selected["text"], selected["headings"]) if selected else (normalized(parser.body), parser.headings)
    return {"title": re.sub(r"\s+", " ", "".join(parser.title)).strip(), "text": text, "headings": [value for value in headings if value]}


def extract_supplemental_pdf(raw_bytes, *, review_region=None):
    """Replay readable PDF text with a fixed Poppler command; never use OCR.

    Identity headings are visible text from the opening 2,000 characters. PDF
    metadata is deliberately excluded from both identity and gameplay facts.
    A reviewed print region selects one original physical page and excludes
    unrelated text in adjacent columns.
    """
    if not isinstance(raw_bytes, bytes) or not raw_bytes.startswith(b"%PDF-"):
        raise ValueError("source-artifact-is-not-a-pdf")
    command = ["pdftotext", "-layout"]
    if review_region is not None:
        dimensions = ("pageNumber", "left", "top", "width", "height")
        if (not isinstance(review_region, dict) or set(review_region) != set(dimensions)
                or any(type(review_region[key]) is not int for key in dimensions)):
            raise ValueError("printed-review-region-needs-integer-page-and-bounds")
        page, left, top, width, height = (review_region[key] for key in dimensions)
        if not (1 <= page <= 1000 and 0 <= left < 3000 and 0 <= top < 3000
                and 1 <= width <= 3000 - left and 1 <= height <= 3000 - top):
            raise ValueError("printed-review-region-outside-supported-page-bounds")
        command += ["-f", str(page), "-l", str(page), "-r", "72", "-x", str(left),
                    "-y", str(top), "-W", str(width), "-H", str(height)]
    try:
        version_run = subprocess.run(["pdftotext", "-v"], capture_output=True, check=True, timeout=10)
        version = (version_run.stderr or version_run.stdout).decode("utf-8", errors="replace").splitlines()[0].strip()
        result = subprocess.run([*command, "-", "-"], input=raw_bytes, capture_output=True, check=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("source-pdf-extraction-unavailable-or-failed") from error
    page_texts = ["\n".join(value for line in page.splitlines() if (value := re.sub(r"\s+", " ", line).strip()))
                  for page in result.stdout.decode("utf-8", errors="replace").split("\f")]
    # Poppler appends a trailing form feed, not an extra visible PDF page.
    if page_texts and not page_texts[-1]:
        page_texts.pop()
    if review_region is not None:
        if len(page_texts) != 1:
            raise ValueError("printed-review-region-must-have-one-own-physical-page")
        page_texts = [""] * (page - 1) + page_texts
    text = "\n".join(page for page in page_texts if page)
    if not substantial_source_text(text) or "\ufffd" in text:
        raise ValueError("source-pdf-has-insufficient-readable-text")
    return {"title": text.splitlines()[0], "text": text, "headings": text[:2000].splitlines(), "pages": page_texts, "toolVersion": version}


def cached_json(path):
    path = Path(path)
    if not path.exists():
        return None
    stat = path.stat(); signature = (stat.st_mtime_ns, stat.st_size)
    prior = JSON_CACHE.get(str(path))
    if prior and prior[0] == signature:
        return prior[1]
    document = json.loads(path.read_text())
    JSON_CACHE[str(path)] = (signature, document)
    return document


def supplemental_manifest_entry(record):
    """Versioned manifest has all acquisition guards, without source prose."""
    return {key: copy.deepcopy(value) for key, value in record.items() if key != "text"}


def citation_url_matches(cited, acquired):
    if cited == acquired:
        return True
    left, right = urlsplit(cited), urlsplit(acquired)
    return (left.scheme == "http" and right.scheme == "https" and left.hostname == right.hostname
            and left.path == right.path and left.query == right.query
            and left.port in {None, 80} and right.port in {None, 443})


def own_review_header_supports(quote, platform, title):
    """Recognize literal hardware in an exact own-product review heading."""
    abbreviations = {"Nintendo DS": {"DS", "NDS"}, "Nintendo 3DS": {"3DS"}, "GameCube": {"GC"},
                     "Game Boy Advance": {"GBA"}, "Game Boy Color": {"GBC"}, "Game Boy": {"GB"},
                     "Nintendo 64": {"N64"}, "PlayStation": {"PS"}, "PlayStation 2": {"PS2"},
                     "PlayStation 3": {"PS3"}, "PlayStation 4": {"PS4"}, "PlayStation 5": {"PS5"},
                     "Dreamcast": {"DC"}, "Sega Saturn": {"SAT"}, "PS Vita": {"VITA"}, "Xbox 360": {"X360"}, "Xbox One": {"XONE"}}
    abbreviations.update({"SNES": {"SNES", "SUPER NES"}, "Sega Genesis": {"GENESIS"},
                          "Nintendo Switch": {"NS", "SWITCH", "SWITCH ESHOP"}})
    labels = set(abbreviations.get(platform, set()))
    coverage = sys.modules.get("console_coverage") or load_module("console_quality_hardware_coverage", "console_coverage.py")
    if coverage.classify_platforms([platform])["status"] == "reported-console-only":
        labels.update(value.upper() for value in [platform, *coverage._CONSOLE_ALIASES.get(platform, [])])
    if not labels or not title:
        return False
    expected = supplemental_title_key(title)
    lines = [line.strip() for line in quote.splitlines() if line.strip()]
    if len(lines) == 2 and supplemental_title_key(lines[0]) == expected and lines[1].upper() in labels:
        return True
    if (len(lines) == 2 and lines[0].startswith('TEST ') and lines[0][5:] in labels
            and supplemental_title_key(lines[1]) == expected):
        return True
    if len(lines) == 1:
        paired_vita = re.fullmatch(r"PS Vita『([^』]+?) 赤盤[/／]青盤』", lines[0])
        if platform == "PS Vita" and paired_vita and supplemental_title_key(paired_vita[1]) == expected:
            return True
        repurposed = re.fullmatch(r"[^.!?\n]{1,80} has repurposed the (.+?) code from the (.+?) to the (.+?)[.]", lines[0])
        if (repurposed and supplemental_title_key(repurposed[1]) == expected
                and repurposed[3].upper() in labels
                and coverage.classify_platforms([repurposed[2]])['status'] == 'reported-console-only'):
            return True
        entry = re.fullmatch(r"(.+?)\s+is\s+(?:the latest|an?)\s+([^()]+?)\s+entry[.]?", lines[0], re.I)
        if (entry and entry[2].upper() in labels
                and supplemental_title_key(entry[1].replace('&', ' and ')) == supplemental_title_key(title.replace('&', ' and '))):
            return True
        dated = re.fullmatch(r"(?:#{1,6}\s+)?(.+?)(?:\s+\(([\u3040-\u30ff\u3400-\u9fff\u3000 ・、。]+)\))?\s+[-–—]\s+([^()]+)\s+\(((?:19|20)\d{2})\)", lines[0])
        if (dated and (supplemental_title_key(dated[1]) == expected
                       or dated[2] and supplemental_title_key(dated[2]) == expected)
                and dated[3].strip().upper() in labels and int(dated[4]) <= PLATFORMS.CUTOFF.year):
            return True
        parenthetical = re.fullmatch(r"(.+?)\s*\(([^()]+?)(?:\s+Review)?\)", lines[0], re.I)
        if parenthetical and supplemental_title_key(parenthetical[1]) == expected and parenthetical[2].upper() in labels:
            return True
    # Nintendo World Report places its short device label above a bounded
    # product card. The exact title and an elapsed release date bind that label
    # to this product; a device name in navigation cannot satisfy this form.
    if (4 <= len(lines) <= 40 and lines[0].upper() in labels and lines[1] == "Game Profile"
            and lines.count("Worldwide Releases") == 1):
        start = lines.index("Worldwide Releases")
        if (start + 4 == len(lines) and supplemental_title_key(lines[start + 1]) == expected
                and lines[start + 2] == "Release"):
            try:
                released = dt.datetime.strptime(lines[start + 3], "%b %d, %Y").date()
            except ValueError:
                pass
            else:
                if released <= PLATFORMS.CUTOFF:
                    return True
    for index, line in enumerate(lines):
        device_pattern = "|".join(re.escape(label) for label in sorted(labels, key=len, reverse=True))
        imported = re.fullmatch(r"\((" + device_pattern + r")\)\s+(.+?)\s+import\s+review", line, re.I)
        if imported and imported[1].upper() in labels and supplemental_title_key(imported[2]) == expected:
            return True
        suffix = re.fullmatch(r"(.+?)\s+(?:\((" + device_pattern + r")\)\s+Review|(" + device_pattern
                              + r")\s+Review|Review\s*\((" + device_pattern + r")\))", line, re.I)
        if (suffix and supplemental_title_key(suffix[1]) == expected
                and next(value for value in suffix.groups()[1:] if value is not None).upper() in labels):
            return True
        match = re.fullmatch(r"(" + device_pattern + r")\s+Review\s*[-–—:]\s*(.+)", line, re.I)
        if match and match[1].upper() in labels and supplemental_title_key(match[2]) == expected:
            return True
        if (line.casefold() == "review" and index + 2 < len(lines) and lines[index + 1].upper() in labels
                and supplemental_title_key(lines[index + 2]) == expected):
            return True
        if (supplemental_title_key(line) == expected and index + 2 < len(lines) and lines[index + 1].upper() in labels
                and re.fullmatch(r"Review(?:\s+by\b.*)?", lines[index + 2], re.I)):
            return True
    return False


def own_device_play_statement(quote, platform):
    """Bounded literal testing cards and physical-device play instructions."""
    if re.search(r"\b(?:not|never|cannot|can't|unreleased|planned|upcoming)\b", quote, re.I):
        return False
    if platform == "Nintendo 3DS" and re.fullmatch(r"Testé par\s*\n[^\n]{1,60}\s+sur\s*\n3DS", quote):
        return True
    if platform == "Nintendo 3DS" and re.fullmatch(r"ニンテンドー3DS用ソフト『[^』\n]{3,100}』", quote):
        return True
    if platform == "Nintendo DS" and re.fullmatch(r"プレイ人数：[０-９0-9]+人\s*（DSワイヤレスプレイ時※：[０-９0-9]+人）", quote):
        return True
    if platform == "Wii" and re.fullmatch(r"(?:プレイヤーは右手にWiiリモコンを持って、\s*画面に映し出されるダンサーの振りつけと同じように、"
                                            r"|Wiiリモコンを右手に持って、音楽に合わせて画面の「お手本」と同じように身体を動かすだけで、"
                                            r"誰もが簡単にアーティストになりきってダンスが楽しめます。)", quote):
        return True
    if platform == "Game Boy Advance" and re.search(r"\bturn off the GBA and start all over again\b", quote):
        return True
    if platform == "SNES" and re.search(r"\bThis Super Famicom cart(?:ridge)?\s+transports you to\b", quote):
        return True
    if platform == "Wii U" and re.fullmatch(r"The Wii U GamePad and Wii U Pro Controller have\s+the same button functionality[.]?", quote):
        return True
    return platform == "PSP" and bool(re.search(r"\bleave in your PSP and play at any time\b", quote))


def spanish_metadata_hardware_supports(quote, platform, coverage):
    """A literal own-card Plataforma field, never arbitrary Spanish prose."""
    original = re.fullmatch(r"Lanzado originalmente para ([^.\n]+)[.] Este producto es compatible con sistemas ([^.\n]+)[.]", quote)
    if original:
        released = coverage.classify_platforms([original[1].strip()])
        compatible = coverage.classify_platforms(['Sega Genesis' if value.strip() == 'Genesis' else value.strip()
                                                for value in original[2].split('/')])
        return (released['status'] == compatible['status'] == 'reported-console-only'
                and set(released['consolePlatforms']) == set(compatible['consolePlatforms']) == {platform})
    card = re.fullmatch(r"\s*(?:[*-]\s*)?Plataformas?\s*:?[ \t]*(?:\n[ \t]*)?([^\n]{1,160})\s*", quote, re.I)
    if not card:
        return False
    short = {"DS": "Nintendo DS", "NDS": "Nintendo DS", "3DS": "Nintendo 3DS",
             "GC": "GameCube", "GBA": "Game Boy Advance", "GBC": "Game Boy Color", "GB": "Game Boy",
             "N64": "Nintendo 64", "PS": "PlayStation", "PS2": "PlayStation 2", "PS3": "PlayStation 3",
             "PS4": "PlayStation 4", "PS5": "PlayStation 5", "X360": "Xbox 360", "XONE": "Xbox One", "DC": "Dreamcast"}
    consoles = set()
    for value in card[1].split(","):
        value = value.strip()
        if value.upper() in short:
            consoles.add(short[value.upper()])
        else:
            classified = coverage.classify_platforms([value])
            if classified["status"] != "reported-console-only":
                return False
            consoles.update(classified["consolePlatforms"])
    return platform in consoles


def japanese_metadata_hardware_supports(quote, platform):
    """A literal original own-card device field; no Japanese prose aliases."""
    fields = {"GameCube": r"プラットフォーム\s*\n\s*ゲームキューブ",
              "NES": r"(?:ファミリーコンピュータ専用ソフト|対応ハード\s*\n\s*ファミリーコンピュータ)",
              "Sega Genesis": r"(?:このたびは)?メガドライブ用ロムカートリッジ",
              "PlayStation 2": r"(?:対応機種\s*\n\s*プレイステーション\s*2|ゲーム機\s*\n\s*PS2|KONAMI\nPlayStation2\nJリーグウイニングイレブン2010クラブチャンピオンシップ)",
              "PSP": r"(?:\*\s*)?対応機種:\s*\n\s*PSP",
              "Nintendo 3DS": r"(?:対応機種：ニンテンドー3DS(?:TM)?／3DS LL|対応ハード：ニンテンドー3DS)"}
    return platform in fields and bool(re.fullmatch(r"\s*" + fields[platform] + r"\s*", quote))


def french_own_library_release_supports(quote, platform, title, coverage):
    """An exact title enters a named console's library in an own review."""
    if not title or re.search(r"\b(?:pas|jamais|annul[ée]|pr[ée]vu|prochainement)\b", quote, re.I):
        return False
    for alias in [platform, *coverage._CONSOLE_ALIASES.get(platform, [])]:
        device = r"\s*".join(re.escape(part) for part in alias.split())
        match = re.search(r"\bdans la ludoth[èe]que\s+" + device + r"\s+avec\s+([^,.!?\n]+)(?=[,.!?])", quote, re.I)
        if match and supplemental_title_key(match[1]) == supplemental_title_key(title):
            return True
    return False


def hardware_quote_supports(quote, platform, coverage, title=None, *, visually_reviewed_manual=False):
    """Match exact hardware names across harmless trademark typography only."""
    clean = re.sub(r"[®™]|\((?:R|TM)\)", "", quote, flags=re.I)
    if own_device_play_statement(clean, platform):
        return True
    if japanese_metadata_hardware_supports(clean, platform):
        return True
    if french_own_library_release_supports(clean, platform, title, coverage):
        return True
    if (visually_reviewed_manual and platform == "Sega Genesis"
            and (re.search(r"(?<!\w)Set up your Genesis System as described in its\s+instruction manual\.", clean)
                 or re.fullmatch(r"Set up the Genesis [Ss]ystem and plug in Control Pad 1\.", clean))):
        return True
    if visually_reviewed_manual and platform == 'NES' and 'ファミリーコンピュータ' in re.sub(r'\s+', '', clean):
        return True
    if spanish_metadata_hardware_supports(clean, platform, coverage):
        return True
    if german_metadata_hardware_supports(clean, platform, coverage):
        return True
    aliases = [platform, *coverage._CONSOLE_ALIASES.get(platform, [])]
    for alias in aliases:
        pattern = r"\s*".join(re.escape(part) for part in alias.split())
        if re.search(r"(?<!\w)" + pattern + r"(?!\w)", clean, re.I):
            return True
    # Short hardware labels are ambiguous in arbitrary prose. Permit them
    # only as literal values in an approved own-product metadata card. Every
    # value in that comma-separated card must itself be recognized hardware.
    metadata_aliases = {"Nintendo DS": ("DS", "NDS"), "Nintendo 3DS": ("3DS",),
                        "GameCube": ("GC",), "Game Boy Advance": ("GBA",),
                        "Game Boy Color": ("GBC",), "Game Boy": ("GB",),
                        "Nintendo 64": ("N64",), "PlayStation": ("PS",),
                        "PlayStation 2": ("PS2",), "PlayStation 3": ("PS3",),
                        "PlayStation 4": ("PS4",), "PlayStation 5": ("PS5",),
                        "Xbox 360": ("X360",), "Xbox One": ("XONE",), "Dreamcast": ("DC",), "Sega Saturn": ("SAT",)}
    metadata_aliases.update({"Nintendo Switch": ("NS",), "Xbox Series X|S": ("XBSX",)})
    short_tokens = {alias.casefold() for aliases in metadata_aliases.values() for alias in aliases}
    for metadata in re.finditer(r"\b(?:platforms?|formats?|consol[ae]s?|reviewed\s+on|test[ée]\s+(?:pour|sur))\s*:?\s*([^\n]{1,160})", clean, re.I):
        values = [value.strip() for value in metadata[1].split(",")]
        if not values or any(not value for value in values):
            continue
        if not all(value.casefold() in short_tokens or coverage.classify_platforms([value])["status"] == "reported-console-only" for value in values):
            continue
        if any(value.casefold() in {alias.casefold() for alias in metadata_aliases.get(platform, ())} for value in values):
            return True
    if own_review_header_supports(quote, platform, title):
        return True
    if platform == "Sega Genesis" and re.search(r"\b(?:for|on)\s+the\s+Genesis\b", clean, re.I):
        return True
    if platform == "Game Boy Advance" and re.search(r"\b(?:for|on)\s+the\s+GBA\b", clean):
        return True
    return False


def german_metadata_hardware_supports(quote, platform, coverage):
    """Literal own tested/available device fields; no German prose inference."""
    lines = [line.strip() for line in quote.splitlines() if line.strip()]
    cards = [re.fullmatch(r"(Getestet|Erhältlich)\s+für\s*:\s*([^\n]{1,160})", line, re.I) for line in lines]
    if (not 1 <= len(cards) <= 2 or not all(cards)
            or len(cards) == 2 and [card[1].casefold() for card in cards] != ["getestet", "erhältlich"]):
        return False
    aliases = {"PS": "PlayStation", "PS2": "PlayStation 2", "PS3": "PlayStation 3", "PS4": "PlayStation 4",
               "GBA": "Game Boy Advance", "GBC": "Game Boy Color", "GB": "Game Boy", "DS": "Nintendo DS",
               "3DS": "Nintendo 3DS", "GC": "GameCube", "N64": "Nintendo 64", "DC": "Dreamcast", "MD": "Sega Genesis"}
    devices = set()
    for token in [token for card in cards for token in card[2].split(",")]:
        token = token.strip()
        if token.upper() in aliases:
            devices.add(aliases[token.upper()])
        else:
            classified = coverage.classify_platforms([token])
            if classified["status"] != "reported-console-only":
                return False
            devices.update(classified["consolePlatforms"])
    return platform in devices


def own_store_header_supports(quote, platform, title, source_url):
    """Sony's own title/publisher/PS4-or-PS5 store card is product metadata."""
    import console_fu_un_bakumatsu as bakumatsu
    if source_url in {bakumatsu.PS3_URL, bakumatsu.PS2_EVENT}:
        return bakumatsu.source_hardware(source_url, platform, title, quote)
    host = (urlsplit(source_url).hostname or "").casefold()
    if (host == "bandainamcoent.eu" or host.endswith(".bandainamcoent.eu")) and platform == "PlayStation 3":
        lines = [line.strip() for line in quote.splitlines() if line.strip()]
        if len(lines) == 2 and lines[1].endswith(" PS3") and supplemental_title_key(lines[1][:-4]) == supplemental_title_key(title):
            try:
                return dt.datetime.strptime(lines[0], "%d/%m/%Y").date() <= PLATFORMS.CUTOFF
            except ValueError:
                return False
    labels = {"PlayStation 4": "PS4", "PlayStation 5": "PS5"}
    if (host != "playstation.com" and not host.endswith(".playstation.com")) or platform not in labels:
        return False
    lines = [line.strip() for line in quote.splitlines() if line.strip()]
    for index, line in enumerate(lines[:-2]):
        if (supplemental_title_key(line) == supplemental_title_key(title)
                and 1 <= len(lines[index + 1]) <= 80 and lines[index + 2].upper() == labels[platform]):
            return True
    return False


def daily_radar_test_drive_hardware(quote, platform, title, source_url):
    return (platform == 'Game Boy Color' and title == 'Test Drive 2001'
            and source_url == ('https://web.archive.org/web/20010304004041id_/'
                               'http://www.dailyradar.com/reviews/game_review_1191.html')
            and quote == ("Of the proliferation of racing games for the GBC, there are those that raise the bar a notch, "
                          "and those that fall flat. And then there's Test Drive 2001."))


def japanese_hardware_game_statement(quote, platform, coverage):
    """Literal '[known hardware]用…ゲーム' means a game for that hardware."""
    if re.search(r"非対応|未発売|発売予定|中止", quote):
        return False
    for alias in [platform, *coverage._CONSOLE_ALIASES.get(platform, [])]:
        pattern = r"\s*".join(re.escape(part) for part in alias.split())
        if re.search(pattern + r"(?:（以下[，,][^）]{1,20}）)?用[\u3040-\u30ff\u3400-\u9fff]{0,12}ゲーム", quote, re.I):
            return True
    return False


def approved_wikipedia_title_alias(identity, game, data, box, title_quote, origin):
    """Replay an explicit own-article regional alias, without fuzzy joins."""
    review = identity.get("reviewedTitleAlias")
    if not isinstance(review, dict):
        return False
    import console_fu_un_bakumatsu as bakumatsu
    if review.get('method') == bakumatsu.ALIAS_METHOD:
        return bool(origin == 'manual-source-review' and review == bakumatsu.title_alias(game, data, identity.get('platforms'), digest)
                    and supplemental_title_key(review['value']) == supplemental_title_key(title_quote))
    from console_literal_title_alias import COOKIE_CREAM_DS_METHOD, COOKIE_CREAM_DS_TITLE, cookie_cream_ds_alias
    if review.get("method") == COOKIE_CREAM_DS_METHOD:
        return bool(origin == "manual-source-review" and review == cookie_cream_ds_alias(game, data, digest)
                    and identity.get("platforms") == ["Nintendo DS"] and title_quote == COOKIE_CREAM_DS_TITLE)
    if review.get("method") == "literal-own-opening-nihongo-v1":
        from console_literal_title_alias import opening_japanese_alias, opening_title_matches
        expected = opening_japanese_alias(game, data, title_text, supplemental_title_key, digest)
        return bool(origin == "manual-source-review" and expected and review == expected
                    and opening_title_matches(game, review["value"], title_quote, supplemental_title_key))
    if review.get("method") == "literal-own-opening-japanese-footnote-v1":
        from console_literal_title_alias import footnote_japanese_alias
        expected = footnote_japanese_alias(game, data, title_text, supplemental_title_key, digest)
        return bool(origin == "manual-source-review" and expected and review == expected
                    and supplemental_title_key(expected['value']) == supplemental_title_key(title_quote))
    if review.get("method") == "literal-own-page-title-canonical-product-v1":
        from console_literal_title_alias import literal_page_title_alias
        expected = literal_page_title_alias(game, data, title_text, supplemental_title_key, digest, source_passages(data)[0]["text"])
        return bool(origin == "manual-source-review" and expected and review == expected
                    and supplemental_title_key(review["value"]) == supplemental_title_key(title_quote))
    alias, excerpt = review.get("value", ""), review.get("excerpt", "")
    intro = source_passages(data)[0]["text"]
    if (origin != "manual-source-review" or not alias or alias not in title_quote or not excerpt or excerpt not in intro
            or review.get("sourceUrl") != data["sourceUrl"] or review.get("revisionId") != data["lastRevisionId"]
            or review.get("sourceSha256") != data["revisionWikitextSha256"] or review.get("introductionSha256") != digest(intro)):
        return False
    canonical_key, alias_key = supplemental_title_key(game["name"]), supplemental_title_key(alias)
    excerpt_key = supplemental_title_key(excerpt)
    relation = (canonical_key in excerpt_key and alias_key in excerpt_key and re.search(
        r"\b(?:known|released|titled|named|called|marketed)\b[^.!?\n]{0,100}\b(?:as|in)\b|\bretitled\s+(?:simply\s+|as\s+)?", excerpt, re.I))
    raw_title = box.get("title") or box.get("name") or ""
    parts = {supplemental_title_key(re.sub(r"\s*\((?:NA|PAL|JP|US|USA|UK|EU|JPN)\)\s*$", "", title_text(part), flags=re.I))
             for part in re.split(r"<br\s*/?>", raw_title, flags=re.I)}
    infobox_relation = len(parts) > 1 and {canonical_key, alias_key}.issubset(parts)
    return bool(relation or infobox_relation)


def own_review_brand_title(canonical, observed, url, text):
    """Replay an exact site's known own-game presentation."""
    from console_literal_title_alias import (cheese_cat_astrophe_manual_title, cobra_original_title_alias, genjin_land_review_title, konami_jleague_presentation,
                                            world_series_95_print_review_title)
    from console_batman_gamecom_scope import acclaim_alias
    from console_spirou_robot_invasion import review_title as spirou_title
    from console_yakochu_sources import own_product_title as yakochu_title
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
    if (acclaim_alias(canonical, observed, url, text) or konami_jleague_presentation(canonical, observed, url, text)
            or spirou_title(canonical, observed, url, text) or genjin_land_review_title(canonical, observed, url, text)
            or yakochu_title(canonical, observed, url, text) or motoko_title(canonical, observed, url, text)
            or world_series_95_print_review_title(canonical, observed, url, text)
            or bass_rush_title(canonical, observed, url, text)
            or transformers_title(canonical, observed, url, text)
            or goemon_title(canonical, observed, url, text)
            or shiren_gb2_title(canonical, observed, url, text)
            or carrot_patch_title(canonical, observed, url, text)
            or legends_manual_title(canonical, observed, url, text)
            or wwf_manual_title(canonical, observed, url, text)
            or steel_cage_title(canonical, observed, url, text)
            or konami_cube_title(canonical, observed, url, text)
            or nicktoons_title(canonical, observed, url, text)
            or metal_max_2_title(canonical, observed, url, text)
            or puyo_puyon_title(canonical, observed, url, text)
            or robot_wars_title(canonical, observed, url, text)
            or f1_hero_title(canonical, observed, url, text)
            or pokemon_red_blue_title(canonical, observed, url, text)
            or robopon_title(canonical, observed, url, text)
            or cheese_cat_astrophe_manual_title(canonical, observed, url, text)
            or cobra_original_title_alias(canonical, observed, url, text) or armorines_title(canonical, observed, url, text)):
        return True
    if (urlsplit(url).hostname not in {'nintendoworldreport.com', 'www.nintendoworldreport.com'}
            or not canonical.startswith("Disney's ") or observed != canonical.removeprefix("Disney's ")):
        return False
    opening = re.escape(canonical).replace("'", "[’']").replace(r'\ and\ ', r'\ (?:and|&)\ ')
    return bool(re.search(r'(?m)^Review\nGC\n' + re.escape(observed) + r'\nby [^\n]+\n(?:[^\n]+\n){1,3}'
                          + opening + r'[, ]', text))


def validated_supplemental_sources(game, data, box, supplemental_sources=None, supplemental_manifest=None, *, include_metadata_only=False):
    """Approve frozen, explicitly allowlisted own-product artifacts.

    Citations bind discovered reviews to the pinned own-game article. Separately
    researched primary/review pages need an explicit approved identity
    review in the versioned manifest; a generated gameplay review cannot create
    this approval.
    """
    document = cached_json(DEFAULT_SUPPLEMENTAL) if supplemental_sources is None else supplemental_sources
    manifest = cached_json(SUPPLEMENTAL_MANIFEST) if supplemental_manifest is None else supplemental_manifest
    if document is None:
        return [], []
    if isinstance(document, dict) and not any(item.get("id") == game["id"] for item in document.get("entries", [])):
        return [], []
    if not isinstance(document, dict) or document.get("version") != 1 or not isinstance(manifest, dict) or manifest.get("version") != 1:
        return [], ["supplemental-approved-manifest-unavailable"]
    valid, errors, seen = [], [], set()
    observed_through = dt.datetime.now(dt.timezone.utc).date()
    coverage = sys.modules.get("console_coverage") or load_module("console_quality_hardware_coverage", "console_coverage.py")
    current_hardware = coverage.classify_platforms(game.get("platforms"))["consolePlatforms"]
    for record in document.get("entries", []):
        if record.get("id") != game["id"]:
            continue
        if record.get("scope") == "metadata-only" and not include_metadata_only:
            continue
        sid = record.get("sourceId", "")
        try:
            projected = supplemental_manifest_entry(record)
            if sum(item == projected for item in manifest.get("entries", [])) != 1:
                raise ValueError("source-not-in-exact-approved-manifest")
            if (not sid or sid in seen or record.get("name") != game["name"] or record.get("year") != game.get("year")
                    or record.get("sourceDescriptionSha256") != digest(game.get("description") or "")):
                raise ValueError("source-game-identity-or-description-changed")
            seen.add(sid)
            if record.get("kind") not in {"official-product", "official-manual", "published-review", "contemporary-review"} or record.get("scope") not in ({"gameplay-and-objective", "objective-only", "metadata-only"} if include_metadata_only else {"gameplay-and-objective", "objective-only"}):
                raise ValueError("source-kind-or-scope-unapproved")
            if "cc by-sa" in str(record.get("sourceLicense", "")).casefold() or "creativecommons.org/licenses/by-sa" in str(record.get("licenseUrl", "")):
                raise ValueError("source-external-rights-cannot-inherit-wikipedia-license")
            from console_licensed_print_variants import DRAGON_PLAYTHROUGH_METHOD, dragon_master_playthrough
            import console_game_boy_packages as game_boy_package
            if record.get("extractionVersion") not in {"visible-html-v2", "visible-html-with-image-labels-v1", "pdftotext-v1", "pdf-print-region-v1", "pdf-ocr-v1", "openai-web-v1", "openai-search-v1", DRAGON_PLAYTHROUGH_METHOD, game_boy_package.METHOD} or not re.match(r"\d{4}-\d{2}-\d{2}T", record.get("fetchedAt", "")):
                raise ValueError("source-acquisition-version-or-stamp-missing")
            if dt.datetime.fromisoformat(record["fetchedAt"].replace("Z", "+00:00")).date() > observed_through:
                raise ValueError("source-acquisition-stamp-is-future")
            url, final = record.get("sourceUrl", ""), record.get("finalUrl", "")
            if any(urlsplit(value).scheme not in {"http", "https"} or not urlsplit(value).hostname for value in (url, final)):
                raise ValueError("source-url-not-public-http")
            origin = record.get("origin", "cited-source")
            if record.get("scope") == "metadata-only" and origin != "manual-source-review":
                raise ValueError("metadata-only-adaptation-requires-explicit-source-identity-review")
            if origin == "cited-source":
                citation = record.get("citation", {})
                excerpt = citation.get("citationExcerpt", "")
                if (citation.get("wikipediaUrl") != data["sourceUrl"] or citation.get("wikipediaRevision") != data["lastRevisionId"]
                        or citation.get("wikipediaSha256") != data["revisionWikitextSha256"]
                        or not excerpt or excerpt not in data["revisionWikitext"] or digest(excerpt) != citation.get("citationSha256")
                        or not citation_url_matches(citation.get("citedUrl", ""), url) or citation.get("citedUrl") not in excerpt
                        or not citation.get("citedTitle") or citation["citedTitle"] not in excerpt):
                    raise ValueError("source-citation-not-in-exact-pinned-own-article")
            elif origin == "manual-source-review":
                identity_review = record.get("identity", {})
                reviewed_at = identity_review.get("reviewedAt", "")
                expected_scopes = {"distinct-hardware-adaptation", "original-product-metadata"} if record.get("scope") == "metadata-only" else {"base-game"}
                if (identity_review.get("productScope") not in expected_scopes or not identity_review.get("basis")
                        or not re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:T[^\s]+)?", reviewed_at)):
                    raise ValueError("source-manual-identity-review-incomplete")
                if dt.datetime.fromisoformat(reviewed_at.replace("Z", "+00:00")).date() > observed_through:
                    raise ValueError("source-manual-identity-review-is-future")
            else:
                raise ValueError("source-origin-unapproved")
            artifact = (ROOT / record.get("rawFile", "")).resolve()
            if not artifact.is_relative_to((ROOT / ".cache/console-expansion-3/supplemental/raw").resolve()) or not artifact.is_file():
                raise ValueError("source-artifact-missing-or-outside-frozen-cache")
            raw = artifact.read_bytes()
            if hashlib.sha256(raw).hexdigest() != record.get("rawSha256"):
                raise ValueError("source-raw-artifact-changed")
            if record["extractionVersion"] == "pdftotext-v1":
                extracted = extract_supplemental_pdf(raw)
                if record.get("extractionToolVersion") != extracted["toolVersion"]:
                    raise ValueError("source-pdf-extraction-tool-version-changed")
            elif record["extractionVersion"] == "pdf-print-region-v1":
                region = record.get("pdfReviewRegion")
                if (record.get("kind") != "contemporary-review" or origin != "manual-source-review"
                        or record.get("artifactKind") != "original-pdf" or not isinstance(region, dict)
                        or record.get("identity", {}).get("titlePageNumber") != region.get("pageNumber")):
                    raise ValueError("printed-review-region-requires-own-dated-editorial-product-page")
                extracted = extract_supplemental_pdf(raw, review_region=region)
                if record.get("extractionToolVersion") != extracted["toolVersion"]:
                    raise ValueError("source-pdf-extraction-tool-version-changed")
            elif record["extractionVersion"] == "pdf-ocr-v1":
                ocr = load_module("console_quality_manual_ocr", "console_manual_ocr.py")
                ocr_receipt = record.get("ocr") or {}
                extracted = ocr.extract_manual_ocr(raw, ocr_receipt.get("pageNumbers"),
                                                   language=(ocr_receipt.get("options") or {}).get("language", "eng"))
                ocr.validate_visual_review(record, extracted, cutoff=observed_through)
            elif record["extractionVersion"] in {"openai-web-v1", "openai-search-v1"}:
                web = load_module("console_quality_web_supplement", "console_supplement_web.py")
                extracted = web.extract_supplemental_web(raw)
                receipt = json.loads(raw)
                artifact_kind = ("public-web-search-retrieval-receipt" if record["extractionVersion"] == "openai-search-v1"
                                 else "public-web-retrieval-receipt")
                if (origin != "manual-source-review" or record.get("artifactKind") != artifact_kind
                        or receipt.get("sourceUrl") != url or extracted.get("finalUrl") != final
                        or record.get("extractionVersion") != extracted["toolVersion"]
                        or record.get("extractionToolVersion") != extracted["toolVersion"]):
                    raise ValueError("source-public-web-receipt-origin-url-or-version-changed")
            elif record["extractionVersion"] == DRAGON_PLAYTHROUGH_METHOD:
                if (origin != "manual-source-review" or record.get("kind") != "published-review" or final != url
                        or record.get("artifactKind") != "original-html" or record.get("extractionToolVersion") != DRAGON_PLAYTHROUGH_METHOD):
                    raise ValueError("source-playthrough-identity-or-extraction-mismatch")
                extracted = dragon_master_playthrough(raw, game, url)
            elif record["extractionVersion"] == game_boy_package.METHOD:
                extracted = game_boy_package.extract(raw, game, record, ROOT)
            else:
                extracted = extract_supplemental_html(raw, include_image_labels=record['extractionVersion'] == 'visible-html-with-image-labels-v1')
            text = record.get("text", "")
            if not text or extracted["text"] != text or digest(text) != record.get("textSha256") or extracted["title"] != record.get("title"):
                raise ValueError("source-visible-text-or-title-does-not-reproduce")
            identity = record.get("identity", {})
            import console_hercules_package as hercules_package
            if url == hercules_package.CATALOG and not hercules_package.package_reproduces(record, raw, extracted, ROOT):
                raise ValueError("source-original-hercules-retail-package-does-not-reproduce")
            title = identity.get("canonicalTitle", "")
            allowed_titles = {supplemental_title_key(game["name"]), supplemental_title_key(title_text(box.get("title") or box.get("name") or ""))}
            title_quote, platform_quote = identity.get("titleQuote", ""), identity.get("platformQuote", "")
            observed_alias = identity.get("observedTitleAlias")
            release_heading_alias = (observed_alias == title.replace(" & ", " and ") and " & " in title
                                     and re.search(r"\bannounced that " + re.escape(title) + r" for [^.!?\n]+? is now available\b", text))
            from console_licensed_original_variants import jet_fusion_release_title, robocop_manual_title, wacky_sports_manual_title
            from console_licensed_adaptations import (aguri_manual_hardware, aguri_manual_title, edition_printed_hardware,
                                                      edition_printed_title, pugsley_manual_title)
            from console_licensed_print_variants import (aragorn_launch_title, batman_cd_review_title, dragon_master_playthrough_hardware,
                                                        jackass_ds_review_hardware, wrestlemania_n64_manual_title)
            import console_ys_mask_of_sun as ys_mask
            import console_tengai_makyo_ii as tengai_ii
            observed_alias_valid = bool(observed_alias and observed_alias in title_quote
                                        and (release_heading_alias or diacritic_title_alias(title, observed_alias)
                                             or own_review_brand_title(title, observed_alias, url, text)
                                             or robocop_manual_title(game, record, identity)
                                             or jet_fusion_release_title(game, record, identity, text)
                                             or wacky_sports_manual_title(game, record, identity, text)
                                             or batman_cd_review_title(title, observed_alias, url, text)
                                             or pugsley_manual_title(game, record, identity)
                                             or aguri_manual_title(game, record, identity, text)
                                             or ys_mask.manual_title(game, record, identity)
                                             or tengai_ii.title_alias(title, observed_alias, url, text)
                                             or edition_printed_title(game, record, identity, text)
                                             or wrestlemania_n64_manual_title(game, record, identity)))
            if observed_alias is not None and not observed_alias_valid:
                raise ValueError("source-observed-title-alias-is-not-an-exact-presentation")
            reviewed_alias_valid = approved_wikipedia_title_alias(identity, game, data, box, title_quote, origin)
            if identity.get("reviewedTitleAlias") is not None and not reviewed_alias_valid:
                raise ValueError("source-reviewed-regional-title-alias-does-not-reproduce")
            catalog_title_valid = False
            if identity.get("catalogManualIdentity") is not None:
                from console_printed_manual_catalog import exact_title
                catalog_title_valid = exact_title(game, record, extracted, ROOT, extract_supplemental_html)
                if not catalog_title_valid:
                    raise ValueError("source-printed-manual-catalog-title-does-not-reproduce")
            page_title_proof = False
            if identity.get("titlePageNumber") is not None:
                page_number = identity["titlePageNumber"]
                pages = extracted.get("pages", [])
                if (record["extractionVersion"] not in {"pdftotext-v1", "pdf-print-region-v1", "pdf-ocr-v1"} or origin != "manual-source-review"
                        or not isinstance(page_number, int) or isinstance(page_number, bool) or not 1 <= page_number <= len(pages)
                        or digest(pages[page_number - 1]) != identity.get("titlePageTextSha256")
                        or not title_quote or title_quote not in pages[page_number - 1]):
                    raise ValueError("source-pdf-approved-visible-title-page-does-not-reproduce")
                page_title_proof = True
            import console_yakochu_sources as yakochu
            from console_armorines_variants import publisher_title as armorines_title
            from console_thq_adaptations import monsters_booklet_hardware, nicktoons_title
            from console_licensed_adaptations import surma_launch_title
            from console_ferrari_flintstones_variants import flintstones_genesis_title, original_hardware as ferrari_flintstones_hardware
            from console_super_robot_wars_profiles import hardware_in_header as robot_wars_hardware_in_header
            publisher_title_header = (yakochu.own_athena_header(title, observed_alias, url, text)
                                      or armorines_title(title, observed_alias, url, text)
                                      or nicktoons_title(title, observed_alias, url, text)
                                      or surma_launch_title(title, observed_alias, url, text)
                                      or flintstones_genesis_title(title, url, text)
                                      or aragorn_launch_title(title, url, text))
            if (identity.get("status") != "exact-product" or not identity.get("basis") or not title
                    or supplemental_title_key(title) not in allowed_titles
                    or not title_quote or (title_quote not in text and title_quote not in extracted["title"]) or not platform_quote
                    or (platform_quote not in text and not robot_wars_hardware_in_header(url, platform_quote, extracted['title']))
                    or not (supplemental_title_key(title) in supplemental_title_key(title_quote) or observed_alias_valid or reviewed_alias_valid or catalog_title_valid)
                    or not (page_title_proof or publisher_title_header
                            or any(title_quote in heading for heading in extracted["headings"] + [extracted["title"]]))):
                raise ValueError("source-own-product-title-proof-unverified")
            header_without_title = re.sub(re.escape(title), "", " ".join(extracted["headings"][:1] + [extracted["title"]]), flags=re.I)
            if re.search(r"\b(?:remakes?|remaster(?:ed)?|HD|deluxe|definitive|anniversary|collection|compilation|expansion|DLC)\b", header_without_title, re.I):
                raise ValueError("source-edition-or-related-product-scope-unresolved")
            hardware = coverage.classify_platforms(identity.get("platforms"))
            hardware_title = (identity["reviewedTitleAlias"]["value"] if reviewed_alias_valid
                              else observed_alias if observed_alias_valid else title)
            from console_formula_one_06_reviews import original_review_hardware
            from console_f1_circus_manual import famicom_hardware
            from console_crackout_manual import manual_hardware as crackout_disk_hardware
            from console_buzz_junior_scope import original_review_hardware as buzz_review_hardware
            from console_fu_un_bakumatsu import source_hardware as bakumatsu_hardware
            from console_spirou_robot_invasion import review_hardware as spirou_hardware
            from console_literal_title_alias import (a_rank_thunder_review_hardware, cobra_review_hardware, evander_boxing_review_hardware,
                                                    genjin_land_review_hardware)
            from console_motoko_credits import exact_review_hardware as motoko_hardware
            from console_armorines_variants import typed_hardware_quote as armorines_hardware
            from console_bass_rush_sources import hardware_quote as bass_rush_hardware
            from console_ssx3_sources import manual_hardware_quote as ssx3_hardware
            from console_transformers_prime_sources import developer_platform as transformers_hardware
            from console_goemon_original_scope import playstation_hardware as goemon_hardware
            from console_shiren_gb2_scope import system_hardware as shiren_gb2_hardware
            from console_carrot_patch_release import review_hardware as carrot_patch_hardware
            from console_licensed_adaptations import legends_guide_hardware, wwf_manual_hardware
            from console_steel_cage_scope import hardware_quote as steel_cage_hardware
            from console_konami_football_sources import hardware_quote as konami_football_hardware
            from console_nba_original_sources import hardware_quote as nba_original_hardware
            from console_metal_max_scope import source_hardware as metal_max_hardware
            from console_puyo_puyon_scope import source_hardware as puyo_puyon_hardware
            from console_azure_dreams_sources import konami_compatibility as azure_hardware
            from console_robopon_profile import publisher_hardware as robopon_hardware
            from console_somari_release import review_hardware as somari_hardware
            from console_super_robot_wars_profiles import hardware_quote as robot_wars_hardware
            from console_f1_hero_md_profile import hardware_quote as f1_hero_hardware
            if (hardware["status"] != "reported-console-only" or not set(hardware["consolePlatforms"]).issubset(current_hardware)
                    or not (record["extractionVersion"] == "pdf-ocr-v1"
                            or re.search(r"\b(?:platforms?|systems?|formats?|consol[ae]s?|versions?|releases?|exclusive|reviewed\s+on|test[ée]\s+(?:pour|sur)|for|on)\b", platform_quote, re.I)
                            or any(own_review_header_supports(platform_quote, platform, hardware_title)
                                   or own_store_header_supports(platform_quote, platform, hardware_title, url)
                                   or own_device_play_statement(platform_quote, platform)
                                   or japanese_hardware_game_statement(platform_quote, platform, coverage)
                                   or japanese_metadata_hardware_supports(platform_quote, platform)
                                   or metal_max_hardware(platform_quote, platform, hardware_title, url)
                                   or puyo_puyon_hardware(platform_quote, platform, hardware_title, url)
                                   or azure_hardware(platform_quote, platform, hardware_title, url)
                                   or robopon_hardware(platform_quote, platform, hardware_title, url)
                                   or somari_hardware(platform_quote, platform, hardware_title, url)
                                   or robot_wars_hardware(platform_quote, platform, hardware_title, url)
                                   or ys_mask.manual_hardware(platform_quote, platform, hardware_title, url)
                                   or tengai_ii.source_hardware(platform_quote, platform, hardware_title, url)
                                   or game_boy_package.package_hardware(platform_quote, platform, hardware_title, url)
                                   or edition_printed_hardware(platform_quote, platform, hardware_title, url)
                                   or french_own_library_release_supports(platform_quote, platform, hardware_title, coverage)
                                   or spanish_metadata_hardware_supports(platform_quote, platform, coverage)
                                   or german_metadata_hardware_supports(platform_quote, platform, coverage)
                                   or buzz_review_hardware(url, title_quote, platform_quote, platform)
                                   or spirou_hardware(platform_quote, platform, hardware_title, url)
                                   or daily_radar_test_drive_hardware(platform_quote, platform, hardware_title, url)
                                   or genjin_land_review_hardware(platform_quote, platform, hardware_title, url)
                                   or a_rank_thunder_review_hardware(platform_quote, platform, hardware_title, url)
                                   or evander_boxing_review_hardware(platform_quote, platform, hardware_title, url)
                                   or yakochu.exact_hardware(platform_quote, platform, hardware_title, url)
                                   or motoko_hardware(platform_quote, platform, hardware_title, url)
                                   or cobra_review_hardware(platform_quote, platform, hardware_title, url)
                                   or armorines_hardware(hardware_title, url, platform, platform_quote,
                                       record['extractionVersion'] == 'pdf-ocr-v1')
                                   or bass_rush_hardware(platform_quote, platform, hardware_title, url,
                                                        record['extractionVersion'] == 'pdf-ocr-v1')
                                   or transformers_hardware(platform_quote, platform, hardware_title, url)
                                   or goemon_hardware(platform_quote, platform, hardware_title, url)
                                   or shiren_gb2_hardware(platform_quote, platform, hardware_title, url)
                                   or carrot_patch_hardware(platform_quote, platform, hardware_title, url)
                                   or legends_guide_hardware(platform_quote, platform, hardware_title, url)
                                   or wwf_manual_hardware(platform_quote, platform, hardware_title, url)
                                   or jackass_ds_review_hardware(platform_quote, platform, hardware_title, url)
                                   or dragon_master_playthrough_hardware(platform_quote, platform, hardware_title, url)
                                   or steel_cage_hardware(platform_quote, platform, hardware_title, url)
                                   or konami_football_hardware(platform_quote, platform, hardware_title, url)
                                   or nba_original_hardware(platform_quote, platform, hardware_title, url)
                                   or ferrari_flintstones_hardware(hardware_title, url, platform, platform_quote)
                                   or crackout_disk_hardware(record, platform)
                                   or original_review_hardware(platform_quote, platform, hardware_title, url)
                                   for platform in hardware["consolePlatforms"]))
                    or re.search(r"\b(?:not|unreleased|cancelled|canceled|planned|upcoming)\b|非対応|未発売|発売予定|中止", platform_quote, re.I)):
                raise ValueError("source-own-release-platform-link-unverified")
            for platform in hardware["consolePlatforms"]:
                if not (original_review_hardware(platform_quote, platform, hardware_title, url) or famicom_hardware(record, platform)
                        or metal_max_hardware(platform_quote, platform, hardware_title, url)
                        or puyo_puyon_hardware(platform_quote, platform, hardware_title, url)
                        or azure_hardware(platform_quote, platform, hardware_title, url)
                        or robopon_hardware(platform_quote, platform, hardware_title, url)
                        or somari_hardware(platform_quote, platform, hardware_title, url)
                        or robot_wars_hardware(platform_quote, platform, hardware_title, url)
                        or f1_hero_hardware(platform_quote, platform, hardware_title, url)
                        or ys_mask.manual_hardware(platform_quote, platform, hardware_title, url)
                        or tengai_ii.source_hardware(platform_quote, platform, hardware_title, url)
                        or game_boy_package.package_hardware(platform_quote, platform, hardware_title, url)
                        or aguri_manual_hardware(platform_quote, platform, hardware_title, url)
                        or edition_printed_hardware(platform_quote, platform, hardware_title, url)
                        or crackout_disk_hardware(record, platform)
                        or buzz_review_hardware(url, title_quote, platform_quote, platform)
                        or bakumatsu_hardware(url, platform, hardware_title, platform_quote)
                        or spirou_hardware(platform_quote, platform, hardware_title, url)
                        or daily_radar_test_drive_hardware(platform_quote, platform, hardware_title, url)
                        or genjin_land_review_hardware(platform_quote, platform, hardware_title, url)
                        or a_rank_thunder_review_hardware(platform_quote, platform, hardware_title, url)
                        or evander_boxing_review_hardware(platform_quote, platform, hardware_title, url)
                        or yakochu.exact_hardware(platform_quote, platform, hardware_title, url)
                        or motoko_hardware(platform_quote, platform, hardware_title, url)
                        or cobra_review_hardware(platform_quote, platform, hardware_title, url)
                        or armorines_hardware(hardware_title, url, platform, platform_quote,
                            record['extractionVersion'] == 'pdf-ocr-v1')
                        or bass_rush_hardware(platform_quote, platform, hardware_title, url,
                                             record['extractionVersion'] == 'pdf-ocr-v1')
                        or ssx3_hardware(platform_quote, platform, hardware_title, url,
                                         record['extractionVersion'] == 'pdf-ocr-v1')
                        or monsters_booklet_hardware(hardware_title, url, platform, platform_quote,
                                                     record['extractionVersion'] == 'pdf-ocr-v1')
                        or transformers_hardware(platform_quote, platform, hardware_title, url)
                        or goemon_hardware(platform_quote, platform, hardware_title, url)
                        or shiren_gb2_hardware(platform_quote, platform, hardware_title, url)
                        or carrot_patch_hardware(platform_quote, platform, hardware_title, url)
                        or legends_guide_hardware(platform_quote, platform, hardware_title, url)
                        or wwf_manual_hardware(platform_quote, platform, hardware_title, url)
                        or jackass_ds_review_hardware(platform_quote, platform, hardware_title, url)
                        or dragon_master_playthrough_hardware(platform_quote, platform, hardware_title, url)
                        or steel_cage_hardware(platform_quote, platform, hardware_title, url)
                        or konami_football_hardware(platform_quote, platform, hardware_title, url)
                        or nba_original_hardware(platform_quote, platform, hardware_title, url)
                        or ferrari_flintstones_hardware(hardware_title, url, platform, platform_quote)
                        or hardware_quote_supports(platform_quote, platform, coverage, hardware_title,
                            visually_reviewed_manual=record["extractionVersion"] == "pdf-ocr-v1")):
                    raise ValueError("source-platform-quote-does-not-support-declared-hardware")
            prepared_text = text
            editorial_scope = record.get("editorialScope")
            if editorial_scope is not None:
                start, end = editorial_scope.get("start"), editorial_scope.get("end")
                if (not isinstance(start, int) or isinstance(start, bool) or not isinstance(end, int) or isinstance(end, bool)
                        or not 0 <= start < end <= len(text) or not editorial_scope.get("basis")
                        or digest(text[start:end]) != editorial_scope.get("textSha256")):
                    raise ValueError("source-approved-editorial-scope-does-not-reproduce")
                prepared_text = text[start:end]
                if not substantial_source_text(prepared_text):
                    raise ValueError("source-approved-editorial-scope-insufficient-narrative")
            manifest_sha = digest(json.dumps(projected, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
            valid.append({"url": url, "field": "Supplemental gameplay: " + sid, "kind": "supplemental-" + record["kind"], "text": prepared_text,
                          "sourceSha256": record["rawSha256"], "sectionSha256": digest(prepared_text), "supplementalSourceId": sid,
                          "sourceAcquisitionId": sid, "manifestEntrySha256": manifest_sha, "objectiveOnly": record["scope"] == "objective-only",
                          "platformScope": hardware["consolePlatforms"], "reviewedScopeBasis": identity["basis"],
                          "sourceArtifactKind": record.get("artifactKind", "original-pdf" if record["extractionVersion"] == "pdftotext-v1" else "original-html"),
                          "sourceLicense": record.get("sourceLicense") or "Copyright/reuse terms are defined by the original source; no reuse license is inferred.",
                          "identity": {"sourceId": sid, "sourceUrl": url, "finalUrl": final, "origin": origin, "sourceKind": "supplemental-" + record["kind"],
                                       "rawSha256": record["rawSha256"], "textSha256": digest(prepared_text), "extractedFullTextSha256": record["textSha256"], "scope": record["scope"],
                                       "objectiveOnly": record["scope"] == "objective-only", "manifestEntrySha256": manifest_sha,
                                       "artifactKind": record.get("artifactKind", "original-pdf" if record["extractionVersion"] == "pdftotext-v1" else "original-html"),
                                       "platformScope": hardware["consolePlatforms"], "reviewedScopeBasis": identity["basis"],
                                       **{key: identity[key] for key in ("titlePageNumber", "titlePageTextSha256") if key in identity},
                                       **({"ocr": copy.deepcopy(record["ocr"]), "ocrVisualReview": copy.deepcopy(identity["ocrVisualReview"])} if record["extractionVersion"] == "pdf-ocr-v1" else {}),
                                       **({"observedTitleAlias": observed_alias} if observed_alias is not None else {}),
                                       **({"reviewedTitleAlias": copy.deepcopy(identity["reviewedTitleAlias"])} if reviewed_alias_valid else {}),
                                       **({"editorialScope": copy.deepcopy(editorial_scope)} if editorial_scope is not None else {}),
                                       "reviewFile": "scripts/console-supplemental-sources.json"}})
            if record["scope"] == "metadata-only":
                valid[-1]["metadataOnly"] = True
                valid[-1]["identity"]["metadataOnly"] = True
                valid[-1]["identity"]["productScope"] = identity["productScope"]
        except (ValueError, KeyError, OSError) as error:
            errors.append(str(sid) + ":" + str(error))
    return valid, errors

# These narrow own-game classifications supplement the shared gameplay rules.
# No sport is inferred from a title, setting, character action or minigame.
EXTRA_RULES = [
    GAMEPLAY.Rule("pet-simulation", r"\bpet[- ]simulation\s+(?:video\s+)?game\b", ("Life Sim",)),
    GAMEPLAY.Rule("golf", r"\bgolf\s+(?:video\s+)?game\b", ("Golf",)),
    GAMEPLAY.Rule("tennis", r"\btennis\s+(?:video\s+)?game\b", ("Tennis",)),
    GAMEPLAY.Rule("basketball", r"\bbasketball\s+(?:video\s+)?game\b", ("Basketball",)),
    GAMEPLAY.Rule("baseball", r"\bbaseball\s+(?:video\s+)?game\b", ("Baseball",)),
    GAMEPLAY.Rule("soccer", r"\b(?:soccer|association football)\s+(?:video\s+)?game\b", ("Football (Soccer)",)),
    GAMEPLAY.Rule("american-football", r"\bAmerican football\s+(?:video\s+)?game\b", ("Football (American)",)),
    GAMEPLAY.Rule("skateboarding", r"\bskateboarding\s+(?:video\s+)?game\b", ("Skateboarding",)),
    GAMEPLAY.Rule("snowboarding", r"\bsnowboarding\s+(?:video\s+)?game\b", ("Snowboarding",)),
    GAMEPLAY.Rule("fishing", r"\bfishing\s+(?:simulation\s+|video\s+)?game\b", ("Fishing",)),
]
GAMEPLAY.COMPILED_RULES = list(GAMEPLAY.COMPILED_RULES) + [(rule, re.compile(rule.pattern, re.I)) for rule in EXTRA_RULES]
GAMEPLAY.GENRE_RULES = GAMEPLAY.GENRE_RULES | {rule.name for rule in EXTRA_RULES}

PLAYER_ACTION = re.compile(
    r"\b(?:the\s+)?players?\s+(?:(?:must|can|may|will|also|then|have\s+to|has\s+to)\s+)?"
    r"(?:races?|competes?|battles?|fights?|defeats?|rescues?|solves?|collects?|gathers?|explores?|"
    r"navigates?|survives?|builds?|manages?|raises?|cares?\s+for|trains?|breeds?|scores?|guides?|"
    r"completes?|protects?|destroys?|avoids?|shoots?|matches?|arranges?|connects?|steers?|pilots?|"
    r"directs?|performs?|attacks?|defends?|jumps?|runs?|catches?|feeds?|buys?|sells?|plants?|"
    r"harvests?|cooks?|repairs?|balances?|leads?|commands?|assembles?|ranks?|answers?|selects?|"
    r"traverses?|reaches?|escapes?|wins?|unlocks?|reunites?|restores?|frees?|accumulates?)\b",
    re.I,
)
GOAL = re.compile(
    r"\b(?:the\s+)?(?:main\s+|primary\s+)?(?:objective|goal|aim)\b[^.!?\n]{0,75}\b(?:is|being|involves?|consists?)\b|"
    r"\b(?:the\s+)?players?\b[^.!?\n]{0,60}\b(?:must|need\s+to|needs\s+to|tasked\s+with|"
    r"tasked\s+to|required\s+to|tries?\s+to|attempts?\s+to|aims?\s+to|seeks?\s+to|has\s+to|have\s+to)\b|"
    r"\btasks?\s+(?:the\s+)?players?\s+with\b",
    re.I,
)
PRIMARY_ACTION = re.compile(
    r"\b(?:the\s+)?players?\s+(?:races?|competes?|defeats?|rescues?|solves?|collects?|gathers?|explores?|"
    r"navigates?|survives?|builds?|manages?|raises?|cares?\s+for|trains?|breeds?|scores?|guides?|"
    r"completes?|protects?|destroys?|avoids?|catches?|harvests?|cooks?|leads?|commands?|"
    r"traverses?|reaches?|escapes?|wins?|unlocks?|reunites?|restores?|frees?|accumulates?)\b", re.I)
# A role alone is not a gameplay objective. Require a concrete action joined to
# the same explicitly player-controlled subject, within one eligible sentence.
PLAYER_ROLE = re.compile(r"\b(?:the\s+)?players?\s+(?:directly\s+)?(?:controls?|take(?:s)?\s+(?:on\s+)?the\s+role\s+of|assumes?\s+the\s+role\s+of)\b", re.I)
CONTROLLED_CONNECTOR = re.compile(r"\b(?:and|as\s+(?:he|she|they|it)|quest\s+to|to)\s+", re.I)
CONTROLLED_ACTION = re.compile(
    r"(?:battles?|fights?|defeats?|rescues?|solves?|collects?|gathers?|explores?|navigates?|"
    r"survives?|builds?|manages?|scores?|guides?|completes?|protects?|destroys?|avoids?|"
    r"traverses?|reaches?|escapes?|wins?|unlocks?|reunites?|restores?|frees?|steals?|infiltrates?|prevents?|stops?)\b", re.I)
FIELD_FORBIDDEN = re.compile(r"\b(?:unknown|unreleased|cancelled|canceled|planned|TBA|TBD)\b", re.I)
MODES = {"singleplayer", "multiplayer", "co op"}
PRODUCT_SCOPE = re.compile(r"\b(?:DLC|downloadable\s+content|expansions?|add[- ]?ons?|standalone|remakes?|remaster(?:ed|s)?|enhanced|versions?|editions?|ports?|compilations?|collections?)\b", re.I)
OWN_PLAY_HEADING = re.compile(r"^(?:Overview|Rules|Game\s+system|Mechanics|Game\s+mechanics|Game\s+modes|Game\s+content|Playing|Description|Game\s+description|System)$", re.I)
MIXED_PLAY_HEADING = re.compile(r"^Gameplay\s+(?:and|&)\s+(?:plot|story|synopsis)$", re.I)


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def proof(passage, start, end, basis):
    """Retain an exact short match plus offsets into a hashed eligible section."""
    text = passage["text"]
    words = list(re.finditer(r"\S+", text[start:end]))
    if len(words) > 20:
        end = start + words[19].end()
    source_kind = ({"sourceKind": "wikipedia-gameplay"}
                   if passage["section"].startswith("Selected original gameplay: ") else {})
    return {"sourceUrl": passage["sourceUrl"], "sourceRevision": passage["sourceRevision"],
            "sourceSha256": passage["sourceSha256"], "section": passage["section"],
            "sectionSha256": digest(text), "excerpt": text[start:end],
            "matchStart": start, "matchEnd": end, "basis": basis, **source_kind, **LICENSE}


def platform_fighter_classification(game, data, box, passages):
    """Retain an explicit own-product leaf classification and its parents.

    Fighting alone, platform scenery and comparisons cannot establish this
    genre. Only the selected visible genre or an exact own-title assertion in
    an already eligible Introduction/Gameplay paragraph can do so.
    """
    selected = None
    raw = box.get("genre") or ""
    values, error = field_values(raw) if raw else ([], None)
    if not error:
        text = "\n".join(values)
        for value in values:
            if re.fullmatch(r"platform (?:fighter|fighting game)", value, re.I):
                passage = {"text": text, "section": "Infobox video game.genre", "sourceUrl": data["sourceUrl"],
                           "sourceRevision": data["lastRevisionId"], "sourceSha256": data["revisionWikitextSha256"]}
                start = text.index(value)
                selected = {**proof(passage, start, start + len(value), "explicit-own-platform-fighter-classification"),
                            "fieldSha256": digest(raw), "sourceKind": "wikipedia-infobox-genre"}
                break
    if selected is None:
        title = re.escape(game["name"])
        assertion = re.compile(r"^\s*" + title + r"\s+(?:is|was)\s+(?:an?\s+)?(?:(?:19|20)\d{2}\s+)?"
                               r"(?:crossover\s+)?platform (?:fighter|fighting game)\b(?![-\w])"
                               r"(?=$|[,.;!?]|\s+(?:for|in which|that|with|where|featuring|developed|released|published)\b)", re.I)
        for passage in passages:
            if passage.get("objectiveOnly") or passage.get("metadataOnly"):
                continue
            if passage.get("section") not in {"Introduction", "Gameplay"}:
                continue
            for paragraph in re.finditer(r"[^\n]+", passage["text"]):
                match = assertion.match(paragraph[0])
                if not match:
                    continue
                # Qualifiers on the assertion belong to that product scope.
                # A later comparison does not undo a preceding direct claim.
                tail = paragraph[0][match.end():]
                sentence_tail = re.split(r"[.!?]\s|\n", tail, maxsplit=1)[0]
                if PRODUCT_SCOPE.search(sentence_tail) or re.search(
                        r"\b(?:not|never|without|instead|rather|only|optional|modes?|mini[- ]?games?|sequels?|spin[- ]?offs?|follow[- ]?ups?)\b",
                        sentence_tail, re.I):
                    continue
                start, end = paragraph.start() + match.start(), paragraph.start() + match.end()
                selected = {**proof(passage, start, end, "explicit-own-platform-fighter-classification"),
                            "sourceKind": "wikipedia-introduction" if passage["section"] == "Introduction" else "wikipedia-gameplay"}
                break
            if selected:
                break
    if selected is None or not re.search(r"\bplatform (?:fighter|fighting game)\b", selected["excerpt"], re.I):
        return []
    return [{"tag": tag, **selected, "sourceClassification": "Platform Fighter", "taxonomyRole": role,
             "taxonomyRelationship": "exact-source-classification" if role == "classification" else "parent-of-platform-fighter"}
            for tag, role in (("Platform Fighter", "classification"), ("Platformer", "parent"), ("Fighting", "parent"))]


def core_classification_first(evidence):
    """Keep a proven core genre ahead of optional secondary play features."""
    core = [item for item in evidence if item.get("sourceClassification") == "Platform Fighter"]
    ordered = core + [item for item in evidence if item not in core]
    seen, result = set(), []
    for item in ordered:
        key = GAMEPLAY.key(item["tag"])
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def eligible_sentences(game, passage):
    """Own-game play assertions only; reject named side-products and DLC scope."""
    if passage.get("explicitModeLabels") or GAMEPLAY.SECTION_FORBIDDEN.search(passage["section"]):
        return
    text = passage["text"]
    for match in re.finditer(r"[^.!?\n]+(?:[.!?]+|$)", text):
        sentence = match[0]
        if GAMEPLAY.REJECT.search(sentence) or GAMEPLAY.OTHER_SCOPE.search(sentence):
            continue
        before = text.rfind("\n\n", 0, match.start())
        after = text.find("\n\n", match.end())
        paragraph = text[before + 2 if before >= 0 else 0:after if after >= 0 else len(text)]
        if PRODUCT_SCOPE.search(paragraph):
            continue
        yield match


def objective_facts(game, passages):
    objectives, actions = [], []
    seen = set()
    for passage in passages:
        for sentence in eligible_sentences(game, passage):
            player_action, goal, primary = PLAYER_ACTION.search(sentence[0]), GOAL.search(sentence[0]), PRIMARY_ACTION.search(sentence[0])
            role = PLAYER_ROLE.search(sentence[0])
            connector = CONTROLLED_CONNECTOR.search(sentence[0], role.end(), min(len(sentence[0]), role.end() + 200)) if role else None
            # Only the first role-linked clause may describe that actor's goal.
            # Searching onward would misread "prevent a villain ... to destroy"
            # as the player's own objective to destroy the world.
            controlled = CONTROLLED_ACTION.match(sentence[0], connector.end()) if connector else None
            if primary and not re.search(r"\w", sentence[0][primary.end():]):
                primary = None
            if controlled and not re.search(r"\w", sentence[0][controlled.end():]):
                controlled = None
            if not (player_action or goal or controlled):
                continue
            # A quoted fictional game or an example cannot establish play.
            if re.search(r'"[^"\n]*\b(?:player|goal|objective)\b[^"\n]*"', sentence[0], re.I):
                continue
            normalized = re.sub(r"\s+", " ", sentence[0]).strip().casefold()
            if normalized in seen:
                continue
            seen.add(normalized)
            relevant = goal or primary or player_action
            start = sentence.start() + (controlled.start() if controlled else relevant.start())
            evidence = proof(passage, start, sentence.end(), "explicit-own-player-action-or-objective")
            if controlled:
                evidence["actorEvidence"] = proof(passage, sentence.start() + role.start(), sentence.start() + connector.start(), "explicit-player-controls-action-subject")
            if goal or primary or controlled:
                objectives.append(evidence)
            if player_action or controlled:
                actions.append(evidence)
    return objectives[:4], actions[:6]


def field_values(raw):
    """Flatten only presentation lists; unknown templates keep a field on hold."""
    global CORPUS
    if CORPUS is None:
        CORPUS = load_module("console_quality_corpus", "prepare-description-corpus.py")
    if CORPUS.mwparserfromhell is None:
        raise RuntimeError("Use project .venv: mwparserfromhell is required before quality reports can be written")
    code = CORPUS.mwparserfromhell.parse(PLATFORMS.remove_refs(raw))
    wrappers = {"ubl", "ubli", "ublist", "cslist", "unbulleted list", "unbulletedlist", "hlist", "flatlist", "flat list", "plainlist", "plain list", "collapsible list", "nowrap", "nobr", "small", "nobold", "noitalic"}
    # Citations/notes are not company values. Remove enclosing notes first so
    # a remaster company inside an efn cannot leak into the original developer.
    citations = {"efn", "efn-ua", "refn", "cn", "citation needed", "fact", "sfn", "sfnp", "harvnb", "harvtxt", "r", "rp", "n/a", "endplainlist"}
    for template in list(code.filter_templates(recursive=True)):
        if str(template.name).strip().casefold().replace("_", " ") in citations:
            try:
                code.replace(template, "")
            except ValueError:
                pass  # Already removed together with its enclosing note.
    # A collapsible regional-credit list can group companies under explicitly
    # bold hardware headings. Remove those labels only while their immediate
    # relationship to a regional-credit template is still visible. "Jaguar"
    # is a heading abbreviation here, never a global hardware/company alias.
    for template in list(code.filter_templates(recursive=True)):
        if str(template.name).strip().casefold().replace("_", " ") != "collapsible list":
            continue
        for param in template.params:
            if not str(param.name).strip().isdigit():
                continue
            def hardware_heading(match):
                label = match.group(2).strip()
                devices, others, error = hardware_field("Atari Jaguar" if label == "Jaguar" else label)
                return match.group(1) if devices and not others and not error else match.group(0)
            param.value = re.sub(
                r"(^|\s)'''([^'\n]+)'''\s*(?=\{\{(?:vgrelease|video game release|vgr)\s*\|)",
                hardware_heading, str(param.value), flags=re.I)
    for template in reversed(list(code.filter_templates(recursive=True))):
        name = str(template.name).strip().casefold().replace("_", " ")
        if name in {"'", "'s"}:
            code.replace(template, name)
            continue
        if name in {"ill", "interlanguage link", "interlanguage link multi"}:
            positional = [str(param.value) for param in template.params if str(param.name).strip().isdigit()]
            if not positional:
                return [], "ambiguous-interlanguage-field-template"
            code.replace(template, str(template.get("lt").value) if template.has("lt") else positional[0])
            continue
        if name == "abbr":
            positional = [str(param.value) for param in template.params if str(param.name).strip().isdigit()]
            if len(positional) < 2:
                return [], "ambiguous-abbreviation-field-template"
            code.replace(template, positional[0])
            continue
        if name in wrappers:
            items = [str(param.value) for param in template.params if str(param.name).strip().isdigit()]
            if name == "collapsible list" and template.has("title"):
                title = str(template.get("title").value)
                if "[[" in title:  # Explicit linked main company, not a UI label.
                    items.insert(0, title)
            replacement = "\n".join(items)
        elif name in {"vgrelease", "video game release", "vgr"}:
            positional = [str(param.value) for param in template.params if str(param.name).strip().isdigit()]
            while positional and not positional[-1].strip():
                positional.pop()
            if not positional or len(positional) % 2:
                return [], "ambiguous-regional-field-template"
            for region in positional[::2]:
                region = PLATFORMS.plain_wikitext(region).strip()
                hardware, _, hardware_error = hardware_field(region)
                if not ((hardware and not hardware_error) or re.fullmatch(r"(?:DS|NDS|GBA|GBC|PS[1-5]|PSP|JP|JPN|NA|EU|EUR|PAL|WW|AS|KR|KO|KOR|AUS|AU|BR|BRA|UK|CN|CHN|TW|SEA|INT|US|USA|FR|FRA|DE|GER|IT|ITA|ES|ESP|HK|NZ|RU|RUS)(?:\s*[/,&-]\s*(?:JP|JPN|NA|EU|EUR|PAL|WW|AS|KR|KO|KOR|AUS|AU|BR|BRA|UK|CN|CHN|TW|SEA|INT|US|USA|FR|FRA|DE|GER|IT|ITA|ES|ESP|HK|NZ|RU|RUS))*", region, re.I)):
                    return [], "ambiguous-regional-field-template"
            replacement = "\n".join(positional[1::2])
        else:
            return [], "unsupported-field-template"
        code.replace(template, "\n" + replacement + "\n")
    text = PLATFORMS.plain_wikitext(re.sub(r"(?i)<br\s*/?>", "\n", str(code)))
    if "{{" in text or FIELD_FORBIDDEN.search(text):
        return [], "ambiguous-field-value"
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    values = list(dict.fromkeys(re.sub(r"\s+", " ", part).strip(" *#;\t") for part in re.split(r"\n|;", text)))
    values = [value for value in values if value and value.casefold() not in {"none", "n/a", "not applicable"}
              and not PLATFORMS.resolve_platform(value)
              and not re.fullmatch(r"(?:NS|NSW|PS|XB|PS[1-5]|X360)(?:[,/ ]+(?:NS|NSW|PS|XB|PS[1-5]|X360))*", value, re.I)]
    return values, None if values else "not-established"


def reviewed_company_display_parse(game, data, field, raw_field, values, maintained):
    """Use an explicitly reviewed exact hardware heading/link presentation."""
    if field not in {"developer", "publisher"} or not maintained or not raw_field:
        return None
    from console_company_display import parse_company_display
    for item in maintained["evidence"]:
        if (item.get("kind") != "reviewed-company-display-parse" or item.get("metadataOnly") is not True
                or item.get("sourceUrl") != data["sourceUrl"]
                or item.get("sourceRevision") != data["lastRevisionId"]
                or item.get("sourceSha256") != data["revisionWikitextSha256"]
                or item.get("fieldSha256") != digest(raw_field)
                or item.get("sourceValues") != values or item.get("excerpt") != raw_field
                or item.get("section") != "Infobox video game." + field
                or item.get("sectionSha256") != digest(raw_field)):
            continue
        try:
            retained, joined = parse_company_display(raw_field, item.get("ignoredHardwareHeadings"), field_values, hardware_field,
                                                     item.get("qualifiedCompanyCredits"))
        except (ValueError, TypeError, KeyError):
            continue
        if (item.get("joinedLinkLabels") == joined and item.get("retainedValues") == retained
                and maintained["value"] == ", ".join(retained)):
            return retained, [copy.deepcopy(item)]
    return None


def introductory_company(data, game, field, passages):
    """Recover an absent company field only from an explicit own opening fact."""
    if field not in {"developer", "publisher"} or not passages:
        return [], []
    passage = passages[0]
    if passage.get("section") != "Introduction":
        return [], []
    text = passage["text"]
    # The selected source must actually start by naming this canonical product.
    # Typography such as '&' versus 'and' does not change its identity.
    title = re.escape(game["name"]).replace(r"\&", "(?:&|and)").replace(r"\ ", r"\s+")
    if not re.match(r"\s*" + title + r"(?=\W|$)", text, re.I):
        return [], []
    depth, end = 0, len(text)
    for index, character in enumerate(text):
        depth += (character == "(") - (character == ")")
        if index >= len(game["name"]) and depth == 0 and character in ".!?" and (index + 1 == len(text) or text[index + 1].isspace()):
            end = index
            break
    first = text[:end]
    if PRODUCT_SCOPE.search(first) or re.search(r"\b(?:planned|cancelled|canceled|reportedly|allegedly|uncredited|rumou?red)\b", first, re.I):
        return [], []
    pattern = r"\bdeveloped(?:\s+and\s+published)?\s+by\s+" if field == "developer" else r"\b(?:developed\s+and\s+)?published\s+by\s+"
    match = re.search(pattern + r"(?P<company>[^\n]+?)(?=,|;|\s+(?:and\s+(?:published|developed)\s+by|for|in|on|as|based\s+on|released|originally)\b|$)", first, re.I)
    if not match:
        return [], []
    company = match["company"].strip().rstrip(".")
    company = re.sub(r"^(?:the\s+)?(?:Austrian|Japanese|American|British|Canadian|French|German|Dutch|Swedish|Finnish|Australian)\s+(?:studio|company|developer|publisher)\s+", "", company)
    if (not company or len(company.split()) > 15 or FIELD_FORBIDDEN.search(company)
            or re.search(r"\b(?:game|consoles?|systems?|series|who|which|while|was|is)\b", company, re.I)):
        return [], []
    evidence = proof(passage, match.start(), match.end(), "explicit-own-opening-" + field + "-credit")
    return [company], [evidence]


def explicit_opening_series(game, passages):
    """Read verified explicit series relationships in exact product introductions."""
    reviewed = {
        'wikidata-Q2480473': (
            'The Itchy & Scratchy Game', ' is ',
            'Based on the American animated television series The Simpsons, it stars the cat and mouse pair Itchy & Scratchy',
            'The Simpsons', 'explicit-licensed-television-series',
        ),
        'wikidata-Q1965664': (
            'Zero the Kamikaze Squirrel', ', released years later in Japan',
            'It is a spin-off/sequel of the Aero the Acro-Bat series.',
            'Aero the Acro-Bat', 'explicit-own-opening-series',
        ),
    }
    if game['id'] not in reviewed or not passages:
        return [], []
    name, continuation, excerpt, series, kind = reviewed[game['id']]
    introduction = passages[0]
    text = introduction['text']
    if (game['name'] != name or introduction['section'] != 'Introduction'
            or not text.startswith(name + continuation) or text.count(excerpt) != 1):
        return [], []
    offset = text.index(excerpt)
    return [series], [proof(introduction, offset, offset + len(excerpt), kind)]


def source_record(game, cache_directories):
    qid = GAMEPLAY.wikidata_id(game)
    errors = []
    for directory in cache_directories:
        path = Path(directory) / f"{qid}.json"
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text())
            if data.get("wikidataId") != qid or not str(data.get("sourceUrl", "")).startswith("https://en.wikipedia.org/wiki/"):
                raise ValueError("source-identity-mismatch")
            raw = data.get("revisionWikitext")
            if not raw or digest(raw) != data.get("revisionWikitextSha256") or not data.get("lastRevisionId"):
                raise ValueError("missing-or-invalid-frozen-raw-revision")
            # These are Wikipedia's explicit template-name aliases, not a
            # generic infobox or fuzzy product match. Field text stays exact.
            infobox_raw = re.sub(r"\{\{\s*Infobox[ _]+(?:VG|videogame)\b", "{{Infobox video game", PLATFORMS.remove_refs(raw), flags=re.I)
            boxes = PLATFORMS.infoboxes(infobox_raw)
            box, selection = select_product_infobox(data, boxes, game)
            if box is None:
                raise ValueError(selection)
            return {**data, "qualityProductSelection": selection}, box, errors
        except (ValueError, KeyError, OSError) as error:
            errors.append(f"{qid}:{error}")
    return None, None, errors


def title_text(raw):
    """Render only harmless title typography; never remove edition words."""
    global CORPUS
    if CORPUS is None:
        CORPUS = load_module("console_quality_corpus", "prepare-description-corpus.py")
    if CORPUS.mwparserfromhell is None:
        raise RuntimeError("Use project .venv: mwparserfromhell is required")
    code = CORPUS.mwparserfromhell.parse(raw)
    for template in reversed(list(code.filter_templates(recursive=True))):
        name = str(template.name).strip().casefold().replace("_", " ")
        positional = [str(param.value) for param in template.params if str(param.name).strip().isdigit()]
        if name in {"nowrap", "no wrap", "nobr", "nobold", "noitalic", "small"} and len(positional) == 1:
            code.replace(template, positional[0])
        elif name in {"break", "br"} and not positional:
            code.replace(template, "\n")
        elif name in {"efn", "refn"}:
            code.replace(template, "")
        else:
            return ""
    return PLATFORMS.plain_wikitext(str(code))


def release_year(box):
    field = PLATFORMS.remove_refs(box.get("released") or box.get("release") or "")
    years = [int(value) for value in re.findall(r"(?<!\d)(?:19\d{2}|20\d{2})(?!\d)", field)]
    return min(years) if years else None


def select_product_infobox(data, boxes, game):
    if not boxes:
        return None, "missing-product-infobox"
    expected = PLATFORMS.title_identity_key(game["name"])
    if not expected:
        return None, "empty-product-title"
    matches = [box for box in boxes if PLATFORMS.title_identity_key(title_text(box.get("title") or box.get("name") or "")) == expected]
    if len(boxes) == 1 and (matches or not (boxes[0].get("title") or boxes[0].get("name"))):
        return boxes[0], "exact-product-title" if matches else "exact-page-qid-single-untitled-infobox"
    from console_moonwalker_home import GAME_ID as moonwalker_id, SELECTION as moonwalker_selection, selected_box as moonwalker_box
    if game.get('id') == moonwalker_id and (home := moonwalker_box(game, data, boxes, digest)):
        return home, moonwalker_selection
    dated = [box for box in matches if release_year(box) == game.get("year")]
    if len(dated) == 1:
        return dated[0], "exact-product-title-and-release-year"
    # An exact page/QID title can name the original and its remake. The unique
    # infobox with the canonical release year is a scoped identity, not a fuzzy
    # title-prefix match (e.g. an original's longer regional subtitle).
    page_title = re.sub(r"\s*\((?:19\d{2}|20\d{2}) video game\)\s*$", "", data.get("title", ""))
    if PLATFORMS.title_identity_key(page_title) == expected:
        dated = [box for box in boxes if release_year(box) == game.get("year")
                 and not re.search(r"<br\s*/?>", box.get("title") or box.get("name") or "", re.I)]
        if len(dated) == 1:
            return dated[0], "exact-page-qid-title-and-unique-release-year"
    if len(boxes) == 1:
        intro = source_passages(data)[0]["text"]
        raw_title = PLATFORMS.remove_refs(boxes[0].get("title") or boxes[0].get("name") or "")
        # A title broken across lines can be a subtitle or distinct regional
        # names. Accept only an exact canonical page component with every
        # alternative literally established as an alias in the own opening.
        regional_page = re.sub(r"\s*\((?:(?:19|20)\d{2} )?(?:(?:Nintendo|Sega|Atari|PlayStation|Xbox)[^)]* )?video game\)\s*$", "", data.get("title", ""))
        if re.search(r"<br\s*/?>", raw_title, re.I) and PLATFORMS.title_identity_key(regional_page) == expected:
            region = r"(?:NA|PAL|JP|US|USA|UK|EU|JPN|North America|Europe|Japan|United States|Australia)"
            aliases = [re.sub(r"\s*\(" + region + r"\)\s*$", "", title_text(part), flags=re.I).strip()
                       for part in re.split(r"<br\s*/?>", raw_title, flags=re.I) if part.strip()]
            opening = intro[:1500]
            if (len(aliases) > 1 and all(aliases) and expected in {PLATFORMS.title_identity_key(alias) for alias in aliases}
                    and re.search(r"\b(?:known|released|titled|named|called|marketed)\b[^.!?\n]{0,100}\b(?:as|in)\b", opening, re.I)
                    and not re.search(r"\b(?:remakes?|remaster(?:ed|s)?|enhanced|expansions?|add[- ]?ons?|DLC)\b", opening, re.I)
                    and all(re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", opening, re.I) for alias in aliases)
                    and release_year(boxes[0]) == game.get("year")):
                return boxes[0], "exact-page-title-component-with-explicit-opening-regional-aliases"
        first = re.split(r"(?<=[.!?])\s+", intro, maxsplit=1)[0]
        actual = title_text(boxes[0].get("title") or boxes[0].get("name") or "")
        if (re.search(r"\b(?:known\b.{0,55}\bas|released\b.{0,35}\bas|originally titled)\b", first, re.I)
                and re.search(r"(?<!\w)" + re.escape(game["name"]) + r"(?!\w)", first, re.I)
                and actual and re.search(r"(?<!\w)" + re.escape(actual) + r"(?!\w)", first, re.I)
                and release_year(boxes[0]) == game.get("year")):
            return boxes[0], "explicit-opening-sentence-alias-and-release-year"
    selected, presentation = explicit_title_presentation(data, boxes, game)
    if selected is not None:
        return selected, presentation
    return None, "ambiguous-product-infobox" if len(boxes) > 1 else "exact-product-title-mismatch"


def identity_opening_text(data):
    """Expose an explicit romanized title only for identity, not play facts.

    Nihongo3's third positional value is its displayed romanization. This
    narrowly rendered identity view must not alter frozen gameplay passages.
    """
    raw = re.split(r"(?m)^={2,6}", data.get("revisionWikitext", ""), maxsplit=1)[0]
    code = CORPUS.mwparserfromhell.parse(raw)
    for template in reversed(list(code.filter_templates(recursive=True))):
        if str(template.name).strip().casefold().replace("_", " ") == "nihongo3" and template.has("3"):
            code.replace(template, str(template.get("3").value))
    return display_prose(str(code))


def explicit_title_presentation(data, boxes, game):
    """Resolve literal one-product labels; never choose by fuzzy title overlap."""
    expected = PLATFORMS.title_identity_key(game["name"])
    page = re.sub(r"\s*\((?:(?:19|20)\d{2} )?(?:(?:Nintendo|Sega|Atari|PlayStation|Xbox)[^)]* )?video game\)\s*$", "", data.get("title", ""))
    intro = identity_opening_text(data)
    opening = intro.split("\n\n", 1)[0]
    if (len(boxes) > 1 and PLATFORMS.title_identity_key(page) == expected
            and not (boxes[0].get("title") or boxes[0].get("name"))
            and sum(not (box.get("title") or box.get("name")) for box in boxes) == 1
            and release_year(boxes[0]) == game.get("year")
            and re.match(r"\s*" + re.escape(game["name"]) + r"(?=\W|$)", opening, re.I)
            and re.search(r"\bseparate\b[^.!?\n]{0,45}\btitle\b", opening, re.I)
            and all(title_text(box.get("title") or box.get("name") or "") for box in boxes[1:])):
        return boxes[0], "literal-title-presentation:main-untitled-with-separate-named-sibling"
    import console_sitio_release as sitio
    if len(boxes) == 1 and sitio.exact_game(game, data, boxes[0], digest):
        return boxes[0], sitio.TITLE_METHOD
    import console_black_manta_release as black_manta
    if len(boxes) == 1 and black_manta.exact_game(game, data, boxes[0], digest):
        return boxes[0], black_manta.TITLE_METHOD
    import console_boxing_legends_sources as boxing_legends
    if len(boxes) == 1 and boxing_legends.exact_game(game, data, boxes[0], digest):
        return boxes[0], boxing_legends.TITLE_METHOD
    import console_somari_release as somari
    if len(boxes) == 1 and somari.exact_game(game, data, boxes[0], digest):
        return boxes[0], somari.TITLE_METHOD
    if len(boxes) != 1 or release_year(boxes[0]) != game.get("year"):
        return None, None
    box = boxes[0]
    raw_title = PLATFORMS.remove_refs(box.get("title") or box.get("name") or "")
    raw_title = re.sub(r"\{\{\s*(?:break|br)\s*\}\}", "<br>", raw_title, flags=re.I)
    parts = [title_text(part).strip() for part in re.split(r"<br\s*/?>", raw_title, flags=re.I) if part.strip()]
    keys = [PLATFORMS.title_identity_key(part) for part in parts]
    text_key = PLATFORMS.title_identity_key(opening)
    relationship = re.search(r"\b(?:known|released|titled|named|called|marketed)\b[^.!?\n]{0,100}\b(?:as|in)\b", opening, re.I)
    actual_boxes = PLATFORMS.infoboxes(data.get("revisionWikitext", ""))
    frozen_single_box = len(actual_boxes) == 1 and actual_boxes[0] == box
    slash_parts = [title_text(part).strip() for part in raw_title.split(" / ")]
    if frozen_single_box and len(slash_parts) == 2 and ":" in slash_parts[0] and ":" not in slash_parts[1]:
        expanded = slash_parts[0].split(":", 1)[0] + ": " + slash_parts[1]
        if (PLATFORMS.title_identity_key(slash_parts[0]) == expected
                and PLATFORMS.title_identity_key(expanded) == PLATFORMS.title_identity_key(page)
                and re.match(r"\s*" + re.escape(expanded) + r"\s*\(known as\s+" + re.escape(game["name"])
                             + r"\s+for\s+[^)]{1,80}\)\s+is\s+", opening, re.I)
                and not re.search(r"\b(?:remake|remaster|enhanced|expansion|DLC)\b", opening, re.I)):
            return box, "literal-title-presentation:own-opening-shared-prefix-regional-labels"
    if (len(parts) > 1 and all(keys) and expected in keys
            and PLATFORMS.title_identity_key(page) in keys
            and all(key in text_key for key in keys) and not PRODUCT_SCOPE.search(opening)):
        gloss = (len(parts) == 2 and re.match(r"\s*" + re.escape(parts[0]) + r"\s*\(" + re.escape(parts[1]) + r"\)\s+(?:is|was)\b", opening, re.I))
        if relationship or gloss:
            return box, "literal-title-presentation:own-opening-regional-labels"
    actual = title_text(raw_title)
    # A later sentence in the same own paragraph can establish a regional
    # alias. A remake/edition paragraph cannot supply this exception.
    if (actual and expected in text_key and PLATFORMS.title_identity_key(actual) in text_key
            and relationship and not PRODUCT_SCOPE.search(opening)
            and re.match(r"\s*" + re.escape(actual) + r"(?=\W|$)", opening, re.I)):
        return box, "literal-title-presentation:own-opening-paragraph-alias"
    # Some localizations replace graphics while explicitly retaining the game
    # mechanics. This is a declared regional relationship, not a remake guess.
    if (actual and re.match(r"\s*" + re.escape(actual) + r"(?=\W|$)", intro, re.I)
            and re.search(r"\boriginally released\b[^.!?\n]{0,140}\bunder the title\s+" + re.escape(game["name"]) + r"(?=\W|$)", intro[:2000], re.I)
            and re.search(r"\blocalized it as\s+" + re.escape(actual) + r"(?=\W|$)", intro[:2000], re.I)
            and re.search(r"\bgame mechanics were unaltered\b", intro[:2000], re.I)):
        return box, "literal-title-presentation:explicit-regional-localization-same-mechanics"
    return None, None


def selected_modes(data, game, box):
    field = box.get("modes") or box.get("mode") or ""
    # A cited author/publication named Sega or Saturn Fan is not a hardware
    # qualifier. Remove citation templates only; explanatory efn/refn notes
    # remain visible because they can restrict a mode to a port or expansion.
    global CORPUS
    if CORPUS is None:
        CORPUS = load_module("console_quality_corpus", "prepare-description-corpus.py")
    if CORPUS.mwparserfromhell is None:
        raise RuntimeError("Use project .venv: mwparserfromhell is required before quality reports can be written")
    # Preserve the contents of explanatory <ref> notes as local qualifiers.
    # Citation templates inside them can be removed, but "Wii only" cannot.
    annotated = re.sub(r"<ref\b[^>]*/\s*>", "", field, flags=re.I)
    annotated = re.sub(r"<ref\b[^>]*>(.*?)</ref\s*>", r" (\1) ", annotated, flags=re.I | re.S)
    code = CORPUS.mwparserfromhell.parse(annotated)
    for template in list(code.filter_templates(recursive=True)):
        name = str(template.name).strip().casefold().replace("_", " ")
        if name.startswith("cite ") or name in {"citation", "sfn", "sfnp", "harvnb", "harvtxt", "r", "rp", "cn", "citation needed", "fact"}:
            try:
                code.replace(template, "")
            except ValueError:
                pass
    rendered = re.sub(r"<br\s*/?>", ", ", str(code), flags=re.I)
    text = PLATFORMS.plain_wikitext(rendered)
    qualifier_text = re.sub(r"\b(?:Nintendo Wi-Fi Connection|Xbox Live|PlayStation Network|Nintendo Network)\b", "", text, flags=re.I)
    qualified = (GAMEPLAY.MODE_PLATFORM_QUALIFIER.search(qualifier_text) or PRODUCT_SCOPE.search(text)
            or re.search(r"\b(?:only|not|no|without|unsupported|unreleased|planned|cancelled|canceled|discontinued|formerly|removed|closed|shut down)\b", text, re.I))
    if not field:
        return None
    local_scope = None
    if qualified:
        # An unqualified first list item is a complete positive assertion.
        # A later Multiplayer/Co-op item owns its following qualifier. Never
        # emit that later item, or accept a qualifier attached to Singleplayer.
        first = re.match(r"^\s*(single[- ]player)\s*[,;]\s*(?:multi[- ]?player|co[- ]?op(?:erative)?)\b", text, re.I)
        if not first or len(re.findall(r"\bsingle[- ]player\b", text, re.I)) != 1:
            return None
        local_scope = {"status": "unqualified-first-mode-list-item", "selectedFieldSha256": digest(field),
                       "definition": "The initial Singleplayer list item is unqualified; all following qualified mode items are withheld."}
        labels = [{"tag": "Singleplayer", "start": first.start(1), "end": first.end(1)}]
        return {"text": text, "section": "Infobox video game.modes", "sourceUrl": data["sourceUrl"],
                "sourceRevision": data["lastRevisionId"], "sourceSha256": data["revisionWikitextSha256"],
                "fieldSha256": digest(field), "explicitModeLabels": labels, "labelScopeReview": local_scope, **LICENSE}
    labels = []
    for tag, pattern in (("Singleplayer", r"\bsingle[- ]player\b"), ("Multiplayer", r"\bmulti[- ]?player\b"), ("Co-op", r"\bco[- ]?op(?:erative)?\b")):
        match = re.search(pattern, text, re.I)
        if match:
            labels.append({"tag": tag, "start": match.start(), "end": match.end()})
    if not any(label["tag"] == "Multiplayer" for label in labels):
        count = re.search(r"\b(?:[2-9]|two|three|four|five|six|seven|eight|nine)\s+players\b", text, re.I)
        if count:
            labels.append({"tag": "Multiplayer", "start": count.start(), "end": count.end()})
    return ({"text": text, "section": "Infobox video game.modes", "sourceUrl": data["sourceUrl"],
             "sourceRevision": data["lastRevisionId"], "sourceSha256": data["revisionWikitextSha256"],
             "fieldSha256": digest(field), "explicitModeLabels": labels, **LICENSE} if labels else None)


def explicit_narrative_modes(game, passages):
    """A mode may also be an explicit own-game opening classification."""
    found = {}
    for passage in passages:
        title_match = re.search(re.escape(game["name"]), passage["text"], re.I) if game.get("name") else None
        title_end = title_match.end() if title_match and title_match.start() < 80 else 0
        intro_end = next((match.start() + 1 for match in re.finditer(r"[.!?](?:\s|$)", passage["text"]) if match.start() >= title_end), len(passage["text"]))
        # An explicit design/capacity clause is useful even when the remainder
        # gives examples ("things like ..."). Validate that clause separately;
        # never interpret singular protagonists or "up to N" as solo support.
        for statement in re.finditer(r"(?:^|(?<=[.!?\n]))\s*(?P<clause>(?:(?:the|this)\s+game\s+(?:is|was)\s+)?(?:designed|played)\s+as\s+an?\s+(?P<label>single[- ]player|multi[- ]?player|co[- ]op(?:erative)?)\s+game\b[^,;.!?\n]*)|(?:^|(?<=[.!?\n]))\s*(?P<capacity>(?:the|this)\s+game\s+(?:supports|allows)\s+(?:up\s+to\s+)?(?:[2-9]|two|three|four|five|six|seven|eight|nine)\s+players\b[^,;.!?\n]*)", passage["text"], re.I):
            if passage["section"] == "Introduction" and statement.start() >= intro_end:
                continue
            clause = statement["clause"] or statement["capacity"]
            before = passage["text"].rfind("\n\n", 0, statement.start())
            after = passage["text"].find("\n\n", statement.end())
            paragraph = passage["text"][before + 2 if before >= 0 else 0:after if after >= 0 else len(passage["text"])]
            if (PRODUCT_SCOPE.search(paragraph) or GAMEPLAY.SECTION_FORBIDDEN.search(passage["section"])
                    or GAMEPLAY.REJECT.search(clause) or GAMEPLAY.OTHER_SCOPE.search(clause)
                    or GAMEPLAY.MODE_PLATFORM_QUALIFIER.search(clause)
                    or re.search(r"\b(?:computer[- ]controlled|AI|bots?)\b", clause, re.I)):
                continue
            tag = ("Multiplayer" if statement["capacity"] or statement["label"].casefold().startswith("multi")
                   else "Singleplayer" if statement["label"].casefold().startswith("single") else "Co-op")
            start = statement.start("capacity" if statement["capacity"] else "label")
            end = statement.end("capacity" if statement["capacity"] else "label")
            found.setdefault(tag, {"tag": tag, **proof(passage, start, end, "explicit-own-game-mode-design-or-capacity")})
        sentences = list(eligible_sentences(game, passage))
        for sentence in sentences:
            if passage["section"] == "Introduction":
                if sentence.start() >= intro_end:
                    continue
            elif not re.search(r"\b(?:the|this)\s+game\s+(?:is|has|supports|offers|features|includes)\b", sentence[0], re.I):
                continue
            if re.search(r"\b(?:only|except|exclusive(?:ly)?)\b", sentence[0], re.I):
                continue
            for tag, pattern in (("Singleplayer", r"\bsingle[- ]player\b"), ("Multiplayer", r"\bmultiplayer\b"), ("Co-op", r"\bco[- ]op(?:erative)?\b")):
                match = re.search(pattern, sentence[0], re.I)
                if match and tag not in found:
                    found[tag] = {"tag": tag, **proof(passage, sentence.start() + match.start(), sentence.start() + match.end(), "explicit-own-game-mode-classification")}
    return list(found.values())


def reviewed_cooperative_mode_augmentation(data, box, passages, maintained, current_modes):
    """An applied review can add explicit own-play co-op beside base modes.

    This is deliberately narrower than automatic mode extraction: it requires
    the full applied ledger and a positive exact narrative assertion. Qualified
    or negative infobox labels remain unresolved rather than being overturned.
    """
    selected = selected_modes(data, {}, box)
    if (not current_modes or any(GAMEPLAY.key(item.get("tag", "")) == "co op" for item in current_modes)
            or not selected or selected.get("labelScopeReview") or not maintained
            or not isinstance(maintained.get("value"), list)
            or not any(GAMEPLAY.key(label) in {"co op", "cooperative"} for label in maintained["value"])):
        return []
    raw_modes = box.get("modes") or box.get("mode") or ""
    for item in maintained["evidence"]:
        declared = item.get("modes", item.get("tags", [item.get("tag", "")]))
        excerpt = item.get("excerpt", "")
        if (item.get("modeScope") != "same-product-narrative" or not excerpt
                or not any(GAMEPLAY.key(label) in {"co op", "cooperative"} for label in declared)
                or item.get("sourceUrl") != data["sourceUrl"]
                or item.get("sourceRevision") != data["lastRevisionId"]
                or item.get("sourceSha256") != data["revisionWikitextSha256"]):
            continue
        for passage in passages:
            if (passage["section"] == "Introduction" or GAMEPLAY.SECTION_FORBIDDEN.search(passage["section"])
                    or PRODUCT_SCOPE.search(passage["section"])
                    or passage["section"] != (item.get("sourceField") or item.get("section"))
                    or digest(passage["text"]) != (item.get("sourceTextSha256") or item.get("sectionSha256"))
                    or any(item.get(field) is not None and item[field] != digest(passage["text"])
                           for field in ("sourceTextSha256", "sectionSha256"))
                    or item.get("metadataOnly") or item.get("objectiveOnly")
                    or excerpt not in passage["text"]):
                continue
            if "matchStart" in item or "matchEnd" in item:
                start, end = item.get("matchStart"), item.get("matchEnd")
                if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(passage["text"])
                        or passage["text"][start:end] != excerpt):
                    continue
            for sentence in re.finditer(r"[^.!?\n]+(?:[.!?]+|$)", passage["text"]):
                if excerpt not in sentence[0]:
                    continue
                before = passage["text"].rfind("\n\n", 0, sentence.start())
                after = passage["text"].find("\n\n", sentence.end())
                paragraph = passage["text"][before + 2 if before >= 0 else 0:after if after >= 0 else len(passage["text"])]
                # Xbox Live names connectivity, not a separate hardware edition.
                context = re.sub(r"\b(?:Xbox Live|System Link|a single console)\b", "connection", sentence[0], flags=re.I)
                if (PRODUCT_SCOPE.search(paragraph) or GAMEPLAY.REJECT.search(sentence[0])
                        or GAMEPLAY.OTHER_SCOPE.search(sentence[0]) or GAMEPLAY.MODE_PLATFORM_QUALIFIER.search(context)
                        or re.search(r"\b(?:cannot|can't|could|would|may|only|exclusive(?:ly)?|unsupported|unavailable|unreleased|planned|cancelled|canceled|removed|discontinued|formerly)\b", sentence[0], re.I)
                        or not re.search(r"\b(?:co[- ]?op(?:erative(?:ly)?)?|cooperatively)\b", excerpt, re.I)
                        or not re.search(r"\b(?:can|supports?|allows?|features?|includes?|offers?|is available)\b", sentence[0], re.I)):
                    continue
                return [{**copy.deepcopy(item), "tag": "Co-op", "manualModeAugmentation": {
                    "status": "exact-own-narrative-positive-mode", "selectedFieldSha256": digest(raw_modes),
                    "preservedModeLabels": [existing["tag"] for existing in current_modes]}}]
    return []


def official_ds_wireless_mode(game, modes, supplemental):
    """Read published two-player battles from an exact Nintendo DS card."""
    if game.get('platforms') != ['Nintendo DS'] or [item['tag'] for item in modes] != ['Singleplayer']:
        return None
    for source in supplemental:
        url = urlsplit(source['url'])
        if (source['kind'] != 'supplemental-official-product' or source['objectiveOnly']
                or source.get('platformScope') != ['Nintendo DS'] or url.hostname != 'www.nintendo.co.jp'
                or not re.fullmatch(r'/ds/software/[a-z0-9]+/index\.html', url.path)):
            continue
        text = source['text']
        if not re.search(r'(?m)^プレイ人数：[１1]人\n（DSワイヤレスプレイ時※：[２2]人）$', text):
            continue
        battle = re.search(r'(?m)^プレイヤー同士の通信プレイでは、[^\n]+?対戦も可能です。$', text)
        if battle is None:
            continue
        fields = ('sourceSha256', 'sectionSha256', 'supplementalSourceId', 'sourceAcquisitionId',
                  'manifestEntrySha256', 'platformScope', 'reviewedScopeBasis', 'sourceArtifactKind', 'sourceLicense')
        return {**{field: source[field] for field in fields}, 'tag': 'Multiplayer',
                'sourceUrl': source['url'], 'section': source['field'], 'sourceField': source['field'],
                'sourceKind': source['kind'], 'sourceTextSha256': source['sectionSha256'],
                'excerpt': battle[0], 'matchStart': battle.start(), 'matchEnd': battle.end(),
                'basis': 'nintendo-ds-own-card-two-player-wireless-battles'}
    return None


def official_psp_wireless_mode(game, modes, supplemental):
    """Read the publisher's explicitly PSP-only multiplayer in a cross-platform release."""
    if game.get('name') != 'Ghost Rider' or 'PSP' not in game.get('platforms', []) or [item['tag'] for item in modes] != ['Singleplayer']:
        return None
    for source in supplemental:
        url = urlsplit(source['url'])
        if (source['kind'] != 'supplemental-official-product' or source['objectiveOnly']
                or source.get('platformScope') != ['PlayStation 2', 'PSP'] or url.hostname != 'ir.take2games.com'
                or url.path != '/static-files/1b18ebb4-3612-4cf5-9e01-15ab0c0aeeb9'):
            continue
        match = re.search(r'(?m)^-- PSP offers new gameplay including game sharing, and Wi-Fi\nmultiplayer racing for up to four players\.$',
                          source['text'])
        if match is None:
            continue
        fields = ('sourceSha256', 'sectionSha256', 'supplementalSourceId', 'sourceAcquisitionId',
                  'manifestEntrySha256', 'platformScope', 'reviewedScopeBasis', 'sourceArtifactKind', 'sourceLicense')
        return {**{field: source[field] for field in fields}, 'tag': 'Multiplayer',
                'sourceUrl': source['url'], 'section': source['field'], 'sourceField': source['field'],
                'sourceKind': source['kind'], 'sourceTextSha256': source['sectionSha256'],
                'excerpt': match[0], 'matchStart': match.start(), 'matchEnd': match.end(),
                'modePlatformScope': ['PSP'], 'basis': 'publisher-psp-wifi-racing'}
    return None


def reviewed_release_proofs(game, metadata_reviews=None, *, data=None, box=None):
    """Only explicit, per-hardware manual reviews can support infobox omissions.

    The automatic release-platform overlay deliberately preserved legacy claims;
    its output platform list therefore cannot independently validate those claims.
    """
    coverage = sys.modules.get("console_coverage") or load_module("console_quality_hardware_coverage", "console_coverage.py")
    reviews = game.get("metadataEnrichment", {}).get("platformReviews", [])
    if isinstance(reviews, dict):
        reviews = [reviews]
    from console_stardust_scope import KIND as STARDUST_RELEASE, valid as valid_stardust_release
    from console_balloon_kid_scope import METHOD as BALLOON_KID_METHOD, proved_release as valid_balloon_kid_release
    import console_double_dragon_ii_release as double_dragon
    import console_kirby_adventure_release as kirby_adventure
    import console_zelda_original_release as zelda_original
    import console_crackout_manual as crackout
    import console_world_cup_scope as world_cup
    import console_roadsters_dual_mode as roadsters
    import console_wrestlemania_dual_mode as wrestlemania
    import console_azure_dreams_sources as azure_dreams
    exact_hardware_reviewers = {kirby_adventure.KIND: kirby_adventure, zelda_original.KIND: zelda_original,
                                crackout.KIND: crackout, world_cup.HARDWARE_PROOF: world_cup,
                                roadsters.KIND: roadsters, wrestlemania.KIND: wrestlemania, azure_dreams.KIND: azure_dreams}
    result = {}
    for review in reviews:
        review_file = Path(str(review.get("reviewFile") or "")).name
        if review_file != "platform-reviews.json" and review.get("reviewKind") != "manual":
            continue
        for item in review.get("sources", []):
            url, basis = item.get("url"), item.get("basis")
            if not isinstance(url, str) or not re.match(r"https?://", url) or not isinstance(basis, str) or not basis.strip():
                continue
            # A review of a planned release or backwards compatibility does not
            # establish a released native/reissued product on that hardware.
            if re.search(r"\b(?:planned|upcoming|unreleased|cancelled|canceled|TBA|TBD)\b", basis, re.I):
                continue
            for hardware in coverage.classify_platforms(item.get("platforms", []))["consolePlatforms"]:
                result.setdefault(hardware, []).append({"sourceUrl": url, "basis": basis,
                    "reviewFile": review.get("reviewFile"), "checkedAt": review.get("checkedAt"),
                    **({"sourceRevision": item["revision"]} if item.get("revision") is not None else {}),
                    **({"sourceSha256": item["sha256"]} if item.get("sha256") else {})})
    compact = game.get("consoleMetadataReview") or {}
    if metadata_reviews is None and compact.get("reviewFile") in METADATA_REVIEW_FILES:
        path = ROOT / compact["reviewFile"]
        metadata_reviews = json.loads(path.read_text()) if path.exists() else None
    if (isinstance(metadata_reviews, dict) and metadata_reviews.get("version") == 1
            and compact.get("reviewFile") in METADATA_REVIEW_FILES
            and compact.get("entryId") == game["id"] and compact.get("sourceDescriptionSha256") == digest(game.get("description") or "")):
        entries = [entry for entry in metadata_reviews.get("entries", []) if entry.get("id") == game["id"]]
        if len(entries) == 1:
            entry = entries[0]
            identity = compact.get("originalIdentity") or {}
            if (entry.get("name") == identity.get("name") and entry.get("year") == identity.get("year")
                    and entry.get("sourceDescriptionSha256") == compact["sourceDescriptionSha256"]
                    and entry.get("expectedFields", {}).get("platforms") == compact.get("originalFields", {}).get("platforms")
                    and entry.get("fields", {}).get("platforms") == game.get("platforms")):
                for item in entry.get("evidence", []):
                    if item.get("field") != "platforms" or not re.match(r"https?://", item.get("sourceUrl", "")) or not item.get("basis"):
                        continue
                    if item.get('kind') == STARDUST_RELEASE:
                        if data is None:
                            data, box, _ = source_record(game, DEFAULT_CACHES)
                        if not data or not valid_stardust_release(game, data, box, item, root=ROOT,
                                extract=extract_supplemental_html, digest=digest):
                            continue
                    if item.get('kind') == double_dragon.HARDWARE_PROOF:
                        if data is None:
                            data, box, _ = source_record(game, DEFAULT_CACHES)
                        if not data or not double_dragon.retained_hardware_valid(game, data, box, item, ROOT, digest):
                            continue
                    if exact_case := exact_hardware_reviewers.get(item.get('kind')):
                        if data is None:
                            data, box, _ = source_record(game, DEFAULT_CACHES)
                        if not data or not exact_case.retained_hardware_valid(game, data, box, item, ROOT, digest):
                            continue
                    if item.get('sourceMethod') == BALLOON_KID_METHOD:
                        if data is None:
                            data, box, _ = source_record(game, DEFAULT_CACHES)
                        if not data or not valid_balloon_kid_release(game, data, box, item, root=ROOT,
                                extract_html=extract_supplemental_html, extract_pdf=extract_supplemental_pdf, digest=digest):
                            continue
                    if item.get('kind') == 'archived-primary-release-proof':
                        from console_primary_release_artifact import valid_artifact
                        if not valid_artifact(game, item, root=ROOT, cutoff=PLATFORMS.CUTOFF,
                                extract=extract_supplemental_html, key=supplemental_title_key):
                            continue
                    if item.get('kind') == 'primary-released-hardware-proof' and 'primaryArtifact' in item:
                        from console_primary_wii_hardware import valid_artifact
                        if data is None:
                            data, box, _ = source_record(game, DEFAULT_CACHES)
                        if not data or not valid_artifact(game, item, root=ROOT, cutoff=PLATFORMS.CUTOFF,
                                data=data, box=box, extract=extract_supplemental_html, key=supplemental_title_key,
                                alias_valid=approved_wikipedia_title_alias):
                            continue
                    for hardware in coverage.classify_platforms(item.get("platforms", []))["consolePlatforms"]:
                        result.setdefault(hardware, []).append({**copy.deepcopy(item),
                            "reviewFile": compact["reviewFile"], "entryId": entry["id"], "checkedAt": entry.get("checkedAt") or metadata_reviews.get("checkedAt"),
                            "reviewEntrySha256": digest(json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")))})
    return result


def applied_field_review(game, field, metadata_reviews=None):
    """Resolve a maintained field only through its applied full-ledger proof."""
    compact = game.get("consoleMetadataReview") or {}
    if metadata_reviews is None and compact.get("reviewFile") in METADATA_REVIEW_FILES:
        path = ROOT / compact["reviewFile"]
        metadata_reviews = json.loads(path.read_text()) if path.exists() else None
    if (not isinstance(metadata_reviews, dict) or metadata_reviews.get("version") != 1
            or compact.get("reviewFile") not in METADATA_REVIEW_FILES or compact.get("entryId") != game["id"]
            or compact.get("sourceDescriptionSha256") != digest(game.get("description") or "")):
        return None
    entries = [entry for entry in metadata_reviews.get("entries", []) if entry.get("id") == game["id"]]
    if len(entries) != 1:
        return None
    entry = entries[0]; identity = compact.get("originalIdentity") or {}
    if (entry.get("name") != identity.get("name") or entry.get("year") != identity.get("year")
            or entry.get("sourceDescriptionSha256") != compact["sourceDescriptionSha256"]
            or field not in entry.get("fields", {}) or field not in compact.get("originalFields", {})
            or entry.get("expectedFields", {}).get(field) != compact["originalFields"][field]
            or entry["fields"][field] != game.get(field)):
        return None
    proofs = [item for item in entry.get("evidence", []) if item.get("field") == field
              and re.match(r"https?://", item.get("sourceUrl", "")) and (item.get("basis") or item.get("excerpt"))]
    if not proofs:
        return None
    signature = digest(json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    return {"value": copy.deepcopy(entry["fields"][field]), "evidence": [
        {**copy.deepcopy(item), "section": item.get("section") or "Manual field review." + field,
         "reviewFile": compact["reviewFile"], "reviewEntryId": game["id"], "reviewEntrySha256": signature,
         "sourceDescriptionSha256": compact["sourceDescriptionSha256"], "manualReview": True}
        for item in proofs]}


def reviewed_release_chronology(game, data, box, metadata_reviews=None):
    from console_release_chronology import replay
    return replay(game, data, box, applied_field_review(game, 'year', metadata_reviews),
        root=ROOT, cutoff=PLATFORMS.CUTOFF, extract=extract_supplemental_html, platforms=PLATFORMS,
        extract_pdf=extract_supplemental_pdf)


def hardware_field(raw):
    """Render only known presentation syntax before strict hardware parsing."""
    for alias, canonical in {"Nintendo Wii": "Wii", "Family Computer Disk System": "Famicom Disk System",
                             "Sega Mega Drive/Genesis": "Sega Genesis", "Sega Mega-CD": "Sega CD",
                             "PC Engine/TurboGrafx-16": "TurboGrafx-16"}.items():
        PLATFORMS.CANONICAL[PLATFORMS._key(alias)] = canonical
    for alias, canonical in {"PlayStation Network": "PlayStation Store", "PSN": "PlayStation Store",
                             "Nintendo eShop": "Nintendo eShop", "Xbox Live": "Xbox Network", "XBLA": "Xbox Live Arcade",
                             "Wii Virtual Console": "Virtual Console"}.items():
        PLATFORMS.AUXILIARY_PLATFORMS[PLATFORMS._key(alias)] = canonical
    # A collapsed list's title and rows are displayed values. Keep both while
    # removing only the verified outer wrapper and its literal title key.
    # Unknown named parameters remain visible to the strict token parser.
    stripped = raw.strip()
    if stripped.startswith("{{") and stripped.endswith("}}"):
        arguments = PLATFORMS.split_top_level(stripped[2:-2])
        if arguments[0].strip().casefold().replace("_", " ") == "collapsible list":
            raw = "\n".join(re.sub(r"^\s*title\s*=", "", argument, flags=re.I)
                            for argument in arguments[1:])
    # Literal release-year annotations do not add hardware. Preserve any other
    # small-text contents so edition, device and peripheral labels stay visible.
    raw = re.sub(r"<small\b[^>]*>\s*\((?:19\d{2}|20\d{2})(?:\s*[,;]\s*(?:19\d{2}|20\d{2}))*\)\s*</small>", "", raw, flags=re.I)
    # Literal territorial labels describe where this listed hardware release
    # occurred. They neither add devices nor imply another edition's ports.
    region = r"(?:JP|JPN|NA|EU|EUR|PAL|WW|US|USA|UK|AU|AUS|CN|CHN|KR|KOR|Japan|Worldwide|North America|Europe|Australia|China|South Korea)"
    raw = re.sub(r"\{\{\s*small\s*\|\s*\(" + region + r"\)\s*\}\}", "", raw, flags=re.I)
    raw = re.sub(r"\(\s*" + region + r"\s*\)", "", raw, flags=re.I)
    raw = re.sub(r"</?(?:small|sup|sub|span)\b[^>]*>", "", html.unescape(raw), flags=re.I)
    raw = re.sub(r"\{\{\s*(?:cslist|ublist|flat list|ubli|plain list)\b", "{{ubl", raw, flags=re.I)
    platforms, auxiliary, error = PLATFORMS.platform_field(raw)
    if error and re.fullmatch(r"unknown-platform-token:[\s()/;,]+", error):
        links = []
        def protect_link(match):
            links.append(match[0])
            return "\x00" + str(len(links) - 1) + "\x00"
        punctuation = re.sub(r"\[\[[^\]]+\]\]", protect_link, raw)
        punctuation = re.sub(r"[()/]", ",", punctuation)
        punctuation = re.sub(r"\x00(\d+)\x00", lambda match: links[int(match[1])], punctuation)
        platforms, auxiliary, error = PLATFORMS.platform_field(punctuation)
    return platforms, auxiliary, error


def additional_platform_company_credit(game, data, field, raw_field, values, maintained, supplemental, supplemental_sources=None):
    """Add a literal approved platform credit without replacing Wiki companies.

    Full-source product specification text can establish company metadata even
    when an approved editorial slice deliberately omits those specifications.
    These proofs are metadata-only and cannot establish play facts or modes.
    """
    if field not in {"developer", "publisher"} or not values or not maintained:
        return None
    document = cached_json(DEFAULT_SUPPLEMENTAL) if supplemental_sources is None else supplemental_sources
    if not isinstance(document, dict):
        return None
    coverage = sys.modules.get("console_coverage") or load_module("console_quality_company_hardware", "console_coverage.py")
    for item in maintained["evidence"]:
        if (item.get("kind") != "additional-platform-company-credit" or item.get("metadataOnly") is not True
                or item.get("sourceKind") != "supplemental-metadata-company-credit"
                or item.get("selectedSourceUrl") != data["sourceUrl"]
                or item.get("selectedSourceRevision") != data["lastRevisionId"]
                or item.get("selectedSourceSha256") != data["revisionWikitextSha256"]
                or item.get("selectedSourceFieldSha256") != digest(raw_field)):
            continue
        source = next((source for source in supplemental
                       if source["supplementalSourceId"] == item.get("supplementalSourceId")
                       and source["kind"] == "supplemental-official-product"
                       and source["url"] == item.get("sourceUrl") and source["sourceSha256"] == item.get("sourceSha256")
                       and source["manifestEntrySha256"] == item.get("manifestEntrySha256")), None)
        if not source:
            continue
        records = [record for record in document.get("entries", [])
                   if record.get("sourceId") == source["supplementalSourceId"] and record.get("id") == game["id"]]
        if len(records) != 1:
            continue
        record = records[0]
        companies, additions = item.get("sourceCompanies"), item.get("additionalCompanies")
        label, value = field.title(), item.get("sourceMetadataValue", "")
        full_sha = source["identity"]["extractedFullTextSha256"]
        section = "Supplemental metadata: " + source["supplementalSourceId"] + " / " + field
        if (not isinstance(companies, list) or not companies or not all(isinstance(company, str) and company for company in companies)
                or not isinstance(additions, list) or not additions or len(additions) > 8
                or value != ", ".join(companies) or not set(values).issubset(companies)
                or item.get("sourceMetadataLabel") != label or item.get("sourceField") != section or item.get("section") != section
                or item.get("excerpt") != label + "\n" + value
                or item.get("sourceTextSha256") != full_sha or item.get("sectionSha256") != full_sha
                or digest(record["text"]) != full_sha
                or not re.search(r"(?m)^" + re.escape(label + "\n" + value) + r"(?:\n|$)", record["text"])):
            continue
        proposed, added, valid = list(values), set(), True
        for addition in additions:
            name, platforms = addition.get("name"), addition.get("platforms")
            declared = coverage.classify_platforms(platforms)
            if (name not in companies or name in values or name in added or declared["status"] != "reported-console-only"
                    or not declared["consolePlatforms"] or not set(declared["consolePlatforms"]).issubset(source["platformScope"])
                    or platforms != declared["consolePlatforms"]):
                valid = False
                break
            added.add(name)
            proposed.append(name + " (" + ", ".join(platforms) + ")")
        if (valid and set(companies) == set(values) | added and maintained["value"] == ", ".join(proposed)
                and item.get("platformScope") == source["platformScope"]):
            return proposed, [copy.deepcopy(item)]
    return None


def primary_company_field_override(game, data, field, raw_field, values, maintained, supplemental, supplemental_sources=None):
    """Correct a conflicting credit only from an exact original official card.

    The source's conflicting values remain explicit evidence. A regional
    catalogue establishes its stated credit; it does not prove that no other
    region used a different publisher. Later-edition cards cannot override it.
    """
    if field not in {"developer", "publisher"} or not values or not maintained:
        return None
    document = cached_json(DEFAULT_SUPPLEMENTAL) if supplemental_sources is None else supplemental_sources
    if not isinstance(document, dict):
        return None
    coverage = sys.modules.get("console_coverage") or load_module("console_quality_primary_company_hardware", "console_coverage.py")
    current = set(coverage.classify_platforms(game.get("platforms"))["consolePlatforms"])
    for item in maintained["evidence"]:
        primary = item.get("primaryEvidence") or {}
        if (item.get("kind") != "primary-product-company-field-review" or item.get("metadataOnly") is not True
                or item.get("sourceUrl") != data["sourceUrl"] or item.get("sourceRevision") != data["lastRevisionId"]
                or item.get("sourceSha256") != data["revisionWikitextSha256"] or item.get("fieldSha256") != digest(raw_field)
                or item.get("sourceValues") != values or not item.get("regionalScope") or not item.get("scopeBasis")):
            continue
        source = next((source for source in supplemental if source["supplementalSourceId"] == primary.get("supplementalSourceId")
            and source["kind"] in {"supplemental-official-product", "supplemental-official-manual"}
            and source["url"] == primary.get("sourceUrl") and source["sourceSha256"] == primary.get("sourceSha256")
            and source["manifestEntrySha256"] == primary.get("manifestEntrySha256")), None)
        records = [record for record in document.get("entries", []) if record.get("id") == game["id"]
            and record.get("sourceId") == primary.get("supplementalSourceId")]
        if not source or len(records) != 1:
            continue
        record = records[0]; companies = item.get("companies")
        if (not isinstance(companies, list) or not companies or not all(isinstance(value, str) and value for value in companies)
                or len(set(companies)) != len(companies) or maintained["value"] != ", ".join(companies)):
            continue
        label, value = field.title(), ", ".join(companies)
        excerpt = label + "\n" + value
        year_quote = primary.get("releaseYearQuote", "")
        format = primary.get("creditFormat", "role-line")
        dated_release = re.search(r"\b(?:release(?:d|\s+date)?|published)\b.{0,100}\b" + str(game["year"]) + r"\b", year_quote, re.I | re.S)
        from console_attack_titan_original import ROLE_FORMAT, publisher_roster_matches
        import console_n_plus_credits
        import console_ragnarok_ds_credits
        import console_rock_band_credits
        import console_dreamworks_original_variants as dreamworks
        if format == ROLE_FORMAT:
            excerpt = primary.get("excerpt", "")
            dated_release = publisher_roster_matches(game, field, values, companies, primary, record["text"],
                                                     ROOT, extract_supplemental_pdf)
        elif format == console_n_plus_credits.ROLE_FORMAT:
            excerpt = primary.get("excerpt", "")
            dated_release = console_n_plus_credits.matches(game, field, values, companies, primary, record["text"],
                                                           ROOT, extract_supplemental_html, extract_supplemental_pdf)
        elif format == console_rock_band_credits.ROLE_FORMAT:
            from console_supplement_web import extract_supplemental_web
            excerpt = primary.get("excerpt", "")
            dated_release = console_rock_band_credits.matches(game, field, raw_field, values, companies, primary,
                                                              record["text"], ROOT, extract_supplemental_web)
        elif format == console_ragnarok_ds_credits.ROLE_FORMAT:
            from console_supplement_web import extract_supplemental_web
            excerpt = primary.get("excerpt", "")
            dated_release = console_ragnarok_ds_credits.matches(game, field, values, companies, primary,
                record["text"], ROOT, extract_supplemental_html, extract_supplemental_web)
        elif format == dreamworks.FLUSHED_DEVELOPER_FORMAT:
            excerpt = primary.get("excerpt", "")
            dated_release = dreamworks.flushed_developer_credit(game, field, raw_field, values, companies,
                                                                primary, record["text"])
        elif format == "release-notice-retained-developer":
            excerpt = primary.get("excerpt", "")
            title = re.escape(game["name"])
            if (field != "developer" or companies != values
                    or not re.fullmatch(r"Developed by " + re.escape(value) + r", " + title
                                        + r"\b[^\n]+?\bis available now\b[^\n]*", excerpt)):
                continue
            dated_release = re.search(r"\b" + str(game["year"]) + r"\b.{0,220}?\bannounced that "
                                      + title + r" for [^.!?\n]+? is now available\b", year_quote)
        elif format != "role-line":
            continue
        platforms = coverage.classify_platforms(primary.get("platforms"))
        full_sha = source["identity"]["extractedFullTextSha256"]
        if (primary.get("sourceMetadataLabel") != label or primary.get("sourceMetadataValue") != value
                or primary.get("excerpt") != excerpt or record["text"].count(excerpt) != 1
                or not re.search(r"(?m)^" + re.escape(excerpt) + r"(?:\n|$)", record["text"])
                or primary.get("sourceTextSha256") != full_sha or digest(record["text"]) != full_sha
                or not dated_release or year_quote not in record["text"]
                or platforms["status"] != "reported-console-only" or not platforms["consolePlatforms"]
                or set(platforms["consolePlatforms"]) - current or set(platforms["consolePlatforms"]) - set(source["platformScope"])):
            continue
        return companies, [copy.deepcopy(item)]
    return None


def original_product_scope_fingerprint(scope):
    """Bind company partitioning to the actual reviewed hardware decision."""
    return digest(json.dumps({key: scope.get(key) for key in (
        "sourceUrl", "sourceRevision", "sourceSha256", "platformFieldSha256",
        "releaseFieldSha256", "platforms", "originalSources", "excludedReleases", "basis",
        "originalProductIdentity", "adaptationRelationship") + (("sourceMethod", "selectedScopeEvidence") if scope.get("sourceMethod") else ())},
        ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def original_product_genre_credit(game, data, raw_field, values, maintained, hardware, supplemental_sources=None):
    """Partition explicit mixed genre terms using original and adaptation cards."""
    scope=hardware.get("originalProductScopeReview") or {}
    if scope.get('sourceMethod')=='selected-source-adaptation-v3':
        import console_selected_scope
        return console_selected_scope.genre_credit(game,data,raw_field,values,maintained,hardware,sys.modules[__name__])
    if not scope or hardware.get("holds") or not maintained:
        return None
    if game['id'] == 'wikidata-Q555897':
        import console_selected_scope
        return console_selected_scope.batman_genre_credit(game, data, raw_field, values, maintained, hardware,
                                                         sys.modules[__name__])
    document=cached_json(DEFAULT_SUPPLEMENTAL) if supplemental_sources is None else supplemental_sources
    if not isinstance(document,dict):
        return None
    records={record["sourceId"]:record for record in document.get("entries",[]) if record.get("id")==game["id"]}
    claims={claim["sourceId"]:claim for claim in scope.get("metadataOnlyIdentitySources",[])}
    terms=[term.strip() for term in re.split(r"[(),;\n]",display_prose(raw_field)) if term.strip()]
    releases={release["name"]:release for release in scope["excludedReleases"]}
    for item in maintained["evidence"]:
        if (item.get("kind")!="original-product-genre-scope-review" or item.get("metadataOnly") is not True
                or item.get("sourceUrl")!=data["sourceUrl"] or item.get("sourceRevision")!=data["lastRevisionId"]
                or item.get("sourceSha256")!=data["revisionWikitextSha256"] or item.get("fieldSha256")!=digest(raw_field)
                or item.get("originalProductScopeSha256")!=original_product_scope_fingerprint(scope)
                or item.get("sourceValues")!=values or item.get("sourceGenreTerms")!=terms):
            continue
        retained=item.get("retainedSourceTerms",[]);excluded=item.get("excludedSourceTerms",[]);genres=[proof.get("sourceTerm") for proof in retained]
        if (not retained or not excluded or maintained["value"]!=genres
                or [proof.get("sourceTerm") for proof in retained+excluded]!=terms or len(set(terms))!=len(terms)):
            continue
        primary=item.get("primaryEvidence") or {};record=records.get(primary.get("supplementalSourceId"),{});claim=claims.get(primary.get("supplementalSourceId"),{})
        category=primary.get("sourceMetadataValue","");excerpt="Categories\n"+category
        if (claim.get("productScope","base-game") not in {"base-game","original-product-metadata"}
                or claim.get("sourceKind") not in {"supplemental-official-product","supplemental-official-manual"}
                or primary.get("sourceUrl")!=claim.get("sourceUrl") or primary.get("sourceSha256")!=claim.get("rawSha256")
                or primary.get("manifestEntrySha256")!=claim.get("manifestEntrySha256")
                or primary.get("sourceTextSha256")!=claim.get("extractedFullTextSha256") or digest(record.get("text", ""))!=primary.get("sourceTextSha256")
                or primary.get("excerpt")!=excerpt or not re.search(r"(?m)^"+re.escape(excerpt)+r"(?:\n|$)",record.get("text",""))
                or set(re.split(r",\s*",category))!=set(genres)):
            continue
        valid=True
        for proof in excluded:
            release=releases.get(proof.get("releaseName"),{});evidence=proof.get("primaryEvidence") or {}
            claim=claims.get(evidence.get("supplementalSourceId"),{});record=records.get(evidence.get("supplementalSourceId"),{})
            quote=evidence.get("excerpt","");term=proof["sourceTerm"]
            pattern=r"\b(?:role[- ]playing|RPG)(?:[- ]style)?\b" if term.casefold()=="role-playing" else r"(?<!\w)"+re.escape(term)+r"(?!\w)"
            if (claim.get("productScope")!="distinct-hardware-adaptation" or not release
                    or not set(claim.get("platformScope",[])).intersection(release["platforms"])
                    or evidence.get("sourceUrl")!=claim.get("sourceUrl") or evidence.get("sourceSha256")!=claim.get("rawSha256")
                    or evidence.get("manifestEntrySha256")!=claim.get("manifestEntrySha256")
                    or evidence.get("sourceTextSha256")!=claim.get("extractedFullTextSha256") or digest(record.get("text",""))!=evidence.get("sourceTextSha256")
                    or not quote or quote not in record.get("text","") or not re.search(pattern,quote,re.I)
                    or re.search(r"\b(?:not|no|without|unlike|except)\b",quote,re.I)):
                valid=False;break
        if valid:
            return genres,[copy.deepcopy(item)]
    return None


def original_product_company_credit(game, data, field, raw_field, values, maintained,
                                    hardware, supplemental, supplemental_sources=None):
    """Partition a mixed infobox only after a reviewed named-remake separation.

    No label is stripped automatically. Every parsed source value must be
    retained with an exact primary role proof or assigned explicitly to
    a separately named release already excluded by the hardware review.
    """
    import console_tamagotchi_world_credits as tamagotchi
    import console_licensed_adaptations as licensed
    import console_licensed_original_variants as licensed_original
    import console_licensed_print_variants as licensed_print
    import console_wrestlemania_dual_mode as wrestlemania
    import console_beckham_soccer as beckham
    if game['id'] == beckham.GAME_ID and field in beckham.FIELDS:
        return beckham.company_scope(game, data, field, raw_field, values, maintained, root=ROOT)
    if game['id'] == wrestlemania.GAME_ID and field == 'developer':
        return wrestlemania.developer_scope(game, data, field, raw_field, values, maintained, root=ROOT)
    if game['id'] == licensed_original.JET_FUSION and field == 'developer':
        return licensed_original.developer_scope(game, data, field, raw_field, values, maintained, root=ROOT)
    if game['id'] == licensed_original.ROBOCOP and field == 'publisher':
        return licensed_original.publisher_scope(game, data, field, raw_field, values, maintained, root=ROOT)
    if game['id'] == licensed_print.ROCKY_BULLWINKLE and field == 'publisher':
        return licensed_print.publisher_scope(game, data, field, raw_field, values, maintained, root=ROOT)
    if game['id'] == licensed.MR_NUTZ and field == 'publisher':
        return licensed.publisher_scope(game, data, field, raw_field, values, maintained, root=ROOT)
    if game['id'] in licensed.DEVELOPMENT and field == 'developer':
        return licensed.developer_scope(game, data, field, raw_field, values, maintained, root=ROOT)
    if game['id'] == tamagotchi.GAME_ID and field == 'developer':
        return tamagotchi.developer_scope(game, data, field, raw_field, values, maintained, root=ROOT)
    import console_tmnt_mutant_nightmare_credits as mutant_nightmare
    if game['id'] == mutant_nightmare.GAME_ID and field == 'developer':
        return mutant_nightmare.developer_scope(game, data, field, raw_field, values, maintained, root=ROOT)
    import console_bomberman_jetters_credits as bomberman_jetters
    if game['id'] == bomberman_jetters.GAME_ID and field == 'developer':
        return bomberman_jetters.developer_scope(game, data, field, raw_field, values, maintained, root=ROOT)
    import console_ssx3_sources as ssx3
    if game['id'] == ssx3.GAME_ID and field == 'developer':
        return ssx3.developer_scope(game, data, field, raw_field, values, maintained, root=ROOT)
    import console_gameplay_variants as variant_credits
    if (game['id'] in {variant_credits.DR_FRANKEN, variant_credits.PINK_HOLLYWOOD,
                       variant_credits.BUBBLE_BOBBLE_PART_2, variant_credits.URBAN_STRIKE} and field == 'developer'):
        return variant_credits.developer_scope(game, data, field, raw_field, values, maintained, root=ROOT)
    import console_stardust_scope
    if console_stardust_scope.required(game) and not hardware.get("holds"):
        return console_stardust_scope.developer_proof(game, data, field, raw_field, values, maintained,
            hardware.get("retainedConsoleEditionReview") or {}, digest)
    scope = hardware.get("originalProductScopeReview") or {}
    import console_bubble_bath_babes_scope as bubble_bath_babes
    if scope.get('sourceMethod') == bubble_bath_babes.METHOD and field == 'publisher':
        return bubble_bath_babes.publisher_scope(game, data, raw_field, values, maintained, hardware)
    import console_ys_mask_of_sun as ys_mask
    if scope.get('sourceMethod') == ys_mask.METHOD:
        return ys_mask.company_scope(game, data, field, raw_field, values, maintained, hardware, digest)
    import console_tengai_makyo_ii as tengai_ii
    if scope.get('sourceMethod') == tengai_ii.METHOD and field == 'developer':
        return tengai_ii.developer_scope(game, data, raw_field, values, maintained, hardware, ROOT, digest)
    import console_steel_cage_scope as steel_cage
    if scope.get('sourceMethod') == steel_cage.METHOD:
        return steel_cage.company_scope(game, data, {field: raw_field}, field, maintained, hardware, digest)
    import console_mystic_heroes_scope as mystic
    if scope.get('sourceMethod') == mystic.METHOD:
        return mystic.developer_scope(game, data, field, raw_field, maintained, hardware, digest, LICENSE)
    import console_metal_max_scope as metal_max
    if scope.get('sourceMethod') == metal_max.METHOD and field == 'developer':
        return metal_max.company_scope(game, data, raw_field, maintained, hardware, root=ROOT, digest=digest)
    import console_metal_max_2_scope as metal_max_2
    if scope.get('sourceMethod') == metal_max_2.METHOD and field in metal_max_2.COMPANIES:
        return metal_max_2.company_scope(game, data, field, raw_field, maintained, hardware, digest)
    import console_daffy_marvin_scope as daffy
    if scope.get('sourceMethod') == daffy.METHOD and field == 'developer':
        return daffy.developer_scope(game, data, field, raw_field, values, maintained, hardware, digest)
    import console_buzz_junior_scope as buzz
    if scope.get('sourceMethod') == buzz.METHOD:
        return buzz.developer_scope(game, data, field, raw_field, values, maintained, hardware, digest)
    import console_omega_labyrinth_scope as omega
    if scope.get('sourceMethod') == omega.METHOD:
        return omega.publisher_scope(game, data, field, raw_field, values, maintained, hardware, digest)
    import console_shiren_gb2_scope as shiren_gb2
    if scope.get('sourceMethod') == shiren_gb2.METHOD:
        return shiren_gb2.publisher_scope(game, data, field, raw_field, values, maintained, hardware, digest)
    import console_midnight_club_la_scope as midnight_club
    if scope.get('sourceMethod') == midnight_club.METHOD:
        return midnight_club.company_scope(game, data, field, raw_field, values, maintained, hardware, digest)
    import console_kingdom_hearts_com_scope as chain_of_memories
    if scope.get('sourceMethod') == chain_of_memories.METHOD:
        return chain_of_memories.publisher_scope(game, data, field, raw_field, values, maintained, hardware, digest)
    import console_maken_x_scope as maken_x
    if scope.get('sourceMethod') == maken_x.METHOD:
        return maken_x.publisher_scope(game, data, field, raw_field, values, maintained, hardware, digest)
    import console_tales_destiny_scope as tales_destiny
    if scope.get('sourceMethod') == tales_destiny.METHOD:
        return tales_destiny.company_scope(game, data, field, raw_field, values, maintained, hardware, digest)
    import console_lunar_gakuen_scope as lunar_gakuen
    if scope.get('sourceMethod') == lunar_gakuen.METHOD:
        return lunar_gakuen.company_scope(game, data, field, raw_field, values, maintained, hardware,
            digest=digest, fingerprint=original_product_scope_fingerprint)
    if scope.get("sourceMethod") in ("selected-source-adaptation-v1", "selected-source-adaptation-v2", "selected-source-adaptation-v3"):
        import console_selected_scope
        return console_selected_scope.company_credit(game, data, field, raw_field, values, maintained, hardware, sys.modules[__name__])
    if (field not in {"developer", "publisher"} or not values or not maintained
            or not scope or hardware.get("holds")):
        return None
    document = cached_json(DEFAULT_SUPPLEMENTAL) if supplemental_sources is None else supplemental_sources
    if not isinstance(document, dict):
        return None
    releases = {release["name"] for release in scope["excludedReleases"]}
    effective = set(scope["effectivePlatforms"])
    # A separately replayed original-product metadata card can establish a
    # credit without being promoted into the gameplay passage allowlist.
    primary_sources = list(supplemental)
    for claim in scope.get("metadataOnlyIdentitySources", []):
        if claim.get("productScope") != "original-product-metadata":
            continue
        primary_sources.append({"supplementalSourceId": claim["sourceId"], "kind": claim["sourceKind"],
            "url": claim["sourceUrl"], "sourceSha256": claim["rawSha256"],
            "manifestEntrySha256": claim["manifestEntrySha256"], "platformScope": claim["platformScope"], "identity": claim})
    coverage = sys.modules.get("console_coverage") or load_module("console_quality_company_scope_hardware", "console_coverage.py")
    for item in maintained["evidence"]:
        if (item.get("kind") != "original-product-company-scope-review" or item.get("metadataOnly") is not True
                or item.get("sourceUrl") != data["sourceUrl"] or item.get("sourceRevision") != data["lastRevisionId"]
                or item.get("sourceSha256") != data["revisionWikitextSha256"]
                or item.get("fieldSha256") != digest(raw_field)
                or item.get("originalProductScopeSha256") != original_product_scope_fingerprint(scope)
                or item.get("sourceValues") != values):
            continue
        retained, excluded = item.get("retainedValues"), item.get("excludedValues")
        if (not isinstance(retained, list) or not retained or not isinstance(excluded, list) or not excluded
                or any(not isinstance(part, dict) for part in retained + excluded)):
            continue
        partition = [part.get("sourceValue") for part in retained + excluded]
        companies = [part.get("company") for part in retained]
        if (not all(isinstance(value, str) for value in partition)
                or len(partition) != len(values) or set(partition) != set(values) or len(set(partition)) != len(partition)
                or not all(isinstance(company, str) and company for company in companies)
                or len(set(companies)) != len(companies) or maintained["value"] != ", ".join(companies)
                or any(part.get("releaseName") not in releases for part in excluded)):
            continue
        valid = True
        for part in retained:
            company, value = part["company"], part["sourceValue"]
            # An explicit retained mapping may remove only a trailing source
            # qualifier. The official literal credit establishes the spelling.
            if not re.fullmatch(re.escape(company) + r"(?:\s*\([^()]{1,80}\))?", value):
                valid = False; break
            primary = part.get("primaryEvidence") or {}
            source_id = primary.get("supplementalSourceId")
            source = next((source for source in primary_sources
                if source["supplementalSourceId"] == source_id and source["kind"] in {
                    "supplemental-official-product", "supplemental-official-manual", "supplemental-published-review", "supplemental-contemporary-review"}
                and source["url"] == primary.get("sourceUrl") and source["sourceSha256"] == primary.get("sourceSha256")
                and source["manifestEntrySha256"] == primary.get("manifestEntrySha256")), None)
            records = [record for record in document.get("entries", [])
                       if record.get("sourceId") == source_id and record.get("id") == game["id"]]
            if not source or len(records) != 1:
                valid = False; break
            record = records[0]
            label = field.title()
            excerpt = label + "\n" + company
            format = primary.get("creditFormat", "role-line")
            if format == "narrative":
                excerpt = primary.get("excerpt", "")
                role = r"developed(?:\s+and\s+published)?" if field == "developer" else r"(?:developed\s+and\s+)?published"
                if (not excerpt or PRODUCT_SCOPE.search(excerpt) or FIELD_FORBIDDEN.search(excerpt)
                        or not re.search(r"\b" + role + r"\s+by\s+" + re.escape(company) + r"(?!\w)", excerpt, re.I)):
                    valid = False; break
            elif format != "role-line":
                valid = False; break
            declared = coverage.classify_platforms(primary.get("platforms"))
            full_sha = source["identity"]["extractedFullTextSha256"]
            if (primary.get("sourceMetadataLabel") != label or primary.get("sourceMetadataValue") != company
                    or primary.get("excerpt") != excerpt or primary.get("sourceTextSha256") != full_sha
                    or digest(record["text"]) != full_sha
                    or (format == "role-line" and not re.search(r"(?m)^" + re.escape(excerpt) + r"(?:\n|$)", record["text"]))
                    or (format == "narrative" and excerpt not in record["text"])
                    or declared["status"] != "reported-console-only" or not declared["consolePlatforms"]
                    or set(declared["consolePlatforms"]) - effective
                    or set(declared["consolePlatforms"]) - set(source["platformScope"])):
                valid = False; break
        if valid:
            return companies, [copy.deepcopy(item)]
    return None


def scoped_primary_hardware_override(data, game, review_document=None):
    """Recheck an explicit versioned correction of a corrupt selected field."""
    review = game.get("platformReview", {}).get("primaryPlatformReview")
    if not isinstance(review, dict):
        return None
    if review_document is None:
        path = ROOT / "scripts/console-expansion-3-reviews.json"
        review_document = json.loads(path.read_text()) if path.exists() else {}
    published = [item for item in review_document.get("entries", []) if item == review]
    confirmation = review.get("actualReleaseConfirmation", {})
    introduction = data.get("introductionText") or source_passages(data)[0]["text"]
    date = review.get("releaseDate", "")
    coverage = sys.modules.get("console_coverage") or load_module("console_quality_hardware_coverage", "console_coverage.py")
    declared = coverage.classify_platforms(review.get("platforms"))
    current = coverage.classify_platforms(game.get("platforms"))
    if (len(published) != 1 or review.get("mode") != "replace-platforms"
            or review.get("wikidataId") != data.get("wikidataId") or review.get("wikidataId") != GAMEPLAY.wikidata_id(game)
            or review.get("name") != game.get("name") or review.get("year") != game.get("year")
            or review.get("expectedRevision") != data["lastRevisionId"]
            or review.get("expectedWikitextSha256") != data["revisionWikitextSha256"]
            or confirmation.get("sourceUrl") != data["sourceUrl"] or confirmation.get("revisionId") != data["lastRevisionId"]
            or confirmation.get("introductionSha256") != digest(introduction) or not confirmation.get("basis")
            or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) or date > PLATFORMS.CUTOFF.isoformat()
            or int(date[:4]) != game.get("year") or declared["status"] != "reported-console-only"
            or current["status"] != "reported-console-only" or set(declared["consolePlatforms"]) != set(current["consolePlatforms"])
            or not review.get("sources") or not all(item.get("basis") and re.match(r"https://", item.get("url", ""))
                and not item["url"].startswith("https://en.wikipedia.org/") for item in review["sources"])):
        return None
    return {"reviewFile": "scripts/console-expansion-3-reviews.json", "reviewSha256": digest(json.dumps(review, ensure_ascii=False, sort_keys=True, separators=(",", ":"))),
            "wikidataId": review["wikidataId"], "sourceRevision": data["lastRevisionId"], "sourceSha256": data["revisionWikitextSha256"],
            "introductionSha256": digest(introduction), "platforms": declared["consolePlatforms"], "releaseDate": date,
            "sources": copy.deepcopy(review["sources"]), "actualReleaseConfirmation": copy.deepcopy(confirmation),
            "definition": "Explicit versioned primary review replaces only this exact frozen product hardware claim; the corrupt source field remains recorded separately."}


def adaptation_scope_identities(game, data, box, scope, all_platforms, supplemental_sources=None, supplemental_manifest=None):
    """Replay primary identities and an explicit materially different-build fact.

    The pre-separation hardware union is used only to validate metadata source
    identities. Those sources never become eligible current-gameplay evidence.
    """
    releases = [release for release in scope.get("excludedReleases", []) if release.get("relationship") == "separate-adaptation"]
    if not releases:
        return []
    original = scope.get("originalProductIdentity") or {}
    if (original.get("name") != game["name"] or original.get("year") != game.get("year")
            or original.get("platforms") != scope.get("platforms")
            or not isinstance(original.get("developer"), str) or not original["developer"]):
        return None
    wide = {**game, "platforms": list(dict.fromkeys(all_platforms + scope["platforms"]))}
    sources, _ = validated_supplemental_sources(wide, data, box, supplemental_sources, supplemental_manifest, include_metadata_only=True)
    by_id = {source["supplementalSourceId"]: source for source in sources}
    document = cached_json(DEFAULT_SUPPLEMENTAL) if supplemental_sources is None else supplemental_sources
    records = {record["sourceId"]: record for record in (document or {}).get("entries", []) if record.get("id") == game["id"]}
    used = {}
    identities = [original]
    for release in releases:
        identity = release.get("productIdentity") or {}
        if (identity.get("name") != release.get("name") or identity.get("year") not in
                {int(value) for value in re.findall(r"\b(?:19|20)\d{2}\b", box.get("released") or box.get("release") or "")}
                or identity.get("platforms") != release.get("platforms")
                or not isinstance(identity.get("developer"), str) or not identity["developer"]):
            return None
        identities.append(identity)
    for identity in identities:
        proofs = identity.get("identitySources")
        if not isinstance(proofs, list) or not proofs:
            return None
        supported = set()
        for proof in proofs:
            source = by_id.get(proof.get("sourceId")) or {}
            record = records.get(proof.get("sourceId")) or {}
            developer_quote, year_quote = proof.get("developerQuote", ""), proof.get("releaseYearQuote", "")
            if (source.get("kind") not in {"supplemental-official-product", "supplemental-official-manual", "supplemental-published-review", "supplemental-contemporary-review"}
                    or source.get("identity", {}).get("productScope", "base-game") not in
                        ({"base-game", "original-product-metadata"} if identity is original else {"distinct-hardware-adaptation"})
                    or source.get("url") != proof.get("sourceUrl") or source.get("sourceSha256") != proof.get("rawSha256")
                    or source.get("manifestEntrySha256") != proof.get("manifestEntrySha256")
                    or source.get("identity", {}).get("extractedFullTextSha256") != proof.get("textSha256")
                    or not isinstance(proof.get("platforms"), list) or not proof["platforms"]
                    or not set(proof["platforms"]).issubset(identity["platforms"])
                    or not developer_quote or developer_quote not in record.get("text", "")
                    or not re.search(r"\b(?:developer\s*:?\s*|(?:developed|created)\s+by\s+)" + re.escape(identity["developer"]) + r"(?!\w)", developer_quote, re.I)
                    or not year_quote or year_quote not in record.get("text", "")
                    or not re.search(r"\b(?:release(?:d|\s+date)?|published)\b.{0,100}\b" + str(identity["year"]) + r"\b", year_quote, re.I | re.S)):
                return None
            if not set(proof["platforms"]).issubset(source["platformScope"]):
                quote = proof.get("hardwareQuote", "")
                card = proof.get("metadataIdentityQuote", "")
                coverage = sys.modules.get("console_coverage") or load_module("console_quality_identity_hardware", "console_coverage.py")
                if (not quote or quote not in record.get("text", "") or re.search(r"\b(?:not|no|without|except|excluding|cancelled|canceled|planned|unreleased|upcoming)\b",quote,re.I)
                        or not card or len(card) > 1600 or card not in record.get("text", "")
                        or not all(value in card for value in (game["name"], quote, developer_quote, year_quote))
                        or not all(hardware_quote_supports(quote,platform,coverage,game["name"]) for platform in proof["platforms"])):
                    return None
            supported.update(proof["platforms"])
            used[proof["sourceId"]] = source["identity"]
        if not supported or (identity is not original and supported != set(identity["platforms"])):
            return None
    relation = scope.get("adaptationRelationship") or {}
    source = by_id.get(relation.get("sourceId")) or {}
    quote = relation.get("excerpt", "")
    # A different credit or a hardware name alone never proves a different
    # playable core. Require a separately reviewed explicit build comparison.
    if (source.get("url") != relation.get("sourceUrl") or source.get("sourceSha256") != relation.get("rawSha256")
            or source.get("manifestEntrySha256") != relation.get("manifestEntrySha256")
            or not quote or quote not in source.get("text", "")
            or not re.search(r"\b(?:separately\s+developed|different\s+games?|completely\s+different|built\s+from\s+the\s+ground\s+up|not\s+(?:a\s+)?port)\b", quote, re.I)
            or relation.get("originalPlatforms") != original["platforms"]
            or relation.get("adaptationPlatforms") != list(dict.fromkeys(platform for release in releases for platform in release["platforms"]))):
        return None
    coverage = sys.modules.get("console_coverage") or load_module("console_quality_adaptation_hardware", "console_coverage.py")
    if (not any(hardware_quote_supports(quote, platform, coverage, game["name"]) for platform in original["platforms"])
            or not all(hardware_quote_supports(quote, platform, coverage, game["name"]) for platform in relation["adaptationPlatforms"])):
        return None
    used[relation["sourceId"]] = source["identity"]
    return list(used.values())


def scoped_supplemental_errors(errors, supplemental, hardware):
    """Keep excluded-build acquisition diagnostics as metadata-only history."""
    claims = hardware.get("originalProductScopeReview", {}).get("metadataOnlyIdentitySources", [])
    excluded = {claim["sourceId"] for claim in claims} - {source["supplementalSourceId"] for source in supplemental}
    metadata_only = [error for error in errors if error.split(":", 1)[0] in excluded]
    return [error for error in errors if error not in metadata_only], metadata_only


def original_product_hardware_scope(data, game, box, source_review, metadata_reviews=None, *, supplemental_sources=None, supplemental_manifest=None):
    """Replay an applied review separating remasters or distinct adaptations.

    This is a platform-ledger decision with manufacturer relationship evidence;
    neither a gameplay model nor a remaster word in a title can grant it.
    """
    maintained = applied_field_review(game, "platforms", metadata_reviews)
    if not maintained:
        return None
    import console_bubble_bath_babes_scope as bubble_bath_babes
    if game['id'] == bubble_bath_babes.GAME_ID:
        return bubble_bath_babes.supporting_proof(game, data, box, source_review, maintained, ROOT)
    from console_batman_gamecom_scope import GAME_ID as BATMAN_GAME_ID, supporting_proof as batman_product_scope
    import console_steel_cage_scope as steel_cage
    if game['id'] == steel_cage.GAME_ID:
        return steel_cage.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_tecmo_super_bowl_scope as tecmo_super_bowl
    if game['id'] == tecmo_super_bowl.GAME_ID:
        return tecmo_super_bowl.supporting_proof(game, data, box, source_review, maintained, root=ROOT,
            extract=extract_supplemental_html, render=display_prose, digest=digest)
    import console_mystic_heroes_scope as mystic
    if game['id'] == mystic.GAME_ID:
        return mystic.supporting_proof(game, data, box, source_review, maintained, root=ROOT,
                                      extract=extract_supplemental_html, digest=digest)
    if game['id'] == BATMAN_GAME_ID:
        return batman_product_scope(game, data, box, source_review, maintained, root=ROOT,
            extract=extract_supplemental_html, digest=digest)
    from console_balloon_kid_scope import GAME_ID as BALLOON_KID_GAME_ID, supporting_proof as balloon_kid_scope
    if game['id'] == BALLOON_KID_GAME_ID:
        return balloon_kid_scope(game, data, box, source_review, maintained, root=ROOT,
            extract_html=extract_supplemental_html, extract_pdf=extract_supplemental_pdf, digest=digest)
    import console_omega_labyrinth_scope as omega
    if game['id'] == omega.GAME_ID:
        return omega.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_shiren_gb2_scope as shiren_gb2
    if game['id'] == shiren_gb2.GAME_ID:
        return shiren_gb2.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_midnight_club_la_scope as midnight_club
    if game['id'] == midnight_club.GAME_ID:
        return midnight_club.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_kingdom_hearts_com_scope as chain_of_memories
    if game['id'] == chain_of_memories.GAME_ID:
        return chain_of_memories.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_maken_x_scope as maken_x
    if game['id'] == maken_x.GAME_ID:
        return maken_x.supporting_proof(game, data, box, source_review, maintained,
            applied_field_review(game, 'year', metadata_reviews), root=ROOT, digest=digest)
    import console_tales_destiny_scope as tales_destiny
    if game['id'] == tales_destiny.GAME_ID:
        return tales_destiny.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_lunar_gakuen_scope as lunar_gakuen
    if game['id'] == lunar_gakuen.GAME_ID:
        return lunar_gakuen.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_metal_slader_scope as metal_slader
    if game['id'] == metal_slader.GAME_ID:
        return metal_slader.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_metal_max_scope as metal_max
    if game['id'] == metal_max.GAME_ID:
        return metal_max.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_metal_max_2_scope as metal_max_2
    if game['id'] == metal_max_2.GAME_ID:
        return metal_max_2.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_puyo_puyon_scope as puyo_puyon
    if game['id'] == puyo_puyon.GAME_ID:
        return puyo_puyon.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_darkstalkers_tower_scope as darkstalkers_tower
    if game['id'] == darkstalkers_tower.GAME_ID:
        return darkstalkers_tower.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_stuntman_scope as stuntman
    if game['id'] == stuntman.GAME_ID:
        return stuntman.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_ys_mask_of_sun as ys_mask
    if game['id'] == ys_mask.GAME_ID:
        return ys_mask.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_tengai_makyo_ii as tengai_ii
    if game['id'] == tengai_ii.GAME_ID:
        return tengai_ii.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_daffy_marvin_scope as daffy
    if game['id'] == daffy.GAME_ID:
        return daffy.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_goemon_original_scope as goemon
    if game['id'] == goemon.GAME_ID:
        return goemon.supporting_proof(game, data, box, source_review, maintained, root=ROOT)
    import console_nba_courtside_scope as courtside
    if game['id'] == courtside.GAME_ID:
        return courtside.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    import console_buzz_junior_scope as buzz
    if game['id'] in buzz.PRODUCTS:
        return buzz.supporting_proof(game, data, box, source_review, maintained, root=ROOT, digest=digest)
    if source_review.get("sourceFieldError") or source_review.get("sourceUnknownPlatforms"):
        return None
    coverage = sys.modules.get("console_coverage") or load_module("console_quality_hardware_coverage", "console_coverage.py")
    current = coverage.classify_platforms(game.get("platforms"))
    if current["status"] != "reported-console-only":
        return None
    effective = set(current["consolePlatforms"])
    excluded = set(source_review.get("sourceConsolePlatforms", []) + source_review.get("sourceNonConsolePlatforms", [])) - effective
    if not excluded:
        return None
    for item in maintained["evidence"]:
        if (item.get("kind") != "original-product-scope-review" or item.get("sourceUrl") != data["sourceUrl"]
                or item.get("sourceRevision") != data["lastRevisionId"] or item.get("sourceSha256") != data["revisionWikitextSha256"]
                or item.get("platformFieldSha256") != digest(box.get("platforms") or box.get("platform") or "")
                or item.get("releaseFieldSha256") != digest(box.get("released") or box.get("release") or "")
                or coverage.classify_platforms(item.get("platforms"))["status"] != "reported-console-only"
                or set(coverage.classify_platforms(item["platforms"])["consolePlatforms"]) != effective):
            continue
        if item.get("sourceMethod") in ("selected-source-adaptation-v1", "selected-source-adaptation-v2", "selected-source-adaptation-v3"):
            import console_selected_scope
            selected = console_selected_scope.replay(item, game, data, box, source_review, sys.modules[__name__])
            if selected:
                return selected
            continue
        def primary(proof):
            return (isinstance(proof, dict) and re.match(r"https://", proof.get("sourceUrl", ""))
                    and not proof["sourceUrl"].startswith("https://en.wikipedia.org/") and bool(proof.get("basis")))
        originals, releases = item.get("originalSources", []), item.get("excludedReleases", [])
        if not originals or not releases or not all(primary(proof) for proof in originals + releases):
            continue
        supported = set()
        for proof in originals:
            declared = coverage.classify_platforms(proof.get("platforms"))
            if declared["status"] != "reported-console-only" or not set(declared["consolePlatforms"]).issubset(effective):
                break
            supported.update(declared["consolePlatforms"])
        else:
            if supported != effective:
                continue
            explained = set()
            for release in releases:
                declared = coverage.classify_platforms(release.get("platforms"))
                hardware = set(declared["consolePlatforms"] + declared["nonConsolePlatforms"])
                relationship = release.get("relationship")
                if (not release.get("name") or (supplemental_title_key(release["name"]) == supplemental_title_key(game["name"]) and relationship != "separate-adaptation")
                        or relationship not in {"separate-remaster", "separate-remake", "separate-adaptation"}
                        or declared["unknownPlatforms"] or declared["auxiliaryPlatforms"] or not hardware or not hardware.issubset(excluded)):
                    break
                # A faithful PC remaster still affects core-game exclusivity.
                if (declared["nonConsolePlatforms"] and release["relationship"] == "separate-remaster"
                        and not coverage._released_core_counterpart(game.get("consoleExclusivityReview"))):
                    break
                explained.update(hardware)
            else:
                if explained == excluded:
                    adaptations = adaptation_scope_identities(game, data, box, item,
                        source_review.get("sourceConsolePlatforms", []) + source_review.get("sourceNonConsolePlatforms", []),
                        supplemental_sources, supplemental_manifest)
                    if adaptations is None:
                        continue
                    return {**copy.deepcopy(item), "effectivePlatforms": current["consolePlatforms"],
                            "excludedSourcePlatforms": sorted(excluded),
                            **({"metadataOnlyIdentitySources": adaptations} if adaptations else {}),
                            "definition": "Only exact applied-ledger original-product hardware is effective. Every excluded selected-field claim belongs to a separately documented release or distinct hardware adaptation with explicit primary relationship evidence. Original raw claims and non-scope holds remain recorded."}
    return None


def source_hardware_review(data, game, box, metadata_reviews=None, *, supplemental_sources=None, supplemental_manifest=None):
    """Compare only the selected product's displayed hardware, never siblings."""
    raw_field = box.get("platforms") or box.get("platform") or ""
    result = {"status": "missing-source-field", "sourcePlatforms": [], "holds": ["selected-source-platform-field-missing"]}
    if not raw_field:
        return result
    if CORPUS is None:
        display_prose("")
    cleaned = PLATFORMS.remove_refs(raw_field)
    code = CORPUS.mwparserfromhell.parse(cleaned)
    annotations = []
    for template in list(code.filter_templates(recursive=True)):
        name = str(template.name).strip().casefold().replace("_", " ")
        if name in {"efn", "refn", "sfn", "sfnp", "note", "notelist", "cn", "fact", "citation needed"} or name.startswith("#tag:ref"):
            annotations.append(str(template))
            try:
                code.replace(template, "")
            except ValueError:
                pass
    displayed = re.sub(r"\{\{\s*(?:flat list|ubli|plain list)\b", "{{ubl", str(code), flags=re.I)
    if re.search(r"\b(?:not|without|except|excluding|backwards?|backward[- ]compatible)\b", PLATFORMS.plain_wikitext(displayed), re.I):
        platforms, auxiliary, error = [], [], "negated-or-qualified-display-platform-field"
    else:
        platforms, auxiliary, error = hardware_field(displayed)
    named_edition_groups = None
    if game.get('id') == 'wikidata-Q20379871' and error == 'unknown-platform-token:NHL 16; NHL: Legacy Edition':
        from console_nhl_edition_sources import named_hardware_groups
        maintained = applied_field_review(game, 'platforms', metadata_reviews) or {}
        if any(item.get('kind') == 'original-product-scope-review'
               and item.get('sourceMethod') == 'selected-source-adaptation-v3' for item in maintained.get('evidence', [])):
            named_edition_groups = named_hardware_groups(cleaned)
            if named_edition_groups:
                platforms, error = [device for group in named_edition_groups.values() for device in group], None
    retained_remaster = None
    if error == 'version-or-release-status-in-platform-field':
        from console_retained_remaster import replay
        retained_remaster = replay(game, data, box, applied_field_review(game, 'platforms', metadata_reviews),
                                   root=ROOT, cutoff=PLATFORMS.CUTOFF, extract=extract_supplemental_html)
        if retained_remaster:
            platforms, error = retained_remaster['platforms'], None
    from console_retained_editions import COMPANION_KIND, required as edition_review_required, supporting_proof as edition_proof
    import console_dsi_subset_scope
    import console_stardust_scope
    edition_review = None
    requires_dsi_scope = console_dsi_subset_scope.required(game)
    requires_stardust_scope = console_stardust_scope.required(game)
    requires_edition = requires_dsi_scope or requires_stardust_scope or edition_review_required(game)
    if requires_edition:
        lookup = console_stardust_scope.supporting_proof if requires_stardust_scope else edition_proof
        if requires_dsi_scope:
            lookup = console_dsi_subset_scope.supporting_proof
        edition_review = lookup(game, data, box, applied_field_review(game, 'platforms', metadata_reviews),
                                root=ROOT, extract=extract_supplemental_html, digest=digest)
        if edition_review and edition_review['kind'] == COMPANION_KIND and error == 'unknown-platform-token:(Dreamy Theater)':
            platforms, error = game['platforms'], None
    coverage = sys.modules.get("console_coverage") or load_module("console_quality_hardware_coverage", "console_coverage.py")
    actual = coverage.classify_platforms(platforms)
    current = coverage.classify_platforms(game.get("platforms"))
    missing = [value for value in actual["consolePlatforms"] if value not in current["consolePlatforms"]]
    extra = [value for value in current["consolePlatforms"] if value not in actual["consolePlatforms"]]
    prior_proofs = reviewed_release_proofs(game, metadata_reviews, data=data, box=box)
    unsupported_extra = [value for value in extra if not prior_proofs.get(value)]
    holds = []
    if requires_edition and not edition_review:
        holds.append('maintained-console-edition-chain-not-reproduced')
    if error:
        holds.append("selected-source-platform-scope-unresolved")
    if actual["unknownPlatforms"] and "selected-source-platform-scope-unresolved" not in holds:
        holds.append("selected-source-platform-scope-unresolved")
    if actual["nonConsolePlatforms"]:
        holds.append("selected-source-reports-nonconsole-hardware")
    if missing:
        holds.append("selected-source-console-hardware-missing-from-record")
    if unsupported_extra:
        holds.append("record-only-console-hardware-needs-release-proof")
    release_raw = box.get("released") or box.get("release") or ""
    release_status = PLATFORMS.release_status(release_raw)
    if release_status:
        holds.append("selected-source-release-status-unresolved")
    release_years = [int(value) for value in re.findall(r"\b(19\d{2}|20\d{2})\b", PLATFORMS.remove_refs(release_raw))]
    if release_years and game.get("year") != min(release_years):
        holds.append("selected-source-initial-release-year-mismatch")
    annotation_nonconsole = [item for item in annotations if re.search(r"\b(?:Windows|Linux|macOS|Macintosh|DOS|Android|iOS|arcade|personal computers?|PC)\b", item, re.I)]
    if annotation_nonconsole:
        holds.append("nonconsole-platform-note-needs-scope-review")
    text = PLATFORMS.plain_wikitext(displayed)
    passage = {"text": text, "section": "Infobox video game.platforms", "sourceUrl": data["sourceUrl"],
               "sourceRevision": data["lastRevisionId"], "sourceSha256": data["revisionWikitextSha256"]}
    evidence = proof(passage, 0, len(text), "exact-selected-product-platform-field")
    evidence["fieldSha256"] = digest(raw_field)
    result.update({"status": "source-contradiction-or-gap" if holds else "no-selected-source-contradiction",
                   "sourcePlatforms": platforms, "sourceConsolePlatforms": actual["consolePlatforms"],
                   "sourceNonConsolePlatforms": actual["nonConsolePlatforms"], "sourceUnknownPlatforms": actual["unknownPlatforms"], "sourceAuxiliaryPlatforms": auxiliary,
                   "sourceFieldError": error, "missingFromRecord": missing, "recordOnlyConsolePlatforms": extra,
                   "unsupportedRecordOnlyConsolePlatforms": unsupported_extra,
                   "reviewedRecordOnlyConsolePlatforms": [value for value in extra if prior_proofs.get(value)],
                   "recordOnlyPlatformEvidence": {value: prior_proofs[value] for value in extra if prior_proofs.get(value)},
                   "sourceReleaseStatus": release_status, "sourceInitialReleaseYear": min(release_years) if release_years else None,
                   "excludedAnnotationHashes": [digest(item) for item in annotations],
                   "annotationNonConsoleReviewHashes": [digest(item) for item in annotation_nonconsole],
                   "evidence": [evidence], "holds": holds,
                   "definition": "Exact selected infobox hardware only; an omitted current console label requires explicit per-platform manual release proof. Unrelated remake boxes and note references are not unioned into displayed platforms. Unresolved release dates, initial-year discrepancies and nonconsole notes remain held for research; records are never retracted automatically."})
    if retained_remaster:
        result['retainedRemasterHardwareReview'] = retained_remaster
    if edition_review:
        result['retainedConsoleEditionReview'] = edition_review
    override = scoped_primary_hardware_override(data, game)
    if override:
        result.update({"status": "resolved-by-exact-snapshot-primary-review", "sourceHoldsBeforeScopedOverride": holds,
                       "scopeOverride": override, "effectivePlatforms": override["platforms"],
                       "effectiveNonConsolePlatforms": [], "effectiveInitialReleaseYear": int(override["releaseDate"][:4]), "holds": []})
    original_scope = original_product_hardware_scope(data, game, box, result, metadata_reviews,
        supplemental_sources=supplemental_sources, supplemental_manifest=supplemental_manifest)
    from console_bubble_bath_babes_scope import GAME_ID as BUBBLE_BATH_BABES_ID
    if game['id'] == BUBBLE_BATH_BABES_ID and not original_scope:
        result['status'] = 'source-contradiction-or-gap'
        result['holds'].append('original-panesian-nes-product-scope-unresolved')
    if named_edition_groups:
        result['sourceNamedEditionHardwareGroups'] = named_edition_groups
        if not original_scope:
            result['status'] = 'source-contradiction-or-gap'
            result['holds'].append('selected-source-platform-scope-unresolved')
    if original_scope:
        resolved = {"selected-source-console-hardware-missing-from-record", "selected-source-reports-nonconsole-hardware"}
        import console_darkstalkers_tower_scope as darkstalkers_tower
        if original_scope.get('sourceMethod') == darkstalkers_tower.METHOD:
            resolved.add('selected-source-initial-release-year-mismatch')
            result['effectiveInitialReleaseYear'] = darkstalkers_tower.YEAR
        from console_batman_gamecom_scope import METHOD as BATMAN_GAMECOM_METHOD
        from console_steel_cage_scope import METHOD as STEEL_CAGE_METHOD
        if original_scope.get('sourceMethod') in {BATMAN_GAMECOM_METHOD, STEEL_CAGE_METHOD}:
            resolved.add('selected-source-platform-scope-unresolved')
        from console_tengai_makyo_ii import METHOD as TENGAI_II_METHOD
        if original_scope.get('sourceMethod') == TENGAI_II_METHOD:
            resolved.add('selected-source-platform-scope-unresolved')
        if original_scope.get('sourceMethod') == 'nintendo-scheduled-edition-v1':
            from console_retained_editions import scheduled_edition_is_separate
            if release_status == 'future-release-date' and scheduled_edition_is_separate(
                    game, box, original_scope, PLATFORMS.CUTOFF, root=ROOT, extract=extract_supplemental_html, digest=digest):
                resolved.add('selected-source-release-status-unresolved')
        remaining = [hold for hold in result["holds"] if hold not in resolved]
        result.update({"status": "resolved-by-exact-original-product-scope-review" if not remaining else "original-product-scope-resolved-with-other-holds",
                       "sourceHoldsBeforeOriginalProductScope": list(result["holds"]), "originalProductScopeReview": original_scope,
                       "effectivePlatforms": original_scope["effectivePlatforms"], "effectiveNonConsolePlatforms": [], "holds": remaining})
    from console_f1_sensation_release import KIND as REGIONAL_RELEASE_KIND
    from console_asterix_release import KIND as ASTERIX_RELEASE_KIND
    import console_jetsons_release as jetsons
    import console_ribbit_king_release as ribbit_king
    import console_carrot_patch_release as carrot_patch
    import console_demolition_man_release as demolition_man
    import console_somari_release as somari
    exact_chronologies = {item.GAME_ID: item.KIND for item in (jetsons, ribbit_king, carrot_patch, demolition_man)}
    if not result['holds'] and game['id'] in exact_chronologies:
        chronology = reviewed_release_chronology(game, data, box, metadata_reviews)
        if chronology and chronology['kind'] == exact_chronologies[game['id']]:
            result.update({'sourceHoldsBeforeChronologyReview': [], 'initialReleaseChronologyReview': chronology,
                           'effectiveInitialReleaseYear': game['year']})
    if result['holds'] in (['selected-source-initial-release-year-mismatch'], ['selected-source-release-status-unresolved']):
        chronology = reviewed_release_chronology(game, data, box, metadata_reviews)
        regional = result['holds'] == ['selected-source-release-status-unresolved']
        if chronology and regional == (chronology['kind'] in {REGIONAL_RELEASE_KIND, ASTERIX_RELEASE_KIND, somari.KIND}):
            result.update({'status': 'no-selected-source-contradiction',
                'sourceHoldsBeforeChronologyReview': list(result['holds']),
                'initialReleaseChronologyReview': chronology,
                'effectiveInitialReleaseYear': game['year'], 'holds': []})
    return result


def display_prose(part):
    global CORPUS
    if CORPUS is None:
        CORPUS = load_module("console_quality_corpus", "prepare-description-corpus.py")
    if CORPUS.mwparserfromhell is None:
        raise RuntimeError("Use project .venv: mwparserfromhell is required before quality reports can be written")
    code = CORPUS.mwparserfromhell.parse(part)
    for template in reversed(list(code.filter_templates(recursive=True))):
        name = str(template.name).strip().casefold().replace("_", " ")
        if name in {"nihongo", "nihongo foot"}:
            positional = [str(param.value) for param in template.params if str(param.name).strip().isdigit()]
            code.replace(template, positional[0] if positional else "")
    return CORPUS.wikitext_prose(str(code))


def release_history_sources(data):
    """Read release/port history for metadata research, never gameplay facts."""
    raw = data["revisionWikitext"]
    headings = list(re.finditer(r"^(={2,6})\s*(.*?)\s*\1\s*$", raw, re.M))
    result, parents = [], []
    release_heading = re.compile(r"\b(?:releases?|re[- ]?releases?|ports?|remakes?|remaster(?:ed|s)?|enhanced|versions?|editions?|compilations?|collections?)\b", re.I)
    alias_history = re.compile(r"\b(?:re[- ]?released|reissued|republished|retitled|renamed|identical version|also known as)\b", re.I)
    for index, match in enumerate(headings):
        level, heading = len(match[1]), match[2].strip()
        while parents and parents[-1][0] >= level:
            parents.pop()
        scope = bool(release_heading.search(heading) or (parents and parents[-1][1]))
        parents.append((level, scope, heading))
        end = headings[index + 1].start() if index + 1 < len(headings) else len(raw)
        text = display_prose(raw[match.end():end])
        if not scope:
            # Identity/reissue facts sometimes live under Development. Supply
            # only their explicit paragraphs and retain the metadata-only role.
            text = "\n\n".join(paragraph for paragraph in text.split("\n\n") if alias_history.search(paragraph))
        if not text.strip():
            continue
        result.append({"url": data["sourceUrl"], "field": "Release history: " + " > ".join(parent[2] for parent in parents),
                       "kind": "wikipedia-release-history", "metadataOnly": True, "text": text,
                       "sourceRevision": data["lastRevisionId"], "sourceSha256": data["revisionWikitextSha256"],
                       "sectionSha256": digest(text), **LICENSE})
    return result


def sibling_infobox_title_keys(data):
    raw = data["revisionWikitext"]
    if len(re.findall(r"{{\s*infobox", raw, re.I)) < 2:
        return set()
    signature = (digest(raw), data.get("title", ""))
    if signature in SIBLING_TITLE_CACHE:
        return SIBLING_TITLE_CACHE[signature]
    page_title = re.sub(r"\s*\((?:(?:19|20)\d{2} )?video game\)\s*$", "", data.get("title", ""))
    page_key = PLATFORMS.title_identity_key(page_title)
    result = {key for box in PLATFORMS.infoboxes(raw)
                    if (key := PLATFORMS.title_identity_key(title_text(box.get("title") or box.get("name") or ""))) and key != page_key}
    SIBLING_TITLE_CACHE[signature] = result
    return result


def source_passages(data):
    raw = data["revisionWikitext"]
    from console_moonwalker_home import own_passages as moonwalker_passages
    if (home := moonwalker_passages(data, display_prose, digest)):
        return [{"sourceUrl": data["sourceUrl"], "sourceRevision": data["lastRevisionId"],
                 "sourceSha256": data["revisionWikitextSha256"], **LICENSE,
                 "section": section, "text": text} for section, text in home]
    # Exact sibling infobox names are scope boundaries, never additional
    # gameplay sections for the original. No fuzzy franchise matching.
    sibling_keys = sibling_infobox_title_keys(data)
    related_heading = re.compile(r"\b(?:sequels?|spin[- ]offs?|follow[- ]ups?)\b", re.I)
    headings = list(re.finditer(r"^(={2,6})\s*(.*?)\s*\1\s*$", raw, re.M))
    introduction = display_prose(raw[:headings[0].start()] if headings else raw)
    sections, parents = [], []
    for index, match in enumerate(headings):
        level, heading = len(match[1]), match[2].strip()
        while parents and parents[-1][0] >= level:
            parents.pop()
        mixed_play = bool(MIXED_PLAY_HEADING.fullmatch(heading))
        blocked = bool((GAMEPLAY.SECTION_FORBIDDEN.search(heading) and not mixed_play) or PRODUCT_SCOPE.search(heading)
                       or related_heading.search(heading) or PLATFORMS.title_identity_key(heading) in sibling_keys
                       or (parents and parents[-1][2]))
        scope = not blocked and bool(GAMEPLAY.GAMEPLAY_HEADING.search(heading) or OWN_PLAY_HEADING.fullmatch(heading) or (parents and parents[-1][1]))
        parents.append((level, scope, blocked))
        if scope:
            end = headings[index + 1].start() if index + 1 < len(headings) else len(raw)
            text = display_prose(raw[match.end():end])
            if mixed_play:
                # Mixed sections can contain a full story synopsis. Expose
                # only paragraphs explicitly describing a player's activity;
                # the remaining story belongs in objective-only sources.
                text = "\n\n".join(paragraph for paragraph in text.split("\n\n")
                    if not PRODUCT_SCOPE.search(paragraph) and (PLAYER_ACTION.search(paragraph) or PLAYER_ROLE.search(paragraph)
                       or re.search(r"\bplayers?\s+plays?\s+as\b.{0,160}\b(?:exploring|searching|seeking|collecting|fighting|racing|solving)\b", paragraph, re.I)))
            if text:
                sections.append({"heading": heading, "text": text})
    meta = {"sourceUrl": data["sourceUrl"], "sourceRevision": data["lastRevisionId"],
            "sourceSha256": data["revisionWikitextSha256"], **LICENSE}
    return [{**meta, "section": "Introduction", "text": introduction}] + [
        {**meta, "section": section["heading"], "text": section["text"]} for section in sections]


def objective_plot_sources(data):
    """Own-game plot can establish a quest, never a mechanics/style tag."""
    raw = data["revisionWikitext"]
    sibling_keys = sibling_infobox_title_keys(data)
    headings = list(re.finditer(r"^(={2,6})\s*(.*?)\s*\1\s*$", raw, re.M))
    result, parents = [], []
    forbidden = re.compile(r"\b(?:development|design|production|reception|reviews?|legacy|adaptations?|sequels?|spin[- ]offs?|editors?|mods?)\b", re.I)
    for index, match in enumerate(headings):
        level, heading = len(match[1]), match[2].strip()
        while parents and parents[-1][0] >= level:
            parents.pop()
        blocked = bool(PRODUCT_SCOPE.search(heading) or forbidden.search(heading)
                       or PLATFORMS.title_identity_key(heading) in sibling_keys or (parents and parents[-1][2]))
        scope = not blocked and bool(re.fullmatch(r"Plot|Synopsis|Story|Storyline", heading, re.I) or (parents and parents[-1][1]))
        parents.append((level, scope, blocked, heading))
        if not scope:
            continue
        end = headings[index + 1].start() if index + 1 < len(headings) else len(raw)
        text = display_prose(raw[match.end():end])
        text = "\n\n".join(paragraph for paragraph in text.split("\n\n") if not PRODUCT_SCOPE.search(paragraph))
        if text.strip():
            result.append({"url": data["sourceUrl"], "field": "Plot: " + " > ".join(parent[3] for parent in parents),
                           "kind": "wikipedia-plot", "objectiveOnly": True, "text": text,
                           "sourceRevision": data["lastRevisionId"], "sourceSha256": data["revisionWikitextSha256"],
                           "sectionSha256": digest(text), **LICENSE})
    return result


def prepare_review_input(game, cache_directories=DEFAULT_CACHES, *, metadata_reviews=None, supplemental_sources=None, supplemental_manifest=None):
    """Provide frozen factual sources to the independent structured reviewer."""
    from console_gameplay_variants import verified_variants, description as describe_variants
    import console_primary_product_profile as primary
    if primary.applicable(game):
        assessed = primary.assessed_sources(game, sys.modules[__name__], metadata_reviews,
                                            supplemental_sources, supplemental_manifest)
        if assessed:
            return primary.review_input(game, assessed, sys.modules[__name__])
    data, box, errors = source_record(game, cache_directories)
    sources = []
    snapshot = {field: game.get(field) for field in ("id", "name", "year", "developer", "publisher", "franchise", "platforms", "externalIds")}
    original_snapshot = dict(snapshot)
    if data:
        passages = source_passages(data)
        first_assertion = passages[0]["text"][:650]
        main_year = re.search(r"\b(?:is|was)\s+(?:an?\s+)?(19\d{2}|20\d{2})\b", first_assertion)
        selected_hardware_review = source_hardware_review(data, game, box, metadata_reviews,
            supplemental_sources=supplemental_sources, supplemental_manifest=supplemental_manifest)
        chronology = selected_hardware_review.get('initialReleaseChronologyReview')
        if main_year and int(main_year[1]) != game.get("year") and not chronology:
            errors.append("selected-release-is-not-main-article-gameplay")
            passages = []
        for passage in passages:
            if not passage["text"].strip():
                continue
            sources.append({"url": passage["sourceUrl"], "field": passage["section"],
                            "kind": "wikipedia-introduction" if passage["section"] == "Introduction" else "wikipedia-gameplay",
                            "text": passage["text"], "sourceRevision": passage["sourceRevision"],
                            "sourceSha256": passage["sourceSha256"], "sectionSha256": digest(passage["text"]), **LICENSE})
        if passages:
            sources += objective_plot_sources(data)
        for field in ("title", "name", "platforms", "released", "release", "genre", "modes", "mode", "developer", "publisher", "series"):
            if box.get(field):
                sources.append({"url": data["sourceUrl"], "field": "Infobox video game." + field,
                                "kind": "wikipedia-infobox", "text": box[field], "sourceRevision": data["lastRevisionId"],
                                "sourceSha256": data["revisionWikitextSha256"], "sectionSha256": digest(box[field]), **LICENSE})
        sources += release_history_sources(data)
        if chronology:
            import console_asterix_release as asterix
            import console_iss_pro_98_chronology as iss_pro_98
            import console_f1_sensation_release as f1_sensation
            import console_jetsons_release as jetsons
            import console_lolo_3_release as lolo
            import console_sitio_release as sitio
            import console_black_manta_release as black_manta
            import console_carrot_patch_release as carrot_patch
            if chronology.get('kind') in {iss_pro_98.KIND, f1_sensation.KIND, jetsons.KIND}:
                for artifact in chronology['primaryArtifacts'].values():
                    sources.append({"url": artifact['sourceUrl'], "field": "Dated original release scope",
                                    "kind": "prior-original-product-scope-review", "metadataOnly": True,
                                    "text": "\n".join(artifact['releaseClaim']['quotes']),
                                    "sourceSha256": artifact['rawSha256']})
            if chronology.get('kind') == lolo.KIND:
                for url, raw_sha, text in lolo.native_scope_sources(chronology):
                    sources.append({"url": url, "field": "Dated original release scope",
                                    "kind": "prior-original-product-scope-review", "metadataOnly": True,
                                    "text": text, "sourceSha256": raw_sha})
            if chronology.get('kind') == sitio.KIND:
                claim = chronology['releaseClaim']
                scope_quotes = {'yearMenu': ('Tec Toy’s Master System release menu lists August 1998 as "'
                                             + claim['yearMenuQuote'] + '" and links ' + claim['monthMenuLink'] + '.'),
                                'monthMenu': 'The August 1998 menu links the selected cartridge through ' + claim['productLink'] + '.',
                                'product': 'The linked original Brazilian Master System product is ' + claim['productQuote'] + '.'}
                for role, artifact in chronology['primaryArtifacts'].items():
                    sources.append({"url": artifact['url'], "field": "Dated original release scope",
                                    "kind": "prior-original-product-scope-review", "metadataOnly": True,
                                    "text": scope_quotes[role], "sourceSha256": artifact['rawSha256']})
            if chronology.get('kind') == black_manta.KIND:
                archive = chronology['primaryArtifacts']['manufacturerCatalog']
                sources.append({"url": archive['sourceUrl'], "field": "Dated original release scope",
                                "kind": "prior-original-product-scope-review", "metadataOnly": True,
                                "text": (black_manta.ROW + '. The earlier November 1989 Famicom launch is Kyugo’s separately '
                                         'named Ninja Cop Saizou edition, with a different stage layout and final boss.'),
                                "sourceSha256": archive['rawSha256']})
            if chronology.get('kind') == carrot_patch.KIND:
                artifacts, claim = chronology['primaryArtifacts'], chronology['releaseClaim']
                catalog = artifacts['manufacturerCatalog']
                sources.append({"url": catalog['url'], "field": "Dated original release scope",
                                "kind": "prior-original-product-scope-review", "metadataOnly": True,
                                "text": claim['northAmericanCatalogQuote'], "sourceSha256": catalog['rawSha256']})
                french = artifacts['frenchRelease']
                sources.append({"url": french['url'], "field": "Previously verified original release month",
                                "kind": "prior-original-product-scope-review", "metadataOnly": True,
                                "text": (claim['frenchReleaseQuote'] + '\n' + chronology['basis']), "factsAreParaphrases": True,
                                "sourceSha256": french['rawSha256']})
            if chronology.get('kind') == asterix.KIND:
                catalogue = chronology['primaryArtifacts']['manufacturerCatalog']
                sources.append({"url": catalogue['url'], "field": "October 1993 European release catalogue",
                                "kind": "prior-original-product-scope-review", "metadataOnly": True,
                                "text": chronology['basis'], "factsAreParaphrases": True,
                                "sourceSha256": catalogue['rawSha256']})
        supplemental, supplemental_errors = validated_supplemental_sources(game, data, box, supplemental_sources, supplemental_manifest)
        import console_selected_scope
        for passage in console_selected_scope.original_gameplay_passages(data, selected_hardware_review, sys.modules[__name__]):
            sources.append({"url": passage["sourceUrl"], "field": passage["section"], "kind": "wikipedia-gameplay",
                            "text": passage["text"], "sourceRevision": passage["sourceRevision"],
                            "sourceSha256": passage["sourceSha256"], "sectionSha256": digest(passage["text"]),
                            "rawSection": passage["rawSection"], "rawSectionSha256": passage["rawSectionSha256"],
                            "rawStart": passage["rawStart"], "rawEnd": passage["rawEnd"], **LICENSE})
        supplemental_errors, _ = scoped_supplemental_errors(supplemental_errors, supplemental, selected_hardware_review)
        for target, field in (("developer", "developer"), ("publisher", "publisher"), ("franchise", "series")):
            values, error = field_values(box.get(field, ""))
            maintained = applied_field_review(game, target, metadata_reviews) if target in {"developer", "publisher"} else None
            import console_kurokishi_credits as kurokishi
            augmented = (kurokishi.company_scope(game, data, target, box.get(field, ""), maintained, ROOT)
                         if game['id'] == kurokishi.GAME_ID and target in kurokishi.RAW_FIELDS and maintained else None)
            if not augmented:
                import console_chakan_credits as chakan
                import console_motoko_credits as motoko
                developer_case = {chakan.GAME_ID: chakan, motoko.GAME_ID: motoko}.get(game['id'])
                if developer_case and target == 'developer' and maintained:
                    augmented = developer_case.developer_scope(game, data, box, maintained, ROOT)
            if not augmented and target == 'developer' and maintained:
                import console_armorines_variants as armorines
                if game['id'] == armorines.GAME_ID:
                    augmented = armorines.field_scope(game, data, box, target, maintained, ROOT)
            if not augmented and maintained:
                import console_freekstyle_credits as freekstyle
                if game['id'] == freekstyle.GAME_ID and target in freekstyle.COMPANIES:
                    augmented = freekstyle.field_scope(game, data, box, target, maintained, ROOT)
                import console_bartman_radioactive_man as bartman
                if game['id'] == bartman.GAME_ID and target in bartman.COMPANIES:
                    augmented = bartman.field_scope(game, data, box, target, maintained, supplemental, ROOT)
                import console_transformers_prime_sources as transformers
                if game['id'] == transformers.GAME_ID and target == 'developer':
                    augmented = transformers.reviewed_developers(game, data, box, maintained, supplemental)
            if not augmented and target == 'publisher':
                import console_black_manta_release as black_manta
                augmented = black_manta.publisher_scope(game, data, box, chronology, maintained, digest)
            if not augmented and target == 'publisher' and maintained:
                import console_super_return_jedi as jedi
                if game['id'] == jedi.GAME_ID:
                    augmented = jedi.publisher_scope(game, data, box, maintained, ROOT)
            if not augmented:
                augmented = reviewed_company_display_parse(game, data, target, box.get(field, ""), values, maintained)
            if not augmented:
                augmented = primary_company_field_override(game, data, target, box.get(field, ""), values,
                    maintained, supplemental, supplemental_sources)
            if not augmented:
                augmented = original_product_company_credit(game, data, target, box.get(field, ""), values,
                    maintained, selected_hardware_review, supplemental, supplemental_sources)
            if not augmented:
                augmented = additional_platform_company_credit(game, data, target, box.get(field, ""), values,
                    maintained, supplemental, supplemental_sources)
            if augmented:
                values, _ = augmented
            if not values and not box.get(field):
                values, _ = (explicit_opening_series(game, passages) if target == "franchise"
                             else introductory_company(data, game, target, passages))
                if not values and maintained and isinstance(maintained["value"], str):
                    values = [maintained["value"]]
            if values:
                snapshot[target] = ", ".join(values)
            elif target == "franchise":
                snapshot[target] = None
        sources += [{key: value for key, value in source.items() if key != "identity"} for source in supplemental]
        errors += supplemental_errors
    reviews = game.get("metadataEnrichment", {}).get("platformReviews", [])
    if isinstance(reviews, dict):
        reviews = [reviews]
    seen = {(source["url"], source["field"], source["text"]) for source in sources}
    for prior in reviews:
        for item in prior.get("sources", []):
            url, basis, hardware = item.get("url"), item.get("basis"), item.get("platforms", [])
            if not url or not basis or not hardware or str(url).startswith("https://en.wikipedia.org/"):
                continue
            text = ("Prior reviewed release facts (paraphrases, not source quotations):\n" + basis
                    + "\nSupported release hardware: " + ", ".join(hardware))
            key = (url, "released-platform-evidence", text)
            if key in seen:
                continue
            seen.add(key)
            sources.append({"url": url, "field": "released-platform-evidence", "kind": "prior-primary-release-review",
                            "text": text, "factsAreParaphrases": True, "metadataOnly": True, "platforms": hardware,
                            "evidenceReviewFile": prior.get("reviewFile"), "checkedAt": prior.get("checkedAt"),
                            **({"sourceRevision": item["revision"]} if item.get("revision") is not None else {}),
                            **({"sourceSha256": item["sha256"]} if item.get("sha256") else {})})
    # Newly maintained positive hardware reviews live in the full ledger, not
    # in runtime records. Supply their guarded facts to the next source reviewer.
    grouped = {}
    for hardware, items in reviewed_release_proofs(game, metadata_reviews).items():
        for item in items:
            if item.get("reviewFile") not in METADATA_REVIEW_FILES:
                continue
            key = (item["sourceUrl"], item["basis"], item.get("reviewEntrySha256"))
            grouped.setdefault(key, {"proof": item, "platforms": []})["platforms"].append(hardware)
    for group in grouped.values():
        item, hardware = group["proof"], group["platforms"]
        text = ("Prior reviewed release facts (paraphrases, not source quotations):\n" + item["basis"]
                + "\nSupported release hardware: " + ", ".join(hardware))
        key = (item["sourceUrl"], "released-platform-evidence", text)
        if key in seen:
            continue
        seen.add(key)
        sources.append({"url": item["sourceUrl"], "field": "released-platform-evidence", "kind": "prior-primary-release-review",
                        "text": text, "factsAreParaphrases": True, "metadataOnly": True, "platforms": hardware,
                        "evidenceReviewFile": item["reviewFile"], "reviewEntrySha256": item["reviewEntrySha256"], "checkedAt": item.get("checkedAt"),
                        **{key: item[key] for key in ("sourceRevision", "sourceSha256") if key in item}})
    for field in ("developer", "publisher", "genres", "modes"):
        maintained = applied_field_review(game, field, metadata_reviews)
        if not maintained:
            continue
        for item in maintained["evidence"]:
            text = ("Prior reviewed " + field + " facts (paraphrases, not source quotations):\n" + (item.get("basis") or item.get("excerpt", ""))
                    + "\nSupported field value: " + json.dumps(maintained["value"], ensure_ascii=False))
            sources.append({"url": item["sourceUrl"], "field": "reviewed-" + field + "-evidence", "kind": "prior-reviewed-metadata-field",
                            "text": text, "factsAreParaphrases": True, "metadataOnly": True, "evidenceReviewFile": item["reviewFile"],
                            "reviewEntrySha256": item["reviewEntrySha256"], **{key: item[key] for key in ("sourceRevision", "sourceSha256") if key in item}})
    if data:
        scoped_hardware = selected_hardware_review.get("originalProductScopeReview")
        if scoped_hardware:
            for release in scoped_hardware["excludedReleases"]:
                text = ("Prior explicit product-scope review (paraphrases, not source quotations):\n" + release["basis"]
                        + "\nExcluded release: " + release["name"] + "; relationship: " + release["relationship"]
                        + ". Its hardware: " + ", ".join(release["platforms"])
                        + ". Original product/reissue hardware retained: " + ", ".join(scoped_hardware["effectivePlatforms"])
                        + ". This is metadata-only relationship evidence; it cannot establish original-game mechanics or modes.")
                sources.append({"url": release["sourceUrl"], "field": "separate-release-scope", "kind": "prior-original-product-scope-review",
                                "text": text, "factsAreParaphrases": True, "metadataOnly": True,
                                "evidenceReviewFile": scoped_hardware["reviewFile"], "reviewEntrySha256": scoped_hardware["reviewEntrySha256"]})
        import console_faithful_core
        sources += [console_faithful_core.source(proof) for proof in
                    console_faithful_core.reviewed(game, data, box, sys.modules[__name__], metadata_reviews)]
    variants = verified_variants(game, sources)
    if variants:
        sources.append(describe_variants(game['id'], variants))
    return {"id": game["id"], "name": game["name"], "year": game.get("year"),
            "sourceDescriptionSha256": digest(game.get("description") or ""),
            "sourceText": "\n\n".join(f"[{source['kind']}; {source['field']}; {source['url']}]\n{source['text']}" for source in sources),
            "sourceUrls": list(dict.fromkeys(source["url"] for source in sources)), "sources": sources,
            "tags": game.get("tags", []), "genres": game.get("genres", []), "developer": snapshot.get("developer"),
            "publisher": snapshot.get("publisher"), "platforms": game.get("platforms", []),
            "wikidataId": GAMEPLAY.wikidata_id(game), "sourceErrors": errors,
            "fieldSnapshot": snapshot, "originalFieldSnapshot": original_snapshot,
            **({"gameplayVariants": variants} if variants else {})}


def eligibility_research_review(game, data, document=None):
    """Bind a governed eligibility research hold without discarding play facts."""
    if document is None:
        if not ELIGIBILITY_RESEARCH_REVIEWS.is_file():
            return None
        document = json.loads(ELIGIBILITY_RESEARCH_REVIEWS.read_text())
    if document.get("version") != 1:
        raise ValueError("unsupported-console-eligibility-research-ledger-version")
    entries = [item for item in document.get("entries", []) if item.get("id") == game["id"]]
    if len(entries) != 1:
        return None
    entry = entries[0]
    if (entry.get("status") != "research-required" or not entry.get("reason")
            or not entry.get("sources") or any(not re.match(r"https?://", item.get("sourceUrl", "")) or not item.get("basis")
                                               for item in entry["sources"])):
        return None
    if entry.get("checkedAt") and str(entry["checkedAt"])[:10] > PLATFORMS.CUTOFF.isoformat():
        return None
    current = (entry.get("name") == game["name"] and entry.get("year") == game.get("year")
               and entry.get("sourceDescriptionSha256") == digest(game.get("description") or "")
               and entry.get("sourceUrl") == data.get("sourceUrl") and entry.get("sourceRevision") == data.get("lastRevisionId")
               and entry.get("sourceSha256") == data.get("revisionWikitextSha256"))
    return {**copy.deepcopy(entry), "reviewFile": "scripts/console-eligibility-research-holds.json",
            "bindingStatus": "exact-current-source" if current else "stale-current-source",
            "entrySha256": digest(json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")))}


def assess_game(game, cache_directories=DEFAULT_CACHES, *, metadata_reviews=None, supplemental_sources=None, supplemental_manifest=None):
    """Return independently checkable metadata evidence without mutating game."""
    global CORPUS
    import console_primary_product_profile as primary
    if primary.applicable(game):
        assessed = primary.assessed_sources(game, sys.modules[__name__], metadata_reviews,
                                            supplemental_sources, supplemental_manifest)
        if assessed:
            return primary.assess(game, assessed)
    result = {"gameId": game["id"], "name": game["name"], "year": game.get("year"),
              "sourceDescriptionSha256": digest(game.get("description") or ""),
              "discoveryDescriptionSha256": digest(game.get("discoveryDescription") or ""),
              "tagEvidence": [], "objectiveEvidence": [], "playFacts": [], "modes": [], "associatedFields": {}}
    result["fieldSnapshot"] = {field: copy.deepcopy(game.get(field)) for field in
        ("id", "name", "year", "developer", "publisher", "franchise", "platforms", "externalIds")}
    result["currentManualReviewSourceUrls"] = []
    data, box, errors = source_record(game, cache_directories)
    holds = []
    if game.get("consoleExclusivityReview", {}).get("status") == "not-console-exclusive":
        holds.append("proven-nonconsole-core-release")
    if data is None:
        result["quality"] = {"readyForAuthoring": False, "holds": holds + ["exact-product-source-unavailable"], "sourceErrors": errors,
                             "sourceSpecificFactCount": 0}
        return result
    passages = source_passages(data)
    selected_scoped_hardware = source_hardware_review(data, game, box, metadata_reviews,
        supplemental_sources=supplemental_sources, supplemental_manifest=supplemental_manifest)
    eligibility = eligibility_research_review(game, data)
    if eligibility:
        from console_dsi_subset_scope import KIND as DSI_SUBSET_REVIEW
        import console_dragonbone_campaign_scope as dragonbone
        result["eligibilityResearchReview"] = eligibility
        scope = selected_scoped_hardware.get('retainedConsoleEditionReview') or {}
        exact_source = eligibility['bindingStatus'] == 'exact-current-source'
        dragonbone_proof = dragonbone.supporting_proof(game, data, box,
            applied_field_review(game, 'platforms', metadata_reviews), root=ROOT, digest=digest) if dragonbone.required(game) else None
        if exact_source and scope.get('kind') == DSI_SUBSET_REVIEW:
            eligibility['resolution'] = DSI_SUBSET_REVIEW
        elif exact_source and dragonbone_proof:
            eligibility.update(resolution=dragonbone.KIND, resolutionEvidence=dragonbone_proof)
        else:
            holds.append("console-core-release-eligibility-research-required" if exact_source
                         else "eligibility-research-review-source-binding-stale")
    import console_selected_scope
    passages += console_selected_scope.original_gameplay_passages(data, selected_scoped_hardware, sys.modules[__name__])
    main_year = re.search(r"\b(?:is|was)\s+(?:an?\s+)?(19\d{2}|20\d{2})\b", passages[0]["text"][:650])
    if main_year and int(main_year[1]) != game.get("year") and not selected_scoped_hardware.get('initialReleaseChronologyReview'):
        passages = []
        holds.append("selected-release-is-not-main-article-gameplay")
    result["eligibleSourceSections"] = [{"section": passage["section"], "sectionSha256": digest(passage["text"]),
                                         "sourceKind": "wikipedia-introduction" if passage["section"] == "Introduction" else "wikipedia-gameplay",
                                         "objectiveOnly": False} for passage in passages]
    result["eligibleObjectiveSections"] = [{"section": source["field"], "sectionSha256": source["sectionSha256"],
                                            "sourceKind": source["kind"], "objectiveOnly": True}
                                           for source in objective_plot_sources(data)] if passages else []
    result["eligibleSourceSections"] += result["eligibleObjectiveSections"]
    supplemental, supplemental_errors = validated_supplemental_sources(game, data, box, supplemental_sources, supplemental_manifest)
    result["eligibleSupplementalSources"] = [source["identity"] for source in supplemental]
    from console_gameplay_variants import PROFILES, verified_variants
    if game['id'] in PROFILES:
        variants = verified_variants(game, supplemental)
        if variants:
            result["gameplayVariants"] = variants
        else:
            holds.append("original-gameplay-variants-lack-exact-source-evidence")
    result["supplementalSourceErrors"] = supplemental_errors
    for source in supplemental:
        scope = {"section": source["field"], "sectionSha256": source["sectionSha256"], "sourceKind": source["kind"],
                 "objectiveOnly": source["objectiveOnly"], "supplementalSourceId": source["supplementalSourceId"]}
        result["eligibleSourceSections"].append(scope)
        if source["objectiveOnly"]:
            result["eligibleObjectiveSections"].append(scope)
    result["eligibleInfoboxFieldHashes"] = {"Infobox video game." + field: digest(box[field]) for field in ("genre",) if box.get(field)}
    meta = {"sourceUrl": data["sourceUrl"], "sourceRevision": data["lastRevisionId"],
            "sourceSha256": data["revisionWikitextSha256"], **LICENSE}
    modes = selected_modes(data, game, box)
    allowed = {GAMEPLAY.key(tag) for rule, _ in GAMEPLAY.COMPILED_RULES for tag in rule.tags} | MODES
    all_evidence = GAMEPLAY.extract_evidence({**game, "genres": []}, passages + ([modes] if modes else []), [], allowed)
    if game['id'] == 'wikidata-Q3061334':
        # The frozen overview's side-on sprites and ring map describe Genesis.
        all_evidence = [item for item in all_evidence if not (
            item.get('tag') == '2D' and item.get('section') == 'Overview')]
    import console_bomberman_jetters_credits as bomberman_jetters
    if game['id'] == bomberman_jetters.GAME_ID:
        all_evidence = [item for item in all_evidence if not any(
            bomberman_jetters.predecessor_nonlinear(game, item, passage['text']) for passage in passages)]
    result["tagEvidence"] = [item for item in all_evidence if GAMEPLAY.key(item["tag"]) not in MODES]
    core_genre = platform_fighter_classification(game, data, box, passages)
    result["tagEvidence"] = core_classification_first(core_genre + result["tagEvidence"])
    result["modes"] = [item for item in all_evidence if GAMEPLAY.key(item["tag"]) in MODES]
    if modes and modes.get("labelScopeReview"):
        result["modeScopeReview"] = copy.deepcopy(modes["labelScopeReview"])
        for item in result["modes"]:
            item["modeScopeReview"] = copy.deepcopy(modes["labelScopeReview"])
    if not (box.get("modes") or box.get("mode")):
        result["modes"] = explicit_narrative_modes(game, passages)
    if not result["modes"]:
        maintained = applied_field_review(game, "modes", metadata_reviews)
        mode_keys = {"singleplayer": "Singleplayer", "single player": "Singleplayer", "multiplayer": "Multiplayer", "multi player": "Multiplayer", "co op": "Co-op", "cooperative": "Co-op"}
        mode_patterns = {"Singleplayer": r"\bsingle[- ]?player\b", "Multiplayer": r"\bmulti[- ]?player\b", "Co-op": r"\bco[- ]?op(?:erative)?\b"}
        raw_modes = box.get("modes") or box.get("mode") or ""
        if maintained and isinstance(maintained["value"], list):
            result["currentManualReviewSourceUrls"] += [item["sourceUrl"] for item in maintained["evidence"]]
            for label in maintained["value"]:
                tag = mode_keys.get(GAMEPLAY.key(label))
                supporting = [item for item in maintained["evidence"] if tag and tag in [mode_keys.get(GAMEPLAY.key(value)) for value in item.get("modes", item.get("tags", [item.get("tag", "")]))]]
                for item in supporting:
                    excerpt = item.get("excerpt", "")
                    if not excerpt:
                        continue
                    external = next((source for source in supplemental if not source["objectiveOnly"]
                        and source["supplementalSourceId"] == item.get("supplementalSourceId")
                        and source["url"] == item.get("sourceUrl") and source["sourceSha256"] == item.get("sourceSha256")
                        and source["manifestEntrySha256"] == item.get("manifestEntrySha256")
                        and digest(source["text"]) == (item.get("sourceTextSha256") or item.get("sectionSha256"))
                        and excerpt in source["text"]), None)
                    narrative = next((passage for passage in passages if passage["section"] == (item.get("sourceField") or item.get("section"))
                        and item.get("sourceUrl") == data["sourceUrl"] and item.get("sourceRevision") == data["lastRevisionId"]
                        and item.get("sourceSha256") == data["revisionWikitextSha256"]
                        and digest(passage["text"]) == (item.get("sourceTextSha256") or item.get("sectionSha256"))
                        and excerpt in passage["text"]), None)
                    if not (external or narrative):
                        continue
                    from console_mode_field_review import genre_label_rejection
                    non_mode = genre_label_rejection(data, raw_modes)
                    reviewed_non_mode = bool(non_mode and item.get("nonModeSourceFieldReview") == non_mode)
                    if raw_modes and not reviewed_non_mode and (item.get("modeScope") != "same-product-narrative"
                            or not re.search(mode_patterns[tag], PLATFORMS.plain_wikitext(raw_modes), re.I)):
                        # A manual source fact may establish an already-positive
                        # base mode, while a following edition-qualified mode
                        # remains scoped. It cannot overturn a contrary source.
                        continue
                    result["modes"].append({"tag": tag, **copy.deepcopy(item)})
                    break
        if result["modes"] and raw_modes:
            result["modeScopeReview"] = {"status": "individually-reviewed-positive-base-labels", "selectedFieldSha256": digest(raw_modes),
                "definition": "Only exact own-narrative or approved-product mode proofs are global labels. Other qualified infobox claims remain scoped and are not inferred as available modes."}
    maintained_modes = applied_field_review(game, "modes", metadata_reviews)
    import console_f1_sensation_release as f1_sensation
    is_f1_sensation = game.get('id') == f1_sensation.GAME_ID
    if is_f1_sensation:
        verified_modes = f1_sensation.singleplayer_review(game, data, box, selected_scoped_hardware,
                                                        maintained_modes, digest)
        if verified_modes:
            result['modes'] = [item for item in result['modes'] if item['tag'] == 'Singleplayer']
            result['originalPlayerCountReview'] = copy.deepcopy(verified_modes)
        else:
            holds.append('original-nes-player-count-conflict')
    import console_castleween_modes as castleween_modes
    if game.get('id') == castleween_modes.GAME_ID:
        verified_modes = castleween_modes.replay(game, data, box, maintained_modes, root=ROOT, digest=digest)
        if verified_modes:
            result['modes'] = [item for item in result['modes'] if item['tag'] == 'Singleplayer']
            result['originalPlayerCountReview'] = copy.deepcopy(verified_modes)
        else:
            holds.append('castleween-original-player-count-not-reproduced')
    import console_tengai_makyo_ii as tengai_ii
    if game.get('id') == tengai_ii.GAME_ID:
        verified_modes = tengai_ii.modes_scope(game, data, box, maintained_modes, selected_scoped_hardware, ROOT, digest)
        if verified_modes:
            result['modes'] = [item for item in result['modes'] if item['tag'] == 'Singleplayer']
            result['originalPlayerCountReview'] = copy.deepcopy(verified_modes)
        else:
            holds.append('tengai-ii-original-player-count-not-reproduced')
    additions = reviewed_cooperative_mode_augmentation(data, box, passages, maintained_modes, result["modes"])
    if additions:
        result["modes"] += additions
        result["currentManualReviewSourceUrls"] += [item["sourceUrl"] for item in additions]
    from console_attack_titan_original import mode_evidence as titan_mode_evidence
    wireless_mode = (official_ds_wireless_mode(game, result['modes'], supplemental)
                     or official_psp_wireless_mode(game, result['modes'], supplemental)
                     or titan_mode_evidence(game, result['modes'], supplemental))
    if wireless_mode:
        result['modes'].append(wireless_mode)
    import console_sitio_release as sitio
    if game.get('id') == sitio.GAME_ID:
        alternating = sitio.mode_evidence(game, box, result['modes'], supplemental)
        if alternating:
            result['modes'].append(alternating)
        else:
            holds.append('original-master-system-player-count-unresolved')
    from console_gameplay_variants import (BUBBLE_BOBBLE_PART_2, SMUGGLERS_RUN, YELLOW_AVENGER,
                                          bubble_bobble_nes_multiplayer, rodea_wii_multiplayer, smugglers_playstation_multiplayer,
                                          tak_multiplayer, variant_multiplayer, transformers_prime_multiplayer,
                                          yellow_avenger_multiplayer)
    if game.get('id') == BUBBLE_BOBBLE_PART_2:
        two_player = next((mode for source in supplemental
                           if (mode := bubble_bobble_nes_multiplayer(game, source))), None)
        if two_player and [item['tag'] for item in result['modes']] == ['Singleplayer']:
            result['modes'].append(two_player)
        else:
            holds.append('original-bubble-bobble-nes-two-player-unresolved')
    if game.get('id') == SMUGGLERS_RUN:
        two_player = smugglers_playstation_multiplayer(game, supplemental)
        if two_player and {item['tag'] for item in result['modes']} == {'Singleplayer', 'Multiplayer'}:
            result['modes'] = [two_player if item['tag'] == 'Multiplayer' else item for item in result['modes']]
        else:
            holds.append('original-smugglers-run-player-count-unresolved')
    if game.get('id') == YELLOW_AVENGER:
        two_player = yellow_avenger_multiplayer(game, supplemental)
        if two_player and {item['tag'] for item in result['modes']} == {'Singleplayer', 'Multiplayer'}:
            result['modes'] = [two_player if item['tag'] == 'Multiplayer' else item for item in result['modes']]
        else:
            holds.append('original-yellow-avenger-psp-multiplayer-unresolved')
    from console_licensed_print_variants import (ARAGORN, DRAGON, ORIGINAL_MODE_PROOFS, TERMINATOR, aragorn_multiplayer,
                                                 dragon_multiplayer, original_booklet_modes, terminator_gba_multiplayer)
    if game.get('id') == TERMINATOR:
        multiplayer = terminator_gba_multiplayer(game, supplemental)
        if multiplayer and [item['tag'] for item in result['modes']] == ['Singleplayer']:
            result['modes'].append(multiplayer)
        else:
            holds.append('original-terminator-3-gba-link-modes-unresolved')
    if game.get('id') == ARAGORN:
        multiplayer = aragorn_multiplayer(game, supplemental)
        if multiplayer and [item['tag'] for item in result['modes']] == ['Singleplayer']:
            result['modes'].append(multiplayer)
        else:
            holds.append('original-aragorn-gandalf-coop-platforms-unresolved')
    if game.get('id') == DRAGON:
        multiplayer = dragon_multiplayer(game, supplemental)
        if multiplayer and {item['tag'] for item in result['modes']} == {'Singleplayer', 'Multiplayer'}:
            result['modes'] = [item for item in result['modes'] if item['tag'] != 'Multiplayer'] + multiplayer
        else:
            holds.append('original-dragon-multiplayer-platforms-unresolved')
    if game.get('id') in ORIGINAL_MODE_PROOFS:
        multiplayer = original_booklet_modes(game, supplemental)
        if multiplayer and 'Singleplayer' in {item['tag'] for item in result['modes']}:
            result['modes'] = [item for item in result['modes'] if item['tag'] != 'Multiplayer'] + multiplayer
        else:
            holds.append('original-booklet-multiplayer-platforms-unresolved')
    import console_moonwalker_home as moonwalker
    if game.get('id') == moonwalker.GAME_ID:
        multiplayer = moonwalker.scoped_multiplayer(game, supplemental)
        if multiplayer and [item['tag'] for item in result['modes']] == ['Singleplayer']:
            result['modes'].append(multiplayer)
        else:
            holds.append('original-moonwalker-console-player-counts-unresolved')
    from console_transformers_prime_sources import GAME_ID as transformers_id
    if game.get('id') == transformers_id:
        multiplayer = transformers_prime_multiplayer(game, supplemental)
        if multiplayer and {item['tag'] for item in result['modes']} == {'Singleplayer', 'Multiplayer'}:
            result['modes'] = [multiplayer if item['tag'] == 'Multiplayer' else item for item in result['modes']]
        else:
            holds.append('original-transformers-prime-multiplayer-platforms-unresolved')
    from console_rodea_variants import GAME_ID as rodea_id
    if game.get('id') == rodea_id:
        multiplayer = rodea_wii_multiplayer(game, supplemental)
        if multiplayer and [item['tag'] for item in result['modes']] == ['Singleplayer']:
            result['modes'].append(multiplayer)
        else:
            holds.append('original-rodea-wii-multiplayer-unresolved')
    from console_tak_variants import HOME_MODES as tak_home_modes
    if game.get('id') in tak_home_modes:
        multiplayer = tak_multiplayer(game, supplemental)
        if multiplayer and {item['tag'] for item in result['modes']} == {'Singleplayer', 'Multiplayer'}:
            result['modes'] = [multiplayer if item['tag'] == 'Multiplayer' else item for item in result['modes']]
        else:
            holds.append('original-tak-multiplayer-platforms-unresolved')
    from console_thq_adaptations import MODES as thq_modes
    from console_licensed_adaptations import MODES as licensed_modes
    if game.get('id') in thq_modes or game.get('id') in licensed_modes:
        multiplayer = variant_multiplayer(game, supplemental)
        if multiplayer and {item['tag'] for item in result['modes']} == {'Singleplayer', 'Multiplayer'}:
            result['modes'] = [item for item in result['modes'] if item['tag'] != 'Multiplayer'] + multiplayer
        else:
            holds.append('original-thq-multiplayer-platforms-unresolved' if game['id'] in thq_modes
                         else 'original-licensed-edition-multiplayer-platforms-unresolved')
    from console_ferrari_flintstones_variants import MODES as ferrari_flintstones_modes
    if game.get('id') in ferrari_flintstones_modes:
        multiplayer = variant_multiplayer(game, supplemental)
        if multiplayer and 'Singleplayer' in {item['tag'] for item in result['modes']}:
            result['modes'] = [item for item in result['modes'] if item['tag'] != 'Multiplayer'] + multiplayer
        else:
            holds.append('original-ferrari-flintstones-player-scope-unresolved')
    import console_kawasaki_modes as kawasaki
    if game.get('id') == kawasaki.GAME_ID:
        multiplayer = kawasaki.reviewed_modes(game, box, result['modes'], supplemental)
        if multiplayer:
            result['modes'].extend(multiplayer)
        else:
            holds.append('original-kawasaki-player-count-unresolved')
    import console_fu_un_bakumatsu as bakumatsu
    if game.get('id') == bakumatsu.GAME_ID:
        sony = next((source for source in supplemental if source['url'] == bakumatsu.PS3_URL), {})
        edition_mode = bakumatsu.mode_evidence(game, data, box, maintained_modes, sony, ROOT, digest)
        if edition_mode:
            result['modes'].append(edition_mode)
        else:
            holds.append('bakumatsu-edition-player-count-unresolved')
    all_evidence += [item for item in result["modes"] if item not in all_evidence]
    result["objectiveEvidence"], result["playFacts"] = objective_facts(game, passages)
    result["sourceIdentity"] = {"wikidata": data["wikidataId"], "pageId": data.get("pageId"),
                                "sourceUrl": data["sourceUrl"], "sourceRevision": data["lastRevisionId"],
                                "revisionWikitextSha256": data["revisionWikitextSha256"],
                                "productSelection": data["qualityProductSelection"]}
    result["sourceHardwareReview"] = selected_scoped_hardware
    import console_faithful_core
    faithful = console_faithful_core.reviewed(game, data, box, sys.modules[__name__], metadata_reviews)
    if faithful:
        result["faithfulCoreReleaseReviews"] = faithful
    maintained_hardware = applied_field_review(game, "platforms", metadata_reviews)
    expected_faithful = [proof for proof in (maintained_hardware or {}).get("evidence", [])
                        if proof.get("kind") in {"faithful-core-release-review", "selected-wikipedia-faithful-core-review"}]
    if len(faithful) != len(expected_faithful):
        holds.append("faithful-core-release-proof-not-reproduced")
    result["supplementalSourceErrors"], result["metadataOnlyScopedSourceDiagnostics"] = scoped_supplemental_errors(
        supplemental_errors, supplemental, result["sourceHardwareReview"])
    holds += result["sourceHardwareReview"]["holds"]
    original_scope = result["sourceHardwareReview"].get("originalProductScopeReview")
    if original_scope:
        result["currentManualReviewSourceUrls"] += [item["sourceUrl"] for item in original_scope["originalSources"] + original_scope["excludedReleases"]]
    for field, aliases in (("developer", ("developer",)), ("publisher", ("publisher",)),
                           ("franchise", ("series",)), ("genre", ("genre",))):
        raw_field = next((box[name] for name in aliases if box.get(name)), "")
        values, error = field_values(raw_field) if raw_field else ([], "not-established")
        field_proof = []
        maintained = applied_field_review(game, "genres" if field == "genre" else field, metadata_reviews) if field != "franchise" else None
        if maintained:
            result["currentManualReviewSourceUrls"] += [item["sourceUrl"] for item in maintained["evidence"]]
        import console_mercenary_force_credits as mercenary_force
        import console_godzilla_game_gear_credits as godzilla_game_gear
        import console_spirou_robot_invasion as spirou
        import console_kurokishi_credits as kurokishi
        import console_yakochu_sources as yakochu
        import console_motoko_credits as motoko
        import console_chakan_credits as chakan
        import console_armorines_variants as armorines
        import console_freekstyle_credits as freekstyle
        import console_bartman_radioactive_man as bartman
        import console_super_return_jedi as jedi
        import console_transformers_prime_sources as transformers
        import console_power_blade_2_credits as power_blade
        import console_thq_adaptations as thq
        import console_licensed_adaptations as licensed
        import console_licensed_original_variants as licensed_original
        import console_licensed_print_variants as licensed_print
        import console_beckham_soccer as beckham
        import console_wrestlemania_dual_mode as wrestlemania
        if game['id'] == kurokishi.GAME_ID and field in kurokishi.RAW_FIELDS and maintained:
            credits = kurokishi.company_scope(game, data, field, raw_field, maintained, ROOT)
            if credits:
                values, field_proof = credits
            else:
                holds.append(f'maintained-kurokishi-{field}-credit-not-reproduced')
        elif game['id'] == spirou.GAME_ID and field == 'publisher' and maintained:
            credits = spirou.publisher_scope(game, data, box, maintained, ROOT)
            if credits:
                values, field_proof = credits
            else:
                holds.append('maintained-spirou-publisher-credit-not-reproduced')
        elif game['id'] == yakochu.GAME_ID and field == 'publisher' and maintained:
            credits = yakochu.publisher_scope(game, data, box, maintained, ROOT,
                                              extract_supplemental_html, extract_supplemental_pdf)
            if credits:
                values, field_proof = credits
            else:
                holds.append('maintained-yakochu-publisher-credit-not-reproduced')
        elif game['id'] == motoko.GAME_ID and field == 'developer' and maintained:
            credits = motoko.developer_scope(game, data, box, maintained, ROOT)
            if credits:
                values, field_proof = credits
            else:
                holds.append('maintained-motoko-joint-development-not-reproduced')
        elif game['id'] == chakan.GAME_ID and field == 'developer' and maintained:
            credits = chakan.developer_scope(game, data, box, maintained, ROOT)
            if credits:
                values, field_proof = credits
            else:
                holds.append('maintained-chakan-developer-credits-not-reproduced')
        elif game['id'] == armorines.GAME_ID and field in armorines.VALUES and maintained:
            credits = armorines.field_scope(game, data, box, field, maintained, ROOT)
            if credits:
                values, field_proof = credits
            else:
                holds.append(f'maintained-armorines-{field}-scope-not-reproduced')
        elif game['id'] == freekstyle.GAME_ID and field in freekstyle.COMPANIES and maintained:
            credits = freekstyle.field_scope(game, data, box, field, maintained, ROOT)
            if credits:
                values, field_proof = credits
            else:
                holds.append(f'maintained-freekstyle-{field}-scope-not-reproduced')
        elif game['id'] == jedi.GAME_ID and field == 'publisher' and maintained:
            credits = jedi.publisher_scope(game, data, box, maintained, ROOT)
            if credits:
                values, field_proof = credits
            else:
                holds.append('maintained-jedi-publisher-scope-not-reproduced')
        elif game['id'] == bartman.GAME_ID and field in bartman.COMPANIES and maintained:
            credits = bartman.field_scope(game, data, box, field, maintained, supplemental, ROOT)
            if credits:
                values, field_proof = credits
            else:
                holds.append(f'maintained-bartman-{field}-roles-not-reproduced')
        elif game['id'] == transformers.GAME_ID and field == 'developer' and maintained:
            credits = transformers.reviewed_developers(game, data, box, maintained, supplemental)
            if credits:
                values, field_proof = credits
            else:
                holds.append('maintained-transformers-prime-developer-roles-not-reproduced')
        elif game['id'] == thq.ATLANTIS and field == 'developer':
            credits = thq.atlantis_developer_credit(game, data, box, maintained, ROOT, digest)
            if credits:
                values, field_proof = credits
            else:
                holds.append('original-atlantis-developer-roles-unresolved')
        elif game['id'] == licensed_original.JET_FUSION and field == 'developer':
            credits = licensed_original.developer_scope(game, data, field, raw_field, values, maintained, root=ROOT)
            if credits:
                values, field_proof = credits
            else:
                holds.append('original-jet-fusion-developer-roles-unresolved')
        elif game['id'] == wrestlemania.GAME_ID and field == 'developer':
            credits = wrestlemania.developer_scope(game, data, field, raw_field, values, maintained, root=ROOT)
            if credits:
                values, field_proof = credits
            else:
                holds.append('original-wrestlemania-2000-developer-roles-unresolved')
        elif game['id'] in {licensed_original.ROBOCOP, licensed_print.ROCKY_BULLWINKLE} and field == 'publisher':
            reviewer = licensed_original if game['id'] == licensed_original.ROBOCOP else licensed_print
            credits = reviewer.publisher_scope(game, data, field, raw_field, values, maintained, root=ROOT)
            if credits:
                values, field_proof = credits
            else:
                holds.append('original-robocop-game-boy-publisher-unresolved' if game['id'] == licensed_original.ROBOCOP
                             else 'original-rocky-bullwinkle-platform-publishers-unresolved')
        elif game['id'] == beckham.GAME_ID and field in beckham.FIELDS:
            credits = beckham.company_scope(game, data, field, raw_field, values, maintained, root=ROOT)
            if credits:
                values, field_proof = credits
            else:
                holds.append(f'original-david-beckham-soccer-{field}-roles-unresolved')
        elif game['id'] == licensed.MR_NUTZ and field == 'publisher':
            credits = licensed.publisher_scope(game, data, field, raw_field, values, maintained, root=ROOT)
            if credits:
                values, field_proof = credits
            else:
                holds.append('original-mr-nutz-regional-publishers-unresolved')
        elif game['id'] in licensed.DEVELOPMENT and field == 'developer':
            credits = licensed.developer_scope(game, data, field, raw_field, values, maintained, root=ROOT)
            if credits:
                values, field_proof = credits
            else:
                holds.append('original-licensed-edition-developer-roles-unresolved')
        elif game['id'] == godzilla_game_gear.GAME_ID and field == 'developer' and maintained:
            credits = [item for item in maintained['evidence'] if item.get('kind') == godzilla_game_gear.KIND]
            if len(credits) == 1 and godzilla_game_gear.replay(game, data, raw_field, credits[0], ROOT):
                values, field_proof, error = godzilla_game_gear.COMPANIES, credits, None
                result['currentManualReviewSourceUrls'].append(godzilla_game_gear.RELEASE_URL)
            else:
                holds.append('maintained-godzilla-game-gear-development-not-reproduced')
        elif game['id'] == mercenary_force.GAME_ID and field in mercenary_force.COMPANIES and maintained:
            credits = [item for item in maintained['evidence'] if item.get('kind') == mercenary_force.KIND]
            if len(credits) == 1 and mercenary_force.replay(game, data, field, raw_field, credits[0], root=ROOT):
                values, field_proof, error = mercenary_force.COMPANIES[field], credits, None
            else:
                holds.append(f'maintained-{field}-credits-not-reproduced')
        elif game['id'] == power_blade.GAME_ID and field == 'developer' and maintained:
            credits = [item for item in maintained['evidence'] if item.get('kind') == power_blade.KIND]
            if len(credits) == 1 and power_blade.replay(game, data, raw_field, credits[0], ROOT, extract_supplemental_pdf):
                values, field_proof, error = power_blade.COMPANIES, credits, None
            else:
                holds.append('maintained-power-blade-2-programming-credit-not-reproduced')
        elif not values and not raw_field:
            values, field_proof = (explicit_opening_series(game, passages) if field == "franchise"
                                   else introductory_company(data, game, field, passages))
            if not values and maintained and maintained['value'] is not None:
                from console_contemporary_genre import KIND, supporting_proof
                if field == "genre" and any(item.get('kind') == KIND for item in maintained['evidence']):
                    retained = supporting_proof(game, data, box, maintained, ROOT)
                    if retained:
                        values, field_proof = retained['genres'], [retained]
                    else:
                        holds.append('maintained-contemporary-genre-not-reproduced')
                else:
                    values = maintained["value"] if isinstance(maintained["value"], list) else [maintained["value"]]
                    field_proof = maintained["evidence"]
            if values:
                error = None
        elif values and maintained and field == "genre":
            from console_contemporary_genre import FAMICOM_KIND, supporting_proof
            if any(item.get('kind') == FAMICOM_KIND for item in maintained['evidence']):
                exact_genre = supporting_proof(game, data, box, maintained, ROOT)
                if exact_genre:
                    values, field_proof = exact_genre['genres'], [exact_genre]
                else:
                    holds.append('maintained-original-genre-card-not-reproduced')
            scoped = original_product_genre_credit(game,data,raw_field,values,maintained,result["sourceHardwareReview"],supplemental_sources)
            if scoped:
                values,field_proof=scoped
            elif any(item.get("kind")=="original-product-genre-scope-review" for item in maintained["evidence"]):
                holds.append("maintained-genre-scope-not-reproduced")
        elif values and maintained and field in {"developer", "publisher"}:
            augmented = reviewed_company_display_parse(game, data, field, raw_field, values, maintained)
            if not augmented and field == 'publisher':
                import console_black_manta_release as black_manta
                augmented = black_manta.publisher_scope(game, data, box,
                    selected_scoped_hardware.get('initialReleaseChronologyReview'), maintained, digest)
            if not augmented:
                augmented = primary_company_field_override(game, data, field, raw_field, values, maintained, supplemental, supplemental_sources)
            if not augmented:
                augmented = original_product_company_credit(game, data, field, raw_field, values, maintained,
                    result["sourceHardwareReview"], supplemental, supplemental_sources)
            if not augmented:
                augmented = additional_platform_company_credit(game, data, field, raw_field, values, maintained, supplemental, supplemental_sources)
            if augmented:
                values, field_proof = augmented
            elif GAMEPLAY.key(", ".join(values)) != GAMEPLAY.key(maintained["value"]):
                holds.append("maintained-" + field + "-contradicts-selected-source")
        if values:
            if not field_proof:
                text = "\n".join(values)
                field_passage = {**meta, "section": f"Infobox video game.{aliases[0]}", "text": text}
                item = proof(field_passage, 0, len(text), "explicit-exact-product-infobox-field")
                item["fieldSha256"] = digest(raw_field)
                field_proof = [item]
        result["associatedFields"][field] = {"values": values, "evidence": field_proof,
                                              "status": "established" if values else error}
        if not values and field in {"developer", "publisher"}:
            holds.append(f"{field}-not-established")
        if field == "franchise" and error not in {None, "not-established"}:
            holds.append("franchise-ambiguous-source-field")
    if result["associatedFields"]["genre"]["status"] != "established":
        classifications = [item for item in result["tagEvidence"]
                           if item.get("basis", "").split(":")[-1] in GAMEPLAY.GENRE_RULES]
        if classifications:
            result["associatedFields"]["genre"] = {"values": list(dict.fromkeys(item["tag"] for item in classifications)),
                                                       "evidence": classifications, "status": "established",
                                                       "definition": "Explicit own-game source classification mapped to the shared taxonomy; not inferred from title or actions."}
        else:
            holds.append("genre-not-established")
    if core_genre:
        genre = result["associatedFields"]["genre"]
        genre["values"] = ["Platform Fighter"] + [value for value in genre["values"]
                                                   if GAMEPLAY.key(value) != "platform fighter"]
        genre["evidence"] = [core_genre[0]] + genre["evidence"]
        genre["status"] = "established"
        genre["definition"] = "Explicit selected-field or exact own-title platform-fighter classification; its taxonomy parents retain the same source proof."
        holds = [hold for hold in holds if hold != "genre-not-established"]
    specific = [item for item in result["tagEvidence"] if GAMEPLAY.key(item["tag"]) not in GAMEPLAY.GENERAL]
    specific_rules = {item["basis"] for item in specific}
    if not result["objectiveEvidence"]:
        holds.append("concrete-player-objective-not-established")
    if not specific and not result["playFacts"]:
        holds.append("specific-gameplay-not-established")
    if not result["modes"]:
        holds.append("explicit-product-modes-not-established")
    for field in ("developer", "publisher", "franchise"):
        info = result["associatedFields"].get(field, {})
        if info.get("status") == "established" and info.get("values"):
            result["fieldSnapshot"][field] = ", ".join(info["values"])
        elif field == "franchise":
            result["fieldSnapshot"][field] = None
    result["currentManualReviewSourceUrls"] = list(dict.fromkeys(result["currentManualReviewSourceUrls"] +
        [item["sourceUrl"] for values in reviewed_release_proofs(game, metadata_reviews).values() for item in values
         if item.get("reviewFile") in METADATA_REVIEW_FILES]))
    result["supportedTags"] = list(dict.fromkeys(item["tag"] for item in all_evidence))
    result["quality"] = {"readyForAuthoring": not holds, "holds": holds,
                         "sourceSpecificFactCount": len(specific_rules) + len(result["playFacts"]),
                         "sourceSpecificTagFactCount": len(specific_rules),
                         "objectiveFactCount": len(result["objectiveEvidence"]),
                         "explicitModeCount": len(result["modes"]), "sourceErrors": errors,
                         "definition": "At least one concrete own-player objective/action and a specific play fact, explicit product modes, and source-backed developer/publisher. No fixed tag-count target; simple games can satisfy this with few precise facts. Franchise may remain not-established."}
    return result


def assess_games(games, cache_directories=DEFAULT_CACHES, *, metadata_reviews=None, supplemental_sources=None, supplemental_manifest=None):
    entries = [assess_game(game, cache_directories, metadata_reviews=metadata_reviews, supplemental_sources=supplemental_sources, supplemental_manifest=supplemental_manifest) for game in games]
    holds = Counter(hold for entry in entries for hold in entry["quality"]["holds"])
    return {"version": 1, "definition": __doc__, "entries": entries,
            "audit": {"assessedGames": len(entries), "readyForAuthoring": sum(entry["quality"]["readyForAuthoring"] for entry in entries),
                      "holdCounts": dict(holds)}}


def merge_validated_review(entry, review, review_input):
    """Attach a frozen structured review after independently rechecking proof.

    Model review resolves objective/tag phrase gaps, never identity, product
    mode or associated-field holds. The original review input must be supplied:
    hashes prevent a review from silently following a changed source snapshot.
    """
    global TAG_VOCABULARY
    result = copy.deepcopy(entry)
    if TAG_VOCABULARY is None:
        path = ROOT / ".cache/console-expansion-3/baseline/games.json.gz"
        if not path.exists():
            path = ROOT / "dist/data/games.json.gz"
        TAG_VOCABULARY = {tag for game in GAMEPLAY.read_catalog(path) for tag in game.get("tags", [])}
    expected_hash = digest(json.dumps(review_input, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    if (review.get("id") != entry["gameId"] or review_input.get("id") != entry["gameId"]
            or review.get("name") != entry["name"] or review_input.get("name") != entry["name"]
            or review.get("year") != entry.get("year") or review_input.get("year") != entry.get("year")
            or review.get("sourceDescriptionSha256") != entry["sourceDescriptionSha256"]
            or review_input.get("sourceDescriptionSha256") != entry["sourceDescriptionSha256"]
            or review.get("generation", {}).get("sourceInputHash") != expected_hash):
        raise ValueError("review-identity-or-frozen-input-mismatch")
    if review.get("status") != "ready" or review.get("concerns"):
        if entry.get("fieldSnapshot") is not None and entry["fieldSnapshot"] != review_input.get("fieldSnapshot"):
            raise ValueError("research-review-current-field-snapshot-changed")
        frozen_urls = {source.get("url") for source in review_input.get("sources", [])}
        if any(url not in frozen_urls for url in entry.get("currentManualReviewSourceUrls", [])):
            raise ValueError("research-review-missing-current-explicit-metadata-sources")
        current_scopes = {(item["section"], item.get("sourceKind"), item["sectionSha256"])
                          for item in entry.get("eligibleSourceSections", [])}
        frozen_scopes = {(item["field"], item.get("kind"), digest(item.get("text", "")))
                         for item in review_input.get("sources", []) if item.get("kind") in
                         {"wikipedia-introduction", "wikipedia-gameplay", "wikipedia-plot"} or str(item.get("kind", "")).startswith("supplemental-")}
        if current_scopes and frozen_scopes - current_scopes:
            raise ValueError("research-review-current-eligible-source-scope-changed")
        result["reviewedGameplay"] = {"status": "needs_research", "concerns": review.get("concerns", []),
                                      "generation": review.get("generation", {})}
        result["quality"]["readyForAuthoring"] = False
        result["quality"]["holds"] = list(dict.fromkeys(result["quality"]["holds"] + ["structured-review-needs-research"]))
        return result
    root_hash = entry.get("sourceIdentity", {}).get("revisionWikitextSha256")
    if variants := entry.get("gameplayVariants"):
        from console_gameplay_variants import scoped_objective
        if variants != review_input.get("gameplayVariants") or not scoped_objective(entry["gameId"], review.get("objective") or ""):
            raise ValueError("review-objective-does-not-distinguish-the-verified-gameplay-variants")
    proofs = [review.get("objectiveEvidence")] + review.get("tagEvidence", [])
    if not review.get("objective") or not proofs[0] or len(proofs) < 2:
        raise ValueError("ready-review-lacks-objective-or-specific-facts")
    bound_proofs, ignored_broad = [], []
    for index, item in enumerate(proofs):
        if not item.get("excerptVerified"):
            raise ValueError("review-proof-does-not-match-frozen-product-source")
        needle = re.sub(r"\s+", " ", html.unescape(item.get("excerpt", ""))).strip()
        matches = [source for source in review_input["sources"]
                   if source.get("url") == item.get("sourceUrl") and source.get("field") == item.get("sourceField")
                   and source.get("kind") == item.get("sourceKind")
                   and digest(source.get("text", "")) == item.get("sourceTextSha256")
                   and needle and needle in re.sub(r"\s+", " ", html.unescape(source.get("text", ""))).strip()]
        if not matches or (index == 0 and "infobox" in str(item.get("sourceKind", "")).casefold()):
            raise ValueError("review-excerpt-is-not-in-its-frozen-eligible-source")
        matched_source = matches[0]
        supplemental_id = matched_source.get("supplementalSourceId")
        approved_supplement = None
        if supplemental_id:
            eligible = [source for source in entry.get("eligibleSupplementalSources", [])
                        if source.get("sourceId") == supplemental_id and source.get("sourceUrl") == item.get("sourceUrl")
                        and source.get("rawSha256") == item.get("sourceSha256") and source.get("textSha256") == item.get("sourceTextSha256")
                        and source.get("sourceKind") == item.get("sourceKind") and source.get("manifestEntrySha256") == matched_source.get("manifestEntrySha256")
                        and source.get("objectiveOnly") == bool(matched_source.get("objectiveOnly"))]
            if len(eligible) != 1:
                raise ValueError("review-supplemental-proof-is-not-in-approved-exact-product-allowlist")
            approved_supplement = eligible[0]
            approved_scope = set(approved_supplement.get("platformScope", []))
            frozen_scope = matched_source.get("platformScope")
            coverage = sys.modules.get("console_coverage") or load_module("console_quality_hardware_coverage", "console_coverage.py")
            current_scope = set(coverage.classify_platforms(entry.get("fieldSnapshot", {}).get("platforms"))["consolePlatforms"])
            if frozen_scope is not None and set(frozen_scope) != approved_scope:
                raise ValueError("review-supplemental-platform-scope-changed")
            if approved_scope and approved_scope < current_scope and (frozen_scope is None or not matched_source.get("reviewedScopeBasis")):
                raise ValueError("review-supplemental-partial-platform-scope-missing-from-frozen-input")
        elif item.get("sourceSha256") != root_hash:
            raise ValueError("review-proof-does-not-match-frozen-product-source")
        if matches[0].get("objectiveOnly"):
            if index:
                raise ValueError("review-gameplay-tag-cannot-use-objective-only-plot")
            if not any(section.get("section") == item.get("sourceField") and section.get("sectionSha256") == item.get("sourceTextSha256")
                       and section.get("sourceKind") == item.get("sourceKind") and section.get("objectiveOnly") is True
                       for section in entry.get("eligibleObjectiveSections", [])):
                raise ValueError("review-objective-is-not-in-current-eligible-plot-scope")
        if index and ("infobox" in str(item.get("sourceKind", "")).casefold()
                      and item.get("sourceField") != "Infobox video game.genre"):
            raise ValueError("review-gameplay-tag-cannot-use-unrelated-metadata-field")
        if "infobox" in str(item.get("sourceKind", "")).casefold():
            if entry.get("eligibleInfoboxFieldHashes", {}).get(item.get("sourceField")) != item.get("sourceTextSha256"):
                raise ValueError("review-metadata-proof-is-not-in-selected-product-infobox")
        elif not matches[0].get("objectiveOnly") and not any(section.get("section") == item.get("sourceField")
                and section.get("sectionSha256") == item.get("sourceTextSha256") and section.get("sourceKind") == item.get("sourceKind")
                and not section.get("objectiveOnly") for section in entry.get("eligibleSourceSections", [])):
            raise ValueError("review-gameplay-proof-is-not-in-current-eligible-product-scope")
        if index and item.get("tag") not in TAG_VOCABULARY:
            raise ValueError("review-gameplay-tag-is-not-specific")
        bound = {**item, **{key: matched_source[key] for key in ("sourceRevision", "sourceSha256", "sourceLicense", "licenseUrl", "sourceAcquisitionId", "supplementalSourceId", "manifestEntrySha256", "sourceArtifactKind", "platformScope", "reviewedScopeBasis") if key in matched_source}}
        if matched_source["field"].startswith("Selected original gameplay: "):
            # The independent audit replays the excerpt within the approved
            # slice of a section that compares different releases.
            text = matched_source["text"]
            match = re.search(r"\s+".join(re.escape(word) for word in item["excerpt"].split()), text)
            if not match:
                raise ValueError("review-selected-original-gameplay-excerpt-lacks-literal-offset")
            bound.update(excerpt=match[0], matchStart=match.start(), matchEnd=match.end())
        if supplemental_id:
            bound.pop("sourceRevision", None)
            bound["platformScope"] = copy.deepcopy(approved_supplement.get("platformScope", []))
            bound["reviewedScopeBasis"] = approved_supplement.get("reviewedScopeBasis", "")
        if index and GAMEPLAY.key(item.get("tag", "")) in GAMEPLAY.GENERAL:
            ignored_broad.append({**bound, "reason": "Broad annotations do not satisfy the required specific gameplay proof."})
        else:
            bound_proofs.append(bound)
    if len(bound_proofs) < 2:
        raise ValueError("ready-review-lacks-objective-or-specific-facts")
    result["reviewedGameplay"] = {"status": "ready", **{key: review[key] for key in ("objective", "generation", "reviewedAt") if key in review},
                                  "objectiveEvidence": bound_proofs[0], "tagEvidence": bound_proofs[1:],
                                  "ignoredBroadAnnotations": ignored_broad}
    result["objective"] = review["objective"]
    def normalized_proof(item):
        return {**item, "section": item["sourceField"], "sectionSha256": item["sourceTextSha256"],
                "basis": "validated-structured-source-review", "reviewJobId": review["generation"].get("jobId")}
    # Regex snippets can describe setup or secondary features. Retain their
    # research history, but make the reviewed core activity authoritative.
    result.setdefault("automaticObjectiveEvidence", copy.deepcopy(result.get("objectiveEvidence", [])))
    result["objectiveEvidence"] = [normalized_proof(bound_proofs[0])]
    reviewed_tags = [normalized_proof(item) for item in bound_proofs[1:]]
    reviewed_keys = {GAMEPLAY.key(item["tag"]) for item in reviewed_tags}
    core_tags = [item for item in result["tagEvidence"] if item.get("sourceClassification") == "Platform Fighter"]
    result["tagEvidence"] = core_classification_first(core_tags + reviewed_tags + [item for item in result["tagEvidence"]
                                            if GAMEPLAY.key(item["tag"]) not in reviewed_keys])
    # Show reviewed core mechanics before secondary automatic annotations.
    result["supportedTags"] = list(dict.fromkeys(item["tag"] for item in result["tagEvidence"] + result.get("modes", [])))
    result["quality"]["holds"] = [hold for hold in result["quality"]["holds"]
                                  if hold not in {"concrete-player-objective-not-established", "specific-gameplay-not-established"}]
    result["quality"]["readyForAuthoring"] = not result["quality"]["holds"]
    result["quality"]["structuredReviewSpecificFactCount"] = len(bound_proofs) - 1
    result["quality"]["objectiveFactCount"] = len(result["objectiveEvidence"])
    result["quality"]["sourceSpecificTagFactCount"] = len(result["tagEvidence"])
    result["quality"]["sourceSpecificFactCount"] = max(result["quality"]["sourceSpecificFactCount"], len(bound_proofs) - 1)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--baseline", type=Path, help="Exclude exact existing IDs from candidate input")
    parser.add_argument("--cache", action="append", type=Path)
    parser.add_argument("--review-input", type=Path, help="Also write exact factual reviewer sources as JSONL")
    parser.add_argument("--console-only", action="store_true", help="Assess only reported-console-only records")
    parser.add_argument("--metadata-reviews", type=Path, help="Full applied staging ledger for guarded per-platform manual release facts")
    parser.add_argument("--supplemental-sources", type=Path, help="Frozen supplemental acquisition cache (defaults to the approved working cache)")
    parser.add_argument("--supplemental-manifest", type=Path, help="Explicit approved identity manifest (defaults to the versioned manifest)")
    args = parser.parse_args()
    data = (GAMEPLAY.read_catalog(args.input) if args.input.suffix == ".gz" else json.loads(args.input.read_text()))
    entries = data.get("entries", data.get("games", [])) if isinstance(data, dict) else data
    games = [entry.get("game", entry) for entry in entries]
    if args.baseline:
        existing = {game["id"] for game in GAMEPLAY.read_catalog(args.baseline)}
        games = [game for game in games if game["id"] not in existing]
    if args.console_only:
        coverage = load_module("console_quality_coverage", "console_coverage.py")
        games = [game for game in games if coverage.classify_game(game)["status"] == "reported-console-only"]
    metadata_reviews = json.loads(args.metadata_reviews.read_text()) if args.metadata_reviews else None
    supplemental_sources = json.loads(args.supplemental_sources.read_text()) if args.supplemental_sources else None
    supplemental_manifest = json.loads(args.supplemental_manifest.read_text()) if args.supplemental_manifest else None
    keyword = {"metadata_reviews": metadata_reviews, "supplemental_sources": supplemental_sources, "supplemental_manifest": supplemental_manifest}
    report = assess_games(games, args.cache or DEFAULT_CACHES, **keyword)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + ".part")
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(args.output)
    if args.review_input:
        args.review_input.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.review_input.with_suffix(args.review_input.suffix + ".part")
        with temporary.open("w") as stream:
            for game in games:
                stream.write(json.dumps(prepare_review_input(game, args.cache or DEFAULT_CACHES, **keyword), ensure_ascii=False) + "\n")
        temporary.replace(args.review_input)
    print(json.dumps(report["audit"], indent=2))


if __name__ == "__main__":
    main()
