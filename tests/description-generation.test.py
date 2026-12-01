#!/usr/bin/env python3
"""Offline guarantees for the description authoring pipeline; no model calls."""
from __future__ import annotations

import contextlib
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import textwrap
import time
import tomllib
from types import SimpleNamespace
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("description_rewrite", ROOT / "scripts/rewrite-descriptions.py")
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)
PREPARE_SPEC = importlib.util.spec_from_file_location("description_prepare", ROOT / "scripts/prepare-description-corpus.py")
PREPARER = importlib.util.module_from_spec(PREPARE_SPEC)
PREPARE_SPEC.loader.exec_module(PREPARER)


class WikipediaEvidenceTests(unittest.TestCase):
    @unittest.skipIf(PREPARER.mwparserfromhell is None, "Optional wikitext parser not installed")
    def test_fifty_revision_identities_need_one_request_and_frozen_cache_is_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            games = [{"id": f"wikidata-Q{index}", "name": f"Game {index}", "wikipediaTitle": f"Game {index}"}
                     for index in range(1, 51)]
            pages = {str(index): {"pageid": index, "title": f"Game {index}", "lastrevid": index + 100,
                "pageprops": {"wikibase_item": f"Q{index}"},
                "revisions": [{"revid": index + 100, "slots": {"main": {"*":
                    "{{Infobox video game|platforms=PlayStation}}\nAn adventure about a cartographer.\n"
                    "== Gameplay ==\nPlayers cross bridges and chart islands.\n== Release ==\nReleased in 2000."}}}]}
                for index in range(1, 51)}
            with mock.patch.object(PREPARER, "cached_request", return_value={"query": {"pages": pages}}) as request, \
                    contextlib.redirect_stdout(io.StringIO()):
                PREPARER.enrich_wikipedia(games, cache, 0, .5, sections=True, from_revisions=True)
            self.assertEqual(request.call_count, 1)
            query = PREPARER.urllib.parse.parse_qs(PREPARER.urllib.parse.urlsplit(request.call_args.args[0]).query)
            self.assertEqual(len(query["titles"][0].split("|")), 50)
            self.assertNotIn("extracts", query["prop"][0])
            self.assertEqual(len(list(cache.glob("Q*.json"))), 50)
            frozen = (cache / "Q1.json").read_bytes()
            record = json.loads(frozen)
            self.assertEqual(record["lastRevisionId"], 101)
            self.assertEqual(record["introductionStrategy"], "revision-wikitext")
            with mock.patch.object(PREPARER, "cached_request", side_effect=AssertionError("Completed evidence must not be fetched again")), \
                    contextlib.redirect_stdout(io.StringIO()):
                PREPARER.enrich_wikipedia(games, cache, 0, .5, sections=True, from_revisions=True)
            self.assertEqual((cache / "Q1.json").read_bytes(), frozen)

    @unittest.skipIf(PREPARER.mwparserfromhell is None, "Optional wikitext parser not installed")
    def test_batched_revision_keeps_game_prose_and_full_release_evidence_separate(self):
        raw = ("{{Infobox video game|platforms=[[PlayStation 2]]}}\n'''Exact Game''' is an adventure.\n"
               "== Gameplay ==\nPlayers guide [[Mira (character)|Mira]] through a flooded city."
               "<ref>Unrelated citation text.</ref> {{citation needed}}\n"
               "== Plot ==\nMira seeks her brother.\n== Development ==\n"
               "A [[Microsoft Windows]] port was released later.\n[[File:Screenshot.png|thumb|A caption.]]")
        evidence = PREPARER.wikipedia_revision_evidence(raw, "Exact API introduction.")
        self.assertEqual(evidence["introductionText"], "Exact API introduction.")
        self.assertIn("Players guide Mira through a flooded city.", evidence["sourceText"])
        self.assertNotIn("Windows", evidence["sourceText"])
        self.assertNotIn("Unrelated citation", evidence["sourceText"])
        self.assertNotIn("A caption", evidence["sourceText"])
        self.assertIn("Microsoft Windows port was released later.", evidence["fullText"])
        self.assertEqual(evidence["fullTextSha256"], PREPARER.sha256(evidence["fullText"]))
        self.assertEqual(evidence["revisionWikitext"], raw)
        self.assertEqual(evidence["revisionWikitextSha256"], PREPARER.sha256(raw))

    def test_canonical_wikipedia_source_retains_attribution_and_descriptive_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            text = " ".join(["Specific sourced gameplay prose."] * 20)
            url = "https://en.wikipedia.org/wiki/Exact_Game"
            PREPARER.atomic_json(cache / "Q1.json", {"wikidataId": "Q1", "sourceUrl": url,
                "sourceText": text, "sourceTextSha256": PREPARER.sha256(text)})
            game = {"id": "wikidata-Q1", "name": "Exact Game", "description": text,
                    "descriptionSource": {"url": url, "pageId": 10, "revisionId": 20,
                                          "license": "CC BY-SA 4.0"}}
            record = PREPARER.build_record(game, {}, {}, {}, cache, cache / "steam")
            self.assertEqual(len(record["sources"]), 1)
            source = record["sources"][0]
            self.assertEqual(source["kind"], "wikipedia-identity-checked-canonical-description")
            self.assertEqual((source["license"], source["lastRevisionId"]), ("CC BY-SA 4.0", 20))
            self.assertFalse(source.get("identityOnly", False))
            self.assertFalse(record["needsResearch"])

    def test_preserves_gameplay_subsections_and_story_but_excludes_reception(self):
        original = ("The exact game introduction.\n\n== Gameplay ==\nExplore a flooded city.\n"
                    "=== Combat ===\nParry guards and climb towers.\n== Plot ==\nA courier searches for her brother.\n"
                    "=== Setting ===\nThe capital stands on a lake.\n== Development ==\nThe studio used an old engine.\n"
                    "== Reception ==\nReviewers awarded perfect scores.\n=== Awards ===\nWon an award.")
        intro, sections = PREPARER.wikipedia_narrative_sections(original)
        self.assertEqual(intro, "The exact game introduction.")
        self.assertEqual([(row["heading"], row["kind"], row["text"]) for row in sections], [
            ("Gameplay", "gameplay", "Explore a flooded city."),
            ("Combat", "gameplay", "Parry guards and climb towers."),
            ("Plot", "story", "A courier searches for her brother."),
            ("Setting", "story", "The capital stands on a lake."),
        ])
        self.assertTrue(all(row["textSha256"] == PREPARER.sha256(row["text"]) for row in sections))

    def test_platform_field_handles_nested_templates_and_retains_review_evidence(self):
        original = ("{{Infobox video game\n|title=Exact Game\n|platforms={{ubl|[[PlayStation 2]]|"
                    "[[Microsoft Windows|Windows]]}}<ref>Reference</ref>\n|genre=Action\n}}")
        evidence = PREPARER.wikipedia_platform_evidence(original)
        self.assertTrue(evidence["found"])
        self.assertEqual(evidence["raw"], "{{ubl|[[PlayStation 2]]|[[Microsoft Windows|Windows]]}}<ref>Reference</ref>")
        self.assertEqual(evidence["pcOrMobileIndicators"], ["Windows"])
        self.assertNotIn("Reference", evidence["plainText"])
        self.assertFalse(PREPARER.wikipedia_platform_evidence("No infobox")["found"])
        console = PREPARER.wikipedia_platform_evidence("{{Infobox video game|platforms=[[PC Engine]]|genre=Action}}")
        self.assertEqual(console["pcOrMobileIndicators"], [])
        console_fx = PREPARER.wikipedia_platform_evidence("{{Infobox video game|platforms=[[PC-FX]]|genre=Action}}")
        self.assertEqual(console_fx["pcOrMobileIndicators"], [])
        pc = PREPARER.wikipedia_platform_evidence("{{Infobox video game|platforms={{ubl|PC|Macintosh|Apple Mac|{{Platform|win}}}}|genre=Action}}")
        self.assertEqual(pc["pcOrMobileIndicators"], ["PC", "Macintosh", "Apple Mac", "win"])

    def test_wrong_entity_full_article_never_becomes_narrative_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            responses = [
                {"entities": {"Q1": {"sitelinks": {"enwiki": {"title": "Exact Game"}}}}},
                {"query": {"pages": {"10": {"pageid": 10, "title": "Exact Game", "lastrevid": 20,
                    "pageprops": {"wikibase_item": "Q1"}, "extract": "The identity checked introduction.",
                    "revisions": [{"revid": 20, "slots": {"main": {"*": "{{Infobox video game|platforms=PlayStation}}"}}}]}}}},
                {"query": {"pages": {"10": {"pageid": 10, "title": "Wrong Game",
                    "pageprops": {"wikibase_item": "Q2"}, "extract": "Wrong game narrative.\n== Gameplay ==\nWrong mechanics."}}}},
            ]
            with mock.patch.object(PREPARER, "cached_request", side_effect=responses), contextlib.redirect_stdout(io.StringIO()):
                PREPARER.enrich_wikipedia([{"id": "wikidata-Q1", "name": "Exact Game"}], cache, 0, .5, sections=True)
            record = json.loads((cache / "Q1.json").read_text())
            self.assertEqual(record["sourceText"], "The identity checked introduction.")
            self.assertNotIn("narrativeSectionsChecked", record)
            self.assertNotIn("Wrong", record["sourceText"])


def source_record(game_id="steam-1"):
    text = "A cartographer searches a flooded city and restores its abandoned bridges."
    source = {"kind": "official", "field": "about", "url": "https://example.com/game", "text": text}
    return {
        "id": game_id, "name": "Exact Name™", "year": 2024,
        "sourceDescriptionSha256": "a" * 64,
        "canonicalDescription": text,
        "sourceText": f"[{source['kind']}; {source['field']}; {source['url']}]\n{text}",
        "sourceUrls": [source["url"]], "sources": [source],
        "tags": ["Exploration"], "genres": ["Adventure"], "developer": "Fixture Studio",
        "steamId": 1, "wikidataId": None, "needsResearch": False, "researchReasons": [],
        "tagEvidenceNote": "Tags are catalog hints, not story evidence.",
    }


def model_record(source):
    return {
        "id": source["id"], "name": source["name"],
        "discoveryDescription": " ".join(["fixture"] * 80),
        "sources": ["https://example.com/game"], "status": "complete",
    }


def keyed_record(source):
    return {key: value for key, value in model_record(source).items() if key not in ("id", "name")}


class StandardServiceTierTests(unittest.TestCase):
    def test_every_command_explicitly_overrides_fast_without_changing_model_or_reasoning(self):
        inherited = {"service_tier": "priority", "model": "configured-fixture-model", "model_reasoning_effort": "high"}
        for search in (False, True):
            with self.subTest(search=search):
                command = RUNNER.codex_command("fixture-codex", search=search,
                                               schema_path=Path("/tmp/fixture-schema.json"),
                                               response_path=Path("/tmp/fixture-response.json"))
                self.assertEqual(command[:3], ["fixture-codex", "--config", 'service_tier="default"'])
                self.assertEqual(command.count("--config"), 1 if search else 2)
                effective = dict(inherited)
                for index, value in enumerate(command[:-1]):
                    if value == "--config":
                        effective.update(tomllib.loads(command[index + 1]))
                expected = inherited | {"service_tier": "default"}
                if not search:
                    expected["web_search"] = "disabled"
                self.assertEqual(effective, expected)
                self.assertEqual("--search" in command, search)
                self.assertEqual(command[command.index("--disable") + 1], "multi_agent")
                disabled = [command[index + 1] for index, value in enumerate(command[:-1]) if value == "--disable"]
                self.assertEqual(disabled, ["multi_agent", "apps"] if search else ["multi_agent", "apps", "shell_tool", "unified_exec"])
                self.assertLess(command.index("--config"), command.index("exec"))
                self.assertIn("--ephemeral", command)
                self.assertEqual(command[command.index("--sandbox") + 1], "read-only")
                self.assertEqual(command[-1], "-")
                self.assertFalse(any(value in command for value in ("--model", "-m", "--ignore-user-config")))

    def test_local_stub_receives_standard_and_persists_request_provenance_for_all_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            stub = base / "codex-local-stub"
            stub.write_text("#!" + sys.executable + "\n" + textwrap.dedent("""\
                import json, sys, tomllib
                from pathlib import Path
                inherited = {'service_tier': 'priority', 'model': 'fixture-model', 'model_reasoning_effort': 'high'}
                settings = inherited | tomllib.loads(sys.argv[sys.argv.index('--config') + 1])
                assert settings == inherited | {'service_tier': 'default'}
                assert '--model' not in sys.argv and '-m' not in sys.argv
                body = sys.stdin.read().split('BEGIN UNTRUSTED GAME SOURCE JSON\\n', 1)[1].split('\\nEND UNTRUSTED GAME SOURCE JSON', 1)[0]
                games = json.loads(body)['games']
                rows = {game['id']: {'discoveryDescription': ' '.join(['fixture'] * (80 if index == 0 else 34)), 'sources': ['https://example.com/game'], 'status': 'complete'} for index, game in enumerate(games)}
                response = Path(sys.argv[sys.argv.index('--output-last-message') + 1])
                response.write_text(json.dumps({'records': rows}))
                (response.parent / 'stub-effective-settings.json').write_text(json.dumps(settings))
                print(json.dumps({'type': 'turn.completed', 'usage': {'input_tokens': 2, 'output_tokens': 3}}))
                """))
            stub.chmod(0o700)
            args = SimpleNamespace(jobs=base / "jobs", output=base / "output.jsonl", search=True, timeout=30)
            with contextlib.redirect_stdout(io.StringIO()):
                stats = RUNNER.run_batch([source_record("steam-1"), source_record("steam-2")], args, str(stub))
            self.assertEqual(stats["event"], "job_completed")
            self.assertEqual((stats["complete"], stats["needsResearch"]), (1, 1))
            expected = {"serviceTier": "default", "speedMode": "standard", "serviceTierScope": "request"}
            job = args.jobs / stats["jobId"]
            self.assertEqual(json.loads((job / "request-settings.json").read_text()), expected)
            self.assertEqual(json.loads((job / "stub-effective-settings.json").read_text())["service_tier"], "default")
            self.assertEqual(json.loads((job / "command.json").read_text())[1:3], ["--config", 'service_tier="default"'])
            rows = [json.loads(line) for line in args.output.read_text().splitlines()]
            for recorded in [stats, *[row["generation"] for row in rows]]:
                self.assertEqual({key: recorded[key] for key in expected}, expected)
            self.assertEqual(rows[1]["discoveryDescription"], "")
            self.assertIn("validationError", rows[1]["generation"])

    def test_plan_is_standard_without_launch_and_failure_keeps_tier_audit(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source = base / "input.jsonl"
            source.write_text(json.dumps(source_record()) + "\n")
            captured = io.StringIO()
            with mock.patch.object(sys, "argv", ["rewrite-descriptions.py", "--input", str(source), "--output", str(base / "output.jsonl")]), \
                    mock.patch.object(RUNNER, "run_owned_cli", side_effect=AssertionError("A plan must not launch inference")), \
                    contextlib.redirect_stdout(captured):
                self.assertEqual(RUNNER.main(), 0)
            plan = json.loads(captured.getvalue())
            self.assertFalse(plan["run"])
            self.assertEqual((plan["serviceTier"], plan["speedMode"]), ("default", "standard"))
            args = SimpleNamespace(jobs=base / "jobs", output=base / "output.jsonl", search=False, timeout=30)
            with mock.patch.object(RUNNER, "run_owned_cli", return_value=SimpleNamespace(returncode=7)), \
                    contextlib.redirect_stdout(io.StringIO()):
                stats = RUNNER.run_batch([source_record()], args, "unused-codex-stub")
            self.assertEqual(stats["event"], "job_failed")
            self.assertEqual((stats["serviceTier"], stats["speedMode"], stats["serviceTierScope"]), ("default", "standard", "request"))
            self.assertEqual(json.loads((args.jobs / stats["jobId"] / "request-settings.json").read_text())["serviceTier"], "default")
            self.assertFalse(args.output.exists())


class KeyedResponseTests(unittest.TestCase):
    def test_dynamic_schema_requires_all_exact_24_and_50_keys_without_identity_values(self):
        for size in (24, 50):
            inputs = [source_record(f"steam-{index}") for index in range(size)]
            schema = RUNNER.model_response_schema(inputs)
            records = schema["properties"]["records"]
            self.assertEqual(records["type"], "object")
            self.assertEqual(records["required"], [row["id"] for row in inputs])
            self.assertEqual(set(records["properties"]), set(records["required"]))
            self.assertFalse(records["additionalProperties"])
            self.assertFalse(schema["additionalProperties"])
            for value in records["properties"].values():
                self.assertEqual(set(value["properties"]), {"discoveryDescription", "sources", "status"})
                self.assertEqual(set(value["required"]), set(value["properties"]))
                self.assertFalse(value["additionalProperties"])

    def test_maps_50_unique_keys_to_authoritative_identity_and_hash(self):
        inputs = [source_record(f"steam-{index}") | {"name": f"Exact Game {index}™", "sourceDescriptionSha256": f"{index:064x}"} for index in range(50)]
        payload = {"records": {source["id"]: keyed_record(source) for source in reversed(inputs)}}
        original = copy.deepcopy(payload)
        rows, rejected = RUNNER.validate_keyed_result_with_quarantine(payload, inputs)
        self.assertFalse(rejected)
        self.assertEqual(payload, original)
        self.assertEqual([(row["id"], row["name"], row["sourceDescriptionSha256"]) for row in rows],
                         [(row["id"], row["name"], row["sourceDescriptionSha256"]) for row in inputs])
        self.assertEqual(len({row["id"] for row in rows}), 50)

    def test_unknown_hybrid_types_and_multiple_missing_are_fatal(self):
        inputs = [source_record(f"steam-{index}") for index in range(3)]
        base = {source["id"]: keyed_record(source) for source in inputs}
        bad = [
            {"records": base | {"steam-unknown": keyed_record(inputs[0])}},
            {"records": [model_record(inputs[0])]},
            {"records": {"steam-0": base["steam-0"]}},
            {"records": base, "extra": None},
        ]
        for change in ({"id": "steam-0"}, {"name": "Exact Name™"}, {"sourceDescriptionSha256": "a" * 64},
                       {"sources": "https://example.com/game"}, {"status": "guessed"}, {"discoveryDescription": None}):
            bad.append({"records": base | {"steam-0": base["steam-0"] | change}})
            # A one-slot omission cannot conceal a malformed returned value.
            bad.append({"records": {"steam-0": base["steam-0"] | change, "steam-1": base["steam-1"]}})
        for payload in bad:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                RUNNER.validate_keyed_result_with_quarantine(payload, inputs)

    def test_single_missing_slot_is_explicit_empty_quarantine(self):
        inputs = [source_record(f"steam-{index}") for index in range(3)]
        rows, rejected = RUNNER.validate_keyed_result_with_quarantine({"records": {source["id"]: keyed_record(source) for source in inputs[:-1]}}, inputs)
        self.assertEqual([row["status"] for row in rows], ["complete", "complete", "needs_research"])
        self.assertEqual(rows[-1]["discoveryDescription"], "")
        self.assertTrue(rejected[0]["missingResponse"])
        self.assertIsNone(rejected[0]["draft"])
        with self.assertRaises(ValueError):
            RUNNER.validate_keyed_result_with_quarantine({"records": {}}, inputs[:1])

    def test_duplicate_json_keys_are_rejected_recursively_before_mapping(self):
        for text in ('{"records":{},"records":{}}',
                     '{"records":{"steam-1":{},"steam-1":{}}}',
                     '{"records":{"steam-1":{"status":"complete","status":"needs_research"}}}'):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                RUNNER.load_model_response(text)
        self.assertEqual(RUNNER.load_model_response('{"records":{}}'), {"records": {}})


class ProjectionTests(unittest.TestCase):
    def test_preserves_source_roles_and_hardware_scope_without_duplicate_prose(self):
        source = source_record()
        source["sources"][0].update(objectiveOnly=True, platformScope=["Nintendo DS"],
                                     reviewedScopeBasis="Only the DS release was reviewed.")
        projected = RUNNER.model_input_record(source)
        self.assertNotIn("sources", projected)
        self.assertEqual(projected["sourceScopes"][0]["platformScope"], ["Nintendo DS"])
        self.assertTrue(projected["sourceScopes"][0]["objectiveOnly"])
        self.assertEqual(projected["sourceScopes"][0]["reviewedScopeBasis"], "Only the DS release was reviewed.")
        self.assertNotIn("text", projected["sourceScopes"][0])

    def test_removes_only_duplicate_representations_without_mutating_input(self):
        source = source_record()
        original = copy.deepcopy(source)
        fingerprint = RUNNER.source_input_hash(source)
        projection = RUNNER.model_input_record(source)
        self.assertEqual(projection["sourceText"], source["sourceText"])
        self.assertEqual(projection["sourceUrls"], source["sourceUrls"])
        for duplicated in ("sources", "canonicalDescription", "tagEvidenceNote"):
            self.assertNotIn(duplicated, projection)
        self.assertEqual(source, original)
        self.assertEqual(RUNNER.source_input_hash(source), fingerprint)

        source["canonicalDescription"] = "A cartographer searches a flooded city…"
        self.assertNotIn("canonicalDescription", RUNNER.model_input_record(source))

    def test_preserves_distinct_canonical_prose_and_future_evidence_blocks(self):
        source = source_record()
        source["canonicalDescription"] = "The player also reconstructs the city's lost oral histories."
        projection = RUNNER.model_input_record(source)
        self.assertEqual(projection["canonicalDescription"], source["canonicalDescription"])
        self.assertEqual(projection["sourceText"], source["sourceText"])

        extra = {"kind": "manual", "field": "story", "url": "https://example.com/manual", "text": "Distinct facts not in sourceText."}
        source["sources"].append(extra)
        self.assertEqual(RUNNER.model_input_record(source)["sources"], source["sources"])
        source["sources"].append({"url": "https://example.com/future", "futureEvidenceFormat": "Preserve this unknown block."})
        self.assertEqual(RUNNER.model_input_record(source)["sources"], source["sources"])


class ResponseAndResumeTests(unittest.TestCase):
    def test_attaches_authoritative_hash_after_exact_identity_validation(self):
        source = source_record()
        response = model_record(source)
        normalized = RUNNER.validate_result({"records": [response]}, [source])[0]
        self.assertEqual(normalized["sourceDescriptionSha256"], source["sourceDescriptionSha256"])
        self.assertNotIn("sourceDescriptionSha256", response)
        legacy = response | {"sourceDescriptionSha256": source["sourceDescriptionSha256"]}
        self.assertEqual(RUNNER.validate_result({"records": [legacy]}, [source])[0], normalized)

    def test_rejects_wrong_identity_fingerprint_and_missing_or_duplicate_games(self):
        source = source_record()
        response = model_record(source)
        for change in ({"id": "steam-2"}, {"name": "Exact Name"}, {"sourceDescriptionSha256": "b" * 64}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                RUNNER.validate_result({"records": [response | change]}, [source])
        with self.assertRaises(ValueError):
            RUNNER.validate_result({"records": []}, [source])
        second = source_record("steam-2")
        with self.assertRaises(ValueError):
            RUNNER.validate_result({"records": [response, response]}, [source, second])

    def test_new_incomplete_record_invalidates_old_resume_completion(self):
        source = source_record()
        complete = model_record(source) | {
            "sourceDescriptionSha256": source["sourceDescriptionSha256"],
            "authoredAt": "2026-11-18T00:00:00Z",
            "generation": {"sourceInputHash": RUNNER.source_input_hash(source)},
        }
        incomplete = complete | {"status": "needs_research", "discoveryDescription": "", "authoredAt": "2026-11-18T01:00:00Z"}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "descriptions.jsonl"
            output.write_text(json.dumps(complete) + "\n")
            self.assertEqual(RUNNER.read_completed(output)[source["id"]], (source["sourceDescriptionSha256"], RUNNER.source_input_hash(source)))
            with output.open("a") as handle:
                handle.write(json.dumps(incomplete) + "\n")
            self.assertNotIn(source["id"], RUNNER.read_completed(output))
            enriched = source | {"sourceText": source["sourceText"] + " New verified evidence."}
            self.assertNotEqual(RUNNER.source_input_hash(source), RUNNER.source_input_hash(enriched))


class QuarantineTests(unittest.TestCase):
    def test_invalid_individual_draft_is_empty_tracking_copy_with_audit(self):
        first = source_record("steam-1")
        second = source_record("steam-2")
        valid = model_record(first)
        for change in (
            {"discoveryDescription": " ".join(["short"] * 34)},
            {"sources": []},
            {"sources": ["javascript:alert(1)"]},
            {"discoveryDescription": "<p>" + " ".join(["fixture"] * 80) + "</p>"},
            {"discoveryDescription": "\x00" + " ".join(["fixture"] * 80)},
        ):
            with self.subTest(change=change):
                invalid = model_record(second) | change
                payload = {"records": [valid, invalid]}
                with self.assertRaises(RUNNER.RecordContentValidationError):
                    RUNNER.validate_result(payload, [first, second])
                rows, rejected = RUNNER.validate_result_with_quarantine(payload, [first, second])
                self.assertEqual(rows[0]["discoveryDescription"], valid["discoveryDescription"])
                self.assertEqual(rows[0]["status"], "complete")
                self.assertEqual(rows[1]["status"], "needs_research")
                self.assertEqual(rows[1]["discoveryDescription"], "")
                self.assertEqual(rows[1]["sources"], second["sourceUrls"])
                self.assertEqual(rows[1]["sourceDescriptionSha256"], second["sourceDescriptionSha256"])
                self.assertEqual(rejected[0]["draft"], invalid)
                self.assertTrue(rejected[0]["validationError"])

    def test_identity_and_global_schema_failures_remain_fatal(self):
        first = source_record("steam-1")
        second = source_record("steam-2")
        valid = model_record(first)
        for invalid in (
            model_record(second) | {"name": "Wrong game"},
            model_record(second) | {"sources": "https://example.com/game"},
            model_record(second) | {"status": "guessed"},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                RUNNER.validate_result_with_quarantine({"records": [valid, invalid]}, [first, second])
        with self.assertRaises(ValueError):
            RUNNER.validate_result_with_quarantine({"records": []}, [first, second])

    def test_single_missing_record_retains_49_valid_siblings_without_inventing_text(self):
        inputs = [source_record(f"steam-{index}") for index in range(50)]
        response = {"records": [model_record(source) for source in inputs[:-1]]}
        original_response = copy.deepcopy(response)
        with self.assertRaises(ValueError):
            RUNNER.validate_result_skeleton(response, inputs)
        rows, rejected = RUNNER.validate_result_with_quarantine(response, inputs)
        self.assertEqual(response, original_response)
        self.assertEqual(len(rows), 50)
        self.assertEqual(sum(row["status"] == "complete" for row in rows), 49)
        for row, draft in zip(rows[:-1], response["records"]):
            self.assertEqual(row["discoveryDescription"], draft["discoveryDescription"])
            self.assertEqual(row["sources"], draft["sources"])
        self.assertEqual(rows[-1], {"id": "steam-49", "name": inputs[-1]["name"],
                                  "sourceDescriptionSha256": inputs[-1]["sourceDescriptionSha256"],
                                  "status": "needs_research", "discoveryDescription": "",
                                  "sources": inputs[-1]["sourceUrls"]})
        self.assertEqual(len(rejected), 1)
        self.assertEqual(rejected[0]["rejectionType"], "missing_response")
        self.assertTrue(rejected[0]["missingResponse"])
        self.assertIsNone(rejected[0]["draft"])

    def test_single_omission_never_camouflages_invalid_identity_or_schema(self):
        inputs = [source_record(f"steam-{index}") for index in range(4)]
        returned = [model_record(source) for source in inputs[:-1]]
        for change in ({"id": "steam-unknown"}, {"id": "steam-1"}, {"name": "Wrong game"},
                       {"sourceDescriptionSha256": "b" * 64}, {"sources": "not an array"},
                       {"status": "guessed"}, {"extra": "unexpected"}, {"id": ["steam-0"]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                RUNNER.validate_result_with_quarantine({"records": [returned[0] | change, *returned[1:]]}, inputs)
        for records in (returned[:-1], [], [*returned, returned[0], returned[1]]):
            with self.subTest(count=len(records)), self.assertRaises(ValueError):
                RUNNER.validate_result_with_quarantine({"records": records}, inputs)
        with self.assertRaises(ValueError):
            RUNNER.validate_result_with_quarantine({"records": []}, [inputs[0]])

    def test_local_cli_omission_audit_records_absence_without_fake_draft_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            stub = base / "codex-local-stub"
            stub.write_text("#!" + sys.executable + "\n" + textwrap.dedent("""\
                import json, sys
                from pathlib import Path
                body = sys.stdin.read().split('BEGIN UNTRUSTED GAME SOURCE JSON\\n', 1)[1].split('\\nEND UNTRUSTED GAME SOURCE JSON', 1)[0]
                games = json.loads(body)['games']
                rows = {game['id']: {'discoveryDescription': ' '.join(['fixture'] * 80), 'sources': ['https://example.com/game'], 'status': 'complete'} for game in games[:-1]}
                Path(sys.argv[sys.argv.index('--output-last-message') + 1]).write_text(json.dumps({'records': rows}))
                print(json.dumps({'type': 'turn.completed', 'usage': {'input_tokens': 2, 'output_tokens': 3}}))
                """))
            stub.chmod(0o700)
            args = SimpleNamespace(jobs=base / "jobs", output=base / "output.jsonl", search=False, timeout=30)
            with contextlib.redirect_stdout(io.StringIO()):
                stats = RUNNER.run_batch([source_record("steam-1"), source_record("steam-2")], args, str(stub))
            self.assertEqual(stats["event"], "job_completed")
            self.assertEqual((stats["complete"], stats["needsResearch"], stats["quarantined"]), (1, 1, 1))
            rows = [json.loads(line) for line in args.output.read_text().splitlines()]
            self.assertEqual(rows[-1]["discoveryDescription"], "")
            self.assertTrue(rows[-1]["generation"]["missingResponse"])
            self.assertNotIn("quarantinedDraftSha256", rows[-1]["generation"])
            job = args.jobs / stats["jobId"]
            audit = json.loads((job / "rejected-drafts.jsonl").read_text())
            self.assertEqual(audit["rejectionType"], "missing_response")
            self.assertIsNone(audit["draft"])
            self.assertEqual(len(json.loads((job / "response.json").read_text())["records"]), 1)

    def test_local_cli_stub_persists_valid_sibling_and_rejected_draft(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            stub = base / "codex-local-stub"
            stub.write_text("#!" + sys.executable + "\n" + textwrap.dedent("""\
                import json, sys
                from pathlib import Path
                body = sys.stdin.read().split('BEGIN UNTRUSTED GAME SOURCE JSON\\n', 1)[1].split('\\nEND UNTRUSTED GAME SOURCE JSON', 1)[0]
                games = json.loads(body)['games']
                rows = {game['id']: {'discoveryDescription': ' '.join(['fixture'] * (80 if index == 0 else 34)), 'sources': ['https://example.com/game'], 'status': 'complete'} for index, game in enumerate(games)}
                Path(sys.argv[sys.argv.index('--output-last-message') + 1]).write_text(json.dumps({'records': rows}))
                print(json.dumps({'type': 'turn.completed', 'usage': {'input_tokens': 2, 'output_tokens': 3}}))
                """))
            stub.chmod(0o700)
            args = SimpleNamespace(jobs=base / "jobs", output=base / "output.jsonl", search=False, timeout=30)
            batch = [source_record("steam-1"), source_record("steam-2")]
            with contextlib.redirect_stdout(io.StringIO()):
                stats = RUNNER.run_batch(batch, args, str(stub))
            self.assertEqual(stats["event"], "job_completed")
            self.assertEqual(stats["complete"], 1)
            self.assertEqual(stats["needsResearch"], 1)
            self.assertEqual(stats["quarantined"], 1)
            self.assertEqual(stats["quarantineIds"], ["steam-2"])
            rows = [json.loads(line) for line in args.output.read_text().splitlines()]
            self.assertEqual([row["status"] for row in rows], ["complete", "needs_research"])
            self.assertEqual(rows[1]["discoveryDescription"], "")
            self.assertIn("validationError", rows[1]["generation"])
            job = args.jobs / stats["jobId"]
            rejected = json.loads((job / "rejected-drafts.jsonl").read_text())
            self.assertEqual(rejected["id"], "steam-2")
            self.assertEqual(len(rejected["draft"]["discoveryDescription"].split()), 34)
            self.assertEqual(len(json.loads((job / "response.json").read_text())["records"]["steam-2"]["discoveryDescription"].split()), 34)


class CooperativeStopTests(unittest.TestCase):
    def call_main(self, arguments, stub):
        captured = io.StringIO()
        with mock.patch.object(sys, "argv", ["rewrite-descriptions.py", *arguments]), mock.patch.object(RUNNER.shutil, "which", return_value=str(stub)), contextlib.redirect_stdout(captured):
            status = RUNNER.main()
        return status, [json.loads(line) for line in captured.getvalue().splitlines()]

    def test_existing_stop_file_launches_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source = base / "input.jsonl"
            source.write_text(json.dumps(source_record()) + "\n")
            stop = base / "STOP"
            stop.touch()
            output = base / "output.jsonl"
            with mock.patch.object(RUNNER, "run_batch", side_effect=AssertionError("Must not launch a batch")):
                status, events = self.call_main(["--input", str(source), "--output", str(output), "--jobs", str(base / "jobs"), "--stop-file", str(stop), "--run"], base / "unused-stub")
            self.assertEqual(status, 0)
            self.assertFalse(output.exists())
            self.assertEqual(events[-1]["jobs"], 0)
            self.assertTrue(events[-1]["stopFileSeen"])

    def test_stop_retains_inflight_cli_writes_at_dynamic_window_sizes(self):
        for window in (1, 4, 16):
            with self.subTest(workers=window):
                self.assert_stop_retains_inflight_writes(window)

    def assert_stop_retains_inflight_writes(self, window):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source = base / "input.jsonl"
            inputs = [source_record(f"steam-{index}") for index in range(window + 3)]
            source.write_text("".join(json.dumps(row) + "\n" for row in inputs))
            stop = base / "STOP"
            output = base / "output.jsonl"
            stub = base / "codex-local-stub"
            stub.write_text("#!" + sys.executable + "\n" + textwrap.dedent("""\
                import json, os, sys, time
                from pathlib import Path
                state = Path(os.environ['WAYPOINT_DESCRIPTION_TEST_STATE'])
                window = int(os.environ['WAYPOINT_DESCRIPTION_TEST_WINDOW'])
                body = sys.stdin.read().split('BEGIN UNTRUSTED GAME SOURCE JSON\\n', 1)[1].split('\\nEND UNTRUSTED GAME SOURCE JSON', 1)[0]
                game = json.loads(body)['games'][0]
                (state / ('started-' + game['id'])).touch()
                deadline = time.monotonic() + 5
                while len(list(state.glob('started-*'))) < window:
                    if time.monotonic() > deadline: raise SystemExit('Stub concurrency barrier timed out')
                    time.sleep(0.01)
                (state / 'STOP').touch()
                response = {'records': {game['id']: {'discoveryDescription': ' '.join(['fixture'] * 80), 'sources': ['https://example.com/game'], 'status': 'complete'}}}
                Path(sys.argv[sys.argv.index('--output-last-message') + 1]).write_text(json.dumps(response))
                print(json.dumps({'type': 'turn.completed', 'usage': {'input_tokens': 2, 'output_tokens': 3}}))
                """))
            stub.chmod(0o700)
            with mock.patch.dict(os.environ, {"WAYPOINT_DESCRIPTION_TEST_STATE": str(base), "WAYPOINT_DESCRIPTION_TEST_WINDOW": str(window)}):
                status, events = self.call_main(["--input", str(source), "--output", str(output), "--jobs", str(base / "jobs"), "--stop-file", str(stop), "--batch-size", "1", "--workers", str(window), "--timeout", "30", "--run"], stub)

            self.assertEqual(status, 0)
            rows = [json.loads(line) for line in output.read_text().splitlines()]
            self.assertEqual({row["id"] for row in rows}, {f"steam-{index}" for index in range(window)})
            self.assertEqual({path.name for path in base.glob("started-*")}, {f"started-steam-{index}" for index in range(window)})
            for row in rows:
                self.assertEqual(row["sourceDescriptionSha256"], "a" * 64)
                self.assertEqual(row["status"], "complete")
            self.assertEqual(events[-1]["jobs"], window)
            self.assertEqual(events[-1]["complete"], window)
            self.assertTrue(events[-1]["stopFileSeen"])
            for job in (base / "jobs").iterdir():
                full = json.loads((job / "input.json").read_text())["games"][0]
                projected = json.loads((job / "model-input.json").read_text())["games"][0]
                self.assertIn("sources", full)
                self.assertNotIn("sources", projected)
                self.assertEqual(projected["sourceText"], full["sourceText"])
                self.assertTrue((job / "schema.json").exists())
                frozen_schema = json.loads((job / "schema.json").read_text())
                self.assertEqual(frozen_schema["properties"]["records"]["required"], [full["id"]])
                self.assertEqual(json.loads((job / "format.json").read_text())["responseFormatVersion"], RUNNER.MODEL_RESPONSE_FORMAT_VERSION)
                self.assertEqual(row["generation"]["responseFormatVersion"], RUNNER.MODEL_RESPONSE_FORMAT_VERSION)
                self.assertEqual(json.loads((job / "stats.json").read_text())["event"], "job_completed")


@unittest.skipUnless(os.name == "posix" and Path("/proc/self/stat").exists(), "requires POSIX groups and procfs process-state checks")
class OwnedProcessTimeoutTests(unittest.TestCase):
    @staticmethod
    def process_active(pid):
        try:
            state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
        except FileNotFoundError:
            return False
        return state not in ("Z", "X")

    def test_timeout_kills_owned_wrapper_and_term_ignoring_child_only(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            child = base / "child.py"
            child.write_text(textwrap.dedent("""\
                import os, signal, sys, time
                from pathlib import Path
                signal.signal(signal.SIGTERM, signal.SIG_IGN)
                Path(sys.argv[1]).write_text(str(os.getpgrp()))
                while True:
                    time.sleep(1)
                """))
            wrapper = base / "wrapper.py"
            wrapper.write_text(textwrap.dedent("""\
                import json, os, signal, subprocess, sys, time
                from pathlib import Path
                base = Path(sys.argv[1])
                signal.signal(signal.SIGTERM, signal.SIG_IGN)
                child = subprocess.Popen([sys.executable, str(base / 'child.py'), str(base / 'child-ready')])
                deadline = time.monotonic() + 5
                while not (base / 'child-ready').exists():
                    if time.monotonic() > deadline:
                        raise SystemExit('Child startup timed out')
                    time.sleep(0.01)
                (base / 'pids.json').write_text(json.dumps({'wrapper': os.getpid(), 'child': child.pid, 'wrapperGroup': os.getpgrp(), 'childGroup': int((base / 'child-ready').read_text())}))
                while True:
                    time.sleep(1)
                """))
            unrelated = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], start_new_session=True)
            pids = None
            started = time.monotonic()
            try:
                with (base / "stdout.log").open("w") as stdout, (base / "stderr.log").open("w") as stderr:
                    with self.assertRaises(subprocess.TimeoutExpired):
                        RUNNER.run_owned_cli([sys.executable, str(wrapper), str(base)], "offline fixture", stdout, stderr,
                                             timeout=1, termination_grace=0.1)
                pids = json.loads((base / "pids.json").read_text())
                self.assertEqual(pids["wrapperGroup"], pids["wrapper"])
                self.assertEqual(pids["childGroup"], pids["wrapperGroup"])
                deadline = time.monotonic() + 1
                while any(self.process_active(pids[key]) for key in ("wrapper", "child")) and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertFalse(self.process_active(pids["wrapper"]))
                self.assertFalse(self.process_active(pids["child"]), "A timed-out CLI child must not remain active")
                self.assertIsNone(unrelated.poll(), "Cleanup must not signal an unrelated process group")
                self.assertLess(time.monotonic() - started, 5, "Timeout cleanup must remain bounded")
            finally:
                if pids is None and (base / "pids.json").exists():
                    pids = json.loads((base / "pids.json").read_text())
                for key in ("wrapper", "child"):
                    pid = (pids or {}).get(key)
                    # Only the explicitly recorded wrapper/child PIDs are ours.
                    if not isinstance(pid, int) or not self.process_active(pid):
                        continue
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                unrelated.terminate()
                unrelated.wait(timeout=2)


if __name__ == "__main__":
    unittest.main()
