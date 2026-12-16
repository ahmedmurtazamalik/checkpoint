// Registered map illustrations and vector details for the three classic themes.
// This layer is decorative: it never moves games or participates in matching.
import {baselineBounds,clippedImageRect,decorativeBaselineBounds} from './theme-cartography.js?v=17';
import {rasterDetailOpacity} from './raster-clarity.js?v=2';
import {mapNavigationBounds} from './map-bounds.js?v=2';
const TAU=Math.PI*2;
const clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
export const CLASSIC_THEMES=Object.freeze(['night-city','frontier','wasteland']);
export const CLASSIC_BACKGROUND_ASSETS=Object.freeze({'night-city':'./theme-assets/night-city-map.webp',wasteland:'./theme-assets/wasteland-map.webp'});
const seeded=(seed=9137)=>()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
const frameFor=b=>({x:b.x,y:b.y,span:Math.max(b.width,b.height)});
const project=(frame,u,v)=>({x:frame.x+u*frame.span,y:frame.y+v*frame.span});
const extent=points=>({minX:Math.min(...points.map(p=>p.x)),maxX:Math.max(...points.map(p=>p.x)),minY:Math.min(...points.map(p=>p.y)),maxY:Math.max(...points.map(p=>p.y))});
const feature=(points,extra={})=>({points,...extent(points),...extra});
const sampled=(frame,count,fn)=>Array.from({length:count},(_,i)=>{const [u,v]=fn(i/(count-1));return project(frame,u,v);});
const mapPoint=(f,cx,cy,angle,u,v)=>project(f,cx+u*Math.cos(angle)-v*Math.sin(angle),cy+u*Math.sin(angle)+v*Math.cos(angle));
// One finite illustrated map stays registered to the baseline game world.
// Aspect comes from the loaded bitmap; camera motion never changes this frame.
export function nightCityWorldBounds(bounds,aspect=1.5){
  if(!bounds||!Number.isFinite(aspect)||aspect<=0)return null;
  const height=Math.max(bounds.height*1.7,bounds.width*1.7/aspect),width=height*aspect;
  return {x:bounds.x-width/2,y:bounds.y-height/2,width,height};
}

// At minimum zoom, cover the full canvas at both pan stops, including the area
// behind panels. Higher zooms see a subset of this same finite world frame.
export function nightCityNavigationWorldBounds(navigation,rect,width,height,minimumZoom,aspect=1.5){
  if(!navigation||!rect||![navigation.minX,navigation.maxX,navigation.minY,navigation.maxY,rect.left,rect.right,rect.top,rect.bottom].every(Number.isFinite)||![width,height,minimumZoom,aspect].every(n=>Number.isFinite(n)&&n>0)||navigation.minX>navigation.maxX||navigation.minY>navigation.maxY||rect.left>=rect.right||rect.top>=rect.bottom)return null;
  const axis=(min,max,start,end,size)=>{
    let low=min-(start-size/2)/minimumZoom,high=max-(end-size/2)/minimumZoom;
    if(low>high)low=high=(low+high)/2;
    return [low-(size/2+2)/minimumZoom,high+(size/2+2)/minimumZoom];
  };
  const [minX,maxX]=axis(navigation.minX,navigation.maxX,rect.left,rect.right,width),[minY,maxY]=axis(navigation.minY,navigation.maxY,rect.top,rect.bottom,height);
  const h=Math.max(maxY-minY,(maxX-minX)/aspect),w=h*aspect;
  return {x:(minX+maxX-w)/2,y:(minY+maxY-h)/2,width:w,height:h};
}

// The city must stay visible at its navigable overview even when covering all
// outer islands requires magnifying the source. Fade only on deliberate detail
// zooms; the other raster themes keep their source-pixel clarity thresholds.
export function nightCityDetailOpacity(zoom,referenceZoom){
  if(![zoom,referenceZoom].every(n=>Number.isFinite(n)&&n>0))return 0;
  const t=clamp((zoom/referenceZoom-1.25)/2.75,0,1);
  return 1-t*t*(3-2*t);
}

function expandCityWorld(previous,required,aspect,centerX){
  const epsilon=1e-8;
  if(previous&&required.x>=previous.x-epsilon&&required.y>=previous.y-epsilon&&required.x+required.width<=previous.x+previous.width+epsilon&&required.y+required.height<=previous.y+previous.height+epsilon)return previous;
  // Panel changes can require more scenery on one side. Expand both sides
  // equally so the order in which panels open cannot move the artwork.
  const halfWidth=Math.max(centerX-required.x,required.x+required.width-centerX,(previous?.width??0)/2);
  const minY=Math.min(previous?.y??Infinity,required.y);
  const maxY=Math.max(previous?previous.y+previous.height:-Infinity,required.y+required.height);
  const height=Math.max(maxY-minY,2*halfWidth/aspect),width=height*aspect;
  return {x:centerX-width/2,y:(minY+maxY-height)/2,width,height};
}

const elevation=(u,v)=>Math.sin(u*8.1+v*1.7)*.32+Math.cos(v*11.2-u*2.5)*.25+Math.sin(u*19+v*13)*.10+Math.cos(u*31-v*23)*.035;
export function buildWastelandGeometry(bounds){
  if(!bounds)return null;
  const f=frameFor(bounds),contours=[],roads=[],rail=[],lakes=[],towns=[],ruins=[],uplands=[],craters=[],random=seeded(1987),steps=144,step=1.8/steps;
  // Cache the continuous elevation field once. Fine vector contours stay crisp
  // at the tighter overview scale, without another raster or per-frame work.
  const heights=Array.from({length:steps+1},(_,y)=>Array.from({length:steps+1},(_,x)=>elevation(-.9+x*step,-.9+y*step)));
  for(const level of [-.48,-.36,-.24,-.12,0,.12,.24,.36,.48])for(let y=0;y<steps;y++)for(let x=0;x<steps;x++){
    const u=-.9+x*step,v=-.9+y*step,corners=[[u,v],[u+step,v],[u+step,v+step],[u,v+step]],h=[heights[y][x],heights[y][x+1],heights[y+1][x+1],heights[y+1][x]],crossings=[];
    for(let edge=0;edge<4;edge++){const next=(edge+1)%4,a=corners[edge],b=corners[next],ha=h[edge],hb=h[next];if((ha>=level)===(hb>=level))continue;const t=(level-ha)/(hb-ha);crossings.push(project(f,a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t));}
    for(let i=0;i+1<crossings.length;i+=2)contours.push(feature([crossings[i],crossings[i+1]],{major:level===0||Math.abs(level)===.36}));
  }
  for(const [u,v,rx,ry] of [[-.32,-.29,.17,.12],[.28,.09,.15,.23],[-.18,.34,.19,.11]])uplands.push(feature(sampled(f,65,t=>{const a=t*TAU,n=1+.14*Math.sin(a*3)+.07*Math.cos(a*7);return [u+Math.cos(a)*rx*n,v+Math.sin(a)*ry*n];})));
  for(let row=-5;row<=5;row++)roads.push(feature(sampled(f,80,t=>{const u=-.95+t*1.9;return [u,row*.128+.045*Math.sin(u*5+row)+.018*Math.cos(u*13-row)];}),{major:row%3===0}));
  for(let col=-4;col<=4;col++)roads.push(feature(sampled(f,80,t=>{const v=-.95+t*1.9;return [col*.15+.045*Math.sin(v*5.5+col)+.015*Math.sin(v*14),v];}),{major:col%3===0}));
  rail.push(feature(sampled(f,120,t=>{const v=-1.7+t*3.4;return [.23+.18*Math.sin(v*1.7)+.025*Math.sin(v*6),v];})));
  rail.push(feature(sampled(f,120,t=>{const u=-1.7+t*3.4;return [u,-.65+.12*Math.sin(u*2.1)];})));
  for(const [u,v,rx,ry] of [[-.71,-.69,.075,.11],[.18,-.23,.048,.08],[-.29,.76,.055,.038],[.56,.48,.045,.065]])lakes.push(feature(sampled(f,49,t=>{const a=t*TAU,n=1+.15*Math.sin(a*3)+.08*Math.sin(a*7);return [u+Math.cos(a)*rx*n,v+Math.sin(a)*ry*n];})));
  // Small, irregular ruined districts, with gaps instead of a uniform city grid.
  for(const [u,v] of [[-.34,-.24],[-.13,-.25],[.31,-.34],[-.28,.04],[.05,.06],[.31,.17],[-.22,.30],[.15,.35],[.43,-.02]]){
    const angle=(random()-.5)*1.2;
    for(let k=-2;k<=2;k++)towns.push(feature([mapPoint(f,u,v,angle,-.034,k*.014),mapPoint(f,u,v,angle,.034,k*.014)]));
    for(let row=-2;row<=1;row++)for(let col=-2;col<=1;col++){
      if(random()<.35)continue;
      const x=col*.014+.003,y=row*.014+.003,w=.005+random()*.005,h=.005+random()*.004;
      ruins.push(feature([[x,y],[x+w,y],[x+w,y+h],[x,y+h]].map(([a,b])=>mapPoint(f,u,v,angle,a,b))));
    }
  }
  for(const [u,v,r] of [[-.12,-.045,.047],[.35,.29,.033]])for(let ring=0;ring<3;ring++)craters.push(feature(sampled(f,65,t=>{const a=t*TAU,n=1+.055*Math.sin(a*5)+.035*Math.cos(a*9),radius=r*(1-ring*.19)*n;return [u+Math.cos(a)*radius,v+Math.sin(a)*radius*.78];}),{outer:ring===0}));
  const coast=sampled(f,120,t=>{const v=-1.8+t*3.6;return [.81+.1*Math.sin(v*2.2)+.06*Math.sin(v*7.1),v];});
  const river=sampled(f,100,t=>{const v=-1.8+t*3.6;return [-.48+.07*Math.sin(v*2.8)+.035*Math.sin(v*6),v];});
  return {bounds,frame:f,contours,roads,rail,lakes,towns,ruins,uplands,craters,coast,river,land:[project(f,-1.8,-1.8),...coast,project(f,-1.8,1.8)]};
}

function viewport(map){const a=map.toWorld(0,0),b=map.toWorld(map.width,map.height);return {minX:a.x,minY:a.y,maxX:b.x,maxY:b.y};}
function intersects(shape,view,pad=0){return shape.maxX>=view.minX-pad&&shape.minX<=view.maxX+pad&&shape.maxY>=view.minY-pad&&shape.minY<=view.maxY+pad;}
function path(ctx,map,points,close=false){if(!points.length)return;const a=map.toScreen(points[0].x,points[0].y);ctx.moveTo(a.x,a.y);for(let i=1;i<points.length;i++){const p=map.toScreen(points[i].x,points[i].y);ctx.lineTo(p.x,p.y);}if(close)ctx.closePath();}
function strokeFeatures(ctx,map,features,view){ctx.beginPath();for(const shape of features)if(intersects(shape,view))path(ctx,map,shape.points);ctx.stroke();}

export class ClassicCartography{
  constructor({redraw=()=>{},imageFactory=()=>typeof Image==='function'?new Image():null}={}){this.theme='atlas';this.bounds=null;this.cache=new Map();this.redraw=redraw;this.imageFactory=imageFactory;this.images=new Map();this.destroyed=false;}
  setBaseline(nodes,centerX=decorativeBaselineBounds(nodes)?.x){
    this.bounds=baselineBounds(nodes);this.centerX=centerX;this.cache.clear();this.ensureGeometry();
  }
  setTheme(theme){this.theme=theme;if(CLASSIC_BACKGROUND_ASSETS[theme])this.ensureImage(theme);this.ensureGeometry();}
  ensureGeometry(){if(!this.bounds||this.cache.has(this.theme))return;if(this.theme==='night-city')this.cache.set(this.theme,{kind:'bitmap',bounds:this.bounds,frame:frameFor(this.bounds)});else if(this.theme==='wasteland')this.cache.set(this.theme,buildWastelandGeometry(this.bounds));}
  ensureImage(theme){
    if(this.images.has(theme)||this.destroyed)return;
    let image;try{image=this.imageFactory();}catch{image=null;}
    const state={image,ready:false,error:!image};this.images.set(theme,state);if(!image)return;
    const changed=()=>{if(this.theme===theme)this.redraw();};
    image.onload=()=>{if(this.destroyed)return;state.ready=!!(image.naturalWidth&&image.naturalHeight);state.error=!state.ready;changed();};
    image.onerror=()=>{if(this.destroyed)return;state.ready=false;state.error=true;changed();};
    image.decoding='async';image.src=CLASSIC_BACKGROUND_ASSETS[theme];
  }
  drawBackground(ctx,map){
    const geometry=this.cache.get(map.theme);if(!geometry)return;
    const zoom=map.camera.zoom,nightCity=map.theme==='night-city';
    const artwork=this.artworkCrop(map,geometry);
    ctx.save();ctx.globalAlpha=1;ctx.lineJoin='round';ctx.lineCap='round';
    ctx.fillStyle=nightCity?'#091c29':'#07180c';ctx.fillRect(0,0,map.width,map.height);
    if(!nightCity&&artwork?.opacity!==1){
      const fade=clamp(1-Math.max(0,Math.log2(Math.max(1,zoom/2)))/6,.15,1);
      this.drawWasteland(ctx,map,geometry,viewport(map),zoom,fade);
    }
    if(artwork){
      const {rect,image,opacity}=artwork;
      ctx.globalAlpha=opacity;ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';
      ctx.drawImage(image,rect.sx,rect.sy,rect.sw,rect.sh,rect.x,rect.y,rect.width,rect.height);
    }
    ctx.restore();
  }
  artworkCrop(map,g){
    const state=this.images.get(map.theme);if(!state?.ready)return null;
    const image=state.image,aspect=image.naturalWidth/image.naturalHeight;
    let world=nightCityWorldBounds(g.bounds,aspect),referenceZoom;
    if(map.navigationBounds&&map.minimumZoom&&map.availableRect){
      const minimum=map.minimumZoom(),navigation=map.navigationBounds(),rect=map.availableRect(),required=nightCityNavigationWorldBounds(navigation,rect,map.width,map.height,minimum,aspect);
      if(required){
        g.world=expandCityWorld(g.world,required,aspect,this.centerX);
        // A smaller final layout can center a previously scrollable axis.
        // Reserve that final canvas view at animation start to avoid a jump
        // in the artwork when the starting positions are released.
        if(map.layoutAnimating){
          if(g.animationNavigation!==navigation){g.animationNavigation=navigation;g.finalNavigation=mapNavigationBounds(map.nodes||[]);}
          const final=nightCityNavigationWorldBounds(g.finalNavigation,rect,map.width,map.height,minimum,aspect);
          if(final)g.world=expandCityWorld(g.world,final,aspect,this.centerX);
        }
        world=g.world;referenceZoom=map.zoomOutBounds&&map.overviewCamera?map.overviewCamera(map.zoomOutBounds).zoom:minimum;
      }
    }
    const opacity=referenceZoom?nightCityDetailOpacity(map.camera.zoom,referenceZoom):rasterDetailOpacity(world,image,map.camera);if(opacity===0)return null;
    const rect=clippedImageRect(world,map.camera,map.width,map.height,image.naturalWidth,image.naturalHeight);
    return rect?{rect,image,opacity}:null;
  }
  drawWasteland(ctx,map,g,view,zoom,fade){
    ctx.fillStyle='#102b16';ctx.beginPath();path(ctx,map,g.land,true);ctx.fill();
    ctx.globalAlpha=fade*.5;ctx.fillStyle='#1b3a20';for(const area of g.uplands)if(intersects(area,view)){ctx.beginPath();path(ctx,map,area.points,true);ctx.fill();}
    for(const major of [false,true]){ctx.globalAlpha=fade*(major?.45:.25);ctx.strokeStyle=major?'#41784a':'#30643a';ctx.lineWidth=major?.8:.6;strokeFeatures(ctx,map,g.contours.filter(c=>c.major===major),view);}
    ctx.globalAlpha=fade*.45;ctx.strokeStyle='#4a7b4e';ctx.lineWidth=.75;strokeFeatures(ctx,map,g.craters,view);
    ctx.strokeStyle='#49814d';ctx.globalAlpha=fade*.28;ctx.lineWidth=.65;strokeFeatures(ctx,map,g.towns,view);
    ctx.globalAlpha=fade*.5;ctx.fillStyle='#2b5330';ctx.strokeStyle='#5b8d5d';ctx.lineWidth=.65;
    if(g.frame.span*zoom*.005>=2)for(const block of g.ruins)if(intersects(block,view)){ctx.beginPath();path(ctx,map,block.points,true);ctx.fill();ctx.stroke();}
    for(const major of [false,true]){ctx.strokeStyle=major?'#528b55':'#37633c';ctx.globalAlpha=fade*(major?.58:.4);ctx.lineWidth=major?1.5:.7;strokeFeatures(ctx,map,g.roads.filter(r=>r.major===major),view);if(major){ctx.strokeStyle='#122c17';ctx.lineWidth=.55;strokeFeatures(ctx,map,g.roads.filter(r=>r.major),view);}}
    ctx.globalAlpha=fade*.65;ctx.strokeStyle='#4b854f';ctx.lineWidth=.8;strokeFeatures(ctx,map,g.rail,view);
    if(zoom>.08){ctx.beginPath();for(const track of g.rail)for(let i=1;i<track.points.length-1;i+=2){const p=track.points[i];if(p.x<view.minX||p.x>view.maxX||p.y<view.minY||p.y>view.maxY)continue;const a=map.toScreen(track.points[i-1].x,track.points[i-1].y),b=map.toScreen(track.points[i+1].x,track.points[i+1].y),pt=map.toScreen(p.x,p.y),d=Math.hypot(b.x-a.x,b.y-a.y)||1,half=clamp(zoom*3,1.5,4);ctx.moveTo(pt.x-(b.y-a.y)/d*half,pt.y+(b.x-a.x)/d*half);ctx.lineTo(pt.x+(b.y-a.y)/d*half,pt.y-(b.x-a.x)/d*half);}ctx.stroke();}
    ctx.globalAlpha=fade;ctx.fillStyle='#07180c';ctx.strokeStyle='#35673d';ctx.lineWidth=.8;for(const lake of g.lakes)if(intersects(lake,view)){ctx.beginPath();path(ctx,map,lake.points,true);ctx.fill();ctx.stroke();}ctx.strokeStyle='#2b5833';ctx.lineWidth=clamp(g.frame.span*.018*zoom+2,2,50);ctx.beginPath();path(ctx,map,g.river);ctx.stroke();ctx.strokeStyle='#07180c';ctx.lineWidth=clamp(g.frame.span*.018*zoom,1,48);ctx.stroke();ctx.strokeStyle='#2b6236';ctx.lineWidth=1;ctx.beginPath();path(ctx,map,g.coast);ctx.stroke();
  }
  drawMarkers(ctx,map){
    if(!CLASSIC_THEMES.includes(map.theme)||map.layoutAnimating||map.camera.zoom>3.1)return;
    const markers=[...(map.regions||[]).filter(r=>(r.purity??1)>=.6),...(map.terrainRegions||[]).slice(0,16)],placed=[];
    ctx.save();
    for(let i=0;i<markers.length;i++){const r=markers[i],p=map.toScreen(r.x,r.y),y=p.y-(r.category?27:15);if(p.x<18||p.x>map.width-18||y<82||y>map.height-45||placed.some(q=>Math.hypot(q.x-p.x,q.y-y)<26))continue;placed.push({x:p.x,y});drawClassicPin(ctx,map.theme,p.x,y,r.category?8:6,map.palette,false,r.i??i);}
    ctx.restore();
  }
  drawCompass(ctx,map,x,y){
    if(map.theme!=='frontier')return;
    ctx.save();ctx.translate(x,y);ctx.globalAlpha=.85;ctx.strokeStyle='#28241c';ctx.fillStyle='#28241c';ctx.lineWidth=.9;ctx.beginPath();ctx.arc(0,0,23,0,TAU);ctx.stroke();
    for(let i=0;i<4;i++){const a=i*TAU/4;ctx.beginPath();ctx.moveTo(Math.sin(a)*32,-Math.cos(a)*32);ctx.lineTo(Math.sin(a+.35)*7,-Math.cos(a+.35)*7);ctx.lineTo(0,0);ctx.closePath();ctx.fill();ctx.beginPath();ctx.moveTo(Math.sin(a)*32,-Math.cos(a)*32);ctx.lineTo(Math.sin(a-.35)*7,-Math.cos(a-.35)*7);ctx.lineTo(0,0);ctx.closePath();ctx.stroke();}
    ctx.font=`12px ${map.fontDisplay||'serif'}`;ctx.textAlign='center';ctx.fillText('N',0,-39);ctx.fillText('S',0,48);ctx.fillText('W',-42,4);ctx.fillText('E',42,4);ctx.restore();
  }
  destroy(){this.destroyed=true;for(const {image} of this.images.values())if(image){image.onload=null;image.onerror=null;}this.images.clear();this.cache.clear();this.bounds=null;}
}

function pictogram(ctx,variant,size){
  const s=size,kind=((variant%8)+8)%8;
  ctx.beginPath();
  if(kind===0){ctx.moveTo(-s,s*.7);ctx.lineTo(-s,-s*.1);ctx.lineTo(-s*.4,-s*.5);ctx.lineTo(-s*.4,-s*.1);ctx.lineTo(s*.2,-s*.5);ctx.lineTo(s*.2,-s*.1);ctx.lineTo(s,-s*.5);ctx.lineTo(s,s*.7);ctx.closePath();ctx.fill();ctx.fillRect(s*.55,-s*1.1,s*.22,s*.8);}
  else if(kind===1){ctx.moveTo(-s,s*.1);ctx.lineTo(0,-s);ctx.lineTo(s,s*.1);ctx.lineTo(s*.7,s*.1);ctx.lineTo(s*.7,s);ctx.lineTo(-s*.7,s);ctx.lineTo(-s*.7,s*.1);ctx.closePath();ctx.fill();}
  else if(kind===2){ctx.moveTo(0,-s);ctx.lineTo(-s*.7,s);ctx.moveTo(0,-s);ctx.lineTo(s*.7,s);ctx.moveTo(-s*.4,s*.1);ctx.lineTo(s*.4,s*.1);ctx.moveTo(-s*.6,s*.7);ctx.lineTo(s*.6,s*.7);ctx.stroke();for(const r of [.7,1.2]){ctx.beginPath();ctx.arc(0,-s*.8,s*r,-Math.PI*.75,-Math.PI*.25);ctx.stroke();}}
  else if(kind===3){ctx.moveTo(-s,s);ctx.lineTo(-s,-s*.65);ctx.lineTo(-s*.55,-s*.65);ctx.lineTo(-s*.55,-s);ctx.lineTo(s*.55,-s);ctx.lineTo(s*.55,-s*.65);ctx.lineTo(s,-s*.65);ctx.lineTo(s,s);ctx.closePath();ctx.fill();}
  else if(kind===4){ctx.fillRect(-s*.3,-s,s*.6,s*2);ctx.fillRect(-s,-s*.3,s*2,s*.6);}
  else if(kind===5){ctx.arc(0,0,s*.9,0,TAU);ctx.stroke();ctx.moveTo(-s,0);ctx.lineTo(s,0);ctx.moveTo(0,-s);ctx.lineTo(0,s);ctx.stroke();}
  else if(kind===6){ctx.moveTo(-s,s*.8);ctx.lineTo(0,-s);ctx.lineTo(s,s*.8);ctx.closePath();ctx.stroke();ctx.moveTo(0,-s*.65);ctx.lineTo(0,s*.8);ctx.stroke();}
  else{ctx.moveTo(-s*.8,s*.7);ctx.lineTo(-s*.8,-s*.65);ctx.lineTo(-s*.4,-s*.65);ctx.lineTo(-s*.4,-s);ctx.lineTo(s*.4,-s);ctx.lineTo(s*.4,-s*.65);ctx.lineTo(s*.8,-s*.65);ctx.lineTo(s*.8,s*.7);ctx.closePath();ctx.stroke();ctx.moveTo(-s*.45,0);ctx.lineTo(s*.45,0);ctx.moveTo(0,-s*.4);ctx.lineTo(0,s*.4);ctx.stroke();}
}

export function drawClassicPin(ctx,theme,x,y,size,palette,selected=false,variant=0){
  if(!CLASSIC_THEMES.includes(theme))return;
  ctx.save();ctx.translate(x,y);ctx.lineWidth=1.3;ctx.lineJoin='round';ctx.lineCap='round';
  if(theme==='night-city'){
    ctx.strokeStyle=selected?'#f7df67':'#60dce6';ctx.fillStyle=selected?'#f7df67':'#60dce6';
    if(selected){ctx.beginPath();ctx.moveTo(0,-size);ctx.lineTo(size*.85,size*.65);ctx.lineTo(0,size*.2);ctx.lineTo(-size*.85,size*.65);ctx.closePath();ctx.fill();}
    else{ctx.fillStyle='#0a2330';ctx.fillRect(-size,-size,size*2,size*2);ctx.strokeRect(-size,-size,size*2,size*2);ctx.fillStyle='#60dce6';ctx.strokeStyle='#60dce6';pictogram(ctx,variant,size*.55);}
    ctx.beginPath();const r=size+4;ctx.moveTo(-r,-r*.45);ctx.lineTo(-r,-r);ctx.lineTo(-r*.45,-r);ctx.moveTo(r,r*.45);ctx.lineTo(r,r);ctx.lineTo(r*.45,r);ctx.stroke();
  }else if(theme==='frontier'){
    ctx.fillStyle=selected?'#b5211d':'#231f18';ctx.strokeStyle=ctx.fillStyle;
    if(selected){ctx.lineWidth=2;ctx.beginPath();ctx.arc(0,0,size*.75,0,TAU);ctx.moveTo(-size*1.4,0);ctx.lineTo(size*1.4,0);ctx.moveTo(0,-size*1.4);ctx.lineTo(0,size*1.4);ctx.stroke();}
    else{ctx.beginPath();ctx.arc(0,0,size+2,0,TAU);ctx.fill();ctx.fillStyle='#d7c9aa';ctx.strokeStyle=ctx.fillStyle;pictogram(ctx,variant,size*.62);}
  }else{
    ctx.fillStyle=selected?'#afff9c':'#78e17a';ctx.strokeStyle=ctx.fillStyle;ctx.shadowColor='#5cd86a';ctx.shadowBlur=selected?7:3;
    if(selected){ctx.beginPath();ctx.moveTo(0,-size*1.2);ctx.lineTo(size*.8,size*.85);ctx.lineTo(0,size*.35);ctx.lineTo(-size*.8,size*.85);ctx.closePath();ctx.fill();ctx.strokeRect(-size-5,-size-5,size*2+10,size*2+10);}
    else pictogram(ctx,variant,size);
  }
  ctx.restore();
}

export function drawClassicLabelPlate(ctx,theme,x,y,width,height,palette,selected=false){
  if(!CLASSIC_THEMES.includes(theme))return false;
  const left=x-width/2,top=y-height/2;ctx.save();ctx.lineWidth=.8;ctx.beginPath();
  if(theme==='night-city'){const cut=5;ctx.moveTo(left+cut,top);ctx.lineTo(left+width,top);ctx.lineTo(left+width,top+height-cut);ctx.lineTo(left+width-cut,top+height);ctx.lineTo(left,top+height);ctx.lineTo(left,top+cut);ctx.closePath();ctx.fillStyle=selected?palette.selection:'#0c1720';ctx.strokeStyle=selected?palette.selection:'#b24852';ctx.globalAlpha=.92;ctx.fill();ctx.stroke();}
  else if(theme==='wasteland'){ctx.globalAlpha=selected?.95:.88;ctx.fillStyle=selected?palette.selection:'#102313';ctx.fillRect(left,top,width,height);ctx.strokeStyle=selected?palette.selection:'#77d67a';ctx.moveTo(left,top+height);ctx.lineTo(left+width,top+height);ctx.moveTo(left,top+3);ctx.lineTo(left,top+height);ctx.stroke();}
  else{ctx.globalAlpha=selected?.96:.8;ctx.fillStyle=selected?palette.selection:'#d9cfb7';ctx.fillRect(left,top,width,height);if(!selected){ctx.strokeStyle='#514a3b';ctx.globalAlpha=.35;ctx.moveTo(left+6,top+height-1);ctx.lineTo(left+width-6,top+height-1);ctx.stroke();}}
  ctx.restore();return true;
}
