const embeddingFactors = 6;
export const DEFAULT_EMBEDDING_WEIGHT = .60;

/** The shipped vectors are signed bytes, with an all-zero row for missing evidence. */
export function createEmbeddingIndex(values, count, dimensions) {
  if (!(values instanceof Int8Array) || !Number.isInteger(dimensions) || dimensions < 1 ||
      dimensions > 128 || values.length !== count * embeddingFactors * dimensions) {
    throw new Error('Invalid similarity embedding dimensions');
  }
  const inverseNorms = new Float32Array(count * embeddingFactors);
  for (let i = 0; i < inverseNorms.length; i++) {
    const start = i * dimensions, end = start + dimensions;
    let squared = 0;
    for (let j = start; j < end; j++) squared += values[j] * values[j];
    if (squared) inverseNorms[i] = 1 / Math.sqrt(squared);
  }
  return {values, inverseNorms, dimensions, count};
}

export function embeddingSimilarity(index, left, right, weights) {
  const {values, inverseNorms, dimensions} = index;
  const first = left * embeddingFactors, second = right * embeddingFactors;
  let massLeft = 0, massRight = 0, shared = false, score = 0;
  for (let factor = 0; factor < embeddingFactors; factor++) {
    const weight = weights[factor];
    if (!weight) continue;
    const a = first + factor, b = second + factor;
    const leftNorm = inverseNorms[a], rightNorm = inverseNorms[b];
    if (leftNorm) massLeft += weight;
    if (rightNorm) massRight += weight;
    if (!leftNorm || !rightNorm) continue;
    shared = true;
    const leftStart = a * dimensions, rightStart = b * dimensions;
    let dot = 0;
    for (let i = 0; i < dimensions; i++) dot += values[leftStart + i] * values[rightStart + i];
    score += weight * Math.max(0, Math.min(1, dot * leftNorm * rightNorm));
  }
  return shared ? score / Math.sqrt(massLeft * massRight) : null;
}

export function blendSimilarity(sparse, dense, weight = DEFAULT_EMBEDDING_WEIGHT) {
  return dense === null ? sparse : sparse + (dense - sparse) * weight;
}
