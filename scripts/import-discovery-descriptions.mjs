/** Compile resumable authoring output into deterministic publication shards. */
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {readCatalog} from './catalog-source.mjs';
import {readDiscoveryDescriptions,validateDiscoveryDescriptionRecord,validateDiscoveryDescriptionProvenance,validateDiscoveryDescriptionSources} from './discovery-descriptions.mjs';

const root=fileURLToPath(new URL('../',import.meta.url));
const defaultOutput=path.join(root,'scripts/discovery-descriptions');
const defaultInput=path.join(root,'.cache/description-rewrite/descriptions.jsonl');

export function importDiscoveryDescriptions({games,inputs=[defaultInput],outputDirectory=defaultOutput,requireComplete=false,maxShardBytes=4*1024*1024,reportPath}={}) {
  if(!Array.isArray(games)||!games.length)throw Error('Import requires a nonempty catalog');
  if(!Number.isInteger(maxShardBytes)||maxShardBytes<1024)throw Error('Invalid publication shard size');
  const gameById=new Map(games.map(game=>[game.id,game]));
  if(gameById.size!==games.length)throw Error('Import requires unique catalog IDs');
  const selected=new Map(),pending=new Map(),revocations=new Map(),rejections=[];
  const newer=(candidate,previous)=>!previous||candidate.timestamp>previous.timestamp||(candidate.timestamp===previous.timestamp&&candidate.sequence>previous.sequence);
  let inputRecords=0,completeCandidates=0,sequence=0;
  for(const input of inputs) {
    const lines=fs.readFileSync(input,'utf8').split(/\r?\n/);
    for(let line=0;line<lines.length;line++) {
      if(!lines[line].trim())continue;
      inputRecords++;sequence++;
      const location=`${path.basename(input)}:${line+1}`;
      let record;
      try {
        record=JSON.parse(lines[line]);
        const game=gameById.get(record?.id);
        const normalized=validateDiscoveryDescriptionRecord(record,game,{location});
        if(!normalized){
          if(record.status==='needs_research') {
            // A sourced correction can revoke earlier prose; incomplete or
            // foreign records must not silently withdraw a valid summary.
            validateDiscoveryDescriptionProvenance(record,game,{location});
            validateDiscoveryDescriptionSources(record.sources,{location,required:false});
            if(record.discoveryDescription!=='')throw Error(`Discovery description ${location}: needs_research must contain no fallback prose`);
            const unresolved={record:{id:record.id,name:record.name,sourceDescriptionSha256:record.sourceDescriptionSha256,discoveryDescription:'',sources:[...new Set(record.sources)],status:record.status,authoredAt:record.authoredAt},timestamp:Date.parse(record.authoredAt),sequence};
            if(newer(unresolved,revocations.get(game.id)))revocations.set(game.id,unresolved);
            if(newer(unresolved,selected.get(game.id)))selected.delete(game.id);
            pending.set(game.id,revocations.get(game.id).record);
          }else pending.set(game.id,{id:game.id,name:game.name,status:record.status});
          continue;
        }
        completeCandidates++;
        const candidate={record:normalized,timestamp:Date.parse(normalized.authoredAt),sequence};
        if(newer(candidate,selected.get(game.id))&&newer(candidate,revocations.get(game.id)))selected.set(game.id,candidate);
      }catch(error){rejections.push({id:typeof record?.id==='string'?record.id:null,location,message:error.message});}
    }
  }
  const missingIds=games.filter(game=>!selected.has(game.id)).map(game=>game.id);
  const report={total:games.length,inputRecords,completeCandidates,selectedComplete:selected.size,missing:missingIds.length,pending:missingIds.filter(id=>pending.has(id)).length,rejectedCandidates:rejections.length,rejections,missingIds};
  if(reportPath){fs.mkdirSync(path.dirname(reportPath),{recursive:true});fs.writeFileSync(reportPath,JSON.stringify(report,null,2)+'\n');}
  if(requireComplete&&missingIds.length)throw Error(`Cannot publish incomplete descriptions: ${selected.size.toLocaleString()}/${games.length.toLocaleString()} complete; ${missingIds.length.toLocaleString()} remain (${rejections.length.toLocaleString()} rejected candidates).`);

  const target=path.resolve(outputDirectory),parent=path.dirname(target);
  fs.mkdirSync(parent,{recursive:true});
  if(fs.existsSync(target))for(const entry of fs.readdirSync(target,{withFileTypes:true})) {
    if(!entry.isFile()||!(/^(?:\d{4,}\.jsonl|coverage\.json)$/.test(entry.name)))throw Error(`Publication directory contains an unmanaged entry: ${entry.name}`);
  }
  const staging=fs.mkdtempSync(path.join(parent,`.${path.basename(target)}-import-`));
  const backup=`${staging}-previous`;
  let installed=false,movedPrevious=false;
  try {
    const records=games.map(game=>selected.get(game.id)?.record||pending.get(game.id)).filter(Boolean).sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0);
    const shards=[];let lines=[],bytes=0;
    const flush=()=>{if(!lines.length)return;const name=`${String(shards.length).padStart(4,'0')}.jsonl`,content=lines.join('');fs.writeFileSync(path.join(staging,name),content);shards.push({name,bytes,records:lines.length,sha256:crypto.createHash('sha256').update(content,'utf8').digest('hex')});lines=[];bytes=0;};
    for(const record of records) {
      const line=JSON.stringify(record)+'\n',size=Buffer.byteLength(line,'utf8');
      if(size>maxShardBytes)throw Error(`Description record exceeds shard size: ${record.id}`);
      if(bytes+size>maxShardBytes)flush();
      lines.push(line);bytes+=size;
    }
    flush();
    const checked=readDiscoveryDescriptions(games,{directory:staging,requireComplete});
    const manifest={...checked.coverage,shards,import:{inputRecords,completeCandidates,rejectedCandidates:rejections.length,selection:'Latest valid complete record by authoredAt, then input order, unless a newer valid needs_research correction withdraws it; exact current catalog ID, name and original-description fingerprint.'}};
    fs.writeFileSync(path.join(staging,'coverage.json'),JSON.stringify(manifest,null,2)+'\n');
    if(fs.existsSync(target)){fs.renameSync(target,backup);movedPrevious=true;}
    fs.renameSync(staging,target);installed=true;
    if(movedPrevious)fs.rmSync(backup,{recursive:true});
    return {coverage:checked.coverage,shards,report};
  }catch(error){
    if(movedPrevious&&!installed&&!fs.existsSync(target))fs.renameSync(backup,target);
    throw error;
  }finally{if(!installed)fs.rmSync(staging,{recursive:true,force:true});}
}

if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)) {
  const args=process.argv.slice(2),inputs=[];let outputDirectory=defaultOutput,requireComplete=false;
  for(let i=0;i<args.length;i++) {
    if(args[i]==='--input'){if(!args[i+1])throw Error('--input requires a path');inputs.push(path.resolve(args[++i]));}
    else if(args[i]==='--output'){if(!args[i+1])throw Error('--output requires a path');outputDirectory=path.resolve(args[++i]);}
    else if(args[i]==='--require-complete'||args[i]==='--require-description-coverage')requireComplete=true;
    else throw Error(`Unknown argument: ${args[i]}`);
  }
  const source=readCatalog(),games=Array.isArray(source)?source:source.games;
  const result=importDiscoveryDescriptions({games,inputs:inputs.length?inputs:[defaultInput],outputDirectory,requireComplete,reportPath:path.join(root,'.cache/description-rewrite/import-report.json')});
  console.log(JSON.stringify({coverage:result.coverage,shards:result.shards.length,rejectedCandidates:result.report.rejectedCandidates,report:'.cache/description-rewrite/import-report.json'},null,2));
}
