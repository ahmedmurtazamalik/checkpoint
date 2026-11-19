import {decodeFeatures,FACTOR_NAMES,normalize,shardFor} from './packed-format.js';

const GENERAL_TERMS=new Set(['action','adventure','rpg','strategy','simulation','casual','indie','singleplayer','multiplayer','2d','3d','great soundtrack','early access','free to play']);
const normalizeSearch=value=>String(value??'').normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/&/g,' and ').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
export class ApiError extends Error {constructor(message,status=400){super(message);this.status=status;}}
const finite=(value,name,min,max)=>{if(typeof value!=='number'||!Number.isFinite(value)||value<min||value>max)throw new ApiError(`${name} must be between ${min} and ${max}`);return value;};
const list=value=>Array.isArray(value)?value:value?[value]:[];

export function validateOptions(input,config) {
  if(!input || Array.isArray(input) || typeof input!=='object')throw new ApiError('Expected an options object');
  if(typeof input.id!=='string'||!input.id.length||input.id.length>128||!/^[a-zA-Z0-9_.:-]+$/.test(input.id))throw new ApiError('Invalid game ID');
  const weights={...config.defaults};
  if(input.weights!==undefined){if(!input.weights||Array.isArray(input.weights)||typeof input.weights!=='object')throw new ApiError('Invalid similarity weights');for(const [factor,value] of Object.entries(input.weights)){if(!FACTOR_NAMES.includes(factor))throw new ApiError(`Unknown similarity factor: ${factor}`);weights[factor]=finite(value,factor,0,100);}}
  const popularityWeight=input.popularityWeight===undefined?config.defaultPopularity:finite(input.popularityWeight,'popularityWeight',0,1);
  const limit=input.limit===undefined?24:finite(input.limit,'limit',1,100);
  if(!Number.isInteger(limit))throw new ApiError('limit must be an integer');
  const filters=input.filters??{};
  if(!filters||Array.isArray(filters)||typeof filters!=='object')throw new ApiError('Invalid filters');
  const filterKeys=new Set(['platform','platforms','genres','yearMin','minYear','yearMax','maxYear','minRating','minPopularity','mode','hideAdult','query']);
  for(const [key,value] of Object.entries(filters)){
    if(!filterKeys.has(key))throw new ApiError(`Unknown filter: ${key}`);
    if(['yearMin','minYear','yearMax','maxYear'].includes(key))finite(value,key,0,2100);
    else if(key==='minRating')finite(value,key,0,100);
    else if(key==='minPopularity')finite(value,key,0,1);
    else if(key==='hideAdult'){if(typeof value!=='boolean')throw new ApiError('hideAdult must be boolean');}
    else if(key==='platforms'||key==='genres'){if(list(value).length>16||!list(value).every(item=>typeof item==='string'&&item.length<=100))throw new ApiError(`Invalid ${key}`);}
    else if(typeof value!=='string'||value.length>160)throw new ApiError(`Invalid ${key}`);
  }
  if(filters.mode&&!['all','singleplayer','multiplayer','coop','co-op'].includes(filters.mode))throw new ApiError('Invalid player mode');
  return {id:input.id,weights,popularityWeight,limit,filters,includeFranchise:input.includeFranchise===true,diversifyFranchises:input.diversifyFranchises!==false};
}

export async function createRuntime(config,readAsset) {
  const readJson=async path=>{const response=await readAsset(path);if(!response.ok)throw Error(`Catalog asset unavailable: ${path}`);return response.json();};
  const serverIndexPromise=readJson(config.serverIndexUrl);
  const featureBuffer=new ArrayBuffer(config.featureBytes),destination=new Uint8Array(featureBuffer);
  // Bounded parts keep each static asset below Cloudflare's per-file limit and
  // keep cold-start peak memory to one final buffer plus one 8 MiB part.
  for(const part of config.featureParts){const response=await readAsset(part.url);if(!response.ok)throw Error('Recommendation features unavailable');const bytes=await response.arrayBuffer();if(bytes.byteLength!==part.bytes)throw Error('Incomplete recommendation features');destination.set(new Uint8Array(bytes),part.offset);}
  const {rows,dictionaries,vocabulary}=await serverIndexPromise;
  const evidenceStrength=Float64Array.from(vocabulary,key=>key?.startsWith('cue:')?.28:key?.startsWith('tag:')?(GENERAL_TERMS.has(key.slice(4))?.35:1):0);
  const features=decodeFeatures(featureBuffer,config.schema);
  const byId=new Map(rows.map((row,index)=>[row[0],index]));
  const names=rows.map(row=>normalizeSearch(row[1]));
  const franchises=rows.map(row=>normalize(row[2]));
  const shardCache=new Map(),pendingShards=new Map();
  const shardQueue=[];let activeShardReads=0;
  const pumpShards=()=>{while(activeShardReads<2&&shardQueue.length){const task=shardQueue.shift();activeShardReads++;readJson(task.path).then(task.resolve,task.reject).finally(()=>{activeShardReads--;pumpShards();});}};
  const readShard=path=>new Promise((resolve,reject)=>{shardQueue.push({path,resolve,reject});pumpShards();});
  const loadShard=async id=>{
    const shard=shardFor(id);
    if(shardCache.has(shard)){const value=shardCache.get(shard);shardCache.delete(shard);shardCache.set(shard,value);return value;}
    if(pendingShards.has(shard))return pendingShards.get(shard);
    // Two parsed shards and two in-flight reads bound memory even when a result
    // list spans many shards, or multiple visitors query one isolate together.
    const pending=readShard(`${config.base}/details/${shard}.json`).then(value=>{shardCache.set(shard,value);while(shardCache.size>2)shardCache.delete(shardCache.keys().next().value);return value;}).finally(()=>pendingShards.delete(shard));
    pendingShards.set(shard,pending);return pending;
  };
  const record=async id=>{if(!byId.has(id))throw new ApiError('Game not found',404);const shard=await loadShard(id);if(!shard[id])throw Error('Game detail missing from shard');return shard[id];};
  const values=(kind,index)=>{const output=[];for(let offset=features[`${kind}Offsets`][index];offset<features[`${kind}Offsets`][index+1];offset++)output.push(dictionaries[kind][features[`${kind}Values`][offset]]);return output;};
  const light=index=>{const row=rows[index],rating=features.ratings[index];return {id:row[0],name:row[1],franchise:row[2],steamId:row[3],cover:row[3]?`https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/${row[3]}/header.jpg`:row[4],region:row[5],ratingSource:row[6],year:features.years[index]||null,rating:rating<0?null:rating,popularity:features.popularities[index],platforms:values('platforms',index),tags:values('tags',index).slice(0,3),genres:values('genres',index).slice(0,1)};};

  function filterFor(filters={}) {
    const platform=normalize(filters.platform),platformList=list(filters.platforms).map(normalize),genres=list(filters.genres).map(normalize),query=normalize(filters.query);
    const platformIds=new Set(),platformListIds=new Set();
    dictionaries.platforms.forEach((p,index)=>{
      if(p===platform||(platform==='pc'&&['windows','macos','linux'].includes(p))||(platform==='mac'&&p==='macos')||(platform==='playstation'&&/^(?:playstation|psp|ps vita)/.test(p))||(platform==='xbox'&&p.startsWith('xbox'))||(platform==='nintendo'&&/nintendo|game boy|gamecube|wii|^s?nes$|switch|^(?:game and watch(?: series)?|famicom(?: disk system)?|ique player|(?:s?nes|super nes) classic edition)$/.test(p))||(platform==='sega'&&/^(?:sega|dreamcast|game gear|genesis|mega drive|master system|saturn|sg 1000)/.test(p)))platformIds.add(index);
      if(platformList.some(wanted=>p===wanted||(wanted==='pc'&&p==='windows')))platformListIds.add(index);
    });
    const hasAny=(kind,index,ids)=>{for(let offset=features[`${kind}Offsets`][index];offset<features[`${kind}Offsets`][index+1];offset++)if(ids.has(features[`${kind}Values`][offset]))return true;return false;};
    return index=>{
      if(platform&&platform!=='all'&&!hasAny('platforms',index,platformIds))return false;
      if(platformList.length&&!hasAny('platforms',index,platformListIds))return false;
      const year=features.years[index];
      if((filters.yearMin??filters.minYear)&&year<Number(filters.yearMin??filters.minYear))return false;
      if((filters.yearMax??filters.maxYear)&&year>Number(filters.yearMax??filters.maxYear))return false;
      if(filters.minRating&&Math.max(0,features.ratings[index])<filters.minRating)return false;
      if(filters.minPopularity&&features.popularities[index]<filters.minPopularity)return false;
      if(genres.length||filters.mode&&filters.mode!=='all'||filters.hideAdult||query){
        const tags=values('tags',index);
        if(genres.length){const gameGenres=values('genres',index);if(!genres.some(genre=>tags.includes(genre)||gameGenres.includes(genre)))return false;}
        if(filters.mode==='singleplayer'&&!tags.includes('singleplayer')&&!tags.includes('single player'))return false;
        if(filters.mode==='multiplayer'&&!tags.some(tag=>/multiplayer|co op|pvp|mmo/.test(tag)))return false;
        if((filters.mode==='coop'||filters.mode==='co-op')&&!tags.some(tag=>/co op/.test(tag)))return false;
        if(filters.hideAdult&&tags.some(tag=>/hentai|sexual content|nudity|adult only/.test(tag)))return false;
        if(query&&!`${normalize(rows[index][1])} ${tags.join(' ')}`.includes(query))return false;
      }
      return true;
    };
  }
  function explain(query,candidate,weights) {
    const shared=new Map();
    FACTOR_NAMES.forEach((factor,f)=>{
      if(!weights[factor])return;
      const other=new Map(candidate[f].terms.map(term=>[term.key,term]));
      for(const term of query[f].terms){if(!other.has(term.key)||term.key.startsWith('concept:')||GENERAL_TERMS.has(term.key.slice(4)))continue;const previous=shared.get(term.key);shared.set(term.key,{label:term.label,value:term.value*other.get(term.key).value*weights[factor]+(previous?.value||0)});}
    });
    return [...shared.values()].sort((a,b)=>b.value-a.value).slice(0,3).map(term=>term.label);
  }
  const compare=(a,b)=>b.score-a.score||features.positives[b.index]-features.positives[a.index]||String(rows[a.index][0]).localeCompare(String(rows[b.index][0]));

  async function recommendations(input,{signal}={}) {
    const checkCancelled=()=>{if(signal?.aborted)throw new ApiError('Request cancelled',499);};
    checkCancelled();
    const started=performance.now(),options=validateOptions(input,config),queryIndex=byId.get(options.id);
    if(queryIndex===undefined)throw new ApiError('Game not found',404);
    const {query}=await record(options.id),sums=new Float64Array(rows.length),weightByMask=new Float64Array(64),evidenceGroups=new Map();
    const maximumWeight=Math.max(...FACTOR_NAMES.map(f=>options.weights[f]));
    checkCancelled();
    for(let mask=1;mask<64;mask++)for(let f=0;f<FACTOR_NAMES.length;f++)if(mask&(1<<f))weightByMask[mask]+=options.weights[FACTOR_NAMES[f]];
    const queryMass=weightByMask[features.knownMasks[queryIndex]];
    if(!queryMass)return {results:[],version:config.manifest.version,compared:rows.length-1,eligible:0,elapsedMs:performance.now()-started};
    for(let f=0;f<FACTOR_NAMES.length;f++){
      const weight=options.weights[FACTOR_NAMES[f]];if(!weight)continue;
      for(let i=0;i<query[f].keys.length;i++){
        const key=query[f].keys[i],term=f*config.schema.vocabularySize+key,scale=query[f].values[i]*weight;
        for(let offset=features.postingOffsets[term];offset<features.postingOffsets[term+1];offset++)sums[features.postingDocs[offset]]+=scale*features.postingValues[offset];
        if(evidenceStrength[key]){
          if(!evidenceGroups.has(key))evidenceGroups.set(key,[]);
          evidenceGroups.get(key).push({term,support:weight/maximumWeight*evidenceStrength[key]});
        }
      }
    }
    // Match the reference model's distinct shared evidence exactly. Visit each
    // tag or source cue's factors in descending weight so its first match is
    // its strongest;
    // repeats across factors and generated concepts cannot inflate confidence.
    const evidenceSupport=new Float64Array(rows.length),seenEvidence=new Uint32Array(rows.length);let stamp=0;
    for(const group of evidenceGroups.values()){
      stamp++;group.sort((a,b)=>b.support-a.support);
      for(const {term,support} of group)for(let offset=features.postingOffsets[term];offset<features.postingOffsets[term+1];offset++){
        const index=features.postingDocs[offset];if(seenEvidence[index]===stamp)continue;
        seenEvidence[index]=stamp;evidenceSupport[index]+=support;
      }
    }
    const accept=filterFor(options.filters),ranked=[];let eligible=0;
    for(let index=0;index<rows.length;index++){
      if(index===queryIndex||!sums[index]||!accept(index))continue;
      if(!options.includeFranchise&&franchises[queryIndex]&&franchises[index]===franchises[queryIndex])continue;
      const confidence=.25+.75*Math.pow(Math.min(1,evidenceSupport[index]/3),1.5);
      const candidateMass=weightByMask[features.knownMasks[index]],similarity=candidateMass?sums[index]/Math.sqrt(queryMass*candidateMass)*confidence:0;
      if(similarity<=.075)continue;eligible++;
      const prominence=1-options.popularityWeight+options.popularityWeight*features.audiences[index];
      const score=Math.pow(similarity,1.18)*prominence*(.87+.13*features.receptions[index]);
      const result={index,score,similarity,popularity:features.popularities[index]};
      if(ranked.length>=options.limit&&compare(result,ranked[ranked.length-1])>=0)continue;
      if(options.diversifyFranchises&&franchises[index]){
        const existing=ranked.findIndex(other=>franchises[other.index]===franchises[index]);
        if(existing>=0){if(compare(result,ranked[existing])>=0)continue;ranked.splice(existing,1);}
      }
      ranked.push(result);ranked.sort(compare);if(ranked.length>options.limit)ranked.pop();
    }
    const results=new Array(ranked.length);let nextResult=0;
    const hydrateResults=async()=>{
      while(nextResult<ranked.length){
        checkCancelled();const slot=nextResult++,result=ranked[slot],candidate=await record(rows[result.index][0]);checkCancelled();
        results[slot]={game:candidate.game,score:result.score,similarity:result.similarity,popularity:result.popularity,reasons:explain(query,candidate.query,options.weights)};
      }
    };
    await Promise.all([hydrateResults(),hydrateResults()]);
    return {results,version:config.manifest.version,compared:rows.length-1,eligible,elapsedMs:Math.round((performance.now()-started)*100)/100};
  }
  async function game(id) {
    const {game}=await record(id),franchise=franchises[byId.get(id)];
    const identity=index=>{
      // Reviewed edition groups are carried in the compact index. They can
      // join alternate titles/years without changing the source records.
      const editionKey=rows[index][7];
      if(typeof editionKey==='string'&&editionKey)return `edition:${editionKey}`;
      const title=normalizeSearch(String(rows[index][1]).replace(/[™®©]/g,'')),year=features.years[index];
      // An unknown release year does not establish an identical edition.
      return year?`${title}\u0000${year}`:`unknown:${rows[index][0]}`;
    };
    const selectedIdentity=identity(byId.get(id)),representatives=new Map();
    if(franchise)for(let index=0;index<rows.length;index++){
      if(rows[index][0]===id||franchises[index]!==franchise)continue;
      const key=identity(index);if(key===selectedIdentity)continue;
      const previous=representatives.get(key);
      if(previous===undefined||features.audiences[index]>features.audiences[previous]||features.audiences[index]===features.audiences[previous]&&(features.popularities[index]>features.popularities[previous]||features.popularities[index]===features.popularities[previous]&&String(rows[index][0]).localeCompare(String(rows[previous][0]))<0))representatives.set(key,index);
    }
    const indices=[...representatives.values()];
    indices.sort((a,b)=>features.years[a]-features.years[b]||names[a].localeCompare(names[b])||String(rows[a][0]).localeCompare(String(rows[b][0])));
    // Related installments use light records; selecting one fetches its detail.
    return {game,related:indices.map(light),version:config.manifest.version};
  }
  function search(query,limit=7) {
    if(typeof query!=='string'||query.length>160)throw new ApiError('Search query must be at most 160 characters');
    if(!Number.isInteger(limit)||limit<1||limit>30)throw new ApiError('Search limit must be between 1 and 30');
    const q=normalizeSearch(query);if(!q)return {games:[],version:config.manifest.version};
    const words=q.split(/\s+/),ranked=[],matchingTags=new Set();
    const compareSearch=(a,b)=>b.rank-a.rank||names[a.index].localeCompare(names[b.index])||String(rows[a.index][0]).localeCompare(String(rows[b.index][0]));
    dictionaries.tags.forEach((tag,index)=>{if(tag.includes(q))matchingTags.add(index);});
    for(let index=0;index<rows.length;index++){
      const name=names[index],exact=name===q?100:name.startsWith(q)?60:name.includes(q)?35:words.every(word=>name.includes(word))?20:0;
      let tagMatch=false;
      if(!exact&&matchingTags.size)for(let offset=features.tagsOffsets[index];offset<features.tagsOffsets[index+1];offset++)if(matchingTags.has(features.tagsValues[offset])){tagMatch=true;break;}
      const rank=exact+features.popularities[index]*8+(tagMatch?3:0);
      if(rank<=8)continue;
      const result={index,rank},editionKey=rows[index][7];
      if(typeof editionKey==='string'&&editionKey){
        const previous=ranked.findIndex(item=>rows[item.index][7]===editionKey);
        if(previous>=0){if(compareSearch(result,ranked[previous])>=0)continue;ranked.splice(previous,1);}
      }
      ranked.push(result);ranked.sort(compareSearch);if(ranked.length>limit)ranked.pop();
    }
    return {games:ranked.map(result=>light(result.index)),version:config.manifest.version};
  }
  return {recommendations,game,search,stats:{count:rows.length,featureBytes:featureBuffer.byteLength,nonzeros:config.schema.nonzeros},filterFor};
}
