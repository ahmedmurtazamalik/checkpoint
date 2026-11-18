import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {test} from 'node:test';
import {readDiscoveryDescriptions,applyDiscoveryDescriptions,sourceDescriptionSha256,descriptionWordCount} from '../scripts/discovery-descriptions.mjs';
import {importDiscoveryDescriptions} from '../scripts/import-discovery-descriptions.mjs';
import {prepareGames,getRecommendations} from '../dist/similarity.js';

const summary='A stranded courier crosses a ruined island to recover a stolen compass and find a route home. You explore abandoned settlements, follow clues left by earlier travelers, and choose how to deal with the guards occupying each port. Climbing tools open paths through the cliffs, while collected supplies let you repair equipment between expeditions. Conversations reveal why the island was sealed away, giving the journey a personal mystery alongside its practical challenge of escape.';
const catalog=()=>[
  {id:'steam-1',name:'Fixture Adventure',description:'Store notices followed by an adventure about exploration and mystery.',tags:['Action','Adventure','Exploration'],genres:['Adventure'],positive:100,negative:10,popularity:.8,year:2020},
  {id:'steam-2',name:'Fixture Adventure Two',description:'Explore a different island in this adventure game.',tags:['Adventure','Exploration'],genres:['Adventure'],positive:70,negative:8,popularity:.6,year:2021},
];
const authored=game=>({id:game.id,name:game.name,sourceDescriptionSha256:sourceDescriptionSha256(game),discoveryDescription:summary,sources:['https://example.com/official-game'],status:'complete',authoredAt:'2026-11-18T00:00:00Z',generation:{method:'fixture'}});
const brief='Fixture Resource Pack is supplementary resource content for Fixture Adventure. It requires the main game and adds resources to that existing adventure.';
const shortAuthored=game=>({...authored(game),discoveryDescription:brief,generation:{provider:'codex-agent',method:'source-grounded-editorial-correction',shortFormReview:{kind:'resource-pack',actualName:'Fixture Resource Pack',steamId:Number(game.id.slice(6)),parentSteamId:999,identitySourceUrl:'https://example.com/official-game',reason:'Verified supplementary product; no supported story or unique resource contents justify a longer account.',reviewedAt:'2026-11-18T00:00:00Z'}}});
function temporary(t,records){const directory=fs.mkdtempSync(path.join(os.tmpdir(),'waypoint-descriptions-'));t.after(()=>fs.rmSync(directory,{recursive:true,force:true}));if(records)fs.writeFileSync(path.join(directory,'000.jsonl'),records.map(record=>JSON.stringify(record)).join('\n')+'\n');return directory;}

test('authored copy preserves source descriptions, prepared features and ranking',t=>{
  const games=prepareGames(catalog()),directory=temporary(t,games.map(authored));
  const originals=games.map(game=>game.description),vectors=games.map(game=>game._vectors);
  const before=getRecommendations(games[0],games,{},10).map(result=>({id:result.game.id,score:result.score,similarity:result.similarity}));
  const collection=readDiscoveryDescriptions(games,{directory,requireComplete:true});
  applyDiscoveryDescriptions(games,collection);
  assert.equal(collection.coverage.complete,2);assert.equal(collection.coverage.allComplete,true);
  assert.equal(collection.coverage.missing,0);assert.equal(collection.coverage.wordCount.minimum,descriptionWordCount(summary));
  games.forEach((game,index)=>{assert.equal(game.description,originals[index]);assert.strictEqual(game._vectors,vectors[index]);assert.equal(game.discoveryDescription,summary);assert.deepEqual(game.discoveryDescriptionSource.sources,['https://example.com/official-game']);});
  assert.deepEqual(getRecommendations(games[0],games,{},10).map(result=>({id:result.game.id,score:result.score,similarity:result.similarity})),before);
});

test('partial and pending coverage is explicit and cannot pass the production gate',t=>{
  const games=catalog(),directory=temporary(t,[authored(games[0]),{id:games[1].id,name:games[1].name,status:'needs-evidence'}]);
  const collection=readDiscoveryDescriptions(games,{directory});
  assert.equal(collection.coverage.complete,1);assert.equal(collection.coverage.pending,1);assert.equal(collection.coverage.missing,1);assert.equal(collection.coverage.coveragePercent,50);
  assert.deepEqual(collection.uncoveredIds,['steam-2']);
  assert.throws(()=>readDiscoveryDescriptions(games,{directory,requireComplete:true}),/1\/2 complete/);
  applyDiscoveryDescriptions(games,collection);assert.equal(games[1].discoveryDescription,undefined);
});

test('changed original descriptions and mismatched identities require review',t=>{
  for(const [label,mutate,pattern] of [
    ['source',record=>record.sourceDescriptionSha256='0'.repeat(64),/source description changed/],
    ['name',record=>record.name='Different edition',/name does not match/],
    ['id',record=>record.id='steam-unknown',/unknown catalog ID/],
  ]){const games=catalog(),record=authored(games[0]);mutate(record);assert.throws(()=>readDiscoveryDescriptions(games,{directory:temporary(t,[record])}),pattern,label);}
  const original=catalog()[0],record=authored(original);original.description+=' ';assert.throws(()=>readDiscoveryDescriptions([original],{directory:temporary(t,[record])}),/source description changed/);
});

test('duplicate complete records, unsafe sources and malformed prose fail validation',t=>{
  const game=catalog()[0],record=authored(game);
  assert.throws(()=>readDiscoveryDescriptions([game],{directory:temporary(t,[record,record])}),/duplicate complete record/);
  for(const sources of [[],['javascript:alert(1)'],['https://user:password@example.com/game'],['not a URL']])assert.throws(()=>readDiscoveryDescriptions([game],{directory:temporary(t,[{...record,sources}])}),/source|URL/);
  for(const discoveryDescription of ['Too short.',`<p>${summary}</p>`])assert.throws(()=>readDiscoveryDescriptions([game],{directory:temporary(t,[{...record,discoveryDescription}])}),/words|plain text/);
  assert.throws(()=>readDiscoveryDescriptions([game],{directory:temporary(t,[{...record,discoveryDescription:summary.replace('A stranded courier','An award-winning courier')}])}),/marketing/);
  assert.throws(()=>readDiscoveryDescriptions([game],{directory:temporary(t,[{...record,authoredAt:'yesterday-ish'}])}),/authoredAt/);
});

test('reviewed resource-pack briefs preserve editorial provenance through compilation',t=>{
  const games=[catalog()[0]],record=shortAuthored(games[0]),directory=temporary(t),input=path.join(directory,'authoring.jsonl'),outputDirectory=path.join(directory,'published');
  assert.ok(descriptionWordCount(brief)>=20&&descriptionWordCount(brief)<40);
  const pending={...record,status:'needs_research',discoveryDescription:'',authoredAt:'2026-11-17T23:00:00Z'};
  fs.writeFileSync(input,[pending,record].map(JSON.stringify).join('\n')+'\n');
  const result=importDiscoveryDescriptions({games,inputs:[input],outputDirectory,requireComplete:true});
  assert.equal(result.coverage.complete,1);
  assert.equal(result.coverage.wordCount.minimum,descriptionWordCount(brief));
  const loaded=readDiscoveryDescriptions(games,{directory:outputDirectory,requireComplete:true}).records.get(record.id);
  assert.equal(loaded.discoveryDescription,brief);
  assert.deepEqual(loaded.generation,record.generation);
});

test('ordinary game prose and CLI-authored records retain the forty-word minimum',t=>{
  const game=catalog()[0],record=shortAuthored(game);
  const ordinary={...authored(game),discoveryDescription:brief};
  assert.throws(()=>readDiscoveryDescriptions([game],{directory:temporary(t,[ordinary])}),/expected 40–120 words/);
  for(const generation of [{...record.generation,provider:'codex-cli'},{...record.generation,shortFormReview:{...record.generation.shortFormReview,kind:'game'}},{...record.generation,shortFormReview:null}])assert.throws(()=>readDiscoveryDescriptions([game],{directory:temporary(t,[{...record,generation}])}),/resource-pack editorial review/);
  assert.throws(()=>readDiscoveryDescriptions([game],{directory:temporary(t,[{...record,discoveryDescription:'A resource pack.'}])}),/expected 20–120 words/);
});

test('short-form reviews require exact product identity, parent and cited public evidence',t=>{
  const game=catalog()[0],record=shortAuthored(game),review=record.generation.shortFormReview;
  for(const [changes,pattern] of [
    [{steamId:2},/exact record ID/],
    [{steamId:'1'},/exact record ID/],
    [{actualName:' '},/actual product name/],
    [{parentSteamId:1},/parent Steam ID/],
    [{parentSteamId:0},/parent Steam ID/],
    [{identitySourceUrl:'https://example.com/uncited'},/must be cited/],
    [{identitySourceUrl:'http://localhost/evidence'},/public URL/],
    [{reason:''},/review reason/],
    [{reviewedAt:'unknown'},/reviewedAt/],
  ]){const changed={...record,generation:{...record.generation,shortFormReview:{...review,...changes}}};assert.throws(()=>readDiscoveryDescriptions([game],{directory:temporary(t,[changed])}),pattern);}
  assert.throws(()=>readDiscoveryDescriptions([game],{directory:temporary(t,[{...record,sources:[]}])}),/must be cited/);
});

test('the mechanical prose auditor uses the shared short-form qualification policy',t=>{
  const game=catalog()[0],record=shortAuthored(game),ordinary={...authored(game),discoveryDescription:brief,id:'steam-2'};
  const wrongId={...record,id:'steam-3'},uncited={...record,id:'steam-4',generation:{...record.generation,shortFormReview:{...record.generation.shortFormReview,steamId:4}},sources:[]};
  const input=path.join(temporary(t),'checks.json');fs.writeFileSync(input,JSON.stringify([record,ordinary,wrongId,uncited]));
  const script="import importlib.util,json,sys; from pathlib import Path; spec=importlib.util.spec_from_file_location('prose_audit',sys.argv[1]); module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module); rows=json.loads(Path(sys.argv[2]).read_text()); print(json.dumps(module.shared_word_checks({row['id']:row for row in rows})))";
  const result=spawnSync('python3',['-c',script,'scripts/audit-description-prose.py',input],{cwd:fileURLToPath(new URL('../',import.meta.url)),encoding:'utf8',timeout:10000});
  assert.equal(result.status,0,result.stderr);
  const [accepted,normal,identity,citation]=JSON.parse(result.stdout);
  assert.equal(accepted.minimum,20);assert.equal(accepted.words,descriptionWordCount(brief));
  assert.equal(normal.minimum,40);assert.match(identity.error,/exact record ID/);assert.match(citation.error,/must be cited/);
});

test('resumable imports select the latest valid complete copy and emit deterministic bounded shards',t=>{
  const games=catalog(),directory=temporary(t),input=path.join(directory,'authoring.jsonl'),outputDirectory=path.join(directory,'published');
  const old=authored(games[0]),updated={...old,authoredAt:'2026-11-18T01:00:00Z',discoveryDescription:summary.replace('courier','navigator')};
  const stale={...updated,authoredAt:'2026-11-18T02:00:00Z',sourceDescriptionSha256:'0'.repeat(64)};
  const earlierResearch={...old,status:'needs_research',discoveryDescription:'',authoredAt:'2026-11-18T00:30:00Z'};
  fs.writeFileSync(input,[old,updated,stale,earlierResearch,authored(games[1])].map(record=>JSON.stringify(record)).join('\n')+'\n');
  const first=importDiscoveryDescriptions({games,inputs:[input],outputDirectory,requireComplete:true,maxShardBytes:1500});
  assert.equal(first.coverage.complete,2);assert.equal(first.report.rejectedCandidates,1);assert.equal(first.report.completeCandidates,3);
  assert.ok(first.shards.length>1);assert.ok(first.shards.every(shard=>shard.bytes<=1500));
  const loaded=readDiscoveryDescriptions(games,{directory:outputDirectory,requireComplete:true});
  assert.equal(loaded.records.get(games[0].id).discoveryDescription,updated.discoveryDescription);
  const before=fs.readdirSync(outputDirectory).map(name=>[name,fs.readFileSync(path.join(outputDirectory,name),'utf8')]);
  importDiscoveryDescriptions({games,inputs:[input],outputDirectory,requireComplete:true,maxShardBytes:1500});
  assert.deepEqual(fs.readdirSync(outputDirectory).map(name=>[name,fs.readFileSync(path.join(outputDirectory,name),'utf8')]),before);
});

test('an incomplete import cannot replace publication data and records pending work honestly',t=>{
  const games=catalog(),directory=temporary(t),input=path.join(directory,'authoring.jsonl'),outputDirectory=path.join(directory,'published');
  fs.writeFileSync(input,[authored(games[0]),{id:games[1].id,name:games[1].name,status:'needs-evidence'}].map(record=>JSON.stringify(record)).join('\n')+'\n');
  const partial=importDiscoveryDescriptions({games,inputs:[input],outputDirectory});
  assert.equal(partial.coverage.complete,1);assert.equal(partial.coverage.pending,1);
  const before=fs.readFileSync(path.join(outputDirectory,'0000.jsonl'),'utf8');
  assert.throws(()=>importDiscoveryDescriptions({games,inputs:[input],outputDirectory,requireComplete:true}),/Cannot publish incomplete/);
  assert.equal(fs.readFileSync(path.join(outputDirectory,'0000.jsonl'),'utf8'),before);
  fs.writeFileSync(path.join(outputDirectory,'hand-written-note.md'),'Preserve this file');
  assert.throws(()=>importDiscoveryDescriptions({games,inputs:[input],outputDirectory}),/unmanaged entry/);
  assert.equal(fs.readFileSync(path.join(outputDirectory,'hand-written-note.md'),'utf8'),'Preserve this file');
});

test('a newer research correction withdraws earlier prose until a newer valid rewrite arrives',t=>{
  const games=[catalog()[0]],directory=temporary(t),input=path.join(directory,'authoring.jsonl'),outputDirectory=path.join(directory,'published');
  const original=authored(games[0]),correction={...original,status:'needs_research',discoveryDescription:'',authoredAt:'2026-11-18T01:00:00Z'};
  fs.writeFileSync(input,[original,correction].map(record=>JSON.stringify(record)).join('\n')+'\n');
  assert.throws(()=>importDiscoveryDescriptions({games,inputs:[input],outputDirectory,requireComplete:true}),/0\/1 complete/);
  assert.equal(fs.existsSync(outputDirectory),false);
  const pending=importDiscoveryDescriptions({games,inputs:[input],outputDirectory});
  assert.equal(pending.coverage.complete,0);assert.equal(pending.coverage.pending,1);
  const repaired={...original,discoveryDescription:summary.replace('courier','navigator'),authoredAt:'2026-11-18T02:00:00Z'};
  fs.appendFileSync(input,JSON.stringify(repaired)+'\n');
  const restored=importDiscoveryDescriptions({games,inputs:[input],outputDirectory,requireComplete:true});
  assert.equal(restored.coverage.complete,1);
  assert.equal(readDiscoveryDescriptions(games,{directory:outputDirectory}).records.get(games[0].id).discoveryDescription,repaired.discoveryDescription);
});

test('malformed or foreign research records cannot revoke a valid current summary',t=>{
  const games=[catalog()[0]],directory=temporary(t),input=path.join(directory,'authoring.jsonl'),outputDirectory=path.join(directory,'published');
  const original=authored(games[0]),correction={...original,status:'needs_research',discoveryDescription:'',authoredAt:'2026-11-18T01:00:00Z'};
  const invalid=[{...correction,sourceDescriptionSha256:'0'.repeat(64)},{...correction,name:'Different edition'},{...correction,authoredAt:'unknown'},{...correction,sources:['javascript:alert(1)']},{...correction,discoveryDescription:'Unverified fallback'},{...correction,id:'foreign-id'}];
  fs.writeFileSync(input,[original,...invalid].map(record=>JSON.stringify(record)).join('\n')+'\n');
  const imported=importDiscoveryDescriptions({games,inputs:[input],outputDirectory,requireComplete:true});
  assert.equal(imported.coverage.complete,1);assert.equal(imported.report.rejectedCandidates,invalid.length);
});

test('source fingerprints and corpus versions are deterministic and exact',t=>{
  const games=catalog(),directory=temporary(t,[authored(games[0])]);
  assert.equal(sourceDescriptionSha256({...games[0],description:null}),sourceDescriptionSha256({...games[0],description:''}));
  const first=readDiscoveryDescriptions(games,{directory}),second=readDiscoveryDescriptions(games,{directory});
  assert.equal(first.coverage.corpusSha256,second.coverage.corpusSha256);
  fs.writeFileSync(path.join(directory,'000.jsonl'),JSON.stringify({...authored(games[0]),discoveryDescription:summary.replace('courier','sailor')})+'\n');
  assert.notEqual(readDiscoveryDescriptions(games,{directory}).coverage.corpusSha256,first.coverage.corpusSha256);
});

test('an absent corpus reports no completion, and malformed JSON is an error',t=>{
  const games=catalog(),directory=temporary(t);
  const empty=readDiscoveryDescriptions(games,{directory:path.join(directory,'not-created')});
  assert.equal(empty.coverage.complete,0);assert.equal(empty.coverage.missing,games.length);assert.equal(empty.coverage.wordCount.minimum,null);
  fs.writeFileSync(path.join(directory,'broken.jsonl'),'{');
  assert.throws(()=>readDiscoveryDescriptions(games,{directory}),/broken\.jsonl:1: invalid JSON/);
});
