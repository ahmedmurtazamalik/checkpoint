import {hasEditionQualifier} from '../dist/ranking-policy.js';
import {searchAliases} from '../dist/search-aliases.js';
import {decodeFeatures,FACTOR_NAMES,normalize,shardFor} from './packed-format.js';
import {similarityEvidence,similarityReasonTerm,similarityConfidence,similarityEvidenceSupport,similarityRankingScore} from '../dist/similarity-scoring.js';
import {DEFAULT_EMBEDDING_WEIGHT,createEmbeddingIndex,embeddingSimilarity,blendSimilarity} from '../dist/similarity-embeddings.js';

const normalizeSearch=value=>String(value??'').normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/&/g,' and ').replace(/[^\p{L}\p{N}]+/gu,' ').trim();

function normalizeSearchTitle(value) {
  return normalizeSearch(value
    .replace(/[™®©]/g,'')
    .replace(/(?<=\p{L})['’](?=\p{L})/gu,'')
    .replace(/(?<![\p{L}\p{N}])(?:\p{L}\.\s*)+\p{L}(?![\p{L}\p{N}])/gu,initials=>initials.replace(/[.\s]/g,'')));
}

function findSearchAlias(query) {
  for(let end=query.length;end>0;end=query.lastIndexOf(' ',end-1)){
    const prefix=query.slice(0,end);
    const titles=searchAliases.get(prefix.replaceAll(' ',''));
    if(titles)return {prefix,titles};
  }
  return null;
}

const EXACT_TITLE_SCORE=100;

function createTitleMatcher(query,aliasTitle) {
  // The expansion is a complete phrase, even if a suffix is still being typed.
  const aliasPattern=aliasTitle&&new RegExp(`(?:^| )${aliasTitle}(?: |$)`);
  const words=query.split(' ').map(word=>` ${word}`);
  return name=>{
    if(aliasPattern&&!aliasPattern.test(name))return 0;
    if(name===query)return EXACT_TITLE_SCORE;
    if(name.startsWith(query))return 60;
    if(name.includes(query))return 35;
    const title=` ${name}`;
    return words.every(word=>title.includes(word))?20:0;
  };
}

export class ApiError extends Error {constructor(message,status=400){super(message);this.status=status;}}
const finite=(value,name,min,max)=>{if(typeof value!=='number'||!Number.isFinite(value)||value<min||value>max)throw new ApiError(`${name} must be between ${min} and ${max}`);return value;};
const list=value=>Array.isArray(value)?value:value?[value]:[];
const validateId=id=>{if(typeof id!=='string'||!id.length||id.length>128||!/^[a-zA-Z0-9_.:-]+$/.test(id))throw new ApiError('Invalid game ID');return id;};
const checkCancelled=signal=>{if(signal?.aborted)throw new ApiError('Request cancelled',499);};

export function validateOptions(input,config) {
  if(!input || Array.isArray(input) || typeof input!=='object')throw new ApiError('Expected an options object');
  validateId(input.id);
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

export async function createRuntime(config,readAsset,{yieldControl}={}) {
  if(yieldControl!==undefined&&typeof yieldControl!=='function')throw new TypeError('yieldControl must be a function');
  const shardCount=value=>{const count=value??256;if(!Number.isInteger(count)||count<1||count>65536)throw Error('Invalid catalog shard count');return count;};
  const detailShardCount=shardCount(config.detailShardCount),hasRecords=config.recordBase!==undefined;
  if(hasRecords&&(typeof config.recordBase!=='string'||!config.recordBase))throw Error('Invalid catalog record base');
  const recordShardCount=hasRecords?shardCount(config.recordShardCount):detailShardCount;
  const recordBase=hasRecords?config.recordBase:`${config.base}/details`;
  const detailEncoding=config.detailShardEncoding??'json';
  if(!['json','gzip'].includes(detailEncoding)||detailEncoding==='gzip'&&!hasRecords)throw Error('Invalid catalog detail encoding');
  const detailExtension=detailEncoding==='gzip'?'bin':'json';
  const queryFormat=config.queryFormat??'objects-v1';
  if(!['objects-v1','tuples-v1','tuples-v2'].includes(queryFormat)||queryFormat!=='objects-v1'&&!hasRecords)throw Error('Invalid catalog query format');
  const readJson=async path=>{
    const response=await readAsset(path);
    if(!response.ok)throw Error(`Catalog asset unavailable: ${path}`);
    if(!path.endsWith('.bin'))return response.json();
    try{
      return await new Response(response.body.pipeThrough(new DecompressionStream('gzip'))).json();
    }catch(error){
      throw new SyntaxError(`Invalid compressed catalog shard: ${path}`,{cause:error});
    }
  };
  const serverIndexPromise=readJson(config.serverIndexUrl);
  // Feature loading can fail before the concurrently requested JSON is awaited.
  // Keep that rejection observed; the original promise still rejects below.
  serverIndexPromise.catch(()=>{});
  const featureBuffer=new ArrayBuffer(config.featureBytes),destination=new Uint8Array(featureBuffer);
  // Keep cold-start peak memory to one final buffer plus one bounded part.
  // Search and detail need metadata columns, but can leave the scoring index unread.
  async function readParts(parts) {
    for(const part of parts){
      const response=await readAsset(part.url);
      if(!response.ok)throw Error('Recommendation features unavailable');
      const bytes=part.encoding==='gzip'
        ? await new Response(response.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
        : await response.arrayBuffer();
      if(bytes.byteLength!==part.bytes)throw Error('Incomplete recommendation features');
      destination.set(new Uint8Array(bytes),part.offset);
    }
  }
  const scoringParts=config.featureParts.filter(part=>part.scoring);
  await readParts(config.featureParts.filter(part=>!part.scoring));
  const {rows,dictionaries,vocabulary,termLabels,editionGroups:reviewedEditionGroups={}}=await serverIndexPromise;
  if(!Array.isArray(rows)||rows.length!==config.schema.count||rows.length!==config.manifest.count
    ||!rows.every(row=>Array.isArray(row)&&typeof row[0]==='string'&&typeof row[1]==='string'&&row[1].length)
    ||!Array.isArray(vocabulary)||!vocabulary.every(key=>typeof key==='string')
    ||!['platforms','genres','tags'].every(kind=>Array.isArray(dictionaries?.[kind])))throw Error('Invalid catalog index');
  if(queryFormat!=='objects-v1'&&(!Array.isArray(termLabels)||!termLabels.every(label=>typeof label==='string')))throw Error('Invalid catalog term labels');
  const vocabularyEvidence=vocabulary.map(similarityEvidence);
  const features=decodeFeatures(featureBuffer,config.schema);
  const embeddingWeight=config.embeddingWeight??DEFAULT_EMBEDDING_WEIGHT;
  if(!Number.isFinite(embeddingWeight)||embeddingWeight<0||embeddingWeight>1)throw Error('Invalid catalog embedding weight');
  let initializingScoring;
  function loadScoring(){
    if(!initializingScoring){
      initializingScoring=readParts(scoringParts)
        .then(()=>features.embeddings&&embeddingWeight?createEmbeddingIndex(features.embeddings,rows.length,config.schema.embeddingDimensions):null)
        .catch(error=>{initializingScoring=null;throw error;});
    }
    return initializingScoring;
  }
  const byId=new Map(rows.map((row,index)=>[row[0],index]));
  if(byId.size!==rows.length)throw Error('Duplicate catalog index identity');
  const editionGroups=new Map(),editionNames=new Map(),editionTargets=new Map();
  for(const [key,group] of Object.entries(reviewedEditionGroups)){
    const {aliases={},...display}=group;
    const {title,primaryId,members}=display;
    if(typeof title!=='string'||!title.trim()||!Array.isArray(members)||members.length<2
      ||!members.some(member=>member.id===primaryId)
      ||members.some(({id,label})=>rows[byId.get(id)]?.[7]!==key||typeof label!=='string'||!label.trim()))throw Error('Invalid catalog edition group');
    editionGroups.set(key,{display,primaryIndex:byId.get(primaryId),name:normalizeSearchTitle(title)});
    for(const {id,label} of members)editionNames.set(byId.get(id),normalizeSearchTitle(`${title} ${label}`));
    for(const [alias,id] of Object.entries(aliases)){
      const index=byId.get(alias),target=byId.get(id);
      if(rows[index]?.[7]!==key||members.some(member=>member.id===alias)||!members.some(member=>member.id===id))throw Error('Invalid catalog edition alias');
      editionTargets.set(index,target);
      editionNames.set(index,editionNames.get(target));
    }
  }
  const names=rows.map(row=>normalizeSearchTitle(row[1]));
  const franchises=rows.map(row=>normalize(row[2]));
  // Discovery keeps one representative per series: a source franchise or a
  // series inferred from titles offline. Indexes built before those sections
  // existed fall back to the source franchise.
  let seriesIds=features.seriesIds;
  if(!seriesIds){const known=new Map();seriesIds=Uint32Array.from(franchises,name=>{if(!name)return 0;if(!known.has(name))known.set(name,known.size+1);return known.get(name);});}
  const titleIds=features.titleIds||new Uint16Array(rows.length);
  const corroboratedEditionIds=features.corroboratedEditionIds||new Uint32Array(rows.length);
  const editionQualifiers=titleIds.map((title,index)=>title&&hasEditionQualifier(rows[index][1])?1:0);
  const shardCache=new Map(),pendingShards=new Map();
  const shardQueue=[];let activeShardReads=0;
  const finishShard=(task,error,value)=>{
    pendingShards.delete(task.path);
    if(!error&&task.waiters.size){shardCache.set(task.path,value);while(shardCache.size>2)shardCache.delete(shardCache.keys().next().value);}
    for(const waiter of task.waiters){waiter.signal?.removeEventListener('abort',waiter.abort);if(error)waiter.reject(error);else waiter.resolve(value);}
    task.waiters.clear();
  };
  const pumpShards=()=>{
    while(activeShardReads<2&&shardQueue.length){
      const task=shardQueue.shift();if(!task.waiters.size)continue;
      task.started=true;activeShardReads++;
      readJson(task.path).then(value=>finishShard(task,null,value),error=>finishShard(task,error)).finally(()=>{activeShardReads--;pumpShards();});
    }
  };
  const loadShard=async(path,signal)=>{
    checkCancelled(signal);
    if(shardCache.has(path)){const value=shardCache.get(path);shardCache.delete(path);shardCache.set(path,value);return value;}
    let task=pendingShards.get(path);
    if(!task){task={path,started:false,waiters:new Set()};pendingShards.set(path,task);shardQueue.push(task);}
    // Shared reads stay bounded to two parsed shards and two in-flight assets.
    // A cancelled caller leaves other callers intact; abandoned queued reads
    // are removed before they can request an asset.
    return new Promise((resolve,reject)=>{
      const waiter={resolve,reject,signal,abort:()=>{
        task.waiters.delete(waiter);signal.removeEventListener('abort',waiter.abort);
        if(!task.started&&!task.waiters.size){pendingShards.delete(path);const index=shardQueue.indexOf(task);if(index>=0)shardQueue.splice(index,1);}
        reject(new ApiError('Request cancelled',499));
      }};
      task.waiters.add(waiter);signal?.addEventListener('abort',waiter.abort,{once:true});pumpShards();
    });
  };
  const entry=async(id,base,count,signal,extension='json')=>{
    validateId(id);checkCancelled(signal);if(!byId.has(id))throw new ApiError('Game not found',404);
    const path=`${base}/${shardFor(id,count)}.${extension}`,shard=await loadShard(path,signal);checkCancelled(signal);
    const value=shard&&typeof shard==='object'&&!Array.isArray(shard)&&Object.hasOwn(shard,id)?shard[id]:null;
    if(!value||typeof value!=='object'||Array.isArray(value)||!value.game||typeof value.game!=='object'
      ||value.game.id!==id||typeof value.game.name!=='string'||!value.game.name.length){shardCache.delete(path);throw Error('Invalid game record in catalog shard');}
    return value;
  };
  const recordCache=new Map();
  const postingValue=(term,gameIndex)=>{
    let low=features.postingOffsets[term],high=features.postingOffsets[term+1];
    while(low<high){
      const middle=(low+high)>>>1,doc=features.postingDocs[middle];
      if(doc===gameIndex)return features.postingValues[middle];
      if(doc<gameIndex)low=middle+1;else high=middle;
    }
    return NaN;
  };
  const recordEntry=(id,signal)=>{
    checkCancelled(signal);
    if(!recordCache.has(id))return entry(id,recordBase,recordShardCount,signal);
    const record=recordCache.get(id);
    recordCache.delete(id);recordCache.set(id,record);
    return record;
  };
  const decodeRecord=(id,value)=>{
    if(recordCache.has(id))return recordCache.get(id);
    const decoded=queryFormat==='objects-v1'?value:decodeTupleRecord(id,value);
    recordCache.set(id,decoded);
    if(recordCache.size>160)recordCache.delete(recordCache.keys().next().value);
    return decoded;
  };
  const decodeTupleRecord=(id,value)=>{
    const invalid=message=>{shardCache.delete(`${recordBase}/${shardFor(id,recordShardCount)}.json`);throw Error(message);};
    if(!Array.isArray(value.query)||value.query.length!==FACTOR_NAMES.length)invalid('Invalid catalog query tuple');
    const compact=queryFormat==='tuples-v2',gameIndex=byId.get(id);
    const query=value.query.map((factor,f)=>{
      if(!Array.isArray(factor)||factor.length!==(compact?2:3)||!factor.every(Array.isArray))invalid('Invalid catalog factor tuple');
      const keys=factor[0],labels=factor.at(-1),values=compact?[]:factor[1];
      if((!compact&&keys.length!==values.length)||keys.length!==labels.length)invalid('Incomplete catalog factor tuple');
      const terms=keys.map((key,index)=>{
        const label=labels[index];
        if(!Number.isInteger(key)||key<0||key>=vocabulary.length||key>=config.schema.vocabularySize||typeof vocabulary[key]!=='string'
          ||!Number.isInteger(label)||label<0||label>=termLabels.length)invalid('Invalid catalog factor key or label');
        const weight=compact?postingValue(f*config.schema.vocabularySize+key,gameIndex):values[index];
        if(typeof weight!=='number'||!Number.isFinite(weight)||weight<0)invalid('Invalid catalog factor value');
        if(compact)values.push(weight);
        return {key:vocabulary[key],value:weight,label:termLabels[label]};
      });
      return {keys,values,terms};
    });
    return {game:value.game,query};
  };
  const detail=(id,signal)=>entry(id,`${config.base}/details`,detailShardCount,signal,detailExtension);
  const values=(kind,index)=>{const output=[];for(let offset=features[`${kind}Offsets`][index];offset<features[`${kind}Offsets`][index+1];offset++)output.push(dictionaries[kind][features[`${kind}Values`][offset]]);return output;};
  const light=index=>{const row=rows[index],rating=features.ratings[index];return {id:row[0],name:row[1],franchise:row[2],steamId:row[3],cover:row[4]??(row[3]?`https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/${row[3]}/header.jpg`:null),region:row[5],ratingSource:row[6],year:features.years[index]||null,rating:rating<0?null:rating,popularity:features.popularities[index],platforms:values('platforms',index),tags:values('tags',index).slice(0,3),genres:values('genres',index).slice(0,1)};};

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
      for(const term of query[f].terms){if(!other.has(term.key)||!similarityReasonTerm(term.key))continue;const previous=shared.get(term.key);shared.set(term.key,{label:term.label,value:term.value*other.get(term.key).value*weights[factor]+(previous?.value||0)});}
    });
    return [...shared.values()].sort((a,b)=>b.value-a.value).slice(0,3).map(term=>term.label);
  }
  const compare=(a,b)=>b.score-a.score||features.positives[b.index]-features.positives[a.index]||String(rows[a.index][0]).localeCompare(String(rows[b.index][0]));

  const rankingCache=new Map();
  async function recommendations(input,{signal,onProgress,cardLimit}={}) {
    const check=()=>checkCancelled(signal);
    check();
    const started=performance.now(),options=validateOptions(input,config),queryIndex=byId.get(options.id);
    if(queryIndex===undefined)throw new ApiError('Game not found',404);
    if(cardLimit!==undefined&&!Number.isInteger(cardLimit))throw new ApiError('Invalid card limit');
    if(cardLimit!==undefined)finite(cardLimit,'Card limit',1,options.limit);
    const key=JSON.stringify(options);
    let ranking=rankingCache.get(key);
    if(ranking)rankingCache.delete(key);
    else ranking=await rankMatches(options,queryIndex,signal,onProgress);
    check();
    rankingCache.set(key,ranking);
    if(rankingCache.size>16)rankingCache.delete(rankingCache.keys().next().value);

    const {query,ranked,eligible}=ranking;
    const matchIds=ranked.map(match=>rows[match.index][0]);
    const results=new Array(Math.min(cardLimit??options.limit,ranked.length));
    let nextResult=0,loaded=0;
    if(results.length)onProgress?.({phase:'matched',matchIds,loaded,total:results.length});
    const hydrateResults=async()=>{
      while(nextResult<results.length){
        check();
        const slot=nextResult++,result=ranked[slot],id=matchIds[slot];
        const value=await recordEntry(id,signal);
        check();
        const candidate=decodeRecord(id,value);
        results[slot]={game:candidate.game,score:result.score,similarity:result.similarity,popularity:result.popularity,reasons:explain(query,candidate.query,options.weights)};
        loaded++;
        if(loaded%3===0||loaded===results.length)onProgress?.({phase:'cards',loaded,total:results.length});
      }
    };
    await Promise.all([hydrateResults(),hydrateResults()]);
    return {results,version:config.manifest.version,compared:rows.length-1,eligible,...(cardLimit!==undefined?{matchIds}:{}),elapsedMs:Math.round((performance.now()-started)*100)/100};
  }

  async function rankMatches(options,queryIndex,signal,onProgress) {
    const check=()=>checkCancelled(signal);
    const factorWeights=FACTOR_NAMES.map(f=>options.weights[f]);
    const maximumWeight=Math.max(...factorWeights);
    if(!maximumWeight)return {ranked:[],eligible:0};
    const [embeddingIndex,value]=await Promise.all([loadScoring(),recordEntry(options.id,signal)]);
    check();
    const {query}=decodeRecord(options.id,value);
    onProgress?.({phase:'comparing'});
    const sums=new Float64Array(rows.length),weightByMask=new Float64Array(64),evidenceGroups=new Map();
    let work=0,yieldAfter=0;
    const cooperate=async()=>{check();await yieldControl();check();yieldAfter=performance.now()+6;};
    for(let mask=1;mask<64;mask++)for(let f=0;f<FACTOR_NAMES.length;f++)if(mask&(1<<f))weightByMask[mask]+=options.weights[FACTOR_NAMES[f]];
    const queryMass=weightByMask[features.knownMasks[queryIndex]];
    const useEmbeddings=Boolean(embeddingIndex&&embeddingWeight&&factorWeights.some((weight,f)=>
      weight&&embeddingIndex.inverseNorms[queryIndex*FACTOR_NAMES.length+f]));
    if(!queryMass&&!useEmbeddings)return {ranked:[],eligible:0};
    for(let f=0;f<FACTOR_NAMES.length;f++){
      const weight=options.weights[FACTOR_NAMES[f]];if(!weight)continue;
      for(let i=0;i<query[f].keys.length;i++){
        const key=query[f].keys[i],term=f*config.schema.vocabularySize+key,scale=query[f].values[i]*weight;
        for(let offset=features.postingOffsets[term];offset<features.postingOffsets[term+1];offset++){
          sums[features.postingDocs[offset]]+=scale*features.postingValues[offset];
          if(yieldControl&&++work%4096===0&&performance.now()>=yieldAfter)await cooperate();
        }
        const evidence=vocabularyEvidence[key];
        if(evidence?.strength){
          if(!evidenceGroups.has(evidence.family))evidenceGroups.set(evidence.family,[]);
          evidenceGroups.get(evidence.family).push({term,strength:weight/maximumWeight*evidence.strength,value:query[f].values[i]});
        }
      }
    }
    // Keep just the strongest overlap per family for each candidate.
    const evidenceSupport=new Float64Array(rows.length),bestEvidence=new Float64Array(rows.length),touched=new Uint32Array(rows.length);
    for(const group of evidenceGroups.values()){
      let touchedCount=0;
      for(const {term,strength,value} of group)for(let offset=features.postingOffsets[term];offset<features.postingOffsets[term+1];offset++){
        if(yieldControl&&++work%4096===0&&performance.now()>=yieldAfter)await cooperate();
        const index=features.postingDocs[offset],support=similarityEvidenceSupport(strength,value,features.postingValues[offset]);
        if(!support)continue;
        if(!bestEvidence[index])touched[touchedCount++]=index;
        bestEvidence[index]=Math.max(bestEvidence[index],support);
      }
      for(let i=0;i<touchedCount;i++){const index=touched[i];evidenceSupport[index]+=bestEvidence[index];bestEvidence[index]=0;}
    }
    const accept=filterFor(options.filters),ranked=[];let eligible=0;
    const queryTitle=titleIds[queryIndex];
    const queryEdition=rows[queryIndex][7];
    const queryCorroboratedEdition=corroboratedEditionIds[queryIndex];
    for(let index=0;index<rows.length;index++){
      if(yieldControl&&++work%4096===0&&performance.now()>=yieldAfter)await cooperate();
      if(index===queryIndex||(!sums[index]&&!useEmbeddings)||!accept(index))continue;
      if(!options.includeFranchise&&(franchises[queryIndex]&&franchises[index]===franchises[queryIndex] ||
        queryEdition&&rows[index][7]===queryEdition ||
        queryCorroboratedEdition&&corroboratedEditionIds[index]===queryCorroboratedEdition ||
        queryTitle&&titleIds[index]===queryTitle&&(editionQualifiers[index]||editionQualifiers[queryIndex])))continue;
      const confidence=similarityConfidence(evidenceSupport[index]);
      const candidateMass=weightByMask[features.knownMasks[index]];
      const sparse=queryMass&&candidateMass ? sums[index]/Math.sqrt(queryMass*candidateMass)*confidence : 0;
      const dense=useEmbeddings ? embeddingSimilarity(embeddingIndex,queryIndex,index,factorWeights) : null;
      const similarity=blendSimilarity(sparse,dense,embeddingWeight);
      if(similarity<=.075)continue;eligible++;
      const score=similarityRankingScore(similarity,features.audiences[index],features.receptions[index],options.popularityWeight);
      const result={index,score,similarity,popularity:features.popularities[index]};
      if(ranked.length>=options.limit&&compare(result,ranked[ranked.length-1])>=0)continue;
      if(options.diversifyFranchises&&seriesIds[index]){
        const existing=ranked.findIndex(other=>seriesIds[other.index]===seriesIds[index]);
        if(existing>=0){if(compare(result,ranked[existing])>=0)continue;ranked.splice(existing,1);}
      }
      ranked.push(result);ranked.sort(compare);if(ranked.length>options.limit)ranked.pop();
    }
    return {query,ranked,eligible};
  }
  async function game(id,{signal}={}) {
    const {game}=await detail(id,signal),index=byId.get(id),franchise=franchises[index];
    const editionGroup=editionGroups.get(rows[index][7])?.display;
    const editionTarget=editionTargets.get(index);
    const identity=index=>{
      // Reviewed edition groups are carried in the compact index. They can
      // join alternate titles/years without changing the source records.
      const editionKey=rows[index][7];
      if(typeof editionKey==='string'&&editionKey)return `edition:${editionKey}`;
      const title=normalizeSearch(String(rows[index][1]).replace(/[™®©]/g,'')),year=features.years[index];
      // An unknown release year does not establish an identical edition.
      return year?`${title}\u0000${year}`:`unknown:${rows[index][0]}`;
    };
    const selectedIdentity=identity(index),representatives=new Map();
    if(franchise)for(let index=0;index<rows.length;index++){
      if(rows[index][0]===id||franchises[index]!==franchise)continue;
      const key=identity(index);if(key===selectedIdentity)continue;
      const previous=representatives.get(key);
      if(previous===undefined||features.audiences[index]>features.audiences[previous]||features.audiences[index]===features.audiences[previous]&&(features.popularities[index]>features.popularities[previous]||features.popularities[index]===features.popularities[previous]&&String(rows[index][0]).localeCompare(String(rows[previous][0]))<0))representatives.set(key,index);
    }
    const indices=[...representatives.values()];
    indices.sort((a,b)=>features.years[a]-features.years[b]||names[a].localeCompare(names[b])||String(rows[a][0]).localeCompare(String(rows[b][0])));
    // Related installments use light records; selecting one fetches its detail.
    return {game:editionGroup?{...game,editionGroup,...(editionTarget!==undefined?{editionId:rows[editionTarget][0]}:{})}:game,
      related:indices.map(light),version:config.manifest.version};
  }
  function search(query,limit=7) {
    if(typeof query!=='string'||query.length>160)throw new ApiError('Search query must be at most 160 characters');
    if(!Number.isInteger(limit)||limit<1||limit>30)throw new ApiError('Search limit must be between 1 and 30');
    const literalQuery=normalizeSearchTitle(query);if(!literalQuery)return {games:[],version:config.manifest.version};
    const alias=findSearchAlias(literalQuery);
    const literalMatch=createTitleMatcher(literalQuery,alias?.prefix);
    const titleQueries=alias?.titles.map(title=>({title,query:title+literalQuery.slice(alias.prefix.length)}))??[];
    const expandedMatchers=titleQueries.map(({title,query})=>createTitleMatcher(query,title));
    const scoreTitle=alias?name=>{
      let score=literalMatch(name);
      for(const match of expandedMatchers)score=Math.max(score,match(name));
      return score;
    }:literalMatch;
    const ranked=[],matchingTags=new Set();
    const groupScores=new Map([...editionGroups].map(([key,group])=>[key,scoreTitle(group.name)]));
    const compareSearch=(a,b)=>b.rank-a.rank||names[a.index].localeCompare(names[b.index])||String(rows[a.index][0]).localeCompare(String(rows[b.index][0]));
    const tagQueries=alias?titleQueries.map(({query})=>query):[literalQuery];
    dictionaries.tags.forEach((tag,index)=>{
      if(tagQueries.some(query=>tag.includes(query)))matchingTags.add(index);
    });
    for(let index=0;index<rows.length;index++){
      const editionKey=rows[index][7],editionName=editionNames.get(index);
      const editionScore=editionName?scoreTitle(editionName):0;
      // A reviewed edition label takes precedence if two store records use the same title.
      const titleScore=Math.max(scoreTitle(names[index]),editionScore===EXACT_TITLE_SCORE?editionScore+10:editionScore);
      const groupScore=groupScores.get(editionKey)||0;
      const exact=Math.max(titleScore,groupScore);
      const matchedIndex=groupScore&&groupScore>=titleScore?editionGroups.get(editionKey).primaryIndex:editionTargets.get(index)??index;
      let tagMatch=false;
      if(!exact&&matchingTags.size)for(let offset=features.tagsOffsets[index];offset<features.tagsOffsets[index+1];offset++)if(matchingTags.has(features.tagsValues[offset])){tagMatch=true;break;}
      const rank=exact+features.popularities[matchedIndex]*8+(tagMatch?3:0);
      if(rank<=8)continue;
      const result={index:matchedIndex,rank};
      if(typeof editionKey==='string'&&editionKey){
        const previous=ranked.findIndex(item=>rows[item.index][7]===editionKey);
        if(previous>=0){if(compareSearch(result,ranked[previous])>=0)continue;ranked.splice(previous,1);}
      }
      ranked.push(result);ranked.sort(compareSearch);if(ranked.length>limit)ranked.pop();
    }
    const games=ranked.map(({index})=>{
      const group=editionGroups.get(rows[index][7]);
      if(!group)return light(index);
      return {...light(group.primaryIndex),name:group.display.title,editionGroup:group.display,
        ...(index!==group.primaryIndex?{editionId:rows[index][0]}:{})};
    });
    return {games,version:config.manifest.version};
  }
  return {recommendations,game,search,stats:{count:rows.length,featureBytes:featureBuffer.byteLength,nonzeros:config.schema.nonzeros},filterFor};
}
