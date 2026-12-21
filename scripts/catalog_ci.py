"""Select, verify and deploy Checkpoint builds from GitHub Actions."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import catalog_snapshot as snapshot

REPO = os.environ["GITHUB_REPOSITORY"]
SHA = os.environ["GITHUB_SHA"]
CLIENT = Path("dist/client")
WRANGLER = ["npx", "--yes", "wrangler@4.173.1"]


def require(condition, reason):
    if not condition:
        raise SystemExit(reason)


def output(**fields):
    with open(os.environ["GITHUB_OUTPUT"], "a") as target:
        for key, value in fields.items():
            print(f"{key}={value}", file=target)


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def api(path):
    return json.loads(run("gh", "api", f"repos/{REPO}/{path}"))


def discovery():
    run_id, attempt = os.environ["DISCOVERY_ID"], os.environ["DISCOVERY_ATTEMPT"]
    require(all(re.fullmatch("[1-9][0-9]*", n) for n in (run_id, attempt)), "Invalid run ID or attempt")
    data = api(f"actions/runs/{run_id}/attempts/{attempt}")
    require(data["head_repository"]["full_name"] == REPO and data["head_branch"] == "main"
            and data["path"].split("@")[0] == ".github/workflows/catalog-daily.yml"
            and data["event"] in {"schedule", "workflow_dispatch"} and data["conclusion"] == "success"
            and str(data["run_attempt"]) == attempt and data["head_sha"] == SHA,
            "Refresh discovery on the latest main commit")
    require_current_main()
    snapshot.restore()
    parent = (snapshot.STATE / "parent").read_text().strip()
    pointer = json.loads(run("git", "show", parent + ":discovery.json"))
    require((pointer["run_id"], pointer["attempt"]) == (run_id, attempt), "Discovery superseded")


def scope(files):
    checks = set()
    for name in files:
        if snapshot.EXTRA.fullmatch(name) or name in snapshot.FIXED:
            raise SystemExit("Catalog data is managed by the weekly publisher")
        if (name.startswith((".github/", "docs/", "tests/")) or name.endswith(".md")
                or name in {"scripts/catalog_ci.py", "scripts/catalog_snapshot.py", "scripts/weekly_handoff.py",
                            "scripts/release_catalog.py", "scripts/discover-releases.py", "scripts/daily-catalog.sh",
                            "scripts/rebuild-release.sh", "scripts/check-catalog.mjs", "scripts/site-checks.sh",
                            "scripts/release-approvals.json"}):
            continue
        if name.startswith(("dist/theme-assets/", "dist/fonts/")) or name.endswith((".css", ".ico", ".svg")):
            checks.add("style")
        elif name.startswith(("dist/map-", "dist/layout-", "dist/globe-", "dist/gpu-", "dist/dynamic-layout",
                              "dist/spatial-", "dist/atlas-", "dist/theme-", "dist/point-")):
            checks.add("map")
        elif name.startswith(("dist/similarity", "dist/recommendation", "dist/ranking-", "dist/gameplay-")):
            checks.add("ranking")
        elif name in ("dist/search-aliases.js", "dist/catalog-client.js", "dist/catalog-worker.js"):
            checks.add("search")
        elif name in ("dist/index.html", "dist/app.js", "dist/updates.js", "dist/walkthrough.js"):
            checks.add("app")
        else:
            checks.add("full")
    if "map" in checks:
        checks.difference_update({"style", "app"})
    if "app" in checks:
        checks.discard("style")
    return "full" if "full" in checks else " ".join(sorted(checks))


def select():
    event = os.environ["GITHUB_EVENT_NAME"]
    if event in ("workflow_dispatch", "schedule"):
        output(checks="full" if event == "schedule" else "app")
        return
    before = os.environ["BEFORE"]
    require(re.fullmatch(r"[0-9a-f]{40}", before) and before != "0" * 40, "Invalid push base")
    files = run("git", "diff", "--no-renames", "--name-only", "-z", before, SHA).split("\0")
    output(checks=scope(filter(None, files)))


def fingerprint(directory):
    digest = sha256()
    for item in sorted(directory.rglob("*")):
        require(not item.is_symlink(), "Unexpected symlink in site files")
        if item.is_file():
            digest.update(item.relative_to(directory).as_posix().encode() + b"\0")
            digest.update(sha256(item.read_bytes()).digest())
    return digest.hexdigest()


def deploy(target):
    config = f"wrangler.{target}.json"
    revision = run("git", "rev-parse", "HEAD")
    # Frontend-only changes can leave both the catalog manifest and feed unchanged.
    # Stamp once in preview so the identical file travels to production.
    if target == "preview":
        marker = {"revision": revision, "sha256": fingerprint(CLIENT)}
        (CLIENT / "deployment.json").write_text(json.dumps(marker) + "\n")
    files = ["deployment.json", "runtime-manifest.json", "updates.json"]
    expected_files = {name: (CLIENT / name).read_bytes() for name in files}
    log = run(*WRANGLER, "deploy", "--config", config, "--message", f"Checkpoint release {revision}")
    print(log)
    if target == "preview":
        match = re.search(r"https://checkpoint-preview\.[a-z0-9-]+\.workers\.dev\b", log)
        require(match, "No preview URL found in Wrangler output")
        origin = match[0]
    else:
        origin = "https://findmynextgame.app"
        print(run(*WRANGLER, "deployments", "list", "--config", config))
    verify_files(origin, revision, expected_files)
    return origin


def verify_files(origin, revision, expected_files):
    # The default Python-urllib client receives HTTP 403 on the preview Worker.
    # Identify the actual caller and send no deployment credentials to the site.
    headers = {"User-Agent": f"Checkpoint-Deploy/1.0 (+https://github.com/{REPO})", "Accept": "application/json"}
    for name, expected in expected_files.items():
        request = Request(f"{origin}/{name}?release={revision}", headers=headers)
        for attempt in range(8):
            try:
                with urlopen(request, timeout=15) as response:
                    actual = response.read()
                    if actual == expected:
                        break
                    reason = f"expected {sha256(expected).hexdigest()}, received {sha256(actual).hexdigest()}"
            except HTTPError as error:
                reason = f"HTTP {error.code}"
            except (URLError, TimeoutError) as error:
                reason = str(error)
            if attempt < 7:
                time.sleep(4)
        else:
            raise SystemExit(f"Could not verify {origin}/{name}: {reason}")


def require_current_main():
    require(api("commits/main")["sha"] == SHA, "Refusing to deploy an outdated main commit")


def site():
    """Publish the tested artifact from this push, with no rebuild between Workers."""
    require(os.environ.get("CLOUDFLARE_API_TOKEN"), "Missing CLOUDFLARE_API_TOKEN")
    require((CLIENT / "index.html").is_file(), "Missing tested site artifact")
    require_current_main()
    deploy("preview")
    require_current_main()
    deploy("production")


def publish():
    """Only a verified preview can become the durable catalog and production site."""
    require_current_main()
    require(os.environ.get("CLOUDFLARE_API_TOKEN"), "Missing CLOUDFLARE_API_TOKEN")
    preview = deploy("preview")
    require(preview, "Preview verification failed")
    tested = fingerprint(CLIENT)
    snapshot.save()
    require_current_main()
    require(fingerprint(CLIENT) == tested, "The preview changed before publication")
    # Pin first so even an interrupted deploy can be retried with the site workflow.
    (snapshot.STATE / "updates.json").write_bytes((CLIENT / "updates.json").read_bytes())
    subprocess.run(["bash", "scripts/daily-catalog.sh", "publish"], check=True)
    require_current_main()
    deploy("production")
    snapshot.prune()


if __name__ == "__main__":
    {"discovery": discovery, "select": select, "publish": publish, "site": site}[sys.argv[1]]()
