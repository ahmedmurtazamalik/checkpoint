// Registered map illustrations and vector details for the three classic themes.
// This layer is decorative: it never moves games or participates in matching.
import {baselineBounds,clippedImageRect} from './theme-cartography.js?v=3';
import {rasterDetailOpacity} from './raster-clarity.js?v=1';
const TAU=Math.PI*2;
const clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
export const CLASSIC_THEMES=Object.freeze(['night-city','frontier','wasteland']);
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

const elevation=(u,v)=>Math.sin(u*3.1+v*.4)*.43+Math.cos(v*4.2-u*.5)*.26+Math.sin((u+v)*8)*.13+Math.cos(u*17-v*11)*.055;
export function buildWastelandGeometry(bounds){
  if(!bounds)return null;
  const f=frameFor(bounds),contours=[],roads=[],rail=[],lakes=[],towns=[],random=seeded(1987),steps=56;
  // A continuous elevation field, rather than rings around genre clusters.
  for(const level of [-.5,-.23,.02,.26,.5])for(let y=0;y<steps;y++)for(let x=0;x<steps;x++){
    const u=-1.7+x*3.4/steps,v=-1.7+y*3.4/steps,s=3.4/steps,corners=[[u,v],[u+s,v],[u+s,v+s],[u,v+s]],crossings=[];
    for(let edge=0;edge<4;edge++){const a=corners[edge],b=corners[(edge+1)%4],ha=elevation(...a),hb=elevation(...b);if((ha>=level)===(hb>=level))continue;const t=(level-ha)/(hb-ha);crossings.push(project(f,a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t));}
    for(let i=0;i+1<crossings.length;i+=2)contours.push(feature([crossings[i],crossings[i+1]]));
  }
  for(let row=-5;row<=5;row++)roads.push(feature(sampled(f,80,t=>{const u=-1.65+t*3.3;return [u,row*.245+.065*Math.sin(u*3+row)+.035*Math.cos(u*8-row)];}),{major:row%3===0}));
  for(let col=-4;col<=4;col++)roads.push(feature(sampled(f,80,t=>{const v=-1.65+t*3.3;return [col*.29+.07*Math.sin(v*3.5+col)+.03*Math.sin(v*9),v];}),{major:col%3===0}));
  rail.push(feature(sampled(f,120,t=>{const v=-1.7+t*3.4;return [.23+.18*Math.sin(v*1.7)+.025*Math.sin(v*6),v];})));
  rail.push(feature(sampled(f,120,t=>{const u=-1.7+t*3.4;return [u,-.65+.12*Math.sin(u*2.1)];})));
  for(const [u,v,rx,ry] of [[-.71,-.69,.075,.11],[.18,-.23,.048,.08],[-.29,.76,.055,.038],[.56,.48,.045,.065]])lakes.push(feature(sampled(f,49,t=>{const a=t*TAU,n=1+.15*Math.sin(a*3)+.08*Math.sin(a*7);return [u+Math.cos(a)*rx*n,v+Math.sin(a)*ry*n];})));
  for(let i=0;i<12;i++){
    const u=(random()-.5)*1.7,v=(random()-.5)*1.7,angle=(random()-.5)*.7;
    for(let k=-3;k<=3;k++){towns.push(feature([mapPoint(f,u,v,angle,-.065,k*.016),mapPoint(f,u,v,angle,.065,k*.016)]));towns.push(feature([mapPoint(f,u,v,angle,k*.016,-.055),mapPoint(f,u,v,angle,k*.016,.055)]));}
  }
  const coast=sampled(f,120,t=>{const v=-1.8+t*3.6;return [.81+.1*Math.sin(v*2.2)+.06*Math.sin(v*7.1),v];});
  const river=sampled(f,100,t=>{const v=-1.8+t*3.6;return [-.48+.07*Math.sin(v*2.8)+.035*Math.sin(v*6),v];});
  return {bounds,frame:f,contours,roads,rail,lakes,towns,coast,river,land:[project(f,-1.8,-1.8),...coast,project(f,-1.8,1.8)]};
}

function viewport(map){const a=map.toWorld(0,0),b=map.toWorld(map.width,map.height);return {minX:a.x,minY:a.y,maxX:b.x,maxY:b.y};}
function intersects(shape,view,pad=0){return shape.maxX>=view.minX-pad&&shape.minX<=view.maxX+pad&&shape.maxY>=view.minY-pad&&shape.minY<=view.maxY+pad;}
function path(ctx,map,points,close=false){if(!points.length)return;const a=map.toScreen(points[0].x,points[0].y);ctx.moveTo(a.x,a.y);for(let i=1;i<points.length;i++){const p=map.toScreen(points[i].x,points[i].y);ctx.lineTo(p.x,p.y);}if(close)ctx.closePath();}
function strokeFeatures(ctx,map,features,view){ctx.beginPath();for(const shape of features)if(intersects(shape,view))path(ctx,map,shape.points);ctx.stroke();}

export class ClassicCartography{
  constructor({redraw=()=>{},imageFactory=()=>typeof Image==='function'?new Image():null}={}){this.theme='atlas';this.bounds=null;this.cache=new Map();this.redraw=redraw;this.imageFactory=imageFactory;this.cityImage=null;this.destroyed=false;}
  setBaseline(nodes){this.bounds=baselineBounds(nodes);this.cache.clear();this.ensureGeometry();}
  setTheme(theme){this.theme=theme;if(theme==='night-city')this.ensureCityImage();this.ensureGeometry();}
  ensureGeometry(){if(!this.bounds||this.cache.has(this.theme))return;if(this.theme==='night-city')this.cache.set(this.theme,{kind:'bitmap',bounds:this.bounds,frame:frameFor(this.bounds)});else if(this.theme==='wasteland')this.cache.set(this.theme,buildWastelandGeometry(this.bounds));}
  ensureCityImage(){
    if(this.cityImage||this.destroyed)return;
    let image;try{image=this.imageFactory();}catch{image=null;}
    const state=this.cityImage={image,ready:false,error:!image};if(!image)return;
    const changed=()=>{if(this.theme!=='night-city')return;this.redraw();if(this.drawMap?.theme==='night-city')this.drawMap.needsDraw=true;};
    image.onload=()=>{if(this.destroyed)return;state.ready=!!(image.naturalWidth&&image.naturalHeight);state.error=!state.ready;changed();};
    image.onerror=()=>{if(this.destroyed)return;state.ready=false;state.error=true;changed();};
    image.decoding='async';image.src='./theme-assets/night-city-map.png';
  }
  drawBackground(ctx,map){
    if(map.theme==='night-city'){this.drawMap=map;this.ensureCityImage();}
    const geometry=this.cache.get(map.theme);if(!geometry)return;
    const view=viewport(map),zoom=map.camera.zoom,fade=map.theme==='night-city'?1:clamp(1-Math.max(0,Math.log2(Math.max(1,zoom/2)))/6,.15,1);
    ctx.save();ctx.globalAlpha=fade;ctx.lineJoin='round';ctx.lineCap='round';
    if(map.theme==='night-city')this.drawCity(ctx,map,geometry);else this.drawWasteland(ctx,map,geometry,view,zoom,fade);
    ctx.restore();
  }
  drawCity(ctx,map,g){
    ctx.fillStyle='#091c29';ctx.fillRect(0,0,map.width,map.height);
    const state=this.cityImage;if(!state?.ready)return;
    const image=state.image,world=nightCityWorldBounds(g.bounds,image.naturalWidth/image.naturalHeight);
    const opacity=rasterDetailOpacity(world,image,map.camera);if(opacity===0)return;
    const rect=clippedImageRect(world,map.camera,map.width,map.height,image.naturalWidth,image.naturalHeight);if(!rect)return;
    ctx.globalAlpha=opacity;ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';
    ctx.drawImage(image,rect.sx,rect.sy,rect.sw,rect.sh,rect.x,rect.y,rect.width,rect.height);
  }
  drawWasteland(ctx,map,g,view,zoom,fade){
    ctx.fillStyle='#07180c';ctx.fillRect(0,0,map.width,map.height);ctx.fillStyle='#102b16';ctx.beginPath();path(ctx,map,g.land,true);ctx.fill();
    ctx.globalAlpha=fade*.38;ctx.strokeStyle='#30643a';ctx.lineWidth=.65;strokeFeatures(ctx,map,g.contours,view);
    ctx.strokeStyle='#49814d';ctx.globalAlpha=fade*.4;ctx.lineWidth=.7;strokeFeatures(ctx,map,g.towns,view);
    for(const major of [false,true]){ctx.strokeStyle=major?'#528b55':'#37633c';ctx.globalAlpha=fade*(major?.65:.55);ctx.lineWidth=major?1.5:.8;strokeFeatures(ctx,map,g.roads.filter(r=>r.major===major),view);if(major){ctx.strokeStyle='#122c17';ctx.lineWidth=.55;strokeFeatures(ctx,map,g.roads.filter(r=>r.major),view);}}
    ctx.globalAlpha=fade*.65;ctx.strokeStyle='#4b854f';ctx.lineWidth=.8;strokeFeatures(ctx,map,g.rail,view);
    if(zoom>.08){ctx.beginPath();for(const track of g.rail)for(let i=1;i<track.points.length-1;i+=2){const p=track.points[i];if(p.x<view.minX||p.x>view.maxX||p.y<view.minY||p.y>view.maxY)continue;const a=map.toScreen(track.points[i-1].x,track.points[i-1].y),b=map.toScreen(track.points[i+1].x,track.points[i+1].y),pt=map.toScreen(p.x,p.y),d=Math.hypot(b.x-a.x,b.y-a.y)||1,half=clamp(zoom*3,1.5,4);ctx.moveTo(pt.x-(b.y-a.y)/d*half,pt.y+(b.x-a.x)/d*half);ctx.lineTo(pt.x+(b.y-a.y)/d*half,pt.y-(b.x-a.x)/d*half);}ctx.stroke();}
    ctx.globalAlpha=fade;ctx.fillStyle='#07180c';for(const lake of g.lakes){ctx.beginPath();path(ctx,map,lake.points,true);ctx.fill();}ctx.strokeStyle='#07180c';ctx.lineWidth=clamp(g.frame.span*.018*zoom,1,48);ctx.beginPath();path(ctx,map,g.river);ctx.stroke();ctx.strokeStyle='#2b6236';ctx.lineWidth=1;ctx.beginPath();path(ctx,map,g.coast);ctx.stroke();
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
  destroy(){this.destroyed=true;if(this.cityImage?.image){this.cityImage.image.onload=null;this.cityImage.image.onerror=null;}this.cityImage=null;this.drawMap=null;this.cache.clear();this.bounds=null;}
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
