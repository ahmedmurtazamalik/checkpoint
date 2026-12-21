"""Check the release workflow against a temporary catalog, with no network access."""
import contextlib
import copy
from datetime import date, datetime, timedelta, timezone
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import release_catalog as release


TODAY = date(2026, 12, 16)
STAMP = "2026-12-15T19:30:00Z"  # Already December 16 in Karachi.
PROSE = ("You arrange tiles along a grid of river channels, rotating each piece to send "
         "water toward dry gardens. Pieces arrive in a fixed order. Each turn you must "
         "choose which garden to supply first, while keeping a channel open for the "
         "tiles that follow. A puzzle ends once all gardens have water.")


class Clock(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 15, 21, tzinfo=timezone.utc).astimezone(tz)


def steam(number=2, *, name=None, released="2026-12-14", status="ready", positive=190, negative=10):
    key, title = f"steam-{number}", name or f"Gardens {number}"
    source = f"https://store.steampowered.com/app/{number}/?l=english&cc=us"
    reviews = f"https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/?appid={number}"
    game = dict(id=key, steamId=number, name=title, year=int(released[:4]),
                description="Rotate river tiles to irrigate gardens.", tags=["Puzzle"],
                genres=["Strategy"], platforms=["Windows"], publisher="Test Studio",
                cover=f"https://example.com/{number}.jpg", positive=positive, negative=negative,
                reviewCount=positive + negative, rating=round(100*positive/(positive+negative), 1))
    return dict(id=key, name=title, game=game, sourceUrl=source, sources=[source, reviews],
                releaseDate=released, status=status, firstSeen=STAMP, lastChecked=STAMP,
                reason="verified-reviews" if status == "refresh" else "verified-release")


def console():
    source = "https://www.igdb.com/games/harbour"
    game = dict(id="igdb-89", steamId=None, name="Harbour", year=2026,
                platforms=["Nintendo Switch"], tags=["Puzzle"], genres=["Strategy"],
                url=source, description="Send cargo to its destination.", cover="https://example.com/89.jpg",
                externalIds={"igdb": 89, "igdbSlug": "harbour"}, rating=None, reviewCount=None)
    return dict(id=game["id"], name=game["name"], game=game, sourceUrl=source, sources=[source],
                status="held", firstSeen=STAMP, lastChecked=STAMP, releaseDate="2026-12-12",
                reason="console-review")


def summary(row):
    return dict(id=row["id"], name=row["name"], status="complete", authoredAt=STAMP,
                sources=[row["sourceUrl"]], discoveryDescription=PROSE,
                sourceDescriptionSha256=hashlib.sha256(row["game"]["description"].encode()).hexdigest())


def queue(*rows):
    return dict(version=1, entries={r["id"]: r for r in rows}, updatedAt=STAMP,
                lastRun={"status": "ok"}, cursors={})


class ReleaseCatalogTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        scripts = self.root / "scripts"
        self.data = self.root / "dist/data"
        self.state = self.root / ".cache/releases"
        self.ledger = scripts / "catalog-releases.json"
        self.prose = scripts / "discovery-descriptions"
        self.report = self.root / "dist/updates.json"
        self.catalog = self.data / "games.json.gz"
        self.meta = self.data / "catalog-meta.json"
        self.baseline = steam(1, positive=90)
        self.games = [dict(self.baseline["game"], popularity=1)]
        self.metadata = dict(count=1, steamPublisherCredits={}, multiplatform={})
        self.prose.mkdir(parents=True)
        for filename in ("append-release-summaries.mjs", "catalog-source.mjs", "discovery-descriptions.mjs"):
            shutil.copyfile(SCRIPTS / filename, scripts / filename)
        overrides = patch.multiple(release, ROOT=self.root, STATE=self.state, DATA=self.data,
                                   LEDGER=self.ledger, datetime=Clock)
        overrides.start()
        self.addCleanup(overrides.stop)
        release.write(self.catalog, gzip.compress(release.encode(self.games), mtime=0))
        release.write(self.meta, release.encode(self.metadata))
        release.write(self.prose / "0000.jsonl", release.encode(summary(self.baseline)))

    def run_action(self, action, data, *args):
        release.write(self.state / "queue.json", release.encode(data))
        with patch.object(sys, "argv", ["release_catalog.py", action, *args]), contextlib.redirect_stdout(io.StringIO()):
            release.main()

    def snapshot(self):
        return {file.relative_to(self.root): file.read_bytes()
                for directory in ("scripts", "dist") for file in (self.root / directory).rglob("*")
                if file.is_file()}

    def test_prepare_limits_new_and_waiting_games_without_touching_the_catalog(self):
        waiting = dict(steam(2, released="2026-11-25"), firstSeen="2026-11-26T12:00:00Z")
        latest = steam(7, released=str(TODAY))
        before = self.snapshot()
        self.run_action("prepare", queue(waiting, steam(3), latest, steam(5, status="pending")), "--limit", "2")
        rows = [json.loads(line) for line in (self.state / "input.jsonl").read_text().splitlines()]
        self.assertEqual([r["id"] for r in rows], ["steam-7", "steam-2"])
        self.assertEqual(rows[0]["sourceUrls"], [latest["sourceUrl"]])
        self.assertEqual(rows[0]["sourceDescriptionSha256"], summary(latest)["sourceDescriptionSha256"])
        self.assertIn(latest["game"]["description"], rows[0]["sourceText"])
        self.assertEqual(self.snapshot(), before)

    def test_catalog_push_prepares_from_saved_queue_without_discovery(self):
        # Deliberately omit discover-releases.py. A scan would fail this test.
        for name in ("daily-catalog.sh", "release_catalog.py", "weekly_handoff.py", "console_coverage.py"):
            shutil.copyfile(SCRIPTS / name, self.root / "scripts" / name)
        now = datetime.now(release.TZ)
        saved = queue(self.baseline, steam(2, released=str(now.date())))
        saved.update(updatedAt=now.isoformat(), cursors={"recent": {"page": 42}})
        saved["lastRun"]["errors"] = []
        release.write(self.state / "queue.json", release.encode(saved))
        sha = hashlib.sha256(gzip.decompress(self.catalog.read_bytes())).hexdigest()
        release.write(self.data / "similarity-embeddings.json", release.encode({"catalogSha256": sha}))
        env = dict(os.environ, GITHUB_RUN_ID="123", GITHUB_RUN_ATTEMPT="1",
                   GITHUB_STEP_SUMMARY=str(self.root / "summary"))
        subprocess.run(["bash", "scripts/daily-catalog.sh", "prepare"], cwd=self.root, env=env,
                       stdout=subprocess.PIPE, check=True)
        self.assertEqual(release.read(self.state / "queue.json"), saved)
        self.assertEqual(release.read(self.state / "input.jsonl")["id"], "steam-2")
        self.assertEqual(release.read(self.state / "batch-meta.json")["catalogSha256"], sha)
        report = release.read(self.state / "updates.json")
        self.assertEqual(report["catalogSha256"], sha)
        self.assertEqual([row["id"] for row in report["days"][0]["next"]], ["steam-2"])

    def test_nonpositive_limits_never_prepare_or_apply_a_batch(self):
        before = self.snapshot()
        for action in ("prepare", "apply"):
            for value in ("0", "-1"):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                    self.run_action(action, queue(steam()), "--limit", value)
                self.assertEqual(error.exception.code, 2)
        self.assertFalse((self.state / "input.jsonl").exists())
        self.assertFalse((self.state / "batch.json").exists())
        self.assertEqual(self.snapshot(), before)

    def test_steam_release_identity_sources_metadata_and_review_minimum(self):
        linked = dict(self.games[0], externalIds={"steam": [9], "igdb": 89})
        item = steam()
        self.assertEqual(release.candidates(queue(item), [linked], TODAY, {}), [item])
        invalid = [self.baseline, steam(9), steam(name="GARDENS-1"), steam(positive=39),
                   steam(released="2026-12-17"), steam(status="pending"), steam(status="held"),
                   dict(item, sourceUrl="https://store.steampowered.com/app/20/"),
                   dict(item, sourceUrl="https://user:password@store.steampowered.com/app/2/"),
                   dict(item, sourceUrl="http://store.steampowered.com/app/2/"),
                   dict(item, name="Different title")]
        for change in (dict(steamId=3), dict(year=2025), dict(id="steam-5"), dict(tags=[]),
                       dict(description=""), dict(platforms=[]), dict(reviewCount=100), dict(negative=-1)):
            invalid.append(dict(item, game=dict(item["game"], **change)))
        for row in invalid:
            with self.subTest(row=row):
                self.assertEqual(release.candidates(queue(row), [linked], TODAY, {}), [])
        duplicate = steam(3, name="Gardens: 2")
        self.assertEqual(len(release.candidates(queue(item, duplicate), self.games, TODAY, {})), 1)

    def test_quality_edition_and_weekly_caps(self):
        rows = [steam(2, positive=140, negative=60), steam(3, positive=139, negative=61),
                steam(4, positive=189), steam(5, name="Demo"), steam(6, name="Ice: Prologue"),
                steam(7, name="Gardens 1 Deluxe Edition")]
        self.assertEqual(release.candidates(queue(*rows), self.games, TODAY, {}), rows[:1])
        regular = [steam(i) for i in range(10, 40)]
        indie = [steam(i, positive=90, negative=10) for i in range(40, 50)]
        for row in indie:
            row["game"]["genres"] = ["Indie"]
        ready = release.candidates(queue(*regular, *indie), self.games, TODAY, {})
        chosen = release.weekly_rows(ready, self.games, TODAY, 80)
        self.assertEqual(len(chosen), 20)
        self.assertEqual(sum(bool(r.get("editorial")) for r in chosen), 5)
        self.assertEqual(len(release.weekly_rows(ready, [{"addedOn":str(TODAY)}]*19, TODAY, 20)), 1)
        self.assertEqual(release.weekly_rows(ready, [{"addedOn":str(TODAY)}]*20, TODAY, 20), [])

    def test_console_review_requires_the_exact_record_and_independent_evidence(self):
        item = console()
        proof = dict(sha256=hashlib.sha256(release.encode(item["game"])).hexdigest(),
                     evidence="https://publisher.example.com/harbour")
        approvals = {item["id"]: proof}
        self.assertEqual(release.candidates(queue(item), self.games, TODAY, {}), [])
        for wrong in (dict(proof, sha256="0"*64), dict(proof, evidence=item["sourceUrl"]),
                      dict(proof, evidence="http://example.com/insecure")):
            self.assertEqual(release.candidates(queue(item), self.games, TODAY, {item["id"]: wrong}), [])
        for change in (dict(url="https://www.igdb.com/games/wrong"),
                       dict(externalIds={"igdb": 90}), dict(externalIds={"igdb": 89, "steam": [3]})):
            # A valid digest alone cannot authorize an inconsistent identity or an existing Steam link.
            modified = dict(item["game"], **change)
            matched = dict(proof, sha256=hashlib.sha256(release.encode(modified)).hexdigest())
            self.assertEqual(release.candidates(queue(dict(item, game=modified)), self.games, TODAY,
                                                {item["id"]: matched}), [])
        self.assertEqual(release.candidates(queue(item), [dict(self.games[0], externalIds={"igdb":89})],
                                            TODAY, approvals), [])
        self.assertEqual(release.candidates(queue(dict(item, reason="identity-review")), self.games, TODAY, approvals), [])
        release.write(self.root / "scripts/release-approvals.json", release.encode(approvals))
        release.write(self.state / "summaries.jsonl", release.encode(summary(item)))
        self.run_action("apply", queue(item))
        self.assertEqual(release.read(self.ledger)["additions"][0]["independentReview"], proof)
        game = release.read(self.catalog)[-1]
        self.assertEqual(game["audience"]["confidence"], "low")
        self.assertEqual(game["popularity"], .5)
        self.assertIsNone(game["reviewCount"])
        self.assertEqual(release.read(self.meta)["multiplatform"]["addedNonSteamGames"], 1)

    def test_missing_stale_unattributed_or_incomplete_prose_stays_pending(self):
        item = steam()
        record = summary(item)
        before = self.snapshot()
        for change in (None, dict(status="needs-evidence"), dict(sourceDescriptionSha256="0"*64),
                       dict(name="Wrong name"), dict(sources=["https://example.com/other-game"])):
            with self.subTest(change=change):
                if change:
                    release.write(self.state / "summaries.jsonl", release.encode(dict(record, **change)))
                self.run_action("apply", queue(item))
                batch = release.read(self.state / "batch.json")
                self.assertEqual(batch["awaitingSummaries"], 1)
                self.assertEqual(batch["added"], [])
                self.assertEqual(self.snapshot(), before)

    def test_rejected_production_prose_leaves_published_files_and_ledger_intact(self):
        item = steam()
        before = self.snapshot()
        release.write(self.state / "summaries.jsonl",
                      release.encode(dict(summary(item), discoveryDescription="Too short.")))
        run = subprocess.run
        with patch.object(subprocess, "run", side_effect=lambda *a, **kw: run(*a, **kw, capture_output=True)):
            with self.assertRaises(subprocess.CalledProcessError) as error:
                self.run_action("apply", queue(item))
        self.assertIn(b"words", error.exception.stderr)
        self.assertFalse((self.state / "batch.json").exists())
        self.assertEqual(self.snapshot(), before)

    def test_approved_batch_replays_from_baseline_and_reruns_without_duplicates(self):
        item = steam()
        data = queue(item, steam(3))
        release.write(self.state / "summaries.jsonl", release.encode(summary(item)))
        self.run_action("apply", data)
        batch = release.read(self.state / "batch.json")
        self.assertEqual(batch["added"], [item["id"]])
        self.assertEqual(batch["awaitingSummaries"], 1)
        ledger = release.read(self.ledger)
        games = release.read(self.catalog)
        self.assertEqual(games[0], self.games[0])
        self.assertEqual(games[-1]["addedOn"], str(TODAY))
        self.assertEqual(games[-1]["releaseSource"], item["sourceUrl"])
        self.assertEqual(gzip.decompress(self.catalog.read_bytes()), (self.data / "games.json").read_bytes())
        self.assertEqual(release.read(self.prose / "coverage.json")["complete"], 2)
        self.assertEqual(json.loads((self.prose / "0001.jsonl").read_text())["id"], item["id"])
        rebuilt, meta = copy.deepcopy(self.games), copy.deepcopy(self.metadata)
        for _ in range(2):
            release.replay(rebuilt, meta, ledger)
            self.assertEqual(rebuilt, games)
            self.assertEqual(meta, release.read(self.meta))
        before = self.snapshot()
        self.run_action("apply", data)
        self.assertEqual(self.snapshot(), before)
        with self.assertRaisesRegex(ValueError, "Conflicting baseline"):
            release.replay([*self.games, item["game"]], meta, ledger)

    def test_verified_refresh_changes_only_ratings_and_rejects_stale_or_wrong_measurements(self):
        fresh = steam(1, status="refresh", positive=120, negative=30)
        before = self.snapshot()
        for row in (dict(fresh, sources=[]), dict(fresh, sources=["http://example.com/1"]),
                    dict(fresh, sourceUrl="https://store.steampowered.com/app/10/"),
                    dict(fresh, sourceUrl="https://example.com/app/1/"),
                    dict(fresh, game=dict(fresh["game"], name="A different edition")),
                    dict(fresh, game=dict(fresh["game"], steamId=42)),
                    dict(fresh, game=dict(fresh["game"], reviewCount=149))):
            self.run_action("apply", queue(row))
            self.assertEqual(self.snapshot(), before)
        self.run_action("apply", queue(fresh))
        updated = dict(self.games[0], positive=120, negative=30, reviewCount=150, rating=80.0)
        self.assertEqual(release.read(self.catalog), [updated])
        self.assertEqual(release.read(self.state / "batch.json")["refreshed"], 1)
        ledger = release.read(self.ledger)
        original = copy.deepcopy(self.games)
        release.replay(original, copy.deepcopy(self.metadata), ledger)
        self.assertEqual(original, [updated])
        before = self.snapshot()
        stale = dict(steam(1, status="refresh"), lastChecked="2026-12-14T23:00:00Z")
        for row in (stale, fresh):
            self.run_action("apply", queue(row))
            self.assertEqual(self.snapshot(), before)
        ledger["reviews"]["steam-1"]["name"] = "Another title"
        with self.assertRaisesRegex(ValueError, "Conflicting review"):
            release.replay(original, copy.deepcopy(self.metadata), ledger)

    def test_report_replaces_today_caps_history_and_does_not_expose_queue_data(self):
        history = [{"date": str(TODAY - timedelta(days=i)), "summary": "old"} for i in range(-1,35)]
        future = steam(8, status="upcoming", released="2026-12-20")
        sooner = steam(9, status="upcoming", released="2026-12-17")
        data = queue(steam(2), future, sooner, steam(10, status="pending"),
                     steam(4, status="upcoming", released="2026-12-12"),
                     dict(steam(6, status="pending"), sourceUrl="javascript:bad"), steam(12, status="held"))
        data["lastRun"]["status"] = "partial"
        games = [dict(self.games[0], addedOn=str(TODAY))]
        ready = release.candidates(data, games, TODAY, {})
        payload = release.report(data, games, ready, TODAY, {"days":history}, "fixture", limit=1)
        self.assertEqual([day["date"] for day in payload["days"]],
                         [str(TODAY - timedelta(days=i)) for i in range(30)])
        day = payload["days"][0]
        self.assertEqual(day["counts"], dict(next=1, added=1, upcoming=2, pending=1))
        self.assertEqual([item["id"] for item in day["upcoming"]], ["steam-9"])
        self.assertEqual(day["upcoming"][0]["cover"], sooner["game"]["cover"])
        self.assertEqual(day["added"][0]["id"], "steam-1")
        self.assertIn("Gardens 1", day["summary"])
        self.assertIn("could not be checked", day["summary"])
        for field in ("game", "sources", "lastChecked", "firstSeen", "description"):
            self.assertNotIn(field, day["next"][0])

    def test_report_uses_local_day_catalog_digest_and_preserves_last_good_data(self):
        self.run_action("report", queue(steam()))
        payload = release.read(self.report)
        self.assertEqual(payload["days"][0]["date"], str(TODAY))
        self.assertEqual(payload["catalogSha256"], hashlib.sha256(gzip.decompress(self.catalog.read_bytes())).hexdigest())
        before = self.snapshot()
        for change in (dict(version=2), dict(lastRun={"status":"failed"}), dict(lastRun={"status":"running"}),
                       dict(updatedAt="2026-12-13T11:00:00Z"), dict(updatedAt="2026-12-18T10:00:00Z")):
            for action in ("prepare", "apply", "report"):
                with self.subTest(change=change, action=action), self.assertRaises(ValueError):
                    self.run_action(action, dict(queue(steam(3)), **change))
                self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
