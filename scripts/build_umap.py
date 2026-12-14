"""Fit the static map and label neighborhoods using catalog tag evidence."""

import json
import sys
from collections import Counter
from datetime import datetime, timezone

import numpy as np
from sklearn.cluster import HDBSCAN


GENERIC_TAGS = {
    '2d', '2.5d', '3d', 'action', 'adventure', 'anime', 'atmospheric',
    'building', 'casual', 'colorful', 'combat', 'controller', 'cute', 'difficult',
    'early access', 'family friendly', 'female protagonist', 'first-person',
    'free to play', 'funny', 'gore', 'great soundtrack', 'hentai', 'historical', 'indie',
    'mature', 'multiplayer', 'nudity', 'pixel graphics', 'realistic', 'relaxing',
    'retro', 'rpg', 'rpgmaker', 'sexual content', 'short', 'simulation',
    'singleplayer', 'steam deck', 'steam machine', 'story rich', 'strategy',
    'stylized', 'third person', 'top-down', 'violent',
}
LABEL_ALIASES = {
    '2d platformer': '2D Platformers',
    '3d platformer': '3D Platformers',
    'action roguelike': 'Action Roguelikes',
    'beat em up': "Beat 'em Ups",
    "beat 'em up": "Beat 'em Ups",
    'card game': 'Card Games',
    'city builder': 'City Builders',
    'crpg': 'CRPGs',
    'dating sim': 'Dating Sims',
    'dungeon crawler': 'Dungeon Crawlers',
    'first-person shooter': 'First-Person Shooters',
    'fps': 'First-Person Shooters',
    'hack and slash': 'Hack and Slash',
    'jrpg': 'Japanese RPGs',
    'life sim': 'Life Sims',
    'open world survival craft': 'Survival Crafting',
    'platformer': 'Platformers',
    'point & click': 'Point-and-Click',
    'point and click': 'Point-and-Click',
    'puzzle': 'Puzzle Games',
    'puzzle-platformer': 'Puzzle Platformers',
    'real time strategy': 'Real-Time Strategy',
    'real-time strategy': 'Real-Time Strategy',
    'rogue-like': 'Roguelikes',
    'rogue-lite': 'Roguelites',
    'roguelike': 'Roguelikes',
    'roguelite': 'Roguelites',
    'rts': 'Real-Time Strategy',
    "shoot 'em up": "Shoot 'em Ups",
    'sports': 'Sports Games',
    'tactical rpg': 'Tactical RPGs',
    'third-person shooter': 'Third-Person Shooters',
    'visual novel': 'Visual Novels',
    'walking simulator': 'Walking Simulators',
}


def label_neighborhoods(rows, points):
    # Normalize synonymous tags and count each label once per game.
    tag_options = []
    tag_spellings = {}
    for row in rows:
        options = {}
        for tag in row['tags']:
            name = ' '.join(tag.split())
            key = name.casefold()
            if not key or key in GENERIC_TAGS:
                continue
            display = LABEL_ALIASES.get(key, name)
            options.setdefault(display.casefold(), display)
            tag_spellings.setdefault(display.casefold(), Counter())[name] += 1
        tag_options.append(options)

    labels = HDBSCAN(min_cluster_size=45, min_samples=8,
                     cluster_selection_method='leaf', copy=True).fit_predict(points)
    global_counts = Counter(key for options in tag_options for key in options)
    regions = []
    used = set()
    for group, count in Counter(labels).most_common():
        if group < 0:
            continue
        members = np.flatnonzero(labels == group)
        counts = Counter(key for index in members for key in tag_options[index])
        eligible = []
        for key, support in counts.items():
            coverage = support / count
            prevalence = (global_counts[key] + 50) / (len(rows) + 50)
            if support >= 12 and coverage >= .30 and coverage >= 2 * prevalence:
                eligible.append((key, coverage ** 1.6 / prevalence ** .65))
        ranked = sorted(eligible, key=lambda entry: (-entry[1], entry[0]))
        if not ranked:
            continue
        title = next((key for key, score in ranked if key not in used and score >= .70 * ranked[0][1]), None)
        if title is None:
            continue
        center = np.median(points[members], axis=0)
        # A matching game marks the neighborhood's center even if the median
        # lies between islands. Packaging moves the label with that game's island.
        matching = [index for index in members if title in tag_options[index]]
        anchor_index = matching[np.argmin(np.sum((points[matching] - center) ** 2, axis=1))]
        anchor = points[anchor_index]
        if any(np.hypot(anchor[0] - region['x'], anchor[1] - region['y']) < 155 for region in regions):
            continue
        regions.append({'label': tag_options[anchor_index][title], 'x': round(float(anchor[0]), 2),
                        'y': round(float(anchor[1]), 2), 'count': int(count),
                        'tags': [tag_spellings[key].most_common(1)[0][0] for key, _ in ranked[:3]]})
        used.add(title)
        if len(regions) >= 14:
            break
    return regions


def fit_overview(data):
    from scipy.sparse import csr_matrix
    from umap import UMAP

    rows = data['rows']
    indices, values, pointers = [], [], [0]
    for row in rows:
        indices.extend(row['keys'])
        values.extend(row['values'])
        pointers.append(len(indices))
    matrix = csr_matrix((np.asarray(values, dtype=np.float32), np.asarray(indices), np.asarray(pointers)),
                        shape=(len(rows), data['dimensions']))
    print(f"Embedding {matrix.shape[0]} games / {matrix.shape[1]} weighted factor features", flush=True)
    # A broader neighborhood preserves bridges between genres.
    points = UMAP(n_neighbors=50, min_dist=.15, spread=1.2, n_components=2,
                  metric='cosine', random_state=42, n_epochs=400, n_jobs=1,
                  low_memory=True, compatibility_layout=True, verbose=True).fit_transform(matrix)
    for axis, extent, offset in [(0, 2150, 225), (1, 1350, 225)]:
        lo, hi = np.quantile(points[:, axis], [.005, .995])
        points[:, axis] = np.clip((points[:, axis]-lo)/(hi-lo), -.05, 1.05)*extent+offset

    return {
        'positions': {row['id']: [round(float(value), 2) for value in point] for row, point in zip(rows, points)},
        'method': 'Cosine UMAP over six IDF-weighted gameplay feature blocks with evidence scaling; runtime weight changes relax an approximate neighbor graph',
        'modelVersion': data['modelVersion'],
        'parameters': {'n_neighbors': 50, 'min_dist': .15, 'spread': 1.2, 'random_state': 42, 'n_epochs': 400},
        'factors': data['weights'], 'count': len(rows),
        'builtAt': datetime.now(timezone.utc).isoformat(),
    }


def main():
    source, output = sys.argv[1:3]
    with open(source) as handle:
        data = json.load(handle)
    if '--relabel' in sys.argv:
        with open(output) as handle:
            result = json.load(handle)
    else:
        result = fit_overview(data)
    # Use the exact coordinates that ship for both a fresh fit and --relabel.
    rows = data['rows']
    points = np.asarray([result['positions'][row['id']] for row in rows])
    result['regions'] = label_neighborhoods(rows, points)
    with open(output, 'w') as handle:
        json.dump(result, handle, separators=(',', ':'))
    print(f"Saved {len(rows)} semantic positions and {len(result['regions'])} region labels", flush=True)


if __name__ == '__main__':
    main()
