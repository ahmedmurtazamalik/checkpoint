#!/usr/bin/env node
/**
 * Repeatable offline evaluation of the reference similarity model.
 *
 *   node scripts/evaluate-similarity.mjs                  # print the report
 *   node scripts/evaluate-similarity.mjs --out FILE       # also write it
 *   node scripts/evaluate-similarity.mjs --lists          # include top-12 lists
 *   node scripts/evaluate-similarity.mjs --json           # machine-readable summary
 *   node scripts/evaluate-similarity.mjs --quick          # tuned seeds, small sample
 *
 * The report is deterministic (no timings or dates), so two runs can be diffed.
 * Three independent kinds of evidence are reported:
 *
 * 1. Seeds: hand-written expected neighbours for well-known games. The lists
 *    were written from general knowledge of the games before any model output
 *    was inspected. "Tuned" seeds may be used while changing the model; the
 *    "held-out" seeds must only be read as a final check.
 * 2. Aggregate: a fixed, popularity-ordered sample of several hundred queries
 *    measured with signals that need no hand-written answers (shared specific
 *    tags, sparse or low-evidence results, duplicate editions, series leaks,
 *    non-game records).
 * 3. Sliders: how the lists respond when one factor is the only active factor,
 *    is switched off, or is raised to 100.
 */
import fs from 'node:fs';
import {readCatalog} from './catalog-source.mjs';
import {loadGameEmbeddings} from './game-embeddings.mjs';
import {applyIdentityReview,readIdentityReview} from './identity-review.mjs';
import {prepareGames,getRecommendations,getFranchise,FACTORS,DEFAULT_WEIGHTS,DEFAULT_POPULARITY_WEIGHT,MODEL_VERSION} from '../dist/similarity.js';

const TOP=12,DEEP=24; // The app requests 24 cards; the first dozen are visible first.

// Each expectation is a title pattern. A pattern counts once however many
// catalog records match it, and is skipped when the catalog has no eligible
// record (missing, or the same franchise as the seed and therefore excluded).
export const SEEDS=[
  // ---- tuned ----
  {set:'tuned',id:'steam-367520',name:'Hollow Knight',expect:['^ori and the','^blasphemous','^dead cells','^nine sols','^ender lilies','^salt and sanctuary','^axiom verge','^bloodstained: ritual','^metroid dread','symphony of the night','^momodora','^prince of persia:? the lost crown','^animal well','^guacamelee','^death\'s door']},
  {set:'tuned',id:'steam-1245620',name:'ELDEN RING',expect:['^dark souls','^sekiro','^bloodborne','^demon\'s souls','^lies of p','^nioh','^lords of the fallen','^dragon\'s dogma','^black myth','^mortal shell','^the surge','^remnant','^code vein','^wo long']},
  {set:'tuned',id:'steam-413150',name:'Stardew Valley',expect:['^harvest moon','^story of seasons','^my time at','^coral island','^animal crossing','^graveyard keeper','^sun haven','^rune factory','^slime rancher','^littlewood','^fields of mistria','^roots of pacha','^spiritfarer','^dinkum','^kynseed']},
  {set:'tuned',id:'steam-620',name:'Portal 2',expect:['^the talos principle','^the witness','^superliminal','^antichamber','^q\\.u\\.b\\.e','^the turing test','^quantum conundrum','^viewfinder','^manifold garden','^the entropy centre','^relicta','^magrunner','^the stanley parable','^the swapper']},
  {set:'tuned',id:'steam-289070',name:'Sid Meier’s Civilization® VI',expect:['^humankind','^old world','^age of wonders','^endless legend','^stellaris','^europa universalis','^total war','^crusader kings','alpha centauri','^freeciv','^galactic civilizations','^endless space','^millennia','^master of orion','^warlock']},
  {set:'tuned',id:'steam-1551360',name:'Forza Horizon 5',expect:['^need for speed','^the crew','^burnout','^gran turismo','^test drive unlimited','^dirt','^grid','^assetto corsa','^project cars','^midnight club','^f1 ','^wreckfest','^driveclub','^motorstorm']},
  {set:'tuned',id:'wikidata-Q17154554',name:'Bloodborne',expect:['^dark souls','^demon\'s souls','^elden ring','^sekiro','^lies of p','^nioh','^lords of the fallen','^salt and sanctuary','^the surge','^code vein','^mortal shell','^thymesia','^remnant']},
  {set:'tuned',id:'steam-646570',name:'Slay the Spire',expect:['^monster train','^balatro','^inscryption','^griftlands','^roguebook','^wildfrost','^across the obelisk','^dicey dungeons','^darkest dungeon','^cobalt core','^vault of the void','^night of the full moon','^ring of pain','^tainted grail']},
  {set:'tuned',id:'steam-782330',name:'DOOM Eternal',expect:['^wolfenstein','^quake','^ultrakill','^dusk','^serious sam','^shadow warrior','^titanfall','^half-life','^painkiller','^bulletstorm','^turbo overkill','^prodeus','^amid evil','^halo']},
  {set:'tuned',id:'steam-632470',name:'Disco Elysium - The Final Cut',expect:['^planescape','^pentiment','^baldur\'s gate','^pillars of eternity','^torment: tides','^citizen sleeper','^kentucky route zero','^divinity: original sin','^fallout','^shadowrun','^norco','^tyranny','^wasteland','^gamedec']},
  {set:'tuned',id:'wikidata-Q13427106',name:'Mario Kart 8',expect:['^crash team racing','^sonic (?:&|and) (?:sega )?all-stars racing','^diddy kong racing','^team sonic racing','^f-zero','^modnation racers','^littlebigplanet karting','^garfield kart','^nickelodeon kart racers','^crash nitro kart','^konami krazy racers','^jak x','^kirby air ride']},
  // ---- held out ----
  {set:'held-out',id:'steam-504230',name:'Celeste',expect:['^super meat boy','^the end is nigh','^dustforce','^n\\+\\+','^vvvvvv','^shovel knight','^ori and the','^pizza tower','^jump king','^hollow knight','^cuphead','^rayman','^katana zero','^super mario']},
  {set:'held-out',id:'steam-427520',name:'Factorio',expect:['^satisfactory','^dyson sphere program','^shapez','^mindustry','^captain of industry','^oxygen not included','^rimworld','^infinifactory','^opus magnum','^techtonica','^foundry','^factory town','^autonauts','^good company']},
  {set:'held-out',id:'steam-292030',name:'The Witcher 3: Wild Hunt',expect:['^the elder scrolls','^dragon age','^red dead redemption','^kingdom come','^cyberpunk 2077','^dragon\'s dogma','^horizon zero dawn','^assassin\'s creed','^mass effect','^fallout','^greedfall','^middle-earth','^baldur\'s gate','^elden ring','^gothic','^risen','^fable']},
  {set:'held-out',id:'steam-1145360',name:'Hades',expect:['^dead cells','^bastion','^transistor','^curse of the dead gods','^enter the gungeon','^the binding of isaac','^risk of rain','^children of morta','^cult of the lamb','^hyper light drifter','^nuclear throne','^wizard of legend','^ravenswatch','^moonlighter','^diablo']},
  {set:'held-out',id:'wikidata-Q28234671',name:'Super Mario Odyssey',expect:['^banjo-(?:kazooie|tooie)','^a hat in time','^spyro','^crash bandicoot','^donkey kong 64','^yooka-laylee','^psychonauts','^jak and daxter','^ratchet (?:&|and) clank','^sly ','^rayman','^astro','^kirby','^sonic','^conker']},
  {set:'held-out',id:'steam-883710',name:'Resident Evil 2',expect:['^dead space','^silent hill','^the evil within','^alien: isolation','^alan wake','^the callisto protocol','^dino crisis','^outlast','^amnesia','^the last of us','^signalis','^tormented souls','^parasite eve','^alone in the dark']},
  {set:'held-out',id:'steam-255710',name:'Cities: Skylines',expect:['^simcity','^tropico','^anno ','^transport fever','^workers (?:&|and) resources','^frostpunk','^banished','^surviving mars','^farthest frontier','^timberborn','^manor lords','^urbek','^citystate','^aven colony']},
  {set:'held-out',id:'steam-753640',name:'Outer Wilds',expect:['^subnautica','^the witness','^return of the obra dinn','^firewatch','^myst','^riven','^heaven\'s vault','^tunic','^the talos principle','^no man\'s sky','^journey','^chants of sennaar','^the forgotten city','^obduction','^what remains of edith finch']},
  {set:'held-out',id:'steam-268500',name:'XCOM® 2',expect:['^phoenix point','^gears tactics','^xenonauts','^jagged alliance','^wasteland','^battletech','^mutant year zero','^warhammer 40,000: (?:mechanicus|chaos gate)','^phantom doctrine','^into the breach','^hard west','^invisible, inc','^fire emblem','^marvel\'s midnight suns','^shadowrun','^valkyria chronicles']},
  {set:'held-out',id:'wikidata-Q17185964',name:'The Legend of Zelda: Breath of the Wild',expect:['^genshin impact','^immortals fenyx rising','^[oō]kami','^horizon zero dawn','^elden ring','^xenoblade chronicles','^shadow of the colossus','^the elder scrolls','^tunic','^darksiders','^ghost of tsushima','^dragon\'s dogma','^sable','^oceanhorn','^beyond good (?:&|and) evil']},
  {set:'held-out',id:'wikidata-Q18345763',name:'Gran Turismo 7',expect:['^forza','^assetto corsa','^project cars','^grid','^need for speed','^driveclub','^f1 ','^iracing','^rfactor','^raceroom','^dirt','^ridge racer','^automobilista','^test drive','^enthusia']},
];

const normalize=value=>String(value??'').normalize('NFKD').replace(/\p{M}/gu,'').replace(/[™®©]/g,'').replace(/[’`]/g,"'").toLowerCase().trim();
const tagKey=value=>String(value??'').toLowerCase().replace(/&/g,' and ').replace(/[^a-z0-9]+/g,' ').trim();
// Labels that say how or where a game is sold or played, not what it is.
const NON_SPECIFIC=new Set(['action','adventure','rpg','strategy','simulation','casual','indie','singleplayer','single player','multiplayer','2d','3d','great soundtrack','early access','free to play','controller','co op','online co op','local co op','local multiplayer','steam machine','steam deck','family friendly','moddable','remake','classic','funny','replay value']);
const specificTags=game=>new Set([...(game.tags||[]),...(game.genres||[])].map(tagKey).filter(tag=>tag&&!NON_SPECIFIC.has(tag)));
const EDITION=/\b(?:remaster(?:ed)?|definitive|enhanced|complete|ultimate|deluxe|gold|goty|game of the year|special|anniversary|collector'?s|director'?s cut|final cut|royal|hd|redux|reloaded|legacy|classic|edition|version|collection|bundle|remake|vr)\b/g;
const baseTitle=game=>normalize(game.name).replace(/\(\d{4}\)/g,' ').replace(EDITION,' ').replace(/[^a-z0-9]+/g,' ').trim();
// "Series" is deliberately crude: text before a subtitle with trailing sequel
// numbers removed. It only flags likely same-series leaks for inspection.
const seriesKey=game=>normalize(game.name).replace(EDITION,' ').split(/\s*[:–—]\s+|\s+-\s+/)[0].replace(/[^a-z0-9]+/g,' ').replace(/(?:\s+(?:\d+|[ivx]+))+$/,'').trim();
const NON_GAME=/\b(?:soundtrack|ost|artbook|art book|season pass|year one pass|expansion pass|dlc|demo|dedicated server|sdk|editor|wallpaper|benchmark|trailer|playtest|server)\b/i;
const mean=values=>values.length?values.reduce((sum,value)=>sum+value,0)/values.length:0;
const fixed=(value,digits=3)=>Number(value).toFixed(digits);
const jaccard=(a,b)=>{const A=new Set(a),B=new Set(b);let both=0;for(const x of A)if(B.has(x))both++;const union=A.size+B.size-both;return union?both/union:1;};

export function loadGames(){
  const source=readCatalog();
  // Use exactly the records the runtime build prepares.
  const games=applyIdentityReview(Array.isArray(source)?source:source.games,readIdentityReview()).games;
  const embeddings=loadGameEmbeddings(games);
  if(!embeddings)throw Error('The release embedding vectors are missing. See scripts/LAYOUT.md for rebuild instructions.');
  return prepareGames(games,{embeddings:embeddings.index});
}

function seedReport(games,byId,seed,popularityWeight){
  const query=byId.get(seed.id);
  if(!query)throw Error(`Evaluation seed is missing from the catalog: ${seed.id} (${seed.name})`);
  if(query.name!==seed.name)throw Error(`Evaluation seed changed identity: ${seed.id} is "${query.name}", expected "${seed.name}"`);
  const franchise=getFranchise(query),same=game=>franchise&&getFranchise(game)===franchise;
  const patterns=seed.expect.map(source=>new RegExp(source,'i'));
  const eligible=patterns.map(pattern=>games.some(game=>game.id!==query.id&&!same(game)&&pattern.test(normalize(game.name))));
  const results=getRecommendations(query,games,{popularityWeight},DEEP);
  const hit=(limit,index)=>results.slice(0,limit).some(result=>patterns[index].test(normalize(result.game.name)));
  const total=eligible.filter(Boolean).length;
  const found=limit=>patterns.filter((_,index)=>eligible[index]&&hit(limit,index)).length;
  const onTarget=results.slice(0,TOP).filter(result=>patterns.some((pattern,index)=>eligible[index]&&pattern.test(normalize(result.game.name)))).length;
  return {query,results,total,found12:found(TOP),found24:found(DEEP),onTarget,
    missing:seed.expect.filter((_,index)=>eligible[index]&&!hit(DEEP,index)),absent:seed.expect.filter((_,index)=>!eligible[index])};
}

/** Fixed sample: the most prominent Steam and non-Steam records, by stable keys. */
export function aggregateSample(games,{steamCount=400,otherCount=150}={}){
  const order=(a,b)=>b[0]-a[0]||String(a[1].id).localeCompare(String(b[1].id));
  const steam=games.filter(game=>game.steamId).map(game=>[Number(game.popularity)||0,game]).sort(order).slice(0,steamCount).map(pair=>pair[1]);
  const other=games.filter(game=>!game.steamId).map(game=>[Number(game.audience?.score)||0,game]).sort(order).slice(0,otherCount).map(pair=>pair[1]);
  return {steam,other};
}

function aggregate(games,queries,popularityWeight){
  const rows=[];
  for(const query of queries){
    const results=getRecommendations(query,games,{popularityWeight},TOP),own=specificTags(query),lead=[...own].slice(0,5);
    if(!results.length){rows.push(null);continue;}
    const seenBase=new Set([baseTitle(query)]),seenSeries=new Set([seriesKey(query)]);
    let shared=0,coverage=0,sparse=0,low=0,duplicate=0,series=0,nonGame=0;
    for(const {game} of results){
      const theirs=specificTags(game);let both=0;for(const tag of own)if(theirs.has(tag))both++;
      shared+=both;coverage+=lead.length?lead.filter(tag=>theirs.has(tag)).length/lead.length:0;
      if((game.tags||[]).length<5)sparse++;
      if(both<2)low++;
      const base=baseTitle(game),key=seriesKey(game);
      if(seenBase.has(base))duplicate++;else seenBase.add(base);
      if(key&&seenSeries.has(key))series++;else seenSeries.add(key);
      if(NON_GAME.test(game.name))nonGame++;
    }
    const n=results.length;
    rows.push({count:n,shared:shared/n,coverage:coverage/n,sparse:sparse/n,low:low/n,duplicate:duplicate/n,series:series/n,nonGame:nonGame/n,rich:(query.tags||[]).length>=10});
  }
  const valid=rows.filter(Boolean),rich=valid.filter(row=>row.rich);
  return {queries:queries.length,answered:valid.length,meanResults:mean(valid.map(row=>row.count)),sharedSpecificTags:mean(valid.map(row=>row.shared)),leadTagCoverage:mean(valid.map(row=>row.coverage)),
    sparseShareForRichQueries:mean(rich.map(row=>row.sparse)),lowEvidenceShare:mean(valid.map(row=>row.low)),duplicateEditionShare:mean(valid.map(row=>row.duplicate)),sameSeriesShare:mean(valid.map(row=>row.series)),nonGameShare:mean(valid.map(row=>row.nonGame))};
}

function sliders(games,byId,seeds){
  const only=factor=>Object.fromEntries(FACTORS.map(name=>[name,name===factor?100:0]));
  const without=factor=>({...DEFAULT_WEIGHTS,[factor]:0}),raised=factor=>({...DEFAULT_WEIGHTS,[factor]:100});
  const ids=results=>results.map(result=>result.game.id);
  const pairOverlap=[],offEffect=Object.fromEntries(FACTORS.map(factor=>[factor,[]])),raisedEffect=Object.fromEntries(FACTORS.map(factor=>[factor,[]])),soloVsDefault=Object.fromEntries(FACTORS.map(factor=>[factor,[]])),soloCount=Object.fromEntries(FACTORS.map(factor=>[factor,[]]));
  for(const seed of seeds){
    const query=byId.get(seed.id),base=ids(getRecommendations(query,games,{},TOP));
    const solo=Object.fromEntries(FACTORS.map(factor=>[factor,ids(getRecommendations(query,games,{weights:only(factor)},TOP))]));
    for(let a=0;a<FACTORS.length;a++)for(let b=a+1;b<FACTORS.length;b++)if(solo[FACTORS[a]].length&&solo[FACTORS[b]].length)pairOverlap.push(jaccard(solo[FACTORS[a]],solo[FACTORS[b]]));
    for(const factor of FACTORS){
      offEffect[factor].push(1-jaccard(base,ids(getRecommendations(query,games,{weights:without(factor)},TOP))));
      raisedEffect[factor].push(1-jaccard(base,ids(getRecommendations(query,games,{weights:raised(factor)},TOP))));
      soloVsDefault[factor].push(jaccard(base,solo[factor]));soloCount[factor].push(solo[factor].length);
    }
  }
  return {singleFactorPairOverlap:mean(pairOverlap),
    perFactor:Object.fromEntries(FACTORS.map(factor=>[factor,{changeWhenOff:mean(offEffect[factor]),changeWhenRaised:mean(raisedEffect[factor]),soloOverlapWithDefault:mean(soloVsDefault[factor]),soloResults:mean(soloCount[factor])}]))};
}

/**
 * quick: tuned seeds only, a smaller aggregate sample and no slider section.
 * Use it while changing the model so held-out seeds stay unseen until the end.
 */
export function evaluate({lists=false,quick=false}={}){
  const seeds=quick?SEEDS.filter(seed=>seed.set==='tuned'):SEEDS,audiences=quick?[DEFAULT_POPULARITY_WEIGHT]:[DEFAULT_POPULARITY_WEIGHT,0];
  const games=loadGames(),byId=new Map(games.map(game=>[game.id,game]));
  const lines=[],summary={modelVersion:MODEL_VERSION,games:games.length,seeds:{},aggregate:{},sliders:null};
  lines.push(`Similarity evaluation${quick?' (quick: tuned seeds only)':''} — model ${MODEL_VERSION}, ${games.length} games`,'');
  for(const popularityWeight of audiences){
    const label=popularityWeight?`default audience preference (${popularityWeight})`:'audience preference off (0)';
    lines.push(`== Seeds, ${label} ==`,'set       seed                                      tags  on-target@12  found@12  found@24  eligible');
    const totals={};
    for(const seed of seeds){
      const report=seedReport(games,byId,seed,popularityWeight),bucket=totals[seed.set]??={onTarget:0,found12:0,found24:0,total:0,seeds:0};
      bucket.onTarget+=report.onTarget;bucket.found12+=report.found12;bucket.found24+=report.found24;bucket.total+=report.total;bucket.seeds++;
      lines.push(`${seed.set.padEnd(9)} ${seed.name.slice(0,41).padEnd(41)} ${String((report.query.tags||[]).length).padStart(4)}  ${String(report.onTarget).padStart(12)}  ${String(report.found12).padStart(8)}  ${String(report.found24).padStart(8)}  ${String(report.total).padStart(8)}`);
      if(lists&&popularityWeight){
        lines.push(`          top ${TOP}: ${report.results.slice(0,TOP).map(result=>result.game.name).join(' | ')}`);
        lines.push(`          not in top ${DEEP}: ${report.missing.join(', ')||'-'}${report.absent.length?`   (not in catalog or same franchise: ${report.absent.join(', ')})`:''}`);
      }
    }
    for(const [set,bucket] of Object.entries(totals)){
      const result={seeds:bucket.seeds,onTargetAt12:bucket.onTarget/(bucket.seeds*TOP),recallAt12:bucket.found12/bucket.total,recallAt24:bucket.found24/bucket.total};
      (summary.seeds[set]??={})[popularityWeight?'default':'noAudience']=result;
      lines.push(`TOTAL ${set}: on-target@12 ${fixed(result.onTargetAt12)}  expected found@12 ${bucket.found12}/${bucket.total} (${fixed(result.recallAt12)})  found@24 ${bucket.found24}/${bucket.total} (${fixed(result.recallAt24)})`);
    }
    lines.push('');
  }
  const sample=aggregateSample(games,quick?{steamCount:120,otherCount:60}:{});
  for(const [name,queries] of Object.entries(sample))for(const popularityWeight of audiences){
    const result=aggregate(games,queries,popularityWeight);(summary.aggregate[name]??={})[popularityWeight?'default':'noAudience']=result;
    lines.push(`== Aggregate top-${TOP}: ${queries.length} ${name==='steam'?'most-reviewed Steam games':'most-covered non-Steam games'}, audience preference ${popularityWeight} ==`);
    lines.push(`  queries answered            ${result.answered}/${result.queries} (mean results ${fixed(result.meanResults,2)})`);
    lines.push(`  shared specific tags        ${fixed(result.sharedSpecificTags,2)}   (higher is better)`);
    lines.push(`  lead-tag coverage           ${fixed(result.leadTagCoverage)}   (share of the query's first five specific tags present; higher is better)`);
    lines.push(`  low-evidence results        ${fixed(result.lowEvidenceShare)}   (fewer than two shared specific tags; lower is better)`);
    lines.push(`  sparse results, rich query  ${fixed(result.sparseShareForRichQueries)}   (result has under five tags; lower is better)`);
    lines.push(`  duplicate editions          ${fixed(result.duplicateEditionShare)}   (same base title as the query or an earlier result; lower is better)`);
    lines.push(`  same-series titles          ${fixed(result.sameSeriesShare)}   (title prefix repeats; lower is better)`);
    lines.push(`  non-game records            ${fixed(result.nonGameShare)}   (soundtracks, passes, tools; lower is better)`,'');
  }
  if(quick)return {text:lines.join('\n'),summary};
  const slider=sliders(games,byId,seeds);summary.sliders=slider;
  lines.push(`== Sliders over all ${seeds.length} seeds, top-${TOP} ==`);
  lines.push(`  overlap between two single-factor lists  ${fixed(slider.singleFactorPairOverlap)}   (Jaccard; lower means the six sliders select more distinct games)`);
  lines.push('  change = 1 - Jaccard between the default list and the list with one slider moved; higher means the slider matters more','  factor       change when off   change at 100   solo overlap with default   solo results');
  for(const factor of FACTORS){const row=slider.perFactor[factor];lines.push(`  ${factor.padEnd(12)} ${fixed(row.changeWhenOff).padStart(15)}   ${fixed(row.changeWhenRaised).padStart(13)}   ${fixed(row.soloOverlapWithDefault).padStart(25)}   ${fixed(row.soloResults,1).padStart(12)}`);}
  lines.push('');
  return {text:lines.join('\n'),summary};
}

if(import.meta.url===`file://${process.argv[1]}`){
  const args=process.argv.slice(2),out=args.includes('--out')?args[args.indexOf('--out')+1]:null;
  const {text,summary}=evaluate({lists:args.includes('--lists'),quick:args.includes('--quick')});
  const output=args.includes('--json')?JSON.stringify(summary,null,2)+'\n':text;
  if(out)fs.writeFileSync(out,output);
  process.stdout.write(output);
}
