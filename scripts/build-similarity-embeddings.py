#!/usr/bin/env python3
"""Build the catalog's six offline, quantized TF-IDF/SVD embedding blocks."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer


DIMENSIONS = 32


def quantize(matrix):
    norms = np.linalg.norm(matrix, axis=-1, keepdims=True)
    unit_vectors = np.divide(matrix, norms, out=np.zeros_like(matrix), where=norms > 1e-7)
    return np.rint(np.clip(unit_vectors, -1, 1) * 127).astype(np.int8)


def build_vectors(records, factors):
    vectors = np.zeros((len(records), len(factors), DIMENSIONS), dtype=np.int8)
    for index, factor in enumerate(factors):
        known_indices = [i for i, row in enumerate(records) if row['texts'][index]]
        corpus = (records[i]['texts'][index] for i in known_indices)
        tfidf = TfidfVectorizer(
            ngram_range=(1, 2), min_df=2, max_df=.85, max_features=36_000,
            sublinear_tf=True, dtype=np.float32,
        )
        lexical = tfidf.fit_transform(corpus)
        reduction = TruncatedSVD(n_components=DIMENSIONS, n_iter=5, random_state=42)
        vectors[known_indices, index] = quantize(reduction.fit_transform(lexical))
        print(f'{factor}: {len(known_indices):,} texts, {lexical.shape[1]:,} terms', flush=True)
    return vectors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--features', type=Path, required=True)
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--descriptor', type=Path, required=True)
    args = parser.parse_args()
    if args.binary.resolve() == args.descriptor.resolve():
        parser.error('Specify different output paths for the binary and descriptor.')
    if args.binary.exists() or args.descriptor.exists():
        parser.error('Specify new output paths. To replace a pack, build and verify it in a fresh directory first.')

    with args.features.open(encoding='utf-8') as source:
        features = json.load(source)
    records = features['records']
    factors = features['factors']
    raw = build_vectors(records, factors).tobytes(order='C')
    ids = '\n'.join(row['id'] for row in records).encode('utf-8')
    descriptor = {
        'format': 1,
        'count': len(records),
        'factors': factors,
        'dimensions': DIMENSIONS,
        'idsSha256': sha256(ids).hexdigest(),
        'sha256': sha256(raw).hexdigest(),
        'bytes': len(raw),
        'embeddingModel': 'TF-IDF',
        'projection': 'lsa32Int8',
        'sourceTextModel': features['modelVersion'],
        'catalogSha256': features['catalogSha256'],
    }
    with args.binary.open('xb') as target:
        target.write(raw)
    with args.descriptor.open('x', encoding='utf-8') as target:
        json.dump(descriptor, target, indent=2)
        target.write('\n')


if __name__ == '__main__':
    main()
