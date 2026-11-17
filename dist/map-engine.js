const TAU = Math.PI * 2;
const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));
const lerp = (a, b, t) => a + (b - a) * t;
const hash = (str) => { let h = 2166136261; for (let i = 0; i < String(str).length; i++) h = Math.imul(h ^ String(str).charCodeAt(i), 16777619); return (h >>> 0) / 4294967296; };
const escapeHTML = (s) => String(s).replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const REGION_NAMES = ['ACTION & COMBAT', 'ROLE-PLAYING', 'STRATEGY', 'WORLDS TO EXPLORE', 'SIMULATION', 'RACING & SPORTS', 'PUZZLES & PLAY', 'SHADOWS & SURVIVAL'];

export function gameRegion(game) {
  const t = (game.tags || []).join(' ').toLowerCase();
  if (/horror|survival horror|psychological horror/.test(t)) return 7;
  if (/racing|sports|football|basketball/.test(t)) return 5;
  if (/strategy|tactical|turn-based|4x|tower defense|rts/.test(t)) return 2;
  if (/simulation|farming|city builder|management|automation/.test(t)) return 4;
  if (/rpg|role-playing|souls-like|jrpg/.test(t)) return 1;
  if (/metroidvania|exploration|adventure|open world/.test(t)) return 3;
  if (/puzzle|casual|hidden object|relaxing/.test(t)) return 6;
  return 0;
}

export class GameMap {
  constructor(canvas, {onSelect, onHover, onCamera} = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d', {alpha: false});
    this.onSelect = onSelect;
    this.onCamera = onCamera;
    this.onHover = onHover;
    this.games = []; this.nodes = []; this.nodeById = new Map(); this.regions = [];
    this.camera = {x: 1300, y: 900, zoom: .45}; this.targetCamera = {...this.camera};
    this.palette = {}; this.selectedId = null; this.recommendationIds = [];
    this.pointer = null; this.dragging = false; this.moved = false; this.hovered = null;
    this.needsDraw = true; this.animationStart = 0; this.reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
    this.tooltip = document.createElement('div'); this.tooltip.className = 'map-tooltip'; this.tooltip.setAttribute('role', 'tooltip'); this.tooltip.hidden = true;
    canvas.parentElement.appendChild(this.tooltip);
    this.onResize = () => this.resize(); this.resizeObserver = new ResizeObserver(this.onResize); this.resizeObserver.observe(canvas.parentElement);
    this.installEvents(); this.updateTheme(); this.resize(); this.frame = requestAnimationFrame((t) => this.tick(t));
  }
  resize() {
    const rect = this.canvas.parentElement.getBoundingClientRect();
    this.width = rect.width; this.height = rect.height; this.dpr = Math.min(devicePixelRatio || 1, 2);
    this.canvas.width = Math.round(this.width * this.dpr); this.canvas.height = Math.round(this.height * this.dpr);
    this.canvas.style.width = `${this.width}px`; this.canvas.style.height = `${this.height}px`;
    this.needsDraw = true;
  }
  updateTheme() {
    const s = getComputedStyle(document.body);
    const get = (key, fallback) => s.getPropertyValue(key).trim() || fallback;
    this.palette = {
      bg: get('--map-bg', '#f4f3ec'), land: get('--map-land', '#e9ede3'), contour: get('--map-contour', '#d2d9ca'),
      grid: get('--map-grid', '#dce1d7'), text: get('--map-text', '#273d34'), muted: get('--map-muted', '#7e8b7c'),
      accent: get('--map-accent', '#33795b'), selection: get('--map-selection', '#244f3c'), link: get('--map-link', '#709c7e'),
      clusters: Array.from({length: 8}, (_, i) => get(`--map-cluster-${i}`, ['#c27157','#796297','#c39a3e','#459175','#71959a','#8b9781','#b17d9d','#71816c'][i])),
    };
    this.theme = document.body.dataset.theme || 'atlas'; this.needsDraw = true;
  }
  setData(games, layout) {
    this.games = games;
    const positions = layout?.positions || layout || {};
    this.nodes = games.map((g) => {
      const p = positions[g.id];
      // Deterministic fallback uses weighted genre anchors until the worker's data-derived layout arrives.
      const region = gameRegion(g), angle = region / 8 * TAU;
      const x = p?.[0] ?? 1300 + Math.cos(angle) * 650 + (hash(g.id) - .5) * 350;
      const y = p?.[1] ?? 900 + Math.sin(angle) * 500 + (hash(g.name) - .5) * 300;
      return {game:g, id:g.id, x, y, fromX:x, fromY:y, targetX:x, targetY:y, region, visible:true, popularity:g.popularity || 0};
    });
    this.nodeById = new Map(this.nodes.map(n => [n.id,n]));
    this.semanticRegions=layout?.regions || null;
    this.rebuildRegions(); this.resetView(false); this.needsDraw = true;
  }
  setPositions(layout) {
    const positions = layout?.positions || layout;
    this.semanticRegions=layout?.regions || null;
    for (const n of this.nodes) { const p = positions[n.id]; if (!p || !Number.isFinite(p[0]) || !Number.isFinite(p[1])) continue; n.fromX=n.x; n.fromY=n.y; n.targetX=p[0]; n.targetY=p[1]; }
    this.animationStart = performance.now(); this.animationDuration = this.reducedMotion ? 1 : 1100;
    this.layoutAnimating = true; this.tooltip.hidden=true; this.needsDraw = true;
  }
  rebuildRegions() {
    this.regions = REGION_NAMES.map((label, i) => {
      const group=this.nodes.filter(n=>n.region===i && n.visible);
      if(!group.length) return null;
      const sx=group.map(n=>n.x).sort((a,b)=>a-b), sy=group.map(n=>n.y).sort((a,b)=>a-b);
      return {label, i, x:sx[Math.floor(sx.length*.5)], y:sy[Math.floor(sy.length*.5)], rx:clamp((sx[Math.floor(sx.length*.85)]-sx[Math.floor(sx.length*.15)])*.66,110,550), ry:clamp((sy[Math.floor(sy.length*.85)]-sy[Math.floor(sy.length*.15)])*.7,100,440), count:group.length};
    }).filter(Boolean);
    this.terrainRegions=(this.semanticRegions || []).map((r,i)=>{
      const near=this.nodes.filter(n=>n.visible).sort((a,b)=>Math.hypot(a.x-r.x,a.y-r.y)-Math.hypot(b.x-r.x,b.y-r.y)).slice(0,Math.min(180,r.count || 120));
      if(!near.length)return null;
      const dx=near.map(n=>Math.abs(n.x-r.x)).sort((a,b)=>a-b),dy=near.map(n=>Math.abs(n.y-r.y)).sort((a,b)=>a-b);
      return {...r,i,rx:clamp(dx[Math.floor(dx.length*.85)]*1.5,65,360),ry:clamp(dy[Math.floor(dy.length*.85)]*1.5,60,300)};
    }).filter(Boolean);
  }
  setFilter(predicate) { for (const n of this.nodes) n.visible=predicate(n.game); this.rebuildRegions(); this.hovered=null; this.tooltip.hidden=true; this.needsDraw=true; }
  setSelection(game, recommendations=[]) { this.selectedId=game?.id || null; this.recommendationIds=recommendations.map(r=>r.game?.id || r.id); this.needsDraw=true; }
  setPopularityWeight(weight) { this.popularityWeight=weight; this.needsDraw=true; }
  availableRect() {
    const mobile = this.width < 1000;
    return mobile ? {left:30,top:170,right:this.width-30,bottom:this.height-315} : {left:document.getElementById('refine-panel')?.classList.contains('is-open') ? 320 : 70, top:130,right:this.width-365,bottom:this.height-100};
  }
  resetView(animate=true) {
    if(!this.nodes.length) return;
    const rect=this.availableRect(); const xs=this.nodes.map(n=>n.targetX),ys=this.nodes.map(n=>n.targetY);
    const minX=Math.min(...xs)-90,maxX=Math.max(...xs)+90,minY=Math.min(...ys)-100,maxY=Math.max(...ys)+100;
    const aw=Math.max(rect.right-rect.left,280),ah=Math.max(rect.bottom-rect.top,300);
    const z=clamp(Math.min(aw/(maxX-minX),ah/(maxY-minY))*.94,.16,.85);
    const centerX=(rect.left+rect.right)/2, centerY=(rect.top+rect.bottom)/2;
    this.targetCamera={x:(minX+maxX)/2-(centerX-this.width/2)/z,y:(minY+maxY)/2-(centerY-this.height/2)/z,zoom:z};
    if(!animate) this.camera={...this.targetCamera}; this.needsDraw=true;
  }
  focusGame(id, zoom) {
    const node=this.nodeById.get(id); if(!node) return;
    const rect=this.availableRect(); const z=zoom ?? Math.max(this.camera.zoom, .8);
    this.targetCamera={x:node.targetX-((rect.left+rect.right)/2-this.width/2)/z,y:node.targetY-((rect.top+rect.bottom)/2-this.height/2)/z,zoom:z}; this.needsDraw=true;
  }
  zoom(factor) { this.targetCamera.zoom=clamp(this.targetCamera.zoom*factor,.13,5); this.needsDraw=true; }
  toScreen(x,y) {return {x:(x-this.camera.x)*this.camera.zoom+this.width/2,y:(y-this.camera.y)*this.camera.zoom+this.height/2};}
  toWorld(x,y) {return {x:(x-this.width/2)/this.camera.zoom+this.camera.x,y:(y-this.height/2)/this.camera.zoom+this.camera.y};}
  installEvents() {
    const c=this.canvas;
    c.addEventListener('pointerdown',e=>{this.dragging=true;this.moved=false;this.pointer={x:e.clientX,y:e.clientY};c.setPointerCapture(e.pointerId);c.style.cursor='grabbing';this.tooltip.hidden=true;});
    c.addEventListener('pointermove',e=>{
      const rect=c.getBoundingClientRect(),x=e.clientX-rect.left,y=e.clientY-rect.top;
      if(this.dragging && this.pointer){const dx=e.clientX-this.pointer.x,dy=e.clientY-this.pointer.y;if(Math.abs(dx)+Math.abs(dy)>2)this.moved=true;this.targetCamera.x-=dx/this.camera.zoom;this.targetCamera.y-=dy/this.camera.zoom;this.camera.x=this.targetCamera.x;this.camera.y=this.targetCamera.y;this.pointer={x:e.clientX,y:e.clientY};this.needsDraw=true;return;}
      this.updateHover(x,y);
    });
    c.addEventListener('pointerup',e=>{const wasMoved=this.moved;this.dragging=false;this.pointer=null;c.style.cursor='grab';if(!wasMoved){const r=c.getBoundingClientRect();const n=this.hitTest(e.clientX-r.left,e.clientY-r.top);if(n)this.onSelect?.(n.game);}});
    c.addEventListener('pointercancel',()=>{this.dragging=false;this.pointer=null;c.style.cursor='grab';});
    c.addEventListener('pointerleave',()=>{this.hovered=null;this.tooltip.hidden=true;this.needsDraw=true;});
    c.addEventListener('wheel',e=>{e.preventDefault();const r=c.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,w=this.toWorld(x,y);const z=clamp(this.targetCamera.zoom*Math.exp(-e.deltaY*.0013),.13,5);this.targetCamera={x:w.x-(x-this.width/2)/z,y:w.y-(y-this.height/2)/z,zoom:z};this.needsDraw=true;},{passive:false});
    c.addEventListener('keydown',e=>{const step=90/this.camera.zoom;if(e.key==='ArrowLeft')this.targetCamera.x-=step;else if(e.key==='ArrowRight')this.targetCamera.x+=step;else if(e.key==='ArrowUp')this.targetCamera.y-=step;else if(e.key==='ArrowDown')this.targetCamera.y+=step;else if(e.key==='+'||e.key==='=')this.zoom(1.3);else if(e.key==='-')this.zoom(1/1.3);else if(e.key==='Home')this.resetView();else return;e.preventDefault();this.needsDraw=true;});
  }
  hitTest(x,y) {
    let best=null,bestDistance=Infinity;
    for(const n of this.nodes){if(!n.visible)continue;const p=this.toScreen(n.x,n.y),d=Math.hypot(p.x-x,p.y-y);const radius=n.id===this.selectedId?20:Math.max(7,3+n.popularity*9);if(d<radius&&d<bestDistance){best=n;bestDistance=d;}}
    return best;
  }
  updateHover(x,y) {
    const n=this.hitTest(x,y);
    if(n?.id!==this.hovered?.id){this.hovered=n;this.needsDraw=true;this.onHover?.(n?.game || null);}
    if(!n){this.tooltip.hidden=true;this.canvas.style.cursor='grab';return;}
    this.canvas.style.cursor='pointer';this.tooltip.hidden=false;
    this.tooltip.innerHTML=`<strong>${escapeHTML(n.game.name)}</strong><span>${n.game.year || 'Year unavailable'} · ${n.game.rating == null?'Unrated':Math.round(n.game.rating)+'% positive'}</span>`;
    this.tooltip.style.left=`${clamp(x+15,10,this.width-240)}px`;this.tooltip.style.top=`${clamp(y-63,82,this.height-90)}px`;
  }
  tick(t) {
    let moving=false;
    for(const k of ['x','y','zoom']){const diff=this.targetCamera[k]-this.camera[k];if(Math.abs(diff)>(k==='zoom' ? .0001 : .05)){this.camera[k]=lerp(this.camera[k],this.targetCamera[k],this.reducedMotion ? 1 : .13);moving=true;}else this.camera[k]=this.targetCamera[k];}
    if(this.layoutAnimating){const raw=clamp((t-this.animationStart)/this.animationDuration,0,1),p=1-Math.pow(1-raw,3);for(const n of this.nodes){n.x=lerp(n.fromX,n.targetX,p);n.y=lerp(n.fromY,n.targetY,p);}moving=true;if(raw===1){this.layoutAnimating=false;this.rebuildRegions();}}
    const pulse=!this.reducedMotion && this.selectedId && t-(this.lastDraw||0)>55;
    if(this.needsDraw||moving||pulse){this.draw(t);this.lastDraw=t;this.needsDraw=false;}
    this.frame=requestAnimationFrame(v=>this.tick(v));
  }
  drawGrid(ctx) {
    const p=this.palette,z=this.camera.zoom;ctx.strokeStyle=p.grid;ctx.globalAlpha=this.theme==='night-city'?.28:.55;ctx.lineWidth=.65;
    const spacing=this.theme==='night-city'?150:this.theme==='wasteland'?175:200;
    const tl=this.toWorld(0,0),br=this.toWorld(this.width,this.height);
    for(let x=Math.floor(tl.x/spacing)*spacing;x<br.x;x+=spacing){const px=this.toScreen(x,0).x;ctx.beginPath();ctx.moveTo(px,0);ctx.lineTo(px,this.height);ctx.stroke();}
    for(let y=Math.floor(tl.y/spacing)*spacing;y<br.y;y+=spacing){const py=this.toScreen(0,y).y;ctx.beginPath();ctx.moveTo(0,py);ctx.lineTo(this.width,py);ctx.stroke();}
    if(this.theme==='wasteland'){
      ctx.strokeStyle=p.accent;ctx.globalAlpha=.22;
      for(let x=Math.floor(tl.x/(spacing*2))*spacing*2;x<br.x;x+=spacing*2)for(let y=Math.floor(tl.y/(spacing*2))*spacing*2;y<br.y;y+=spacing*2){const pt=this.toScreen(x,y);ctx.beginPath();ctx.moveTo(pt.x-3,pt.y);ctx.lineTo(pt.x+3,pt.y);ctx.moveTo(pt.x,pt.y-3);ctx.lineTo(pt.x,pt.y+3);ctx.stroke();}
    }
    ctx.globalAlpha=1;
  }
  drawTerrain(ctx) {
    const {palette:p}=this;
    for(const r of (this.terrainRegions?.length?this.terrainRegions:this.regions)){
      const center=this.toScreen(r.x,r.y),rx=r.rx*this.camera.zoom,ry=r.ry*this.camera.zoom;
      if(rx<20)continue;
      for(let layer=4;layer>=0;layer--){const factor=.58+layer*.22;
        ctx.beginPath();
        const count=72;
        for(let i=0;i<=count;i++){
          const a=(i%count)/count*TAU;const noise=1+Math.sin(a*3+r.i*.81)*.12+Math.cos(a*5+r.i*1.3)*.06+Math.sin(a*7+layer*.15)*.025;
          let x=center.x+Math.cos(a)*rx*factor*noise,y=center.y+Math.sin(a)*ry*factor*noise;
          if(this.theme==='night-city'){x=Math.round(x/8)*8;y=Math.round(y/8)*8;}
          if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);
        }
        ctx.closePath();
        if(layer===4){ctx.globalAlpha=this.theme==='night-city'?.2:.3;ctx.fillStyle=p.land;ctx.fill();}
        ctx.globalAlpha=this.theme==='night-city'?.22:.38;ctx.strokeStyle=p.contour;ctx.lineWidth=layer===4?1:.65;ctx.stroke();
      }
    }
    ctx.globalAlpha=1;
  }
  draw(t) {
    const ctx=this.ctx,p=this.palette;ctx.setTransform(this.dpr,0,0,this.dpr,0,0);ctx.fillStyle=p.bg;ctx.fillRect(0,0,this.width,this.height);
    document.body.classList.toggle('is-exploring',this.camera.zoom>.58);
    this.drawGrid(ctx);this.drawTerrain(ctx);
    // Original cartographic ornaments distinguish each theme without game UI assets.
    const compassX=this.width<1000?this.width-55:this.width-385,compassY=this.width<1000?this.height-340:this.height-105;
    if(this.theme==='frontier'){
      ctx.save();ctx.translate(compassX,compassY);ctx.strokeStyle=p.accent;ctx.fillStyle=p.accent;ctx.globalAlpha=.35;ctx.lineWidth=.7;
      ctx.beginPath();ctx.arc(0,0,20,0,TAU);ctx.stroke();ctx.beginPath();ctx.arc(0,0,25,0,TAU);ctx.stroke();
      for(let i=0;i<8;i++){const a=i*TAU/8,outer=i%2?15:30;ctx.beginPath();ctx.moveTo(Math.cos(a)*outer,Math.sin(a)*outer);ctx.lineTo(Math.cos(a+.24)*5,Math.sin(a+.24)*5);ctx.lineTo(0,0);ctx.closePath();i%2?ctx.stroke():ctx.fill();}
      ctx.font='10px Georgia,serif';ctx.textAlign='center';ctx.fillText('N',0,-36);ctx.restore();
    }
    if(this.theme==='night-city'){
      ctx.strokeStyle=p.accent;ctx.globalAlpha=.35;ctx.lineWidth=1;const x=compassX-22,y=compassY-20;
      ctx.beginPath();ctx.moveTo(x,y+12);ctx.lineTo(x,y);ctx.lineTo(x+12,y);ctx.moveTo(x+44,y+28);ctx.lineTo(x+44,y+40);ctx.lineTo(x+32,y+40);ctx.stroke();ctx.font='9px monospace';ctx.fillStyle=p.accent;ctx.textAlign='center';ctx.fillText('GRID',x+22,y+17);ctx.fillText(String(Math.round(this.camera.zoom*100)).padStart(3,'0'),x+22,y+30);ctx.globalAlpha=1;
    }
    if(this.theme==='wasteland'){
      ctx.save();ctx.translate(compassX,compassY);ctx.strokeStyle=p.accent;ctx.fillStyle=p.accent;ctx.globalAlpha=.5;ctx.lineWidth=.8;
      for(const radius of [13,26]){ctx.beginPath();ctx.arc(0,0,radius,0,TAU);ctx.stroke();}
      ctx.beginPath();ctx.moveTo(-33,0);ctx.lineTo(33,0);ctx.moveTo(0,-33);ctx.lineTo(0,33);ctx.stroke();
      ctx.beginPath();ctx.moveTo(0,-22);ctx.lineTo(-5,-10);ctx.lineTo(5,-10);ctx.closePath();ctx.fill();
      ctx.font='9px monospace';ctx.textAlign='center';ctx.fillText('N',0,-39);ctx.fillText('SIGNAL LOCK',0,46);ctx.restore();
    }
    // Faint cartographic flourishes are decorative, never used to calculate similarity.
    ctx.fillStyle=p.muted;ctx.globalAlpha=.16;ctx.font='11px monospace';ctx.textAlign='left';
    const w=this.toWorld(35,this.height-30);ctx.fillText(`${Math.abs(Math.round(w.x/10))}° E  /  ${Math.abs(Math.round(w.y/10))}° N`,35,this.height-30);ctx.globalAlpha=1;
    const selected=this.nodeById.get(this.selectedId),activeIds=new Set(this.recommendationIds.slice(0,8));
    if(selected&&selected.visible){const a=this.toScreen(selected.x,selected.y);
      for(let i=0;i<Math.min(this.recommendationIds.length,6);i++){const n=this.nodeById.get(this.recommendationIds[i]);if(!n?.visible)continue;const b=this.toScreen(n.x,n.y);ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.quadraticCurveTo((a.x+b.x)/2+(b.y-a.y)*.1,(a.y+b.y)/2-(b.x-a.x)*.1,b.x,b.y);ctx.strokeStyle=p.link;ctx.lineWidth=1;ctx.globalAlpha=.24;ctx.setLineDash([3,5]);ctx.stroke();ctx.setLineDash([]);}
    }
    ctx.globalAlpha=1;
    const labelCandidates=[];
    for(const n of this.nodes){if(!n.visible)continue;const pt=this.toScreen(n.x,n.y);if(pt.x<-100||pt.x>this.width+100||pt.y<50||pt.y>this.height+20)continue;
      const active=activeIds.has(n.id),sel=n.id===this.selectedId,hover=n.id===this.hovered?.id;
      const prominence=.35+(this.popularityWeight??.58)*1.1;
      const size=clamp((.65+Math.pow(n.popularity,.8)*1.7*prominence)*Math.sqrt(this.camera.zoom+.12),.65,4.5)+(sel?1.8:active?.7:0);
      ctx.globalAlpha=selected&&!active&&!sel ? .58 : .9;
      ctx.fillStyle=sel?p.selection:p.clusters[n.region];
      if(active){ctx.globalAlpha=.95;ctx.strokeStyle=p.clusters[n.region];ctx.lineWidth=1;ctx.beginPath();ctx.arc(pt.x,pt.y,size+3,0,TAU);ctx.stroke();}
      if(this.theme==='night-city'||this.theme==='wasteland')ctx.fillRect(pt.x-size*.7,pt.y-size*.7,size*1.4,size*1.4);else{ctx.beginPath();ctx.arc(pt.x,pt.y,size,0,TAU);ctx.fill();}
      if(sel){ctx.globalAlpha=1;ctx.strokeStyle=p.selection;ctx.lineWidth=1.5;ctx.beginPath();ctx.arc(pt.x,pt.y,size+6,0,TAU);ctx.stroke();
        if(!this.reducedMotion){const wave=(t%2600)/2600;ctx.globalAlpha=(1-wave)*.25;ctx.lineWidth=1;ctx.beginPath();ctx.arc(pt.x,pt.y,size+8+wave*23,0,TAU);ctx.stroke();}
      }
      if(sel||hover||active||n.popularity>Math.max(.42,.92-(this.popularityWeight??.58)*.1-this.camera.zoom*.3))labelCandidates.push({node:n,pt,priority:(sel?10:hover?9:active?5:0)+n.popularity});
    }
    ctx.globalAlpha=1;
    // Labels declutter in screen space; recognizable landmarks appear before smaller titles.
    const occupied=[];
    ctx.textAlign='center';ctx.textBaseline='middle';
    if(!this.layoutAnimating){for(const r of (this.semanticRegions?.length?this.semanticRegions:this.regions)){const pt=this.toScreen(r.x,r.y-(r.ry || 35)*.8);if(pt.x<70||pt.x>this.width-50||pt.y<110||pt.y>this.height-90)continue;ctx.font=this.theme==='frontier'?'600 12px Georgia,serif':'500 10px "DM Sans",sans-serif';ctx.letterSpacing='1.5px';ctx.fillStyle=p.muted;ctx.globalAlpha=.75;const width=ctx.measureText(r.label).width+12;const bounds={x:pt.x-width/2,y:pt.y-10,w:width,h:20};if(occupied.some(o=>bounds.x<o.x+o.w+6&&bounds.x+bounds.w>o.x-6&&bounds.y<o.y+o.h+6&&bounds.y+bounds.h>o.y-6))continue;ctx.fillText(r.label,pt.x,pt.y);occupied.push(bounds);}ctx.letterSpacing='0px';}
    ctx.globalAlpha=1;
    labelCandidates.sort((a,b)=>b.priority-a.priority);
    let shown=0;
    for(const l of labelCandidates){if(shown>65)break;const {node:n,pt}=l;const selected=n.id===this.selectedId,active=activeIds.has(n.id),label=n.game.name.length>32?n.game.name.slice(0,30)+'…':n.game.name;
      ctx.font=`${selected?'600':'500'} ${selected?13:11}px ${this.theme==='wasteland'?'monospace':'"DM Sans",sans-serif'}`;
      const width=ctx.measureText(label).width+14,height=selected?25:20;let x=pt.x-width/2,y=pt.y+9;
      if(y<85||y+height>this.height-40)continue;
      const rect={x,y,w:width,h:height};if(!selected&&occupied.some(o=>rect.x<o.x+o.w+5&&rect.x+rect.w>o.x-5&&rect.y<o.y+o.h+4&&rect.y+rect.h>o.y-4))continue;
      occupied.push(rect);shown++;
      ctx.globalAlpha=selected?1:active?.96:.8;ctx.fillStyle=selected?p.selection:p.bg;
      ctx.beginPath();ctx.roundRect(x,y,width,height,selected?5:3);ctx.fill();
      ctx.fillStyle=selected?p.bg:p.text;ctx.fillText(label,pt.x,y+height/2+.5);
    }
    ctx.globalAlpha=1;
    this.onCamera?.(this.camera);
  }
  destroy(){cancelAnimationFrame(this.frame);this.resizeObserver.disconnect();this.tooltip.remove();}
}
