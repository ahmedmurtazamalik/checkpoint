import assert from 'node:assert/strict';
import {CLASSIC_THEMES,ClassicCartography,nightCityWorldBounds,buildWastelandGeometry,drawClassicPin} from '../dist/classic-cartography.js';
import {CARTOGRAPHIC_THEMES,RASTER_THEMES,ThemeCartography} from '../dist/theme-cartography.js';
import {GameMap} from '../dist/map-engine.js';
import {worldToScreen,screenToWorld} from '../dist/spatial-index.js';
import {rasterDetailOpacity} from '../dist/raster-clarity.js';

assert.deepEqual(CLASSIC_THEMES,['night-city','frontier','wasteland']);
assert.deepEqual(CARTOGRAPHIC_THEMES,['elden-ring','sheikah','skyrim','hallownest'],'The new four theme semantics must stay unchanged');
assert.deepEqual(RASTER_THEMES,[...CARTOGRAPHIC_THEMES.filter(theme=>theme!=='hallownest'),'frontier'],'Hallownest loads its scene and vector separately from the terrain sheets');
const requested=[],raster=new ThemeCartography({imageFactory:()=>({set src(url){requested.push(url);}})});
for(const theme of CLASSIC_THEMES)raster.setTheme(theme);
assert.deepEqual(requested,['./theme-assets/frontier-terrain.webp'],'The terrain loader must leave Night City imagery to its dedicated renderer');
raster.destroy();

const bounds={x:1437,y:923,width:1327,height:1132};
const wasteland=buildWastelandGeometry(bounds);
assert.equal(buildWastelandGeometry(null),null);
assert.deepEqual(buildWastelandGeometry(bounds),wasteland,'Pip-Boy geography must stay deterministic');
assert(wasteland.contours.length>500&&wasteland.contours.length<12000,'Pip-Boy terrain must use continuous, bounded elevation geometry');
assert.equal(wasteland.roads.length,20);assert.equal(wasteland.rail.length,2);assert.equal(wasteland.lakes.length,4);
assert(wasteland.ruins.length>50&&wasteland.ruins.length<120,'Ruined districts should add restrained, bounded detail');
assert.equal(wasteland.uplands.length,3);assert.equal(wasteland.craters.length,6);
for(const features of [wasteland.contours,wasteland.roads,wasteland.rail,wasteland.lakes,wasteland.towns,wasteland.ruins,wasteland.uplands,wasteland.craters])for(const shape of features){
  assert(shape.points.every(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)));
  assert([shape.minX,shape.maxX,shape.minY,shape.maxY].every(Number.isFinite)&&shape.minX<=shape.maxX&&shape.minY<=shape.maxY,'Every feature must have finite culling bounds');
  assert(shape.points.every(p=>p.x>=shape.minX-1e-7&&p.x<=shape.maxX+1e-7&&p.y>=shape.minY-1e-7&&p.y<=shape.maxY+1e-7),'Culling bounds must contain the whole feature');
}

function context(){
  const calls=[],values={};
  const ctx=new Proxy(values,{set(target,key,value){target[key]=value;return true;},get(target,key){if(key in target)return target[key];if(key==='measureText')return text=>({width:text.length*6});return (...args)=>{for(const n of args)if(typeof n==='number')assert(Number.isFinite(n),`Canvas ${String(key)} argument must be finite`);calls.push({method:key,args,fill:target.fillStyle,stroke:target.strokeStyle,font:target.font,alpha:target.globalAlpha,smoothing:target.imageSmoothingEnabled,quality:target.imageSmoothingQuality,filter:target.filter});};}});
  return {ctx,calls};
}
const nodes=Array.from({length:12000},(_,index)=>({index,id:`game-${index}`,x:bounds.x+Math.sin(index)*bounds.width/2,y:bounds.y+Math.cos(index*.71)*bounds.height/2,visible:index%7!==0,region:index%8})),before=structuredClone(nodes),images=[],cityRequests=[],redraws=[];
const renderer=new ClassicCartography({redraw:()=>redraws.push(renderer.theme),imageFactory:()=>{
  const image={naturalWidth:1536,naturalHeight:1024,set src(url){cityRequests.push(url);}};images.push(image);return image;
}});
renderer.setBaseline(nodes);assert.equal(renderer.cache.size,0,'Overview startup must defer classic geometry');
assert.equal(cityRequests.length,0,'Loading the overview must not download Night City imagery');
renderer.setTheme('frontier');assert.equal(cityRequests.length,0,'Frontier must not request the Night City image');
renderer.setTheme('night-city');const cached=renderer.cache.get('night-city');
assert.deepEqual(cityRequests,['./theme-assets/night-city-map.webp']);
assert.equal(cached.kind,'bitmap');assert(!('lots' in cached)&&!('streets' in cached),'Bitmap activation must not recreate the procedural building carpet');
assert.equal(renderer.images.get('night-city').ready,false);
const map={theme:'night-city',width:1440,height:1000,camera:{x:bounds.x,y:bounds.y,zoom:.5}};
map.toScreen=(x,y)=>worldToScreen(x,y,map.camera,map.width,map.height);map.toWorld=(x,y)=>screenToWorld(x,y,map.camera,map.width,map.height);
const loading=context();renderer.drawBackground(loading.ctx,map);
assert(!loading.calls.some(call=>['drawImage','lineTo','rect'].includes(call.method)),'Loading must use a calm fallback without procedural streets or buildings');
renderer.setTheme('atlas');images[0].onload();
assert.equal(redraws.length,0,'A late image for an inactive theme must not redraw the map');
assert.equal(renderer.images.get('night-city').ready,true);
renderer.setTheme('night-city');assert.equal(renderer.cache.get('night-city'),cached,'Theme changes must reuse the baseline image registration');
assert.equal(cityRequests.length,1,'Theme revisits must reuse the downloaded bitmap');
renderer.setTheme('wasteland');assert.equal(renderer.cache.size,2,'Pip-Boy geometry and bitmap registration must remain independently cached');
assert.deepEqual(cityRequests,['./theme-assets/night-city-map.webp','./theme-assets/wasteland-map.webp'],'Wasteland must fetch its own approved image on demand');
const cachedWasteland=renderer.cache.get('wasteland');
images[1].onload();
for(const theme of ['night-city','wasteland'])for(const zoom of [.005,.5,256]){
  map.theme=theme;map.camera.zoom=zoom;const {ctx,calls}=context();renderer.drawBackground(ctx,map);
  assert(calls.length>0&&calls.length<50000,'All camera scales must keep Canvas work bounded');
  assert.equal(renderer.cache.get('night-city'),cached,'Camera motion must not regenerate bitmap registration');
  assert.equal(renderer.cache.get('wasteland'),cachedWasteland,'Panning and zooming must reuse the generated terrain');
  if(theme==='wasteland'){
    const rasters=calls.filter(call=>call.method==='drawImage');
    assert.equal(rasters.length,zoom<1?1:0,'Wasteland must show its approved artwork in the overview and keep vector terrain at deep zoom');
    if(rasters.length)assert.equal(rasters[0].args[0],images[1]);
  }
  if(theme==='night-city'){
    assert(calls.filter(call=>call.method==='drawImage').length<=1,'The city map must be one finite bitmap, never repeated sheets');
    assert(!calls.some(call=>['lineTo','rect','arc','scale'].includes(call.method)),'Procedural buildings, roads, or mirrored tiles must not cover the bitmap');
  }
}
map.theme='wasteland';map.camera={x:1e10,y:-1e10,zoom:256};
const distantWasteland=context();renderer.drawBackground(distantWasteland.ctx,map);
assert(distantWasteland.calls.filter(call=>call.method==='lineTo').length<400,'Offscreen terrain details must be culled rather than drawing all contour segments and ruins');
assert(!distantWasteland.calls.some(call=>call.method==='fill'&&call.fill==='#2b5330'),'Offscreen ruined districts must not be filled');
map.theme='night-city';map.camera={x:bounds.x,y:bounds.y,zoom:.5};
const registered=nightCityWorldBounds(renderer.bounds,images[0].naturalWidth/images[0].naturalHeight);
assert(Object.values(registered).every(Number.isFinite)&&registered.width>0&&registered.height>0);
assert(registered.x<=renderer.bounds.x-renderer.bounds.width/2&&registered.x+registered.width>=renderer.bounds.x+renderer.bounds.width/2,'The finite image must surround every baseline game, including outer islands');
for(const magnification of [.5,1.25,2.625,3.999,4,256]){
  map.camera={x:bounds.x,y:bounds.y,zoom:magnification/(registered.width/images[0].naturalWidth)};
  const draw=context();renderer.drawBackground(draw.ctx,map);const imagesDrawn=draw.calls.filter(call=>call.method==='drawImage'),expected=rasterDetailOpacity(registered,images[0],map.camera);
  assert.equal(imagesDrawn.length,expected>0?1:0,'Night City must use the same source-pixel thresholds as the other raster maps');
  if(imagesDrawn.length){assert(Math.abs(imagesDrawn[0].alpha-expected)<1e-12);assert.equal(imagesDrawn[0].smoothing,true);assert.equal(imagesDrawn[0].quality,'high');assert.equal(imagesDrawn[0].filter,undefined,'Night City clarity must not use a blur filter');}
}
map.camera={x:bounds.x,y:bounds.y,zoom:.5};
function imageLandmark(){
  const draw=context();renderer.drawBackground(draw.ctx,map);
  const call=draw.calls.find(call=>call.method==='drawImage');assert(call,'The city bitmap must be visible over the game world');
  const [image,sx,sy,sw,sh,dx,dy,dw,dh]=call.args;
  assert.equal(image,images[0]);assert(sw>0&&sh>0&&dw>0&&dh>0);
  assert(sx>=0&&sy>=0&&sx+sw<=image.naturalWidth+1e-7&&sy+sh<=image.naturalHeight+1e-7,'Deep zoom crops must remain inside the bitmap');
  assert(dx>=0&&dy>=0&&dx+dw<=map.width+1e-7&&dy+dh<=map.height+1e-7,'Only the visible image destination should be drawn');
  const screen={x:dx+(image.naturalWidth*.43-sx)/sw*dw,y:dy+(image.naturalHeight*.61-sy)/sh*dh};
  return {screen,world:map.toWorld(screen.x,screen.y)};
}
const first=imageLandmark();map.camera.x+=100;map.camera.y+=60;const panned=imageLandmark();
assert(Math.abs(panned.screen.x-first.screen.x+50)<1e-7&&Math.abs(panned.screen.y-first.screen.y+30)<1e-7,'A bitmap landmark must move with the world camera');
map.camera.zoom=2;const zoomed=imageLandmark();
for(const point of [panned.world,zoomed.world])assert(Math.hypot(point.x-first.world.x,point.y-first.world.y)<1e-7,'Panning and zooming must preserve the world position of the same image landmark');
map.camera={x:1e10,y:-1e10,zoom:.5};const outside=context();renderer.drawBackground(outside.ctx,map);
assert(!outside.calls.some(call=>call.method==='drawImage'),'Panning beyond the finite city must not reveal repeated copies');
assert.deepEqual(nodes,before,'Classic terrain must never move, hide, recategorize, or otherwise edit game nodes');

const failedImages=[],failedRequests=[],failed=new ClassicCartography({imageFactory:()=>{
  const image={naturalWidth:1536,naturalHeight:1024,set src(url){failedRequests.push(url);}};failedImages.push(image);return image;
}});
failed.setBaseline(nodes);failed.setTheme('night-city');failedImages[0].onerror();
assert.equal(failed.images.get('night-city').error,true);failed.setTheme('atlas');failed.setTheme('night-city');
assert.equal(failedRequests.length,1,'An image failure must settle without a repeated request loop');
map.camera={x:bounds.x,y:bounds.y,zoom:.5};const failure=context();failed.drawBackground(failure.ctx,map);
assert(!failure.calls.some(call=>['drawImage','lineTo','rect'].includes(call.method)),'An image failure must keep the calm fallback');
failed.destroy();assert(failedImages.every(image=>image.onload===null&&image.onerror===null),'Destroy must detach pending image callbacks');
let activeRedraws=0;
const activeImage={naturalWidth:1448,naturalHeight:1086},active=new ClassicCartography({imageFactory:()=>activeImage,redraw:()=>activeRedraws++});
active.setBaseline(nodes);active.setTheme('night-city');activeImage.onload();
assert.equal(activeRedraws,1,'The active map must redraw when its image becomes ready');
assert.equal(active.images.get('night-city').ready,true);active.destroy();

for(const theme of CLASSIC_THEMES)for(let variant=0;variant<8;variant++){
  const {ctx,calls}=context();drawClassicPin(ctx,theme,400,300,8,{selection:'#cff'},false,variant);
  assert(calls.length>0&&!calls.some(call=>call.method==='clearRect'),'Location pictograms must render without clearing underlying layers');
  if(theme==='night-city')assert(calls.some(call=>call.fill==='#60dce6'||call.stroke==='#60dce6'),'Night City pictograms must be visible cyan inside their dark badges');
}
const labels=Object.create(GameMap.prototype),text=context();
Object.assign(labels,{width:1200,height:800,camera:{zoom:.5},theme:'frontier',fontDisplay:'"Decorative Headline",serif',fontUI:'"Clean Map Serif",serif',toScreen:(x,y)=>({x,y}),palette:{bg:'#ddd',text:'#111',muted:'#777',clusters:Array(8).fill('#333')},regions:[{category:true,i:0,label:'Action',x:300,y:250}],semanticRegions:[]});
labels.drawCategoryLabels(text.ctx,[]);
assert(text.calls.filter(call=>call.method==='fillText').every(call=>call.font.includes('600')&&call.font.includes('Clean Map Serif')),'Frontier map titles must use the clean UI serif at weight 600');
renderer.destroy();assert.equal(renderer.cache.size,0);assert.equal(renderer.bounds,null);assert(images.every(image=>image.onload===null&&image.onerror===null));
console.log('Classic cartography checks passed: lazy finite Night City bitmap, stable world registration, bounded single-image rendering without procedural/tiled overlays, settled loading/failure lifecycle, preserved Pip-Boy geography, Frontier fonts/icons, and unchanged data.');
