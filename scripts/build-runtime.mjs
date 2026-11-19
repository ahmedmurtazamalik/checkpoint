import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import {readCatalogBytes} from './catalog-source.mjs';
import {readDiscoveryDescriptions,applyDiscoveryDescriptions} from './discovery-descriptions.mjs';
import {readIdentityReview,applyIdentityReview,IDENTITY_REVIEW_PATH} from './identity-review.mjs';
import {prepareGames,getFranchise,audienceScore,receptionScore,FACTORS,DEFAULT_WEIGHTS,DEFAULT_POPULARITY_WEIGHT,MODEL_VERSION} from '../dist/similarity.js';
import {MAGIC,FORMAT_VERSION,align4,normalize,shardFor} from '../server/packed-format.js';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const client=path.join(root,'dist/client');
const types={u32:Uint32Array,u16:Uint16Array,u8:Uint8Array,f32:Float32Array};
const json=(file,value)=>fs.writeFileSync(file,JSON.stringify(value));
const sourceBytes=readCatalogBytes();
const layoutBytes=fs.readFileSync(path.join(root,'dist/data/layout.json'));
const source=JSON.parse(sourceBytes), sourceGames=Array.isArray(source)?source:source.games;
const identityReview=applyIdentityReview(sourceGames,readIdentityReview()),games=identityReview.games;
const descriptions=readDiscoveryDescriptions(games,{requireComplete:process.argv.includes('--require-description-coverage')});
const layout=JSON.parse(layoutBytes);
if(!games.length || new Set(games.map(game=>game.id)).size!==games.length) throw Error('Catalog must contain unique game IDs');
for(const game of games) if(!Array.isArray(layout.positions?.[game.id]) || !layout.positions[game.id].every(Number.isFinite)) throw Error(`Missing finite map position: ${game.id}`);
const versionHash=crypto.createHash('sha256').update(sourceBytes).update(layoutBytes).update(MODEL_VERSION).update(fs.readFileSync(path.join(root,'dist/similarity.js'))).update(fs.readFileSync(fileURLToPath(import.meta.url)));
versionHash.update(fs.readFileSync(path.join(root,'scripts/discovery-descriptions.mjs')));
versionHash.update(fs.readFileSync(path.join(root,'scripts/identity-review.mjs'))).update(fs.readFileSync(IDENTITY_REVIEW_PATH));
for(const file of descriptions.files)versionHash.update(file.name).update('\0').update(file.bytes).update('\0');
for(const filename of fs.readdirSync(path.join(root,'dist/data')).filter(name=>/^(?:dynamic-|preset-)/.test(name)).sort())versionHash.update(filename).update(fs.readFileSync(path.join(root,'dist/data',filename)));
const version=versionHash.digest('hex').slice(0,16);
const base=`/runtime/${version}`;
fs.rmSync(client,{recursive:true,force:true});
fs.mkdirSync(path.join(client,base,'details'),{recursive:true});
for(const entry of fs.readdirSync(path.join(root,'dist'),{withFileTypes:true})) if(entry.isFile() && /\.(?:html|js|css|svg|ico|woff2?)$/.test(entry.name)) fs.copyFileSync(path.join(root,'dist',entry.name),path.join(client,entry.name));
fs.mkdirSync(path.join(client,'data'),{recursive:true});
for(const entry of fs.readdirSync(path.join(root,'dist/data'))) if(entry==='catalog-meta.json' || /^(?:dynamic-|preset-)/.test(entry)) fs.copyFileSync(path.join(root,'dist/data',entry),path.join(client,'data',entry));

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
games.forEach((game,index)=>{
  FACTORS.forEach((factor,f)=>{if(game._vectors[factor].keys.length)knownMasks[index]|=1<<f;for(const key of game._vectors[factor].keys)counts[f*vocabularySize+key]++;});
  audiences[index]=audienceScore(game);receptions[index]=receptionScore(game);popularities[index]=game._popularity;positives[index]=Number(game.positive)||0;years[index]=Number(game.year)||0;ratings[index]=game.rating==null?-1:Number(game.rating);
  franchiseById.set(game.id,getFranchise(game));
  for(const kind of Object.keys(dictionaries)) {
    for(const value of game[kind]||[]) {const key=intern(kind,value);if(key!==null)collectionValues[kind].push(key);}
    collectionOffsets[kind].push(collectionValues[kind].length);
  }
});
if(Object.values(dictionaries).some(dictionary=>dictionary.length>65535)) throw Error('Metadata dictionary exceeds uint16 format');
const postingOffsets=new Uint32Array(termCount+1);
for(let i=0;i<termCount;i++)postingOffsets[i+1]=postingOffsets[i]+counts[i];
const cursor=postingOffsets.slice(0,-1),postingDocs=new Uint32Array(nonzeros),postingValues=new Float32Array(nonzeros);
games.forEach((game,index)=>FACTORS.forEach((factor,f)=>game._vectors[factor].keys.forEach((key,k)=>{const slot=cursor[f*vocabularySize+key]++;postingDocs[slot]=index;postingValues[slot]=game._vectors[factor].values[k];})));
const arrays={postingOffsets,postingDocs,postingValues,knownMasks,audiences,receptions,popularities,positives,years,ratings};
for(const kind of Object.keys(dictionaries)){arrays[`${kind}Offsets`]=new Uint32Array(collectionOffsets[kind]);arrays[`${kind}Values`]=new Uint16Array(collectionValues[kind]);}
const schema={count:games.length,vocabularySize,termCount,nonzeros,sections:{}};
let bytes=32;
for(const [name,array] of Object.entries(arrays)){bytes=align4(bytes);schema.sections[name]={offset:bytes,length:array.length,type:Object.keys(types).find(type=>array instanceof types[type])};bytes+=array.byteLength;}
const packed=new ArrayBuffer(align4(bytes));
new Uint32Array(packed,0,8).set([MAGIC,FORMAT_VERSION,games.length,vocabularySize,termCount,nonzeros,0,0]);
for(const [name,array] of Object.entries(arrays))new Uint8Array(packed,schema.sections[name].offset,array.byteLength).set(new Uint8Array(array.buffer,array.byteOffset,array.byteLength));
const featureParts=[];
for(let offset=0,part=0;offset<packed.byteLength;offset+=8*1024*1024,part++){
  const chunk=Buffer.from(packed,offset,Math.min(8*1024*1024,packed.byteLength-offset));
  const filename=`features-${part}.bin`;fs.writeFileSync(path.join(client,base,filename),chunk);featureParts.push({url:`${base}/${filename}`,offset,bytes:chunk.length});
}

function region(game){const t=(game.tags||[]).join(' ').toLowerCase();if(/horror|survival horror|psychological horror/.test(t))return 7;if(/racing|sports|football|basketball/.test(t))return 5;if(/strategy|tactical|turn-based|4x|tower defense|rts/.test(t))return 2;if(/simulation|farming|city builder|management|automation/.test(t))return 4;if(/rpg|role-playing|souls-like|jrpg/.test(t))return 1;if(/metroidvania|exploration|adventure|open world/.test(t))return 3;if(/puzzle|casual|hidden object|relaxing/.test(t))return 6;return 0;}
const columns=['id','name','year','rating','popularity','platforms','region','franchise','steamId','cover','tags','genres','ratingSource','audienceConfidence'];
const browserRows=games.map(game=>[game.id,game.name,game.year??null,game.rating??null,game.popularity||0,game.platforms||[],region(game),franchiseById.get(game.id),game.steamId||null,game.steamId?null:game.cover||null,(game.tags||[]).slice(0,3),(game.genres||[]).slice(0,1),game.ratingSource||null,game.audience?.confidence||null]);
json(path.join(client,base,'index.json'),{columns,rows:browserRows});
const serverRows=games.map(game=>[game.id,game.name,franchiseById.get(game.id),game.steamId||null,game.steamId?null:game.cover||null,region(game),game.ratingSource||null,game.editionKey||null]);
json(path.join(client,base,'server-index.json'),{rows:serverRows,dictionaries,vocabulary});
const map=new Float32Array(games.length*2);
games.forEach((game,index)=>map.set(layout.positions[game.id],index*2));
fs.writeFileSync(path.join(client,base,'map.bin'),Buffer.from(map.buffer));
const shards=Array.from({length:256},()=>({}));
for(const game of games){
  const detail=Object.fromEntries(Object.entries(game).filter(([key])=>!key.startsWith('_')));
  detail.franchise=franchiseById.get(game.id);
  // Query vectors live in independently fetched detail shards, not a second
  // all-catalog feature graph held in the Worker isolate.
  const query=FACTORS.map(factor=>({keys:game._vectors[factor].keys,values:game._vectors[factor].values,terms:game._terms[factor]}));
  shards[shardFor(game.id)][game.id]={game:detail,query};
}
shards.forEach((shard,index)=>json(path.join(client,base,'details',`${index}.json`),shard));
const metadata=JSON.parse(fs.readFileSync(path.join(root,'dist/data/catalog-meta.json'),'utf8'));
metadata.discoveryDescriptions=descriptions.coverage;
metadata.identityReview=identityReview.summary;
metadata.discoveryDescriptionDefinition='Original source descriptions remain unchanged in description. Separately authored discoveryDescription text summarizes the game premise and play from cited factual sources. This display copy does not alter similarity vectors, recommendation scores, or map coordinates.';
json(path.join(client,'data/catalog-meta.json'),metadata);
json(path.join(client,'data/discovery-description-coverage.json'),descriptions.coverage);
const manifest={version,count:games.length,indexUrl:`${base}/index.json`,mapUrl:`${base}/map.bin`,regions:layout.regions||[],layoutMethod:layout.method||'Metadata cosine UMAP',platforms:[...new Set(games.flatMap(game=>game.platforms||[]))].sort(),metaUrl:'/data/catalog-meta.json',sourceDate:metadata.sourceDate||metadata.snapshotDate||null,modelVersion:MODEL_VERSION,discoveryDescriptions:descriptions.coverage};
const config={manifest,base,schema,featureParts,featureBytes:packed.byteLength,serverIndexUrl:`${base}/server-index.json`,defaults:DEFAULT_WEIGHTS,defaultPopularity:DEFAULT_POPULARITY_WEIGHT};
json(path.join(client,'runtime-manifest.json'),manifest);
json(path.join(root,'server/runtime-config.json'),config);
const fragments=['packed-format.js','runtime.js','worker.js'].map(filename=>fs.readFileSync(path.join(root,'server',filename),'utf8').replace(/^import .*?;\s*$/gm,'').replace(/^export (?!default)/gm,''));
fs.mkdirSync(path.join(root,'dist/server'),{recursive:true});
fs.writeFileSync(path.join(root,'dist/server/index.js'),`// Generated by scripts/build-runtime.mjs.\nconst RUNTIME_CONFIG=${JSON.stringify(config)};\n${fragments.join('\n')}\n`);
json(path.join(root,'dist/server/wrangler.json'),{name:'waypoint-game-atlas',main:'index.js',compatibility_date:'2026-11-17',assets:{directory:'../client',binding:'ASSETS',run_worker_first:true}});
fs.mkdirSync(path.join(root,'dist/.openai'),{recursive:true});
fs.copyFileSync(path.join(root,'.openai/hosting.json'),path.join(root,'dist/.openai/hosting.json'));
const startupBytes=fs.statSync(path.join(client,base,'index.json')).size+map.byteLength;
console.log(JSON.stringify({count:games.length,version,startupBytes,featureBytes:packed.byteLength,nonzeros,detailShards:256,discoveryDescriptions:descriptions.coverage,estimated150kFeatureBytes:Math.round(packed.byteLength/games.length*150000)},null,2));
