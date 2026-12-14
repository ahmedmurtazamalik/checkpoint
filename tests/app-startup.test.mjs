import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import vm from 'node:vm';
import {DEFAULT_WEIGHTS,DEFAULT_POPULARITY_WEIGHT,PRESETS,matchesFilters,getFranchise} from '../dist/similarity.js';
import {MAP_CATEGORIES} from '../dist/map-engine.js';
import {THEME_COPY,themeText} from '../dist/theme-copy.js';
import {describeSimilarity} from '../dist/recommendation-explanations.js';

const source=(await fs.readFile(new URL('../dist/app.js',import.meta.url),'utf8')).replace(/^import .*;\n/gm,'').replace(/\ninitialize\(\);\s*$/,'');
const html=await fs.readFile(new URL('../dist/index.html',import.meta.url),'utf8');
assert.match(html,/<aside\b[^>]*id="detail-panel"[^>]*\bhidden\b/,'The unselected detail card must be hidden before JavaScript loads');
assert(!html.match(/<aside\b[^>]*id="detail-panel"[^>]*>[\s\S]*?Hollow Knight[\s\S]*?<\/aside>/),'The detail card must not briefly display a hard-coded starting game');
assert.match(html,/<button\b[^>]*id="close-detail"[^>]*aria-label="Close selected game"/,'A selected game must have an accessible close button');
assert(html.indexOf('id="close-detail"')<html.indexOf('id="detail-content"'),'The close button must remain available while game details load');

async function startup(hash,{pathname='/',search='',savedPreferences=null,viewportWidth=1400,expectPendingOpening=false}={}){
  const elements=new Map(),nodes=new Set(),details=[],detailRequests=[],recommendationRequests=[],historyUpdates=[],errors=[],workers=[];
  const timeouts=new Map();
  let nextTimeout=0;
  async function flushTimeouts(){
    for(const [id,callback] of timeouts){
      timeouts.delete(id);
      await callback();
    }
  }
  const decode=value=>value.replace(/&quot;/g,'\"').replace(/&#39;/g,"'").replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&');
  const dataKey=name=>name.slice(5).replace(/-([a-z])/g,(_,letter)=>letter.toUpperCase());
  const matches=(node,selector)=>{
    if(selector.startsWith('.'))return node.classList.contains(selector.slice(1));
    const attribute=selector.match(/^\[([^=\]]+)(?:="([^"]*)")?\]$/);
    if(attribute){const value=attribute[1].startsWith('data-')?node.dataset[dataKey(attribute[1])]:node.getAttribute(attribute[1]);return value!==undefined&&(attribute[2]===undefined||value===attribute[2]);}
    return node.tagName===selector.toUpperCase();
  };
  function detach(node){nodes.delete(node);if(node.id&&elements.get(node.id)===node)elements.delete(node.id);for(const child of node.children)detach(child);}
  function parseMarkup(root,markup){
    for(const child of root.children)detach(child);root.children=[];
    const stack=[root];
    for(const token of markup.matchAll(/<\/?([a-z][a-z\d-]*)\b([^>]*)>|([^<]+)/gi)){
      if(token[3]!==undefined){const value=decode(token[3]);for(const node of stack)node._text+=value;continue;}
      if(token[0].startsWith('</')){if(stack.length>1)stack.pop();continue;}
      const node=element();node.tagName=token[1].toUpperCase();
      for(const attribute of token[2].matchAll(/([\w-]+)(?:="([^"]*)"|='([^']*)')?/g))node.setAttribute(attribute[1],decode(attribute[2]??attribute[3]??''));
      stack.at(-1).appendChild(node);
      if(!/^(?:area|base|br|col|embed|hr|img|input|link|meta|param|source|track|wbr)$/i.test(token[1])&&!token[0].endsWith('/>'))stack.push(node);
    }
  }
  function element(id=''){
    const classes=new Set(),listeners=new Map(),attributes=new Map();
    const node={id,tagName:'DIV',hidden:false,style:{setProperty(){}},dataset:{},children:[],value:'',_text:'',_html:'',
      get textContent(){return this._text;},set textContent(value){for(const child of this.children)detach(child);this.children=[];this._text=String(value);this._html='';},
      get innerHTML(){return this._html;},set innerHTML(value){this._html=String(value);this._text='';parseMarkup(this,this._html);},
      get className(){return [...classes].join(' ');},set className(value){classes.clear();for(const name of String(value).split(/\s+/).filter(Boolean))classes.add(name);},
      classList:{add(...names){for(const name of names)classes.add(name);},remove(...names){for(const name of names)classes.delete(name);},contains:name=>classes.has(name),toggle(name,force){const next=force??!classes.has(name);if(next)classes.add(name);else classes.delete(name);return next;}},
      setAttribute(name,value){value=String(value);attributes.set(name,value);if(name==='id'){this.id=value;elements.set(value,this);}if(name==='class')this.className=value;if(name.startsWith('data-'))this.dataset[dataKey(name)]=value;if(name==='hidden')this.hidden=true;if(name==='value')this.value=value;},getAttribute:name=>attributes.get(name),removeAttribute(name){attributes.delete(name);},addEventListener(type,handler){listeners.set(type,handler);},
      dispatch(type,event={}){listeners.get(type)?.({target:this,currentTarget:this,preventDefault(){},...event});},
      click(){this.dispatch('click');},focus(){document.activeElement=this;},blur(){if(document.activeElement===this)document.activeElement=document.body;},
      querySelectorAll(selector){const descendants=[];function visit(parent){for(const child of parent.children){if(matches(child,selector))descendants.push(child);visit(child);}}visit(this);return descendants;},querySelector(selector){return this.querySelectorAll(selector)[0]||null;},remove(){detach(this);},
      appendChild(child){child.parentElement=this;this.children.push(child);if(child.id)elements.set(child.id,child);},insertBefore(child){this.appendChild(child);}};
    nodes.add(node);if(id)elements.set(id,node);return node;
  }
  const legend=element(),categoryMenu=element();categoryMenu.open=true;
  let legendHtml='',categoryButtons=[];
  Object.defineProperty(legend,'innerHTML',{get:()=>legendHtml,set(value){
    legendHtml=value;
    categoryButtons=[...value.matchAll(/<button\b([^>]*)>[\s\S]*?<\/button>/g)].flatMap(([,attributes])=>{
      const category=attributes.match(/\bdata-category="([^"]+)"/);if(!category)return [];
      const button=element();button.dataset.category=category[1];button.type=attributes.match(/\btype="([^"]+)"/)?.[1];return [button];
    });
  }});
  legend.querySelectorAll=selector=>selector==='[data-category]'?categoryButtons:[];
  const document={getElementById:id=>elements.get(id)||null,querySelectorAll:selector=>[...nodes].filter(node=>matches(node,selector)),querySelector:selector=>selector==='.category-list'?legend:selector==='.category-legend'?categoryMenu:[...nodes].find(node=>matches(node,selector))||null,createElement:()=>element(),addEventListener(){},body:element()};
  // Parse the actual markup so copy annotations and new controls are exercised without a browser.
  const page=element();page.innerHTML=html;
  for(const id of ['map-stage','map-canvas','detail-panel','close-detail','detail-content','search-input','search-results','refine-panel','refine-toggle','theme-panel','sources-dialog','map-loading','map-announcement'])if(!elements.has(id))element(id);
  elements.get('detail-panel').hidden=true;
  const games=[['steam:367520','Hollow Knight',['Windows'],.92],['custom:space game','Another Game',['Dreamcast'],.24]];
  const manifest={version:'test',count:games.length,indexUrl:'index',mapUrl:'map',metaUrl:'meta'};
  class MockMap{
    constructor(_canvas,{onLayoutAnimation}){this.onLayoutAnimation=onLayoutAnimation;this.selectedId=null;this.recommendations=[];this.gameFocusCalls=[];this.categoryFocusCalls=[];this.categoryFocusSuccess=true;this.zoomConstraints=0;this.camera={x:0,y:0,zoom:1};this.openings=[];this.layouts=[];}
    setData(games,_layout,{opening}={}){this.games=games;this.overview=true;this.openingOnData=opening;}
    startEntrance(layout){this.openings.push({layout,selectedId:this.selectedId});}
    setPositions(layout){this.layouts.push(layout);}
    setFilter(){}setPopularityWeight(){}updateTheme(){}
    setSelection(game,recommendations=[]){this.selectedId=game?.id??null;this.recommendations=recommendations;}
    constrainZoom(){this.zoomConstraints++;}
    focusGame(id){this.gameFocusCalls.push(id);this.camera={x:150,y:250,zoom:4};this.overview=false;}
    focusCategory(index){this.categoryFocusCalls.push(index);if(this.categoryFocusSuccess)this.overview=false;return this.categoryFocusSuccess;}
  }
  class MockCatalog{
    game(id,{signal}){details.push(id);return new Promise((resolve,reject)=>detailRequests.push({id,signal,resolve,reject}));}
    recommendations(options,{signal}){return new Promise((resolve,reject)=>recommendationRequests.push({options,signal,resolve,reject}));}
    async search(query){return {games:games.filter(([,name])=>name.toLowerCase().includes(query.toLowerCase())).map(([id,name])=>({id,name}))};}
  }
  class MockWorker{
    constructor(){this.messages=[];workers.push(this);}
    postMessage(message){this.messages.push(message);}
    emit(data){this.onmessage({data});}
    terminate(){}
  }
  const context={document,GameMap:MockMap,CatalogClient:MockCatalog,Worker:MockWorker,Float32Array,MAP_CATEGORIES,DEFAULT_WEIGHTS,DEFAULT_POPULARITY_WEIGHT,PRESETS,matchesFilters,getFranchise,themeText,describeSimilarity,
    localStorage:{getItem:()=>savedPreferences&&JSON.stringify(savedPreferences),setItem(){}},innerWidth:viewportWidth,requestAnimationFrame:()=>0,addEventListener(){},
    setTimeout:callback=>{const id=++nextTimeout;timeouts.set(id,callback);return id;},clearTimeout:id=>timeouts.delete(id),AbortController,
    location:{hash,pathname,search},history:{replaceState(...args){historyUpdates.push(args[2]);}},console:{error:error=>errors.push(error)},
    fetch:async url=>url==='map'?{ok:true,arrayBuffer:async()=>new Float32Array([0,0,150,250]).buffer}:
      {ok:true,json:async()=>url==='index'?{columns:['id','name','platforms','popularity'],rows:games}:url==='meta'?{}:manifest}};
  vm.runInNewContext(`${source}\nglobalThis.app={initialize,selectGame,updateRecommendations,applyTheme,copy,setCopy,themed,refreshThemeCopy,renderRecommendations,search,state,get map(){return map;}};`,context,{filename:'app.js'});
  await context.app.initialize();
  assert.equal(errors.length,0,'Startup must not fail on empty, unknown, or malformed link fragments');
  assert.equal(document.body.classList.contains('is-loaded'),!expectPendingOpening,'The overview must finish loading when an opening layout is available');
  return {...context.app,document,elements,details,detailRequests,recommendationRequests,historyUpdates,legend,categoryMenu,categoryButtons,flushTimeouts,workers};
}

{
  const app=await startup('');
  const zoom=app.elements.get('map-neighbor-zoom');
  app.map.onLayoutAnimation(true);
  assert.equal(zoom.disabled,true,'Neighbor zoom is unavailable while map positions change');
  app.map.onLayoutAnimation(false);
  assert.equal(zoom.disabled,false,'Neighbor zoom returns once the map settles');
}

for(const hash of ['','#unknown-game','#%E0%A4%A']){
  const app=await startup(hash);
  assert.equal(app.map.openingOnData,true,'Startup must wait to show the games until their opening layout is available');
  assert.deepEqual(app.map.openings,[{layout:undefined,selectedId:null}],'Balanced startup must animate once to the published layout');
  assert.equal(app.state.selected,null,'Opening the atlas without a valid game link must leave every game unselected');
  assert.equal(app.map.selectedId,null);assert(app.map.overview);
  assert(app.elements.get('detail-panel').hidden&&app.elements.get('mobile-detail-toggle').hidden,'Unselected startup must leave both desktop and mobile details hidden');
  assert.equal(app.details.length,0,'The overview must not fetch any game details');
  assert.equal(app.historyUpdates.length,0,'Overview startup must not turn its URL into a game deep link');
}

{
  const app=await startup('');
  const searchInput=app.elements.get('search-input');
  const searchResults=app.elements.get('search-results');
  searchInput.focus();
  searchInput.value='Hollow';
  searchInput.dispatch('input');
  await app.flushTimeouts();
  searchInput.dispatch('keydown',{key:'ArrowDown'});
  assert.equal(searchInput.getAttribute('aria-activedescendant'),'search-option-0');
  searchInput.dispatch('keydown',{key:'Enter'});
  assert.equal(app.state.selected.id,'steam:367520','Enter must select a visible search result');
  assert.equal(searchInput.value,'');
  assert(searchResults.hidden);
  app.elements.get('close-detail').click();
  searchInput.focus();
  searchInput.dispatch('keydown',{key:'Enter'});
  assert.equal(app.state.selected,null,'Enter in an empty search field must not select the previous result');
  assert.deepEqual(app.details,['steam:367520']);

  searchInput.value='Another';
  searchInput.dispatch('input');
  await app.flushTimeouts();
  assert.equal(searchResults.querySelector('[data-result-index]').getAttribute('aria-selected'),'false');
  searchInput.dispatch('keydown',{key:'Escape'});
  searchInput.focus();
  searchInput.dispatch('keydown',{key:'Enter'});
  assert.equal(app.state.selected,null,'Enter must not select a result after the list is dismissed');
  assert(searchResults.hidden);
}

{
  const app=await startup('');
  const surprise=app.elements.get('shuffle-button');
  surprise.click();
  assert.equal(app.state.selected.id,'steam:367520','Surprise me must prefer popular matches when available');
  app.elements.get('close-detail').click();

  const platform=app.elements.get('platform-filter');
  platform.value='sega';
  platform.dispatch('change');
  surprise.click();
  assert.equal(app.state.selected.id,'custom:space game','Surprise me must select a matching game when all matches have lower popularity');
  assert.equal(app.elements.get('app-toast').textContent,themeText('atlas','shuffleToast',{name:'Another Game'}));
}

const linked=await startup('#custom%3Aspace%20game');
assert.equal(linked.state.selected.id,'custom:space game');
assert.deepEqual(linked.map.openings,[{layout:undefined,selectedId:'custom:space game'}],'An explicit selection must be present when the opening begins');
assert.deepEqual(linked.details,['custom:space game'],'An explicit encoded link must still load the requested game');
assert(!linked.elements.get('detail-panel').hidden&&!linked.elements.get('mobile-detail-toggle').hidden,'Explicit selection must reveal its details');

const customPreferences={weights:{...DEFAULT_WEIGHTS,combat:1}};
const customCoordinates=new Float32Array([25,50,300,500]);
async function customStartup(){
  const app=await startup('',{savedPreferences:customPreferences,expectPendingOpening:true});
  assert.equal(app.map.openings.length,0,'Saved custom weights must resolve before the one opening animation');
  const [worker]=app.workers;
  worker.emit({type:'ready'});
  await Promise.resolve();
  return {app,worker,request:worker.messages.find(message=>message.type==='layout')};
}
{
  const {app,worker,request}=await customStartup();
  worker.emit({...request,coordinates:customCoordinates});
  assert.equal(app.map.openings[0].layout.coordinates,customCoordinates,'Saved custom coordinates must be the opening destinations');
  assert.equal(app.map.layouts.length,0,'Opening to custom coordinates must not trigger a second movement');
  assert(app.document.body.classList.contains('is-loaded'));
  await app.flushTimeouts();
  assert.equal(app.map.openings.length,1,'A successful custom opening must clear the fallback timer');
}
{
  const {app,worker,request}=await customStartup();
  await app.flushTimeouts();
  assert.deepEqual(app.map.openings,[{layout:undefined,selectedId:null}],'A slow worker must give way to the published layout');
  assert(app.document.body.classList.contains('is-loaded'));
  worker.emit({...request,coordinates:customCoordinates});
  assert.equal(app.map.layouts[0].coordinates,customCoordinates,'A late result must refine the existing map');
  assert.equal(app.map.openings.length,1);
}
for(const result of [{type:'error'},{type:'layout',coordinates:new Float32Array([0,0,1,NaN])}]){
  const {app,worker,request}=await customStartup();
  worker.emit({...request,...result});
  assert.deepEqual(app.map.openings,[{layout:undefined,selectedId:null}],'An errored or malformed worker result must open the published layout');
  assert(app.document.body.classList.contains('is-loaded'));
}
{
  const weights=Object.fromEntries(Object.keys(DEFAULT_WEIGHTS).map(key=>[key,0]));
  const app=await startup('',{savedPreferences:{weights}});
  assert.deepEqual(app.map.openings,[{layout:undefined,selectedId:null}],'Turning off every factor must still open the published layout');
  assert.equal(app.workers.length,0);
}

for(const viewportWidth of [1400,390]){
  const panels=await startup('',{viewportWidth});
  const refine=panels.elements.get('refine-panel'),themes=panels.elements.get('theme-panel'),detail=panels.elements.get('detail-panel');
  if(refine.hidden)panels.elements.get('refine-toggle').click();
  panels.elements.get('themes-toggle').click();
  assert(!refine.hidden&&!themes.hidden,'Refine and Themes must stay independently open');
  panels.elements.get('refine-toggle').click();
  panels.elements.get('refine-toggle').click();
  assert(!refine.hidden&&!themes.hidden,'Opening Refine must preserve Themes');
  const selection=panels.selectGame(panels.state.games[0]);
  assert(themes.hidden&&!detail.hidden&&!refine.hidden,'Selecting a game must immediately replace Themes with details while preserving Refine');
  assert.equal(panels.elements.get('themes-toggle').getAttribute('aria-expanded'),'false');
  const camera={...panels.map.camera};
  const zoomConstraints=panels.map.zoomConstraints;
  panels.elements.get('themes-toggle').click();
  assert(!themes.hidden&&detail.hidden&&panels.elements.get('mobile-detail-toggle').hidden,'Themes and game details must never occupy the right side together');
  panels.detailRequests[0].resolve({game:panels.state.games[0],related:[]});
  await selection;
  assert(detail.hidden&&!detail.classList.contains('is-open'),'A late detail response must not reveal details over Themes');
  panels.elements.get('close-themes').click();
  assert(!detail.hidden&&!panels.elements.get('mobile-detail-toggle').hidden,'Closing Themes must restore the selected game');
  assert.equal(panels.state.selected.id,panels.state.games[0].id,'Opening Themes must preserve selection');
  assert.deepEqual(panels.map.camera,camera,'Opening and closing Themes must preserve the map camera');
  assert.equal(panels.map.zoomConstraints,zoomConstraints,'The Themes panel must not refit the map as it replaces game details');
  assert.equal(panels.detailRequests.length,1,'Restoring selected details must reuse loaded content');
  panels.elements.get('themes-toggle').click();
  await panels.selectGame(panels.state.games[0],{focus:false});
  assert(themes.hidden&&!detail.hidden&&!refine.hidden,'Cached selections must also close Themes and preserve Refine');
}
const navigating=await startup('');
assert.equal(navigating.categoryButtons.length,MAP_CATEGORIES.length,'Every category must render as a native button');
for(const [index,button] of navigating.categoryButtons.entries()){
  assert.equal(button.type,'button','Category navigation must not submit forms');
  button.click();
  assert.match(navigating.elements.get('map-announcement').textContent,new RegExp(`Zoomed to ${MAP_CATEGORIES[index]}`),'Category navigation must announce its destination');
}
assert.deepEqual(navigating.map.categoryFocusCalls,MAP_CATEGORIES.map((_,index)=>index),'All eight category buttons must route to their matching category');
assert.equal(navigating.map.selectedId,null);assert.equal(navigating.state.selected,null);
assert.equal(navigating.details.length,0,'Category navigation must not select games or fetch game details');
assert.equal(navigating.historyUpdates.length,0,'Category navigation must preserve the current game link');
assert(navigating.categoryMenu.open,'The category menu must stay open for switching destinations');
navigating.map.categoryFocusSuccess=false;
const announcement=navigating.elements.get('map-announcement').textContent;
navigating.categoryButtons[0].click();
assert.equal(navigating.elements.get('map-announcement').textContent,announcement,'An unavailable category must not announce a successful move');
assert.match(navigating.elements.get('app-toast')?.textContent||'',/no games.*filters/i,'An empty filtered category must explain why navigation did not move');

const mobileMenus=await startup('',{viewportWidth:390});
mobileMenus.elements.get('themes-toggle').click();
assert(!mobileMenus.categoryMenu.open,'Opening Themes on a phone must close the overlapping Categories menu');
mobileMenus.categoryMenu.open=true;
mobileMenus.categoryMenu.dispatch('toggle');
assert(mobileMenus.elements.get('theme-panel').hidden,'Opening Categories on a phone must close the overlapping Themes panel');

function assertClosed(app,expectedUrl){
  assert.equal(app.state.selected,null,'Closing a game must clear the selected game');
  assert.equal(app.state.recommendations.length,0,'Closing a game must clear its matches');
  assert.equal(app.state.related.length,0,'Closing a game must clear its related installments');
  assert.equal(app.state.showMore,false,'Closing a game must reset expanded matches');
  assert.equal(app.map.selectedId,null,'Closing a game must clear its map highlight');
  assert.equal(app.map.recommendations.length,0,'Closing a game must clear recommendation highlights');
  const panel=app.elements.get('detail-panel'),toggle=app.elements.get('mobile-detail-toggle');
  assert(panel.hidden&&toggle.hidden,'Closing a game must hide desktop and mobile details');
  assert(!panel.classList.contains('is-open')&&!panel.classList.contains('is-expanded'),'Closing an expanded mobile card must close it completely');
  assert.equal(toggle.getAttribute('aria-expanded'),'false','The hidden mobile toggle must no longer announce an expanded card');
  assert.equal(app.elements.get('detail-content').innerHTML,'','Closing a game must remove its detail content');
  assert.equal(app.historyUpdates.at(-1),expectedUrl,'Closing a game must clear its deep link while preserving the path and query');
  assert.equal(app.document.activeElement,app.elements.get('map-canvas'),'Closing details must return keyboard focus to the map');
}

const closingDetails=await startup('',{pathname:'/atlas',search:'?theme=frontier'});
const firstSelection=closingDetails.selectGame(closingDetails.state.games[0]);
assert(!closingDetails.elements.get('detail-panel').hidden,'Selecting a game must expose its close control before details finish loading');
const cameraBeforeClose={...closingDetails.map.camera};
closingDetails.elements.get('close-detail').click();
assertClosed(closingDetails,'/atlas?theme=frontier');
assert(closingDetails.detailRequests[0].signal.aborted,'Closing a game must cancel its pending details request');
assert.deepEqual(closingDetails.map.camera,cameraBeforeClose,'Closing a game must preserve the current map camera');
assert.equal(closingDetails.map.gameFocusCalls.length,1,'Closing a game must not recenter the map');
assert.match(closingDetails.elements.get('map-announcement').textContent,/Closed Hollow Knight/,'Closing details must announce the closed game');
// A transport can finish despite cancellation. Its stale response must not reopen the card.
closingDetails.detailRequests[0].resolve({game:closingDetails.state.games[0],related:[]});
await firstSelection;
assertClosed(closingDetails,'/atlas?theme=frontier');
assert.equal(closingDetails.recommendationRequests.length,0,'Closed details must not start a recommendation request when they arrive late');
const reselection=closingDetails.selectGame(closingDetails.state.games[0]);
assert.equal(closingDetails.state.selected.id,'steam:367520','A closed game must remain selectable again');
assert(!closingDetails.elements.get('detail-panel').hidden&&!closingDetails.elements.get('mobile-detail-toggle').hidden,'Reselection must reveal desktop and mobile details');
assert.equal(closingDetails.detailRequests.length,2,'Discarded details must not prevent a fresh selection from loading');
closingDetails.elements.get('close-detail').click();
closingDetails.detailRequests[1].reject(new Error('A late network failure'));
await reselection;
assertClosed(closingDetails,'/atlas?theme=frontier');

const closingMatches=await startup('');
const selectionWithMatches=closingMatches.selectGame(closingMatches.state.games[0]);
closingMatches.detailRequests[0].resolve({game:closingMatches.state.games[0],related:[]});
await selectionWithMatches;
assert.equal(closingMatches.recommendationRequests.length,1,'Loaded details must request similar games');
closingMatches.recommendationRequests[0].resolve({results:[{game:closingMatches.state.games[1],reasons:[]}]});
// updateRecommendations starts from renderSelectedGame, so allow its promise chain to finish.
for(let i=0;i<4;i++)await Promise.resolve();
assert.equal(closingMatches.map.recommendations.length,1,'Loaded matches must be highlighted before the close regression');
const pendingMatches=closingMatches.updateRecommendations();
closingMatches.state.showMore=true;
closingMatches.elements.get('detail-panel').classList.add('is-expanded');
const matchedCamera={...closingMatches.map.camera};
closingMatches.elements.get('close-detail').click();
assertClosed(closingMatches,'/');
assert(closingMatches.recommendationRequests[1].signal.aborted,'Closing a game must cancel pending recommendation refreshes');
assert.deepEqual(closingMatches.map.camera,matchedCamera,'Closing loaded details must preserve the map camera');
const nextSelection=closingMatches.selectGame(closingMatches.state.games[1]);
closingMatches.recommendationRequests[1].resolve({results:[{game:closingMatches.state.games[0],reasons:[]}]});
await pendingMatches;
assert.equal(closingMatches.state.selected.id,'custom:space game','A late recommendation response must not replace a later selection');
assert.equal(closingMatches.map.selectedId,'custom:space game');
assert.equal(closingMatches.state.recommendations.length,0,'A closed game’s late matches must not attach to the next selection');
assert.equal(closingMatches.map.recommendations.length,0,'A closed game’s late matches must not restore map highlights');
closingMatches.elements.get('close-detail').click();
closingMatches.detailRequests[1].resolve({game:closingMatches.state.games[1],related:[]});
await nextSelection;
assertClosed(closingMatches,'/');
// Missing or mismatched entries would silently fall back to the wrong voice during a theme switch.
const themeNames=['atlas','night-city','frontier','wasteland','elden-ring','sheikah','skyrim','hallownest'];
assert.deepEqual(Object.keys(THEME_COPY).sort(),[...themeNames].sort(),'The picker and copy must cover all eight themes');
for(const theme of themeNames){
  assert.match(html,new RegExp(`data-theme-choice="${theme}"`),'Every theme must have a chooser control');
  const restored=await startup('',{savedPreferences:{theme}});
  assert.equal(restored.state.theme,theme,'Every theme must survive a saved-preference reload');
  assert.equal(restored.document.body.dataset.theme,theme);
}
const invalidTheme=await startup('',{savedPreferences:{theme:'unknown-theme'}});
assert.equal(invalidTheme.state.theme,'atlas','An unavailable saved theme must fall back safely');
const atlasKeys=Object.keys(THEME_COPY.atlas).sort();
for(const theme of themeNames){
  assert.deepEqual(Object.keys(THEME_COPY[theme]).sort(),atlasKeys,`${theme} must cover every interface message`);
  for(const key of atlasKeys){
    assert.equal(typeof THEME_COPY[theme][key],'string',`${theme}.${key} must contain usable copy`);
    assert(THEME_COPY[theme][key].trim(),`${theme}.${key} must not leave an interface message blank`);
    const placeholders=value=>[...value.matchAll(/\{(\w+)\}/g)].map(match=>match[1]).sort();
    assert.deepEqual(placeholders(THEME_COPY[theme][key]),placeholders(THEME_COPY.atlas[key]),`${theme}.${key} must preserve its dynamic values`);
  }
}
assert.equal(THEME_COPY.atlas.sliderHint,'Turn up what matters most to you. Sliders at the same level matter equally. Set a slider to 0 to leave that factor out of your matches.','The approved plain-language slider explanation must be retained');
assert.equal(THEME_COPY.atlas.distanceNote,'Recommendations compare games directly based on what matters to you. A game can be far away on the map and still be a great fit for what you’re looking for.','The approved explanation must describe recommendations from the visitor’s needs');

const themedSelection=await startup('');
const themedLoad=themedSelection.selectGame(themedSelection.state.games[0]);
const fullGame={...themedSelection.state.games[0],description:'A factual game description that must not be rewritten when the interface theme changes.'};
themedSelection.detailRequests[0].resolve({game:fullGame,related:[]});
await themedLoad;
themedSelection.recommendationRequests[0].resolve({results:Array.from({length:8},()=>({game:themedSelection.state.games[1],reasons:[]}))});
for(let i=0;i<4;i++)await Promise.resolve();
const detail=themedSelection.elements.get('detail-content');
const description=detail.querySelector('.game-description');
const descriptionToggle=themedSelection.elements.get('description-toggle');
assert(description&&descriptionToggle,'Loaded details must expose their expandable description');
descriptionToggle.click();
themedSelection.elements.get('more-matches').click();
assert(description.classList.contains('is-expanded'));
assert.equal(themedSelection.state.showMore,true);
const selectedBeforeTheme=themedSelection.state.selected;
const recommendationsBeforeTheme=themedSelection.state.recommendations;
const cameraBeforeTheme={...themedSelection.map.camera};
const requestsBeforeTheme=[themedSelection.detailRequests.length,themedSelection.recommendationRequests.length];
const historyBeforeTheme=themedSelection.historyUpdates.length;
const note=detail.querySelector('[data-theme-copy="distanceNote"]');
assert(note,'The recommendation explanation must be marked for live theme changes');
assert.equal(note.textContent,THEME_COPY.atlas.distanceNote);
for(const theme of [...themeNames.slice(1),'atlas']){
  themedSelection.applyTheme(theme);
  assert.equal(themedSelection.document.body.dataset.theme,theme);
  assert.match(detail.innerHTML,/<h2>Similar Games<\/h2>/,'Every theme must use the same recommendation heading');
  assert.equal(themedSelection.elements.get('similarity-weight-hint').textContent,themeText(theme,'sliderHint'),'An already-visible slider hint must immediately use the selected theme');
  assert.equal(note.textContent,themeText(theme,'distanceNote'),'An already-visible recommendation explanation must immediately use the selected theme');
  assert.equal(themedSelection.elements.get('layout-status').textContent,themeText(theme,'mapReady'),'The visible map status must change with the theme');
  assert.equal(themedSelection.elements.get('search-input').getAttribute('placeholder'),themeText(theme,'searchPlaceholder'),'Search guidance must change without a page reload');
  const recommendationCards=detail.querySelectorAll('[data-theme-label]');
  assert.equal(recommendationCards.length,8,'Loaded recommendation cards must expose themed accessible labels');
  for(const card of recommendationCards)assert.equal(card.getAttribute('aria-label'),themeText(theme,'exploreGame',{name:themedSelection.state.games[1].name}),'Already-visible recommendation labels must change with the theme');
  assert.equal(detail.querySelector('.game-description'),description,'Changing theme must preserve the selected detail DOM');
  assert.equal(description.textContent,fullGame.description,'Theme language must leave game descriptions factual');
  assert(description.classList.contains('is-expanded'),'Changing theme must preserve an expanded description');
  assert.equal(descriptionToggle.getAttribute('aria-expanded'),'true');
  assert.equal(themedSelection.state.showMore,true,'Changing theme must preserve expanded matches');
  assert.equal(themedSelection.state.selected,selectedBeforeTheme,'Changing theme must preserve the selected game');
  assert.equal(themedSelection.state.recommendations,recommendationsBeforeTheme,'Changing theme must preserve loaded recommendations');
  assert.deepEqual(themedSelection.map.camera,cameraBeforeTheme,'Changing theme must preserve the map camera');
  assert.deepEqual([themedSelection.detailRequests.length,themedSelection.recommendationRequests.length],requestsBeforeTheme,'Changing theme must not refetch details or recommendations');
  assert.equal(themedSelection.historyUpdates.length,historyBeforeTheme,'Changing theme must preserve the game link');
}

// Newly rendered and in-flight states must use the active voice as well as existing DOM.
for(const theme of themeNames){
  themedSelection.applyTheme(theme);
  themedSelection.state.recommendations=[];
  themedSelection.state.weights={...DEFAULT_WEIGHTS};
  themedSelection.renderRecommendations();
  const empty=themedSelection.elements.get('recommendations-list').querySelector('[data-theme-copy="noMatches"]');
  assert(empty,'Empty matches must be marked for theme changes');
  assert.equal(empty.textContent,themeText(theme,'noMatches'),'Newly rendered empty matches must use the active theme');
  themedSelection.state.weights=Object.fromEntries(Object.keys(DEFAULT_WEIGHTS).map(key=>[key,0]));
  themedSelection.renderRecommendations();
  const noFactors=themedSelection.elements.get('recommendations-list').querySelector('[data-theme-copy="noFactors"]');
  assert(noFactors,'All-zero sliders must explain how to restore recommendations');
  assert.equal(noFactors.textContent,themeText(theme,'noFactors'));
}
themedSelection.state.weights={...DEFAULT_WEIGHTS};
themedSelection.applyTheme('night-city');
const loadingMatches=themedSelection.updateRecommendations();
assert.equal(themedSelection.elements.get('recommendation-caption').textContent,themeText('night-city','matchesLoading'),'Loading matches must use the active theme');
themedSelection.applyTheme('frontier');
assert.equal(themedSelection.elements.get('recommendation-caption').textContent,themeText('frontier','matchesLoading'),'A theme change must update an in-flight recommendation status');
assert.equal(themedSelection.recommendationRequests.length,2,'Updating a pending message must not request matches again');
themedSelection.recommendationRequests[1].reject(new Error('Test connection interruption'));
await loadingMatches;
const failedMatches=themedSelection.elements.get('recommendations-list').querySelector('[data-theme-copy="matchesFailure"]');
assert(failedMatches,'Failed recommendations must expose a themed recovery message');
assert.equal(failedMatches.textContent,themeText('frontier','matchesFailure'),'A response after switching themes must use the current theme');
for(const theme of themeNames){
  themedSelection.applyTheme(theme);
  assert.equal(themedSelection.elements.get('recommendation-caption').textContent,themeText(theme,'matchesUnavailable'),'A theme change after failure must keep the unavailable status instead of restoring stale loading or ranking text');
  assert.equal(failedMatches.textContent,themeText(theme,'matchesFailure'),'An already-visible recovery message must change with the theme');
}
themedSelection.search('Hollow');
assert.equal(themedSelection.elements.get('search-results').querySelector('[data-theme-copy="searchLoading"]').textContent,themeText(themeNames.at(-1),'searchLoading'));
themedSelection.applyTheme('frontier');
assert.equal(themedSelection.elements.get('search-results').querySelector('[data-theme-copy="searchLoading"]').textContent,themeText('frontier','searchLoading'),'Visible search feedback must change with the theme');

const announcements=await startup('');
const loadAnnouncementA=announcements.selectGame(announcements.state.games[0]);
announcements.detailRequests[0].resolve({game:announcements.state.games[0],related:[]});
await loadAnnouncementA;
announcements.elements.get('close-detail').click();
assert.equal(announcements.elements.get('map-announcement').textContent,themeText('atlas','selectionClosed',{name:announcements.state.games[0].name}));
const loadAnnouncementB=announcements.selectGame(announcements.state.games[1]);
announcements.detailRequests[1].resolve({game:announcements.state.games[1],related:[]});
await loadAnnouncementB;
announcements.applyTheme('night-city');
assert.equal(announcements.elements.get('map-announcement').textContent,themeText('night-city','selectionOpened',{name:announcements.state.games[1].name}),'Switching themes after selecting another game must announce the current game, without restoring the previous close message');
announcements.categoryButtons[2].click();
announcements.applyTheme('wasteland');
assert.equal(announcements.elements.get('map-announcement').textContent,themeText('wasteland','categoryFocused',{category:MAP_CATEGORIES[2]}),'Switching themes after category navigation must preserve the current navigation announcement');
console.log('App startup checks passed: overview and game links, category navigation, search, filtered shuffle, close controls, stale responses, approved guidance, complete theme copy, and theme switching that preserves selection, expanded content, requests, and camera.');
