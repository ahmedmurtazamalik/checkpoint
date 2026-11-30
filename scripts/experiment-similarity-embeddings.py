#!/usr/bin/env python3
"""Generate a local BGE embedding per game factor and score the frozen pairs.

The quantized Qdrant ONNX export of BAAI/bge-small-en-v1.5 uses CLS pooling.
The experiment requires a local model snapshot, NumPy, ONNX Runtime and
Hugging Face tokenizers. It never downloads a model or sends any game text.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np


def unit_vectors(matrix):
    norms = np.linalg.norm(matrix, axis=-1, keepdims=True)
    return np.divide(matrix, norms, out=np.zeros_like(matrix), where=norms > 1e-7)


def quantize(vectors):
    return np.rint(np.clip(unit_vectors(vectors), -1, 1) * 127).astype(np.int8)


def write_pack(features, vectors, binary, descriptor, model, projection):
    if vectors.dtype != np.int8 or vectors.shape != (len(features['records']), len(features['factors']), 32):
        raise ValueError('Expected signed int8 vectors in game/factor/dimension order.')
    raw = vectors.tobytes(order='C')
    ids_hash = sha256('\n'.join(row['id'] for row in features['records']).encode('utf-8')).hexdigest()
    info = {'format': 1, 'count': len(features['records']), 'factors': features['factors'], 'dimensions': 32,
            'idsSha256': ids_hash, 'sha256': sha256(raw).hexdigest(), 'bytes': len(raw),
            'embeddingModel': model, 'projection': projection, 'sourceTextModel': features['modelVersion']}
    if features.get('catalogSha256'):
        info['catalogSha256'] = features['catalogSha256']
    with Path(binary).open('xb') as file:
        file.write(raw)
    with Path(descriptor).open('x', encoding='utf-8') as file:
        json.dump(info, file, indent=2)
        file.write('\n')


def encode(features, model, output, threads, batch_size, projection=None, descriptor=None):
    import onnxruntime as ort
    from tokenizers import Tokenizer

    model = Path(model)
    ort.disable_telemetry_events()
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    network = ort.InferenceSession(str(model / 'model_optimized.onnx'), sess_options=options, providers=['CPUExecutionProvider'])
    tokenizer = Tokenizer.from_file(str(model / 'tokenizer.json'))
    tokenizer.enable_truncation(max_length=128)
    tokenizer.enable_padding(pad_id=tokenizer.token_to_id('[PAD]'), pad_token='[PAD]')
    names = {field.name for field in network.get_inputs()}

    # Exact duplicate text shares the same forward pass, irrespective of game.
    positions = {}
    records = features['records']
    factors = features['factors']
    for row, record in enumerate(records):
        for factor, text in enumerate(record['texts']):
            if text:
                positions.setdefault(text, []).append((row, factor))
    if projection:
        with np.load(projection, allow_pickle=False) as frozen:
            means, bases = frozen['means'], frozen['bases']
            if frozen['factors'].tolist() != factors:
                raise ValueError('Frozen projection dimensions do not match the factor text.')
        vectors = np.zeros((len(records), len(factors), 32), dtype=np.int8)
    else:
        vectors = np.zeros((len(records), len(factors), 384), dtype=np.float32)
    print(f'Encoding {len(positions):,} unique factor texts', flush=True)
    ordered = sorted(positions, key=lambda s: (len(s), s))
    for start in range(0, len(ordered), batch_size):
        texts = ordered[start:start + batch_size]
        tokens = tokenizer.encode_batch(texts)
        inputs = {
            'input_ids': np.array([token.ids for token in tokens], dtype=np.int64),
            'attention_mask': np.array([token.attention_mask for token in tokens], dtype=np.int64),
            'token_type_ids': np.array([token.type_ids for token in tokens], dtype=np.int64),
        }
        hidden = network.run(['last_hidden_state'], {key: value for key, value in inputs.items() if key in names})[0]
        for text, vector in zip(texts, unit_vectors(hidden[:, 0]), strict=True):
            compressed = {}
            for row, factor in positions[text]:
                if projection:
                    if factor not in compressed:
                        compressed[factor] = quantize((vector - means[factor]) @ bases[factor])
                    vectors[row, factor] = compressed[factor]
                else:
                    vectors[row, factor] = vector
        if start and start % (batch_size * 40) == 0:
            print(f'Encoded {start:,} / {len(ordered):,} factor texts', flush=True)
    if projection:
        write_pack(features, vectors, output, descriptor, 'BAAI/bge-small-en-v1.5', 'pca32Int8')
    else:
        np.savez_compressed(output, ids=np.array([row['id'] for row in records]), vectors=vectors)


def score_pair(vectors, known, left, right, weights, floor=0.0):
    mask = known[left] & known[right]
    if not mask.any():
        return None
    comparisons = np.einsum('ij,ij->i', vectors[left], vectors[right])
    similarities = np.clip((comparisons - floor) / (1.0 - floor), 0.0, 1.0)
    scale = np.sqrt(weights[known[left]].sum() * weights[known[right]].sum())
    return float(weights[mask] @ similarities[mask] / scale)


def score(features, archive, output, freeze_projection=None):
    with np.load(archive, allow_pickle=False) as data:
        ids, raw = data['ids'].tolist(), data['vectors']
    if ids != [record['id'] for record in features['records']] or raw.shape[:2] != (len(ids), len(features['factors'])):
        raise ValueError('Embedding rows do not match the input snapshot.')
    index = {id_: i for i, id_ in enumerate(ids)}
    known = np.any(raw != 0, axis=-1)
    development_ids = {id_ for row in features['pairs'] if row['split'] == 'development' for id_ in (row['queryId'], row['candidateId'])}
    development = np.array([id_ in development_ids for id_ in ids], dtype=bool)
    centered = np.zeros_like(raw)
    compressed = np.zeros((*raw.shape[:2], 32), dtype=np.float32)
    retained = []
    means = []
    bases = []
    for f in range(raw.shape[1]):
        fit = development & known[:, f]
        if fit.sum() < 32:
            raise ValueError(f'Insufficient development text for factor {features["factors"][f]}')
        mean = raw[fit, f].mean(axis=0)
        axes = raw[fit, f] - mean
        eigenvalues, eigenvectors = np.linalg.eigh(axes.T @ axes)
        retained.append(float(eigenvalues[-32:].sum() / eigenvalues.sum()))
        means.append(mean)
        bases.append(eigenvectors[:, -32:])
        available = known[:, f]
        mapped = raw[available, f] - mean
        centered[available, f] = unit_vectors(mapped)
        compressed[available, f] = unit_vectors(mapped @ eigenvectors[:, -32:])
    # Signed 8-bit coordinates are sufficient for this 32-dimensional ablation.
    compressed = unit_vectors(np.rint(np.clip(compressed, -1, 1) * 127).astype(np.float32) / 127)
    weights = np.array([features['weights'][factor] for factor in features['factors']])
    scores = []
    for row in features['pairs']:
        left, right = index[row['queryId']], index[row['candidateId']]
        scores.append({key: row[key] for key in ('queryId', 'candidateId', 'split')} | {
            'raw': score_pair(raw, known, left, right, weights, floor=.35),
            'centered': score_pair(centered, known, left, right, weights),
            'pca32Int8': score_pair(compressed, known, left, right, weights),
        })
    report = {'weights': features['weights'], 'benchmarkId': features['benchmarkId'], 'textSourceModel': features['modelVersion'], 'known': known.sum(axis=0).tolist(), 'retainedVariance32': retained, 'scores': scores}
    if freeze_projection:
        with Path(freeze_projection).open('xb') as file:
            np.savez(file, means=np.stack(means), bases=np.stack(bases), factors=np.array(features['factors']))
    with Path(output).open('x', encoding='utf-8') as destination:
        json.dump(report, destination, ensure_ascii=False)
    print(f'Scored {len(scores)} pairs, {sum(s["raw"] is not None for s in scores)} share at least one nonempty factor')


def lsa(features, output, binary, descriptor):
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import TfidfVectorizer

    records = features['records']
    factors = features['factors']
    weights = np.array([features['weights'][factor] for factor in factors])
    vectors = np.zeros((len(records), len(factors), 32), dtype=np.int8)
    for index, factor in enumerate(factors):
        known_indices = [i for i, row in enumerate(records) if row['texts'][index]]
        corpus = (records[i]['texts'][index] for i in known_indices)
        tfidf = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_df=.85, max_features=36_000, sublinear_tf=True, dtype=np.float32)
        lexical = tfidf.fit_transform(corpus)
        reduction = TruncatedSVD(n_components=32, n_iter=5, random_state=42)
        vectors[known_indices, index] = quantize(reduction.fit_transform(lexical))
        print(f'{factor}: {len(known_indices):,} texts, {lexical.shape[1]:,} terms', flush=True)
    by_id = {row['id']: i for i, row in enumerate(records)}
    known = np.any(vectors != 0, axis=-1)
    mapped = unit_vectors(vectors.astype(np.float32))
    scores = [{**row, 'lsa32Int8': score_pair(mapped, known, by_id[row['queryId']], by_id[row['candidateId']], weights)} for row in features['pairs']]
    report = {'weights': features['weights'], 'benchmarkId': features['benchmarkId'], 'textSourceModel': features['modelVersion'],
              'representations': ['lsa32Int8'], 'known': known.sum(axis=0).tolist(), 'scores': scores}
    with Path(output).open('x', encoding='utf-8') as destination:
        json.dump(report, destination, ensure_ascii=False)
    if binary:
        write_pack(features, vectors, binary, descriptor, 'TF-IDF', 'lsa32Int8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    generate = sub.add_parser('encode')
    generate.add_argument('--features', required=True)
    generate.add_argument('--model', required=True)
    generate.add_argument('--output', required=True)
    generate.add_argument('--threads', type=int, default=3)
    generate.add_argument('--batch-size', type=int, default=32)
    generate.add_argument('--projection')
    generate.add_argument('--descriptor')
    compare = sub.add_parser('score')
    compare.add_argument('--features', required=True)
    compare.add_argument('--vectors', required=True)
    compare.add_argument('--output', required=True)
    compare.add_argument('--freeze-projection')
    latent = sub.add_parser('lsa')
    latent.add_argument('--features', required=True)
    latent.add_argument('--output', required=True)
    latent.add_argument('--binary')
    latent.add_argument('--descriptor')
    args = parser.parse_args()
    with Path(args.features).open(encoding='utf-8') as source:
        features = json.load(source)
    if args.command == 'encode':
        if bool(args.projection) != bool(args.descriptor):
            parser.error('Specify both --projection and --descriptor to encode packed int8 vectors.')
        encode(features, args.model, args.output, args.threads, args.batch_size, args.projection, args.descriptor)
    elif args.command == 'score':
        score(features, args.vectors, args.output, args.freeze_projection)
    else:
        if bool(args.binary) != bool(args.descriptor):
            parser.error('Specify both --binary and --descriptor to emit packed int8 vectors.')
        lsa(features, args.output, args.binary, args.descriptor)


if __name__ == '__main__':
    main()
