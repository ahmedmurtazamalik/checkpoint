import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { prepareGames, DEFAULT_WEIGHTS, FACTORS } from '../dist/similarity.js';
import { generateLayout } from '../dist/layout-worker.js';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const source=JSON.parse(fs.readFileSync(path.join(root,'dist/data/games.json'),'utf8'));
const games=Array.isArray(source)?source:source.games;
prepareGames(games);
const started=Date.now();
const python=path.join(root,'.venv/bin/python');
if(fs.existsSync(python) && !process.argv.includes('--force-graph')) {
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
  fs.writeFileSync(featurePath,JSON.stringify({rows,dimensions:size*FACTORS.length,weights:DEFAULT_WEIGHTS}));
  const result=spawnSync(python,[path.join(root,'scripts/build_umap.py'),featurePath,path.join(root,'dist/data/layout.json')],{stdio:'inherit',env:{...process.env,NUMBA_NUM_THREADS:'2',NUMBA_CACHE_DIR:path.join(root,'.cache/numba')}});
  if(result.status!==0)process.exit(result.status||1);
  console.log(`Built ${games.length} UMAP positions in ${((Date.now()-started)/1000).toFixed(1)}s`);
  process.exit(0);
}
const result=generateLayout(games,DEFAULT_WEIGHTS,null,(progress,message)=>console.log(`${Math.round(progress*100)}% ${message}`));
fs.writeFileSync(path.join(root,'dist/data/layout.json'),JSON.stringify({...result,builtAt:new Date().toISOString(),count:games.length}));
console.log(`Built ${games.length} positions and ${result.edges} graph edges in ${((Date.now()-started)/1000).toFixed(1)}s`);
