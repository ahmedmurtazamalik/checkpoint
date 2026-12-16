# Similarity and map layout

`dist/similarity.js` scores gameplay, combat, exploration, story, atmosphere, and challenge separately. Each slider weights a sparse feature block and a semantic embedding. A zero weight removes that factor from the comparison.

## Term weighting and factor evidence

The sparse blocks use ordered catalog tags, reviewed gameplay metadata, and core facts extracted from original source evidence. Earlier specific tags carry more weight. The profile extractor records evidence for each fact and distinguishes core play from secondary modes and incidental activities. Separately authored discovery summaries are display copy.

Term weights use bounded inverse document frequency. Factor blocks are scaled by the amount and specificity of their evidence. The strongest overlapping contribution in each evidence family counts once across active factors. Generated concepts add no separate confidence. The confidence multiplier ranges from 0.25 to 1, with full weight at three units of support.

## Recommendation ranking

Each of the six semantic vectors contains 32 signed-byte dimensions. The build derives the vectors offline from catalog feature terms and selected clauses from original source text using TF-IDF and truncated SVD. When two games share an active embedding factor, the similarity score blends 60% weighted embedding similarity with 40% confidence-adjusted sparse similarity. Pairs without a shared active embedding factor use the sparse score.

The packed worker evaluates the full catalog under the active filters. Tests compare its scores and ordering with the reference model. Steam audience evidence uses `1 - exp(-reviewCount / 25000)`. Other audience proxies retain their source and confidence. The popularity slider starts at 58 and gives its largest boost to games with both high similarity and high measured audience. Reception contributes a smaller adjustment.

Known same-franchise games are excluded from discovery and shown as related installments. Discovery keeps one representative per other series. Source franchises take priority. The catalog can also infer series from numbered sequels, editions, and a small number of subtitled entries. A bare title identifies the same release when the release year and substantial original source description also match. Discovery excludes reviewed editions of the selected game and matching title keys with edition wording such as “Definitive Edition” or “HD.” Title keys retain letters and digits from all scripts.

## Overview

`node scripts/build-layout.mjs` exports the six sparse reference blocks to `.cache/layout-features.json`, then fits cosine UMAP using the local Python environment. The semantic vectors are used only for recommendation scoring. Parameters: 50 neighbors, minimum distance 0.15, spread 1.2, 400 epochs, seed 42. HDBSCAN over the resulting coordinates locates readable annotation groups. These spatial annotations do not determine recommendations or claim definitive genre boundaries.

When the catalog IDs are unchanged, run `node scripts/build-layout.mjs --preserve-overview` to export current features and retain the authored overview coordinates. Then rebuild the interactive graph. The terrain sheets register to the resulting baseline geometry.

### Adding games to the existing map

For a batch of new IDs, use `node scripts/build-layout.mjs --incremental` in place of the overview fit in the [rebuild sequence](#rebuild). Run it after finalizing the catalog and embeddings. It exports the same feature file for the interactive graph. If the game IDs are unchanged it leaves the layout file untouched.

Each new title takes its closest existing match by cosine distance over the six weighted feature blocks. The builder searches outward from that match for an open spot on the displayed map. It saves the raw coordinates and an entry in `layout.json` under `incrementalAnchors`. Each anchor links directly to a game in the original UMAP fit, even when the closest match joined in a previous batch.

The packager compacts and spaces the original games in their original fit order, then applies each anchor's displacement to its additions. This preserves previous coordinates and annotation positions even when the catalog order changes. Keep the order of the `positions` object intact. The new games participate in ranking, category labels and interactive remapping.

Incremental placement stops on removed IDs, a changed scoring model, missing shared evidence or a neighborhood with no free position within 48 map units. Check the affected game's evidence first. Use the full overview fit for intentional geography changes or major catalog revisions. It replaces the incremental anchors.

After adding games, rebuild the interactive graph and [theme backgrounds](#theme-backgrounds) before publishing. Run `node tests/incremental-layout.test.mjs` to check placement across consecutive batches and `node tests/layout-packaging.test.mjs` after packaging to verify the displayed coordinates and Balanced reset.

The broader neighborhood preserves bridges between genres. The Metroidvania concept previously dominated multiple feature blocks and made that cohort almost disconnected. Lower concept weights and shared mechanics now provide bridges before projection. Acceptance tests check popular Hollow Knight recommendations across the full catalog. A fixed original 5,000-game candidate cohort and 153 Metroidvania queries guard cross-genre nearest-neighbor links using full-catalog feature statistics; keeping this cohort fixed prevents increased subgenre density from changing the benchmark itself.

## Interactive remapping

`.venv/bin/python scripts/build-dynamic-layout.py` finds approximate cosine neighbors for each factor and the default blend. It reranks each factor’s shortlist by evidence-weighted dot product. Their union lets custom weights expose relationships beyond the default shortlist. The graph stores six evidence-weighted edge contributions as bytes. Aligned factor SVD projections provide data-derived global anchors.

At runtime packaging, `dist/layout-geometry.js` identifies disconnected islands through occupied spatial cells and translates them closer along their nearest links. Collision checks keep islands apart. A bounded local spacing pass separates crowded dots while preserving each island’s footprint. Annotations follow nearby games, and the interactive graph uses the same overview coordinates so Balanced restores the displayed overview exactly. The raw UMAP projection remains available as a rebuild input.

The persistent `dist/dynamic-layout-worker.js` downloads this graph on the first custom-weight change. The graph is served as a versioned manifest and chunks of at most 8 MiB, with size and digest validation. It changes weighted edge strengths, applies known-block normalization, and relaxes all points using bounded sparse graph passes. Each spring starts with its existing overview length; only a change in similarity changes that preferred length. Smooth radial bounds on anchor offsets and movement avoid axis-aligned clipping. No grid-cell repulsion alters the scatter, and arbitrarily small weight changes produce arbitrarily small deformations. The worker yields regularly and cancels obsolete requests.

Interactive geometry is approximate: its candidate graph is bounded, projection loses information, and edge weights are quantized. Exact recommendation rankings remain independent. Recent custom and preset results are cached for quick transitions. Annotation labels follow their original game cohorts when the landscape moves. Decorative terrain contours are illustration, not cluster boundaries.

Broad category titles use `dist/category-anchors.js` to find locally representative neighborhoods among visible games. Occupied spatial cells shortlist dense category pockets; exact nearest-neighbor checks select an actual member as each anchor. Titles are centered on that member without the old category-wide median or upward world-space offset. A title is hidden if fewer than 60% of its nearest visible neighbors share the category, or if the text would overlap another label or control. Categories remain listed in the key. Anchors are recalculated after layout changes and filtering; this labeling step never moves games or changes recommendations.

## Rendering

WebGL renders point glyphs from typed buffers and interpolates between positions on the GPU. Separate Canvas layers draw terrain, paths, and a bounded set of readable labels. A spatial index handles viewport queries and hover/click picking. Popular landmarks receive labels before the long tail; selections remain prominent. Devices without WebGL receive a Canvas fallback.

## Theme backgrounds

After rebuilding the map, package the overview, generate the seven transparent WebP linework sheets from those exact coordinates, then package again to include the new art. Run the generator with a Python environment that has NumPy, SciPy, and Pillow.

```sh
npm run build:production
python3 scripts/build-theme-backgrounds.py
npm run build:production
```

`dist/theme-assets/registered/manifest.json` records the shared world bounds and a checksum of the packed positions. If the map changes before the sheets are regenerated, the build uses the existing scenic backgrounds until new sheets are available.

## Rebuild

The repository includes the verified embedding pack. Regenerate it after refreshing the catalog or changing the factor text pipeline.

```sh
uv venv .venv
uv pip install --python .venv/bin/python -r scripts/layout-requirements.txt
python3 scripts/build_catalog.py --limit 0
embedding_build=$(mktemp -d)
node scripts/export-embedding-features.mjs --output "$embedding_build/features.json"
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 \
  .venv/bin/python scripts/build-similarity-embeddings.py \
  --features "$embedding_build/features.json" \
  --binary "$embedding_build/similarity-embeddings.bin" \
  --descriptor "$embedding_build/similarity-embeddings.json"
cp "$embedding_build/similarity-embeddings.bin" "$embedding_build/similarity-embeddings.json" dist/data/
node scripts/build-layout.mjs
NUMBA_NUM_THREADS=2 NUMBA_CACHE_DIR=.cache/numba .venv/bin/python scripts/build-dynamic-layout.py
npm run build:production
PATH="$PWD/.venv/bin:$PATH" npm test
```

The descriptor records the catalog digest, ordered game IDs, factor order, factor text version, and binary digest. The build checks them before packaging. Update `EMBEDDING_TEXT_VERSION` in `dist/similarity.js` when the factor text pipeline changes.

## Evaluation

`node scripts/evaluate-similarity.mjs` runs the reference model over the catalog and prints a deterministic report: hand-written expected neighbours for 22 well-known games (11 used while tuning, 11 held out), tag-overlap, low-evidence, duplicate-edition and repeated-series rates over the 400 most-reviewed Steam games and the 150 most-covered non-Steam games, and how the lists respond to each slider alone or switched off. `--quick` reads only the tuned seeds and a smaller sample; `--lists` prints the result titles; `--out FILE` saves the report. `docs/similarity-eval/before.txt` and `after.txt` record model `2026-11-20.1` and `2026-11-28.1`. Rerun it before and after a model change and compare the reports.

The v4.1 model adds source-backed cues for Souls-like combat, dark fantasy, survival horror, kart racing, choice-led RPGs, and open-world driving. At the default settings, v4.1 retrieves 46 of the 150 expected titles in the first 12 results and 65 by result 24 across 11 tuning queries. The v4 baseline retrieves 40 and 58, respectively. Across 11 held-out queries, v4.1 retrieves 40 of 162 expected titles in the first 12 and 51 by result 24, compared with 40 and 50 in v4 and 37 and 58 in v3.2. Bloodborne gains four expected titles at result 24. Slay the Spire loses one. Regression tests cover the first 24 recommendations for Bully in both the packed worker and reference model.

`node scripts/build-gameplay-profiles.mjs --game GAME-ID` shows which source evidence contributed to a game’s features. `--out PATH` writes one JSONL record per game.

`node scripts/evaluate-judged-similarity.mjs --responses PATH --pool PATH` measures a fixed candidate pool from separate local inputs. Run with `--help` for options. The offline `experiment-similarity-embeddings` scripts use this pool to compare alternative embeddings. The Python tool has additional dependencies for the optional BGE model.

Finalize the source metadata and scoring rules before exporting layout features. Runtime packaging checks that the feature export and interactive graph use the current model and every catalog game has a finite map position. The graph manifest records the model version. The browser checks asset versions and offers a reload when the catalog changes.
