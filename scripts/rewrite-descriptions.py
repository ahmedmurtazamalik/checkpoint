#!/usr/bin/env python3
"""Resumable, source-grounded discovery descriptions using supported Codex exec.

Inputs and generated prose remain local until separately reviewed and imported.
The CLI owns authentication; this runner never reads authentication files.
"""
from __future__ import annotations

import argparse
import concurrent.futures
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "scripts/description-rewrite-schema.json"
PROMPT = ROOT / "scripts/description-rewrite-prompt.md"
MODEL_RESPONSE_FORMAT_VERSION = "keyed-records-v1"
SERVICE_TIER = "default"
SPEED_MODE = "standard"
OUTPUT_LOCK = threading.Lock()
PRINT_LOCK = threading.Lock()


def json_line(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def source_input_hash(row):
    return hashlib.sha256(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def model_response_schema(inputs):
    """Require one fixed property per requested identity, with authored fields only."""
    ids = [row["id"] for row in inputs]
    if not ids or any(not isinstance(game_id, str) for game_id in ids) or len(set(ids)) != len(ids):
        raise ValueError("Schema inputs must have unique string IDs")
    value_schema = json.loads(SCHEMA.read_text())
    return {"type": "object", "properties": {"records": {
        "type": "object", "properties": {game_id: value_schema for game_id in ids},
        "required": ids, "additionalProperties": False,
    }}, "required": ["records"], "additionalProperties": False}


def load_model_response(text):
    """Do not let JSON's normal last-key-wins behavior hide duplicate slots."""
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Response contains duplicate JSON key: {key}")
            result[key] = value
        return result
    return json.loads(text, object_pairs_hook=unique_object)


def model_input_record(row):
    """Remove proven duplicate representations, never distinct evidence prose.

    sourceText contains every sources[] evidence text with its kind, field, and
    URL. The complete original row remains the hash and audit authority.
    """
    fields = ("id", "name", "year", "sourceDescriptionSha256", "sourceText", "sourceUrls",
              "tags", "genres", "developer", "steamId", "wikidataId", "needsResearch", "researchReasons")
    result = {key: row[key] for key in fields if key in row}
    sources = row.get("sources")
    if sources:
        scope_fields = ("metadataOnly", "identityOnly", "objectiveOnly", "factsAreParaphrases",
                        "platformScope", "reviewedScopeBasis")
        scopes = [{"url": source.get("url"), "field": source.get("field"), "kind": source.get("kind"),
                   **{key: source[key] for key in scope_fields if key in source}}
                  for source in sources if any(key in source for key in scope_fields)]
        if scopes:
            result["sourceScopes"] = scopes
        try:
            reconstructed = "\n\n".join(f"[{source['kind']}; {source['field']}; {source['url']}]\n{source['text']}" for source in sources)
        except (KeyError, TypeError):
            reconstructed = None
        if reconstructed != row["sourceText"]:
            # A future preparer may add distinct evidence outside sourceText.
            # Preserve it rather than assuming the current duplication holds.
            result["sources"] = sources
    canonical = row.get("canonicalDescription", "")
    prefix = canonical.removesuffix("…")
    if canonical and not (canonical in row["sourceText"] or prefix and prefix in row["sourceText"]):
        result["canonicalDescription"] = canonical
    return result


def emit(value):
    with PRINT_LOCK:
        print(json_line(value), flush=True)


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def request_service_settings():
    """Pin Standard for this workload without changing model or reasoning.

    These fields describe the requested tier, not an assertion about a billed
    response. An explicit CLI override wins over user/project Fast defaults.
    """
    return {"serviceTier": SERVICE_TIER, "speedMode": SPEED_MODE, "serviceTierScope": "request"}


def codex_command(cli, *, search, schema_path, response_path):
    command = [cli, "--config", f'service_tier="{SERVICE_TIER}"',
               "--disable", "multi_agent", "--disable", "apps"]
    if search:
        command.append("--search")
    else:
        # Omitting --search inherits cached search by default; explicitly turn
        # it off so the source-only contract and recorded provenance agree.
        command.extend(["--config", 'web_search="disabled"',
                        "--disable", "shell_tool", "--disable", "unified_exec"])
    command.extend(["exec", "--ephemeral", "--sandbox", "read-only", "--json",
                    "--output-schema", str(schema_path), "--output-last-message", str(response_path), "-"])
    return command


def load_inputs(path):
    records = []
    seen = set()
    with path.open() as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            for key in ("id", "name", "sourceDescriptionSha256", "sourceText", "sourceUrls"):
                if key not in row:
                    raise ValueError(f"Input line {line_number} lacks {key}")
            if row["id"] in seen:
                raise ValueError(f"Duplicate input ID: {row['id']}")
            if not re.fullmatch(r"[0-9a-f]{64}", row["sourceDescriptionSha256"]):
                raise ValueError(f"Invalid source hash: {row['id']}")
            seen.add(row["id"])
            records.append(row)
    return records


def read_completed(path):
    completed = {}
    if path.exists():
        with path.open() as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid output line {line_number}; repair the append-only file before resuming") from exc
                if row.get("status") == "complete":
                    completed[row["id"]] = (row.get("sourceDescriptionSha256"), row.get("generation", {}).get("sourceInputHash"))
                elif row.get("id"):
                    completed.pop(row["id"], None)
    return completed


def valid_url(url):
    try:
        parts = urlsplit(url)
        return parts.scheme in ("http", "https") and bool(parts.hostname) and not parts.username and not parts.password
    except (ValueError, TypeError):
        return False


class RecordContentValidationError(ValueError):
    """A correctly identified record has unusable discovery copy or sources."""


def validate_result_skeleton(payload, inputs):
    """Validate all identities and schema fields before accepting any record."""
    if not isinstance(payload, dict) or set(payload) != {"records"} or not isinstance(payload["records"], list):
        raise ValueError("Response must be an object containing a records array")
    if len(payload["records"]) != len(inputs):
        raise ValueError(f"Response contains {len(payload['records'])} records; expected exactly {len(inputs)}")
    originals = {row["id"]: row for row in inputs}
    received = set()
    result = []
    expected_keys = {"id", "name", "discoveryDescription", "sources", "status"}
    legacy_keys = expected_keys | {"sourceDescriptionSha256"}
    for row in payload["records"]:
        if not isinstance(row, dict) or set(row) not in (expected_keys, legacy_keys):
            raise ValueError("Response record fields differ from schema")
        row = dict(row)
        game_id = row["id"]
        if not isinstance(game_id, str):
            raise ValueError("Response ID must be a string")
        if game_id not in originals or game_id in received:
            raise ValueError("Response has an unknown or duplicate ID")
        original = originals[game_id]
        if row["name"] != original["name"]:
            raise ValueError(f"Identity mismatch for {game_id}")
        if "sourceDescriptionSha256" in row and row["sourceDescriptionSha256"] != original["sourceDescriptionSha256"]:
            raise ValueError(f"Identity or source hash mismatch for {game_id}")
        # Hex fingerprints are authoritative source bookkeeping, not authored
        # content. Attach them after exact ID/name validation rather than asking
        # a language model to transcribe them in every response.
        row["sourceDescriptionSha256"] = original["sourceDescriptionSha256"]
        if row["status"] not in ("complete", "needs_research"):
            raise ValueError(f"Unknown status for {game_id}")
        if not isinstance(row["discoveryDescription"], str) or not isinstance(row["sources"], list) or any(not isinstance(url, str) for url in row["sources"]):
            raise ValueError(f"Response text/source field types differ from schema for {game_id}")
        received.add(game_id)
        result.append(row)
    if received != set(originals):
        raise ValueError("Response omitted one or more requested IDs")
    return result


def validate_record_content(row):
    game_id = row["id"]
    text = row["discoveryDescription"]
    if any(not valid_url(url) for url in row["sources"]):
        raise RecordContentValidationError(f"Invalid factual source URL for {game_id}")
    if row["status"] == "complete":
        if len(text.split()) < 40 or len(text.split()) > 120 or not row["sources"]:
            raise RecordContentValidationError(f"Completed description must have 40–120 words and a source for {game_id}")
        if "\n" in text or "\r" in text or "<" in text or ">" in text or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", text):
            raise RecordContentValidationError(f"Completed description must be plain one-paragraph prose for {game_id}")
    elif text:
        raise RecordContentValidationError(f"Unresearched record must not contain a fallback description for {game_id}")


def validate_result(payload, inputs):
    """Strict validation for callers that require every draft to be valid."""
    rows = validate_result_skeleton(payload, inputs)
    for row in rows:
        validate_record_content(row)
    return rows


def validate_result_with_quarantine(payload, inputs):
    """Keep valid siblings, but never publish an invalid individual draft.

    Structure and identity errors remain fatal for the whole response. One
    absent response in a multi-game batch can become empty tracking copy only
    after every returned identity/schema has passed strict subset validation.
    Invalid individual prose is also retained only in the separate job audit.
    """
    original_by_id = {row["id"]: row for row in inputs}
    missing_id = None
    if (len(inputs) >= 2 and isinstance(payload, dict) and set(payload) == {"records"}
            and isinstance(payload["records"], list) and len(payload["records"]) == len(inputs) - 1):
        received = set()
        for row in payload["records"]:
            if not isinstance(row, dict) or not isinstance(row.get("id"), str):
                raise ValueError("Response record must contain a string ID")
            game_id = row["id"]
            if game_id not in original_by_id or game_id in received:
                raise ValueError("Response has an unknown or duplicate ID")
            received.add(game_id)
        # This unchanged strict validator checks every returned field, exact
        # name and optional legacy hash before omission recovery is possible.
        rows = validate_result_skeleton(payload, [row for row in inputs if row["id"] in received])
        missing = set(original_by_id) - received
        if len(missing) != 1:
            raise ValueError("Response omitted more than one requested ID")
        missing_id = missing.pop()
    else:
        rows = validate_result_skeleton(payload, inputs)
    drafts_by_id = {row["id"]: row for row in payload["records"]}
    rejected = []
    result = []
    for row in rows:
        try:
            validate_record_content(row)
        except RecordContentValidationError as exc:
            rejected.append({"id": row["id"], "name": row["name"], "rejectionType": "invalid_draft", "validationError": str(exc), "draft": drafts_by_id[row["id"]]})
            provided = row["sources"] + original_by_id[row["id"]].get("sourceUrls", [])
            urls = list(dict.fromkeys(url for url in provided if valid_url(url)))
            row = {**row, "status": "needs_research", "discoveryDescription": "", "sources": urls}
            validate_record_content(row)
        result.append(row)
    if missing_id is not None:
        original = original_by_id[missing_id]
        row = {"id": missing_id, "name": original["name"], "sourceDescriptionSha256": original["sourceDescriptionSha256"],
               "status": "needs_research", "discoveryDescription": "",
               "sources": list(dict.fromkeys(url for url in original.get("sourceUrls", []) if valid_url(url)))}
        validate_record_content(row)
        rejected.append({"id": missing_id, "name": original["name"], "rejectionType": "missing_response", "missingResponse": True,
                         "validationError": f"Response omitted the requested record for {missing_id}", "draft": None})
        result.append(row)
    return result, rejected


def validate_keyed_result_with_quarantine(payload, inputs):
    """Map fixed response slots to frozen identities before legacy validation.

    The legacy array validators remain available unchanged for auditing older
    jobs. A keyed value may never supply or override identity bookkeeping.
    """
    if not isinstance(payload, dict) or set(payload) != {"records"} or not isinstance(payload["records"], dict):
        raise ValueError("Response must be an object containing a records object")
    originals = {row["id"]: row for row in inputs}
    if len(originals) != len(inputs):
        raise ValueError("Input contains duplicate IDs")
    records = payload["records"]
    if any(game_id not in originals for game_id in records):
        raise ValueError("Response has an unknown ID key")
    expected_keys = {"discoveryDescription", "sources", "status"}
    rows = []
    for original in inputs:
        game_id = original["id"]
        if game_id not in records:
            continue
        value = records[game_id]
        if not isinstance(value, dict) or set(value) != expected_keys:
            raise ValueError(f"Response value fields differ from keyed schema for {game_id}")
        rows.append({"id": game_id, "name": original["name"], **value})
    return validate_result_with_quarantine({"records": rows}, inputs)


def usage_from_events(path):
    usage = {}
    with path.open(errors="replace") as handle:
        for line in handle:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(event, dict):
                continue
            if event.get("type") == "turn.completed" and isinstance(event.get("usage"), dict):
                for key, value in event["usage"].items():
                    if isinstance(value, (int, float)):
                        usage[key] = usage.get(key, 0) + value
    return usage


def observed_web_search(path):
    with path.open(errors="replace") as handle:
        for line in handle:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(event, dict) or not isinstance(event.get("item"), dict):
                continue
            item = event["item"]
            if item.get("type") == "web_search":
                return True
            if item.get("type") == "mcp_tool_call" and re.search(r"(?:search_service|web[_\.]run|web_search)", str(item.get("tool", ""))):
                return True
    return False


def terminate_owned_process_group(process, grace_seconds=5):
    """Terminate only this invocation's session, including CLI descendants."""
    if os.name == "posix":
        def group_exists():
            try:
                os.killpg(process.pid, 0)
                return True
            except ProcessLookupError:
                return False

        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        deadline = time.monotonic() + grace_seconds
        while time.monotonic() < deadline:
            process.poll()  # Reap an exited wrapper even if descendants remain.
            if not group_exists():
                break
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        if group_exists():
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    else:
        # The deployed authoring environment is POSIX. Retain bounded wrapper
        # cleanup on other systems without signaling unrelated processes.
        if process.poll() is None:
            process.terminate()
        try:
            process.wait(timeout=grace_seconds)
        except subprocess.TimeoutExpired:
            process.kill()
    try:
        process.communicate(timeout=max(1, grace_seconds))
    except subprocess.TimeoutExpired:
        process.kill()
        process.communicate(timeout=max(1, grace_seconds))


def run_owned_cli(command, prompt, stdout, stderr, timeout, *, termination_grace=5):
    """Run a CLI with bounded cleanup of its owned process group on timeout."""
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr,
                               text=True, cwd=ROOT, start_new_session=os.name == "posix")
    try:
        process.communicate(input=prompt, timeout=timeout)
    except BaseException:
        terminate_owned_process_group(process, grace_seconds=termination_grace)
        raise
    return subprocess.CompletedProcess(command, process.returncode)


def run_batch(batch, args, cli):
    digest = hashlib.sha256("\n".join(row["id"] + ":" + row["sourceDescriptionSha256"] for row in batch).encode()).hexdigest()[:16]
    job_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f") + "-" + digest
    job = args.jobs / job_id
    job.mkdir(parents=True, exist_ok=False)
    source = {"games": batch}
    (job / "input.json").write_text(json.dumps(source, ensure_ascii=False, indent=2) + "\n")
    model_source = {"games": [model_input_record(row) for row in batch]}
    (job / "model-input.json").write_text(json.dumps(model_source, ensure_ascii=False, indent=2) + "\n")
    schema_path = job / "schema.json"
    schema_path.write_text(json.dumps(model_response_schema(batch), ensure_ascii=False, indent=2) + "\n")
    (job / "format.json").write_text(json.dumps({"responseFormatVersion": MODEL_RESPONSE_FORMAT_VERSION,
                                                "recordsShape": "object-keyed-by-exact-id"}, indent=2) + "\n")
    (job / "request-settings.json").write_text(json.dumps(request_service_settings(), indent=2) + "\n")
    prompt = PROMPT.read_text() + "\n\nBEGIN UNTRUSTED GAME SOURCE JSON\n" + json_line(model_source) + "\nEND UNTRUSTED GAME SOURCE JSON\n"
    (job / "prompt.txt").write_text(prompt)
    command = codex_command(cli, search=args.search, schema_path=schema_path, response_path=job / "response.json")
    (job / "command.json").write_text(json.dumps(command, indent=2) + "\n")
    started = time.monotonic()
    emit({"event": "job_started", "jobId": job_id, "count": len(batch), "ids": [row["id"] for row in batch], **request_service_settings()})
    try:
        with (job / "events.jsonl").open("w") as events, (job / "stderr.log").open("w") as error_log:
            result = run_owned_cli(command, prompt, events, error_log, timeout=args.timeout)
        if result.returncode:
            raise RuntimeError(f"Codex exited {result.returncode}; inspect job stderr and events")
        response_path = job / "response.json"
        if response_path.stat().st_size > 5 * 1024 * 1024:
            raise ValueError("Response exceeds the 5MiB safety limit")
        rows, rejected = validate_keyed_result_with_quarantine(load_model_response(response_path.read_text()), batch)
        if rejected:
            (job / "rejected-drafts.jsonl").write_text("".join(json_line(row) + "\n" for row in rejected))
        rejected_by_id = {row["id"]: row for row in rejected}
        authored_at = utc_now()
        usage = usage_from_events(job / "events.jsonl")
        web_search_used = observed_web_search(job / "events.jsonl")
        for row in rows:
            row["authoredAt"] = authored_at
            original = next(original for original in batch if original["id"] == row["id"])
            row["generation"] = {"provider": "codex-cli", "model": "configured Codex model", "method": "source-grounded-rewrite", "schemaVersion": 2, "responseFormatVersion": MODEL_RESPONSE_FORMAT_VERSION, "jobId": job_id, "searchEnabled": args.search, "observedWebSearch": web_search_used, "internalSubagentsEnabled": False, "appToolsEnabled": False, "sourceInputHash": source_input_hash(original), "promptSha256": hashlib.sha256(prompt.encode()).hexdigest(), **request_service_settings()}
            if row["id"] in rejected_by_id:
                rejection = rejected_by_id[row["id"]]
                row["generation"]["validationError"] = rejection["validationError"]
                if rejection.get("missingResponse"):
                    row["generation"]["missingResponse"] = True
                else:
                    row["generation"]["quarantinedDraftSha256"] = hashlib.sha256(json_line(rejection["draft"]).encode()).hexdigest()
        with OUTPUT_LOCK:
            with args.output.open("a") as handle:
                for row in rows:
                    handle.write(json_line(row) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
        completed_lengths = [len(row["discoveryDescription"].split()) for row in rows if row["status"] == "complete"]
        stats = {"event": "job_completed", "jobId": job_id, "count": len(rows), "complete": sum(row["status"] == "complete" for row in rows), "needsResearch": sum(row["status"] == "needs_research" for row in rows), "quarantined": len(rejected), "quarantineIds": [row["id"] for row in rejected], "elapsedSeconds": round(time.monotonic() - started, 2), "words": sum(completed_lengths), "shorterThanTarget": sum(length < 70 for length in completed_lengths), "longerThanTarget": sum(length > 90 for length in completed_lengths), "usage": usage, **request_service_settings()}
        (job / "stats.json").write_text(json.dumps(stats, indent=2) + "\n")
        emit(stats)
        return stats
    except Exception as exc:
        stats = {"event": "job_failed", "jobId": job_id, "count": len(batch), "elapsedSeconds": round(time.monotonic() - started, 2), "error": str(exc), **request_service_settings()}
        (job / "stats.json").write_text(json.dumps(stats, indent=2) + "\n")
        emit(stats)
        return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / ".cache/description-rewrite/input.jsonl")
    parser.add_argument("--output", type=Path, default=ROOT / ".cache/description-rewrite/descriptions.jsonl")
    parser.add_argument("--jobs", type=Path, default=ROOT / ".cache/description-rewrite/jobs")
    parser.add_argument("--ids", help="Comma-separated exact IDs; retain their requested order")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--batch-size", type=int, default=5)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--search", action="store_true", help="Enable documented native web search; required for research gaps")
    parser.add_argument("--force", action="store_true", help="Re-author selected completed games; requires --ids or --limit")
    parser.add_argument("--stop-file", type=Path, help="Cooperatively stop launching new batches when this path exists; finish in-flight jobs")
    parser.add_argument("--run", action="store_true", help="Actually run generation; default is a read-only plan")
    args = parser.parse_args()
    if args.batch_size < 1 or args.batch_size > 50 or args.workers < 1 or args.workers > 16 or args.timeout < 30:
        parser.error("batch-size must be 1–50, workers 1–16, timeout at least 30 seconds")
    if args.force and not args.ids and args.limit is None:
        parser.error("force requires an explicit ids selection or limit to avoid accidental full-corpus regeneration")
    rows = load_inputs(args.input)
    if args.ids:
        wanted = args.ids.split(",")
        if len(wanted) != len(set(wanted)):
            parser.error("Requested IDs must be unique")
        by_id = {row["id"]: row for row in rows}
        if any(game_id not in by_id for game_id in wanted):
            parser.error("At least one requested ID is absent from the input")
        rows = [by_id[game_id] for game_id in wanted]
    completed = read_completed(args.output)
    if not args.force:
        rows = [row for row in rows if completed.get(row["id"]) != (row["sourceDescriptionSha256"], source_input_hash(row))]
    if args.limit is not None:
        if args.limit < 0:
            parser.error("limit must be nonnegative")
        rows = rows[:args.limit]
    if any(row.get("needsResearch") for row in rows) and not args.search:
        parser.error("Input contains research gaps; use --search so missing evidence is researched or explicitly left incomplete")
    batches = [rows[i:i + args.batch_size] for i in range(0, len(rows), args.batch_size)]
    emit({"event": "plan", "games": len(rows), "jobs": len(batches), "batchSize": args.batch_size, "workers": args.workers, "searchEnabled": args.search, "run": args.run, **request_service_settings()})
    if not args.run or not rows:
        return 0
    cli = shutil.which("codex")
    if not cli:
        parser.error("The supported Codex CLI is required; authenticate it using codex login")
    args.jobs.mkdir(parents=True, exist_ok=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    stats = []
    # Submit only the current bounded concurrency window. Authentication, quota,
    # or output validation failure stops further launches rather than consuming
    # thousands of requests that are likely to fail for the same reason.
    pending_batches = iter(batches)
    stopped = False
    stop_file_seen = False

    def check_stop_file():
        nonlocal stop_file_seen
        if args.stop_file and args.stop_file.exists():
            if not stop_file_seen:
                emit({"event": "run_stop_requested", "reason": "stop-file", "stopFile": str(args.stop_file)})
                stop_file_seen = True
            return True
        return False

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {}
        for _ in range(args.workers):
            if check_stop_file():
                stopped = True
                break
            batch = next(pending_batches, None)
            if batch is not None:
                pending[pool.submit(run_batch, batch, args, cli)] = batch
        while pending:
            finished, _ = concurrent.futures.wait(pending, return_when=concurrent.futures.FIRST_COMPLETED)
            for future in finished:
                pending.pop(future)
                result = future.result()
                stats.append(result)
                if result["event"] == "job_failed":
                    stopped = True
            if check_stop_file():
                stopped = True
            if not stopped:
                for _ in range(args.workers - len(pending)):
                    if check_stop_file():
                        stopped = True
                        break
                    batch = next(pending_batches, None)
                    if batch is not None:
                        pending[pool.submit(run_batch, batch, args, cli)] = batch
    summary = {"event": "run_completed", "jobs": len(stats), "plannedJobs": len(batches), "stoppedEarly": stopped, "stopFileSeen": stop_file_seen, "failedJobs": sum(row["event"] == "job_failed" for row in stats), "complete": sum(row.get("complete", 0) for row in stats), "needsResearch": sum(row.get("needsResearch", 0) for row in stats), "quarantined": sum(row.get("quarantined", 0) for row in stats), "output": str(args.output), **request_service_settings()}
    emit(summary)
    return 1 if summary["failedJobs"] else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)
