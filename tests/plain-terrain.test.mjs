import assert from 'node:assert/strict';
import {PLAIN_TERRAIN_DEFAULTS,PlainTerrainView,convexHull,createGroundProjection,fogAt,pillarHeight,projectSegment,terrainCamera} from '../dist/plain-terrain-view.js';

const close=(actual,expected,message,tolerance=1e-9)=>assert(Math.abs(actual-expected)<=tolerance,`${message}: ${actual} != ${expected}`);

// Ground units: the catalog spans about -1..1 around its centre, outliers ignored.
const grid=[];
for(let x=0;x<=100;x++)for(let y=0;y<=50;y++)grid.push({targetX:100+x*4,targetY:-20+y*4});
grid.push({targetX:1e6,targetY:1e6});
const ground=createGroundProjection(grid);
close(ground.centerX,300,'Ground centre follows the bulk of the catalog',4);
close(ground.centerY,80,'Ground centre follows the bulk of the catalog',4);
const corner=ground.toGround(500,80);
close(corner.u,1,'The widest side reaches one ground unit',.05);
const back=ground.toWorld(corner.u,corner.v);
close(back.x,500,'Ground and world coordinates round trip');
close(back.y,80,'Ground and world coordinates round trip');
const empty=createGroundProjection([]);
assert.deepEqual(empty.toGround(0,0),{u:0,v:0},'An empty catalog keeps the origin');
const single=createGroundProjection(Array.from({length:10},()=>({targetX:7,targetY:9})));
assert.deepEqual(single.toGround(7,9),{u:0,v:0},'Coincident games stay at the origin');

// Pillars: taller means better known, and every game keeps a visible stub.
assert(pillarHeight(0)>0,'Unknown games still stand up');
assert(pillarHeight(1)>pillarHeight(.5),'Popular games stand taller');
assert.equal(pillarHeight(2),pillarHeight(1),'Popularity is clamped');
assert.equal(pillarHeight('x'),pillarHeight(0),'Bad popularity reads as zero');

// Hulls: the outline of a category footprint.
const square=[{u:0,v:0},{u:1,v:0},{u:1,v:1},{u:0,v:1},{u:.5,v:.5},{u:.2,v:.8}];
const hull=convexHull(square);
assert.equal(hull.length,4,'Interior points are dropped');
for(const point of [{u:0,v:0},{u:1,v:0},{u:1,v:1},{u:0,v:1}])assert(hull.some(other=>other.u===point.u&&other.v===point.v),'Every corner stays');
assert.equal(convexHull([{u:0,v:0},{u:1,v:1}]).length,2,'Two points pass through');

// Camera: closed, the view is exactly the flat map, so opening tips the map in place.
const size={width:1200,height:800};
const flat=terrainCamera({...size,tu:.1,tv:-.2,yaw:PLAIN_TERRAIN_DEFAULTS.yaw,pitch:PLAIN_TERRAIN_DEFAULTS.pitch,zoom:2,amount:0});
const pixels=flat.base*2;
for(const [u,v] of [[.1,-.2],[.5,.3],[-.4,.9]]){
  const point=flat.project(u,v,pillarHeight(1));
  close(point.x,600+(u-.1)*pixels,'Closed view maps ground x like the flat map',1e-6);
  close(point.y,400+(v+.2)*pixels,'Closed view maps ground y like the flat map',1e-6);
}

// Open: up the screen is away from the eye, and pillars rise.
const open=terrainCamera({...size,tu:0,tv:0,yaw:0,pitch:.9,zoom:1,amount:1});
const centre=open.project(0,0,0),far=open.project(0,-.5,0),near=open.project(0,.5,0);
assert(far.y<centre.y&&near.y>centre.y,'Ground further north sits higher on the screen');
assert(far.x===centre.x&&near.x===centre.x,'Heading zero keeps north straight up');
assert(open.project(0,0,pillarHeight(1)).y<centre.y,'Pillars rise up the screen');
assert(Math.abs(far.y-centre.y)<Math.abs(near.y-centre.y),'Distant ground is foreshortened');

// Close in, pillars shrink with the eye height so they never fill the screen.
const deep=terrainCamera({...size,tu:0,tv:0,yaw:0,pitch:.9,zoom:24,amount:1});
assert(deep.lift<open.lift,'Pillars scale down as the eye comes down');
const top=deep.view(0,0,pillarHeight(1));
assert(top.depth>0,'The tallest pillar stays in front of a close eye');

// Segments: clipped at the near plane, hidden when wholly behind the eye.
const behind=open.distance*2;
assert.equal(projectSegment(open,{u:0,v:behind},{u:.1,v:behind}),null,'Segments behind the eye are hidden');
const crossing=projectSegment(open,{u:0,v:0},{u:0,v:behind});
assert(crossing&&crossing.every(point=>Number.isFinite(point.x)&&Number.isFinite(point.y)),'Segments through the near plane are clipped to finite points');
const plain=projectSegment(open,{u:0,v:0},{u:.2,v:0});
const direct=[open.project(0,0,0),open.project(.2,0,0)];
close(plain[0].x,direct[0].x,'Visible segments project like points');
close(plain[1].x,direct[1].x,'Visible segments project like points');

// Fog: clear at the focus, fading smoothly toward the horizon.
assert.equal(fogAt(open,open.distance),1,'The focus point is clear');
assert(fogAt(open,open.distance*3)<fogAt(open,open.distance*2),'Further ground is fainter');
assert(fogAt(open,open.distance*20)<.05,'The horizon fades to black');

// Glide: a quick release keeps moving and stops on its own; a slow one does not.
const view=Object.create(PlainTerrainView.prototype);
Object.assign(view,{map:{width:1200,height:800},tu:0,tv:0,yaw:0,pitch:.9,zoom:1,amount:1});
view.grab();
view.rotate(-30,0,null);view.rotate(-30,0,null);
assert(view.release(false),'A quick drag glides on release');
const before=view.tu;
let frames=0;
for(let time=0;view.glide&&frames<400;time+=16,frames++)view.stepGlide(time);
assert(view.tu>before,'The glide carries on in the drag direction');
assert(frames<120,'The glide comes to rest within two seconds');
view.grab();view.rotate(-30,0,null);
assert.equal(view.release(true),false,'Reduced motion never glides');
view.grab();
assert.equal(view.release(false),false,'A press without a drag never glides');

console.log('plain terrain ok');
