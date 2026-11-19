# Waypoint

A customizable atlas of real video games, with popularity-aware discovery, separate franchise installments, console platform filters, smooth map transitions, and four original themes.

The current catalog contains 33,549 games, including 2,500 console and handheld
additions across two reviewed batches. Its platform audit reports 2,902
source-reported console-only records; release histories remain incomplete.
Every game has a source-linked discovery summary. The original 31,049 catalog
records and summaries remain preserved; two first-batch platform records now
include a publisher-confirmed PC collection release.

## Run and rebuild

```sh
# Reuse the downloaded source cache; include every Steam game with >=50 reviews.
python3 scripts/build_catalog.py --limit 0

# Fit the overview and export the exact six-factor features.
node scripts/build-layout.mjs

# Build a reusable multi-factor graph for browser map reshaping.
.venv/bin/python scripts/build-dynamic-layout.py

# Package lightweight browser assets and the Worker API.
node scripts/build-runtime.mjs

# Preview the same API and assets locally.
node scripts/dev-server.mjs
```

The preview serves `http://127.0.0.1:4173`. Python layout requirements are in `scripts/layout-requirements.txt`. The JavaScript application and API have no package dependencies.

The source catalog is versioned as `dist/data/games.json.gz` to fit the source host's per-file limit. Source readers accept that snapshot directly; refreshing the catalog also writes an ignored, uncompressed working copy. This source storage format is separate from the compact runtime assets served to browsers.

Separately authored, source-linked discovery descriptions are stored in
`scripts/discovery-descriptions/*.jsonl`; they preserve original source text
and do not affect semantic features or rankings. See
[scripts/DESCRIPTIONS.md](scripts/DESCRIPTIONS.md) for the exact record contract,
coverage checks and authoring rules. Publishing the full-corpus rewrite requires
`node scripts/build-runtime.mjs --require-description-coverage`; the ordinary
build permits partial local QA and reports actual coverage.

## How it scales

The browser loads a versioned compact title/filter index and Float32 map coordinates. Full descriptions and images are fetched on selection; feature vectors are prepared offline. Images remain external and load only for displayed cards.

The API uses a packed inverted feature index to score the selected game against the entire catalog. Scores combine six independently adjustable semantic factors, an audience preference, and a modest reception adjustment. Exact weighted scoring preserves custom slider choices and narrow filters without an approximate retrieval shortlist. Same-franchise titles appear in a separate section, with one representative per other known franchise in discovery results.

WebGL renders point glyphs; Canvas draws cartography, labels, and selection paths. A spatial index handles picking and bounded label selection. A Canvas fallback supports devices without WebGL. Reduced-motion preferences are respected.

A persistent browser worker downloads the sparse multi-factor neighbor graph only when needed. Custom weights change edge strengths and reshape every point in the background. The overview is cosine UMAP; interactive graph relaxation is an approximation, and screen distances are not recommendation scores. Balanced resets use the original overview and recent custom/preset layouts are cached in the browser session.

The runtime deploys as a Cloudflare Worker with an `ASSETS` binding, generated at `dist/server/index.js` with static files under `dist/client`. Source UI files remain directly under `dist/`; large source catalogs under `dist/data` are build inputs and are not shipped as one browser download. Production preserves the Site identity and access policy in `.openai/hosting.json`.

Before uploading a Sites archive, run `node scripts/prepare-deployment.mjs` and
pass its returned `projectRoot` to the Sites `package-site.mjs` helper. The clean
stage contains only the tested client, Worker and hosting metadata. Packaging
the entire development `dist` also includes the raw catalog and duplicate graph
inputs, exceeding the host's 256 MiB expanded archive limit. Keep these source
inputs in the repository; exclude them only from the deployment archive.

## Data and limitations

The Steam snapshot, open multi-platform additions, field provenance, audience calibration, and refresh commands are described in [scripts/CATALOG.md](scripts/CATALOG.md) and `dist/data/catalog-meta.json`. The additive console and handheld pipeline is documented in [scripts/CONSOLE_EXPANSION.md](scripts/CONSOLE_EXPANSION.md). Its platform audit reports games whose sources list only console hardware; incomplete release histories prevent treating that count as independently verified exclusivity. Availability describes known historical platforms rather than current regional storefront stock. Games with incomplete gameplay metadata have less reliable similarity evidence.

Console games have no invented Steam reviews or reception. Encyclopedia coverage is an explicitly identified audience proxy where direct review evidence is absent. It is not a sales or player count. Artwork retains its original ownership and licensing.

An IGDB importer supports future richer multi-platform syncs using credentials supplied as environment variables, never browser code. No live IGDB sync is implied without those credentials. AI reranking and natural-language preference interpretation remain future work.

## Validation

```sh
npm run check
npm test
```

Checks cover ranking semantics, popular Hollow Knight recommendations, franchise exclusions, cross-genre connectivity, console audience handling, spatial picking/culling, API validation, and packed-index parity with the inspectable reference model. See [scripts/LAYOUT.md](scripts/LAYOUT.md) for projection and similarity details.
