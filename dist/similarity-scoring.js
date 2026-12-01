/** Evidence and ranking rules shared by the reference model and packed worker. */
const genericTags = new Set([
  'action','adventure','rpg','strategy','simulation','casual','indie','singleplayer',
  'multiplayer','2d','3d','great soundtrack','early access','free to play','combat',
]);

// Related descriptions can still contribute to their factors, but their
// overlap is one piece of evidence rather than several independent facts.
const relatedTags = new Map();
for (const [family, strength, terms] of [
  ['world openness', .50, ['open world','sandbox','exploration','nonlinear','non linear']],
  ['humor', .50, ['comedy','funny','dark humor','dark comedy','satire','memes']],
  ['narrative focus', .70, ['story rich','narrative','narration','story driven campaign']],
  ['camera', .45, ['first person','third person','top down','isometric','side scroller','side scrolling']],
  ['visual style', .55, ['cartoon','cartoony','pixel art','pixel graphics','hand drawn']],
  ['player modes', .50, ['co op','local co op','online co op','local multiplayer','online multiplayer']],
  ['racing simulation', 1, ['racing sim','automobile sim','simulation handling']],
  ['turn based battles', 1, ['turn based combat','turn based tactics','turn based battles']],
  ['mission structure', .85, ['mission driven progression','mission based progression','mission based campaign']],
  ['run structure', 1, ['short repeated runs','roguelike','roguelite','action roguelike','traditional roguelike','roguelike deckbuilder']],
  ['metroidvania structure', 1, ['metroidvania','revisiting areas with new abilities','interconnected regions']],
  ['deck construction', 1, ['deckbuilding','designing a deck']],
  ['melee combinations', 1, ['beat em up','hack and slash','character action game','spectacle fighter','melee combos and move chains']],
  ['precision traversal', 1, ['precision platformer','precise jumps and traversal']],
  ['skating', 1, ['skateboarding','inline skating','skating tricks and lines']],
]) for (const term of terms) relatedTags.set(term, {family, strength});

export function similarityEvidence(key) {
  const separator = key.indexOf(':');
  const type = key.slice(0, separator), term = key.slice(separator + 1);
  if (type === 'cue') return {family:term, strength:.28};
  if (type !== 'tag' && type !== 'profile') return {family:key, strength:0};
  if (relatedTags.has(term)) return relatedTags.get(term);
  return {family:term, strength:type === 'profile' ? .80 : genericTags.has(term) ? .35 : 1};
}

export function similarityTagWeight(term) {
  if (genericTags.has(term)) return .35;
  const strength = relatedTags.get(term)?.strength;
  return strength === undefined ? 1 : .25 + .75 * strength;
}

export function similarityReasonTerm(key) {
  return !key.startsWith('concept:') && !genericTags.has(key.slice(4));
}

export function similarityFactorScale(raw) {
  const families = new Map();
  for (const [key, value] of raw) {
    const {family, strength} = similarityEvidence(key);
    if (!strength) continue;
    const support = strength * Math.min(1, value / .7);
    families.set(family, Math.max(families.get(family) ?? 0, support));
  }
  let support = 0;
  for (const value of families.values()) support += value;
  // Keep the signal from a weak block, but do not give it the same influence
  // as a block with specific evidence merely because its cosine is perfect.
  return Math.sqrt(.28 + .72 * Math.min(1, support));
}

export function similarityConfidence(support) {
  return .25 + .75 * Math.pow(Math.min(1, support / 3), 1.5);
}

export function similarityEvidenceSupport(weightedStrength, left, right) {
  return weightedStrength * Math.min(1, Math.sqrt(left * right) / .20);
}

export function similarityRankingScore(similarity, audience, reception, popularityWeight) {
  const influence = Math.max(0, Math.min(1, Number(popularityWeight)));
  // Audience can promote a close match. It adds no advantage to weak matches.
  const relevance = Math.max(0, Math.min(1, (similarity - .43) / .27));
  const bonus = 1.05 * influence;
  const prominence = (1 + bonus * relevance * audience) / (1 + bonus);
  const score = Math.pow(similarity, 1.18) * prominence * (.92 + .08 * reception);
  // Give effectively equal scores the same deterministic tie-break in both rankers.
  return Math.round(score * 1e12) / 1e12;
}
