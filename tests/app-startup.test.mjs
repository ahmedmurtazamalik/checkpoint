import {THEME_COPY,themeText} from '../dist/theme-copy.js';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import vm from 'node:vm';
import {DEFAULT_WEIGHTS,DEFAULT_POPULARITY_WEIGHT,PRESETS,matchesFilters,getFranchise} from '../dist/similarity.js';
import {MAP_CATEGORIES} from '../dist/map-engine.js';

const source=(await fs.readFile(new URL('../dist/app.js',import.meta.url),'utf8')).replace(/^import .*;\n/gm,'').replace(/\ninitialize\(\);\s*$/,'');
const html=await fs.readFile(new URL('../dist/index.html',import.meta.url),'utf8');
assert.match(html,/<aside\b[^>]*id="detail-panel"[^>]*\bhidden\b/,'The unselected detail card must be hidden before JavaScript loads');
assert(!html.includes('Hollow Knight'),'The page must not briefly display a hard-coded starting game');
assert.match(html,/<button\b[^>]*id="close-detail"[^>]*aria-label="Close selected game"/,'A selected game must have an accessible close button');
assert(html.indexOf('id="close-detail"')<html.indexOf('id="detail-content"'),'The close button must remain available while game details load');

async function startup(hash,{pathname='/',search=''}={}){
  const elements=new Map(),details=[],detailRequests=[],recommendationRequests=[],historyUpdates=[],errors=[];
  function element(id=''){
    const classes=new Set(),listeners=new Map(),attributes=new Map();
    const node={id,hidden:false,style:{setProperty(){}},dataset:{},children:[],value:'',textContent:'',innerHTML:'',
      classList:{add(...names){for(const name of names)classes.add(name);},remove(...names){for(const name of names)classes.delete(name);},contains:name=>classes.has(name),toggle(name,force){const next=force??!classes.has(name);if(next)classes.add(name);else classes.delete(name);return next;}},
      setAttribute(name,value){attributes.set(name,String(value));},getAttribute:name=>attributes.get(name),removeAttribute(name){attributes.delete(name);},addEventListener(type,handler){listeners.set(type,handler);},click(){listeners.get('click')?.({target:this});},focus(){document.activeElement=this;},querySelectorAll:()=>[],querySelector:()=>null,remove(){},
      appendChild(child){this.children.push(child);if(child.id)elements.set(child.id,child);},insertBefore(child){this.appendChild(child);}};
    if(id)elements.set(id,node);return node;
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
  const document={getElementById:id=>elements.get(id)||null,querySelectorAll:()=>[],querySelector:selector=>selector==='.category-list'?legend:selector==='.category-legend'?categoryMenu:null,createElement:()=>element(),addEventListener(){},body:element()};
  for(const id of ['map-stage','map-canvas','detail-panel','close-detail','detail-content','search-input','search-results','refine-panel','refine-toggle','theme-panel','sources-dialog','map-loading','map-announcement'])element(id);
  elements.get('detail-panel').hidden=true;
  const games=[['steam:367520','Hollow Knight'],['custom:space game','Another Game']];
  const manifest={version:'test',count:games.length,indexUrl:'index',mapUrl:'map',metaUrl:'meta'};
  class MockMap{
    constructor(){this.selectedId=null;this.recommendations=[];this.gameFocusCalls=[];this.categoryFocusCalls=[];this.categoryFocusSuccess=true;this.camera={x:0,y:0,zoom:1};}
    setData(games){this.games=games;this.overview=true;}
    setFilter(){}setPopularityWeight(){}updateTheme(){}
    setSelection(game,recommendations=[]){this.selectedId=game?.id??null;this.recommendations=recommendations;}
    focusGame(id){this.gameFocusCalls.push(id);this.camera={x:150,y:250,zoom:4};this.overview=false;}
    focusCategory(index){this.categoryFocusCalls.push(index);if(this.categoryFocusSuccess)this.overview=false;return this.categoryFocusSuccess;}
  }
  class MockCatalog{
    game(id,{signal}){details.push(id);return new Promise((resolve,reject)=>detailRequests.push({id,signal,resolve,reject}));}
    recommendations(options,{signal}){return new Promise((resolve,reject)=>recommendationRequests.push({options,signal,resolve,reject}));}
  }
  const context={document,GameMap:MockMap,CatalogClient:MockCatalog,MAP_CATEGORIES,DEFAULT_WEIGHTS,DEFAULT_POPULARITY_WEIGHT,PRESETS,matchesFilters,getFranchise,
    localStorage:{getItem:()=>null,setItem(){}},innerWidth:1400,requestAnimationFrame:()=>0,addEventListener(){},setTimeout:()=>0,clearTimeout(){},AbortController,
    location:{hash,pathname,search},history:{replaceState(...args){historyUpdates.push(args[2]);}},console:{error:error=>errors.push(error)},
    fetch:async url=>url==='map'?{ok:true,arrayBuffer:async()=>new Float32Array([0,0,150,250]).buffer}:
      {ok:true,json:async()=>url==='index'?{columns:['id','name'],rows:games}:url==='meta'?{}:manifest}};
  vm.runInNewContext(`${source}\nglobalThis.app={initialize,selectGame,updateRecommendations,state,get map(){return map;}};`,context,{filename:'app.js'});
  await context.app.initialize();
  assert.equal(errors.length,0,'Startup must not fail on empty, unknown, or malformed link fragments');
  assert(document.body.classList.contains('is-loaded'),'The overview must finish loading');
  return {...context.app,document,elements,details,detailRequests,recommendationRequests,historyUpdates,legend,categoryMenu,categoryButtons};
}

for(const hash of ['','#unknown-game','#%E0%A4%A']){
  const app=await startup(hash);
  assert.equal(app.state.selected,null,'Opening the atlas without a valid game link must leave every game unselected');
  assert.equal(app.map.selectedId,null);assert(app.map.overview);
  assert(app.elements.get('detail-panel').hidden&&app.elements.get('mobile-detail-toggle').hidden,'Unselected startup must leave both desktop and mobile details hidden');
  assert.equal(app.details.length,0,'The overview must not fetch any game details');
  assert.equal(app.historyUpdates.length,0,'Overview startup must not turn its URL into a game deep link');
}
const linked=await startup('#custom%3Aspace%20game');
assert.equal(linked.state.selected.id,'custom:space game');
assert.deepEqual(linked.details,['custom:space game'],'An explicit encoded link must still load the requested game');
assert(!linked.elements.get('detail-panel').hidden&&!linked.elements.get('mobile-detail-toggle').hidden,'Explicit selection must reveal its details');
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
console.log('App startup checks passed: overview and game links, category navigation, close controls, cleared selection, preserved camera, reselection, and stale detail/recommendation responses.');

// Missing or mismatched entries would silently fall back to the wrong voice during a theme switch.
const themeNames=['atlas','night-city','frontier','wasteland'];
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

