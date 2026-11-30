// Decorative cartography only. Game positions, recommendation scores, picking,
// and the GPU point layer never depend on this module.
import {rasterDetailOpacity} from './raster-clarity.js?v=1';
import {centralMapBounds} from './map-bounds.js?v=1';
const TAU=Math.PI*2;
export const CARTOGRAPHIC_THEMES=Object.freeze(['elden-ring','sheikah','skyrim','hallownest']);
export const RASTER_THEMES=Object.freeze([...CARTOGRAPHIC_THEMES,'frontier']);
export const RASTER_ASSETS=Object.freeze(Object.fromEntries(RASTER_THEMES.map(theme=>[theme,`./theme-assets/${theme}-${theme==='hallownest'?'map':'terrain'}.png`])));
export const AMBIENCE_ASSETS=Object.freeze({hallownest:'./theme-assets/hallownest-greenpath.png'});
export const HALLOWNEST_SCENE_MATTE=Object.freeze({color:'3,9,18',centerOpacity:.55,edgeOpacity:.20,plateau:.5});
const isTheme=theme=>CARTOGRAPHIC_THEMES.includes(theme);

// The generated map's negative space is dark navy, rather than transparent.
// Key only that hue: neutral black outlines and dark colored room fills retain
// their original alpha, and every RGB byte stays unchanged. The soft upper
// range retains the antialiased edge without applying a filter to the artwork.
export function maskHallownestVoid(data){
  for(let i=0;i<data.length;i+=4){
    const r=data[i],g=data[i+1],b=data[i+2];
    if(b-r<6||b-g<5||b>=36)continue;
    const t=Math.max(0,(b-20)/16);
    data[i+3]=Math.round(data[i+3]*t*t*(3-2*t));
  }
  return data;
}

// Keep the native game scene's architecture proportional in every viewport.
export function ambienceImageRect(imageWidth,imageHeight,width,height){
  if(![imageWidth,imageHeight,width,height].every(n=>Number.isFinite(n)&&n>0))return null;
  const scale=Math.max(width/imageWidth,height/imageHeight),sw=width/scale,sh=height/scale;
  return {sx:(imageWidth-sw)/2,sy:(imageHeight-sh)/2,sw,sh,x:0,y:0,width,height};
}

function rasterCanvas(width,height){
  const canvas=typeof OffscreenCanvas==='function'?new OffscreenCanvas(width,height):globalThis.document?.createElement('canvas');
  if(canvas){canvas.width=width;canvas.height=height;}
  return canvas;
}

export function baselineBounds(nodes){
  let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
  for(const n of nodes){if(!Number.isFinite(n.x)||!Number.isFinite(n.y))continue;minX=Math.min(minX,n.x);minY=Math.min(minY,n.y);maxX=Math.max(maxX,n.x);maxY=Math.max(maxY,n.y);}
  if(!Number.isFinite(minX))return null;
  const width=Math.max(160,maxX-minX),height=Math.max(160,maxY-minY);
  return {x:(minX+maxX)/2,y:(minY+maxY)/2,width,height};
}

// Generic terrain describes the central game area used by the overview. Capture
// it once from all baseline nodes; filters and later camera/layout motion must
// not move the artwork. Hallownest keeps its authored full-world registration.
export function decorativeBaselineBounds(nodes){
  const bounds=centralMapBounds(nodes);if(!bounds)return null;
  return {x:(bounds.minX+bounds.maxX)/2,y:(bounds.minY+bounds.maxY)/2,width:Math.max(160,bounds.maxX-bounds.minX),height:Math.max(160,bounds.maxY-bounds.minY)};
}

// Keep the background registered to the baseline world, rather than the
// viewport or the current filters/preferences. Changing themes preserves it.
export function imageWorldBounds(bounds,aspect=1.5){
  if(!bounds)return null;
  let width=bounds.width*1.48,height=bounds.height*1.48;
  if(width/height<aspect)width=height*aspect;else height=width/aspect;
  return {x:bounds.x-width/2,y:bounds.y-height/2,width,height};
}

export function clippedImageRect(world,camera,width,height,imageWidth,imageHeight){
  if(!world||!Number.isFinite(camera.zoom)||camera.zoom<=0)return null;
  const left=(world.x-camera.x)*camera.zoom+width/2,top=(world.y-camera.y)*camera.zoom+height/2;
  const dw=world.width*camera.zoom,dh=world.height*camera.zoom;
  const x=Math.max(0,left),y=Math.max(0,top),right=Math.min(width,left+dw),bottom=Math.min(height,top+dh);
  if(right<=x||bottom<=y)return null;
  return {sx:(x-left)/dw*imageWidth,sy:(y-top)/dh*imageHeight,sw:(right-x)/dw*imageWidth,sh:(bottom-y)/dh*imageHeight,x,y,width:right-x,height:bottom-y};
}

// Extend the same registered illustration with reflected neighboring sheets.
// Adjacent edge pixels match. Find the sheets intersecting the camera instead
// of assuming the visible area is near the origin.
export function reflectedImageTiles(world,camera,width,height,imageWidth,imageHeight){
  if(!world||![world.width,world.height,camera.zoom,width,height,imageWidth,imageHeight]
    .every(value=>Number.isFinite(value)&&value>0))return [];
  const visibleRange=(center,viewport,origin,span)=>{
    const half=viewport/(2*camera.zoom);
    return [Math.floor((center-half-origin)/span),Math.ceil((center+half-origin)/span)-1];
  };
  let sheet=world;
  let [firstX,lastX]=visibleRange(camera.x,width,sheet.x,sheet.width);
  let [firstY,lastY]=visibleRange(camera.y,height,sheet.y,sheet.height);
  // At unusually low scales enlarge the copies around the same world center
  // so filling the canvas does not require hundreds of draw calls.
  if((lastX-firstX+1)*(lastY-firstY+1)>36){
    const scale=Math.max(width/(1.99*world.width*camera.zoom),height/(1.99*world.height*camera.zoom));
    sheet={x:world.x+(1-scale)*world.width/2,y:world.y+(1-scale)*world.height/2,width:world.width*scale,height:world.height*scale};
    [firstX,lastX]=visibleRange(camera.x,width,sheet.x,sheet.width);
    [firstY,lastY]=visibleRange(camera.y,height,sheet.y,sheet.height);
  }
  if(![firstX,lastX,firstY,lastY].every(Number.isSafeInteger))return [];
  const rects=[];
  for(let ty=firstY;ty<=lastY;ty++)for(let tx=firstX;tx<=lastX;tx++){
    const tile={...sheet,x:sheet.x+tx*sheet.width,y:sheet.y+ty*sheet.height},rect=clippedImageRect(tile,camera,width,height,imageWidth,imageHeight);
    if(!rect)continue;
    rect.flipX=Math.abs(tx)%2===1;rect.flipY=Math.abs(ty)%2===1;
    if(rect.flipX)rect.sx=Math.max(0,imageWidth-rect.sx-rect.sw);
    if(rect.flipY)rect.sy=Math.max(0,imageHeight-rect.sy-rect.sh);
    rects.push(rect);
  }
  return rects;
}

export class ThemeCartography{
  constructor({redraw=()=>{},imageFactory=()=>new Image(),canvasFactory=rasterCanvas}={}){this.redraw=redraw;this.imageFactory=imageFactory;this.canvasFactory=canvasFactory;this.images=new Map();this.ambienceImages=new Map();this.theme=null;this.bounds=null;this.decorativeBounds=null;this.destroyed=false;}
  setBaseline(nodes){this.bounds=baselineBounds(nodes);this.decorativeBounds=decorativeBaselineBounds(nodes);}
  setTheme(theme){this.theme=theme;if(RASTER_THEMES.includes(theme))this.load(theme);if(AMBIENCE_ASSETS[theme])this.loadImage(this.ambienceImages,theme,AMBIENCE_ASSETS[theme]);}
  load(theme){this.loadImage(this.images,theme,RASTER_ASSETS[theme]);}
  loadImage(cache,theme,url){
    if(this.destroyed||!url||cache.has(theme))return;
    const image=this.imageFactory(),entry={image,status:'loading'};cache.set(theme,entry);
    image.decoding='async';
    image.onload=()=>{
      if(this.destroyed)return;
      entry.status='ready';
      if(cache===this.images&&theme==='hallownest'){
        // Read back once at the image's native resolution, never while drawing
        // or panning. Keep the original image as the sole coordinate reference.
        try{
          const canvas=this.canvasFactory(image.naturalWidth,image.naturalHeight),ctx=canvas?.getContext('2d',{willReadFrequently:true});
          if(!ctx)throw new Error('A transparent map surface is unavailable');
          ctx.drawImage(image,0,0);
          const pixels=ctx.getImageData(0,0,image.naturalWidth,image.naturalHeight);
          maskHallownestVoid(pixels.data);ctx.putImageData(pixels,0,0);entry.source=canvas;
        }catch{entry.status='failed';}
      }
      if(this.theme===theme)this.redraw();
    };
    image.onerror=()=>{if(this.destroyed)return;entry.status='failed';if(this.theme===theme)this.redraw();};
    image.src=url;
  }
  drawAmbience(ctx,map){
    if(![map.width,map.height].every(n=>Number.isFinite(n)&&n>0))return false;
    const entry=this.ambienceImages.get(map.theme);if(entry?.status!=='ready')return false;
    const image=entry.image;if(!(image.naturalWidth>0&&image.naturalHeight>0))return false;
    const rect=ambienceImageRect(image.naturalWidth,image.naturalHeight,map.width,map.height);if(!rect)return false;
    ctx.save();ctx.globalAlpha=1;ctx.globalCompositeOperation='source-over';ctx.filter='none';ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';
    ctx.drawImage(image,rect.sx,rect.sy,rect.sw,rect.sh,rect.x,rect.y,rect.width,rect.height);
    ctx.restore();return true;
  }
  drawSceneContrast(ctx,map){
    // This matte belongs to the scene, never the rooms, pins or text above it.
    const {color,centerOpacity,edgeOpacity,plateau}=HALLOWNEST_SCENE_MATTE,cx=map.width/2,cy=map.height/2;
    const gradient=ctx.createRadialGradient(cx,cy,0,cx,cy,Math.hypot(cx,cy));
    gradient.addColorStop(0,`rgba(${color},${centerOpacity})`);gradient.addColorStop(plateau,`rgba(${color},${centerOpacity})`);gradient.addColorStop(1,`rgba(${color},${edgeOpacity})`);
    ctx.save();ctx.globalAlpha=1;ctx.globalCompositeOperation='source-over';ctx.filter='none';ctx.fillStyle=gradient;ctx.fillRect(0,0,map.width,map.height);ctx.restore();
  }
  drawBackground(ctx,map){
    const ambienceDrawn=this.drawAmbience(ctx,map);
    if(ambienceDrawn&&map.theme==='hallownest')this.drawSceneContrast(ctx,map);
    const entry=this.images.get(map.theme);if(entry?.status!=='ready'||!this.bounds)return ambienceDrawn;
    const image=entry.image,bounds=map.theme==='hallownest'?this.bounds:this.decorativeBounds,world=imageWorldBounds(bounds,image.naturalWidth/image.naturalHeight);
    const alpha=rasterDetailOpacity(world,image,map.camera);if(alpha===0)return true;
    const single=map.theme==='hallownest',rect=single?clippedImageRect(world,map.camera,map.width,map.height,image.naturalWidth,image.naturalHeight):null;
    const rects=single?(rect?[rect]:[]):reflectedImageTiles(world,map.camera,map.width,map.height,image.naturalWidth,image.naturalHeight);
    if(!rects.length)return true;
    ctx.save();ctx.globalAlpha=alpha*(map.theme==='elden-ring'?.86:1);ctx.globalCompositeOperation='source-over';ctx.filter='none';ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';
    for(const rect of rects){if(single){ctx.drawImage(entry.source,rect.sx,rect.sy,rect.sw,rect.sh,rect.x,rect.y,rect.width,rect.height);}else{ctx.save();ctx.translate(rect.x+(rect.flipX?rect.width:0),rect.y+(rect.flipY?rect.height:0));ctx.scale(rect.flipX?-1:1,rect.flipY?-1:1);ctx.drawImage(image,rect.sx,rect.sy,rect.sw,rect.sh,0,0,rect.width,rect.height);ctx.restore();}}
    ctx.restore();
    return true;
  }
  drawRegionalMarkers(ctx,map){
    if(!isTheme(map.theme)||map.layoutAnimating||map.camera.zoom>2.7)return;
    ctx.save();ctx.globalAlpha=.88;
    for(const r of map.regions){if((r.purity??1)<.6)continue;const p=map.toScreen(r.x,r.y);if(p.x<0||p.x>map.width||p.y<80||p.y>map.height-40)continue;drawMapPin(ctx,map.theme,p.x,p.y-25,7,map.palette,false,r.i);}
    ctx.restore();
  }
  destroy(){this.destroyed=true;for(const cache of [this.images,this.ambienceImages]){for(const entry of cache.values()){entry.image.onload=null;entry.image.onerror=null;if(entry.source){entry.source.width=0;entry.source.height=0;entry.source=null;}}cache.clear();}this.bounds=null;this.decorativeBounds=null;}
}

export function drawMapPin(ctx,theme,x,y,size,palette,selected=false,variant=0){
  if(!isTheme(theme))return;
  ctx.save();ctx.translate(x,y);ctx.strokeStyle=selected?palette.selection:theme==='skyrim'?'#e5e9e5':theme==='hallownest'?'#f2ead1':theme==='sheikah'?'#68dfff':'#dfbf6a';ctx.fillStyle=theme==='skyrim'?'#172024':theme==='hallownest'?'#e9e7ce':theme==='sheikah'?'#032f4c':'#292618';ctx.lineWidth=selected?2:1.35;
  if(theme==='elden-ring'){
    ctx.beginPath();ctx.arc(0,0,size,0,TAU);ctx.stroke();ctx.beginPath();ctx.arc(0,0,size*.65,0,TAU);ctx.stroke();ctx.beginPath();ctx.arc(0,0,size*.24,0,TAU);ctx.fillStyle=ctx.strokeStyle;ctx.fill();
    if(selected){ctx.beginPath();ctx.moveTo(0,-size-7);ctx.lineTo(0,-size-2);ctx.moveTo(0,size+2);ctx.lineTo(0,size+7);ctx.moveTo(-size-7,0);ctx.lineTo(-size-2,0);ctx.moveTo(size+2,0);ctx.lineTo(size+7,0);ctx.stroke();}
  }else if(theme==='sheikah'){
    ctx.shadowColor=ctx.strokeStyle;ctx.shadowBlur=selected?14:7;ctx.beginPath();ctx.moveTo(0,-size);ctx.lineTo(size*.72,0);ctx.lineTo(0,size);ctx.lineTo(-size*.72,0);ctx.closePath();ctx.fill();ctx.stroke();ctx.beginPath();ctx.moveTo(0,-size*.5);ctx.lineTo(size*.32,0);ctx.lineTo(0,size*.5);ctx.lineTo(-size*.32,0);ctx.closePath();ctx.fillStyle=ctx.strokeStyle;ctx.fill();
  }else if(theme==='skyrim'){
    ctx.lineWidth=1.3;ctx.fillStyle=selected?'#eef2e9':'#c4cfce';
    if(selected||variant%3===0){ctx.beginPath();ctx.moveTo(0,size*1.6);ctx.lineTo(-size*.7,-size*.25);ctx.lineTo(-size*.6,-size);ctx.lineTo(size*.6,-size);ctx.lineTo(size*.7,-size*.25);ctx.closePath();ctx.fill();ctx.strokeStyle='#152026';ctx.stroke();ctx.beginPath();ctx.moveTo(0,-size*.65);ctx.lineTo(-size*.25,0);ctx.lineTo(0,size*.5);ctx.lineTo(size*.25,0);ctx.closePath();ctx.fillStyle='#1c2b31';ctx.fill();}
    else if(variant%3===1){ctx.beginPath();ctx.moveTo(-size,-size);ctx.lineTo(-size,-size*1.6);ctx.lineTo(-size*.4,-size*1.6);ctx.lineTo(-size*.4,-size);ctx.lineTo(size*.3,-size);ctx.lineTo(size*.3,-size*1.6);ctx.lineTo(size,-size*1.6);ctx.lineTo(size,size*.7);ctx.lineTo(0,size*1.3);ctx.lineTo(-size,size*.7);ctx.closePath();ctx.fill();ctx.strokeStyle='#17252b';ctx.stroke();}
    else{ctx.beginPath();ctx.moveTo(-size,size*.7);ctx.lineTo(-size,-size*.1);ctx.lineTo(0,-size*1.2);ctx.lineTo(size,-size*.1);ctx.lineTo(size,size*.7);ctx.closePath();ctx.fill();ctx.fillStyle='#17252b';ctx.fillRect(-size*.18,0,size*.36,size*.7);}
  }else{
    ctx.beginPath();ctx.moveTo(0,size*1.7);ctx.bezierCurveTo(-size*.25,size*.4,-size*.7,-size*.1,-size*.6,-size*.65);ctx.bezierCurveTo(-size*.5,-size*1.5,size*.5,-size*1.5,size*.6,-size*.65);ctx.bezierCurveTo(size*.7,-size*.1,size*.25,size*.4,0,size*1.7);ctx.closePath();ctx.fill();ctx.fillStyle='#101b20';ctx.beginPath();ctx.arc(0,-size*.55,size*.23,0,TAU);ctx.fill();
    if(selected){ctx.strokeStyle='#f5f0d9';ctx.lineWidth=1.6;ctx.beginPath();ctx.moveTo(-size*.45,-size);ctx.quadraticCurveTo(-size*.8,-size*2,-size*.2,-size*2.2);ctx.moveTo(size*.45,-size);ctx.quadraticCurveTo(size*.8,-size*2,size*.2,-size*2.2);ctx.stroke();}
  }
  ctx.restore();
}

export function drawThemeLabelPlate(ctx,theme,x,y,width,height,palette){
  if(!isTheme(theme))return;
  const left=x-width/2,top=y-height/2;
  ctx.save();ctx.globalAlpha=theme==='hallownest'?.6:.85;ctx.fillStyle=theme==='sheikah'?'#102a2b':theme==='elden-ring'?'#2a271e':theme==='skyrim'?'#182326':'#050b11';ctx.strokeStyle=theme==='sheikah'?'#a4c6bb':theme==='elden-ring'?'#b59f6e':theme==='skyrim'?'#c5cecb':palette.muted;ctx.lineWidth=.7;
  ctx.beginPath();
  if(theme==='skyrim'){ctx.moveTo(left-3,y);ctx.lineTo(left+3,top);ctx.lineTo(left+width-3,top);ctx.lineTo(left+width+3,y);ctx.lineTo(left+width-3,top+height);ctx.lineTo(left+3,top+height);ctx.closePath();}
  else ctx.roundRect(left,top,width,height,theme==='hallownest'?height/2:theme==='elden-ring'?7:3);
  ctx.fill();if(theme!=='hallownest')ctx.stroke();ctx.restore();
}
