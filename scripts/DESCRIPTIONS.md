# Discovery descriptions

A discovery description is the paragraph you read when you select a game.
It answers a player’s first question, *What will I actually do in this game?*
Checkpoint keeps this text separate from the original description used for
[recommendations and map layout](LAYOUT.md).

| Your task | Where to start |
| --- | --- |
| Write a summary for a new release | [Writing guide](#writing-guide) and [weekly handoff](../docs/CATALOG_UPDATES.md#weekly-handoff) |
| Check the summaries already in the repository | [Check and build](#check-and-build) |
| Revisit an existing game or prepare a larger batch | [Authoring and resume](#authoring-and-resume) |
| Trace the text from a file to a game card | [Runtime behavior](#runtime-behavior) |

## Writing guide

Aim for **70–90 words** in one plain-text paragraph. Give the premise, the
player’s role and one or two concrete actions that distinguish the game.
For a puzzle or sports game, start with the objective. Leave out major spoilers,
awards, purchase prompts, service notices and edition marketing.

For example, “Explore a mysterious world” could describe hundreds of games.
For *Hollow Knight*, tell the reader how learning to move in new ways opens
paths through Hallownest, or how equipping Charms changes combat. Check each
claim against the exact game and edition. Credit the public pages you used.
If the sources are thin, write a shorter factual account or flag the game
for research. The [writing brief](description-rewrite-prompt.md) gives more
examples and constraints.

### What belongs in a record?

The files in [`scripts/discovery-descriptions/`](discovery-descriptions/) use
UTF-8 JSON Lines, one object per line. To read a real example, run this
from the repository root. It prints the saved *Hollow Knight* record.

```sh
grep -h '"id":"steam-367520"' scripts/discovery-descriptions/*.jsonl
```

| Field | What to supply |
| --- | --- |
| `id`, `name` | Copy both exactly from the catalog or weekly input, including punctuation. |
| `sourceDescriptionSha256` | Copy the fingerprint of the original description. It binds your summary to the text you reviewed. |
| `discoveryDescription` | Your own plain-text account. The validator accepts 40–120 words and up to 2,400 characters for a regular game. |
| `sources` | Public HTTP or HTTPS URLs you used, without credentials. A weekly submission must include the first URL supplied with that game. |
| `status`, `authoredAt` | For a finished record, use `complete` and the actual ISO date and time of writing. |
| `generation` | Keep the method and review details when automation assists. Exclude secrets and raw logs. |

Use [`sourceDescriptionSha256(game)`](discovery-descriptions.mjs) to compute
the fingerprint yourself. It hashes the exact UTF-8 bytes of
`String(game.description || '')`. Even a changed newline, capitalization or
HTML tag can change the hash. If it differs, review the current source and
edition before reusing any earlier text.

### What if a claim needs more research?

For a weekly submission, follow the [handoff instructions](../docs/CATALOG_UPDATES.md#weekly-handoff)
for deferring a game. The full catalog authoring log distinguishes two cases.

- A pending status such as `needs-evidence` can carry just the ID, exact name
  and status. The reader counts it as pending and hides it from game cards.
- Use `needs_research` to withdraw an earlier summary. Include the exact ID,
  name, current fingerprint, valid `authoredAt`, an empty string for
  `discoveryDescription` and a valid `sources` array, which can be empty. A
  newer valid correction withdraws the old text until a later valid rewrite.

<details>
<summary>Short summaries for reviewed resource packs</summary>

A verified resource pack can use 20–39 words when the evidence supports
only a brief account of what the pack contains. Establish the product and
its parent through independent editorial review. Avoid inventing item
counts, effects or a storyline.

The record needs `generation.provider` set to `codex-agent` and a
`generation.shortFormReview` object with all of the following.

- `kind` set to `resource-pack`, a nonempty `actualName` and the exact numeric
  `steamId`.
- A positive `parentSteamId` different from the pack’s own ID.
- A public `identitySourceUrl` also listed in `sources`, a review `reason`
  and a valid `reviewedAt` date.

The normal CLI response cannot set this exception. The prose auditor and
publication validator share the word-count rules, and the compiler preserves
the review details.

</details>

## Authoring and resume

These steps cover the **original catalog and bulk corrections**. The
[weekly workflow](../docs/CATALOG_UPDATES.md#weekly-handoff) supplies its own
inputs and submission command. You can skip this section for a weekly batch.

### 1. Prepare the source material

For Steam games the preparer reads the [pinned CSV](CATALOG.md#recreate-the-steam-import)
at `.cache/steam-games-6c21457b.csv`. It combines those rows with the checked-in
catalog, official refreshes and console annotations. Use `--steam-csv PATH`
if you keep the same CSV elsewhere. To work on just a few games, pass
`--ids-file PATH` with one exact ID per line.

```sh
# Write the base input and manifest to .cache/description-rewrite/
python3 scripts/prepare-description-corpus.py

# Optionally gather more evidence and save it as a separate snapshot
python3 scripts/prepare-description-corpus.py \
  --enrich-wikipedia --fetch-missing-steam \
  --output .cache/description-rewrite/input-enriched.jsonl \
  --manifest .cache/description-rewrite/manifest-enriched.json
```

Keep the chosen input unchanged while the runner works. The examples below
use `input.jsonl`. If you prepared `input-enriched.jsonl` or added reviewed
sources with `--manual-evidence FILE` and saved `input-final.jsonl`, substitute
that path consistently.

### 2. Check the plan and start small

The [runner](rewrite-descriptions.py) uses your authenticated Codex CLI.
Without `--run` it only prints a plan. The first example previews one batch,
then the second starts it. Use `--search` when the input flags missing facts.

```sh
codex login status
python3 scripts/rewrite-descriptions.py --search --batch-size 24 --limit 24

python3 scripts/rewrite-descriptions.py \
  --input .cache/description-rewrite/input.jsonl \
  --output .cache/description-rewrite/descriptions.jsonl \
  --search --batch-size 24 --limit 24 \
  --stop-file .cache/description-rewrite/STOP --run
```

Repeat the bounded command to work through the next incomplete records.
The runner skips completed games when the original description and full
source input hashes still match. Check for rate limits and service errors
before scaling up.

- The default is one worker and five games per batch. A batch of 24 uses
  97 properties in the response schema. The runner accepts up to 50 games
  when the provider supports that schema size.
- To try one full window of 16 workers, use
  `--batch-size 24 --workers 16 --limit 384`. The runner keeps CLI backoff.
  Removing `--limit` processes the remaining games.

### 3. Pause, resume or correct a game

With the stop file configured above, run
`touch .cache/description-rewrite/STOP`. Jobs already running save their
results. The runner launches no new batches. Remove that marker and rerun
the same command to resume.

For a reviewed correction, specify the exact ID and add `--force`. This
appends a new record and preserves the earlier response for review.

```sh
python3 scripts/rewrite-descriptions.py \
  --input .cache/description-rewrite/input.jsonl \
  --output .cache/description-rewrite/descriptions.jsonl \
  --ids steam-356190 --force --batch-size 1 --search \
  --stop-file .cache/description-rewrite/STOP --run
```

### If a job stops or a draft fails

| Symptom | What happened |
| --- | --- |
| No further jobs start | Authentication, execution, invalid responses, schema or identity errors stop new work. Other jobs already running can finish. |
| A draft appears in `rejected-drafts.jsonl` | Length, URL or plain-text validation failed. The runner records an empty `needs_research` entry with the error and saves the other valid drafts. |
| One game is missing from a batch | If every returned entry validates, a single missing response in a multi-game batch can become an audited empty record. Two or more omissions stop the batch. |
| A job times out | On POSIX, the runner asks that job’s process group to stop. After a five-second grace period it terminates any remaining processes in that group. |

<details>
<summary>How to inspect a job’s inputs, settings and identity checks</summary>

The runner keeps source snapshots, research caches, progress logs, prompts,
schemas and job outputs under the ignored `.cache/description-rewrite/`.
Only the compiled files belong in the published description directory.

Each job runs in an ephemeral, read-only session. `input.json` holds the
full evidence used for the resume hash. `model-input.json` removes repeated
representations while retaining each distinct passage and the full original
description. `schema.json` and `format.json` record the expected response.

The `records` object uses exact input IDs as keys. Each value contains only
the description, sources and status. The runner restores the name and hash
from the frozen input. Unknown or duplicate keys, extra identity fields and
malformed values fail before writing. Legacy array validators remain
available for checking older jobs.

Each worker requests Standard speed via `--config 'service_tier="default"'`
and inherits the configured model and reasoning level. The runner has no
Fast option. The plan, statistics, `request-settings.json` and generation
metadata record `serviceTier` as `default`, `speedMode` as `standard` and
`serviceTierScope` as `request`. These describe the request. They cannot
verify server handling or billing. See the
[Codex configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference)
and [App Server documentation](https://learn.chatgpt.com/docs/app-server).

</details>

## Check and build

### Check the published summaries

From a fresh checkout, the first command reports complete, pending and
missing records. The second also fails if any game lacks a valid summary.

```sh
node scripts/discovery-descriptions.mjs
node scripts/discovery-descriptions.mjs --require-complete
```

These commands recalculate coverage from the published files. Use their
results for the current word counts and fingerprint. The saved `coverage.json`
describes the last import and can fall behind individual corrections.
A local draft appears here only after import. Passing the checks confirms
identity, source fingerprints, format and coverage. You still need to
verify the facts against the cited sources.

### Import a correction or finished batch

The [compiler](import-discovery-descriptions.mjs) **replaces the publication
directory** with the records selected from its inputs. For a partial update,
include the existing files as well as the new log. The following example
keeps every current summary eligible and requires full coverage.

```sh
set --
for file in scripts/discovery-descriptions/*.jsonl; do
  set -- "$@" --input "$file"
done
node scripts/import-discovery-descriptions.mjs "$@" \
  --input .cache/description-rewrite/descriptions.jsonl --require-complete
```

For a log containing the entire catalog, a single `--input` is enough.
Review `.cache/description-rewrite/import-report.json` for rejected records,
even after a successful import.

1. For each exact ID, name and source fingerprint, the compiler selects the
   latest valid complete record by `authoredAt`. Later input wins a tie.
   A newer valid `needs_research` entry can revoke earlier text. Malformed
   records cannot.
2. The compiler sorts by ID and splits the results into files of up to
   4 MiB each, called shards. It writes a `coverage.json` manifest alongside
   them and validates the staged directory before replacing published files.
   `--require-complete` stops an incomplete replacement.
3. Keep unrelated files out of the publication directory. The compiler
   refuses to remove them. The published reader rejects duplicate completed
   IDs, unknown IDs, stale fingerprints, invalid URLs and malformed JSON.
   It also catches obvious placeholders, marketing and service notices.

### Verify the change

```sh
node tests/discovery-descriptions.test.mjs
python3 tests/description-generation.test.py
npm run build:production
```

The JavaScript tests cover identity, sources, coverage and ranking. The
offline Python tests check evidence selection, resume and stop behavior.
`npm run build:production` runs
`node scripts/build-runtime.mjs --require-description-coverage`. The
ordinary `npm run build` allows partial local previews.

## Runtime behavior

1. The build reads `dist/data/games.json.gz` and prepares the ranking vectors
   from the original `description`. It then attaches `discoveryDescription`
   and `discoveryDescriptionSource` to the details. Changing a summary alone
   leaves scores and coordinates unchanged.
2. The browser starts with titles, filters and points. It fetches text with
   cards and details on demand. The runtime version includes the summary
   files and loader code, so updated copy gets a new cache key.
3. The game panel shows the authored summary. **Similar Games** cards show
   up to four lines. Screen readers have the full paragraph, and opening a
   card shows the detail view. In partial previews the panel can fall back
   to reviewed gameplay text or the original description.

For the packaged site, check `dist/client/data/catalog-meta.json`,
`dist/client/data/discovery-description-coverage.json` or the API catalog
manifest for coverage, word counts and the collection fingerprint.
The versioned JSON Lines files remain the source for future builds.
