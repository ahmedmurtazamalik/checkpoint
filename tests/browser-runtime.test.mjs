import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import vm from 'node:vm';
import {gzipSync,gunzipSync} from 'node:zlib';
import {test} from 'node:test';
import {fileURLToPath, pathToFileURL} from 'node:url';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const assets=path.join(root,'dist/client');
const origin='https://atlas.test';
const manifest=JSON.parse(await fs.readFile(path.join(assets,'runtime-manifest.json'),'utf8'));
assert.equal(typeof manifest.runtimeConfigUrl,'string','Build the browser runtime before running this integration suite');
const config=JSON.parse(await fs.readFile(assetPath(manifest.runtimeConfigUrl),'utf8'));
const {CatalogClient,MAX_PENDING_REQUESTS}=await import(pathToFileURL(path.join(assets,'catalog-client.js')).href);
const {createRuntime,ApiError}=await import(pathToFileURL(path.join(assets,'catalog-runtime.js')).href);
const {shardFor}=await import(pathToFileURL(path.join(assets,'packed-format.js')).href);
const workerSource=await fs.readFile(path.join(assets,'catalog-worker.js'),'utf8');
const importStatement=/^import\s+\{createRuntime,\s*ApiError\}\s+from\s+['"]\.\/catalog-runtime\.js\?v=\d+['"];?\s*/m;
assert.match(workerSource,importStatement,'The real worker must load the shared browser runtime');
const workerProgram=workerSource.replace(importStatement,'');

function assetPath(value){
  const pathname=new URL(typeof value==='string'?value:value.url,origin).pathname;
  const filename=path.resolve(assets,'.'+pathname);
  assert.ok(filename.startsWith(assets+path.sep),'Static asset paths must stay in the generated tree');
  return filename;
}
const deferred=()=>{let resolve,reject;const promise=new Promise((yes,no)=>{resolve=yes;reject=no;});return {promise,resolve,reject};};
const turn=()=>new Promise(resolve=>setImmediate(resolve));
async function until(predicate,label){
  const deadline=Date.now()+5000;
  while(!predicate()){if(Date.now()>deadline)assert.fail(`Timed out: ${label}`);await turn();}
}
function deadline(promise,label){
  let timer;
  return Promise.race([promise,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error(`Timed out: ${label}`)),15000);})]).finally(()=>clearTimeout(timer));
}
function clonedResponse(response){
  const clone=response.clone();
  if(response.url)Object.defineProperty(clone,'url',{value:response.url});
  return clone;
}
class MemoryCache {
  entries=new Map();
  key(request){return new URL(typeof request==='string'?request:request.url,origin).href;}
  async match(request){const value=this.entries.get(this.key(request));return value?clonedResponse(value):undefined;}
  async put(request,response){this.entries.set(this.key(request),clonedResponse(response));}
  async keys(){return [...this.entries.keys()].map(url=>new Request(url));}
  async delete(request){return this.entries.delete(this.key(request));}
}
class MemoryCaches {
  stores=new Map();
  async open(name){if(!this.stores.has(name))this.stores.set(name,new MemoryCache());return this.stores.get(name);}
  async keys(){return [...this.stores.keys()];}
  async delete(name){return this.stores.delete(name);}
}
async function staticResponse(url){
  try{
    const bytes=await fs.readFile(assetPath(url));
    const response=new Response(bytes,{headers:{'content-type':new URL(url,origin).pathname.endsWith('.json')?'application/json':'application/octet-stream','content-length':String(bytes.length)}});
    Object.defineProperty(response,'url',{value:new URL(url,origin).href});
    return response;
  }catch(error){if(error.code==='ENOENT')return new Response('Missing',{status:404});throw error;}
}
function realWorker({caches=new MemoryCaches(),fetchHook}={}){
  const messages=[],reads=[],downloads=[],waiting=new Map(),failures=[];
  const self={location:new URL('/catalog-worker.js',origin),caches,onmessage:null,postMessage(message){
    const value=structuredClone(message);messages.push(value);
    if(value.type==='progress')return;
    const slot=waiting.get(value.id);if(slot){waiting.delete(value.id);slot.resolve(value);}
  }};
  const fetchAsset=async(value,options)=>{
    const url=new URL(typeof value==='string'?value:value.url,origin);
    assert.equal(url.origin,origin,'Worker must fetch static assets from the same origin');
    assert.ok(!url.pathname.startsWith('/api/'),'Browser exploration must not call an API');
    reads.push(url.pathname);
    const override=await fetchHook?.(url,options);
    const response=override??await staticResponse(url.href);
    const bytes=Number(response.headers.get('content-length'))||(override?(await response.clone().arrayBuffer()).byteLength:0);
    downloads.push({url:url.pathname,bytes,status:response.status});
    return response;
  };
  vm.runInNewContext(workerProgram,{self,fetch:fetchAsset,createRuntime,ApiError,URL,Request,Response,
    AbortController,DOMException,performance,setTimeout,clearTimeout,console},{filename:'catalog-worker.js'});
  const post=message=>{
    try{Promise.resolve(self.onmessage({data:structuredClone(message)})).catch(error=>failures.push(error));}
    catch(error){failures.push(error);}
  };
  const request=message=>{
    assert.ok(!waiting.has(message.id),'Test requests must have unique IDs');
    const slot=deferred();waiting.set(message.id,slot);post(message);
    return deadline(slot.promise,`worker ${message.type} ${message.id}`);
  };
  return {messages,reads,downloads,failures,caches,post,request,
    init:(id=1,value=config)=>request({type:'init',id,config:structuredClone(value)}),
    call:(id,method,args,options={})=>request({type:'request',id,method,args,...options})};
}
function result(message){assert.equal(message.type,'result',JSON.stringify(message));assert.equal(message.result.version,manifest.version);return message.result;}
function remoteError(message,status){assert.equal(message.type,'error');assert.equal(message.error.status,status);return message.error;}

class MockWorker {
  messages=[];terminated=false;onmessage=null;onerror=null;onmessageerror=null;
  constructor(handler){this.handler=handler;}
  postMessage(message){this.messages.push(structuredClone(message));this.handler?.(message,this);}
  emit(message){this.onmessage?.({data:structuredClone(message)});}
  crash(){this.onerror?.({message:'Worker crashed',preventDefault(){}});}
  terminate(){this.terminated=true;}
}
function mockClient({fetchAsset,handler}={}){
  const workers=[],fetches=[];
  const client=new CatalogClient(manifest,{
    fetchAsset:async value=>{fetches.push(value);return fetchAsset?fetchAsset(value):Response.json(config);},
    workerFactory:()=>{const worker=new MockWorker((message,self)=>{
      if(handler)return handler(message,self,workers);
      queueMicrotask(()=>self.emit({type:'result',id:message.id,result:{version:manifest.version,method:message.method,args:message.args}}));
    });workers.push(worker);return worker;},
  });
  return {client,workers,fetches};
}
const initReply=(message,worker)=>worker.emit({type:'result',id:message.id,result:{version:manifest.version}});
const sampleIndex=JSON.parse(await fs.readFile(assetPath(config.serverIndexUrl),'utf8'));
const sample=sampleIndex.rows.find(row=>row[1]==='Hollow Knight')||sampleIndex.rows[0];
const selectedId=sample[0],selectedName=sample[1];

test('the static homepage includes a share card with a packaged preview image',async()=>{
  const html=await fs.readFile(assetPath('/index.html'),'utf8');
  const head=html.split('</head>')[0];
  const tags=Object.fromEntries([...head.matchAll(/<meta (?:property|name)="([^"]+)" content="([^"]+)"/g)]
    .map(([,key,value])=>[key,value]));
  assert.equal(tags['og:url'],'https://findmynextgame.app/');
  assert.equal(tags['og:type'],'website');
  assert.equal(tags['twitter:card'],'summary_large_image');
  for(const field of ['title','description','image','image:alt']){
    assert.ok(tags['og:'+field],field);
    assert.equal(tags['twitter:'+field],tags['og:'+field]);
  }
  const image=new URL(tags['og:image']);
  assert.equal(image.origin,new URL(tags['og:url']).origin);
  const png=await fs.readFile(assetPath(image.href));
  assert.equal(tags['og:image:type'],'image/png');
  assert.equal(png.toString('hex',0,8),'89504e470d0a1a0a');
  assert.equal(png.readUInt32BE(16),Number(tags['og:image:width']));
  assert.equal(png.readUInt32BE(20),Number(tags['og:image:height']));
});

test('real worker cold reads, exact ranking, persistent warm cache and bounded version cleanup',async()=>{
  const rankingLimit=24;
  const caches=new MemoryCaches();await caches.open('waypoint-catalog-obsolete');await caches.open('another-application');
  const cache=await caches.open(`waypoint-catalog-${manifest.version}`);
  for(let i=0;i<165;i++)await cache.put(`${origin}${config.base}/unused-${i}.json`,Response.json({i}));
  const coldStarted=performance.now();
  const worker=realWorker({caches});result(await worker.init());assert.equal(worker.reads.length,0,'Initialization must remain lazy');
  assert.equal(result(await worker.call(2,'game',{id:selectedId})).game.id,selectedId);
  assert.equal(result(await worker.call(3,'search',{query:selectedName,limit:7})).games[0].id,selectedId);
  const scoringPaths=config.featureParts.filter(part=>part.scoring).map(part=>part.url);
  assert.ok(scoringPaths.length);
  assert.ok(scoringPaths.every(url=>!worker.reads.includes(url)),'Search and details must load without the recommendation index');
  const ranked=result(await worker.call(4,'recommendations',{id:selectedId,limit:rankingLimit}));
  assert.ok(scoringPaths.every(url=>worker.reads.includes(url)),'The first recommendation must load the scoring index');
  const coldElapsed=performance.now()-coldStarted;
  const reference=await createRuntime(config,url=>staticResponse(new URL(url,origin).href));
  const expected=await reference.recommendations({id:selectedId,limit:rankingLimit});
  assert.deepEqual(ranked.results.map(value=>[value.game.id,value.score,value.similarity,value.reasons]),
    expected.results.map(value=>[value.game.id,value.score,value.similarity,value.reasons]));
  assert.ok(worker.reads.some(url=>url.endsWith('.bin')));
  assert.ok(worker.reads.some(url=>url.includes('/records/')||url.includes('/details/')));
  assert.ok((await cache.keys()).length<=160,'Persistent cache must have bounded entry count');
  for(const url of [config.serverIndexUrl,...config.featureParts.map(part=>part.url)])assert.ok(await cache.match(new URL(url,origin).href),'Startup assets must survive eviction');
  assert.deepEqual((await caches.keys()).sort(),['another-application',`waypoint-catalog-${manifest.version}`].sort());
  const warmStarted=performance.now();
  const warm=realWorker({caches});result(await warm.init());
  assert.equal(result(await warm.call(2,'game',{id:selectedId})).game.id,selectedId);
  const again=result(await warm.call(3,'recommendations',{id:selectedId,limit:rankingLimit}));
  assert.deepEqual(again.results.map(value=>[value.game.id,value.score]),ranked.results.map(value=>[value.game.id,value.score]));
  assert.equal(warm.reads.length,0,'A new worker must reuse complete persistent static assets without network access');
  assert.deepEqual(worker.failures,[]);assert.deepEqual(warm.failures,[]);
  const metrics={measuredAt:new Date().toISOString(),environment:'Node VM worker / real generated static assets / filesystem-backed fetch; uncompressed byte counts; page bootstrap index/map/config excluded',
    version:manifest.version,count:manifest.count,featureBytes:config.featureBytes,queryId:selectedId,
    rankingLimit,
    cold:{operations:['game','search',`recommendations(limit=${rankingLimit})`],requests:worker.reads.length,bytes:worker.downloads.reduce((sum,entry)=>sum+entry.bytes,0),elapsedMs:Math.round(coldElapsed),downloads:worker.downloads},
    warm:{operations:['game',`recommendations(limit=${rankingLimit})`],requests:warm.reads.length,bytes:0,elapsedMs:Math.round(performance.now()-warmStarted)}};
  const directory=path.join(root,'.cache/browser-runtime-migration');await fs.mkdir(directory,{recursive:true});
  await fs.writeFile(path.join(directory,'runtime-test-metrics.json'),JSON.stringify(metrics,null,2)+'\n');
  console.log('BROWSER_RUNTIME_METRICS '+JSON.stringify({version:metrics.version,cold:metrics.cold.requests,coldBytes:metrics.cold.bytes,coldMs:metrics.cold.elapsedMs,warm:metrics.warm.requests,warmMs:metrics.warm.elapsedMs}));
});

test('real worker rejects invalid protocol without asset reads and keeps requests usable',async()=>{
  const worker=realWorker();remoteError(await worker.call(1,'search',{query:'x'}),400);
  result(await worker.init(2));remoteError(await worker.init(3),400);
  remoteError(await worker.call(4,'constructor',{}),400);
  remoteError(await worker.call(5,'game',[]),400);
  const before=worker.messages.length;
  for(const message of [{type:'request',id:'6',method:'game',args:{}},{type:'request',id:0,method:'game',args:{}},{type:'unknown',id:7}])worker.post(message);
  await turn();assert.equal(worker.messages.length,before);assert.equal(worker.reads.length,0);
  const error=remoteError(await worker.call(8,'game',{id:'no-such-catalog-game'}),404);assert.equal(error.name,'ApiError');
  remoteError(await worker.call(9,'search',{query:'x',limit:100}),400);
  assert.equal(result(await worker.call(10,'search',{query:selectedName,limit:1})).games[0].id,selectedId);
});

test('real worker recovers from interrupted download and malformed feature bytes',async()=>{
  for(const mode of ['http','network','malformed']){
    let failOnce=true;
    const caches=new MemoryCaches(),name=`waypoint-catalog-${manifest.version}`,cache=await caches.open(name);
    await cache.put(new URL(config.serverIndexUrl,origin).href,await staticResponse(config.serverIndexUrl));
    const worker=realWorker({caches,fetchHook:url=>{
      if(url.pathname===config.featureParts[0].url&&failOnce){failOnce=false;if(mode==='network')throw new TypeError('Network disconnected');return mode==='malformed'?new Response(new Uint8Array(3)):new Response('Offline',{status:503});}
    }});
    result(await worker.init());
    const error=remoteError(await worker.call(2,'search',{query:selectedName,limit:1}),503);assert.equal(error.name,'CatalogError');
    assert.equal((await caches.keys()).includes(name),mode!=='malformed','Network failure preserves known-good assets; malformed data invalidates its version cache');
    assert.equal(result(await worker.call(3,'search',{query:selectedName,limit:1})).games[0].id,selectedId,'The failed startup promise or malformed cached bytes must not poison retry');
    assert.deepEqual(worker.failures,[]);
  }
});

test('deferred scoring failures leave details and search usable and can be retried',async()=>{
  const scoringPart=config.featureParts.find(part=>part.scoring);
  assert.ok(scoringPart,'the generated configuration must split scoring data from metadata');
  for(const mode of ['offline','malformed']){
    let attempts=0;
    const worker=realWorker({fetchHook:url=>{
      if(url.pathname!==scoringPart.url||++attempts!==1)return;
      return mode==='offline'?new Response('Offline',{status:503}):new Response(new Uint8Array(3));
    }});
    result(await worker.init());
    assert.equal(result(await worker.call(2,'game',{id:selectedId})).game.id,selectedId);
    assert.equal(attempts,0);
    remoteError(await worker.call(3,'recommendations',{id:selectedId,limit:3}),503);
    assert.equal(result(await worker.call(4,'search',{query:selectedName,limit:1})).games[0].id,selectedId);
    assert.equal(attempts,1,'search must not retry the deferred scoring read');
    const recovered=result(await worker.call(5,'recommendations',{id:selectedId,limit:3}));
    assert.equal(recovered.results.length,3);
    assert.equal(attempts,2);
    assert.deepEqual(result(await worker.call(6,'recommendations',{id:selectedId,limit:3})).results,recovered.results);
    assert.equal(attempts,2,'subsequent recommendations reuse the loaded scoring index');
  }
});

test('recommendations report real stages and load only the cards requested',async()=>{
  const worker=realWorker();result(await worker.init());
  const input={id:selectedId,limit:24};
  const first=result(await worker.call(2,'recommendations',input,{cardLimit:6,progress:true}));
  assert.equal(first.results.length,6);
  assert.equal(first.matchIds.length,24);
  assert.deepEqual(first.results.map(value=>value.game.id),first.matchIds.slice(0,6));
  const stages=worker.messages.filter(message=>message.id===2&&message.type==='progress');
  assert.deepEqual(stages.map(message=>message.progress.phase),['comparing','matched','cards','cards']);
  assert.deepEqual(stages[1].progress.matchIds,first.matchIds);
  assert.equal(stages.at(-1).progress.loaded,6);
  assert.ok(worker.reads.filter(url=>url.includes('/records/')).length<=7,'Only the source game and six cards should need records');
  const reads=worker.reads.length;
  const repeated=result(await worker.call(3,'recommendations',input,{cardLimit:6,progress:true}));
  assert.deepEqual(repeated.results,first.results);
  assert.equal(worker.reads.length,reads,'A repeated query reuses its ranking and decoded cards');
  assert.ok(!worker.messages.some(message=>message.id===3&&message.progress?.phase==='comparing'));
  const expanded=result(await worker.call(4,'recommendations',input,{cardLimit:20}));
  assert.deepEqual(expanded.matchIds,first.matchIds);
  assert.deepEqual(expanded.results.slice(0,6),first.results);
  assert.equal(expanded.results.length,20);
  assert.ok(worker.reads.length<=reads+14,'Expanding only reads the remaining cards');
});

test('real worker rejects a detail record for another game and can retry the corrected asset',async()=>{
  assert.equal(config.detailShardEncoding,'gzip');
  const detailUrl=`${config.base}/details/${shardFor(selectedId,config.detailShardCount??256)}.bin`;
  let corrupt=true;
  const worker=realWorker({fetchHook:async url=>{
    if(corrupt&&url.pathname===detailUrl){
      corrupt=false;
      const response=await staticResponse(detailUrl);
      const shard=JSON.parse(gunzipSync(new Uint8Array(await response.arrayBuffer())));
      shard[selectedId].game.id='wrong-record-id';
      return new Response(gzipSync(JSON.stringify(shard)));
    }
  }});
  result(await worker.init());remoteError(await worker.call(2,'game',{id:selectedId}),503);
  assert.equal(result(await worker.call(3,'game',{id:selectedId})).game.id,selectedId);
});

test('real worker works when storage is denied and refuses cross-origin catalog assets',async()=>{
  const denied={async open(){throw new DOMException('Storage denied','SecurityError');},async delete(){throw Error('Denied');}};
  const worker=realWorker({caches:denied});result(await worker.init());
  assert.equal(result(await worker.call(2,'search',{query:selectedName,limit:1})).games[0].id,selectedId);
  assert.ok(worker.reads.length>0);
  const bad=structuredClone(config);bad.featureParts[0].url='https://outside.invalid/features.bin';
  const unsafe=realWorker();result(await unsafe.init(1,bad));
  remoteError(await unsafe.call(2,'search',{query:selectedName,limit:1}),503);
  assert.ok(unsafe.reads.every(url=>url.startsWith(config.base+'/')));
});

test('real worker cancellation suppresses active and queued replies; queue stays bounded',async()=>{
  const gate=deferred(),started=deferred();let held=false;
  const worker=realWorker({fetchHook:async url=>{if(url.pathname===config.featureParts[0].url&&!held){held=true;started.resolve();await gate.promise;}}});
  result(await worker.init());worker.post({type:'request',id:2,method:'search',args:{query:selectedName,limit:1}});
  await deadline(started.promise,'blocked initial feature read');
  worker.post({type:'request',id:3,method:'game',args:{id:selectedId}});
  worker.post({type:'cancel',id:2});worker.post({type:'cancel',id:3});
  const queued=[];
  for(let id=10;id<20;id++)queued.push(worker.call(id,'search',{query:selectedName,limit:1}));
  assert.ok(worker.messages.some(message=>message.id>=10&&message.type==='error'),'Over-capacity requests must fail promptly');
  gate.resolve();const replies=await Promise.all(queued);
  assert.ok(replies.some(message=>message.type==='result'));
  assert.ok(replies.some(message=>message.type==='error'));
  assert.equal(worker.messages.some(message=>[2,3].includes(message.id)),false,'Cancelled active and queued work must never post stale results');
  assert.equal(result(await worker.call(30,'game',{id:selectedId})).game.id,selectedId,'Cancellation must leave the warmed runtime usable');
});

test('client shares lazy startup and dispatches the exact method arguments without API calls',async()=>{
  const fixture=mockClient();const {client}=fixture;
  try{
    const [game,search,ranked]=await Promise.all([client.game(selectedId),client.search('Hollow',3),client.recommendations({id:selectedId,limit:4})]);
    assert.equal(fixture.workers.length,1);assert.deepEqual(fixture.fetches,[manifest.runtimeConfigUrl]);
    assert.equal(fixture.workers[0].messages.filter(message=>message.type==='init').length,1);
    assert.deepEqual([game.args,search.args,ranked.args],[{id:selectedId},{query:'Hollow',limit:3},{id:selectedId,limit:4}]);
    assert.deepEqual([game.method,search.method,ranked.method],['game','search','recommendations']);
    assert.ok(fixture.fetches.every(url=>!new URL(url,origin).pathname.startsWith('/api/')));
  }finally{client.dispose();}
});

test('client retries failed config load and failed worker initialization',async()=>{
  let attempts=0;
  const network=mockClient({fetchAsset:()=>++attempts===1?new Response('Offline',{status:503}):Response.json(config)});
  await assert.rejects(network.client.game(selectedId));
  assert.equal((await network.client.game(selectedId)).version,manifest.version);assert.equal(attempts,2);network.client.dispose();
  const initialization=mockClient({handler:(message,worker,workers)=>{
    if(message.type==='init'&&workers.length===1)worker.emit({type:'error',id:message.id,error:{name:'CatalogError',status:503,message:'Startup failed'}});
    else worker.emit({type:'result',id:message.id,result:{version:manifest.version}});
  }});
  await assert.rejects(initialization.client.game(selectedId));
  assert.equal((await initialization.client.game(selectedId)).version,manifest.version);
  assert.equal(initialization.workers.length,2);assert.equal(initialization.workers[0].terminated,true);initialization.client.dispose();
});

test('client rejects mismatched config, init and result versions and recovers safely',async()=>{
  const badConfig=structuredClone(config);badConfig.manifest.version='stale-version';
  const configuration=mockClient({fetchAsset:()=>Response.json(badConfig)});
  await assert.rejects(configuration.client.game(selectedId),{name:'CatalogVersionError'});assert.equal(configuration.workers.length,0);configuration.client.dispose();
  for(const phase of ['init','request']){
    let mismatch=true;
    const fixture=mockClient({handler:(message,worker)=>{
      const wrong=mismatch&&message.type===phase;if(wrong)mismatch=false;
      worker.emit({type:'result',id:message.id,result:{version:wrong?'stale-version':manifest.version}});
    }});
    await assert.rejects(fixture.client.game(selectedId),{name:'CatalogVersionError'});
    assert.equal(fixture.workers[0].terminated,true);
    assert.equal((await fixture.client.game(selectedId)).version,manifest.version);fixture.client.dispose();
  }
});

test('client aborts promptly, sends cancel and ignores late replies',async()=>{
  const fixture=mockClient({handler:(message,worker)=>{if(message.type==='init')initReply(message,worker);}});
  const preaborted=new AbortController();preaborted.abort();
  await assert.rejects(fixture.client.game(selectedId,{signal:preaborted.signal}),{name:'AbortError'});
  assert.equal(fixture.fetches.length,0);
  const controller=new AbortController();const pending=fixture.client.search('Hollow',7,{signal:controller.signal});
  const rejected=assert.rejects(pending,{name:'AbortError'});
  await until(()=>fixture.workers[0]?.messages.some(message=>message.type==='request'),'first request dispatch');
  const worker=fixture.workers[0],request=worker.messages.find(message=>message.type==='request');controller.abort();await rejected;
  assert.ok(worker.messages.some(message=>message.type==='cancel'&&message.id===request.id));
  worker.emit({type:'result',id:request.id,result:{version:'stale-version'}});
  const next=fixture.client.game(selectedId);await until(()=>worker.messages.filter(message=>message.type==='request').length===2,'second request dispatch');
  const latest=worker.messages.filter(message=>message.type==='request').at(-1);
  worker.emit({type:'result',id:latest.id,result:{version:manifest.version,game:{id:selectedId}}});
  assert.equal((await next).game.id,selectedId);assert.equal(worker.terminated,false,'A stale cancelled reply cannot reset current work');fixture.client.dispose();
});

test('client bounds startup queue and frees capacity on abort',async()=>{
  const gate=deferred(),controllers=Array.from({length:MAX_PENDING_REQUESTS},()=>new AbortController());
  const fixture=mockClient({fetchAsset:async()=>{await gate.promise;return Response.json(config);}});
  const pending=controllers.map((controller,index)=>fixture.client.search(`query-${index}`,1,{signal:controller.signal}));
  const completed=Promise.allSettled(pending);
  await assert.rejects(fixture.client.game(selectedId),/Too many catalog requests/);
  controllers[0].abort();const replacement=fixture.client.game(selectedId);
  gate.resolve();const settled=await completed;assert.equal(settled.filter(value=>value.status==='rejected').length,1);
  assert.equal((await replacement).version,manifest.version);assert.equal(fixture.workers.length,1);fixture.client.dispose();
});

test('client preserves remote validation status and maps missing games without accepting results',async()=>{
  for(const status of [400,404,499]){
    const fixture=mockClient({handler:(message,worker)=>{
      if(message.type==='init')initReply(message,worker);
      else worker.emit({type:'error',id:message.id,error:{name:status===499?'AbortError':'ApiError',status,message:'Exact validation failure'}});
    }});
    await assert.rejects(fixture.client.game(selectedId),error=>status===499?error.name==='AbortError':
      error.name==='ApiError'&&error.status===status&&(status!==400||error.message==='Exact validation failure'));
    fixture.client.dispose();
  }
});

test('client recovers from worker failure, ignores old-generation messages and disposes pending work',async()=>{
  const fixture=mockClient({handler:(message,worker)=>{if(message.type==='init')initReply(message,worker);}});
  const first=fixture.client.game(selectedId);const rejected=assert.rejects(first);
  await until(()=>fixture.workers[0]?.messages.some(message=>message.type==='request'),'request before crash');
  const old=fixture.workers[0],oldRequest=old.messages.find(message=>message.type==='request');old.crash();await rejected;
  assert.equal(old.terminated,true);
  const recovered=fixture.client.search('Hollow',1);
  await until(()=>fixture.workers[1]?.messages.some(message=>message.type==='request'),'replacement worker request');
  const current=fixture.workers[1],request=current.messages.find(message=>message.type==='request');
  old.emit({type:'result',id:request.id,result:{version:'stale-version'}});
  old.emit({type:'result',id:oldRequest.id,result:{version:manifest.version}});
  current.emit({type:'result',id:request.id,result:{version:manifest.version,games:[]}});assert.deepEqual((await recovered).games,[]);
  const abandoned=fixture.client.game(selectedId);const disposed=assert.rejects(abandoned,{name:'AbortError'});
  fixture.client.dispose();await disposed;assert.equal(current.terminated,true);
  await assert.rejects(fixture.client.search('Hollow'),/closed/);
});
