# Console and handheld expansion

The additive importer is `expand-console-catalog.py`. It never rewrites the
original Steam or Wikidata inputs. `console-expansion.json` contains accepted
additional records; ordinary catalog builds merge it after the existing sources.
Existing records are rejected from this input by source identifiers, and uncertain
title/edition collisions are withheld rather than merged by name.

The coverage audit in `console_coverage.py` accounts for every platform claim.
Its `reported-console-only` category requires concrete console or handheld
hardware, no reported computer/mobile/arcade release, and no unknown platform.
Distribution services and peripherals do not establish a release on their own.
The category describes supplied source claims, not a guarantee that a game's
release history is exhaustive. Some older records model PC editions separately.
The second curated batch gives priority to older Sega hardware and other thin
console/handheld families. Exact-identity holds exclude article records that
aggregate materially different hardware games, cancelled originals or ordinary
computer-game ports. A publisher's PC collection roster also holds constituent
titles when the collection ships the underlying games on Windows.

New additions also require an English Wikipedia article linked by its exact
Wikidata identity, an attributed narrative, external artwork, a platform infobox,
and a conservative check for ordinary PC/mobile ports in the article. Pending
records, conflicting platforms, insufficient narrative and uncertain identities
are excluded. Substantial remakes retain distinct source identities.

New display platforms use recognized hardware from the identity-checked article
infobox. Additional structured claims stay in provenance instead of automatically
adding hardware that may belong to a cancelled port or another version. An
auxiliary-only infobox requires an explicit compatible hardware claim. This
conservative policy can omit valid historical rereleases when sources are thin.
An explicitly cancelled PC plan can receive a reviewed exception tied to its exact
game ID, article URL, revision and full-text hash. The excluded scanner match and
cancellation evidence remain in provenance. Changed evidence or an additional
unresolved port claim fails closed and requires a new review.

Acquisition caches successful public responses under `.cache/console-expansion`.
Requests respect rate-limit responses and resume from saved pages. The candidate
mode is for research only; it must never be published:

```sh
python3 scripts/expand-console-catalog.py --acquire --candidates \
  --baseline .cache/console-expansion/baseline/games.json.gz \
  --output .cache/console-expansion/candidates.json
```

After article evidence is cached and reviewed, the default mode compiles accepted
records into `scripts/console-expansion.json`. A target bounds that accepted set;
it does not manufacture records to reach a quota:

```sh
python3 scripts/expand-console-catalog.py \
  --baseline .cache/console-expansion/baseline/games.json.gz --target 2000
python3 scripts/build_catalog.py
```

The optional parser in `description-requirements.txt` lets the preparer derive
article evidence from batched source revisions. Use `.venv/bin/python` with that
dependency installed for this path; plain Python retains the slower API fallback.
Raw revisions and source hashes stay in the ignored research cache.

Prepare descriptions only for new stable IDs using the preparer's `--ids-file`
selection and `--wikipedia-sections` evidence mode. Freeze the accepted original
description before authoring: discovery descriptions are bound to its exact
SHA-256 fingerprint. Existing authored records remain unchanged. The resumable
runner uses Standard mode and inherits the configured model and reasoning level;
see `DESCRIPTIONS.md` for authoring and full-coverage publication checks.

Wikidata structured claims are CC0. Wikipedia source prose separately retains
its article URL, revision, contributor attribution and CC BY-SA license; it must
not be labeled as Wikidata CC0. Artwork remains externally linked with its file
page and rights notice. No image bytes are bundled. Missing Steam reviews or
reception stay null. Encyclopedia coverage is a distinct audience proxy,
calibrated from existing overlap records without changing their source data.

Before publication, rebuild the overview, dynamic graph and production runtime,
run the test suite, then compare the release with the saved baseline:

```sh
python3 scripts/audit-console-expansion.py \
  --baseline .cache/console-expansion/baseline/games.json.gz \
  --description-baseline .cache/console-expansion/baseline/descriptions.jsonl.gz
```

This checks original catalog and authored-description preservation, added-record
evidence, source attribution and honest platform coverage. It complements factual
sampling and browser checks; it does not prove every historical platform claim or
that every external image URL remains available.
