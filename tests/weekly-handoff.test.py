"""Exercise the subscription-only handoff using fixture data and a mocked dispatch."""
import base64
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import weekly_handoff as handoff
from release_catalog import digest, encode, read, write


class WeeklyTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.state = self.root / "100-2"
        mocked = patch.multiple(handoff, DATA=self.root, STATE=self.state, LOCAL=self.root)
        mocked.start()
        self.addCleanup(mocked.stop)
        self.evidence = {"name": "Test Bridge", "id": "steam-1", "sourceUrls": ["https://store.steampowered.com/app/1/"],
                         "sourceDescriptionSha256": digest("Build a bridge."), "canonicalDescription": "Build a bridge."}
        self.draft = {**self.evidence, "sources": self.evidence["sourceUrls"], "status": "complete",
                      "authoredAt": "2026-12-16T10:00:00Z",
                      "discoveryDescription": "You design bridges on a grid, choosing where the supports go and which materials to use. Test each crossing with a truck and watch which pieces buckle under the load. A fixed budget limits your options as the distance between the two sides of the river increases."}
        write(self.state / "input.jsonl", encode(self.evidence))
        write(self.state / "summaries.jsonl", encode(self.draft))
        write(self.root / "games.json.gz", gzip.compress(b"[]"))
        write(self.root / "similarity-embeddings.json", encode({"catalogSha256": digest("[]")}))
        self.meta = handoff.metadata(self.state, "100", "2")
        write(self.state / "batch-meta.json", encode(self.meta))
        write(self.root / "current.json", encode(self.meta))

    def test_only_reviewed_fields_cross_into_actions(self):
        calls = []
        execute = subprocess.run
        def run(cmd, **kw):
            if cmd[0] == "gh":
                calls.append(json.loads(kw["input"]))
                self.assertEqual(cmd[1:4], ["workflow", "run", "catalog-release.yml"])
                return
            self.assertEqual(cmd[0], "node")
            return execute(cmd, **kw)
        with patch.object(subprocess, "run", side_effect=run), patch.object(sys, "argv", ["handoff", "submit"]):
            handoff.main()
            with self.assertRaises(ValueError):
                handoff.main()
        self.assertEqual(len(calls), 1)
        self.assertEqual(set(calls[0]), {"run_id", "attempt", "summaries"})
        data = json.loads(gzip.decompress(base64.b64decode(calls[0]["summaries"])))
        self.assertEqual(data, [[self.draft[k] for k in ("id", "discoveryDescription", "sources", "authoredAt")]])
        event = self.root / "event.json"
        write(event, encode({"inputs": calls[0]}))
        with patch.dict(os.environ, GITHUB_EVENT_PATH=str(event)), patch.object(sys, "argv", ["handoff", "receive"]):
            handoff.main()
        item = read(self.state / "summaries.jsonl")
        self.assertEqual(item["name"], "Test Bridge")
        self.assertEqual(item["generation"]["discoveryRun"], "100")
        self.assertNotIn("canonicalDescription", item)

    def test_rejects_mismatched_artifacts_and_superseded_catalog(self):
        handoff.validate(self.state, "100", "2")
        for key, value in [("run_id", "101"), ("attempt", "3"), ("date", "2001-01-01"),
                           ("catalogSha256", "bad"), ("inputSha256", "bad")]:
            write(self.state / "batch-meta.json", encode({**self.meta, key: value}))
            with self.assertRaises(ValueError):
                handoff.validate(self.state, "100", "2")
        write(self.state / "batch-meta.json", encode(self.meta))
        write(self.root / "games.json.gz", gzip.compress(b"[1]"))
        with self.assertRaisesRegex(ValueError, "Catalog changed"):
            handoff.validate(self.state, "100", "2")

    def test_rejects_wrong_games_sources_and_bad_prose(self):
        for change in (dict(name="Other"), dict(sources=[]), dict(id="steam-2"),
                       dict(sourceDescriptionSha256="f"*64), dict(status="needs_research")):
            with self.assertRaises(ValueError):
                handoff.validate_records(self.state, [{**self.draft, **change}])
        with self.assertRaises(ValueError):
            handoff.validate_records(self.state, [self.draft, self.draft])
        execute = subprocess.run
        with patch.object(subprocess, "run", side_effect=lambda *a, **kw: execute(*a, **kw, capture_output=True)):
            with self.assertRaises(subprocess.CalledProcessError):
                handoff.validate_records(self.state, [dict(self.draft, discoveryDescription="Too short.")])
        with self.assertRaises(ValueError):
            handoff.unpack(self.state, base64.b64encode(gzip.compress(b"x" * 512001)))

    def test_empty_week_skips_dispatch(self):
        write(self.state / "summaries.jsonl", b"")
        with patch.object(handoff, "pack", return_value="empty"), patch.object(handoff, "unpack", return_value=[]), \
             patch.object(subprocess, "run") as dispatch, patch.object(sys, "argv", ["handoff", "submit"]):
            handoff.main()
            dispatch.assert_not_called()
            self.assertFalse((self.state / "submitted.json").exists())

    def test_editorial_pick_requires_independent_evidence(self):
        write(self.state / "input.jsonl", encode(dict(self.evidence, editorial=True)))
        with self.assertRaisesRegex(ValueError, "independent source"):
            handoff.validate_records(self.state, [self.draft])
        record = dict(self.draft, sources=self.draft["sources"] + ["https://publisher.example.com/game"])
        self.assertEqual(len(handoff.validate_records(self.state, [record])), 1)

    def test_unresolved_games_do_not_block_a_review_refresh(self):
        write(self.state / "summaries.jsonl", encode(dict(self.draft, status="needs_research")))
        self.assertEqual(handoff.unpack(self.state, handoff.pack(self.state)), [])


if __name__ == "__main__":
    unittest.main()
