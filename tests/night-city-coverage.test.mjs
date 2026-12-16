import assert from 'node:assert/strict';
import {ClassicCartography,nightCityNavigationWorldBounds,nightCityDetailOpacity} from '../dist/classic-cartography.js';
import {GameMap} from '../dist/map-engine.js';
import {rasterDetailOpacity} from '../dist/raster-clarity.js';

const epsilon=1e-6;
function contains(world,point,message){
  assert(world&&point.x>=world.x-epsilon&&point.y>=world.y-epsilon&&point.x<=world.x+world.width+epsilon&&point.y<=world.y+world.height+epsilon,message);
}
function containsWorld(outer,inner,message){contains(outer,{x:inner.x,y:inner.y},message);contains(outer,{x:inner.x+inner.width,y:inner.y+inner.height},message);}
function canvasCorners(map){return [[0,0],[map.width,0],[0,map.height],[map.width,map.height]].map(([x,y])=>map.toWorld(x,y));}
function setCamera(map,zoom,x=1400,y=1000){map.camera=map.constrainPan({x,y,zoom});map.targetCamera={...map.camera};}
function assertCanvasCovered(world,map){for(const point of canvasCorners(map))contains(world,point,'The finite image must cover every full-canvas corner at every permitted pan');}

for(const reference of [.005,.5,2.5,30]){
  for(const ratio of [.01,.5,1,1.25])assert.equal(nightCityDetailOpacity(reference*ratio,reference),1,'The City image must remain visible throughout its normal overview');
  assert.equal(nightCityDetailOpacity(reference*2.625,reference),.5);
  for(const ratio of [4,8,512])assert.equal(nightCityDetailOpacity(reference*ratio,reference),0,'Deep zoom must remove giant bitmap pixels');
  let previous=1;
  for(let i=1;i<=500;i++){const opacity=nightCityDetailOpacity(reference*i/100,reference);assert(opacity>=0&&opacity<=previous+1e-12);previous=opacity;}
}
for(const [zoom,reference] of [[0,1],[-1,1],[1,0],[1,-1],[NaN,1],[1,Infinity],[null,1],[1,undefined]])assert.equal(nightCityDetailOpacity(zoom,reference),0,'Invalid fade inputs must safely skip the image');

const scenarios=[
  {width:390,height:844,rect:{left:16,top:80,right:374,bottom:705}},
  {width:1920,height:1080,rect:{left:351,top:122,right:1540,bottom:987}},
  {width:3440,height:1440,rect:{left:351,top:126,right:3060,bottom:1347}},
];
const navigations=[{minX:-600,maxX:2700,minY:-500,maxY:1800},{minX:100,maxX:120,minY:-20,maxY:-10}];
const coverageScenarios=[...scenarios,{width:320,height:568,rect:{left:16,top:80,right:48,bottom:112}}];
for(const scenario of coverageScenarios)for(const navigation of navigations)for(const minimumZoom of [.02,.7,2.4])for(const aspect of [4/3,1.5,2]){
  const {width,height,rect}=scenario,map=Object.assign(Object.create(GameMap.prototype),{width,height,navigationBounds:()=>navigation,availableRect:()=>rect});
  const world=nightCityNavigationWorldBounds(navigation,rect,width,height,minimumZoom,aspect);
  assert(Object.values(world).every(Number.isFinite)&&world.width>0&&world.height>0);
  assert(Math.abs(world.width/world.height-aspect)<1e-10,'Coverage must expand to the image aspect without stretching it');
  for(const zoom of [minimumZoom,minimumZoom*1.25,minimumZoom*8,256])for(const x of [-1e10,1e10])for(const y of [-1e10,1e10]){setCamera(map,zoom,x,y);assertCanvasCovered(world,map);}
}
const navigation=navigations[0],rect=scenarios[1].rect;
for(const args of [[null,rect,1920,1080,1],[navigation,null,1920,1080,1],[navigation,rect,0,1080,1],[navigation,rect,1920,-1,1],[navigation,rect,1920,1080,0],[navigation,rect,1920,1080,NaN],[navigation,rect,1920,1080,1,0],[navigation,{...rect,right:rect.left},1920,1080,1],[{...navigation,maxX:navigation.minX-1},rect,1920,1080,1]])assert.equal(nightCityNavigationWorldBounds(...args),null,'Invalid navigation/viewport geometry must safely skip image coverage');

function makeMap(scenario){
  const nodes=Array.from({length:100},(_,i)=>({index:i,id:`game-${i}`,x:1300+i%10*70,y:800+Math.floor(i/10)*63,targetX:1300+i%10*70,targetY:800+Math.floor(i/10)*63,visible:true}));
  nodes.push({index:100,id:'hidden-outlier',x:6000,y:-4000,targetX:6000,targetY:-4000,visible:false});
  const map=Object.assign(Object.create(GameMap.prototype),{theme:'night-city',width:scenario.width,height:scenario.height,usableRect:{...scenario.rect},nodes,layoutAnimating:false,layoutProgress:1,overviewBounds:null,zoomOutBounds:null,panBounds:null,selectedId:null,semanticRegions:[],viewMode:'manual',reducedMotion:true,gpu:{updateNodes(){}},tooltip:{hidden:true}});
  map.availableRect=()=>map.usableRect;
  setCamera(map,map.minimumZoom());
  return map;
}
function capture(renderer,map){
  const draws=[],stack=[],ctx={globalAlpha:1,save(){stack.push({globalAlpha:this.globalAlpha,imageSmoothingEnabled:this.imageSmoothingEnabled,imageSmoothingQuality:this.imageSmoothingQuality});},restore(){Object.assign(this,stack.pop());},fillRect(){},drawImage(...args){draws.push({args,alpha:this.globalAlpha,smoothing:this.imageSmoothingEnabled,quality:this.imageSmoothingQuality});}};
  renderer.drawBackground(ctx,map);
  assert(draws.length<=1,'Night City must remain one finite image without repeated or reflected sheets');
  for(const draw of draws){
    const [image,sx,sy,sw,sh,dx,dy,dw,dh]=draw.args;
    assert(draw.args.slice(1).every(Number.isFinite)&&sw>0&&sh>0);
    assert(sx>=-epsilon&&sy>=-epsilon&&sx+sw<=image.naturalWidth+epsilon&&sy+sh<=image.naturalHeight+epsilon,'Every visible crop must stay inside the original image');
    for(const [actual,expected] of [[dx,0],[dy,0],[dw,map.width],[dh,map.height]])assert(Math.abs(actual-expected)<epsilon,'The finite source must cover the complete canvas, including space behind chrome');
    assert.equal(draw.smoothing,true);assert.equal(draw.quality,'high');
  }
  return draws;
}
function landmark(draw,map){
  const [image,sx,sy,sw,sh,dx,dy,dw,dh]=draw.args;
  return map.toWorld(dx+(image.naturalWidth*.43-sx)/sw*dw,dy+(image.naturalHeight*.61-sy)/sh*dh);
}
function assertLandmark(actual,expected){assert(Math.hypot(actual.x-expected.x,actual.y-expected.y)<epsilon,'The same source landmark must keep its world position while panning, zooming or finishing an animation');}

// Loading the image while one or both side panels are open used to leave
// an asymmetric crop in the cache even after every panel closed.
for(const theme of ['night-city','wasteland']){
  const map=makeMap(scenarios[1]);
  map.theme=theme;
  const image={naturalWidth:1536,naturalHeight:1024};
  const renderer=new ClassicCartography({imageFactory:()=>image});
  renderer.setBaseline(map.nodes);renderer.setTheme(theme);image.onload();
  const geometry=renderer.cache.get(theme);
  const center=(map.zoomOutBounds.minX+map.zoomOutBounds.maxX)/2;
  for(const [left,right] of [[32,1500],[32,1888],[351,1500],[351,1888],[32,1888]]){
    map.usableRect={left,right,top:115,bottom:970};
    map.resetView(false);
    renderer.artworkCrop(map,geometry);
    const {x,width}=geometry.world;
    assert(Math.abs(x+width/2-center)<epsilon,theme+' image must stay centered on the occupied game area');
    assertCanvasCovered(geometry.world,map);
  }
  renderer.destroy();
}

for(const scenario of scenarios){
  const map=makeMap(scenario),requests=[],image={naturalWidth:1448,naturalHeight:1086,set src(value){requests.push(value);}},renderer=new ClassicCartography({imageFactory:()=>image});
  renderer.setBaseline(map.nodes);renderer.setTheme('night-city');image.onload();
  const geometry=renderer.cache.get('night-city'),baseline=structuredClone(map.nodes);
  const minimum=map.minimumZoom(),reference=map.overviewCamera(map.zoomOutBounds).zoom;
  setCamera(map,reference);const first=capture(renderer,map);assert.equal(first.length,1);assert.equal(first[0].alpha,1);
  const fixedWorld={...geometry.world},fixedLandmark=landmark(first[0],map);
  assert.equal(rasterDetailOpacity(fixedWorld,image,{zoom:reference}),0,'The regression fixture must exercise an overview that the former source-pixel fade hid completely');
  for(const node of map.nodes)contains(fixedWorld,node,'Even hidden baseline outliers must lie inside the finite map');
  for(const zoom of [minimum,reference,reference*2.625,256])for(const x of [-1e10,1e10])for(const y of [-1e10,1e10]){
    setCamera(map,zoom,x,y);const draws=capture(renderer,map),opacity=nightCityDetailOpacity(zoom,reference);
    assertCanvasCovered(geometry.world,map);assert.deepEqual(geometry.world,fixedWorld,'Pan and zoom must not resize or move the registered image');
    assert.equal(draws.length,opacity>0?1:0);
    if(draws.length){assert(Math.abs(draws[0].alpha-opacity)<1e-12);assertLandmark(landmark(draws[0],map),fixedLandmark);}
  }
  assert.deepEqual(map.nodes,baseline,'Drawing and camera navigation must not alter game data');

  // Simulate a custom-weight result while retaining the old positions as the
  // animation starts. Include a hidden destination beyond the original map.
  const coordinates=Float32Array.from(map.nodes.flatMap((node,i)=>[node.x+(i%2?1800:-2200),node.y+(i%3?1300:-1700)]));
  map.setPositions({coordinates});
  const customReference=map.overviewCamera(map.zoomOutBounds).zoom;
  setCamera(map,customReference);const customDraw=capture(renderer,map);assert.equal(customDraw.length,1);
  const customWorld={...geometry.world},customLandmark=landmark(customDraw[0],map);
  containsWorld(customWorld,fixedWorld,'A custom layout may expand the finite image but must not discard prior coverage');
  for(const node of map.nodes){contains(customWorld,{x:node.fromX,y:node.fromY},'Animation origins must remain inside the image');contains(customWorld,{x:node.targetX,y:node.targetY},'Every custom-weight destination, including hidden games, must remain inside the image');}
  for(const progress of [0,.5,1]){
    map.layoutProgress=progress;
    if(progress===1){map.layoutAnimating=false;map.panBounds=null;for(const node of map.nodes){node.x=node.targetX;node.y=node.targetY;}}
    setCamera(map,customReference);const draws=capture(renderer,map);assert.equal(draws.length,1);
    assert.deepEqual(geometry.world,customWorld,'The image must not shrink or jump when an animation finishes');assertLandmark(landmark(draws[0],map),customLandmark);
  }
  // A selection panel changes usable space without a canvas resize event.
  map.usableRect={...map.usableRect,right:Math.max(map.usableRect.left+32,map.usableRect.right-120),bottom:Math.max(map.usableRect.top+32,map.usableRect.bottom-80)};
  const changedMinimum=map.minimumZoom(),changedReference=map.overviewCamera(map.zoomOutBounds).zoom;
  for(const zoom of [changedMinimum,changedReference,256])for(const x of [-1e10,1e10])for(const y of [-1e10,1e10]){setCamera(map,zoom,x,y);capture(renderer,map);assertCanvasCovered(geometry.world,map);containsWorld(geometry.world,customWorld,'Changing chrome must preserve the prior finite map while extending coverage if necessary');}
  const afterChrome={...geometry.world},resized=scenario.width<1000?scenarios[2]:scenarios[0];
  map.width=resized.width;map.height=resized.height;map.usableRect={...resized.rect};
  const resizedMinimum=map.minimumZoom(),resizedReference=map.overviewCamera(map.zoomOutBounds).zoom;
  for(const zoom of [resizedMinimum,resizedReference,256])for(const x of [-1e10,1e10])for(const y of [-1e10,1e10]){setCamera(map,zoom,x,y);capture(renderer,map);assertCanvasCovered(geometry.world,map);containsWorld(geometry.world,afterChrome,'An orientation or viewport resize must extend coverage without discarding the old finite frame');}
  const afterResize={...geometry.world};for(const node of map.nodes)node.visible=false;
  renderer.setTheme('atlas');renderer.setTheme('night-city');setCamera(map,resizedReference);capture(renderer,map);
  assert.deepEqual(geometry.world,afterResize,'Filtering and theme revisits must preserve registration');assert.equal(requests.length,1,'Layouts, chrome, resize and camera changes must reuse the one loaded source image');
  renderer.destroy();
}
console.log('Night City coverage checks passed: full-canvas pan envelopes, centered axes, aspect preservation, safe invalid inputs, overview-relative fading, hidden outliers, custom layout endpoints, fixed landmarks, animation completion, chrome changes, and one finite image.');
