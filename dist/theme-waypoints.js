import {horizontalOverviewFit} from './map-bounds.js?v=4';

// Wide views reserve space for labels around real category anchors. These
// offsets describe the label's preferred direction, never a game's position.
export const hasWaypoints=theme=>theme==='galaxy'||theme==='tsushima';
const clamp=(n,min,max)=>Math.min(max,Math.max(min,n));
const format=new Intl.NumberFormat('en-US');
const overlaps=(r,o,pad=5)=>r.x<o.x+o.w+pad&&r.x+r.w>o.x-pad&&r.y<o.y+o.h+pad&&r.y+r.h>o.y-pad;

export function waypointCamera(map,bounds,rect,scale=1){
  const {width,height,theme}=map;
  const w=rect.right-rect.left,h=rect.bottom-rect.top;
  const phone=width<700,ink=theme==='tsushima';
  const y=(bounds.minY+bounds.maxY)/2,dy=Math.max(180,bounds.maxY-bounds.minY);
  const coverage=phone?.82:ink?.76:.62;
  const horizontal=horizontalOverviewFit(bounds,map.zoomOutBounds??bounds,w,coverage);
  const zoom=clamp(scale*Math.min(horizontal.zoom,h*.63/dy),.005,256);
  // Keep the phone landscape and its pagoda below the main group of games.
  const centerY=phone&&ink?Math.min(height*.4,rect.top+h*.5):rect.top+h*(phone?.54:.5);
  return {zoom,x:horizontal.x+(width/2-(rect.left+w/2))/zoom,y:y+(height/2-centerY)/zoom};
}

const starOffsets=[
  [-90,-34],[198,57],[104,-83],[-160,-115],
  [-212,-193],[170,-105],[-49,29],[-284,40]
];
const phoneOffsets=[
  [-21,-32],[24,118],[-10,-110],[-48,-120],
  [-69,-198],[48,-115],[7,69],[-105,-38]
];
const inkOffsets=[
  [-6,-88],[8,-48],[208,-112],[-152,-173],
  [-122,-211],[380,-85],[40,70],[-69,133]
];
const steps=[0,-1,1,-2,2,-3,3];

function findSlot(rect,occupied,w,h,x,y){
  if(w>rect.right-rect.left||h>rect.bottom-rect.top)return;
  x=clamp(x,rect.left,rect.right-w);
  y=clamp(y,rect.top,rect.bottom-h);
  for(const step of steps){
    const slot={x,y:y+step*(h+9),w,h};
    if(slot.y<rect.top||slot.y+h>rect.bottom)continue;
    if(!occupied.some(o=>overlaps(slot,o)))return slot;
  }
}

function circle(ctx,x,y,r,fill,stroke,width=1){
  ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);
  ctx.fillStyle=fill;ctx.fill();
  if(stroke){ctx.lineWidth=width;ctx.strokeStyle=stroke;ctx.stroke();}
}

function star(ctx,map,region,p,rect,occupied){
  const phone=rect.right-rect.left<680;
  const short=rect.bottom-rect.top<480;
  const compact=phone||short;
  const color=map.palette.clusters[region.i];
  const size=compact?(map.width<355?12:13):16;
  const font='500 '+size+'px '+map.fontUI;
  ctx.font=font;ctx.letterSpacing=compact?'.05px':'.45px';
  const lines=phone?region.label.replace(' & ',' &|').split('|'):[region.label];
  const width=Math.max(...lines.map(s=>ctx.measureText(s).width))+(compact?15:32);
  const height=compact?(lines.length===2?34:23):46;
  const [dx,dy]=(phone?phoneOffsets:starOffsets)[region.i];
  const sx=Math.min(1,(rect.right-rect.left)/(phone?357:1070));
  const sy=Math.min(1,(rect.bottom-rect.top)/(phone?620:710));
  const right=phone?[1,2,5,6].includes(region.i):dx>0;
  const r=compact?4.5:7;
  const pin={x:p.x-r-3,y:p.y-r-3,w:2*r+6,h:2*r+6};
  if(occupied.some(o=>overlaps(pin,o,1)))return;
  const obstacles=[...occupied,pin];
  let slot,side;
  for(const facing of [right,!right]){
    side=facing?1:-1;
    const offset=facing===right?dx*sx:side*24;
    slot=findSlot(rect,obstacles,width,height,p.x+offset+(facing?0:-width),p.y+dy*sy-height/2);
    if(slot)break;
  }
  if(!slot)return;
  occupied.push(slot,pin);
  const x=side===1?slot.x:slot.x+width,y=slot.y+height/2;
  ctx.lineWidth=1;ctx.strokeStyle='#bfe4ff94';ctx.beginPath();
  ctx.moveTo(p.x,p.y);
  ctx.lineTo(x-side*Math.min(43,Math.abs(x-p.x)*.34),y);ctx.lineTo(x,y);ctx.stroke();
  circle(ctx,p.x,p.y,r+3,'#010b1f96','#a9ddfc66');
  circle(ctx,p.x,p.y,r,'#041322ec',color,1.6);
  ctx.shadowColor=color;ctx.shadowBlur=7;circle(ctx,p.x,p.y,compact?1.9:3.1,color);
  ctx.shadowBlur=0;
  const end=x+side*width;
  const band=ctx.createLinearGradient(x,y,end,y);
  band.addColorStop(0,'#061930fa');band.addColorStop(.62,'#0c2447dd');band.addColorStop(1,'#020a1720');
  ctx.fillStyle=band;ctx.fillRect(slot.x,slot.y,width,height);
  const rail=ctx.createLinearGradient(x,y,end,y);
  rail.addColorStop(0,'#8fcfffa8');rail.addColorStop(1,'#adcaff00');
  ctx.fillStyle=rail;ctx.fillRect(slot.x,slot.y,width,1);ctx.fillRect(slot.x,slot.y+height-1,width,1);
  ctx.fillStyle=color;ctx.fillRect(x,slot.y,side*2.5,height);
  ctx.textAlign=side===1?'left':'right';
  ctx.fillStyle='#f3faff';ctx.shadowColor='#000c1c';ctx.shadowBlur=4;
  const tx=x+side*(compact?7:13);
  lines.forEach((line,i)=>ctx.fillText(line,tx,y+(i-(lines.length-1)/2)*(size+1)-(compact?0:8)));
  if(!compact){
    ctx.letterSpacing='1.05px';ctx.fillStyle='#c2e0fd';ctx.font='12.5px '+map.readoutFont;
    ctx.fillText(format.format(region.count)+(region.count===1?' GAME':' GAMES'),tx,y+10);
  }
}

function ink(ctx,map,region,p,rect,occupied){
  const compact=rect.right-rect.left<700;
  const lines=region.label.length>(compact?12:17)?region.label.replace(' & ',' &|').split('|'):[region.label];
  const size=compact?14:19.5;
  ctx.font='small-caps 700 '+size+'px '+map.mapFont;
  ctx.letterSpacing=compact?'.2px':'.8px';
  const w=Math.max(...lines.map(s=>ctx.measureText(s).width))+8,h=lines.length*size+4;
  const [dx,dy]=inkOffsets[region.i],scale=Math.min(.47,map.camera.zoom);
  const slot=findSlot(rect,occupied,w,h,p.x+dx*scale-w/2,p.y+dy*scale-h/2);
  if(!slot)return;
  occupied.push(slot);
  const x=slot.x+w/2,y=slot.y+h/2;
  const a=p.x-x,b=p.y-y,d=Math.hypot(a,b);
  const fraction=Math.min(w/2/Math.abs(a),h/2/Math.abs(b));
  if(d*(1-fraction)>13){
    ctx.save();ctx.translate(x+a*fraction,y+b*fraction);ctx.rotate(Math.atan2(b,a));
    ctx.fillStyle=map.palette.accent;ctx.beginPath();ctx.moveTo(0,-1);ctx.lineTo(4,-1);
    ctx.lineTo(2,-4);ctx.quadraticCurveTo(6,-1,12,0);ctx.quadraticCurveTo(6,1,2,4);
    ctx.lineTo(4,1);ctx.lineTo(0,1);ctx.closePath();ctx.fill();ctx.restore();
  }
  ctx.textAlign='center';ctx.lineWidth=compact?3.2:4.2;
  ctx.strokeStyle='#f1eee2ef';ctx.fillStyle=map.palette.text;ctx.shadowColor='#efece0';ctx.shadowBlur=5;
  lines.forEach((line,i)=>{
    const baseline=y+(i-(lines.length-1)/2)*size;
    ctx.strokeText(line,x,baseline);ctx.fillText(line,x,baseline);
  });
}

export function drawWaypoints(ctx,map,regions,rect,occupied){
  const draw=map.theme==='galaxy'?star:ink;
  for(const region of regions){
    const p=map.toScreen(region.x,region.y);
    if(p.x<rect.left||p.x>rect.right||p.y<rect.top||p.y>rect.bottom)continue;
    ctx.save();ctx.textBaseline='middle';ctx.lineCap='round';ctx.lineJoin='round';
    draw(ctx,map,region,p,rect,occupied);ctx.restore();
  }
}
