#!/usr/bin/env python3
"""Build an attributed, real-game catalog from Fronkon Games' Steam snapshot.

Python standard library only. Downloads are resumable, imports checkpoint into
SQLite, and changing --limit reuses the local cache without network access.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DATASET = "FronkonGames/steam-games-dataset"
SOURCE_URL = f"https://huggingface.co/datasets/{DATASET}"
PINNED_REVISION = "6c21457b9ebf0a6a7f5b91e11281d65d456ea30e"
PINNED_DATE = "2026-11-08T17:50:53.000Z"
PINNED_SHA256 = "1b48008b01a799d82385d6e66ba0cb65dd477b6aa4b6c2ec8c443025ab6880ad"
PARSER_VERSION = 2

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
    }
    if str(steam_id) in franchises:
        game["franchise"] = franchises[str(steam_id)]
    return game


def import_source(connection: sqlite3.Connection, source: Path, revision: str, franchises: dict) -> int:
    connection.execute("CREATE TABLE IF NOT EXISTS games (steam_id INTEGER PRIMARY KEY, reviews INTEGER, payload TEXT, revision TEXT)")
    connection.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT)")
    signature = f"{revision}:{PARSER_VERSION}:{hashlib.sha256(json.dumps(franchises, sort_keys=True).encode()).hexdigest()}"
    previous = connection.execute("SELECT value FROM metadata WHERE key='import_signature'").fetchone()
    if previous and previous[0] == signature:
        return connection.execute("SELECT count(*) FROM games").fetchone()[0]
    csv.field_size_limit(16 * 1024 * 1024)
    count = 0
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
            game = normalize(dict(zip(header, values)), franchises)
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=5000, help="Catalog size; 0 exports all eligible games")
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
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "games.json").write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")) + "\n")
    found = {game["steamId"] for game in catalog}
    meta = {
        "source": "Fronkon Games Steam Games Dataset (Steam Store + SteamSpy)",
        "sourceUrl": SOURCE_URL, "downloadUrl": source_url, "revision": revision,
        "sourceDate": source_date, "sourceSha256": source_hash, "datasetLicense": "MIT (dataset card)",
        "count": len(catalog), "importedGames": imported, "eligibleGames": len(games),
        "minReviews": args.min_reviews,
        "selection": "80% most-reviewed core, Steam-tag coverage, explicit benchmark anchors; remaining places by review count.",
        "popularityDefinition": "log(1 + positive + negative Steam/SteamSpy reviews) / log(1 + maximum reviews in eligible snapshot). A review-volume proxy, not sales, owners, or current players.",
        "ratingDefinition": "100 * positive / (positive + negative). Raw positive-review percentage; null without reviews. Not a critic score.",
        "platformDefinition": "Steam desktop operating systems only, as reported in source. Console availability is not represented.",
        "franchiseDefinition": "Explicit Steam-app-ID editorial groups in scripts/franchise_overrides.json; absent means unclassified, not necessarily a standalone game.",
        "tagsDefinition": "Up to the first 24 upstream Steam community tags, retaining upstream order. No AI-generated tags.",
        "supplements": [{key: value for key, value in entry.items() if key != "game"} | {"steamId": entry["game"]["steamId"]}
                        for entry in supplements if entry["game"]["steamId"] in found],
        "metadataPatches": [{key: value for key, value in patch.items() if key != "fields"} | {"fields": list(patch["fields"])}
                            for patch in patches if patch["steamId"] in found],
        "missingAnchorSteamIds": sorted(ANCHORS - found),
        "limitations": [
            "A dated Steam catalog snapshot; review counts and availability are not live.",
            "Steam-only coverage omits console exclusives and games unavailable on Steam.",
            "Review-volume popularity varies by audience, region, age, and business model; it is not a universal popularity measure.",
            "Community tags and publisher descriptions can be incomplete, inconsistent, or subjective.",
            "Descriptions are shortened upstream store descriptions; ratings, titles, and counts are never invented.",
            "Franchise annotation covers selected major series only; most entries remain unclassified.",
            "Source excludes DLC in principle; importer additionally removes tagged software, demos, playtests, soundtracks, and dedicated servers. Edition deduplication is incomplete.",
            "Store artwork is linked from Steam's CDN and retains its respective owners' rights. Dataset licensing does not grant ownership of artwork.",
        ],
    }
    (args.output / "catalog-meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
    print(f"Exported {len(catalog):,} real games from {len(games):,} eligible cached records; {imported:,} imported.")
    if meta["missingAnchorSteamIds"]:
        print("Missing benchmark anchors:", meta["missingAnchorSteamIds"])


if __name__ == "__main__":
    main()
