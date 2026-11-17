#!/usr/bin/env python3
"""Fill missing descriptions/artwork for an existing catalog from official Steam.

Only empty fields are requested and only fields actually returned are recorded.
The bulk snapshot's review counts and tags are preserved.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time

from build_catalog import ANCHORS, ROOT, plain_text, load_catalog
from refresh_supplements import read_url


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=ROOT / "dist/data/games.json")
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("metadata-patches.json"))
    parser.add_argument("--anchors", action="store_true", help="Prefer official short descriptions for the explicit benchmark anchors")
    parser.add_argument("--appid", type=int, action="append", default=[], help="Prefer an official short description for a particular Steam app ID")
    args = parser.parse_args()
    entries = json.loads(args.output.read_text()).get("entries", []) if args.output.exists() else []
    by_id = {entry["steamId"]: entry for entry in entries}
    short_description_ids = set(args.appid) | (ANCHORS if args.anchors else set())
    for game in load_catalog(args.catalog):
        if not game.get("steamId"):
            continue
        missing = [field for field in ["description", "cover"] if not game.get(field)]
        prefer_short = game["steamId"] in short_description_ids
        if prefer_short and "description" not in missing:
            missing.append("description")
        if not missing:
            continue
        app_id = game["steamId"]
        url = f"https://store.steampowered.com/api/appdetails?appids={app_id}&l=english&cc=us"
        try:
            response = json.loads(read_url(url))[str(app_id)]
            if not response.get("success"):
                print(f"Unavailable: {game['name']}", flush=True)
                continue
            data = response["data"]
            values = {"description": plain_text(data.get("short_description") or (None if prefer_short else data.get("about_the_game"))),
                      "cover": data.get("header_image")}
            fields = {field: values[field] for field in missing if values.get(field)}
            if fields:
                previous = by_id.get(app_id, {})
                sources = previous.get("sourceFields", {}) | {
                    field: ("appdetails.short_description" if data.get("short_description") else "appdetails.about_the_game")
                    if field == "description" else "appdetails.header_image" for field in fields
                }
                replace_fields = set(previous.get("replaceFields", []))
                if prefer_short and "description" in fields:
                    replace_fields.add("description")
                by_id[app_id] = {"steamId": app_id, "fields": previous.get("fields", {}) | fields,
                                 "sourceUrl": url, "sourceFields": sources,
                                 "replaceFields": sorted(replace_fields),
                                 "fetchedAt": datetime.now(timezone.utc).isoformat(timespec="seconds")}
                args.output.write_text(json.dumps({"entries": list(by_id.values())}, ensure_ascii=False, indent=2) + "\n")
                print(f"Filled {', '.join(fields)}: {game['name']}", flush=True)
        except Exception as error:
            print(f"Skipped {game['name']}: {error}", flush=True)
        time.sleep(.35)


if __name__ == "__main__":
    main()
