import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createGlobeProjection,globeAngles,globeView,projectGlobePoint} from '../dist/globe-projection.js';
import {AtlasGlobeView,projectionLabelOpacity} from '../dist/atlas-globe-view.js';

const vectorLength=({x,y,z})=>Math.hypot(x,y,z);
const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z);
const zeroView=globeView(0,0);
assert.deepEqual(projectGlobePoint({x:.2,y:.3,z:.4},zeroView),{x:.2,y:-.3,z:.4},'North points up on the screen');

const empty=createGlobeProjection([]);
assert.deepEqual(empty.toSphere(0,0),{x:0,y:0,z:1},'The uncalibrated origin faces the viewer');
const samePoint=Array.from({length:100},()=>({targetX:9,targetY:12}));
assert.deepEqual(createGlobeProjection(samePoint).toSphere(9,12),{x:0,y:0,z:1},'Coincident games keep their location');

const client=new URL('../dist/client/',import.meta.url);
const manifest=JSON.parse(readFileSync(new URL('runtime-manifest.json',client)));
const bytes=readFileSync(new URL(manifest.mapUrl.slice(1),client));
const nodes=Array.from({length:manifest.count},(_,i)=>({targetX:bytes.readFloatLE(8*i),targetY:bytes.readFloatLE(8*i+4)}));
const globe=createGlobeProjection(nodes);
const reordered=createGlobeProjection([...nodes].reverse().map(node=>({...node,visible:false})));
const span=globe.scale;

const octants=Array(8).fill(0);
const cells=Array(32).fill(0);
for(const [index,{targetX,targetY}] of nodes.entries()){
  const point=globe.toSphere(targetX,targetY);
  assert(Math.abs(vectorLength(point)-1)<1e-12,'Every game projects to the sphere surface');
  const octant=Number(point.x<0)+2*Number(point.y<0)+4*Number(point.z<0);
  octants[octant]++;
  const bearing=(Math.atan2(point.y,point.x)/(2*Math.PI)+1)%1;
  const band=Math.min(3,Math.floor(2*(1-point.z)));
  cells[band*8+Math.floor(bearing*8)]++;

  if(index%401!==0)continue;
  assert.deepEqual(point,reordered.toSphere(targetX,targetY),'Filter state and catalog order cannot move games around the sphere');
  const {yaw,pitch}=globeAngles(point);
  const projected=projectGlobePoint(point,globeView(yaw,pitch));
  assert(distance(projected,{x:0,y:0,z:1})<1e-12,'Turning toward a game puts it on the camera axis');
  const rolled=projectGlobePoint(point,globeView(yaw+.31,pitch-.81));
  assert(Math.abs(vectorLength(rolled)-1)<1e-12,'Rotation must preserve the sphere radius');
}

const justAbove=globe.toSphere(globe.centerX+span*.8,globe.centerY-1e-8);
const justBelow=globe.toSphere(globe.centerX+span*.8,globe.centerY+1e-8);
assert(distance(justAbove,justBelow)<1e-6,'Bearings on either side of the angular wrap are near on the globe');

const octantAverage=nodes.length/8;
for(const count of octants)assert(count>=octantAverage*.75&&count<=octantAverage*1.25,
  `Every equal-area octant must have a comparable game population: ${octants.join(', ')}`);
const cellAverage=nodes.length/32;
for(const count of cells)assert(count>=cellAverage*.33&&count<=cellAverage*1.7,
  `Subdividing the globe should not reveal unpopulated or heavily overloaded cells: ${cells.join(', ')}`);

const transition=Object.assign(Object.create(AtlasGlobeView.prototype),{amount:0});
assert.equal(projectionLabelOpacity(0),0);
assert.equal(projectionLabelOpacity(1),1);
assert.equal(projectionLabelOpacity(.5),0,'Labels stay clear of the fastest part of the fold');
const alphas=Array.from({length:101},(_,i)=>projectionLabelOpacity(i/100));
assert(alphas.every((alpha,i)=>i===0||alpha>=alphas[i-1]&&alpha-alphas[i-1]<.035),
  'Globe labels ease continuously in both directions');
assert(alphas.every((alpha,i)=>!alpha||!alphas[100-i]),'Flat and globe labels never overlap');
assert(alphas[100]-alphas[99]<.002,'The fade eases into the settled label');
transition.setOpen(true,false);
transition.tick(0);
transition.tick(1800);
assert(transition.amount>0&&transition.amount<1,'A late frame must not skip the visible fold');
const beforeReverse=transition.amount;
transition.setOpen(false,false);
assert.equal(transition.transition.from,beforeReverse,'A reversal starts at the point already rendered');
for(let t=1810;t<=2300;t+=20)transition.tick(t);
assert.equal(transition.amount,0,'Reversing finishes on the flat map');
transition.setOpen(true,true);
assert.equal(transition.amount,1,'Reduced motion can switch directly to the globe');

const closeAngle=.0026;
const globeViewAtSelection=Object.assign(Object.create(AtlasGlobeView.prototype),{
  yaw:0,pitch:0,zoom:1,destinations:[{x:0,y:0,z:1},{x:Math.sin(closeAngle),y:0,z:Math.cos(closeAngle)}],
});
const narrow={left:16,top:85,right:374,bottom:518};
globeViewAtSelection.focusGame({index:0},[{index:1}],narrow,true);
const screenGap=Math.sin(closeAngle)*(narrow.right-narrow.left)*.437*globeViewAtSelection.zoom;
assert(screenGap>=28,'Globe selection separates close markers even on a phone');

const acrossSeam=-Math.PI+.2;
const pointAt=yaw=>({x:Math.sin(yaw),y:0,z:Math.cos(yaw)});
const flight=Object.assign(Object.create(AtlasGlobeView.prototype),{
  yaw:Math.PI-.2,pitch:0,zoom:1,destinations:[pointAt(acrossSeam),pointAt(acrossSeam+closeAngle)],
});
flight.focusGame({index:0},[{index:1}],narrow,false);
flight.tick(0);
assert.equal(flight.zoom,1,'Selection starts from the visible globe scale');
flight.tick(16);
assert(flight.zoom<1.02,'The first globe zoom step must ease in gently');
for(let t=32;t<=1500;t+=16)flight.tick(t);
assert(Math.abs(flight.yaw-acrossSeam)<1e-12,'Selection settles across the seam');
assert(Math.abs(flight.zoom-globeViewAtSelection.zoom)<1e-10,'Animation preserves the neighborhood zoom');

flight.focusGame({index:1},[{index:0}],narrow,false);
flight.tick(1600);
const live={yaw:flight.yaw,pitch:flight.pitch,zoom:flight.zoom};
flight.scale(.8,false);
assert.deepEqual(flight.cameraMotion.to,{...live,zoom:live.zoom*.8},'Manual globe zoom interrupts the selection from the rendered frame');

console.log(`Globe projection checks passed: unit sphere geometry, continuous wrap, focus rotation, stable filter behavior, and ${Math.min(...octants)}–${Math.max(...octants)} games per equal-area octant.`);
