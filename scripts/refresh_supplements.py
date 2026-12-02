#!/usr/bin/env python3
"""Refresh explicitly selected incomplete catalog rows from official Steam pages.

This is intentionally small and opt-in, not a full-store scraper. App details
come from Steam's public app-details endpoint; tags and global review totals
come from the public store page's own structured review component.
"""
import argparse
from datetime import datetime, timezone
import html
import json
from pathlib import Path
import re
import time
import urllib.request

from build_catalog import plain_text, publisher_credit


def read_url(url):
    request = urllib.request.Request(url, headers={
        "User-Agent": "GameAtlasCatalog/1.0",
        "Cookie": "birthtime=0; lastagecheckage=1-January-1990; wants_mature_content=1",
    })
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8")


def extract_game(app_id, details_text, page):
    details = json.loads(details_text)[str(app_id)]["data"]
    tags = [html.unescape(re.sub(r"<[^>]+>", "", tag)).strip()
            for tag in re.findall(r'class="app_tag"[^>]*>(.*?)</a>', page, re.S)]
    props_match = re.search(r'data-featuretarget="appreviews"\s+data-props="([^"]+)"', page)
    if not tags or not props_match:
        raise ValueError(f"Missing Steam tags/review summary for app {app_id}; refusing to invent them")
    props = json.loads(html.unescape(props_match.group(1)))
    summary = props["filter_options"]
    positive, negative = summary["nReviewsPositive"], summary["nReviewsNegative"]
    total = positive + negative
    year = re.search(r"\b(19\d{2}|20\d{2})\b", details.get("release_date", {}).get("date", ""))
    return {
        "id": f"steam-{app_id}", "steamId": app_id, "name": details["name"],
        "year": int(year.group()) if year else None,
        "description": plain_text(details.get("about_the_game")),
        "genres": [genre["description"] for genre in details.get("genres", [])],
        "tags": list(dict.fromkeys(tags))[:24],
        "categories": [category["description"] for category in details.get("categories", [])],
        "platforms": [name for key, name in [("windows", "Windows"), ("mac", "macOS"), ("linux", "Linux")]
                      if details.get("platforms", {}).get(key)],
        "positive": positive, "negative": negative, "reviewCount": total,
        "rating": round(100 * positive / total, 1) if total else None,
        "popularity": None, "cover": details.get("header_image"),
        "developer": ", ".join(details.get("developers", [])) or None,
        "publisher": publisher_credit(", ".join(details.get("publishers") or [])),
        "metadataSource": "Official Steam Store supplement",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--appid", type=int, action="append", default=[])
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("catalog-supplements.json"))
    parser.add_argument("--from-cache", type=Path, help="Offline audit/rebuild from cached app-ID-details.json and app-ID-store.html")
    args = parser.parse_args()
    entries = []
    for app_id in args.appid or [1030300]:
        store_url = f"https://store.steampowered.com/app/{app_id}/?l=english&cc=us"
        details_url = f"https://store.steampowered.com/api/appdetails?appids={app_id}&l=english&cc=us"
        if args.from_cache:
            details_text = (args.from_cache / f"{app_id}-details.json").read_text()
            page = (args.from_cache / f"{app_id}-store.html").read_text()
        else:
            details_text, page = read_url(details_url), read_url(store_url)
        game = extract_game(app_id, details_text, page)
        entries.append({
            "game": game, "sourceUrl": store_url, "detailsUrl": details_url,
            "fetchedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "reviewDefinition": "Global positive/negative totals from Steam appreviews component filter_options, all languages and purchase types.",
            "reason": "Upstream bulk snapshot contains blank tags and zero reviews for this known released game.",
        })
        print(f"Refreshed {game['name']}: {game['reviewCount']:,} real reviews, {len(game['tags'])} tags")
        time.sleep(.4)
    args.output.write_text(json.dumps({"entries": entries}, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
