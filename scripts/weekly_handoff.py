"""Exchange a dated evidence batch and validated summaries. No model runs in CI."""
import argparse
import base64
from datetime import datetime
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import urlsplit

from release_catalog import DATA, ROOT, STATE, TZ, WEEKLY_LIMIT, digest, encode, read, write

REPO = "ahmedmurtazamalik/checkpoint"
LOCAL = ROOT / ".cache/weekly"
MAX_BATCH = WEEKLY_LIMIT


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def metadata(state, run_id, attempt):
    queue = read(state / "queue.json", {"entries": {}})
    return {
        "hasRefresh": any(row["status"] == "refresh" for row in queue["entries"].values()),
        "run_id": str(run_id), "attempt": str(attempt),
        "date": str(datetime.now(TZ).date()),
        "catalogSha256": read(DATA / "similarity-embeddings.json")["catalogSha256"],
        "inputSha256": hashlib.sha256((state / "input.jsonl").read_bytes()).hexdigest(),
    }


def validate(state, run_id, attempt, check_catalog=True):
    meta = read(state / "batch-meta.json")
    if not run_id.isdecimal() or not attempt.isdecimal():
        raise ValueError("Invalid discovery run")
    expected = metadata(state, run_id, attempt)
    if not check_catalog:
        expected["catalogSha256"] = meta["catalogSha256"]
        expected["hasRefresh"] = meta["hasRefresh"]
    if meta != expected:
        raise ValueError("The discovery batch is stale or changed. Fetch today’s successful run.")
    if check_catalog:
        actual = hashlib.sha256(gzip.decompress((DATA / "games.json.gz").read_bytes())).hexdigest()
        if actual != meta["catalogSha256"]:
            raise ValueError("Catalog changed since the discovery run")


def validate_records(state, draft):
    """Reconstruct provenance from frozen evidence, never from the submitted payload."""
    batch = lines(state / "input.jsonl")
    inputs = {row["id"]: row for row in batch}
    if len(batch) != len(inputs) or len(batch) > MAX_BATCH or not isinstance(draft, list) or len(draft) > MAX_BATCH:
        raise ValueError("Invalid batch size")
    records, seen = [], set()
    for item in draft:
        key = item["id"]
        if key not in inputs or key in seen:
            raise ValueError("Unknown or duplicate summary ID")
        seen.add(key)
        evidence = inputs[key]
        if (item.get("sourceDescriptionSha256") != evidence["sourceDescriptionSha256"] or
                item.get("name") != evidence["name"] or item.get("status") != "complete" or
                evidence["sourceUrls"][0] not in item["sources"]):
            raise ValueError("Summary must match the supplied name, source and fingerprint for " + key)
        if evidence.get("editorial") and len({urlsplit(url).hostname for url in item["sources"]}) < 2:
            raise ValueError("Editorial picks require an independent source for " + key)
        records.append({k: item[k] for k in ("id", "name", "status", "sourceDescriptionSha256",
                                            "sources", "discoveryDescription", "authoredAt")} |
                       {"generation": {"provider": "codex-agent", "method": "weekly-source-review",
                                       "discoveryRun": read(state / "batch-meta.json")["run_id"]}})
    script = """
      import fs from 'node:fs';
      import {validateDiscoveryDescriptionRecord} from './scripts/discovery-descriptions.mjs';
      const [records,inputs] = JSON.parse(fs.readFileSync(0,'utf8'));
      for(const record of records){
        const game = inputs[record.id];
        validateDiscoveryDescriptionRecord(record,{...game,description:game.canonicalDescription});
      }
    """
    subprocess.run(["node", "--input-type=module", "-e", script], cwd=ROOT, check=True, input=encode([records, inputs]))
    return records


def pack(state):
    latest = {}
    for row in lines(state / "summaries.jsonl"):
        latest[row["id"]] = row
    records = validate_records(state, [r for r in latest.values() if r["status"] == "complete"])
    # Send only the authored fields, bound by the frozen batch fingerprint.
    compact = [[r["id"], r["discoveryDescription"], r["sources"], r["authoredAt"]] for r in records]
    payload = base64.b64encode(gzip.compress(encode(compact), mtime=0)).decode("ascii")
    if len(payload) > 64000:
        raise ValueError("Payload too large. Shorten summaries or defer some records.")
    return payload


def unpack(state, payload):
    if len(payload) > 64000:
        raise ValueError("Payload too large")
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(payload, validate=True))) as stream:
        data = stream.read(512001)
    if len(data) > 512000:
        raise ValueError("Invalid payload size")
    batch = {r["id"]: r for r in lines(state / "input.jsonl")}
    records = [{"id": key, "name": batch[key]["name"], "sourceDescriptionSha256": batch[key]["sourceDescriptionSha256"],
                "status": "complete", "discoveryDescription": text, "sources": urls, "authoredAt": stamp}
               for key, text, urls, stamp in json.loads(data)]
    return validate_records(state, records)


def fetch():
    # Use the artifact from the last published report, not arbitrary branch code.
    result = subprocess.check_output(["gh", "api", f"repos/{REPO}/contents/discovery.json?ref=checkpoint-updates",
                                      "-H", "Accept: application/vnd.github.raw+json"])
    pointer = json.loads(result)
    run_id, attempt = pointer["run_id"], pointer["attempt"]
    if not run_id.isdecimal() or not attempt.isdecimal():
        raise ValueError("Invalid discovery pointer")
    directory = LOCAL / f"{run_id}-{attempt}"
    LOCAL.mkdir(exist_ok=True, parents=True)
    if not directory.exists():
        with tempfile.TemporaryDirectory(dir=LOCAL) as folder:
            path = Path(folder)
            subprocess.run(["gh", "run", "download", run_id, "--repo", REPO, "--name",
                            f"discovery-{attempt}", "--dir", folder], check=True)
            validate(path, run_id, attempt, check_catalog=False)
            directory.mkdir()
            for filename in ("input.jsonl", "batch-meta.json"):
                write(directory / filename, (path / filename).read_bytes())
    validate(directory, run_id, attempt, check_catalog=False)
    if read(directory / "batch-meta.json") != pointer:
        raise ValueError("Unexpected batch fingerprint")
    if not lines(directory / "input.jsonl") and not (directory / "summaries.jsonl").exists():
        write(directory / "summaries.jsonl", b"")
    write(LOCAL / "current.json", encode(pointer))
    print(directory.relative_to(ROOT), len(lines(directory / "input.jsonl")), "candidates")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["stamp", "fetch", "validate", "submit", "receive"])
    args = parser.parse_args()
    if args.action == "stamp":
        write(STATE / "batch-meta.json", encode(metadata(STATE, os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"])))
    elif args.action == "fetch":
        fetch()
    elif args.action == "receive":
        event = read(Path(os.environ["GITHUB_EVENT_PATH"]))["inputs"]
        validate(STATE, event["run_id"], event["attempt"])
        records = unpack(STATE, event["summaries"])
        write(STATE / "summaries.jsonl", b"".join(map(encode, records)))
        print(f"Verified {len(records)} summaries against the discovery artifact")
    else:
        meta = read(LOCAL / "current.json")
        run_id, attempt = meta["run_id"], meta["attempt"]
        directory = LOCAL / f"{run_id}-{attempt}"
        validate(directory, run_id, attempt, check_catalog=False)
        payload = pack(directory)
        accepted = unpack(directory, payload)
        print(f"Validated {len(accepted)} summaries for discovery run {run_id}")
        if args.action == "submit":
            if not accepted and not meta["hasRefresh"]:
                print("No additions or review updates. No workflow dispatched.")
                return
            if (directory / "submitted.json").exists():
                raise ValueError("This run has already been submitted")
            subprocess.run(["gh", "workflow", "run", "catalog-release.yml", "--repo", REPO, "--ref", "main", "--json"],
                           input=encode({"run_id": run_id, "attempt": attempt, "summaries": payload}), check=True)
            write(directory / "submitted.json", encode({"sha256": digest(payload)}))


if __name__ == "__main__":
    main()
