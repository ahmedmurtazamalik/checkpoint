import assert from 'node:assert/strict';
import {ThemeIcons,THEME_ICON_ASSETS,THEME_ICON_LAYOUTS,THEME_POI_ASSETS,THEME_PIN_OFFSET,placeThemeIcons,intersectsIcon} from '../dist/theme-icons.js';

const themes=['atlas','night-city','frontier','wasteland','elden-ring','sheikah','skyrim','galaxy','tsushima','plain'];
assert.deepEqual(Object.keys(THEME_ICON_ASSETS).sort(),[...themes].sort());
assert.deepEqual(THEME_ICON_LAYOUTS,Object.fromEntries(themes.map(theme=>[theme,theme==='atlas'?'sheet':'single'])));
const requests=[],images=[],redraws=[];
const icons=new ThemeIcons({redraw:()=>redraws.push(icons.theme),imageFactory:()=>{
  const image={naturalWidth:1254,naturalHeight:1254,set src(url){requests.push(url);}};images.push(image);return image;
}});
const calls=[],ctx={save(){},restore(){},drawImage(...args){calls.push(args);}};
assert.equal(requests.length,0,'Constructing the map must defer sprite downloads');
icons.setTheme('unavailable');assert.equal(requests.length,0,'Unknown themes must not request a sprite');
icons.setTheme('atlas');assert.deepEqual(requests,[THEME_ICON_ASSETS.atlas]);
assert.equal(icons.draw(ctx,'atlas',200,250,24),false,'Pending sprites must not draw an empty image');
icons.setTheme('night-city');images[0].onload();
assert.equal(redraws.length,0,'A late inactive sprite must not redraw the active map');
assert.equal(icons.images.get('atlas').status,'ready');
images[1].onload();assert.deepEqual(redraws,['night-city']);
icons.setTheme('atlas');assert.equal(requests.length,2,'Revisiting a theme must reuse its sprite');

for(const [variant,selected,expected] of [[0,false,0],[1,false,1],[2,false,2],[-1,false,2],[4,false,1],[0,true,3],[2,true,3]]){
  calls.length=0;assert.equal(icons.draw(ctx,'atlas',200,250,24,variant,selected),true);
  assert.equal(calls.length,1,'One marker must use exactly one sprite crop');
  const [image,sx,sy,sw,sh,x,y,w,h]=calls[0];
  assert.equal(image,images[0]);assert.deepEqual([sw,sh],[627,627]);
  assert.deepEqual([sx,sy],[(expected%2)*627,Math.floor(expected/2)*627],'Variants must address the correct quadrant; selection always uses the fourth');
  assert.deepEqual([x,y,w,h],[188,238,24,24]);
}
for(const zoom of [.005,.5,1,16,256]){
  // Only the anchor changes with the world camera; size remains CSS pixels.
  calls.length=0;icons.draw(ctx,'atlas',100+40*zoom,120+30*zoom,24,1);
  assert.deepEqual(calls[0].slice(-2),[24,24],'A sprite must not grow with world zoom');
}
assert.equal(ctx.imageSmoothingEnabled,true);assert.equal(ctx.imageSmoothingQuality,'high');
icons.setTheme('wasteland');images[2].onerror();
assert.equal(icons.images.get('wasteland').status,'failed');
icons.setTheme('atlas');icons.setTheme('wasteland');assert.equal(requests.length,3,'A failed sprite must settle instead of starting a retry loop');
assert.equal(icons.draw(ctx,'wasteland',100,100,24),false);
icons.setTheme('skyrim');images[3].naturalWidth=0;images[3].onload();
assert.equal(icons.images.get('skyrim').status,'failed','A decoded image with no usable pixels must fail safely');
icons.setTheme('tsushima');const lateLoad=icons.images.get('tsushima').image.onload,beforeDestroy=redraws.length;
icons.destroy();assert.equal(icons.images.size,0);assert.equal(icons.poiImages.size,0);
assert(images.every(image=>image.onload===null&&image.onerror===null),'Destroy must detach all pending handlers');
lateLoad();assert.equal(redraws.length,beforeDestroy,'A completed callback after destroy must not revive the map');
icons.setTheme('sheikah');assert.equal(requests.length,6,'Destroyed loaders must not download more sprites');

const nativeRequests=[],native=new ThemeIcons({imageFactory:()=>({naturalWidth:60,naturalHeight:100,set src(url){nativeRequests.push(url);}})});
for(const theme of themes.filter(theme=>theme!=='atlas')){
  native.setTheme(theme);
  const primary=native.images.get(theme);primary.image.onload();
  for(const selected of [false,true]){
    calls.length=0;assert(native.draw(ctx,theme,200,250,30,17,selected));
    assert.deepEqual(calls[0],[primary.image,0,0,60,100,191,235,18,30],'Native symbols must draw the complete original with its aspect ratio, without sprite quadrant cropping');
  }
  if(THEME_POI_ASSETS[theme]){
    const poi=native.poiImages.get(theme);poi.image.naturalWidth=75;poi.image.naturalHeight=75;poi.image.onload();
    calls.length=0;native.draw(ctx,theme,200,250,30,0,false);
    assert.equal(calls[0][0],poi.image,'Ordinary map pins use the native game POI where available');
    assert.deepEqual(calls[0].slice(1),[0,0,75,75,185,235,30,30]);
    calls.length=0;native.draw(ctx,theme,200,250,30,0,true);
    assert.equal(calls[0][0],primary.image,'The selected game uses its native emblem or player pin');
  }
}
assert.equal(nativeRequests.length,10,'Nine theme emblems and the Skyrim POI load once');
native.destroy();

const rasters=[];
const cached=new ThemeIcons({
  imageFactory:()=>({naturalWidth:1254,naturalHeight:1254,set src(_url){}}),
  canvasFactory:()=>{
    const canvas={draws:[],getContext(){return backing;}};
    const backing={save(){},restore(){},setTransform(...values){canvas.transform=values;},drawImage(...args){
      canvas.draws.push({args,quality:this.imageSmoothingQuality,filter:this.filter,shadow:this.shadowColor,blur:this.shadowBlur,offsetY:this.shadowOffsetY});
    }};
    rasters.push(canvas);
    return canvas;
  },
});
cached.setTheme('atlas');cached.images.get('atlas').image.onload();
const atlas=cached.images.get('atlas').image;
calls.length=0;
for(let frame=0;frame<10;frame++)assert(cached.draw(ctx,'atlas',200+frame,250,30,1,false,2));
const sprite=rasters[0];
assert.equal(rasters.length,1,'Moving a pin must reuse the prepared pixels');
assert.deepEqual([sprite.width,sprite.height,sprite.transform],[92,92,[2,0,0,2,46,46]],'The sprite and its shadow must be rasterized at the active DPR');
assert.deepEqual(sprite.draws,[{
  args:[atlas,627,0,627,627,-15,-15,30,30],quality:'high',filter:'none',shadow:'#000a',blur:2,offsetY:1,
}]);
assert.deepEqual(calls,[...Array(10)].map((_,frame)=>[sprite,177+frame,227,46,46]),'Each frame should blit the centered, padded sprite');
assert.equal(ctx.shadowColor,'transparent','A cached shadow must be painted once');
assert(cached.draw(ctx,'atlas',200,250,30,4,false,2));
assert.equal(rasters.length,1,'Equivalent sheet cells must share their raster');
assert(cached.draw(ctx,'atlas',200,250,26,1,false,2));
assert(cached.draw(ctx,'atlas',200,250,30,2,false,2));
assert(cached.draw(ctx,'atlas',200,250,30,1,true,2));
assert.equal(rasters.length,4,'Size, cell and selected style must keep distinct rasters');
assert.equal(rasters[3].draws[0].blur,3);
assert(cached.draw(ctx,'atlas',200,250,30,1,false,1.5));
assert.equal(rasters[4].width,69,'A display scale change must rebuild at the new resolution');
assert.equal(cached.images.get('atlas').rasters.size,1,'Obsolete scale variants must be released');
cached.setTheme('elden-ring');cached.images.get('elden-ring').image.onload();
assert(cached.draw(ctx,'elden-ring',200,250,30,0,false,2));
assert.equal(rasters[5].draws[0].filter,'brightness(3)','The themed effect must be applied during rasterization');
assert.equal(ctx.filter,'none','A cached sprite must avoid per-frame filters');
cached.destroy();

let platformRequests=0;
const unavailable=new ThemeIcons({imageFactory:()=>({naturalWidth:600,naturalHeight:600,set src(_url){}}),
  canvasFactory:()=>{platformRequests++;return {getContext:()=>null};}});
unavailable.setTheme('frontier');unavailable.images.get('frontier').image.onload();
calls.length=0;
for(let frame=0;frame<2;frame++)assert(unavailable.draw(ctx,'frontier',150,250,30,0,false,1));
assert.equal(platformRequests,1,'Unsupported Canvas contexts must avoid allocating every frame');
assert.deepEqual(calls[1],[unavailable.images.get('frontier').image,0,0,600,600,135,235,30,30],'Unsupported Canvas contexts must retain the original drawing path');
unavailable.destroy();

const project=(x,y)=>({x:50+x*2,y:130+y*2});
const markers=Array.from({length:1000},(_,i)=>({x:(i%20)*30,y:Math.floor(i/20)*30,i,category:i%3===0,purity:i%11===0?.59:1}));
const obstacles=[{x:260,y:180,w:230,h:260},{x:750,y:150,w:210,h:390}];
const before=structuredClone({markers,obstacles});
const placed=placeThemeIcons(markers,project,{width:1280,height:900,obstacles,limit:17});
assert(placed.length>0&&placed.length<=17,'A dense map must keep the visible marker count bounded');
for(let i=0;i<placed.length;i++){
  const pin=placed[i],marker=markers[pin.variant],anchor=project(marker.x,marker.y);
  assert.equal(pin.marker,marker,'The flight should retain the exact world anchor chosen during placement');
  assert.equal(pin.x,anchor.x);assert.equal(pin.y,anchor.y-THEME_PIN_OFFSET,'Collision avoidance must preserve the chosen world anchors');
  assert(marker.purity>=.6,'Mixed category centers must not receive misleading pins');
  assert.equal(pin.size,marker.category?30:26);
  assert(pin.rect.x>=12&&pin.rect.x+pin.rect.w<=1268&&pin.rect.y>=83&&pin.rect.y+pin.rect.h<=858,'Pins must remain inside the usable viewport');
  assert(!obstacles.some(obstacle=>intersectsIcon(pin.rect,obstacle)),'Pins must not cover panels');
  assert(!placed.slice(0,i).some(other=>intersectsIcon(pin.rect,other.rect)),'Pins must not overlap each other');
}
assert.deepEqual({markers,obstacles},before,'Placement must preserve all game/anchor coordinates and panel rectangles');
assert.deepEqual(placeThemeIcons(markers,project,{width:1280,height:900,obstacles,limit:17}),placed,'Placement must remain deterministic');
assert.deepEqual(placeThemeIcons(markers,project,{width:1280,height:900,limit:0}),[],'A zero marker budget must suppress pins');
assert.deepEqual(placeThemeIcons([{x:NaN,y:0,purity:1}],project,{width:1280,height:900}),[],'Invalid world positions must never reach Canvas');
assert.deepEqual(placeThemeIcons([{x:10,y:10,purity:1}],()=>({x:Infinity,y:100}),{width:1280,height:900}),[],'Invalid projections must not produce drawable rectangles');
assert.deepEqual(placeThemeIcons(markers,project,{width:1280,height:900,obstacles:[{x:0,y:0,w:1280,h:900}]}),[],'A fully obscured map must omit every pin');
assert.equal(placeThemeIcons([{x:500,y:500,category:true}],(x,y)=>({x,y}),{width:1280,height:900,obstacles:[{x:450,y:483,w:100,h:34}]}).length,1,'A normal category label must leave room for its generated pin above it');
console.log('Theme icon checks passed: lazy asset lifecycle, native aspect ratios, Atlas cells, DPR-aware raster caching and fallback, fixed screen size, and collision-safe world anchors.');
