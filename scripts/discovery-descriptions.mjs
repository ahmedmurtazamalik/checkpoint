/** Authored discovery copy is separate from the immutable similarity inputs. */
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {readCatalog} from './catalog-source.mjs';

const defaultDirectory=fileURLToPath(new URL('./discovery-descriptions/',import.meta.url));
const fail=(location,message)=>{throw Error(`Discovery description ${location}: ${message}`);};
export const sourceDescriptionSha256=game=>crypto.createHash('sha256').update(String(game.description||''),'utf8').digest('hex');
export const descriptionWordCount=text=>String(text||'').trim().split(/\s+/u).filter(Boolean).length;

export const BANNED_DESCRIPTION_PATTERNS=[
  /\b(?:as an ai|language model|game of the year|award[ -]winning|wishlist|buy now|coming soon)\b/iu,
  /\b(?:description unavailable|no description available|insufficient (?:source|information|evidence)|not enough (?:source|information|evidence))\b/iu,
  /\b(?:will no longer be available|affected features|this (?:summary|description) (?:was|is|cannot)|the (?:provided )?source (?:does not|doesn't|lacks))\b/iu,
];

export function validateDiscoveryDescriptionProvenance(record,game,{location='record'}={}) {
  if(!game||record.id!==game.id)fail(location,`unknown catalog ID ${String(record.id)}`);
  if(record.name!==game.name)fail(location,`exact catalog name is required for ${game.id}`);
  if(record.sourceDescriptionSha256!==sourceDescriptionSha256(game))fail(location,`source description changed for ${game.id}; review the summary again`);
  if(typeof record.authoredAt!=='string'||!Number.isFinite(Date.parse(record.authoredAt)))fail(location,'authoredAt must be a valid date');
}

export function validateDiscoveryDescriptionSources(sources,{location='record',required=true}={}) {
  if(!Array.isArray(sources)||(required&&!sources.length))fail(location,'factual source URLs are required');
  for(const source of sources) {
    let url;try{url=new URL(source);}catch{fail(location,'invalid source URL');}
    if(typeof source!=='string'||!['http:','https:'].includes(url.protocol)||url.username||url.password)fail(location,'sources must be public HTTP(S) URLs without credentials');
  }
}

/** Source-limited resource add-ons may have an explicitly reviewed identity brief. */
export function discoveryDescriptionWordLimits(record,{location='record',minWords=40,maxWords=120}={}) {
  const review=record?.generation?.shortFormReview;
  if(review===undefined)return {minimum:minWords,maximum:maxWords,shortFormReviewed:false};
  if(record.generation.provider!=='codex-agent'||!review||Array.isArray(review)||typeof review!=='object'||review.kind!=='resource-pack')fail(location,'short form requires a codex-agent resource-pack editorial review');
  const steamId=/^steam-([1-9]\d*)$/.exec(record.id||'');
  if(!steamId||!Number.isSafeInteger(review.steamId)||review.steamId!==Number(steamId[1]))fail(location,'short-form Steam ID must match the exact record ID');
  if(typeof review.actualName!=='string'||!review.actualName.trim())fail(location,'short-form actual product name is required');
  if(!Number.isSafeInteger(review.parentSteamId)||review.parentSteamId<=0||review.parentSteamId===review.steamId)fail(location,'short-form parent Steam ID must be positive and different');
  validateDiscoveryDescriptionSources([review.identitySourceUrl],{location});
  const host=new URL(review.identitySourceUrl).hostname.toLowerCase();
  if(!host.includes('.')||host.includes(':')||/(?:^|\.)(?:localhost|local|internal|invalid|test)$/.test(host)||/^(?:0|10|127)\.|^169\.254\.|^192\.168\.|^172\.(?:1[6-9]|2\d|3[01])\./.test(host))fail(location,'short-form identity source must be a public URL');
  if(!Array.isArray(record.sources)||!record.sources.includes(review.identitySourceUrl))fail(location,'short-form identity source must be cited in record sources');
  if(typeof review.reason!=='string'||!review.reason.trim())fail(location,'short-form review reason is required');
  if(typeof review.reviewedAt!=='string'||!Number.isFinite(Date.parse(review.reviewedAt)))fail(location,'short-form reviewedAt must be a valid date');
  return {minimum:Math.min(20,minWords),maximum:maxWords,shortFormReviewed:true};
}

export function validateDiscoveryDescriptionRecord(record,game,{location='record',minWords=40,maxWords=120}={}) {
  if(!record||Array.isArray(record)||typeof record!=='object')fail(location,'expected an object');
  if(!game||record.id!==game.id)fail(location,`unknown catalog ID ${String(record.id)}`);
  if(record.name!==undefined&&record.name!==game.name)fail(location,`name does not match ${game.id}`);
  if(typeof record.status!=='string'||!record.status)fail(location,'status is required');
  if(record.status!=='complete')return null;
  validateDiscoveryDescriptionProvenance(record,game,{location});
  if(typeof record.discoveryDescription!=='string')fail(location,'discoveryDescription must be text');
  const description=record.discoveryDescription.trim();
  const words=descriptionWordCount(description);
  const limits=discoveryDescriptionWordLimits(record,{location,minWords,maxWords});
  if(words<limits.minimum||words>limits.maximum)fail(location,`expected ${limits.minimum}–${limits.maximum} words, found ${words}`);
  if(description.length>2400)fail(location,'summary exceeds the plain-text size limit');
  if(/[<>\u0000-\u0008\u000b\u000c\u000e-\u001f]/u.test(description))fail(location,'summary must be plain text');
  if(description===String(game.description||'').trim())fail(location,'summary must be authored separately from the original description');
  if(BANNED_DESCRIPTION_PATTERNS.some(pattern=>pattern.test(description)))fail(location,'summary contains marketing, service notices or placeholder language');
  validateDiscoveryDescriptionSources(record.sources,{location});
  if(record.generation!==undefined&&(!record.generation||Array.isArray(record.generation)||typeof record.generation!=='object'))fail(location,'generation must be an object when supplied');
  return {id:record.id,name:record.name,sourceDescriptionSha256:record.sourceDescriptionSha256,discoveryDescription:description,sources:[...new Set(record.sources)],status:record.status,authoredAt:record.authoredAt,...(record.generation?{generation:record.generation}:{})};
}

export function readDiscoveryDescriptions(games,{directory=defaultDirectory,requireComplete=false,minWords=40,maxWords=120}={}) {
  if(!Array.isArray(games)||!games.length)throw Error('Discovery descriptions require a nonempty catalog');
  const gameById=new Map(games.map(game=>[game.id,game]));
  if(gameById.size!==games.length)throw Error('Discovery descriptions require unique catalog IDs');
  let filenames=[];
  try{filenames=fs.readdirSync(directory).filter(name=>name.endsWith('.jsonl')).sort();}
  catch(error){if(error.code!=='ENOENT')throw error;}
  const records=new Map(),pendingIds=new Set(),files=[],wordCounts=[];
  const fingerprint=crypto.createHash('sha256');
  for(const filename of filenames) {
    const bytes=fs.readFileSync(path.join(directory,filename));
    files.push({name:filename,bytes});
    fingerprint.update(filename).update('\0').update(bytes).update('\0');
    const lines=bytes.toString('utf8').split(/\r?\n/);
    for(let line=0;line<lines.length;line++) {
      if(!lines[line].trim())continue;
      const location=`${filename}:${line+1}`;
      let record;try{record=JSON.parse(lines[line]);}catch{fail(location,'invalid JSON');}
      const normalized=validateDiscoveryDescriptionRecord(record,gameById.get(record?.id),{location,minWords,maxWords});
      if(!normalized){pendingIds.add(record.id);continue;}
      if(records.has(normalized.id))fail(location,`duplicate complete record for ${normalized.id}`);
      records.set(normalized.id,normalized);
      wordCounts.push(descriptionWordCount(normalized.discoveryDescription));
    }
  }
  for(const id of records.keys())pendingIds.delete(id);
  const uncoveredIds=games.filter(game=>!records.has(game.id)).map(game=>game.id);
  const complete=records.size,total=games.length;
  const coverage={
    version:1,total,complete,missing:total-complete,pending:pendingIds.size,
    coveragePercent:Number((complete/total*100).toFixed(3)),allComplete:complete===total,
    corpusSha256:fingerprint.digest('hex'),
    wordCount:{minimum:wordCounts.length?wordCounts.reduce((minimum,n)=>Math.min(minimum,n),Infinity):null,maximum:wordCounts.length?wordCounts.reduce((maximum,n)=>Math.max(maximum,n),0):null,mean:wordCounts.length?Number((wordCounts.reduce((sum,n)=>sum+n,0)/wordCounts.length).toFixed(1)):null},
    definition:'Separately authored, source-linked discovery summaries. Complete counts finished records passing identity, source-fingerprint, length and format checks; it is not a claim of independent factual review.',
  };
  if(requireComplete&&!coverage.allComplete)throw Error(`Discovery description coverage is incomplete: ${complete.toLocaleString()}/${total.toLocaleString()} complete; ${coverage.missing.toLocaleString()} remain. Production publication requires every game.`);
  return {records,coverage,uncoveredIds,files};
}

/** Call only after prepareGames: original descriptions and semantic features stay intact. */
export function applyDiscoveryDescriptions(games,{records}) {
  for(const game of games) {
    const record=records.get(game.id);
    if(!record)continue;
    game.discoveryDescription=record.discoveryDescription;
    game.discoveryDescriptionSource={
      sources:record.sources,authoredAt:record.authoredAt,
      sourceDescriptionSha256:record.sourceDescriptionSha256,status:record.status,
      ...(record.generation?{generation:record.generation}:{}),
    };
  }
  return games;
}

if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)) {
  const source=readCatalog(),games=Array.isArray(source)?source:source.games;
  const result=readDiscoveryDescriptions(games,{requireComplete:process.argv.includes('--require-complete')||process.argv.includes('--require-description-coverage')});
  console.log(JSON.stringify(result.coverage,null,2));
}
