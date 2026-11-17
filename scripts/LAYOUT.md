# Similarity and layout

`dist/similarity.js` is the shared, inspectable content model. Steam tags and
genres are divided into gameplay, combat, exploration, story, atmosphere, and
challenge. Taxonomy concepts connect closely related tags. A few description
phrases add low-weight evidence. Each block is IDF-weighted and unit-normalized.
The six blocks remain separate so runtime weights change the actual similarity.
Missing blocks add no positive evidence; similarity normalizes each game's known
blocks independently instead of treating sparse metadata as a perfect match.

Recommendations compare every candidate in the current 5,000-game catalog using
weighted cosine similarity. Audience size modifies the score using
`1 - exp(-reviewCount / 25000)`, mixed with relevance according to the popularity
control (default 58%). This makes established audiences matter while introducing
diminishing returns. A modest review-reception multiplier shrinks small samples
toward a neutral prior. Popularity never creates a match without shared features.
The selected franchise is excluded, and the discovery list keeps one
representative of each external franchise. Installment links are handled by the
detail panel. All franchise overrides are metadata, not recommendation lists.

The shipped overview is actual cosine UMAP over the same concatenated weighted
blocks: 50 neighbors, minimum distance 0.15, spread 1.2, 400 epochs, seed 42.
The broader neighborhood preserves bridges between related genres. Genre
concepts remain useful, but their weight must leave room for shared mechanics:
the Metroidvania concept previously dominated both gameplay and exploration,
making this neighborhood almost disconnected before UMAP even saw the vectors.
Its strength is now lower while the original popular-game acceptance case holds.
HDBSCAN's spatial leaf groups provide label locations only. Label names are
supported, enriched Steam tags in each neighborhood. These groups do not decide
recommendations and should not be interpreted as ground-truth genre boundaries.

The browser does not run UMAP. After a weight change, a worker rebuilds an
approximate cosine neighbor graph from an inverted feature index, evaluates the
shortlisted neighbors with the same metric, and relaxes the existing geography.
Sparse PCA supplies a gentle directional anchor. This is an approximation for
interactive navigation, while recommendation ranking remains catalog-wide.

Rebuild the shipped layout after a catalog refresh:

```bash
uv venv .venv
uv pip install --python .venv/bin/python -r scripts/layout-requirements.txt
node scripts/build-layout.mjs
```

With no `.venv`, `build-layout.mjs` falls back to the browser's PCA/graph method.
`--force-graph` explicitly selects that fallback. The first UMAP build compiles
Numba kernels and takes longer than subsequent builds. The application itself
needs no Python packages or JavaScript dependencies: it serves the built JSON.

Run the recommendation and worker checks with
`node tests/similarity.test.mjs`. The real-catalog benchmark checks the Hollow
Knight acceptance case without embedding any title-specific recommendation lists
in the model.
