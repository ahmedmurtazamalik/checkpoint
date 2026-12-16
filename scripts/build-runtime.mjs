import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {gzipSync} from 'node:zlib';
import { fileURLToPath } from 'node:url';
import {readCatalogBytes} from './catalog-source.mjs';
import {readDiscoveryDescriptions,applyDiscoveryDescriptions} from './discovery-descriptions.mjs';
import {readIdentityReview,applyIdentityReview,IDENTITY_REVIEW_PATH} from './identity-review.mjs';
import {loadGameEmbeddings} from './game-embeddings.mjs';
import {prepareGames,getFranchise,audienceScore,receptionScore,FACTORS,DEFAULT_WEIGHTS,DEFAULT_POPULARITY_WEIGHT,MODEL_VERSION,EMBEDDING_TEXT_VERSION} from '../dist/similarity.js';
import {DEFAULT_EMBEDDING_WEIGHT} from '../dist/similarity-embeddings.js';
import {MAGIC,FORMAT_VERSION,align4,normalize,shardFor} from '../server/packed-format.js';
import {buildOverviewGeometry} from '../dist/layout-geometry.js';
import {readDynamicGraph} from '../dist/dynamic-layout-worker.js';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const client=path.join(root,'dist/client');
const types={u32:Uint32Array,u16:Uint16Array,u8:Uint8Array,i8:Int8Array,f32:Float32Array};
const json=(file,value)=>fs.writeFileSync(file,JSON.stringify(value));
const sourceBytes=readCatalogBytes();
const layoutBytes=fs.readFileSync(path.join(root,'dist/data/layout.json'));
const source=JSON.parse(sourceBytes), sourceGames=Array.isArray(source)?source:source.games;
const identityReview=applyIdentityReview(sourceGames,readIdentityReview()),games=identityReview.games;
const embeddingAssets=loadGameEmbeddings(games,undefined,sourceBytes);
const descriptions=readDiscoveryDescriptions(games,{requireComplete:process.argv.includes('--require-description-coverage')});
const layout=JSON.parse(layoutBytes);
if(!games.length || new Set(games.map(game=>game.id)).size!==games.length) throw Error('Catalog must contain unique game IDs');
if(!embeddingAssets || embeddingAssets.metadata.sourceTextModel!==EMBEDDING_TEXT_VERSION)throw Error('Rebuild the embeddings using the factor text and projection commands in scripts/LAYOUT.md');
if(layout.modelVersion!==MODEL_VERSION)throw Error('Rebuild the overview for the current similarity model with node scripts/build-layout.mjs');
for(const game of games) if(!Array.isArray(layout.positions?.[game.id]) || !layout.positions[game.id].every(Number.isFinite)) throw Error(`Missing finite map position: ${game.id}`);
const rawMap=Float32Array.from(games.flatMap(game=>layout.positions[game.id]));
const overview=buildOverviewGeometry(rawMap),map=overview.coordinates;
const registeredManifestPath=path.join(root,'dist/theme-assets/registered/manifest.json');
// Galaxy Map and Tsushima draw their own overlays without registered sheets.
const registeredThemes=['atlas','night-city','frontier','wasteland','elden-ring','sheikah','skyrim'];
let registeredBackgrounds;
if(fs.existsSync(registeredManifestPath)){
  const descriptor=JSON.parse(fs.readFileSync(registeredManifestPath,'utf8'));
  const world=descriptor.world;
  if(descriptor.format!=='checkpoint-theme-backgrounds-v1'||
    !world||![world.x,world.y,world.width,world.height].every(Number.isFinite)||world.width<=0||world.height<=0||
    !registeredThemes.every(theme=>descriptor.themes?.[theme]===`./theme-assets/registered/${theme}.webp`)){
    throw Error('Invalid registered theme backgrounds');
  }
  const mapSha256=crypto.createHash('sha256').update(Buffer.from(map.buffer)).digest('hex');
  if(descriptor.mapSha256===mapSha256)registeredBackgrounds=descriptor;
  else console.warn('Theme backgrounds are from a different map. Regenerate them with scripts/build-theme-backgrounds.py.');
}
const versionHash=crypto.createHash('sha256').update(sourceBytes).update(layoutBytes).update(MODEL_VERSION).update(fs.readFileSync(path.join(root,'dist/similarity.js'))).update(fs.readFileSync(fileURLToPath(import.meta.url)));
for(const filename of ['server/runtime.js','server/packed-format.js','dist/ranking-policy.js','dist/search-aliases.js','dist/similarity-scoring.js','dist/similarity-embeddings.js','dist/gameplay-profiles.js','dist/catalog-worker.js','dist/catalog-client.js','dist/layout-geometry.js','dist/dynamic-layout-worker.js'])versionHash.update(filename).update('\0').update(fs.readFileSync(path.join(root,filename))).update('\0');
versionHash.update(embeddingAssets.metadataBytes);
versionHash.update(fs.readFileSync(path.join(root,'dist/data/catalog-meta.json')));
versionHash.update(fs.readFileSync(path.join(root,'scripts/discovery-descriptions.mjs')));
versionHash.update(fs.readFileSync(path.join(root,'scripts/identity-review.mjs'))).update(fs.readFileSync(IDENTITY_REVIEW_PATH));
for(const file of descriptions.files)versionHash.update(file.name).update('\0').update(file.bytes).update('\0');
for(const filename of fs.readdirSync(path.join(root,'dist/data')).filter(name=>/^(?:dynamic-|preset-)/.test(name)).sort())versionHash.update(filename).update(fs.readFileSync(path.join(root,'dist/data',filename)));
if(registeredBackgrounds){
  versionHash.update(fs.readFileSync(registeredManifestPath));
  for(const theme of registeredThemes)versionHash.update(fs.readFileSync(path.join(root,'dist',registeredBackgrounds.themes[theme])));
}
const version=versionHash.digest('hex').slice(0,16);
const base=`/runtime/${version}`;
fs.rmSync(client,{recursive:true,force:true});
fs.mkdirSync(path.join(client,base,'details'),{recursive:true});
fs.mkdirSync(path.join(client,base,'records'),{recursive:true});
fs.copyFileSync(path.join(root,'LICENSE'),path.join(client,'LICENSE.txt'));
for(const entry of fs.readdirSync(path.join(root,'dist'),{withFileTypes:true})) if(entry.isFile() && /\.(?:html|js|css|svg|ico|woff2?)$/.test(entry.name)) fs.copyFileSync(path.join(root,'dist',entry.name),path.join(client,entry.name));
fs.cpSync(path.join(root,'dist/fonts'),path.join(client,'fonts'),{recursive:true});
// Keep retired artwork in the source archive, outside the deployed client.
fs.cpSync(path.join(root,'dist/theme-assets'),path.join(client,'theme-assets'),{
  recursive:true,
  filter:filename=>!/^hallownest[-.]/.test(path.basename(filename)),
});
const browserRuntime=fs.readFileSync(path.join(root,'server/runtime.js'),'utf8')
  .replaceAll("from '../dist/", "from './")
  .replace("from './packed-format.js'", "from './packed-format.js?v=2'");
fs.writeFileSync(path.join(client,'catalog-runtime.js'),browserRuntime);
fs.copyFileSync(path.join(root,'server/packed-format.js'),path.join(client,'packed-format.js'));
fs.mkdirSync(path.join(client,'data'),{recursive:true});
for(const entry of fs.readdirSync(path.join(root,'dist/data'))) if(entry==='catalog-meta.json' || /^(?:dynamic-|preset-)/.test(entry)) fs.copyFileSync(path.join(root,'dist/data',entry),path.join(client,'data',entry));
// The overview and interactive solver must share exactly the same spaced
// starting geometry. Keep the raw source projection untouched for rebuilds.
const dynamicPath=path.join(client,'data/dynamic-layout.json');
if(fs.existsSync(dynamicPath)){
  const dynamic=JSON.parse(fs.readFileSync(dynamicPath)),parts=dynamic.parts;
  const bytes=Buffer.concat(parts.map(part=>fs.readFileSync(path.join(client,'data',part.url))));
  const graph=readDynamicGraph(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength));
  const idsHash=crypto.createHash('sha256').update(games.map(game=>game.id).join('\n')).digest('hex');
  if(graph.count!==games.length||graph.meta.idsHash!==idsHash)throw Error('Dynamic map does not match catalog order');
  if(graph.meta.modelVersion!==MODEL_VERSION)throw Error('Rebuild the dynamic map for the current similarity model with scripts/build-dynamic-layout.py');
  graph.base.set(map);
  const graphBytes=Buffer.from(graph.base.buffer);
  for(const part of parts){
    const chunk=graphBytes.subarray(part.offset,part.offset+part.bytes);
    fs.writeFileSync(path.join(client,'data',part.url),chunk);
    part.sha256=crypto.createHash('sha256').update(chunk).digest('hex');
  }
  dynamic.cartography={method:'Rigid island gap compaction and bounded local point spacing',maxGap:110};
  json(dynamicPath,dynamic);
}

prepareGames(games);
// Display copy must never replace a description used to prepare the model.
applyDiscoveryDescriptions(games,descriptions);
let vocabularySize=0,nonzeros=0;
const vocabulary=[];
for(const game of games) for(const factor of FACTORS) {
  const vector=game._vectors[factor];
  nonzeros+=vector.keys.length;
  vector.keys.forEach((key,index)=>{vocabularySize=Math.max(vocabularySize,key+1);vocabulary[key]=game._terms[factor][index].key;});
}
const termCount=vocabularySize*FACTORS.length;
const counts=new Uint32Array(termCount),knownMasks=new Uint8Array(games.length);
const audiences=new Float32Array(games.length),receptions=new Float32Array(games.length),popularities=new Float32Array(games.length),positives=new Uint32Array(games.length),years=new Uint16Array(games.length),ratings=new Float32Array(games.length);
const dictionaries={tags:[],genres:[],platforms:[]},dictionaryMaps={tags:new Map(),genres:new Map(),platforms:new Map()};
const collectionValues={tags:[],genres:[],platforms:[]},collectionOffsets={tags:[0],genres:[0],platforms:[0]};
const intern=(kind,value)=>{const normalized=normalize(typeof value==='string'?value:value.name||value.description);if(!normalized)return null;const map=dictionaryMaps[kind];if(!map.has(normalized)){map.set(normalized,map.size);dictionaries[kind].push(normalized);}return map.get(normalized);};
const franchiseById=new Map();
// Discovery series and repeated titles are small integer columns; 0 means none.
const seriesIds=new Uint16Array(games.length),titleIds=new Uint16Array(games.length),seriesKeys=new Map(),titleCounts=new Map(),titleKeys=new Map();
const corroboratedEditionIds=Uint32Array.from(games,game=>game._corroboratedEdition);
for(const game of games)if(game._title)titleCounts.set(game._title,(titleCounts.get(game._title)||0)+1);
games.forEach((game,index)=>{
  FACTORS.forEach((factor,f)=>{if(game._vectors[factor].keys.length)knownMasks[index]|=1<<f;for(const key of game._vectors[factor].keys)counts[f*vocabularySize+key]++;});
  audiences[index]=audienceScore(game);receptions[index]=receptionScore(game);popularities[index]=game._popularity;positives[index]=Number(game.positive)||0;years[index]=Number(game.year)||0;ratings[index]=game.rating==null?-1:Number(game.rating);
  franchiseById.set(game.id,getFranchise(game));
  if(game._series){if(!seriesKeys.has(game._series))seriesKeys.set(game._series,seriesKeys.size+1);seriesIds[index]=seriesKeys.get(game._series);}
  if(titleCounts.get(game._title)>1){if(!titleKeys.has(game._title))titleKeys.set(game._title,titleKeys.size+1);titleIds[index]=titleKeys.get(game._title);}
  for(const kind of Object.keys(dictionaries)) {
    for(const value of game[kind]||[]) {const key=intern(kind,value);if(key!==null)collectionValues[kind].push(key);}
    collectionOffsets[kind].push(collectionValues[kind].length);
  }
});
if(Object.values(dictionaries).some(dictionary=>dictionary.length>65535)||seriesKeys.size>65535||titleKeys.size>65535) throw Error('Metadata dictionary exceeds uint16 format');
const postingOffsets=new Uint32Array(termCount+1);
for(let i=0;i<termCount;i++)postingOffsets[i+1]=postingOffsets[i]+counts[i];
const cursor=postingOffsets.slice(0,-1),postingDocs=new Uint32Array(nonzeros),postingValues=new Float32Array(nonzeros);
games.forEach((game,index)=>FACTORS.forEach((factor,f)=>game._vectors[factor].keys.forEach((key,k)=>{const slot=cursor[f*vocabularySize+key]++;postingDocs[slot]=index;postingValues[slot]=game._vectors[factor].values[k];})));
const arrays={audiences,receptions,popularities,positives,years,ratings,seriesIds,titleIds,corroboratedEditionIds};
for(const kind of Object.keys(dictionaries)){arrays[`${kind}Offsets`]=new Uint32Array(collectionOffsets[kind]);arrays[`${kind}Values`]=new Uint16Array(collectionValues[kind]);}
Object.assign(arrays,{postingOffsets,postingDocs,postingValues,knownMasks,embeddings:embeddingAssets.index.values});
const schema={count:games.length,vocabularySize,termCount,nonzeros,sections:{}};
schema.embeddingDimensions=embeddingAssets.index.dimensions;
let bytes=32;
for(const [name,array] of Object.entries(arrays)){bytes=align4(bytes);schema.sections[name]={offset:bytes,length:array.length,type:Object.keys(types).find(type=>array instanceof types[type])};bytes+=array.byteLength;}
const packed=new ArrayBuffer(align4(bytes));
new Uint32Array(packed,0,8).set([MAGIC,FORMAT_VERSION,games.length,vocabularySize,termCount,nonzeros,0,0]);
for(const [name,array] of Object.entries(arrays))new Uint8Array(packed,schema.sections[name].offset,array.byteLength).set(new Uint8Array(array.buffer,array.byteOffset,array.byteLength));
const featureParts=[];
const scoringOffset=schema.sections.postingOffsets.offset;
for(let offset=0;offset<packed.byteLength;){
  const scoring=offset>=scoringOffset;
  const end=scoring?packed.byteLength:scoringOffset;
  const chunk=Buffer.from(packed,offset,Math.min(8*1024*1024,end-offset));
  const compressed=gzipSync(chunk);
  const filename=`features-${featureParts.length}.bin`;
  fs.writeFileSync(path.join(client,base,filename),compressed);
  featureParts.push({url:`${base}/${filename}`,offset,bytes:chunk.length,encoding:'gzip',...(scoring?{scoring:true}:{})});
  offset+=chunk.length;
}

function region(game){const t=(game.tags||[]).join(' ').toLowerCase();if(/horror|survival horror|psychological horror/.test(t))return 7;if(/racing|sports|football|basketball/.test(t))return 5;if(/strategy|tactical|turn-based|4x|tower defense|rts/.test(t))return 2;if(/simulation|farming|city builder|management|automation/.test(t))return 4;if(/rpg|role-playing|souls-like|jrpg/.test(t))return 1;if(/metroidvania|exploration|adventure|open world/.test(t))return 3;if(/puzzle|casual|hidden object|relaxing/.test(t))return 6;return 0;}
const columns=['id','name','year','rating','popularity','platforms','region','franchise','steamId','cover','tags','genres','ratingSource','audienceConfidence'];
const indexCover=game=>game.steamId&&(!game.steamProductReview||
  ['same-app-named-edition','same-app-original-release'].includes(game.steamProductReview.kind))?null:game.cover||null;
const browserRows=games.map(game=>[game.id,game.name,game.year??null,game.rating??null,game.popularity||0,game.platforms||[],region(game),franchiseById.get(game.id),game.steamId||null,indexCover(game),(game.tags||[]).slice(0,3),(game.genres||[]).slice(0,1),game.ratingSource||null,game.audience?.confidence||null]);
json(path.join(client,base,'index.json'),{columns,rows:browserRows});
const serverRows=games.map(game=>[game.id,game.name,franchiseById.get(game.id),game.steamId||null,indexCover(game),region(game),game.ratingSource||null,game.editionKey||null]);
fs.writeFileSync(path.join(client,base,'map.bin'),Buffer.from(map.buffer));
const shardCount=1024;
const detailShards=Array.from({length:shardCount},()=>({}));
const recordShards=Array.from({length:shardCount},()=>({}));
const cardFields=['id','name','year','franchise','editionKey','steamId','cover','platforms','tags','genres','rating','ratingSource','popularity','discoveryDescription'];
const termLabels=[],termLabelIds=new Map();
let encodedTerms=0;
for(const game of games){
  const detail=Object.fromEntries(Object.entries(game).filter(([key])=>!key.startsWith('_')));
  detail.franchise=franchiseById.get(game.id);
  const card=Object.fromEntries(cardFields.filter(key=>Object.hasOwn(detail,key)).map(key=>[key,detail[key]]));
  // Keep query keys and display labels in records. The worker reads the
  // corresponding scores from postings instead of downloading duplicate floats.
  const query=FACTORS.map(factor=>{
    const {keys,values}=game._vectors[factor],terms=game._terms[factor];
    if(keys.length!==values.length||keys.length!==terms.length)throw Error(`Query alignment mismatch: ${game.id}/${factor}`);
    const labels=terms.map((term,index)=>{
      if(Object.keys(term).sort().join(',')!=='key,label,value'||term.key!==vocabulary[keys[index]]||term.value!==values[index]||typeof term.label!=='string')throw Error(`Query cannot round-trip exactly: ${game.id}/${factor}/${index}`);
      if(!termLabelIds.has(term.label)){termLabelIds.set(term.label,termLabels.length);termLabels.push(term.label);}
      const label=termLabelIds.get(term.label);
      if(termLabels[label]!==term.label)throw Error(`Query label mismatch: ${game.id}/${factor}/${index}`);
      encodedTerms++;
      return label;
    });
    return [keys,labels];
  });
  const shard=shardFor(game.id,shardCount);
  detailShards[shard][game.id]={game:detail};
  recordShards[shard][game.id]={game:card,query};
}
// Store gzip as a binary asset so static hosts serve the compressed bytes
// directly and the worker can decode them without host-specific headers.
detailShards.forEach((shard,index)=>fs.writeFileSync(
  path.join(client,base,'details',`${index}.bin`),gzipSync(JSON.stringify(shard))));
recordShards.forEach((shard,index)=>json(path.join(client,base,'records',`${index}.json`),shard));
json(path.join(client,base,'server-index.json'),{rows:serverRows,dictionaries,vocabulary,termLabels,editionGroups:identityReview.editionGroups});
const metadata=JSON.parse(fs.readFileSync(path.join(root,'dist/data/catalog-meta.json'),'utf8'));
metadata.discoveryDescriptions=descriptions.coverage;
metadata.identityReview=identityReview.summary;
metadata.discoveryDescriptionDefinition='Original source descriptions remain unchanged in description. Separately authored discoveryDescription text summarizes the game premise and play from cited factual sources. This display copy does not alter similarity vectors, recommendation scores, or map coordinates.';
json(path.join(client,'data/catalog-meta.json'),metadata);
json(path.join(client,base,'catalog-meta.json'),metadata);
json(path.join(client,'data/discovery-description-coverage.json'),descriptions.coverage);
const manifest={version,count:games.length,indexUrl:`${base}/index.json`,mapUrl:`${base}/map.bin`,runtimeConfigUrl:`${base}/config.json`,regions:overview.transformRegions(layout.regions),layoutMethod:(layout.method||'Metadata cosine UMAP')+'; disconnected island gaps compacted; crowded points gently separated',platforms:[...new Set(games.flatMap(game=>game.platforms||[]))].sort(),metaUrl:`${base}/catalog-meta.json`,sourceDate:metadata.sourceDate||metadata.snapshotDate||null,modelVersion:MODEL_VERSION,discoveryDescriptions:descriptions.coverage};
manifest.embeddingModel=embeddingAssets.metadata.projection;
if(registeredBackgrounds){
  manifest.registeredBackgrounds={...registeredBackgrounds,themes:Object.fromEntries(
    registeredThemes.map(theme=>[theme,`${registeredBackgrounds.themes[theme]}?v=${version}`]),
  )};
}
const config={manifest,base,recordBase:`${base}/records`,recordShardCount:shardCount,detailShardCount:shardCount,detailShardEncoding:'gzip',queryFormat:'tuples-v2',schema,featureParts,featureBytes:packed.byteLength,serverIndexUrl:`${base}/server-index.json`,defaults:DEFAULT_WEIGHTS,defaultPopularity:DEFAULT_POPULARITY_WEIGHT,embeddingWeight:DEFAULT_EMBEDDING_WEIGHT};
json(path.join(client,'runtime-manifest.json'),manifest);
json(path.join(client,base,'config.json'),config);
json(path.join(root,'server/runtime-config.json'),config);
// Keep cache rules disjoint: hosts combine values from matching header blocks.
const revalidated=['/',...fs.readdirSync(client,{withFileTypes:true}).filter(entry=>entry.isFile()).map(entry=>`/${entry.name}`),'/data/*'];
fs.writeFileSync(path.join(client,'_headers'),'/*\n  X-Content-Type-Options: nosniff\n\nhttps://checkpoint-preview.:subdomain.workers.dev/*\n  X-Robots-Tag: noindex\n\n'+revalidated.map(url=>`${url}\n  Cache-Control: public, max-age=0, must-revalidate\n`).join('\n')+'\n/runtime/*\n  Cache-Control: public, max-age=31536000, immutable\n');
const fragments=['dist/ranking-policy.js','dist/search-aliases.js','dist/similarity-scoring.js','dist/similarity-embeddings.js','server/packed-format.js','server/runtime.js','server/worker.js']
  .map(filename=>fs.readFileSync(path.join(root,filename),'utf8').replace(/^import .*?;\s*$/gm,'').replace(/^export (?!default)/gm,''));
fs.mkdirSync(path.join(root,'dist/server'),{recursive:true});
fs.copyFileSync(path.join(root,'LICENSE'),path.join(root,'dist/server/LICENSE.txt'));
fs.writeFileSync(path.join(root,'dist/server/index.js'),`// Generated by scripts/build-runtime.mjs.\nconst RUNTIME_CONFIG=${JSON.stringify(config)};\n${fragments.join('\n')}\n`);
// The generated API bundle is a reference implementation, outside the static
// deployment stage. Wrangler's default target serves assets without a Worker.
// Public Cloudflare URLs are paused until deployment is requested again.
json(path.join(root,'dist/server/wrangler.json'),{name:'checkpoint',compatibility_date:'2026-11-17',workers_dev:false,preview_urls:false,assets:{directory:'../client'}});
fs.mkdirSync(path.join(root,'dist/.openai'),{recursive:true});
fs.copyFileSync(path.join(root,'.openai/hosting.json'),path.join(root,'dist/.openai/hosting.json'));
const startupBytes=fs.statSync(path.join(client,base,'index.json')).size+map.byteLength;
console.log(JSON.stringify({count:games.length,version,startupBytes,featureBytes:packed.byteLength,nonzeros,recordShards:shardCount,detailShards:shardCount,queryFormat:config.queryFormat,encodedTerms,termLabels:termLabels.length,discoveryDescriptions:descriptions.coverage,estimated150kFeatureBytes:Math.round(packed.byteLength/games.length*150000)},null,2));
