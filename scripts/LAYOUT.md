# Similarity and map layout

`dist/similarity.js` is the inspectable reference model. Metadata is translated into gameplay, combat, exploration, story, atmosphere, and challenge blocks. Shared taxonomy concepts connect related terms without replacing specific tags. Each block is IDF-weighted and unit-normalized across the entire catalog. Missing blocks supply no evidence; known-block normalization is applied independently on each side of a comparison.

## Recommendation ranking

The API's packed inverted feature index computes the same six weighted cosine contributions as the reference model. This is an exact catalog-wide calculation, subject to Float32 storage precision. It does not use the 2-D map or an approximate neighbor shortlist to choose recommendations. Tests compare ordering, scores, and explanations with the reference scorer under different weights and filters.

Ordered source tags give earlier, specific mechanics more weight while retaining later tags. Source-backed gameplay enrichment adds supported mechanics without replacing original source arrays; equivalent spelling variants count as one fact. Narrow inline-skating and platform-fighter cues can add a small contribution when supported by reviewed source mechanics or an original source description with local negation and comparison guards. Separately authored discovery summaries are display copy and do not enter ranking. These cues count as weak evidence for the confidence adjustment below. Broad RPG tags can still leave sparse titles with similar neighborhoods; absence of specific metadata is not evidence of a missing mechanic.

Cosine normalization measures agreement among known features; it cannot tell whether that agreement rests on one broad annotation or several corroborating facts. Recommendation similarity therefore receives a symmetric evidence-confidence multiplier bounded between 0.25 and 1. Distinct shared tags count once across all active factors. Generated taxonomy concepts do not count again as independent evidence, general tags retain their 0.35 strength, and a tag's contribution scales with the strongest matching factor weight relative to the largest selected weight. Three weighted shared facts remove the discount; below that, `0.25 + 0.75 * (support / 3)^1.5` increases confidence gradually. Sparse queries and candidates receive the same treatment. This adjustment uses content evidence only, retains weak connections when metadata is missing, and never uses review availability or storefront identity. The overview and bounded interactive graph remain approximate feature geometry; exact recommendation rankings include this additional confidence adjustment.

Audience preference modifies relevance with meaningful diminishing returns: Steam evidence uses `1 - exp(-reviewCount / 25000)`. Non-Steam audience proxies are identified in their records and calibrated on overlapping Steam games, with provenance and confidence retained. Missing Steam review counts are never synthesized. Reception is a modest review-count-adjusted multiplier; absent comparable reception receives a neutral prior.

Known same-franchise games are excluded from discovery and shown as related installments. Discovery keeps one representative per other known franchise. Six exact, reviewed edition groups also collapse duplicate versions in search and related-game results. Franchise completeness and edition deduplication still depend on source identifiers and annotations.

## Overview

`node scripts/build-layout.mjs` exports the exact reference features to `.cache/layout-features.json`, then fits cosine UMAP using the local Python environment. Parameters: 50 neighbors, minimum distance 0.15, spread 1.2, 400 epochs, seed 42. HDBSCAN over the resulting coordinates locates readable annotation groups. These spatial annotations do not determine recommendations or claim definitive genre boundaries.

The broader neighborhood preserves bridges between genres. The Metroidvania concept previously dominated multiple feature blocks and made that cohort almost disconnected. Lower concept weights and shared mechanics now provide bridges before projection. Acceptance tests check popular Hollow Knight recommendations across the full catalog. A fixed original 5,000-game candidate cohort and 153 Metroidvania queries guard cross-genre nearest-neighbor links using full-catalog feature statistics; keeping this cohort fixed prevents increased subgenre density from changing the benchmark itself.

## Interactive remapping

`.venv/bin/python scripts/build-dynamic-layout.py` builds separate cosine approximate-neighbor candidate graphs for every factor plus the default blend. Their union lets custom weights expose relationships absent from a default-only shortlist. Six edge contributions are quantized to bytes for delivery. Aligned factor SVD projections provide data-derived global anchors.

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
node scripts/build-layout.mjs
NUMBA_NUM_THREADS=2 NUMBA_CACHE_DIR=.cache/numba .venv/bin/python scripts/build-dynamic-layout.py
node scripts/build-runtime.mjs
npm test
```

Source metadata and feature preparation must be finalized before both geometry builds. Runtime packaging validates every game has a finite position. Version hashes include the model and runtime layout assets; the browser detects catalog version changes and offers a reload rather than mixing deployments.
