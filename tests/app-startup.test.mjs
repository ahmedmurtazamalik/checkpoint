import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import vm from 'node:vm';
import {DEFAULT_WEIGHTS,DEFAULT_POPULARITY_WEIGHT,PRESETS,matchesFilters,getFranchise} from '../dist/similarity.js';
import {MAP_CATEGORIES} from '../dist/map-engine.js';

const source=(await fs.readFile(new URL('../dist/app.js',import.meta.url),'utf8')).replace(/^import .*;\n/gm,'').replace(/\ninitialize\(\);\s*$/,'');
const html=await fs.readFile(new URL('../dist/index.html',import.meta.url),'utf8');
assert.match(html,/<aside\b[^>]*id="detail-panel"[^>]*\bhidden\b/,'The unselected detail card must be hidden before JavaScript loads');
assert(!html.includes('Hollow Knight'),'The page must not briefly display a hard-coded starting game');

async function startup(hash){
  const elements=new Map(),details=[],historyUpdates=[],errors=[];
  function element(id=''){
    const classes=new Set(),listeners=new Map();
    const node={id,hidden:false,style:{setProperty(){}},dataset:{},children:[],value:'',textContent:'',innerHTML:'',
      classList:{add(...names){for(const name of names)classes.add(name);},remove(...names){for(const name of names)classes.delete(name);},contains:name=>classes.has(name),toggle(name,force){const next=force??!classes.has(name);if(next)classes.add(name);else classes.delete(name);return next;}},
      setAttribute(){},removeAttribute(){},addEventListener(type,handler){listeners.set(type,handler);},click(){listeners.get('click')?.({target:this});},querySelectorAll:()=>[],querySelector:()=>null,remove(){},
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
  for(const id of ['map-stage','map-canvas','detail-panel','detail-content','search-input','search-results','refine-panel','refine-toggle','theme-panel','sources-dialog','map-loading','map-announcement'])element(id);
  elements.get('detail-panel').hidden=true;
  const games=[['steam:367520','Hollow Knight'],['custom:space game','Another Game']];
  const manifest={version:'test',count:games.length,indexUrl:'index',mapUrl:'map',metaUrl:'meta'};
  class MockMap{
    constructor(){this.selectedId=null;this.categoryFocusCalls=[];this.categoryFocusSuccess=true;}
    setData(games){this.games=games;this.overview=true;}
    setFilter(){}setPopularityWeight(){}updateTheme(){}
    setSelection(game){this.selectedId=game.id;}
    focusGame(){this.overview=false;}
    focusCategory(index){this.categoryFocusCalls.push(index);if(this.categoryFocusSuccess)this.overview=false;return this.categoryFocusSuccess;}
  }
  class MockCatalog{
    game(id){details.push(id);return new Promise(()=>{});}
  }
  const context={document,GameMap:MockMap,CatalogClient:MockCatalog,MAP_CATEGORIES,DEFAULT_WEIGHTS,DEFAULT_POPULARITY_WEIGHT,PRESETS,matchesFilters,getFranchise,
    localStorage:{getItem:()=>null,setItem(){}},innerWidth:1400,requestAnimationFrame:()=>0,addEventListener(){},setTimeout:()=>0,clearTimeout(){},AbortController,
    location:{hash,pathname:'/',search:''},history:{replaceState(...args){historyUpdates.push(args[2]);}},console:{error:error=>errors.push(error)},
    fetch:async url=>url==='map'?{ok:true,arrayBuffer:async()=>new Float32Array([0,0,150,250]).buffer}:
      {ok:true,json:async()=>url==='index'?{columns:['id','name'],rows:games}:url==='meta'?{}:manifest}};
  vm.runInNewContext(`${source}\nglobalThis.app={initialize,state,get map(){return map;}};`,context,{filename:'app.js'});
  await context.app.initialize();
  assert.equal(errors.length,0,'Startup must not fail on empty, unknown, or malformed link fragments');
  assert(document.body.classList.contains('is-loaded'),'The overview must finish loading');
  return {...context.app,elements,details,historyUpdates,legend,categoryMenu,categoryButtons};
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
console.log('App startup checks passed: overview and game links, all category buttons, destination announcements, and empty filtered categories.');
