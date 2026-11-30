import assert from 'node:assert/strict';
import {baselineBounds,decorativeBaselineBounds,imageWorldBounds,clippedImageRect,reflectedImageTiles,maskHallownestVoid,ambienceImageRect,HALLOWNEST_SCENE_MATTE,ThemeCartography,RASTER_THEMES,AMBIENCE_ASSETS} from '../dist/theme-cartography.js';
import {rasterDetailOpacity} from '../dist/raster-clarity.js';
import {GameMap} from '../dist/map-engine.js';

function contrastContext(events=[]){
  return {createRadialGradient(...args){const gradient={args,stops:[],addColorStop(at,color){this.stops.push([at,color]);}};return gradient;},fillRect(...args){events.push({type:'matte',args,alpha:this.globalAlpha,blend:this.globalCompositeOperation,filter:this.filter,gradient:this.fillStyle});}};
}
assert.deepEqual(HALLOWNEST_SCENE_MATTE,{color:'3,9,18',centerOpacity:.55,edgeOpacity:.2,plateau:.5});
const matteRGB=HALLOWNEST_SCENE_MATTE.color.split(',').map(Number),brightScene=[110,140,160];
const darkened=brightScene.map((channel,i)=>channel*(1-HALLOWNEST_SCENE_MATTE.centerOpacity)+matteRGB[i]*HALLOWNEST_SCENE_MATTE.centerOpacity);
function luminance(rgb){return rgb.map(channel=>channel/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);}
assert((luminance([245,242,228])+.05)/(luminance(darkened)+.05)>8,'The Greenpath scene matte must preserve strong contrast for ivory foreground ink over a bright background sample');

for(const [width,height] of [[1874,921],[1874,837],[1440,900],[1280,720],[390,844],[320,568],[4000,2000],[1,1]]){
  const iw=2560,ih=1440,r=ambienceImageRect(iw,ih,width,height);
  assert(Object.values(r).every(Number.isFinite)&&r.sw>0&&r.sh>0);
  assert.deepEqual([r.x,r.y,r.width,r.height],[0,0,width,height],'One full-scene image must fill the viewport without letterboxing or slice seams');
  assert(r.sx>=0&&r.sy>=0&&r.sx+r.sw<=iw+1e-7&&r.sy+r.sh<=ih+1e-7,'The scene crop must stay inside the native artwork');
  assert(Math.abs(r.width/r.sw-r.height/r.sh)<1e-10,'Scene architecture must preserve its aspect ratio without stretching');
  assert(Math.abs(r.sx-(iw-r.sw)/2)<1e-10&&Math.abs(r.sy-(ih-r.sh)/2)<1e-10,'Scene cropping must remain centered');
  assert(Math.abs(r.sw-iw)<1e-7||Math.abs(r.sh-ih)<1e-7,'Cover sizing must retain one complete image dimension');
}
assert(ambienceImageRect(2560,1440,1874,921).sh/1440>.87,'The actual native wide scene must retain over 87% of its height');
assert.equal(ambienceImageRect(2560,1440,390,844).sh,1440,'Portrait viewports must retain the complete native scene height while centering its crop');
assert.deepEqual(ambienceImageRect(2560,1440,1280,720),{sx:0,sy:0,sw:2560,sh:1440,x:0,y:0,width:1280,height:720},'A matching landscape viewport must show the entire native scene');
for(const dims of [[0,1086,390,844],[1448,-1,390,844],[1448,1086,NaN,844],[1448,1086,390,Infinity]])assert.equal(ambienceImageRect(...dims),null,'Invalid viewport/source dimensions must safely skip ambience');

const samplePixels=new Uint8ClampedArray([
  0,2,17,255,1,5,19,255,4,8,28,255,20,26,36,255,
  55,75,110,255,18,16,12,255,24,17,25,255,0,0,0,255,
  4,8,28,81,11,16,20,255,
]);
const originalPixels=samplePixels.slice();
assert.equal(maskHallownestVoid(samplePixels),samplePixels,'Masking must reuse the native pixel buffer');
for(let i=0;i<samplePixels.length;i+=4)assert.deepEqual(samplePixels.slice(i,i+3),originalPixels.slice(i,i+3),'Masking may alter alpha only; room, outline and edge RGB must remain exact');
assert.deepEqual([...samplePixels].filter((_,i)=>i%4===3),[0,0,128,255,255,255,255,255,41,255],'Only the dark navy void must become transparent, with a soft edge and preserved existing alpha');
const ramp=new Uint8ClampedArray(Array.from({length:17},(_,i)=>[0,2,20+i,255]).flat());maskHallownestVoid(ramp);
const rampAlpha=[...ramp].filter((_,i)=>i%4===3);assert.equal(rampAlpha[0],0);assert.equal(rampAlpha.at(-1),255);
assert(rampAlpha.every((alpha,i)=>i===0||alpha>=rampAlpha[i-1]),'The navy edge must become smoothly opaque without a hard threshold');
function makeCanvasFactory(){
  const canvases=[];
  const factory=(width,height)=>{
    const canvas={width,height,reads:0,writes:0,sourceDraws:[],pixels:{data:originalPixels.slice()}};
    const ctx={drawImage(...args){canvas.sourceDraws.push(args);},getImageData(...args){assert.deepEqual(args,[0,0,width,height]);canvas.reads++;return canvas.pixels;},putImageData(pixels,...args){assert.equal(pixels,canvas.pixels);assert.deepEqual(args,[0,0]);canvas.writes++;}};
    canvas.getContext=(kind,options)=>{assert.equal(kind,'2d');assert.deepEqual(options,{willReadFrequently:true});return ctx;};canvases.push(canvas);return canvas;
  };
  factory.canvases=canvases;return factory;
}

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
const before=structuredClone(split),roomBounds=baselineBounds(split);

const requested=[],images=[],redraws=[];
const canvasFactory=makeCanvasFactory();
const cartography=new ThemeCartography({redraw:()=>redraws.push(cartography.theme),canvasFactory,imageFactory:()=>{const image={naturalWidth:1536,naturalHeight:1024,set src(value){this.url=value;if(value===AMBIENCE_ASSETS.hallownest){this.naturalWidth=2560;this.naturalHeight=1440;}requested.push(value);}};images.push(image);return image;}});
for(const theme of ['atlas','night-city','wasteland'])cartography.setTheme(theme);
assert.equal(requested.length,0,'Code-native themes must not download terrain');
assert.equal(cartography.ambienceImages.size,0,'Cavern ambience must remain lazy before Hallownest is selected');
assert(!('portraitAmbienceImages' in cartography),'The native scene must use one cache for every viewport orientation');
cartography.setBaseline(split);
const fixedBounds=cartography.bounds;
assert(!('geometry' in cartography)&&!('rooms' in cartography)&&!('positionSignature' in cartography),'A generated map must not retain procedural geometry or rebuild caches');
for(const hook of ['setNeighborhoods','setSelection','drawRooms'])assert.equal(typeof cartography[hook],'undefined','Obsolete procedural architecture hooks must be retired');
cartography.setTheme('elden-ring');assert.equal(requested.length,1);assert.match(requested[0],/elden-ring-terrain\.png$/);
cartography.setTheme('sheikah');images[0].onload();assert.equal(redraws.length,0,'A late background for a previously active theme must not trigger a stale redraw');
images[1].onload();assert.deepEqual(redraws,['sheikah'],'Loaded active imagery must schedule a redraw');
cartography.setTheme('elden-ring');assert.equal(requested.length,2,'Revisiting a theme must reuse its loaded image');
cartography.setTheme('skyrim');images[2].onerror();
assert.equal(cartography.images.get('skyrim').status,'failed','A failed image must settle rather than retry forever');
cartography.setTheme('hallownest');
assert(requested.includes('./theme-assets/hallownest-map.png'),'Hallownest must load the complete generated map');
assert.deepEqual(AMBIENCE_ASSETS,{hallownest:'./theme-assets/hallownest-greenpath.png'});
assert.equal(requested.filter(url=>url===AMBIENCE_ASSETS.hallownest).length,1,'Hallownest must request its separate ambience exactly once');
const hallownestImage=cartography.images.get('hallownest').image;hallownestImage.onload();
const hallownestSource=cartography.images.get('hallownest').source;
assert.equal(canvasFactory.canvases.length,1,'Only the Hallownest map needs a transparent derivative');
assert.equal(hallownestSource.width,hallownestImage.naturalWidth);assert.equal(hallownestSource.height,hallownestImage.naturalHeight);
assert.deepEqual(hallownestSource.sourceDraws,[[hallownestImage,0,0]],'The mask must start with the unscaled original artwork');
assert.equal(hallownestSource.reads,1);assert.equal(hallownestSource.writes,1);
assert.deepEqual(hallownestSource.pixels.data,samplePixels,'The cached map must contain the alpha-only mask');
function captureMap(map){
  const draws=[],events=[],ctx={...contrastContext(events),save(){},restore(){},translate(){assert.fail('Hallownest must not tile or reflect');},scale(){assert.fail('Hallownest must not mirror');},drawImage(...args){const draw={alpha:this.globalAlpha,blend:this.globalCompositeOperation,filter:this.filter,args};draws.push(draw);events.push({type:'image',...draw});}};draws.events=events;
  assert.equal(cartography.drawBackground(ctx,map),true);return draws;
}
const hk={theme:'hallownest',width:1280,height:720,camera:{x:roomBounds.x,y:roomBounds.y,zoom:.04}};
const initial=captureMap(hk);assert.equal(initial.length,1,'A visible Hallownest map must draw exactly one generated image');
const initialArgs=initial[0].args;
assert.equal(initialArgs[0],hallownestSource,'Hallownest must draw the cached transparent source instead of the opaque image');
assert(initialArgs.slice(1,5).every((n,i)=>Math.abs(n-[0,0,hallownestImage.naturalWidth,hallownestImage.naturalHeight][i])<1e-7),'The overview must preserve the complete unreflected artwork');
assert(Math.abs(initialArgs[7]/initialArgs[8]-hallownestImage.naturalWidth/hallownestImage.naturalHeight)<1e-8,'The generated map must preserve its true aspect ratio');
assert.deepEqual([initialArgs[5]+initialArgs[7]/2,initialArgs[6]+initialArgs[8]/2],[hk.width/2,hk.height/2],'The generated map must be centered on the baseline game world');
hk.camera.x+=100;hk.camera.y+=60;const panned=captureMap(hk)[0].args;
assert(Math.abs(panned[5]-initialArgs[5]+4)<1e-8&&Math.abs(panned[6]-initialArgs[6]+2.4)<1e-8,'The cave map must move with world panning');
hk.camera={x:roomBounds.x,y:roomBounds.y,zoom:.08};const zoomed=captureMap(hk)[0].args;
assert(Math.abs(zoomed[7]-initialArgs[7]*2)<1e-8&&Math.abs(zoomed[8]-initialArgs[8]*2)<1e-8,'The cave map must zoom with its baseline world');
hk.camera.zoom=.04;
for(const selected of [split[0],split[200],split.at(-1),null]){
  hk.selectedId=selected?.id||null;
  assert.deepEqual(captureMap(hk)[0].args,initialArgs,'Selecting and closing a game must not regenerate or move any chamber artwork');
}
hk.filteredNodes=split.map((node,i)=>({...node,visible:i%3===0}));
assert.equal(cartography.bounds,fixedBounds,'Visibility-only filtering must preserve baseline image registration');
assert.deepEqual(captureMap(hk)[0].args,initialArgs,'Filtering must not redraw or rearrange the generated cave map');
cartography.setTheme('atlas');cartography.setTheme('hallownest');
assert.equal(cartography.images.get('hallownest').image,hallownestImage,'Revisiting Hallownest must reuse the generated map');
assert.deepEqual(split,before,'Generated cartography and selection must never edit game positions or visibility');
for(const [width,height] of [[1280,720],[390,844]])for(const zoom of [.005,.5,1,16,256]){
  const draws=captureMap({...hk,width,height,camera:{x:roomBounds.x,y:roomBounds.y,zoom}});
  const expected=rasterDetailOpacity(imageWorldBounds(fixedBounds,hallownestImage.naturalWidth/hallownestImage.naturalHeight),hallownestImage,{zoom});
  assert.equal(draws.length,expected>0?1:0,'Only source detail that remains useful at the current magnification should draw');
  if(!draws.length)continue;
  const [image,sx,sy,sw,sh,dx,dy,dw,dh]=draws[0].args;
  assert([sx,sy,sw,sh,dx,dy,dw,dh].every(Number.isFinite));
  assert.equal(image,hallownestSource);assert(sx>=0&&sy>=0&&sw>0&&sh>0&&sx+sw<=hallownestImage.naturalWidth+1e-7&&sy+sh<=hallownestImage.naturalHeight+1e-7,'The source crop must remain inside the cave map');
  assert(dx>=0&&dy>=0&&dx+dw<=width+1e-7&&dy+dh<=height+1e-7,'Only the visible portion should be drawn at every zoom');
}
assert.equal(captureMap({...hk,camera:{x:1e8,y:1e8,zoom:256}}).length,0,'Panning outside the finite map must reveal no repeated or mirrored architecture');

const ambienceImage=cartography.ambienceImages.get('hallownest').image,redrawCount=redraws.length;ambienceImage.onload();
assert.equal(redraws.length,redrawCount+1,'Finishing the active backdrop must schedule a redraw');
const layered=captureMap(hk);assert.equal(layered.length,2,'Hallownest must use one scene image and one connected map');
assert.equal(layered[0].args[0],ambienceImage);assert.equal(layered[0].blend,'source-over');assert.equal(layered[0].alpha,1);
assert.equal(layered[0].filter,'none','Cavern ambience must retain its original tone');
assert.equal(layered[1].args[0],hallownestSource);assert.equal(layered[1].blend,'source-over','Transparent negative space must reveal the ambience without changing room colors');
assert.equal(layered[1].filter,'none','Hallownest must not depend on browser Canvas filters or screen blending');
assert.deepEqual(layered[1].args,initialArgs,'Adding ambience must preserve the exact connected-map source crop and world registration');
assert.deepEqual(layered.events.map(event=>event.type),['image','matte','image'],'The contrast matte must sit strictly between the scene and connected map');
const matte=layered.events[1];assert.deepEqual(matte.args,[0,0,hk.width,hk.height]);assert.equal(matte.alpha,1);assert.equal(matte.blend,'source-over');assert.equal(matte.filter,'none');
assert.deepEqual(matte.gradient.stops,[[0,'rgba(3,9,18,0.55)'],[.5,'rgba(3,9,18,0.55)'],[1,'rgba(3,9,18,0.2)']],'A broad central plateau must feather into a lighter edge scrim without dimming foreground ink');
assert.deepEqual(matte.gradient.args,[hk.width/2,hk.height/2,0,hk.width/2,hk.height/2,Math.hypot(hk.width/2,hk.height/2)]);
assert.equal(layered[1].alpha,initial[0].alpha,'Adding scene contrast must preserve the room layer opacity');
const sceneRequests=requested.length;
assert.equal(captureMap({...hk,width:390,height:844})[0].args[0],ambienceImage,'A portrait viewport must use the same native game scene');
assert.equal(captureMap(hk)[0].args[0],ambienceImage,'Returning to landscape must immediately reuse the native scene');
assert.equal(requested.length,sceneRequests,'Orientation changes must not initiate another scene request');
for(const [width,height] of [[1874,921],[1280,720],[390,844]]){
  let firstScene,firstMatte;
  for(const camera of [{x:roomBounds.x,y:roomBounds.y,zoom:.04},{x:roomBounds.x+100,y:roomBounds.y+60,zoom:.5},{x:1e8,y:-1e8,zoom:256}]){
    const scene=captureMap({...hk,width,height,camera});assert(scene.length>=1&&scene.length<=2,'Cavern ambience and map must stay bounded to two image draws');
    const backdrops=scene.filter(draw=>draw.args[0]===ambienceImage);assert.equal(backdrops.length,1,'The same native scene must remain visible when the map is outside view or faded at deep zoom');
    const draw=backdrops[0],r=ambienceImageRect(ambienceImage.naturalWidth,ambienceImage.naturalHeight,width,height);
    assert.deepEqual(draw.args.slice(1),[r.sx,r.sy,r.sw,r.sh,r.x,r.y,r.width,r.height],'The runtime must draw one centered aspect-preserving scene directly from the original image');
    assert.equal(draw.blend,'source-over');assert.equal(draw.filter,'none');assert.equal(draw.alpha,1);
    if(firstScene)assert.deepEqual(draw.args,firstScene,'Pan and zoom must not move, mirror, or repeat the game scene');firstScene=draw.args;
    const matte=scene.events.filter(event=>event.type==='matte');assert.equal(matte.length,1);assert.deepEqual(matte[0].args,[0,0,width,height],'The backdrop contrast matte must cover the full viewport');
    const matteGeometry={args:matte[0].args,gradientArgs:matte[0].gradient.args,stops:matte[0].gradient.stops};
    if(firstMatte)assert.deepEqual(matteGeometry,firstMatte,'Scene contrast must remain camera independent');firstMatte=matteGeometry;
    if(camera.zoom===256)assert.equal(scene.length,1,'Only the scene remains after the map source detail fades away');
  }
}
const saved=[],stateful={...contrastContext(),globalAlpha:.37,globalCompositeOperation:'multiply',filter:'grayscale(.2)',fillStyle:'#123456',imageSmoothingEnabled:false,imageSmoothingQuality:'low',save(){saved.push({globalAlpha:this.globalAlpha,globalCompositeOperation:this.globalCompositeOperation,filter:this.filter,fillStyle:this.fillStyle,imageSmoothingEnabled:this.imageSmoothingEnabled,imageSmoothingQuality:this.imageSmoothingQuality});},restore(){Object.assign(this,saved.pop());},drawImage(){}};
cartography.drawBackground(stateful,hk);
assert.equal(stateful.globalCompositeOperation,'multiply','Backdrop and map blending must not leak into foreground layers');
assert.equal(stateful.filter,'grayscale(.2)','Backdrop and map filter state must not leak into foreground layers');
assert.equal(stateful.globalAlpha,.37);assert.equal(stateful.imageSmoothingEnabled,false);assert.equal(stateful.imageSmoothingQuality,'low');assert.equal(saved.length,0);
assert.equal(stateful.fillStyle,'#123456','The background matte must restore paint state for map rooms, icons and labels');
const draws=[],ctx={save(){},restore(){},translate(){},scale(){},drawImage(...args){draws.push({alpha:this.globalAlpha,args});}};
cartography.setTheme('elden-ring');
const map={theme:'elden-ring',camera:{x:roomBounds.x,y:roomBounds.y,zoom:.4},width:1280,height:720};
assert.equal(cartography.drawBackground(ctx,map),true);
assert(draws.length>=1&&draws.length<=9);const detailDrawStart=draws.length;map.camera.zoom=256;cartography.drawBackground(ctx,map);
assert.equal(draws.length,detailDrawStart,'Magnified raster blocks must disappear completely at deep zoom');
assert.equal(hallownestSource.reads,1);assert.equal(hallownestSource.writes,1);assert.equal(canvasFactory.canvases.length,1,'Pan, zoom, selection, filtering and theme revisits must reuse one cached native-size mask');
cartography.destroy();assert(images.every(image=>image.onload===null&&image.onerror===null),'Destroying the map must detach late image callbacks');
assert.equal(cartography.ambienceImages.size,0,'Destroying the map must release the background cache');
assert.deepEqual([hallownestSource.width,hallownestSource.height],[0,0],'Destroying the map must release the transparent surface memory');

const pendingImages=[],pendingRequests=[],pendingRedraws=[],pending=new ThemeCartography({redraw:()=>pendingRedraws.push(pending.theme),imageFactory:()=>{const image={naturalWidth:1536,naturalHeight:1024,set src(value){pendingRequests.push(value);}};pendingImages.push(image);return image;}});
pending.setBaseline(split);pending.setTheme('hallownest');pending.setTheme('atlas');pending.ambienceImages.get('hallownest').image.onload();
assert.equal(pendingRedraws.length,0,'A late backdrop for an inactive theme must not redraw the map');
pending.setTheme('hallownest');assert.equal(pendingRequests.length,2,'Theme revisits must reuse both background and map requests');
pending.images.get('hallownest').image.onerror();const fallback=[];
assert.equal(pending.drawBackground({...contrastContext(),save(){},restore(){},drawImage(...args){fallback.push(args);}},hk),true);
assert.equal(fallback.length,1);assert.equal(fallback[0][0],pending.ambienceImages.get('hallownest').image,'A failed map must not suppress an already loaded ambience');
pending.ambienceImages.get('hallownest').image.onerror();pending.setTheme('atlas');pending.setTheme('hallownest');
assert.equal(pendingRequests.length,2,'Failed backdrop requests must settle without a retry loop');pending.destroy();
assert(pendingImages.every(image=>image.onload===null&&image.onerror===null),'Destroy must detach both pending ambience and map callbacks');

for(const failure of ['missing-context','readback']){
  let surfaces=0;
  const unavailable=new ThemeCartography({imageFactory:()=>({naturalWidth:1536,naturalHeight:1024}),canvasFactory:()=>{
    surfaces++;return {getContext(){return failure==='missing-context'?null:{drawImage(){},getImageData(){throw new Error('Readback unavailable');}};}};
  }});
  unavailable.setBaseline(split);unavailable.setTheme('hallownest');
  unavailable.ambienceImages.get('hallownest').image.onload();unavailable.images.get('hallownest').image.onload();
  assert.equal(unavailable.images.get('hallownest').status,'failed','A mask failure must settle without exposing the original opaque sheet');
  const draws=[];unavailable.drawBackground({...contrastContext(),save(){},restore(){},drawImage(...args){draws.push(args);}},hk);
  assert.equal(draws.length,1);assert.equal(draws[0][0],unavailable.ambienceImages.get('hallownest').image,'A mask failure must retain the untouched cavern scene');
  unavailable.setTheme('atlas');unavailable.setTheme('hallownest');assert.equal(surfaces,1,'Failed masks must not trigger repeated native-size readbacks');unavailable.destroy();
}
const lateFactory=makeCanvasFactory(),late=new ThemeCartography({canvasFactory:lateFactory,imageFactory:()=>({naturalWidth:1536,naturalHeight:1024})});
late.setTheme('hallownest');const lateCallback=late.images.get('hallownest').image.onload;late.destroy();lateCallback();
assert.equal(lateFactory.canvases.length,0,'A late image callback must never allocate a surface after the map is destroyed');

const clarity=new ThemeCartography({canvasFactory:makeCanvasFactory(),imageFactory:()=>({naturalWidth:1536,naturalHeight:1024})});clarity.setBaseline(split);
for(const theme of RASTER_THEMES){
  clarity.setTheme(theme);const image=clarity.images.get(theme).image;image.onload();
  const registration=theme==='hallownest'?clarity.bounds:clarity.decorativeBounds,world=imageWorldBounds(registration,image.naturalWidth/image.naturalHeight),unit=world.width/image.naturalWidth;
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
const outlyingBefore=structuredClone(outlying),registered=new ThemeCartography({canvasFactory:makeCanvasFactory(),imageFactory:()=>({naturalWidth:1448,naturalHeight:1086})});
registered.setBaseline(outlying);
const fixedFull=registered.bounds,fixedCore=registered.decorativeBounds;
assert.deepEqual(fixedFull,{x:0,y:0,width:20000,height:20000});
assert.deepEqual(fixedCore,{x:495,y:247.5,width:950,height:475},'All baseline games, including hidden ones, must define the static central terrain frame');
assert(fixedCore.width<fixedFull.width/10,'A few distant games must not force generic artwork to enlarge across their empty gaps');
for(const theme of RASTER_THEMES){
  registered.setTheme(theme);const image=registered.images.get(theme).image;image.onload();
  const reference=theme==='hallownest'?fixedFull:fixedCore,world=imageWorldBounds(reference,image.naturalWidth/image.naturalHeight);
  for(const camera of [{x:reference.x,y:reference.y,zoom:.04},{x:reference.x+100,y:reference.y-60,zoom:.4}]){
    const imagesDrawn=[],ctx={save(){},restore(){},translate(){},scale(){},drawImage(...args){imagesDrawn.push(args);}};
    registered.drawBackground(ctx,{theme,width:1280,height:720,camera,selectedId:'game',filteredNodes:[]});
    const expected=rasterDetailOpacity(world,image,camera)===0?[]:theme==='hallownest'?[clippedImageRect(world,camera,1280,720,image.naturalWidth,image.naturalHeight)].filter(Boolean):reflectedImageTiles(world,camera,1280,720,image.naturalWidth,image.naturalHeight);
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
console.log('Theme cartography checks passed: background-only contrast matte, aspect-preserving native game scene, one cache for all orientations, alpha-only navy masking, cached native-size connected map, lazy map/backdrop lifecycle, normal compositing, deep-zoom clarity, stable selection/filter registration, bounded drawing, data preservation, and Canvas typography.');
