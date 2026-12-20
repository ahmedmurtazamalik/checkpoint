import {GPUPoints,ENTRANCE_FLIGHT_SPAN} from './gpu-points.js?v=14';
import {SpatialIndex, viewportBounds, worldToScreen, screenToWorld, pointRadius, pointRadiusBounds, pointRevealOpacity, updatePointRevealZooms} from './spatial-index.js?v=5';
import {findCategoryAnchors} from './category-anchors.js?v=1';
import {centralMapBounds,gameFocusZoom,mapNavigationBounds,horizontalOverviewFit} from './map-bounds.js?v=4';
import {ThemeCartography,CARTOGRAPHIC_THEMES,drawThemeLabelPlate} from './theme-cartography.js?v=17';
import {ClassicCartography,CLASSIC_THEMES,drawClassicLabelPlate} from './classic-cartography.js?v=10';
import {ThemeIcons,placeThemeIcons,THEME_PIN_OFFSET} from './theme-icons.js?v=7';
import {AtlasBackground} from './atlas-background.js?v=6';
import {GalaxyBackground} from './galaxy-background.js?v=2';
import {TsushimaBackground} from './tsushima-background.js?v=1';
import {hasWaypoints,waypointCamera,drawWaypoints} from './theme-waypoints.js?v=2';
import {RegisteredBackground} from './registered-background.js?v=3';
import {getPointStyle,drawPointGlyph} from './point-style.js?v=7';
import {AtlasGlobeView,projectionLabelOpacity} from './atlas-globe-view.js?v=10';
import {PlainTerrainView} from './plain-terrain-view.js?v=10';

// Themes with a 3D view, and the view each one opens.
export const PROJECTION_THEMES=Object.freeze({atlas:'atlas',plain:'plain'});
const projectionView=(theme,map)=>theme==='plain'?new PlainTerrainView(map):new AtlasGlobeView(map);
const projectionKind=view=>view?.kind??'atlas';
import {createFocusMotion,stepFocusMotion} from './focus-motion.js?v=2';
const TAU = Math.PI * 2;
const MIN_ZOOM = .005, MAX_ZOOM = 256;
const NEIGHBOR_LIMIT = 4, NEIGHBOR_RADIUS = 8;
const ENTRANCE_DURATION = 3200, ENTRANCE_TRAILS = 36, ENTRANCE_WAVE_GAP = .031, ENTRANCE_MARGIN = 32;
const FRAME_MS = 1000 / 60, CPU_MOTION_POINTS = 4500;
const MIN_PICK_OPACITY = .12;
const DEFAULT_UI_FONT = "'DM Sans',sans-serif";
const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));
const lerp = (a, b, t) => a + (b - a) * t;
const hash = (str) => { let h = 2166136261; for (let i = 0; i < String(str).length; i++) h = Math.imul(h ^ String(str).charCodeAt(i), 16777619); return (h >>> 0) / 4294967296; };
function generateEntrancePattern(){
  const [phase,gain]=crypto.getRandomValues(new Uint32Array(2));
  const angle=phase/2**32*TAU,strength=.78+gain/2**32*.32;
  // Blend an arc with an S-curve while keeping both endpoints fixed.
  return [strength*Math.cos(angle),2.6*strength*Math.sin(angle)];
}
function setFlightPath(node,{centerX,centerY,width,height,bendScale,camera}){
  const {id,region}=node;
  const angle=TAU*(region+.5)/MAP_CATEGORIES.length-Math.PI*.85+(hash(`${id}:bearing`)-.5)*.72;
  const dx=Math.cos(angle),dy=Math.sin(angle);
  const margin=ENTRANCE_MARGIN+hash(`${id}:edge`)*48;
  const edgeX=(dx>0?width+margin-centerX:-margin-centerX)/dx;
  const edgeY=(dy>0?height+margin-centerY:-margin-centerY)/dy;
  const distance=Math.min(edgeX,edgeY);
  const origin=screenToWorld(centerX+distance*dx,centerY+distance*dy,camera,width,height);
  const bend=bendScale*(.21+.14*hash(`${id}:bend`));
  node.fromX=origin.x;
  node.fromY=origin.y;
  node.flight={bendX:-dy*bend,bendY:dx*bend,delay:region*ENTRANCE_WAVE_GAP+hash(`${id}:delay`)*.1};
  return node;
}
// The tour can close a panel before the first frame. Map the original padded
// viewport onto the current one without rebuilding every path or moving its target.
function launchTransform(launch,camera,width,height){
  const padding=2*ENTRANCE_MARGIN,zoom=launch.camera.zoom/camera.zoom;
  const sx=zoom*(width+padding)/(launch.width+padding),sy=zoom*(height+padding)/(launch.height+padding);
  return [sx,sy,camera.x-launch.camera.x*sx,camera.y-launch.camera.y*sy];
}
function flightPosition(node,clock,{pattern:[curl,turn],transform:[sx,sy,tx,ty]}){
  const {bendX,bendY,delay}=node.flight;
  const t=clamp((clock-delay)/ENTRANCE_FLIGHT_SPAN,0,1);
  const travel=t*t*(3-2*t),remaining=1-travel,bend=4*travel*remaining*(curl+turn*(1-2*travel));
  return {x:(node.fromX*sx+tx)*remaining+node.targetX*travel+bendX*bend,y:(node.fromY*sy+ty)*remaining+node.targetY*travel+bendY*bend};
}
const escapeHTML = (s) => String(s).replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const MAP_CATEGORIES = Object.freeze([
  'Action & Combat',
  'Role-Playing',
  'Strategy & Tactics',
  'Adventure & Exploration',
  'Simulation & Management',
  'Racing & Sports',
  'Puzzles & Casual',
  'Horror & Survival',
]);
const CATEGORY_LABEL_OFFSETS = [
  [0,0],[0,-1],[0,1],[-1,0],[1,0],[-1,-1],[1,-1],[-1,1],[1,1],
  [0,-2],[0,2],[-2,0],[2,0],[-2,-1],[2,-1],[-2,1],[2,1],[-1,-2],[1,-2],[-1,2],[1,2],
  [-2,-2],[2,-2],[-2,2],[2,2],
];

// Remote, lightly populated islands should not make the entire atlas a small
// speck. Frame the central 95% on each axis; the remaining islands stay pannable.
export function overviewBounds(nodes,includeHidden=false) {
  return centralMapBounds(nodes,{xKey:'targetX',yKey:'targetY',includeHidden});
}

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
  constructor(canvas, {onSelect, onHover, onCamera, onNeighbors, onLayoutAnimation, onProjectionChange, onProjectionSettled} = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d', {alpha: true});
    this.terrainCanvas=document.createElement('canvas');this.gpuCanvas=document.createElement('canvas');
    for(const layer of [this.terrainCanvas,this.gpuCanvas]){layer.setAttribute('aria-hidden','true');Object.assign(layer.style,{position:'absolute',inset:'0',width:'100%',height:'100%',pointerEvents:'none'});canvas.parentElement.insertBefore(layer,canvas);}
    this.terrainCtx=this.terrainCanvas.getContext('2d',{alpha:false});
    this.gpu=new GPUPoints(this.gpuCanvas,{onAvailability:()=>{this.needsDraw=true;}});
    const artworkChanged=()=>this.invalidateTerrainArtwork();
    this.cartography=new ThemeCartography({redraw:artworkChanged});
    this.classicCartography=new ClassicCartography({redraw:artworkChanged});
    this.themeIcons=new ThemeIcons({redraw:()=>{this.needsDraw=true;}});
    this.atlasBackground=new AtlasBackground({redraw:artworkChanged});
    this.galaxyBackground=new GalaxyBackground({redraw:artworkChanged});
    this.tsushimaBackground=new TsushimaBackground();
    this.registeredBackground=new RegisteredBackground({redraw:artworkChanged});
    this.spatialIndex=new SpatialIndex();this.layoutProgress=1;
    this.onSelect = onSelect;
    this.onCamera = onCamera;
    this.onHover = onHover;
    this.onNeighbors = onNeighbors;
    this.onLayoutAnimation = onLayoutAnimation;
    this.onProjectionChange=onProjectionChange;this.onProjectionSettled=onProjectionSettled;this.projectionMode='flat';
    this.games = []; this.nodes = []; this.nodeById = new Map(); this.regions = [];
    this.camera = {x: 1300, y: 900, zoom: .45}; this.targetCamera = {...this.camera};
    this.viewMode='overview';this.overviewBounds=null;this.zoomOutBounds=null;this.zoomOutLabelBounds=null;this.fullCategoryAnchors=null;this.panBounds=null;
    this.palette = {}; this.selectedId = null; this.recommendationIds = [];
    this.neighborIds = []; this.neighborPreviewId = null;
    this.hovered = null;
    this.needsDraw = true; this.animationStart = 0; this.reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
    this.tooltip = document.createElement('div'); this.tooltip.className = 'map-tooltip'; this.tooltip.setAttribute('role', 'tooltip'); this.tooltip.hidden = true;
    canvas.parentElement.appendChild(this.tooltip);
    this.selectionPulse = document.createElement('div');
    this.selectionPulse.className = 'map-selection-pulse';
    this.selectionPulse.setAttribute('aria-hidden','true');
    this.selectionPulse.hidden = true;
    canvas.parentElement.insertBefore(this.selectionPulse,canvas);
    this.onResize = () => this.resize(); this.resizeObserver = new ResizeObserver(this.onResize); this.resizeObserver.observe(canvas.parentElement);
    this.chromeObserver = new ResizeObserver(()=>{this.needsDraw=true;});
    for(const element of document.querySelectorAll('.app-header,.map-navigation,.floating-panel,.map-neighbors,#layout-status')){
      this.chromeObserver.observe(element);
    }
    this.onFontsChanged=()=>this.updateTheme();
    document.fonts?.addEventListener?.('loadingdone',this.onFontsChanged);
    document.addEventListener('checkpoint:fonts-loaded',this.onFontsChanged);
    // Catalog setup can delay the first callback past its frame timestamp.
    this.onFrame=t=>{this.frame=null;this.tick(this.entranceAnimating?performance.now():t);};
    this.installEvents(); this.updateTheme(); this.resize();
  }
  get needsDraw(){return this.dirty;}
  set needsDraw(value){
    this.dirty=value;
    if(value)this.scheduleFrame();
  }
  scheduleFrame(){
    if(this.onFrame&&this.frame==null)this.frame=requestAnimationFrame(this.onFrame);
  }
  invalidateTerrain(){
    this.terrainFrame=null;
    this.needsDraw=true;
  }
  invalidateTerrainArtwork(){
    // A cold image can finish after the initial theme reveal. Fade from the
    // terrain that is actually on screen before painting the new bitmap.
    if(this.projectionMode==='flat'&&this.fadeArtworkFor===this.theme&&performance.now()>=this.artworkFadeAfter){
      this.captureTerrainFade('in');
    }
    this.invalidateTerrain();
  }
  resize() {
    const rect = this.canvas.parentElement.getBoundingClientRect();
    const dpr=Math.min(devicePixelRatio||1,3,Math.sqrt(16000000/Math.max(1,rect.width*rect.height)));
    this.width=rect.width;this.height=rect.height;this.dpr=dpr;
    const pixelWidth=Math.round(this.width*dpr),pixelHeight=Math.round(this.height*dpr);
    if(this.terrainCanvas.width!==pixelWidth||this.terrainCanvas.height!==pixelHeight)this.terrainPainted=false;
    for(const layer of [this.canvas,this.terrainCanvas,this.gpuCanvas]){
      if(layer.width!==pixelWidth)layer.width=pixelWidth;
      if(layer.height!==pixelHeight)layer.height=pixelHeight;
    }
    this.canvas.style.width = `${this.width}px`; this.canvas.style.height = `${this.height}px`;
    if(this.entranceFlight)this.entranceFlight.pins=null;
    if(this.viewMode==='overview')this.fitOverview({wide:this.overviewFrame?.wide});else this.constrainZoom();
    this.invalidateTerrain();
  }
  updateTheme({backgroundFade=null,openingGlobe=false}={}) {
    if(this.entranceFlight)this.entranceFlight.pins=null;
    const theme=document.body.dataset.theme||'atlas';
    if(theme!==this.theme){
      this.skipAtlasLabels=openingGlobe;
      if(this.theme==='tsushima')this.tsushimaBackground?.destroy();
      if(this.theme==='galaxy')this.galaxyBackground?.destroy();
      const direction=this.reducedMotion?null:backgroundFade;
      // Early artwork is already covered by the outgoing view. Keep a separate
      // terrain fade only for images that arrive once the new view is visible.
      this.fadeArtworkFor=direction==='in'||direction==='view'?theme:null;
      this.artworkFadeAfter=direction==='view'?performance.now()+130:0;
      if(direction==='in'||direction==='out')this.captureTerrainFade(direction);
      else this.clearTerrainFade();
    }
    const s = getComputedStyle(document.body);
    const get = (key, fallback) => s.getPropertyValue(key).trim() || fallback;
    this.palette = {
      bg: get('--map-bg', '#0c0f14'),
      grid: get('--map-grid', '#344151'), text: get('--map-text', '#edf0f7'), muted: get('--map-muted', '#a1adbd'),
      accent: get('--map-accent', '#93e4c1'), selection: get('--map-selection', '#b3f5d7'), link: get('--map-link', '#79cdb7'),
      clusters: Array.from({length: 8}, (_, i) => get(`--map-cluster-${i}`, ['#c27157','#796297','#c39a3e','#459175','#71959a','#8b9781','#b17d9d','#71816c'][i])),
    };
    this.mapFont=get('--font-map','"EB Garamond",Georgia,serif');
    this.readoutFont=get('--font-readout','"Share Tech Mono",monospace');
    this.fontUI=get('--font-ui',DEFAULT_UI_FONT);this.fontDisplay=get('--font-display',this.fontUI);
    this.theme=theme;this.cartography?.setTheme(theme);this.classicCartography?.setTheme(theme);this.themeIcons?.setTheme(theme);this.registeredBackground?.setTheme(theme);
    if(!PROJECTION_THEMES[this.theme])this.setProjection('flat',{immediate:true});
    if(this.atlasGlobe&&PROJECTION_THEMES[this.theme]!==projectionKind(this.atlasGlobe)){
      this.setProjection('flat',{immediate:true});
      this.hideGlobe();this.atlasGlobe.destroy();this.atlasGlobe=null;
    }
    this.invalidateTerrain();
    // A view transition captures the new DOM before the next animation frame.
    if(backgroundFade==='view')this.tick(performance.now());
  }
  captureTerrainFade(direction){
    if(!this.terrainPainted||!this.width||!this.height)return;
    const current=this.themeBackdrop;
    if(direction==='in'&&current?.direction==='in'&&!current.animation)return;
    const previous=document.createElement('canvas');
    const ctx=previous.getContext('2d');
    if(!ctx||(direction==='in'&&!previous.animate))return;
    const scale=Math.min(1,1600/this.width,1000/this.height);
    previous.width=Math.max(1,Math.round(this.width*scale));
    previous.height=Math.max(1,Math.round(this.height*scale));
    ctx.drawImage(this.terrainCanvas,0,0,previous.width,previous.height);
    if(current){
      ctx.globalAlpha=Number(getComputedStyle(current.canvas).opacity);
      ctx.drawImage(current.canvas,0,0,previous.width,previous.height);
    }
    previous.setAttribute('aria-hidden','true');
    previous.dataset.terrainFade=direction;
    Object.assign(previous.style,{position:'absolute',inset:'0',width:'100%',height:'100%',pointerEvents:'none'});
    this.clearTerrainFade();
    this.themeBackdrop={canvas:previous,direction,progress:0};
    this.gpuCanvas.before(previous);
  }
  revealTerrain(){
    const layer=this.themeBackdrop;
    if(!layer||layer.direction!=='in'||layer.animation)return;
    if(!layer.canvas.animate){this.clearTerrainFade();return;}
    const opacity=Number(layer.canvas.style.opacity||1);
    const fade=layer.animation=layer.canvas.animate([{opacity},{opacity:0}],{
      duration:650,easing:'ease-in-out',fill:'forwards',
    });
    fade.onfinish=()=>{if(this.themeBackdrop===layer)this.clearTerrainFade();};
  }
  fadeTerrainIntoGlobe(amount){
    const layer=this.themeBackdrop;
    if(layer?.direction!=='out')return;
    layer.progress=Math.max(layer.progress,amount);
    const p=layer.progress;
    layer.canvas.style.opacity=String(1-p*p*(3-2*p));
    if(p===1)this.clearTerrainFade();
  }
  clearTerrainFade(){
    const layer=this.themeBackdrop;
    if(!layer)return;
    this.themeBackdrop=null;
    if(layer.animation){layer.animation.onfinish=null;layer.animation.cancel();}
    layer.canvas.remove();
  }
  get projectionTransitioning(){return Boolean(this.atlasGlobe?.transition);}
  setProjection(mode,{immediate=false,restoreView=false,themeSwitch=false}={}) {
    if(mode!=='flat'&&mode!=='globe')return false;
    const open=mode==='globe';
    const theme=globalThis.document?.body?.dataset?.theme||this.theme;
    if(open&&(!PROJECTION_THEMES[theme]||!this.nodes.length||this.entrancePending))return false;
    // Flat Atlas is only a geometric intermediate when crossing themes.
    // Its labels must never flash between the source and destination labels.
    if(mode!=='globe'||mode!==this.projectionMode){
      if(this.skipAtlasLabels!==themeSwitch)this.needsDraw=true;
      this.skipAtlasLabels=themeSwitch;
    }
    if(mode===this.projectionMode&&!(immediate&&this.atlasGlobe?.transition))return false;
    if(open){
      if(this.theme!==theme)this.updateTheme();
      if(this.entranceAnimating){this.finishLayoutAnimation();this.draw(performance.now());}
      if(this.atlasGlobe&&projectionKind(this.atlasGlobe)!==PROJECTION_THEMES[theme]){
        this.hideGlobe();this.atlasGlobe.destroy();this.atlasGlobe=null;
      }
      const existingGlobe=Boolean(this.atlasGlobe);
      this.atlasGlobe??=projectionView(theme,this);
      if(this.atlasGlobe.layoutDirty)this.atlasGlobe.updateLayout(this.nodes,this.layoutAnimating);
      if(this.atlasGlobe.amount===0&&!(restoreView&&existingGlobe)){
        const selected=this.nodeById.get(this.selectedId),rect=this.availableRect();
        const origin=this.toWorld((rect.left+rect.right)/2,(rect.top+rect.bottom)/2);
        if(selected?.visible)this.atlasGlobe.centerOnNode(selected,1,true);
        else this.atlasGlobe.centerOn(this.atlasGlobe.projection.toSphere(origin.x,origin.y),1,true);
      }
    }
    this.projectionMode=mode;
    this.atlasGlobe?.setOpen(open,immediate||this.reducedMotion);
    if(!this.atlasGlobe?.amount&&!open)this.hideGlobe();
    this.hovered=null;this.hoverPoint=null;this.tooltip.hidden=true;
    this.syncPointStates();this.refreshNeighbors();
    this.needsDraw=true;
    this.onProjectionChange?.(mode);
    if(!this.projectionTransitioning)this.onProjectionSettled?.(mode);
    return true;
  }
  hideGlobe(){
    if(!this.atlasGlobe||this.atlasGlobe.canvas.hidden)return;
    this.atlasGlobe.hide();
    this.gpuCanvas.style.opacity='';this.canvas.style.opacity='';this.selectionPulse.style.opacity='';
  }
  setData(games, layout, {opening=false}={}) {
    const wasAnimating=this.layoutAnimating;
    if(this.atlasGlobe){
      this.setProjection('flat',{immediate:true});
      this.atlasGlobe.destroy();this.atlasGlobe=null;
    }
    this.games = games;this.entrancePending=opening;this.layoutAnimating=false;this.entranceAnimating=false;this.layoutProgress=1;this.hovered=null;
    this.entranceFlight=null;
    this.entranceZooming=false;
    if(wasAnimating)this.onLayoutAnimation?.(false);
    this.overviewBounds=null;this.zoomOutBounds=null;this.zoomOutLabelBounds=null;this.fullCategoryAnchors=null;this.panBounds=null;
    const positions = layout?.positions || layout || {};
    this.nodes = games.map((g,index) => {
      const p = positions[g.id];
      // Deterministic fallback uses weighted genre anchors until the worker's data-derived layout arrives.
      const region = gameRegion(g), angle = region / 8 * TAU;
      const x = p?.[0] ?? 1300 + Math.cos(angle) * 650 + (hash(g.id) - .5) * 350;
      const y = p?.[1] ?? 900 + Math.sin(angle) * 500 + (hash(g.name) - .5) * 300;
      return {index, game:g, id:g.id, x, y, baseX:x, baseY:y, fromX:x, fromY:y, targetX:x, targetY:y, region, visible:true, popularity:g.popularity || 0};
    });
    this.nodeById = new Map(this.nodes.map(n => [n.id,n]));
    this.cartography?.setBaseline(this.nodes);
    this.classicCartography?.setBaseline(this.nodes,this.cartography?.decorativeBounds?.x);
    this.registeredBackground?.setBaseline(layout?.registeredBackgrounds);
    this.semanticRegions=(layout?.regions || []).map(r=>({...r}));
    this.spatialIndex.rebuild(this.nodes);this.captureSemanticMembers();
    updatePointRevealZooms(this.nodes);this.gpu.setNodes(this.nodes);
    this.refreshNeighbors(!!this.selectedId);this.syncPointStates();
    this.rebuildRegions(); this.resetView(false); this.needsDraw = true;
  }
  setPositions(layout,{immediate=false}={}) {
    const positions = layout?.positions || layout,coordinates=layout?.coordinates;
    if(coordinates&&coordinates.length!==this.nodes.length*2)return;
    if(layout?.regions&&!this.semanticRegions?.length){this.semanticRegions=layout.regions.map(r=>({...r}));this.captureSemanticMembers();}
    for (const n of this.nodes) { const p = coordinates?coordinates.subarray(n.index*2,n.index*2+2):positions[n.id],current=this.nodePosition(n);n.x=current.x;n.y=current.y;n.fromX=current.x;n.fromY=current.y;n.targetX=p&&Number.isFinite(p[0])?p[0]:current.x;n.targetY=p&&Number.isFinite(p[1])?p[1]:current.y;n.flight=null; }
    updatePointRevealZooms(this.nodes);
    if(this.atlasGlobe){
      if(this.projectionMode==='globe'||this.atlasGlobe.amount>0)this.atlasGlobe.updateLayout(this.nodes,!immediate);
      else this.atlasGlobe.layoutDirty=true;
    }
    this.panBounds=null;
    this.updateSemanticCenters();
    this.overviewBounds=null;this.zoomOutBounds=null;this.zoomOutLabelBounds=null;this.fullCategoryAnchors=null;
    if(immediate){
      this.finishLayoutAnimation();
      this.gpu.updateNodes(this.nodes);
      if(this.viewMode==='overview')this.resetView(false);
      this.needsDraw=true;
      return;
    }
    this.beginLayoutAnimation();
    if(this.viewMode==='overview')this.resetView();else this.constrainZoom();
  }
  startEntrance(layout){
    this.entrancePending=false;
    this.needsDraw=true;
    if(layout)this.setPositions(layout,{immediate:true});
    // Canvas fallback can show the finished map without animating thousands of glyphs on the CPU.
    if(this.reducedMotion||!this.gpu.available||!this.nodes.some(node=>node.visible))return;
    if(!layout&&this.viewMode==='overview')this.resetView(false);
    const {left,top,right,bottom}=this.availableRect();
    this.entranceZooming=this.viewMode==='overview';
    const launch={centerX:(left+right)/2,centerY:(top+bottom)/2,width:this.width,height:this.height,
      bendScale:Math.min(right-left,bottom-top)/this.camera.zoom,camera:{...this.camera}};
    for(const node of this.nodes)setFlightPath(node,launch);
    const bounds=viewportBounds(this.camera,this.width,this.height);
    // The generated curve is shared by all lanes and preserves launch timing.
    this.entranceFlight={launch,pattern:generateEntrancePattern(),transform:[1,1,0,0],
      trails:this.spatialIndex.queryLandmarks(bounds,{perCell:1,limit:ENTRANCE_TRAILS,
        predicate:node=>pointRevealOpacity(node.revealZoom,this.camera.zoom)>=MIN_PICK_OPACITY}),pins:null};
    this.beginLayoutAnimation(true);
  }
  beginLayoutAnimation(entrance=false){
    this.animationStart = entrance?null:performance.now(); this.animationDuration = entrance?ENTRANCE_DURATION:this.reducedMotion?1:1100;
    this.entranceAnimating=entrance;
    if(!entrance){this.entranceFlight=null;this.entranceZooming=false;}
    this.layoutAnimating = true;this.layoutProgress=0;this.cpuMotionNodes=null;this.gpu.updateNodes(this.nodes); this.tooltip.hidden=true; this.needsDraw = true;
    this.onLayoutAnimation?.(true);
  }
  finishLayoutAnimation(){
    const wasAnimating=this.layoutAnimating;
    const wasEntrance=this.entranceAnimating;
    this.layoutAnimating=false;
    this.entranceAnimating=false;
    this.entranceFlight=null;
    this.entranceZooming=false;
    this.layoutProgress=1;
    if(this.atlasGlobe)this.atlasGlobe.origins=null;
    this.panBounds=null;
    if(wasEntrance){
      // The entrance only animates the projection. The spatial data is already settled.
      for(const node of this.nodes)node.flight=null;
    }else{
      for(const node of this.nodes){node.x=node.targetX;node.y=node.targetY;}
      this.spatialIndex.rebuild(this.nodes);
    }
    this.refreshNeighbors();
    if(!wasEntrance)this.rebuildRegions();
    this.constrainZoom();
    if(wasAnimating)this.onLayoutAnimation?.(false);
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
    this.invalidateTerrain();
    if(this.entranceFlight)this.entranceFlight.pins=null;
    const unfiltered=!this.layoutAnimating&&this.nodes.every(node=>node.visible!==false);
    const categoryAnchors=unfiltered?(this.fullCategoryAnchors??=findCategoryAnchors(this.nodes)):findCategoryAnchors(this.nodes);
    const anchors=new Map(categoryAnchors.map(anchor=>[anchor.i,anchor]));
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
  setFilter(predicate) {
    for(const node of this.nodes)node.visible=predicate(node.game);
    this.overviewBounds=null;this.cpuMotionNodes=null;
    if(this.viewMode==='overview')this.resetView();
    this.spatialIndex.rebuild(this.nodes);this.refreshNeighbors();
    updatePointRevealZooms(this.nodes);this.gpu.updateNodes(this.nodes);
    this.rebuildRegions();this.hovered=null;this.syncPointStates();this.tooltip.hidden=true;this.needsDraw=true;
  }
  setSelection(game, recommendations=[]) {
    const id=game?.id || null, selectionChanged=id!==this.selectedId;
    this.selectedId=id;
    if(game)this.viewMode='focused';
    this.recommendationIds=recommendations.map(r=>r.game?.id || r.id);
    if(selectionChanged){
      this.neighborPreviewId=null;
      this.refreshNeighbors(true);
    }
    this.syncPointStates();
    this.needsDraw=true;
  }
  refreshNeighbors(selectionChanged=false) {
    const selected=this.nodeById?.get(this.selectedId), previous=this.neighborIds || [];
    let ids=[];
    if(selected?.visible){
      if(this.layoutAnimating){
        // Keep the last settled neighbors during reflow, while respecting new filters.
        if(!selectionChanged)ids=previous.filter(id=>this.nodeById.get(id)?.visible);
      }else if(this.projectionMode==='globe'){
        ids=this.atlasGlobe.neighbors(selected,this.nodes,NEIGHBOR_LIMIT);
      }else if(Number.isFinite(selected.x)&&Number.isFinite(selected.y)){
        const {x,y}=selected, r=NEIGHBOR_RADIUS;
        ids=this.spatialIndex.queryRect({minX:x-r,minY:y-r,maxX:x+r,maxY:y+r})
          .map(index=>this.nodes[index])
          .filter(node=>node.id!==selected.id)
          .map(node=>({id:node.id,distance:(node.x-x)**2+(node.y-y)**2}))
          .filter(node=>node.distance<=r*r)
          .sort((a,b)=>a.distance-b.distance||(a.id<b.id?-1:a.id>b.id?1:0))
          .slice(0,NEIGHBOR_LIMIT)
          .map(node=>node.id);
      }
    }
    if(!selectionChanged&&ids.length===previous.length&&ids.every((id,i)=>id===previous[i]))return;
    this.neighborIds=ids;
    if(!ids.includes(this.neighborPreviewId))this.neighborPreviewId=null;
    this.syncPointStates();
    this.onNeighbors?.(ids.map(id=>this.nodeById.get(id).game));
    this.needsDraw=true;
  }
  setNeighborPreview(id) {
    const next=this.neighborIds.includes(id)?id:null;
    if(next===this.neighborPreviewId)return;
    this.neighborPreviewId=next;
    this.needsDraw=true;
  }
  setPopularityWeight(weight) { this.popularityWeight=weight; this.needsDraw=true; }
  availableRect() {
    const mobile=this.width<=1000,hasSelection=!!this.selectedId,margin=clamp(Math.min(this.width,this.height)*.035,16,42);
    const doc=globalThis.document,origin=this.canvas?.getBoundingClientRect?.()||{left:0,top:0};
    const measured=element=>{
      if(!element||element.hidden||!element.getBoundingClientRect)return null;
      const r=element.getBoundingClientRect();
      return r.width>0&&r.height>0?{left:r.left-origin.left,top:r.top-origin.top,right:r.right-origin.left,bottom:r.bottom-origin.top}:null;
    };
    const header=measured(doc?.querySelector?.('.app-header')),navigation=measured(doc?.querySelector?.('.map-navigation'));
    const refine=doc?.getElementById?.('refine-panel'),detail=doc?.getElementById?.('detail-panel');
    const refineRect=measured(refine),detailRect=measured(detail);
    let left=margin,right=this.width-margin,top=(header?.bottom??(mobile?64:this.width>=1600?84:77))+margin;
    let bottom=navigation?navigation.top-16:this.height-(mobile?116:90);
    if(!mobile){
      if(refineRect)left=refineRect.right+24;
      else if(refine?.classList?.contains('is-open'))left=320;
      if(hasSelection)right=detailRect?detailRect.left-24:this.width-365;
      else {
        const picker=measured(doc?.getElementById?.('theme-panel'));
        if(picker)right=picker.left-24;
      }
    }else if(hasSelection)bottom=Math.min(bottom,detailRect?detailRect.top-20:this.height-335);
    // Even a very short viewport needs a real, positive map viewport instead
    // of the old fabricated 280 × 300 fitting area outside its screen bounds.
    left=clamp(left,0,Math.max(0,this.width-32));right=clamp(right,left+Math.min(32,this.width),this.width);
    top=clamp(top,0,Math.max(0,this.height-32));bottom=clamp(bottom,top+Math.min(32,this.height),this.height);
    return {left,top,right,bottom};
  }
  overviewCamera(bounds,contain=false,fill=.92,rect=this.availableRect(),focus=bounds,scale=1) {
    const {minY,maxY}=bounds;
    const aw=Math.max(rect.right-rect.left,1),ah=Math.max(rect.bottom-rect.top,1);
    // Cover the usable screen on either aspect ratio. A portrait or ultrawide
    // screen crops the longer map axis rather than shrinking every island.
    // Small collections retain a complete overview instead of a huge crop.
    const fit=contain||bounds.count<40?Math.min:Math.max;
    const horizontal=horizontalOverviewFit(bounds,focus,aw,fill);
    const z=clamp(scale*fit(horizontal.zoom,ah*fill/Math.max(maxY-minY,180)),MIN_ZOOM,MAX_ZOOM);
    const x=horizontal.x,half=ah/(2*z);
    const y=focus===bounds?(minY+maxY)/2:clamp((focus.minY+focus.maxY)/2,maxY-half,minY+half);
    const centerX=(rect.left+rect.right)/2, centerY=(rect.top+rect.bottom)/2;
    return {x:x-(centerX-this.width/2)/z,y:y-(centerY-this.height/2)/z,zoom:z};
  }
  zoomOutCamera(rect=this.availableRect()) {
    const bounds=this.zoomOutBounds??=overviewBounds(this.nodes||[],true);
    if(!bounds)return null;
    // The central game area can omit representative category islands. Include
    // their destination anchors and leave room for the screen-sized labels.
    if(this.zoomOutLabelBounds==null){
      const anchors=this.fullCategoryAnchors??=findCategoryAnchors(this.nodes.map(node=>({
        index:node.index,region:node.region,x:node.targetX,y:node.targetY,
      })));
      const labels=anchors.filter(anchor=>anchor.purity>=.6);
      this.zoomOutLabelBounds=labels.length?{
        ...bounds,
        minX:Math.min(bounds.minX,...labels.map(label=>label.x)),
        maxX:Math.max(bounds.maxX,...labels.map(label=>label.x)),
        minY:Math.min(bounds.minY,...labels.map(label=>label.y)),
        maxY:Math.max(bounds.maxY,...labels.map(label=>label.y)),
      }:false;
    }
    if(hasWaypoints(this.theme)&&this.zoomOutLabelBounds){
      return waypointCamera(this,this.zoomOutLabelBounds,rect,.88);
    }
    return this.zoomOutLabelBounds?this.overviewCamera(this.zoomOutLabelBounds,true,.88,rect,bounds,.88):this.overviewCamera(bounds,true,.92,rect);
  }
  minimumZoom(rect) {
    // Refit on demand when the viewport or visible panels change.
    return this.zoomOutCamera(rect)?.zoom??.2;
  }
  isWideOverview(zoom=this.camera.zoom,rect) {
    return this.zoomOutLabelBounds&&zoom<=this.minimumZoom(rect)*1.15;
  }
  navigationBounds() {
    if(this.panBounds)return this.panBounds;
    const nodes=this.nodes||[],bounds=mapNavigationBounds(nodes,this.layoutAnimating&&!this.entranceAnimating);
    const center=bounds&&nodes.length>=40?(this.zoomOutBounds??=overviewBounds(nodes,true)):null;
    if(center){
      // Balance empty margins around the occupied map. A faraway island on one
      // side stays reachable without pulling the camera to that side at wide zooms.
      const x=(center.minX+center.maxX)/2,half=Math.max(x-bounds.minX,bounds.maxX-x);
      bounds.minX=x-half;bounds.maxX=x+half;
    }
    return this.panBounds=bounds;
  }
  constrainPan(camera,rect=this.availableRect()) {
    const bounds=this.navigationBounds();if(!bounds)return camera;
    const axis=(value,min,max,start,end,size)=>{
      const lo=min-(start-size/2)/camera.zoom,hi=max-(end-size/2)/camera.zoom;
      return lo>hi?(lo+hi)/2:clamp(value,lo,hi);
    };
    // The wide star chart and ink landscape need margins for the outer labels.
    // At detail zoom use the same pan limits as all other maps.
    let {minX,maxX,minY,maxY}=bounds;
    if(hasWaypoints(this.theme)&&this.zoomOutLabelBounds){
      const frame=waypointCamera(this,this.zoomOutLabelBounds,rect,.88);
      // Locate the overview center at its own scale, then shrink the extra
      // room as the camera zooms in. An off-center panel must not shift it.
      const center=screenToWorld((rect.left+rect.right)/2,(rect.top+rect.bottom)/2,frame,this.width,this.height);
      const zoom=Math.max(camera.zoom,frame.zoom);
      const halfW=(rect.right-rect.left)/(2*zoom),halfH=(rect.bottom-rect.top)/(2*zoom);
      minX=Math.min(minX,center.x-halfW);maxX=Math.max(maxX,center.x+halfW);
      minY=Math.min(minY,center.y-halfH);maxY=Math.max(maxY,center.y+halfH);
    }
    const x=axis(camera.x,minX,maxX,rect.left,rect.right,this.width);
    const y=axis(camera.y,minY,maxY,rect.top,rect.bottom,this.height);
    return x===camera.x&&y===camera.y?camera:{...camera,x,y};
  }
  cameraAtZoom(camera,zoom,anchor) {
    if(camera.zoom===zoom)return camera;
    if(!anchor){const rect=this.availableRect();anchor={x:(rect.left+rect.right)/2,y:(rect.top+rect.bottom)/2};}
    const world=screenToWorld(anchor.x,anchor.y,camera,this.width,this.height);
    return {x:world.x-(anchor.x-this.width/2)/zoom,y:world.y-(anchor.y-this.height/2)/zoom,zoom};
  }
  openingCamera(wide,rect,clock){
    // Keep the overview centered and finish zooming before the last labels appear.
    if(clock<=0||clock>=.86)return {...wide};
    const phase=clock/.86,arc=Math.sin(Math.PI*phase)**2;
    const anchor={x:(rect.left+rect.right)/2,y:(rect.top+rect.bottom)/2};
    return {...this.cameraAtZoom(wide,Math.min(MAX_ZOOM,wide.zoom*(1+.08*arc)),anchor)};
  }
  takeCameraControl(){
    if(!this.entranceZooming&&!this.focusMotion)return;
    this.entranceZooming=false;
    this.focusMotion=null;
    this.targetCamera={...this.camera};
  }
  constrainZoom({reframeOverview=false}={}) {
    if(reframeOverview&&this.viewMode==='overview'){
      this.fitOverview({animate:true,wide:this.overviewFrame?.wide});
      return;
    }
    const minimum=this.minimumZoom();
    if(this.focusMotion)this.focusMotion.minimum=minimum;
    const rect=this.availableRect();
    for(const key of ['camera','targetCamera']){
      if(this[key].zoom<minimum)this[key]=this.cameraAtZoom(this[key],minimum);
      this[key]=this.constrainPan(this[key],rect);
    }
    this.needsDraw=true;
  }
  syncOverview(rect){
    // Panels, fonts and the tour can settle after the opening camera was set.
    // Use the very same frame as the artwork, without taking over a user's pan.
    const frame=this.overviewFrame;
    if(this.viewMode!=='overview'||!frame)return;
    if(frame.theme===this.theme&&frame.left===rect.left&&frame.right===rect.right&&
       frame.top===rect.top&&frame.bottom===rect.bottom)return;
    this.fitOverview({rect,wide:frame.wide});
  }
  resetView(animate=true,fromControl=false) {
    if(fromControl&&this.projectionMode==='globe'){
      this.atlasGlobe.reset(!animate||this.reducedMotion);
      this.needsDraw=true;
      return;
    }
    if(fromControl)this.entranceZooming=false;
    this.fitOverview({animate});
  }
  fitOverview({animate=false,wide=false,rect=this.availableRect()}={}) {
    if(this.entranceFlight)this.entranceFlight.pins=null;
    this.focusMotion=null;
    if(!this.nodes.length) return;
    const bounds=this.overviewBounds??=overviewBounds(this.nodes);if(!bounds)return;
    const floor=this.zoomOutCamera(rect),minimum=floor?.zoom??.2;
    // Keep remote category labels in view when the whole catalog is shown.
    const labelBounds=bounds.count===this.nodes.length&&this.zoomOutLabelBounds;
    const overview=labelBounds&&hasWaypoints(this.theme)?waypointCamera(this,labelBounds,rect):
      labelBounds?this.overviewCamera(labelBounds,true,.88,rect,bounds):this.overviewCamera(bounds,true,.92,rect);
    const camera=wide&&labelBounds?floor:overview;
    this.targetCamera=this.cameraAtZoom(camera,Math.max(camera.zoom,minimum));
    if(camera.zoom<this.targetCamera.zoom){
      // Sparse filters can span distant islands. At the zoom-out limit, keep
      // a real match in view instead of centering empty space between them.
      const x=(bounds.minX+bounds.maxX)/2,y=(bounds.minY+bounds.maxY)/2;
      let nearest=null,distance=Infinity;
      for(const node of this.nodes){
        if(node.visible===false)continue;
        const d=(node.targetX-x)**2+(node.targetY-y)**2;
        if(d<distance){nearest=node;distance=d;}
      }
      if(nearest){this.targetCamera.x+=nearest.targetX-x;this.targetCamera.y+=nearest.targetY-y;}
    }
    this.targetCamera=this.constrainPan(this.targetCamera,rect);
    this.overviewZoom=Math.max(overview.zoom,minimum);
    this.overviewFrame={...rect,theme:this.theme,wide};
    this.viewMode='overview';
    if(!animate)this.camera={...this.targetCamera};
    this.needsDraw=true;
  }
  focusGame(id, zoom) {
    const node=this.nodeById.get(id); if(!node) return;
    this.entranceZooming=false;
    this.focusMotion=null;
    this.viewMode='focused';
    const rect=this.availableRect();
    const neighbors=[];
    if(zoom==null&&id===this.selectedId){
      const ids=new Set([...(this.neighborIds??[]),...(this.recommendationIds??[]).slice(0,8)]);
      for(const nearbyId of ids){
        const nearby=this.nodeById.get(nearbyId);
        if(nearby?.visible&&nearby!==node)neighbors.push(nearby);
      }
    }
    if(this.projectionMode==='globe'){
      if(zoom==null)this.atlasGlobe.focusGame(node,neighbors,rect,this.reducedMotion);
      else this.atlasGlobe.centerOnNode(node,Math.max(1.15,this.atlasGlobe.zoom),this.reducedMotion);
    }
    const offsets=neighbors.map(nearby=>({x:nearby.targetX-node.targetX,y:nearby.targetY-node.targetY}))
      .filter(({x,y})=>Math.hypot(x,y)<=NEIGHBOR_RADIUS);
    const minimum=Math.max(3,this.camera.zoom,this.targetCamera.zoom);
    const minimumZoom=this.minimumZoom(rect);
    const z=clamp(zoom??gameFocusZoom(offsets,rect,minimum,MAX_ZOOM),minimumZoom,MAX_ZOOM);
    const anchor={x:(rect.left+rect.right)/2,y:(rect.top+rect.bottom)/2};
    const target=this.constrainPan({x:node.targetX-(anchor.x-this.width/2)/z,y:node.targetY-(anchor.y-this.height/2)/z,zoom:z},rect);
    if(zoom==null){
      if(this.reducedMotion)this.camera={...target};
      else{
        const from={...this.camera},atCurrentZoom=this.cameraAtZoom(target,from.zoom,anchor);
        const distance=Math.hypot(atCurrentZoom.x-from.x,atCurrentZoom.y-from.y)/Math.max(1,Math.min(rect.right-rect.left,rect.bottom-rect.top));
        this.focusMotion={from,anchor,minimum:minimumZoom,track:createFocusMotion(from.zoom,z,distance,minimumZoom)};
      }
    }
    this.targetCamera=target;
    this.needsDraw=true;
  }
  focusNeighbors() {
    if(!this.neighborIds.length||this.layoutAnimating)return false;
    const selected=this.nodeById.get(this.selectedId);
    const nodes=[selected,...this.neighborIds.map(id=>this.nodeById.get(id))];
    if(this.projectionMode==='globe'){
      this.atlasGlobe.frame(nodes,this.reducedMotion);this.needsDraw=true;
      return true;
    }
    const xs=nodes.map(node=>node.x),ys=nodes.map(node=>node.y);
    const minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys),maxY=Math.max(...ys);
    const rect=this.availableRect();
    const panel=globalThis.document?.getElementById?.('map-neighbors');
    if(panel&&!panel.hidden){
      const origin=this.canvas.getBoundingClientRect(), bounds=panel.getBoundingClientRect();
      const top=bounds.top-origin.top, right=bounds.right-origin.left;
      if(right>rect.left&&bounds.left-origin.left<rect.right&&top<rect.bottom&&bounds.bottom-origin.top>rect.top){
        const above=top-16-rect.top, beside=rect.right-right-16;
        if(above>=96)rect.bottom=top-16;
        else if(beside>=128)rect.left=right+16;
      }
    }
    const width=rect.right-rect.left,height=rect.bottom-rect.top;
    const zoom=clamp(Math.min(
      Math.max(16,width-80)/Math.max(.01,maxX-minX),
      Math.max(16,height-100)/Math.max(.01,maxY-minY)
    ),this.minimumZoom(),MAX_ZOOM);
    this.viewMode='focused';
    this.focusMotion=null;
    this.targetCamera=this.constrainPan({
      x:(minX+maxX)/2-((rect.left+rect.right)/2-this.width/2)/zoom,
      y:(minY+maxY)/2-((rect.top+rect.bottom)/2-this.height/2)/zoom,
      zoom,
    },rect);
    this.needsDraw=true;
    return true;
  }
  focusCategory(index) {
    if(!Number.isInteger(index)||index<0||index>=MAP_CATEGORIES.length)return false;
    // Follow the representative neighborhood, including its new destination
    // when preferences are still reshaping the map.
    const regions=this.layoutAnimating?findCategoryAnchors(this.nodes.map(n=>({...n,x:n.targetX,y:n.targetY}))):this.regions;
    const region=regions.find(r=>r.i===index),node=region&&this.nodes[region.anchorIndex];
    if(!node||!node.visible)return false;
    this.focusGame(node.id,Math.max(.9,(this.overviewZoom||0)*1.35));
    return true;
  }
  zoom(factor,anchor) {
    if(!Number.isFinite(factor)||factor<=0)return;
    if(this.projectionMode==='globe'){
      this.atlasGlobe.scale(factor,this.reducedMotion);this.needsDraw=true;
      return;
    }
    this.takeCameraControl();
    const rect=this.availableRect();
    const overview=this.zoomOutCamera(rect),minimum=overview?.zoom??.2;
    const z=clamp(this.targetCamera.zoom*factor,minimum,MAX_ZOOM);
    // Keep the zoom anchor for filtered maps and selected games; their visible
    // area can be on a distant island outside the full category overview.
    const reframe=factor<1&&z===minimum&&this.zoomOutLabelBounds&&!this.selectedId&&this.nodes.every(node=>node.visible!==false);
    if(reframe){this.fitOverview({animate:true,rect,wide:true});return;}
    if(z===this.targetCamera.zoom)return;
    if(!anchor)anchor={x:(rect.left+rect.right)/2,y:(rect.top+rect.bottom)/2};
    const camera=this.constrainPan(this.cameraAtZoom(this.targetCamera,z,anchor),rect);
    if(camera.x===this.targetCamera.x&&camera.y===this.targetCamera.y&&camera.zoom===this.targetCamera.zoom)return;
    this.viewMode='manual';
    this.targetCamera=camera;
    this.needsDraw=true;
  }
  toScreen(x,y,camera=this.camera) {return worldToScreen(x,y,camera,this.width,this.height);}
  toWorld(x,y) {return screenToWorld(x,y,this.camera,this.width,this.height);}
  nodePosition(n){
    if(!this.layoutAnimating)return n;
    if(this.entranceAnimating)return flightPosition(n,this.layoutProgress,this.entranceFlight);
    return {x:lerp(n.fromX,n.targetX,this.layoutProgress),y:lerp(n.fromY,n.targetY,this.layoutProgress)};
  }
  screenNode(n){const p=this.nodePosition(n);return this.toScreen(p.x,p.y);}
  syncPointStates(){
    const entries=new Map();
    for(const id of this.neighborIds||[]){const node=this.nodeById.get(id);if(node)entries.set(node.index,4);}
    for(const id of this.recommendationIds.slice(0,8)){const n=this.nodeById.get(id);if(n)entries.set(n.index,1);}
    if(this.hovered)entries.set(this.hovered.index,3);const selected=this.nodeById.get(this.selectedId);if(selected)entries.set(selected.index,2);
    this.gpu?.setStates([...entries]);
  }
  installEvents() {
    const c=this.canvas,pointers=new Map();
    let origin,gestureRect,touch,moved,dragged,minimum,orbit=false;
    const point=e=>({x:e.clientX-origin.left,y:e.clientY-origin.top});
    const farEnough=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y)>=(touch?6:3);
    const pinch=()=>{
      const [a,b]=pointers.values();
      return {x:(a.x+b.x)/2,y:(a.y+b.y)/2,distance:Math.max(1,Math.hypot(a.x-b.x,a.y-b.y)),angle:Math.atan2(b.y-a.y,b.x-a.x)};
    };
    const moveCamera=(from,to,zoom=this.camera.zoom)=>{
      if(from.x===to.x&&from.y===to.y&&zoom===this.camera.zoom)return;
      if(this.projectionMode==='globe'){
        this.atlasGlobe.rotate(to.x-from.x,to.y-from.y,gestureRect,orbit);
        this.pointerMoving=true;this.needsDraw=true;
        return;
      }
      const world=this.toWorld(from.x,from.y);
      this.takeCameraControl();
      this.viewMode='manual';
      this.camera=this.constrainPan({x:world.x-(to.x-this.width/2)/zoom,y:world.y-(to.y-this.height/2)/zoom,zoom},gestureRect);
      this.targetCamera={...this.camera};
      this.pointerMoving=true;
      this.needsDraw=true;
    };
    const clearHover=()=>{
      this.hoverPoint=null;
      if(this.hovered){this.hovered=null;this.syncPointStates();this.onHover?.(null);this.needsDraw=true;}
      this.tooltip.hidden=true;
    };
    c.addEventListener('pointerdown',e=>{
      const isTouch=e.pointerType==='touch';
      if(e.button!==0||(pointers.size&&(!touch||!isTouch)))return;
      if(!pointers.size){
        origin=c.getBoundingClientRect();
        gestureRect=this.availableRect();
        touch=isTouch;
        moved=false;
        dragged=false;
        // In Plain's 3D view, Shift or Alt turns a drag into an orbit.
        orbit=e.shiftKey||e.altKey;
        if(this.projectionMode==='globe')this.atlasGlobe.grab?.();
        clearHover();
        c.style.cursor='grabbing';
      }
      pointers.set(e.pointerId,point(e));
      c.setPointerCapture(e.pointerId);
      if(pointers.size===2){
        moved=true;
        minimum=this.minimumZoom(gestureRect);
      }
    });
    c.addEventListener('pointermove',e=>{
      const previous=pointers.get(e.pointerId);
      if(!previous){
        if(!pointers.size&&e.pointerType!=='touch'){this.hoverPoint={x:e.clientX,y:e.clientY};this.scheduleFrame();}
        return;
      }
      const next=point(e);
      if(pointers.size>1){
        const from=pinch();
        pointers.set(e.pointerId,next);
        const to=pinch();
        if(this.projectionMode==='globe'){
          this.atlasGlobe.scale(to.distance/from.distance,true);
          // A two-finger twist turns Plain's 3D view.
          this.atlasGlobe.twist?.(-(to.angle-from.angle));
          moveCamera(from,to);this.needsDraw=true;
          return;
        }
        const zoom=clamp(this.camera.zoom*to.distance/from.distance,minimum,MAX_ZOOM);
        moveCamera(from,to,zoom);
      }else if(moved||farEnough(previous,next)){
        moved=true;
        dragged=true;
        pointers.set(e.pointerId,next);
        moveCamera(previous,next);
      }
    });
    const finishPointer=(e,maySelect)=>{
      const previous=pointers.get(e.pointerId);
      if(!previous)return;
      pointers.delete(e.pointerId);
      if(pointers.size)return;
      c.style.cursor='grab';
      // Plain's 3D view keeps a released drag gliding for a moment.
      if(this.projectionMode==='globe'&&maySelect&&dragged&&this.atlasGlobe.release?.(this.reducedMotion))this.needsDraw=true;
      if(this.pointerMoving){
        this.pointerMoving=false;this.needsDraw=true;
        if(maySelect&&dragged)c.dispatchEvent?.(new Event('map-pan'));
      }
      if(maySelect&&!moved){
        const at=point(e),node=!farEnough(previous,at)&&this.hitTest(at.x,at.y);
        if(node)this.onSelect?.(node.game);
      }
    };
    c.addEventListener('pointerup',e=>finishPointer(e,true));
    c.addEventListener('pointercancel',e=>finishPointer(e,false));
    c.addEventListener('lostpointercapture',e=>finishPointer(e,false));
    c.addEventListener('pointerleave',()=>{
      if(!pointers.size){clearHover();c.style.cursor='grab';}
    });
    c.addEventListener('wheel',e=>{e.preventDefault();const r=c.getBoundingClientRect();this.zoom(Math.exp(clamp(-e.deltaY*.0013,-20,20)),{x:e.clientX-r.left,y:e.clientY-r.top});},{passive:false});
    c.addEventListener('keydown',e=>{
      if(e.key==='+'||e.key==='=')this.zoom(1.3);
      else if(e.key==='-')this.zoom(1/1.3);
      else if(e.key==='Home')this.resetView(true,true);
      else{
        const direction={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,1],ArrowDown:[0,-1]}[e.key];
        if(!direction)return;
        const [horizontal,vertical]=direction;
        if(this.projectionMode==='globe')this.atlasGlobe.turn(horizontal,vertical,this.reducedMotion);
        else{
          this.takeCameraControl();this.viewMode='manual';
          const step=90/this.camera.zoom;
          this.targetCamera.x+=horizontal*step;this.targetCamera.y-=vertical*step;
          this.targetCamera=this.constrainPan(this.targetCamera);
        }
        c.dispatchEvent?.(new Event('map-pan'));
      }
      e.preventDefault();this.needsDraw=true;
    });
  }
  hitTest(x,y) {
    if(this.layoutAnimating||this.entrancePending)return null;
    if(this.atlasGlobe?.transition)return null;
    if(this.projectionMode==='globe')return this.atlasGlobe.hitTest(x,y);
    const world=this.toWorld(x,y),maxRadius=Math.max(20,pointRadiusBounds(this.camera.zoom)[1]+6)/this.camera.zoom;
    const activeIds=new Set(this.recommendationIds.slice(0,8));
    const index=this.spatialIndex.nearest(world.x,world.y,maxRadius,(n,index)=>{
      if(!this.gpu.available&&this.cpuVisibleIndices&&!this.cpuVisibleIndices.has(index))return false;
      const selected=n.id===this.selectedId,state=selected?2:n.id===this.hovered?.id?3:activeIds.has(n.id)?1:0;
      if(!state&&!this.neighborIds?.includes(n.id)&&pointRevealOpacity(n.revealZoom,this.camera.zoom)<MIN_PICK_OPACITY)return false;
      const radius=Math.max(selected?20:Math.max(7,3+n.popularity*9),pointRadius(n.popularity,this.camera.zoom,this.popularityWeight??.58,state)+3)/this.camera.zoom;
      return (n.x-world.x)**2+(n.y-world.y)**2<=radius*radius;
    });
    return index<0?null:this.nodes[index];
  }
  updateHover(x,y) {
    const n=this.hitTest(x,y);
    if(n?.id!==this.hovered?.id){
      this.hovered=n;this.syncPointStates();this.needsDraw=true;this.onHover?.(n?.game || null);
      if(n)this.tooltip.innerHTML=`<strong>${escapeHTML(n.game.name)}</strong><span>${n.game.year || 'Year unavailable'} · ${n.game.rating == null?'Unrated':Math.round(n.game.rating)+'% positive'}</span>`;
    }
    if(!n){this.tooltip.hidden=true;this.canvas.style.cursor='grab';return;}
    this.canvas.style.cursor='pointer';this.tooltip.hidden=false;
    this.tooltip.style.left=`${clamp(x+15,10,this.width-240)}px`;this.tooltip.style.top=`${clamp(y-63,82,this.height-90)}px`;
  }
  tick(t) {
    if(this.hoverPoint){
      const {x,y}=this.hoverPoint,origin=this.canvas.getBoundingClientRect();
      this.hoverPoint=null;
      this.updateHover(x-origin.left,y-origin.top);
      // Tooltip motion alone does not change the map.
      if(!this.needsDraw&&this.lastFrameTime==null&&!this.layoutAnimating)return;
    }
    const rect=this.availableRect();
    this.syncOverview(rect);
    const target=this.constrainPan(this.targetCamera,rect);
    let moving=target!==this.targetCamera;this.targetCamera=target;
    if(this.layoutAnimating){
      this.animationStart??=t;
      const raw=clamp((t-this.animationStart)/this.animationDuration,0,1);
      this.layoutProgress=this.entranceAnimating?raw:1-Math.pow(1-raw,3);
      moving=true;
      if(this.entranceZooming&&this.viewMode==='overview')this.camera=this.openingCamera(target,rect,raw);
      // Subtracting fractional timestamps can put the final frame just below 1.
      if(t>=this.animationStart+this.animationDuration)this.finishLayoutAnimation();
    }
    if(this.focusMotion){
      const {from,anchor,minimum,track}=this.focusMotion;
      const {pan,zoom,done}=stepFocusMotion(track,t);
      if(done){
        this.camera={...target};
        this.focusMotion=null;
      }else{
        const scale=Math.max(zoom,minimum);
        const start=this.cameraAtZoom(from,scale,anchor),end=this.cameraAtZoom(target,scale,anchor);
        this.camera=this.constrainPan({x:lerp(start.x,end.x,pan),y:lerp(start.y,end.y,pan),zoom:scale},rect);
        moving=true;
      }
    }else if(!this.entranceZooming||this.viewMode!=='overview'){
      const elapsed=clamp(t-(this.lastFrameTime??t-FRAME_MS),0,50),ease=this.reducedMotion?1:1-Math.pow(.87,elapsed/FRAME_MS);
      for(const k of ['x','y','zoom']){const diff=this.targetCamera[k]-this.camera[k];if(Math.abs(diff)>(k==='zoom' ? .0001 : .05)){this.camera[k]=lerp(this.camera[k],this.targetCamera[k],ease);moving=true;}else this.camera[k]=this.targetCamera[k];}
      const camera=this.constrainPan(this.camera,rect);if(camera!==this.camera){this.camera=camera;moving=true;}
    }
    if(this.entranceFlight){
      // The opening zoom only pushes inward from the wide view.
      const wide=this.entranceZooming&&this.viewMode==='overview'?target:this.camera;
      this.entranceFlight.transform=launchTransform(this.entranceFlight.launch,wide,this.width,this.height);
    }
    const folding=this.projectionTransitioning;
    if(this.atlasGlobe?.tick(t))moving=true;
    const wasMoving=this.lastFrameTime!=null;
    this.lastFrameTime=moving?t:null;
    if(this.needsDraw||moving||wasMoving){this.needsDraw=false;this.draw(t,rect,moving||this.pointerMoving);}
    if(folding&&!this.projectionTransitioning)this.onProjectionSettled?.(this.projectionMode);
    if(moving)this.scheduleFrame();
  }
  drawGrid(ctx) {
    if(hasWaypoints(this.theme)||CLASSIC_THEMES.includes(this.theme))return;
    if(CARTOGRAPHIC_THEMES.includes(this.theme)&&this.theme!=='sheikah')return;
    const p=this.palette,z=this.camera.zoom;ctx.strokeStyle=p.grid;ctx.globalAlpha=this.theme==='atlas'?.09:this.theme==='night-city'?.28:this.theme==='plain'?.7:.55;ctx.lineWidth=.65;
    if(this.theme==='sheikah')ctx.globalAlpha=.15;
    let spacing=this.theme==='night-city'?150:this.theme==='wasteland'?175:this.theme==='plain'?120:200;
    // Keep distant overviews cheap and legible across the full zoom range.
    while(spacing*z<60)spacing*=2;
    const tl=this.toWorld(0,0),br=this.toWorld(this.width,this.height);
    for(let x=Math.floor(tl.x/spacing)*spacing;x<br.x;x+=spacing){const px=this.toScreen(x,0).x;ctx.beginPath();ctx.moveTo(px,0);ctx.lineTo(px,this.height);ctx.stroke();}
    for(let y=Math.floor(tl.y/spacing)*spacing;y<br.y;y+=spacing){const py=this.toScreen(0,y).y;ctx.beginPath();ctx.moveTo(0,py);ctx.lineTo(this.width,py);ctx.stroke();}
    if(this.theme==='plain'){
      // Square nodes where grid lines cross. A plain sheet keeps one quiet mark.
      ctx.fillStyle=p.muted;ctx.globalAlpha=.55;
      for(let x=Math.floor(tl.x/spacing)*spacing;x<br.x;x+=spacing)for(let y=Math.floor(tl.y/spacing)*spacing;y<br.y;y+=spacing){const pt=this.toScreen(x,y);ctx.fillRect(Math.round(pt.x)-1.5,Math.round(pt.y)-1.5,3,3);}
    }
    if(this.theme==='wasteland'){
      ctx.strokeStyle=p.accent;ctx.globalAlpha=.22;
      for(let x=Math.floor(tl.x/(spacing*2))*spacing*2;x<br.x;x+=spacing*2)for(let y=Math.floor(tl.y/(spacing*2))*spacing*2;y<br.y;y+=spacing*2){const pt=this.toScreen(x,y);ctx.beginPath();ctx.moveTo(pt.x-3,pt.y);ctx.lineTo(pt.x+3,pt.y);ctx.moveTo(pt.x,pt.y-3);ctx.lineTo(pt.x,pt.y+3);ctx.stroke();}
    }
    ctx.globalAlpha=1;
  }
  labelObstacles(showIntro) {
    // A handful of UI rectangles, never one DOM element per game or label.
    const origin=this.canvas.getBoundingClientRect(),rects=[];
    const selectors='.app-header,.floating-panel:not([hidden]),.map-navigation,.map-legend,.category-legend[open] .category-list,#map-neighbors:not([hidden]),#layout-status,.map-status';
    const elements=[...document.querySelectorAll(selectors)];
    if(showIntro){const intro=document.querySelector('.map-intro');if(intro)elements.push(intro);}
    for(const element of elements){const r=element.getBoundingClientRect();if(r.width&&r.height)rects.push({x:r.left-origin.left-8,y:r.top-origin.top-8,w:r.width+16,h:r.height+16});}
    return rects;
  }
  drawCategoryLabels(ctx,occupied,{camera=this.camera,measureOnly=false,rect}={}) {
    if(this.layoutAnimating&&!this.entranceAnimating)return;
    const entering=this.entranceAnimating&&!measureOnly;
    const wideView=this.isWideOverview(camera.zoom,rect);
    if(hasWaypoints(this.theme)&&!measureOnly&&camera.zoom<=this.minimumZoom(rect)*1.42){
      const regions=this.regions.filter(r=>(r.purity??1)>=.6&&(!entering||this.layoutProgress>=.75+r.i*ENTRANCE_WAVE_GAP));
      drawWaypoints(ctx,this,regions,rect||this.availableRect(),occupied);
      return;
    }
    const compactOverview=wideView&&this.width<360;
    const detail=wideView?0:clamp((camera.zoom-.5)/.8,0,1);
    const overviewSize=compactOverview?13:this.width<1000?14:16;
    const size=lerp(overviewSize,11,detail);
    ctx.save();ctx.textAlign='center';ctx.textBaseline='middle';ctx.letterSpacing='0px';
    const overlaps=rect=>occupied.some(o=>rect.x<o.x+o.w+5&&rect.x+rect.w>o.x-5&&rect.y<o.y+o.h+5&&rect.y+rect.h>o.y-5);
    // Broad categories remain visible alongside the more specific island names.
    const categories=(this.regions||[]).filter(region=>(region.purity??1)>=.6&&(!entering||this.layoutProgress>=.75+region.i*ENTRANCE_WAVE_GAP));
    const islands=entering?[]:this.semanticRegions||[];
    // On narrow screens, place labels with less room near the edges first.
    if(compactOverview)categories.sort((a,b)=>Math.abs(b.x-camera.x)-Math.abs(a.x-camera.x));
    for(const r of (detail<.5?[...categories,...islands]:[...islands,...categories])){
      const fontSize=size+(r.category?1.5:0);
      const fontWeight=r.category&&(this.theme==='elden-ring'||this.theme==='tsushima'||this.theme==='frontier')?600:r.category||detail<.5?700:600;
      ctx.font=`${fontWeight} ${fontSize}px ${(r.category&&this.theme!=='frontier'?this.fontDisplay:this.fontUI)||DEFAULT_UI_FONT}`;
      const anchor=this.toScreen(r.x,r.y,camera),pt=r.category?anchor:this.toScreen(r.x,r.y-(r.ry || 35)*.8,camera);
      if(anchor.x<-20||anchor.x>this.width+20||anchor.y<70||anchor.y>this.height-30)continue;
      const lines=[];let line='';
      for(const word of r.label.split(' ')){const next=line?`${line} ${word}`:word;if(line&&ctx.measureText(next).width>160){lines.push(line);line=word;}else line=next;}
      if(line)lines.push(line);
      const lineHeight=fontSize*1.18,width=Math.max(...lines.map(s=>ctx.measureText(s).width))+16,height=lines.length*lineHeight+10;
      // On the widest view, use short leaders when the titles cannot fit on
      // their anchors. The anchors themselves still mark actual game locations.
      const categoryOffsets=wideView?CATEGORY_LABEL_OFFSETS.map(([dx,dy])=>[dx*(width/2+10),dy*(height+8)]):[[0,0]];
      const offsets=r.category?categoryOffsets:[[0,-12],[0,18],[-45,-16],[45,-16],[-65,22],[65,22],[0,-48],[0,54],[-95,-35],[95,-35]];
      let placement;
      for(const [dx,dy] of offsets){
        const x=wideView&&r.category?clamp(pt.x+dx,14+width/2,this.width-14-width/2):pt.x+dx;
        const y=wideView&&r.category?clamp(pt.y+dy,82+height/2,this.height-40-height/2):pt.y+dy;
        const rect={x:x-width/2,y:y-height/2,w:width,h:height};
        if(rect.x<14||rect.x+width>this.width-14||rect.y<82||rect.y+height>this.height-40||overlaps(rect))continue;
        placement={x,y,rect};break;
      }
      if(!placement)continue;
      const {x,y,rect}=placement;occupied.push(rect);
      if(measureOnly)continue;
      if(r.category?(x!==anchor.x||y!==anchor.y):Math.hypot(x-anchor.x,y-anchor.y)>40){
        ctx.globalAlpha=r.category?.65:.22;ctx.strokeStyle=this.palette.muted;ctx.lineWidth=.8;ctx.beginPath();ctx.moveTo(anchor.x,anchor.y);
        ctx.lineTo(r.category?clamp(anchor.x,rect.x,rect.x+width):x,r.category?clamp(anchor.y,rect.y,rect.y+height):y);ctx.stroke();
      }
      if(r.category){drawThemeLabelPlate(ctx,this.theme,x,y,width,height,this.palette);drawClassicLabelPlate(ctx,this.theme,x,y,width,height,this.palette);}
      ctx.globalAlpha=lerp(r.category?.95:.98,r.category?.34:.58,detail);ctx.lineJoin='round';ctx.lineWidth=5;ctx.strokeStyle=this.palette.bg;ctx.fillStyle=r.category?(CLASSIC_THEMES.includes(this.theme)||this.theme==='skyrim'||this.theme==='elden-ring'||this.theme==='tsushima'?this.palette.text:this.palette.clusters[r.i]):this.theme==='plain'?this.palette.muted:this.palette.text;
      for(let i=0;i<lines.length;i++){const baseline=y+(i-(lines.length-1)/2)*lineHeight;ctx.strokeText(lines[i],x,baseline);ctx.fillText(lines[i],x,baseline);}
    }
    ctx.restore();
  }
  selectedIconRect(node,pt,zoom){
    const size=pointRadius(node.popularity,zoom,this.popularityWeight??.58,2);
    return {x:pt.x-18,y:pt.y-Math.max(24,size+22)-18,w:36,h:36};
  }
  themePins(camera,obstacles){
    const project=(x,y)=>this.toScreen(x,y,camera);
    return placeThemeIcons([...(this.regions||[]),...(this.terrainRegions||[]).slice(0,16)],project,{width:this.width,height:this.height,obstacles});
  }
  drawThemePins(ctx,occupied,chrome,selected,rect){
    const entry=this.entranceFlight;
    if(hasWaypoints(this.theme)||(this.layoutAnimating&&!entry)||this.camera.zoom>3.1)return;
    if(!entry){
      for(const pin of this.themePins(this.camera,occupied)){
        if(this.themeIcons?.draw(ctx,this.theme,pin.x,pin.y,pin.size,pin.variant,false,this.dpr))occupied.push(pin.rect);
      }
      return;
    }
    const wide=this.targetCamera;
    const key=[wide.x,wide.y,wide.zoom,selected?.id,selected?.visible,...chrome.flatMap(({x,y,w,h})=>[x,y,w,h])].join(',');
    if(entry.pins?.key!==key){
      // Lay out the whole label layer so the traveling pins land in the same gaps.
      const obstacles=[...chrome];
      if(selected?.visible){
        const pt=this.toScreen(selected.targetX,selected.targetY,wide);
        obstacles.push(this.selectedIconRect(selected,pt,wide.zoom));
      }
      this.drawCategoryLabels(ctx,obstacles,{camera:wide,measureOnly:true,rect});
      const routes=this.themePins(wide,obstacles).map(pin=>{
        const {marker,variant}=pin;
        const region=marker.category?marker.i:(marker.cartographyAnchor?.i??variant%MAP_CATEGORIES.length);
        return {pin,route:setFlightPath({id:`pin:${marker.category?'category':'region'}:${marker.i??variant}`,region,targetX:marker.x,targetY:marker.y},entry.launch)};
      });
      entry.pins={key,routes};
    }
    for(const {pin,route} of entry.pins.routes){
      if(this.layoutProgress<=route.flight.delay)continue;
      const position=flightPosition(route,this.layoutProgress,entry);
      const point=this.toScreen(position.x,position.y),x=point.x,y=point.y-THEME_PIN_OFFSET,half=pin.size/2;
      if(x<-half||x>this.width+half||y<-half||y>this.height+half)continue;
      if(this.themeIcons?.draw(ctx,this.theme,x,y,pin.size,pin.variant,false,this.dpr))occupied.push({x:x-half,y:y-half,w:pin.size,h:pin.size});
    }
  }
  drawNeighborRings(ctx,selected,activeIds) {
    if(!selected?.visible||!this.neighborIds.length)return;
    const marker=(node,state,padding)=>({
      ...this.screenNode(node),
      id:node.id,
      radius:pointRadius(node.popularity,this.camera.zoom,this.popularityWeight??.58,state)+padding,
    });
    const origin=marker(selected,2,6),groups=[[origin]];
    let preview=null;
    for(const id of this.neighborIds){
      const node=this.nodeById.get(id);
      if(!node?.visible)continue;
      const active=activeIds.has(id), hovered=this.hovered?.id===id;
      const mark=marker(node,hovered?3:active?1:0,active||hovered?6:3);
      if(id===this.neighborPreviewId)preview=mark;
      // Keep distinct centers readable even when deep zoom grows the dot glyphs.
      const overlapping=groups.filter(group=>group.some(point=>
        Math.hypot(point.x-mark.x,point.y-mark.y)<Math.min(16,Math.max(point.radius,mark.radius)+Math.min(point.radius,mark.radius)*.35)
      ));
      if(!overlapping.length){groups.push([mark]);continue;}
      const group=overlapping[0];
      group.push(mark);
      for(const other of overlapping.slice(1)){
        group.push(...other);
        groups.splice(groups.indexOf(other),1);
      }
    }
    ctx.save();
    ctx.setLineDash([2,3]);
    const ring=(x,y,radius,highlight=false)=>{
      ctx.beginPath();ctx.arc(x,y,radius,0,TAU);
      ctx.lineWidth=highlight?3.5:3;ctx.strokeStyle=this.palette.bg;ctx.globalAlpha=.65;ctx.stroke();
      ctx.lineWidth=highlight?1.8:1.25;ctx.strokeStyle=this.palette.text;ctx.globalAlpha=highlight?1:.72;ctx.stroke();
    };
    for(const group of groups){
      if(group.length===1){
        const [point]=group;
        if(point!==origin)ring(point.x,point.y,point.radius);
        continue;
      }
      const x=group.reduce((sum,point)=>sum+point.x,0)/group.length;
      const y=group.reduce((sum,point)=>sum+point.y,0)/group.length;
      const radius=Math.max(...group.map(point=>Math.hypot(point.x-x,point.y-y)+point.radius))+4;
      ring(x,y,radius);
    }
    if(preview)ring(preview.x,preview.y,preview.radius+2,true);
    ctx.restore();
  }
  drawEntranceTrails(ctx){
    const clock=this.layoutProgress;
    const entry=this.entranceFlight;
    ctx.save();ctx.lineCap='round';
    for(const index of entry.trails){
      const node=this.nodes[index],age=clock-node.flight.delay;
      if(!node.visible||age<=0||age>=ENTRANCE_FLIGHT_SPAN)continue;
      const head=this.screenNode(node);
      if(head.x<0||head.y<0||head.x>this.width||head.y>this.height)continue;
      const mid=flightPosition(node,clock-.018,entry),tail=flightPosition(node,clock-.046,entry);
      const b=this.toScreen(mid.x,mid.y),a=this.toScreen(tail.x,tail.y);
      if(Math.hypot(head.x-a.x,head.y-a.y)<4)continue;
      ctx.strokeStyle=this.palette.clusters[node.region];
      ctx.globalAlpha=.32;ctx.lineWidth=.7;
      ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();
      ctx.globalAlpha=.8;ctx.lineWidth=1.25;
      ctx.beginPath();ctx.moveTo(b.x,b.y);ctx.lineTo(head.x,head.y);ctx.stroke();
    }
    ctx.restore();
  }
  drawTerrainLayer(rect) {
    const {camera:{x,y,zoom},width,height,dpr,layoutAnimating}=this;
    const frame=`${x},${y},${zoom},${width},${height},${dpr},${layoutAnimating},${rect.left},${rect.top},${rect.right},${rect.bottom}`;
    if(frame===this.terrainFrame)return;
    this.terrainFrame=frame;
    this.terrainPainted=true;
    const ctx=this.terrainCtx,p=this.palette;ctx.setTransform(dpr,0,0,dpr,0,0);ctx.fillStyle=p.bg;ctx.fillRect(0,0,width,height);
    this.atlasBackground?.draw(ctx,this);
    this.galaxyBackground?.draw(ctx,this,rect);
    this.tsushimaBackground?.draw(ctx,this);
    this.cartography?.drawBackground(ctx,this);
    this.classicCartography?.drawBackground(ctx,this);
    this.drawGrid(ctx);
    this.registeredBackground?.draw(ctx,this);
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
    if(hasWaypoints(this.theme))return;
    // Faint cartographic flourishes are decorative, never used to calculate similarity.
    ctx.fillStyle=p.muted;ctx.globalAlpha=.16;ctx.font=`11px ${this.fontUI||DEFAULT_UI_FONT}`;ctx.textAlign='left';
    const w=this.toWorld(35,this.height-30);ctx.fillText(`${Math.abs(Math.round(w.x/10))}° E  /  ${Math.abs(Math.round(w.y/10))}° N`,35,this.height-30);ctx.globalAlpha=1;
  }
  updateSelectionPulse(point,radius){
    const pulse=this.selectionPulse;
    if(!pulse)return;
    pulse.hidden=!point||this.reducedMotion;
    if(pulse.hidden)return;
    pulse.style.transform=`translate3d(${point.x}px,${point.y}px,0)`;
    const size=`${radius*2}px`;
    if(pulse.style.width!==size){
      pulse.style.width=size;
      pulse.style.height=size;
      pulse.style.setProperty('--pulse-scale',(radius+23)/radius);
    }
  }
  cpuPoints(bounds,moving,predicate){
    const limit=moving?CPU_MOTION_POINTS:16000;
    if(!this.layoutAnimating||this.entranceAnimating)return this.spatialIndex.queryLandmarks(bounds,{perCell:Infinity,limit,predicate});
    if(this.cpuMotionNodes)return this.cpuMotionNodes;
    this.cpuMotionNodes=this.nodes.filter(node=>node.visible)
      .sort((a,b)=>a.revealZoom-b.revealZoom||b.popularity-a.popularity||a.index-b.index)
      .slice(0,limit).map(node=>node.index);
    return this.cpuMotionNodes;
  }
  draw(_time,rect=this.availableRect(),moving=false) {
    if(this.atlasGlobe?.amount>0){
      const amount=this.atlasGlobe.amount;
      this.fadeTerrainIntoGlobe(amount);
      const labels=this.skipAtlasLabels?0:projectionLabelOpacity(1-amount);
      const t=clamp(amount/.14,0,1),points=1-t*t*(3-2*t);
      // Refresh the flat layer before it becomes visible again. The user may
      // have changed the camera, selection or filters while on the globe.
      if(labels||points)this.drawFlat(rect,moving);
      else{
        document.body.classList.add('is-exploring');
        if(amount<1){this.drawTerrainLayer(rect);this.revealTerrain();}
        this.updateSelectionPulse(null);
      }
      // The CPU fallback paints dots and text on the same canvas.
      const flatPoints=this.gpu.available||this.skipAtlasLabels?points:labels;
      this.canvas.style.opacity=String(this.gpu.available?labels:flatPoints);
      this.selectionPulse.style.opacity=String(labels);
      this.gpuCanvas.style.opacity=String(points);
      this.atlasGlobe.canvas.style.opacity=String(1-flatPoints);
      this.atlasGlobe.draw(this,rect);
      this.onCamera?.({zoom:this.atlasGlobe.zoom});
      return;
    }
    this.hideGlobe();
    this.drawFlat(rect,moving);
    this.onCamera?.(this.camera);
  }
  drawFlat(rect,moving) {
    const introZoom=this.entranceZooming?this.targetCamera.zoom:this.camera.zoom;
    const showIntro=!this.skipAtlasLabels&&introZoom<=.58&&!this.isWideOverview(introZoom,rect);
    document.body.classList.toggle('is-exploring',!showIntro);
    this.drawTerrainLayer(rect);
    if(this.themeBackdrop?.direction==='out'&&this.projectionMode==='flat'){
      this.themeBackdrop.direction='in';this.themeBackdrop.canvas.dataset.terrainFade='in';
    }
    this.revealTerrain();
    const ctx=this.ctx,p=this.palette;ctx.setTransform(this.dpr,0,0,this.dpr,0,0);ctx.clearRect(0,0,this.width,this.height);
    if(this.entrancePending){this.updateSelectionPulse(null);return;}
    const selected=this.nodeById.get(this.selectedId),activeIds=new Set(this.recommendationIds.slice(0,8));
    const gpuDrawn=this.gpu.draw({camera:this.camera,width:this.width,height:this.height,dpr:this.dpr,palette:p,theme:this.theme,
      progress:this.layoutProgress,entrance:this.entranceAnimating,entrancePattern:this.entranceFlight?.pattern,
      launchTransform:this.entranceFlight?.transform,weight:this.popularityWeight??.58,selected:!!selected});
    if(this.skipAtlasLabels){
      this.updateSelectionPulse(null);
      if(gpuDrawn)return;
    }
    if(this.entranceAnimating)this.drawEntranceTrails(ctx);
    if(!this.skipAtlasLabels&&selected&&selected.visible){const a=this.screenNode(selected),width=2.4+clamp(Math.log2(Math.max(1,this.camera.zoom))*.18,0,1.4);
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
    const labelCandidates=[],specials=new Set([this.selectedId,this.hovered?.id,...activeIds,...this.neighborIds]);
    const bounds=viewportBounds(this.camera,this.width,this.height,100);
    const zoom=this.camera.zoom;
    const showLandmarkNames=!this.layoutAnimating&&zoom>Math.max(.45,(this.overviewZoom??0)*1.24);
    const landmarkPopularity=Math.max(.42,.92-(this.popularityWeight??.58)*.1-zoom*.3);
    const reveal=node=>specials.has(node.id)?1:pointRevealOpacity(node.revealZoom,zoom);
    const landmarks=showLandmarkNames?this.spatialIndex.queryLandmarks(bounds,{
      perCell:zoom>1.3?8:zoom>.6?4:2,limit:320,predicate:node=>reveal(node)>=MIN_PICK_OPACITY,
    }):[];
    const indices=new Set(landmarks);for(const id of specials){const n=this.nodeById.get(id);if(n)indices.add(n.index);}
    // Browsers without WebGL retain navigation with a bounded point layer.
    const points=gpuDrawn?indices:new Set([...this.cpuPoints(bounds,moving,node=>reveal(node)>0),...indices]);
    this.cpuVisibleIndices=gpuDrawn?null:points;
    const pointStyle=getPointStyle(this.theme);
    let pulsePoint,pulseRadius;
    for(const index of points){const n=this.nodes[index];if(!n.visible||(this.entranceAnimating&&this.layoutProgress<=n.flight.delay))continue;
      const pt=this.screenNode(n);if(pt.x<-100||pt.x>this.width+100||pt.y<-20||pt.y>this.height+20)continue;
      const opacity=reveal(n);if(!opacity)continue;
      const active=activeIds.has(n.id),sel=n.id===this.selectedId,hover=n.id===this.hovered?.id,preview=n.id===this.neighborPreviewId;
      const size=pointRadius(n.popularity,this.camera.zoom,this.popularityWeight??.58,sel?2:hover?3:active?1:0);
      if(!gpuDrawn)drawPointGlyph(ctx,{x:pt.x,y:pt.y,radius:size,color:sel?p.selection:p.clusters[n.region],style:pointStyle,square:this.theme==='night-city'||this.theme==='wasteland'||this.theme==='plain',dimmed:!!selected&&!active&&!sel&&!hover,opacity});
      if(this.skipAtlasLabels)continue;
      if(active||hover){ctx.globalAlpha=.95;ctx.strokeStyle=p.clusters[n.region];ctx.lineWidth=1;ctx.beginPath();ctx.arc(pt.x,pt.y,size+3,0,TAU);ctx.stroke();}
      if(sel){ctx.globalAlpha=1;ctx.strokeStyle=p.selection;ctx.lineWidth=1.5;ctx.beginPath();ctx.arc(pt.x,pt.y,size+6,0,TAU);ctx.stroke();
        pulsePoint=pt;pulseRadius=size+8;}
      if(sel){ctx.globalAlpha=1;this.themeIcons?.draw(ctx,this.theme,pt.x,pt.y-Math.max(24,size+22),36,0,true,this.dpr);}
      const landmark=showLandmarkNames&&opacity>=MIN_PICK_OPACITY&&n.popularity>landmarkPopularity;
      if(sel||hover||preview||active||landmark){
        labelCandidates.push({node:n,pt,size,priority:(sel?10:hover?9:preview?8:active?5:0)+n.popularity});
      }
    }
    ctx.globalAlpha=1;
    if(this.skipAtlasLabels)return;
    this.updateSelectionPulse(pulsePoint,pulseRadius);
    this.drawNeighborRings(ctx,selected,activeIds);
    // Categories lead the overview; individual titles become the landmarks as we zoom in.
    const chrome=this.labelObstacles(showIntro),occupied=this.entranceAnimating?[...chrome]:chrome;
    if(selected?.visible)occupied.push(this.selectedIconRect(selected,this.screenNode(selected),this.camera.zoom));
    this.drawCategoryLabels(ctx,occupied,{rect});
    this.drawThemePins(ctx,occupied,chrome,selected,rect);
    ctx.textAlign='center';ctx.textBaseline='middle';
    if(selected?.visible){const pt=this.screenNode(selected),label=selected.game.name.length>32?selected.game.name.slice(0,30)+'…':selected.game.name,size=pointRadius(selected.popularity,this.camera.zoom,this.popularityWeight??.58,2);ctx.font=`600 13px ${this.fontUI||DEFAULT_UI_FONT}`;const width=ctx.measureText(label).width+14;occupied.push({x:pt.x-width/2,y:pt.y+Math.max(9,size+5),w:width,h:25});}
    ctx.globalAlpha=1;
    labelCandidates.sort((a,b)=>b.priority-a.priority);
    let shown=0;
    for(const l of labelCandidates){if(shown>65)break;const {node:n,pt,size}=l;const selected=n.id===this.selectedId,active=activeIds.has(n.id),label=n.game.name.length>32?n.game.name.slice(0,30)+'…':n.game.name;
      ctx.font=`${selected?'600':'500'} ${selected?13:11}px ${this.fontUI||DEFAULT_UI_FONT}`;
      const width=ctx.measureText(label).width+14,height=selected?25:20;let x=pt.x-width/2,y=pt.y+Math.max(9,size+5);
      if(y<85||y+height>this.height-40)continue;
      if(hasWaypoints(this.theme)&&!selected&&(x<4||x+width>this.width-4))continue;
      const rect={x,y,w:width,h:height};if(!selected&&occupied.some(o=>rect.x<o.x+o.w+5&&rect.x+rect.w>o.x-5&&rect.y<o.y+o.h+4&&rect.y+rect.h>o.y-4))continue;
      occupied.push(rect);shown++;
      ctx.globalAlpha=selected?1:active?.96:.8;ctx.fillStyle=selected?p.selection:p.bg;
      if(!(selected&&drawClassicLabelPlate(ctx,this.theme,x+width/2,y+height/2,width,height,p,true))){ctx.beginPath();ctx.roundRect(x,y,width,height,selected?5:3);ctx.fill();}
      ctx.fillStyle=selected?p.bg:p.text;ctx.fillText(label,pt.x,y+height/2+.5);
    }
    ctx.globalAlpha=1;
  }
  destroy(){cancelAnimationFrame(this.frame);this.onFrame=null;this.resizeObserver.disconnect();this.chromeObserver.disconnect();document.fonts?.removeEventListener?.('loadingdone',this.onFontsChanged);document.removeEventListener('checkpoint:fonts-loaded',this.onFontsChanged);this.hideGlobe();this.atlasGlobe?.destroy();this.clearTerrainFade();this.atlasBackground?.destroy();this.galaxyBackground?.destroy();this.tsushimaBackground?.destroy();this.cartography?.destroy();this.classicCartography?.destroy();this.registeredBackground?.destroy();this.themeIcons?.destroy();this.tooltip.remove();this.selectionPulse.remove();this.gpu.destroy();this.terrainCanvas.remove();}
}
