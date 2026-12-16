import assert from 'node:assert/strict';
import {GameMap,MAP_CATEGORIES,overviewBounds} from '../dist/map-engine.js';
import {ENTRANCE_FLIGHT_SPAN} from '../dist/gpu-points.js';
import {SpatialIndex,worldToScreen,screenToWorld,viewportBounds,pointRadius,pointRevealOpacity,updatePointRevealZooms} from '../dist/spatial-index.js';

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
const crowded=[0,1,9,80].map((x,index)=>({index,x,y:0,targetX:x,targetY:0,popularity:1-index*.1,visible:true}));
updatePointRevealZooms(crowded);
const readable=zoom=>crowded.filter(node=>node.visible&&pointRevealOpacity(node.revealZoom,zoom)>=.12).map(node=>node.index);
assert.deepEqual(readable(.1),[0,3],'The wide view shows landmarks from populated parts of the map');
assert.deepEqual(readable(.65),[0,2,3],'Zooming reveals finer-grained markers and keeps the previous landmarks');
assert.deepEqual(readable(5),[0,1,2,3],'Detail zoom reveals every matching game');
assert(pointRevealOpacity(crowded[1].revealZoom,4.5)>0&&pointRevealOpacity(crowded[1].revealZoom,4.5)<1,'Markers fade in as they become visible');
crowded[0].visible=false;
updatePointRevealZooms(crowded);
assert.deepEqual(readable(.1),[1,3],'Filtering promotes a matching game in the same neighborhood');
crowded[2].targetX=150;
updatePointRevealZooms(crowded);
assert.deepEqual(readable(.1),[1,2,3],'Map reflows recalculate which markers occupy each grid cell');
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
Object.assign(picking.nodes[0],{visible:true,revealZoom:5});
picking.spatialIndex.rebuild(picking.nodes);
picking.cpuVisibleIndices=null;
for(const available of [true,false]){
  picking.gpu.available=available;picking.camera.zoom=.5;
  assert.equal(picking.hitTest(500,400),null,'A game omitted at wide zoom cannot be picked');
  picking.neighborIds=['game'];
  assert.equal(picking.hitTest(500,400)?.id,'game','A highlighted map neighbor remains pickable at wide zoom');
  picking.neighborIds=[];picking.camera.zoom=5;
  assert.equal(picking.hitTest(500,400)?.id,'game','The same game is pickable once zoom reveals it');
}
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
labels.semanticRegions=[{label:'2D Platformers',x:600,y:730}];
const labelContext={save(){},restore(){},measureText:text=>({width:text.length*6}),beginPath(){},moveTo(){},lineTo(){},stroke(){},strokeText(){},fillText(text,x,y){drawnLabels.push(text);drawnLabelPositions.set(text,{x,y});}};
labels.drawCategoryLabels(labelContext,[]);
for(const category of MAP_CATEGORIES)assert(drawnLabels.includes(category),'Every broad category must be eligible for map labels alongside the island labels');
assert(drawnLabels.includes('2D Platformers'),'Neighborhood labels must retain the capitalization of the generated text');
for(const category of labels.regions)assert.deepEqual(drawnLabelPositions.get(category.label),{x:category.x,y:category.y},'Broad titles must stay on their actual neighborhood anchor rather than shifting toward another category');
drawnLabels.length=0;
const simulation=labels.regions[4];
labels.drawCategoryLabels(labelContext,[{x:simulation.x-100,y:simulation.y-40,w:200,h:80}]);
assert(!drawnLabels.includes(simulation.label),'An obstructed category title must not move onto unrelated games to stay visible');
drawnLabels.length=0;simulation.purity=.3;
labels.drawCategoryLabels(labelContext,[]);
assert(!drawnLabels.includes(simulation.label),'A mixed neighborhood must not carry a category title that its surrounding games do not support');
labels.regions=labels.regions.slice(0,2);
labels.semanticRegions=[];
labels.regions[1].x=labels.regions[0].x+12;labels.regions[1].y=labels.regions[0].y;
labels.isWideOverview=()=>true;
drawnLabels.length=0;
const leaders=[];
labels.drawCategoryLabels({...labelContext,moveTo(x,y){leaders.push({x,y});}},[]);
assert.deepEqual(drawnLabels,MAP_CATEGORIES.slice(0,2),'The widest view must keep nearby category titles readable');
assert.deepEqual(leaders,[{x:labels.regions[1].x,y:labels.regions[1].y}],'A shifted category title must point back to its actual neighborhood anchor');

const labelOverview=Object.create(GameMap.prototype);
labelOverview.width=1200;labelOverview.height=800;
labelOverview.availableRect=()=>({left:180,top:100,right:1180,bottom:730});
labelOverview.nodes=Array.from({length:1025},(_,index)=>{
  const x=index<1000?(index%40)*15:index<1024?1800+(index%6)*6:30000;
  const y=index<1000?Math.floor(index/40)*22:index<1024?750+(index%4)*8:480;
  return {index,id:`overview-label-${index}`,x,y,targetX:x,targetY:y,region:index>=1000&&index<1024?1:0,visible:true};
});
labelOverview.nodeById=new Map(labelOverview.nodes.map(node=>[node.id,node]));
labelOverview.rebuildRegions();
labelOverview.resetView(false);
const centralBounds=overviewBounds(labelOverview.nodes);
const outerCategory=labelOverview.regions.find(region=>region.i===1);
assert(outerCategory?.x>centralBounds.maxX&&outerCategory.purity>=.6,'The fixture must put a readable category anchor outside the central bounds');
const oldFloor=labelOverview.overviewCamera(centralBounds,true).zoom;
assert(labelOverview.minimumZoom()<oldFloor,'A representative category island beyond the central map must increase zoom-out range');
const labelRect=labelOverview.availableRect();
const pointFits=(x,y)=>x>=labelRect.left&&x<=labelRect.right&&y>=labelRect.top&&y<=labelRect.bottom;
for(const anchor of labelOverview.regions){
  const point=labelOverview.toScreen(anchor.x,anchor.y);
  assert(pointFits(point.x,point.y),'The opening view must include representative categories on remote islands');
}
assert(labelOverview.isWideOverview(),'The opening view must allow collision-aware category label placement');
assert(labelOverview.camera.zoom>labelOverview.minimumZoom(),'The wide opening must leave room to zoom out farther');
labelOverview.zoom(1e-12);
const floorCamera={...labelOverview.targetCamera};
for(const anchor of labelOverview.regions){
  const point=worldToScreen(anchor.x,anchor.y,floorCamera,labelOverview.width,labelOverview.height);
  assert(pointFits(point.x,point.y),'The widest view must frame representative anchors beyond the central occupied area');
}
labelOverview.targetCamera.x+=100;
labelOverview.zoom(.5);
assert.deepEqual(labelOverview.targetCamera,floorCamera,'Zoom-out must recover the category overview after the map is panned at the limit');
const remote=labelOverview.nodes.at(-1);
for(const selected of [true,false]){
  if(selected)labelOverview.selectedId=remote.id;
  else{
    labelOverview.selectedId=null;
    for(const node of labelOverview.nodes)node.visible=node===remote;
    labelOverview.rebuildRegions();
  }
  labelOverview.focusGame(remote.id,2);
  labelOverview.zoom(1e-12);
  const point=worldToScreen(remote.x,remote.y,labelOverview.targetCamera,labelOverview.width,labelOverview.height);
  assert(pointFits(point.x,point.y),'Zoom-out must keep a selected or filtered game on a distant island in view');
  assert.equal(labelOverview.minimumZoom(),floorCamera.zoom,'Selection or filtering must preserve the full-map zoom limit for the same viewport');
}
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
function assertFocusVisible(node,message){
  const rect=categoryFocus.availableRect(),point=worldToScreen(node.targetX,node.targetY,categoryFocus.targetCamera,categoryFocus.width,categoryFocus.height);
  assert(point.x>=rect.left&&point.x<=rect.right&&point.y>=rect.top&&point.y<=rect.bottom,message);
}
assert.equal(categoryFocus.focusCategory(0),true);
assertFocusVisible(categoryFocus.nodes[0],'A split category must keep its representative island within the unobscured map while respecting map edges');
assert(categoryFocus.targetCamera.zoom>.2,'Choosing a category from the overview must zoom into its games');
assert.equal(categoryFocus.selectedId,'existing-selection','Category navigation must preserve the selected game');
assert.equal(categoryFocus.focusCategory(3),true,'Sparse category indices and singleton categories must remain navigable');
assertFocusVisible(categoryFocus.nodes[3],'A category at the map edge must remain visible after bounded focusing');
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
categoryFocus.regions=[{i:0,anchorIndex:0}];categoryFocus.layoutAnimating=true;categoryFocus.panBounds=null;categoryFocus.zoomOutBounds=null;
const reflowNodes=structuredClone(categoryFocus.nodes);
assert.equal(categoryFocus.focusCategory(0),true);
const destination=focusedWorld();
assert(destination.x>-1600&&destination.x<-1400,'During reflow category navigation must follow the representative destination island rather than a stale anchor');
assert(Object.values(categoryFocus.targetCamera).every(Number.isFinite),'Reflow navigation must keep the camera finite');
assert.deepEqual(categoryFocus.nodes,reflowNodes,'Category navigation must not alter game coordinates or visibility');
const controls=Object.create(GameMap.prototype),events={};
controls.width=1400;controls.height=900;controls.camera={x:400,y:-200,zoom:1};controls.targetCamera={...controls.camera};
controls.nodes=[];
controls.availableRect=()=>({left:300,top:130,right:1035,bottom:800});
controls.canvas={addEventListener:(type,handler)=>{events[type]=handler;},getBoundingClientRect:()=>({left:10,top:20})};
controls.installEvents();
const anchor={x:410,y:320},worldAnchor=screenToWorld(anchor.x,anchor.y,controls.targetCamera,controls.width,controls.height);
for(let i=0;i<20;i++)events.wheel({preventDefault(){},clientX:anchor.x+10,clientY:anchor.y+20,deltaY:-500});
assert.equal(controls.targetCamera.zoom,256,'Wheel zoom must retain the full 256× individual-point detail limit');
const afterWheel=worldToScreen(worldAnchor.x,worldAnchor.y,controls.targetCamera,controls.width,controls.height);
assert(Math.hypot(afterWheel.x-anchor.x,afterWheel.y-anchor.y)<1e-6,'Repeated wheel input must keep its target point anchored during camera animation');
controls.zoom(1e-12);
assert.equal(controls.targetCamera.zoom,controls.minimumZoom(),'Extreme zoom-out input must stop at the navigation limit');
assert.equal(controls.minimumZoom(),.2,'Before map data arrives the navigation limit must remain useful and finite');
const panelCenter={x:(300+1035)/2,y:(130+800)/2},buttonAnchor=screenToWorld(panelCenter.x,panelCenter.y,controls.targetCamera,controls.width,controls.height);
events.keydown({key:'+',preventDefault(){}});
assert(controls.targetCamera.zoom>controls.minimumZoom(),'Keyboard zoom-in must move away from the navigation limit');
const buttonScreen=worldToScreen(buttonAnchor.x,buttonAnchor.y,controls.targetCamera,controls.width,controls.height);
assert(Math.hypot(buttonScreen.x-panelCenter.x,buttonScreen.y-panelCenter.y)<1e-6,'Button and keyboard zoom must preserve the center of the unobscured map');
for(const zoomOut of [
  ()=>events.wheel({preventDefault(){},clientX:anchor.x+10,clientY:anchor.y+20,deltaY:500}),
  ()=>controls.zoom(1/1.3),
  ()=>events.keydown({key:'-',preventDefault(){}}),
]){
  controls.zoom(1e6);
  assert.equal(controls.targetCamera.zoom,256,'Zoom buttons must retain the existing maximum zoom');
  for(let i=0;i<80;i++)zoomOut();
  assert.equal(controls.targetCamera.zoom,controls.minimumZoom(),'Wheel, button, and keyboard zoom-out must share one lower limit');
  const stopped={...controls.targetCamera};
  for(let i=0;i<30;i++)zoomOut();
  assert.deepEqual(controls.targetCamera,stopped,'Further zoom-out at the limit must not drift the map away from its anchor');
}
for(const factor of [0,-1,NaN,Infinity]){const previous={...controls.targetCamera};controls.zoom(factor);assert.deepEqual(controls.targetCamera,previous,'Invalid zoom factors must not corrupt the camera');}

const selections=[],capturedPointers=[];
const gestures=[];
controls.canvas.dispatchEvent=event=>gestures.push(event.type);
controls.camera={x:0,y:0,zoom:1};controls.targetCamera={...controls.camera};
controls.tooltip={hidden:true};
controls.canvas.style={};
controls.canvas.setPointerCapture=id=>capturedPointers.push(id);
controls.hitTest=()=>({game:'tapped game'});
controls.onSelect=game=>selections.push(game);
const touch=(type,id,x,y)=>events[type]({pointerId:id,pointerType:'touch',button:0,clientX:x+10,clientY:y+20});
const midpoint={x:430,y:380};
const pinchWorld=controls.toWorld(midpoint.x,midpoint.y);
touch('pointerdown',1,380,380);
touch('pointerdown',2,480,380);
touch('pointermove',1,340,400);
touch('pointermove',2,540,400);
assert.equal(controls.camera.zoom,2,'Doubling finger distance must double the map zoom');
const pinchScreen=controls.toScreen(pinchWorld.x,pinchWorld.y);
assert(Math.hypot(pinchScreen.x-440,pinchScreen.y-400)<1e-6,'Pinch zoom must preserve the world point under the moving midpoint');
touch('pointermove',1,420,400);
touch('pointermove',2,460,400);
assert(Math.abs(controls.camera.zoom-.4)<1e-6,'Contracting the pinch must zoom back out');
touch('pointerup',1,420,400);
touch('lostpointercapture',1,420,400);
const remainingWorld=controls.toWorld(460,400);
touch('pointermove',2,485,415);
const panned=controls.toScreen(remainingWorld.x,remainingWorld.y);
assert(Math.hypot(panned.x-485,panned.y-415)<1e-6,'The remaining finger must continue panning when the other finger lifts');
touch('pointerup',2,485,415);
assert.deepEqual(selections,[],'Pinching and dragging must never select a game');
assert.deepEqual(capturedPointers,[1,2],'Each finger must retain pointer capture');
touch('pointerdown',3,500,420);
for(let i=1;i<=9;i++)touch('pointermove',3,500+i,420);
touch('pointerup',3,509,420);
assert.deepEqual(selections,[],'Many small movements must still count as a drag');
assert.deepEqual(gestures,['map-pan','map-pan'],'A pan counts once on release, including a drag after a pinch');
touch('pointerdown',4,510,420);
touch('pointermove',4,535,420);
touch('pointercancel',4,510,420);
touch('pointerup',4,510,420);
assert.deepEqual(selections,[],'An interrupted touch must not select a game');
touch('pointerdown',5,510,420);
touch('pointerup',5,512,421);
assert.deepEqual(selections,['tapped game'],'A tap with touch jitter must still select its game');
assert.equal(gestures.length,2,'Taps and canceled drags must not complete the pan step');
events.keydown({key:'ArrowLeft',preventDefault(){}});
assert.deepEqual(gestures,['map-pan','map-pan','map-pan'],'Keyboard panning must complete the same action as dragging');

const pendingFrames=[];
let framePaints=0;
const idle=Object.assign(Object.create(GameMap.prototype),{
  camera:{x:0,y:0,zoom:1},targetCamera:{x:0,y:0,zoom:1},nodes:[],width:390,height:844,
  selectedId:'game',draw(){framePaints++;},
});
idle.onFrame=t=>{idle.frame=null;idle.tick(t);};
const originalAnimationFrame=globalThis.requestAnimationFrame;
globalThis.requestAnimationFrame=handler=>pendingFrames.push(handler);
try{
  idle.needsDraw=true;
  idle.needsDraw=true;
  assert.equal(pendingFrames.length,1,'Multiple map updates must share one scheduled frame');
  pendingFrames.shift()(100);
  assert.equal(framePaints,1);
  assert.equal(pendingFrames.length,0,'A stationary selection must leave the canvas idle');
  idle.zoom(1.4);
  for(let time=116;pendingFrames.length&&time<2000;time+=16)pendingFrames.shift()(time);
  assert.equal(idle.camera.zoom,1.4);
  assert.equal(pendingFrames.length,0,'Zoom must redraw until the animation settles and then stop');
}finally{
  if(originalAnimationFrame===undefined)delete globalThis.requestAnimationFrame;
  else globalThis.requestAnimationFrame=originalAnimationFrame;
}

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

const occupied=Array.from({length:441},(_,i)=>({index:i,id:`overview-${i}`,targetX:(i%21)*60,targetY:Math.floor(i/21)*50,visible:true}));
occupied.push({targetX:-100000,targetY:-100000,visible:true},{targetX:100000,targetY:100000,visible:true});
const originalOccupied=structuredClone(occupied),core=overviewBounds(occupied);
assert(core.minX>=0&&core.maxX<=1200&&core.minY>=0&&core.maxY<=1000,'Tiny remote islands must not shrink the central atlas');
assert.deepEqual(occupied,originalOccupied,'Overview framing must leave the map geometry untouched');
assert.deepEqual(overviewBounds([{targetX:4,targetY:8},{targetX:NaN,targetY:10},{targetX:-1000,targetY:1000,visible:false}]),{minX:4,maxX:4,minY:8,maxY:8,count:1},'Hidden and invalid games must not influence the opening bounds');
assert.equal(overviewBounds([{targetX:4,targetY:8,visible:false}]),null,'An empty filter must have no fitting bounds');
const responsive=Object.create(GameMap.prototype);
responsive.nodes=occupied;responsive.canvas={getBoundingClientRect:()=>({left:0,top:0})};
const originalDocument=globalThis.document,originalDpr=globalThis.devicePixelRatio;
globalThis.document={getElementById:()=>null};globalThis.devicePixelRatio=1;
try{
  const responsiveFloors=[];
  for(const [width,height] of [[1440,900],[390,844],[2560,1080],[844,390],[320,1200],[1400,320],[280,280]]){
    responsive.width=width;responsive.height=height;responsive.resetView(false);
    const rect=responsive.availableRect(),aw=rect.right-rect.left,ah=rect.bottom-rect.top;
    assert(rect.left>=0&&rect.right<=width&&rect.top>=0&&rect.bottom<=height&&aw>0&&ah>0,'Fitting must use real screen dimensions, including short landscape screens');
    const usedWidth=(core.maxX-core.minX)*responsive.camera.zoom/aw,usedHeight=(core.maxY-core.minY)*responsive.camera.zoom/ah;
    assert(usedWidth<=.93&&usedHeight<=.93&&Math.max(usedWidth,usedHeight)>=.9,`${width} × ${height}: the central map must fit within both axes and fill the limiting one`);
    const center=responsive.toScreen((core.minX+core.maxX)/2,(core.minY+core.maxY)/2);
    assert(Math.abs(center.x-(rect.left+rect.right)/2)<1e-8&&Math.abs(center.y-(rect.top+rect.bottom)/2)<1e-8,'The central map must be centered in the usable screen, not behind page chrome');
    const overviewZoom=responsive.camera.zoom;
    responsive.zoom(1e-12);
    const floor=responsive.minimumZoom();responsiveFloors.push(floor);
    assert.equal(responsive.targetCamera.zoom,floor,'Every viewport must stop extreme zoom-out at its current navigation limit');
    assert(floor<=overviewZoom,'The navigation limit must allow a wider view than the opening camera');
    for(const [x,y] of [[core.minX,core.minY],[core.maxX,core.maxY]]){
      const point=worldToScreen(x,y,responsive.targetCamera,width,height);
      assert(point.x>=rect.left-1e-8&&point.x<=rect.right+1e-8&&point.y>=rect.top-1e-8&&point.y<=rect.bottom+1e-8,`${width} × ${height}: zoom-out must fit the central occupied map inside both usable screen axes`);
    }
    const visible=responsive.nodes.filter(node=>{const point=worldToScreen(node.targetX,node.targetY,responsive.targetCamera,width,height);return point.x>=rect.left&&point.x<=rect.right&&point.y>=rect.top&&point.y<=rect.bottom;}).length;
    assert(visible/responsive.nodes.length>=.9,`${width} × ${height}: reset followed by zoom-out must show most games, including on narrow or short screens`);
  }
  assert(new Set(responsiveFloors).size>3,'The lower zoom limit must adapt to viewport dimensions instead of using a fixed scale');
  const unfilteredFloor=responsive.minimumZoom(),originalVisibility=responsive.nodes.map(node=>node.visible);
  for(let i=0;i<responsive.nodes.length;i++)responsive.nodes[i].visible=i===200;
  responsive.zoomOutBounds=null;
  assert.equal(responsive.minimumZoom(),unfilteredFloor,'Filtering to one game must retain the full map navigation limit');
  for(const node of responsive.nodes)node.visible=false;
  responsive.zoomOutBounds=null;
  assert.equal(responsive.minimumZoom(),unfilteredFloor,'An empty filter must not collapse the full map navigation range');
  for(const node of responsive.nodes.slice(-2))node.visible=true;
  responsive.overviewBounds=null;
  responsive.resetView(false);
  assert.equal(responsive.camera.zoom,responsive.minimumZoom(),'A sparse filter with remote matches must respect the full-map zoom-out limit');
  const sparseRect=responsive.availableRect();
  assert(responsive.nodes.filter(node=>node.visible).some(node=>{
    const point=responsive.toScreen(node.targetX,node.targetY);
    return point.x>=sparseRect.left&&point.x<=sparseRect.right&&point.y>=sparseRect.top&&point.y<=sparseRect.bottom;
  }),'When remote filtered matches cannot fit at the limit, reset must center a visible match rather than hidden central games or an empty midpoint');
  responsive.nodes.forEach((node,i)=>{node.visible=originalVisibility[i];});
  responsive.overviewBounds=null;responsive.zoomOutBounds=null;
  responsive.resetView(false);
  let dimensions={width:390,height:844};
  responsive.canvas.parentElement={getBoundingClientRect:()=>dimensions};responsive.canvas.style={};responsive.terrainCanvas={};responsive.gpuCanvas={};
  responsive.resize();const portraitCamera={...responsive.camera};
  dimensions={width:1800,height:1000};responsive.resize();
  assert.notDeepEqual(responsive.camera,portraitCamera,'Rotating or resizing an untouched overview must refit the map');
  responsive.zoom(1.4);const manualCamera={...responsive.camera},manualTarget={...responsive.targetCamera};
  dimensions={width:390,height:844};responsive.resize();
  assert.deepEqual(responsive.camera,manualCamera);assert.deepEqual(responsive.targetCamera,manualTarget,'Resize must preserve deliberate wheel or button navigation');
  responsive.resetView(false);responsive.nodeById=new Map(occupied.filter(node=>node.id).map(node=>[node.id,node]));
  responsive.focusGame('overview-200');responsive.camera={...responsive.targetCamera};
  const focusedCamera={...responsive.camera},focusedTarget={...responsive.targetCamera};
  dimensions={width:1200,height:800};responsive.resize();
  assert.deepEqual(responsive.camera,focusedCamera);assert.deepEqual(responsive.targetCamera,focusedTarget,'Resize must preserve focused-game navigation');
  responsive.resetView(false);responsive.syncPointStates=()=>{};responsive.setSelection({id:'overview-200'});
  const selectedCamera={...responsive.camera};dimensions={width:390,height:844};responsive.resize();
  assert.deepEqual(responsive.camera,selectedCamera,'A selected game link must not be reframed on resize');

  for(const mode of ['manual','focused']){
    responsive.selectedId=null;responsive.viewMode='overview';
    dimensions={width:280,height:280};responsive.resize();responsive.zoom(1e-12);
    responsive.camera={...responsive.targetCamera};responsive.targetCamera.x+=75;responsive.viewMode=mode;
    const oldZoom=responsive.camera.zoom;
    dimensions={width:2560,height:1080};responsive.width=dimensions.width;responsive.height=dimensions.height;
    const nextRect=responsive.availableRect(),center={x:(nextRect.left+nextRect.right)/2,y:(nextRect.top+nextRect.bottom)/2};
    const anchors=['camera','targetCamera'].map(key=>screenToWorld(center.x,center.y,responsive[key],responsive.width,responsive.height));
    responsive.resize();
    assert(responsive.minimumZoom()>oldZoom,'A much larger viewport must recalculate a stronger zoom-out limit');
    assert.equal(responsive.viewMode,mode,'Correcting a camera below the resized limit must preserve its navigation mode');
    for(const [i,key] of ['camera','targetCamera'].entries()){
      assert.equal(responsive[key].zoom,responsive.minimumZoom(),'Resize must bring both animated camera states up to the new limit');
      const world=screenToWorld(center.x,center.y,responsive[key],responsive.width,responsive.height);
      assert(Math.hypot(world.x-anchors[i].x,world.y-anchors[i].y)<1e-8,'A resized zoom correction must preserve the world point at the unobscured map center');
    }
  }

  // Measured chrome takes precedence over breakpoint guesses, including larger
  // fonts, a wrapped navigation toolbar, and an expanded mobile detail card.
  const element=(rect,extra={})=>({hidden:false,getBoundingClientRect:()=>({...rect,width:rect.right-rect.left,height:rect.bottom-rect.top}),...extra});
  const header=element({left:0,top:0,right:1440,bottom:100}),navigation=element({left:20,top:790,right:600,bottom:870});
  const refine=element({left:24,top:240,right:350,bottom:760}),detail=element({left:1080,top:130,right:1416,bottom:870});
  const picker=element({left:1040,top:116,right:1416,bottom:792});
  const panels={'refine-panel':refine,'detail-panel':detail,'theme-panel':picker};
  globalThis.document={querySelector:selector=>selector==='.app-header'?header:navigation,getElementById:id=>panels[id]};
  responsive.width=1440;responsive.height=900;responsive.selectedId=null;
  assert.equal(responsive.availableRect().right,1016,'The overview must leave room for the Themes panel');
  picker.hidden=true;
  assert.equal(responsive.availableRect().right,1408.5,'Closing Themes must reclaim the full right margin');
  picker.hidden=false;
  responsive.width=1440;responsive.height=900;responsive.selectedId='overview-200';
  const unobscured=responsive.availableRect();
  assert.equal(unobscured.left,374);assert.equal(unobscured.right,1056);assert(unobscured.top>100);assert.equal(unobscured.bottom,774,'The overview must clear a wrapped navigation toolbar');
  responsive.width=390;responsive.height=844;detail.getBoundingClientRect=()=>({left:16,top:260,right:374,bottom:726,width:358,height:466});
  assert.equal(responsive.availableRect().bottom,240,'Mobile focus must clear the actual expanded detail card');
}finally{
  if(originalDocument===undefined)delete globalThis.document;else globalThis.document=originalDocument;
  if(originalDpr===undefined)delete globalThis.devicePixelRatio;else globalThis.devicePixelRatio=originalDpr;
}

// Pan controls share the same finite world, including when page chrome makes
// the usable viewport asymmetric or wider than the map at the zoom-out limit.
const navigation=Object.create(GameMap.prototype),navigationEvents={};
navigation.width=1400;navigation.height=900;
navigation.availableRect=()=>({left:260,top:120,right:1150,bottom:790});
navigation.nodes=Array.from({length:25},(_,index)=>({index,id:`bounded-${index}`,x:(index%5-2)*600,y:(Math.floor(index/5)-2)*450,targetX:(index%5-2)*600,targetY:(Math.floor(index/5)-2)*450,visible:true}));
navigation.camera={x:0,y:0,zoom:2};navigation.targetCamera={...navigation.camera};navigation.tooltip={hidden:true};
navigation.canvas={style:{},addEventListener:(type,handler)=>{navigationEvents[type]=handler;},setPointerCapture(){},getBoundingClientRect:()=>({left:10,top:20})};
navigation.installEvents();
function assertBoundedCamera(map,camera,message){
  assert(Object.values(camera).every(Number.isFinite),`${message}: camera coordinates must remain finite`);
  const rect=map.availableRect(),bounds=map.navigationBounds();
  const lower=screenToWorld(rect.left,rect.top,camera,map.width,map.height),upper=screenToWorld(rect.right,rect.bottom,camera,map.width,map.height);
  for(const axis of ['x','y']){
    const minimum=bounds[axis==='x'?'minX':'minY'],maximum=bounds[axis==='x'?'maxX':'maxY'];
    if(upper[axis]-lower[axis]<=maximum-minimum+1e-7){
      assert(lower[axis]>=minimum-1e-7&&upper[axis]<=maximum+1e-7,`${message}: the usable ${axis} viewport must stay inside the map`);
    }else{
      assert(Math.abs((lower[axis]+upper[axis]-minimum-maximum)/2)<1e-7,`${message}: a viewport larger than the map must remain centered on ${axis}`);
    }
  }
}
const fullNavigationBounds={...navigation.navigationBounds()};
assert(fullNavigationBounds.minX<-1200&&fullNavigationBounds.maxX>1200&&fullNavigationBounds.minY<-900&&fullNavigationBounds.maxY>900,'Pan bounds must include padding outside every outer game');
const unchangedCamera={...navigation.camera};
assert.equal(navigation.constrainPan(unchangedCamera),unchangedCamera,'An already bounded camera must keep its object identity');
const unboundedCamera={x:1e9,y:-1e9,zoom:2},originalUnboundedCamera={...unboundedCamera};
const boundedCamera=navigation.constrainPan(unboundedCamera);
assert.notEqual(boundedCamera,unboundedCamera,'Clamping must return a corrected camera');
assert.deepEqual(unboundedCamera,originalUnboundedCamera,'Clamping must not mutate a supplied camera');
assertBoundedCamera(navigation,boundedCamera,'Direct camera correction');
for(const key of ['ArrowLeft','ArrowRight','ArrowUp','ArrowDown']){
  for(let i=0;i<300;i++)navigationEvents.keydown({key,preventDefault(){}});
  assertBoundedCamera(navigation,navigation.targetCamera,`${key} repeated navigation`);
  const stopped={...navigation.targetCamera};
  for(let i=0;i<40;i++)navigationEvents.keydown({key,preventDefault(){}});
  assert.deepEqual(navigation.targetCamera,stopped,`${key} must stop without accumulating drift at its map edge`);
}
for(const [dx,dy] of [[1e6,0],[-1e6,0],[0,1e6],[0,-1e6]]){
  let x=0,y=0;navigationEvents.pointerdown({clientX:x,clientY:y,pointerId:1});
  for(let i=0;i<3;i++){x+=dx;y+=dy;navigationEvents.pointermove({clientX:x,clientY:y});}
  assertBoundedCamera(navigation,navigation.targetCamera,'Repeated drag at a map edge');
  assertBoundedCamera(navigation,navigation.camera,'Immediate dragged camera');
  const stopped={...navigation.targetCamera};x+=dx;y+=dy;navigationEvents.pointermove({clientX:x,clientY:y});
  assert.deepEqual(navigation.targetCamera,stopped,'Dragging farther past an edge must not accumulate drift');
  navigationEvents.pointerup({clientX:x,clientY:y});
}
for(const node of navigation.nodes)node.visible=false;
navigation.panBounds=null;
assert.deepEqual(navigation.navigationBounds(),fullNavigationBounds,'An empty filter must preserve full-map pan limits');
navigation.nodes[0].visible=true;navigation.panBounds=null;
assert.deepEqual(navigation.navigationBounds(),fullNavigationBounds,'A single visible match must preserve full-map pan limits');
navigation.targetCamera={x:1e9,y:-1e9,zoom:2};navigation.camera={...navigation.targetCamera};
navigation.constrainZoom();
assertBoundedCamera(navigation,navigation.camera,'Zoom correction of the current camera');
assertBoundedCamera(navigation,navigation.targetCamera,'Zoom correction of the destination camera');
navigation.zoom(1e-12);
assert.equal(navigation.targetCamera.zoom,navigation.minimumZoom(),'Bounded panning must retain the shared zoom-out limit');
assertBoundedCamera(navigation,navigation.targetCamera,'Zoom-out from a map edge');
const stoppedOverview={...navigation.targetCamera};
for(let i=0;i<40;i++)navigation.zoom(.01);
assert.deepEqual(navigation.targetCamera,stoppedOverview,'Zoom-out at the limit must keep a bounded overview stable');
navigation.zoom(1e9);
assert.equal(navigation.targetCamera.zoom,256,'Pan boundaries must preserve the full individual-game zoom range');
assertBoundedCamera(navigation,navigation.targetCamera,'Deep zoom at a map edge');

const movingNavigation=Object.create(GameMap.prototype);
movingNavigation.width=1400;movingNavigation.height=900;movingNavigation.availableRect=navigation.availableRect;
movingNavigation.nodes=[{x:-3600,y:-2400,fromX:-3600,fromY:-2400,targetX:600,targetY:200},{x:-2400,y:-1400,fromX:-2400,fromY:-1400,targetX:900,targetY:400}];
movingNavigation.layoutAnimating=true;movingNavigation.animationStart=0;movingNavigation.animationDuration=100;
movingNavigation.camera={x:-3000,y:-1800,zoom:2};movingNavigation.targetCamera={...movingNavigation.camera};
movingNavigation.spatialIndex={rebuild(){}};movingNavigation.rebuildRegions=()=>{};movingNavigation.draw=()=>{};movingNavigation.reducedMotion=true;
const transitionBounds=movingNavigation.navigationBounds();
assert(transitionBounds.minX<=-3600&&transitionBounds.minY<=-2400&&transitionBounds.maxX>=900&&transitionBounds.maxY>=400,'Reflow pan limits must include both the current map and its destination');
const previousAnimationFrame=globalThis.requestAnimationFrame;globalThis.requestAnimationFrame=()=>0;
try{
  const animatedCamera=Object.create(GameMap.prototype);
  animatedCamera.width=1400;animatedCamera.height=900;animatedCamera.nodes=navigation.nodes;
  animatedCamera.availableRect=()=>({left:940,top:520,right:1320,bottom:850});
  animatedCamera.camera=animatedCamera.constrainPan({x:-1e9,y:-1e9,zoom:.5});
  animatedCamera.targetCamera=animatedCamera.constrainPan({x:-1e9,y:-1e9,zoom:256});
  animatedCamera.draw=()=>{};animatedCamera.tick(16);
  assert(animatedCamera.camera.zoom>.5&&animatedCamera.camera.zoom<256,'The animation fixture must inspect an intermediate zoom frame');
  assertBoundedCamera(animatedCamera,animatedCamera.camera,'Intermediate zoom animation behind asymmetric chrome');
  assertBoundedCamera(animatedCamera,animatedCamera.targetCamera,'Animated zoom destination');
  movingNavigation.tick(100);
  assert.equal(movingNavigation.layoutAnimating,false,'The reflow fixture must finish its movement');
  const settledBounds=movingNavigation.navigationBounds();
  assert(settledBounds.minX>0&&settledBounds.minY>0,'A finished reflow must release the old map extents from its pan cache');
  assertBoundedCamera(movingNavigation,movingNavigation.camera,'Settled reflow camera');
  assertBoundedCamera(movingNavigation,movingNavigation.targetCamera,'Settled reflow destination');
}finally{if(previousAnimationFrame===undefined)delete globalThis.requestAnimationFrame;else globalThis.requestAnimationFrame=previousAnimationFrame;}

for(const nodes of [undefined,[],[{targetX:NaN,targetY:0},{targetX:0,targetY:Infinity}]]){
  const emptyNavigation=Object.create(GameMap.prototype);
  emptyNavigation.nodes=nodes;emptyNavigation.width=1400;emptyNavigation.height=900;emptyNavigation.availableRect=navigation.availableRect;
  const camera={x:42,y:-84,zoom:1};
  assert.equal(emptyNavigation.navigationBounds(),null,'Missing or invalid map coordinates must have no pan bounds');
  assert.equal(emptyNavigation.constrainPan(camera),camera,'Missing or invalid map data must leave a finite camera unchanged');
}

function openingMap(reducedMotion=false){
  const camera={x:40,y:70,zoom:2},layoutEvents=[],uploads=[];
  const rebuilds={spatial:0,regions:0};
  const map=Object.assign(Object.create(GameMap.prototype),{
    width:1200,height:800,camera:{...camera},targetCamera:{...camera},viewMode:'overview',reducedMotion,
    availableRect:()=>({left:300,top:120,right:1160,bottom:720}),
    nodes:[{x:250,y:50},{x:-500,y:330},{x:120,y:-540}].map(({x,y},index)=>({
      id:`opening-${index}`,index,x,y,targetX:x,targetY:y,fromX:x,fromY:y,region:[0,5,7][index],visible:index!==2,
    })),
    gpu:{available:true,updateNodes(nodes){uploads.push(nodes.map(({fromX,fromY,targetX,targetY})=>[fromX,fromY,targetX,targetY]));}},
    tooltip:{hidden:false},layoutProgress:1,
    spatialIndex:{rebuild(){rebuilds.spatial++;},queryLandmarks:()=>[0,1]},refreshNeighbors(){},rebuildRegions(){rebuilds.regions++;},updateSemanticCenters(){},
    resetView(animate){assert.equal(animate,false,'The opening camera must be framed before the dots move');},
    constrainPan:camera=>camera,constrainZoom(){},zoomOutCamera:()=>({zoom:.1}),draw(){},
    onLayoutAnimation:active=>layoutEvents.push(active),
  });
  return {map,camera,layoutEvents,uploads,rebuilds};
}
const storedFrame=globalThis.requestAnimationFrame;
globalThis.requestAnimationFrame=()=>0;
try{
  for(const wanted of [undefined,{coordinates:new Float32Array([210,100,-270,490,510,-220])}]){
    const {map,camera,layoutEvents,uploads,rebuilds}=openingMap();
    const destinations=wanted?[[210,100],[-270,490],[510,-220]]:map.nodes.map(({x,y})=>[x,y]);
    map.startEntrance(wanted);
    const initialRebuilds={...rebuilds};
    assert(map.entranceAnimating&&map.layoutAnimating);
    assert.equal(map.layoutProgress,0);
    assert.deepEqual(map.camera,camera,'Launching dots must preserve the opening camera');
    assert.deepEqual(map.nodes.map(({targetX,targetY})=>[targetX,targetY]),destinations);
    const origins=map.nodes.map(node=>map.nodePosition(node));
    assert(origins.every(origin=>{
      const {x,y}=map.toScreen(origin.x,origin.y);
      return x<0||y<0||x>map.width||y>map.height;
    }),'Every stream must begin just outside the screen');
    assert.notEqual(map.nodes[1].flight.delay,map.nodes[0].flight.delay,'Category streams must launch in waves');
    assert.deepEqual(uploads.at(-1).map(row=>row.slice(0,2)),origins.map(({x,y})=>[x,y]),'WebGL must use the same origins as Canvas');
    assert.equal(map.hitTest(0,0),null,'Points must settle before picking resumes');
    map.tick(1000);
    assert.equal(map.layoutProgress,0,'The opening animation clock must start with its first rendered frame');
    assert.deepEqual(map.camera,camera,'The first flight frame must use the wide view');
    const {bendX,bendY,delay}=map.nodes[0].flight;
    map.tick(map.animationStart+map.animationDuration*(delay+ENTRANCE_FLIGHT_SPAN/2));
    const [x,y]=destinations[0];
    const middle=map.nodePosition(map.nodes[0]);
    const [curl]=map.entranceFlight.pattern;
    assert(Math.abs(middle.x-(origins[0].x+x)/2-bendX*curl)<1e-8&&Math.abs(middle.y-(origins[0].y+y)/2-bendY*curl)<1e-8,'The midpoint must follow the selected curve');
    const [earlier,later]=map.nodes.slice(0,2).sort((a,b)=>a.flight.delay-b.flight.delay);
    const betweenArrivals=ENTRANCE_FLIGHT_SPAN+(earlier.flight.delay+later.flight.delay)/2;
    map.tick(map.animationStart+map.animationDuration*betweenArrivals);
    const distanceToTarget=node=>{
      const point=map.nodePosition(node);
      return Math.hypot(point.x-node.targetX,point.y-node.targetY);
    };
    assert(distanceToTarget(earlier)<1e-8,'Earlier streams can land while later streams are still moving');
    assert(distanceToTarget(later)>1e-8);
    map.tick(map.animationStart+map.animationDuration+1);
    assert.equal(map.layoutAnimating,false);
    assert.equal(map.entranceAnimating,false);
    assert.deepEqual(map.nodes.map(({x,y})=>[x,y]),destinations);
    assert.deepEqual(map.camera,camera,'The final frame must land exactly at the wide view');
    assert.deepEqual(rebuilds,initialRebuilds,'The opening must reuse its settled spatial data');
    assert.deepEqual(layoutEvents,[true,false],'Each opening must start and settle once');
  }

  // On a first visit the tour closes Refine between planning the paths and
  // painting the first frame. The right-hand stream still has to enter from outside.
  const {map:tour}=openingMap();
  const rect=tour.availableRect();
  tour.availableRect=()=>rect;
  delete tour.resetView;
  delete tour.constrainZoom;
  const rightStream=tour.nodes[2];
  Object.assign(rightStream,{visible:true,region:3});
  tour.startEntrance();
  rect.left=40;
  tour.constrainZoom({reframeOverview:true});
  tour.tick(1000);
  assert(tour.screenNode(rightStream).x>tour.width+30,'Closing Refine must keep the waiting stream and its glow offscreen');
  tour.width=1600;
  rect.right=1560;
  tour.tick(1000+tour.animationDuration*rightStream.flight.delay);
  assert(tour.screenNode(rightStream).x>tour.width+30,'Resizing during a delay must keep the launch outside the new viewport');
  tour.tick(1000+tour.animationDuration*(rightStream.flight.delay+.001));
  assert(tour.screenNode(rightStream).x>tour.width,'The first movement must start outside the screen');

  const entropy=globalThis.crypto;
  const originalRandom=Object.getOwnPropertyDescriptor(entropy,'getRandomValues');
  try{
    const samples=[[.08,.2],[.081,.2],[.25,.8],[.49,.5],[.72,.4],[.9,.7]];
    const launches=samples.map(([phase,gain])=>{
      Object.defineProperty(entropy,'getRandomValues',{configurable:true,value:values=>{
        values.set([Math.floor(phase*2**32),Math.floor(gain*2**32)]);
        return values;
      }});
      const {map,camera}=openingMap();
      const destinations=map.nodes.map(({x,y})=>[x,y]);
      map.startEntrance();
      const center=map.toWorld(730,420);
      const slots=map.nodes.map(({fromX,fromY,flight})=>({fromX,fromY,flight:{...flight}}));
      map.tick(1000);
      map.tick(1000+map.animationDuration*.43);
      const midCamera={...map.camera};
      const inFlight=map.nodes.map(node=>map.nodePosition(node));
      assert(midCamera.zoom>camera.zoom&&midCamera.zoom<=camera.zoom*1.08,'The push-in must stay modest');
      const anchor=map.toScreen(center.x,center.y);
      assert(Math.hypot(anchor.x-730,anchor.y-420)<1e-8,'The opening zoom must keep the map centered');
      assert.deepEqual(map.targetCamera,camera,'Camera movement must preserve the wide destination');
      map.tick(1000+map.animationDuration+1);
      assert.deepEqual(map.camera,camera,'Every camera move must return to the wide overview');
      assert.deepEqual(map.nodes.map(({x,y})=>[x,y]),destinations,'Every launch must settle on the same coordinates');
      return {slots,inFlight,midCamera};
    });
    assert.equal(new Set(launches.map(({inFlight})=>JSON.stringify(inFlight))).size,samples.length,'Nearby random inputs must produce distinct flight curves');
    for(const launch of launches.slice(1)){
      assert.deepEqual(launch.slots,launches[0].slots,'Flight shapes must share the same launch slots and timing');
      assert.deepEqual(launch.midCamera,launches[0].midCamera,'The centered zoom must be consistent across randomized launches');
    }
  }finally{if(originalRandom)Object.defineProperty(entropy,'getRandomValues',originalRandom);else delete entropy.getRandomValues;}

  const pinned=openingMap().map;
  pinned.theme='atlas';
  pinned.regions=[{x:40,y:70,i:0,category:true,label:'Action & Combat'},{x:175,y:115,i:1,category:true,label:'Role-Playing'}];
  pinned.terrainRegions=[{x:-80,y:165,i:4,cartographyAnchor:{i:2}}];
  const pinDraws=[],pinCtx={save(){},restore(){},measureText(text){return {width:text.length*7};}};
  pinned.themeIcons={draw(_ctx,theme,x,y,size,variant){pinDraws.push({theme,x,y,size,variant});return true;}};
  pinned.startEntrance();
  pinned.drawThemePins(pinCtx,[],[],null);
  assert.equal(pinDraws.length,0,'Theme pins must start offscreen');
  const planned=pinned.entranceFlight.pins.routes;
  assert.equal(planned.length,3,'The first frame must plan the same theme pins as a settled overview');
  pinned.layoutProgress=planned[0].route.flight.delay+ENTRANCE_FLIGHT_SPAN*.73;
  pinned.drawThemePins(pinCtx,[],[],null);
  assert(pinDraws.some(pin=>pin.variant===0&&Math.hypot(pin.x-planned[0].pin.x,pin.y-planned[0].pin.y)>5),'Region symbols must move on screen before they land');
  pinned.layoutProgress=1;
  pinDraws.length=0;
  pinned.drawThemePins(pinCtx,[],[],null);
  const landing=pinDraws.slice();
  pinned.finishLayoutAnimation();
  pinDraws.length=0;
  const settledObstacles=[];
  pinned.drawCategoryLabels(pinCtx,settledObstacles,{measureOnly:true});
  pinned.drawThemePins(pinCtx,settledObstacles,[],null);
  assert.deepEqual(landing,pinDraws,'Traveling pins must land exactly where settled pins are drawn');

  const {map}=openingMap();
  map.startEntrance();
  const bounds=map.navigationBounds();
  map.tick(1000);
  map.tick(1000+map.animationDuration*.42);
  const inFlight=map.nodes.map(node=>map.nodePosition(node));
  assert.deepEqual(map.navigationBounds(),bounds,'The launch paths must never expand the camera bounds');
  map.viewMode='manual';
  map.setPositions({coordinates:new Float32Array([0,10,20,30,40,50])});
  assert.equal(map.entranceAnimating,false);
  assert.deepEqual(map.nodes.map(node=>map.nodePosition(node)),inFlight,'A layout change must take over from the current point positions');

  const manual=openingMap().map;
  manual.startEntrance();
  manual.tick(1000);
  manual.tick(1000+manual.animationDuration*.43);
  const liveZoom=manual.camera.zoom;
  manual.zoom(1.3);
  assert.equal(manual.targetCamera.zoom,liveZoom*1.3,'Zoom controls must take over from the current camera');
  manual.tick(1000+manual.animationDuration+1);
  assert.equal(manual.targetCamera.zoom,liveZoom*1.3,'The cinematic camera must not override user navigation');

  const linked=openingMap();
  linked.map.viewMode='focused';
  linked.map.startEntrance();
  linked.map.tick(1000);
  linked.map.tick(1000+linked.map.animationDuration*.43);
  assert.deepEqual(linked.map.camera,linked.camera,'An opening game link must keep its camera');
}finally{if(storedFrame===undefined)delete globalThis.requestAnimationFrame;else globalThis.requestAnimationFrame=storedFrame;}
for(const {reducedMotion,gpuAvailable} of [{reducedMotion:true,gpuAvailable:true},{reducedMotion:false,gpuAvailable:false}]){
  const opening=openingMap(reducedMotion);
  opening.map.gpu.available=gpuAvailable;
  opening.map.startEntrance({coordinates:new Float32Array([0,10,20,30,40,50])});
  assert(!opening.map.layoutAnimating,'Reduced motion and CPU fallback must settle directly without a flight');
  assert.deepEqual(opening.map.nodes.map(({x,y})=>[x,y]),[[0,10],[20,30],[40,50]]);
  assert.deepEqual(opening.layoutEvents,[]);
}
console.log('Rendering checks passed: spatial queries, growing deep-zoom dots and matching picking, annotations, anchored navigation, bounded zoom and pan controls, responsive occupied-map framing, measured chrome, and opening motion.');
