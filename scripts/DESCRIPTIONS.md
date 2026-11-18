# Discovery descriptions

Discovery copy is authored separately from the original catalog descriptions.
The target is 70–90 words explaining the game's premise, the player's role,
what the player does, and distinctive mechanics or setting. The copy should
avoid major spoilers, awards, notices, edition marketing, invented story
details, and generic genre templates. Games without a story should describe
their actual objectives and play rather than acquiring an invented narrative.
Shorter factual descriptions are preferable to unsupported padding.

Store complete records in bounded, deterministically named UTF-8 JSON Lines
shards under `scripts/discovery-descriptions/`. Each nonempty line is one record:

```json
{
  "id": "steam-356190",
  "name": "EXACT name from the canonical catalog",
  "sourceDescriptionSha256": "SHA-256 of the exact original UTF-8 description",
  "discoveryDescription": "A separately authored factual summary…",
  "sources": ["https://store.steampowered.com/app/356190/"],
  "status": "complete",
  "authoredAt": "2026-11-18T00:00:00Z",
  "generation": {"method": "optional generation provenance"}
}
```

`sources` must contain the real factual sources used for that game. A source
URL is evidence attribution, not proof that every generated statement is
correct: factual review remains necessary. Preserve generation provenance
when automation assists authoring, without secrets or raw execution logs.

The source fingerprint hashes `String(game.description || '')` exactly, with
no trimming, HTML removal, case folding or newline normalization. Use
`sourceDescriptionSha256(game)` from `discovery-descriptions.mjs`. Names and
IDs also match exactly, so a changed source or a different edition requires
review rather than silently inheriting a description.

Non-complete tracking records, such as `status: "needs-evidence"`, may contain
only an ID, exact name and status. They are excluded from display copy and
reported as pending. A `needs_research` correction in resumable input must also
carry the exact current source fingerprint, a valid `authoredAt`, an empty
`discoveryDescription`, and a valid `sources` array (which may be empty). A
newer valid research correction withdraws earlier completed prose until a newer
valid rewrite arrives. Missing records are never manufactured from a generic fallback.
Duplicate complete records, unknown IDs, changed source fingerprints, invalid
URLs and malformed JSON are errors. Complete records must be plain text and
within the 40–120-word validation envelope around the intended 70–90-word
style; the envelope allows a concise factual account without padding.

A verified resource pack may instead use a 20–39-word editorial identity brief
when its supported facts do not justify a full game/story summary. This narrow
exception requires `generation.provider: "codex-agent"` and
`generation.shortFormReview` with `kind: "resource-pack"`, a nonempty
`actualName`, the exact numeric `steamId`, a positive different `parentSteamId`,
a public `identitySourceUrl` also included in `sources`, a review `reason`, and
a valid `reviewedAt` date. Source evidence and independent editorial review
must establish the supplementary product and its scope; these fields cannot
prove the facts by themselves. The normal CLI response schema cannot set this
editorial provenance, and ordinary generated game summaries retain the
40-word minimum. The prose auditor calls the shared publication policy for
both word counting and exception qualification, and the compiler preserves
the review metadata. Do not invent story, item quantities or effects to make
a small add-on read like a full game.

## Authoring and resume

Prepare a source snapshot from the canonical catalog, the pinned Steam CSV,
official refreshes, and source-linked console annotations:

```sh
python3 scripts/prepare-description-corpus.py

# Add public-source research caches and write a separate enriched snapshot.
python3 scripts/prepare-description-corpus.py \
  --enrich-wikipedia --fetch-missing-steam \
  --output .cache/description-rewrite/input-enriched.jsonl \
  --manifest .cache/description-rewrite/manifest-enriched.json
```

Keep the chosen input immutable while a run is active. The base snapshot is
`input.jsonl`; additional evidence belongs in a separately named enriched
snapshot. A reviewed `--manual-evidence FILE` overlay may produce a separate
`input-final.jsonl`; use that final snapshot when it contains the vetted
evidence for otherwise unresolved games. Every record retains the exact canonical-description fingerprint
and its source evidence. Sparse records require research; missing facts never
become a fabricated fallback paragraph.

Generation uses the installed, normally authenticated, supported Codex CLI.
The runner delegates login and authentication handling to that CLI. Check its
status, then start or resume a run:

```sh
codex login status
python3 scripts/rewrite-descriptions.py \
  --input .cache/description-rewrite/input-final.jsonl \
  --output .cache/description-rewrite/descriptions.jsonl \
  --search --batch-size 24 --workers 16 --limit 384 \
  --stop-file .cache/description-rewrite/STOP --run
```

Every worker explicitly passes `--config 'service_tier="default"'`, selecting
Standard even when user or project configuration prefers Fast. The configured
model and reasoning level remain inherited. There is no runner option to enable
Fast. The plan, job statistics, `request-settings.json`, and each record's
generation provenance record `serviceTier: "default"`, `speedMode: "standard"`,
and `serviceTierScope: "request"`. These fields audit the requested configuration;
they do not assert a separately verified server response or billing tier.
The [Codex configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference)
documents the service-tier override, and the
[Codex App Server documentation](https://learn.chatgpt.com/docs/app-server)
identifies `default` as Standard speed. Existing completed descriptions are
still skipped by the normal identity and source-hash resume checks.

Omit `--run` to inspect the plan without inference. Native web search remains
available for evidence gaps. Workers may range from 1–16; the default is 1.
The recommended batch size is 24: its keyed response schema has 97 object
properties in total. The CLI accepts batches up to 50 when the configured
provider supports that larger schema. The example is a bounded throughput
trial of one 16-job window. Inspect actual
service errors and rate limits before increasing work; normal CLI backoff is
preserved. Remove `--limit 384` for a full run once that concurrency is suitable,
or repeat the bounded command to process the next incomplete records.
Each generation session is ephemeral and uses
the read-only sandbox. The runner retains full evidence in each job's
`input.json`, hashes that full input for resume, and saves a smaller
`model-input.json` containing the same distinct source prose without repeated
representations. It never truncates source text or distinct canonical prose.
Each job freezes its exact generated `schema.json` and response version in
`format.json`. Responses use a `records` object with every exact input ID as a
required key; values contain only description, sources, and status. The runner
attaches the canonical name and trusted fingerprint from that key's frozen
input. Unknown or duplicate JSON keys, extra identity fields, and malformed
values fail before any writes. Older array-response validators remain available
for auditing existing jobs.

To stop between batches, create the configured marker with
`touch .cache/description-rewrite/STOP`. In-flight jobs finish and persist
their records; no further jobs launch. Remove that marker and repeat the same
command to resume. Completed records with unchanged full input hashes are
skipped. Authentication, execution, malformed response/schema, and identity
failures also stop new launches while retaining other in-flight results.
On POSIX, each CLI invocation owns a separate process group. A timed-out job
receives group-wide termination, a bounded five-second grace, then a forced
group kill if necessary, so a wrapper timeout cannot leave its inference
client running as an active orphan. This cleanup signals only that invocation.
An individually invalid length, source URL, or plain-text draft is retained in
the job's `rejected-drafts.jsonl` audit and becomes an explicit empty
`needs_research` tracking record with its validation error. Valid siblings are
saved normally. Quarantined prose never enters display copy or counts as a
completed description; the full-coverage publication gate remains unchanged.
A single absent response slot in a multi-game batch can likewise become an
empty, explicitly audited tracking record after all returned slots validate;
two or more omissions remain fatal.

For an explicitly reviewed correction, select its exact ID and use `--force`:

```sh
python3 scripts/rewrite-descriptions.py \
  --input .cache/description-rewrite/input-final.jsonl \
  --output .cache/description-rewrite/descriptions.jsonl \
  --ids steam-356190 --force --batch-size 1 --search \
  --stop-file .cache/description-rewrite/STOP --run
```

Corrections append provenance-bearing records; they do not edit earlier raw
responses. A newer `needs_research` correction withdraws earlier copy. Compile
the append-only log before publication so only the selected current record
for each game enters the publication shards. Source snapshots, research
caches, progress logs, prompts, schemas, and job outputs stay under ignored
`.cache/description-rewrite/`; the compiled authored shards are versioned.

## Check and build

```sh
# Inspect honest completion counts, including during resumable authoring.
node scripts/discovery-descriptions.mjs

# Compile resumable generation output into deterministic publication shards.
node scripts/import-discovery-descriptions.mjs \
  --input .cache/description-rewrite/descriptions.jsonl --require-complete

# Require a finished valid record for every catalog game.
node scripts/discovery-descriptions.mjs --require-complete

# Production packaging must use the full-coverage gate.
node scripts/build-runtime.mjs --require-description-coverage
# Equivalent package command:
npm run build:production

# Targeted identity, coverage, provenance and ranking-preservation tests.
node tests/discovery-descriptions.test.mjs

# Offline authoring, evidence projection, identity, resume and stop guarantees.
python3 tests/description-generation.test.py
```

Ordinary `node scripts/build-runtime.mjs` intentionally permits partial local
QA. That output must not be published as the requested full-corpus rewrite.
The coverage definition distinguishes finished records passing automated
format checks from independently reviewed factual accuracy.

`import-discovery-descriptions.mjs` can read repeated `--input` paths. It chooses
the latest valid complete record per exact current ID and source fingerprint,
ordered by `authoredAt` and then input line order. A newer valid `needs_research`
correction revokes earlier copy; failed or malformed records cannot revoke it.
Bad candidates are excluded and recorded
in `.cache/description-rewrite/import-report.json`. The shared validator rejects
obvious marketing, service notices and placeholder language in addition to the
format checks; it cannot prove factual correctness.

The compiler writes ID-sorted shards of at most 4 MiB plus `coverage.json`,
stages and validates them, then replaces the publication directory. The
directory is compiler-owned; unexpected files cause an error rather than being
removed. `--require-complete` rejects incomplete output before replacing any
existing publication shards. The generated coverage manifest does not contain
every source's raw prose or authoring logs.

## Runtime behavior

The build reads the canonical `dist/data/games.json.gz` unchanged, prepares the
semantic vectors from the original `description`, and only then adds
`discoveryDescription` and `discoveryDescriptionSource` to rich game details.
Map coordinates, similarity inputs and scores are unaffected. A later catalog
refresh retains the authored shards and requires source changes to be reviewed.

Authored shard bytes and loader code enter the runtime version hash, preventing
old and new detail caches from mixing. The title/filter index and point layer
do not contain description prose; selection and recommendation responses carry
the rich records already fetched on demand. The original `description` remains
available in those records.

The main game panel displays authored discovery text where present. Similar
game cards reuse it with a four-line visual clamp; the complete paragraph
remains the button's accessible description, and selecting the card opens the
game's detail view. Partial local builds preserve existing behavior for records
without authored copy.

The generated API catalog manifest, `data/catalog-meta.json`, and
`data/discovery-description-coverage.json` report total, complete, missing and
pending counts, completion percentage, word-count range, and corpus fingerprint.
These are generated deployment files; the authored shards remain the durable
source of the discovery text.
