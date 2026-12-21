"""Offline checks for main pushes, weekly release approvals and publishing."""
from io import BytesIO
import json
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

    def test_checks_the_entire_push_and_fails_closed_on_unreviewed_ledger(self):
        with patch.object(ci, "run", return_value="") as git:
            ci.select()
            git.assert_called_once_with("git", "diff", "--name-only", "a" * 40, ci.SHA, "--",
                                        "scripts/catalog-releases.json")
            self.current.assert_not_called()
            git.return_value = "scripts/catalog-releases.json"
            self.current.return_value = []
            with self.assertRaisesRegex(SystemExit, "without a matching"):
                ci.select()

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


class ReleaseApprovalTests(unittest.TestCase):
    def setUp(self):
        repo = {"full_name": ci.REPO}
        pr = dict(number=18, merged=True, merged_by={"login": "maintainer"}, merge_commit_sha=ci.SHA,
                  base={"ref": "main"}, head=dict(ref="catalog/release-42-2", repo=repo, sha="reviewed"))
        run = dict(head_repository=repo, head_branch="main", path=".github/workflows/catalog-release.yml",
                   event="workflow_dispatch", conclusion="success", run_attempt=2)
        self.pr = dict(pr, merged=False, base={"ref": "main", "sha": "base"})
        self.release = run
        run.update(head_sha="base", status="completed")
        self.reviews = []
        self.approval = dict(user={"login": "owner"}, commit_id="reviewed", state="APPROVED")
        replies = {f"commits/{ci.SHA}/pulls": [pr], "pulls/18": pr,
                   "pulls/18/reviews?per_page=100": self.reviews, "actions/runs/42/attempts/2": run}
        self.enterContext(patch.object(ci, "api", side_effect=replies.__getitem__))
        self.output = self.enterContext(patch.object(ci, "output"))

    def test_pr_reuses_the_successful_attempt_after_release_finishes(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, GITHUB_EVENT_NAME="pull_request",
                                                             GITHUB_EVENT_PATH=tmp + "/event.json"):
            Path(os.environ["GITHUB_EVENT_PATH"]).write_text(json.dumps({"pull_request": self.pr}))
            running = dict(self.release, status="in_progress", conclusion=None)
            with patch.object(ci, "api", side_effect=[running, self.release]) as api, patch.object(ci.time, "sleep"):
                ci.select()
                self.assertEqual(api.call_args_list, [call("actions/runs/42/attempts/2")] * 2)
        self.output.assert_called_once_with(run_id="42", attempt="2", head="reviewed")

    def test_ordinary_and_fork_prs_do_not_select_artifacts(self):
        for change in ({"ref": "feature"}, {"repo": {"full_name": "fork/checkpoint"}}):
            ci.select_pr(dict(self.pr, head=self.pr["head"] | change))
        self.output.assert_not_called()

    def test_unverified_release_cannot_skip_checks(self):
        for change in (dict(head_sha="old"), dict(conclusion="failure"), dict(run_attempt=1),
                       dict(path=".github/workflows/deploy.yml"), dict(head_branch="other")):
            with self.subTest(change=change), patch.dict(self.release, change), self.assertRaises(SystemExit):
                ci.select_pr(self.pr)
        self.output.assert_not_called()

    def test_owner_approved_the_merged_head(self):
        self.reviews.append(self.approval)
        ci.merge()
        self.output.assert_called_once_with(run_id="42", attempt="2", head="reviewed")

    def test_missing_or_stale_approval_cannot_select_an_artifact(self):
        for reviews in ([], [dict(self.approval, commit_id="previous")],
                        [self.approval, dict(self.approval, state="DISMISSED")]):
            with self.subTest(reviews=reviews):
                self.reviews[:] = reviews
                with self.assertRaisesRegex(SystemExit, "Owner approval"):
                    ci.merge()
                self.output.assert_not_called()


class ReleasePublishTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.multiple(ci, PACKAGE=root / "artifact", CLIENT=root / "client"))
        self.enterContext(patch.dict(os.environ, RELEASE_HEAD="reviewed", CLOUDFLARE_API_TOKEN="fixture"))
        self.api = self.enterContext(patch.object(ci, "api", return_value={"sha": ci.SHA}))
        self.enterContext(patch.object(ci, "run", return_value="tree"))
        self.deploy = self.enterContext(patch.object(ci, "deploy"))
        site = ci.PACKAGE / "client"
        site.mkdir(parents=True)
        self.asset = site / "updates.json"
        self.asset.write_bytes(b'{"days":[]}')
        self.record = dict(head="reviewed", tree="tree", preview="https://preview.example",
                           sha256=ci.fingerprint(site))
        self.metadata = ci.PACKAGE / "release.json"
        self.metadata.write_text(json.dumps(self.record))

    def test_pr_verification_needs_no_deploy_secret_and_never_publishes(self):
        del os.environ["CLOUDFLARE_API_TOKEN"]
        ci.verify_artifact()
        self.deploy.assert_not_called()
        self.api.assert_not_called()
        self.assertTrue(self.asset.exists())

    def test_publishes_the_exact_tested_files(self):
        ci.publish()
        self.deploy.assert_called_once_with("production")
        self.api.assert_called_once_with("commits/main")
        self.assertEqual(ci.fingerprint(ci.CLIENT), self.record["sha256"])

    def blocked(self, reason):
        with self.assertRaisesRegex(SystemExit, reason):
            ci.publish()
        self.deploy.assert_not_called()
        self.assertFalse(ci.CLIENT.exists())

    def test_preview_and_commit_binding(self):
        for change, reason in [({"preview": None}, "never passed preview"),
                               ({"head": "older"}, "PR head changed"),
                               ({"tree": "different"}, "Merged files differ")]:
            with self.subTest(change=change):
                self.metadata.write_text(json.dumps(self.record | change))
                self.blocked(reason)

    def test_modified_asset(self):
        self.asset.write_bytes(b"changed")
        self.blocked("Downloaded site differs")

    def test_stale_main(self):
        self.api.return_value = {"sha": "later"}
        self.blocked("outdated main")

    def test_missing_secret(self):
        del os.environ["CLOUDFLARE_API_TOKEN"]
        self.blocked("Missing CLOUDFLARE_API_TOKEN")


if __name__ == "__main__":
    unittest.main()
