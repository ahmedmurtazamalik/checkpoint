# Checkpoint

**Find your next game on an interactive map of 35,977 titles.** Start with
a favorite. Did you love the boss fights, or was getting lost on the way
there half the fun? Give combat or exploration more weight and watch the
map regroup around what you enjoyed.

[**Open Checkpoint**](https://findmynextgame.app/) · [How it works](#how-it-works) · [Run locally](#run-and-rebuild) · [Developer guides](#developer-guides)

[![Checkpoint's Atlas view with game clusters, category labels and the six sliders in Refine map](docs/images/atlas.png)](https://findmynextgame.app/)

## Try it with a game you love

Open [Hollow Knight](https://findmynextgame.app/#steam-367520) in the **2D**
Atlas. In **Refine map**, choose **Reset** to start with the default weights,
58% popularity influence and no filters.

1. Open **Map neighbors**. The closest game is
   [*Somber Echoes*](https://findmynextgame.app/#steam-1299290).
2. Look at **Similar Games**. The first recommendation is
   [*Ender Lilies*](https://findmynextgame.app/#steam-1369630).
   [Why are they different?](#why-the-closest-dot-can-rank-lower)
3. Choose **Gameplay**. *Rain World* ranks sixth. Switch to **Mood**
   and *Unbound: Worlds Apart* moves up to third. Each preset changes the
   same six sliders you can adjust by hand.

Those examples use the catalog in this repository. Try your own comparison
with [Stardew Valley](https://findmynextgame.app/#steam-413150) or
[Portal 2](https://findmynextgame.app/#steam-620). Press `/` to search,
pick **Surprise me** or use **Categories** to jump to a part of the map.

<details>
<summary>See the 3D globe and more ways to explore</summary>

![The Atlas globe with game titles around the selected region](docs/images/globe.png)

- Drag to pan, then scroll or pinch to zoom. In the Atlas theme, choose
  **3D** and drag to rotate the globe. You can switch among nine themes.
- Filter by platform, release year or Steam reception. A listed platform
  means the game has had a release there. Check the store for availability.
- Lower **Popularity influence** to give lesser-known matches more room.
  **Also similar** marks nearby games that appear in the visible match list.
- Copy the URL to share a game. Your browser remembers your theme, preset,
  sliders and popularity setting. The link only carries the game ID.
- Open [Updates](https://findmynextgame.app/#updates) to see recent additions,
  upcoming releases and games still under review.

</details>

## How it works

Checkpoint is a static site. Your browser searches the catalog, scores matches
and moves the map. The site serves the files those calculations need, so you
can explore without an account or a recommendation server.

### What Checkpoint knows about a game

The [catalog](scripts/CATALOG.md) combines Steam Store and SteamSpy data with
console and handheld records, including research from Wikidata, Wikipedia and
publishers. Each game has a stable ID. That lets us attach platform corrections,
group editions and trace a gameplay detail back to its source.

The [profile extractor](dist/gameplay-profiles.js) uses tags and original
source descriptions to identify what players do. For *Hollow Knight*, it
uses the Metroidvania tag to infer that players revisit areas with new
abilities. That detail counts toward exploration. You can
[trace it back to the tag](scripts/LAYOUT.md#trace-a-term-to-its-source).
The short summaries on the cards are written separately, so editing a
sentence leaves the rankings unchanged.

### How Similar Games picks a match

The six sliders set the relative importance of gameplay, combat, exploration,
story and themes, atmosphere, and challenge. Set one to zero to leave it out.
For the remaining factors, a [Web Worker](dist/catalog-worker.js) runs
[the comparison](server/runtime.js) in the background. It uses two signals.

- **Shared traits.** A specific trait like *precision platforming* carries
  more weight than a broad tag like *Action*. The model groups related
  traits so that three ways of describing one mechanic only count once
  toward its confidence in a match.
- **Text patterns.** Games can describe similar ideas in different words.
  An [offline Python script](scripts/build-similarity-embeddings.py) uses
  TF-IDF to weight words and phrases and truncated SVD to compress their
  patterns into 32 numbers per factor. The browser compares the directions
  of these vectors using cosine similarity.

When both games have text vectors for a shared active factor, the model blends
**60% text similarity and 40% shared traits**. Otherwise it uses shared traits
alone. The [ranking step](scripts/LAYOUT.md#recommendation-ranking) searches
the whole catalog, applies your filters and keeps one match per series.
It leaves out other editions of your game and shows games in its franchise
under **Related installments**.

Popularity can move a close match up the list. Reception has a smaller effect.
Steam review counts help estimate audience size. For some games without
reviews, Checkpoint uses [encyclopedia coverage](scripts/CATALOG.md#audience-and-reception-fields)
as a rough estimate. You can [compare the scores yourself](server/README.md#api).

### Why the closest dot can rank lower

**Map neighbors** finds up to four games by distance on the current map.
To draw the opening map, an offline algorithm called [UMAP](scripts/build_umap.py)
squeezes the six groups of traits into two coordinates per game. It tries to
keep similar games together, but some relationships get lost in two dimensions.

**Similar Games** uses the full comparison above. For example, *Ender Lilies*
shares exploration mechanics and Souls-like combat with *Hollow Knight*.
Those clues count even when another dot sits closer. The ranker never reads
the distance between two dots.

When you move a factor slider, a [second worker](dist/dynamic-layout-worker.js)
adjusts a network of links between games. Think of each link as a spring.
Games that become a closer match pull together. **Balanced** restores the
original positions. Filters hide games and popularity changes their prominence
without moving the dots.

### What loads in your browser

The [Node.js build](scripts/build-runtime.mjs) packages the catalog, scoring
data and map coordinates as versioned static files. You can
[follow one search in the Network tab](server/README.md#loading).

| When you… | What happens in the browser |
| --- | --- |
| Open the map | [The app](dist/app.js) reads `runtime-manifest.json` to find the matching title index and coordinates, then downloads both in parallel. |
| Pan or zoom | [The map engine](dist/map-engine.js) draws dots with WebGL and uses Canvas for terrain, labels and a fallback on devices without WebGL. |
| Select a game | The worker fetches its details and loads the scoring data for the first comparison. It reuses that data for later selections. |
| Explore more matches | The app expands the first six cards to show up to 20. It fetches the extra summaries and artwork as needed. |

## Run and rebuild

You'll need **Node.js 22** and npm. The repository includes the compressed
catalog, text vectors and map. You can preview the site without installing
packages, setting up Python or getting API keys.

```sh
git clone https://github.com/ahmedmurtazamalik/checkpoint.git
cd checkpoint
npm run build
npm start
```

Open [the local map](http://127.0.0.1:4173/). If the port is busy, try
`PORT=4200 npm start` on macOS or Linux.

**Edit frontend files directly under [`dist/`](dist/).** The preview serves
`dist/client/`. Run `npm run build` again after an edit and refresh the page.
The build regenerates `dist/client/` and `dist/server/`. For changes to the
catalog or model, follow the [data rebuild guide](scripts/LAYOUT.md#rebuild).

## Validation

After building, choose the checks that cover your change.

| What you changed | What to run |
| --- | --- |
| JavaScript syntax | `npm run check` |
| Map, controls or themes | `npm run test:map` |
| Catalog loading and browser worker | `npm run test:browser-runtime` |
| Recommendation scores or ordering | `node tests/similarity-model.test.mjs` |

For the full test suite, set up Python 3.12 from the repository root.
These commands work on macOS and Linux.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r scripts/layout-requirements.txt -r scripts/description-requirements.txt
npm run build:production
npm run check
npm test
```

The production build checks that every game has a summary. For tests that
read scanned manuals, install Poppler and Tesseract with English language
data. The OCR tests skip if `pdftoppm` or `tesseract` is missing.

## Developer guides

| I want to… | Read |
| --- | --- |
| Trace a game's sources or correct a release | [Catalog](scripts/CATALOG.md) · [Console and handheld coverage](scripts/CONSOLE_EXPANSION.md) |
| Write or check a game summary | [Discovery descriptions](scripts/DESCRIPTIONS.md) |
| Change how games match or move | [Scoring and layout](scripts/LAYOUT.md) · [Evaluation](scripts/LAYOUT.md#evaluation) |
| Work on a theme | [Map backgrounds](scripts/LAYOUT.md#theme-backgrounds) · [Fonts](dist/fonts/README.md) |
| Inspect the files or query the local API | [Browser runtime and reference API](server/README.md) |
| Understand [Updates](https://findmynextgame.app/#updates) or review new games | [Weekly discovery and automatic publication](docs/CATALOG_UPDATES.md) |
| Preview or publish the site | [Deployment](docs/DEPLOYMENT.md) |
| Trace the early commits | [Development history](docs/HISTORY.md) |

## Contributing

[Report a problem or suggest a change](https://github.com/ahmedmurtazamalik/checkpoint/issues/new).
For a game correction, include the title, platform, release year if known and
a source. The [contribution guide](CONTRIBUTING.md) explains how to share a
reproducible example or submit a fix.

## License

Checkpoint is source-available. Its original code and documentation use the
[MIT License subject to the Commons Clause v1.0](LICENSE), which restricts
selling the software. The catalog, descriptions, artwork, fonts and branding
have separate terms. See [Content and third-party notices](THIRD_PARTY_NOTICES.md)
before reusing them.
