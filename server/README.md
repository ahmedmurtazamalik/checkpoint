# Catalog runtime

`npm run build` reads the catalog and UMAP positions under `dist/data/` and writes the static app to `dist/client/`. The files directly under `dist/` remain frontend source. `npm start` previews the static app. Run `node scripts/dev-server.mjs --reference-api` to enable the optional API with a filesystem implementation of the Cloudflare `ASSETS` binding.

The generated reference Worker at `dist/server/index.js` provides the same scoring logic used by the browser worker. The static client serves catalog records and loads artwork from its recorded URLs. Catalog records and artwork remain subject to their individual source terms.

## Loading

`GET /api/catalog` returns a small versioned manifest without loading recommendation vectors. Its `indexUrl` holds tuple rows and named `columns`; its `mapUrl` holds interleaved little-endian float32 coordinates in exactly the same row order. The browser loads titles, filter fields, and points, with the first three tags retained for display. It fetches full descriptions only for selected games and recommendation cards.

The version hashes source metadata, layout, the scoring model, runtime asset builder, and dynamic map assets. Versioned assets use immutable caching; the manifest, API, and frontend entry files require fresh validation. No full `games.json` is copied into the client output.

## Exact comparisons

The build turns six evidence-scaled feature blocks into inverted postings of game IDs and Float32 values. It packs six precomputed 32-dimensional signed-byte vectors per game alongside them. When two games share an active embedding factor, the worker blends the weighted embedding and sparse scores at 60% and 40%, respectively. Pairs without a shared active embedding use the sparse score. Candidate selection uses the same filters, franchise and edition exclusions, and series diversification as the reference model.

Search and game details load the metadata columns first. The worker fetches inverted postings and embeddings when the first recommendation request arrives, then reuses them. It evaluates every eligible catalog entry. Parity checks compare ordering and explanations with the reference scorer and allow a small score tolerance for Float32 storage.

Known-factor masks, edition and series IDs, years, ratings, and metadata lookups occupy typed arrays. Compact query records store term keys and labels. The worker reads their numeric values from the postings. Query records and rich details are fetched from separate sets of 1,024 hash shards. A two-shard cache and two concurrent shard reads limit memory during result hydration. Feature and map asset parts are at most 8 MiB.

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
