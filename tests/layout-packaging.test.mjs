import assert from 'node:assert/strict';
import fs from 'node:fs';
import crypto from 'node:crypto';
import {buildOverviewGeometry,compactIslands} from '../dist/layout-geometry.js';
import {readDynamicGraph,generateDynamicLayout} from '../dist/dynamic-layout-worker.js';
import {findCategoryAnchors} from '../dist/category-anchors.js';
import {GameMap,overviewBounds} from '../dist/map-engine.js';
import {SpatialIndex,worldToScreen} from '../dist/spatial-index.js';

const root=new URL('../dist/client/',import.meta.url),read=name=>fs.readFileSync(new URL(name,root));
const manifest=JSON.parse(read('runtime-manifest.json'));
const mapBytes=read(manifest.mapUrl.slice(1)),coordinates=new Float32Array(mapBytes.buffer.slice(mapBytes.byteOffset,mapBytes.byteOffset+mapBytes.byteLength));
const index=JSON.parse(read(manifest.indexUrl.slice(1))),layout=JSON.parse(fs.readFileSync(new URL('../dist/data/layout.json',import.meta.url)));
const raw=Float32Array.from(index.rows.flatMap(row=>layout.positions[row[0]]));
const compacted=compactIslands(raw).coordinates,overview=buildOverviewGeometry(raw);
assert.deepEqual(coordinates,overview.coordinates,'The packaged overview must compact island gaps and space crowded points');
assert.deepEqual(manifest.regions,overview.transformRegions(layout.regions),'Labels must follow the arranged islands');

const nodesFor=points=>index.rows.map((row,i)=>{
  const x=points[i*2],y=points[i*2+1];
  return {index:i,region:row[6],visible:true,x,y,targetX:x,targetY:y};
});
const originalNodes=nodesFor(compacted),nodes=nodesFor(coordinates);
for(let i=0;i<nodes.length;i++)assert(Math.hypot(nodes[i].x-originalNodes[i].x,nodes[i].y-originalNodes[i].y)<2.501,'Point spacing must preserve each island footprint');
const crowdedCount=points=>{
  const spatial=new SpatialIndex(.5).rebuild(points);
  return points.filter((point,index)=>spatial.nearest(point.x,point.y,.5,(_,candidate)=>candidate!==index)>=0).length;
};
assert(crowdedCount(nodes)<crowdedCount(originalNodes)*.25,'The packaged layout must substantially reduce close overlaps');

function openingCounts(points,width,height){
  const map=Object.assign(Object.create(GameMap.prototype),{width,height,nodes:points});
  map.resetView(false);
  const rect=map.availableRect();
  let inViewport=0,unobscured=0;
  for(const node of points){
    const {x,y}=worldToScreen(node.x,node.y,map.camera,width,height);
    if(x>=0&&x<=width&&y>=0&&y<=height)inViewport++;
    if(x>=rect.left&&x<=rect.right&&y>=rect.top&&y<=rect.bottom)unobscured++;
  }
  return {inViewport,unobscured};
}
for(const [width,height] of [[390,844],[802,866],[1440,900],[1920,800]]){
  const before=openingCounts(originalNodes,width,height),after=openingCounts(nodes,width,height);
  assert(after.inViewport/nodes.length>=.97&&after.unobscured/nodes.length>=.95,`The opening map must show the full central atlas at ${width} × ${height}`);
  assert(Math.abs(before.inViewport-after.inViewport)/nodes.length<.0015,`Opening viewport coverage must stay within 0.15 percentage points at ${width} × ${height}`);
  assert(Math.abs(before.unobscured-after.unobscured)/nodes.length<.003,`Unobscured opening coverage must stay within 0.3 percentage points at ${width} × ${height}`);
}
const dynamic=JSON.parse(read('data/dynamic-layout.json'));
for(const part of dynamic.parts)assert.equal(crypto.createHash('sha256').update(read('data/'+part.url)).digest('hex'),part.sha256,'Repacked graph parts must retain valid integrity hashes');
const bytes=Buffer.concat(dynamic.parts.map(part=>read('data/'+part.url)));
const graph=readDynamicGraph(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength));
assert.equal(layout.modelVersion,manifest.modelVersion,'The layout features must use the catalog scoring model');
assert.equal(graph.meta.modelVersion,manifest.modelVersion,'The interactive map must use the catalog scoring model');
assert.deepEqual(graph.base,coordinates,'Interactive presets must start from the same spaced overview');
assert.deepEqual(await generateDynamicLayout(graph,graph.meta.defaultWeights),coordinates,'Balanced must restore the packaged overview exactly');
const anchors=findCategoryAnchors(nodes);
assert.equal(anchors.length,8,'Every broad category must have a representative neighborhood in the shipped overview');
for(const anchor of anchors){
  assert.equal(nodes[anchor.anchorIndex].region,anchor.i,'A category title must be anchored to an actual member of that category');
  const nearest=nodes.map(node=>({region:node.region,distance:(node.x-anchor.x)**2+(node.y-anchor.y)**2})).sort((a,b)=>a.distance-b.distance).slice(0,30);
  assert(nearest.filter(node=>node.region===anchor.i).length>=18,`Category ${anchor.i} must label its own neighborhood, rather than a nearby unrelated cluster`);
}

const rect={left:321,top:109,right:1408,bottom:814};
const desktop=Object.assign(Object.create(GameMap.prototype),{width:1440,height:900,nodes,availableRect:()=>rect});
const occupied=overviewBounds(nodes);
const worldCenter=(occupied.minX+occupied.maxX)/2;
const assertCentered=camera=>{
  const {x}=worldToScreen(worldCenter,0,camera,desktop.width,desktop.height);
  assert(Math.abs(x-(rect.left+rect.right)/2)<1e-6,
    'The occupied map must center in its usable area, even with a distant category anchor');
  for(const anchor of anchors){
    const point=worldToScreen(anchor.x,anchor.y,camera,desktop.width,desktop.height);
    assert(point.x>=rect.left-1e-8&&point.x<=rect.right+1e-8&&point.y>=rect.top-1e-8&&point.y<=rect.bottom+1e-8,
      'Centering must keep representative category islands in the opening view');
  }
};
desktop.resetView(false);
assertCentered(desktop.camera);
rect.left=32;
desktop.constrainZoom({reframeOverview:true});
assertCentered(desktop.targetCamera);
// The tour and theme picker can change the available area in the middle of
// the entrance, before the camera has settled. Reset must give the same result.
desktop.entranceAnimating=desktop.entranceZooming=true;
for(const theme of ['galaxy','tsushima','skyrim']){
  desktop.theme=theme;
  for(const [left,right] of [[321,1028],[32,1028],[32,1408],[321,1408]]){
    Object.assign(rect,{left,right});
    desktop.syncOverview(rect);
    assertCentered(desktop.targetCamera);
    assert(desktop.entranceZooming,'Automatic framing must keep the entrance motion');
    const framed={...desktop.targetCamera};
    desktop.resetView(false);
    assert.deepEqual(desktop.camera,framed,'Changing a panel or theme mid-entrance must match a fresh reset');
  }
}
desktop.entranceAnimating=desktop.entranceZooming=false;
desktop.zoom(.01);
rect.left=32;
desktop.syncOverview(rect);
assertCentered(desktop.targetCamera);
assert.equal(desktop.targetCamera.zoom,desktop.minimumZoom(),'Closing a panel keeps a fully zoomed-out overview wide');
for(const mode of ['manual','focused']){
  desktop.viewMode=mode;
  const camera=desktop.targetCamera={x:1240,y:310,zoom:4};
  desktop.syncOverview({...rect,right:1028});
  assert.deepEqual(desktop.targetCamera,camera,'Panel changes must preserve an intentional camera position');
}
console.log('Layout packaging checks passed: compact and spaced overview, stable opening coverage, identical interactive base, exact Balanced reset, and locally representative category anchors.');
