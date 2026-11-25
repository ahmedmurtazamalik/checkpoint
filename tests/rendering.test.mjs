import assert from 'node:assert/strict';
import {GameMap,MAP_CATEGORIES} from '../dist/map-engine.js';
import {SpatialIndex,worldToScreen,screenToWorld,viewportBounds,pointRadius} from '../dist/spatial-index.js';

let seed=42;
const random=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
const points=Array.from({length:12000},(_,i)=>({x:(random()-.5)*8000,y:(random()-.5)*6000,popularity:random(),visible:i%11!==0}));
points.push({x:-96,y:0,popularity:1,visible:true},{x:0,y:96,popularity:.5,visible:true});
const index=new SpatialIndex(96).rebuild(points);
for(let i=0;i<50;i++){
  const x=(random()-.5)*8000,y=(random()-.5)*6000,width=random()*1200,height=random()*900;
  const rect={minX:x,minY:y,maxX:x+width,maxY:y+height};
  const expected=points.flatMap((p,j)=>p.visible&&p.x>=rect.minX&&p.x<=rect.maxX&&p.y>=rect.minY&&p.y<=rect.maxY?[j]:[]);
  assert.deepEqual(index.queryRect(rect).sort((a,b)=>a-b),expected,'Viewport query must exactly match visible world coordinates');
}
assert(index.queryRect({minX:-96,maxX:0,minY:0,maxY:96}).includes(points.length-2),'Include negative cell boundaries');
assert(index.queryRect({minX:-96,maxX:0,minY:0,maxY:96}).includes(points.length-1),'Include positive cell boundaries');
for(let i=0;i<50;i++){
  const x=(random()-.5)*8000,y=(random()-.5)*6000,r=120;
  const candidates=points.map((p,j)=>({j,d:(p.x-x)**2+(p.y-y)**2,p})).filter(({p,d})=>p.visible&&p.popularity>.4&&d<=r*r).sort((a,b)=>a.d-b.d);
  const actual=index.nearest(x,y,r,p=>p.popularity>.4);
  assert.equal(actual,candidates[0]?.j??-1,'Picking must return nearest eligible point, not most popular point');
}
const camera={x:-412.25,y:833.5,zoom:.37};
for(const [x,y] of [[0,0],[-1000,400],[125.72,-300.8]]){
  const p=worldToScreen(x,y,camera,1280,720),q=screenToWorld(p.x,p.y,camera,1280,720);
  assert(Math.abs(q.x-x)<1e-9&&Math.abs(q.y-y)<1e-9,'Camera transforms must round-trip');
}
const viewport=viewportBounds(camera,1280,720,20);
assert.deepEqual(worldToScreen(viewport.minX,viewport.minY,camera,1280,720),{x:-20,y:-20});
const all={minX:-1e7,minY:-1e7,maxX:1e7,maxY:1e7};
const landmarks=index.queryLandmarks(all,{perCell:2,limit:320});
assert(landmarks.length<=320,'Label candidates must stay bounded for the entire catalog');
assert(landmarks.every((n,i)=>!i||points[landmarks[i-1]].popularity>=points[n].popularity),'Landmarks must prioritize popularity');
assert(pointRadius(1,.5,.8)>pointRadius(.1,.5,.8),'Popular landmarks must remain prominent');
assert(pointRadius(.2,.5,.8,2)>pointRadius(.2,.5,.8),'Selected games must remain prominent');
for(const popularity of [0,.1,1])for(const weight of [0,.58,1]){
  for(const zoom of [.005,.25,.5,1]){
    const previous=Math.max(.65,Math.min(4.5,(.65+Math.pow(popularity,.8)*1.7*(.35+weight*1.1))*Math.sqrt(zoom+.12)));
    assert.equal(pointRadius(popularity,zoom,weight),previous,'Overview dot sizes must stay unchanged');
  }
  const radii=[1,2,4,8,16,32,64,128,256].map(zoom=>pointRadius(popularity,zoom,weight));
  assert(radii.every((radius,i)=>!i||radius>radii[i-1]),'All games, including low-popularity games, must keep growing through the full detail zoom range');
  for(const [state,bonus] of [[1,.7],[2,1.8],[3,.9]])assert(Math.abs(pointRadius(popularity,256,weight,state)-radii.at(-1)-bonus)<1e-9,'Growing dots must retain recommendation, selection, and hover emphasis');
}
const picking=Object.create(GameMap.prototype);
picking.width=1000;picking.height=800;picking.camera={x:0,y:0,zoom:256};picking.gpu={available:true};picking.recommendationIds=[];
picking.nodes=[{index:0,id:'game',x:0,y:0,popularity:1,visible:true}];picking.spatialIndex=new SpatialIndex().rebuild(picking.nodes);
const edge=pointRadius(1,256)*.95;
assert(edge>12,'The deep-zoom glyph must extend beyond the former ordinary hit target');
assert.equal(picking.hitTest(500+edge,400)?.id,'game','The enlarged dot must be clickable near its visible edge');
assert.equal(picking.hitTest(500+pointRadius(1,256)+5,400),null,'Enlarged picking must remain bounded');
picking.gpu.available=false;picking.cpuVisibleIndices=new Set();
assert.equal(picking.hitTest(500,400),null,'Canvas must not pick points omitted from its rendered layer');
picking.nodes[0].visible=false;picking.spatialIndex.rebuild(picking.nodes);picking.gpu.available=true;
assert.equal(picking.hitTest(500,400),null,'Hidden games must remain unpickable');
index.rebuild(points.map(p=>({...p,visible:false})));
assert.equal(index.nearest(0,0,100),-1);assert.equal(index.queryRect(all).length,0);
const map=Object.create(GameMap.prototype);
map.nodes=points.map((p,index)=>({...p,index,targetX:p.x+300,targetY:p.y-50}));map.spatialIndex=new SpatialIndex().rebuild(map.nodes);map.semanticRegions=[{x:0,y:0,count:500}];
map.captureSemanticMembers();const members=[...map.semanticRegions[0].memberIndices];assert(members.length<=180&&members.length>0,'Annotation cohorts must stay bounded');
map.updateSemanticCenters();assert(Math.abs(map.semanticRegions[0].x-300)<1e-7&&Math.abs(map.semanticRegions[0].y+50)<1e-7,'Region annotations must follow their original games after a map reflow');
assert.deepEqual(map.semanticRegions[0].memberIndices,members,'Reflow must preserve annotation membership');
assert.equal(map.nodes[0].x,points[0].x,'Moving annotation centers must not alter game coordinates');
const labels=Object.create(GameMap.prototype),drawnLabels=[],drawnLabelPositions=new Map();
labels.width=1300;labels.height=850;labels.camera={zoom:.5};labels.theme='atlas';labels.toScreen=(x,y)=>({x,y});
labels.palette={bg:'#000',text:'#fff',muted:'#aaa',clusters:Array(8).fill('#ccc')};
labels.regions=MAP_CATEGORIES.map((label,i)=>({label,i,category:true,x:150+(i%4)*290,y:190+Math.floor(i/4)*250,ry:20}));
labels.semanticRegions=[{label:'PLATFORMER',x:600,y:730}];
const labelContext={save(){},restore(){},measureText:text=>({width:text.length*6}),beginPath(){},moveTo(){},lineTo(){},stroke(){},strokeText(){},fillText(text,x,y){drawnLabels.push(text);drawnLabelPositions.set(text,{x,y});}};
labels.drawCategoryLabels(labelContext,[]);
for(const category of MAP_CATEGORIES)assert(drawnLabels.includes(category),'Every broad category must be eligible for map labels alongside the island labels');
assert(drawnLabels.includes('Platformer'),'Broad categories must preserve specific island labels');
for(const category of labels.regions)assert.deepEqual(drawnLabelPositions.get(category.label),{x:category.x,y:category.y},'Broad titles must stay on their actual neighborhood anchor rather than shifting toward another category');
drawnLabels.length=0;
const simulation=labels.regions[4];
labels.drawCategoryLabels(labelContext,[{x:simulation.x-100,y:simulation.y-40,w:200,h:80}]);
assert(!drawnLabels.includes('Simulation'),'An obstructed category title must not move onto unrelated games to stay visible');
drawnLabels.length=0;simulation.purity=.3;
labels.drawCategoryLabels(labelContext,[]);
assert(!drawnLabels.includes('Simulation'),'A mixed neighborhood must not carry a category title that its surrounding games do not support');
const categoryFocus=Object.create(GameMap.prototype);
categoryFocus.width=1400;categoryFocus.height=900;categoryFocus.camera={x:0,y:0,zoom:.2};categoryFocus.targetCamera={...categoryFocus.camera};
categoryFocus.availableRect=()=>({left:320,top:130,right:1035,bottom:800});
categoryFocus.selectedId='existing-selection';
categoryFocus.nodes=[
  {index:0,id:'left-island',region:0,x:-500,y:-100,targetX:-1500,targetY:200,visible:true},
  {index:1,id:'right-island',region:0,x:500,y:100,targetX:1500,targetY:-200,visible:true},
  {index:2,id:'middle',region:1,x:0,y:0,targetX:0,targetY:0,visible:true},
  {index:3,id:'singleton',region:3,x:300,y:400,targetX:700,targetY:900,visible:true},
];
categoryFocus.nodeById=new Map(categoryFocus.nodes.map(node=>[node.id,node]));
categoryFocus.regions=[{i:0,anchorIndex:0},{i:1,anchorIndex:2},{i:3,anchorIndex:3}];
const categoryCenter={x:(320+1035)/2,y:(130+800)/2};
function focusedWorld(){return screenToWorld(categoryCenter.x,categoryCenter.y,categoryFocus.targetCamera,categoryFocus.width,categoryFocus.height);}
assert.equal(categoryFocus.focusCategory(0),true);
assert.deepEqual(focusedWorld(),{x:-1500,y:200},'A split category must center its representative island within the unobscured map');
assert(categoryFocus.targetCamera.zoom>.2,'Choosing a category from the overview must zoom into its games');
assert.equal(categoryFocus.selectedId,'existing-selection','Category navigation must preserve the selected game');
assert.equal(categoryFocus.focusCategory(3),true,'Sparse category indices and singleton categories must remain navigable');
assert.deepEqual(focusedWorld(),{x:700,y:900});
for(const invalid of [-1,8,.5,NaN,'0',undefined,2]){
  const before={...categoryFocus.targetCamera};
  assert.equal(categoryFocus.focusCategory(invalid),false,'Invalid or empty categories must report that navigation did not move');
  assert.deepEqual(categoryFocus.targetCamera,before,'Invalid or empty categories must leave the camera unchanged');
}
for(const node of categoryFocus.nodes)if(node.region===0)node.visible=false;
const filteredCamera={...categoryFocus.targetCamera};
assert.equal(categoryFocus.focusCategory(0),false,'A category with no visible games must not focus a hidden member');
assert.deepEqual(categoryFocus.targetCamera,filteredCamera);
categoryFocus.nodes=Array.from({length:12},(_,index)=>({index,id:`moving-${index}`,region:0,x:500+index,y:100,targetX:index?-1500+index:5000,targetY:200+index,visible:true}));
categoryFocus.nodes.push({index:12,id:'other-category',region:1,x:0,y:0,targetX:0,targetY:0,visible:true});
categoryFocus.nodeById=new Map(categoryFocus.nodes.map(node=>[node.id,node]));
categoryFocus.regions=[{i:0,anchorIndex:0}];categoryFocus.layoutAnimating=true;
const reflowNodes=structuredClone(categoryFocus.nodes);
assert.equal(categoryFocus.focusCategory(0),true);
const destination=focusedWorld();
assert(destination.x>-1600&&destination.x<-1400,'During reflow category navigation must follow the representative destination island rather than a stale anchor');
assert(Object.values(categoryFocus.targetCamera).every(Number.isFinite),'Reflow navigation must keep the camera finite');
assert.deepEqual(categoryFocus.nodes,reflowNodes,'Category navigation must not alter game coordinates or visibility');
const controls=Object.create(GameMap.prototype),events={};
controls.width=1400;controls.height=900;controls.camera={x:400,y:-200,zoom:1};controls.targetCamera={...controls.camera};
controls.availableRect=()=>({left:300,top:130,right:1035,bottom:800});
controls.canvas={addEventListener:(type,handler)=>{events[type]=handler;},getBoundingClientRect:()=>({left:10,top:20})};
controls.installEvents();
const anchor={x:410,y:320},worldAnchor=screenToWorld(anchor.x,anchor.y,controls.targetCamera,controls.width,controls.height);
for(let i=0;i<20;i++)events.wheel({preventDefault(){},clientX:anchor.x+10,clientY:anchor.y+20,deltaY:-500});
assert(controls.targetCamera.zoom>=128,'Wheel zoom must reach individual-point detail well beyond the old 5x cap');
const afterWheel=worldToScreen(worldAnchor.x,worldAnchor.y,controls.targetCamera,controls.width,controls.height);
assert(Math.hypot(afterWheel.x-anchor.x,afterWheel.y-anchor.y)<1e-6,'Repeated wheel input must keep its target point anchored during camera animation');
controls.zoom(1e-12);
assert(controls.targetCamera.zoom<=.01&&controls.targetCamera.zoom>0,'Zoom controls must allow a distant, finite overview');
const panelCenter={x:(300+1035)/2,y:(130+800)/2},buttonAnchor=screenToWorld(panelCenter.x,panelCenter.y,controls.targetCamera,controls.width,controls.height);
events.keydown({key:'+',preventDefault(){}});
assert(controls.targetCamera.zoom>.005,'Keyboard zoom must share the expanded navigation range');
const buttonScreen=worldToScreen(buttonAnchor.x,buttonAnchor.y,controls.targetCamera,controls.width,controls.height);
assert(Math.hypot(buttonScreen.x-panelCenter.x,buttonScreen.y-panelCenter.y)<1e-6,'Button and keyboard zoom must preserve the center of the unobscured map');
for(const factor of [0,-1,NaN,Infinity]){const previous={...controls.targetCamera};controls.zoom(factor);assert.deepEqual(controls.targetCamera,previous,'Invalid zoom factors must not corrupt the camera');}
let strokes=0;
controls.palette={grid:'#888',accent:'#aaa'};controls.camera={...controls.targetCamera,zoom:.005};
const gridContext={beginPath(){},moveTo(){},lineTo(){},stroke(){strokes++;}};
for(const theme of ['atlas','night-city','frontier','wasteland']){controls.theme=theme;strokes=0;controls.drawGrid(gridContext);assert(strokes<200,'Distant overviews must keep grid drawing bounded, including wasteland markers');}
controls.nodes=[{targetX:-20000,targetY:0},{targetX:20000,targetY:0}];
const availableRect=GameMap.prototype.availableRect;
const previousDocument=globalThis.document;globalThis.document={getElementById:()=>null};
try{
  controls.selectedId=null;const overviewRect=availableRect.call(controls);controls.resetView(false);
  for(const node of controls.nodes){const p=controls.toScreen(node.targetX,node.targetY);assert(p.x>=overviewRect.left&&p.x<=overviewRect.right,'Reset must fit wide maps beyond the former minimum zoom');}
  controls.selectedId='selected';assert(availableRect.call(controls).right<overviewRect.right,'The empty overview must reclaim space used by the selected-game panel');
  controls.width=700;controls.selectedId=null;const mobileOverview=availableRect.call(controls);controls.selectedId='selected';assert(availableRect.call(controls).bottom<mobileOverview.bottom,'The empty mobile overview must reclaim detail-card space');
}finally{if(previousDocument===undefined)delete globalThis.document;else globalThis.document=previousDocument;}
console.log('Rendering checks passed: spatial queries, growing deep-zoom dots and matching picking, annotations, anchored navigation, bounded grids, and overview framing.');
