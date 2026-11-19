import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {readCatalog} from '../scripts/catalog-source.mjs';
import {applyIdentityReview,readIdentityReview} from '../scripts/identity-review.mjs';
import {prepareGames,getRecommendations,DEFAULT_WEIGHTS,PRESETS,matchesFilters,getFranchise,audienceScore} from '../dist/similarity.js';
import {createRuntime,validateOptions,ApiError} from '../server/runtime.js';
import {createHandler} from '../server/worker.js';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const config=JSON.parse(await fs.readFile(path.join(root,'server/runtime-config.json'),'utf8'));
const client=path.join(root,'dist/client');
let assetReads=0,activeDetailReads=0,maxDetailReads=0;
const asset=async pathname=>{assetReads++;const detail=pathname.includes('/details/');if(detail){activeDetailReads++;maxDetailReads=Math.max(maxDetailReads,activeDetailReads);}try{return new Response(await fs.readFile(path.join(client,pathname)));}catch{return new Response('Not found',{status:404});}finally{if(detail)activeDetailReads--;}};
const env={ASSETS:{fetch:request=>asset(new URL(request.url).pathname)}};
const runtime=await createRuntime(config,asset);
const source=readCatalog();
const games=prepareGames(applyIdentityReview(Array.isArray(source)?source:source.games,readIdentityReview()).games);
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
  ['steam-33220','steam-33229','splinter-cell-conviction'],
  ['steam-1536610','wikidata-Q725120','openttd'],
  ['steam-975370','wikidata-Q248810','dwarf-fortress'],
]){
  const detail=await runtime.game(selected);
  assert.equal(detail.game.editionKey,key);
  assert.ok(!detail.related.some(game=>game.id===edition),`Related installments should collapse reviewed ${key} editions`);
}
assert.equal((await runtime.game('steam-203650')).game.franchise,'Sonic the Hedgehog 4');
assert.equal(runtime.search('OpenTTD',30).games.filter(game=>['steam-1536610','wikidata-Q725120'].includes(game.id)).length,1);
assert.equal(runtime.search('Dwarf Fortress',30).games.filter(game=>['steam-975370','wikidata-Q248810'].includes(game.id)).length,1);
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
await assert.rejects(()=>runtime.game('does-not-exist'),error=>error.status===404);
const cancelled=new AbortController();cancelled.abort();const beforeCancelled=assetReads;
await assert.rejects(()=>runtime.recommendations({id:query.id},{signal:cancelled.signal}),error=>error.status===499);
assert.equal(assetReads,beforeCancelled,'Superseded recommendation requests must stop before loading detail shards');
console.log('PASS selected detail, franchise installments, search and zero weights');
assert.ok(maxDetailReads>0&&maxDetailReads<=2,'Rich detail hydration must bound concurrent shard reads');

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
assert.ok(config.featureParts.every(part=>part.bytes<=8*1024*1024));
const sourceWorker=await fs.readFile(path.join(root,'dist/server/index.js'),'utf8');
assert.ok(!/^import /m.test(sourceWorker),'Deployed Worker must be self-contained');
const production=await import(`${new URL('../dist/server/index.js',import.meta.url).href}?test=${Date.now()}`);
const manifestResponse=await production.default.fetch(new Request('https://test.invalid/api/catalog'),env);
assert.equal((await manifestResponse.json()).count,games.length);
console.log(`PASS production bundle and compact assets: ${games.length.toLocaleString()} games, ${(runtime.stats.featureBytes/1e6).toFixed(2)} MB packed features`);
