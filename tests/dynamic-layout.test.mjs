import assert from 'node:assert/strict';
import {readDynamicGraph,generateDynamicLayout,edgeSimilarity,LayoutCancelled,loadDynamicGraph} from '../dist/dynamic-layout-worker.js';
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
console.log('Dynamic layout checks passed: binary parsing and bounded multipart loading, exact reset, meaningful factor changes, finite deterministic global geometry, cancellation, and missing-factor normalization.');
