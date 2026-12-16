import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import {readCatalog} from './catalog-source.mjs';
import {extendOverview} from './incremental-layout.mjs';
import { prepareGames, DEFAULT_WEIGHTS, FACTORS, MODEL_VERSION } from '../dist/similarity.js';
import { generateLayout } from '../dist/layout-worker.js';
const preserveOverview=process.argv.includes('--preserve-overview');
const incremental=process.argv.includes('--incremental');
const forceGraph=process.argv.includes('--force-graph');
if([preserveOverview,incremental,forceGraph].filter(Boolean).length>1)
  throw Error('Choose only one of --incremental, --preserve-overview or --force-graph');
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const source=readCatalog();
const games=Array.isArray(source)?source:source.games;
prepareGames(games);
const started=Date.now();
const python=path.join(root,'.venv/bin/python');
const overviewPath=path.join(root,'dist/data/layout.json');
if(incremental || preserveOverview || fs.existsSync(python) && !forceGraph) {
  let size=1;
  for(const game of games)for(const factor of FACTORS)for(const key of game._vectors[factor].keys)size=Math.max(size,key+1);
  const total=Object.values(DEFAULT_WEIGHTS).reduce((a,b)=>a+b,0);
  const rows=games.map(game=>{
    const keys=[],values=[];
    FACTORS.forEach((factor,index)=>{
      const scale=Math.sqrt(DEFAULT_WEIGHTS[factor]/total),vector=game._vectors[factor];
      vector.keys.forEach((key,k)=>{keys.push(index*size+key);values.push(vector.values[k]*scale);});
    });
    return {id:game.id,keys,values,tags:game.tags,popularity:game.popularity};
  });
  fs.mkdirSync(path.join(root,'.cache'),{recursive:true});
  const featurePath=path.join(root,'.cache/layout-features.json');
  fs.writeFileSync(featurePath,JSON.stringify({rows,dimensions:size*FACTORS.length,weights:DEFAULT_WEIGHTS,modelVersion:MODEL_VERSION}));
  if(incremental){
    const previous=JSON.parse(fs.readFileSync(overviewPath,'utf8'));
    const updated=extendOverview(previous,rows,MODEL_VERSION);
    if(updated!==previous)fs.writeFileSync(overviewPath,JSON.stringify(updated));
    const retained=Object.keys(previous.positions).length;
    console.log(`Exported model features, retained ${retained} positions and placed ${games.length-retained} additions`);
    process.exit(0);
  }
  if(preserveOverview){
    const previous=JSON.parse(fs.readFileSync(overviewPath,'utf8'));
    if(!previous.positions||Object.keys(previous.positions).length!==games.length||
        games.some(game=>previous.positions[game.id]?.length!==2||!previous.positions[game.id].every(Number.isFinite))){
      throw Error('The existing overview does not cover the current game IDs. Refit the overview without --preserve-overview.');
    }
    const overviewModelVersion=Object.hasOwn(previous,'overviewModelVersion')?previous.overviewModelVersion:previous.modelVersion??null;
    fs.writeFileSync(overviewPath,JSON.stringify({...previous,overviewModelVersion,modelVersion:MODEL_VERSION,preservedOverview:true}));
    console.log(`Exported model features and retained existing overview for ${games.length} games`);
    process.exit(0);
  }
  const result=spawnSync(python,[path.join(root,'scripts/build_umap.py'),featurePath,overviewPath],{stdio:'inherit',env:{...process.env,NUMBA_NUM_THREADS:'2',NUMBA_CACHE_DIR:path.join(root,'.cache/numba')}});
  if(result.status!==0)process.exit(result.status||1);
  console.log(`Built ${games.length} UMAP positions in ${((Date.now()-started)/1000).toFixed(1)}s`);
  process.exit(0);
}
const result=generateLayout(games,DEFAULT_WEIGHTS,null,(progress,message)=>console.log(`${Math.round(progress*100)}% ${message}`));
fs.writeFileSync(overviewPath,JSON.stringify({...result,builtAt:new Date().toISOString(),count:games.length,modelVersion:MODEL_VERSION}));
console.log(`Built ${games.length} positions and ${result.edges} graph edges in ${((Date.now()-started)/1000).toFixed(1)}s`);
