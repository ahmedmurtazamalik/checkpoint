# Console and handheld expansion

The additive importer is `expand-console-catalog.py`. It never rewrites the
original Steam or Wikidata inputs. `console-expansion.json` contains accepted
historical additions. `console-expansion-3.json` is the separately frozen third
cohort; ordinary catalog builds merge both after the existing sources.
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

This is the historical frozen-source expansion audit. Subsequent maintained
gameplay/platform updates retain those source arrays in per-game enrichment
provenance and use `audit-metadata-enrichment.py` against the catalog immediately
before the update. See `CATALOG.md` for the maintained-metadata workflow; changed
release evidence can legitimately change the current console-only count.

## Complete-metadata cohort

The November 20 cohort added 2,428 fully authored games. The subsequent legacy
metadata review completed 274 existing profiles, raising the ready count from
4,726 to 5,000. Later evidence review completed SpongeBob SquigglePants and Cyber
Citizen Shockman Zero. Further source review raised the complete metadata count
to 5,249 of the 5,257 source-reported console-only records. The other eight
reviews are marked complete with the available evidence in
`metadata-review-backlog.json`.
These counts follow the PC-collection and original-core reviews; uncertain
records are not used to fill a round-number target.

This existing-record pass reaches the milestone of at least 5,000 metadata-ready
records without adding or truncating games. The earlier 2,428-record cohort
remains unchanged. The full independent evidence and preservation audit passed
with zero errors. Accepted sidecars feed the catalog/runtime build; deployment
is a separate operation.

The current milestone uses `consoleCoverage.metadataReadyConsoleCount`, rather
than counting a console-only platform array as complete metadata. Each accepted
record has a compact `metadataQuality` reference bound to its unchanged source
description SHA-256. Full identity, objective, mechanics, explicit modes,
developer, publisher, genre and franchise evidence is retained in
`console-metadata-quality.json.gz`. Franchise may explicitly be unestablished;
review counts and ratings remain null without measured reviews. Legacy records
with unresolved evidence remain in the catalog and outside the metadata-ready
count. The review queue records which of those records are complete with
accepted gaps.

The importer now requires one-product article scope, recognized positive
hardware and an elapsed release date for each displayed platform. An absent
Wikidata platform claim does not establish hardware. Negative compatibility
footnotes, cancelled plans and other editions cannot establish a release.
Enhanced-hardware releases retain distinct Nintendo DSi and New Nintendo 3DS
labels; their availability does not imply an original DS or 3DS release.
The original two batches are protected from accidental importer overwrite.

Exclusivity follows the playable core game: an officially released PC original,
collection or remaster excludes it from the console-only milestone. A separate
remaster ID must not hide that release. `consoleExclusivityReview` records the
related product and primary evidence while retaining the original edition's
hardware. Cutscene compilations, cloud streaming and unofficial emulation do not
count as native releases. Substantially different remakes retain distinct
identities. These are researched source claims, not an exhaustive proof that no
historical release has been missed.

`console_metadata_quality.py` extracts only the selected product's introduction,
gameplay and infobox. Nested DLC, remake, remaster and expanded-edition sections
cannot establish base-game mechanics. Release-history paragraphs and prior
primary release reviews are metadata-only sources. Deterministic extraction
prepares the research queue; `review-console-gameplay.py` stages a structured
source-grounded review for every completed profile. Automatic extraction alone
cannot satisfy the final completion gate. Every accepted excerpt must match its cited frozen
passage, raw article revision and eligible section. A model cannot clear
identity, developer/publisher, platform or mode holds by approving a record.
The CLI inherits the configured model/reasoning and explicitly requests Standard
tier, with browsing, internal delegation and app tools disabled.

Missing gameplay evidence can be supplemented with exact-product publisher
pages, original manuals and contemporary first-hand reviews.
`console-supplemental-sources.json` records separately approved source identities,
hardware scope, editorial boundaries and artifact/text fingerprints. Acquisition
proposals and automated source-identity reviews cannot approve their own gameplay
facts. A second source-only review must cite the approved passages; independent
validation replays their identity and scope. These are automated research checks,
not human verification. Raw HTML, PDFs and explicitly identified public web
retrieval receipts remain in the ignored research cache. Accepted excerpts and
their provenance remain in the versioned quality sidecar.

Scanned original manuals use a separate reproducible OCR path. The original
PDF, fixed rendering/OCR options, tool and language-data versions, physical
page numbers, rendered image hashes and literal page-text hashes are retained.
Each selected page requires visual inspection against the original render;
title, native hardware, objective and mechanics must all be supported. A lost
cover title is not repaired or inferred from a filename. Only inspected,
hash-bound pages enter an approved source, and a fresh source-only gameplay
review is still required.

Release facts, company-credit specifications and plot-only passages retain
separate evidence roles. They cannot establish gameplay mechanics. Exact
platform-specific reviews cannot silently establish a different adaptation's
features. Unresolved playable-core relationships are explicitly held in
`console-eligibility-research-holds.json` and excluded from the ready milestone.

An original-product scope review can separate a genuinely different adaptation
only with positive, hardware-specific incompatible core gameplay evidence.
Different developers, controllers, graphics, story or extra content alone do
not establish a separate game. Exact selected Wikipedia revisions and, when
needed, complete archived counterpart reviews are supplied to a proposal review
and a separate skeptical source-only review. Both receipts bind their complete
inputs, prompts, commands, outputs and event histories; independent replay
checks the raw sources and exact excerpts again. Every earlier hardware/company
claim remains accounted for, and mixed genre terms require an explicit complete
partition. A faithful release keeps the original playable core. These scope
proofs are metadata only: counterpart prose cannot author original-game tags.
Accepted scope changes require a fresh gameplay review of eligible original
passages before they can count as complete.

`maintain-console-metadata.py` assembles existing-record corrections into
`console-metadata-reviews.json`. Each field has an expected original value,
unchanged source-description hash and public field-specific evidence. Changes
are atomic, reject stale inputs and preserve original prose, IDs, measured
reviews and audience data. Unsupported taxonomy side effects are removed from
display tags; only explicit mechanics/modes and supported broad genre parents
remain. Original values and evidence stay in the review history.
An explicit platform-fighter classification retains its specific label and
Platformer/Fighting taxonomy parents, all bound to the same visible genre or
own-title assertion. These core facts precede secondary customization features;
comparisons, optional modes and edition-qualified assertions cannot establish them.
After generated corrections are merged, deterministic hardware-scope and
company-credit proofs are rebound to the final published ledger. This step
rejects any changed source fact or scope and preserves the original gameplay
review inputs and generation history.

Publication composes all 2,834 legacy quality entries, including held records,
with the exact unchanged 2,428-entry cohort quality sidecar. It retains all
5,262 quality identities. Vixen 357 remains in that history and in the catalog,
but its [released Windows version](https://store.steampowered.com/app/4365560/)
excludes it from the 5,261-record console-only classification. The guarded legacy
review ledger is applied to the frozen pre-expansion catalog, then combined
with the unchanged cohort. The full independent audit checks every ready
console record, all stable IDs, original source prose, measured reviews,
audience values, cohort catalog/quality/authored records and allowed authored
corrections. Target attainment and evidence validity are separate results;
stale audit inputs or code require another replay before publication. The
accepted expansion file is never regenerated with a smaller target to complete
this existing-record review.

`finalize-console-expansion.py` freezes additions only when the gameplay source
review and exact-name, source-hash-bound authored summaries are complete. The
existing-record maintainer and independent audit enforce the same gameplay
review requirement. An incomplete target writes
no reviewed source; an explicitly requested partial preflight is marked
`reviewed:false`. `console-description-corrections.json` permits only deliberate,
hash-guarded authored identity or hardware-scope corrections; other published prose is preserved.

First audit a frozen composition of the staging review ledger, legacy quality
rows and unchanged cohort. Only a zero-error audit of the exact current inputs
and code can clear the publication gate. After installing the accepted sidecars
and rebuilding the source catalog, run the production preservation and evidence
audit against that rebuilt export:

```sh
PATH="$PWD/.venv/bin:$PATH" npm run audit:consoles
```

Then rebuild the genuine overview/dynamic layouts and production runtime, check
full description coverage, run `npm test` and `npm run check`, and inspect the
new games in the browser. Research caches remain ignored; versioned accepted
source files and review sidecars contain the evidence needed for maintenance.
