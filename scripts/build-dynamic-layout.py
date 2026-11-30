#!/usr/bin/env python3
"""Build a bounded, multi-factor sparse graph for the browser's global map reflow.

Inputs are the exact six browser-model blocks exported by build-layout.mjs and
its UMAP positions. This does not invent genre positions or change ranking.
Each factor contributes candidate edges, independently of the default weights.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
from datetime import datetime, timezone

import numpy as np
from scipy.sparse import csr_matrix
from scipy.linalg import orthogonal_procrustes
from sklearn.decomposition import TruncatedSVD
from pynndescent import NNDescent

FACTORS = ['gameplay', 'combat', 'exploration', 'story', 'atmosphere', 'challenge']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--features', default='.cache/layout-features.json')
    parser.add_argument('--layout', default='dist/data/layout.json')
    parser.add_argument('--output', default='dist/data/dynamic-layout.bin')
    parser.add_argument('--neighbors', type=int, default=4)
    parser.add_argument('--default-neighbors', type=int, default=8)
    parser.add_argument('--part-bytes', type=int, default=8 * 1024 * 1024)
    parser.add_argument('--keep-binary', action='store_true', help='Retain the single binary for offline debugging; deployment uses the bounded parts')
    args = parser.parse_args()
    data = json.loads(Path(args.features).read_text())
    layout = json.loads(Path(args.layout).read_text())
    rows, dimensions = data['rows'], int(data['dimensions'])
    count, block_size = len(rows), dimensions // len(FACTORS)
    if count < 3 or dimensions % len(FACTORS):
        raise ValueError('Expected at least three rows of six equal-size factor blocks')
    if layout.get('modelVersion') != data['modelVersion']:
        raise ValueError('Overview and dynamic features must use the same similarity model')
    keys, values, pointers = [], [], [0]
    for row in rows:
        keys.extend(row['keys']); values.extend(row['values']); pointers.append(len(keys))
    matrix = csr_matrix((np.asarray(values, dtype=np.float32), np.asarray(keys, dtype=np.int32), np.asarray(pointers, dtype=np.int32)), shape=(count, dimensions))
    base = np.asarray([layout['positions'][row['id']] for row in rows], dtype='<f4')
    if not np.isfinite(base).all():
        raise ValueError('Nonfinite base positions')
    masks = np.zeros(count, dtype=np.uint8)
    blocks, candidates, anchors = [], [], []
    base_center = base.mean(axis=0)
    centered_base = base - base_center

    def neighbors_for(block, wanted, name, valid=None, rerank_by_evidence=False):
        valid = np.arange(count, dtype=np.int32) if valid is None else valid
        if len(valid) < 2:
            return np.empty(0, dtype=np.uint64)
        n_neighbors = min(max(wanted + 1, 12), len(valid))
        print(f'Indexing {name}: {len(valid):,} games; retaining {wanted} neighbors each', flush=True)
        # A bounded candidate graph is refined offline, never all-pairs in a browser.
        search = NNDescent(block[valid], metric='cosine', n_neighbors=n_neighbors,
                           n_trees=6, n_iters=7, max_candidates=30,
                           random_state=42, n_jobs=int(os.environ.get('NUMBA_NUM_THREADS', '2')),
                           low_memory=True, verbose=False)
        graph, distances = search.neighbor_graph
        if rerank_by_evidence:
            # A cosine shortlist finds the right directions. Within that list,
            # the candidate's block norm restores the evidence-sensitive dot order.
            strengths = np.sqrt(np.asarray(block.multiply(block).sum(axis=1)).ravel())[valid]
            dots = np.where(graph >= 0, (1 - distances) * strengths[np.maximum(graph, 0)], -np.inf)
            graph = np.take_along_axis(graph, np.argsort(-dots, axis=1, kind='stable'), axis=1)
        starts, ends = [], []
        for local, row in enumerate(graph):
            source = int(valid[local]); kept = 0
            for neighbor in row:
                if neighbor < 0:
                    continue
                target = int(valid[neighbor])
                if target == source:
                    continue
                starts.append(min(source, target)); ends.append(max(source, target)); kept += 1
                if kept >= wanted:
                    break
        return np.asarray(starts, dtype=np.uint64) * count + np.asarray(ends, dtype=np.uint64)

    total_weight = sum(data['weights'].values())
    for f, name in enumerate(FACTORS):
        default_scale = np.sqrt(data['weights'][name] / total_weight)
        block = (matrix[:, f * block_size:(f + 1) * block_size] / default_scale).tocsr()
        known = np.diff(block.indptr) > 0
        masks[known] |= np.uint8(1 << f)
        blocks.append(block)
        valid = np.flatnonzero(known)
        candidates.append(neighbors_for(block, args.neighbors, name, valid, rerank_by_evidence=True))
        # Aligned data-derived projections provide global anchors for changed weights.
        # Subtracting the default anchor mix in the worker preserves the UMAP overview.
        components = min(3, min(block.shape) - 1)
        if components >= 2 and len(valid) >= 3:
            projected = TruncatedSVD(n_components=components, random_state=42).fit_transform(block).astype(np.float64)
            projected = projected[:, -2:]
            projected -= projected[known].mean(axis=0)
            scales = np.maximum(projected[known].std(axis=0), 1e-5)
            projected /= scales
            rotation, _ = orthogonal_procrustes(projected[known], centered_base[known])
            projected = projected @ rotation
            projected *= np.linalg.norm(centered_base[known]) / max(np.linalg.norm(projected[known]), 1e-5)
            projected[~known] = 0
            # Extreme metadata outliers cannot drag the visible map to infinity.
            projected = np.clip(projected, -2400, 2400)
        else:
            projected = centered_base.copy()
        anchors.append(np.asarray(projected, dtype='<f4'))
    candidates.append(neighbors_for(matrix, args.default_neighbors, 'default weighted representation'))
    codes = np.unique(np.concatenate(candidates))
    left = (codes // count).astype('<u4'); right = (codes % count).astype('<u4')
    edge_count = len(left)
    print(f'Computing six evidence-weighted block scores for {edge_count:,} undirected candidate edges', flush=True)
    similarities = np.zeros((edge_count, len(FACTORS)), dtype=np.uint8)
    # Batch sparse elementwise products avoid a dense N-by-N similarity matrix.
    for f, block in enumerate(blocks):
        for start in range(0, edge_count, 50000):
            end = min(start + 50000, edge_count)
            similarity = np.asarray(block[left[start:end]].multiply(block[right[start:end]]).sum(axis=1)).ravel()
            similarities[start:end, f] = np.round(np.clip(similarity, 0, 1) * 255).astype(np.uint8)
    arrays = {'base': base, 'anchors': np.stack(anchors, axis=1).astype('<f4'),
              'masks': masks, 'left': left, 'right': right, 'similarities': similarities}
    offsets, payloads, size = {}, [], 0
    for key, array in arrays.items():
        padding = (-size) % 4
        if padding:
            payloads.append(bytes(padding)); size += padding
        blob = array.tobytes(order='C')
        offsets[key] = {'offset': size, 'bytes': len(blob)}
        payloads.append(blob); size += len(blob)
    header = {'version': 1, 'count': count, 'edges': edge_count, 'factors': FACTORS,
              'modelVersion': data['modelVersion'],
              'defaultWeights': data['weights'], 'arrays': offsets,
              'idsHash': hashlib.sha256('\n'.join(row['id'] for row in rows).encode()).hexdigest(),
              'method': 'Union of per-factor and default cosine shortlists; evidence-weighted edges; aligned factor SVD anchors; weighted sparse graph relaxation',
              'parameters': {'neighborsPerFactor': args.neighbors, 'defaultNeighbors': args.default_neighbors, 'seed': 42, 'passes': 28},
              'builtAt': datetime.now(timezone.utc).isoformat()}
    encoded = json.dumps(header, separators=(',', ':')).encode()
    encoded += b' ' * ((-len(encoded)) % 4)
    destination = Path(args.output); destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(b'WPDL' + struct.pack('<I', len(encoded)) + encoded + b''.join(payloads))
    total_bytes = destination.stat().st_size
    part_bytes = max(1024, min(args.part_bytes, 8 * 1024 * 1024))
    parts = []
    # Each deployed object stays below common static-hosting per-file limits.
    with destination.open('rb') as handle:
        offset = 0
        while chunk := handle.read(part_bytes):
            part = destination.with_name(f'{destination.stem}-{len(parts)}.bin')
            part.write_bytes(chunk)
            parts.append({'url': part.name, 'offset': offset, 'bytes': len(chunk), 'sha256': hashlib.sha256(chunk).hexdigest()})
            offset += len(chunk)
    # A smaller rebuild must not leave obsolete large chunks in the next upload.
    for obsolete in destination.parent.glob(f'{destination.stem}-*.bin'):
        if obsolete.name not in {part['url'] for part in parts}:
            obsolete.unlink()
    meta = {**header, 'format': 'waypoint-dynamic-parts-v1', 'binaryBytes': total_bytes,
            'totalBytes': total_bytes, 'parts': parts}
    destination.with_suffix('.json').write_text(json.dumps(meta, separators=(',', ':')))
    if not args.keep_binary:
        destination.unlink()
    print(f'Saved {destination.with_suffix(".json")}: {count:,} games / {edge_count:,} edges / {total_bytes / 1e6:.2f} MB in {len(parts)} parts', flush=True)


if __name__ == '__main__':
    main()
