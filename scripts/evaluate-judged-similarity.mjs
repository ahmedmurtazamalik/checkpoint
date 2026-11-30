/** Score a frozen, locally judged candidate pool without publishing annotations. */
import {readFile,writeFile} from 'node:fs/promises';
import {parseArgs} from 'node:util';
import {pathToFileURL} from 'node:url';
import {readCatalog} from './catalog-source.mjs';
import {applyIdentityReview} from './identity-review.mjs';
import {loadGameEmbeddings} from './game-embeddings.mjs';

const defaultPool = new URL('../artifacts/similarity-benchmark/candidate-pool.json', import.meta.url);
const defaultModel = new URL('../dist/similarity.js', import.meta.url);
const splits = ['development', 'evaluation'];
const sources = ['human', 'google_search_ai_overview'];
const relevance = new Map([['poor', 0], ['somewhat', 1], ['strong', 2]]);
const scoreFields = ['similarity', 'score'];
const sameScore = (a, b) => Math.abs(a - b) <= 1e-12;
const gain = rating => 2 ** relevance.get(rating) - 1;
const discount = position => 1 / Math.log2(position + 2);
const byQuery = (map, id) => {
  if (!map.has(id)) map.set(id, []);
  return map.get(id);
};

function benchmarkRows(pool, response, split) {
  if (!pool?.id || !Array.isArray(pool.queries) || response?.schemaVersion !== 1 ||
      pool.id !== response.benchmarkId || !Array.isArray(response.responses)) {
    throw new Error('Response export does not match the candidate pool.');
  }
  const queries = new Map();
  for (const query of pool.queries) {
    if (typeof query.queryId !== 'string' || queries.has(query.queryId) || !splits.includes(query.split) ||
        !Array.isArray(query.candidates) || !query.candidates.length) {
      throw new Error('Candidate pool contains an invalid or duplicate query.');
    }
    const candidates = new Set();
    for (const candidate of query.candidates) {
      if (typeof candidate.id !== 'string' || candidate.id === query.queryId || candidates.has(candidate.id)) {
        throw new Error(`Invalid or duplicate candidate in ${query.queryId}.`);
      }
      candidates.add(candidate.id);
    }
    queries.set(query.queryId, {split:query.split, candidates});
  }
  const rows = [];
  const seenQueries = new Set();
  const skipped = {development:0, evaluation:0};
  for (const entry of response.responses) {
    const query = queries.get(entry.queryId);
    if (!query || seenQueries.has(entry.queryId) || !Array.isArray(entry.ratings) || typeof entry.skipped !== 'boolean') {
      throw new Error('Response export contains an invalid or duplicate query.');
    }
    seenQueries.add(entry.queryId);
    const seenCandidates = new Set();
    for (const {candidateId, rating, source = 'human'} of entry.ratings) {
      if (!query.candidates.has(candidateId) || seenCandidates.has(candidateId) ||
          !sources.includes(source) || !(relevance.has(rating) || rating === 'unknown')) {
        throw new Error(`Invalid or duplicate rating in ${entry.queryId}.`);
      }
      seenCandidates.add(candidateId);
      if (!entry.skipped && (split === 'all' || split === query.split)) {
        rows.push({queryId:entry.queryId, candidateId, split:query.split, source, rating});
      }
    }
    if (entry.skipped) skipped[query.split]++;
  }
  return {rows, skipped, queries};
}

function discountedGain(ordered, limit) {
  let value = 0;
  for (let index = 0; index < limit; index++) value += gain(ordered[index].rating) * discount(index);
  return value;
}

function expectedDiscountedGain(ordered, field, limit) {
  // Give exact ties the gain expected if their order is chosen at random.
  // Weak models should not benefit from arbitrary candidate IDs or slate order.
  let value = 0;
  for (let start = 0; start < limit;) {
    let end = start + 1;
    let gainSum = gain(ordered[start].rating);
    while (end < ordered.length && sameScore(ordered[start][field], ordered[end][field])) {
      gainSum += gain(ordered[end++].rating);
    }
    const averageGain = gainSum / (end - start);
    for (let index = start; index < Math.min(end, limit); index++) value += averageGain * discount(index);
    start = end;
  }
  return value;
}

function scoreSlates(slates, field) {
  let pairCount = 0, ties = 0, agreement = 0;
  let informativeSlates = 0, ndcg = 0, ndcg3 = 0, macroAgreement = 0;
  for (const judgments of slates.values()) {
    let localCount = 0, localAgreement = 0;
    for (let i = 0; i < judgments.length; i++) {
      for (let j = i + 1; j < judgments.length; j++) {
        const [a, b] = [judgments[i], judgments[j]];
        const preference = relevance.get(a.rating) - relevance.get(b.rating);
        if (!preference) continue;
        localCount++;
        if (sameScore(a[field], b[field])) {
          ties++;
          localAgreement += .5;
        } else if ((a[field] - b[field]) * preference > 0) {
          localAgreement++;
        }
      }
    }
    // A slate with one grade has no judged ranking preference.
    if (!localCount) continue;
    informativeSlates++;
    pairCount += localCount;
    agreement += localAgreement;
    macroAgreement += localAgreement / localCount;
    const predicted = [...judgments].sort((a, b) => b[field] - a[field]);
    const ideal = [...judgments].sort((a, b) => relevance.get(b.rating) - relevance.get(a.rating));
    const top = Math.min(3, judgments.length);
    ndcg += expectedDiscountedGain(predicted, field, judgments.length) / discountedGain(ideal, judgments.length);
    ndcg3 += expectedDiscountedGain(predicted, field, top) / discountedGain(ideal, top);
  }
  return {
    informativeSlates,
    pairCount,
    scoreTies:ties,
    pairwiseConcordance:pairCount ? agreement / pairCount : null,
    meanSlateConcordance:informativeSlates ? macroAgreement / informativeSlates : null,
    ndcg:informativeSlates ? ndcg / informativeSlates : null,
    ndcgAt3:informativeSlates ? ndcg3 / informativeSlates : null,
  };
}

/** Evaluate fixed, already-scored pairs, separately by judge source and split. */
export function evaluateJudgedPairs(rows, selectedSplits = splits) {
  return Object.fromEntries(selectedSplits.map(split => [split, Object.fromEntries(sources.map(source => {
    const subset = rows.filter(row => row.split === split && row.source === source);
    const labels = {strong:0, somewhat:0, poor:0, unknown:0};
    const slates = new Map();
    for (const row of subset) {
      labels[row.rating]++;
      if (!relevance.has(row.rating)) continue;
      if (!scoreFields.every(field => Number.isFinite(row[field]))) {
        throw new Error(`Non-finite score for ${row.queryId} / ${row.candidateId}.`);
      }
      byQuery(slates, row.queryId).push(row);
    }
    return [source, {
      labels,
      ratedQueries:slates.size,
      judgments:subset.length - labels.unknown,
      ...Object.fromEntries(scoreFields.map(field => [field, scoreSlates(slates, field)])),
    }];
  }))]));
}

const usage = `Usage: node scripts/evaluate-judged-similarity.mjs --responses PATH [options]
  --pool PATH            Frozen candidate pool JSON. Defaults to the local benchmark artifact.
  --model PATH           JS model exporting prepareGames and scoreGames. Defaults to dist/similarity.js.
  --sparse-only          Omit dense embeddings for an ablation.
  --embeddings-dir PATH  Test alternate precomputed similarity-embeddings files.
  --embedding-weight N   Override the dense blend between 0 and 1.
  --split NAME           development (default), evaluation, or all.
  --scores PATH          Write per-pair scores and label source as JSONL to a new local file.
  --help                 Show this message.

Scores every judged candidate in the fixed pool. Unknown, skipped, and unjudged pairs
are excluded. Subsets are by original judge source and split. Only comparisons with
different grades contribute to concordance. nDCG uses gains 0, 1, 3 and excludes slates
with no usable ranking preference. This does not measure full-catalog retrieval recall.
`;

async function run() {
  const {values} = parseArgs({options:{
    responses:{type:'string'}, pool:{type:'string'}, model:{type:'string'},
    split:{type:'string',default:'development'}, scores:{type:'string'}, help:{type:'boolean'},
    'sparse-only':{type:'boolean'}, 'embeddings-dir':{type:'string'}, 'embedding-weight':{type:'string'},
  }});
  if (values.help) return process.stdout.write(usage);
  if (!values.responses || !(values.split === 'all' || splits.includes(values.split))) {
    throw new Error(usage.trim());
  }
  const [pool, response, model] = await Promise.all([
    readFile(values.pool ?? defaultPool, 'utf8').then(JSON.parse),
    readFile(values.responses, 'utf8').then(JSON.parse),
    import(values.model ? pathToFileURL(values.model).href : defaultModel.href),
  ]);
  if (typeof model.prepareGames !== 'function' || typeof model.scoreGames !== 'function') {
    throw new Error('The model module must export prepareGames and scoreGames.');
  }
  const {rows, skipped, queries} = benchmarkRows(pool, response, values.split);
  const source = readCatalog();
  const catalog = applyIdentityReview(Array.isArray(source) ? source : source.games).games;
  const embeddingAsset = values['sparse-only'] || (values.model && !values['embeddings-dir'])
    ? null : loadGameEmbeddings(catalog, values['embeddings-dir']);
  if (values['embeddings-dir'] && !embeddingAsset) throw new Error('No embedding asset found in the requested directory.');
  const blend = values['embedding-weight'] === undefined ? undefined : Number(values['embedding-weight']);
  if (blend !== undefined && (!Number.isFinite(blend) || blend < 0 || blend > 1)) throw new Error('Embedding weight must be between 0 and 1.');
  const games = await model.prepareGames(catalog,{embeddings:embeddingAsset?.index,embeddingWeight:blend}) ?? catalog;
  const byId = new Map(games.map(game => [game.id, game]));
  for (const row of rows) {
    const query = byId.get(row.queryId), candidate = byId.get(row.candidateId);
    if (!query || !candidate) throw new Error(`Catalog game is missing for ${row.queryId} / ${row.candidateId}.`);
    if (!relevance.has(row.rating)) continue;
    const {score, similarity} = model.scoreGames(query, candidate);
    Object.assign(row, {score, similarity});
  }
  const selectedSplits = values.split === 'all' ? splits : [values.split];
  const metrics = evaluateJudgedPairs(rows, selectedSplits);
  const report = {
    benchmark:pool.id,
    model:model.MODEL_VERSION ?? values.model ?? 'current',
    embeddings:embeddingAsset?.metadata.projection??null,
    scope:'fixed judged candidate pool',
    splitCounts:Object.fromEntries(selectedSplits.map(split => [split, {
      queries:[...queries.values()].filter(query => query.split === split).length,
      skipped:skipped[split],
    }])),
    metrics,
  };
  if (values.scores) {
    const jsonl = rows.map(row => JSON.stringify(row)).join('\n');
    await writeFile(values.scores, jsonl && `${jsonl}\n`, {flag:'wx'});
  }
  console.log(JSON.stringify(report, null, 2));
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try { await run(); }
  catch (error) { console.error(error.message); process.exitCode = 1; }
}
