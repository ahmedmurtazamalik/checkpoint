#!/usr/bin/env python3
"""Prepare source evidence for every catalog description rewrite; never write blurbs.

The default run is offline. It reads the complete pinned Steam CSV, rather than
the 700-character normalized SQLite payloads. Original catalog descriptions are
hashed exactly, before HTML decoding, for the discovery-description overlay's
staleness check. Optional Wikipedia enrichment is identity-checked and cached.
Tags and genres are bookkeeping, not narrative evidence.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import html
import json
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    import mwparserfromhell
except ImportError:
    mwparserfromhell = None

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = 1
WIKIPEDIA_EXTRACTOR_VERSION = 3
HEADERS = {
    "User-Agent": "WaypointGameAtlas/1.0 (source-backed game discovery descriptions)",
    "Accept": "application/json",
}
BOILERPLATE_PREFACE = re.compile(
    r"^(?:note\s*:|notice\s*:|important\b|warning\b)|"
    r"\b(?:no longer (?:be )?available|game of the year edition now includes|"
    r"servers? (?:will|have|are) (?:be |been )?(?:shut|closed)|"
    r"special (?:offer|promotion)|bonus content)\b", re.I,
)
PLACEHOLDER = re.compile(
    r"^(?:x{5,}|about us|english version not ready|there is no description in this game\.?|"
    r"it has been closed|attention: rewrite in progress\..*)$", re.I,
)


def sha256(value: bytes | str) -> str:
    return hashlib.sha256(value.encode("utf-8") if isinstance(value, str) else value).hexdigest()


def read_json(path: Path, default=None):
    if not path.exists():
        return default
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as source:
            return json.load(source)
    return json.loads(path.read_text(encoding="utf-8"))


def atomic_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".part")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def plain_text(value) -> str:
    """Decode source markup without selecting, shortening, or rewriting sentences."""
    text = re.sub(r"<\s*(?:br|/p|/div|/li|/h[1-6])\b[^>]*>", "\n", str(value or ""), flags=re.I)
    text = html.unescape(re.sub(r"<[^>]*>", " ", text))
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    return re.sub(r"\n[ \t]*\n+", "\n\n", text).strip()


def valid_url(value) -> bool:
    try:
        parsed = urllib.parse.urlparse(str(value or ""))
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    except ValueError:
        return False


def unique_urls(values) -> list[str]:
    return list(dict.fromkeys(str(value) for value in values if valid_url(value)))


def stream_steam_rows(path: Path, steam_ids: set[int]) -> dict[int, str]:
    if not steam_ids:
        return {}
    csv.field_size_limit(16 * 1024 * 1024)
    result = {}
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source)
        header = next(reader)
        if "DiscountDLC count" in header:
            index = header.index("DiscountDLC count")
            header[index:index + 1] = ["Discount", "DLC count"]
        for values in reader:
            if len(values) != len(header):
                raise ValueError(f"CSV row {reader.line_num} has {len(values)} columns; expected {len(header)}")
            row = dict(zip(header, values))
            try:
                app_id = int(row.get("AppID") or 0)
            except ValueError:
                continue
            if app_id in steam_ids:
                if app_id in result:
                    raise ValueError(f"Duplicate Steam ID in raw CSV: {app_id}")
                result[app_id] = row.get("About the game") or ""
    missing = steam_ids - result.keys()
    if missing:
        raise ValueError(f"Pinned CSV missing {len(missing)} catalog Steam IDs: {sorted(missing)[:10]}")
    return result


def cached_request(url: str, path: Path, delay: float):
    """Save successful public responses only; sequential requests are rate-bounded."""
    if path.exists():
        return read_json(path)
    for attempt in range(4):
        try:
            time.sleep(delay)
            request = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(request, timeout=45) as response:
                data = json.load(response)
            if data.get("error"):
                raise RuntimeError(data["error"])
            atomic_json(path, data)
            return data
        except (urllib.error.URLError, TimeoutError, RuntimeError) as error:
            if attempt == 3:
                raise
            wait = min(20, 2 ** attempt * 2)
            if isinstance(error, urllib.error.HTTPError) and error.code == 429:
                retry_after = error.headers.get("Retry-After", "15")
                wait = min(45, max(5, int(retry_after) if retry_after.isdigit() else 15))
            print(f"Public-source request retry {attempt + 1}/3 in {wait}s", flush=True)
            time.sleep(wait)


def fetch_missing_steam(games: list[dict], cache: Path, delay: float) -> None:
    """Retrieve official source prose for blank catalog records by exact app ID."""
    missing = [game for game in games if game.get("steamId") and not game.get("description")]
    for index, game in enumerate(missing):
        app_id = game["steamId"]
        destination = cache / f"{app_id}.json"
        if destination.exists():
            continue
        url = f"https://store.steampowered.com/api/appdetails?appids={app_id}&l=english&cc=us"
        try:
            response = cached_request(url, cache / "requests" / f"{app_id}.json", delay)
            entry = response.get(str(app_id), {})
            data = entry.get("data", {}) if entry.get("success") else {}
            if data.get("steam_appid") != app_id:
                print(f"Official Steam description unavailable: {game['id']}", flush=True)
                continue
            fields = {key: data.get(key) for key in ["name", "type", "short_description", "about_the_game", "detailed_description"]}
            atomic_json(destination, {"steamId": app_id, "sourceUrl": url, "fields": fields,
                                      "fetchedAt": datetime.now(timezone.utc).isoformat(timespec="seconds")})
            print(f"Cached official Steam prose {index + 1}/{len(missing)}: {game['id']}", flush=True)
        except Exception as error:
            print(f"Skipped official Steam description {game['id']}: {type(error).__name__}: {error}", flush=True)


def game_wikidata_id(game: dict) -> str | None:
    qid = game.get("externalIds", {}).get("wikidata")
    if not qid and re.fullmatch(r"wikidata-Q\d+", game.get("id", "")):
        qid = game["id"].removeprefix("wikidata-")
    return qid if re.fullmatch(r"Q\d+", str(qid)) else None


def wikipedia_narrative_sections(text: str, *, prose_transform=plain_text) -> tuple[str, list[dict]]:
    """Select exact article prose by headings, without synthesizing game facts.

    Reception, release and development history are deliberately excluded. All
    nested prose beneath a gameplay/story heading retains that heading's scope.
    Full response bytes remain in the request cache for independent review.
    """
    heading = re.compile(r"^(={2,6})\s*(.*?)\s*\1\s*$", re.M)
    matches = list(heading.finditer(text))
    intro = prose_transform(text[:matches[0].start()] if matches else text)
    selected = []
    parents = []
    for index, match in enumerate(matches):
        level, title = len(match[1]), match[2].strip()
        while parents and parents[-1][0] >= level:
            parents.pop()
        parent_kind = parents[-1][2] if parents else None
        if re.search(r"\b(development|release|reception|reviews?|sales|awards?|soundtrack|music|legacy)\b", title, re.I):
            kind = None
        elif re.search(r"\b(game\s*play|mechanics|combat|battle system|game modes?)\b", title, re.I):
            kind = "gameplay"
        elif re.search(r"\b(plot|synopsis|story|setting|premise)\b", title, re.I):
            kind = "story"
        else:
            kind = parent_kind
        parents.append((level, title, kind))
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        prose = prose_transform(text[match.end():end])
        if kind and prose:
            selected.append({"heading": title, "kind": kind, "text": prose,
                             "textSha256": sha256(prose)})
    return intro, selected


def wikitext_prose(text: str, *, keep_template_params: bool = False) -> str:
    """Expose existing prose/labels; do not render templates or write summaries.

    Narrative evidence omits templates rather than guessing their expansion.
    The full article review includes their existing parameters so platform names
    inside release tables remain visible. Exact revision wikitext is preserved.
    """
    if mwparserfromhell is None:
        raise RuntimeError("Install scripts/description-requirements.txt for batched revision extraction")
    code = mwparserfromhell.parse(text)
    for tag in list(code.filter_tags(recursive=True)):
        if str(tag.tag).strip().lower() in {"ref", "references", "gallery"}:
            try:
                code.remove(tag)
            except ValueError:
                pass  # Its containing reference/gallery was already removed.
    for link in list(code.filter_wikilinks(recursive=True)):
        if re.match(r"\s*(?:File|Image|Category):", str(link.title), re.I):
            try:
                code.remove(link)
            except ValueError:
                pass
    return plain_text(code.strip_code(normalize=True, collapse=True,
                                     keep_template_params=keep_template_params))


def wikipedia_revision_evidence(wikitext: str, introduction: str,
                                *, introduction_strategy: str = "api-text-extract") -> dict:
    """Derive both evidence views from one exact identity-checked revision."""
    _, narrative = wikipedia_narrative_sections(wikitext, prose_transform=wikitext_prose)
    full_text = wikitext_prose(wikitext, keep_template_params=True)
    if not full_text or not introduction:
        raise ValueError("Revision evidence lacks full article text or introduction")
    source_text = "\n\n".join([introduction] + [f"[{section['heading']}]\n{section['text']}" for section in narrative])
    return {"sourceText": source_text, "sourceTextSha256": sha256(source_text),
            "introductionText": introduction, "sections": narrative,
            "fullText": full_text, "fullTextSha256": sha256(full_text),
            "revisionWikitext": wikitext, "revisionWikitextSha256": sha256(wikitext),
            "narrativeSectionsChecked": True, "extractorVersion": WIKIPEDIA_EXTRACTOR_VERSION,
            "extractionStrategy": f"batched-revision-wikitext/mwparserfromhell-{mwparserfromhell.__version__}",
            "introductionStrategy": introduction_strategy,
            "sourceSelection": "Existing introduction plus gameplay/story/setting prose; template expansions omitted from revision-derived narrative. Full article review retains existing template parameters; exact revision wikitext retained."}


def wikipedia_platform_evidence(wikitext: str) -> dict:
    """Retain the infobox platform field, including nested list templates.

    Indicators are review flags, never an assertion that absence proves console
    exclusivity. Original field text is retained for the catalog selection audit.
    """
    start = re.search(r"\{\{\s*Infobox\s+(?:video\s+game|VG)\b", wikitext, re.I)
    if not start:
        return {"found": False, "raw": "", "pcOrMobileIndicators": []}
    fields = []
    depth = links = 0
    beginning = start.start() + 2
    index = beginning
    while index < len(wikitext):
        token = wikitext[index:index + 2]
        if token == "{{":
            depth += 1
            index += 2
        elif token == "}}":
            if depth == 0:
                fields.append(wikitext[beginning:index])
                break
            depth -= 1
            index += 2
        elif token == "[[":
            links += 1
            index += 2
        elif token == "]]":
            links = max(0, links - 1)
            index += 2
        elif wikitext[index] == "|" and depth == 0 and links == 0:
            fields.append(wikitext[beginning:index])
            beginning = index + 1
            index += 1
        else:
            index += 1
    raw = ""
    for field in fields[1:]:
        key, separator, value = field.partition("=")
        if separator and key.strip().lower() in {"platform", "platforms"}:
            raw = value.strip()
            break
    plain = re.sub(r"<!--[\s\S]*?-->|<ref\b[^>]*>[\s\S]*?</ref\s*>|<ref\b[^>]*/\s*>", "", raw, flags=re.I)
    plain = re.sub(r"\[\[(?:[^\]|]+\|)?([^\]]+)\]\]", r"\1", plain)
    plain = plain_text(plain)
    indicators = re.findall(r"\b(?:Microsoft Windows|Windows|win32|win64|win|MS-DOS|DOS|macOS|Mac OS|Macintosh|Apple Mac|Mac|OS X|Linux|"
                            r"Android|iOS|iPadOS|iPhone|browser|web browser|Java ME|mobile|"
                            r"Amiga|Atari ST|Apple II|Commodore 64|ZX Spectrum|Amstrad CPC|MSX|"
                            r"X68000|FM Towns|PC-98|PC-88|PC-9801|PC-8801|personal computer|"
                            r"PC\b(?![ -]?(?:Engine|FX)\b))\b", plain, re.I)
    return {"found": bool(raw), "field": "Infobox video game.platforms", "raw": raw,
            "plainText": plain, "pcOrMobileIndicators": list(dict.fromkeys(indicators)),
            "scope": "Reported English Wikipedia infobox platforms; absence of PC/mobile indicators is not proof of exclusivity."}


def enrich_wikipedia(games: list[dict], cache: Path, limit: int, delay: float,
                     *, sections: bool = False, from_revisions: bool = False) -> None:
    """Fetch English introductions through exact Wikidata -> page identity links.

    TextExtracts API: https://www.mediawiki.org/wiki/Extension:TextExtracts
    Wikidata API: https://www.wikidata.org/wiki/Wikidata:Data_access
    Every Wikipedia page must return the expected wikibase_item; title guesses
    and disambiguation pages cannot silently become evidence for another game.
    """
    console = [game for game in games if not game.get("steamId")]
    use_revisions = from_revisions and mwparserfromhell is not None
    if from_revisions:
        print("Wikipedia source strategy: " + ("batched exact-revision wikitext parsing" if use_revisions
              else "single-page TextExtracts fallback (optional mwparserfromhell dependency unavailable)"), flush=True)
    if limit:
        console = console[:limit]
    wanted = sorted({qid for game in console if (qid := game_wikidata_id(game))})
    supplied_titles = {game_wikidata_id(game): game["wikipediaTitle"] for game in console
                       if game_wikidata_id(game) and isinstance(game.get("wikipediaTitle"), str)
                       and game["wikipediaTitle"].strip()}
    entity_batch_size = 50 if use_revisions else 40
    page_batch_size = 50 if use_revisions else 20
    for start in range(0, len(wanted), entity_batch_size):
        chunk = wanted[start:start + entity_batch_size]
        unfinished = []
        for qid in chunk:
            existing = read_json(cache / f"{qid}.json", {})
            if (existing.get("wikidataId") != qid or
                    existing.get("sourceTextSha256") != sha256(existing.get("sourceText", "")) or
                    not existing.get("artworkChecked") or not existing.get("platformEvidenceChecked") or
                    sections and (not existing.get("narrativeSectionsChecked") or
                                  existing.get("extractorVersion") != WIKIPEDIA_EXTRACTOR_VERSION or
                                  not existing.get("fullText"))):
                unfinished.append(qid)
        if not unfinished:
            continue
        chunk = unfinished
        titles = {supplied_titles[qid]: qid for qid in chunk if qid in supplied_titles}
        missing_titles = [qid for qid in chunk if qid not in supplied_titles]
        identity_url = None
        if missing_titles:
            params = {"action": "wbgetentities", "ids": "|".join(missing_titles), "props": "sitelinks/urls",
                      "sitefilter": "enwiki", "format": "json"}
            identity_url = "https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(params)
            try:
                data = cached_request(identity_url, cache / "requests" / f"sitelinks-{sha256('|'.join(missing_titles))[:20]}.json", delay)
            except Exception as error:
                print(f"Skipped Wikipedia identity batch {start // entity_batch_size + 1}: {type(error).__name__}: {error}", flush=True)
                data = {}
            for qid, entity in data.get("entities", {}).items():
                link = entity.get("sitelinks", {}).get("enwiki", {})
                if link.get("title"):
                    titles[link["title"]] = qid
        for title_start in range(0, len(titles), page_batch_size):
            selected = dict(list(titles.items())[title_start:title_start + page_batch_size])
            params = {"action": "query", "titles": "|".join(selected), "prop": "pageprops|info|pageimages|revisions",
                      "ppprop": "wikibase_item|disambiguation", "inprop": "url", "redirects": 1, "format": "json",
                      "piprop": "thumbnail|name", "pithumbsize": 600, "pilicense": "any",
                      "rvprop": "ids|content", "rvslots": "main"}
            if not use_revisions:
                params.update({"prop": params["prop"] + "|extracts", "exintro": 1, "explaintext": 1, "exlimit": 20})
            extract_url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
            try:
                cache_kind = "revision-art-platforms-v1" if use_revisions else "intro-art-platforms-v3"
                pages = cached_request(extract_url, cache / "requests" / f"{cache_kind}-{sha256('|'.join(selected))[:20]}.json", delay)
            except Exception as error:
                print(f"Skipped Wikipedia introduction batch: {type(error).__name__}: {error}", flush=True)
                continue
            for page in pages.get("query", {}).get("pages", {}).values():
                qid = page.get("pageprops", {}).get("wikibase_item")
                if qid not in selected.values() or "disambiguation" in page.get("pageprops", {}):
                    continue
                revision = next(iter(page.get("revisions", [])), {})
                wikitext = revision.get("slots", {}).get("main", {}).get("*", "")
                text = plain_text(page.get("extract"))
                if use_revisions and wikitext:
                    first_heading = re.search(r"^={2,6}\s*[^\n]+", wikitext, re.M)
                    intro_wikitext = wikitext[:first_heading.start()] if first_heading else wikitext
                    text = wikitext_prose(intro_wikitext)
                if not text:
                    print(f"Skipped Wikipedia evidence {qid}: no usable introduction", flush=True)
                    continue
                url = page.get("fullurl") or "https://en.wikipedia.org/wiki/" + urllib.parse.quote(page["title"].replace(" ", "_"))
                record = {
                    "wikidataId": qid, "title": page["title"], "sourceUrl": url,
                    "sourceApiUrl": extract_url, "sourceIdentityUrl": identity_url or f"https://www.wikidata.org/wiki/{qid}",
                    "pageId": page.get("pageid"), "lastRevisionId": page.get("lastrevid"),
                    "fetchedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "sourceText": text, "sourceTextSha256": sha256(text),
                    "introductionText": text, "artworkChecked": True,
                    "license": "CC BY-SA 4.0; preserve Wikipedia attribution and revision information",
                }
                record["platformEvidence"] = wikipedia_platform_evidence(wikitext)
                record["platformEvidenceChecked"] = bool(wikitext)
                record["platformEvidenceRevisionId"] = revision.get("revid")
                image = page.get("thumbnail", {}).get("source")
                filename = page.get("pageimage")
                if image:
                    record["artwork"] = {"cover": image, "sourceUrl": url,
                        "fileUrl": "https://en.wikipedia.org/wiki/File:" + urllib.parse.quote(filename.replace(" ", "_")) if filename else url,
                        "source": "Wikipedia pageimages thumbnail link",
                        "rights": "Linked artwork retains its respective owners' rights; see the Wikipedia file page for its copyright rationale/license. No artwork is bundled."}
                parsed_revision = False
                if sections and use_revisions and wikitext:
                    try:
                        record.update(wikipedia_revision_evidence(wikitext, text, introduction_strategy="revision-wikitext"))
                        record["lastRevisionId"] = revision.get("revid")
                        parsed_revision = True
                    except (ValueError, RuntimeError) as error:
                        print(f"Revision parsing unavailable for {qid}; using TextExtracts fallback: {error}", flush=True)
                if sections and not parsed_revision:
                    full_params = {"action": "query", "pageids": page["pageid"],
                        "prop": "extracts|pageprops|info", "ppprop": "wikibase_item|disambiguation",
                        "explaintext": 1, "exsectionformat": "wiki", "exlimit": 1,
                        "inprop": "url", "format": "json"}
                    full_url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(full_params)
                    try:
                        full_response = cached_request(full_url, cache / "requests" / f"narrative-v1-{qid}-{page['pageid']}.json", delay)
                        full = full_response.get("query", {}).get("pages", {}).get(str(page["pageid"]), {})
                        if (full.get("pageprops", {}).get("wikibase_item") != qid or
                                "disambiguation" in full.get("pageprops", {})):
                            raise ValueError("Full article failed the exact Wikidata identity check")
                        full_text = full.get("extract", "")
                        intro, narrative = wikipedia_narrative_sections(full_text)
                        if not intro:
                            raise ValueError("Full article lacks introductory source prose")
                        expanded = "\n\n".join([intro] + [f"[{section['heading']}]\n{section['text']}" for section in narrative])
                        record.update({"sourceText": expanded, "sourceTextSha256": sha256(expanded),
                            "introductionText": intro, "sections": narrative,
                            "narrativeSectionsChecked": True, "sourceApiUrl": full_url,
                            "fullText": full_text, "fullTextSha256": sha256(full_text),
                            "extractorVersion": WIKIPEDIA_EXTRACTOR_VERSION,
                            "extractionStrategy": "single-page-textextracts",
                            "introSourceApiUrl": extract_url, "lastRevisionId": full.get("lastrevid"),
                            "sourceSelection": "Unchanged introduction and gameplay/story/setting sections; full article response retained in request cache."})
                    except Exception as error:
                        print(f"Skipped Wikipedia narrative sections {qid}: {type(error).__name__}: {error}", flush=True)
                atomic_json(cache / f"{qid}.json", record)
        print(f"Cached Wikipedia evidence through {min(start + entity_batch_size, len(wanted))}/{len(wanted)} console identities", flush=True)


def evidence_text(evidence: list[dict]) -> str:
    return "\n\n".join(f"[{source['kind']}; {source['field']}; {source['url']}]\n{source['text']}" for source in evidence)


def research_reasons(app_id: int | None, evidence: list[dict]) -> list[str]:
    descriptive = "\n\n".join(source["text"] for source in evidence if not source.get("identityOnly"))
    reasons = []
    if not descriptive:
        reasons.append("no-descriptive-source-text")
    if len(descriptive.split()) < 60:
        reasons.append("thin-descriptive-source-under-60-words")
    if any(BOILERPLATE_PREFACE.search(source["text"][:300]) for source in evidence):
        reasons.append("storefront-notice-edition-or-bonus-preface-needs-review")
    if any(PLACEHOLDER.fullmatch(source["text"].strip()) for source in evidence):
        reasons.append("placeholder-source-text")
    letters = [character for character in descriptive if character.isalpha()]
    if letters and sum(ord(character) < 256 for character in letters) / len(letters) < .5:
        reasons.append("predominantly-non-latin-source-needs-translation-check")
    expanded = any(source["kind"].startswith("wikipedia-identity-checked-") or
                   (source["kind"].startswith("vetted-manual-evidence:") and not source.get("identityOnly"))
                   for source in evidence)
    if not app_id and not expanded:
        reasons.append("console-source-needs-expanded-narrative-research")
    return reasons


def manual_overlays(paths: list[Path], games: list[dict]) -> dict[str, dict]:
    """Load explicit vetted facts, never execute or embed arbitrary cached files."""
    by_id = {game["id"]: game for game in games}
    result = {}
    for path in paths:
        payload = read_json(path)
        if not isinstance(payload, dict) or payload.get("schemaVersion") != 1:
            raise ValueError(f"Manual evidence file needs schemaVersion 1: {path}")
        for entry in payload.get("records", []):
            game = by_id.get(entry.get("id"))
            if not game or entry.get("name") != game["name"]:
                raise ValueError(f"Manual evidence identity mismatch: {entry.get('id')}")
            if entry.get("sourceDescriptionSha256") != sha256(game.get("description") or ""):
                raise ValueError(f"Stale canonical description hash in manual evidence: {game['id']}")
            if entry.get("approvedForDescriptionEvidence") is not True or entry.get("evidenceStatus") != "vetted-source-evidence":
                raise ValueError(f"Manual evidence has not been explicitly vetted: {game['id']}")
            if game["id"] in result:
                raise ValueError(f"Duplicate manual evidence identity: {game['id']}")
            if not entry.get("sources"):
                raise ValueError(f"Manual evidence has no cited sources: {game['id']}")
            for source in entry["sources"]:
                if not valid_url(source.get("url")) or not source.get("retrievedAt"):
                    raise ValueError(f"Manual source needs an HTTP(S) URL and retrieval date: {game['id']}")
                for key in ["verifiedFacts", "quotes", "versionBoundaries"]:
                    if key in source and (not isinstance(source[key], list) or
                                          any(not isinstance(item, str) or not item.strip() for item in source[key])):
                        raise ValueError(f"Invalid manual source {key}: {game['id']}")
            result[game["id"]] = entry
    return result


def apply_manual_evidence(record: dict, entry: dict) -> dict:
    """Append reviewable, labeled notes and quotations with their own hashes."""
    evidence = list(record["sources"])
    urls = list(record["sourceUrls"])
    identity = entry.get("identityVerification", {})
    scope_url = identity.get("canonicalEntity") or identity.get("originalUrl") or entry["sources"][0]["url"]
    if identity.get("decision"):
        text = "Verified identity and evidence scope: " + identity["decision"]
        evidence.append({"url": scope_url, "field": "manual.identityVerification", "kind": "vetted-manual-identity-scope",
                         "text": text, "textSha256": sha256(text), "identityOnly": True,
                         "vettedAt": entry.get("vettedAt")})
    for source in entry["sources"]:
        urls.extend([source["url"], source.get("originalUrl")])
        parts = []
        if source.get("verifiedFacts"):
            parts.append("Verified source facts (researcher paraphrases):\n" + "\n".join("- " + fact for fact in source["verifiedFacts"]))
        if source.get("quotes"):
            parts.append("Brief exact source excerpts:\n" + "\n".join('“' + quote + '”' for quote in source["quotes"]))
        if source.get("notes"):
            parts.append("Evidence note: " + str(source["notes"]))
        if source.get("scope") or source.get("factScope"):
            parts.append("Evidence scope: " + str(source.get("scope") or source["factScope"]))
        if source.get("versionBoundaries"):
            parts.append("Version evidence boundaries:\n" + "\n".join("- " + item for item in source["versionBoundaries"]))
        text = "\n\n".join(parts).strip()
        if not text or len(text) > 20000 or "\0" in text:
            raise ValueError(f"Manual evidence needs bounded explicit facts/excerpts: {record['id']}")
        metadata = {key: source[key] for key in ["retrievedAt", "archivedAt", "originalUrl", "sourceType",
                    "primaryAuthor", "copyrightYear", "license", "pageId", "revisionId", "identityCheck"] if key in source}
        evidence.append({"url": source["url"], "field": "manual.verifiedFacts+quotes",
                         "kind": "vetted-manual-evidence:" + source["kind"], "text": text,
                         "textSha256": sha256(text), "identityOnly": bool(source.get("identityOnly")),
                         "factsAreParaphrases": True, **metadata})
    reasons = research_reasons(record.get("steamId"), evidence)
    return {**record, "sources": evidence, "sourceText": evidence_text(evidence), "sourceUrls": unique_urls(urls),
            "needsResearch": bool(reasons), "researchReasons": reasons,
            "manualEvidence": {"status": entry["evidenceStatus"], "vettedAt": entry.get("vettedAt"),
                               "entrySha256": sha256(json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")))}}


def build_record(game: dict, raw: dict[int, str], patches: dict, supplements: dict, wiki_cache: Path, steam_cache: Path) -> dict:
    app_id = game.get("steamId")
    qid = game_wikidata_id(game)
    canonical = game.get("description") or ""
    evidence = []
    urls = []
    cached_wiki = read_json(wiki_cache / f"{qid}.json", {}) if qid else {}
    cached_wiki_verified = (cached_wiki.get("wikidataId") == qid and
                            cached_wiki.get("sourceTextSha256") == sha256(cached_wiki.get("sourceText", "")))

    def add(text, url, field, kind, **metadata):
        text = plain_text(text)
        if valid_url(url):
            urls.append(url)
        if text and not any(source["text"] == text for source in evidence):
            evidence.append({"url": url, "field": field, "kind": kind, "text": text,
                             "textSha256": sha256(text), **metadata})

    if app_id:
        store_url = f"https://store.steampowered.com/app/{app_id}/"
        official = read_json(steam_cache / f"{app_id}.json", {})
        if official.get("steamId") == app_id:
            for field in ["short_description", "about_the_game", "detailed_description"]:
                add(official.get("fields", {}).get(field), official.get("sourceUrl", store_url),
                    f"appdetails.{field}", "official-steam-description-refresh", fetchedAt=official.get("fetchedAt"))
        patch = patches.get(app_id, {})
        add(patch.get("fields", {}).get("description"), patch.get("sourceUrl", store_url),
            patch.get("sourceFields", {}).get("description", "description"), "official-steam-patch",
            fetchedAt=patch.get("fetchedAt"))
        supplement = supplements.get(app_id, {})
        add(supplement.get("game", {}).get("description"), supplement.get("detailsUrl") or supplement.get("sourceUrl") or store_url,
            "game.description", "official-steam-supplement", fetchedAt=supplement.get("fetchedAt"))
        add(raw.get(app_id), store_url, "About the game", "pinned-steam-csv",
            snapshotUrl="https://huggingface.co/datasets/FronkonGames/steam-games-dataset/blob/6c21457b9ebf0a6a7f5b91e11281d65d456ea30e/games.csv")
        urls.append(store_url)
    editorial = game.get("editorialMetadata", {})
    canonical_source = editorial.get("sourceUrl")
    if not canonical_source and isinstance(game.get("source"), dict):
        canonical_source = game["source"].get("url")
    description_source = game.get("descriptionSource", {})
    if valid_url(description_source.get("url")):
        kind = ("wikipedia-identity-checked-canonical-description"
                if cached_wiki_verified and canonical == cached_wiki.get("sourceText")
                and description_source["url"] == cached_wiki.get("sourceUrl")
                else "source-linked-canonical-description")
        add(canonical, description_source["url"], description_source.get("field", "description"),
            kind, pageId=description_source.get("pageId"),
            lastRevisionId=description_source.get("revisionId"),
            license=description_source.get("license"),
            identityCheck=description_source.get("identityCheck"))
    elif editorial.get("sourceUrl"):
        add(canonical, editorial["sourceUrl"], "description", "source-linked-editorial-annotation",
            checkedAt=editorial.get("checkedAt"))
        urls.extend(editorial.get("additionalSourceUrls", []))
    elif canonical and not app_id:
        add(canonical, canonical_source or f"https://www.wikidata.org/wiki/{qid}",
            "descriptions.en", "wikidata-identity-description", identityOnly=True, license="CC0")
    elif canonical and not evidence:
        add(canonical, f"https://store.steampowered.com/app/{app_id}/", "description", "canonical-steam-description")
    if qid:
        urls.append(f"https://www.wikidata.org/wiki/{qid}")
        cached = cached_wiki
        if cached_wiki_verified:
            field = "introduction+gameplay+story-sections" if cached.get("narrativeSectionsChecked") else "introduction"
            kind = "wikipedia-identity-checked-narrative-sections" if cached.get("narrativeSectionsChecked") else "wikipedia-identity-checked-introduction"
            add(cached.get("sourceText"), cached.get("sourceUrl"), field,
                kind, pageId=cached.get("pageId"),
                lastRevisionId=cached.get("lastRevisionId"), fetchedAt=cached.get("fetchedAt"),
                license=cached.get("license"))
    source_text = evidence_text(evidence)
    reasons = research_reasons(app_id, evidence)
    return {
        "id": game["id"], "name": game["name"], "year": game.get("year"),
        "canonicalDescription": canonical, "sourceDescriptionSha256": sha256(canonical),
        "sourceText": source_text, "sourceUrls": unique_urls(urls), "sources": evidence,
        "tags": game.get("tags", []), "genres": game.get("genres", []), "developer": game.get("developer"),
        "steamId": app_id, "wikidataId": qid, "needsResearch": bool(reasons), "researchReasons": reasons,
        "tagEvidenceNote": "Tags and genres describe catalog taxonomy; they are not evidence for story, characters, or mechanics absent from the source prose.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=ROOT / "dist/data/games.json.gz")
    parser.add_argument("--ids-file", type=Path, help="Prepare only these exact catalog IDs, one per line, in requested order")
    parser.add_argument("--steam-csv", type=Path, default=ROOT / ".cache/steam-games-6c21457b.csv")
    parser.add_argument("--output", type=Path, default=ROOT / ".cache/description-rewrite/input.jsonl")
    parser.add_argument("--manifest", type=Path, default=ROOT / ".cache/description-rewrite/manifest.json")
    parser.add_argument("--wikipedia-cache", type=Path, default=ROOT / ".cache/description-rewrite/wikipedia")
    parser.add_argument("--steam-details-cache", type=Path, default=ROOT / ".cache/description-rewrite/steam-details")
    parser.add_argument("--manual-evidence", type=Path, action="append", default=[], help="Append explicitly vetted, hash-checked factual evidence overlays; repeat for multiple files")
    parser.add_argument("--fetch-missing-steam", action="store_true", help="Cache official descriptions for Steam records with blank canonical prose")
    parser.add_argument("--enrich-wikipedia", action="store_true", help="Fetch identity-checked English introductions for non-Steam games")
    parser.add_argument("--wikipedia-sections", action="store_true", help="Also fetch identity-checked gameplay/story sections; implies --enrich-wikipedia")
    parser.add_argument("--wikipedia-from-revisions", action="store_true", help="Parse gameplay/story/full-article evidence from batched exact revisions using optional mwparserfromhell; implies --wikipedia-sections, falls back explicitly when unavailable")
    parser.add_argument("--cache-only", action="store_true", help="Perform requested public-source fetches without writing input/manifest files")
    parser.add_argument("--wikipedia-limit", type=int, default=0, help="Limit enrichment requests to the first N console games; 0 means all")
    parser.add_argument("--request-delay", type=float, default=1.1)
    args = parser.parse_args()
    if args.wikipedia_limit < 0 or args.request_delay < .5:
        parser.error("--wikipedia-limit must be nonnegative and --request-delay at least 0.5 seconds")
    games = read_json(args.catalog)
    if not isinstance(games, list) or not games:
        raise ValueError("Catalog must be a nonempty game array")
    ids = [game["id"] for game in games]
    if len(ids) != len(set(ids)):
        raise ValueError("Catalog contains duplicate game IDs")
    if args.ids_file:
        requested = [line.strip() for line in args.ids_file.read_text().splitlines() if line.strip()]
        if not requested or len(requested) != len(set(requested)):
            raise ValueError("ID selection must be nonempty and contain no duplicates")
        by_id = {game["id"]: game for game in games}
        missing = set(requested) - by_id.keys()
        if missing:
            raise ValueError(f"Requested IDs absent from catalog: {sorted(missing)[:10]}")
        games = [by_id[game_id] for game_id in requested]
        ids = requested
    raw = stream_steam_rows(args.steam_csv, {game["steamId"] for game in games if game.get("steamId")})
    patch_entries = read_json(ROOT / "scripts/metadata-patches.json", {}).get("entries", [])
    patches = {}
    for entry in sorted(patch_entries, key=lambda value: value.get("fetchedAt") or ""):
        if entry.get("fields", {}).get("description"):
            patches[entry["steamId"]] = entry
    supplements = {entry["game"]["steamId"]: entry for entry in read_json(ROOT / "scripts/catalog-supplements.json", {}).get("entries", []) if entry.get("game", {}).get("steamId")}
    if args.enrich_wikipedia or args.wikipedia_sections or args.wikipedia_from_revisions:
        enrich_wikipedia(games, args.wikipedia_cache, args.wikipedia_limit, args.request_delay,
                         sections=args.wikipedia_sections or args.wikipedia_from_revisions,
                         from_revisions=args.wikipedia_from_revisions)
    if args.fetch_missing_steam:
        fetch_missing_steam(games, args.steam_details_cache, args.request_delay)
    if args.cache_only:
        return
    records = [build_record(game, raw, patches, supplements, args.wikipedia_cache, args.steam_details_cache) for game in games]
    overlays = manual_overlays(args.manual_evidence, games)
    records = [apply_manual_evidence(record, overlays[record["id"]]) if record["id"] in overlays else record for record in records]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + ".part")
    digest = hashlib.sha256()
    with temporary.open("wb") as destination:
        for record in records:
            line = (json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
            destination.write(line)
            digest.update(line)
    temporary.replace(args.output)
    reason_counts = {}
    kind_counts = {}
    for record in records:
        for reason in record["researchReasons"]:
            reason_counts[reason] = reason_counts.get(reason, 0) + 1
        for kind in {source["kind"] for source in record["sources"]}:
            kind_counts[kind] = kind_counts.get(kind, 0) + 1
    manifest = {
        "schemaVersion": SCHEMA_VERSION, "preparedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "recordCount": len(records), "steamCount": len(raw), "nonSteamCount": len(records) - len(raw),
        "orderedIdsSha256": sha256("\n".join(ids)), "catalogFile": str(args.catalog),
        "catalogFileSha256": sha256(args.catalog.read_bytes()), "inputFile": str(args.output),
        "inputFileSha256": digest.hexdigest(), "inputBytes": args.output.stat().st_size,
        "sourceCsvFile": str(args.steam_csv) if raw else None,
        "sourceCsvFileSha256": sha256(args.steam_csv.read_bytes()) if raw else None,
        "canonicalEmptyDescriptions": sum(not record["canonicalDescription"] for record in records),
        "requiresResearch": sum(record["needsResearch"] for record in records),
        "researchReasonCounts": reason_counts, "sourceKindCounts": kind_counts,
        "manualEvidenceFiles": [{"file": str(path), "sha256": sha256(path.read_bytes())} for path in args.manual_evidence],
        "manualEvidenceRecords": len(overlays),
        "canonicalHashDefinition": "SHA-256 of the original catalog description's exact UTF-8 bytes; null is represented as the empty string, with no HTML decoding or whitespace changes.",
        "scope": "Source preparation only. No summaries are generated, no stories are inferred from tags, and no catalog or model fields are modified.",
    }
    atomic_json(args.manifest, manifest)
    print(json.dumps({key: manifest[key] for key in ["recordCount", "steamCount", "nonSteamCount", "inputBytes", "inputFileSha256", "requiresResearch", "researchReasonCounts", "sourceKindCounts"]}, indent=2))


if __name__ == "__main__":
    main()
