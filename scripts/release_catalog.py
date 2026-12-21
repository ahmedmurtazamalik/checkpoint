"""Prepare, review and apply weekly discovery data without replacing the pinned catalog."""
from __future__ import annotations

import argparse
from datetime import date, datetime
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from console_coverage import coverage_summary

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "dist/data"
STATE = ROOT / ".cache/releases"
LEDGER = ROOT / "scripts/catalog-releases.json"
TZ = ZoneInfo("Asia/Karachi")
MIN_REVIEWS = 50  # Historical ledger, refreshes and editorial shortlist.
WEEKLY_LIMIT = 20
EDITORIAL_LIMIT = 5
EXCLUDED = re.compile(r"\b(?:demo|prologue|playtest|soundtrack|benchmark|dedicated server|test server|sdk)\b", re.I)
EDITION = re.compile(r"\b(?:(?:deluxe|ultimate|complete|definitive|standard|gold|collector['’]?s|special|game of the year) edition|goty)\W*$", re.I)


def read(path, default=None):
    if not path.exists() and default is not None:
        return default
    with (gzip.open(path, "rt", encoding="utf8") if path.suffix == ".gz" else path.open(encoding="utf8")) as source:
        return json.load(source)


def encode(value, pretty=False):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False,
                       **({"indent": 2} if pretty else {"separators": (",", ":")})) + "\n").encode()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name("." + path.name + ".new")
    temporary.write_bytes(data)
    temporary.replace(path)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def safe_url(url):
    try:
        parts = urlsplit(url)
        return bool(parts.scheme == "https" and parts.hostname and "." in parts.hostname
                    and not parts.username and not parts.password)
    except (TypeError, ValueError):
        return False


def title_key(text):
    return re.sub(r"[\W_]+", "", EDITION.sub("", text).casefold())


def valid_reviews(game):
    p, n = game.get("positive"), game.get("negative")
    return (type(p) is int and type(n) is int and min(p, n) >= 0 and
            p + n == game.get("reviewCount") and p + n >= MIN_REVIEWS)


def steam_tier(game):
    """Keep the low review floor for older ledger entries, not new admissions."""
    if not valid_reviews(game) or game["positive"] * 100 < game["reviewCount"] * 70:
        return None
    if game["reviewCount"] >= 200:
        return "standard"
    if "Indie" in game.get("genres", []) and game["positive"] * 100 >= game["reviewCount"] * 90:
        return "editorial"
    return None


def candidates(queue, games, today, approvals):
    """Use exact IDs. Quarantine title collisions and uncertain platform links."""
    known = {game["id"] for game in games}
    names = {title_key(game["name"]) for game in games}
    aliases = set()
    for game in games:
        external = game.get("externalIds", {})
        for key in ("steam", "igdb"):
            values = external.get(key, [])
            for value in values if isinstance(values, list) else [values]:
                aliases.add(f"{key}-{value}")
    result = []
    for key, row in sorted(queue["entries"].items()):
        game = row.get("game", {})
        if key in known or key in aliases or not game or key != game.get("id") or key != row.get("id"):
            continue
        if not row.get("name") or row["name"] != game.get("name") or title_key(row["name"]) in names:
            continue
        if EXCLUDED.search(row["name"]) or not title_key(row["name"]):
            continue
        if not game.get("description") or not game.get("tags") or not game.get("platforms"):
            continue
        if not safe_url(row.get("sourceUrl")) or not row.get("releaseDate"):
            continue
        if date.fromisoformat(row["releaseDate"]) > today or game.get("year") != int(row["releaseDate"][:4]):
            continue
        if key.startswith("steam-"):
            tier = steam_tier(game)
            if not safe_url(game.get("cover")) or row["status"] != "ready" or key != f"steam-{game.get('steamId')}" or not tier:
                continue
            if tier == "editorial":
                row = dict(row, editorial=True)
            if not re.match(r"^https://store\.steampowered\.com/app/" + str(game["steamId"]) + r"(?:/|$)", row["sourceUrl"]):
                continue
        elif key.startswith("igdb-"):
            proof = approvals.get(key, {})
            if (row["status"] != "held" or row.get("reason") != "console-review" or
                    key != f"igdb-{game.get('externalIds', {}).get('igdb')}" or game.get("url") != row["sourceUrl"] or
                    game.get("steamId") or game.get("externalIds", {}).get("steam") or
                    proof.get("sha256") != hashlib.sha256(encode(game)).hexdigest() or
                    not safe_url(proof.get("evidence")) or urlsplit(proof["evidence"]).hostname.endswith("igdb.com")):
                continue
            row = dict(row, independentReview=proof, editorial=True)
        else:
            continue
        names.add(title_key(game["name"]))
        result.append(row)
    # Keep older qualified games moving while reserving space for recent launches.
    result.sort(key=lambda entry: (entry.get("firstSeen", ""), entry["id"]))
    recent = sorted(result, key=lambda entry: (entry["releaseDate"], entry["game"].get("reviewCount") or 0), reverse=True)
    ranked = list({item["id"]: item for pair in zip(recent, result) for item in pair}.values())
    standard = [r for r in ranked if not r.get("editorial")]
    special = [r for r in ranked if r.get("editorial")][:EDITORIAL_LIMIT]
    split = max(0, WEEKLY_LIMIT - len(special))
    return standard[:split] + special + standard[split:]


def weekly_rows(ready, games, today, limit):
    # Reruns and manual refreshes share the same Monday-to-Sunday budget.
    week = today.isocalendar()[:2]
    added = [g for g in games if g.get("addedOn") and date.fromisoformat(g["addedOn"]).isocalendar()[:2] == week]
    used = sum(not g.get("steamId") or (g.get("reviewCount") or 0) < 200 for g in added)
    selected = []
    for row in ready:
        if len(selected) >= min(limit, WEEKLY_LIMIT - len(added)):
            break
        if row.get("editorial"):
            if used >= EDITORIAL_LIMIT:
                continue
            used += 1
        selected.append(row)
    return selected


def author_input(row):
    game = row["game"]
    source = row["sourceUrl"]
    return {key: game.get(key) for key in ("id", "name", "year", "steamId", "genres", "tags", "developer")} | {
        "editorial": bool(row.get("editorial")), "reviewCount": game.get("reviewCount"),
        "rating": game.get("rating"), "canonicalDescription": game["description"],
        "sourceDescriptionSha256": digest(game["description"]),
        "sourceText": f"[Store or catalog description; {source}]\n{game['description']}",
        "sourceUrls": [source], "needsResearch": False,
    }


def rating_fields(game, maximum):
    p, n = game["positive"], game["negative"]
    return dict(positive=p, negative=n, reviewCount=p+n, rating=round(100*p/(p+n), 1),
                popularity=round(math.log1p(p+n)/math.log1p(maximum), 5))


def replay(games, meta, ledger):
    """Replay the additions and measured review totals after the frozen baseline."""
    by_id = {game["id"]: game for game in games}
    if len(by_id) != len(games) or ledger["version"] != 1:
        raise ValueError("Invalid catalog or ledger")
    for row in ledger["additions"]:
        game = dict(row["game"])
        old = by_id.get(game["id"])
        if old:
            if old.get("releaseSource") != row["sourceUrl"] or old["name"] != game["name"]:
                raise ValueError("Conflicting baseline identity " + game["id"])
            continue
        game.update(releaseSource=row["sourceUrl"], addedOn=row["addedOn"])
        if not game.get("steamId"):
            game["popularity"] = 0.5
            game["audience"] = dict(game.get("audience") or {}, score=0.5, confidence="low")
        by_id[game["id"]] = game
        games.append(game)
    for key, row in ledger["reviews"].items():
        game = by_id.get(key)
        if not game or game["name"] != row["name"] or key != f"steam-{game.get('steamId')}" or not valid_reviews(row):
            raise ValueError("Conflicting review identity " + key)
        game.update({k: row[k] for k in ("positive", "negative", "reviewCount")})
    maximum = max((game.get("reviewCount") or 0 for game in games if game.get("steamId")), default=1)
    changed = set(ledger["reviews"]) | {r["game"]["id"] for r in ledger["additions"]}
    for key in changed:
        game = by_id[key]
        if game.get("steamId"):
            game.update(rating_fields(game, maximum))
    steam = [g for g in games if g.get("steamId")]
    meta.update(count=len(games), eligibleGames=len(games), steamGames=len(steam),
                consoleCoverage=coverage_summary(games))
    meta["steamPublisherCredits"]["gamesWithCredit"] = sum(bool(g.get("publisher")) for g in steam)
    meta["multiplatform"]["addedNonSteamGames"] = len(games) - len(steam)
    meta["releaseUpdates"] = {"source": "scripts/catalog-releases.json", "asOf": ledger["asOf"],
                              "added": len(ledger["additions"]), "refreshed": len(ledger["reviews"])}


def apply_release(rows, queue, games, summaries, today, state):
    # Validate each new summary using the same rules as production before changing files.
    selected = {}
    if summaries.exists():
        for line in summaries.read_text().splitlines():
            if line.strip():
                record = json.loads(line)
                selected[record["id"]] = record
    additions, prose = [], []
    for row in rows:
        record = selected.get(row["id"], {})
        if (record.get("status") != "complete" or record.get("name") != row["name"]
                or record.get("sourceDescriptionSha256") != digest(row["game"]["description"])
                or row["sourceUrl"] not in record.get("sources", [])):
            continue
        additions.append({k: row[k] for k in ("game", "sourceUrl", "sources", "lastChecked",
                                               "releaseDate", "independentReview") if k in row} | {"addedOn": str(today)})
        prose.append(record)
    ledger = read(LEDGER, {"version": 1, "additions": [], "reviews": {}})
    known = {game["id"]: game for game in games}
    refreshes = 0
    for key, row in sorted(queue["entries"].items()):
        if row.get("status") != "refresh" or key not in known:
            continue
        source, target = row.get("game", {}), known[key]
        if (source.get("id") != key or target.get("steamId") != source.get("steamId")
                or not re.match(r"^https://store\.steampowered\.com/app/" + str(source.get("steamId")) + r"(?:/|$)", row.get("sourceUrl") or "")
                or source.get("name") != target["name"] or not valid_reviews(source)
                or not row.get("sources") or not all(map(safe_url, row["sources"]))):
            continue
        old = ledger["reviews"].get(key)
        if old and old["lastChecked"] >= row["lastChecked"]:
            continue
        if all(source[k] == target.get(k) for k in ("positive", "negative")):
            continue
        ledger["reviews"][key] = {k: source[k] for k in ("name", "positive", "negative", "reviewCount")} | {
            "lastChecked": row["lastChecked"], "sources": row["sources"]}
        refreshes += 1
    stats = {"added": [row["game"]["id"] for row in additions], "refreshed": refreshes,
             "awaitingSummaries": len(rows) - len(additions)}
    if not additions and not refreshes:
        write(state / "batch.json", encode(stats, True))
        return stats
    ledger["additions"].extend(additions)
    ledger["asOf"] = str(today)
    meta = read(DATA / "catalog-meta.json")
    replay(games, meta, ledger)
    catalog_bytes = encode(games)
    compressed = gzip.compress(catalog_bytes, compresslevel=9, mtime=0)
    if len(compressed) >= 32 * 1024**2:
        raise ValueError("Split the compressed catalog before reaching the source size budget")
    if not additions:
        # Review totals cannot affect text vectors or map positions. Only
        # rebind a verified previous catalog after comparing every other field.
        embeddings = DATA / "similarity-embeddings.json"
        if embeddings.exists():
            descriptor = read(embeddings)
            original = gzip.decompress((DATA / "games.json.gz").read_bytes())
            def fixed(game):
                return {k: v for k, v in game.items() if k not in
                        {"positive", "negative", "rating", "reviewCount", "popularity"}}
            if (descriptor["catalogSha256"] != hashlib.sha256(original).hexdigest() or
                    list(map(fixed, json.loads(original))) != list(map(fixed, games))):
                raise ValueError("Unexpected catalog change during review refresh")
            descriptor["catalogSha256"] = hashlib.sha256(catalog_bytes).hexdigest()
            write(embeddings, encode(descriptor, True))
    if prose:
        subprocess.run(["node", "scripts/append-release-summaries.mjs"], cwd=ROOT, check=True,
                       input=encode({"games": [row["game"] for row in additions], "summaries": prose}))
    write(LEDGER, encode(ledger, True))
    write(DATA / "games.json.gz", compressed)
    write(DATA / "games.json", catalog_bytes)
    write(DATA / "catalog-meta.json", encode(meta, True))
    write(state / "batch.json", encode(stats, True))
    return stats


def public_item(row):
    result = {"name": row["name"], "id": row["id"]}
    if safe_url(row.get("sourceUrl")):
        result["url"] = row["sourceUrl"]
    if row.get("game", {}).get("cover") and safe_url(row["game"]["cover"]):
        result["cover"] = row["game"]["cover"]
    if row.get("releaseDate"):
        result["releaseDate"] = row["releaseDate"]
    return result


def report(queue, games, ready, today, previous, sha, limit=12):
    date_key = str(today)
    history = {day["date"]: day for day in previous.get("days", []) if day["date"] <= date_key}
    known = {game["id"] for game in games}
    items = [row for row in queue["entries"].values() if row["id"] not in known and row.get("name")
             and safe_url(row.get("sourceUrl"))]
    future = sorted((r for r in items if r["status"] == "upcoming" and (r.get("releaseDate") or "") >= date_key),
                    key=lambda r: (not r.get("lastChecked"), r["releaseDate"], r["name"]))
    pending = sorted((r for r in items if r["status"] == "pending" and r.get("releaseDate") and r.get("lastChecked")
                      and r["releaseDate"] <= date_key),
                     key=lambda r: r.get("firstSeen", ""), reverse=True)
    added = [{"name": game["name"], "id": game["id"]} for game in games if game.get("addedOn") == date_key]
    upcoming = [r for r in ready[:WEEKLY_LIMIT] if r["id"] not in known]
    # Lead with fresh, widely reviewed arrivals. Selection itself retains the
    # queue's balance between recent launches and older waiting games.
    prior = next((history[k] for k in sorted(history, reverse=True) if k < date_key), {})
    seen = {r["id"] for r in prior.get("next", [])}
    upcoming.sort(key=lambda r: (r["id"] in seen, -(r.get("reviewCount") or 0), r["name"]))
    groups = {"next": upcoming, "upcoming": future, "pending": pending, "added": added}
    day = {"date": date_key, "counts": {k: len(v) for k, v in groups.items()}}
    for key, rows in groups.items():
        day[key] = [public_item(r) for r in rows[:None if key in {"next", "added"} else limit]]
    def titles(rows):
        names = [r["name"] for r in rows[:2]]
        return " and ".join(names)
    if added:
        summary = f"You can now explore {titles(added)} on the map."
    elif upcoming and prior and upcoming[0]["id"] not in seen:
        arrivals = [r for r in upcoming if r["id"] not in seen]
        summary = f"New to the review queue today — {titles(arrivals)}."
    elif upcoming and future and prior:
        summary = f"We’re watching for {future[0]['name']} while we review {upcoming[0]['name']} for the map."
    elif upcoming:
        summary = f"{titles(upcoming)} {'is' if len(upcoming) == 1 else 'are'} in line for the next catalog review."
    elif future:
        summary = f"We’re tracking release dates for {titles(future)}."
    elif pending:
        summary = f"We’re checking the details for {titles(pending)}."
    else:
        summary = "No new games qualified for the map today."
    if queue["lastRun"]["status"] == "partial":
        summary += " Some sources could not be checked today."
    day["summary"] = summary
    history[date_key] = day
    return {"version": 1, "catalogSha256": sha, "days": [history[k] for k in sorted(history, reverse=True)[:30]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "apply", "report"])
    parser.add_argument("--state", type=Path, default=STATE)
    parser.add_argument("--limit", type=int, default=WEEKLY_LIMIT)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/updates.json")
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    if args.limit <= 0:
        parser.error("Expected a positive batch size")
    today = datetime.now(TZ).date()
    queue = read(args.state / "queue.json")
    if queue["version"] != 1 or queue["lastRun"]["status"] not in ("ok", "partial"):
        raise ValueError("The last discovery run failed, preserving the previous report")
    last = datetime.fromisoformat(queue["updatedAt"].replace("Z", "+00:00")).astimezone(TZ)
    if (today - last.date()).days not in (0, 1):
        raise ValueError("Refresh discovery before publishing a stale queue")
    games = read(DATA / "games.json.gz")
    ready = candidates(queue, games, today, read(ROOT / "scripts/release-approvals.json", {}))
    if args.action == "prepare":
        rows = [author_input(r) for r in weekly_rows(ready, games, today, args.limit)]
        write(args.state / "input.jsonl", b"".join(map(encode, rows)))
        print(f"{len(rows)} selected from {len(ready)} eligible candidates")
    elif args.action == "apply":
        print(json.dumps(apply_release(weekly_rows(ready, games, today, args.limit), queue, games, args.state / "summaries.jsonl", today, args.state)))
    else:
        previous = read(args.previous or args.output, {"days": []})
        # Preserve previously published map links alongside discovery history.
        bundled = ROOT / "dist/updates.json"
        if args.previous and bundled.exists():
            previous["days"].extend(day for day in read(bundled)["days"] if day.get("added"))
        sha = hashlib.sha256(gzip.decompress((DATA / "games.json.gz").read_bytes())).hexdigest()
        payload = report(queue, games, ready, today, previous, sha)
        write(args.output, encode(payload, True))
        print(json.dumps(payload["days"][0]["counts"]))


if __name__ == "__main__":
    main()
