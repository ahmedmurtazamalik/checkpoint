const FACTORS=['gameplay','combat','exploration','story','atmosphere','challenge'];
const clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
const defaultYield=()=>new Promise(resolve=>setTimeout(resolve,0));
export class LayoutCancelled extends Error {constructor(){super('Layout superseded');this.name='LayoutCancelled';}}

export function readDynamicGraph(buffer){
  const bytes=new Uint8Array(buffer),view=new DataView(buffer);
  if(buffer.byteLength<12||String.fromCharCode(...bytes.subarray(0,4))!=='WPDL')throw new Error('Invalid dynamic map file');
  const headerBytes=view.getUint32(4,true);if(headerBytes>buffer.byteLength-8||headerBytes%4)throw new Error('Invalid dynamic map header');
  const meta=JSON.parse(new TextDecoder().decode(bytes.subarray(8,8+headerBytes))),base=8+headerBytes;
  if(meta.version!==1||!Number.isSafeInteger(meta.count)||meta.count<1||!Number.isSafeInteger(meta.edges)||meta.edges<0||meta.factors?.join()!==FACTORS.join())throw new Error('Unsupported dynamic map format');
  const array=(name,Type,length)=>{const item=meta.arrays?.[name],offset=base+(item?.offset??-1);if(!item||offset<base||offset%Type.BYTES_PER_ELEMENT||item.bytes!==length*Type.BYTES_PER_ELEMENT||offset+item.bytes>buffer.byteLength)throw new Error(`Invalid ${name} data`);return new Type(buffer,offset,length);};
  const graph={meta,count:meta.count,edges:meta.edges,base:array('base',Float32Array,meta.count*2),anchors:array('anchors',Float32Array,meta.count*12),masks:array('masks',Uint8Array,meta.count),left:array('left',Uint32Array,meta.edges),right:array('right',Uint32Array,meta.edges),similarities:array('similarities',Uint8Array,meta.edges*6)};
  if(!FACTORS.every(f=>Number.isFinite(meta.defaultWeights?.[f])&&meta.defaultWeights[f]>=0)||!FACTORS.some(f=>meta.defaultWeights[f]>0))throw new Error('Invalid default factor weights');
  for(const mask of graph.masks)if(mask>63)throw new Error('Invalid known-factor mask');
  for(let e=0;e<graph.edges;e++)if(graph.left[e]>=graph.count||graph.right[e]>=graph.count)throw new Error('Dynamic map edge outside catalog');
  for(const value of graph.base)if(!Number.isFinite(value))throw new Error('Invalid base map coordinates');
  for(const value of graph.anchors)if(!Number.isFinite(value))throw new Error('Invalid factor map coordinates');
  return graph;
}
function normalizedWeights(weights,fallback){const values=FACTORS.map(f=>{const value=Number(weights?.[f]);return Number.isFinite(value)?clamp(value,0,1e6):0;}),sum=values.reduce((a,b)=>a+b,0);return sum?values.map(v=>v/sum):FACTORS.map(f=>(fallback?.[f]||0)/Object.values(fallback||{}).reduce((a,b)=>a+b,0));}
export function edgeSimilarity(graph,edge,weights,norms){
  let score=0;for(let f=0;f<6;f++)score+=weights[f]*graph.similarities[edge*6+f]/255;
  const denominator=norms[graph.masks[graph.left[edge]]]*norms[graph.masks[graph.right[edge]]];
  return denominator?clamp(score/denominator,0,1):0;
}
function maskNorms(weights){const norms=new Float64Array(64);for(let mask=0;mask<64;mask++){let sum=0;for(let f=0;f<6;f++)if(mask&(1<<f))sum+=weights[f];norms[mask]=Math.sqrt(sum);}return norms;}

/** Deform the overview through sparse, baseline-relative springs: O(N+E). */
export async function generateDynamicLayout(graph,weights,{onProgress=()=>{},isCancelled=()=>false,yieldControl=defaultYield,passes=28}={}){
  const n=graph.count,w=normalizedWeights(weights,graph.meta.defaultWeights),defaults=normalizedWeights(graph.meta.defaultWeights,graph.meta.defaultWeights);
  const check=()=>{if(isCancelled())throw new LayoutCancelled();};check();
  const positions=graph.base.slice();
  if(w.every((value,i)=>Math.abs(value-defaults[i])<1e-6)){onProgress(1);return positions;}
  const norms=maskNorms(w),defaultNorms=maskNorms(defaults),targets=new Float32Array(n*2);
  for(let i=0;i<n;i++){
    const mask=graph.masks[i],normalizer=norms[mask]**2,defaultNormalizer=defaultNorms[mask]**2;let dx=0,dy=0;
    for(let f=0;f<6;f++)if(normalizer&&mask&(1<<f)){
      const delta=(normalizer?w[f]/normalizer:0)-(defaultNormalizer?defaults[f]/defaultNormalizer:0);
      dx+=graph.anchors[i*12+f*2]*delta;dy+=graph.anchors[i*12+f*2+1]*delta;
    }
    // A smooth radial bound cannot flatten extreme anchors against box edges.
    dx*=.45;dy*=.45;const distance=Math.hypot(dx,dy),scale=distance?360*Math.tanh(distance/360)/distance:1;
    targets[i*2]=positions[i*2]+dx*scale;targets[i*2+1]=positions[i*2+1]+dy*scale;
  }
  await yieldControl();check();
  const strengths=new Float32Array(graph.edges),lengths=new Float32Array(graph.edges),degree=new Float32Array(n);
  for(let e=0;e<graph.edges;e++){
    const score=edgeSimilarity(graph,e,w,norms),baseline=edgeSimilarity(graph,e,defaults,defaultNorms);
    const strength=(Math.max(0,Math.max(score,baseline)-.16)/.84)**2;if(!strength)continue;
    const a=graph.left[e]*2,b=graph.right[e]*2,baseLength=Math.hypot(positions[b]-positions[a],positions[b+1]-positions[a+1]);
    // Keep the existing local scatter. Only a change in semantic similarity
    // changes an edge's preferred length; a tiny slider step stays tiny.
    strengths[e]=strength;lengths[e]=baseLength*Math.exp((baseline-score)*1.8);degree[graph.left[e]]+=strength;degree[graph.right[e]]+=strength;
  }
  const forceX=new Float32Array(n),forceY=new Float32Array(n);
  passes=clamp(Math.round(passes),1,30);
  for(let pass=0;pass<passes;pass++){
    check();forceX.fill(0);forceY.fill(0);
    for(let e=0;e<graph.edges;e++){
      const strength=strengths[e];if(!strength)continue;const a=graph.left[e],b=graph.right[e],dx=positions[b*2]-positions[a*2],dy=positions[b*2+1]-positions[a*2+1],distance=Math.hypot(dx,dy);
      if(distance<1e-6)continue;
      const force=(distance-lengths[e])/distance*strength,fx=dx*force,fy=dy*force;forceX[a]+=fx;forceY[a]+=fy;forceX[b]-=fx;forceY[b]-=fy;
    }
    for(let i=0;i<n;i++){
      const x=positions[i*2],y=positions[i*2+1],damping=.22/(1+degree[i]);
      const fx=forceX[i]*damping+(targets[i*2]-x)*.12,fy=forceY[i]*damping+(targets[i*2+1]-y)*.12,step=Math.hypot(fx,fy),scale=step>18?18/step:1;
      positions[i*2]=x+fx*scale;positions[i*2+1]=y+fy*scale;
    }
    onProgress((pass+1)/passes);
    if(pass%2===1){await yieldControl();check();}
  }
  return positions;
}

let initialized=null,latestRequest=0;
/** Fetch only two bounded chunks at once, with a single assembled graph allocation. */
export async function loadDynamicGraph(url,{fetcher=fetch,baseURL=globalThis.location?.href||'http://localhost/'}={}){
  const source=new URL(url,baseURL),response=await fetcher(source.href,{cache:'force-cache'});
  if(!response.ok)throw new Error(`Map graph unavailable (${response.status})`);
  if(!source.pathname.endsWith('.json'))return readDynamicGraph(await response.arrayBuffer());
  const manifest=await response.json();
  if(manifest.format!=='waypoint-dynamic-parts-v1'||!Number.isSafeInteger(manifest.totalBytes)||manifest.totalBytes<12||manifest.totalBytes>256*1024*1024||!Array.isArray(manifest.parts)||!manifest.parts.length)throw new Error('Invalid dynamic map manifest');
  let expected=0;
  for(const part of manifest.parts){if(part.offset!==expected||!Number.isSafeInteger(part.bytes)||part.bytes<1||part.bytes>8*1024*1024||typeof part.url!=='string')throw new Error('Invalid dynamic map part range');expected+=part.bytes;}
  if(expected!==manifest.totalBytes)throw new Error('Incomplete dynamic map manifest');
  const assembled=new Uint8Array(manifest.totalBytes);let next=0,failed=false;
  const consume=async()=>{
    try{while(next<manifest.parts.length&&!failed){const part=manifest.parts[next++],partURL=new URL(part.url,source);if(!partURL.search)partURL.search=source.search;
      const item=await fetcher(partURL.href,{cache:'force-cache'});if(!item.ok)throw new Error(`Map graph part unavailable (${item.status})`);
      const buffer=await item.arrayBuffer();if(buffer.byteLength!==part.bytes)throw new Error('Incomplete dynamic map part');
      if(part.sha256&&globalThis.crypto?.subtle){const digest=await crypto.subtle.digest('SHA-256',buffer),hash=Array.from(new Uint8Array(digest),n=>n.toString(16).padStart(2,'0')).join('');if(hash!==part.sha256)throw new Error('Dynamic map part checksum mismatch');}
      assembled.set(new Uint8Array(buffer),part.offset);
    }}catch(error){failed=true;throw error;}
  };
  await Promise.all([consume(),consume()]);return readDynamicGraph(assembled.buffer);
}
async function initialize(message){
  const graph=await loadDynamicGraph(message.url);
  if(message.ids){
    if(message.ids.length!==graph.count)throw new Error('Map graph does not match catalog size');
    if(globalThis.crypto?.subtle&&graph.meta.idsHash){const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(message.ids.join('\n'))),hash=Array.from(new Uint8Array(digest),n=>n.toString(16).padStart(2,'0')).join('');if(hash!==graph.meta.idsHash)throw new Error('Map graph does not match catalog order');}
  }
  return graph;
}
if(typeof self!=='undefined'&&typeof self.postMessage==='function')self.onmessage=async({data})=>{
  if(data.type==='init'){
    latestRequest++;initialized=initialize(data);try{const graph=await initialized;self.postMessage({type:'ready',count:graph.count,edges:graph.edges});}catch(error){self.postMessage({type:'error',message:error.message});}return;
  }
  if(data.type==='cancel'){latestRequest++;return;}
  if(data.type!=='layout')return;
  const version=++latestRequest,requestId=data.requestId;
  try{
    if(!initialized)throw new Error('Initialize the map graph first');const graph=await initialized;
    if(version!==latestRequest)return;
    const coordinates=await generateDynamicLayout(graph,data.weights,{isCancelled:()=>version!==latestRequest,onProgress:progress=>self.postMessage({type:'progress',progress,requestId})});
    if(version===latestRequest)self.postMessage({type:'layout',coordinates,requestId,weights:data.weights},[coordinates.buffer]);
  }catch(error){if(!(error instanceof LayoutCancelled)&&version===latestRequest)self.postMessage({type:'error',message:error.message,requestId});}
};
