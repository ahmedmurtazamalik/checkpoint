import assert from 'node:assert/strict';
import fs from 'node:fs';
import {test} from 'node:test';
import {readCatalog} from '../scripts/catalog-source.mjs';
import {FACTORS,DEFAULT_WEIGHTS,DEFAULT_POPULARITY_WEIGHT,PRESETS,prepareGames,similarityScore,scoreGames,getRecommendations,audienceScore,receptionScore,matchesFilters} from '../dist/similarity.js';
import {createRuntime} from '../server/runtime.js';
import {MAGIC,FORMAT_VERSION,align4,normalize,shardFor} from '../server/packed-format.js';

const fixture=(id,tags,audience=.6)=>({id,name:`Fixture ${id}`,tags,genres:[],platforms:['Nintendo Switch'],year:2000,
  steamId:null,positive:null,negative:null,reviewCount:null,rating:null,popularity:.6,audience:{score:audience}});
const only=factor=>Object.fromEntries(FACTORS.map(f=>[f,f===factor?100:0]));

// Build a small actual packed index rather than mocking the server's scorer.
// This fixture exercises the same binary reader, postings and detail hydration
// as production without rebuilding or modifying the shared application assets.
async function packedRuntime(games){
  const vocabulary=[];let nonzeros=0;
  for(const game of games)for(const factor of FACTORS){
    const vector=game._vectors[factor];nonzeros+=vector.keys.length;
    vector.keys.forEach((key,index)=>{vocabulary[key]=game._terms[factor][index].key;});
  }
  const count=games.length,vocabularySize=vocabulary.length,termCount=vocabularySize*FACTORS.length;
  const counts=new Uint32Array(termCount),knownMasks=new Uint8Array(count);
  const audiences=new Float32Array(count),receptions=new Float32Array(count),popularities=new Float32Array(count),positives=new Uint32Array(count),years=new Uint16Array(count),ratings=new Float32Array(count);
  const dictionaries={tags:[],genres:[],platforms:[]},collectionValues={tags:[],genres:[],platforms:[]},collectionOffsets={tags:[0],genres:[0],platforms:[0]};
  games.forEach((game,index)=>{
    FACTORS.forEach((factor,f)=>{if(game._vectors[factor].keys.length)knownMasks[index]|=1<<f;for(const key of game._vectors[factor].keys)counts[f*vocabularySize+key]++;});
    audiences[index]=audienceScore(game);receptions[index]=receptionScore(game);popularities[index]=game._popularity;positives[index]=game.positive||0;years[index]=game.year||0;ratings[index]=game.rating??-1;
    for(const kind of Object.keys(dictionaries)){
      for(const value of game[kind]||[]){const label=normalize(value);let key=dictionaries[kind].indexOf(label);if(key<0){key=dictionaries[kind].length;dictionaries[kind].push(label);}collectionValues[kind].push(key);}
      collectionOffsets[kind].push(collectionValues[kind].length);
    }
  });
  const postingOffsets=new Uint32Array(termCount+1);
  for(let i=0;i<termCount;i++)postingOffsets[i+1]=postingOffsets[i]+counts[i];
  const cursor=postingOffsets.slice(0,-1),postingDocs=new Uint32Array(nonzeros),postingValues=new Float32Array(nonzeros);
  games.forEach((game,index)=>FACTORS.forEach((factor,f)=>game._vectors[factor].keys.forEach((key,k)=>{const slot=cursor[f*vocabularySize+key]++;postingDocs[slot]=index;postingValues[slot]=game._vectors[factor].values[k];})));
  // Discovery series and repeated titles, numbered as the runtime build does.
  const seriesIds=new Uint16Array(count),titleIds=new Uint16Array(count),seriesKeys=new Map(),titleKeys=new Map(),titleCounts=new Map();
  const corroboratedEditionIds=Uint32Array.from(games,game=>game._corroboratedEdition);
  for(const game of games)titleCounts.set(game._title,(titleCounts.get(game._title)||0)+1);
  games.forEach((game,index)=>{
    if(game._series){if(!seriesKeys.has(game._series))seriesKeys.set(game._series,seriesKeys.size+1);seriesIds[index]=seriesKeys.get(game._series);}
    if(game._title&&titleCounts.get(game._title)>1){if(!titleKeys.has(game._title))titleKeys.set(game._title,titleKeys.size+1);titleIds[index]=titleKeys.get(game._title);}
  });
  const arrays={postingOffsets,postingDocs,postingValues,knownMasks,audiences,receptions,popularities,positives,years,ratings,seriesIds,titleIds,corroboratedEditionIds};
  for(const kind of Object.keys(dictionaries)){arrays[`${kind}Offsets`]=new Uint32Array(collectionOffsets[kind]);arrays[`${kind}Values`]=new Uint16Array(collectionValues[kind]);}
  const schema={count,vocabularySize,termCount,nonzeros,sections:{}},types={u32:Uint32Array,u16:Uint16Array,u8:Uint8Array,f32:Float32Array};let bytes=32;
  for(const [name,array]of Object.entries(arrays)){bytes=align4(bytes);schema.sections[name]={offset:bytes,length:array.length,type:Object.keys(types).find(type=>array instanceof types[type])};bytes+=array.byteLength;}
  const packed=new ArrayBuffer(align4(bytes));new Uint32Array(packed,0,8).set([MAGIC,FORMAT_VERSION,count,vocabularySize,termCount,nonzeros,0,0]);
  for(const [name,array]of Object.entries(arrays))new Uint8Array(packed,schema.sections[name].offset,array.byteLength).set(new Uint8Array(array.buffer,array.byteOffset,array.byteLength));
  const shards=new Map();
  for(const game of games){const shard=shardFor(game.id);if(!shards.has(shard))shards.set(shard,{});shards.get(shard)[game.id]={game,query:FACTORS.map(f=>({...game._vectors[f],terms:game._terms[f]}))};}
  const assets=new Map([['/features',packed],['/index',{rows:games.map(g=>[g.id,g.name,g.franchise||null,g.steamId||null,null,0,null,g.editionKey||null]),dictionaries,vocabulary}]]);
  for(const [id,shard]of shards)assets.set(`/fixture/details/${id}.json`,shard);
  const config={manifest:{version:'synthetic-confidence',count},base:'/fixture',serverIndexUrl:'/index',schema,featureBytes:packed.byteLength,
    featureParts:[{url:'/features',offset:0,bytes:packed.byteLength}],defaults:DEFAULT_WEIGHTS,defaultPopularity:DEFAULT_POPULARITY_WEIGHT};
  return createRuntime(config,async path=>assets.has(path)?new Response(assets.get(path) instanceof ArrayBuffer?assets.get(path):JSON.stringify(assets.get(path))):new Response('Not found',{status:404}));
}

test('one shared annotation stays uncertain even when both records are sparse',()=>{
  const games=prepareGames([fixture('single-a',['Sports']),fixture('single-b',['Sports']),fixture('rich',['Fighting','Platformer','Parkour']),fixture('empty',[])]);
  const weak=similarityScore(games[0],games[1]);
  assert.ok(weak>0&&weak<.5,`a sole shared genre is weak evidence (${weak})`);
  assert.equal(weak,similarityScore(games[1],games[0]),'confidence must be symmetric');
  assert.ok(similarityScore(games[2],games[2])>.99,'several corroborating facts can establish full confidence');
  assert.equal(similarityScore(games[0],games[3]),0,'absent evidence cannot invent similarity');
});

test('concept expansion and repeated factors do not multiply the same source fact',()=>{
  const games=prepareGames([fixture('genre-a',['Metroidvania']),fixture('genre-b',['Metroidvania']),fixture('simple-a',['Sports']),fixture('simple-b',['Sports']),fixture('general-a',['Action']),fixture('general-b',['Action']),fixture('brawler-a',['Beat em up']),fixture('brawler-b',['Beat em up'])]);
  assert.ok(Math.abs(similarityScore(games[0],games[1])-similarityScore(games[2],games[3]))<1e-12,
    'one genre expanded into concepts and four factor blocks is still one annotation');
  assert.ok(similarityScore(games[4],games[5])<similarityScore(games[2],games[3]),'general labels provide less corroboration');
  assert.ok(Math.abs(similarityScore(games[6],games[7])-similarityScore(games[2],games[3]))<1e-12,
    'the brawler concept remains one source fact for confidence');
});

test('nearly disabled factors cannot add substantial confidence',()=>{
  const games=prepareGames([fixture('q',['Tennis','Sports','Story Rich']),fixture('candidate',['Tennis','Sports','Story Rich'])]);
  const gameplay=only('gameplay'),tinyStory={...gameplay,story:.001};
  assert.ok(Math.abs(similarityScore(games[0],games[1],gameplay)-similarityScore(games[0],games[1],tinyStory))<.001);
});

test('corroborated sport beats a popular generic match while popularity still distinguishes equally supported peers',()=>{
  const games=prepareGames([fixture('q',['Tennis','Sports']),fixture('specific',['Tennis','Sports'],.28),fixture('generic',['Sports'],.97),fixture('niche',['Tennis','Sports'],.01)]);
  for(const popularityWeight of [.58,.75]){
    const ranked=getRecommendations(games[0],games,{popularityWeight},10).map(r=>r.game.id);
    assert.ok(ranked.indexOf('specific')<ranked.indexOf('generic'),'one generic annotation must not beat the matching sport');
    assert.ok(ranked.indexOf('specific')<ranked.indexOf('niche'),'audience preference still matters among equally supported matches');
  }
  const consoleScore=scoreGames(games[0],games[1],DEFAULT_WEIGHTS,0);
  const steam={...fixture('steam',['Tennis','Sports']),steamId:123,positive:40000,negative:10000,rating:80};
  prepareGames([games[0],games[1],steam]);
  assert.equal(similarityScore(games[0],games[1]),similarityScore(games[0],steam),'missing Steam reviews never change content confidence');
  assert.ok(consoleScore.similarity>0);
});

test('factual source descriptions can distinguish skating disciplines without using display summaries',async()=>{
  const query={...fixture('inline-query',['Sports','Skating']),description:'Players use inline skates to cross the city.'};
  const inline={...fixture('inline-peer',['Sports','Skating']),description:'Perform tricks in an inline skating game.'};
  const winter={...fixture('winter',['Sports','Skating']),description:'A winter sports collection includes ice skating.',discoveryDescription:'An inline skating game.'};
  const comparison={...fixture('comparison',['Sports','Skating']),description:'Unlike inline skating games, players compete on an ice rink.'};
  const games=prepareGames([query,inline,winter,comparison]);
  assert.ok(similarityScore(games[0],games[1])>similarityScore(games[0],games[2]));
  assert.ok(!games[2]._terms.gameplay.some(term=>term.key==='cue:inline skating'),'display summaries never supply mechanic evidence');
  assert.ok(!games[3]._terms.gameplay.some(term=>term.key==='cue:inline skating'),'comparisons do not assert a mechanic');
  const runtime=await packedRuntime(games);
  const actual=await runtime.recommendations({id:query.id,popularityWeight:0,limit:3});
  assert.equal(actual.results[0].game.id,'inline-peer');
  const expected=scoreGames(games[0],games[1],DEFAULT_WEIGHTS,0);
  assert.ok(Math.abs(actual.results[0].similarity-expected.similarity)<1e-6,'packed cue confidence matches the reference model');
});

test('reviewed genre claims and direct introductions add a platform-fighter cue, while negations do not',()=>{
  const reviewed={...fixture('reviewed',['Fighting','Platformer']),source:{originalGenres:['platform fighter'],mechanicTagEvidence:[]},description:'A crossover fighting game.'};
  const direct={...fixture('direct',['Fighting','Platformer']),description:'A platform fighter for local or online matches.'};
  const negated={...fixture('negated',['Fighting','Platformer']),description:'This is not a platform fighter; it is a story game.'};
  const games=prepareGames([reviewed,direct,negated]);
  for(const game of games.slice(0,2))assert.ok(game._terms.gameplay.some(term=>term.key==='cue:platform fighter'));
  assert.ok(!games[2]._terms.gameplay.some(term=>term.key==='cue:platform fighter'));
});

test('specific source subgenres enter recommendations without changing catalog filters',async()=>{
  const tags=['Racing','Combat Racing'];
  const [claimed,affirmed,negated,displayOnly,souls]=prepareGames([
    {...fixture('claimed',tags),source:{originalGenres:['kart racing game','mascot racer']},description:'2014 racing video game'},
    {...fixture('affirmed',tags),description:'This is a 2012 kart racing video game.'},
    {...fixture('negated',tags),description:'This is not a kart racing game.'},
    {...fixture('display-only',tags),discoveryDescription:'This is a kart racing game.'},
    {...fixture('souls',['Action RPG','Melee']),source:{originalGenres:['soulslike','dark fantasy video game']}},
  ]);
  const matching=(game,factor,tag)=>game._terms[factor].filter(term=>term.key===`tag:${tag}`);
  assert.equal(matching(claimed,'gameplay','kart racing').length,1,'source aliases collapse into one genre signal');
  assert.equal(matching(affirmed,'gameplay','kart racing').length,1);
  assert.equal(matching(negated,'gameplay','kart racing').length,0);
  assert.equal(matching(displayOnly,'gameplay','kart racing').length,0);
  assert.equal(matching(souls,'combat','souls like').length,1);
  assert.equal(matching(souls,'atmosphere','dark fantasy').length,1);
  assert.deepEqual(claimed.tags,tags);
  assert.equal(matchesFilters(claimed,{genres:['Kart Racing']}),false,'source terms do not change catalog filters');
  assert.ok(similarityScore(claimed,affirmed)>similarityScore(claimed,negated));
  const runtime=await packedRuntime([claimed,affirmed,negated,displayOnly,souls]);
  assert.equal((await runtime.recommendations({id:claimed.id,limit:1})).results[0].game.id,affirmed.id);
});

test('packed scoring matches symmetric evidence confidence for sparse and rich metadata under custom weights',async()=>{
  const games=prepareGames([fixture('q',['Tennis','Sports','Story Rich']),fixture('specific',['Tennis','Sports'],.28),fixture('generic',['Sports'],.97),
    fixture('general',['Action']),fixture('fighter',['Fighting','Platformer','Parkour']),fixture('related',['Metroidvania','Platformer','Parkour']),fixture('empty',[])]);
  const runtime=await packedRuntime(games);
  for(const query of games)for(const options of [{},{popularityWeight:.75},{weights:only('gameplay'),popularityWeight:0},{weights:PRESETS.story},{weights:{...only('gameplay'),story:.001}},{weights:only('atmosphere')}]){
    const expected=getRecommendations(query,games,options,20),actual=await runtime.recommendations({id:query.id,...options,limit:20});
    assert.deepEqual(actual.results.map(r=>r.game.id),expected.map(r=>r.game.id),`${query.id}: exact sparse/rich packed ordering`);
    actual.results.forEach((result,index)=>{
      assert.ok(Math.abs(result.similarity-expected[index].similarity)<1e-6,'packed confidence similarity');
      assert.ok(Math.abs(result.score-expected[index].score)<1e-6,'packed confidence final score');
    });
  }
});

test('packed discovery matches title-derived series, edition exclusion and evidence-scaled factors',async()=>{
  const tags=['Racing','Driving','Arcade'],named=(id,name,extra={})=>({...fixture(id,tags),name,...extra});
  const description='Drive in point-to-point races against the clock. Compete on four distinct tracks and upgrade your garage between tours to improve your car.';
  const games=prepareGames([
    named('query','Rally Kings: Definitive Edition'),named('same-game','Rally Kings'),named('sequel','Rally Kings 2',{audience:{score:.9}}),named('spin-off','Rally Kings: Dirt Days'),
    named('owned','Mud League',{franchise:'Mud League'}),named('owned-sequel','Mud League 2'),named('other','Gravel Stars'),
    named('dust-1997','Dust Burst (1997)'),named('dust-2001','Dust Burst (2001)'),
    named('sprinter-base','Dirt Sprinter',{description}),named('sprinter-copy','Dirt Sprinter',{description}),
    {...fixture('thin',['Racing']),name:'One Label'},{...fixture('story',['Racing','Story Rich','Choices Matter','Multiple Endings']),name:'Racing Drama'},
  ]);
  const runtime=await packedRuntime(games);
  for(const query of games)for(const options of [{},{popularityWeight:0},{includeFranchise:true},{diversifyFranchises:false},{weights:only('gameplay')},{weights:{...only('story'),gameplay:5}}]){
    const expected=getRecommendations(query,games,options,20),actual=await runtime.recommendations({id:query.id,...options,limit:20});
    assert.deepEqual(actual.results.map(r=>r.game.id),expected.map(r=>r.game.id),`${query.id}: packed series ordering ${JSON.stringify(options)}`);
    actual.results.forEach((result,index)=>{
      assert.ok(Math.abs(result.similarity-expected[index].similarity)<1e-6,'packed evidence-scaled similarity');
      assert.ok(Math.abs(result.score-expected[index].score)<1e-6,'packed final score');
      assert.deepEqual(result.reasons,expected[index].reasons);
    });
  }
  const ids=(await runtime.recommendations({id:'query',limit:20})).results.map(r=>r.game.id);
  assert.ok(!ids.includes('same-game'),'another edition of the selected game is not recommended');
  assert.equal(ids.filter(id=>['sequel','spin-off'].includes(id)).length,1,'one installment represents a title-derived series');
  assert.equal(ids.filter(id=>['owned','owned-sequel'].includes(id)).length,1,'an untagged sequel joins its source franchise for diversification');
  assert.ok(ids.includes('dust-1997')&&ids.includes('dust-2001'),'two independent games sharing a name stay discoverable');
  assert.ok((await runtime.recommendations({id:'dust-1997',limit:20})).results.some(result=>result.game.id==='dust-2001'),
    'an unrelated same-name game is not treated as an edition of the query');
  assert.equal(ids.filter(id=>id==='sprinter-base'||id==='sprinter-copy').length,1,'records backed by the same source copy keep one representative');
  assert.ok(!(await runtime.recommendations({id:'sprinter-base',limit:20})).results.some(result=>result.game.id==='sprinter-copy'),
    'the same release recorded twice is excluded when selected');
});

test('Nintendo family includes explicit historical hardware in reference and packed filtering',async()=>{
  const hardware=['Game & Watch series','Famicom Disk System','iQue Player','NES Classic Edition','Super NES Classic Edition'];
  const query=fixture('query',['Puzzle','Logic','Strategy']);
  const games=prepareGames([query,...hardware.map((platform,index)=>({...fixture(`nintendo-${index}`,['Puzzle','Logic','Strategy']),platforms:[platform]})),
    {...fixture('unrelated',['Puzzle','Logic','Strategy']),platforms:['Watch OS']},
    {...fixture('suffix',['Puzzle','Logic','Strategy']),platforms:['iQue Player emulator']}]);
  const runtime=await packedRuntime(games),options={filters:{platform:'nintendo'},popularityWeight:0};
  for(const game of games.slice(1,hardware.length+1))assert.ok(matchesFilters(game,options.filters),`${game.platforms[0]} belongs to Nintendo`);
  assert.ok(!matchesFilters(games.at(-1),options.filters),'a matching phrase inside an unknown platform cannot qualify');
  assert.ok(!matchesFilters(games.at(-2),options.filters),'a generic watch is not Game & Watch hardware');
  const expected=getRecommendations(query,games,options,20),actual=await runtime.recommendations({id:query.id,...options,limit:20});
  assert.equal(expected.length,hardware.length);
  assert.deepEqual(actual.results.map(r=>r.game.id),expected.map(r=>r.game.id));
});

test('reviewed edition keys collapse related installments and search aliases',async()=>{
  const games=prepareGames([
    {...fixture('standard',['Action','Adventure']),name:'Series 3 Standard',year:2000,franchise:'Series 3',editionKey:'series3:standard'},
    {...fixture('complete',['Action','Adventure']),name:'Series 3 Complete',year:2001,franchise:'Series 3',editionKey:'series3:standard'},
    {...fixture('legacy',['Action','Adventure']),name:'Series 3 Legacy',year:1999,franchise:'Series 3',editionKey:'series3:legacy'},
  ]);
  const runtime=await packedRuntime(games);
  assert.deepEqual((await runtime.game('standard')).related.map(game=>game.id),['legacy']);
  assert.deepEqual(runtime.search('Series 3',10).games.map(game=>game.id),['complete','legacy']);
  assert.deepEqual(runtime.search('Series 3 Standard',10).games.map(game=>game.id),['standard']);
});

test('real console neighborhoods prefer platform fighters and tennis peers over generic matches',t=>{
  let source=readCatalog();if(!Array.isArray(source))source=source.games;
  // During the additive build, the frozen wave is available before canonical
  // data is replaced. A clean release checkout uses only its tracked catalog.
  const wave=new URL('../.cache/console-expansion/wave1-catalog.json',import.meta.url);
  if(!source.some(g=>g.name==='Super Smash Bros. Ultimate')&&fs.existsSync(wave))source=JSON.parse(fs.readFileSync(wave,'utf8'));
  if(!source.some(g=>g.name==='Super Smash Bros. Ultimate')){t.skip('Console expansion has not been built in this checkout');return;}
  const games=prepareGames(source),find=name=>{const game=games.find(g=>g.name===name);assert.ok(game,`console benchmark ${name} is present`);return game;};
  for(const popularityWeight of [.58,.75]){
    const smash=find('Super Smash Bros. Ultimate'),fighters=getRecommendations(smash,games,{popularityWeight},100);
    assert.ok(fighters[0].game._tags.includes('fighting'),'a source-tagged fighter should lead the platform-fighting neighborhood');
    for(const peer of ['PlayStation All-Stars Battle Royale','Brawlhalla']){
      assert.ok(fighters.some(r=>r.game.name===peer),`platform fighter ${peer} remains discoverable`);
      assert.ok(scoreGames(smash,find(peer),DEFAULT_WEIGHTS,popularityWeight).score>scoreGames(smash,find('Super Mario 3D World'),DEFAULT_WEIGHTS,popularityWeight).score);
    }
    assert.ok(scoreGames(smash,find('Rivals of Aether'),DEFAULT_WEIGHTS,popularityWeight).score>scoreGames(smash,find('Shrek: Hassle at the Castle'),DEFAULT_WEIGHTS,popularityWeight).score,
      'a source-described platform fighter should outrank a beat-em-up with a secondary arena mode');
    const tennis=find('Mario Power Tennis'),sports=getRecommendations(tennis,games,{popularityWeight},100);
    assert.ok(sports[0].game._tags.includes('tennis'),'a source-tagged tennis peer must lead generic sports even with strong popularity influence');
    // Discovery keeps one installment per series, so the benchmark is checked
    // by name without diversification and by series in the default list.
    assert.ok(getRecommendations(tennis,games,{popularityWeight,diversifyFranchises:false},100).some(r=>r.game.name==='Top Spin 4'),'the matching tennis benchmark remains discoverable');
    assert.ok(sports.some(r=>/^Top Spin\b/.test(r.game.name)),'the Top Spin series keeps a representative in the diversified list');
    assert.ok(scoreGames(tennis,find('Top Spin 4'),DEFAULT_WEIGHTS,popularityWeight).score>scoreGames(tennis,find('Pong'),DEFAULT_WEIGHTS,popularityWeight).score);
    const skating=find('Jet Set Radio Future');
    assert.ok(scoreGames(skating,find('Aggressive Inline'),DEFAULT_WEIGHTS,popularityWeight).score>scoreGames(skating,find("Nagano Winter Olympics '98"),DEFAULT_WEIGHTS,popularityWeight).score,
      'an inline-skating peer should outrank a multi-event winter sports game');
    if(popularityWeight===.58)assert.ok(scoreGames(skating,find('On a Roll'),DEFAULT_WEIGHTS,popularityWeight).score>scoreGames(skating,find("Nagano Winter Olympics '98"),DEFAULT_WEIGHTS,popularityWeight).score,
      'the default preference should keep a niche inline-skating peer ahead of generic sports');
    const brawler=find('Guardian Heroes');
    assert.ok(scoreGames(brawler,find('Castle Crashers®'),DEFAULT_WEIGHTS,popularityWeight).score>scoreGames(brawler,find('Diablo III'),DEFAULT_WEIGHTS,popularityWeight).score,
      'shared beat-em-up combat should outrank a generic action RPG match');
  }
  assert.ok(similarityScore(find('Jet Set Radio Future'),find('Pong'))<.4,'generic Sports alone is insufficient evidence for a strong skating-game match');
});
