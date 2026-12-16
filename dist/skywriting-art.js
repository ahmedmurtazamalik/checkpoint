import {ease} from './skywriting.js?v=3';

// Drawing coordinates are centered on the viewport. Each path starts where
// the previous pass ends, including the loose cable above the gamepad.
const gamepad = 'M0 -58 C36 -58 59 -71 86 -61 C113 -51 127 -10 135 40 C143 90 112 99 88 74 L56 40 Q50 34 38 34 H-38 Q-50 34 -56 40 L-88 74 C-112 99 -143 90 -135 40 C-127 -10 -113 -51 -86 -61 C-59 -71 -36 -58 0 -58';
const top = 'M-76 7 C-72 -44 -36 -101 0 -101 C36 -101 72 -44 76 7';
const bottom = 'C83 61 47 96 0 96 C-47 96 -83 61 -76 7';
const crack = 'M-76 7 L-57 -6 -38 12 -19 -7 0 12 19 -7 38 12 57 -6 76 7';
const planet = 'M-82 0 A82 82 0 1 1 82 0 A82 82 0 1 1 -82 0';
const ring = 'M-77 -30 A161 34 0 1 0 77 -30';
const tau = Math.PI * 2;
const mix = (a,b,t) => a + (b-a)*t;
const clamp = value => Math.max(0, Math.min(1, value));

function rotate(x, y, angle) {
  return {x: x*Math.cos(angle) - y*Math.sin(angle), y: x*Math.sin(angle) + y*Math.cos(angle)};
}

// Sample once by arc length. The cursor and the last puff share exactly
// the same position, even when frames arrive at irregular intervals.
function leg(path, start, end, type, tilt = 0) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  svg.setAttribute('d',path);
  const length = svg.getTotalLength();
  const steps = Math.ceil(length/1.5);
  const samples = Array.from({length: steps+1}, (_,i) => {
    const {x,y} = svg.getPointAtLength(length*i/steps);
    return rotate(x,y,tilt);
  });
  function at(u) {
    const k = u*steps, i = Math.min(steps-1, Math.floor(k));
    const a = samples[i], b = samples[i+1];
    return {x:mix(a.x,b.x,k-i), y:mix(a.y,b.y,k-i)};
  }
  return {samples, steps, length, at, start, end, type, speed:length/(end-start)};
}

function plan(drawing, home, tilt) {
  const {x,y} = home, pad = drawing === 'gamepad', orbit = drawing === 'orbit';
  const main = leg(pad ? gamepad : orbit ? planet : top+' '+bottom, 1.55, orbit ? 2.76 : 3.58, 'outline', tilt);
  const p = main.at(0);
  const entry = pad
    ? `M${x} ${y} C${x+8} ${y+118} -156 -68 -110 -111 C-76 -156 -174 -151 -119 -108 C-77 -75 -5 -142 0 -58`
    : `M${x} ${y} C${x+15} ${y+135} ${p.x-9} ${p.y+130} ${p.x} ${p.y}`;
  const legs = [leg(entry,.28,1.55,pad ? 'cable' : 'wake'),main];
  if (orbit) {
    legs.push(leg('M-82 0 C-82 -20 -57 -33 -77 -30',2.76,2.94,'lift',tilt));
    legs.push(leg(ring,2.94,3.97,'ring',tilt));
  }
  const last = legs.at(-1), from = last.at(1);
  const sweep = pad ? '127 -49 181 -142 80 -140' : orbit ? '27 -51 -22 -124 -107 -108' : '-69 -85 -141 -97 -128 -43';
  legs.push(leg(`M${from.x} ${from.y} C${sweep} S${x+5} ${y+146} ${x} ${y}`,last.end,4.78,'wake'));

  // Match speed across joins, slowing for tight turns. Both ends are at rest.
  for (const [i,pass] of legs.entries()) {
    const enter = Math.min(pass.speed, legs[i-1]?.speed ?? 0) / pass.speed;
    const leave = Math.min(pass.speed, legs[i+1]?.speed ?? 0) / pass.speed;
    pass.progress = t => {
      const u = clamp((t-pass.start)/(pass.end-pass.start));
      return u*u*(3-2*u) + u*(1-u)*(enter*(1-u) - leave*u);
    };
  }
  function position(t) {
    const pass = legs.find(item => t <= item.end) || legs.at(-1);
    return pass.at(pass.progress(t));
  }
  return {legs,position};
}

// Borrow points from the current map without moving the camera, selecting
// games, or modifying the map's own renderer. A cropped island can be absent.
function mapPoints(map, cx, cy, scale) {
  const points = [];
  let found = 0;
  function add(i, {x,y}) {
    if (x > 12 && y > 70 && x < map.width-12 && y < map.height-12) {
      points[i] = {x:(x-cx)/scale, y:(y-cy)/scale};
      found++;
    }
  }
  if (map.projectionMode === 'globe') {
    for (const marker of map.atlasGlobe.markers || []) {
      if (!points[marker.node.region] && marker.opacity > .6) add(marker.node.region,marker);
      if (found === 8) break;
    }
  } else {
    for (const region of map.regions || []) add(region.i,map.toScreen(region.x,region.y));
  }
  return points;
}

function puff(color) {
  const stamp = document.createElement('canvas');
  stamp.width = stamp.height = 64;
  const ctx = stamp.getContext('2d');
  const falloff = ctx.createRadialGradient(32,32,0,32,32,32);
  falloff.addColorStop(0,color);
  falloff.addColorStop(1,'transparent');
  ctx.fillStyle = falloff;
  ctx.fillRect(0,0,64,64);
  ctx.globalCompositeOperation = 'source-in';
  ctx.fillStyle = color;
  ctx.fillRect(0,0,64,64);
  return stamp;
}

export function createScene(ctx, {drawing, map, home, arrow, arrowWidth, width, height}) {
  const pad = drawing === 'gamepad', egg = drawing === 'egg';
  const tilt = drawing === 'orbit' ? -.32 : 0;
  const cx = width/2, cy = height*.53;
  const scale = Math.min(width/(egg ? 342 : 414), height/356, 2.7);
  const dpr = Math.min(devicePixelRatio, 2, Math.sqrt(3200000/(width*height)));
  ctx.canvas.width = Math.round(width*dpr);
  ctx.canvas.height = Math.round(height*dpr);
  ctx.lineCap = ctx.lineJoin = 'round';
  const origin = {x:(home.x-cx)/scale, y:(home.y-cy)/scale};
  const {legs,position} = plan(drawing,origin,tilt);
  const points = mapPoints(map,cx,cy,scale);
  const {bg, accent, clusters, text} = map.palette;
  const arrowColor = getComputedStyle(arrow).fill;
  const pointer = new Path2D(arrow.getAttribute('d'));
  const mist = puff(accent);
  const glint = new Path2D('M0 -1 Q.11 -.13 .86 0 Q.11 .13 0 1 Q-.11 .13 -.86 0 Q-.11 -.13 0 -1Z');

  function stroke(path, weight, color, opacity = 1) {
    ctx.save();
    ctx.globalAlpha *= clamp(opacity);
    ctx.lineWidth = weight;
    ctx.strokeStyle = color;
    ctx.stroke(typeof path === 'string' ? new Path2D(path) : path);
    ctx.restore();
  }
  function dot(x, y, r, color, pulse = 0) {
    if (!r) return;
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(x,y,r,0,tau);
    ctx.fill();
    if (r > 2) {
      ctx.fillStyle = '#ffffff8c';
      ctx.beginPath();
      ctx.arc(x-r*.22,y-r*.28,r*.28,0,tau);
      ctx.fill();
    }
    if (pulse > 0 && pulse < 1) {
      const ripple = new Path2D();
      ripple.arc(x,y,r+pulse*14,0,tau);
      stroke(ripple,1.6,color,1-pulse);
    }
  }
  function stars(t, y, radius, count) {
    for (let i=0; i<count; i++) {
      const u = clamp((t-4.84-.065*(i%4))/1.15);
      if (u === 0 || u === 1) continue;
      const angle = i*tau/count+.22;
      const r = radius*(1.07-.32*(1-u)**4+.082*Math.cos(i*16));
      const size = (4+3*(i%3))*Math.sin(Math.PI*u);
      ctx.save();
      ctx.translate(Math.cos(angle)*r, y+Math.sin(angle)*r*.77);
      ctx.scale(size,size);
      ctx.fillStyle = i%3 === 0 ? text : i%3 === 1 ? accent : clusters[2];
      ctx.fill(glint);
      ctx.restore();
    }
  }
  function smoke(pass,t) {
    if (t <= pass.start || pass.type === 'lift') return;
    const wake = pass.type === 'wake';
    const opacity = wake ? .7*(1-ease(t,pass.end-.18,pass.end+.18))
      : egg ? 1-ease(t,4.78,5.02) : pass.type === 'cable' ? .75 : 1;
    if (!opacity) return;
    const finish = pass.progress(t)*pass.steps;
    // Keep the cable just outside the hexagon when the arrow docks.
    const margin = pass.type === 'cable' ? (arrowWidth || 16) * 1.3 / scale : 0;
    const start = wake ? Math.floor(pass.progress(t-.32)*pass.steps)
      : Math.floor(ease(t,.32,.75)*margin*pass.steps/pass.length);
    const path = new Path2D();
    const lift = ease(t,5.52,7);
    ctx.save();
    ctx.globalAlpha *= opacity;
    const alpha = ctx.globalAlpha;
    for (let i=start; i<=Math.ceil(finish); i++) {
      const pt = i > finish ? pass.at(finish/pass.steps) : pass.samples[i];
      const age = t*1.8-i*.011;
      const spread = clamp((finish-i)/16)*clamp((i-start)/16);
      const x = pt.x + spread*(Math.sin(i*.08+age)+.56*Math.cos(i*.18-age));
      const y = pt.y + spread*(Math.cos(i*.058-age)+.53*Math.sin(i*.16+age));
      path.lineTo(x,y);
      if (i%2) continue;
      const r = 5+spread*(6+3.2*Math.sin(i*23.8)+lift*8);
      ctx.globalAlpha = alpha*(.16+.06*Math.cos(i*7.52))*(wake ? (i-start)/Math.max(1,finish-start) : 1);
      const drift = lift*(14+7*Math.sin(i*.04));
      ctx.drawImage(mist,x-r+spread*3*Math.sin(i*82+age),y-r+spread*3*Math.cos(i*37-age)-drift,r*2,r*2);
    }
    ctx.globalAlpha = alpha;
    stroke(path,5,accent,.13);
    stroke(path,3,accent,.74);
    stroke(path,1.35,text,.56);
    ctx.restore();
  }

  function controller(t) {
    const reveal = ease(t,3.52,4.25);
    stroke('M-83 -41H-67V-24H-50V-8H-67V9H-83V-8H-100V-24H-83Z',2.8,accent,reveal);
    stroke('M-17 6h9 M8 6h9',4,accent,reveal);
    const buttons = [[74,-39,2],[97,-16,0],[74,7,3],[51,-16,4]];
    buttons.forEach(([x,y,index],i) => {
      const time = t-4.76-i*.085, u = ease(time,0,.46);
      const rim = new Path2D();
      rim.arc(x,y,8.6,0,tau);
      stroke(rim,1.8,accent,reveal*.8);
      if (!u) return;
      const from = points[index] || {x:x*1.7, y:y*3};
      const arc = Math.sin(Math.PI*u);
      dot(mix(from.x,x,u)+arc*24,mix(from.y,y,u)+arc*(i%2 ? 42 : -42),
        7.7*u,clusters[index],ease(time,.46,.96));
    });
    stars(t,0,158,14);
  }

  function hatch(t) {
    const open = ease(t,4.78,5.2), flag = ease(t,4.92,5.48);
    const seam = ease(t,4.66,4.9);
    stroke('M-49 -59 Q0 -39 49 -59 M-56 -48 Q0 -28 56 -48',2.4,accent,ease(t,3.55,4.04)*(1-open));
    if (seam) {
      ctx.save();
      ctx.translate(64*open,-56*open);
      ctx.rotate(.56*open);
      stroke(top,3.3,accent,(1-open)*seam);
      stroke(crack,2.5,accent,(1-open)*seam);
      ctx.restore();
      stroke('M76 7 '+bottom,3.3,accent,seam);
      stroke(crack,2.8,accent,seam);
    }
    if (flag) {
      ctx.save();
      ctx.translate(-17,0);
      ctx.scale(1,flag+.17*Math.sin(Math.PI*flag));
      stroke('M0 -3V-94',3,text);
      dot(0,-96,4,clusters[2]);
      const wave = Math.sin(9*t)*5;
      ctx.fillStyle = accent;
      ctx.fill(new Path2D(`M3 -88 Q21 -97 40 -86 T79 ${-85+wave} L65 -68 L79 ${-48+wave} Q57 -37 40 -48 T3 -50Z`));
      stroke('M18 -71L26 -63L39 -78',4,bg);
      ctx.restore();
    }
    for (let i=-2; i<=2; i++) {
      const u = ease(t-.07*Math.abs(i),3.76,4.22);
      dot(i*25,39+4*Math.cos(i),4.6*u,clusters[i+2]);
    }
    stroke('M-52 65 Q0 87 52 65',2.7,accent,ease(t,4.08,4.46));
    stars(t,-42,111,13);
  }

  function orbit(t) {
    for (let i=0; i<7; i++) {
      const u = ease(t-i*.036,4.76,5.25);
      if (!u) continue;
      const a = tau*i/7-(t-5.56)*1.57+.22;
      const x = 161*Math.cos(a), y = 34*Math.sin(a);
      const dest = rotate(x,y,tilt);
      const from = points[i] || {x:180*Math.cos(a),y:130*Math.sin(a)};
      const travel = u*(1-ease(t,5.97,6.95));
      const hidden = y < 0 ? 1-ease(Math.abs(x),70,86) : 0;
      ctx.save();
      ctx.globalAlpha *= 1-hidden*travel;
      dot(mix(from.x,dest.x,travel),mix(from.y,dest.y,travel),(5+Math.sin(a)*1.8)*u,clusters[i]);
      ctx.restore();
    }
    stars(t,0,143,12);
  }

  function cursor(t, {flight,arrow:handoff}) {
    if (!handoff) return;
    const p = position(t), prev = position(t-.045), next = position(t+.045);
    const bearing = Math.atan2(next.x-prev.x,prev.y-next.y);
    const angle = t < .33 ? Math.PI*ease(t,.06,.33) : bearing*(1-ease(t,4.56,4.78));
    const size = mix(arrowWidth/12, Math.max(1.45,Math.min(2.5,scale*1.62)),flight)/scale;
    ctx.save();
    ctx.globalAlpha = handoff;
    ctx.translate(p.x,p.y);
    ctx.rotate(angle);
    ctx.scale(size,size);
    ctx.translate(-16,-17.5);
    ctx.fillStyle = arrowColor;
    ctx.fill(pointer);
    stroke(pointer,.5,arrowColor);
    if (flight) {
      stroke(pointer,1.5,bg,.9*flight);
      ctx.globalAlpha *= flight;
      ctx.fillStyle = accent;
      ctx.fill(pointer);
      stroke(pointer,.55,text);
    }
    ctx.restore();
  }

  return (t, state) => {
    ctx.setTransform(1,0,0,1,0,0);
    ctx.clearRect(0,0,ctx.canvas.width,ctx.canvas.height);
    ctx.setTransform(dpr*scale,0,0,dpr*scale,dpr*cx,dpr*cy);
    ctx.save();
    for (const pass of legs) smoke(pass,t);
    if (pad) controller(t);
    else if (egg) hatch(t);
    else orbit(t);
    ctx.restore();
    cursor(t,state);
  };
}
