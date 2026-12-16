import assert from 'node:assert/strict';
import {GameMap} from '../dist/map-engine.js';
import {SpatialIndex,worldToScreen} from '../dist/spatial-index.js';

const placements=[
  ['selected',0,0],['b',-1,0],['a',1,0],['c',0,2],['d',0,3],['e',4,0],
  ['outside-circle',7,7],['too-distant',9,0],['isolated',50,50],['isolated-2',71,71],
];
const nodes=placements.map(([id,x,y],index)=>({
  id,index,x,y,targetX:x,targetY:y,visible:true,popularity:0,game:{id,name:id},
}));
const updates=[],animationStates=[];
const map=Object.assign(Object.create(GameMap.prototype),{
  nodes,nodeById:new Map(nodes.map(node=>[node.id,node])),spatialIndex:new SpatialIndex().rebuild(nodes),
  selectedId:null,recommendationIds:[],neighborIds:[],neighborPreviewId:null,
  onNeighbors(games){updates.push(games.map(game=>game.id));},
  onLayoutAnimation(animating){animationStates.push(animating);},
  width:1000,height:800,reducedMotion:true,camera:{x:0,y:0,zoom:1},targetCamera:{x:0,y:0,zoom:1},
  availableRect:()=>({left:140,top:75,right:760,bottom:650}),gpu:{updateNodes(){},setStates(){}},
  palette:{bg:'#101820',text:'#dfedf4'},tooltip:{hidden:true},rebuildRegions(){},draw(){},
});
const select=(id,recommended=[])=>map.setSelection(map.nodeById.get(id)?.game,recommended.map(id=>({id})));

select('selected');
assert.deepEqual(updates.at(-1),['a','b','c','d'],'A fixed world-space cutoff and stable ties produce the first four closest dots');
const overviewTarget={...map.targetCamera};
map.focusGame('selected');
const center=worldToScreen(0,0,map.targetCamera,map.width,map.height);
const nearest=worldToScreen(1,0,map.targetCamera,map.width,map.height);
assert.deepEqual(center,{x:450,y:362.5},'Selecting a game centers it in the space between the panels');
assert(nearest.x-center.x>=28,'Selection zoom separates nearby dots by enough space to see their halos');
assert.deepEqual(map.camera,map.targetCamera,'Reduced motion applies the full close-up immediately');
const startCamera=map.constrainPan({...overviewTarget,zoom:map.minimumZoom()});
const animated=Object.assign(Object.create(GameMap.prototype),map,{
  reducedMotion:false,camera:{...startCamera},targetCamera:{...startCamera},
});
animated.focusGame('selected');
animated.tick(0);
assert.deepEqual(animated.camera,startCamera,'Selection starts from the already rendered camera');
animated.tick(16);
assert(animated.camera.zoom<startCamera.zoom*1.02,'The first zoom step must ease in gently');
for(let t=32;t<=1500;t+=16)animated.tick(t);
assert.deepEqual(animated.camera,animated.targetCamera,'The eased close-up reaches the same final framing');

const closeUpZoom=animated.camera.zoom;
animated.focusGame('isolated-2');
for(let t=1600;t<=1840;t+=16)animated.tick(t);
assert(animated.camera.zoom<closeUpZoom,'Crossing several screens from a close-up pulls back while traveling');
const liveZoom=animated.camera.zoom;
animated.zoom(1.2);
assert.equal(animated.targetCamera.zoom,liveZoom*1.2,'Manual zoom takes over from the current frame');
for(let t=1856;t<=3600;t+=16)animated.tick(t);
assert.equal(animated.camera.zoom,liveZoom*1.2,'The pending selection cannot resume after manual navigation');

map.camera={...overviewTarget};
map.targetCamera=overviewTarget;
const initialUpdateCount=updates.length;
select('selected',['d','too-distant']);
assert.deepEqual(map.recommendationIds,['d','too-distant']);
map.zoom(2);
assert.equal(updates.length,initialUpdateCount,'Camera and ranking changes do not republish neighbors');

map.setNeighborPreview('d');
assert.equal(map.neighborPreviewId,'d');
map.setFilter(game=>!['a','b','c','d'].includes(game.id));
assert.equal(map.neighborPreviewId,null);
assert.deepEqual(updates.at(-1),['e'],'Filtered dots and points outside the circle are omitted');
map.setFilter(()=>true);

const nextPositions=Object.fromEntries(placements.map(([id,x,y])=>[id,[x,y]]));
nextPositions.a=[20,0];nextPositions.e=[.5,0];
map.setPositions(nextPositions);
assert.deepEqual(animationStates,[true]);
assert.deepEqual(map.neighborIds,['a','b','c','d'],'Neighbors do not change before the layout settles');
map.setFilter(game=>game.id!=='c');
assert.deepEqual(updates.at(-1),['a','b','d'],'Filtering a moving map removes freshly hidden dots immediately');
assert.equal(map.focusNeighbors(),false,'Zoom waits for settled positions');
const previousRequest=globalThis.requestAnimationFrame;
globalThis.requestAnimationFrame=()=>0;
try{
  map.animationStart=31.02; // (31.02 + 1) - 31.02 rounds down, even on the last frame.
  map.tick(map.animationStart+map.animationDuration);
}finally{
  if(previousRequest===undefined)delete globalThis.requestAnimationFrame;
  else globalThis.requestAnimationFrame=previousRequest;
}
assert.deepEqual(updates.at(-1),['e','b','d'],'Settling recomputes distances using the new map');
assert.deepEqual(animationStates,[true,false]);
assert.equal(map.focusNeighbors(),true);

const rect=map.availableRect();
for(const id of ['selected',...map.neighborIds]){
  const node=map.nodeById.get(id),point=worldToScreen(node.x,node.y,map.targetCamera,map.width,map.height);
  assert.ok(point.x>rect.left&&point.x<rect.right&&point.y>rect.top&&point.y<rect.bottom,'Zoom frames the complete cluster');
}
const arcs=[];
const ctx={save(){},restore(){},beginPath(){},stroke(){},setLineDash(dash){assert.deepEqual(dash,[2,3]);},arc(x,y,radius){arcs.push({x,y,radius});}};
map.camera.zoom=.8;
map.drawNeighborRings(ctx,map.nodeById.get('selected'),new Set(['d']));
assert.equal(arcs.length,1,'Overlapping dots share one dashed halo');
arcs.length=0;
map.camera.zoom=100;
map.drawNeighborRings(ctx,map.nodeById.get('selected'),new Set(['d']));
assert.equal(arcs.length,3,'Zoomed dots receive individual dashed rings, including a ranked match');

select('selected',['b']);
const cluster=[
  ['b',-.16,.07],['d',-.21,-.01],['e',0,-.08],['a',.09,-.03],
];
for(const [id,x,y] of cluster)Object.assign(map.nodeById.get(id),{x,y,popularity:.9});
map.spatialIndex.rebuild(nodes);
map.refreshNeighbors();
arcs.length=0;
map.camera.zoom=256;
map.drawNeighborRings(ctx,map.nodeById.get('selected'),new Set(['b']));
assert.equal(arcs.length,4,'Readable centers stay separate even when large deep-zoom glyphs overlap');

select('isolated');
const isolatedUpdateCount=updates.length;
select('isolated-2');
assert.deepEqual(updates.slice(isolatedUpdateCount),[[]],'A new selection with the same empty membership still notifies the panel');
select(null);
assert.deepEqual(map.neighborIds,[]);
console.log('Map neighbor checks passed: ranking, radius, filters, layout changes, framing, and dashed markers.');
