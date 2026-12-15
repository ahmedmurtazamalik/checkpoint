/** Static production preview; --reference-api explicitly enables the comparison API. */
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const client=path.join(root,'dist/client');
const mime={'.html':'text/html; charset=utf-8','.txt':'text/plain; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json; charset=utf-8','.bin':'application/octet-stream','.svg':'image/svg+xml','.png':'image/png','.webp':'image/webp','.ico':'image/x-icon','.woff2':'font/woff2'};
const env={ASSETS:{async fetch(request){
  if(!['GET','HEAD'].includes(request.method))return new Response('Method not allowed',{status:405,headers:{allow:'GET, HEAD'}});
  let pathname;try{pathname=decodeURIComponent(new URL(request.url).pathname);}catch{return new Response('Bad path',{status:400});}
  const filename=path.resolve(client,`.${pathname==='/'?'/index.html':pathname}`);
  if(!filename.startsWith(client+path.sep))return new Response('Forbidden',{status:403});
  try{
    const bytes=await fs.readFile(filename);
    const cache=/^\/runtime\/[a-f0-9]{16}\//.test(pathname)?'public, max-age=31536000, immutable':'public, max-age=0, must-revalidate';
    return new Response(request.method==='HEAD'?null:bytes,{headers:{'content-type':mime[path.extname(filename)]||'application/octet-stream','content-length':String(bytes.length),'cache-control':cache,'x-content-type-options':'nosniff'}});
  }catch{return new Response('Not found',{status:404});}
}}};
const referenceApi=process.argv.includes('--reference-api');
const handle=referenceApi?(await import('../server/worker.js')).createHandler(JSON.parse(await fs.readFile(path.join(root,'server/runtime-config.json'),'utf8'))):(request=>env.ASSETS.fetch(request));
const port=Number(process.env.PORT||4173),host='127.0.0.1';
const server=http.createServer(async(incoming,outgoing)=>{
  try{
    const cancelled=new AbortController();outgoing.once('close',()=>{if(!outgoing.writableEnded)cancelled.abort();});
    const body=[];let length=0;for await(const chunk of incoming){length+=chunk.length;if(length>16384){outgoing.writeHead(413);outgoing.end('Request body too large');return;}body.push(chunk);}
    const request=new Request(`http://${host}:${port}${incoming.url}`,{method:incoming.method,headers:incoming.headers,signal:cancelled.signal,...(body.length?{body:Buffer.concat(body)}:{})});
    const response=await handle(request,env);
    outgoing.writeHead(response.status,Object.fromEntries(response.headers));
    if(response.body)for await(const chunk of response.body)outgoing.write(chunk);
    outgoing.end();
  }catch(error){console.error(error);outgoing.writeHead(500);outgoing.end('Preview server error');}
});
server.listen(port,host,()=>console.log(`Checkpoint ${referenceApi?'reference API + map':'static atlas'} preview: http://${host}:${port}`));
for(const signal of ['SIGINT','SIGTERM'])process.on(signal,()=>server.close(()=>process.exit(0)));
