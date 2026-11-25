import {GPUPoints} from './gpu-points.js?v=4';
import {SpatialIndex, viewportBounds, worldToScreen, screenToWorld, pointRadius, pointRadiusBounds} from './spatial-index.js?v=4';
import {findCategoryAnchors} from './category-anchors.js?v=1';
import {ThemeCartography,CARTOGRAPHIC_THEMES,drawThemeLabelPlate} from './theme-cartography.js?v=8';
import {ClassicCartography,CLASSIC_THEMES,drawClassicLabelPlate} from './classic-cartography.js?v=3';
import {ThemeIcons,placeThemeIcons} from './theme-icons.js?v=3';
const TAU = Math.PI * 2;
const MIN_ZOOM = .005, MAX_ZOOM = 256;
const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));
const lerp = (a, b, t) => a + (b - a) * t;
const hash = (str) => { let h = 2166136261; for (let i = 0; i < String(str).length; i++) h = Math.imul(h ^ String(str).charCodeAt(i), 16777619); return (h >>> 0) / 4294967296; };
const escapeHTML = (s) => String(s).replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const MAP_CATEGORIES = Object.freeze(['Action & Combat', 'Role-Playing', 'Strategy', 'Worlds to Explore', 'Simulation', 'Racing & Sports', 'Puzzles & Play', 'Shadows & Survival']);

export function gameRegion(game) {
  if(Number.isInteger(game.region)&&game.region>=0&&game.region<8)return game.region;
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
    this.ctx = canvas.getContext('2d', {alpha: true});
    this.terrainCanvas=document.createElement('canvas');this.gpuCanvas=document.createElement('canvas');
    for(const layer of [this.terrainCanvas,this.gpuCanvas]){layer.setAttribute('aria-hidden','true');Object.assign(layer.style,{position:'absolute',inset:'0',width:'100%',height:'100%',pointerEvents:'none'});canvas.parentElement.insertBefore(layer,canvas);}
    this.terrainCtx=this.terrainCanvas.getContext('2d',{alpha:false});
    this.gpu=new GPUPoints(this.gpuCanvas,{onAvailability:()=>{this.needsDraw=true;}});
    this.cartography=new ThemeCartography({redraw:()=>{this.needsDraw=true;}});
    this.classicCartography=new ClassicCartography({redraw:()=>{this.needsDraw=true;}});
    this.themeIcons=new ThemeIcons({redraw:()=>{this.needsDraw=true;}});
    this.spatialIndex=new SpatialIndex();this.layoutProgress=1;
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
    this.onFontsChanged=()=>this.updateTheme();
    document.fonts?.addEventListener?.('loadingdone',this.onFontsChanged);
    document.addEventListener('checkpoint:fonts-loaded',this.onFontsChanged);
    this.installEvents(); this.updateTheme(); this.resize(); this.frame = requestAnimationFrame((t) => this.tick(t));
  }
  resize() {
    const rect = this.canvas.parentElement.getBoundingClientRect();
    this.width = rect.width; this.height = rect.height; this.dpr = Math.min(devicePixelRatio || 1, 3,Math.sqrt(16000000/Math.max(1,this.width*this.height)));
    for(const layer of [this.canvas,this.terrainCanvas,this.gpuCanvas]){layer.width=Math.round(this.width*this.dpr);layer.height=Math.round(this.height*this.dpr);}
    this.canvas.style.width = `${this.width}px`; this.canvas.style.height = `${this.height}px`;
    this.needsDraw = true;
  }
  updateTheme() {
    const s = getComputedStyle(document.body);
    const get = (key, fallback) => s.getPropertyValue(key).trim() || fallback;
    this.palette = {
      bg: get('--map-bg', '#0c0f14'), land: get('--map-land', '#19212a'), contour: get('--map-contour', '#4c6173'),
      grid: get('--map-grid', '#344151'), text: get('--map-text', '#edf0f7'), muted: get('--map-muted', '#a1adbd'),
      accent: get('--map-accent', '#93e4c1'), selection: get('--map-selection', '#b3f5d7'), link: get('--map-link', '#79cdb7'),
      clusters: Array.from({length: 8}, (_, i) => get(`--map-cluster-${i}`, ['#c27157','#796297','#c39a3e','#459175','#71959a','#8b9781','#b17d9d','#71816c'][i])),
    };
    this.fontUI=get('--font-ui','system-ui,sans-serif');this.fontDisplay=get('--font-display',this.fontUI);
    this.theme = document.body.dataset.theme || 'atlas';this.cartography?.setTheme(this.theme);this.classicCartography?.setTheme(this.theme);this.themeIcons?.setTheme(this.theme); this.needsDraw = true;
  }
  setData(games, layout) {
    this.games = games;this.layoutAnimating=false;this.layoutProgress=1;this.hovered=null;
    const positions = layout?.positions || layout || {};
    this.nodes = games.map((g,index) => {
      const p = positions[g.id];
      // Deterministic fallback uses weighted genre anchors until the worker's data-derived layout arrives.
      const region = gameRegion(g), angle = region / 8 * TAU;
      const x = p?.[0] ?? 1300 + Math.cos(angle) * 650 + (hash(g.id) - .5) * 350;
      const y = p?.[1] ?? 900 + Math.sin(angle) * 500 + (hash(g.name) - .5) * 300;
      return {index, game:g, id:g.id, x, y, fromX:x, fromY:y, targetX:x, targetY:y, region, visible:true, popularity:g.popularity || 0};
    });
    this.nodeById = new Map(this.nodes.map(n => [n.id,n]));
    this.cartography?.setBaseline(this.nodes);
    this.classicCartography?.setBaseline(this.nodes);
    this.semanticRegions=(layout?.regions || []).map(r=>({...r}));
    this.spatialIndex.rebuild(this.nodes);this.captureSemanticMembers();this.gpu.setNodes(this.nodes);this.syncPointStates();
    this.rebuildRegions(); this.resetView(false); this.needsDraw = true;
  }
  setPositions(layout) {
    const positions = layout?.positions || layout,coordinates=layout?.coordinates;
    if(coordinates&&coordinates.length!==this.nodes.length*2)return;
    if(layout?.regions&&!this.semanticRegions?.length){this.semanticRegions=layout.regions.map(r=>({...r}));this.captureSemanticMembers();}
    for (const n of this.nodes) { const p = coordinates?coordinates.subarray(n.index*2,n.index*2+2):positions[n.id],current=this.nodePosition(n);n.x=current.x;n.y=current.y;n.fromX=current.x;n.fromY=current.y;n.targetX=p&&Number.isFinite(p[0])?p[0]:current.x;n.targetY=p&&Number.isFinite(p[1])?p[1]:current.y; }
    this.updateSemanticCenters();
    this.animationStart = performance.now(); this.animationDuration = this.reducedMotion ? 1 : 1100;
    this.layoutAnimating = true;this.layoutProgress=0;this.gpu.updateNodes(this.nodes); this.tooltip.hidden=true; this.needsDraw = true;
  }
  nearestRegionNodes(r) {
    const count=Math.min(180,r.count || 120);let candidates=[];
    for(let radius=96;radius<=8192;radius*=2){candidates=this.spatialIndex.queryRect({minX:r.x-radius,minY:r.y-radius,maxX:r.x+radius,maxY:r.y+radius});if(candidates.length>=count)break;}
    return candidates.map(i=>this.nodes[i]).sort((a,b)=>((a.x-r.x)**2+(a.y-r.y)**2)-((b.x-r.x)**2+(b.y-r.y)**2)).slice(0,count);
  }
  captureSemanticMembers(){
    for(const region of this.semanticRegions || []){
      region.memberIndices=this.nearestRegionNodes(region).map(n=>n.index);
      const members=region.memberIndices.map(i=>this.nodes[i]);
      region.offsetX=members.length?region.x-members.reduce((sum,n)=>sum+n.x,0)/members.length:0;
      region.offsetY=members.length?region.y-members.reduce((sum,n)=>sum+n.y,0)/members.length:0;
    }
  }
  updateSemanticCenters(){
    for(const region of this.semanticRegions || []){
      const members=(region.memberIndices || []).map(i=>this.nodes[i]).filter(Boolean);if(!members.length)continue;
      region.x=members.reduce((sum,n)=>sum+n.targetX,0)/members.length+(region.offsetX || 0);
      region.y=members.reduce((sum,n)=>sum+n.targetY,0)/members.length+(region.offsetY || 0);
    }
  }
  rebuildRegions() {
    const anchors=new Map(findCategoryAnchors(this.nodes).map(anchor=>[anchor.i,anchor]));
    this.regions = MAP_CATEGORIES.map((label, i) => {
      const group=this.nodes.filter(n=>n.region===i && n.visible);
      const anchor=anchors.get(i);if(!group.length||!anchor) return null;
      const stride=Math.max(1,Math.ceil(group.length/1200)),sample=group.filter((_,index)=>index%stride===0);
      const sx=sample.map(n=>n.x).sort((a,b)=>a-b), sy=sample.map(n=>n.y).sort((a,b)=>a-b);
      return {label, i, category:true, anchorIndex:anchor.anchorIndex, purity:anchor.purity, x:anchor.x, y:anchor.y, rx:clamp((sx[Math.floor(sx.length*.85)]-sx[Math.floor(sx.length*.15)])*.66,110,550), ry:clamp((sy[Math.floor(sy.length*.85)]-sy[Math.floor(sy.length*.15)])*.7,100,440), count:group.length};
    }).filter(Boolean);
    this.terrainRegions=(this.semanticRegions || []).map((r,i)=>{
      const near=this.nearestRegionNodes(r);
      if(!near.length)return null;
      const dx=near.map(n=>Math.abs(n.x-r.x)).sort((a,b)=>a-b),dy=near.map(n=>Math.abs(n.y-r.y)).sort((a,b)=>a-b);
      return {...r,i,cartographyAnchor:{x:near[0].x,y:near[0].y,i:near[0].region,local:true,members:near},rx:clamp(dx[Math.floor(dx.length*.85)]*1.5,65,360),ry:clamp(dy[Math.floor(dy.length*.85)]*1.5,60,300)};
    }).filter(Boolean);
  }
  setFilter(predicate) { for (const n of this.nodes) n.visible=predicate(n.game);this.spatialIndex.rebuild(this.nodes);this.gpu.updateNodes(this.nodes); this.rebuildRegions(); this.hovered=null;this.syncPointStates(); this.tooltip.hidden=true; this.needsDraw=true; }
  setSelection(game, recommendations=[]) { this.selectedId=game?.id || null; this.recommendationIds=recommendations.map(r=>r.game?.id || r.id);this.syncPointStates(); this.needsDraw=true; }
  setPopularityWeight(weight) { this.popularityWeight=weight; this.needsDraw=true; }
  availableRect() {
    const mobile = this.width < 1000,hasSelection=!!this.selectedId;
    return mobile ? {left:30,top:170,right:this.width-30,bottom:this.height-(hasSelection?315:100)} : {left:document.getElementById('refine-panel')?.classList.contains('is-open') ? 320 : 70, top:130,right:this.width-(hasSelection?365:70),bottom:this.height-100};
  }
  resetView(animate=true) {
    if(!this.nodes.length) return;
    const rect=this.availableRect();let minX=Infinity,maxX=-Infinity,minY=Infinity,maxY=-Infinity;for(const n of this.nodes){minX=Math.min(minX,n.targetX);maxX=Math.max(maxX,n.targetX);minY=Math.min(minY,n.targetY);maxY=Math.max(maxY,n.targetY);}minX-=90;maxX+=90;minY-=100;maxY+=100;
    const aw=Math.max(rect.right-rect.left,280),ah=Math.max(rect.bottom-rect.top,300);
    const z=clamp(Math.min(aw/(maxX-minX),ah/(maxY-minY))*.94,MIN_ZOOM,.85);
    const centerX=(rect.left+rect.right)/2, centerY=(rect.top+rect.bottom)/2;
    this.targetCamera={x:(minX+maxX)/2-(centerX-this.width/2)/z,y:(minY+maxY)/2-(centerY-this.height/2)/z,zoom:z};
    if(!animate) this.camera={...this.targetCamera}; this.needsDraw=true;
  }
  focusGame(id, zoom) {
    const node=this.nodeById.get(id); if(!node) return;
    const rect=this.availableRect(); const z=clamp(zoom ?? Math.max(this.camera.zoom, .8),MIN_ZOOM,MAX_ZOOM);
    this.targetCamera={x:node.targetX-((rect.left+rect.right)/2-this.width/2)/z,y:node.targetY-((rect.top+rect.bottom)/2-this.height/2)/z,zoom:z}; this.needsDraw=true;
  }
  focusCategory(index) {
    if(!Number.isInteger(index)||index<0||index>=MAP_CATEGORIES.length)return false;
    // Follow the representative neighborhood, including its new destination
    // when preferences are still reshaping the map.
    const regions=this.layoutAnimating?findCategoryAnchors(this.nodes.map(n=>({...n,x:n.targetX,y:n.targetY}))):this.regions;
    const region=regions.find(r=>r.i===index),node=region&&this.nodes[region.anchorIndex];
    if(!node||!node.visible)return false;
    this.focusGame(node.id,.9);
    return true;
  }
  zoom(factor,anchor) {
    if(!Number.isFinite(factor)||factor<=0)return;
    const z=clamp(this.targetCamera.zoom*factor,MIN_ZOOM,MAX_ZOOM);
    if(!anchor){const rect=this.availableRect();anchor={x:(rect.left+rect.right)/2,y:(rect.top+rect.bottom)/2};}
    const world=screenToWorld(anchor.x,anchor.y,this.targetCamera,this.width,this.height);
    this.targetCamera={x:world.x-(anchor.x-this.width/2)/z,y:world.y-(anchor.y-this.height/2)/z,zoom:z};
    this.needsDraw=true;
  }
  toScreen(x,y) {return worldToScreen(x,y,this.camera,this.width,this.height);}
  toWorld(x,y) {return screenToWorld(x,y,this.camera,this.width,this.height);}
  nodePosition(n){return this.layoutAnimating?{x:lerp(n.fromX,n.targetX,this.layoutProgress),y:lerp(n.fromY,n.targetY,this.layoutProgress)}:n;}
  screenNode(n){const p=this.nodePosition(n);return this.toScreen(p.x,p.y);}
  syncPointStates(){
    const entries=new Map();for(const id of this.recommendationIds.slice(0,8)){const n=this.nodeById.get(id);if(n)entries.set(n.index,1);}
    if(this.hovered)entries.set(this.hovered.index,3);const selected=this.nodeById.get(this.selectedId);if(selected)entries.set(selected.index,2);
    this.gpu?.setStates([...entries]);
  }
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
    c.addEventListener('pointerleave',()=>{this.hovered=null;this.syncPointStates();this.tooltip.hidden=true;this.needsDraw=true;});
    c.addEventListener('wheel',e=>{e.preventDefault();const r=c.getBoundingClientRect();this.zoom(Math.exp(clamp(-e.deltaY*.0013,-20,20)),{x:e.clientX-r.left,y:e.clientY-r.top});},{passive:false});
    c.addEventListener('keydown',e=>{const step=90/this.camera.zoom;if(e.key==='ArrowLeft')this.targetCamera.x-=step;else if(e.key==='ArrowRight')this.targetCamera.x+=step;else if(e.key==='ArrowUp')this.targetCamera.y-=step;else if(e.key==='ArrowDown')this.targetCamera.y+=step;else if(e.key==='+'||e.key==='=')this.zoom(1.3);else if(e.key==='-')this.zoom(1/1.3);else if(e.key==='Home')this.resetView();else return;e.preventDefault();this.needsDraw=true;});
  }
  hitTest(x,y) {
    if(this.layoutAnimating)return null;
    const world=this.toWorld(x,y),maxRadius=Math.max(20,pointRadiusBounds(this.camera.zoom)[1]+6)/this.camera.zoom;
    const activeIds=new Set(this.recommendationIds.slice(0,8));
    const index=this.spatialIndex.nearest(world.x,world.y,maxRadius,(n,index)=>{
      if(!this.gpu.available&&this.cpuVisibleIndices&&!this.cpuVisibleIndices.has(index))return false;
      const selected=n.id===this.selectedId,state=selected?2:n.id===this.hovered?.id?3:activeIds.has(n.id)?1:0;
      const radius=Math.max(selected?20:Math.max(7,3+n.popularity*9),pointRadius(n.popularity,this.camera.zoom,this.popularityWeight??.58,state)+3)/this.camera.zoom;
      return (n.x-world.x)**2+(n.y-world.y)**2<=radius*radius;
    });
    return index<0?null:this.nodes[index];
  }
  updateHover(x,y) {
    const n=this.hitTest(x,y);
    if(n?.id!==this.hovered?.id){this.hovered=n;this.syncPointStates();this.needsDraw=true;this.onHover?.(n?.game || null);}
    if(!n){this.tooltip.hidden=true;this.canvas.style.cursor='grab';return;}
    this.canvas.style.cursor='pointer';this.tooltip.hidden=false;
    this.tooltip.innerHTML=`<strong>${escapeHTML(n.game.name)}</strong><span>${n.game.year || 'Year unavailable'} · ${n.game.rating == null?'Unrated':Math.round(n.game.rating)+'% positive'}</span>`;
    this.tooltip.style.left=`${clamp(x+15,10,this.width-240)}px`;this.tooltip.style.top=`${clamp(y-63,82,this.height-90)}px`;
  }
  tick(t) {
    let moving=false;
    for(const k of ['x','y','zoom']){const diff=this.targetCamera[k]-this.camera[k];if(Math.abs(diff)>(k==='zoom' ? .0001 : .05)){this.camera[k]=lerp(this.camera[k],this.targetCamera[k],this.reducedMotion ? 1 : .13);moving=true;}else this.camera[k]=this.targetCamera[k];}
    if(this.layoutAnimating){const raw=clamp((t-this.animationStart)/this.animationDuration,0,1);this.layoutProgress=1-Math.pow(1-raw,3);moving=true;if(raw===1){this.layoutAnimating=false;for(const n of this.nodes){n.x=n.targetX;n.y=n.targetY;}this.spatialIndex.rebuild(this.nodes);this.rebuildRegions();}}
    const pulse=!this.reducedMotion && this.selectedId && t-(this.lastDraw||0)>55;
    if(this.needsDraw||moving||pulse){this.draw(t);this.lastDraw=t;this.needsDraw=false;}
    this.frame=requestAnimationFrame(v=>this.tick(v));
  }
  drawGrid(ctx) {
    if(CLASSIC_THEMES.includes(this.theme))return;
    if(CARTOGRAPHIC_THEMES.includes(this.theme)&&this.theme!=='sheikah')return;
    const p=this.palette,z=this.camera.zoom;ctx.strokeStyle=p.grid;ctx.globalAlpha=this.theme==='atlas'?.09:this.theme==='night-city'?.28:.55;ctx.lineWidth=.65;
    if(this.theme==='sheikah')ctx.globalAlpha=.15;
    let spacing=this.theme==='night-city'?150:this.theme==='wasteland'?175:200;
    // Keep distant overviews cheap and legible across the full zoom range.
    while(spacing*z<60)spacing*=2;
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
    if(CARTOGRAPHIC_THEMES.includes(this.theme)||CLASSIC_THEMES.includes(this.theme))return;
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
        if(layer===4){ctx.globalAlpha=this.theme==='atlas'?.12:this.theme==='night-city'?.2:.3;ctx.fillStyle=p.land;ctx.fill();}
        ctx.globalAlpha=this.theme==='atlas'?.1:this.theme==='night-city'?.22:.38;ctx.strokeStyle=p.contour;ctx.lineWidth=layer===4?1:.65;ctx.stroke();
      }
    }
    ctx.globalAlpha=1;
  }
  labelObstacles() {
    // A handful of UI rectangles, never one DOM element per game or label.
    const origin=this.canvas.getBoundingClientRect(),rects=[];
    const selectors='.app-header,.floating-panel:not([hidden]),.map-navigation,.map-legend,.category-legend[open] .category-list,#layout-status,.map-status';
    const elements=[...document.querySelectorAll(selectors)];
    if(this.camera.zoom<=.58){const intro=document.querySelector('.map-intro');if(intro)elements.push(intro);}
    for(const element of elements){const r=element.getBoundingClientRect();if(r.width&&r.height)rects.push({x:r.left-origin.left-8,y:r.top-origin.top-8,w:r.width+16,h:r.height+16});}
    return rects;
  }
  drawCategoryLabels(ctx,occupied) {
    if(this.layoutAnimating)return;
    const detail=clamp((this.camera.zoom-.5)/.8,0,1),size=lerp(this.width<1000?14:16,11,detail);
    ctx.save();ctx.textAlign='center';ctx.textBaseline='middle';ctx.letterSpacing='0px';
    const overlaps=rect=>occupied.some(o=>rect.x<o.x+o.w+5&&rect.x+rect.w>o.x-5&&rect.y<o.y+o.h+5&&rect.y+rect.h>o.y-5);
    // Broad categories remain visible alongside the more specific island names.
    const categories=(this.regions||[]).filter(region=>(region.purity??1)>=.6),islands=this.semanticRegions||[];
    for(const r of (detail<.5?[...categories,...islands]:[...islands,...categories])){
      const fontSize=size+(r.category?1.5:0);
      const fontWeight=r.category&&(this.theme==='elden-ring'||this.theme==='hallownest'||this.theme==='frontier')?600:r.category||detail<.5?700:600;
      ctx.font=`${fontWeight} ${fontSize}px ${r.category&&this.theme!=='frontier'?(this.fontDisplay||'serif'):(this.fontUI||'system-ui,sans-serif')}`;
      const anchor=this.toScreen(r.x,r.y),pt=r.category?anchor:this.toScreen(r.x,r.y-(r.ry || 35)*.8);
      if(anchor.x<-20||anchor.x>this.width+20||anchor.y<70||anchor.y>this.height-30)continue;
      const label=r.category?r.label:r.label.toLowerCase().replace(/\b[a-z]/g,c=>c.toUpperCase()).replace(/\bRpg\b/g,'RPG').replace(/\bPvp\b/g,'PvP').replace(/-Like\b/g,'-like');
      const lines=[];let line='';
      for(const word of label.split(' ')){const next=line?`${line} ${word}`:word;if(line&&ctx.measureText(next).width>160){lines.push(line);line=word;}else line=next;}
      if(line)lines.push(line);
      const lineHeight=fontSize*1.18,width=Math.max(...lines.map(s=>ctx.measureText(s).width))+16,height=lines.length*lineHeight+10;
      // Moving a category title to avoid a collision can put it over unrelated
      // games. Keep its center on the real member chosen as its local anchor.
      const offsets=r.category?[[0,0]]:[[0,-12],[0,18],[-45,-16],[45,-16],[-65,22],[65,22],[0,-48],[0,54],[-95,-35],[95,-35]];
      let placement;
      for(const [dx,dy] of offsets){const x=pt.x+dx,y=pt.y+dy,rect={x:x-width/2,y:y-height/2,w:width,h:height};
        if(rect.x<14||rect.x+width>this.width-14||rect.y<82||rect.y+height>this.height-40||overlaps(rect))continue;
        placement={x,y,rect};break;
      }
      if(!placement)continue;
      const {x,y,rect}=placement;occupied.push(rect);
      if(Math.hypot(x-anchor.x,y-anchor.y)>40){ctx.globalAlpha=.22;ctx.strokeStyle=this.palette.muted;ctx.lineWidth=.8;ctx.beginPath();ctx.moveTo(anchor.x,anchor.y);ctx.lineTo(x,y);ctx.stroke();}
      if(r.category){drawThemeLabelPlate(ctx,this.theme,x,y,width,height,this.palette);drawClassicLabelPlate(ctx,this.theme,x,y,width,height,this.palette);}
      ctx.globalAlpha=lerp(r.category?.95:.98,r.category?.34:.58,detail);ctx.lineJoin='round';ctx.lineWidth=5;ctx.strokeStyle=this.palette.bg;ctx.fillStyle=r.category?(CLASSIC_THEMES.includes(this.theme)||this.theme==='skyrim'||this.theme==='elden-ring'||this.theme==='hallownest'?this.palette.text:this.palette.clusters[r.i]):this.palette.text;
      for(let i=0;i<lines.length;i++){const baseline=y+(i-(lines.length-1)/2)*lineHeight;ctx.strokeText(lines[i],x,baseline);ctx.fillText(lines[i],x,baseline);}
    }
    ctx.restore();
  }
  draw(t) {
    let ctx=this.terrainCtx;const p=this.palette;ctx.setTransform(this.dpr,0,0,this.dpr,0,0);ctx.fillStyle=p.bg;ctx.fillRect(0,0,this.width,this.height);
    document.body.classList.toggle('is-exploring',this.camera.zoom>.58);
    this.cartography?.drawBackground(ctx,this);this.classicCartography?.drawBackground(ctx,this);this.drawGrid(ctx);this.drawTerrain(ctx);
    // Original cartographic ornaments distinguish each theme without game UI assets.
    const compassX=this.width<1000?this.width-55:this.width-385,compassY=this.width<1000?this.height-340:this.height-105;
    this.classicCartography?.drawCompass(ctx,this,compassX,compassY);
    if(this.theme==='elden-ring'){
      const elden=this.theme==='elden-ring';
      ctx.save();ctx.translate(compassX,compassY);
      if(elden){ctx.fillStyle=p.bg;ctx.globalAlpha=.4;ctx.beginPath();ctx.arc(0,0,38,0,TAU);ctx.fill();}
      ctx.strokeStyle=elden?'#e0d4ae':p.accent;ctx.fillStyle=ctx.strokeStyle;ctx.globalAlpha=elden?.78:.35;ctx.lineWidth=elden?1:.7;
      ctx.beginPath();ctx.arc(0,0,elden?22:20,0,TAU);ctx.stroke();ctx.beginPath();ctx.arc(0,0,elden?28:25,0,TAU);ctx.stroke();
      for(let i=0;i<8;i++){const a=i*TAU/8,outer=i%2?(elden?17:15):(elden?33:30);ctx.beginPath();ctx.moveTo(Math.cos(a)*outer,Math.sin(a)*outer);ctx.lineTo(Math.cos(a+.24)*5,Math.sin(a+.24)*5);ctx.lineTo(0,0);ctx.closePath();i%2?ctx.stroke():ctx.fill();}
      ctx.font=`${elden?11:10}px ${this.fontDisplay||'serif'}`;ctx.textAlign='center';ctx.fillText('N',0,elden?-41:-36);if(elden){ctx.fillText('S',0,46);ctx.fillText('W',-44,3);ctx.fillText('E',44,3);}ctx.restore();
    }
    // Faint cartographic flourishes are decorative, never used to calculate similarity.
    ctx.fillStyle=p.muted;ctx.globalAlpha=.16;ctx.font=`11px ${this.fontUI||'system-ui,sans-serif'}`;ctx.textAlign='left';
    const w=this.toWorld(35,this.height-30);ctx.fillText(`${Math.abs(Math.round(w.x/10))}° E  /  ${Math.abs(Math.round(w.y/10))}° N`,35,this.height-30);ctx.globalAlpha=1;
    ctx=this.ctx;ctx.setTransform(this.dpr,0,0,this.dpr,0,0);ctx.clearRect(0,0,this.width,this.height);
    const selected=this.nodeById.get(this.selectedId),activeIds=new Set(this.recommendationIds.slice(0,8));
    const gpuDrawn=this.gpu.draw({camera:this.camera,width:this.width,height:this.height,dpr:this.dpr,palette:p,theme:this.theme,progress:this.layoutProgress,weight:this.popularityWeight??.58,selected:!!selected});
    if(selected&&selected.visible){const a=this.screenNode(selected),width=2.4+clamp(Math.log2(Math.max(1,this.camera.zoom))*.18,0,1.4);
      ctx.save();ctx.lineCap='round';ctx.lineJoin='round';ctx.setLineDash([]);
      for(let i=0;i<Math.min(this.recommendationIds.length,6);i++){
        const n=this.nodeById.get(this.recommendationIds[i]);if(!n?.visible)continue;const b=this.screenNode(n);
        ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.quadraticCurveTo((a.x+b.x)/2+(b.y-a.y)*.1,(a.y+b.y)/2-(b.x-a.x)*.1,b.x,b.y);
        // A background outline separates the selected routes from dense dots.
        ctx.strokeStyle=p.bg;ctx.lineWidth=width+3.5;ctx.globalAlpha=.75;ctx.stroke();
        ctx.strokeStyle=p.link;ctx.lineWidth=width;ctx.globalAlpha=.92;ctx.stroke();
      }
      ctx.restore();
    }
    ctx.globalAlpha=1;
    const labelCandidates=[],specials=new Set([this.selectedId,this.hovered?.id,...activeIds]);
    const bounds=viewportBounds(this.camera,this.width,this.height,100);
    const landmarks=this.layoutAnimating?[]:this.spatialIndex.queryLandmarks(bounds,{perCell:this.camera.zoom>1.3?8:this.camera.zoom>.6?4:2,limit:320});
    const indices=new Set(landmarks);for(const id of specials){const n=this.nodeById.get(id);if(n)indices.add(n.index);}
    // Browsers without WebGL retain navigation with a bounded point layer.
    const points=gpuDrawn?indices:new Set([...(this.layoutAnimating?this.nodes.filter(n=>n.visible).slice(0,16000).map(n=>n.index):this.spatialIndex.queryLandmarks(bounds,{perCell:48,limit:16000})),...indices]);
    this.cpuVisibleIndices=gpuDrawn?null:points;
    for(const index of points){const n=this.nodes[index];if(!n.visible)continue;const pt=this.screenNode(n);if(pt.x<-100||pt.x>this.width+100||pt.y<-20||pt.y>this.height+20)continue;
      const active=activeIds.has(n.id),sel=n.id===this.selectedId,hover=n.id===this.hovered?.id;
      const size=pointRadius(n.popularity,this.camera.zoom,this.popularityWeight??.58,sel?2:hover?3:active?1:0);
      if(!gpuDrawn){ctx.globalAlpha=selected&&!active&&!sel ? .58 : .9;ctx.fillStyle=sel?p.selection:p.clusters[n.region];
        if(this.theme==='night-city'||this.theme==='wasteland')ctx.fillRect(pt.x-size*.7,pt.y-size*.7,size*1.4,size*1.4);else{ctx.beginPath();ctx.arc(pt.x,pt.y,size,0,TAU);ctx.fill();}}
      if(active||hover){ctx.globalAlpha=.95;ctx.strokeStyle=p.clusters[n.region];ctx.lineWidth=1;ctx.beginPath();ctx.arc(pt.x,pt.y,size+3,0,TAU);ctx.stroke();}
      if(sel){ctx.globalAlpha=1;ctx.strokeStyle=p.selection;ctx.lineWidth=1.5;ctx.beginPath();ctx.arc(pt.x,pt.y,size+6,0,TAU);ctx.stroke();
        if(!this.reducedMotion){const wave=(t%2600)/2600;ctx.globalAlpha=(1-wave)*.25;ctx.lineWidth=1;ctx.beginPath();ctx.arc(pt.x,pt.y,size+8+wave*23,0,TAU);ctx.stroke();}}
      if(sel){ctx.globalAlpha=1;this.themeIcons?.draw(ctx,this.theme,pt.x,pt.y-Math.max(24,size+22),36,0,true);}
      if(sel||hover||active||(this.camera.zoom>.5&&n.popularity>Math.max(.42,.92-(this.popularityWeight??.58)*.1-this.camera.zoom*.3)))labelCandidates.push({node:n,pt,size,priority:(sel?10:hover?9:active?5:0)+n.popularity});
    }
    ctx.globalAlpha=1;
    // Categories lead the overview; individual titles become the landmarks as we zoom in.
    const occupied=this.labelObstacles();
    if(selected?.visible){const pt=this.screenNode(selected),size=pointRadius(selected.popularity,this.camera.zoom,this.popularityWeight??.58,2);occupied.push({x:pt.x-18,y:pt.y-Math.max(24,size+22)-18,w:36,h:36});}
    this.drawCategoryLabels(ctx,occupied);
    if(this.theme!=='hallownest'&&!this.layoutAnimating&&this.camera.zoom<=3.1){
      const pins=placeThemeIcons([...(this.regions||[]),...(this.terrainRegions||[]).slice(0,16)],(x,y)=>this.toScreen(x,y),{width:this.width,height:this.height,obstacles:occupied});
      for(const pin of pins)if(this.themeIcons?.draw(ctx,this.theme,pin.x,pin.y,pin.size,pin.variant))occupied.push(pin.rect);
    }
    ctx.textAlign='center';ctx.textBaseline='middle';
    if(selected?.visible){const pt=this.screenNode(selected),label=selected.game.name.length>32?selected.game.name.slice(0,30)+'…':selected.game.name,size=pointRadius(selected.popularity,this.camera.zoom,this.popularityWeight??.58,2);ctx.font=`600 13px ${this.fontUI||'system-ui,sans-serif'}`;const width=ctx.measureText(label).width+14;occupied.push({x:pt.x-width/2,y:pt.y+Math.max(9,size+5),w:width,h:25});}
    ctx.globalAlpha=1;
    labelCandidates.sort((a,b)=>b.priority-a.priority);
    let shown=0;
    for(const l of labelCandidates){if(shown>65)break;const {node:n,pt,size}=l;const selected=n.id===this.selectedId,active=activeIds.has(n.id),label=n.game.name.length>32?n.game.name.slice(0,30)+'…':n.game.name;
      ctx.font=`${selected?'600':'500'} ${selected?13:11}px ${this.fontUI||'system-ui,sans-serif'}`;
      const width=ctx.measureText(label).width+14,height=selected?25:20;let x=pt.x-width/2,y=pt.y+Math.max(9,size+5);
      if(y<85||y+height>this.height-40)continue;
      const rect={x,y,w:width,h:height};if(!selected&&occupied.some(o=>rect.x<o.x+o.w+5&&rect.x+rect.w>o.x-5&&rect.y<o.y+o.h+4&&rect.y+rect.h>o.y-4))continue;
      occupied.push(rect);shown++;
      ctx.globalAlpha=selected?1:active?.96:.8;ctx.fillStyle=selected?p.selection:p.bg;
      if(!(selected&&drawClassicLabelPlate(ctx,this.theme,x+width/2,y+height/2,width,height,p,true))){ctx.beginPath();ctx.roundRect(x,y,width,height,selected?5:3);ctx.fill();}
      ctx.fillStyle=selected?p.bg:p.text;ctx.fillText(label,pt.x,y+height/2+.5);
    }
    ctx.globalAlpha=1;
    this.onCamera?.(this.camera);
  }
  destroy(){cancelAnimationFrame(this.frame);this.resizeObserver.disconnect();document.fonts?.removeEventListener?.('loadingdone',this.onFontsChanged);document.removeEventListener('checkpoint:fonts-loaded',this.onFontsChanged);this.cartography?.destroy();this.classicCartography?.destroy();this.themeIcons?.destroy();this.tooltip.remove();this.gpu.destroy();this.terrainCanvas.remove();}
}
