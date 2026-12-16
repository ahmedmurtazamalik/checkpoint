#!/usr/bin/env python3
"""Build an attributed, real-game catalog from Fronkon Games' Steam snapshot.

Python standard library only. Downloads are resumable, imports checkpoint into
SQLite, and changing --limit reuses the local cache without network access.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import html
import json
import math
from pathlib import Path
import re
import statistics
import sqlite3
import sys
import time
import urllib.request
from console_coverage import coverage_summary
from catalog_corrections import apply_catalog_corrections
from catalog_enrichment import apply_catalog_enrichment
from console_metadata_reviews import apply_console_metadata_reviews
from steam_product_reviews import apply_steam_product_reviews

ROOT = Path(__file__).resolve().parents[1]
DATASET = "FronkonGames/steam-games-dataset"
SOURCE_URL = f"https://huggingface.co/datasets/{DATASET}"
PINNED_REVISION = "6c21457b9ebf0a6a7f5b91e11281d65d456ea30e"
PINNED_DATE = "2026-11-08T17:50:53.000Z"
PINNED_SHA256 = "1b48008b01a799d82385d6e66ba0cb65dd477b6aa4b6c2ec8c443025ab6880ad"
PARSER_VERSION = 3

# Catalog anchors are inclusion examples, never synthetic records or score boosts.
ANCHORS = {
    367520, 1030300, 1809540, 774361, 2114740, 261570, 1057090, 1369630,
    2725260, 1669420, 813230, 720560, 1091500, 1174180, 1245620,
    753640, 588650, 1145360, 1086940, 620, 413150, 1063730,
}

# Preserve representation for major gameplay families after selecting the most
# reviewed 80%. These labels are existing Steam tags, not invented annotations.
COVERAGE_TAGS = [
    "Metroidvania", "Souls-like", "Roguelike", "CRPG", "JRPG", "Turn-Based Strategy",
    "Real Time Tactics", "Grand Strategy", "City Builder", "Colony Sim", "Farming Sim",
    "Life Sim", "Immersive Sim", "Survival Horror", "Puzzle", "Precision Platformer",
    "Racing", "Sports", "Fighting", "Rhythm", "Visual Novel", "Deckbuilding",
    "Point & Click", "4X", "Stealth", "MMORPG", "Tower Defense", "Walking Simulator",
]
SOFTWARE_GENRES = {
    "Utilities", "Animation & Modeling", "Audio Production", "Design & Illustration",
    "Education", "Photo Editing", "Video Production", "Web Publishing",
    "Software Training", "Game Development", "Accounting",
}
NON_GAME_NAME = re.compile(
    r"(?:\bplaytest\b|\bdemo\b|\bsoundtrack\b|\bdedicated server\b|"
    r"\btest server\b|\bbenchmark\b|\bSDK\b)", re.I
)


def fetch_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "GameAtlasCatalog/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def load_catalog(path: Path) -> list[dict]:
    """Read a development JSON catalog or the tracked gzip-only source snapshot."""
    path = Path(path)
    compressed = path.with_suffix(path.suffix + ".gz")
    if path.suffix != ".gz" and compressed.exists():
        path = compressed
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as source:
            return json.load(source)
    return json.loads(path.read_text(encoding="utf-8"))


def download(url: str, destination: Path, expected_hash: str | None) -> None:
    """Resume only the same pinned revision. Never expose a partial CSV as ready."""
    if destination.exists():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".part")
    offset = partial.stat().st_size if partial.exists() else 0
    headers = {"User-Agent": "GameAtlasCatalog/1.0"}
    if offset:
        headers["Range"] = f"bytes={offset}-"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=90) as response:
        mode = "ab" if offset and response.status == 206 else "wb"
        written = offset if mode == "ab" else 0
        started = time.monotonic()
        last_report = started
        with partial.open(mode) as output:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
                written += len(chunk)
                if time.monotonic() - last_report > 15:
                    print(f"Downloaded {written / 1024**2:.0f} MiB", flush=True)
                    last_report = time.monotonic()
    if expected_hash:
        digest = hashlib.sha256()
        with partial.open("rb") as input_file:
            while chunk := input_file.read(1024 * 1024):
                digest.update(chunk)
        if digest.hexdigest() != expected_hash:
            raise RuntimeError("Source SHA-256 mismatch; partial download retained for inspection")
    partial.replace(destination)


def integer(value: str | None) -> int | None:
    try:
        return max(0, int(float(value))) if value not in (None, "") else None
    except (ValueError, OverflowError):
        return None


def split_list(value: str | None) -> list[str]:
    return list(dict.fromkeys(s.strip() for s in (value or "").split(",") if s.strip()))


def publisher_credit(value: str | None) -> str | None:
    return value if value and value.strip() else None


def plain_text(value: str | None, limit: int = 700) -> str:
    text = html.unescape(re.sub(r"<[^>]*>", " ", value or ""))
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(".,;:") + "…"


def normalize(row: dict, franchises: dict[str, str]) -> dict | None:
    steam_id = integer(row.get("AppID"))
    name = html.unescape((row.get("Name") or "").strip())
    genres = split_list(row.get("Genres"))
    tags = split_list(row.get("Tags"))[:24]
    if not steam_id or not name or not tags or NON_GAME_NAME.search(name):
        return None
    if set(genres) & SOFTWARE_GENRES:
        return None
    year_match = re.search(r"\b(19\d{2}|20\d{2})\b", row.get("Release date") or "")
    positive, negative = integer(row.get("Positive")), integer(row.get("Negative"))
    total = (positive or 0) + (negative or 0)
    game = {
        "id": f"steam-{steam_id}", "steamId": steam_id, "name": name,
        "year": int(year_match.group()) if year_match else None,
        "description": plain_text(row.get("About the game")),
        "genres": genres, "tags": tags,
        "categories": split_list(row.get("Categories")),
        "platforms": [display for key, display in [("Windows", "Windows"), ("Mac", "macOS"), ("Linux", "Linux")]
                      if str(row.get(key, "")).lower() == "true"],
        "positive": positive, "negative": negative, "reviewCount": total,
        "rating": round(100 * positive / total, 1) if total and positive is not None else None,
        "popularity": None,
        "cover": row.get("Header image") or None,
        "developer": row.get("Developers") or None,
        "publisher": publisher_credit(row.get("Publishers")),
    }
    if str(steam_id) in franchises:
        game["franchise"] = franchises[str(steam_id)]
    return game


def read_source_rows(source: Path):
    csv.field_size_limit(16 * 1024 * 1024)
    with source.open(encoding="utf-8-sig", newline="") as source_file:
        reader = csv.reader(source_file)
        header = next(reader)
        # The upstream November snapshot accidentally joins these two headers,
        # while rows still contain both values. Repair the header before zipping.
        if "DiscountDLC count" in header:
            index = header.index("DiscountDLC count")
            header[index:index + 1] = ["Discount", "DLC count"]
        for values in reader:
            if len(values) != len(header):
                raise ValueError(f"CSV row {reader.line_num} has {len(values)} columns; expected {len(header)}")
            yield dict(zip(header, values))


def import_source(connection: sqlite3.Connection, source: Path, revision: str, franchises: dict) -> int:
    connection.execute("CREATE TABLE IF NOT EXISTS games (steam_id INTEGER PRIMARY KEY, reviews INTEGER, payload TEXT, revision TEXT)")
    connection.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT)")
    signature = f"{revision}:{PARSER_VERSION}:{hashlib.sha256(json.dumps(franchises, sort_keys=True).encode()).hexdigest()}"
    previous = connection.execute("SELECT value FROM metadata WHERE key='import_signature'").fetchone()
    if previous and previous[0] == signature:
        return connection.execute("SELECT count(*) FROM games").fetchone()[0]
    count = 0
    for row in read_source_rows(source):
        game = normalize(row, franchises)
        if game:
            connection.execute(
                "INSERT INTO games VALUES (?, ?, ?, ?) ON CONFLICT(steam_id) DO UPDATE SET reviews=excluded.reviews,payload=excluded.payload,revision=excluded.revision",
                (game["steamId"], game["reviewCount"], json.dumps(game, ensure_ascii=False, separators=(",", ":")), revision),
            )
            count += 1
        if count and count % 5000 == 0:
            connection.commit()
    connection.execute("DELETE FROM games WHERE revision != ?", (revision,))
    connection.execute("INSERT OR REPLACE INTO metadata VALUES ('import_signature', ?)", (signature,))
    connection.commit()
    return count


def choose_catalog(games: list[dict], limit: int) -> list[dict]:
    """Popularity-first core, followed by genre coverage and explicit anchors."""
    games.sort(key=lambda game: (-game["reviewCount"], game["steamId"]))
    if limit <= 0 or limit >= len(games):
        return games
    chosen = {game["steamId"]: game for game in games if game["steamId"] in ANCHORS}
    for game in games[:int(limit * .8)]:
        chosen[game["steamId"]] = game
    # Round-robin reserves at most 15% for coverage; remaining slots go to popularity.
    budget = int(limit * .15)
    by_tag = [[game for game in games if tag in game["tags"]] for tag in COVERAGE_TAGS]
    for rank in range(max(1, math.ceil(budget / len(COVERAGE_TAGS)))):
        for tagged in by_tag:
            if rank < len(tagged) and len(chosen) < limit:
                game = tagged[rank]
                chosen[game["steamId"]] = game
    for game in games:
        if len(chosen) >= limit:
            break
        chosen[game["steamId"]] = game
    return sorted(chosen.values(), key=lambda game: (-game["reviewCount"], game["steamId"]))[:limit]


def merge_release_platforms(game: dict, external: dict) -> list[str]:
    """Steam is authoritative for desktop OS support on existing Steam points.

    External release claims may include announced/cancelled ports. They can add
    console/mobile releases, but cannot turn a Windows-only Steam title into a
    macOS/Linux recommendation. Non-Steam records retain their source platforms.
    """
    desktop_names = {"windows", "microsoftwindows", "macos", "macosx", "osx", "linux"}
    supplemental = external.get("platforms", [])
    if game.get("steamId"):
        supplemental = [platform for platform in supplemental
                        if re.sub(r"[^a-z0-9]", "", platform.casefold()) not in desktop_names]
    return list(dict.fromkeys(game.get("platforms", []) + supplemental))


def merge_multiplatform(catalog: list[dict], entries: list[dict], *, calibration_entries: list[dict] | None = None) -> dict:
    """Enrich exact external IDs; keep standalone console identities explicit.

    Audience proxy calibration fits monotonic medians on Steam-overlap records.
    It aligns the numerical scale without claiming equivalent measurement.
    """
    by_steam = {game["steamId"]: game for game in catalog if game.get("steamId")}
    by_igdb_slug = {game.get("externalIds", {}).get("igdbSlug"): game for game in catalog if game.get("externalIds", {}).get("igdbSlug")}
    by_identity = {}
    def register_identity(game):
        by_identity[("catalog", game["id"])] = game
        for provider in ["wikidata", "igdb"]:
            value = game.get("externalIds", {}).get(provider)
            if value is not None: by_identity[(provider, str(value))] = game
        if game.get("externalIds", {}).get("igdbSlug"):
            by_igdb_slug[game["externalIds"]["igdbSlug"]] = game
    for game in catalog: register_identity(game)
    def existing_identity(game):
        for provider in ["wikidata", "igdb"]:
            value = game.get("externalIds", {}).get(provider)
            if value is not None and (provider, str(value)) in by_identity: return by_identity[(provider, str(value))]
        return by_identity.get(("catalog", game["id"])) or by_igdb_slug.get(game.get("externalIds", {}).get("igdbSlug"))
    overlap = []
    source_name = next((entry["game"].get("audience", {}).get("source") for entry in entries if entry["game"].get("audience", {}).get("source")), "external-audience")
    source_metric = "Wikimedia sitelinks" if source_name == "wikidata-sitelinks" else "IGDB user-rating count" if source_name == "igdb-rating-count" else source_name
    for entry in calibration_entries if calibration_entries is not None else entries:
        external = entry["game"]
        ids = external.get("externalIds", {}).get("steam", [])
        matched = [by_steam[steam_id] for steam_id in ids if steam_id in by_steam]
        count = external.get("audience", {}).get("count")
        if matched and count:
            reviews = max(game.get("reviewCount") or 0 for game in matched)
            prominence = max(game.get("popularity") or 0 for game in matched)
            overlap.append((count, 1 - math.exp(-reviews / 25000), prominence))
    def fit(column):
        bins = []
        if len(overlap) >= 15:
            ordered = sorted(overlap)
            width = max(15, len(ordered) // 9)
            for i in range(0, len(ordered), width):
                group = ordered[i:i + width]
                bins.append([statistics.median(math.log1p(row[0]) for row in group), statistics.median(row[column] for row in group), len(group)])
            blocks = []
            for x, y, weight in bins:
                blocks.append([x * weight, y * weight, weight])
                while len(blocks) > 1 and blocks[-2][1] / blocks[-2][2] > blocks[-1][1] / blocks[-1][2]:
                    last = blocks.pop(); previous = blocks.pop()
                    blocks.append([previous[j] + last[j] for j in range(3)])
            bins = [[x / n, y / n, n] for x, y, n in blocks]
        return bins
    bins, map_bins = fit(1), fit(2)
    def interpolate(count, knots):
        if not knots: return None
        x = math.log1p(count)
        if x <= knots[0][0]: return knots[0][1]
        for left, right in zip(knots, knots[1:]):
            if x <= right[0]:
                weight = (x - left[0]) / max(1e-9, right[0] - left[0])
                return left[1] * (1 - weight) + right[1] * weight
        return knots[-1][1]
    added, skipped_steam = 0, 0
    enriched = set()
    for entry in entries:
        external = entry["game"]
        ids = external.get("externalIds", {}).get("steam", [])
        matched = [by_steam[steam_id] for steam_id in ids if steam_id in by_steam]
        audience = dict(external.get("audience", {}))
        score = interpolate(audience.get("count", 0), bins)
        map_prominence = interpolate(audience.get("count", 0), map_bins)
        if score is not None and audience.get("count"):
            audience.update(score=round(score, 5), calibration=f"Monotonic log-{source_metric} medians fitted to overlapping Steam games' 1-exp(-reviews/25000) audience signal.", overlapGames=len(overlap), confidence="medium")
        else:
            score, map_prominence = .5, .5
            audience.update(score=.5, calibration="Explicit neutral prior: fewer than 15 overlapping source records or no measured audience count. Missing evidence is not low popularity.", overlapGames=len(overlap), confidence="low")
        if matched:
            for game in matched:
                game["platforms"] = merge_release_platforms(game, external)
                game["externalIds"] = {**game.get("externalIds", {}), **external.get("externalIds", {})}
                game["crossPlatformSource"] = external.get("source")
                game["crossPlatformAudience"] = audience
                if not game.get("franchise") and external.get("franchise"): game["franchise"] = external["franchise"]
                enriched.add(game["steamId"])
                register_identity(game)
        elif existing_identity(external) is not None:
            # Exact cross-source identity from Wikidata's IGDB external ID.
            game = existing_identity(external)
            game["platforms"] = merge_release_platforms(game, external)
            game["externalIds"] = {**game.get("externalIds", {}), **external.get("externalIds", {})}
            game["additionalSources"] = game.get("additionalSources", []) + [external.get("source")]
            for field in ["description", "cover", "developer", "franchise", "reception", "relationships"]:
                if external.get(field): game[field] = external[field]
            game["tags"] = list(dict.fromkeys(game.get("tags", []) + external.get("tags", [])))
            if score is not None: game["audience"] = audience
            if map_prominence is not None and not game.get("steamId"): game["popularity"] = round(map_prominence, 5)
            register_identity(game)
        elif ids:
            # Known Steam records below our review minimum are not reimported by
            # disguising them as console exclusives.
            skipped_steam += 1
        else:
            game = dict(external)
            game["audience"] = audience
            game["popularity"] = round(map_prominence, 5) if map_prominence is not None else None
            catalog.append(game)
            register_identity(game)
            added += 1
    return {"addedNonSteamGames": added, "enrichedSteamGames": len(enriched), "skippedIneligibleSteamGames": skipped_steam,
            "audienceCalibration": {"overlapGames": len(overlap), "minimumOverlapGames": 15, "fallback": {"audienceScore": .5, "mapProminence": .5, "confidence": "low", "reason": "Neutral prior when overlap is insufficient or no measured audience count."}, "sourceMetric": source_metric, "knots": [{"logSourceCount": round(x, 5), "audienceScore": round(y, 5), "samples": n} for x, y, n in bins],
                                   "mapProminenceKnots": [{"logSourceCount": round(x, 5), "prominence": round(y, 5), "samples": n} for x, y, n in map_bins],
                                   "definition": f"Monotonic overlap calibration of {source_metric} onto the Steam review-volume audience and map-prominence scales; distinct uncertain proxies, not Steam reviews, sales, or reception."}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=0, help="Steam catalog size; 0 exports all eligible games")
    parser.add_argument("--min-reviews", type=int, default=50)
    parser.add_argument("--revision", default=PINNED_REVISION)
    parser.add_argument("--refresh", action="store_true", help="Resolve latest public source revision and download if new")
    parser.add_argument("--source", type=Path, help="Use an existing CSV rather than downloading")
    parser.add_argument("--cache", type=Path, default=ROOT / ".cache")
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "data")
    args = parser.parse_args()
    revision, source_date, source_hash = args.revision, PINNED_DATE, PINNED_SHA256
    if args.refresh:
        info = fetch_json(f"https://huggingface.co/api/datasets/{DATASET}")
        revision, source_date = info["sha"], info.get("lastModified")
        source_hash = None
        tree = fetch_json(f"https://huggingface.co/api/datasets/{DATASET}/tree/{revision}")
        for item in tree:
            if item.get("path") == "games.csv":
                source_hash = item.get("lfs", {}).get("oid")
    elif revision != PINNED_REVISION:
        source_date, source_hash = None, None
    args.cache.mkdir(parents=True, exist_ok=True)
    source = args.source or args.cache / f"steam-games-{revision[:8]}.csv"
    source_url = f"{SOURCE_URL}/resolve/{revision}/games.csv"
    if not source.exists():
        download(source_url, source, source_hash)
    franchises = json.loads((Path(__file__).with_name("franchise_overrides.json")).read_text())
    connection = sqlite3.connect(args.cache / "games.sqlite")
    imported = import_source(connection, source, revision, franchises["steamIds"])
    games = [json.loads(row[0]) for row in connection.execute(
        "SELECT payload FROM games WHERE reviews >= ? ORDER BY reviews DESC, steam_id ASC", (args.min_reviews,)
    )]
    supplement_path = Path(__file__).with_name("catalog-supplements.json")
    supplements = json.loads(supplement_path.read_text()).get("entries", []) if supplement_path.exists() else []
    by_id = {game["steamId"]: game for game in games}
    for entry in supplements:
        game = entry["game"].copy()
        if game["reviewCount"] >= args.min_reviews:
            if str(game["steamId"]) in franchises["steamIds"]:
                game["franchise"] = franchises["steamIds"][str(game["steamId"])]
            by_id[game["steamId"]] = game
    patches_path = Path(__file__).with_name("metadata-patches.json")
    patches = json.loads(patches_path.read_text()).get("entries", []) if patches_path.exists() else []
    for patch in patches:
        if patch["steamId"] in by_id:
            game = by_id[patch["steamId"]]
            for field, value in patch["fields"].items():
                if field in {"description", "cover"} and (not game.get(field) or field in patch.get("replaceFields", [])) and value:
                    game[field] = value
    games = list(by_id.values())
    catalog = choose_catalog(games, args.limit)
    max_reviews = max((game["reviewCount"] for game in games), default=1)
    for game in catalog:
        game["popularity"] = round(math.log1p(game["reviewCount"]) / math.log1p(max_reviews), 5)
        game["description"] = game["description"] or None
    annotations_path = Path(__file__).with_name("console-annotations.json")
    annotation_data = json.loads(annotations_path.read_text()) if annotations_path.exists() else {"entries": []}
    def annotation_key(name): return name.casefold().replace("’", "'").strip()
    annotations = {annotation_key(entry["name"]): entry for entry in annotation_data["entries"]}
    artwork_path = Path(__file__).with_name("console-art.json")
    artwork_data = json.loads(artwork_path.read_text()) if artwork_path.exists() else {"entries": []}
    artwork = {annotation_key(entry["name"]): entry for entry in artwork_data["entries"]}
    annotation_by_wikidata = {entry["wikidataId"]: annotations[annotation_key(entry["name"])] for entry in artwork_data["entries"] if entry.get("wikidataId") and annotation_key(entry["name"]) in annotations}
    annotated_ids = []
    multiplatform_sources = []
    multiplatform_stats = {"addedNonSteamGames": 0, "enrichedSteamGames": 0}
    calibration_sources = []
    for filename in ["wikidata-catalog.json", "igdb-catalog.json", "console-expansion.json", "console-expansion-3.json"]:
        extra_path = Path(__file__).with_name(filename)
        if not extra_path.exists(): continue
        extra = json.loads(extra_path.read_text())
        is_console_expansion = filename in {"console-expansion.json", "console-expansion-3.json"}
        if is_console_expansion and extra.get("reviewed") is not True:
            raise ValueError("Console expansion is pending source review; candidate files cannot enter the catalog")
        for entry in extra.get("entries", []):
            game = entry["game"]
            # Expansion records already carry reviewed, frozen source prose.
            # Legacy name-based benchmark annotations must not replace it.
            annotation = None if is_console_expansion else (annotations.get(annotation_key(game["name"])) or annotation_by_wikidata.get(game.get("externalIds", {}).get("wikidata")))
            if annotation and (not annotation.get("year") or game.get("year") == annotation["year"]):
                game["tags"] = list(dict.fromkeys(annotation["tags"] + game.get("tags", [])))
                game["description"] = annotation["description"]
                if annotation.get("franchise"): game["franchise"] = annotation["franchise"]
                game["editorialMetadata"] = {key: value for key, value in annotation.items() if key not in {"description", "tags"}} | {"checkedAt": annotation_data.get("checkedAt"), "fields": ["description", "tags"] + (["franchise"] if annotation.get("franchise") else [])}
                cover_entry = artwork.get(annotation_key(annotation["name"]))
                if cover_entry:
                    game["cover"] = cover_entry["cover"]
                    game["artworkSource"] = {key: value for key, value in cover_entry.items() if key not in {"name", "cover"}} | {"fetchedAt": artwork_data.get("fetchedAt")}
                annotated_ids.append(game["id"])
        entries = extra.get("entries", [])
        # New console-only pages have no Steam overlap of their own. Reuse
        # measured overlap from the same source metric for calibration without
        # merging those reference records a second time or altering old prose.
        metric = next((entry["game"].get("audience", {}).get("source") for entry in entries), None)
        references = [entry for entry in calibration_sources
                      if entry["game"].get("audience", {}).get("source") == metric]
        stats = merge_multiplatform(catalog, entries, calibration_entries=references + entries if references else None)
        calibration_sources.extend(entries)
        multiplatform_sources.append({key: value for key, value in extra.items() if key != "entries"} | stats)
        for key in multiplatform_stats: multiplatform_stats[key] += stats.get(key, 0)
    correction_stats = apply_catalog_corrections(catalog)
    partial_catalog = args.limit > 0 or args.min_reviews > 50 or args.source is not None
    enrichment_stats = apply_catalog_enrichment(catalog, allow_missing=partial_catalog)
    console_metadata_stats = apply_console_metadata_reviews(catalog, allow_missing=partial_catalog)
    apply_steam_product_reviews(catalog, allow_missing=partial_catalog)
    args.output.mkdir(parents=True, exist_ok=True)
    found = {game["steamId"] for game in catalog if game.get("steamId")}
    meta = {
        "source": "Fronkon Games Steam Games Dataset (Steam Store + SteamSpy)",
        "sourceUrl": SOURCE_URL, "downloadUrl": source_url, "revision": revision,
        "sourceDate": source_date, "sourceSha256": source_hash, "datasetLicense": "MIT (dataset card)",
        "count": len(catalog), "importedGames": imported, "eligibleGames": len(games),
        "minReviews": args.min_reviews,
        "selection": "All Steam games with at least the configured review minimum." if args.limit <= 0 else "80% most-reviewed core, Steam-tag coverage, explicit benchmark anchors; remaining places by review count.",
        "steamGames": len(catalog) - multiplatform_stats["addedNonSteamGames"],
        "steamPublisherCredits": {
            "gamesWithCredit": sum(bool(game.get("publisher")) for game in catalog if game.get("steamId")),
            "definition": "Publisher credits copied from the imported Steam dataset's Publishers column or from an official Steam Store supplement. These are source-reported credits.",
        },
        "multiplatform": multiplatform_stats, "additionalSources": multiplatform_sources,
        "consoleCoverage": coverage_summary(catalog),
        "reviewedPlatformCorrections": correction_stats,
        "metadataEnrichment": enrichment_stats,
        "consoleMetadataReview": console_metadata_stats,
        "editorialConsoleMetadata": {"count": len(annotated_ids), "definition": annotation_data.get("definition"), "gameIds": annotated_ids},
        "popularityDefinition": "Steam: log(1 + positive + negative reviews) / log(1 + maximum eligible reviews). Non-Steam map prominence is a monotonic overlap calibration onto that Steam scale; neutral 0.5 prior with low confidence when evidence is insufficient. Distinct source proxies, not sales, owners, or current players.",
        "ratingDefinition": "100 * positive / (positive + negative). Raw positive-review percentage; null without reviews. Not a critic score.",
        "platformDefinition": "Steam is authoritative for Windows/macOS/Linux support on Steam records. Exact-identity source imports are followed by released-platform evidence review and publisher-backed corrections. Original platform arrays and review sources remain in per-game metadataEnrichment. Historical release platforms do not guarantee current regional purchasing availability.",
        "franchiseDefinition": "Explicit Steam-app-ID editorial groups in scripts/franchise_overrides.json; absent means unclassified, not necessarily a standalone game.",
        "tagsDefinition": "Steam community tags and mapped non-Steam genres retain their source order. Exact-identity gameplay enrichment adds supported mechanics, style and play-mode tags from original factual source descriptions, identity-checked gameplay sections and explicitly scoped game modes. Per-game gameplayEnrichment retains original tags, added tags and source evidence. Authored discovery summaries do not establish mechanics. No generated reviews or ratings.",
        "supplements": [{key: value for key, value in entry.items() if key != "game"} | {"steamId": entry["game"]["steamId"]}
                        for entry in supplements if entry["game"]["steamId"] in found],
        "metadataPatches": [{key: value for key, value in patch.items() if key != "fields"} | {"fields": list(patch["fields"])}
                            for patch in patches if patch["steamId"] in found],
        "missingAnchorSteamIds": sorted(ANCHORS - found),
        "limitations": [
            "A dated Steam catalog snapshot; review counts and availability are not live.",
            "Console/non-Steam coverage is a curated open-data supplement, not an exhaustive all-platform catalog. Wikidata metadata is thinner than Steam tags; IGDB enrichment requires configured credentials.",
            "Review-volume popularity varies by audience, region, age, and business model; it is not a universal popularity measure.",
            "Community tags and publisher descriptions can be incomplete, inconsistent, or subjective.",
            "Descriptions are shortened upstream store descriptions; ratings, titles, and counts are never invented.",
            "Franchise annotation combines selected editorial Steam groups with supplemental source series; coverage and granularity remain inconsistent.",
            "Source excludes DLC in principle; importer additionally removes tagged software, demos, playtests, soundtracks, and dedicated servers. Edition deduplication is incomplete.",
            "Store artwork is linked from Steam's CDN and retains its respective owners' rights. Dataset licensing does not grant ownership of artwork.",
        ],
    }
    # Keep the accepted additions when rebuilding from the pinned CSV. A
    # source refresh can collide with these IDs and must be reconciled first.
    from release_catalog import LEDGER, replay
    if LEDGER.exists() and not partial_catalog:
        replay(catalog, meta, json.loads(LEDGER.read_text()))
    catalog_bytes = (json.dumps(catalog, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    (args.output / "games.json").write_bytes(catalog_bytes)
    (args.output / "games.json.gz").write_bytes(gzip.compress(catalog_bytes, compresslevel=9, mtime=0))
    (args.output / "catalog-meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
    print(f"Exported {len(catalog):,} real games: {len(catalog)-multiplatform_stats['addedNonSteamGames']:,} Steam + {multiplatform_stats['addedNonSteamGames']:,} non-Steam; {multiplatform_stats['enrichedSteamGames']:,} Steam entries enriched with release platforms. {imported:,} imported.")
    if meta["missingAnchorSteamIds"]:
        print("Missing benchmark anchors:", meta["missingAnchorSteamIds"])


if __name__ == "__main__":
    main()
