# Catalog runtime

Checkpoint can search and rank games in the browser because the build turns
the catalog into a set of static files. A Web Worker reads those files and
does the comparisons in the background. You can pan the map while it works.

- To see the map, follow the [local preview instructions](../README.md#run-and-rebuild).
- To inspect the files in your browser, follow [one selection](#loading).
- To compare scores from the command line, start the [optional API](#api).

## Loading

Open the Network tab in your browser’s developer tools, then visit
[the local map](http://127.0.0.1:4173/) in a fresh session. Search for
**Hollow Knight**, select it, then switch from **Balanced** to **Mood**.
Here’s what to look for on the first visit.

| When | What the browser reads | What it can do |
| --- | --- | --- |
| The map opens | `runtime-manifest.json`, then `index.json` and `map.bin` in parallel | Draw the points, label games and apply filters |
| You search | `config.json`, `server-index.json` and the metadata part of `features-*.bin` | Match titles, aliases, edition names and tags across the catalog |
| You select a game | A compressed file in `details/` | Show the full record and use the index to find related installments |
| Similar Games opens | The remaining feature files and small JSON files in `records/` | Rank matches, then fill in the visible cards with titles and summaries |
| You change the factor weights | `data/dynamic-layout.json` and its binary parts | Let a second worker [move the map](../scripts/LAYOUT.md#interactive-remapping) while the first ranks matches again |

The manifest gives the URLs for a single catalog version. Each row in
`index.json` follows its `columns` list and includes the first three tags.
Row zero owns the first two numbers in `map.bin`, row one owns the next two,
and so on. Each pair stores x and y as little-endian 32-bit floats.

A direct link such as [Hollow Knight](http://127.0.0.1:4173/#steam-367520)
opens the selected game immediately. Saved slider settings can also start
the layout worker on page load. Cached files may skip the network altogether.
The browser fetches cover art separately from the recorded URLs. See the
[content notices](../THIRD_PARTY_NOTICES.md) for reuse terms.

## Exact comparisons

The worker can score a game anywhere in the catalog. The map coordinates
play no part in the calculation. Follow [the ranking example](../scripts/LAYOUT.md#recommendation-ranking)
for the math behind the scores.

1. The build creates an **inverted index**. For each term in each factor,
   it lists the games that have that term and the weight each game gives it.
   To find shared terms, the worker reads just the lists for the selected game.
2. The worker combines that overlap with six precomputed text vectors, checks
   filters and edition rules, and ranks eligible games. It returns up to 24
   match IDs to the map before all the cards have loaded.
3. The app asks for six cards initially and up to 20 when expanded. Each
   result includes up to three shared terms in `reasons`. The card shows
   `discoveryDescription` when available and falls back to an explanation
   based on `reasons`. Changing the selection cancels old requests so late
   results cannot replace the new ones.

### Storage and caching

The build splits query records and full details into two sets of 1,024 files
called *shards*. A hash of the game ID picks the file to read. Query records
store term IDs and display labels. The worker looks up the numeric weights in
the inverted index, so each record stays small.

The worker keeps two decoded shards at a time and reads up to two concurrently.
It also caches recent rankings and individual records. When browser storage is
available it saves downloaded assets by catalog version. The feature data and
layout graph travel in chunks of at most 8 MiB each before compression.

The build hashes the source data, scoring code, layout and related assets to
create the version in `/runtime/<version>/`. Those URLs are safe to cache for a
year. The browser revalidates the manifest and app entry files. If the app
detects a version mismatch, reload the page to pick up the new files together.

## API

The normal preview and deployed site use static files. To inspect the same
catalog through HTTP, run the optional reference API from the repository root.
Stop any existing preview on port 4173 first.

```sh
npm run build
node scripts/dev-server.mjs --reference-api
```

In a second terminal, ask for the first three matches for Hollow Knight with
the default **Balanced** weights.

```sh
curl -sS http://127.0.0.1:4173/api/recommendations \
  -H 'Content-Type: application/json' \
  -d '{"id":"steam-367520","limit":3}' |
  node -e 'const {results} = JSON.parse(require("node:fs").readFileSync(0, "utf8"))
    console.table(results.map(({game, similarity, score}) => ({title: game.name, similarity, score})))'
```

Try changing the body to `{"id":"steam-367520","limit":3,"popularityWeight":0}`.
The order can change.
For any title in both lists, `similarity` stays the same. The final `score`
includes the audience and reception adjustments.

| Request | Response |
| --- | --- |
| `GET /api/catalog` | The manifest, including the game count, version, asset URLs, regions and platforms |
| `GET /api/search?q=hollow&limit=7` | `games` and `version`. Queries accept up to 160 characters. The limit defaults to 7 and accepts integers from 1 to 30. |
| `GET /api/games/steam-367520` | `game`, a list of lightweight `related` records and `version` |
| `POST /api/recommendations` | `results`, `version`, `compared`, `eligible` and `elapsedMs`. Each result has `game`, `score`, `similarity`, `popularity` and `reasons`. |

`compared` counts the catalog entries other than the selection. `eligible`
counts matches that clear the filters, exclusions and similarity threshold,
before limiting the list and keeping one representative per series.

### Recommendation options

Only `id` is required. This example spells out the app’s starting settings.

```json
{
  "id": "steam-367520",
  "weights": {
    "gameplay": 84,
    "combat": 60,
    "exploration": 69,
    "story": 39,
    "atmosphere": 48,
    "challenge": 45
  },
  "popularityWeight": 0.58,
  "filters": {"platform": "all", "minYear": 0, "minRating": 0},
  "limit": 24
}
```

- Each factor takes a weight from 0 to 100. Omitted factors keep their defaults.
  Set all six explicitly when testing a single factor.
- `popularityWeight` runs from 0 to 1. The slider displays 0.58 as 58%.
- `limit` takes an integer from 1 to 100. The JSON body can be up to 8 KiB.
- See [`validateOptions`](runtime.js) for additional filters and the
  `includeFranchise` and `diversifyFranchises` switches.

A 404 on every API route usually means the preview started without
`--reference-api`. For a single 404, check the game ID with the search endpoint.
Other 4xx responses describe request errors. If a 503 persists, stop the server,
rebuild the static files and restart the reference API.

## Where to make changes

| Task | Source |
| --- | --- |
| Change how the browser starts or cancels work | [Catalog client](../dist/catalog-client.js) and [Web Worker](../dist/catalog-worker.js) |
| Change how the browser and API query the catalog | [Shared runtime](runtime.js) and [binary format](packed-format.js) |
| Change the HTTP routes or request handling | [Reference Worker](worker.js) and [local preview](../scripts/dev-server.mjs) |
| Change the files both implementations read | [Runtime build](../scripts/build-runtime.mjs) |

The build copies `server/runtime.js` into `dist/client/catalog-runtime.js` and
bundles the reference Worker at `dist/server/index.js`. Edit the sources above
and rebuild after changes. The local API reads files from `dist/client/` to
simulate the Worker’s `ASSETS` binding.

```sh
npm run build
node tests/runtime.test.mjs
npm run test:browser-runtime
```

The tests check the packed results against the reference model, allowing
small rounding differences from 32-bit storage. The build also reports
`startupBytes` for the index and coordinates and `featureBytes` for the unpacked
feature buffer. Its estimate for 150,000 games only covers storage. Measure
memory, latency and concurrent requests separately before scaling the API.
