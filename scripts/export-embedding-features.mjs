/** Export immutable catalog evidence for the offline similarity embedding build. */
import { createHash } from 'node:crypto';
import { writeFile } from 'node:fs/promises';
import { parseArgs } from 'node:util';
import { EMBEDDING_TEXT_VERSION, FACTORS, prepareGames } from '../dist/similarity.js';
import { productDescription } from '../dist/gameplay-profiles.js';
import { readCatalogBytes } from './catalog-source.mjs';
import { applyIdentityReview } from './identity-review.mjs';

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

const {values} = parseArgs({options:{output:{type:'string'}}});
if (!values.output) throw Error('Usage: node scripts/export-embedding-features.mjs --output FEATURES.json');

const catalogBytes = readCatalogBytes();
const catalogSha256 = createHash('sha256').update(catalogBytes).digest('hex');
const source = JSON.parse(catalogBytes.toString('utf8'));
const games = prepareGames(applyIdentityReview(source.games ?? source).games);
const records = games.map(game => {
  const verified = game.source?.mechanicTagEvidence;
  const excerpts = Array.isArray(verified) ? verified.slice(0, 20).map(item => item.sourceExcerpt).filter(Boolean) : [];
  const sentences = clauses([productDescription(game), ...excerpts].filter(Boolean).join('\n'), game.name);
  return {id:game.id, texts:factorText(game,sentences,FACTORS)};
});

await writeFile(values.output, JSON.stringify({
  modelVersion:EMBEDDING_TEXT_VERSION, catalogSha256, factors:FACTORS, records,
}), {flag:'wx'});
console.log(`Exported ${records.length} games to ${values.output}`);
