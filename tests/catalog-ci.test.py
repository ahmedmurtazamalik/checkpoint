"""Offline checks for main pushes, weekly publication and publishing."""
from io import BytesIO
import json
from contextlib import chdir
from zipfile import ZipFile
from hashlib import sha256
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import call, patch
from urllib.error import HTTPError
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
with patch.dict(os.environ, GITHUB_REPOSITORY="owner/checkpoint", GITHUB_SHA="merged"):
    import catalog_ci as ci


class SitePushTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(ci, "CLIENT", root))
        self.enterContext(patch.dict(os.environ, GITHUB_EVENT_NAME="push",
                                          CLOUDFLARE_API_TOKEN="fixture", BEFORE="a" * 40))
        for name in ["index.html", "updates.json", "runtime-manifest.json", "theme.css"]:
            (root / name).write_text(name)
        self.current = self.enterContext(patch.object(ci, "api", return_value={"sha": ci.SHA}))

    def test_scoped_checks_and_blocked_data_edits(self):
        self.assertEqual(ci.scope(["dist/app.js", "dist/styles.css"]), "app")
        self.assertEqual(ci.scope(["dist/similarity.js", "tests/example.py"]), "ranking")
        self.assertEqual(ci.scope(["dist/styles.css", "server/runtime.js"]), "full")
        self.assertEqual(ci.scope(["dist/search-aliases.js"]), "search")
        self.assertEqual(ci.scope(["dist/map-engine.js"]), "map")
        for name in ["scripts/catalog-releases.json", "dist/data/games.json.gz",
                     "scripts/discovery-descriptions/0012.jsonl", "dist/data/dynamic-layout-1.bin"]:
            with self.assertRaisesRegex(SystemExit, "managed"):
                ci.scope(["dist/app.js", name])

    def test_preview_then_production_and_stop_if_main_changes(self):
        with patch.object(ci, "deploy") as deploy:
            ci.site()
            self.assertEqual(deploy.call_args_list, [call("preview"), call("production")])
            deploy.reset_mock()
            self.current.side_effect = [{"sha": ci.SHA}, {"sha": "new"}]
            with self.assertRaisesRegex(SystemExit, "outdated main"):
                ci.site()
            deploy.assert_called_once_with("preview")

    def test_no_deploy_with_stale_main_or_missing_credentials(self):
        with patch.object(ci, "deploy") as deploy:
            self.current.return_value = {"sha": "later"}
            with self.assertRaisesRegex(SystemExit, "outdated main"):
                ci.site()
            del os.environ["CLOUDFLARE_API_TOKEN"]
            with self.assertRaisesRegex(SystemExit, "Missing CLOUDFLARE"):
                ci.site()
            deploy.assert_not_called()

    def test_old_preview_cannot_pass_even_when_catalog_and_feed_match(self):
        def fetch(request, **kwargs):
            return BytesIO(previous[urlsplit(request.full_url).path.lstrip("/")])

        previous = {path.name: path.read_bytes() for path in ci.CLIENT.iterdir()}
        previous["deployment.json"] = json.dumps({"revision": "old", "sha256": ci.fingerprint(ci.CLIENT)}).encode()
        (ci.CLIENT / "theme.css").write_text("changed")
        with patch.object(ci, "run", side_effect=[ci.SHA, "https://checkpoint-preview.owner.workers.dev"]) as command, \
             patch.object(ci, "urlopen", side_effect=fetch), patch.object(ci.time, "sleep"):
            with self.assertRaisesRegex(SystemExit, "deployment.json"):
                ci.site()
            self.assertEqual(command.call_count, 2)
            self.assertIn("wrangler.preview.json", command.call_args.args)
            new = json.loads((ci.CLIENT / "deployment.json").read_text())
            self.assertEqual(new["revision"], ci.SHA)
            self.assertNotEqual(new["sha256"], json.loads(previous["deployment.json"])["sha256"])

    def test_public_checks_identify_the_caller_and_report_http_errors(self):
        origin = "https://checkpoint-preview.owner.workers.dev"
        files = {"updates.json": b"[]"}
        denied = HTTPError(origin, 403, "Forbidden", {}, None)
        with patch.object(ci, "urlopen", side_effect=denied) as fetch, patch.object(ci.time, "sleep"):
            with self.assertRaisesRegex(SystemExit, "updates.json: HTTP 403"):
                ci.verify_files(origin, ci.SHA, files)
            request = fetch.call_args.args[0]
            self.assertEqual(request.full_url, f"{origin}/updates.json?release={ci.SHA}")
            self.assertEqual(request.get_header("User-agent"), "Checkpoint-Deploy/1.0 (+https://github.com/owner/checkpoint)")
            self.assertEqual(set(request.headers), {"User-agent", "Accept"})
        with patch.object(ci, "urlopen", side_effect=[denied, BytesIO(b"[]")]), patch.object(ci.time, "sleep"):
            ci.verify_files(origin, ci.SHA, files)


class CatalogTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(chdir(root))
        self.enterContext(patch.dict(os.environ, CLOUDFLARE_API_TOKEN="fixture",
                                     DISCOVERY_ID="42", DISCOVERY_ATTEMPT="2"))
        ci.CLIENT.mkdir(parents=True)
        (ci.CLIENT / "updates.json").write_text("{}")
        ci.snapshot.STATE.mkdir(parents=True)
        (ci.snapshot.STATE / "parent").write_text("feed")
        self.current = self.enterContext(patch.object(ci, "api", return_value={"sha": ci.SHA}))
        self.deploy = self.enterContext(patch.object(ci, "deploy", return_value="https://preview.example"))
        self.save = self.enterContext(patch.object(ci.snapshot, "save"))
        self.prune = self.enterContext(patch.object(ci.snapshot, "prune"))
        self.push = self.enterContext(patch.object(ci.subprocess, "run"))

    def test_verified_snapshot_is_published_without_a_pr(self):
        ci.publish()
        self.assertEqual(self.deploy.call_args_list, [call("preview"), call("production")])
        self.save.assert_called_once()
        self.push.assert_called_once_with(["bash", "scripts/daily-catalog.sh", "publish"], check=True)
        self.prune.assert_called_once()

    def test_failed_preview_stale_main_or_modified_site_stops_publication(self):
        self.deploy.return_value = None
        with self.assertRaisesRegex(SystemExit, "Preview"):
            ci.publish()
        self.save.assert_not_called()
        self.deploy.return_value = "https://preview.example"
        self.current.side_effect = [{"sha": ci.SHA}, {"sha": "newer"}]
        with self.assertRaisesRegex(SystemExit, "outdated"):
            ci.publish()
        self.current.side_effect = None
        self.save.side_effect = lambda: (ci.CLIENT / "updates.json").write_text("changed")
        with self.assertRaisesRegex(SystemExit, "changed"):
            ci.publish()
        self.assertNotIn(call("production"), self.deploy.call_args_list)
        self.push.assert_not_called()
        self.prune.assert_not_called()

    def test_only_current_discovery_on_main_is_accepted(self):
        run = dict(head_repository={"full_name":ci.REPO}, head_branch="main", head_sha=ci.SHA,
                   path=".github/workflows/catalog-daily.yml", event="schedule", conclusion="success", run_attempt=2)
        with patch.object(ci.snapshot, "restore"), patch.object(ci, "run", return_value='{"run_id":"42","attempt":"2"}') as git:
            self.current.side_effect = [run, {"sha":ci.SHA}]
            ci.discovery()
            for change in [dict(conclusion="failure"), dict(head_sha="old"), dict(run_attempt=1),
                           dict(head_branch="fork"), dict(event="push")]:
                self.current.side_effect = [run | change]
                with self.assertRaises(SystemExit):
                    ci.discovery()
            self.current.side_effect = [run, {"sha":ci.SHA}]
            git.return_value = '{"run_id":"43","attempt":"1"}'
            with self.assertRaisesRegex(SystemExit, "superseded"):
                ci.discovery()

    def test_snapshot_roundtrip_and_archive_boundaries(self):
        for name in ci.snapshot.FIXED | {"scripts/discovery-descriptions/0012.jsonl"}:
            path = Path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name)
        path = Path("snapshot.zip")
        digest = ci.snapshot.pack(path)
        sample = Path("dist/data/layout.json")
        sample.write_text("old")
        with self.assertRaisesRegex(ValueError, "checksum"):
            ci.snapshot.unpack(path, "bad")
        ci.snapshot.unpack(path, digest)
        self.assertEqual(sample.read_text(), str(sample))
        with ZipFile(path, "a") as archive:
            archive.writestr("scripts/catalog_ci.py", "bad")
        with self.assertRaisesRegex(ValueError, "contents"):
            ci.snapshot.unpack(path, sha256(path.read_bytes()).hexdigest())
        self.assertFalse(Path("scripts/catalog_ci.py").exists())

    def test_retains_three_recent_and_quarterly_recovery_points(self):
        entries = [{"asset":i, "quarter":i // 4} for i in range(24)]
        self.assertEqual([x["asset"] for x in ci.snapshot.retain(entries)], [0,1,2,4,8,12])


if __name__ == "__main__":
    unittest.main()
