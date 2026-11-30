# Similarity and map layout

`dist/similarity.js` is the inspectable reference model. Metadata is translated into gameplay, combat, exploration, story, atmosphere, and challenge blocks. Shared taxonomy concepts connect related terms without replacing specific tags. Each block is IDF-weighted across the entire catalog and scaled by the evidence it holds. Missing blocks supply no evidence; each side of a comparison is normalized by the evidence it actually has.

## Term weighting and factor evidence

The model uses a weighted geometric mean of two inverse-document-frequency curves. Let `x = ln(1 + N / (df + 8))`, where `N` is the catalog size and `df` counts games carrying the label. The weight is `((min(3.5, x) / 3.5)^1.5)^0.9 * ((0.8 + min(1.5, 0.35 * x)) / 2.3)^0.1`. That favors distinctive tags while preserving some of the original curve's weight on terms that connect related genres.

The values in each factor block are `raw / sqrt(|raw|^2 + 0.60^2)`. The squared length approaches 1 as evidence accumulates, so a well-described factor contributes more than one broad label. Similarity is `sum_f w_f (a_f . b_f) / sqrt(sum_f w_f |a_f|^2 * sum_f w_f |b_f|^2)` multiplied by the confidence adjustment below. A slider scales its block, and setting a weight to zero removes the block.

Console and handheld records keep their Wikidata genre claims in `source.originalGenres`. Reviewed display tags are narrower by design, which left records such as Bloodborne without the subgenre their source states. A fixed translation table in `dist/similarity.js` maps those claims to the shared vocabulary (for example `soulslike`, `kart racing game`, `survival horror`). A claim the reviewed tags and genres do not already state enters the model at 0.75 of a tag's strength; display tags, filters and descriptions are unchanged, and unmapped labels are ignored.

## Recommendation ranking

The API's packed inverted feature index computes the same six weighted cosine contributions as the reference model. This is an exact catalog-wide calculation, subject to Float32 storage precision. It does not use the 2-D map or an approximate neighbor shortlist to choose recommendations. Tests compare ordering, scores, and explanations with the reference scorer under different weights and filters.

Ordered source tags give earlier, specific mechanics more weight while retaining later tags. Source-backed gameplay enrichment adds supported mechanics without replacing original source arrays; equivalent spelling variants count as one fact. Narrow inline-skating and platform-fighter cues can add a small contribution when supported by reviewed source mechanics or an original source description with local negation and comparison guards. Separately authored discovery summaries are display copy and do not enter ranking. These cues count as weak evidence for the confidence adjustment below. When Open World and Story Rich both appear among a game’s first 15 normalized tags, Third Person and an action tag together support a shared gameplay, exploration, and story feature. The derived feature carries no separate confidence weight. Broad RPG tags can still leave sparse titles with similar neighborhoods; absence of specific metadata is not evidence of a missing mechanic.

Cosine normalization measures agreement among known features; it cannot tell whether that agreement rests on one broad annotation or several corroborating facts. Recommendation similarity therefore receives a symmetric evidence-confidence multiplier bounded between 0.25 and 1. Distinct shared tags count once across all active factors. Generated taxonomy concepts do not count again as independent evidence, general tags retain their 0.35 strength, and a tag's contribution scales with the strongest matching factor weight relative to the largest selected weight. Three weighted shared facts remove the discount; below that, `0.25 + 0.75 * (support / 3)^1.5` increases confidence gradually. Sparse queries and candidates receive the same treatment. Similarity is then settled on a `1e-9` grid: records whose vectors differ only by a constant factor are exactly as similar as each other, and rounding must not decide their order. This adjustment uses content evidence only, retains weak connections when metadata is missing, and never uses review availability or storefront identity. The overview and bounded interactive graph remain approximate feature geometry; exact recommendation rankings include this additional confidence adjustment.

Steam audience evidence uses `1 - exp(-reviewCount / 25000)`. Non-Steam audience proxies are identified in their records and calibrated on overlapping Steam games, with provenance and confidence retained. The ranking multiplier is `1 - 0.75 * slider * (1 - audience)`, which bounds the audience effect at the slider's maximum. Reception is a smaller review-count-adjusted multiplier with a neutral prior.

Known same-franchise games are excluded from discovery and shown as related installments. Discovery keeps one representative per other series. Source franchises take priority. The catalog can also infer series from numbered sequels, editions, and a small number of subtitled entries. A bare title identifies the same release when the release year and substantial original source description also match. Discovery excludes reviewed editions of the selected game and matching title keys with edition wording such as “Definitive Edition” or “HD.” Title keys retain letters and digits from all scripts.

## Overview

`node scripts/build-layout.mjs` exports the exact reference features to `.cache/layout-features.json`, then fits cosine UMAP using the local Python environment. Cosine distance over the exported, evidence-scaled blocks is the model's similarity before the confidence adjustment. Parameters: 50 neighbors, minimum distance 0.15, spread 1.2, 400 epochs, seed 42. HDBSCAN over the resulting coordinates locates readable annotation groups. These spatial annotations do not determine recommendations or claim definitive genre boundaries.

When the catalog IDs are unchanged, run `node scripts/build-layout.mjs --preserve-overview` to export current features and retain the authored overview coordinates. Then rebuild the interactive graph. Keeping the overview coordinates preserves Hallownest’s artwork alignment. A new projection requires a fresh Hallownest coverage audit.

The broader neighborhood preserves bridges between genres. The Metroidvania concept previously dominated multiple feature blocks and made that cohort almost disconnected. Lower concept weights and shared mechanics now provide bridges before projection. Acceptance tests check popular Hollow Knight recommendations across the full catalog. A fixed original 5,000-game candidate cohort and 153 Metroidvania queries guard cross-genre nearest-neighbor links using full-catalog feature statistics; keeping this cohort fixed prevents increased subgenre density from changing the benchmark itself.

## Interactive remapping

`.venv/bin/python scripts/build-dynamic-layout.py` finds approximate cosine neighbors for each factor and the default blend. It reranks each factor’s shortlist by evidence-weighted dot product. Their union lets custom weights expose relationships beyond the default shortlist. The graph stores six evidence-weighted edge contributions as bytes. Aligned factor SVD projections provide data-derived global anchors.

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

## Evaluation

`node scripts/evaluate-similarity.mjs` runs the reference model over the catalog and prints a deterministic report: hand-written expected neighbours for 22 well-known games (11 used while tuning, 11 held out), tag-overlap, low-evidence, duplicate-edition and repeated-series rates over the 400 most-reviewed Steam games and the 150 most-covered non-Steam games, and how the lists respond to each slider alone or switched off. `--quick` reads only the tuned seeds and a smaller sample; `--lists` prints the result titles; `--out FILE` saves the report. `docs/similarity-eval/before.txt` and `after.txt` record model `2026-11-20.1` and `2026-11-28.1`. Rerun it before and after a model change and compare the reports.

The v3.2 catalog regression checks that *Mafia: Definitive Edition* appears in the first 24 recommendations for *Bully: Scholarship Edition*. At the default settings, *Goat Simulator* moved from second to 26th. On the 11 held-out queries, recall at 24 rose from 34.6% to 35.8%, while the share of on-target results in the first 12 fell from 29.5% to 28.8%.

Finalize the source metadata and scoring rules before exporting layout features. Runtime packaging checks that the feature export and interactive graph use the current model and every catalog game has a finite map position. The graph manifest records the model version. The browser checks asset versions and offers a reload when the catalog changes.
