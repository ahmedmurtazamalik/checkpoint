import {normalizeEditionTitle,stripEdition,hasEditionQualifier} from './ranking-policy.js';
/**
 * Checkpoint recommendation scoring.
 * Six IDF-weighted feature blocks are combined at query time. Each block
 * retains its evidence strength. Audience and reception only affect ranking.
 */
import {similarityEvidence, similarityTagWeight, similarityReasonTerm, similarityFactorScale, similarityConfidence, similarityEvidenceSupport, similarityRankingScore} from './similarity-scoring.js';
import {extractGameplayProfile, productDescription} from './gameplay-profiles.js';
import {DEFAULT_EMBEDDING_WEIGHT, embeddingSimilarity, blendSimilarity} from './similarity-embeddings.js';
export const FACTORS = ['gameplay', 'combat', 'exploration', 'story', 'atmosphere', 'challenge'];
export const MODEL_VERSION = '2026-11-30.v4.1';
export const EMBEDDING_TEXT_VERSION = '2026-11-30.1';
export const DEFAULT_WEIGHTS = Object.freeze({ gameplay: 84, combat: 60, exploration: 69, story: 39, atmosphere: 48, challenge: 45 });
export const DEFAULT_POPULARITY_WEIGHT = .58;
export const PRESETS = Object.freeze({
  balanced: { ...DEFAULT_WEIGHTS },
  gameplay: { gameplay: 100, combat: 90, exploration: 72, story: 12, atmosphere: 21, challenge: 60 },
  story: { gameplay: 27, combat: 12, exploration: 39, story: 100, atmosphere: 66, challenge: 9 },
  atmosphere: { gameplay: 30, combat: 18, exploration: 48, story: 51, atmosphere: 100, challenge: 15 },
});

const normalize = value => String(value ?? '').toLowerCase().replace(/&/g, ' and ').replace(/[^a-z0-9]+/g, ' ').trim()
  .replace(/\brogue like\b/g,'roguelike').replace(/\brogue lite\b/g,'roguelite').replace(/\bsoulslike\b/g,'souls like');
const phraseSet = text => new Set(text.split('|').map(normalize));
const TAGS = {
  gameplay: phraseSet('Metroidvania|Souls-like|Roguelike|Roguelite|Action Roguelike|Traditional Roguelike|Dungeon Crawler|Platformer|2D Platformer|3D Platformer|Precision Platformer|Puzzle Platformer|Action-Adventure|Action RPG|CRPG|JRPG|RPG|Tactical RPG|Strategy RPG|Turn-Based Strategy|Real Time Strategy|RTS|Grand Strategy|4X|Turn-Based Tactics|Tactical|City Builder|Colony Sim|Base Building|Management|Automation|Factory|Farming Sim|Life Sim|Immersive Sim|Walking Simulator|Survival|Survival Crafting|Crafting|Sandbox|Building|Tower Defense|Card Game|Deckbuilding|Roguelike Deckbuilder|Board Game|Auto Battler|MOBA|MMORPG|Battle Royale|Hero Shooter|FPS|Third-Person Shooter|Top-Down Shooter|Twin Stick Shooter|Shoot Em Up|Bullet Hell|Looter Shooter|Arena Shooter|Fighting|2D Fighter|3D Fighter|Beat em up|Hack and Slash|Stealth|Racing|Kart Racing|Driving|Racing Sim|Automobile Sim|Flight|Space Sim|Sports|Football|Soccer|Basketball|Fishing|Golf|Rhythm|Music|Puzzle|Logic|Hidden Object|Point and Click|Visual Novel|Interactive Fiction|Choose Your Own Adventure|Dating Sim|Horror|Survival Horror|Adventure|Simulation|Strategy|Action|Casual|Relaxing|Clicker|Idler|Incremental|Party Game|Physics|Destruction|Parkour|Programming|Investigation|Creature Collector|Trading|Collectathon|Extraction Shooter|Hunting|Time Management'),
  combat: phraseSet('Souls-like|Soulslike|Combat|Action RPG|Action Roguelike|Fighting|2D Fighter|3D Fighter|Beat em up|Hack and Slash|Spectacle fighter|Character Action Game|Swordplay|Martial Arts|Melee|Sword|Souls|Boss Rush|Difficult|Precision Platformer|Metroidvania|FPS|Third-Person Shooter|Top-Down Shooter|Twin Stick Shooter|Looter Shooter|Arena Shooter|Tactical Shooter|Hero Shooter|Shoot Em Up|Bullet Hell|Bullet Time|Gun Customization|Military|Gore|Violent|Stealth|Turn-Based Combat|Turn-Based Tactics|Real-Time with Pause|Party-Based RPG|Tactical RPG|Strategy RPG|CRPG|JRPG|Perma Death|Roguelike|Action-Adventure|Magic|Archery|Naval Combat|Vehicular Combat|PvP|PvE|Loot|Fast-Paced|Heist|Hunting'),
  exploration: phraseSet('Metroidvania|Exploration|Open World|Open World Survival Craft|Nonlinear|Non-linear|Sandbox|Adventure|Action-Adventure|Dungeon Crawler|Dungeons and Dragons|Mystery|Investigation|Puzzle|Puzzle Platformer|Collectathon|Platformer|2D Platformer|3D Platformer|Parkour|Traversal|Underwater|Space|Space Sim|Walking Simulator|Immersive Sim|Survival|Survival Crafting|Crafting|Building|Base Building|Procedural Generation|Roguelike|Roguelite|Hidden Object|Secrets|Lore-Rich|Nature|Travel|Multiple Endings|Detective|Escape Room|Historical|World War II'),
  story: phraseSet('Story Rich|Narrative|Narration|Choices Matter|Multiple Endings|Branching Narratives|Visual Novel|Interactive Fiction|Choose Your Own Adventure|Conversation|Dialogue|Text-Based|Point and Click|Detective|Mystery|Investigation|Lore-Rich|Emotional|Drama|Romance|Dating Sim|LGBTQ+|Female Protagonist|Silent Protagonist|Villain Protagonist|Character Customization|Party-Based RPG|CRPG|JRPG|RPG|Cinematic|Time Travel|Political|Politics|Philosophical|Psychological|Psychological Horror|Faith|Mythology'),
  atmosphere: phraseSet('Atmospheric|Dark|Dark Fantasy|Fantasy|Gothic|Horror|Survival Horror|Psychological Horror|Lovecraftian|Supernatural|Demons|Vampire|Zombies|Post-apocalyptic|Dystopian|Cyberpunk|Sci-fi|Science Fiction|Space|Space Sim|Futuristic|Robots|Steampunk|Dieselpunk|Western|Historical|Medieval|Mythology|Ninja|Samurai|Pirates|Vikings|World War I|World War II|Cold War|Military|Modern|Nature|Underwater|Dinosaurs|Aliens|Cute|Colorful|Wholesome|Cozy|Relaxing|Beautiful|Emotional|Surreal|Dreamlike|Mystery|Dark Humor|Dark Comedy|Comedy|Funny|Satire|Anime|Cartoony|Cartoon|Hand-drawn|Hand drawn|Pixel Graphics|Pixel Art|Voxel|Low-poly|Minimalist|Realistic|Photorealistic|Stylized|Retro|2D|3D|2.5D|Great Soundtrack|Music|Soundtrack|Cinematic|Noir|Hentai|Sexual Content|Nudity'),
  challenge: phraseSet('Difficult|Unforgiving|Souls-like|Soulslike|Precision Platformer|Perma Death|Permadeath|Roguelike|Traditional Roguelike|Roguelite|Action Roguelike|Bullet Hell|Boss Rush|Fast-Paced|Hardcore|Tactical|Tactical RPG|Turn-Based Tactics|Strategy|Grand Strategy|RTS|Real Time Strategy|4X|Puzzle|Logic|Programming|Automation|Resource Management|Economy|Competitive|PvP|Esports|e-sports|Survival|Survival Horror|Stealth|Time Attack|Replay Value|Relaxing|Casual|Cozy|Wholesome|Family Friendly|Clicker|Idler|Walking Simulator'),
};

// Coherent concepts connect closely related terms without discarding their
// specific tags. These are taxonomy relationships, not title-specific results.
const CONCEPTS = [
  // Genre identity is useful evidence, but must leave room for shared mechanics
  // to connect these games to platformers and action RPGs across the map.
  ['traversal combat', ['metroidvania'], { gameplay: 1.1, combat: .6, exploration: 1 }],
  ['platform traversal', ['platformer','2d platformer','3d platformer','precision platformer','puzzle platformer','metroidvania'], { gameplay: 1.2, exploration: 1 }],
  ['kart race', ['kart racing'], { gameplay: 1.5, challenge: .55 }],
  ['brawler combat', ['beat em up'], { gameplay: 1.6, combat: 1.6 }],
  ['real time melee', ['souls like','soulslike','hack and slash','swordplay','martial arts','melee','beat em up','character action game','spectacle fighter'], { gameplay: 1.1, combat: 1.8 }],
  ['ranged combat', ['fps','third person shooter','top down shooter','twin stick shooter','looter shooter','arena shooter','hero shooter','tactical shooter'], { gameplay: .8, combat: 1.6 }],
  ['turn based battles', ['turn based combat','turn based tactics','tactical rpg','strategy rpg','jrpg'], { gameplay: 1, combat: 1.5 }],
  ['strategic planning', ['strategy','turn based strategy','grand strategy','4x','rts','real time strategy','turn based tactics'], { gameplay: 1.1, challenge: 1.2 }],
  ['systems building', ['automation','factory','base building','city builder','colony sim','management','building'], { gameplay: 1.6, challenge: 1 }],
  ['run based progression', ['roguelike','roguelite','action roguelike','traditional roguelike','roguelike deckbuilder','perma death'], { gameplay: 1.7, challenge: 1 }],
  ['narrative choice', ['choices matter','multiple endings','visual novel','interactive fiction','choose your own adventure','conversation'], { gameplay: 1, story: 1.6 }],
  ['gentle pacing', ['relaxing','casual','cozy','wholesome','farming sim','life sim'], { gameplay: .6, atmosphere: .7, challenge: 1.6 }],
  ['demanding execution', ['difficult','souls like','soulslike','precision platformer','bullet hell','boss rush','hardcore'], { combat: 1, challenge: 1.8 }],
  ['dark imagined world', ['dark fantasy','gothic','lovecraftian','dark','demons'], { atmosphere: 1.2 }],
  ['speculative future', ['sci fi','science fiction','cyberpunk','futuristic','space','robots','aliens'], { atmosphere: .9 }],
  ['illustrated world', ['hand drawn','2d','anime','cartoony','cartoon','pixel graphics','pixel art'], { atmosphere: .6 }],
];
const nonPlayingTags = new Set(['controller','classic','cult classic','early access','free to play','mature','achievements','steam achievements','includes level editor','steam workshop','moddable']);
const FACTOR_DESCRIPTIONS = {
  combat: [ ['swordplay', /\b(?:sword|swords|parry|parrying|melee|katana|swordplay)\b/i], ['turn based combat', /turn.based (?:combat|battle)/i] ],
  exploration: [ ['exploration', /\b(?:explore|exploration|interconnected)\b/i], ['metroidvania', /\bmetroidvania\b/i] ],
  story: [ ['choices matter', /\b(?:branching|choices shape|choices matter)\b/i], ['story rich', /\b(?:narrative.driven|story.driven)\b/i] ],
  atmosphere: [ ['dark fantasy', /\bdark fantasy\b/i], ['cyberpunk', /\bcyberpunk\b/i], ['hand drawn', /\bhand.drawn\b/i], ['sci fi', /\b(?:sci.fi|science.fiction)\b/i] ],
  challenge: [ ['difficult', /\b(?:challenging combat|punishing|unforgiving|demanding combat)\b/i] ],
};
// Exact, narrow genre claims retained from the catalog source, as supplemental evidence.
const SOURCE_SUBGENRES = new Map([
  ['souls like','Souls-like'],
  ['dark fantasy video game','Dark Fantasy'],
  ['survival horror','Survival Horror'],
  ['kart racing game','Kart Racing'],
  ['mascot racer','Kart Racing'],
]);
const SOURCE_SUBGENRE_STRENGTH = .75;
const SOURCE_MECHANIC_CUES = [
  ['inline skating', /\binline skat(?:e|es|er|ers|ing)\b/gi],
  ['platform fighter', /\bplatform fighter\b/gi],
];
function positiveMechanicCue(text,pattern) {
  for(const match of text.matchAll(pattern)) {
    const preceding=text.slice(Math.max(0,match.index-120),match.index).split(/[.!?\n]/).at(-1);
    // An article can mention a previous game's genre or say the current game
    // lacks a mechanic. Only affirmative local phrasing becomes a feature.
    if(/\b(?:not|never|without|unlike|instead of|rather than|compared (?:to|with)|inspired by|previous game|predecessor|earlier game)\b/i.test(preceding))continue;
    return true;
  }
  return false;
}
let vocabularyVersion = 0;

function gameTags(game) {
  const source = Array.isArray(game.tags) ? game.tags : Object.keys(game.tags || {});
  return source.map(t => typeof t === 'string' ? t : t.name || t.description || '').filter(Boolean);
}
function add(map, key, value) { map.set(key, Math.max(map.get(key) || 0, value)); }
function rawFeatures(game, profileWeight) {
  const raw = Object.fromEntries(FACTORS.map(f => [f, new Map()]));
  const tags = gameTags(game);
  const normalized = new Set(tags.map(normalize));
  const labelMap = new Map(tags.map(t => [normalize(t), t]));
  const genres = (game.genres || []).map(g => typeof g === 'string' ? g : g.name || g.description || '');
  for (const g of genres) if (!normalized.has(normalize(g))) { normalized.add(normalize(g)); labelMap.set(normalize(g), g); }
  let index = 0;
  for (const tag of normalized) {
    if (!tag) continue;
    // Steam's tag order is meaningful. Give early, specific mechanics more
    // influence without discarding later evidence in verbose tag lists.
    const prominence = Math.max(.4, 1 - index++ * .04);
    if (nonPlayingTags.has(tag)) continue;
    const key = `tag:${tag}`, weight = similarityTagWeight(tag);
    let classified = false;
    for (const factor of FACTORS) if (TAGS[factor].has(tag)) {
      add(raw[factor], key, prominence * weight);
      classified = true;
    }
    // Keep specific, unclassified tags without letting them define a whole factor.
    if (!classified && similarityReasonTerm(key) && tag.length > 2) add(raw.gameplay, key, prominence * .55 * weight);
  }
  const text = String(productDescription(game) || '').replace(/<[^>]*>/g, ' ').slice(0, 4000);
  const sourceGenres=new Set((Array.isArray(game.source?.originalGenres)?game.source.originalGenres:[]).map(normalize));
  // A direct opening genre statement supplies the same evidence as a source genre label.
  if(positiveMechanicCue(text.slice(0,450),/\b(?:is (?:a|an)|features) (?:\d{4} )?(?:arcade[- ]style )?kart[- ]racing (?:video )?game\b/gi)){
    sourceGenres.add('kart racing game');
  }
  const inferred=new Set();
  for(const claim of sourceGenres){
    const label=SOURCE_SUBGENRES.get(claim);
    if(!label)continue;
    const tag=normalize(label);
    if(normalized.has(tag)||inferred.has(tag))continue;
    inferred.add(tag);
    labelMap.set(tag,label);
    for(const factor of FACTORS)if(TAGS[factor].has(tag))add(raw[factor],`tag:${tag}`,SOURCE_SUBGENRE_STRENGTH*similarityTagWeight(tag));
  }
  for (const [concept, related, blocks] of CONCEPTS) {
    const support=related.some(tag=>normalized.has(tag))?1:related.some(tag=>inferred.has(tag))?SOURCE_SUBGENRE_STRENGTH:0;
    if(support)for(const [factor, strength] of Object.entries(blocks))add(raw[factor],`concept:${concept}`,strength*support);
  }
  // Reviewed encyclopedia annotations already exclude comparisons and
  // negations. Otherwise inspect only the source description's opening text;
  // authored discovery summaries are display copy and never enter the model.
  const evidence=game.source?.mechanicTagEvidence;
  const cueText=Array.isArray(evidence)?evidence.map(item=>String(item.sourceExcerpt||'')).join('\n'):text.slice(0,700);
  for(const [term,pattern] of SOURCE_MECHANIC_CUES)if(!normalized.has(term)&&
      (positiveMechanicCue(cueText,pattern)||(term==='platform fighter'&&sourceGenres.has(term)))){
    add(raw.gameplay,`cue:${term}`,.28);labelMap.set(term,term);
  }
  for (const [factor, terms] of Object.entries(FACTOR_DESCRIPTIONS)) for (const [term, regex] of terms) {
    if (!normalized.has(term) && regex.test(text)) { add(raw[factor], `tag:${term}`, .28); labelMap.set(term, term); }
  }
  if (profileWeight) {
    for (const {factor, term, strength, role} of extractGameplayProfile(game).features) {
      if (role === 'core') add(raw[factor], `profile:${term}`, strength * profileWeight);
    }
  }
  return { raw, labelMap, tags: normalized };
}

// Title-derived identity. Source franchise fields miss many sequels and list
// some editions as separate records, so discovery lists repeated one series.
const SEQUEL_SUFFIX = /\s+(?:(?:vol(?:ume)?|episode|part|chapter|season)\.?\s*)?(?:\d{1,2}|(?:19|20)\d\d|ii|iii|iv|vi|vii|viii|ix|xi|xii|xiii|xiv|xv|xvi)$/;
// Titles keep letters and digits of every script; the ASCII tag normalizer
// would reduce "幻想三国志2" and "明星志願2" to the same "2".
const titleKey = text => text.replace(/&/g, ' and ').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
/**
 * title: the name without trailing edition wording ("Mafia: Definitive
 * Edition" and "Mafia" are one game). stems: the name, and each prefix that
 * ends at a subtitle separator, without a trailing sequel number.
 */
function titleForms(name) {
  const clean = normalizeEditionTitle(name);
  const parts = clean.split(/\s*[:\u2013\u2014]\s+|\s+-\s+/).filter(Boolean), stems = [];
  for (let count = 1; count <= parts.length; count++) {
    const text = stripEdition(parts.slice(0, count).join(' ')), numbered = SEQUEL_SUFFIX.test(text);
    const stem = titleKey(stripEdition(text.replace(SEQUEL_SUFFIX, '')));
    if (stem.length >= 3 && /\p{L}/u.test(stem)) stems.push({ stem, whole: count === parts.length, numbered });
  }
  const title = titleKey(stripEdition(parts.join(' ')));
  // A title without any letter ("100$", "€100") identifies nothing.
  return { title: /\p{L}/u.test(title) ? title : '', stems, qualifier:hasEditionQualifier(name) };
}
// More unnumbered "Name: Subtitle" records than this mark a licence or brand
// umbrella ("Star Wars: ..."), not one series.
const MAX_SUBTITLE_MEMBERS = 4;
/**
 * One key per game for keeping a single representative of a series in a
 * discovery list: the source franchise when known, otherwise a series inferred
 * from titles. A series needs a record whose whole title is the stem ("Killing
 * Floor") plus numbered sequels ("Killing Floor 2"), other editions, or a few
 * subtitled entries ("Subnautica: Below Zero"). Inferred series never change
 * the displayed franchise or the related-installments list.
 */
function discoverySeries(games, titles) {
  const groups = new Map();
  titles.forEach((forms, index) => { for (const form of forms.stems) {
    let group = groups.get(form.stem); if (!group) groups.set(form.stem, group = { whole: [], numbered: [], subtitled: [] });
    group[form.whole ? 'whole' : form.numbered ? 'numbered' : 'subtitled'].push(index);
  } });
  const explicit = games.map(game => normalize(getFranchise(game))), keys = new Map();
  for (const [stem, group] of groups) {
    if (!group.whole.length) continue;
    const members = new Set([...group.whole, ...group.numbered, ...(group.subtitled.length <= MAX_SUBTITLE_MEMBERS ? group.subtitled : [])]);
    if (members.size < 2) continue;
    // A shared bare name can refer to independently developed games.
    if (![...members].some(index => titles[index].qualifier || titles[index].title !== titles[group.whole[0]].title)) continue;
    // Join the source franchise when the titled series maps to exactly one.
    const franchises = new Set([...members].map(index => explicit[index]).filter(Boolean));
    keys.set(stem, { members, key: franchises.size === 1 ? [...franchises][0] : `title:${stem}` });
  }
  return games.map((game, index) => {
    if (explicit[index]) return explicit[index];
    let best = null;
    // The longest matching stem is the most specific series.
    for (const form of titles[index].stems) { const entry = keys.get(form.stem); if (entry?.members.has(index) && (!best || form.stem.length > best.stem.length)) best = { stem: form.stem, key: entry.key }; }
    return best ? best.key : '';
  });
}

// Distinct records can describe the same release. A matching bare title alone
// is ambiguous, while matching year and substantial source copy corroborate it.
function corroboratedEditions(games, titles, series) {
  const titleCounts = new Map();
  for (const {title} of titles) if (title) titleCounts.set(title,(titleCounts.get(title)||0)+1);
  const groups = new Map();
  games.forEach((game,index)=>{
    const title = titles[index].title;
    if (!(titleCounts.get(title)>1) || !Number.isInteger(game.year) || game.year<=0) return;
    const description = String(productDescription(game) ?? '').trim();
    if (description.length<120) return;
    const key = JSON.stringify([title,game.year,description]);
    if (!groups.has(key)) groups.set(key,[]);
    groups.get(key).push(index);
  });
  const editions = new Uint32Array(games.length);
  for (const members of groups.values()) {
    if (members.length<2) continue;
    const existing = new Set(members.map(index=>series[index]).filter(Boolean));
    const reviewed = new Set(members.map(index=>games[index].editionKey).filter(Boolean));
    if (existing.size>1 || reviewed.size>1) continue;
    const id = members[0]+1, group = existing.values().next().value ?? `release:${id}`;
    for (const index of members) {
      editions[index] = id;
      series[index] = group;
    }
  }
  return editions;
}

/** Prepare an entire catalog together so document frequencies are consistent. */
export function prepareGames(games, {profileWeight = 1, embeddings = null, embeddingWeight = DEFAULT_EMBEDDING_WEIGHT} = {}) {
  if (embeddings && embeddings.count !== games.length) throw new Error('Embeddings must align with the game catalog');
  const documentFrequency = new Map();
  const raws = games.map(game => {
    const result = rawFeatures(game, profileWeight);
    const seen = new Set();
    for (const block of Object.values(result.raw)) for (const key of block.keys()) seen.add(key);
    for (const key of seen) documentFrequency.set(key, (documentFrequency.get(key) || 0) + 1);
    return result;
  });
  const vocabulary = new Map([...documentFrequency.keys()].sort().map((key, i) => [key, i]));
  const evidenceByKey = [...vocabulary.keys()].map(similarityEvidence);
  const version = ++vocabularyVersion;
  const titles = games.map(game => titleForms(game.name || game.title)), series = discoverySeries(games, titles);
  const editions = corroboratedEditions(games,titles,series);
  games.forEach((game, i) => {
    const { raw, tags, labelMap } = raws[i];
    game._vectors = {};
    game._terms = {};
    game._evidenceByKey = evidenceByKey;
    game._embeddingIndex = embeddings;
    game._embeddingRow = i;
    game._embeddingWeight = embeddingWeight;
    for (const factor of FACTORS) {
      const entries = [...raw[factor]].map(([key, value]) => {
        // Bounded IDF avoids rare, noisy tags dominating a known genre.
        const idf = .8 + Math.min(1.5, Math.log(1 + games.length / (documentFrequency.get(key) + 8)) * .35);
        return [vocabulary.get(key), value * idf, key];
      }).sort((a,b) => a[0] - b[0]);
      const norm = Math.sqrt(entries.reduce((sum, e) => sum + e[1] ** 2, 0)) || 1;
      const scale = similarityFactorScale(raw[factor]) / norm;
      game._vectors[factor] = { keys: entries.map(e => e[0]), values: entries.map(e => e[1] * scale) };
      game._terms[factor] = entries.map(e => ({ key: e[2], value: e[1] * scale, label: labelMap.get(e[2].replace(/^(?:tag|cue):/, '')) || e[2].replace(/^(?:tag|cue|concept|profile):/, '') }));
    }
    game._tags = [...tags];
    game._vocabularyVersion = version;
    game._franchise = getFranchise(game);
    game._title = titles[i].title;
    game._hasEditionQualifier = titles[i].qualifier;
    game._corroboratedEdition = editions[i];
    game._series = series[i];
    game._popularity = clamp(Number.isFinite(Number(game.popularity)) ? Number(game.popularity) : Math.log1p(Number(game.positive || 0) + Number(game.negative || 0)) / 14);
  });
  return games;
}
const clamp = (x, low=0, high=1) => Math.max(low, Math.min(high, x));
function dot(a, b) {
  if (!a || !b) return 0;
  let i=0,j=0,result=0;
  while(i<a.keys.length && j<b.keys.length) {
    if(a.keys[i] === b.keys[j]) { result += a.values[i++] * b.values[j++]; }
    else if(a.keys[i]<b.keys[j]) i++; else j++;
  }
  return result;
}
export function factorSimilarities(a,b) {
  return Object.fromEntries(FACTORS.map(f => [f, dot(a._vectors?.[f], b._vectors?.[f])]));
}
export function similarityScore(a, b, weights=DEFAULT_WEIGHTS) {
  let totalA=0,totalB=0,similarity=0;
  const sharedEvidence=new Map();
  const maximumWeight=Math.max(0,...FACTORS.map(f=>Math.max(0,Number(weights[f]??DEFAULT_WEIGHTS[f]))));
  for (const factor of FACTORS) {
    const weight = Math.max(0, Number(weights[factor] ?? DEFAULT_WEIGHTS[factor]));
    const knownA=Boolean(a._vectors?.[factor]?.keys.length),knownB=Boolean(b._vectors?.[factor]?.keys.length);
    if(knownA)totalA+=weight;if(knownB)totalB+=weight;
    if (weight && knownA && knownB) {
      const left=a._vectors[factor],right=b._vectors[factor];
      let i=0,j=0;
      while(i<left.keys.length&&j<right.keys.length){
        if(left.keys[i]===right.keys[j]){
          similarity+=weight*left.values[i]*right.values[j];
          const evidence=a._evidenceByKey?.[left.keys[i]];
          if(evidence?.strength){
            const support=similarityEvidenceSupport(weight/maximumWeight*evidence.strength,left.values[i],right.values[j]);
            sharedEvidence.set(evidence.family,Math.max(sharedEvidence.get(evidence.family)||0,support));
          }
          i++;j++;
        }else if(left.keys[i]<right.keys[j])i++;else j++;
      }
    }
  }
  const support=[...sharedEvidence.values()].reduce((sum,value)=>sum+value,0);
  const sparse = totalA&&totalB ? similarity / Math.sqrt(totalA*totalB)*similarityConfidence(support) : 0;
  if (!a._embeddingIndex || a._embeddingIndex !== b._embeddingIndex || !a._embeddingWeight) return sparse;
  const dense = embeddingSimilarity(a._embeddingIndex,a._embeddingRow,b._embeddingRow,
    FACTORS.map(f=>Math.max(0,Number(weights[f]??DEFAULT_WEIGHTS[f]))));
  return blendSimilarity(sparse,dense,a._embeddingWeight);
}
function explain(a,b,weights) {
  const terms = new Map();
  for (const factor of FACTORS) {
    const weight = Math.max(0, Number(weights[factor] ?? DEFAULT_WEIGHTS[factor]));
    if (!weight) continue;
    const other = new Map((b._terms?.[factor] || []).map(t => [t.key,t]));
    for (const term of a._terms?.[factor] || []) {
      if (!other.has(term.key) || !similarityReasonTerm(term.key)) continue;
      const previous=terms.get(term.key);
      const contribution=term.value * other.get(term.key).value * weight;
      terms.set(term.key, { label: term.label, value: contribution + (previous?.value || 0) });
    }
  }
  return [...terms.values()].sort((x,y) => y.value-x.value).slice(0,3).map(t=>t.label);
}
export function audienceScore(game) {
  const total=Number(game.positive || 0) + Number(game.negative || 0);
  if(total>0) return 1-Math.exp(-total/25000);
  const sourced=game.audience?.score ?? game.audience?.normalized;
  if(typeof sourced==='number' && Number.isFinite(sourced)) return clamp(sourced);
  if(game.popularity!=null&&Number.isFinite(Number(game.popularity)))return Math.pow(clamp(Number(game.popularity)),2);
  // Absent audience evidence is uncertain rather than a measured zero.
  return .5;
}
export function receptionScore(game) {
  const total=Number(game.positive || 0) + Number(game.negative || 0);
  const rating=clamp(Number(game.rating ?? 75)/100);
  return (rating*total+.75*60)/(total+60);
}
function rankingScore(query, candidate, weights, popularityWeight) {
  const similarity=similarityScore(query,candidate,weights);
  const popularity=candidate._popularity ?? clamp(Number(candidate.popularity) || 0);
  const score=similarityRankingScore(similarity,audienceScore(candidate),receptionScore(candidate),popularityWeight);
  return {score, similarity, popularity};
}
export function scoreGames(query, candidate, weights=DEFAULT_WEIGHTS, popularityWeight=DEFAULT_POPULARITY_WEIGHT) {
  if (!query._vectors || !candidate._vectors) prepareGames([query,candidate]);
  return {...rankingScore(query,candidate,weights,popularityWeight), reasons:explain(query,candidate,weights)};
}

const FRANCHISES = [
  [/^deus ex(?:\b|:)/, 'Deus Ex'], [/^star wars jedi(?:\b|:)/, 'Star Wars Jedi'], [/^star wars battlefront(?:\b|:)/, 'Star Wars Battlefront'],
  [/^dishwasher(?:\b|:)|^the dishwasher(?:\b|:)/, 'The Dishwasher'], [/^salt and (?:sanctuary|sacrifice)/, 'Salt'],
  [/^monster hunter(?:\b|:)/, 'Monster Hunter'], [/^nioh(?:\b|:)/, 'Nioh'], [/^ninja gaiden(?:\b|:)/, 'Ninja Gaiden'],
  [/^fable(?:\b|:)/, 'Fable'], [/^gothic(?:\b|:)/, 'Gothic'], [/^risen(?:\b|:)/, 'Risen'], [/^elex(?:\b|:)/, 'ELEX'],
  [/^borderlands(?:\b|:)|^tiny tina s wonderlands/, 'Borderlands'], [/^gears(?:\b|:)/, 'Gears of War'],
  [/^dead rising(?:\b|:)/, 'Dead Rising'], [/^state of decay(?:\b|:)/, 'State of Decay'], [/^the evil within(?:\b|:)/, 'The Evil Within'],
  [/^doom(?:\b|:)/, 'DOOM'], [/^starcraft(?:\b|:)/, 'StarCraft'], [/^warcraft(?:\b|:)/, 'Warcraft'],
  [/^command and conquer(?:\b|:)/, 'Command & Conquer'], [/^company of heroes(?:\b|:)/, 'Company of Heroes'],
  [/^xcom(?:\b|:)/, 'XCOM'], [/^jagged alliance(?:\b|:)/, 'Jagged Alliance'], [/^stronghold(?:\b|:)/, 'Stronghold'],
  [/^cities skylines(?:\b|:)/, 'Cities: Skylines'], [/^planet coaster(?:\b|:)/, 'Planet Coaster'],
  [/^football manager(?:\b|:)/, 'Football Manager'], [/^nba 2k/, 'NBA 2K'], [/^ea sports fc(?:\b|:)|^fifa \d/, 'EA Sports FC'],
  [/^hollow knight(?:\b|:)/, 'Hollow Knight'], [/^ori and the /, 'Ori'], [/^blasphemous(?:\b|:)/, 'Blasphemous'], [/^ender (?:lilies|magnolia)(?:\b|:)/, 'Ender'],
  [/^(?:dark souls|darksouls)(?:\b|:)/, 'Dark Souls'], [/^elden ring(?:\b|:)/, 'Elden Ring'], [/^(?:the )?witcher(?:\b|:)/, 'The Witcher'],
  [/^red dead(?:\b|:)/, 'Red Dead'], [/^grand theft auto(?:\b|:)/, 'Grand Theft Auto'], [/^cyberpunk 2077(?:\b|:)/, 'Cyberpunk 2077'],
  [/^resident evil(?:\b|:)/, 'Resident Evil'], [/^silent hill(?:\b|:)/, 'Silent Hill'], [/^dead space(?:\b|:)/, 'Dead Space'],
  [/^assassin s creed(?:\b|:)/, "Assassin's Creed"], [/^far cry(?:\b|:)/, 'Far Cry'], [/^watch dogs(?:\b|:)/, 'Watch Dogs'],
  [/^half life(?:\b|:)/, 'Half-Life'], [/^portal(?:\b|:)/, 'Portal'], [/^counter strike(?:\b|:)/, 'Counter-Strike'],
  [/^doom(?:\b|:)/, 'DOOM'], [/^quake(?:\b|:)/, 'Quake'], [/^wolfenstein(?:\b|:)/, 'Wolfenstein'],
  [/^bioshock(?:\b|:)/, 'BioShock'], [/^dishonored(?:\b|:)/, 'Dishonored'], [/^borderlands(?:\b|:)/, 'Borderlands'],
  [/^mass effect(?:\b|:)/, 'Mass Effect'], [/^dragon age(?:\b|:)/, 'Dragon Age'], [/^fallout(?:\b|:)/, 'Fallout'],
  [/^(?:the )?elder scrolls(?:\b|:)/, 'The Elder Scrolls'], [/^baldur s gate(?:\b|:)/, "Baldur's Gate"], [/^divinity(?:\b|:)/, 'Divinity'],
  [/^final fantasy(?:\b|:)/, 'Final Fantasy'], [/^persona(?:\b|:)/, 'Persona'], [/^shin megami tensei(?:\b|:)/, 'Shin Megami Tensei'],
  [/^yakuza(?:\b|:)|^like a dragon(?:\b|:)/, 'Like a Dragon'], [/^metal gear(?:\b|:)/, 'Metal Gear'],
  [/^devil may cry(?:\b|:)/, 'Devil May Cry'], [/^bayonetta(?:\b|:)/, 'Bayonetta'], [/^darksiders(?:\b|:)/, 'Darksiders'],
  [/^tomb raider(?:\b|:)|^rise of the tomb raider|^shadow of the tomb raider/, 'Tomb Raider'],
  [/^batman arkham(?:\b|:)/, 'Batman: Arkham'], [/^marvel s spider man(?:\b|:)/, 'Marvel’s Spider-Man'],
  [/^call of duty(?:\b|:)/, 'Call of Duty'], [/^battlefield(?:\b|:)/, 'Battlefield'], [/^halo(?:\b|:)/, 'Halo'],
  [/^forza(?:\b|:)/, 'Forza'], [/^need for speed(?:\b|:)/, 'Need for Speed'], [/^dirt(?:\b|:)/, 'DiRT'], [/^f1 \d/, 'F1'],
  [/^sid meier s civilization(?:\b|:)/, 'Civilization'], [/^total war(?:\b|:)/, 'Total War'], [/^age of empires(?:\b|:)/, 'Age of Empires'],
  [/^crusader kings(?:\b|:)/, 'Crusader Kings'], [/^europa universalis(?:\b|:)/, 'Europa Universalis'], [/^hearts of iron(?:\b|:)/, 'Hearts of Iron'],
  [/^hitman(?:\b|:)/, 'Hitman'], [/^sniper elite(?:\b|:)/, 'Sniper Elite'], [/^stalker(?:\b|:)|^s t a l k e r(?:\b|:)/, 'S.T.A.L.K.E.R.'],
  [/^metro (?:2033|last light|exodus|awakening)/, 'Metro'], [/^dying light(?:\b|:)/, 'Dying Light'], [/^dead island(?:\b|:)/, 'Dead Island'],
  [/^the walking dead(?:\b|:)/, 'The Walking Dead'], [/^life is strange(?:\b|:)/, 'Life is Strange'],
  [/^amnesia(?:\b|:)/, 'Amnesia'], [/^outlast(?:\b|:)/, 'Outlast'], [/^little nightmares(?:\b|:)/, 'Little Nightmares'],
  [/^risk of rain(?:\b|:)/, 'Risk of Rain'], [/^spelunky(?:\b|:)/, 'Spelunky'], [/^hades(?:\b|:)/, 'Hades'],
  [/^slay the spire(?:\b|:)/, 'Slay the Spire'], [/^darkest dungeon(?:\b|:)/, 'Darkest Dungeon'], [/^the binding of isaac(?:\b|:)/, 'The Binding of Isaac'],
  [/^trine(?:\b|:)/, 'Trine'], [/^psychonauts(?:\b|:)/, 'Psychonauts'], [/^overcooked(?:\b|:)/, 'Overcooked'],
];
export function getFranchise(game) {
  if (!game) return null;
  const supplied=game.franchise || game.series;
  if (typeof supplied==='string' && supplied.trim()) return supplied.trim();
  if (supplied?.name) return supplied.name;
  const name=normalize(game.name || game.title);
  for(const [pattern,franchise] of FRANCHISES) if(pattern.test(name)) return franchise;
  return null;
}
export function matchesFilters(game, filters={}) {
  let active=false;for(const key in filters)if(filters[key]){active=true;break;}
  if(!active)return true;
  const list=value=>Array.isArray(value)?value:value ? [value] : [];
  const tags=game._tags || gameTags(game).map(normalize);
  const genres=(game.genres||[]).map(g=>normalize(typeof g==='string'?g:g.name||g.description));
  const platforms=(game.platforms||[]).map(p=>normalize(typeof p==='string'?p:p.name));
  const platform=normalize(filters.platform);
  const platformMatch=p=>p===platform || (platform==='pc'&&['windows','macos','linux'].includes(p)) || (platform==='mac'&&p==='macos') || (platform==='playstation'&&/^(?:playstation|psp|ps vita)/.test(p)) || (platform==='xbox'&&p.startsWith('xbox')) || (platform==='nintendo'&&/nintendo|game boy|gamecube|wii|^s?nes$|switch|^(?:game and watch(?: series)?|famicom(?: disk system)?|ique player|(?:s?nes|super nes) classic edition)$/.test(p)) || (platform==='sega'&&/^(?:sega|dreamcast|game gear|genesis|mega drive|master system|saturn|sg 1000)/.test(p));
  if (platform && platform!=='all' && !platforms.some(platformMatch)) return false;
  if (list(filters.genres).length && !list(filters.genres).some(g=>genres.includes(normalize(g)) || tags.includes(normalize(g)))) return false;
  if (list(filters.platforms).length && !list(filters.platforms).some(p=>platforms.includes(normalize(p)) || (normalize(p)==='pc' && platforms.includes('windows')))) return false;
  const year=Number(game.year)||0;
  if ((filters.yearMin ?? filters.minYear) && year<Number(filters.yearMin ?? filters.minYear)) return false;
  if ((filters.yearMax ?? filters.maxYear) && year>Number(filters.yearMax ?? filters.maxYear)) return false;
  if (filters.minRating && Number(game.rating || 0)<Number(filters.minRating)) return false;
  if (filters.minPopularity && Number(game._popularity ?? game.popularity ?? 0)<Number(filters.minPopularity)) return false;
  if (filters.mode==='singleplayer' && !tags.includes('singleplayer') && !tags.includes('single player')) return false;
  if (filters.mode==='multiplayer' && !tags.some(t=>/multiplayer|co op|pvp|mmo/.test(t))) return false;
  if ((filters.mode==='coop' || filters.mode==='co-op') && !tags.some(t=>/co op/.test(t))) return false;
  if (filters.hideAdult && tags.some(t=>/hentai|sexual content|nudity|adult only/.test(t))) return false;
  if (filters.query && !normalize(`${game.name} ${(game.tags||[]).join(' ')}`).includes(normalize(filters.query))) return false;
  return true;
}
export function getRecommendations(game, games, options={}, limit=12) {
  if (!game?._vectors || games.some(g=>!g._vectors)) prepareGames(games);
  const weights=options.weights || DEFAULT_WEIGHTS;
  const franchise=normalize(getFranchise(game));
  const popularityWeight=options.popularityWeight ?? DEFAULT_POPULARITY_WEIGHT;
  const results=[];
  for(const candidate of games) {
    if(candidate.id===game.id || !matchesFilters(candidate,options.filters)) continue;
    if(options.includeFranchise!==true) {
      if(franchise && normalize(candidate._franchise!==undefined?candidate._franchise:getFranchise(candidate))===franchise) continue;
      if(game.editionKey && candidate.editionKey===game.editionKey) continue;
      if(game._corroboratedEdition && candidate._corroboratedEdition===game._corroboratedEdition) continue;
      if(game._title && candidate._title===game._title && (game._hasEditionQualifier || candidate._hasEditionQualifier)) continue;
    }
    const result=rankingScore(game,candidate,weights,popularityWeight);
    if(result.similarity>.075) results.push({game:candidate,...result});
  }
  const ranked=results.sort((a,b)=>b.score-a.score || (b.game.positive||0)-(a.game.positive||0) || String(a.game.id).localeCompare(String(b.game.id)));
  const finish=list=>list.map(result=>({...result,reasons:explain(game,result.game,weights)}));
  if(options.diversifyFranchises===false)return finish(ranked.slice(0,limit));
  // Keep one representative of each external series in the discovery list.
  // Selecting that representative exposes its related installments separately.
  // Series are source franchises, or sequels and editions inferred from titles.
  const usedSeries=new Set(),diverse=[];
  for(const result of ranked) {
    const series=result.game._series!==undefined?result.game._series:normalize(getFranchise(result.game));
    if(series&&usedSeries.has(series))continue;
    if(series)usedSeries.add(series);
    diverse.push(result);if(diverse.length>=limit)break;
  }
  return finish(diverse);
}

export const MODEL_DESCRIPTION = 'Six gameplay feature blocks retain their evidence strength and blend with precomputed semantic embeddings. Catalog-wide scoring discounts weak or repeated evidence and caps audience and reception adjustments. The overview uses cosine UMAP on gameplay features and interactive weights relax an approximate neighbor graph.';
