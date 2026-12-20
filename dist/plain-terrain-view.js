// Plain's 3D view: the same map tipped back in perspective. Games stand up as
// thin line pillars (taller means better known), each category is an outlined
// block on the ground, and a compass strip tracks the heading. The ground grid
// runs out to the horizon and fades into the dark, so the map has no edge.
// Everything is line art on black, drawn on one canvas above the flat map.
//
// Ground coordinates are the packed map positions scaled so the catalog spans
// about -1..1. At zero tilt and heading the projection equals the flat map, so
// opening and closing the view tips the existing map instead of cutting to it.

const TAU=Math.PI*2;
export const PLAIN_TERRAIN_DEFAULTS=Object.freeze({yaw:-.42,pitch:.98});
// Below about 43° the pillars point at the eye and bristle; above 71° the ground flattens out.
const MIN_PITCH=.75,MAX_PITCH=1.24;
const MIN_ZOOM=.5,MAX_ZOOM=30;
// The closest the view opens at; deeper flat zooms ease out to this.
const OPEN_ZOOM_LIMIT=8;
const OPEN_ZOOM_FLOOR=1.5;
const EYE=2.4;
const NEAR=.06;
// Only the better-known games stand up; the rest stay as dots on the ground.
const PILLAR_LIMIT=800,PILLAR_POPULARITY=.3;
// Grid crossings glow a pale blue against the violet grid lines.
const NODE_COLOR='#a8c4ff';
const FOG_LEVELS=8;
// A released drag glides on and slows to a stop over about a fifth of a second.
const GLIDE_DECAY=190,GLIDE_MIN_SPEED=.02;
const clamp=(value,minimum,maximum)=>Math.min(maximum,Math.max(minimum,value));
const mix=(a,b,t)=>a+(b-a)*t;
const smooth=t=>t*t*(3-2*t);
const wrap=angle=>Math.atan2(Math.sin(angle),Math.cos(angle));
const HEADINGS=['N','NE','E','SE','S','SW','W','NW'];

function quantile(sorted,q){return sorted.length?sorted[Math.min(sorted.length-1,Math.max(0,Math.floor(sorted.length*q)))]:0;}

/** Map packed world positions to ground units centred on the catalog. */
export function createGroundProjection(points){
  const xs=points.map(point=>point.targetX).filter(Number.isFinite).sort((a,b)=>a-b);
  const ys=points.map(point=>point.targetY).filter(Number.isFinite).sort((a,b)=>a-b);
  const left=quantile(xs,.005),right=quantile(xs,.995),top=quantile(ys,.005),bottom=quantile(ys,.995);
  const centerX=(left+right)/2||0,centerY=(top+bottom)/2||0;
  const scale=Math.max(1,(right-left)/2,(bottom-top)/2);
  const toGround=(x,y)=>({u:(x-centerX)/scale,v:(y-centerY)/scale});
  return {centerX,centerY,scale,toGround,toSphere:toGround,toWorld:(u,v)=>({x:centerX+u*scale,y:centerY+v*scale})};
}

/** Pillar height in ground units for a popularity between 0 and 1. */
export function pillarHeight(popularity){
  const p=clamp(Number(popularity)||0,0,1);
  return .012+.15*p*p;
}

/** Convex hull (monotone chain) of {u,v} points, counter-clockwise. */
export function convexHull(points){
  const sorted=[...points].sort((a,b)=>a.u-b.u||a.v-b.v);
  if(sorted.length<3)return sorted;
  const cross=(o,a,b)=>(a.u-o.u)*(b.v-o.v)-(a.v-o.v)*(b.u-o.u);
  const lower=[],upper=[];
  for(const point of sorted){
    while(lower.length>=2&&cross(lower.at(-2),lower.at(-1),point)<=0)lower.pop();
    lower.push(point);
  }
  for(let i=sorted.length-1;i>=0;i--){
    const point=sorted[i];
    while(upper.length>=2&&cross(upper.at(-2),upper.at(-1),point)<=0)upper.pop();
    upper.push(point);
  }
  return lower.slice(0,-1).concat(upper.slice(0,-1));
}

/** Camera for a frame: the perspective transform shared by drawing and hit tests. */
export function terrainCamera({width,height,rect,tu,tv,yaw,pitch,zoom,amount=1}){
  const open=smooth(clamp(amount,0,1));
  const base=Math.min(width,height)*.46;
  const fullX=width/2,fullY=height/2;
  const rectX=rect?(rect.left+rect.right)/2:fullX,rectY=rect?(rect.top+rect.bottom)/2:fullY;
  const heading=yaw*open,tilt=pitch*open;
  const cosYaw=Math.cos(heading),sinYaw=Math.sin(heading),cosPitch=Math.cos(tilt),sinPitch=Math.sin(tilt);
  const distance=EYE/zoom,focal=base*EYE;
  // Keep the tallest pillar under about a third of the eye's height above the
  // ground, so close in or low down they never tower across the screen.
  const lift=open*Math.min(1,.35*distance*Math.cos(tilt)/pillarHeight(1));
  const cx=mix(fullX,rectX,open),cy=mix(fullY,rectY,open)+open*Math.min(70,height*.06);
  return {
    open,base,heading,tilt,cx,cy,distance,focal,zoom,tu,tv,lift,
    // Camera space: right, forward (up the screen) and depth from the eye.
    view(u,v,h){
      const du=u-tu,dv=v-tv;
      const right=cosYaw*du-sinYaw*dv,forward=-(sinYaw*du+cosYaw*dv);
      const height=h*lift;
      return {right,up:forward*cosPitch+height*sinPitch,depth:distance+forward*sinPitch-height*cosPitch};
    },
    screen(point){
      return {x:cx+focal*point.right/point.depth,y:cy-focal*point.up/point.depth,depth:point.depth};
    },
    project(u,v,h=0){
      const point=this.view(u,v,h);
      return point.depth<distance*NEAR?null:this.screen(point);
    },
    near(){return distance*NEAR;},
  };
}

/** Project a 3D segment, clipped at the near plane. Returns null when hidden. */
export function projectSegment(camera,a,b){
  let p=camera.view(a.u,a.v,a.h||0),q=camera.view(b.u,b.v,b.h||0);
  const near=camera.near();
  if(p.depth<near&&q.depth<near)return null;
  const cut=(from,to)=>{
    const t=(near-from.depth)/(to.depth-from.depth);
    return {right:mix(from.right,to.right,t),up:mix(from.up,to.up,t),depth:near};
  };
  if(p.depth<near)p=cut(p,q);
  else if(q.depth<near)q=cut(q,p);
  return [camera.screen(p),camera.screen(q)];
}

/** How clearly ground at this depth shows through the dark, 0 to 1. */
export function fogAt(camera,depth){
  return clamp(1.45*camera.distance/Math.max(1e-6,depth),0,1)**1.6;
}

function track(from,to,duration){return {from,to,duration,elapsed:0,lastFrame:null};}
function progress(animation,time,frameLimit=Infinity){
  animation.lastFrame??=time;
  animation.elapsed+=clamp(time-animation.lastFrame,0,frameLimit);
  animation.lastFrame=time;
  return Math.min(1,animation.elapsed/animation.duration);
}

export class PlainTerrainView {
  constructor(map) {
    this.kind='plain';
    this.map=map;
    this.canvas=document.createElement('canvas');
    this.canvas.className='plain-terrain-canvas';
    this.canvas.setAttribute('aria-hidden','true');
    this.canvas.hidden=true;
    Object.assign(this.canvas.style,{position:'absolute',inset:'0',width:'100%',height:'100%',pointerEvents:'none'});
    map.canvas.after(this.canvas);
    this.ctx=this.canvas.getContext('2d');
    this.projection=createGroundProjection(map.nodes);
    this.order=[...map.nodes].sort((a,b)=>b.popularity-a.popularity||a.index-b.index);
    this.tu=0;this.tv=0;this.zoom=1;this.amount=0;
    this.yaw=PLAIN_TERRAIN_DEFAULTS.yaw;this.pitch=PLAIN_TERRAIN_DEFAULTS.pitch;
    this.markers=[];
    this.updateLayout(map.nodes,map.layoutAnimating);
  }

  updateLayout(nodes,moving) {
    const ground=this.projection.toGround;
    this.destinations=nodes.map(node=>ground(node.targetX,node.targetY));
    this.origins=moving?nodes.map(node=>ground(node.fromX,node.fromY)):null;
    this.footprints=null;
    this.layoutDirty=false;
  }

  // Sync with the flat camera so the first frame of the tilt matches it.
  syncFromFlat() {
    const {map}=this;
    if(!map.width||!map.height||!map.camera)return;
    const base=Math.min(map.width,map.height)*.46;
    const {u,v}=this.projection.toGround(map.camera.x,map.camera.y);
    this.tu=u;this.tv=v;
    this.zoom=clamp(map.camera.zoom*this.projection.scale/base,MIN_ZOOM,MAX_ZOOM);
  }

  // Hand the current ground view back to the flat map before it unfolds.
  syncToFlat() {
    const {map}=this;
    if(!map.width||!map.height)return;
    const base=Math.min(map.width,map.height)*.46;
    const world=this.projection.toWorld(this.tu,this.tv);
    map.takeCameraControl?.();
    map.viewMode='manual';
    const camera={x:world.x,y:world.y,zoom:base*this.zoom/this.projection.scale};
    map.camera=map.constrainPan?map.constrainPan(camera):camera;
    map.targetCamera={...map.camera};
    map.focusMotion=null;
  }

  setOpen(open,immediate) {
    const target=Number(open);
    if(open&&this.amount===0)this.syncFromFlat();
    if(!open&&this.amount>0)this.syncToFlat();
    this.transition=immediate||this.amount===target?null:track(this.amount,target,Math.max(320,950*Math.abs(target-this.amount)));
    if(!this.transition)this.amount=target;
    if(!open){this.cameraMotion=null;this.glide=null;}
    else if(this.zoom>OPEN_ZOOM_LIMIT)this.cameraTo({zoom:OPEN_ZOOM_LIMIT},immediate,900);
    // From the overview, lean in as it tilts so the games fill the screen.
    else if(this.zoom<OPEN_ZOOM_FLOOR)this.cameraTo({zoom:OPEN_ZOOM_FLOOR},immediate,1100);
  }

  cameraTo({tu=this.tu,tv=this.tv,yaw=this.yaw,pitch=this.pitch,zoom=this.zoom},immediate=false,duration=620) {
    if(!immediate)this.glide=null;
    const destination={tu,tv,yaw:this.yaw+wrap(yaw-this.yaw),pitch:clamp(pitch,MIN_PITCH,MAX_PITCH),zoom:clamp(zoom,MIN_ZOOM,MAX_ZOOM)};
    if(immediate){
      this.cameraMotion=null;
      Object.assign(this,destination);
      this.yaw=wrap(this.yaw);
      return;
    }
    const from={tu:this.tu,tv:this.tv,yaw:this.yaw,pitch:this.pitch,zoom:this.zoom};
    this.cameraMotion=track(from,destination,duration);
  }

  tick(time) {
    const {transition,cameraMotion}=this;
    const gliding=this.stepGlide(time);
    if(transition){
      const t=progress(transition,time,100);
      this.amount=mix(transition.from,transition.to,smooth(t));
      if(t===1)this.transition=null;
    }
    if(cameraMotion){
      const t=progress(cameraMotion,time,100),ease=1-(1-t)**3;
      const {from,to}=cameraMotion;
      this.tu=mix(from.tu,to.tu,ease);this.tv=mix(from.tv,to.tv,ease);
      this.yaw=mix(from.yaw,to.yaw,ease);this.pitch=mix(from.pitch,to.pitch,ease);
      // Zoom moves in log space so a deep dive feels even.
      this.zoom=Math.exp(mix(Math.log(from.zoom),Math.log(to.zoom),ease));
      if(t===1){this.cameraMotion=null;this.yaw=wrap(this.yaw);}
    }
    return Boolean(transition||cameraMotion||gliding);
  }

  centerOn(point,zoom=this.zoom,immediate) {
    if(!point)return;
    this.cameraTo({tu:point.u,tv:point.v,zoom},immediate);
  }

  centerOnNode(node,zoom=this.zoom,immediate) {
    this.centerOn(this.destinations[node.index],zoom,immediate);
  }

  focusGame(node,neighbors,_rect,immediate) {
    const center=this.destinations[node.index];
    let spread=0;
    for(const nearby of neighbors){
      const point=this.destinations[nearby.index];
      spread=Math.max(spread,Math.hypot(point.u-center.u,point.v-center.v));
    }
    const fit=spread>0?.55/spread:8;
    this.cameraTo({tu:center.u,tv:center.v,zoom:clamp(fit,Math.max(3,Math.min(this.zoom,OPEN_ZOOM_LIMIT)),12)},immediate);
  }

  reset(immediate) {
    this.cameraTo({tu:0,tv:0,zoom:1,...PLAIN_TERRAIN_DEFAULTS},immediate);
  }

  // Drag pans across the ground. With Shift, Alt or a right drag it orbits and tilts.
  rotate(dx,dy,rect,orbit=false) {
    const now=performance.now(),last=this.drag;
    const elapsed=last&&last.orbit===orbit?clamp(now-last.time,1,80):16;
    // Smoothed pointer velocity in pixels per millisecond, for the glide.
    const blend=last&&last.orbit===orbit&&now-last.time<100?.35:1;
    this.drag={orbit,rect,time:now,
      vx:mix(last?.vx||0,dx/elapsed,blend),vy:mix(last?.vy||0,dy/elapsed,blend)};
    this.move(dx,dy,rect,orbit);
  }

  move(dx,dy,rect,orbit) {
    if(orbit){
      this.cameraTo({yaw:this.yaw-dx*.0065,pitch:this.pitch-dy*.0045},true);
      return;
    }
    const width=rect?rect.right-rect.left:this.map.width,height=rect?rect.bottom-rect.top:this.map.height;
    const scale=Math.max(1,Math.min(this.map.width||width,this.map.height||height)*.46*this.zoom);
    const cosYaw=Math.cos(this.yaw),sinYaw=Math.sin(this.yaw);
    const across=dx/scale,along=dy/(scale*Math.max(.3,Math.cos(this.pitch)));
    // Screen right is (cos, -sin) on the ground and screen up is (-sin, -cos).
    this.cameraTo({
      tu:clamp(this.tu-across*cosYaw-along*sinYaw,-1.4,1.4),
      tv:clamp(this.tv+across*sinYaw-along*cosYaw,-1.4,1.4),
    },true);
  }

  // A new press stops any glide; letting go of a quick drag starts one.
  grab() {
    this.glide=null;this.drag=null;
  }

  release(reducedMotion) {
    const drag=this.drag;
    this.drag=null;
    if(reducedMotion||!drag||performance.now()-drag.time>70)return false;
    const speed=Math.hypot(drag.vx,drag.vy);
    if(speed<.12)return false;
    // Cap a wild flick so a release never throws the map off screen.
    const cap=Math.min(1,1.6/speed);
    this.glide={vx:drag.vx*cap,vy:drag.vy*cap,orbit:drag.orbit,rect:drag.rect,last:null};
    return true;
  }

  stepGlide(time) {
    const glide=this.glide;
    if(!glide)return false;
    const elapsed=glide.last==null?16:clamp(time-glide.last,0,50);
    glide.last=time;
    const decay=Math.exp(-elapsed/GLIDE_DECAY);
    // Distance covered this frame under exponential slowdown.
    const travel=GLIDE_DECAY*(1-decay);
    this.move(glide.vx*travel,glide.vy*travel,glide.rect,glide.orbit);
    glide.vx*=decay;glide.vy*=decay;
    if(Math.hypot(glide.vx,glide.vy)<GLIDE_MIN_SPEED)this.glide=null;
    return true;
  }

  twist(angle) {
    if(Number.isFinite(angle)&&angle)this.cameraTo({yaw:this.yaw+angle},true);
  }

  // Arrow keys orbit (left/right) and tilt (up/down).
  turn(horizontal,vertical,immediate) {
    const target=this.cameraMotion?.to??this;
    this.cameraTo({yaw:target.yaw+horizontal*.26,pitch:target.pitch-vertical*.12},immediate,360);
  }

  scale(factor,immediate) {
    const target=immediate?this:this.cameraMotion?.to??this;
    this.cameraTo({zoom:target.zoom*factor},immediate,260);
  }

  neighbors(selected,nodes,limit) {
    const center=this.destinations[selected.index],nearby=[];
    for(const node of nodes){
      if(!node.visible||node===selected)continue;
      const point=this.destinations[node.index];
      const distance=(point.u-center.u)**2+(point.v-center.v)**2;
      if(distance<=.0036)nearby.push({id:node.id,distance});
    }
    return nearby.sort((a,b)=>a.distance-b.distance||(a.id<b.id?-1:1)).slice(0,limit).map(entry=>entry.id);
  }

  frame(nodes,immediate) {
    const points=nodes.map(node=>this.destinations[node.index]);
    if(!points.length)return;
    const u=points.reduce((sum,point)=>sum+point.u,0)/points.length;
    const v=points.reduce((sum,point)=>sum+point.v,0)/points.length;
    const spread=Math.max(.01,...points.map(point=>Math.hypot(point.u-u,point.v-v)));
    this.cameraTo({tu:u,tv:v,zoom:clamp(.7/spread,1,MAX_ZOOM)},immediate);
  }

  hitTest(x,y) {
    let best=null,distance=Infinity;
    for(const marker of this.markers){
      if(!marker.node.visible)continue;
      // Distance to the pillar, a vertical segment from base to cap.
      const top=Math.min(marker.y,marker.top),bottom=Math.max(marker.y,marker.top);
      const nearestY=clamp(y,top,bottom),d=(marker.x-x)**2+(nearestY-y)**2;
      const reach=Math.max(7,marker.size+4);
      if(d<distance&&d<=reach*reach){best=marker.node;distance=d;}
    }
    return best;
  }

  hide() {
    this.glide=null;
    this.canvas.hidden=true;
    this.markers=[];
  }

  ensureFootprints(map) {
    if(this.footprints&&this.footprintRegions===map.regions)return this.footprints;
    this.footprintRegions=map.regions;
    const ground=this.projection.toGround;
    this.footprints=(map.regions||[]).map(region=>{
      const members=[];
      for(const node of map.nodes){
        if(node.region!==region.i||!node.visible)continue;
        const dx=(node.targetX-region.x)/region.rx,dy=(node.targetY-region.y)/region.ry;
        if(dx*dx+dy*dy<=1)members.push(this.destinations[node.index]);
      }
      if(members.length<8)return null;
      const hull=convexHull(members);
      const anchor=ground(region.x,region.y);
      return {region,hull,anchor,height:.018+Math.min(.03,Math.log10(members.length)*.008)};
    }).filter(Boolean);
    return this.footprints;
  }

  draw(map,rect) {
    const {ctx,canvas}=this;
    const {width,height,dpr,palette}=map;
    if(!width||!height)return;
    canvas.hidden=false;
    const pixelWidth=Math.round(width*dpr),pixelHeight=Math.round(height*dpr);
    if(canvas.width!==pixelWidth||canvas.height!==pixelHeight){canvas.width=pixelWidth;canvas.height=pixelHeight;}
    ctx.setTransform(dpr,0,0,dpr,0,0);
    ctx.clearRect(0,0,width,height);
    ctx.fillStyle=palette.bg;ctx.globalAlpha=smooth(clamp(this.amount*1.6,0,1));ctx.fillRect(0,0,width,height);ctx.globalAlpha=1;
    const camera=terrainCamera({width,height,rect,tu:this.tu,tv:this.tv,yaw:this.yaw,pitch:this.pitch,zoom:this.zoom,amount:this.amount});
    this.camera=camera;
    this.drawGround(map,camera);
    this.drawFootprints(map,camera);
    const markers=this.projectMarkers(map,camera);
    this.markers=markers;
    this.drawPillars(map,markers);
    this.drawConnections(map,camera,markers);
    this.drawLabels(map,camera,markers,rect);
    this.drawCompass(map,camera,rect);
  }

  drawGround(map,camera) {
    const {ctx}=this,{palette,width,height}=map;
    // Pick a grid step that lands near 90px at the focus point.
    let step=1/8;
    while(step*camera.base*this.zoom>220&&step>1/256)step/=2;
    while(step*camera.base*this.zoom<95&&step<1)step*=2;
    // The grid runs well past the catalog and fades out before its own edge.
    const reach=Math.min(56*step,Math.max(3,14/this.zoom));
    const fade=(u,v)=>clamp((reach-Math.hypot(u-this.tu,v-this.tv))/(reach*.4),0,1);
    const minU=Math.floor((this.tu-reach)/step)*step,maxU=this.tu+reach;
    const minV=Math.floor((this.tv-reach)/step)*step,maxV=this.tv+reach;
    const levels=Array.from({length:FOG_LEVELS},()=>[]);
    const pieces=14;
    const addLine=(u1,v1,u2,v2)=>{
      for(let i=0;i<pieces;i++){
        const a={u:mix(u1,u2,i/pieces),v:mix(v1,v2,i/pieces)},b={u:mix(u1,u2,(i+1)/pieces),v:mix(v1,v2,(i+1)/pieces)};
        const mid=camera.view((a.u+b.u)/2,(a.v+b.v)/2,0);
        if(mid.depth<=camera.near())continue;
        const level=Math.round(fogAt(camera,mid.depth)*fade((a.u+b.u)/2,(a.v+b.v)/2)*(FOG_LEVELS-1));
        if(!level)continue;
        const segment=projectSegment(camera,a,b);
        if(segment)levels[level].push(segment);
      }
    };
    for(let u=minU;u<=maxU+1e-9;u+=step)addLine(u,minV,u,maxV);
    for(let v=minV;v<=maxV+1e-9;v+=step)addLine(minU,v,maxU,v);
    ctx.save();
    ctx.lineWidth=1;ctx.strokeStyle=palette.grid;
    levels.forEach((segments,level)=>{
      if(!segments.length)return;
      ctx.globalAlpha=.8*level/(FOG_LEVELS-1);
      ctx.beginPath();
      for(const [a,b] of segments){ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);}
      ctx.stroke();
    });
    // Crossings glow: a soft square under a bright core, both fading with depth.
    ctx.fillStyle=NODE_COLOR;
    const glow=[],core=[];
    for(let u=minU;u<=maxU+1e-9;u+=step)for(let v=minV;v<=maxV+1e-9;v+=step){
      const point=camera.project(u,v,0);
      if(!point||point.x<-8||point.y<-8||point.x>width+8||point.y>height+8)continue;
      const strength=fogAt(camera,point.depth)*fade(u,v);
      if(strength<.06)continue;
      const near=point.depth<camera.distance;
      glow.push([point.x,point.y,near?7:5,strength]);
      core.push([point.x,point.y,near?2:1.5,strength]);
    }
    for(const [x,y,size,strength] of glow){ctx.globalAlpha=.1*strength*camera.open;ctx.fillRect(x-size/2,y-size/2,size,size);}
    for(const [x,y,size,strength] of core){ctx.globalAlpha=(.25+.55*camera.open)*strength;ctx.fillRect(x-size/2,y-size/2,size,size);}
    ctx.restore();
  }

  // Each category is a faint outline on the ground; its name says the rest.
  drawFootprints(map,camera) {
    const {ctx}=this,{palette}=map;
    ctx.save();
    ctx.lineWidth=1;
    for(const {region,hull} of this.ensureFootprints(map)){
      ctx.strokeStyle=palette.clusters[region.i]||palette.accent;
      // A whisper of fill gives each category some ground to stand on.
      const floor=hull.map(point=>camera.project(point.u,point.v,0));
      if(floor.every(Boolean)){
        ctx.fillStyle=ctx.strokeStyle;ctx.globalAlpha=.04*camera.open;ctx.beginPath();
        floor.forEach((point,index)=>index?ctx.lineTo(point.x,point.y):ctx.moveTo(point.x,point.y));
        ctx.closePath();ctx.fill();
      }
      ctx.globalAlpha=.32;ctx.beginPath();
      for(let i=0;i<hull.length;i++){
        const a=hull[i],b=hull[(i+1)%hull.length];
        const edge=projectSegment(camera,{u:a.u,v:a.v,h:0},{u:b.u,v:b.v,h:0});
        if(edge){ctx.moveTo(edge[0].x,edge[0].y);ctx.lineTo(edge[1].x,edge[1].y);}
      }
      ctx.stroke();
    }
    ctx.restore();
  }

  projectMarkers(map,camera) {
    const {width,height,layoutProgress,layoutAnimating}=map;
    const density=width<520?5:4.5;
    const columns=Math.ceil(width/density)+1;
    const cells=new Uint8Array(columns*(Math.ceil(height/density)+1));
    const neighbors=new Set(map.neighborIds||[]);
    const matches=new Set((map.recommendationIds||[]).slice(0,8));
    const blend=this.origins&&layoutAnimating?layoutProgress:1;
    const result=[];
    let pillars=0;
    // Fewer pillars on smaller screens, so a phone is no more crowded than a desktop.
    const pillarLimit=Math.round(PILLAR_LIMIT*clamp(width*height/(1440*900),.28,1));
    for(const node of this.order){
      if(!node.visible)continue;
      const selected=node.id===map.selectedId,hovered=node.id===map.hovered?.id;
      const neighbor=neighbors.has(node.id),match=matches.has(node.id);
      const special=selected||hovered||neighbor||match;
      let {u,v}=this.destinations[node.index];
      if(blend<1){const origin=this.origins[node.index];u=mix(origin.u,u,blend);v=mix(origin.v,v,blend);}
      const base=camera.project(u,v,0);
      if(!base||base.x<-20||base.x>width+20||base.y<-60||base.y>height+40)continue;
      const cell=Math.floor(base.x/density)+Math.floor(Math.max(0,base.y)/density)*columns;
      if(!special&&cells[cell])continue;
      cells[cell]=1;
      const nearness=clamp(camera.distance/base.depth,.25,3);
      const tall=special||(pillars<pillarLimit&&node.popularity>=PILLAR_POPULARITY);
      if(tall&&!special)pillars++;
      const capHeight=tall?pillarHeight(node.popularity)*(selected?1.35:1):0;
      const cap=tall?camera.project(u,v,capHeight):base;
      const size=clamp((1.2+node.popularity*2.2)*Math.sqrt(nearness),1,5.5)+(selected?2.5:hovered?1.5:match||neighbor?.8:0);
      result.push({node,u,v,x:base.x,y:base.y,top:(cap||base).y,depth:base.depth,size,tall,selected,hovered,neighbor,match,
        fade:special?1:Math.max(.16,fogAt(camera,base.depth))});
    }
    return result;
  }

  drawPillars(map,markers) {
    const {ctx}=this,{palette}=map;
    const dim=Boolean(map.selectedId);
    // Back to front so near pillars overlap far ones.
    const ordered=[...markers].sort((a,b)=>b.depth-a.depth);
    const groups=new Map();
    for(const marker of ordered){
      if(marker.selected)continue;
      const emphasized=marker.hovered||marker.match||marker.neighbor;
      const color=palette.clusters[marker.node.region];
      const level=Math.ceil(marker.fade*6);
      const key=`${color}:${level}:${dim&&!emphasized?1:0}`;
      let batch=groups.get(key);
      if(!batch){batch={color,alpha:level/6*(dim&&!emphasized?.45:1),items:[]};groups.set(key,batch);}
      batch.items.push(marker);
    }
    ctx.save();
    ctx.lineWidth=1;
    for(const {color,alpha,items} of groups.values()){
      ctx.strokeStyle=color;ctx.fillStyle=color;
      ctx.globalAlpha=alpha*.8;ctx.beginPath();
      for(const marker of items){
        if(!marker.tall)continue;
        const x=Math.round(marker.x)+.5;
        ctx.moveTo(x,marker.y);ctx.lineTo(x,marker.top);
      }
      ctx.stroke();
      ctx.globalAlpha=alpha;ctx.beginPath();
      for(const marker of items){
        if(!marker.tall)continue;
        const s=marker.size;
        ctx.rect(Math.round(marker.x-s/2),Math.round(marker.top-s/2),s,s);
      }
      ctx.fill();
      // Games that stay on the ground are quiet dots.
      ctx.globalAlpha=alpha*.75;ctx.beginPath();
      for(const marker of items){
        if(marker.tall)continue;
        const s=Math.max(1.5,Math.round(marker.size*.7));
        ctx.rect(Math.round(marker.x-s/2),Math.round(marker.y-s/2),s,s);
      }
      ctx.fill();
    }
    // Emphasis outlines: matches solid, neighbors dashed, hover white.
    for(const marker of markers){
      if(!(marker.hovered||marker.match||marker.neighbor)||marker.selected)continue;
      ctx.globalAlpha=.95;ctx.lineWidth=1;
      ctx.strokeStyle=marker.hovered?palette.text:palette.clusters[marker.node.region];
      ctx.setLineDash(marker.neighbor&&!marker.match?[2,3]:[]);
      const s=marker.size+5;
      ctx.strokeRect(Math.round(marker.x-s/2)+.5,Math.round(marker.top-s/2)+.5,s,s);
    }
    ctx.setLineDash([]);
    const selected=markers.find(marker=>marker.selected);
    if(selected){
      const x=Math.round(selected.x)+.5;
      ctx.globalAlpha=1;ctx.strokeStyle=palette.selection;ctx.lineWidth=2;
      ctx.beginPath();ctx.moveTo(x,selected.y);ctx.lineTo(x,selected.top);ctx.stroke();
      // Crosshair box on the ground and at the cap.
      ctx.lineWidth=1;
      for(const y of [selected.y,selected.top]){
        const s=y===selected.top?selected.size+10:10,cy=Math.round(y)+.5;
        ctx.strokeRect(x-s/2,cy-s/2,s,s);
        ctx.beginPath();
        ctx.moveTo(x-s/2-6,cy);ctx.lineTo(x-s/2-1,cy);ctx.moveTo(x+s/2+1,cy);ctx.lineTo(x+s/2+6,cy);
        ctx.moveTo(x,cy-s/2-6);ctx.lineTo(x,cy-s/2-1);ctx.moveTo(x,cy+s/2+1);ctx.lineTo(x,cy+s/2+6);
        ctx.stroke();
      }
      ctx.fillStyle=palette.selection;
      ctx.fillRect(x-3.5,Math.round(selected.top)-3,7,7);
    }
    ctx.restore();
  }

  drawConnections(map,camera,markers) {
    if(!map.selectedId||camera.open<.3)return;
    const selected=markers.find(marker=>marker.selected);
    if(!selected)return;
    const {ctx}=this;
    ctx.save();
    ctx.strokeStyle=map.palette.link;ctx.lineWidth=1.25;ctx.globalAlpha=.85*smooth((camera.open-.3)/.7);
    ctx.beginPath();
    for(const marker of markers.filter(marker=>marker.match).slice(0,6)){
      // An arc over the ground, peaking between the two caps.
      const steps=18,apex=.05+Math.hypot(marker.u-selected.u,marker.v-selected.v)*.35;
      const from=pillarHeight(selected.node.popularity)*1.35,to=pillarHeight(marker.node.popularity);
      let started=false;
      for(let i=0;i<=steps;i++){
        const t=i/steps;
        const point=camera.project(mix(selected.u,marker.u,t),mix(selected.v,marker.v,t),mix(from,to,t)+Math.sin(Math.PI*t)*apex);
        if(!point){started=false;continue;}
        if(started)ctx.lineTo(point.x,point.y);else{ctx.moveTo(point.x,point.y);started=true;}
      }
    }
    ctx.stroke();
    ctx.restore();
  }

  drawLabels(map,camera,markers,rect) {
    const {ctx}=this,{palette}=map;
    const opacity=smooth(clamp((camera.open-.5)/.5,0,1));
    if(!opacity)return;
    const occupied=[];
    const font=map.fontUI||'monospace';
    ctx.save();
    ctx.textBaseline='middle';ctx.textAlign='left';
    // Category names sit on the roof of each block.
    ctx.font=`600 12px ${font}`;
    if('letterSpacing' in ctx)ctx.letterSpacing='1.5px';
    for(const {region,anchor} of this.ensureFootprints(map)){
      const point=camera.project(anchor.u,anchor.v,.02);
      if(!point)continue;
      const label=region.label.toUpperCase(),width=ctx.measureText(label).width+10,boxHeight=18;
      const x=point.x-width/2,y=point.y-boxHeight/2;
      if(x<rect.left||x+width>rect.right||y<this.labelTop(map,rect)||y+boxHeight>rect.bottom)continue;
      if(occupied.some(other=>x<other.x+other.width+4&&x+width+4>other.x&&y<other.y+other.height+3&&y+boxHeight+3>other.y))continue;
      occupied.push({x,y,width,height:boxHeight});
      ctx.globalAlpha=.95*opacity;
      // A dark halo keeps the name readable where pillars pass behind it.
      ctx.lineJoin='round';ctx.lineWidth=4;ctx.strokeStyle=palette.bg;ctx.strokeText(label,x+5,y+boxHeight/2+.5);
      ctx.fillStyle=palette.clusters[region.i]||palette.text;ctx.fillText(label,x+5,y+boxHeight/2+.5);
    }
    // Game names: selected, hovered, previewed, then the best known in view.
    const picked=markers.filter(marker=>marker.selected||marker.hovered||marker.node.id===map.neighborPreviewId||marker.match);
    if(!map.selectedId&&!map.hovered)picked.push(...markers.filter(marker=>marker.tall&&marker.depth<camera.distance*1.5&&marker.node.popularity>.55).slice(0,18));
    if('letterSpacing' in ctx)ctx.letterSpacing='0px';
    ctx.font=`500 11px ${font}`;
    const limit=map.width<520?4:12;
    let placed=0;
    for(const marker of picked){
      if(placed>=limit)break;
      const title=marker.node.game.name.toUpperCase(),max=map.width<520?20:26;
      const label=title.length>max?title.slice(0,max-1)+'…':title;
      const width=ctx.measureText(label).width+12,boxHeight=19;
      const x=clamp(marker.x-width/2,rect.left+4,Math.max(rect.left+4,rect.right-width-4));
      const y=marker.top-boxHeight-(marker.selected?16:9);
      if(y<this.labelTop(map,rect)||y+boxHeight>rect.bottom)continue;
      if(occupied.some(other=>x<other.x+other.width+4&&x+width+4>other.x&&y<other.y+other.height+3&&y+boxHeight+3>other.y))continue;
      occupied.push({x,y,width,height:boxHeight});
      placed++;
      ctx.globalAlpha=opacity;
      ctx.strokeStyle=marker.selected?palette.selection:marker.match?palette.link:palette.muted;
      ctx.lineWidth=1;
      ctx.beginPath();ctx.moveTo(Math.round(marker.x)+.5,marker.top-3);ctx.lineTo(Math.round(marker.x)+.5,y+boxHeight);ctx.stroke();
      ctx.fillStyle=marker.selected?palette.selection:palette.bg;
      ctx.fillRect(x,y,width,boxHeight);
      ctx.strokeRect(Math.round(x)+.5,Math.round(y)+.5,Math.round(width)-1,boxHeight-1);
      ctx.fillStyle=marker.selected?palette.bg:palette.text;
      ctx.fillText(label,x+6,y+boxHeight/2+.5);
    }
    ctx.restore();
  }

  // The map hint sits at the top of the map; keep the compass just below it.
  hintBottom(map) {
    const now=performance.now();
    if(this.hintCache&&now-this.hintCache.time<500)return this.hintCache.bottom;
    let bottom=0;
    const hint=typeof document!=='undefined'?document.getElementById('layout-status'):null;
    if(hint&&!hint.hidden){
      const box=hint.getBoundingClientRect(),canvas=map.canvas.getBoundingClientRect();
      if(box.height&&box.bottom-canvas.top<canvas.height/3)bottom=box.bottom-canvas.top;
    }
    this.hintCache={time:now,bottom};
    return bottom;
  }

  // The compass hangs just under the header, or under the hint if that is up top.
  compassTop(map,rect) {
    return Math.max(rect.top-16,this.hintBottom(map)+10);
  }

  // Labels stay clear of the compass and its readouts.
  labelTop(map,rect) {
    return this.compassTop(map,rect)+58;
  }

  drawCompass(map,camera,rect) {
    const opacity=smooth(clamp((camera.open-.4)/.6,0,1));
    if(!opacity)return;
    const {ctx}=this,{palette}=map;
    const font=map.fontUI||'monospace';
    const width=Math.min(520,rect.right-rect.left-40),height=24;
    if(width<160)return;
    const left=(rect.left+rect.right)/2-width/2,top=this.compassTop(map,rect);
    const heading=((-this.yaw*180/Math.PI)%360+360)%360;
    const pixelsPerDegree=width/150;
    ctx.save();
    ctx.globalAlpha=opacity;
    ctx.fillStyle=palette.bg;ctx.fillRect(left,top,width,height);
    ctx.strokeStyle=palette.grid;ctx.lineWidth=1;ctx.strokeRect(left+.5,top+.5,width-1,height-1);
    ctx.beginPath();ctx.rect(left+1,top+1,width-2,height-2);ctx.clip();
    ctx.font=`600 10px ${font}`;ctx.textAlign='center';ctx.textBaseline='middle';
    ctx.strokeStyle=palette.text;
    const first=Math.floor((heading-80)/5)*5;
    ctx.beginPath();
    for(let degree=first;degree<=heading+80;degree+=5){
      const x=Math.round(left+width/2+(degree-heading)*pixelsPerDegree)+.5;
      const normalized=((degree%360)+360)%360;
      const major=normalized%45===0;
      ctx.moveTo(x,top+height);ctx.lineTo(x,top+height-(major?9:normalized%15===0?6:3));
    }
    ctx.globalAlpha=opacity*.7;ctx.stroke();
    for(let degree=Math.ceil((heading-80)/45)*45;degree<=heading+80;degree+=45){
      const x=left+width/2+(degree-heading)*pixelsPerDegree;
      const normalized=((degree%360)+360)%360;
      const name=HEADINGS[normalized/45];
      const boxWidth=ctx.measureText(name).width+8;
      ctx.globalAlpha=opacity;
      ctx.strokeStyle=palette.accent;ctx.strokeRect(Math.round(x-boxWidth/2)+.5,top+3.5,Math.round(boxWidth),12);
      ctx.fillStyle=normalized===0?palette.accent:palette.text;ctx.fillText(name,x,top+10);
    }
    ctx.restore();
    // Caret for the current heading and a key/value readout underneath.
    ctx.save();
    ctx.globalAlpha=opacity;ctx.fillStyle=palette.accent;
    const cx=(rect.left+rect.right)/2;
    ctx.beginPath();ctx.moveTo(cx-5,top+height+6);ctx.lineTo(cx+5,top+height+6);ctx.lineTo(cx,top+height+1);ctx.closePath();ctx.fill();
    ctx.font=`500 10px ${font}`;ctx.textBaseline='middle';ctx.textAlign='left';
    const pairs=[['HDG',`${String(Math.round(heading)%360).padStart(3,'0')}°`],['TILT',`${Math.round(camera.tilt*180/Math.PI)}°`],['ZOOM',`${this.zoom.toFixed(1)}×`]];
    const measured=pairs.map(([key,value])=>({key,value,keyWidth:ctx.measureText(key).width+8,valueWidth:ctx.measureText(value).width+10}));
    let x=cx-measured.reduce((sum,item)=>sum+item.keyWidth+item.valueWidth,0)/2;
    const y=top+height+10;
    for(const {key,value,keyWidth,valueWidth} of measured){
      ctx.strokeStyle=palette.accent;ctx.strokeRect(Math.round(x)+.5,y+.5,Math.round(keyWidth),14);
      ctx.fillStyle=palette.accent;ctx.fillText(key,x+4,y+8);
      ctx.fillStyle=palette.text;ctx.fillText(value,x+keyWidth+5,y+8);
      x+=keyWidth+valueWidth;
    }
    ctx.restore();
  }

  destroy(){
    this.canvas.remove();
  }
}
