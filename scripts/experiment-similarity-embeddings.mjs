/** Export factor text and compare offline BGE embeddings with a sparse scorer. */
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { parseArgs } from 'node:util';
import { pathToFileURL } from 'node:url';
import { readCatalogBytes } from './catalog-source.mjs';
import { applyIdentityReview } from './identity-review.mjs';
import { evaluateJudgedPairs } from './evaluate-judged-similarity.mjs';

const FACET_CUES = {
  gameplay: /\b(?:play(?:er|ers|ing)?|control|build|craft|gather|race|drive|collect|surviv\w*|manage|farm\w*|solve|platform\w*|train|mission\w*|quest\w*|round\w*|objectives?|puzzles?)\b/gi,
  combat: /\b(?:combat|battl\w*|attack\w*|weapon\w*|enemy|enemies|sword\w*|gun\w*|shoot\w*|parry|fight\w*|squad\w*)\b/gi,
  exploration: /\b(?:explor\w*|trav[ei]l\w*|travers\w*|roam\w*|discover\w*|secret\w*|dungeons?|open.world|interconnect\w*|levels?|regions?|maps?|backtrack\w*)\b/gi,
  story: /\b(?:story|narrativ\w*|plot|dialog(?:ue)?|choices?|character\w*|endings?|conversations?|relationship\w*|episodes?|quest\w*|chapters?)\b/gi,
  atmosphere: /\b(?:atmospher\w*|pixel.art|hand.drawn|visual\w*|soundtrack|music|comedy|satir\w*|surreal|whimsical|bleak|dystopian|cozy|horror|cyberpunk|fantasy|science.fiction|landscape\w*|set in)\b/gi,
  challenge: /\b(?:challeng\w*|difficult\w*|hardcore|relax\w*|unforgiving|punishing|permadeath|strateg\w*|timed|time.limit|learn\w*|master\w*|puzzl\w*|risk\w*|surviv\w*|planning|competitive|precision)\b/gi,
};
// Dodging and counters are combat evidence only near a direct combat reference.
// Dodgeball, including hyphenated and spaced forms, is a sport cue.
const COMBAT_MOVE = /(?<![\p{L}\p{M}\p{N}_])(?:dodg(?:e[ds]?|ing)(?![\p{Zs}\p{Pd}]*balls?(?![\p{L}\p{M}\p{N}_]))|counter(?:s|ed|ing)?)(?![\p{L}\p{M}\p{N}_])/giu;
const COMBAT_CONTEXT = /(?<![\p{L}\p{M}\p{N}_])(?:combat|attacks?|strikes?|projectiles?|bullets?|blows?|fighting)(?![\p{L}\p{M}\p{N}_])/iu;
const DISCARD = /\b(?:copyright|trademark|all rights reserved|wishlist|follow us|join our discord|system requirements|steam early access|register now|compared (?:to|with)|inspired by|unlike|without|does not|doesn.t|do not|not a|previous games?|predecessor|sequel to)\b/i;
const GENERIC = new Set(['action', 'adventure', 'rpg', 'strategy', 'simulation', 'casual', 'indie', 'singleplayer', 'single player', 'multiplayer', '2d', '3d', 'classic', 'great soundtrack', 'early access', 'free to play', 'steam achievements', 'controller']);

function cleanText(value) {
  return String(value ?? '').replace(/<[^>]*>/g, ' ').replace(/&(?:nbsp|amp|lt|gt|quot|apos|#\d+);/gi, ' ')
    .replace(/https?:\/\/\S+/gi, ' ').replace(/[\t ]+/g, ' ').trim();
}
function clauses(value, title) {
  let content = cleanText(value).slice(0, 6500);
  const literal = cleanText(title).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  if (literal && literal.length >= 4) content = content.replace(new RegExp(`(?<![\\p{L}\\p{N}])${literal}(?![\\p{L}\\p{N}])`, 'giu'), 'the game');
  return (content.match(/[^.!?;\n]+[.!?;]?/g) || []).map(s => s.trim())
    .filter(s => s.length >= 28 && s.length <= 340 && !DISCARD.test(s));
}
function cueCount(sentence, factor) {
  const hits = new Set([...sentence.matchAll(FACET_CUES[factor])].map(m => m[0].toLowerCase()));
  if (factor === 'combat') {
    for (const move of sentence.matchAll(COMBAT_MOVE)) {
      const nearby = sentence.slice(Math.max(0, move.index - 48), move.index + move[0].length + 48);
      if (COMBAT_CONTEXT.test(nearby)) hits.add(move[0].toLowerCase());
    }
  }
  return hits.size;
}
function factorText(game, sentences, factors) {
  return factors.map(factor => {
    const terms = (game._terms?.[factor] || []).filter(t => !GENERIC.has(t.key.replace(/^[^:]*:/, '')))
      .sort((a,b) => b.value - a.value || a.key.localeCompare(b.key)).slice(0, 9)
      .map(t => cleanText(t.label)).filter(Boolean);
    const relevant = sentences.map((s, order) => ({s, order, hits:cueCount(s, factor)}))
      .filter(entry => entry.hits > 0)
      .sort((a,b) => b.hits - a.hits || a.order-b.order).slice(0, 2).map(entry => entry.s);
    if (!terms.length && !relevant.length) return null;
    return [terms.length ? terms.join(', ') + '.' : '', ...relevant].filter(Boolean).join(' ');
  });
}

function readJSON(filename) {
  return JSON.parse(fs.readFileSync(filename, 'utf8'));
}

async function prepare(options) {
  const model = await import(options.model ? pathToFileURL(path.resolve(options.model)).href : new URL('../dist/similarity.js',import.meta.url).href);
  const pool = options.pool ? readJSON(options.pool) : {id:null,queries:[]};
  const catalogBytes = readCatalogBytes();
  const catalogSha256 = createHash('sha256').update(catalogBytes).digest('hex');
  const source = JSON.parse(catalogBytes.toString('utf8'));
  const games = applyIdentityReview(source.games ?? source).games;
  await model.prepareGames(games);
  const byId = new Map(games.map(game => [game.id, game]));
  const local = new Set(pool.queries.flatMap(q => [q.queryId, ...q.candidates.map(c => c.id)]));
  if ([...local].some(id => !byId.has(id))) throw Error('Benchmark contains a game absent from the catalog.');
  const selected = options['all-catalog'] ? games : [...local].map(id => byId.get(id));
  const records = selected.map(game => {
    const verified = game.source?.mechanicTagEvidence;
    const excerpts = Array.isArray(verified) ? verified.slice(0, 20).map(item => item.sourceExcerpt).filter(Boolean) : [];
    const sentences = clauses([game.description, ...excerpts].filter(Boolean).join('\n'), game.name);
    return {id:game.id, texts:factorText(game,sentences,model.FACTORS)};
  });
  const pairs = pool.queries.flatMap(q => q.candidates.map(c => ({queryId:q.queryId,candidateId:c.id,split:q.split})));
  const exported = {benchmarkId:pool.id,modelVersion:model.MODEL_VERSION,catalogSha256,factors:model.FACTORS,weights:model.DEFAULT_WEIGHTS,records,pairs};
  fs.writeFileSync(options.output, JSON.stringify(exported), {flag:'wx'});
  console.log(`${records.length} games, ${records.flatMap(record => record.texts).filter(Boolean).length} factor texts, ${pairs.length} benchmark pairs`);
}

const pairKey = row => JSON.stringify([row.queryId, row.candidateId]);
const blendWeight = [0.12, 0.25, 0.4, 0.6, 1];
const representations = ['pca32Int8', 'centered', 'raw'];
const objective = metrics => (metrics.human.score.ndcgAt3 + metrics.human.score.pairwiseConcordance) / 2;

function evaluate(options) {
  const embedding = readJSON(options.embeddings);
  const judgments = fs.readFileSync(options.judged, 'utf8').trim().split('\n').map(line => JSON.parse(line));
  const maps = new Map(embedding.scores.map(score => [pairKey(score), score]));
  if (maps.size !== embedding.scores.length) throw Error('Duplicate embedding scores.');
  for (const row of judgments) {
    if (maps.get(pairKey(row))?.split !== row.split) throw Error('Embedding scores and judgments refer to different pools.');
  }
  const blend = (variant, split) => judgments.filter(r => r.split === split).map(row => {
    const signal = maps.get(pairKey(row))[variant.representation];
    if (!variant.alpha || !Number.isFinite(signal) || row.rating === 'unknown') return row;
    const mix = value => (1 - variant.alpha) * value + variant.alpha * signal;
    return {...row, score:mix(row.score), similarity:mix(row.similarity)};
  });
  const measure = (variant, split) => evaluateJudgedPairs(blend(variant,split), [split])[split];
  const baseline = {representation:null,alpha:0};
  const development = [{variant:baseline, metrics:measure(baseline,'development')}];
  for (const representation of embedding.representations ?? representations) for (const alpha of blendWeight) {
    const variant = {representation,alpha};
    development.push({variant,metrics:measure(variant,'development')});
  }
  // The baseline is eligible, small apparent gains need not pay a runtime cost,
  // and the Google source remains a separate readout rather than a tuning label.
  const start = objective(development[0].metrics);
  const best = development.slice(1).sort((a,b) => objective(b.metrics)-objective(a.metrics) || a.variant.alpha-b.variant.alpha)[0];
  const chosen = objective(best.metrics) >= start + .01 ? best.variant : baseline;
  const frozen = {benchmarkId:embedding.benchmarkId, chosen, bestEmbedding:best.variant, developmentObjective:'equal weight human nDCG@3 and human pairwise concordance, minimum 0.01 improvement', development};
  // Materialize the choice before reading held-out outcomes.
  fs.writeFileSync(options.freeze, JSON.stringify(frozen,null,2)+'\n', {flag:'wx'});
  const heldOut = options['development-only'] ? undefined : {
    baseline:measure(baseline,'evaluation'),
    selected:measure(chosen,'evaluation'),
    bestEmbedding:measure(best.variant,'evaluation'),
  };
  fs.writeFileSync(options.output, JSON.stringify({...frozen,heldOut},null,2)+'\n', {flag:'wx'});
  console.log(JSON.stringify({chosen,bestEmbedding:best.variant,developmentScore:[start,objective(best.metrics)], output:options.output}));
}

const {values} = parseArgs({options:{pool:{type:'string'}, model:{type:'string'}, output:{type:'string'}, 'all-catalog':{type:'boolean'}, judged:{type:'string'}, embeddings:{type:'string'}, freeze:{type:'string'}, 'development-only':{type:'boolean'}}});
if ((values.pool || values['all-catalog']) && values.output && !values.embeddings) await prepare(values);
else if (values.judged && values.embeddings && values.freeze && values.output) evaluate(values);
else throw Error(`Usage:
  node scripts/experiment-similarity-embeddings.mjs --output FEATURES.json [--model SCORER.mjs] [--pool POOL.json] [--all-catalog]
  node scripts/experiment-similarity-embeddings.mjs --judged PAIRS.jsonl --embeddings BGE-PAIR-SCORES.json --freeze CHOICE.json --output REPORT.json [--development-only]`);
