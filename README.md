# Checkpoint

A customizable atlas of real video games, with popularity-aware discovery, separate franchise installments, console platform filters, smooth map transitions, and four original themes.

Checkpoint is the project name. Its planned public domain is `findmynextgame.app`; the domain has not been purchased or registered yet. The source repository is [ahmedmurtazamalik/checkpoint](https://github.com/ahmedmurtazamalik/checkpoint).

The source snapshot contains 35,977 games. The latest cohort adds 2,428 console
and handheld games with source-bound identity, release hardware, gameplay,
explicit modes, credits, genre and attributed artwork. The platform audit reports
5,261 source-reported console-only records; 5,000 pass the complete-metadata
checks, while 261 legacy records remain explicitly pending. Confirmed playable
PC counterparts, including official collections, are excluded from that count.
Every game has a source-linked discovery summary. Original source prose, stable
IDs, review measurements and audience data remain preserved. Deliberate summary
identity or hardware-scope corrections require explicit, hash-guarded reviews. Research evidence
and original metadata values remain available in the maintained review files.

The legacy metadata review completes 274 additional existing profiles, raising
the ready total from 4,726 to 5,000 and passing the 5,000-record milestone.
This pass adds no games and preserves the earlier 2,428-game cohort. The remaining
261 console profiles stay explicitly pending. Vixen 357 remains in the catalog
with a confirmed Windows release and is excluded from the console-only total.
The full independent evidence and preservation audit passed with zero errors.
Accepted sidecars feed the catalog/runtime build; deployment is a separate step.

## Run and rebuild

```sh
# Reuse the downloaded source cache; include every Steam game with >=50 reviews.
python3 scripts/build_catalog.py --limit 0

# Fit the overview and export the exact six-factor features.
node scripts/build-layout.mjs

# Build a reusable multi-factor graph for browser map reshaping.
.venv/bin/python scripts/build-dynamic-layout.py

# Package the static browser app and versioned catalog assets.
node scripts/build-runtime.mjs

# Preview the static production assets locally.
node scripts/dev-server.mjs
```

The preview serves `http://127.0.0.1:4173`. Python layout requirements are in `scripts/layout-requirements.txt`. The JavaScript application has no package dependencies.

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

A browser worker scores the selected game against the whole catalog. It combines source-backed gameplay profiles and tags with six precomputed semantic embeddings, one per slider. The first recommendation request loads the packed scoring data, and later requests reuse it. Popularity and reception have a bounded influence on relevance. Same-franchise titles appear in a separate section, with one representative per other known franchise in discovery results.

When available, CacheStorage retains up to 160 current-version catalog assets, keeping the scoring index and feature files while evicting older shards. Prior build caches are removed. Storage denial or quota exhaustion falls back to network reads; the runtime holds only two fetched shards in memory and allows two shard downloads at a time. Recommendations do not require a server function.

WebGL renders point glyphs; Canvas draws cartography, labels, and selection paths. A spatial index handles picking and bounded label selection. A Canvas fallback supports devices without WebGL. Reduced-motion preferences are respected.

A separate browser worker downloads the sparse multi-factor neighbor graph, about 11.2 MB uncompressed, only when map reshaping is needed. Custom weights change edge strengths and reshape every point in the background. The overview is cosine UMAP with excessive gaps between disconnected islands compacted while preserving each island's internal geometry. Interactive springs preserve the overview's local spacing and respond continuously to weight changes; screen distances are not recommendation scores. Balanced resets use the compacted overview and recent custom/preset layouts are cached in the browser session.

The app opens with the central game map filling the available screen and no game selected, unless its URL links to a valid game. Zooming out fits the main game area inside the usable screen with a small margin, showing most games together; distant islands remain reachable by panning. Dragging and arrow keys stop at the padded edges of the full map, centering an axis when the whole map already fits along it. Resizing refits an untouched overview while preserving deliberate navigation and selected games within the navigation limits. Maximum zoom-in remains 256. Zoom and pan limits follow viewport and layout changes and remain based on the whole map when filters hide games.

Decorative terrain is registered once to the central baseline game area, matching the tighter overview without excessively enlarging the original images. Camera motion, filters, and layout changes preserve that registration. Hallownest retains its authored full-world alignment. Night City's finite image instead covers the complete navigation range, including outer islands, custom-layout animation endpoints, and the canvas behind panels. Its frame can expand for a changed layout or viewport but stays fixed during panning and zooming; it remains visible at the normal overview and fades during deep zoom. This improves the usable detail scale without upscaling or changing the source artwork. Wasteland uses cached vector contours, subtle uplands, crater rims, roads, water, and small ruined districts to retain crisp detail at every zoom.

The map recognizes eight broad game categories: Action & Combat, Role-Playing, Strategy, Worlds to Explore, Simulation, Racing & Sports, Puzzles & Play, and Shadows & Survival. Their colored map labels are anchored to actual games in locally representative neighborhoods, alongside more specific named island areas. Labels stay on those anchors rather than moving across unrelated neighborhoods to avoid overlap. The Categories key lists all eight on desktop and smaller screens. Click a category, or activate it with the keyboard, to smoothly zoom to its representative neighborhood among the games matching the current filters.

The deployment target is static files under `dist/client`. A browser Web Worker runs recommendations from the versioned packed feature index; compact result cards and full game details load from separate shards as needed. The runtime manifest points to a versioned configuration, so the engine and its data share a build version. Versioned assets use immutable caching; entry files and the manifest revalidate. `npm start` previews this static target; `node scripts/dev-server.mjs --reference-api` enables the optional reference API for comparison.

Source UI files remain directly under `dist/`; large source catalogs under `dist/data` are build inputs. `.openai/hosting.json` preserves the existing Site identity and access policy and selects `dist/client` for static hosting. The generated Wrangler configuration also serves only static assets. The reference API bundle at `dist/server/index.js` is retained for checks and is excluded from the deployment package.

Before uploading a Sites archive, run `node scripts/prepare-deployment.mjs` and
pass its returned `projectRoot` to the Sites `package-site.mjs` helper. The clean
stage contains only the built static client and hosting metadata. Packaging
the entire development `dist` also includes the raw catalog and duplicate graph
inputs, exceeding the host's 256 MiB expanded archive limit. Keep these source
inputs in the repository; exclude them only from the deployment archive.

## Data and limitations

The Steam snapshot, open multi-platform additions, field provenance, audience calibration, and refresh commands are described in [scripts/CATALOG.md](scripts/CATALOG.md) and `dist/data/catalog-meta.json`. The additive console and handheld pipeline is documented in [scripts/CONSOLE_EXPANSION.md](scripts/CONSOLE_EXPANSION.md). Its platform audit reports games whose sources list only console hardware; incomplete release histories prevent treating that count as independently verified exclusivity. Availability describes known historical platforms rather than current regional storefront stock. Games with incomplete gameplay metadata have less reliable similarity evidence.

The maintained metadata layer separates source imports from researched facts.
Gameplay additions use original factual descriptions and identity-checked
gameplay evidence; released-platform reviews keep remasters, announced ports
and backward compatibility distinct. Publisher reviews take precedence over
automatic extraction. Reviewed game details link their sources, and
`dist/data/metadata-enrichment-audit.json` records all 8,108 changed games and remaining
research queues. Research scripts use cached public sources; ordinary builds
apply the versioned annotations offline. See the maintained metadata workflow
in [scripts/CATALOG.md](scripts/CATALOG.md).

Console games have no invented Steam reviews or reception. Encyclopedia coverage is an explicitly identified audience proxy where direct review evidence is absent. It is not a sales or player count. Artwork retains its original ownership and licensing.

An IGDB importer supports future richer multi-platform syncs using credentials supplied as environment variables. Gameplay profiles and semantic vectors are prepared from the catalog offline. The browser needs no model API or credentials to rank games.

## Validation

```sh
npm run check
PATH="$PWD/.venv/bin:$PATH" npm test
```

Checks cover gameplay evidence, the Bully and Goat Simulator regression, Hollow Knight and Metroid Dread recommendations, franchise exclusions, console audience handling, map rendering, and packed worker parity. See [scripts/LAYOUT.md](scripts/LAYOUT.md) for the benchmark and model rebuild commands.
