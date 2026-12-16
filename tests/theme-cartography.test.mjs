import assert from 'node:assert/strict';
import {baselineBounds,decorativeBaselineBounds,imageWorldBounds,clippedImageRect,reflectedImageTiles,coverImageRect,ThemeCartography,RASTER_THEMES} from '../dist/theme-cartography.js';
import {rasterDetailOpacity} from '../dist/raster-clarity.js';
import {GameMap} from '../dist/map-engine.js';
import {RegisteredBackground} from '../dist/registered-background.js';

for(const [width,height] of [[1874,921],[1280,720],[390,844],[320,568],[4000,2000],[1,1]]){
  const iw=1536,ih=1024,r=coverImageRect(iw,ih,width,height);
  assert(Object.values(r).every(Number.isFinite)&&r.sw>0&&r.sh>0);
  assert.deepEqual([r.x,r.y,r.width,r.height],[0,0,width,height],'An aspect-preserving cover crop must fill the viewport');
  assert(r.sx>=-1e-7&&r.sy>=-1e-7&&r.sx+r.sw<=iw+1e-7&&r.sy+r.sh<=ih+1e-7);
  assert(Math.abs(r.width/r.sw-r.height/r.sh)<1e-10,'Cover cropping must preserve the artwork proportions');
  assert(Math.abs(r.sx-(iw-r.sw)/2)<1e-10&&Math.abs(r.sy-(ih-r.sh)/2)<1e-10);
}
for(const dims of [[0,1086,390,844],[1448,-1,390,844],[1448,1086,NaN,844],[1448,1086,390,Infinity]])assert.equal(coverImageRect(...dims),null);

const nodes=[{x:-100,y:0,visible:true},{x:300,y:100,visible:false},{x:NaN,y:0}];
const original=structuredClone(nodes),bounds=baselineBounds(nodes);
assert.deepEqual(bounds,{x:100,y:50,width:400,height:160},'Baseline registration must include filtered nodes and ignore invalid coordinates');
assert.deepEqual(nodes,original,'Decorative terrain must not change game positions or visibility');
assert.equal(baselineBounds([]),null);
assert.deepEqual(decorativeBaselineBounds(nodes),bounds,'Small maps must retain their complete baseline registration');
assert.equal(decorativeBaselineBounds([]),null);
const world=imageWorldBounds(bounds,1.5);
assert(Math.abs(world.width/world.height-1.5)<1e-12);
assert(world.x<-100&&world.x+world.width>300,'The terrain surrounds the full baseline world');
for(const zoom of [.005,.5,1,16,256]){
  const rect=clippedImageRect(world,{x:100,y:50,zoom},1280,720,1536,1024);
  assert(rect&&Object.values(rect).every(Number.isFinite),'Drawing must stay finite through the full camera range');
  assert(rect.x>=0&&rect.y>=0&&rect.x+rect.width<=1280.00001&&rect.y+rect.height<=720.00001,'Only the visible image destination should be drawn, even at deep zoom');
  assert(rect.sx>=0&&rect.sy>=0&&rect.sx+rect.sw<=1536.00001&&rect.sy+rect.sh<=1024.00001,'The source must remain inside the image');
}
assert.equal(clippedImageRect(world,{x:1e8,y:1e8,zoom:256},1280,720,1536,1024),null,'Panning outside the illustrated world must safely skip it');
const a=clippedImageRect(world,{x:100,y:50,zoom:.5},1280,720,1536,1024),b=clippedImageRect(world,{x:150,y:90,zoom:.5},1280,720,1536,1024);
assert(Math.abs(b.x-a.x+25)<1e-8&&Math.abs(b.y-a.y+20)<1e-8,'The terrain must move with world coordinates when panning');
const tiles=reflectedImageTiles(world,{x:100,y:50,zoom:.8},1280,720,1536,1024);
assert(tiles.length>1&&tiles.length<=9,'Only visible reflected neighbor sheets should extend the terrain');
assert(tiles.some(tile=>tile.flipX)&&tiles.some(tile=>tile.flipY),'Reflections must match the adjoining horizontal and vertical image edges');
assert(Math.abs(tiles.reduce((sum,tile)=>sum+tile.width*tile.height,0)-1280*720)<1e-6,'Reflected world sheets must fill the overview viewport without flat bands');
for(const [width,height,x,y,zoom,maxTiles] of [
  [390,844,world.x+world.width*2.7,world.y-world.height*2,.35,36],
  [3440,720,world.x-world.width*1.5,world.y+world.height,.5,36],
  [1280,720,100,50,.005,9],
]){
  const visible=reflectedImageTiles(world,{x,y,zoom},width,height,1536,1024);
  const area=visible.reduce((sum,tile)=>sum+tile.width*tile.height,0);
  assert(Math.abs(area-width*height)<1e-6,'Terrain must fill the screen at far pan limits and wide zoom');
  assert(visible.length<=maxTiles,'Extending terrain must keep illustration work bounded');
}

const split=[];
for(let island=0;island<2;island++)for(let i=0;i<180;i++)split.push({id:`island-${island}-${i}`,x:island*5000+Math.cos(i)*25,y:Math.sin(i)*20,region:0,visible:true});
for(let i=0;i<100;i++)split.push({id:`other-${i}`,x:700+Math.cos(i)*20,y:600+Math.sin(i)*20,region:1,visible:true});
const before=structuredClone(split);

const requested=[],images=[],redraws=[];
const cartography=new ThemeCartography({redraw:()=>redraws.push(cartography.theme),imageFactory:()=>{const image={naturalWidth:1536,naturalHeight:1024,set src(value){requested.push(value);}};images.push(image);return image;}});
for(const theme of ['atlas','night-city','wasteland','galaxy','tsushima','hallownest'])cartography.setTheme(theme);
assert.equal(requested.length,0,'Other renderers must handle their own artwork');
cartography.setBaseline(split);
const fixedBounds=cartography.bounds;
cartography.setTheme('elden-ring');assert.equal(requested.length,1);assert.match(requested[0],/elden-ring-terrain\.webp$/);
cartography.setTheme('sheikah');images[0].onload();assert.equal(redraws.length,0,'A late background for a previously active theme must not trigger a stale redraw');
images[1].onload();assert.deepEqual(redraws,['sheikah'],'Loaded active imagery must schedule a redraw');
cartography.setTheme('elden-ring');assert.equal(requested.length,2,'Revisiting a theme must reuse its image');
cartography.setTheme('skyrim');images[2].onerror();
assert.equal(cartography.images.get('skyrim').status,'failed','A failed image must settle rather than retry forever');
assert.deepEqual(redraws,['sheikah','skyrim']);
assert.equal(cartography.bounds,fixedBounds,'Switching themes must retain the initial registration');
assert.deepEqual(split,before,'Decorative cartography must never edit game positions or visibility');
cartography.destroy();assert(images.every(image=>image.onload===null&&image.onerror===null),'Destroying the map must detach late image callbacks');
assert.equal(cartography.images.size,0,'Destroying the map must release the artwork cache');

{
  const images=[],requests=[],draws=[];
  let redraws=0;
  const map={theme:'night-city',width:120,height:100,camera:{x:70,y:70,zoom:1}};
  const context={save(){},restore(){},drawImage(...args){draws.push(args);}};
  const world={x:20,y:30,width:100,height:80};
  const artwork=new RegisteredBackground({
    redraw:()=>redraws++,
    imageFactory:()=>{
      const image={naturalWidth:1000,naturalHeight:800,set src(url){requests.push(url);}};
      images.push(image);
      return image;
    },
  });
  const themes=Object.fromEntries(['atlas','night-city','frontier','skyrim'].map(theme=>[theme,`./theme-assets/registered/${theme}.webp?v=preview1`]));
  artwork.setTheme('atlas');
  assert.equal(requests.length,0,'A theme must wait for the map-specific registration');
  artwork.setBaseline({format:'checkpoint-theme-backgrounds-v1',world,themes});
  assert.deepEqual(requests,[themes.atlas]);
  artwork.setTheme('night-city');
  assert.deepEqual(requests,[themes.atlas,themes['night-city']],'Load only the active theme');
  images[0].onload();
  assert.equal(redraws,0,'A late theme asset must not redraw a different theme');
  images[1].onload();
  assert.equal(redraws,1);
  assert(artwork.readyFor('night-city'));
  assert(artwork.draw(context,map));
  assert.deepEqual(draws[0],[images[1],0,0,1000,800,10,10,100,80],'Draw the sheet at its world rectangle');
  map.camera.x+=15;
  assert(artwork.draw(context,map));
  assert.deepEqual(draws[1],[images[1],50,0,950,800,0,10,95,80],'Pan and crop the sheet with the camera, without recentering it');
  assert.equal(artwork.draw(context,{...map,camera:{...map.camera,zoom:256}}),false,'Keep dots readable after the sheet exceeds its raster detail');
  assert.equal(artwork.draw(context,{...map,camera:{...map.camera,x:1e6}}),false,'Outside the sheet, allow ambient cartography to show through');
  artwork.setTheme('atlas');
  assert(artwork.readyFor('atlas') && requests.length===2,'Reuse the recently loaded theme');
  artwork.setTheme('frontier');
  artwork.setTheme('skyrim');
  assert.equal(artwork.images.size,3,'Bound the number of retained decoded sheets');
  assert(!artwork.readyFor('skyrim'),'A pending sheet does not draw');
  images[3].onerror();
  assert(!artwork.readyFor('skyrim'),'Keep the ambient artwork visible if the sheet fails');
  for(const theme of ['galaxy','tsushima']){
    artwork.setTheme(theme);
    assert.equal(artwork.draw(context,{...map,theme}),false,'Custom renderers must not inherit a previous sheet');
    assert.equal(requests.length,4,'A theme without a registered sheet needs no request');
  }
  assert.equal(redraws,2,'An active image failure must redraw with the fallback available');
  artwork.destroy();
  assert.equal(images[2].onload,null);
  assert.equal(artwork.images.size,0);
}

{
  const layers=[];
  const map=Object.assign(Object.create(GameMap.prototype),{
    theme:'atlas', camera:{x:50,y:50,zoom:1}, width:100, height:100, dpr:1, palette:{bg:'#0c0f14'},
    terrainRegions:[{x:50,y:50,rx:50,ry:50,i:0}],
    terrainCtx:{setTransform(){},fillRect(){},fillText(){},beginPath(){assert.fail('Atlas must not trace cluster boundaries');}},
    atlasBackground:{draw(){layers.push('atlas');}},
    drawGrid(){layers.push('grid');},
    registeredBackground:{draw(){layers.push('registered');}},
  });
  map.drawTerrainLayer({left:0,top:0,right:100,bottom:100});
  assert.deepEqual(layers,['atlas','grid','registered'],'Atlas should retain its artwork and grid');
}

const clarity=new ThemeCartography({imageFactory:()=>({naturalWidth:1536,naturalHeight:1024})});clarity.setBaseline(split);
for(const theme of RASTER_THEMES){
  clarity.setTheme(theme);const image=clarity.images.get(theme).image;image.onload();
  const world=imageWorldBounds(clarity.decorativeBounds,1.5),unit=world.width/image.naturalWidth;
  for(const magnification of [.5,1.25,2.625,3.999,4,256]){
    const draws=[],context={save(){},restore(){},translate(){},scale(){},drawImage(){draws.push({opacity:this.globalAlpha,smoothing:this.imageSmoothingEnabled,quality:this.imageSmoothingQuality,filter:this.filter,blend:this.globalCompositeOperation});}};
    const camera={x:clarity.bounds.x,y:clarity.bounds.y,zoom:magnification/unit};clarity.drawBackground(context,{theme,camera,width:1280,height:720});
    const expected=rasterDetailOpacity(world,image,camera)*(theme==='elden-ring'?.86:1);
    if(expected===0)assert.equal(draws.length,0,`${theme} must skip unreadable image magnification`);
    else{assert(draws.length>0);for(const draw of draws){assert(Math.abs(draw.opacity-expected)<1e-12,`${theme} must use the shared source-pixel clarity rule`);assert.equal(draw.smoothing,true);assert.equal(draw.quality,'high');assert.equal(draw.filter,'none','Every map must preserve its source colors without a browser filter');assert.equal(draw.blend,'source-over','Every map must use normal compositing');}}
  }
}
clarity.destroy();

const outlying=Array.from({length:100},(_,i)=>({x:i*10,y:i*5,visible:i===50}));
outlying[0].x=outlying[0].y=-10000;outlying[99].x=outlying[99].y=10000;
const outlyingBefore=structuredClone(outlying),registered=new ThemeCartography({imageFactory:()=>({naturalWidth:1536,naturalHeight:1024})});
registered.setBaseline(outlying);
const fixedFull=registered.bounds,fixedCore=registered.decorativeBounds;
assert.deepEqual(fixedFull,{x:0,y:0,width:20000,height:20000});
assert.deepEqual(fixedCore,{x:495,y:247.5,width:950,height:475},'All baseline games, including hidden ones, must define the static central terrain frame');
assert(fixedCore.width<fixedFull.width/10,'A few distant games must not force generic artwork to enlarge across their empty gaps');
for(const theme of RASTER_THEMES){
  registered.setTheme(theme);const image=registered.images.get(theme).image;image.onload();
  const reference=fixedCore,world=imageWorldBounds(reference,1.5);
  for(const camera of [{x:reference.x,y:reference.y,zoom:.04},{x:reference.x+100,y:reference.y-60,zoom:.4}]){
    const imagesDrawn=[],ctx={save(){},restore(){},translate(){},scale(){},drawImage(...args){imagesDrawn.push(args);}};
    registered.drawBackground(ctx,{theme,width:1280,height:720,camera,selectedId:'game',filteredNodes:[]});
    const expected=rasterDetailOpacity(world,image,camera)===0?[]:reflectedImageTiles(world,camera,1280,720,image.naturalWidth,image.naturalHeight);
    assert.equal(imagesDrawn.length,expected.length,'Each theme must draw from its intended static baseline frame');
    for(const [i,draw] of imagesDrawn.entries()){
      const rect=expected[i];
      assert.deepEqual(draw.slice(1,5),[rect.sx,rect.sy,rect.sw,rect.sh],'Source crops must preserve the registered image landmark through camera changes');
      assert.deepEqual(draw.slice(-2),[rect.width,rect.height]);
    }
    assert.equal(registered.bounds,fixedFull);assert.equal(registered.decorativeBounds,fixedCore,'Selection, filtering, theme changes and camera movement must not recalculate terrain framing');
  }
  registered.setTheme('atlas');registered.setTheme(theme);
  assert.equal(registered.decorativeBounds,fixedCore,'Revisiting a theme must reuse its baseline registration');
}
assert.deepEqual(outlying,outlyingBefore,'Choosing clearer artwork framing must preserve every game coordinate and visibility');
registered.destroy();assert.equal(registered.decorativeBounds,null);

const labels=Object.create(GameMap.prototype),fonts=[];
Object.assign(labels,{width:1200,height:800,camera:{zoom:.5},theme:'atlas',fontDisplay:'"Game Display",serif',fontUI:'"Game UI",sans-serif',toScreen:(x,y)=>({x,y}),palette:{bg:'#000',text:'#fff',muted:'#aaa',clusters:Array(8).fill('#ccc')},regions:[{category:true,i:0,label:'Action',x:300,y:250}],semanticRegions:[{label:'Platformer',x:700,y:500}]});
const labelCtx={save(){},restore(){},measureText(text){fonts.push(this.font);return {width:text.length*6};},beginPath(){},moveTo(){},lineTo(){},stroke(){},strokeText(){},fillText(){}};
labels.drawCategoryLabels(labelCtx,[]);
assert(fonts.some(font=>font.includes('Game Display'))&&fonts.some(font=>font.includes('Game UI')),'Category and neighborhood Canvas labels must honor their loaded game fonts');
console.log('Theme cartography checks passed: aspect-preserving cover crops, registered sheets and independent backgrounds, lazy artwork lifecycle, normal compositing, deep-zoom clarity, stable selection/filter registration, bounded drawing, data preservation, and Canvas typography.');
