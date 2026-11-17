# Waypoint

A working, browser-based atlas of 5,000 real games, with adjustable similarity, popularity-aware recommendations, separate franchise installments, and four original map themes.

## Run locally

Requires Node.js 20+ for the tooling and Python 3 for the static preview server. The application itself has no runtime package dependencies.

```sh
npm start
```

Open http://127.0.0.1:4173. Serve `dist/` over HTTP; opening the HTML with a `file:` URL will prevent the catalog and module worker from loading.

```sh
npm run check
npm test
```

## Implemented

- Canvas map with pan, pointer-centered zoom, keyboard navigation, hover information, decluttered title labels, recommendation paths, animated selection, and smooth layout transitions.
- Six independent, adjustable similarity factors: gameplay, combat, exploration, story, atmosphere, and challenge. Four presets and custom preferences are saved in this browser.
- Catalog-wide recommendations with a meaningful popularity preference, reception adjustment, and shared-feature explanations. No hardcoded recommendation lists.
- Platform, reception, and release-year filters. Franchise installments are shown separately where relationships are known, with one representative per other franchise in the first recommendations.
- Search across all 5,000 titles, keyboard search navigation, random discovery, source information, Steam links, and an expandable mobile detail sheet.
- Atlas, Night City, Frontier, and Wasteland themes. Wasteland uses a Fallout-inspired phosphor-green terminal map. These are original styles inspired by game cartography; no original game UI assets or logos are included.
- Reduced-motion preference, responsive layouts, semantic controls, and accessible text alternatives for canvas interactions.

## Source and representation

The included game records are real metadata from the Fronkon Games Steam dataset, with a pinned source revision, dated review statistics, and separately attributed official Steam supplements for missing metadata. Titles, reviews, and ratings are not generated. Artwork is linked to Steam's CDN. See `dist/data/catalog-meta.json` and `scripts/CATALOG.md` for provenance, refresh commands, and current coverage limitations.

The content model uses independently normalized blocks of IDF-weighted community tags, explicit taxonomy relationships, and low-weight textual cues. The factors are editorial definitions, not objective measurements. Ratings are positive-review percentages; popularity is derived from audience review volume, not sales or a live player count.

The initial layout is a real cosine UMAP projection of those game features; its build script and pinned dependencies are documented in `scripts/LAYOUT.md`. Changing weights rebuilds an approximate content-neighbor graph in a module worker, followed by anchored force relaxation. Recommendations are scored against the entire included catalog, independently of two-dimensional screen distance. Decorative contour lines are illustration, not quantitative similarity boundaries.

The browser worker avoids blocking interaction while the map reshapes; common preset layouts can be cached as the catalog grows. New weight settings can change neighborhoods and rankings. A two-dimensional layout cannot preserve every high-dimensional relationship.

## Project structure

```
dist/index.html             Interface and accessible controls
dist/styles.css            Responsive layout and four visual themes
dist/app.js                Search, state, filtering, selection, and worker orchestration
dist/map-engine.js         Canvas renderer and map interactions
dist/similarity.js         Inspectable factor model and recommendation ranking
dist/layout-worker.js      Weighted neighborhood reconstruction and layout
dist/data/                 Compact deployable catalog, positions, and provenance
scripts/                   Repeatable acquisition and layout tooling
tests/                     Behavioral ranking and layout validation
.openai/hosting.json        Private Sites deployment identity
```

## Expansion

5,000 titles is the initial release size. The source cache and importer support a larger catalog without replacing game IDs. The current snapshot covers Steam desktop releases; console exclusives require another catalog source and cross-source identity matching. Franchise mappings and edition deduplication currently cover selected series and need expansion. All review counts remain dated snapshots.

The AI intent/reranking feature discussed for later is not implemented. A future version can translate natural-language preferences into the same factor controls and evaluate an additional candidate reranker against the existing popularity-aware baseline.

Deployment outputs contain only `dist/` and the hosting manifest. Large downloaded datasets, SQLite caches, virtual environments, credentials, and QA artifacts are excluded from source packaging.
