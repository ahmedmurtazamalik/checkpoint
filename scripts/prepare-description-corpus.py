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

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = 1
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


def enrich_wikipedia(games: list[dict], cache: Path, limit: int, delay: float) -> None:
    """Fetch English introductions through exact Wikidata -> page identity links.

    TextExtracts API: https://www.mediawiki.org/wiki/Extension:TextExtracts
    Wikidata API: https://www.wikidata.org/wiki/Wikidata:Data_access
    Every Wikipedia page must return the expected wikibase_item; title guesses
    and disambiguation pages cannot silently become evidence for another game.
    """
    console = [game for game in games if not game.get("steamId")]
    if limit:
        console = console[:limit]
    wanted = {game.get("externalIds", {}).get("wikidata") for game in console}
    wanted = sorted(qid for qid in wanted if re.fullmatch(r"Q\d+", str(qid)))
    for start in range(0, len(wanted), 40):
        chunk = wanted[start:start + 40]
        params = {"action": "wbgetentities", "ids": "|".join(chunk), "props": "sitelinks/urls",
                  "sitefilter": "enwiki", "format": "json"}
        identity_url = "https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(params)
        try:
            data = cached_request(identity_url, cache / "requests" / f"sitelinks-{sha256('|'.join(chunk))[:20]}.json", delay)
        except Exception as error:
            print(f"Skipped Wikipedia identity batch {start // 40 + 1}: {type(error).__name__}: {error}", flush=True)
            continue
        titles = {}
        for qid, entity in data.get("entities", {}).items():
            link = entity.get("sitelinks", {}).get("enwiki", {})
            if link.get("title"):
                titles[link["title"]] = qid
        for title_start in range(0, len(titles), 10):
            selected = dict(list(titles.items())[title_start:title_start + 10])
            params = {"action": "query", "titles": "|".join(selected), "prop": "extracts|pageprops|info",
                      "ppprop": "wikibase_item|disambiguation", "exintro": 1, "explaintext": 1,
                      "exlimit": 10, "inprop": "url", "redirects": 1, "format": "json"}
            extract_url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
            try:
                pages = cached_request(extract_url, cache / "requests" / f"extracts-{sha256('|'.join(selected))[:20]}.json", delay)
            except Exception as error:
                print(f"Skipped Wikipedia introduction batch: {type(error).__name__}: {error}", flush=True)
                continue
            for page in pages.get("query", {}).get("pages", {}).values():
                qid = page.get("pageprops", {}).get("wikibase_item")
                if qid not in selected.values() or "disambiguation" in page.get("pageprops", {}):
                    continue
                text = plain_text(page.get("extract"))
                if not text:
                    continue
                url = page.get("fullurl") or "https://en.wikipedia.org/wiki/" + urllib.parse.quote(page["title"].replace(" ", "_"))
                atomic_json(cache / f"{qid}.json", {
                    "wikidataId": qid, "title": page["title"], "sourceUrl": url,
                    "sourceApiUrl": extract_url, "sourceIdentityUrl": identity_url,
                    "pageId": page.get("pageid"), "lastRevisionId": page.get("lastrevid"),
                    "fetchedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "sourceText": text, "sourceTextSha256": sha256(text),
                    "license": "CC BY-SA 4.0; preserve Wikipedia attribution and revision information",
                })
        print(f"Cached Wikipedia introductions through {min(start + len(chunk), len(wanted))}/{len(wanted)} console identities", flush=True)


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
    expanded = any(source["kind"] == "wikipedia-identity-checked-introduction" or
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
    qid = game.get("externalIds", {}).get("wikidata")
    if not qid and re.fullmatch(r"wikidata-Q\d+", game["id"]):
        qid = game["id"].removeprefix("wikidata-")
    canonical = game.get("description") or ""
    evidence = []
    urls = []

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
    if editorial.get("sourceUrl"):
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
        cached = read_json(wiki_cache / f"{qid}.json", {})
        if cached.get("wikidataId") == qid and cached.get("sourceTextSha256") == sha256(cached.get("sourceText", "")):
            add(cached.get("sourceText"), cached.get("sourceUrl"), "introduction",
                "wikipedia-identity-checked-introduction", pageId=cached.get("pageId"),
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
    parser.add_argument("--steam-csv", type=Path, default=ROOT / ".cache/steam-games-6c21457b.csv")
    parser.add_argument("--output", type=Path, default=ROOT / ".cache/description-rewrite/input.jsonl")
    parser.add_argument("--manifest", type=Path, default=ROOT / ".cache/description-rewrite/manifest.json")
    parser.add_argument("--wikipedia-cache", type=Path, default=ROOT / ".cache/description-rewrite/wikipedia")
    parser.add_argument("--steam-details-cache", type=Path, default=ROOT / ".cache/description-rewrite/steam-details")
    parser.add_argument("--manual-evidence", type=Path, action="append", default=[], help="Append explicitly vetted, hash-checked factual evidence overlays; repeat for multiple files")
    parser.add_argument("--fetch-missing-steam", action="store_true", help="Cache official descriptions for Steam records with blank canonical prose")
    parser.add_argument("--enrich-wikipedia", action="store_true", help="Fetch identity-checked English introductions for non-Steam games")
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
    raw = stream_steam_rows(args.steam_csv, {game["steamId"] for game in games if game.get("steamId")})
    patch_entries = read_json(ROOT / "scripts/metadata-patches.json", {}).get("entries", [])
    patches = {}
    for entry in sorted(patch_entries, key=lambda value: value.get("fetchedAt") or ""):
        if entry.get("fields", {}).get("description"):
            patches[entry["steamId"]] = entry
    supplements = {entry["game"]["steamId"]: entry for entry in read_json(ROOT / "scripts/catalog-supplements.json", {}).get("entries", []) if entry.get("game", {}).get("steamId")}
    if args.enrich_wikipedia:
        enrich_wikipedia(games, args.wikipedia_cache, args.wikipedia_limit, args.request_delay)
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
        "sourceCsvFile": str(args.steam_csv), "sourceCsvFileSha256": sha256(args.steam_csv.read_bytes()),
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
