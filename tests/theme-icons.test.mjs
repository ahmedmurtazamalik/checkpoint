import assert from 'node:assert/strict';
import {ThemeIcons,THEME_ICON_ASSETS,THEME_ICON_LAYOUTS,THEME_POI_ASSETS,placeThemeIcons,intersectsIcon} from '../dist/theme-icons.js';

const themes=['atlas','night-city','frontier','wasteland','elden-ring','sheikah','skyrim','hallownest'];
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
icons.setTheme('hallownest');const lateLoad=icons.images.get('hallownest').image.onload,beforeDestroy=redraws.length;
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
assert.equal(nativeRequests.length,8,'Seven native emblems and the Skyrim POI load once');
native.destroy();

const project=(x,y)=>({x:50+x*2,y:130+y*2});
const markers=Array.from({length:1000},(_,i)=>({x:(i%20)*30,y:Math.floor(i/20)*30,i,category:i%3===0,purity:i%11===0?.59:1}));
const obstacles=[{x:260,y:180,w:230,h:260},{x:750,y:150,w:210,h:390}];
const before=structuredClone({markers,obstacles});
const placed=placeThemeIcons(markers,project,{width:1280,height:900,obstacles,limit:17});
assert(placed.length>0&&placed.length<=17,'A dense map must keep the visible marker count bounded');
for(let i=0;i<placed.length;i++){
  const pin=placed[i],marker=markers[pin.variant],anchor=project(marker.x,marker.y);
  assert.equal(pin.x,anchor.x);assert.equal(pin.y,anchor.y-42,'Collision avoidance must omit pins rather than shift their real anchors');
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
console.log('Theme icon checks passed: lazy native asset lifecycle, original aspect ratios, game POIs and selected emblems, Atlas cells, fixed screen size, safe bounded placement, panel/purity rules, determinism, and unchanged real coordinates.');
