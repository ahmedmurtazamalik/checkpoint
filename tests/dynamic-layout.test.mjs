import assert from 'node:assert/strict';
import {readDynamicGraph,generateDynamicLayout,edgeSimilarity,LayoutCancelled,loadDynamicGraph} from '../dist/dynamic-layout-worker.js';
import {DEFAULT_WEIGHTS,PRESETS} from '../dist/similarity.js';
const factors=['gameplay','combat','exploration','story','atmosphere','challenge'];
const weights=Object.fromEntries(factors.map(f=>[f,1]));
const count=12,base=new Float32Array(count*2),anchors=new Float32Array(count*12);
for(let i=0;i<count;i++){
  base[i*2]=(i%4)*170;base[i*2+1]=Math.floor(i/4)*150;
  for(let f=0;f<6;f++){anchors[i*12+f*2]=Math.sin(i*.8+f*1.6)*600;anchors[i*12+f*2+1]=Math.cos(i*.7+f*1.2)*500;}
}
const left=[],right=[],similarities=[];
for(let i=0;i<count-1;i++){left.push(i);right.push(i+1);similarities.push(...factors.map((_,f)=>f%2===i%2?230:30));}
const arrays={base,anchors,masks:new Uint8Array(count).fill(63),left:new Uint32Array(left),right:new Uint32Array(right),similarities:new Uint8Array(similarities)};
function encode(){
  let size=0;const offsets={},parts=[];
  for(const [key,array] of Object.entries(arrays)){const padding=(-size)&3;if(padding){parts.push(new Uint8Array(padding));size+=padding;}const bytes=new Uint8Array(array.buffer,array.byteOffset,array.byteLength);offsets[key]={offset:size,bytes:bytes.byteLength};parts.push(bytes);size+=bytes.byteLength;}
  const meta={version:1,count,edges:left.length,factors,defaultWeights:weights,arrays:offsets};let header=new TextEncoder().encode(JSON.stringify(meta));const padded=new Uint8Array((header.length+3)&~3);padded.fill(32);padded.set(header);header=padded;
  const result=new Uint8Array(8+header.length+size);result.set(new TextEncoder().encode('WPDL'));new DataView(result.buffer).setUint32(4,header.length,true);result.set(header,8);let pos=8+header.length;for(const bytes of parts){result.set(bytes,pos);pos+=bytes.length;}return result.buffer;
}
const graph=readDynamicGraph(encode());
assert.equal(graph.count,count);assert.deepEqual(graph.base,base);
const whole=encode(),parts=[];for(let offset=0;offset<whole.byteLength;offset+=512)parts.push({url:`dynamic-layout-${parts.length}.bin`,offset,bytes:Math.min(512,whole.byteLength-offset)});
const manifest={format:'waypoint-dynamic-parts-v1',totalBytes:whole.byteLength,parts};let active=0,maxActive=0;const requested=[];
const fetcher=async url=>{
  requested.push(url);if(new URL(url).pathname.endsWith('.json'))return {ok:true,json:async()=>manifest};
  const part=parts.find(p=>url.includes(p.url));assert(part);active++;maxActive=Math.max(maxActive,active);
  return {ok:true,arrayBuffer:async()=>{await new Promise(r=>setTimeout(r,0));active--;return whole.slice(part.offset,part.offset+part.bytes);}};
};
const multipart=await loadDynamicGraph('./dynamic-layout.json?v=7',{fetcher});
assert.deepEqual(multipart.base,graph.base,'Multipart fetch must reconstruct the exact graph');assert(maxActive<=2,'Chunk downloads must have bounded concurrency');
assert(requested.every(url=>new URL(url).search==='?v=7'),'Chunk URLs must inherit the manifest cache version');
await assert.rejects(loadDynamicGraph('./dynamic-layout.json',{fetcher:async url=>new URL(url).pathname.endsWith('.json')?{ok:true,json:async()=>manifest}:{ok:false,status:404}}),/part unavailable/,'Missing chunks must report a useful error');

assert.throws(()=>readDynamicGraph(new ArrayBuffer(16)),/Invalid dynamic/);
const defaults=await generateDynamicLayout(graph,weights);
assert.deepEqual(defaults,base,'Reset must restore exact offline UMAP coordinates');
assert.notEqual(defaults.buffer,graph.base.buffer,'Results must transfer without detaching the loaded graph');
const onlyGameplay={gameplay:100},onlyStory={story:100},progress=[];
const gameplay=await generateDynamicLayout(graph,onlyGameplay,{onProgress:p=>progress.push(p),yieldControl:async()=>{}});
const story=await generateDynamicLayout(graph,onlyStory,{yieldControl:async()=>{}});
assert(gameplay.every(Number.isFinite)&&story.every(Number.isFinite),'All global reflow coordinates must be finite');
assert(gameplay.some((p,i)=>Math.abs(p-story[i])>20),'Changing factor importance must meaningfully reshape geometry');
assert.deepEqual(await generateDynamicLayout(graph,onlyGameplay,{yieldControl:async()=>{}}),gameplay,'A repeated request must produce deterministic geometry');
assert.equal(progress.at(-1),1);assert.equal(progress.length,28,'Runtime work must have bounded passes');
let cancelled=false;
await assert.rejects(generateDynamicLayout(graph,onlyStory,{isCancelled:()=>cancelled,yieldControl:async()=>{cancelled=true;}}),LayoutCancelled,'Stale layout jobs must yield and cancel');
const partial={...graph,masks:new Uint8Array(count).fill(63),similarities:new Uint8Array(graph.similarities)};partial.masks[1]=1;partial.similarities.fill(0,0,6);partial.similarities[0]=255;
const w=new Array(6).fill(1/6),norms=Float64Array.from({length:64},(_,mask)=>Math.sqrt(factors.reduce((sum,_,f)=>sum+((mask&(1<<f))?1/6:0),0)));
assert(Math.abs(edgeSimilarity(partial,0,w,norms)-Math.sqrt(1/6))<1e-7,'Missing blocks must normalize by each endpoint’s known weighted norm');

const solve=(source,importance)=>generateDynamicLayout(source,importance,{yieldControl:async()=>{}});
const maxDisplacement=(before,after)=>{
  let maximum=0;for(let i=0;i<before.length;i+=2)maximum=Math.max(maximum,Math.hypot(after[i]-before[i],after[i+1]-before[i+1]));return maximum;
};
// Both directions must approach the balanced map smoothly. The former absolute
// spring lengths triggered the full reflow even for a single tiny slider step.
for(const direction of [-1,1]){
  const near=await solve(graph,{...weights,gameplay:1+direction*.01});
  const nearer=await solve(graph,{...weights,gameplay:1+direction*.001});
  const nearDistance=maxDisplacement(base,near),nearerDistance=maxDisplacement(base,nearer);
  assert(nearDistance>0&&nearDistance<2,'A tiny slider step must preserve the existing overview');
  assert(nearerDistance<.25&&nearerDistance<nearDistance*.2+.001,'A ten-times smaller step must converge toward balanced geometry');
}

const scatteredBase=Float32Array.from(base,(_,i)=>i%2?Math.cos((i>>1)*.79)*200-(i>>1)*5:Math.sin((i>>1)*1.37)*120+(i>>1)*13);
const neutral={...graph,base:scatteredBase,anchors:new Float32Array(count*12),similarities:new Uint8Array(graph.edges*6).fill(200)};
assert(maxDisplacement(neutral.base,await solve(neutral,onlyStory))<.001,'Reweighting factor-independent edges must preserve all existing local scatter');

// Geometry must not depend on the orientation or placement of an invisible
// repulsion grid. Large anchors also exercise the displacement and step bounds.
const stress={...graph,base:scatteredBase,anchors:Float32Array.from(anchors,value=>value*35)};
const angle=.623,cos=Math.cos(angle),sin=Math.sin(angle),tx=173,ty=-291;
const transform=(coordinates,translate=false)=>{
  const result=new Float32Array(coordinates.length);
  for(let i=0;i<coordinates.length;i+=2){result[i]=coordinates[i]*cos-coordinates[i+1]*sin+(translate?tx:0);result[i+1]=coordinates[i]*sin+coordinates[i+1]*cos+(translate?ty:0);}return result;
};
const stressLayout=await solve(stress,onlyGameplay);
const transformedLayout=await solve({...stress,base:transform(stress.base,true),anchors:transform(stress.anchors)},onlyGameplay);
assert(maxDisplacement(transform(stressLayout,true),transformedLayout)<.01,'Layout must rotate and translate with the map, without axis-aligned boxes');

// A category with a common semantic displacement should move as a scattered
// island; its internal point pattern must survive a meaningful preset change.
const islandCount=15,islandBase=new Float32Array(islandCount*2),islandAnchors=new Float32Array(islandCount*12),islandLeft=[],islandRight=[];
const offsets=[[-23,-11],[-8,24],[14,3],[31,19],[6,-25]],centers=[[-300,0],[50,240],[350,-80]];
for(let group=0;group<3;group++)for(let j=0;j<5;j++){
  const i=group*5+j;islandBase[i*2]=centers[group][0]+offsets[j][0];islandBase[i*2+1]=centers[group][1]+offsets[j][1];
  for(let f=0;f<6;f++){islandAnchors[i*12+f*2]=Math.sin(group+f*1.3)*1000;islandAnchors[i*12+f*2+1]=Math.cos(group*.8+f*.9)*1000;}
  for(let k=0;k<j;k++){islandLeft.push(group*5+k);islandRight.push(i);}
}
const islands={...graph,count:islandCount,edges:islandLeft.length,base:islandBase,anchors:islandAnchors,masks:new Uint8Array(islandCount).fill(63),left:new Uint32Array(islandLeft),right:new Uint32Array(islandRight),similarities:new Uint8Array(islandLeft.length*6).fill(200)};
const movedIslands=await solve(islands,onlyGameplay);
assert(maxDisplacement(islandBase,movedIslands)>50,'Category movement must remain meaningful');
for(let group=0;group<3;group++)for(let j=1;j<5;j++){
  const origin=group*10,point=origin+j*2;
  assert(Math.hypot((movedIslands[point]-movedIslands[origin])-(islandBase[point]-islandBase[origin]),(movedIslands[point+1]-movedIslands[origin+1])-(islandBase[point+1]-islandBase[origin+1]))<.002,'A moving island must retain its internal scattered shape');
}

const presetGraph={...graph,meta:{...graph.meta,defaultWeights:DEFAULT_WEIGHTS}},presetLayouts=[];
for(const [name,preset] of Object.entries(PRESETS))if(name!=='balanced'){
  const coordinates=await solve(presetGraph,preset);
  assert(coordinates.every(Number.isFinite),`${name} preset must produce finite coordinates`);
  assert(maxDisplacement(base,coordinates)>5,`${name} preset must meaningfully reshape the map`);
  for(const previous of presetLayouts)assert(maxDisplacement(previous,coordinates)>5,'Distinct presets must produce distinct map geometry');
  presetLayouts.push(coordinates);
}
console.log('Dynamic layout checks passed: binary loading, exact reset, continuous slider changes, preserved scatter, coordinate-independent geometry, distinct presets, cancellation, and missing-factor normalization.');
