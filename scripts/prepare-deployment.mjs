/** Stage only static browser assets and hosting metadata for the Sites packager. */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const root=fileURLToPath(new URL('../',import.meta.url));
const required=['dist/client','dist/.openai'];
for(const relative of required)if(!fs.statSync(path.join(root,relative)).isDirectory())throw Error(`Missing production output: ${relative}`);
const hosting=JSON.parse(fs.readFileSync(path.join(root,'.openai/hosting.json'),'utf8'));
if(hosting.static?.directory!=='dist/client')throw Error('Static hosting must target dist/client');
const stage=fs.mkdtempSync(path.join(os.tmpdir(),'waypoint-deployment-'));
fs.mkdirSync(path.join(stage,'.openai'));
fs.copyFileSync(path.join(root,'.openai/hosting.json'),path.join(stage,'.openai/hosting.json'));
for(const relative of required)fs.cpSync(path.join(root,relative),path.join(stage,relative),{recursive:true,dereference:false});
let bytes=0,files=0;
function inspect(directory){for(const entry of fs.readdirSync(directory,{withFileTypes:true})){
  const file=path.join(directory,entry.name);
  if(entry.isDirectory())inspect(file);
  else if(entry.isFile()){bytes+=fs.statSync(file).size;files++;}
  else throw Error(`Unexpected non-file deployment asset: ${file}`);
}}
inspect(stage);
if(bytes>256*1024*1024)throw Error(`Deployment exceeds Sites expanded archive limit: ${bytes} bytes`);
console.log(JSON.stringify({projectRoot:stage,bytes,files}));
