#!/usr/bin/env bash
# Only data files from the publication branch are read. Never run its code.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
state=.cache/releases
branch=checkpoint-updates
mkdir -p "$state"
case "${1:-}" in
  restore)
    cp dist/updates.json "$state/previous.json"
    upstream=$(git ls-remote --heads origin "refs/heads/$branch")
    if [[ -n "$upstream" ]]; then
      git fetch --no-tags --depth 1 origin "refs/heads/$branch"
      git rev-parse FETCH_HEAD > "$state/parent"
      git show FETCH_HEAD:updates.json > "$state/previous.json"
      if [[ "${RESEED:-}" == true ]]; then
        echo 'Starting a new scan while retaining published history.'
        exit 0
      fi
      git show FETCH_HEAD:discovery.json > "$state/pointer.json"
      read -r run attempt < <(python3 -c 'import json; p=json.load(open(".cache/releases/pointer.json")); print(int(p["run_id"]),int(p["attempt"]))')
      gh run download "$run" --name "discovery-$attempt" --dir "$state/prior"
      cmp "$state/pointer.json" "$state/prior/batch-meta.json"
      cp "$state/prior/queue.json" "$state/queue.json"
    fi
    ;;
  collect)
    # Run every day, leaving six hours before Monday's 10 AM Karachi handoff.
    if [[ ! -f "$state/queue.json" ]]; then
      # Recheck the site's named candidates before the first paged scan.
      mapfile -t ids < <(jq -r '.days[0] | (.next[]?, .upcoming[]?, .pending[]?) | .id | select(test("^steam-[1-9][0-9]*$")) | sub("^steam-"; "")' "$state/previous.json")
      seeds=()
      for id in "${ids[@]}"; do seeds+=(--appid "$id"); done
      if (( ${#ids[@]} )); then
        python3 scripts/discover-releases.py --limit "${#ids[@]}" "${seeds[@]}"
      fi
    fi
    last_month=""
    if [[ -f "$state/queue.json" ]]; then
      last_month=$(jq -r '.cursors.monthlyPeriod // ""' "$state/queue.json")
    fi
    month=$(TZ=Asia/Karachi date +%Y-%m)
    if [[ "$last_month" != "$month" ]]; then
      python3 scripts/discover-releases.py --mode monthly --limit 500
      jq -c --arg period "$month" '.cursors.monthlyPeriod = $period' "$state/queue.json" > "$state/rotated.json"
      mv "$state/rotated.json" "$state/queue.json"
    fi
    python3 scripts/discover-releases.py --mode daily --pages 4 --limit 100
    # Continuation cursors make the historical import bounded and resumable.
    python3 scripts/discover-releases.py --mode backfill --from-date 2025-06-01 --pages 40 --limit 120
    ;;
  prepare)
    # A catalog merge reuses the queue without advancing the scan cursors.
    if [[ ! -s "$state/queue.json" ]]; then
      echo '::error::Missing discovery queue. Run daily discovery on main first.'
      exit 1
    fi
    python3 scripts/release_catalog.py prepare --limit 80
    python3 scripts/release_catalog.py report --previous "$state/previous.json" --output "$state/updates.json"
    python3 scripts/weekly_handoff.py stamp
    python3 - <<'PY' >> "$GITHUB_STEP_SUMMARY"
import json
from pathlib import Path
state = Path(".cache/releases")
report = json.loads((state/"updates.json").read_text())["days"][0]
queue = json.loads((state/"queue.json").read_text())
print("## Daily catalog report", report["date"])
print("- Discovery status —", queue["lastRun"]["status"])
for key, count in report["counts"].items():
    print(f"- {key.capitalize()} — {count}")
print("- Batch size —", len((state/"input.jsonl").read_text().splitlines()))
print("- Historical scan —", queue["cursors"].get("recent", {}))
for error in queue["lastRun"]["errors"]:
    print("- Historical scan warning —", error)
print("- Review holds —", sum(r["status"]=="held" for r in queue["entries"].values()))
PY
    ;;
  publish)
    [[ "${GITHUB_REF:-}" == refs/heads/main ]]
    head=$(git ls-remote origin refs/heads/main | cut -f1)
    [[ "$head" == "$GITHUB_SHA" ]] || { echo "Main changed during discovery. Rerun on the latest commit."; exit 1; }
    parents=()
    if [[ -s "$state/parent" ]]; then parents=(-p "$(cat "$state/parent")"); fi
    # Build an isolated tree with just the report and its immutable artifact reference.
    feed=$(git hash-object -w "$state/updates.json")
    pointer=$(git hash-object -w "$state/batch-meta.json")
    tree=$(printf '100644 blob %s\tdiscovery.json\n100644 blob %s\tupdates.json\n' "$pointer" "$feed" | git mktree)
    commit=$(git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
      commit-tree "$tree" "${parents[@]}" -m "Publish daily Checkpoint report $GITHUB_RUN_ID")
    git push origin "$commit:refs/heads/$branch"
    ;;
  *) echo 'Usage: bash scripts/daily-catalog.sh restore|collect|prepare|publish' >&2; exit 2 ;;
esac
