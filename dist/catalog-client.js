export const MAX_PENDING_REQUESTS=8;

const abortError=()=>new DOMException('Request cancelled','AbortError');
const versionError=()=>Object.assign(new Error('The atlas has been updated. Reload to explore the new catalog.'),{name:'CatalogVersionError'});

// One worker and one initialization shared by search, selection and ranking.
// Callers own cancellation; late replies cannot revive an abandoned request.
export class CatalogClient {
  constructor(manifest,{workerFactory,fetchAsset}={}) {
    this.manifest=manifest;
    this.workerFactory=workerFactory||((url,options)=>new Worker(url,options));
    this.fetchAsset=fetchAsset||((...args)=>fetch(...args));
    this.pending=new Map();this.nextId=0;this.generation=0;this.worker=null;this.ready=null;this.initializing=null;this.disposed=false;
  }
  _checkVersion(result) {
    if(result?.version!==this.manifest.version)throw versionError();
    return result;
  }
  _settle(id,error,result) {
    const entry=this.pending.get(id);if(!entry)return;
    this.pending.delete(id);entry.signal?.removeEventListener('abort',entry.abort);
    if(error)entry.reject(error);else entry.resolve(result);
  }
  _reset(error) {
    this.generation++;this.worker?.terminate();this.worker=null;this.ready=null;
    this.initializing?.reject(error);this.initializing=null;
    for(const id of this.pending.keys())this._settle(id,error);
  }
  async _start() {
    const generation=++this.generation;
    const response=await this.fetchAsset(this.manifest.runtimeConfigUrl);
    if(!response.ok)throw Error('The atlas could not connect. Please try again.');
    const config=await response.json();
    if(config?.manifest?.version!==this.manifest.version||config.manifest.count!==this.manifest.count)throw versionError();
    if(this.disposed||generation!==this.generation)throw abortError();
    const worker=this.workerFactory(new URL('./catalog-worker.js?v=4',import.meta.url),{type:'module'});
    this.worker=worker;
    worker.onmessage=({data})=>{
      if(this.worker!==worker||generation!==this.generation||!data)return;
      if(data.type==='progress'){
        const pending=this.pending.get(data.id);
        if(pending?.onProgress&&data.version===this.manifest.version)pending.onProgress(data.progress);
        return;
      }
      let error;
      if(data.type==='error'){
        const remote=data.error||{};
        error=remote.name==='AbortError'||remote.status===499?abortError():Object.assign(new Error(remote.status===404?'This game is not in the current catalog.':remote.status===400?remote.message:'The atlas could not connect. Please try again.'),{name:remote.name||'CatalogError',status:remote.status});
      }else if(data.type!=='result')return;
      if(this.initializing?.id===data.id){
        const init=this.initializing;this.initializing=null;
        try{if(error)throw error;this._checkVersion(data.result);init.resolve(worker);}catch(failure){init.reject(failure);this._reset(failure);}
        return;
      }
      if(!this.pending.has(data.id))return;
      try{if(error)throw error;this._settle(data.id,null,this._checkVersion(data.result));}catch(failure){this._settle(data.id,failure);if(failure.name==='CatalogVersionError')this._reset(failure);}
    };
    worker.onerror=event=>{event.preventDefault?.();if(this.worker===worker)this._reset(Error('The atlas could not connect. Please try again.'));};
    worker.onmessageerror=()=>{if(this.worker===worker)this._reset(Error('The atlas could not connect. Please try again.'));};
    return new Promise((resolve,reject)=>{
      const id=++this.nextId;this.initializing={id,resolve,reject};
      try{worker.postMessage({type:'init',id,config});}catch(error){this._reset(error);}
    });
  }
  _ensureReady() {
    if(!this.ready){const attempt=this._start();this.ready=attempt;attempt.catch(()=>{if(this.ready===attempt)this.ready=null;});}
    return this.ready;
  }
  _request(method,args,{signal,onProgress,cardLimit}={}) {
    if(this.disposed)return Promise.reject(Error('The catalog has been closed.'));
    if(signal?.aborted)return Promise.reject(abortError());
    if(this.pending.size>=MAX_PENDING_REQUESTS)return Promise.reject(Error('Too many catalog requests. Please try again.'));
    return new Promise((resolve,reject)=>{
      const id=++this.nextId,entry={resolve,reject,signal,onProgress,sent:false};
      entry.abort=()=>{if(entry.sent)this.worker?.postMessage({type:'cancel',id});this._settle(id,abortError());};
      this.pending.set(id,entry);signal?.addEventListener('abort',entry.abort,{once:true});
      this._ensureReady().then(worker=>{
        if(!this.pending.has(id))return;
        entry.sent=true;
        try{worker.postMessage({type:'request',id,method,args,cardLimit,progress:typeof onProgress==='function'});}catch(error){this._reset(error);}
      },error=>this._settle(id,error));
    });
  }
  game(id,options){return this._request('game',{id},options);}
  search(query,limit=7,options){return this._request('search',{query,limit},options);}
  recommendations(options,requestOptions){return this._request('recommendations',options,requestOptions);}
  dispose(){this.disposed=true;this._reset(abortError());}
}
