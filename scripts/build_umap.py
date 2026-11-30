"""Fit the shipped static map to the browser's evidence-weighted gameplay features.

UMAP is a two-dimensional overview, not a recommendation distance. Spatial
HDBSCAN groups are used only to find readable, evidence-based map labels.
"""
import json
import sys
from collections import Counter
from datetime import datetime, timezone

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.cluster import HDBSCAN
from umap import UMAP

source, output = sys.argv[1:3]
data = json.load(open(source))
rows = data['rows']
indices, values, pointers = [], [], [0]
for row in rows:
    indices.extend(row['keys'])
    values.extend(row['values'])
    pointers.append(len(indices))
matrix = csr_matrix((np.asarray(values, dtype=np.float32), np.asarray(indices), np.asarray(pointers)), shape=(len(rows), data['dimensions']))
print(f"Embedding {matrix.shape[0]} games / {matrix.shape[1]} weighted factor features", flush=True)
if '--relabel' in sys.argv:
    previous = json.load(open(output))
    points = np.asarray([previous['positions'][row['id']] for row in rows])
else:
    # A broader neighborhood preserves bridges between genres; the old very
    # local view exaggerated cohesive subgenres into disconnected islands.
    points = UMAP(n_neighbors=50, min_dist=.15, spread=1.2, n_components=2,
                  metric='cosine', random_state=42, n_epochs=400, n_jobs=1,
                  low_memory=True, compatibility_layout=True, verbose=True).fit_transform(matrix)
    for axis, extent, offset in [(0, 2150, 225), (1, 1350, 225)]:
        lo, hi = np.quantile(points[:, axis], [.005, .995])
        points[:, axis] = np.clip((points[:, axis]-lo)/(hi-lo), -.05, 1.05)*extent+offset

# These are spatial annotation groups, independent of exact recommendation
# scoring. Names are enriched Steam tags supported by each neighborhood.
labels = HDBSCAN(min_cluster_size=45, min_samples=8, cluster_selection_method='leaf', copy=True).fit_predict(points)
generic = {'indie', 'singleplayer', 'multiplayer', 'action', 'adventure', 'casual',
           '2d', '3d', 'great soundtrack', 'controller', 'early access', 'free to play',
           'sexual content', 'nudity', 'hentai', 'mature', 'female protagonist',
           'violent', 'gore', 'colorful', 'cute', 'steam machine', 'steam deck',
           'family friendly', 'atmospheric', 'funny', 'anime', 'story rich'}
global_counts = Counter(tag for row in rows for tag in row['tags'])
regions = []
used = set()
for label, count in Counter(labels).most_common():
    if label < 0:
        continue
    members = np.flatnonzero(labels == label)
    counts = Counter(tag for i in members for tag in rows[i]['tags'])
    eligible = [(tag, number) for tag, number in counts.items()
                if tag.lower() not in generic and number >= max(8, len(members)*.22)]
    # Enrichment discovers the actual distinctive region; support keeps labels
    # broad enough to describe more than a tiny subpopulation.
    ranked = sorted(eligible, key=lambda p: (p[1]/len(members))**1.6 /
                    ((global_counts[p[0]]+50)/(len(rows)+50))**.65, reverse=True)
    center = np.median(points[members], axis=0)
    title = next((tag for tag, _ in ranked if tag.lower() not in used), None)
    if not title:
        continue
    if any(np.linalg.norm(center-np.array([r['x'], r['y']])) < 155 for r in regions):
        continue
    used.add(title.lower())
    regions.append({'label': title.upper(), 'x': round(float(center[0]), 2),
                    'y': round(float(center[1]), 2), 'count': int(count),
                    'tags': [tag for tag, _ in ranked[:3]]})
    if len(regions) >= 14:
        break

result = {
    'positions': {row['id']: [round(float(value), 2) for value in point] for row, point in zip(rows, points)},
    'regions': regions,
    'method': 'Cosine UMAP over six IDF-weighted gameplay feature blocks with evidence scaling; runtime weight changes relax an approximate neighbor graph',
    'modelVersion': data['modelVersion'],
    'parameters': {'n_neighbors': 50, 'min_dist': .15, 'spread': 1.2, 'random_state': 42, 'n_epochs': 400},
    'factors': data['weights'], 'count': len(rows),
    'builtAt': datetime.now(timezone.utc).isoformat(),
}
with open(output, 'w') as handle:
    json.dump(result, handle, separators=(',', ':'))
print(f"Saved {len(rows)} semantic positions and {len(regions)} region labels", flush=True)
