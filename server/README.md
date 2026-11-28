# Catalog runtime

`npm run build` reads the catalog and genuine UMAP positions under `dist/data/`, and emits a Worker at `dist/server/index.js` plus static assets under `dist/client/`. The files directly under `dist/` remain frontend source. `npm start` previews the same API with a filesystem implementation of the Cloudflare `ASSETS` binding.

The deployment manifest omits `static`. The generated Wrangler configuration binds `ASSETS` to `../client` and runs the Worker first. The Worker delegates static requests to that binding. Catalog records and artwork remain subject to their individual source terms; the runtime does not query external game services when a visitor opens a game.

## Loading

`GET /api/catalog` returns a small versioned manifest without loading recommendation vectors. Its `indexUrl` holds tuple rows and named `columns`; its `mapUrl` holds interleaved little-endian float32 coordinates in exactly the same row order. The browser loads titles, filter fields, and points, with the first three tags retained for display. It fetches full descriptions only for selected games and recommendation cards.

The version hashes source metadata, layout, the scoring model, runtime asset builder, and dynamic map assets. Versioned assets use immutable caching; the manifest, API, and frontend entry files require fresh validation. No full `games.json` is copied into the client output.

## Exact comparisons

The build runs the shared `prepareGames` model once over the complete catalog. Six IDF-weighted, evidence-scaled sparse vectors become inverted postings: each term stores the IDs and float32 values of games containing it. A request accumulates the selected game's weighted terms over these postings. On load the runtime sums each game's squared posting values per factor; that mass replaces the old known-factor mask in the normalization, so no extra data is downloaded for it. It then evaluates all candidate games with the same evidence normalization, popularity influence, reception adjustment, filters, franchise and same-title exclusion, and series diversification as the reference model. Discovery series and repeated titles are two uint16 columns in the feature file. There is no fixed recommendation shortlist; changing weights can promote any catalog entry.

This is exact candidate evaluation using float32 precomputed features. The reference model keeps its vector values, audience and reception at the same float32 precision and both implementations add terms in the same order, so they rank from identical numbers. Parity tests require identical result ordering and explanations, and scores within `1e-6` of the shared model, for every evaluation seed at the default, at both audience extremes, without diversification and with each factor alone; six seeds also run each factor at 0 and at 100.

Known-factor masks, years, ratings, audience scores, and metadata dictionary lookups occupy typed arrays. The Worker does not retain the complete rich catalog or per-game vector objects. Selected query vectors and rich details are fetched from 256 hash shards. A two-shard LRU and two concurrent shard reads limit memory during result hydration. Features and dynamic map assets are split into parts of at most 8 MiB to stay below per-file hosting limits.

Storage and memory grow roughly linearly with game count and nonzero features. The current build prints exact startup and feature byte counts. A 150,000-title deployment still requires a real Worker memory, latency, and concurrent-request benchmark; extrapolated byte counts alone are not a completed load test.

## API

- `GET /api/catalog` → manifest with `count`, `version`, `indexUrl`, `mapUrl`, `regions`, `platforms`, and `metaUrl`.
- `GET /api/games/:id` → `{game, related, version}`. Related installments are light records; selecting one loads its detail.
- `GET /api/search?q=…&limit=7` → `{games, version}`. Search covers the full catalog; maximum result count is 30.
- `POST /api/recommendations` → `{results, version, compared, eligible, elapsedMs}`. Each result contains `{game, score, similarity, popularity, reasons}`.

Recommendation body:

```json
{
  "id": "steam-367520",
  "weights": {"gameplay": 84, "combat": 60, "exploration": 69, "story": 39, "atmosphere": 48, "challenge": 45},
  "popularityWeight": 0.58,
  "filters": {"platform": "all", "minYear": 0, "minRating": 0},
  "limit": 24
}
```

All six weights accept values from 0 to 100. Popularity influence accepts 0 to 1. Limits are integers from 1 to 100. Bodies are bounded to 8 KiB. Unknown factors, invalid filter values, oversized inputs, and missing games return explicit 4xx errors; asset failures return a retryable 503. Requests do not write user data.
