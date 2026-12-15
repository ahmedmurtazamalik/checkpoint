# Checkpoint

A customizable atlas of real video games, with popularity-aware discovery, separate franchise installments, console platform filters, smooth map transitions, and eight map themes.

Checkpoint is the project name. The public app is deployed at [findmynextgame.app](https://findmynextgame.app/) on Cloudflare Workers Static Assets. The source repository is [ahmedmurtazamalik/checkpoint](https://github.com/ahmedmurtazamalik/checkpoint).

## License and contributions

Checkpoint is free to use and source-available under the [MIT License subject
to the Commons Clause v1.0](LICENSE). You can fork the code, make changes and
host a free version. The license excludes selling Checkpoint, including
charging for a hosted copy whose value comes substantially from Checkpoint.
Keep the full license and copyright notice with copies or substantial portions
of the software.

We welcome [pull requests](CONTRIBUTING.md#submit-a-pull-request) targeting
this repository's `main` branch.

The code license excludes the catalog, game descriptions, artwork, fonts and
branding. See the
[content and third-party notices](THIRD_PARTY_NOTICES.md) before reusing them.

## Catalog

The source snapshot contains 35,977 games. The latest cohort adds 2,428 console
and handheld games with source-bound identity, release hardware, gameplay,
explicit modes, credits, genre and attributed artwork. The platform audit reports
5,257 source-reported console-only records. Of these, 5,249 pass the complete
metadata checks. Review of the other eight is complete with the available
evidence. Confirmed playable
PC counterparts, including official collections, are excluded from that count.
Every game has a source-linked discovery summary. Original source prose, stable
IDs, review measurements and audience data remain preserved. Deliberate summary
identity or hardware-scope corrections require explicit, hash-guarded reviews. Research evidence
and original metadata values remain available in the maintained review files.

The legacy metadata review reached the 5,000-record milestone by completing
274 existing profiles. A follow-up completed SpongeBob SquigglePants and Cyber
Citizen Shockman Zero. It also added source-backed gameplay and release-platform
reviews across Steam and other non-console records. Steam publisher credits come
from the pinned source snapshot or an official Steam Store supplement.

## Run and rebuild

```sh
# Reuse the downloaded source cache; include every Steam game with >=50 reviews.
.venv/bin/python scripts/build_catalog.py --limit 0

# Fit the overview and export the exact six-factor features.
node scripts/build-layout.mjs

# Build a reusable multi-factor graph for browser map reshaping.
.venv/bin/python scripts/build-dynamic-layout.py

# Package the static browser app and versioned catalog assets.
node scripts/build-runtime.mjs

# Preview the static production assets locally.
node scripts/dev-server.mjs
```

The preview serves `http://127.0.0.1:4173`. Python layout and embedding requirements are in `scripts/layout-requirements.txt`. The JavaScript application has no package dependencies. After refreshing the catalog, regenerate the offline vectors before packaging. [Rebuild instructions](scripts/LAYOUT.md#rebuild)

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

A browser Web Worker uses a packed inverted feature index to score the selected game against the entire catalog. Search and game details load about 6.2 MB of uncompressed lookup data. The first recommendation loads another 14.1 MB of scoring data. Later requests reuse both. Each similarity slider weights a block of tags and source-backed gameplay facts and a semantic embedding. Audience and reception refine the resulting order. Exact weighted scoring preserves custom slider choices and narrow filters without an approximate retrieval shortlist. Same-franchise titles appear in a separate section, with one representative per other series in discovery results; sequels and editions the source leaves without a franchise are recognized from their titles.

When available, CacheStorage retains up to 160 current-version catalog assets, keeping the scoring index and feature files while evicting older shards. Prior build caches are removed. Storage denial or quota exhaustion falls back to network reads; the runtime holds only two fetched shards in memory and allows two shard downloads at a time. Recommendations do not require a server function.

WebGL renders point glyphs; Canvas draws cartography, labels, and selection paths. A spatial index handles picking and bounded label selection. A Canvas fallback supports devices without WebGL. Reduced-motion preferences are respected.

A separate browser worker downloads the sparse multi-factor neighbor graph, about 11.1 MB uncompressed, only when map reshaping is needed. Custom weights change edge strengths and reshape every point in the background. The overview uses cosine UMAP with excessive gaps between disconnected islands compacted and tightly packed dots gently separated. Interactive springs start from this overview and respond continuously to weight changes. Screen distances are approximate and recommendations use their own scoring. Balanced restores the same opening geometry, and recent custom and preset layouts are cached in the browser session.

The app opens on a wide view of the main game area and representative category islands. Game dots sweep into place over 3.2 seconds, with a brief centered zoom that returns to the wide view. A game link also opens that game's details. Dragging and arrow keys stop at the padded edges of the full map, and distant islands remain reachable by panning. The limits adapt to the viewport and custom layouts. Filters keep the full map navigation range, and maximum zoom-in is 256.

Theme artwork sits below the live game dots and category labels. The original illustrations show through transparent sheets of layout-registered linework, including Night City streets and linked Hallownest chambers. The renderer loads the active theme’s sheet and keeps it registered to the Balanced layout while panning and zooming. [Regenerate the theme sheets](scripts/LAYOUT.md#theme-backgrounds)

The map recognizes eight broad game categories. They are Action & Combat, Role-Playing, Strategy & Tactics, Adventure & Exploration, Simulation & Management, Racing & Sports, Puzzles & Casual, and Horror & Survival. Labels anchor to real games in representative neighborhoods, with short leader lines when space is tight at the widest zoom. The Categories key lists all eight on desktop and smaller screens. Click a category or activate it with the keyboard to zoom to its neighborhood among the games matching the current filters.

Select a game and open **Map neighbors** to see up to four nearby games on the current map. **Also similar** marks games that appear in the current Similar Games list. **Zoom to neighbors** frames the selected game and its neighbors.

The deployment target is static files under `dist/client`. A browser Web Worker runs recommendations from the versioned packed feature index; compact result cards and gzip-compressed full game details load from separate shards as needed. The runtime manifest points to a versioned configuration, so the engine and its data share a build version. Versioned assets use immutable caching; entry files and the manifest revalidate. `npm start` previews this static target; `node scripts/dev-server.mjs --reference-api` enables the optional reference API for comparison.

Source UI files remain directly under `dist/`; large source catalogs under `dist/data` are build inputs. `.openai/hosting.json` preserves the existing Site identity and access policy and selects `dist/client` for static hosting. The generated Wrangler configuration also serves only static assets. The reference API bundle at `dist/server/index.js` is retained for checks and is excluded from the deployment package.

### Cloudflare preview

Build and test each release, then deploy it to the separate `checkpoint-preview`
Worker. Wrangler prints its stable `workers.dev` URL. Check search, game details,
recommendations, and map controls on that URL before promoting the build.

```sh
npm run build:production
npm run check
PATH="$PWD/.venv/bin:$PATH" npm test
npx --yes wrangler@4.173.1 deploy --config wrangler.preview.json
```

### Public deployment

After preview review, deploy the same `dist/client` build with
`wrangler.production.json`. It binds `https://findmynextgame.app/` to the
`checkpoint` Worker and disables its `workers.dev` and preview URLs. The generated
`dist/server/wrangler.json` serves the reference API for comparison.

```sh
npx --yes wrangler@4.173.1 deploy --config wrangler.production.json \
  --message "Checkpoint release $(git rev-parse HEAD)"
```

The Cloudflare CLI must be authenticated to the configured account. Custom
Domains manages the domain's DNS binding and TLS certificate. After deployment,
verify the active version with `wrangler deployments list` using the same
configuration and test search, game details, recommendations, and map interaction
at the public HTTPS address. Git pushes alone do not deploy the app.

### Existing Sites packaging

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

An IGDB importer supports future richer multi-platform syncs using credentials supplied as environment variables, never browser code. No live IGDB sync is implied without those credentials. The similarity embeddings are built offline from the catalog. Recommendations run in the browser without an external model service.

## Validation

```sh
npm run check
PATH="$PWD/.venv/bin:$PATH" npm test
```

The Python tests need `mwparserfromhell` from `scripts/description-requirements.txt` in `.venv` as well as the layout requirements, and the runtime tests need `node scripts/build-runtime.mjs` to have run.

Checks cover ranking semantics, popular Hollow Knight recommendations, franchise exclusions, cross-genre connectivity, console audience handling, spatial picking/culling, API validation, and packed-index parity with the inspectable reference model. `node scripts/evaluate-similarity.mjs` reports recommendation quality for fixed seed games and a fixed catalog sample; see [scripts/LAYOUT.md](scripts/LAYOUT.md) for the evaluation, projection and similarity details.
