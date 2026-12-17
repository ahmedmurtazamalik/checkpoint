# Similarity and map layout

Open [Hollow Knight](https://findmynextgame.app/#steam-367520) on the flat
map. Choose **Balanced**, clear the filters and set
**Popularity influence** to 58%. In the 35,977-game catalog, the closest dot
is *Somber Echoes*. The first recommendation is *Ender Lilies*.

Why do they differ? **Map neighbors** measures distance on a map that fits
thousands of games into two dimensions. **Similar Games** compares your
selection directly with games across the catalog. That comparison can use
details that disappear when the games are drawn as dots.

| What you change | What happens to the list | What happens to the map |
| --- | --- | --- |
| A factor slider or preset | The worker compares the games again with your new priorities. | A second worker moves the points. Balanced restores their original positions. |
| Popularity influence | Audience size can change the order of close matches. | Popular games become more or less prominent. Positions stay fixed. |
| Platform, year or reception | Only games that pass the filters can appear. | The map hides games outside the filters and updates its labels and neighbors. |

[Follow a recommendation](#recommendation-ranking) · [Explore the map algorithm](#overview) · [Rebuild the data](#rebuild) · [Evaluate a change](#evaluation)

## Term weighting and factor evidence

The six sliders control gameplay, combat, exploration, story, atmosphere and
challenge. Each slider sets a **relative weight**. A weight of 80 gives a
factor twice the influence of 40. Zero switches a factor off. With all six
off, Checkpoint pauses comparisons.

The build prepares two kinds of evidence for each factor.

- **Specific terms** come from ordered tags, genres, reviewed metadata and
  facts about the game’s core activities. A *sparse vector* stores just the
  terms present in a game and their weights.
- **Text patterns** come from up to nine terms and two relevant passages of
  original source text per factor. The [exporter](export-embedding-features.mjs)
  selects the text. An [offline Python script](build-similarity-embeddings.py)
  weights words and word pairs with TF-IDF and compresses their patterns
  with truncated SVD. The resulting *embedding* is a list of 32 signed bytes
  per factor. Games with similar language can match even when their exact
  terms differ.

The [discovery summaries](DESCRIPTIONS.md) shown on the cards are written
separately. Editing a summary leaves both kinds of evidence unchanged.

### Trace a term to its source

Run this from the repository root to inspect the gameplay profile for
Hollow Knight. The game ID is the part after `#` in its URL.

```sh
node scripts/build-gameplay-profiles.mjs --game steam-367520
```

In `examples[0].features`, look for “revisiting areas with new abilities.”
The [profile extractor](../dist/gameplay-profiles.js) derives it from the
Metroidvania tag and records the source URL. It contributes to both exploration
and gameplay. The model uses profile entries marked `core` so a brief side
activity has less influence on the result.

Early, specific tags carry more weight. Inverse document frequency gives
uncommon terms extra weight, with a cap so a rare tag cannot dominate the
comparison. A factor with little evidence also carries less weight.

For confidence, the model groups related terms into families. Metroidvania,
interconnected regions and revisiting areas with new abilities all belong to
one family. Only its strongest overlap counts toward confidence across the
active factors. Generated concepts add no independent support. The confidence
multiplier starts at 0.25 and reaches 1 at three units of support.

## Recommendation ranking

The [browser worker](../server/README.md#exact-comparisons) and the
[reference model](../dist/similarity.js) follow the same scoring rules.

1. **Measure overlap.** For each active factor, multiply the weights of
   matching terms and add them up. Combine the factors using the sliders,
   normalize for the factors known about each game and apply the confidence
   multiplier.
2. **Compare the text vectors.** Cosine similarity measures how closely the
   two vectors point in the same direction. Combine those similarities using
   the same slider weights. When both games have text vectors for at least one
   shared active factor, the [blend](../dist/similarity-embeddings.js) is
   `60% text similarity + 40% confidence-adjusted term overlap`. Otherwise
   the term overlap supplies the whole similarity.
3. **Check eligibility.** Apply the filters and exclude the selected game,
   known editions of it and games from its franchise. A candidate needs
   similarity above 0.075. Related installments appear separately.
4. **Order the results.** The [ranking function](../dist/similarity-scoring.js)
   adjusts for audience size and reception. The list keeps the highest-ranked
   representative of each other series.

To see which terms contributed, inspect `reasons` in the
[API response](../server/README.md#api). It lists up to three strong
overlaps. The app shows a discovery summary on each card and uses those
reasons for a short explanation only when the summary is missing.

### Why popularity changes the order

With the Balanced settings above, *Ender Lilies* and *Hollow Knight* have
a similarity of about 0.903. Try turning **Popularity influence** down to zero.
Here’s what the [reference API](../server/README.md#api) returns for *Ender Lilies*
in this snapshot, rounded to three decimals.

| Popularity influence | Similarity | Final score | Rank |
| --- | ---: | ---: | ---: |
| 58% | 0.903 | 0.813 | 1 |
| 0% | 0.903 | 0.882 | 2 |

Scores depend on the settings for the whole list. *Ender Lilies* gets a higher
score in the second run, but *WarriOrb: Prologue* moves ahead of it. A score
is useful for sorting a single list. It does not predict the chance that
you’ll like a game.

The audience adjustment starts above 0.43 similarity and reaches full strength
at 0.70. Steam review counts become an audience estimate using
`1 - exp(-reviewCount / 25000)`. For other games the catalog can supply a
[coverage estimate](CATALOG.md#audience-and-reception-fields). Reception has a smaller effect and still
counts when popularity is zero.

<details>
<summary>How Checkpoint recognizes franchises and editions</summary>

A known franchise takes priority when grouping a series. The model also
recognizes numbered sequels and small groups of subtitled entries. It keeps
letters and digits from all scripts when comparing titles.

The [edition rules](../dist/ranking-policy.js) recognize wording such as
“Definitive Edition” or “HD.” Two identical bare titles need corroboration
from the same year and at least 120 characters of identical source text. A
[reviewed identity](identity-review.mjs) can also group releases that use
different names or dates.

</details>

## Overview

The opening map is computed offline. [The layout exporter](build-layout.mjs)
combines the six sparse vectors using the Balanced weights and writes them to
`.cache/layout-features.json`. The text embeddings used for recommendations
stay out of this step.

[UMAP](build_umap.py) turns those vectors into pairs of coordinates while
trying to keep similar games close together. It uses cosine distance,
50 neighbors, a minimum distance of 0.15, a spread of 1.2, 400 training
epochs and a random seed of 42. HDBSCAN finds dense groups of points, then
the script looks for distinctive shared tags to label them. It saves the
coordinates and labels in `dist/data/layout.json`.

During packaging, [the geometry code](../dist/layout-geometry.js) closes
large gaps between groups and separates crowded dots. The labels move with
their games. Both the opening map and the interactive graph start from these
same adjusted coordinates, so choosing Balanced can restore the exact view.

### Adding games to the existing map

Use `--incremental` in [step 3](#rebuild) when adding games under the same
scoring model. The [placement code](incremental-layout.mjs) finds each new
game’s closest existing match by cosine distance, then searches outward for
a free spot. Previous games keep their positions. With no new IDs, the layout
file stays untouched.

The `incrementalAnchors` entries in `layout.json` link each addition to a game
from the original UMAP fit. The build moves each addition by the same amount
as its anchor when it spaces the dots. Preserve the order of the `positions`
object so that spacing remains reproducible even if catalog order changes.

If placement fails, check for missing evidence or a crowded neighborhood
with no free spot within 48 map units. Removing an ID or changing the model
also stops incremental placement. A full fit recalculates all positions and
replaces the old anchors.

## Interactive remapping

When you change a slider, the browser can reuse work done offline.

1. [The graph builder](build-dynamic-layout.py) finds approximate neighbors
   for each of the six factors and the Balanced blend. It reranks each
   factor’s candidates by evidence-weighted dot product, keeps up to four
   per factor and adds up to eight from the blend. It merges duplicate links
   and stores six one-byte strengths for each remaining link.
2. The first time you use a different blend, the [layout worker](../dist/dynamic-layout-worker.js)
   loads the graph in chunks of up to 8 MiB. It checks sizes and, when the
   browser supports Web Crypto, SHA-256 checksums and the game ID order.
3. The worker adjusts each link like a spring. A pair that becomes more
   similar pulls closer together. Each spring starts from its length in the
   opening map. Aligned projections of the individual factors also guide
   larger movements. The worker takes 28 short passes by default and cancels
   stale requests when you move the sliders again.

This graph approximates the relationships that shape the map. The ranker
still searches the full catalog. The browser caches the five most recent
custom layouts so you can switch between settings quickly.

## Rendering

[The map engine](../dist/map-engine.js) draws points with WebGL and falls
back to Canvas when needed. Canvas layers add terrain, paths and labels.
A spatial index helps locate the dot under your pointer. **Map neighbors**
shows up to four nearby games within eight map units in 2D. The globe uses
angular distance. **Also similar** marks neighbors in the visible match list.

[Category labels](../dist/category-anchors.js) follow a representative game
among the visible points. A label needs at least 60% of its local neighborhood
to share the category, and enough room to avoid nearby labels and controls.
The category still appears in the key if the map hides its label.

## Rebuild

For frontend work, use [the quick start](../README.md#run-and-rebuild).
The repository already includes the catalog, embeddings and map. If you
changed the data or model, run the commands below from the repository root.

### 1. Prepare the tools and catalog

Use Node.js 22 and a Python 3.12 virtual environment at `.venv`. The layout
exporter looks for `.venv/bin/python` to run UMAP.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r scripts/layout-requirements.txt -r scripts/description-requirements.txt
```

If you changed the [catalog inputs](CATALOG.md), first run
`.venv/bin/python scripts/build_catalog.py --limit 0`. This can download the
pinned Steam snapshot on a fresh checkout. You can use the included
`dist/data/games.json.gz` directly for model work.

**Want to rebuild everything in one go?** With the reviewed catalog in
place, run `bash scripts/rebuild-release.sh`. It handles the remaining steps,
including theme artwork, tests and evaluation. By default it keeps existing
positions. Add `--refit` to recalculate the whole map. Find the logs under
`.cache/releases/`. The [script](rebuild-release.sh) runs locally and leaves
[publication](../docs/CATALOG_UPDATES.md#configuration-and-publication)
as a separate step.

### 2. Refresh the embeddings

Run this step when the catalog or factor text changes. Update
`EMBEDDING_TEXT_VERSION` in [similarity.js](../dist/similarity.js) when you
change how the text is assembled. The generator needs fresh output paths.

```sh
embedding_build=$(mktemp -d)
node scripts/export-embedding-features.mjs --output "$embedding_build/features.json"
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 \
  .venv/bin/python scripts/build-similarity-embeddings.py \
  --features "$embedding_build/features.json" \
  --binary "$embedding_build/similarity-embeddings.bin" \
  --descriptor "$embedding_build/similarity-embeddings.json"
cp "$embedding_build/similarity-embeddings.bin" "$embedding_build/similarity-embeddings.json" dist/data/
```

The build checks the catalog digest, game ID order, factor order, text
version and binary digest against the descriptor. If one of these checks
fails, make sure the binary and descriptor came from the same export.

### 3. Choose one overview command

| Goal | Command |
| --- | --- |
| Keep the existing map with the same game IDs | `node scripts/build-layout.mjs --preserve-overview` |
| Add games while keeping existing positions | `node scripts/build-layout.mjs --incremental` |
| Refit the whole map, for example after removing games | `node scripts/build-layout.mjs` |

Each command exports the features needed in the next step.

### 4. Rebuild the graph and package the site

```sh
NUMBA_NUM_THREADS=2 NUMBA_CACHE_DIR=.cache/numba .venv/bin/python scripts/build-dynamic-layout.py
npm run build:production
```

The graph builder checks the model version against the exported features.
Packaging checks the graph against the catalog order and requires a finite
position and a discovery summary for every game. If the map changed, continue
with [theme backgrounds](#theme-backgrounds) before testing.

## Theme backgrounds

Seven themes use transparent WebP artwork aligned to the opening map.
The generator reads the **packaged** coordinates, so run it after step 4.
The second build includes the new artwork.

```sh
.venv/bin/python scripts/build-theme-backgrounds.py
npm run build:production
```

The generated `dist/theme-assets/registered/manifest.json` stores the map
bounds and a checksum of the coordinates. If the checksum no longer matches,
the build warns you and the app uses the scenic backgrounds until you
regenerate the artwork.

## Evaluation

After packaging, check new placements, the Balanced reset and scoring with
the following commands.

```sh
node tests/incremental-layout.test.mjs
node tests/layout-packaging.test.mjs
npm run evaluate -- --quick --lists
```

For a full comparison, run `npm run evaluate -- --out before.txt` before
changing the model and repeat with `--out after.txt` afterward. Run
`PATH="$PWD/.venv/bin:$PATH" npm test` for the [full test suite](../README.md#validation).

The [evaluator](evaluate-similarity.mjs) checks how many expected matches
appear in the top 12 and 24 results for 22 starting games. The quick run
uses only the 11 tuning games, leaving 11 unseen for final evaluation.
The full report also checks tag overlap, weak evidence, duplicate editions,
repeated series and slider behavior across 400 frequently reviewed Steam
games and 150 widely covered non-Steam games.

<details>
<summary>Past benchmarks and additional tools</summary>

The archived [before](../docs/similarity-eval/before.txt) and
[after](../docs/similarity-eval/after.txt) reports cover models
`2026-11-20.1` and `2026-11-28.1`. A later v4.1 evaluation recorded the
following results at the default popularity setting.

| Queries | Expected matches | v4 at 12 | v4.1 at 12 | v4 at 24 | v4.1 at 24 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 11 tuning games | 150 | 40 | 46 | 58 | 65 |
| 11 held-out games | 162 | 40 | 40 | 50 | 51 |

The [Metroidvania test](../tests/similarity.test.mjs) uses a fixed set of
5,000 candidates and 153 queries to check that games can still match across
genre boundaries as the catalog grows. The [model tests](../tests/similarity-model.test.mjs)
also compare the first 24 results for Bully in the packed and reference
implementations.

- `node scripts/build-gameplay-profiles.mjs --out profiles.jsonl` writes one
  record per game. Choose a new output filename for each run.
- `node scripts/evaluate-judged-similarity.mjs --responses PATH --pool PATH`
  scores a fixed pool using local judgments. Use `--help` for options.
- The `experiment-similarity-embeddings` scripts compare alternative
  embeddings against that pool. The optional BGE model has additional
  Python dependencies.

</details>
