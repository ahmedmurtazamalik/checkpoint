import assert from 'node:assert/strict';
import {drawWaypoints,hasWaypoints,waypointCamera} from '../dist/theme-waypoints.js';
import {MAP_CATEGORIES} from '../dist/map-engine.js';

const bounds={minX:993,maxX:2346,minY:407,maxY:1353};
const occupied={...bounds,minX:1310};
const regions=[[1259,1188],[1996,924],[2172,830],[1460,815],[1843,720],[1853,510],[993,1351],[1649,831]]
  .map(([x,y],i)=>({i,x,y,label:MAP_CATEGORIES[i],count:1500+i}));
const text=[],dots=[];
const ctx={
  beginPath(){},save(){},restore(){},moveTo(){},lineTo(){},translate(){},rotate(){},
  quadraticCurveTo(){},closePath(){},stroke(){},fill(){},fillRect(){},strokeText(){},
  arc(x,y){dots.push({x,y});},fillText(t){text.push(t);},
  createLinearGradient(){return {addColorStop(){}};},
  measureText(t){return {width:t.length*7.5};},
};
function scene(theme,width,height,rect){
  const map={theme,width,height,zoomOutBounds:occupied,palette:{clusters:MAP_CATEGORIES.map(()=>'#abc')}};
  const camera=map.camera=waypointCamera(map,bounds,rect);
  map.toScreen=(x,y)=>({x:width/2+(x-camera.x)*camera.zoom,y:height/2+(y-camera.y)*camera.zoom});
  const center=map.toScreen((occupied.minX+occupied.maxX)/2,0);
  assert(Math.abs(center.x-(rect.left+rect.right)/2)<1e-6,'The leftmost category must not shift the game cluster right');
  const layout=items=>{
    const boxes=[];dots.length=text.length=0;
    drawWaypoints(ctx,map,items,rect,boxes);
    for(const [i,b] of boxes.entries()){
      assert(b.x>=rect.left&&b.y>=rect.top&&b.x+b.w<=rect.right&&b.y+b.h<=rect.bottom,'Label or pin outside the available viewport');
      for(const other of boxes.slice(i+1))assert(
        b.x+b.w<=other.x||b.x>=other.x+other.w||b.y+b.h<=other.y||b.y>=other.y+other.h,
        'Category text and markers must not overlap');
    }
  };
  layout(regions);
  const printed=text.join(' ');
  for(const title of MAP_CATEGORIES)assert(printed.includes(title),theme+' '+width+' missing '+title);
  if(theme==='galaxy'){
    if(width>700)assert(text.includes('1,500 GAMES'));
    const moved={...regions[1],x:1560,y:760,count:1};
    layout([moved]);
    assert.deepEqual(dots[0],map.toScreen(moved.x,moved.y),'Chart pins use the current filtered location');
    assert(!text.includes(MAP_CATEGORIES[0]));
    if(width>700)assert(text.includes('1 GAME'));
  }
  layout([]);assert.equal(text.length,0);
}
assert(!hasWaypoints('skyrim'));
for(const theme of ['galaxy','tsushima']){
  assert(hasWaypoints(theme));
  scene(theme,1440,900,{left:32,right:1408,top:107,bottom:812});
  scene(theme,1440,900,{left:321,right:1408,top:107,bottom:812});
  scene(theme,390,844,{left:16,right:374,top:80,bottom:708});
}
console.log('Theme waypoint checks passed on desktop and phone with full and filtered maps.');
