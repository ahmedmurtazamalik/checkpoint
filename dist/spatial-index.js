/** Uniform world-space grid. Buckets are sorted once, so camera movement never sorts the catalog. */
export class SpatialIndex {
  constructor(cellSize = 96) { this.cellSize = cellSize; this.buckets = new Map(); this.points = []; this.bounds = null; }
  rebuild(points) {
    this.points = points; this.buckets.clear();
    let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
    for (let i=0;i<points.length;i++) {
      const p=points[i]; if(p.visible===false||!Number.isFinite(p.x)||!Number.isFinite(p.y))continue;
      const cx=Math.floor(p.x/this.cellSize),cy=Math.floor(p.y/this.cellSize),key=`${cx},${cy}`;
      let bucket=this.buckets.get(key);if(!bucket){bucket={x:cx,y:cy,indices:[]};this.buckets.set(key,bucket);}
      bucket.indices.push(i);minX=Math.min(minX,cx);maxX=Math.max(maxX,cx);minY=Math.min(minY,cy);maxY=Math.max(maxY,cy);
    }
    for(const bucket of this.buckets.values())bucket.indices.sort((a,b)=>(points[b].popularity||0)-(points[a].popularity||0)||a-b);
    this.bounds=minX===Infinity?null:{minX,minY,maxX,maxY};return this;
  }
  *cells(rect) {
    if(!this.bounds)return;
    const b=this.bounds,s=this.cellSize;
    const x0=Math.max(b.minX,Math.floor(rect.minX/s)),x1=Math.min(b.maxX,Math.floor(rect.maxX/s));
    const y0=Math.max(b.minY,Math.floor(rect.minY/s)),y1=Math.min(b.maxY,Math.floor(rect.maxY/s));
    // Sparse or very wide coordinate ranges must not cause a huge empty-grid walk.
    if((x1-x0+1)*(y1-y0+1)>this.buckets.size*2){
      for(const cell of this.buckets.values())if(cell.x>=x0&&cell.x<=x1&&cell.y>=y0&&cell.y<=y1)yield cell;
    }else for(let y=y0;y<=y1;y++)for(let x=x0;x<=x1;x++){const cell=this.buckets.get(`${x},${y}`);if(cell)yield cell;}
  }
  queryRect(rect) {
    const found=[];
    for(const cell of this.cells(rect))for(const i of cell.indices){const p=this.points[i];if(p.x>=rect.minX&&p.x<=rect.maxX&&p.y>=rect.minY&&p.y<=rect.maxY)found.push(i);}
    return found;
  }
  /** A bounded, geographically distributed label shortlist; most popular landmarks come first. */
  queryLandmarks(rect, {perCell=2, limit=320, predicate} = {}) {
    const candidates=[];
    for(const cell of this.cells(rect)){let count=0;for(const i of cell.indices){const p=this.points[i];if(p.x<rect.minX||p.x>rect.maxX||p.y<rect.minY||p.y>rect.maxY||(predicate&&!predicate(p)))continue;candidates.push(i);if(++count>=perCell)break;}}
    candidates.sort((a,b)=>(this.points[b].popularity||0)-(this.points[a].popularity||0)||a-b);
    return candidates.slice(0,limit);
  }
  nearest(x,y,radius,predicate=()=>true) {
    let best=-1,distance2=radius*radius;
    for(const cell of this.cells({minX:x-radius,minY:y-radius,maxX:x+radius,maxY:y+radius}))for(const i of cell.indices){
      const p=this.points[i];if(!predicate(p,i))continue;const d=(p.x-x)**2+(p.y-y)**2;if(d<=distance2){best=i;distance2=d;}
    }
    return best;
  }
}

const POINT_DETAIL_ZOOM = 5;
export const POINT_REVEAL_FADE_START = .8;

// Each coarser grid keeps a subset of the finer grid's representatives.
// Anchor the grid in world space so pan and theme changes keep the same dots.
export function updatePointRevealZooms(nodes) {
  let representatives=nodes.filter(node=>node.visible&&Number.isFinite(node.targetX)&&Number.isFinite(node.targetY));
  representatives.sort((a,b)=>b.popularity-a.popularity||a.index-b.index);
  for(const node of representatives)node.revealZoom=POINT_DETAIL_ZOOM;
  for(let size=2;size<=1024&&representatives.length>1;size*=2){
    const occupied=new Set(),revealZoom=POINT_DETAIL_ZOOM/size;
    representatives=representatives.filter(node=>{
      const cell=`${Math.floor(node.targetX/size)},${Math.floor(node.targetY/size)}`;
      if(occupied.has(cell))return false;
      occupied.add(cell);
      node.revealZoom=revealZoom;
      return true;
    });
  }
  for(const node of representatives)node.revealZoom=0;
}

export function pointRevealOpacity(revealZoom,zoom) {
  if(!revealZoom)return 1;
  const start=revealZoom*POINT_REVEAL_FADE_START;
  const t=Math.max(0,Math.min(1,(zoom-start)/(revealZoom-start)));
  return t*t*(3-2*t);
}

export function worldToScreen(x,y,camera,width,height) {return {x:(x-camera.x)*camera.zoom+width/2,y:(y-camera.y)*camera.zoom+height/2};}
export function screenToWorld(x,y,camera,width,height) {return {x:(x-width/2)/camera.zoom+camera.x,y:(y-height/2)/camera.zoom+camera.y};}
export function viewportBounds(camera,width,height,padding=0) {
  const a=screenToWorld(-padding,-padding,camera,width,height),b=screenToWorld(width+padding,height+padding,camera,width,height);
  return {minX:a.x,minY:a.y,maxX:b.x,maxY:b.y};
}
// Keep the overview light, then grow every dot with each doubling of zoom.
// WebGL uses these same limits so its glyphs match Canvas and hit testing.
export function pointRadiusBounds(zoom) {
  const detail=Math.log2(Math.max(1,zoom));
  return [.65+detail*.9,4.5+detail*1.2];
}
export function pointRadius(popularity,zoom,weight=.58,state=0) {
  const prominence=.35+weight*1.1;
  const [minimum,maximum]=pointRadiusBounds(zoom);
  return Math.max(minimum,Math.min(maximum,(.65+Math.pow(Math.max(0,popularity||0),.8)*1.7*prominence)*Math.sqrt(zoom+.12)))+(state===2?1.8:state===1?.7:state===3?.9:0);
}
