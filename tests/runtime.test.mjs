import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {gunzipSync} from 'node:zlib';
import {fileURLToPath} from 'node:url';
import {readCatalog} from '../scripts/catalog-source.mjs';
import {applyIdentityReview,readIdentityReview} from '../scripts/identity-review.mjs';
import {loadGameEmbeddings} from '../scripts/game-embeddings.mjs';
import {prepareGames,getRecommendations,DEFAULT_WEIGHTS,FACTORS,PRESETS,matchesFilters,getFranchise,audienceScore} from '../dist/similarity.js';
import {searchAliases} from '../dist/search-aliases.js';
import {createRuntime,validateOptions,ApiError} from '../server/runtime.js';
import {shardFor} from '../server/packed-format.js';
import {createHandler} from '../server/worker.js';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const config=JSON.parse(await fs.readFile(path.join(root,'server/runtime-config.json'),'utf8'));
const client=path.join(root,'dist/client');
let assetReads=0,activeDetailReads=0,maxDetailReads=0;
const asset=async pathname=>{assetReads++;const detail=pathname.includes('/details/');if(detail){activeDetailReads++;maxDetailReads=Math.max(maxDetailReads,activeDetailReads);}try{return new Response(await fs.readFile(path.join(client,pathname)));}catch{return new Response('Not found',{status:404});}finally{if(detail)activeDetailReads--;}};
const env={ASSETS:{fetch:request=>asset(new URL(request.url).pathname)}};
const runtime=await createRuntime(config,asset);
const source=readCatalog();
const identityReview=applyIdentityReview(Array.isArray(source)?source:source.games,readIdentityReview());
const catalog=identityReview.games;
const embeddingAsset=loadGameEmbeddings(catalog);
assert.equal(Boolean(config.schema.sections.embeddings),Boolean(embeddingAsset),'Build packed features from the current catalog embedding assets');
if(embeddingAsset){
  assert.equal(config.schema.sections.embeddings.type,'i8');
  assert.equal(config.schema.sections.embeddings.length,embeddingAsset.index.values.length);
  assert.equal(config.schema.embeddingDimensions,embeddingAsset.index.dimensions);
}
const games=prepareGames(catalog,{embeddings:embeddingAsset?.index,embeddingWeight:config.embeddingWeight});
assert.equal(runtime.stats.count,games.length);
const query=games.find(game=>game.name==='Hollow Knight')||games[0];

for(const options of [
  {},
  {weights:PRESETS.atmosphere,popularityWeight:0},
  {weights:PRESETS.story,popularityWeight:1,filters:{platform:'windows',minYear:2010,minRating:75}},
  {weights:Object.fromEntries(Object.keys(DEFAULT_WEIGHTS).map(key=>[key,key==='combat'?100:0])),filters:{mode:'singleplayer',hideAdult:true}},
  {filters:{genres:['Metroidvania'],platforms:['PC'],minPopularity:.2}},
]){
  const expected=getRecommendations(query,games,options,24);
  const actual=await runtime.recommendations({id:query.id,...options,limit:24});
  assert.deepEqual(actual.results.map(result=>result.game.id),expected.map(result=>result.game.id),'Packed exact scoring must agree with the source model');
  for(let index=0;index<actual.results.length;index++){
    assert.ok(Math.abs(actual.results[index].score-expected[index].score)<1e-6);
    assert.ok(Math.abs(actual.results[index].similarity-expected[index].similarity)<1e-6);
    assert.deepEqual(actual.results[index].reasons,expected[index].reasons);
  }
  assert.equal(actual.compared,games.length-1);
  console.log(`PASS exact catalog-wide scoring parity (${options.weights?'custom weights':'default'}, ${actual.elapsedMs} ms)`);
}
const consoleQuery=games.find(game=>!game.steamId&&game.name==='Bloodborne')||games.find(game=>!game.steamId);
if(consoleQuery)for(const options of [{popularityWeight:1},{weights:PRESETS.gameplay,filters:{platform:'pc'}}]){
  const expected=getRecommendations(consoleQuery,games,options,12),actual=await runtime.recommendations({id:consoleQuery.id,...options,limit:12});
  assert.equal(consoleQuery.rating,null);
  assert.deepEqual(actual.results.map(result=>result.game.id),expected.map(result=>result.game.id),'Console queries must use the same cross-source audience and factor scoring');
  actual.results.forEach((result,index)=>assert.ok(Math.abs(result.score-expected[index].score)<1e-6));
}
if(consoleQuery)console.log(`PASS console query scoring and PC-filter parity (${consoleQuery.name})`);
for(const filters of [{platform:'playstation'},{platform:'nintendo'},{platform:'xbox'},{platform:'sega'},{platform:'pc'},{platform:'mac'}, {genres:['RPG']},{minYear:2020,minRating:90}]){
  const filter=runtime.filterFor(filters);
  assert.deepEqual(games.map((game,index)=>filter(index)),games.map(game=>matchesFilters(game,filters)),`Filter parity: ${JSON.stringify(filters)}`);
}
console.log('PASS platform family and metadata filter parity');

const zeros=Object.fromEntries(Object.keys(DEFAULT_WEIGHTS).map(key=>[key,0]));
assert.deepEqual((await runtime.recommendations({id:query.id,weights:zeros})).results,[]);
const details=await runtime.game(query.id);
assert.equal(details.game.name,query.name);
assert.ok(details.related.every(game=>game.id!==query.id&&game.franchise===details.game.franchise));
for(const [selected,edition,key] of [
  ['steam-200260','steam-57400','batman-arkham-city'],
  ['steam-228200','steam-4560','company-of-heroes-original'],
  ['steam-65790','steam-594550','operation-flashpoint-cold-war-crisis'],
  ['steam-1536610','wikidata-Q725120','openttd'],
  ['steam-975370','wikidata-Q248810','dwarf-fortress'],
]){
  const detail=await runtime.game(selected);
  assert.equal(detail.game.editionKey,key);
  assert.ok(!detail.related.some(game=>game.id===edition),`Related installments should collapse reviewed ${key} editions`);
}
const convictionConfiguration=(await runtime.game('steam-33229')).game;
assert.ok(!convictionConfiguration.editionKey);
assert.equal(convictionConfiguration.steamProductReview.kind,'configuration-alias');
assert.equal(convictionConfiguration.parentSteamId,33220);
assert.equal((await runtime.game('steam-33220')).game.name,"Tom Clancy's Splinter Cell Conviction™");
assert.equal((await runtime.game('steam-203650')).game.franchise,'Sonic the Hedgehog 4');
assert.equal(runtime.search('OpenTTD',30).games.filter(game=>['steam-1536610','wikidata-Q725120'].includes(game.id)).length,1);
assert.equal(runtime.search('Dwarf Fortress',30).games.filter(game=>['steam-975370','wikidata-Q248810'].includes(game.id)).length,1);
const gtaLegacy='steam-271590',gtaEnhanced='steam-3240220';
const gtaEditions={
  title:'Grand Theft Auto V',
  primaryId:gtaLegacy,
  members:[{id:gtaLegacy,label:'Legacy'},{id:gtaEnhanced,label:'Enhanced'}],
};
for(const [query,editionId] of [
  ['Grand Theft Auto V',gtaLegacy],
  ['GTA 5',gtaLegacy],
  ['GTA V Legacy',gtaLegacy],
  ['GTA V Enhanced',gtaEnhanced],
  ['Grand Theft Auto V Enhanced',gtaEnhanced],
]){
  const {games:matches}=runtime.search(query,30);
  const [first]=matches;
  assert.equal(first.id,gtaLegacy,`Stable search entry for ${query}`);
  assert.equal(first.name,gtaEditions.title);
  assert.deepEqual(first.editionGroup,gtaEditions);
  assert.equal(first.editionId??first.id,editionId,`Opening edition for ${query}`);
  assert.equal(matches.filter(game=>[gtaLegacy,gtaEnhanced].includes(game.id)).length,1);
}
for(const [id,platform,other] of [[gtaLegacy,'PlayStation 3',gtaEnhanced],[gtaEnhanced,'PlayStation 5',gtaLegacy]]){
  const {game,related}=await runtime.game(id);
  assert.equal(game.id,id);
  assert.deepEqual(game.editionGroup,gtaEditions);
  assert.ok(game.platforms.includes(platform),`Details preserve platforms for ${id}`);
  assert.ok(!related.some(game=>game.id===other),'The other edition is represented by the edition group');
}
for(const {title,primaryId,members,aliases={}} of Object.values(identityReview.editionGroups)){
  const ids=new Set([...members.map(member=>member.id),...Object.keys(aliases)]);
  const editions=runtime.search(title,30).games.filter(game=>ids.has(game.id));
  assert.deepEqual(editions.map(game=>game.id),[primaryId],`One entry for ${title}`);
  assert.equal(editions[0].editionId,undefined,`Default edition for ${title}`);
  assert.deepEqual(editions[0].editionGroup.members,members);
  for(const {id,label} of members){
    const query=`${title} ${label}`;
    const matches=runtime.search(query,30).games.filter(game=>ids.has(game.id));
    assert.deepEqual(matches.map(game=>game.id),[primaryId],`One entry for ${query}`);
    assert.equal(matches[0].editionId??primaryId,id,`Opening edition for ${query}`);
  }
  for(const [alias,id] of Object.entries(aliases)){
    const {game}=await runtime.game(alias);
    assert.equal(game.editionId,id,`Old link preselects its edition for ${alias}`);
    assert.deepEqual(game.editionGroup.members,members);
  }
}
assert.ok(runtime.search('System Shock',30).games.some(game=>game.id==='steam-482400'),'The System Shock remake remains a separate result');
for(const [query,primaryId,editionId] of [
  ['OoT3D','wikidata-Q213911','wikidata-Q642526'],
  ['P5R','wikidata-Q15225985','steam-1687950'],
  ['TESV VR','steam-72850','steam-611670'],
  ['DOOM3BFG','steam-9050','steam-208200'],
  ['Q2RTX','steam-2320','steam-1089130'],
  ['LOZLA Switch','wikidata-Q1060323','wikidata-Q61745904'],
  ['USF2','wikidata-Q1133204','wikidata-Q28325024'],
]){
  const [game]=runtime.search(query).games;
  assert.equal(game?.id,primaryId,`Canonical match for ${query}`);
  assert.equal(game?.editionId,editionId,`Opening edition for ${query}`);
}
console.log('PASS every reviewed edition group, label, default and alternate link');
const batman=games.find(game=>game.id==='steam-208650');
if(batman){
  const identity=game=>`${String(game.name).replace(/[™®©]/g,'').normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/&/g,' and ').replace(/[^\p{L}\p{N}]+/gu,' ').trim()}\u0000${game.year}`;
  const candidates=games.filter(game=>game.id!==batman.id&&getFranchise(game)===getFranchise(batman)),groups=new Map();
  candidates.forEach(game=>{const key=identity(game);groups.set(key,[...(groups.get(key)||[]),game]);});
  const duplicates=[...groups.values()].filter(group=>group.length>1);
  assert.ok(duplicates.some(group=>group[0].name.includes('Arkham Asylum')),'The real catalog must exercise duplicate installment editions');
  const related=(await runtime.game(batman.id)).related,identities=related.map(identity);
  assert.equal(new Set(identities).size,identities.length,'Related installments must collapse identical normalized titles and years');
  for(const group of duplicates){
    group.sort((a,b)=>audienceScore(b)-audienceScore(a)||b._popularity-a._popularity||a.id.localeCompare(b.id));
    assert.equal(related.filter(game=>identity(game)===identity(group[0])).length,1);
    assert.ok(related.some(game=>game.id===group[0].id),'Duplicate installment must retain the strongest audience representative');
  }
  console.log('PASS exact-title/year installment deduplication and audience representative selection');
}
assert.equal(runtime.search(query.name).games[0].id,query.id);
const international=games.find(game=>game.name.length<=150&&/[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}]/u.test(game.name));
if(international)assert.ok(runtime.search(international.name,30).games.some(game=>game.id===international.id),'International game titles must remain searchable');
const accented=games.find(game=>game.name.length<=150&&/[éÉöÖ]/.test(game.name));
if(accented){const folded=accented.name.normalize('NFKD').replace(/\p{M}/gu,'');assert.ok(runtime.search(folded,30).games.some(game=>game.id===accented.id),'Title search must fold accents');}
if(international||accented)console.log('PASS Unicode and accent-aware title search');
for(const [search,id] of [
  ['gta sa','steam-1547000'],
  ['rdr2','steam-1174180'],
  ['RDR 2','steam-1174180'],
  ['cod black ops 6','steam-2933620'],
  ['nfs underground 2','wikidata-Q726190'],
  ['IGI','wikidata-Q2323444'],
  ['Project IGI','wikidata-Q2323444'],
  ['I.G.I.','wikidata-Q2323444'],
  ['stalker 2','steam-1643320'],
  ['LOL: Never Party Alone!','wikidata-Q6459522'],
  ['CS:GO','steam-730'],
  ['BF2042','steam-1517290'],
  ['BG3','steam-1086940'],
  ['Civ VI','steam-289070'],
  ['AOE 2 DE','steam-813780'],
  ['HoI 4','steam-394360'],
  ['EU4','steam-236850'],
  ['KOTOR','steam-32370'],
  ['MCC','steam-976730'],
  ['FH5','steam-1551360'],
  ['GT7','wikidata-Q18345763'],
  ['HFW','steam-2420110'],
  ['FF7R','wikidata-Q20155152'],
  ['ACNH','wikidata-Q64566657'],
  ['SSBU','wikidata-Q54093632'],
  ['SM64','wikidata-Q216995'],
  ['MK8DX','wikidata-Q13427106'],
  ['TT YD','wikidata-Q1075255'],
  ['FE3H','wikidata-Q54960673'],
  ['ALttP','wikidata-Q370055'],
  ['OoT','wikidata-Q213911'],
  ['RBY','wikidata-Q637137'],
  ['GSC','wikidata-Q837346'],
  ['RSE','wikidata-Q721822'],
  ['DPPt','wikidata-Q645494'],
])assert.equal(runtime.search(search).games[0]?.id,id,`Expected a leading match for ${search}`);
for(const [search,ids] of [
  ['AC6',['steam-1888160','wikidata-Q481741']],
  ['CS2',['steam-730','steam-949230']],
  ['TF2',['steam-440','steam-1237970']],
  ['PoE2',['steam-2694490','steam-560130']],
]){
  const resultIds=runtime.search(search).games.map(game=>game.id);
  assert.ok(ids.every(id=>resultIds.includes(id)),`Expected established matches for ${search}`);
}
assert.ok(['wikidata-Q868389','steam-39210'].includes(runtime.search('FF XIV').games[0]?.id));
for(const [search,franchise] of [['gta','Grand Theft Auto'],['cod','Call of Duty'],['nfs','Need for Speed']]){
  assert.equal(runtime.search(search).games[0]?.franchise,franchise,`Expected a leading series match for ${search}`);
}
assert.ok(!runtime.search('gta5',30).games.some(game=>game.id==='wikidata-Q23648408'),'GTA 5 should not expand to Grand Theft Auto VI');
assert.deepEqual(runtime.search('edce',30).games,[],'An arbitrary acronym must not match a catalog title');
for(const alias of searchAliases.keys())assert.ok(runtime.search(alias,1).games.length,`Catalog match for ${alias}`);
console.log('PASS curated abbreviations and dotted game titles');
await assert.rejects(()=>runtime.game('does-not-exist'),error=>error.status===404);
const cancelled=new AbortController();cancelled.abort();const beforeCancelled=assetReads;
await assert.rejects(()=>runtime.recommendations({id:query.id},{signal:cancelled.signal}),error=>error.status===499);
assert.equal(assetReads,beforeCancelled,'Superseded recommendation requests must stop before loading detail shards');
console.log('PASS selected detail, franchise installments, search and zero weights');
assert.ok(maxDetailReads>0&&maxDetailReads<=2,'Rich detail hydration must bound concurrent shard reads');

// Exercise the portable split contract before a build as well as against the
// generated assets. A 1024-way shard is a subset of the old 256-way shard.
const cardFields=['id','name','year','franchise','editionKey','steamId','cover','platforms','tags','genres','rating','ratingSource','popularity','discoveryDescription'];
const compactCard=game=>Object.fromEntries(cardFields.filter(key=>Object.hasOwn(game,key)).map(key=>[key,game[key]]));
const sourceIndex=JSON.parse(await fs.readFile(path.join(client,config.serverIndexUrl),'utf8'));
const gamesById=new Map(games.map(game=>[game.id,game]));
function expandedQuery(id,query){
  const compact=config.queryFormat==='tuples-v2';
  if(!compact&&config.queryFormat!=='tuples-v1')return query;
  return query.map((factor,f)=>{
    const [keys]=factor,labels=factor.at(-1);
    let values=factor[1];
    if(compact){
      assert.equal(factor.length,2,'Compact records only carry term keys and labels');
      const reference=gamesById.get(id)._vectors[FACTORS[f]];
      assert.deepEqual(keys,reference.keys,`Packed query keys must match ${id}/${FACTORS[f]}`);
      // Rebuild the legacy record from the reference model at posting precision.
      // This independently checks that compact records recover the right values.
      values=reference.values.map(Math.fround);
    }
    return {keys,values,terms:keys.map((key,index)=>({key:sourceIndex.vocabulary[key],value:values[index],label:sourceIndex.termLabels[labels[index]]}))};
  });
}
const portableConfig={...config,recordBase:`${config.base}/test-records`,recordShardCount:1024,detailShardCount:1024,detailShardEncoding:undefined,queryFormat:'objects-v1'};
const portablePaths=[];let portableActive=0,portableMaximum=0;
const portableAsset=async pathname=>{
  const record=pathname.startsWith(`${portableConfig.recordBase}/`),detail=pathname.startsWith(`${config.base}/details/`);
  if(!record&&!detail)return asset(pathname);
  portablePaths.push(pathname);portableActive++;portableMaximum=Math.max(portableMaximum,portableActive);
  try{
    const number=Number(pathname.match(/\/(\d+)\.json$/)[1]);
    const sourceCount=record?(config.recordShardCount??config.detailShardCount??256):(config.detailShardCount??256);
    const base=record?(config.recordBase??`${config.base}/details`):`${config.base}/details`;
    const compressed=!record&&config.detailShardEncoding==='gzip';
    const bytes=await fs.readFile(path.join(client,`${base}/${number%sourceCount}.${compressed?'bin':'json'}`));
    const original=JSON.parse(compressed?gunzipSync(bytes):bytes);
    const selected=Object.fromEntries(Object.entries(original).filter(([id])=>shardFor(id,1024)===number).map(([id,value])=>[id,record?{game:compactCard(value.game),query:expandedQuery(id,value.query)}:{game:value.game}]));
    return Response.json(selected);
  }finally{portableActive--;}
};
const portable=await createRuntime(portableConfig,portableAsset);
for(const options of [{},{weights:PRESETS.story,includeFranchise:true,diversifyFranchises:false,popularityWeight:1,filters:{platform:'pc'}}]){
  const input={id:query.id,...options,limit:12},expected=await runtime.recommendations(input);
  portablePaths.length=0;
  const actual=await portable.recommendations(input);
  const scored=result=>({id:result.game.id,score:result.score,similarity:result.similarity,popularity:result.popularity,reasons:result.reasons});
  assert.deepEqual(actual.results.map(scored),expected.results.map(scored),'1024 compact records preserve exact packed scores and reasons');
  assert.ok(portablePaths.every(pathname=>pathname.startsWith(`${portableConfig.recordBase}/`)),'Recommendations never load full metadata shards');
  for(const result of actual.results){
    assert.ok(Object.keys(result.game).every(key=>cardFields.includes(key)));
    assert.equal(result.game.description,undefined);
    assert.deepEqual(result.game,compactCard((await runtime.game(result.game.id)).game));
  }
}
portablePaths.length=0;
assert.deepEqual((await portable.game(query.id)).game,details.game,'Selecting a game restores unchanged full metadata');
assert.ok(portablePaths.every(pathname=>pathname.startsWith(`${config.base}/details/`)),'Selected games use the independent full-detail loader');
assert.deepEqual(portable.search(query.name),runtime.search(query.name));
assert.ok(portableMaximum<=2,'Record and detail shard reads share one bounded concurrency limit');
if(config.recordBase){assert.equal(config.recordShardCount,1024);assert.equal(config.detailShardCount,1024);}

const distinct=[];
for(const game of games)if(!distinct.some(other=>shardFor(other.id,1024)===shardFor(game.id,1024))){distinct.push(game);if(distinct.length===5)break;}
portablePaths.length=0;
for(const game of [...distinct.slice(0,3),distinct[0]])await portable.game(game.id);
assert.equal(portablePaths.length,4,'Only two parsed shards remain cached; the oldest third shard is evicted');

// Hold both allowed reads open, then cancel a third queued read. It must never
// touch the asset binding. A shared queued caller can still keep its read alive.
const held=[];
const blockingAsset=pathname=>pathname.startsWith(`${config.base}/details/`)?new Promise((resolve,reject)=>held.push({pathname,release:()=>portableAsset(pathname).then(resolve,reject)})):portableAsset(pathname);
const bounded=await createRuntime(portableConfig,blockingAsset);
const first=bounded.game(distinct[0].id),second=bounded.game(distinct[1].id),queuedController=new AbortController();
const queued=bounded.game(distinct[2].id,{signal:queuedController.signal}),queuedRejection=assert.rejects(queued,error=>error.status===499);
assert.equal(held.length,2);
queuedController.abort();await queuedRejection;
await Promise.all(held.slice().map(value=>value.release()));await Promise.all([first,second]);
assert.equal(held.length,2,'Cancelled queued shard was not fetched');
const third=bounded.game(distinct[2].id),fourth=bounded.game(distinct[3].id),sharedController=new AbortController();
const sharedCancelled=bounded.game(distinct[4].id,{signal:sharedController.signal});
const sharedRejection=assert.rejects(sharedCancelled,error=>error.status===499),sharedLive=bounded.game(distinct[4].id);
sharedController.abort();await sharedRejection;
assert.equal(held.length,4);
await Promise.all(held.slice(2,4).map(value=>value.release()));await Promise.all([third,fourth]);
assert.equal(held.length,5,'A live shared caller keeps exactly one queued read');
await held[4].release();assert.equal((await sharedLive).game.id,distinct[4].id);

const cpuController=new AbortController();let cpuYields=0;
const cooperative=await createRuntime(portableConfig,portableAsset,{yieldControl:()=>new Promise(resolve=>setTimeout(()=>{cpuYields++;cpuController.abort();resolve();},0))});
portablePaths.length=0;
await assert.rejects(()=>cooperative.recommendations({id:query.id},{signal:cpuController.signal}),error=>error.status===499);
assert.ok(cpuYields>0,'Scoring yields to the event loop while work is still in progress');
assert.equal(portablePaths.length,1,'CPU cancellation stops before candidate hydration');
const successfulCooperative=await createRuntime(portableConfig,portableAsset,{yieldControl:()=>new Promise(resolve=>setImmediate(resolve))});
const withYields=await successfulCooperative.recommendations({id:query.id,limit:12}),withoutYields=await portable.recommendations({id:query.id,limit:12});
assert.deepEqual(withYields.results,withoutYields.results,'Cooperative scoring preserves arithmetic ordering exactly');
const labels=[...new Set(games.flatMap(game=>Object.values(game._terms).flatMap(terms=>terms.map(term=>term.label))))];
const labelIds=new Map(labels.map((label,index)=>[label,index]));
const tupleAsset=async pathname=>{
  if(pathname===portableConfig.serverIndexUrl)return Response.json({...sourceIndex,termLabels:labels});
  const response=await portableAsset(pathname);
  if(!pathname.startsWith(`${portableConfig.recordBase}/`))return response;
  const shard=await response.json();
  for(const value of Object.values(shard))value.query=value.query.map(factor=>{
    factor.terms.forEach((term,index)=>{assert.equal(term.key,sourceIndex.vocabulary[factor.keys[index]]);assert.equal(term.value,factor.values[index]);});
    return [factor.keys,factor.values,factor.terms.map(term=>{assert.ok(labelIds.has(term.label));return labelIds.get(term.label);})];
  });
  return Response.json(shard);
};
const tupleConfig={...portableConfig,queryFormat:'tuples-v1'},tuples=await createRuntime(tupleConfig,tupleAsset);
const tupleResult=await tuples.recommendations({id:query.id,limit:12});
assert.deepEqual(tupleResult.results,withoutYields.results,'Legacy query tuples preserve every exact score, reason and compact card');
assert.deepEqual((await tuples.game(query.id)).game,details.game);
for(const mutate of [
  query=>query.pop(),
  query=>query[0].pop(),
  query=>query[0][0].push(0),
  query=>{query[0][0][0]=sourceIndex.vocabulary.length;},
  query=>{query[0][2][0]=labels.length;},
  query=>{query[0][2][0]=-1;},
  query=>{query[0][1][0]='not-a-number';},
]){
  const malformed=await createRuntime(tupleConfig,async pathname=>{
    const response=await tupleAsset(pathname);if(!pathname.startsWith(`${portableConfig.recordBase}/`))return response;
    const shard=await response.json();mutate(shard[query.id].query);return Response.json(shard);
  });
  await assert.rejects(()=>malformed.recommendations({id:query.id}),/catalog/);
}
if(config.queryFormat==='tuples-v2'){
  const recordPath=`${config.recordBase}/${shardFor(query.id,config.recordShardCount)}.json`;
  const malformed=await createRuntime(config,async pathname=>{
    const response=await asset(pathname);
    if(pathname!==recordPath)return response;
    const shard=await response.json();
    const factor=shard[query.id].query.find(([keys])=>keys.length);
    const keys=new Set(factor[0]);
    const missing=sourceIndex.vocabulary.findIndex((_,index)=>!keys.has(index));
    assert.ok(missing>=0,'The fixture needs a valid term absent from the query factor');
    factor[0][0]=missing;
    return Response.json(shard);
  });
  await assert.rejects(()=>malformed.recommendations({id:query.id}),/Invalid catalog factor value/);
}
const beforeInvalidPortable=portablePaths.length,preAborted=new AbortController();preAborted.abort();
await assert.rejects(()=>portable.recommendations({id:query.id,limit:101}),ApiError);
await assert.rejects(()=>portable.game('../bad'),ApiError);
await assert.rejects(()=>portable.game(query.id,{signal:preAborted.signal}),error=>error.status===499);
assert.equal(portablePaths.length,beforeInvalidPortable);
console.log('PASS 1024 compact/full and legacy record parity, bounded caches/reads, queued/shared cancellation and cooperative CPU cancellation');

let startupUnhandled=0;
const unhandled=()=>startupUnhandled++;
process.on('unhandledRejection',unhandled);
try{
  const broken={...config,serverIndexUrl:'/bad-startup-index',featureBytes:1,featureParts:[{url:'/bad-startup-feature',bytes:1,offset:0}]};
  await assert.rejects(()=>createRuntime(broken,pathname=>pathname===broken.serverIndexUrl?new Promise((_,reject)=>setImmediate(()=>reject(Error('Index failed')))):Promise.resolve(new Response(null,{status:503}))),/features unavailable/);
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(startupUnhandled,0,'A failed concurrent startup index remains observed after feature failure');
}finally{process.off('unhandledRejection',unhandled);}

for(const bad of [{id:query.id,weights:{gameplay:NaN}},{id:query.id,weights:{madeUp:2}},{id:query.id,popularityWeight:2},{id:query.id,limit:1.2},{id:query.id,limit:101},{id:query.id,filters:{platform:[]}}, {id:query.id,filters:{minYear:'2020'}},{id:'../etc/passwd'}])assert.throws(()=>validateOptions(bad,config),ApiError);
const handler=createHandler(config),readsBeforeInvalid=assetReads;
for(const [url,init,status] of [
  ['/api/catalog',{},200],
  ['/api/recommendations',{method:'GET'},405],
  ['/api/recommendations',{method:'POST',headers:{'content-type':'application/json'},body:'{'},400],
  ['/api/recommendations',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({id:query.id,limit:101})},400],
  ['/api/recommendations',{method:'POST',body:'{}'},415],
  ['/api/recommendations',{method:'POST',headers:{'content-type':'application/json'},body:'x'.repeat(8193)},413],
  ['/api/search?q=hello&limit=100',{},400],
  ['/api/unknown',{},404],
])assert.equal((await handler(new Request(`https://test.invalid${url}`,init),env)).status,status);
assert.equal(assetReads,readsBeforeInvalid,'Catalog manifest and invalid requests must not initialize or read the feature catalog');
assert.equal((await handler(new Request('https://test.invalid/api/catalog'),{})).status,503);
console.log('PASS bounded request validation and missing binding handling');

const index=JSON.parse(await fs.readFile(path.join(client,config.manifest.indexUrl),'utf8'));
assert.equal(index.rows.length,games.length);
assert.equal((await fs.stat(path.join(client,config.manifest.mapUrl))).size,games.length*8);
await assert.rejects(()=>fs.access(path.join(client,'data/games.json')));
await assert.rejects(()=>fs.access(path.join(client,'data/games.json.gz')));
const license=await fs.readFile(path.join(root,'LICENSE'),'utf8');
for(const output of ['client','server']){
  assert.equal(await fs.readFile(path.join(root,'dist',output,'LICENSE.txt'),'utf8'),license);
}
assert.match(await fs.readFile(path.join(client,'index.html'),'utf8'),/<link rel="license" href="\.\/LICENSE\.txt"/);
assert.ok(config.featureParts.every(part=>part.bytes<=8*1024*1024));
const sourceWorker=await fs.readFile(path.join(root,'dist/server/index.js'),'utf8');
assert.ok(!/^import /m.test(sourceWorker),'Deployed Worker must be self-contained');
const production=await import(`${new URL('../dist/server/index.js',import.meta.url).href}?test=${Date.now()}`);
const manifestResponse=await production.default.fetch(new Request('https://test.invalid/api/catalog'),env);
assert.equal((await manifestResponse.json()).count,games.length);
console.log(`PASS production bundle and compact assets: ${games.length.toLocaleString()} games, ${(runtime.stats.featureBytes/1e6).toFixed(2)} MB packed features`);
