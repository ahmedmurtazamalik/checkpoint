"""Durable data on one GitHub prerelease. Git stores only the feed and snapshot checksums."""
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED
from zoneinfo import ZoneInfo

TAG = "checkpoint-catalog"
BRANCH = "checkpoint-updates"
STATE = Path(".cache/releases")
POINTER = STATE / "catalog.json"
ASSET = re.compile(r"catalog-[1-9][0-9]*-[1-9][0-9]*\.zip")
FIXED = {
    "dist/data/" + name for name in ("catalog-meta.json", "games.json.gz", "layout.json",
        "dynamic-layout.json", "similarity-embeddings.bin", "similarity-embeddings.json")
} | {"scripts/catalog-releases.json", "scripts/discovery-descriptions/coverage.json",
     "dist/theme-assets/registered/manifest.json", "dist/updates.json"}
EXTRA = re.compile(r"dist/data/dynamic-layout-[0-9]+\.bin|scripts/discovery-descriptions/[0-9]+\.jsonl|"
                   r"dist/theme-assets/registered/[a-z0-9-]+\.webp")


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def files():
    return FIXED | {p.as_posix() for pattern in ("dist/data/dynamic-layout-*.bin",
        "scripts/discovery-descriptions/*.jsonl", "dist/theme-assets/registered/*.webp")
        for p in Path().glob(pattern) if EXTRA.fullmatch(p.as_posix())}


def pack(path):
    with ZipFile(path, "x", compression=ZIP_DEFLATED, compresslevel=5) as archive:
        for name in sorted(files()):
            if Path(name).is_symlink() or not Path(name).is_file():
                raise ValueError("Invalid snapshot input " + name)
            archive.write(name)
    return sha256(path.read_bytes()).hexdigest()


def unpack(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Catalog snapshot checksum mismatch")
    with ZipFile(path) as archive:
        names = set(archive.namelist())
        if (len(names) != len(archive.infolist()) or not FIXED <= names
                or any(not EXTRA.fullmatch(n) for n in names - FIXED)
                or sum(i.file_size for i in archive.infolist()) > 512 * 1024**2
                or any(Path(n).resolve() != Path.cwd() / n for n in names)):
            raise ValueError("Invalid catalog snapshot contents")
        # Only allowlisted data files are materialized. Never extract code or links.
        for name in names:
            Path(name).parent.mkdir(exist_ok=True, parents=True)
            Path(name).write_bytes(archive.read(name))
        for name in files() - names:
            Path(name).unlink()


def download(entry, directory):
    name = entry["asset"]
    if not ASSET.fullmatch(name):
        raise ValueError("Invalid snapshot name")
    command("gh", "release", "download", TAG, "--pattern", name, "--dir", str(directory))
    path = Path(directory) / name
    if sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
        raise ValueError("Downloaded snapshot checksum mismatch")
    return path


def restore():
    STATE.mkdir(parents=True, exist_ok=True)
    command("git", "fetch", "--no-tags", "--depth", "1", "origin", "refs/heads/" + BRANCH)
    parent = command("git", "rev-parse", "FETCH_HEAD")
    (STATE / "parent").write_text(parent + "\n")
    raw = (command("git", "show", parent + ":catalog.json")
           if command("git", "ls-tree", "--name-only", parent, "--", "catalog.json") else "[]")
    entries = json.loads(raw)
    if not isinstance(entries, list):
        raise ValueError("Invalid catalog pointer")
    if not entries:
        # Before the first automated publication only, use the frozen Git baseline.
        baseline = json.loads(Path("dist/data/similarity-embeddings.json").read_text())
        feed = json.loads(command("git", "show", parent + ":updates.json"))
        if feed["catalogSha256"] != baseline["catalogSha256"]:
            raise ValueError("Missing catalog pointer. Restore it before building.")
    else:
        with tempfile.TemporaryDirectory() as folder:
            unpack(download(entries[0], folder), entries[0]["sha256"])
    POINTER.write_text(raw + "\n")


def retain(entries):
    # Current release, two rollback points and one backup per quarter for a year.
    keep, quarters = [], set()
    for entry in entries:
        if len(keep) < 3 or (len(quarters) < 4 and entry["quarter"] not in quarters):
            keep.append(entry)
            quarters.add(entry["quarter"])
    return keep


def save():
    previous = json.loads(POINTER.read_text())
    name = f"catalog-{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}.zip"
    if not ASSET.fullmatch(name):
        raise ValueError("Invalid workflow identity")
    path = STATE / name
    now = datetime.now(ZoneInfo("Asia/Karachi"))
    entry = dict(asset=name, sha256=pack(path), commit=os.environ["GITHUB_SHA"],
                 quarter=f"{now.year}-Q{1+(now.month-1)//3}", date=str(now.date()))
    if not previous and not command("gh", "release", "list", "--limit", "100", "--json", "tagName",
                                    "--jq", '.[] | select(.tagName=="checkpoint-catalog") | .tagName'):
        command("gh", "release", "create", TAG, "--target", entry["commit"], "--prerelease",
                "--latest=false", "--title", "Checkpoint catalog snapshots",
                "--notes", "Generated data for Checkpoint. The checkpoint-updates branch pins the current checksum.")
    command("gh", "release", "upload", TAG, str(path))
    with tempfile.TemporaryDirectory() as folder:
        download(entry, folder)
    keep = retain([entry, *previous])
    POINTER.write_text(json.dumps(keep, indent=2) + "\n")
    (STATE / "expired.json").write_text(json.dumps([e["asset"] for e in previous if e not in keep]))


def prune():
    for name in json.loads((STATE / "expired.json").read_text()):
        if ASSET.fullmatch(name):
            subprocess.run(["gh", "release", "delete-asset", TAG, name, "--yes"], check=False)


if __name__ == "__main__":
    restore()
