/** Portable preview of the exact built Worker API and ASSETS fetch contract. */
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHandler} from '../server/worker.js';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const config=JSON.parse(await fs.readFile(path.join(root,'server/runtime-config.json'),'utf8'));
const client=path.join(root,'dist/client');
const mime={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json; charset=utf-8','.bin':'application/octet-stream','.svg':'image/svg+xml','.ico':'image/x-icon','.woff2':'font/woff2'};
const env={ASSETS:{async fetch(request){
  let pathname;try{pathname=decodeURIComponent(new URL(request.url).pathname);}catch{return new Response('Bad path',{status:400});}
  const filename=path.resolve(client,`.${pathname==='/'?'/index.html':pathname}`);
  if(!filename.startsWith(client+path.sep))return new Response('Forbidden',{status:403});
  try{const bytes=await fs.readFile(filename);return new Response(request.method==='HEAD'?null:bytes,{headers:{'content-type':mime[path.extname(filename)]||'application/octet-stream'}});}catch{return new Response('Not found',{status:404});}
}}};
const handle=createHandler(config);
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
server.listen(port,host,()=>console.log(`Waypoint API + map preview: http://${host}:${port}`));
for(const signal of ['SIGINT','SIGTERM'])process.on(signal,()=>server.close(()=>process.exit(0)));
