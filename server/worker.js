import {createRuntime,ApiError,validateOptions} from './runtime.js';
// RUNTIME_CONFIG is injected by the deterministic production build.
let runtimePromise;
const jsonResponse=(value,status=200)=>new Response(JSON.stringify(value),{status,headers:{'content-type':'application/json; charset=utf-8','cache-control':'private, no-store','x-content-type-options':'nosniff'}});
async function readBody(request) {
  if(Number(request.headers.get('content-length')||0)>8192)throw new ApiError('Request body too large',413);
  if(!request.body)return '';
  const reader=request.body.getReader(),chunks=[];let length=0;
  while(true){const {value,done}=await reader.read();if(done)break;length+=value.byteLength;if(length>8192){await reader.cancel();throw new ApiError('Request body too large',413);}chunks.push(value);}
  const bytes=new Uint8Array(length);let offset=0;for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.byteLength;}
  return new TextDecoder().decode(bytes);
}

export function createHandler(config) {
  let pending;
  const getRuntime=env=>pending??=(createRuntime(config,path=>env.ASSETS.fetch(new Request(`https://waypoint-assets.invalid${path}`))).catch(error=>{pending=null;throw error;}));
  return async function fetch(request,env) {
    const url=new URL(request.url),path=url.pathname;
    if(!env?.ASSETS?.fetch)return jsonResponse({error:'Static asset binding unavailable'},503);
    try{
      if(path.startsWith('/api/')){
        if(path==='/api/catalog'){
          if(request.method!=='GET'&&request.method!=='HEAD')return jsonResponse({error:'Method not allowed'},405);
          return request.method==='HEAD'?new Response(null,{status:200}):jsonResponse(config.manifest);
        }
        if(path==='/api/recommendations'){
          if(request.method!=='POST')return jsonResponse({error:'Use POST for recommendations'},405);
          if(!request.headers.get('content-type')?.includes('application/json'))throw new ApiError('Expected application/json',415);
          const body=await readBody(request);
          let input;try{input=JSON.parse(body);}catch{throw new ApiError('Invalid JSON');}
          validateOptions(input,config);
          return jsonResponse(await (await getRuntime(env)).recommendations(input,{signal:request.signal}));
        }
        if(request.method!=='GET')return jsonResponse({error:'Method not allowed'},405);
        if(path==='/api/search'){
          const query=url.searchParams.get('q')||'',limit=Number(url.searchParams.get('limit')||7);
          if(query.length>160||!Number.isInteger(limit)||limit<1||limit>30)throw new ApiError('Invalid search query or limit');
          return jsonResponse((await getRuntime(env)).search(query,limit));
        }
        if(path.startsWith('/api/games/')){
          let id;try{id=decodeURIComponent(path.slice('/api/games/'.length));}catch{throw new ApiError('Invalid game ID');}
          if(id.length>128||!/^[a-zA-Z0-9_.:-]+$/.test(id))throw new ApiError('Invalid game ID');
          return jsonResponse(await (await getRuntime(env)).game(id));
        }
        return jsonResponse({error:'API route not found'},404);
      }
      if(request.method!=='GET'&&request.method!=='HEAD')return jsonResponse({error:'Method not allowed'},405);
      const response=await env.ASSETS.fetch(request);
      const headers=new Headers(response.headers);
      headers.set('x-content-type-options','nosniff');
      if(/^\/runtime\/[a-f0-9]{16}\//.test(path)&&response.ok)headers.set('cache-control','private, max-age=31536000, immutable');
      else headers.set('cache-control','private, no-cache');
      return new Response(response.body,{status:response.status,statusText:response.statusText,headers});
    }catch(error){
      if(error instanceof ApiError)return jsonResponse({error:error.message},error.status);
      console.error('Checkpoint runtime request failed',error?.message||'Unknown error');
      return jsonResponse({error:'The catalog is temporarily unavailable. Please try again.'},503);
    }
  };
}

export default {fetch(request,env,ctx){runtimePromise??=createHandler(RUNTIME_CONFIG);return runtimePromise(request,env,ctx);}};
