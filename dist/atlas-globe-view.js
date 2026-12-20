import {AtlasGlobeArt} from './atlas-globe-art.js?v=1';
import {createGlobeProjection,globeAngles,globeView,projectGlobePoint} from './globe-projection.js?v=1';
import {gameFocusZoom} from './map-bounds.js?v=3';
import {pointRadius,pointRevealOpacity} from './spatial-index.js?v=5';
import {getPointStyle,pointGlowWidth} from './point-style.js?v=7';
import {createFocusMotion,stepFocusMotion} from './focus-motion.js?v=2';

const TAU=Math.PI*2;
const MIN_ZOOM=.74;
const MAX_ZOOM=80;
const PITCH_LIMIT=Math.PI/2;
const MAX_NEIGHBOR_ANGLE=.065;
const RADIUS_FRACTION=.437;
const POINT_STYLE=getPointStyle('atlas');
const clamp=(value,minimum,maximum)=>Math.min(maximum,Math.max(minimum,value));
const mix=(a,b,t)=>a+(b-a)*t;
const smooth=t=>t*t*(3-2*t);
const wrap=angle=>Math.atan2(Math.sin(angle),Math.cos(angle));

// Each set of annotations belongs to its end of the fold. Keep the middle
// clear while the points move fastest, including when the fold reverses.
export function projectionLabelOpacity(amount){
  return smooth(clamp((amount-.56)/.44,0,1));
}

function track(from,to,duration){
  return {from,to,duration,elapsed:0,lastFrame:null};
}

function progress(animation,time,frameLimit=Infinity){
  animation.lastFrame??=time;
  animation.elapsed+=clamp(time-animation.lastFrame,0,frameLimit);
  animation.lastFrame=time;
  return Math.min(1,animation.elapsed/animation.duration);
}

function measure(rect,zoom) {
  const width=rect.right-rect.left,height=rect.bottom-rect.top;
  const baseRadius=Math.min(width,height)*RADIUS_FRACTION;
  return {cx:(rect.left+rect.right)/2,cy:(rect.top+rect.bottom)/2,baseRadius,radius:baseRadius*zoom};
}

export class AtlasGlobeView {
  constructor(map) {
    this.canvas=document.createElement('canvas');
    this.canvas.className='atlas-globe-canvas';
    this.canvas.setAttribute('aria-hidden','true');
    this.canvas.hidden=true;
    Object.assign(this.canvas.style,{position:'absolute',inset:'0',width:'100%',height:'100%',pointerEvents:'none'});
    map.canvas.after(this.canvas);
    this.ctx=this.canvas.getContext('2d');
    this.art=new AtlasGlobeArt({redraw:()=>{if(this.amount>0)map.needsDraw=true;}});
    const baseline=map.nodes.map(node=>({targetX:node.baseX,targetY:node.baseY}));
    this.projection=createGlobeProjection(baseline);
    this.order=[...map.nodes].sort((a,b)=>b.popularity-a.popularity||a.index-b.index);
    this.yaw=0;this.pitch=0;this.zoom=1;this.amount=0;
    this.markers=[];
    this.updateLayout(map.nodes,map.layoutAnimating);
  }

  updateLayout(nodes,moving) {
    this.destinations=nodes.map(node=>this.projection.toSphere(node.targetX,node.targetY));
    this.origins=moving?nodes.map(node=>this.projection.toSphere(node.fromX,node.fromY)):null;
    this.layoutDirty=false;
  }

  setOpen(open,immediate) {
    const target=Number(open);
    this.transition=immediate||this.amount===target?null:track(this.amount,target,Math.max(300,1080*Math.abs(target-this.amount)));
    if(!this.transition)this.amount=target;
    if(!open)this.cameraMotion=null;
  }

  cameraTo(yaw,pitch,zoom,immediate=false,focus=false) {
    this.cameraMotion=null;
    const destination={
      yaw:this.yaw+wrap(yaw-this.yaw),
      pitch:clamp(pitch,-PITCH_LIMIT,PITCH_LIMIT),
      zoom:clamp(zoom,MIN_ZOOM,MAX_ZOOM),
    };
    if(immediate){
      Object.assign(this,destination);
      this.yaw=wrap(yaw);
    }else{
      const from={yaw:this.yaw,pitch:this.pitch,zoom:this.zoom};
      this.cameraMotion=track(from,destination,580);
      this.cameraMotion.finalYaw=wrap(yaw);
      if(focus){
        const distance=Math.hypot(destination.yaw-from.yaw,destination.pitch-from.pitch)*RADIUS_FRACTION;
        this.cameraMotion.focus=createFocusMotion(from.zoom,destination.zoom,distance,MIN_ZOOM);
      }
    }
  }

  tick(time) {
    const {transition,cameraMotion}=this;
    if(transition){
      // Keep the fold visible even if artwork decoding or a slow frame stalls painting.
      const t=progress(transition,time,100);
      this.amount=mix(transition.from,transition.to,smooth(t));
      if(t===1)this.transition=null;
    }
    if(cameraMotion){
      const {from,to,focus}=cameraMotion;
      let pan,zoom,done;
      if(focus)({pan,zoom,done}=stepFocusMotion(focus,time));
      else{
        const t=progress(cameraMotion,time);
        pan=1-(1-t)**3;
        zoom=mix(from.zoom,to.zoom,pan);
        done=t===1;
      }
      this.yaw=mix(from.yaw,to.yaw,pan);
      this.pitch=mix(from.pitch,to.pitch,pan);
      this.zoom=zoom;
      if(done){
        Object.assign(this,cameraMotion.to,{yaw:cameraMotion.finalYaw});
        this.cameraMotion=null;
      }
    }
    return Boolean(transition||cameraMotion);
  }

  centerOn(point,zoom,immediate) {
    const {yaw,pitch}=globeAngles(point);
    this.cameraTo(yaw,pitch,zoom,immediate);
  }

  centerOnNode(node,zoom=this.zoom,immediate) {
    this.centerOn(this.destinations[node.index],zoom,immediate);
  }

  focusGame(node,neighbors,rect,immediate) {
    const {yaw,pitch}=globeAngles(this.destinations[node.index]);
    const view=globeView(yaw,pitch),{baseRadius}=measure(rect,1);
    const offsets=[];
    for(const nearby of neighbors){
      const {x,y,z}=projectGlobePoint(this.destinations[nearby.index],view);
      if(z>=Math.cos(MAX_NEIGHBOR_ANGLE))offsets.push({x:x*baseRadius,y:y*baseRadius});
    }
    const minimum=Math.max(2,this.zoom,this.cameraMotion?.to.zoom??0);
    this.cameraTo(yaw,pitch,gameFocusZoom(offsets,rect,minimum,MAX_ZOOM),immediate,true);
  }

  reset(immediate) {
    this.cameraTo(0,0,1,immediate);
  }

  rotate(dx,dy,rect) {
    const {radius}=measure(rect,this.zoom);
    const sensitivity=1/Math.max(40,radius);
    this.cameraTo(this.yaw-dx*sensitivity,this.pitch+dy*sensitivity,this.zoom,true);
  }

  turn(horizontal,vertical,immediate) {
    const target=this.cameraMotion?.focus?this:this.cameraMotion?.to??this;
    this.cameraTo(target.yaw+horizontal*.23,target.pitch+vertical*.23,target.zoom,immediate);
  }

  scale(factor,immediate) {
    const target=immediate||this.cameraMotion?.focus?this:this.cameraMotion?.to??this;
    this.cameraTo(target.yaw,target.pitch,target.zoom*factor,immediate);
  }

  neighbors(selected,nodes,limit) {
    const center=this.destinations[selected.index];
    const limitDot=Math.cos(MAX_NEIGHBOR_ANGLE);
    const nearby=[];
    for(const node of nodes){
      if(!node.visible||node===selected)continue;
      const point=this.destinations[node.index];
      const dot=center.x*point.x+center.y*point.y+center.z*point.z;
      if(dot>=limitDot)nearby.push({id:node.id,dot});
    }
    return nearby.sort((a,b)=>b.dot-a.dot||(a.id<b.id?-1:1)).slice(0,limit).map(entry=>entry.id);
  }

  frame(nodes,immediate) {
    const points=nodes.map(node=>this.destinations[node.index]);
    const center={x:0,y:0,z:0};
    for(const point of points){
      center.x+=point.x;center.y+=point.y;center.z+=point.z;
    }
    const angles=globeAngles(center),view=globeView(angles.yaw,angles.pitch);
    let spread=0;
    for(const point of points){
      const {x,y}=projectGlobePoint(point,view);
      spread=Math.max(spread,Math.hypot(x,y));
    }
    this.cameraTo(angles.yaw,angles.pitch,clamp(.50/Math.max(spread,.01),1,MAX_ZOOM),immediate);
  }

  hitTest(x,y) {
    let best=null,distance=Infinity;
    for(const marker of this.markers){
      if(!marker.node.visible||marker.opacity<.17)continue;
      const d=(marker.x-x)**2+(marker.y-y)**2;
      if(d<distance&&d<=Math.max(8,marker.radius+4)**2){
        best=marker.node;distance=d;
      }
    }
    return best;
  }

  hide() {
    this.canvas.hidden=true;
    this.markers=[];
  }

  draw(map,rect) {
    const {ctx,canvas,amount}=this;
    const {width,height,dpr,palette}=map;
    if(!width||!height)return;
    canvas.hidden=false;
    const pixelWidth=Math.round(width*dpr),pixelHeight=Math.round(height*dpr);
    if(canvas.width!==pixelWidth||canvas.height!==pixelHeight){
      canvas.width=pixelWidth;
      canvas.height=pixelHeight;
    }
    ctx.setTransform(dpr,0,0,dpr,0,0);
    ctx.clearRect(0,0,width,height);

    // Give the disc a small turn during the fold. Both ends of the move
    // line up with the camera and the animation retraces on a quick reversal.
    const arc=Math.sin(Math.PI*amount);
    const yaw=this.yaw+.24*arc,pitch=this.pitch+.11*arc;
    const scene=measure(rect,this.zoom);
    this.art.draw(ctx,{width,height,amount,palette,yaw,pitch,...scene});
    const markers=this.projectMarkers(map,scene,globeView(yaw,pitch));
    this.markers=markers;
    this.drawConnections(map,markers);
    this.drawMarkers(map,markers);
    this.drawLabels(map,markers,rect);
  }

  projectMarkers(map,scene,view) {
    const {amount}=this,{width,height,camera,layoutProgress,layoutAnimating}=map;
    const {cx,cy,radius}=scene;
    const settle=amount===1;
    const shape=smooth(amount);
    const flatOpacity=1-smooth(clamp(amount/.59,0,1));
    const globeOpacity=smooth(clamp((amount-.09)/.76,0,1));
    const density=width<520?6.5:6;
    const columns=Math.ceil(width/density)+1;
    const cells=new Uint8Array(columns*(Math.ceil(height/density)+1));
    const neighbors=new Set(map.neighborIds);
    const matches=new Set(map.recommendationIds.slice(0,8));
    const cameraOffsetX=width/2-camera.x*camera.zoom,cameraOffsetY=height/2-camera.y*camera.zoom;
    const result=[];
    const {cosYaw,sinYaw,cosPitch,sinPitch}=view;
    const layoutBlend=this.origins&&layoutAnimating?layoutProgress:1;
    const fold=Math.sin(Math.PI*shape)*.095;
    const weight=map.popularityWeight??.58;

    for(const node of this.order){
      if(!node.visible)continue;
      const selected=node.id===map.selectedId,hovered=node.id===map.hovered?.id;
      const neighbor=neighbors.has(node.id),match=matches.has(node.id);
      const special=selected||hovered||neighbor||match;
      const position=this.destinations[node.index];
      let {x,y,z}=position;
      if(layoutBlend<1){
        const origin=this.origins[node.index];
        x=mix(origin.x,x,layoutBlend);y=mix(origin.y,y,layoutBlend);z=mix(origin.z,z,layoutBlend);
        const norm=Math.hypot(x,y,z);
        if(norm>1e-6){x/=norm;y/=norm;z/=norm;}
        else ({x,y,z}=position);
      }
      const side=sinYaw*x+cosYaw*z;
      const depth=cosPitch*side+sinPitch*y;
      if(settle&&depth<=.025)continue;

      const globeX=cx+(cosYaw*x-sinYaw*z)*radius;
      const globeY=cy+(sinPitch*side-cosPitch*y)*radius;
      const onScreen=globeX>=0&&globeX<width&&globeY>=0&&globeY<height;
      const cell=onScreen?Math.floor(globeX/density)+Math.floor(globeY/density)*columns:-1;
      const onGlobe=depth>.025&&cell>=0&&(special||!cells[cell]);
      if(onGlobe)cells[cell]=1;
      const onFlat=flatOpacity>0?(special?1:pointRevealOpacity(node.revealZoom,camera.zoom))*flatOpacity:0;
      if(!onGlobe&&!onFlat)continue;

      let screenX=globeX,screenY=globeY;
      if(!settle){
        const worldX=layoutAnimating?mix(node.fromX,node.targetX,layoutProgress):node.x;
        const worldY=layoutAnimating?mix(node.fromY,node.targetY,layoutProgress):node.y;
        const flatX=worldX*camera.zoom+cameraOffsetX,flatY=worldY*camera.zoom+cameraOffsetY;
        screenX=mix(flatX,globeX,shape)-(globeY-flatY)*fold;
        screenY=mix(flatY,globeY,shape)+(globeX-flatX)*fold;
      }
      if(screenX<-12||screenX>width+12||screenY<-12||screenY>height+12)continue;
      const opacity=clamp(onFlat+(onGlobe?globeOpacity*mix(.17,1,smooth(clamp(depth*3,0,1))):0),0,1);
      if(opacity<.045)continue;
      const state=selected?2:hovered?3:match?1:0;
      const flatRadius=pointRadius(node.popularity,camera.zoom,weight,state);
      const radialSize=1+node.popularity*.91+Math.log2(Math.max(1,this.zoom))*.48;
      const globeRadius=radialSize*(.70+.3*Math.max(0,depth))+(selected?2.25:hovered?1.15:(match||neighbor)? .6:0);
      result.push({
        node,x:screenX,y:screenY,depth,opacity,radius:mix(flatRadius,globeRadius,shape),
        selected,hovered,neighbor,match,
      });
    }
    return result;
  }

  drawConnections(map,markers) {
    const opacity=projectionLabelOpacity(this.amount);
    if(!opacity||!map.selectedId)return;
    const selected=markers.find(marker=>marker.selected);
    if(!selected)return;
    const {ctx}=this;
    const paths=markers.filter(marker=>marker.match).slice(0,6);
    ctx.save();
    ctx.beginPath();
    for(const marker of paths){
      const dx=marker.x-selected.x,dy=marker.y-selected.y;
      ctx.moveTo(selected.x,selected.y);
      ctx.quadraticCurveTo(selected.x+dx*.5+dy*.09,selected.y+dy*.5-dx*.09,marker.x,marker.y);
    }
    ctx.strokeStyle=map.palette.bg;ctx.lineWidth=4.3;ctx.globalAlpha=.66*opacity;ctx.stroke();
    ctx.strokeStyle=map.palette.link;ctx.lineWidth=1.5;ctx.globalAlpha=.79*opacity;ctx.stroke();
    ctx.restore();
  }

  drawMarkers(map,markers) {
    const {ctx}=this,{palette}=map;
    const groups=new Map(),signals=[];
    for(const marker of markers){
      const emphasized=marker.selected||marker.hovered||marker.match||marker.neighbor;
      const color=marker.selected?palette.selection:palette.clusters[marker.node.region];
      const level=Math.ceil(marker.opacity*8);
      const dimmed=map.selectedId&&!emphasized;
      const key=`${color}:${level}:${dimmed?1:0}`;
      let batch=groups.get(key);
      if(!batch){batch={color,alpha:level/8*(dimmed?POINT_STYLE.dimmedOpacity:1),points:[]};groups.set(key,batch);}
      batch.points.push(marker);
      if(emphasized)signals.push(marker);
    }
    ctx.save();
    // Keep the two overview passes. As the globe fills the screen, build a
    // soft outer glow behind the centers in batches rather than blurring dots.
    const detail=smooth(clamp((this.zoom-1.5)/8,0,1));
    const layer=(scale,strength,spread=0)=>{
      ctx.globalCompositeOperation=scale?'lighter':'source-over';
      for(const {color,alpha,points} of groups.values()){
        ctx.globalAlpha=alpha*strength;ctx.fillStyle=color;ctx.beginPath();
        for(const {x,y,radius} of points){
          const r=radius+spread+(scale?pointGlowWidth(POINT_STYLE,radius)*scale:0);
          ctx.moveTo(x+r,y);ctx.arc(x,y,r,0,TAU);
        }
        ctx.fill();
      }
    };
    if(detail>0){
      const light=detail*this.amount;
      layer(.88,.045*light);
      layer(.58,.09*light);
      layer(.34,.14*light);
    }
    layer(0,1);
    layer(.15,.16*this.amount,1-detail);
    ctx.globalCompositeOperation='source-over';
    for(const marker of signals){
      ctx.globalAlpha=marker.opacity*.90;
      ctx.strokeStyle=marker.selected?palette.selection:marker.neighbor?palette.text:palette.clusters[marker.node.region];
      ctx.lineWidth=marker.selected?1.45:1;
      ctx.setLineDash(marker.neighbor&&!marker.match?[2,3]:[]);
      ctx.beginPath();
      ctx.arc(marker.x,marker.y,marker.radius+(marker.selected?6:3),0,TAU);
      ctx.stroke();
    }
    ctx.restore();
  }

  drawLabels(map,markers,rect) {
    const opacity=projectionLabelOpacity(this.amount);
    if(!opacity)return;
    const {ctx}=this,{palette}=map,occupied=[];
    const labels=markers.filter(marker=>marker.selected||marker.hovered||marker.node.id===map.neighborPreviewId);
    if(!map.selectedId&&!map.hovered)labels.push(...markers.filter(marker=>marker.depth>.56&&marker.node.popularity>.7).slice(0,14));
    ctx.save();
    ctx.font=`500 12px ${map.fontUI||"'DM Sans',sans-serif"}`;
    ctx.textAlign='left';ctx.textBaseline='middle';
    for(const marker of labels){
      if(occupied.length>=(map.width<520?3:9))break;
      const title=marker.node.game.name,length=map.width<520?22:29;
      const label=title.length>length?title.slice(0,length-1)+'…':title;
      const width=ctx.measureText(label).width+12,height=21;
      const x=clamp(marker.x-width/2,rect.left,Math.max(rect.left,rect.right-width));
      const y=marker.y+marker.radius+6;
      if(x+width>rect.right||y<rect.top||y+height>rect.bottom||occupied.some(other=>x<other.x+other.width+5&&x+width+5>other.x&&y<other.y+height+4&&y+height+4>other.y))continue;
      occupied.push({x,y,width});
      ctx.globalAlpha=.95*opacity;
      ctx.fillStyle=marker.selected?palette.selection:palette.bg;
      ctx.beginPath();ctx.roundRect(x,y,width,height,4);ctx.fill();
      ctx.fillStyle=marker.selected?palette.bg:palette.text;
      ctx.fillText(label,x+6,y+height/2);
    }
    ctx.restore();
  }

  destroy(){
    this.art.destroy();
    this.canvas.remove();
  }
}
