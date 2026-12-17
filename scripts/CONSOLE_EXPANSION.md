# Console and handheld expansion

A game can have a well documented console release and still be missing a
developer credit or a reliable account of its mechanics. Checkpoint keeps
the game on the map while those questions are open.

Use this guide to [check whether a release qualifies](#which-releases-count),
[research a candidate](#research-a-candidate), [correct an existing record](#correct-an-existing-record)
or [audit a release](#audit-a-release). For ordinary new Steam releases,
follow the [weekly handoff](../docs/CATALOG_UPDATES.md#weekly-handoff).

## Which releases count?

[The coverage report](../dist/data/catalog-meta.json) tracks two numbers
under `consoleCoverage`. The counts below describe the original catalog
before weekly additions.

| Count | What the evidence supports |
| --- | --- |
| `reportedConsoleOnlyCount` · **5,257** | A specific console or handheld release. No known computer, mobile or arcade release and no unresolved platform. |
| `metadataReadyConsoleCount` · **5,249** | The game also has the product, release, credit and gameplay evidence required by the [metadata review](#complete-metadata-cohort). |

The remaining eight profiles have [documented gaps](CATALOG.md#profile-review-status).
A completed review can leave a fact unknown. These figures describe what
the available sources establish. Later evidence can change either count.

### Check the playable game across editions

Suppose an old console game appears in an official PC collection. If the
collection lets you play the original game, that release takes the game
out of the console-only count. The same applies to a faithful remaster
with its own ID. `consoleExclusivityReview` records the related product and
evidence while preserving the hardware for the original edition.
[See *Vixen 357* in the catalog](CATALOG.md#inspect-a-game) for an example
of a Windows release that changed the count.

Cutscene collections, cloud streaming and unofficial emulation do not count
as native releases. Substantially different remakes can keep separate IDs.
When the relationship is unclear, record it in
`console-eligibility-research-holds.json` and leave it out of the ready count.

### Check each platform

- Find positive evidence of an actual release date for the selected game
  on each displayed platform. An absent Wikidata claim, compatibility
  footnote, cancelled plan or release of another edition cannot establish one.
- Use recognized hardware in the matching article’s infobox. Keep other
  structured claims with the evidence for later review. A service or
  peripheral alone needs a separate, explicit hardware claim.
- Keep Nintendo DSi and New Nintendo 3DS labels distinct from DS and 3DS.
  Availability on newer hardware alone says nothing about the original
  machine. Some historical rereleases may remain missing when evidence is thin.
- If a scanner finds a cancelled PC release, an exception needs the exact
  game ID, article URL, revision, full-text hash, matched passage and
  cancellation evidence. Changed text or another possible port requires a
  fresh review.

[The classifier](console_coverage.py) accounts for the platform claims.
[The importer](expand-console-catalog.py) checks candidate releases. It
preserves the original Steam and Wikidata files and rejects known IDs.
Ambiguous title or edition matches stay out of the import.

## Research a candidate

You only need the research tools for new evidence. The regular build reads
the reviewed [first two batches](console-expansion.json) and
[third batch](console-expansion-3.json) after the existing sources. These
files are frozen. Keep experiments in `.cache/`.

### 1. Collect the evidence

Look for a single-product English Wikipedia article linked to the exact
Wikidata entity, a substantial account of the game, an attributed image
and a platform infobox. Check the article for PC and mobile ports.
Flag articles that combine different games, describe cancelled originals
or conflict with the platform records. The second historical batch focused
on older Sega hardware and other systems with limited coverage.

Run from the repository root. For new research you can compare candidates
with the current compressed catalog. To reproduce an older run, substitute
its saved pre-expansion baseline.

```sh
python3 scripts/expand-console-catalog.py --acquire --candidates \
  --baseline dist/data/games.json.gz \
  --output .cache/console-expansion/candidates.json
```

The importer caches successful public responses in `.cache/console-expansion/`,
respects rate limits and resumes from saved pages. The candidate file is
for research only.

### 2. Review the candidate list

Once the articles are cached, you can inspect a smaller selection. Specify a
scratch output path because the importer protects the original published
file. `--target 2000` limits the result to at most 2,000 eligible games.

```sh
python3 scripts/expand-console-catalog.py --candidates --complete-metadata \
  --baseline dist/data/games.json.gz --target 2000 \
  --output .cache/console-expansion/selection.json
```

Compare each candidate with existing releases and review the supporting
passages. Check [gameplay evidence](#review-gameplay-evidence) and resolve
any edition or hardware questions before accepting a game.

### 3. Prepare the summaries

Once the new games are in a staged catalog, freeze their original descriptions.
The summary for each game uses the exact SHA-256 fingerprint of that text.
In `prepare-description-corpus.py`, use `--catalog PATH` for the staged file,
`--ids-file PATH` for the new stable IDs and `--wikipedia-sections` to include
gameplay and story evidence. Keep the existing summaries unchanged.

With `--wikipedia-from-revisions`, the optional parser in
[the description requirements](description-requirements.txt) can read batched
source revisions. Use `.venv/bin/python` with those packages installed. Without
the parser the preparer falls back to the slower API route. Raw revisions
and hashes stay in the ignored research cache. The
[description guide](DESCRIPTIONS.md#authoring-and-resume) covers the runner,
its Standard speed setting, model and reasoning configuration, and full
coverage checks.

**Keep the sources distinct.** Wikidata structured claims use CC0. Wikipedia
text retains the article URL, revision, attribution and CC BY-SA license.
Artwork stays linked with its file page and rights notice. The site bundles
no external image bytes from this import. Missing review counts and ratings
remain `null`. The [audience estimate](CATALOG.md#audience-and-reception-fields)
uses overlap with existing games to interpret encyclopedia coverage.

## Complete-metadata cohort

A cohort is a group of games reviewed and added together. The November 20
cohort contributed 2,428 games with summaries. A follow-up review completed
274 older profiles, raising the count with full metadata from 4,726 to 5,000.
Further reviews, including *SpongeBob SquigglePants* and *Cyber Citizen
Shockman Zero*, brought the count to 5,249.

On each ready game, `metadataQuality` points to a record tied to the original
description’s SHA-256 hash. [The evidence file](console-metadata-quality.json.gz)
keeps the full identity, objective, mechanics, modes, developer, publisher,
genre and franchise findings. It can explicitly record an unestablished
franchise.

### Review gameplay evidence

1. [The extractor](console_metadata_quality.py) selects the game’s own
   introduction, gameplay section and infobox. Nested sections on DLC,
   remakes, remasters and expanded editions cannot establish mechanics for
   the base game. Company credits, plot and release history have their own
   roles and cannot establish how a player interacts with the game.
2. [The gameplay reviewer](review-console-gameplay.py) checks the prepared
   passages for every completed profile. Each excerpt must match the
   archived article revision and an eligible section. Automatic extraction
   alone cannot complete a profile.
3. Check the remaining questions about identity, developer, publisher,
   hardware and modes separately. A model response cannot clear these
   holds. The reviewer inherits the configured model and reasoning level,
   requests Standard speed and disables browsing, delegation and app tools.

### When the article is too thin

Look for a publisher page, original manual or contemporary first-hand
review covering that exact product and platform.
`console-supplemental-sources.json` records the source identity, hardware
scope, permitted use and fingerprints of both file and text.

First confirm the source belongs to the right game. A separate gameplay
review then cites approved passages. Independent validation rechecks
identity and scope. These checks are automated. Keep raw HTML, PDFs and
retrieval records in the ignored cache. Save accepted excerpts and their
sources in the versioned evidence file.

**Scanned manuals.** Optical character recognition (OCR) turns the page
image into searchable text. Inspect each cited page against its original
render. Look for the title, native hardware, objective and mechanics. A
filename cannot supply a missing cover title. Retain the original PDF,
rendering and OCR settings, tool and language-data versions, physical page
numbers and hashes of each rendered page and literal text. Only inspected
pages qualify. Run a fresh gameplay review on those passages.

### When two adaptations share a title

A different developer, controller, visual style, story or extra content
alone cannot establish two distinct games. Look for hardware-specific
evidence of incompatible core gameplay.

- Supply the exact article revisions and, where needed, complete archived
  reviews of the other version. Run a proposal review and a separate review
  that tests the proposal against those sources.
- Save both reviews’ complete inputs, prompts, commands, responses and event
  histories. Independent validation rechecks the raw material and quoted
  passages. Account for every earlier platform and company claim. Assign
  each mixed genre term to the correct product.
- Use the comparison to decide which game the record covers. Derive tags
  only from eligible passages about that game. Any accepted scope change
  requires a fresh gameplay review.

## Correct an existing record

[The maintenance script](maintain-console-metadata.py) assembles corrections
in `console-metadata-reviews.json`. Each field needs the expected original
value, the unchanged description hash and public evidence for the proposed
change. If the old values have changed, the update stops. The history retains
the original values and sources.

Keep the original ID, source prose, measured reviews and audience values.
Display tags should reflect explicit mechanics, modes and supported genre
parents. For example, a source that classifies the game itself as a platform
fighter can support *Platform Fighter*, *Platformer* and *Fighting*. A
comparison to another title, an optional mode or a feature in another
edition cannot justify that classification.

After combining corrections, recheck the hardware and company evidence
against the final records. This catches changes to any source fact or product
scope while preserving earlier gameplay inputs and review history.
`console-description-corrections.json` allows only reviewed changes to the
summary’s identity or hardware scope and checks the original record hash.

## Audit a release

The evidence history contains **5,262 IDs** across 2,834 earlier profiles
(including records on hold) and 2,428 later additions. It includes games
such as [*Vixen 357*](https://store.steampowered.com/app/4365560/) which no
longer count as console-only. Keep all of that history when updating a field.

### Current evidence and preservation audit

1. Apply the reviewed corrections to the frozen pre-expansion catalog, then
   combine its quality records with the unchanged third batch. Keep the
   entire accepted batch when correcting older records.
2. For new additions, [the finalizer](finalize-console-expansion.py) requires
   a gameplay review and a summary matching the exact name and source hash.
   An incomplete target writes no reviewed file. A partial preflight stays
   marked `reviewed: false`.
3. Audit the staged records, evidence and unchanged additions together.
   A zero-error audit must match the exact inputs and code. If either
   changes, rerun it. Reaching a target count alone cannot clear an error.
4. Install the reviewed files and rebuild the original catalog with
   `python3 scripts/build_catalog.py`. Run the audit below against that
   export. It needs the saved `games.json.gz` and `descriptions.jsonl.gz`
   from `.cache/console-expansion-3/baseline/`, the pinned Steam CSV and
   archived research evidence. A fresh checkout lacks those local files.

```sh
PATH="$PWD/.venv/bin:$PATH" npm run audit:consoles
```

The audit checks the ready records, release dates, product scope, supporting
artifacts and permitted summary corrections. It also checks that earlier
IDs, source descriptions, review counts, audience values and the frozen
batch’s catalog, quality and authored records survived the update.

Finish with the [layout and production rebuild](CATALOG.md#rebuild-the-published-files),
including full summary coverage, `npm run check` and `npm test`. Open several
changed games in the browser and inspect their platforms, text and artwork.
Publication is a [separate step](../docs/DEPLOYMENT.md).

### Historical audit for the first two batches

Use these original baseline files only when reproducing the earlier
frozen-source expansion.

```sh
python3 scripts/audit-console-expansion.py \
  --baseline .cache/console-expansion/baseline/games.json.gz \
  --description-baseline .cache/console-expansion/baseline/descriptions.jsonl.gz
```

This checks the earlier catalog, saved summaries, evidence for added games,
attribution and platform counts. Still sample the facts and check external
images in the browser. For later gameplay or platform corrections, use
[the metadata audit](CATALOG.md#audit-a-metadata-change) with the catalog
from immediately before that change.
