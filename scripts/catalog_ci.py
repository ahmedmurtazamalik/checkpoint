"""Select, verify and deploy Checkpoint builds from GitHub Actions."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPO = os.environ["GITHUB_REPOSITORY"]
SHA = os.environ["GITHUB_SHA"]
PACKAGE = Path(".cache/catalog-artifact")
CLIENT = Path("dist/client")
WRANGLER = ["npx", "--yes", "wrangler@4.173.1"]
BRANCH = re.compile(r"catalog/release-([1-9][0-9]*)-([1-9][0-9]*)")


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


def verify_run(run_id, attempt, workflow, events, *, wait=False):
    require(all(re.fullmatch("[1-9][0-9]*", n) for n in (run_id, attempt)), "Invalid run ID or attempt")
    # The release workflow opens its PR just before the job finishes.
    for retry in range(13):
        data = api(f"actions/runs/{run_id}/attempts/{attempt}")
        if not wait or data.get("status") != "in_progress" or retry == 12:
            break
        time.sleep(5)
    require(data["head_repository"]["full_name"] == REPO and data["head_branch"] == "main"
            and data["path"].split("@")[0] == f".github/workflows/{workflow}.yml"
            and data["event"] in events and data["conclusion"] == "success"
            and str(data["run_attempt"]) == attempt, "Untrusted or unsuccessful workflow attempt")
    return data


def discovery():
    source = verify_run(os.environ["DISCOVERY_ID"], os.environ["DISCOVERY_ATTEMPT"],
                        "catalog-daily", {"schedule", "workflow_dispatch", "push"})
    require(source["head_sha"] == SHA == api("commits/main")["sha"], "Refresh discovery on the latest main commit")
    # A compare link waiting for manual PR creation also reserves the preview.
    for ref in api("git/matching-refs/heads/catalog/release-"):
        branch = ref["ref"].removeprefix("refs/heads/")
        if not BRANCH.fullmatch(branch):
            continue
        pulls = api(f"pulls?state=all&base=main&head={REPO.split('/')[0]}:{branch}&per_page=1")
        if not pulls or pulls[0]["state"] == "open":
            print(f"::notice::Resolve {branch} before preparing another release.")
            return
    output(ready="true")


def select_pr(pr):
    source = BRANCH.fullmatch(pr["head"]["ref"])
    if not source or pr["head"]["repo"]["full_name"] != REPO:
        return  # Ordinary PRs always build and test.
    run_id, attempt = source.groups()
    release = verify_run(run_id, attempt, "catalog-release", {"workflow_dispatch"}, wait=True)
    require(pr["base"]["ref"] == "main" and release["head_sha"] == pr["base"]["sha"],
            "The release was built against a different base. Prepare a new preview.")
    output(run_id=run_id, attempt=attempt, head=pr["head"]["sha"])


def select():
    if os.environ.get("GITHUB_EVENT_NAME") == "pull_request":
        select_pr(json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())["pull_request"])
        return
    # Use the whole push instead of the tip commit or GitHub's limited path
    # filters. A changed ledger must never fall back to a regular site build.
    before = os.environ["BEFORE"]
    require(re.fullmatch(r"[0-9a-f]{40}", before), "Invalid push base")
    ledger = "scripts/catalog-releases.json"
    changed = (run("git", "ls-files", "--", ledger) if before == "0" * 40 else
               run("git", "diff", "--name-only", before, SHA, "--", ledger))
    if changed:
        merge()


def merge():
    for match in api(f"commits/{SHA}/pulls"):
        source = BRANCH.fullmatch(match["head"]["ref"])
        if not source or match["merge_commit_sha"] != SHA:
            continue
        pr = api(f"pulls/{match['number']}")
        require(pr["merged"] and pr["merge_commit_sha"] == SHA and pr["base"]["ref"] == "main"
                and pr["head"]["repo"]["full_name"] == REPO, "Not a merged same-repository release")
        head = pr["head"]["sha"]
        owner = REPO.split("/")[0]
        if pr["merged_by"]["login"] != owner:
            reviews = api(f"pulls/{pr['number']}/reviews?per_page=100")
            votes = [r["state"] for r in reviews if r["user"]["login"] == owner and r["commit_id"] == head
                     and r["state"] in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}]
            require(votes and votes[-1] == "APPROVED", "Owner approval missing from the release commit")
        run_id, attempt = source.groups()
        verify_run(run_id, attempt, "catalog-release", {"workflow_dispatch"})
        output(run_id=run_id, attempt=attempt, head=head)
        return
    raise SystemExit("Catalog ledger changed without a matching merged release PR")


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


def preview():
    tree = run("git", "rev-parse", "HEAD^{tree}")
    head = run("git", "rev-parse", "HEAD")
    if os.environ.get("CLOUDFLARE_API_TOKEN"):
        url = deploy("preview")
        output(url=url)
    else:
        print("::warning::Missing CLOUDFLARE_API_TOKEN. Preview skipped and production disabled for this batch.")
        url = None
    PACKAGE.mkdir(parents=True)
    shutil.move(CLIENT, PACKAGE / "client")
    (PACKAGE / "release.json").write_text(json.dumps({
        "tree": tree, "head": head, "preview": url, "sha256": fingerprint(PACKAGE / "client"),
    }) + "\n")


def verify_artifact():
    record = json.loads((PACKAGE / "release.json").read_text())
    require(record["preview"], "This build never passed preview verification")
    require(record["head"] == os.environ["RELEASE_HEAD"], "The reviewed PR head changed after preview")
    require(record["tree"] == run("git", "rev-parse", "HEAD^{tree}"), "Merged files differ from preview. Rebuild first.")
    require(record["sha256"] == fingerprint(PACKAGE / "client"), "Downloaded site differs from the tested files")


def publish():
    verify_artifact()
    require_current_main()
    require(os.environ.get("CLOUDFLARE_API_TOKEN"), "Missing CLOUDFLARE_API_TOKEN")
    require(not CLIENT.exists(), "Expected a clean checkout")
    shutil.move(PACKAGE / "client", CLIENT)
    deploy("production")


if __name__ == "__main__":
    {"discovery": discovery, "select": select, "preview": preview, "verify": verify_artifact,
     "publish": publish, "site": site}[sys.argv[1]]()
