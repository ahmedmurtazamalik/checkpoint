import {GameMap, gameRegion, MAP_CATEGORIES} from './map-engine.js?v=74';
import {getFranchise, matchesFilters, DEFAULT_WEIGHTS, DEFAULT_POPULARITY_WEIGHT, PRESETS} from './similarity.js?v=6';
import {describeSimilarity} from './recommendation-explanations.js?v=2';
import {CatalogClient} from './catalog-client.js?v=4';
import {themeText} from './theme-copy.js?v=10';
import {installSkywriting, playSkywriting} from './skywriting.js?v=3';
import {installUpdates} from './updates.js?v=1';

const $ = (id) => document.getElementById(id);
const esc = (value) => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const format = (n) => new Intl.NumberFormat('en',{notation:n>=10000?'compact':'standard',maximumFractionDigits:1}).format(n);
const THEMES = Object.freeze({atlas:'Atlas', 'night-city':'Night City', frontier:'Frontier', wasteland:'Wasteland', 'elden-ring':'Elden Ring', sheikah:'Breath of the Wild', skyrim:'Skyrim', galaxy:'Mass Effect', tsushima:'Tsushima', plain:'Plain'});
let saved={}; try{saved=JSON.parse(localStorage.getItem('waypoint-preferences') || '{}');}catch{}
const savedTheme=saved.theme==='lands-between'?'wasteland':saved.theme;
const state = {
  games:[],selected:null,recommendations:[],recommendationCount:0,weights:{...DEFAULT_WEIGHTS,...saved.weights},
  popularityWeight:typeof saved.popularityWeight==='number'?saved.popularityWeight:DEFAULT_POPULARITY_WEIGHT,
  filters:{platform:'all',minRating:0,minYear:0},theme:Object.hasOwn(THEMES,savedTheme)?savedTheme:'atlas',
  preset:saved.preset || 'balanced',catalog:null,layoutRequest:0,showMore:false,
};
const coarsePointer=globalThis.matchMedia?.('(pointer: coarse)');
const flatMapLabel='Interactive game similarity map. Drag to pan. Pinch, scroll, or use plus and minus to zoom. Zoom in to reveal more games. Use search to select any game.';
const globeMapLabel='Interactive game similarity globe. Drag or use arrow keys to rotate. Pinch, scroll, or use plus and minus to zoom. Use search to select any game.';
const terrainMapLabel='Interactive 3D game similarity map. Drag to pan. Shift-drag, twist with two fingers, or use the left and right arrow keys to turn, and the up and down arrow keys to tilt. Pinch, scroll, or use plus and minus to zoom. Taller pillars are better-known games. Use search to select any game.';
// Themes that offer a 2D/3D switch. Atlas folds into a globe; Plain tilts into a 3D map.
const PROJECTION_THEMES=new Set(['atlas','plain']);
function copy(key,values={}){
  if(key==='mapReady'&&state.theme==='atlas'&&map?.projectionMode==='globe'){
    return coarsePointer?.matches?'Drag to rotate · Pinch to zoom':'Drag to rotate · Scroll to zoom';
  }
  if(key==='mapReady'&&state.theme==='plain'&&map?.projectionMode==='globe'){
    return coarsePointer?.matches?'drag to pan · twist to turn · pinch to zoom':'drag to pan · shift-drag to orbit · scroll to zoom';
  }
  const pinchHint=state.theme==='plain'?'pinch to reveal more':'Pinch to reveal more games';
  return themeText(state.theme,key,key==='mapReady'&&coarsePointer?.matches?{...values,zoomHint:pinchHint}:values);
}
function copyAttrs(key,values={}){return `data-theme-copy="${esc(key)}" data-theme-values="${esc(JSON.stringify(values))}"`;}
function themed(key,values={},tag='span',attributes=''){return `<${tag} ${copyAttrs(key,values)}${attributes?' '+attributes:''}>${esc(copy(key,values))}</${tag}>`;}
function setCopy(node,key,values={},suffix=''){if(!node)return;node.dataset.themeCopy=key;node.dataset.themeValues=JSON.stringify(values);node.dataset.themeSuffix=suffix;node.textContent=copy(key,values)+suffix;}
function refreshThemeCopy(){
  for(const node of document.querySelectorAll('[data-theme-copy]'))setCopy(node,node.dataset.themeCopy,JSON.parse(node.dataset.themeValues||'{}'),node.dataset.themeSuffix||'');
  for(const node of document.querySelectorAll('[data-theme-placeholder]'))node.setAttribute('placeholder',copy(node.dataset.themePlaceholder));
  for(const node of document.querySelectorAll('[data-theme-label]'))node.setAttribute('aria-label',copy(node.dataset.themeLabel,JSON.parse(node.dataset.themeValues||'{}')));
}
let map, worker, catalogClient, layoutTimer, rankingTimer, toastTimer, searchTimer, searchResults=[],searchIndex=-1;
let selectionRequest=0,recommendationRequest=0,searchRequest=0,detailsController,recommendationController,searchController;
const gameById=new Map(),detailCache=new Map(),relatedCache=new Map(),layoutCache=new Map();
let baseLayout,baseCoordinates,layoutReady;
let openingPending=false,openingTimer,openingSelectionId=null;
let atlasProjection='flat',atlasExitGameId=null,pendingTheme=null;
let themeFade=null,projectionHintFade=null;
async function readJson(url,options={}) {
  const response=await fetch(url,options);
  if(!response.ok)throw Error(response.status===404?'This game is not in the current catalog.':copy('connectionError'));
  const result=await response.json();
  if(state.catalog&&result.version&&result.version!==state.catalog.version){notifyCatalogUpdate();throw Error(copy('catalogUpdatedError'));}
  return result;
}
async function catalogRequest(method,...args){try{return await catalogClient[method](...args);}catch(error){if(error.name==='CatalogVersionError')notifyCatalogUpdate();throw error;}}
function rememberDetail(game){if(!game)return;detailCache.delete(game.id);detailCache.set(game.id,game);while(detailCache.size>180){const oldest=detailCache.keys().next().value;detailCache.delete(oldest);relatedCache.delete(oldest);}}
function hydrate(game,full=false){return full?game:detailCache.get(game.id)||gameById.get(game.id)||game;}
function notifyCatalogUpdate(){if($('catalog-update'))return;const notice=document.createElement('div');notice.id='catalog-update';notice.className='catalog-update';notice.setAttribute('role','status');notice.innerHTML=themed('catalogUpdate')+' '+themed('reloadCatalog',{},'button','type="button"');notice.querySelector('button').addEventListener('click',()=>location.reload());document.body.appendChild(notice);}
function positionsFor(coordinates){return Object.fromEntries(state.games.map((game,i)=>[game.id,[coordinates[i*2],coordinates[i*2+1]]]));}
function weightKey(weights){const sum=Object.values(weights).reduce((a,b)=>a+Math.max(0,Number(b)||0),0)||1;return Object.keys(DEFAULT_WEIGHTS).map(k=>(Math.max(0,Number(weights[k])||0)/sum).toFixed(5)).join(':');}
async function selectGame(game,options={}) {
  if(!game)return;
  setPanel('theme',false);
  const request=++selectionRequest;
  detailsController?.abort();recommendationController?.abort();recommendationRequest++;
  if($('recommendation-progress'))$('recommendation-progress').hidden=true;
  state.selected=game;state.recommendations=[];state.recommendationCount=0;state.related=[];map.setSelection(game,[]);
  syncMapNeighborMatches();
  syncDetailPanel();
  if(options.focus!==false){openingSelectionId=null;map.focusGame(game.id);}
  try{history.replaceState(null,'',`${location.pathname}${location.search}#${encodeURIComponent(game.id)}`);}catch{}
  if($('mobile-detail-toggle'))$('mobile-detail-toggle').textContent=game.name;
  const cached=detailCache.get(game.id);
  if(cached&&relatedCache.has(game.id)){state.related=relatedCache.get(game.id);renderSelectedGame(cached,{...options,focus:false});return;}
  $('detail-content').innerHTML=`<div class="detail-loading" role="status">${themed('detailEyebrow',{},'span','class="eyebrow"')}<h1>${esc(game.name)}</h1>${themed('detailLoading',{},'p')}<span class="detail-loading-line"></span></div>`;
  detailsController=new AbortController();
  try{
    const result=await catalogRequest('game',game.id,{signal:detailsController.signal});
    if(request!==selectionRequest)return;
    const full=hydrate(result.game,true);rememberDetail(full);state.related=(result.related||[]).map(g=>hydrate(g));relatedCache.set(game.id,state.related);
    renderSelectedGame(full,{...options,focus:false});
  }catch(error){if(error.name==='AbortError'||request!==selectionRequest)return;$('detail-content').innerHTML=`<div class="detail-loading"><h1>${esc(game.name)}</h1><p>${esc(error.message)}</p><button class="text-button" id="retry-detail">Try again ↗</button></div>`;$('retry-detail')?.addEventListener('click',()=>selectGame(game,options));}
}

function clearSelection(){
  const game=state.selected;if(!game)return;
  selectionRequest++;recommendationRequest++;
  detailsController?.abort();recommendationController?.abort();
  state.selected=null;state.recommendations=[];state.recommendationCount=0;state.related=[];state.showMore=false;
  map.setSelection(null,[]);
  const panel=$('detail-panel'),toggle=$('mobile-detail-toggle');
  if(panel){panel.hidden=true;panel.classList.remove('is-open','is-expanded');}
  if(toggle){toggle.hidden=true;toggle.textContent='Selected game';toggle.setAttribute('aria-expanded','false');}
  map.constrainZoom();
  if($('detail-content'))$('detail-content').innerHTML='';
  try{history.replaceState(null,'',`${location.pathname}${location.search}`);}catch{}
  if($('map-announcement'))setCopy($('map-announcement'),'selectionClosed',{name:game.name});
  $('map-canvas')?.focus({preventScroll:true});
}

function savePreferences(){try{localStorage.setItem('waypoint-preferences',JSON.stringify({weights:state.weights,popularityWeight:state.popularityWeight,theme:state.theme,preset:state.preset}));}catch{}}
function toast(message){let el=$('app-toast');if(!el){el=document.createElement('div');el.id='app-toast';el.className='app-toast';el.setAttribute('role','status');document.body.appendChild(el);}el.textContent=message;el.classList.add('is-visible');clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.classList.remove('is-visible'),3200);}
function toastCopy(key,values={}){toast(copy(key,values));setCopy($('app-toast'),key,values);}
function setStatus(key,busy=false,progress){const el=$('layout-status');if(el){setCopy(el,key,{},progress===undefined?'':` · ${progress}%`);el.classList.toggle('is-busy',busy);}document.body.classList.toggle('is-reflowing',busy);}
function syncProjectionControls(){
  const projection=$('map-projection');
  if(!projection)return;
  const supported=PROJECTION_THEMES.has(state.theme),plain=state.theme==='plain';
  const mode=supported&&map?.projectionMode==='globe'?'globe':'flat';
  projection.hidden=!supported||!document.body.classList.contains('is-loaded');
  projection.setAttribute('aria-label',plain?'Map view':'Atlas map view');
  for(const button of projection.querySelectorAll('[data-map-projection]')){
    button.setAttribute('aria-pressed',String(button.dataset.mapProjection===mode));
    if(button.dataset.mapProjection==='globe')button.setAttribute('aria-label',plain?'3D map':'3D globe');
  }
  $('map-canvas').setAttribute('aria-label',mode==='globe'?(plain?terrainMapLabel:globeMapLabel):flatMapLabel);
  const status=$('layout-status');
  projectionHintFade?.cancel();
  projectionHintFade=null;
  if(status?.dataset.themeCopy!=='mapReady'||pendingTheme)return;
  // A theme change already blends the whole header and hint. For the Atlas
  // 2D/3D buttons alone, change the instruction while its text is invisible.
  if(!themeFade&&map?.projectionTransitioning&&status.animate&&status.textContent!==copy('mapReady')){
    const fade=projectionHintFade=status.animate([{opacity:0,offset:1}],{duration:240,easing:'ease-in'});
    fade.onfinish=()=>{
      if(projectionHintFade!==fade||status.dataset.themeCopy!=='mapReady')return;
      setCopy(status,'mapReady');
      projectionHintFade=status.animate([{opacity:0,offset:0}],{duration:400,easing:'ease-out'});
    };
  }else setCopy(status,'mapReady');
}
function syncThemeChoices(){
  const choice=pendingTheme?.theme??state.theme;
  for(const button of document.querySelectorAll('[data-theme-choice]')){
    const active=button.dataset.themeChoice===choice;
    button.setAttribute('aria-pressed',String(active));
    button.classList.toggle('is-active',active);
  }
}
function commitTheme(theme,notify,backgroundFade=null){
  const restoreGlobe=theme==='atlas'&&state.theme!=='atlas'&&atlasProjection==='globe'&&Boolean(map);
  if(restoreGlobe&&backgroundFade==='in')backgroundFade='out';
  state.theme=theme;
  document.body.dataset.theme=theme;
  syncThemeChoices();
  syncProjectionControls();
  refreshThemeCopy();
  if(backgroundFade)map?.updateTheme({backgroundFade,openingGlobe:restoreGlobe});
  else requestAnimationFrame(()=>map?.updateTheme());
  if(restoreGlobe)map.setProjection('globe',{restoreView:atlasExitGameId===map.selectedId,themeSwitch:true});
  savePreferences();
  if(notify)toastCopy('themeActive',{theme:THEMES[theme]});
}
function finishThemeSwitch(mode){
  if(mode!=='flat'||!pendingTheme)return;
  const {theme,notify}=pendingTheme;
  pendingTheme=null;
  // The last globe frame has unfolded. Blend the entire destination theme now.
  applyTheme(theme,notify);
}
function resumeAtlasProjection(){
  syncThemeChoices();
  // Reversing the fold should not briefly reveal the flat Atlas labels.
  const changed=map.setProjection(atlasProjection,{
    restoreView:atlasExitGameId===map.selectedId,themeSwitch:atlasProjection==='globe',
  });
  if(!changed)syncProjectionControls();
}
async function fadeThemeControls(update){
  // Older browsers can fade the foreground around the existing terrain blend.
  const foreground=()=>[...document.querySelectorAll('.app-header, .app-toast, #map-stage > :not([hidden])')]
    .filter(node=>node!==map.terrainCanvas&&!node.dataset.terrainFade);
  const outgoing=foreground().map(node=>node.animate([{opacity:0,offset:1}],{
    duration:180,easing:'ease-in',fill:'forwards',
  }));
  await Promise.allSettled(outgoing.map(animation=>animation.finished));
  for(const animation of outgoing)animation.cancel();
  update('in');
  const incoming=foreground().map(node=>node.animate([{opacity:0,offset:0}],{
    duration:650,easing:'ease-in-out',
  }));
  await Promise.allSettled(incoming.map(animation=>animation.finished));
}
async function fadeTheme(theme,notify){
  // Keep only the latest click, even if it arrives before the first capture.
  const fade=themeFade={next:{theme,notify}};
  function update(mode){
    const choice=fade.next;
    fade.next=null;
    if(!choice||choice.theme===state.theme){
      // Atlas can be reselected after the fold but before the browser captures it.
      if(state.theme==='atlas'&&map.projectionMode==='flat')resumeAtlasProjection();
      return;
    }
    document.body.classList.add('is-switching-theme');
    commitTheme(choice.theme,choice.notify,mode);
  }
  try{
    // A single snapshot includes the background, GPU points, canvas labels and DOM.
    if(document.startViewTransition)await document.startViewTransition(()=>update('view')).finished;
    else await fadeThemeControls(update);
  }finally{
    document.body.classList.remove('is-switching-theme');
    themeFade=null;
    if(fade.next&&fade.next.theme!==state.theme)applyTheme(fade.next.theme,fade.next.notify);
  }
}
function applyTheme(theme,notify=false){
  theme=Object.hasOwn(THEMES,theme)?theme:'atlas';
  if(themeFade){
    themeFade.next={theme,notify};
    return;
  }
  if(theme==='atlas'&&pendingTheme){
    pendingTheme=null;
    resumeAtlasProjection();
    return;
  }
  if(theme!=='atlas'&&state.theme==='atlas'&&(pendingTheme||map?.projectionMode==='globe'||map?.projectionTransitioning)){
    if(!pendingTheme)atlasExitGameId=map.selectedId;
    if(map.projectionMode==='globe')atlasProjection='globe';
    pendingTheme={theme,notify};
    syncThemeChoices();
    map.setProjection('flat',{themeSwitch:true});
    return;
  }
  const backgroundFade=theme===state.theme?null:'in';
  if(backgroundFade==='in'&&map&&!map.reducedMotion&&(document.startViewTransition||document.body.animate)){
    fadeTheme(theme,notify);
    return;
  }
  commitTheme(theme,notify,backgroundFade);
}
function syncControls(){for(const input of document.querySelectorAll('[data-weight]')){const key=input.dataset.weight;input.value=state.weights[key] ?? 0;const valueText=Number(input.value)===0?'Off':`${input.value} / 100`;const label=document.querySelector(`[data-weight-value="${key}"]`);if(label)label.textContent=valueText;input.setAttribute('aria-valuetext',Number(input.value)===0?'Off':`${input.value} out of 100 relative importance`);input.style.setProperty('--range-fill',`${input.value}%`);}const p=$('popularity-weight');if(p){p.value=Math.round(state.popularityWeight*100);p.style.setProperty('--range-fill',`${p.value}%`);}if($('popularity-value'))$('popularity-value').textContent=`${Math.round(state.popularityWeight*100)}%`;document.querySelectorAll('[data-preset]').forEach(b=>{const active=b.dataset.preset===state.preset;b.classList.toggle('is-active',active);b.setAttribute('aria-pressed',String(active));});}
function syncDetailPanel(){
  const visible=Boolean(state.selected)&&($('theme-panel')?.hidden??true),panel=$('detail-panel');
  if(panel){panel.hidden=!visible;panel.classList.toggle('is-open',visible);panel.setAttribute('aria-hidden',String(!visible));}
  if($('mobile-detail-toggle'))$('mobile-detail-toggle').hidden=!visible;
  positionMapNeighbors();
}
function setPanel(which,open){
  const panel=$(which+'-panel'),toggle=$(which==='theme'?'themes-toggle':which+'-toggle');if(!panel)return;
  const next=open??panel.hidden;
  if(which==='theme'&&next&&innerWidth<=1000){
    const categoryMenu=document.querySelector('.category-legend');
    if(categoryMenu)categoryMenu.open=false;
  }
  panel.hidden=!next;panel.classList.toggle('is-open',next);panel.setAttribute('aria-hidden',String(!next));
  toggle?.setAttribute('aria-expanded',String(next));toggle?.classList.toggle('is-active',next);
  if(which==='refine')positionMapNeighbors();
  if(which==='theme')syncDetailPanel();else map?.constrainZoom({reframeOverview:true});
  if(map)map.needsDraw=true;
}
function positionMapNeighbors(){
  const neighbors=$('map-neighbors');
  if(!neighbors||neighbors.hidden)return;
  const stage=$('map-stage').getBoundingClientRect();
  const header=document.querySelector('.app-header').getBoundingClientRect();
  const navigation=document.querySelector('.map-navigation').getBoundingClientRect();
  const visibleRect=id=>{
    const panel=$(id);
    if(!panel||panel.hidden)return null;
    const rect=panel.getBoundingClientRect();
    return rect.width&&rect.height?rect:null;
  };
  const refine=visibleRect('refine-panel');
  const mobile=innerWidth<=1000;
  const besideRefine=refine&&(!mobile||stage.right-refine.right>=244);
  const top=Math.max(header.bottom,stage.top)+12;
  const left=(besideRefine?refine.right+12:navigation.left)-stage.left;
  const detail=visibleRect('detail-panel');
  const lowerEdge=mobile?Math.min(navigation.top,detail?.top??(besideRefine?Infinity:refine?.top??Infinity)):navigation.top;
  const minHeight=Math.min(neighbors.open?144:46,Math.max(0,stage.bottom-top));
  const bottom=Math.max(0,Math.min(stage.bottom-lowerEdge+10,stage.bottom-top-minHeight));
  neighbors.style.setProperty('--map-neighbors-left',`${left}px`);
  neighbors.style.setProperty('--map-neighbors-bottom',`${bottom}px`);
  neighbors.style.setProperty('--map-neighbors-max-height',`${Math.max(minHeight,stage.bottom-top-bottom)}px`);
}
function syncMapNeighborMatches(){
  const list=$('map-neighbor-list');
  if(!list)return;
  const recommended=new Set(state.recommendations.slice(0,state.showMore?20:6).map(result=>result.game.id));
  for(const button of list.querySelectorAll('[data-map-neighbor-id]')){
    button.querySelector('small').hidden=!recommended.has(button.dataset.mapNeighborId);
  }
}
function renderMapNeighbors(games){
  const panel=$('map-neighbors'),list=$('map-neighbor-list');
  if(!panel||!list)return;
  const focusedId=document.activeElement?.dataset.mapNeighborId;
  panel.hidden=!state.selected;
  if(panel.hidden)panel.open=false;
  $('map-neighbor-count').textContent=games.length;
  $('map-neighbor-zoom').hidden=!games.length;
  list.innerHTML=games.map(game=>`<li><button type="button" data-map-neighbor-id="${esc(game.id)}"><span class="map-neighbor-ring" aria-hidden="true"></span><span>${esc(game.name)}</span><small hidden>Also similar</small></button></li>`).join('')||
    (state.selected?'<li class="map-neighbor-empty">No games close by in this map layout.</li>':'');
  const buttons=[...list.querySelectorAll('[data-map-neighbor-id]')];
  for(const [index,button] of buttons.entries()){
    const game=games[index];
    button.addEventListener('click',()=>selectGame(game));
    button.addEventListener('pointerenter',()=>map.setNeighborPreview(game.id));
    button.addEventListener('pointerleave',()=>map.setNeighborPreview(document.activeElement?.dataset.mapNeighborId));
    button.addEventListener('focus',()=>map.setNeighborPreview(game.id));
    button.addEventListener('blur',()=>map.setNeighborPreview(null));
  }
  syncMapNeighborMatches();
  positionMapNeighbors();
  if(focusedId&&!panel.hidden){
    (buttons.find(button=>button.dataset.mapNeighborId===focusedId)||panel.querySelector('summary'))?.focus({preventScroll:true});
  }
}
function filtersChanged(){state.filters={platform:$('platform-filter')?.value || 'all',minRating:Number($('reception-filter')?.value || 0),minYear:Number($('year-filter')?.value || 0)};map?.setFilter(g=>matchesFilters(g,state.filters));renderCounts();updateRecommendations();const active=Number(state.filters.platform!=='all')+Number(state.filters.minRating>0)+Number(state.filters.minYear>0);if($('active-filter-count')){$('active-filter-count').hidden=!active;$('active-filter-count').textContent=active;}const count=state.games.filter(g=>matchesFilters(g,state.filters)).length;if(!count)toastCopy('filtersEmpty');}
function renderCounts(){
  const total=state.games.length.toLocaleString();
  const visible=state.games.filter(g=>matchesFilters(g,state.filters)).length.toLocaleString();
  if($('catalog-count'))$('catalog-count').textContent=total+' games';
  if($('about-count'))$('about-count').textContent=total;
  for(const id of ['visible-count','results-count'])if($(id))$(id).textContent=visible;
  const label=$('catalog-caption');if(label)setCopy(label,'catalogCaption',{count:total});
}

function cover(game,className='',lazy=true){
  const url=game.cover && /^https:\/\//.test(game.cover)?game.cover:'';
  return url?`<img class="${className}" src="${esc(url)}" alt="" ${lazy?'loading="lazy"':''} decoding="async" referrerpolicy="no-referrer">`:`<div class="${className} cover-placeholder" aria-hidden="true">${esc(game.name.slice(0,1))}</div>`;
}
function attachImageFallbacks(root){root.querySelectorAll('img').forEach(img=>img.addEventListener('error',()=>{img.style.opacity='0';img.parentElement?.classList.add('image-unavailable');},{once:true}));}
function renderSelectedGame(game,{focus=true,announce=true,focusEdition=false}={}){
  if(!game)return;state.selected=game;state.showMore=false;
  const editionGroup=game.editionGroup,title=editionGroup?.title||game.name,editionId=game.editionId??game.id;
  const reviews=(game.positive||0)+(game.negative||0),rating=game.rating;
  const generalTags=new Set(['action','adventure','rpg','strategy','simulation','casual','indie','singleplayer','single player','multiplayer','multi player','co op','online co op','local co op','2d','3d','great soundtrack','early access','free to play']);
  const tagKey=tag=>String(tag).toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
  const allTags=[...new Set([...(game.tags||[]),...(game.genres||[])])];
  const specificTags=new Set(allTags.map(tagKey).filter(tag=>!generalTags.has(tag)));
  const tags=[...allTags.filter(tag=>!generalTags.has(tagKey(tag))),...allTags.filter(tag=>generalTags.has(tagKey(tag)))].slice(0,4);
  const informationUrl=[game.url,game.sourceUrl,game.source?.url].find(url=>typeof url==='string'&&/^https?:\/\//.test(url));
  const directSteamListing=game.steamId&&(!game.steamProductReview||
    ['same-app-named-edition','same-app-original-release'].includes(game.steamProductReview.kind));
  const narrative=game.descriptionSource||{};
  let narrativeUrl=typeof narrative.url==='string'&&/^https:\/\//.test(narrative.url)?narrative.url:'';
  if(narrativeUrl&&narrative.name==='Wikipedia'&&Number.isSafeInteger(narrative.revisionId))narrativeUrl+=`${narrativeUrl.includes('?')?'&':'?'}oldid=${narrative.revisionId}`;
  const licenseUrl=typeof narrative.licenseUrl==='string'&&/^https:\/\//.test(narrative.licenseUrl)?narrative.licenseUrl:'';
  const artworkUrl=typeof game.artworkSource?.fileUrl==='string'&&/^https:\/\//.test(game.artworkSource.fileUrl)?game.artworkSource.fileUrl:'';
  const qualitySource=game.metadataQuality||{};
  const reviewedSources=[...(game.consoleMetadataReview?.sourceUrls||[]),...(game.steamProductReview?.sourceUrls||[]),...(qualitySource.sourceUrls||[])].map(sourceUrl=>({sourceUrl,sourceRevision:sourceUrl===qualitySource.sourceUrl?qualitySource.sourceRevision:undefined}));
  const metadataSources=[...new Set([...(game.gameplayEnrichment?.evidence||[]),...(game.metadataEnrichment?.platformReviews||[]).flatMap(review=>review.sources||[]),...reviewedSources].flatMap(item=>{let url=item.sourceUrl||item.url;if(typeof url!=='string'||!/^https:\/\//.test(url))return [];const revision=item.sourceRevision||item.revision;if(/^https:\/\/en\.wikipedia\.org\//.test(url)&&Number.isSafeInteger(revision))url+=`${url.includes('?')?'&':'?'}oldid=${revision}`;return [url];}))];
  const summary=game.discoveryDescription||game.steamProductReview?.playEvidence?.summary||game.description;
  $('detail-content').innerHTML=`
    <div class="game-hero">${cover(game,'game-cover',false)}<div class="game-hero-shade"></div><span class="game-cover-title">${esc(title)}</span>${themed('detailEyebrow',{},'span','class="game-hero-kicker"')}</div>
    <div class="game-detail-body">
      <div class="game-eyebrow"><span>${game.year || 'Release year unavailable'}</span><span class="game-rating">${rating==null?'Reception unavailable':`${Math.round(rating)}% positive`}</span></div>
      <h1 class="game-title">${esc(title)}</h1>
      <div class="game-meta">${game.developer?esc(game.developer):themed('developerFallback')}${reviews?` <span>·</span> ${format(reviews)} Steam reviews`:''}</div>
      ${editionGroup?`<div class="game-editions" role="group" aria-label="Edition"><span>Edition</span>${editionGroup.members.map(({id,label})=>`<button type="button" data-edition-id="${esc(id)}" aria-pressed="${id===editionId}">${esc(label)}</button>`).join('')}</div>`:''}
      <div class="availability-list" aria-label="Available platforms">${(game.platforms||[]).map(p=>`<span>${esc(p)}</span>`).join('')}</div>
      <div class="tag-list">${tags.map(t=>`<span class="game-tag">${esc(t)}</span>`).join('')}</div>
      <p class="game-description">${summary?esc(summary):themed('descriptionFallback')}</p>
      <button class="text-button description-toggle" id="description-toggle" type="button" aria-expanded="false">Read more <span aria-hidden="true">↗</span></button>
      ${narrativeUrl?`<p class="catalog-note">Based on <a href="${esc(narrativeUrl)}" target="_blank" rel="noopener noreferrer">${esc(narrative.name||'Source')} contributors</a>${licenseUrl?` · <a href="${esc(licenseUrl)}" target="_blank" rel="noopener noreferrer">${esc(narrative.license||'Source license')}</a>`:''}${artworkUrl?` · <a href="${esc(artworkUrl)}" target="_blank" rel="noopener noreferrer">Artwork information</a>`:''}.</p>`:''}
      ${metadataSources.length?`<details class="catalog-note"><summary>Metadata sources</summary><ul>${metadataSources.map(url=>`<li><a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(new URL(url).hostname.replace(/^www\./,''))} ↗</a></li>`).join('')}</ul>${metadataSources.some(url=>/^https:\/\/en\.wikipedia\.org\//.test(url))?'<a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener noreferrer">Wikipedia contributors · CC BY-SA 4.0</a>':''}</details>`:''}
      <div class="section-heading"><h2>Similar Games</h2>${themed('popularFirst',{},'span','id="recommendation-caption"')}</div>
      ${themed('distanceNote',{},'p','class="map-distance-note"')}
      <div id="recommendations-list" class="recommendations-list"></div>
      <button class="more-matches" id="more-matches" type="button" aria-expanded="false" aria-controls="recommendations-list" hidden>${themed('moreMatches')}</button>
      <section id="franchise-section"><div class="section-heading"><h2>${themed('relatedHeading')}</h2></div><div id="franchise-list"></div></section>
      ${!reviews&&game.audience?.source?`<p class="catalog-note" title="${esc(game.audience.definition||'An audience proxy from the available catalog metadata; not sales or player counts.')}">Popularity is estimated from ${esc(game.audience.source==='wikidata-sitelinks'?'cross-language coverage':game.audience.source)}. ${!game.steamId&&qualitySource.status!=='ready'&&specificTags.size<4?'Gameplay metadata is limited.':''}</p>`:''}
      <div class="detail-footer">${directSteamListing?`<a href="https://store.steampowered.com/app/${Number(game.steamId)}/" target="_blank" rel="noopener noreferrer">View on Steam <span aria-hidden="true">↗</span></a>`:informationUrl?`<a href="${esc(informationUrl)}" target="_blank" rel="noopener noreferrer">Game information <span aria-hidden="true">↗</span></a>`:''}<button type="button" id="focus-game">${themed('centerGame')} <span aria-hidden="true">⌖</span></button></div>
    </div>`;
  attachImageFallbacks($('detail-content'));
  for(const button of $('detail-content').querySelectorAll('[data-edition-id]')){
    const id=button.dataset.editionId;
    if(id===editionId){
      if(focusEdition&&document.activeElement===document.body)button.focus();
      continue;
    }
    button.addEventListener('click',()=>selectGame({id,name:title},{focusEdition:document.activeElement===button}));
  }
  $('description-toggle')?.addEventListener('click',e=>{const desc=$('detail-content').querySelector('.game-description');const expanded=desc.classList.toggle('is-expanded');e.currentTarget.innerHTML=expanded?'Read less <span aria-hidden="true">↙</span>':'Read more <span aria-hidden="true">↗</span>';e.currentTarget.setAttribute('aria-expanded',String(expanded));});
  $('focus-game')?.addEventListener('click',()=>map.focusGame(game.id));
  $('more-matches')?.addEventListener('click',()=>{
    state.showMore=!state.showMore;
    renderRecommendations();
    if($('recommendations-list')?.getAttribute('aria-busy')!=='true'&&state.showMore&&state.recommendations.length<Math.min(20,state.recommendationCount))updateRecommendations({expanding:true});
  });
  renderFranchise();updateRecommendations();
  if(focus)map.focusGame(game.id);
  syncDetailPanel();
  if($('mobile-detail-toggle'))$('mobile-detail-toggle').textContent=title;
  try{history.replaceState(null,'',`${location.pathname}${location.search}#${encodeURIComponent(game.id)}`);}catch{}
  if(announce&&$('map-announcement'))setCopy($('map-announcement'),'selectionOpened',{name:title});
}
async function updateRecommendations({expanding=false}={}){
  if(!state.selected||!state.games.length)return;
  const request=++recommendationRequest,selectedId=state.selected.id;
  recommendationController?.abort();
  const list=$('recommendations-list'),indicator=$('recommendation-progress'),status=$('recommendation-progress-text');
  const caption=$('recommendation-caption');
  const current=()=>request===recommendationRequest&&selectedId===state.selected?.id;
  if(indicator)indicator.hidden=true;
  if(!Object.values(state.weights).some(v=>v>0)){
    list?.removeAttribute('aria-busy');
    state.recommendations=[];state.recommendationCount=0;renderRecommendations();map.setSelection(state.selected,[]);
    return;
  }
  recommendationController=new AbortController();
  $('recommendation-error')?.remove();
  list?.setAttribute('aria-busy','true');
  setCopy(caption,'matchesLoading');
  if(indicator)indicator.dataset.phase='preparing';
  if(status)status.textContent='';
  let progressText='Finding similar games…';
  const showProgress=setTimeout(()=>{
    if(!current()||!indicator)return;
    indicator.hidden=false;
    if(status)status.textContent=progressText;
  },140);
  let mapUpdated=false;
  const onProgress=progress=>{
    if(!current())return;
    if(indicator)indicator.dataset.phase=progress.phase;
    if(progress.phase==='comparing')progressText='Comparing games…';
    if(progress.phase==='matched')progressText='Matches found. Loading cards…';
    if(progress.phase==='cards')progressText=`Loaded ${progress.loaded} of ${progress.total} match cards…`;
    if(status&&!indicator?.hidden)status.textContent=progressText;
    if(progress.phase==='matched'){
      map.setSelection(state.selected,progress.matchIds.map(id=>({id})));
      mapUpdated=true;
    }
  };
  try{
    const result=await catalogRequest('recommendations',{
      id:selectedId,weights:state.weights,popularityWeight:state.popularityWeight,filters:state.filters,limit:24,
    },{signal:recommendationController.signal,cardLimit:state.showMore?20:6,onProgress});
    if(!current())return;
    state.recommendations=(result.results||[]).map(r=>({...r,game:hydrate(r.game,true)}));
    state.recommendationCount=result.matchIds?.length??state.recommendations.length;
    list?.removeAttribute('aria-busy');
    renderRecommendations();
    if(!mapUpdated)map.setSelection(state.selected,result.matchIds?.map(id=>({id}))??state.recommendations);
    if(state.showMore&&state.recommendations.length<Math.min(20,state.recommendationCount))updateRecommendations({expanding:true});
  }catch(error){
    if(error.name==='AbortError'||!current())return;
    if(!expanding){
      state.recommendations=[];state.recommendationCount=0;
      map.setSelection(state.selected,[]);syncMapNeighborMatches();
      if(list)list.innerHTML='';
      if($('more-matches'))$('more-matches').hidden=true;
    }
    const message=document.createElement('div');
    message.id='recommendation-error';
    message.innerHTML=`<p class="empty-state">${themed('matchesFailure')} <button class="text-button" id="retry-recommendations">Try again</button></p>`;
    list?.appendChild(message);
    $('retry-recommendations')?.addEventListener('click',()=>updateRecommendations({expanding}));
    setCopy(caption,'matchesUnavailable');
  }finally{
    clearTimeout(showProgress);
    if(current()){
      list?.removeAttribute('aria-busy');
      if(indicator)indicator.hidden=true;
    }
  }
}
function renderRecommendations(){
  syncMapNeighborMatches();
  const list=$('recommendations-list');if(!list)return;
  const shown=state.recommendations.slice(0,state.showMore?20:6);
  list.innerHTML=shown.length?shown.map((r,i)=>{
    const description=r.game.discoveryDescription;
    return `<button type="button" class="recommendation-card" data-game-id="${esc(r.game.id)}" aria-label="${esc(copy('exploreGame',{name:r.game.name}))}" data-theme-label="exploreGame" data-theme-values="${esc(JSON.stringify({name:r.game.name}))}" aria-describedby="match-description-${i}"><span class="recommendation-art">${cover(r.game)}</span><span class="recommendation-copy"><span class="recommendation-name">${esc(r.game.name)}</span><span class="recommendation-reason${description?' recommendation-description':''}" id="match-description-${i}">${esc(description || describeSimilarity(r.reasons,i))}</span></span><span class="recommendation-rank">${String(i+1).padStart(2,'0')}</span></button>`;
  }).join(''):`<p class="empty-state">${themed(Object.values(state.weights).some(v=>v>0)?'noMatches':'noFactors')}</p>`;
  list.querySelectorAll('[data-game-id]').forEach(b=>b.addEventListener('click',()=>selectGame(gameById.get(b.dataset.gameId))));
  attachImageFallbacks(list);
  const more=$('more-matches');
  if(more){
    more.hidden=!shown.length||state.recommendationCount<=6;
    more.setAttribute('aria-expanded',String(state.showMore));
    more.innerHTML=themed(state.showMore?'fewerMatches':'moreMatches');
  }
  if(list.getAttribute('aria-busy')!=='true')setCopy($('recommendation-caption'),state.popularityWeight>=.3?'popularFirst':'similarityFirst');
}
function renderFranchise(){const f=getFranchise(state.selected);const related=state.related||[];const section=$('franchise-section');if(!related.length){if(section)section.hidden=true;return;}if(section)section.hidden=false;$('franchise-list').innerHTML=related.map(g=>`<button class="franchise-card" type="button" data-game-id="${esc(g.id)}">${cover(g)}<span><strong>${esc(g.name)}</strong><small>${g.year || ''} · ${esc(f)}</small></span><span aria-hidden="true">↗</span></button>`).join('');$('franchise-list').querySelectorAll('[data-game-id]').forEach(b=>b.addEventListener('click',()=>selectGame(state.games.find(g=>g.id===b.dataset.gameId))));attachImageFallbacks($('franchise-list'));}

function dismissSearchResults(){
  const input=$('search-input');
  $('search-results').hidden=true;
  input.setAttribute('aria-expanded','false');
  input.removeAttribute('aria-activedescendant');
}
function search(query){
  const q=query.trim();const request=++searchRequest;searchIndex=-1;$('search-input').removeAttribute('aria-activedescendant');clearTimeout(searchTimer);searchController?.abort();searchResults=[];
  if(!q){dismissSearchResults();return;}
  const root=$('search-results');root.hidden=false;root.innerHTML=themed('searchLoading',{},'p','class="empty-state"');$('search-input').setAttribute('aria-expanded','true');
  searchTimer=setTimeout(async()=>{
    searchController=new AbortController();
    try{
      const result=await catalogRequest('search',q,7,{signal:searchController.signal});if(request!==searchRequest)return;
      searchResults=(result.games||[]).map(g=>g.editionGroup?g:hydrate(g));
      root.innerHTML=searchResults.length?themed('searchCount',{count:searchResults.length},'div','class="search-heading"')+searchResults.map((g,i)=>{
        const subtitle=g.editionGroup?g.editionGroup.members.map(({label})=>label).join(' · '):[g.year,g.genres?.[0]].filter(Boolean).join(' · ');
        return `<button type="button" class="search-result" role="option" id="search-option-${i}" aria-selected="false" data-result-index="${i}">${cover(g)}<span><strong>${esc(g.name)}</strong><small>${esc(subtitle)}</small></span><span aria-hidden="true">↗</span></button>`;
      }).join(''):themed('searchEmpty',{},'p','class="empty-state"');
      root.querySelectorAll('[data-result-index]').forEach(b=>b.addEventListener('click',()=>chooseSearch(Number(b.dataset.resultIndex))));attachImageFallbacks(root);
    }catch(error){if(error.name!=='AbortError'&&request===searchRequest)root.innerHTML=themed('searchFailure',{},'p','class="empty-state"');}
  },140);
}
function chooseSearch(index){
  const game=searchResults[index];
  if(!game)return;
  if(innerWidth<1000)setPanel('refine',false);
  selectGame(game.editionId?{...game,id:game.editionId}:game);
  const input=$('search-input');
  input.value='';
  search(input.value);
  input.blur();
  input.dispatchEvent?.(new Event('game-chosen'));
}
function finishOpening(layout){
  if(!openingPending)return;
  openingPending=false;
  clearTimeout(openingTimer);
  map.startEntrance(layout);
  if(openingSelectionId&&openingSelectionId===state.selected?.id&&map.viewMode!=='manual')map.focusGame(openingSelectionId);
  openingSelectionId=null;
  document.body.classList.add('is-loaded');
  syncProjectionControls();
  $('map-loading')?.remove();
}
function applyLayout(layout){
  if(openingPending)finishOpening(layout);
  else map.setPositions(layout??baseLayout);
}
function requestLayout(){state.layoutRequest++;clearTimeout(layoutTimer);layoutTimer=setTimeout(()=>runLayout(),300);}
async function runLayout(){
  if(!state.games.length){finishOpening();return;}
  const requestId=++state.layoutRequest;
  const weights={...state.weights},key=weightKey(weights);
  try{
    worker?.postMessage({type:'cancel'});
    if(!Object.values(weights).some(v=>v>0)){finishOpening();setStatus('mapNoFactors');return;}
    if(key===weightKey(DEFAULT_WEIGHTS)){applyLayout();setStatus('mapReady');return;}
    if(layoutCache.has(key)){applyLayout({coordinates:layoutCache.get(key)});setStatus('mapReady');return;}
    setStatus('mapReshaping',true);
    if(!worker){
      worker=new Worker('./dynamic-layout-worker.js?v=4',{type:'module'});
      const initializingWorker=worker;
      layoutReady=new Promise((resolve,reject)=>{
        worker.onmessage=({data})=>{
          if(worker!==initializingWorker)return;
          if(data.type==='ready'){resolve();return;}
          if(data.type==='error'&&!data.requestId){reject(Error(data.message));worker.terminate();worker=null;layoutReady=null;return;}
          if(data.requestId!==state.layoutRequest)return;
          if(data.type==='error'){finishOpening();setStatus('mapUnavailable');toastCopy('mapRetryReload');return;}
          if(data.type==='progress'){setStatus('mapReshaping',true,Math.round(data.progress*100));return;}
          if(data.type==='layout'){
            const coordinates=Array.isArray(data.coordinates)?new Float32Array(data.coordinates):data.coordinates;
            if(!(coordinates instanceof Float32Array)||coordinates.length!==state.games.length*2||!coordinates.every(Number.isFinite)){finishOpening();setStatus('mapUnavailable');return;}
            layoutCache.set(weightKey(data.weights||state.weights),coordinates);while(layoutCache.size>5)layoutCache.delete(layoutCache.keys().next().value);
            applyLayout({coordinates});setStatus('mapReady');
          }
        };
        worker.onerror=()=>{
          if(worker!==initializingWorker)return;
          reject(Error('Map worker unavailable'));
          worker.terminate();worker=null;layoutReady=null;
          finishOpening();setStatus('mapUnavailable');
        };
      });
      worker.postMessage({type:'init',url:`./data/dynamic-layout.json?v=${encodeURIComponent(state.catalog.version)}`,ids:state.games.map(g=>g.id)});
    }
    await layoutReady;if(requestId!==state.layoutRequest)return;
    worker.postMessage({type:'layout',weights,requestId});
  }catch(error){if(requestId!==state.layoutRequest)return;console.error(error);finishOpening();setStatus('mapUnavailable');toastCopy('mapRetryAdjust');}
}
function resetAll(){state.weights={...DEFAULT_WEIGHTS};state.preset='balanced';state.popularityWeight=DEFAULT_POPULARITY_WEIGHT;state.filters={platform:'all',minRating:0,minYear:0};for(const id of ['platform-filter','reception-filter','year-filter'])if($(id))$(id).value=id==='platform-filter'?'all':'0';syncControls();filtersChanged();savePreferences();map.setPopularityWeight(DEFAULT_POPULARITY_WEIGHT);requestLayout();toastCopy('resetToast');}

async function initialize(){
  applyTheme(state.theme);syncControls();
  const status=document.createElement('div');status.id='layout-status';status.className='layout-status';status.setAttribute('role','status');$('map-stage').appendChild(status);
  const mobileToggle=document.createElement('button');mobileToggle.id='mobile-detail-toggle';mobileToggle.className='mobile-detail-toggle';mobileToggle.type='button';mobileToggle.hidden=true;mobileToggle.textContent='Selected game';mobileToggle.setAttribute('aria-label','Expand or collapse selected game details');(document.querySelector('.map-navigation')||$('map-stage')).appendChild(mobileToggle);
  // Plain opens on the whole map; the refine panel is one click away.
  setPanel('refine',innerWidth>1100&&state.theme!=='plain');
  const legend=document.querySelector('.category-list');
  if(legend){
    legend.innerHTML=MAP_CATEGORIES.map((label,i)=>`<button type="button" data-category="${i}" aria-label="Zoom to ${esc(label)}"><i style="--legend-color:var(--map-cluster-${i})" aria-hidden="true"></i>${esc(label)}</button>`).join('');
    for(const button of legend.querySelectorAll('[data-category]'))button.addEventListener('click',()=>{
      const index=Number(button.dataset.category);
      if(!map?.focusCategory(index)){toastCopy('categoryEmpty');return;}
      if($('map-announcement'))setCopy($('map-announcement'),'categoryFocused',{category:MAP_CATEGORIES[index]});
    });
  }
  document.querySelector('.category-legend')?.addEventListener('toggle',event=>{
    if(event.currentTarget.open&&innerWidth<=1000&&$('theme-panel')?.hidden===false)setPanel('theme',false);
    if(map)map.needsDraw=true;
  });
  const neighborZoom=$('map-neighbor-zoom');
  map=new GameMap($('map-canvas'),{
    onSelect:game=>{if(!$('walkthrough-dialog')?.open)selectGame(game);},
    onNeighbors:renderMapNeighbors,
    onLayoutAnimation:animating=>{if(neighborZoom)neighborZoom.disabled=animating;},
    onProjectionChange:syncProjectionControls,
    onProjectionSettled:finishThemeSwitch,
    onCamera:camera=>{if($('zoom-value'))$('zoom-value').textContent=`${Math.round(camera.zoom*100)}%`;},
  });
  installSkywriting(document.querySelector('.brand-symbol'), (symbol, drawing) => playSkywriting(symbol, drawing, map));
  $('map-neighbors')?.addEventListener('toggle',event=>{
    if(!event.currentTarget.open)map.setNeighborPreview(null);
    positionMapNeighbors();
    map.needsDraw=true;
  });
  neighborZoom?.addEventListener('click',()=>map.focusNeighbors());
  if(typeof ResizeObserver==='function'){
    const stage=$('map-stage'),navigation=document.querySelector('.map-navigation');
    const observer=new ResizeObserver(entries=>{
      if(navigation&&entries.some(({target})=>target===stage||target===navigation)){
        const clearance=Math.ceil(stage.getBoundingClientRect().bottom-navigation.getBoundingClientRect().top)+10;
        document.body.style.setProperty('--atlas-navigation-clearance',`${clearance}px`);
      }
      positionMapNeighbors();
    });
    for(const element of [stage,$('refine-panel'),$('detail-panel'),$('theme-panel'),navigation,document.querySelector('.app-header')]){
      if(element)observer.observe(element);
    }
  }
  syncProjectionControls();
  $('map-canvas').tabIndex=0;
  const projection=$('map-projection');
  for(const button of projection?.querySelectorAll('[data-map-projection]')??[]){
    button.addEventListener('click',()=>{
      if(projection.hidden||!PROJECTION_THEMES.has(state.theme))return;
      const mode=button.dataset.mapProjection;
      if(state.theme==='plain'){
        map.setProjection(mode);
        return;
      }
      if(themeFade)themeFade.next=null;
      if(pendingTheme){
        pendingTheme=null;
        atlasProjection=mode;
        resumeAtlasProjection();
        return;
      }
      if(map.setProjection(mode)||map.projectionMode===mode)atlasProjection=mode;
    });
  }
  for(const theme of document.querySelectorAll('[data-theme-choice]'))theme.addEventListener('click',()=>applyTheme(theme.dataset.themeChoice,true));
  $('refine-toggle')?.addEventListener('click',()=>setPanel('refine'));
  $('themes-toggle')?.addEventListener('click',()=>setPanel('theme'));
  $('close-refine')?.addEventListener('click',()=>setPanel('refine',false));
  $('close-themes')?.addEventListener('click',()=>setPanel('theme',false));
  $('zoom-in')?.addEventListener('click',()=>map.zoom(1.4));$('zoom-out')?.addEventListener('click',()=>map.zoom(1/1.4));$('reset-view')?.addEventListener('click',()=>map.resetView(true,true));
  $('reset-filters')?.addEventListener('click',resetAll);
  for(const input of document.querySelectorAll('[data-weight]'))input.addEventListener('input',()=>{state.weights[input.dataset.weight]=Number(input.value);state.preset='custom';syncControls();clearTimeout(rankingTimer);rankingTimer=setTimeout(updateRecommendations,60);savePreferences();requestLayout();});
  $('popularity-weight')?.addEventListener('input',e=>{state.popularityWeight=Number(e.target.value)/100;syncControls();map.setPopularityWeight(state.popularityWeight);clearTimeout(rankingTimer);rankingTimer=setTimeout(updateRecommendations,60);savePreferences();});
  for(const button of document.querySelectorAll('[data-preset]'))button.addEventListener('click',()=>{state.preset=button.dataset.preset;state.weights={...DEFAULT_WEIGHTS,...PRESETS[state.preset]};syncControls();updateRecommendations();savePreferences();requestLayout();});
  for(const id of ['platform-filter','reception-filter','year-filter'])$(id)?.addEventListener('change',filtersChanged);
  $('shuffle-button')?.addEventListener('click',()=>{
    const matching=state.games.filter(game=>matchesFilters(game,state.filters));
    const popular=matching.filter(game=>game.popularity>.45);
    const pool=popular.length?popular:matching;
    if(!pool.length)return;
    const game=pool[Math.floor(Math.random()*pool.length)];
    selectGame(game);
    toastCopy('shuffleToast',{name:game.name});
  });
  const searchInput=$('search-input');
  const searchList=$('search-results');
  searchInput.addEventListener('input',()=>search(searchInput.value));
  searchInput.addEventListener('keydown',event=>{
    if(event.key==='Escape'){
      dismissSearchResults();
      searchInput.blur();
      return;
    }
    if(searchList.hidden||!searchInput.value.trim()||!searchResults.length)return;
    if(event.key==='ArrowDown'||event.key==='ArrowUp'){
      event.preventDefault();
      const direction=event.key==='ArrowDown'?1:-1;
      searchIndex=searchIndex<0
        ? (direction===1?0:searchResults.length-1)
        : (searchIndex+direction+searchResults.length)%searchResults.length;
      searchList.querySelectorAll('[data-result-index]').forEach((button,index)=>{
        const active=index===searchIndex;
        button.classList.toggle('is-active',active);
        button.setAttribute('aria-selected',String(active));
      });
      searchInput.setAttribute('aria-activedescendant',`search-option-${searchIndex}`);
    }
    if(event.key==='Enter'){
      event.preventDefault();
      chooseSearch(searchIndex<0?0:searchIndex);
    }
  });
  document.addEventListener('click',event=>{
    if(!event.target.closest('.search-wrap')&&!event.target.closest('.search-container')&&!event.target.closest('#search-results')&&event.target!==searchInput)dismissSearchResults();
  });
  document.addEventListener('keydown',e=>{
    if($('walkthrough-dialog')?.open||$('sources-dialog')?.open||$('updates-dialog')?.open)return;
    if((e.key==='k'&&(e.ctrlKey||e.metaKey))||(e.key==='/'&&!['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName))){e.preventDefault();$('search-input').focus();}
    if(e.key==='Escape'){setPanel('theme',false);if(innerWidth<1000)setPanel('refine',false);}
  });
  $('sources-button')?.addEventListener('click',()=>{$('sources-dialog')?.showModal();});
  $('close-sources')?.addEventListener('click',()=>$('sources-dialog')?.close());
  $('sources-dialog')?.addEventListener('click',e=>{if(e.target===$('sources-dialog'))$('sources-dialog').close();});
  installUpdates(id=>{
    const game=gameById.get(id);
    if(game)selectGame(game);
    else if(state.games.length)notifyCatalogUpdate();
    else history.replaceState(null,'',`#${encodeURIComponent(id)}`); // Read once the map loads.
  });
  $('mobile-detail-toggle')?.addEventListener('click',()=>{const expanded=$('detail-panel')?.classList.toggle('is-expanded');$('mobile-detail-toggle').setAttribute('aria-expanded',String(expanded));});
  $('close-detail')?.addEventListener('click',clearSelection);
  setStatus('mapLoading',true);
  try{
    state.catalog=await readJson('./runtime-manifest.json',{cache:'no-cache'});
    catalogClient=new CatalogClient(state.catalog);
    addEventListener('pagehide',event=>{if(!event.persisted)catalogClient.dispose();});
    const [index,coordinates]=await Promise.all([
      readJson(state.catalog.indexUrl),
      fetch(state.catalog.mapUrl).then(r=>{if(!r.ok)throw Error('Map coordinates unavailable');return r.arrayBuffer();}),
    ]);
    state.games=index.rows.map(row=>{const game=Object.fromEntries(index.columns.map((key,i)=>[key,row[i]]));if(!game.cover&&game.steamId)game.cover=`https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/${game.steamId}/header.jpg`;gameById.set(game.id,game);return game;});
    baseCoordinates=new Float32Array(coordinates);
    if(state.games.length!==state.catalog.count||baseCoordinates.length!==state.games.length*2||!baseCoordinates.every(Number.isFinite))throw Error('The map and catalog versions do not match. Please reload.');
    baseLayout={positions:positionsFor(baseCoordinates),regions:state.catalog.regions||[],registeredBackgrounds:state.catalog.registeredBackgrounds};
    map.setData(state.games,baseLayout,{opening:true});
    if(state.filters.platform!=='all'||state.filters.minRating>0||state.filters.minYear>0)map.setFilter(g=>matchesFilters(g,state.filters));
    map.setPopularityWeight(state.popularityWeight);renderCounts();
    let requestedId='';try{requestedId=decodeURIComponent(location.hash.slice(1));}catch{}
    const initial=gameById.get(requestedId);
    if(initial){
      openingSelectionId=initial.id;
      selectGame(initial,{focus:false,announce:false});
    }
    clearTimeout(layoutTimer);
    openingPending=true;
    if(weightKey(state.weights)===weightKey(DEFAULT_WEIGHTS)){finishOpening();setStatus('mapReady');}
    else{openingTimer=setTimeout(finishOpening,2500);void runLayout();}
  }catch(error){console.error(error);setStatus('catalogUnavailable');const loading=$('map-loading');if(loading){loading.style.pointerEvents='auto';loading.innerHTML=themed('loadingFailureTitle',{},'strong')+'<p>Please reload to try again.</p><button type="button" onclick="location.reload()">Reload map</button>';}toastCopy('catalogFailure');}
}
initialize();
