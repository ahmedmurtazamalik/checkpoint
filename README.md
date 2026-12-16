# Checkpoint

**Find your next game by exploring a map of 35,977 games.** Start with a favorite,
choose what you liked about it, and watch the map regroup around those preferences.

[**Open Checkpoint**](https://findmynextgame.app/) · [Run locally](#run-and-rebuild) · [How it works](#how-it-works) · [Contribute](#contributing)

[![The Checkpoint atlas with color-coded game clusters, genre labels and six similarity sliders](docs/images/atlas.png)](https://findmynextgame.app/)

## Try it with a game you love

Open [Hollow Knight](https://findmynextgame.app/#steam-367520) and look at **Similar Games**.
In **Refine map**, switch from **Gameplay** to **Mood**. With the default filters
and popularity setting, *Rain World* appears in the first six gameplay matches.
Switch to Mood and *Unbound: Worlds Apart* moves into the top three.

You can also start with [Stardew Valley](https://findmynextgame.app/#steam-413150)
or [Portal 2](https://findmynextgame.app/#steam-620), press `/` to search, or pick **Surprise me**.

- **Tune your matches.** Adjust gameplay, combat, exploration, story and themes,
  atmosphere, and challenge. Set a slider to zero to leave that factor out.
- **Narrow the field.** Filter by platform, release year or Steam reception.
  Lower **Popularity influence** to give lesser-known games a better chance.
- **Explore nearby games.** Open **Map neighbors** to see up to four games near
  your selection. **Also similar** marks neighbors that made the ranked list.
- **Change the view.** Drag to pan, scroll or pinch to zoom, and use **Categories**
  to jump to a region. Choose from nine themes or switch to **3D** in Atlas.
- **Follow [Updates](https://findmynextgame.app/#updates).** Check which games
  are being considered, see announced launch dates, or jump to a recent addition.
  A game enters the map after its release, source checks and catalog review.

<details>
<summary>See the Atlas globe</summary>

![The same catalog on a rotatable 3D globe with individual games labeled](docs/images/globe.png)

</details>

## How it works

**Map distance and match scores answer different questions.** The map shows
neighborhoods across the whole catalog. **Similar Games** compares your selection
directly with every game that passes your filters. A strong match can be far
away on the map. Other games in the same series appear separately, leaving more
room to discover new ones.

Checkpoint runs as a static site. The browser loads titles, filters and coordinates
first, then fetches details and artwork as needed. One Web Worker ranks matches
using game tags, gameplay facts and text embeddings computed offline. A second
worker reshapes the map when you change the weights. WebGL draws the game dots
with a Canvas fallback.

Each game has a source-linked summary. The ranking uses the underlying game
data independently of that summary. Platform listings describe past releases,
so check current availability before buying. For games without Steam reviews,
the catalog may use encyclopedia coverage as a rough measure of audience size.

## Run and rebuild

Use **Node.js 22** with npm. The repository includes the compressed catalog,
embeddings and map data. The app needs no package installation, API keys or
Python setup for a local preview.

```sh
git clone https://github.com/ahmedmurtazamalik/checkpoint.git
cd checkpoint
npm run build
npm start
```

Open [localhost on port 4173](http://127.0.0.1:4173/). To change ports, run
`PORT=4200 npm start`.

**Edit the frontend files directly under [`dist/`](dist/).** Run `npm run build`
again after edits and refresh the page. The build regenerates `dist/client/`
and `dist/server/`. The preview serves `dist/client/`.

## Validation

After building, run the JavaScript syntax checks and map tests with Node.js.

```sh
npm run check
npm run test:map
```

The full suite also covers the catalog, data corrections and recommendation
ranking. To run it with Python 3.12 on macOS or Linux, create a virtual environment
from the repository root.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r scripts/layout-requirements.txt -r scripts/description-requirements.txt
npm test
```

The OCR tests skip automatically when `tesseract` or `pdftoppm` is unavailable.

## Developer guides

| Task | Guide |
| --- | --- |
| Trace a game's sources or correct its metadata | [Catalog](scripts/CATALOG.md) · [Console and handheld coverage](scripts/CONSOLE_EXPANSION.md) |
| Write or validate discovery summaries | [Description workflow](scripts/DESCRIPTIONS.md) |
| Understand scoring or rebuild the map | [Similarity and layout](scripts/LAYOUT.md) · [Rebuild steps](scripts/LAYOUT.md#rebuild) |
| Work on themes | [Map backgrounds](scripts/LAYOUT.md#theme-backgrounds) · [Fonts](dist/fonts/README.md) |
| Inspect the browser data or compare scores | [Catalog runtime and reference API](server/README.md) |
| Publish a release | [Preview and production deployment](docs/DEPLOYMENT.md) |
| Run the weekly Codex handoff or recover a daily report | [Catalog updates](docs/CATALOG_UPDATES.md#weekly-handoff) |

## Contributing

[Open an issue](https://github.com/ahmedmurtazamalik/checkpoint/issues/new)
to report a bug or suggest a change. For game corrections, include the title,
platform, release year if known, and a link to your source. See the
[contribution guide](CONTRIBUTING.md) for the pull request and review process.

## License

Checkpoint is source-available. Its original code and documentation use the
[MIT License subject to the Commons Clause v1.0](LICENSE), which restricts
selling the software. The catalog, descriptions, artwork, fonts and branding
have separate terms. See [Content and third-party notices](THIRD_PARTY_NOTICES.md)
before reusing them.
