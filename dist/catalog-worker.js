import {createRuntime,ApiError} from './catalog-runtime.js?v=4';

const CACHE_PREFIX='waypoint-catalog-',MAX_CACHE_ENTRIES=160,MAX_REQUESTS=8;
let config,runtimePromise,assetCachePromise,active=false;
const requests=new Map(),queue=[];
const cancelled=()=>new ApiError('Request cancelled',499);
const check=signal=>{if(signal.aborted)throw cancelled();};
const send=(id,result)=>self.postMessage({type:'result',id,result});
const fail=(id,error)=>self.postMessage({type:'error',id,error:{message:error.status?error.message:'Catalog data could not load. Please try again.',status:error.status||503,name:error.status===499?'AbortError':error.status?'ApiError':'CatalogError'}});
const assetUrl=path=>{
  const url=new URL(path,self.location.href),base=new URL(`${config.base}/`,self.location.href);
  if(url.origin!==self.location.origin||!url.pathname.startsWith(base.pathname))throw Error('Invalid catalog asset URL');
  return url.href;
};
const pinned=()=>new Set([config.serverIndexUrl,...config.featureParts.map(part=>part.url)].map(assetUrl));

async function assetCache() {
  if(!assetCachePromise)assetCachePromise=(async()=>{
    if(!self.caches)return null;
    try{
      const name=CACHE_PREFIX+config.manifest.version;
      const cache=await self.caches.open(name);
      for(const old of await self.caches.keys())if(old.startsWith(CACHE_PREFIX)&&old!==name)await self.caches.delete(old);
      return cache;
    }catch{return null;}
  })();
  return assetCachePromise;
}
async function clearAssetCache() {
  try{await self.caches?.delete(CACHE_PREFIX+config.manifest.version);}catch{}
  assetCachePromise=null;
}
async function readAsset(path) {
  const url=assetUrl(path),cache=await assetCache();
  try{const cached=await cache?.match(url);if(cached?.ok)return cached;}catch{}
  let response;
  try{response=await fetch(url,{credentials:'same-origin'});}catch(cause){throw Object.assign(new Error('Catalog download interrupted',{cause}),{name:'AssetFetchError'});}
  if(!response.ok)throw Object.assign(new Error('Catalog download interrupted'),{name:'AssetFetchError'});
  if(cache)try{
    await cache.put(url,response.clone());
    const keys=await cache.keys(),keep=pinned();let count=keys.length;
    for(const key of keys){if(count<=MAX_CACHE_ENTRIES)break;if(!keep.has(key.url)){await cache.delete(key);count--;}}
  }catch{/* Storage denial or quota exhaustion must not block exploration. */}
  return response;
}
async function runtime() {
  if(!runtimePromise)runtimePromise=createRuntime(config,readAsset,{yieldControl:()=>new Promise(resolve=>setTimeout(resolve,0))});
  return runtimePromise;
}
function validateConfig(value) {
  if(!value||typeof value.manifest?.version!=='string'||!value.manifest.version||!Number.isInteger(value.manifest.count)||value.manifest.count<1||typeof value.base!=='string'||!value.schema||!Array.isArray(value.featureParts)||!value.featureParts.length||!Number.isInteger(value.featureBytes)||value.featureBytes<1)throw new ApiError('Invalid catalog configuration');
  const base=new URL(`${value.base}/`,self.location.href);
  if(base.origin!==self.location.origin||!base.pathname.startsWith('/runtime/'))throw new ApiError('Invalid catalog configuration');
}
async function pump() {
  if(active)return;active=true;
  try{
    while(queue.length){
      const task=queue.shift();if(!requests.has(task.id))continue;
      try{
        check(task.controller.signal);const engine=await runtime();check(task.controller.signal);
        let result;
        if(task.method==='game')result=await engine.game(task.args.id,{signal:task.controller.signal});
        else if(task.method==='search')result=engine.search(task.args.query,task.args.limit);
        else result=await engine.recommendations(task.args,{
          signal:task.controller.signal,cardLimit:task.cardLimit,
          onProgress:task.progress?progress=>{
            if(requests.has(task.id))self.postMessage({type:'progress',id:task.id,version:config.manifest.version,progress});
          }:undefined,
        });
        check(task.controller.signal);send(task.id,result);
      }catch(error){
        if(!error.status){runtimePromise=null;if(error.name!=='AssetFetchError')await clearAssetCache();}
        if(requests.has(task.id))fail(task.id,error);
      }finally{requests.delete(task.id);}
    }
  }finally{active=false;}
}
self.onmessage=({data})=>{
  if(!data||!Number.isSafeInteger(data.id)||data.id<1)return;
  if(data.type==='init'){
    try{if(config)throw new ApiError('Catalog already initialized');validateConfig(data.config);config=data.config;send(data.id,{version:config.manifest.version});}catch(error){fail(data.id,error);}
    return;
  }
  if(data.type==='cancel'){
    const task=requests.get(data.id);if(task){task.controller.abort();requests.delete(data.id);const index=queue.indexOf(task);if(index>=0)queue.splice(index,1);}
    return;
  }
  if(data.type!=='request')return;
  if(!config){fail(data.id,new ApiError('Catalog not initialized'));return;}
  if(!['game','search','recommendations'].includes(data.method)||!data.args||typeof data.args!=='object'||Array.isArray(data.args)){fail(data.id,new ApiError('Invalid catalog request'));return;}
  if(requests.has(data.id)||requests.size>=MAX_REQUESTS){fail(data.id,new ApiError('Too many catalog requests'));return;}
  const task={id:data.id,method:data.method,args:data.args,cardLimit:data.cardLimit,progress:data.progress===true,controller:new AbortController()};requests.set(task.id,task);queue.push(task);void pump();
};
