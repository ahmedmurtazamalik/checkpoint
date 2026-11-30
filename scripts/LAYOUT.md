# Similarity and map layout

`dist/similarity.js` is the reference model. Gameplay, combat, exploration, story, atmosphere, and challenge each have their own features and weight. For each factor, the model compares a sparse block of tags and grounded gameplay facts alongside a precomputed semantic embedding. Missing factors supply no evidence.

## Recommendation ranking

The browser worker scans the whole catalog using sparse postings and six 32-dimensional signed-byte vectors per game. Query records store feature keys and readable labels. The worker recovers feature values from the postings. Tests compare the worker with the reference scorer under custom weights and filters.

The profile extractor recognizes evidence for what players do, how they progress, and how a game presents its world. It records a source and distinguishes core facts from secondary ones. The scorer consumes core profile facts along with ordered tags and reviewed metadata. `node scripts/build-gameplay-profiles.mjs --game steam-12200 --game steam-265930` shows the source passages and roles for Bully and Goat Simulator. Separately authored discovery summaries stay out of the score.

Each sparse block is IDF-weighted and scaled by the specificity of its evidence after normalization. Generic Action cannot establish combat similarity, and humor contributes to atmosphere. The strongest matching member of each evidence family counts once toward confidence, even when related tags match across several factors. Small feature contributions carry less evidence. The resulting confidence discount ranges from 0.25 to 1 and preserves some signal in sparse records.

The semantic embeddings are learned offline from factor-specific source descriptions and catalog terms using TF-IDF and truncated SVD. The browser combines evidence-scaled sparse scores with the embedding scores, using the same six weights for both. An entirely missing embedding leaves the sparse score available. Steam audience is still estimated with `1 - exp(-reviewCount / 25000)`. The popularity slider limits the audience adjustment so it mainly orders close results. Reception contributes a smaller adjustment, with a neutral prior for missing review evidence.

Known same-franchise games are excluded from discovery and shown as related installments. Discovery keeps one representative per other known franchise. Six exact, reviewed edition groups also collapse duplicate versions in search and related-game results. Franchise completeness and edition deduplication still depend on source identifiers and annotations.

## Overview

`node scripts/build-layout.mjs` exports the sparse gameplay features and their evidence scales to `.cache/layout-features.json`, then fits cosine UMAP using the local Python environment. Parameters: 50 neighbors, minimum distance 0.15, spread 1.2, 400 epochs, seed 42. HDBSCAN locates neighborhoods for readable map labels. Exact recommendations also use the semantic embeddings and confidence adjustment.

For a scoring update on the same game IDs, `node scripts/build-layout.mjs --preserve-overview` refreshes the feature export and retains the authored map positions. This keeps Hallownest's rooms aligned at Balanced. Rebuild the interactive graph from the new features. A fresh projection needs a fresh room coverage audit.

The broader neighborhood preserves bridges between genres. The Metroidvania concept previously dominated multiple feature blocks and made that cohort almost disconnected. Lower concept weights and shared mechanics now provide bridges before projection. Acceptance tests check popular Hollow Knight recommendations across the full catalog. A fixed original 5,000-game candidate cohort and 153 Metroidvania queries guard cross-genre nearest-neighbor links using full-catalog feature statistics; keeping this cohort fixed prevents increased subgenre density from changing the benchmark itself.

## Interactive remapping

`.venv/bin/python scripts/build-dynamic-layout.py` finds approximate neighbors for every factor plus the default blend. It uses factor evidence strength to refine each shortlist and compute edge weights. Six edge contributions are quantized to bytes for delivery. Aligned factor SVD projections provide data-derived global anchors.

At runtime packaging, `dist/layout-geometry.js` identifies disconnected islands through occupied spatial cells and translates islands closer along their nearest links. Internal offsets stay intact; collision checks keep islands apart. Annotation positions and the dynamic graph's base coordinates receive the same translations, so returning to Balanced restores the displayed overview exactly. The raw UMAP projection remains available as a rebuild input.

The persistent `dist/dynamic-layout-worker.js` downloads this graph on the first custom-weight change. The graph is served as a versioned manifest and chunks of at most 8 MiB, with size and digest validation. It changes weighted edge strengths, applies known-block normalization, and relaxes all points using bounded sparse graph passes. Each spring starts with its existing overview length; only a change in similarity changes that preferred length. Smooth radial bounds on anchor offsets and movement avoid axis-aligned clipping. No grid-cell repulsion alters the scatter, and arbitrarily small weight changes produce arbitrarily small deformations. The worker yields regularly and cancels obsolete requests.

Interactive geometry is approximate: its candidate graph is bounded, projection loses information, and edge weights are quantized. Exact recommendation rankings remain independent. Recent custom and preset results are cached for quick transitions. Annotation labels follow their original game cohorts when the landscape moves. Decorative terrain contours are illustration, not cluster boundaries.

Broad category titles use `dist/category-anchors.js` to find locally representative neighborhoods among visible games. Occupied spatial cells shortlist dense category pockets; exact nearest-neighbor checks select an actual member as each anchor. Titles are centered on that member without the old category-wide median or upward world-space offset. A title is hidden if fewer than 60% of its nearest visible neighbors share the category, or if the text would overlap another label or control. Categories remain listed in the key. Anchors are recalculated after layout changes and filtering; this labeling step never moves games or changes recommendations.

## Rendering

WebGL renders point glyphs from typed buffers and interpolates between positions on the GPU. Separate Canvas layers draw terrain, paths, and a bounded set of readable labels. A spatial index handles viewport queries and hover/click picking. Popular landmarks receive labels before the long tail; selections remain prominent. Devices without WebGL receive a Canvas fallback.

## Rebuild

```sh
uv venv .venv
uv pip install --python .venv/bin/python -r scripts/layout-requirements.txt
python3 scripts/build_catalog.py --limit 0
node scripts/experiment-similarity-embeddings.mjs --all-catalog --output .cache/embedding-features.json
.venv/bin/python scripts/experiment-similarity-embeddings.py lsa --features .cache/embedding-features.json --output .cache/embedding-build.json --binary dist/data/similarity-embeddings.bin --descriptor dist/data/similarity-embeddings.json
node scripts/build-layout.mjs
NUMBA_NUM_THREADS=2 NUMBA_CACHE_DIR=.cache/numba .venv/bin/python scripts/build-dynamic-layout.py
node scripts/build-runtime.mjs
npm test
```

Runtime packaging validates the feature order, embedding digest, layout version, and finite map positions. Ordinary runtime builds read the checked-in vectors. The embedding build uses the catalog and source features without review labels.

Use `node scripts/evaluate-similarity.mjs --responses PATH --pool PATH` to rerun the private benchmark locally. The evaluator scores the fixed six-candidate slates and reports human and Google AI Overview judgments separately. Tune on `--split development` and use `--split evaluation` for the held-out check. `--sparse-only` isolates the contribution of the embeddings. The reported metrics apply to the judged slates. Measuring recall across the full catalog would require many more judgments.
