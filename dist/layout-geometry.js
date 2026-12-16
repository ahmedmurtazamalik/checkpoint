/** Bring distant map islands into view without changing their internal shape.
 *
 * Occupied cells identify spatially connected islands. A minimum spanning tree
 * joins their nearest boundaries, then each island moves by one rigid
 * translation. Swept cell bounds keep that translation clear of other islands.
 * Work is O(N + occupiedCells²), with no game-to-game distance matrix.
 */
export function compactIslands(input,{cellSize,maxGap=110,clearance}={}){
  if(!input||input.length%2)throw new Error('Expected paired map coordinates');
  const coordinates=new Float32Array(input),count=coordinates.length/2;
  let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
  for(let i=0;i<coordinates.length;i+=2){
    const x=coordinates[i],y=coordinates[i+1];
    if(!Number.isFinite(x)||!Number.isFinite(y))throw new Error('Invalid map coordinates');
    minX=Math.min(minX,x);maxX=Math.max(maxX,x);minY=Math.min(minY,y);maxY=Math.max(maxY,y);
  }
  cellSize=Number.isFinite(cellSize)&&cellSize>0?cellSize:Math.max(16,Math.max(maxX-minX,maxY-minY)/96);
  if(!Number.isFinite(cellSize))cellSize=16;
  maxGap=Number.isFinite(maxGap)&&maxGap>0?maxGap:110;
  clearance=Number.isFinite(clearance)&&clearance>=0?Math.min(clearance,cellSize*.5):Math.min(cellSize*.25,maxGap*.08);
  const cells=[],cellByKey=new Map(),nodeCells=new Uint32Array(count);
  for(let i=0;i<count;i++){
    const x=coordinates[i*2],y=coordinates[i*2+1],cx=Math.floor(x/cellSize),cy=Math.floor(y/cellSize),key=`${cx},${cy}`;
    let cell=cellByKey.get(key);
    if(!cell){cell={index:cells.length,cx,cy,minX:x,maxX:x,minY:y,maxY:y,count:0,component:-1};cells.push(cell);cellByKey.set(key,cell);}
    cell.minX=Math.min(cell.minX,x);cell.maxX=Math.max(cell.maxX,x);cell.minY=Math.min(cell.minY,y);cell.maxY=Math.max(cell.maxY,y);cell.count++;nodeCells[i]=cell.index;
  }
  const components=[];
  for(const first of cells){
    if(first.component>=0)continue;
    const component={index:components.length,cells:[],count:0,dx:0,dy:0},queue=[first];first.component=component.index;
    for(let j=0;j<queue.length;j++){
      const cell=queue[j];component.cells.push(cell);component.count+=cell.count;
      for(let oy=-1;oy<=1;oy++)for(let ox=-1;ox<=1;ox++){
        const neighbor=cellByKey.get(`${cell.cx+ox},${cell.cy+oy}`);
        if(neighbor&&neighbor.component<0){neighbor.component=component.index;queue.push(neighbor);}
      }
    }
    components.push(component);
  }
  const length=components.length,placed=new Uint8Array(length),best=new Float64Array(length).fill(Infinity),parents=new Int32Array(length).fill(-1),linkX=new Float64Array(length),linkY=new Float64Array(length);
  let root=0;
  for(let i=1;i<length;i++)if(components[i].count>components[root].count)root=i;

  // A cell pair supplies the nearest points on its actual occupied bounds.
  const boundaryGap=(a,b)=>{
    const dx=a.maxX<b.minX?b.minX-a.maxX:b.maxX<a.minX?b.maxX-a.minX:0;
    const dy=a.maxY<b.minY?b.minY-a.maxY:b.maxY<a.minY?b.maxY-a.minY:0;
    return [dx,dy];
  };
  const updateFrontier=component=>{
    for(const a of component.cells)for(const b of cells){
      const other=b.component;if(placed[other])continue;
      const [dx,dy]=boundaryGap(a,b),distance=dx*dx+dy*dy;
      if(distance<best[other]){best[other]=distance;parents[other]=component.index;linkX[other]=dx;linkY[other]=dy;}
    }
  };
  const safeFraction=(component,dx,dy)=>{
    let fraction=1;
    for(const a of component.cells)for(const b of cells){
      if(a.component===b.component)continue;
      const other=components[b.component];let enter=-Infinity,exit=Infinity;
      for(const [low,high,delta,otherLow,otherHigh] of [[a.minX,a.maxX,dx,b.minX+other.dx,b.maxX+other.dx],[a.minY,a.maxY,dy,b.minY+other.dy,b.maxY+other.dy]]){
        if(!delta){if(high+clearance<otherLow||low-clearance>otherHigh){exit=-Infinity;break;}}
        else{
          const one=(otherLow-clearance-high)/delta,two=(otherHigh+clearance-low)/delta;
          enter=Math.max(enter,Math.min(one,two));exit=Math.min(exit,Math.max(one,two));
        }
      }
      // Every earlier move also checked still-unmoved cells, so t=0 is safe.
      if(exit>=Math.max(0,enter)&&enter<=fraction&&exit>=0)fraction=Math.min(fraction,Math.max(0,enter-1e-6));
    }
    return fraction;
  };
  if(length){
    placed[root]=1;updateFrontier(components[root]);
    for(let step=1;step<length;step++){
      let next=-1;for(let i=0;i<length;i++)if(!placed[i]&&(next<0||best[i]<best[next]))next=i;
      const component=components[next],parent=components[parents[next]],distance=Math.sqrt(best[next]),shrink=distance>maxGap?maxGap/distance-1:0;
      const dx=parent.dx+linkX[next]*shrink,dy=parent.dy+linkY[next]*shrink;
      if(dx||dy){const fraction=safeFraction(component,dx,dy);component.dx=dx*fraction;component.dy=dy*fraction;}
      placed[next]=1;updateFrontier(component);
    }
  }
  let movedComponents=0;
  for(const component of components)if(Math.abs(component.dx)+Math.abs(component.dy)>1e-5)movedComponents++;
  for(let i=0;i<count;i++){
    const component=components[cells[nodeCells[i]].component];coordinates[i*2]+=component.dx;coordinates[i*2+1]+=component.dy;
  }
  const transformPoint=(x,y)=>{
    let cell=cellByKey.get(`${Math.floor(x/cellSize)},${Math.floor(y/cellSize)}`);
    if(!cell){
      let nearest=Infinity;
      for(const candidate of cells){const dx=Math.max(candidate.minX-x,0,x-candidate.maxX),dy=Math.max(candidate.minY-y,0,y-candidate.maxY),distance=dx*dx+dy*dy;if(distance<nearest){nearest=distance;cell=candidate;}}
    }
    const component=cell&&components[cell.component];return [x+(component?.dx||0),y+(component?.dy||0)];
  };
  const transformRegions=regions=>(regions||[]).map(region=>{const [x,y]=transformPoint(region.x,region.y);return {...region,x,y};});
  return {coordinates,transformPoint,transformRegions,cellSize,componentCount:length,movedComponents};
}

export const POINT_SPACING = 1.8;
const MAX_POINT_OFFSET = 2.5;
const SPACING_PASSES = 10;
const FORWARD_CELLS = [[1,0],[-1,1],[0,1],[1,1]];

/** Give tightly packed points room inside the existing islands. */
function separateCrowdedPoints(baseline){
  const points = baseline.slice();
  const push = new Float64Array(points.length);
  const neighbors = new Uint32Array(points.length / 2);
  const maxDistanceSquared = POINT_SPACING ** 2;
  const repel = (a,b) => {
    const dx = points[b] - points[a], dy = points[b+1] - points[a+1];
    const squaredDistance = dx * dx + dy * dy;
    if(squaredDistance >= maxDistanceSquared)return;
    const distance = Math.sqrt(squaredDistance);
    let x,y;
    if(distance){
      const scale = (POINT_SPACING - distance) / (2 * distance);
      x = dx * scale;
      y = dy * scale;
    }else{
      // Coincident records need a repeatable direction for separation.
      const hash = Math.imul(a+1,2654435761) ^ Math.imul(b+1,2246822519);
      const angle = (hash >>> 0) * (Math.PI * 2 / 4294967296);
      x = Math.cos(angle) * POINT_SPACING / 2;
      y = Math.sin(angle) * POINT_SPACING / 2;
    }
    push[a] -= x;
    push[a+1] -= y;
    push[b] += x;
    push[b+1] += y;
    neighbors[a/2]++;
    neighbors[b/2]++;
  };
  for(let pass=0;pass<SPACING_PASSES;pass++){
    const grid = new Map();
    for(let i=0;i<points.length;i+=2){
      const x = Math.floor(points[i] / POINT_SPACING), y = Math.floor(points[i+1] / POINT_SPACING);
      const key = `${x},${y}`;
      let cell = grid.get(key);
      if(!cell){
        cell = {x,y,members:[]};
        grid.set(key,cell);
      }
      cell.members.push(i);
    }
    push.fill(0);
    neighbors.fill(0);
    for(const {x,y,members} of grid.values()){
      for(let j=0;j<members.length;j++){
        for(let k=j+1;k<members.length;k++)repel(members[j],members[k]);
      }
      for(const [dx,dy] of FORWARD_CELLS){
        const adjacent = grid.get(`${x+dx},${y+dy}`);
        if(!adjacent)continue;
        for(const a of members)for(const b of adjacent.members)repel(a,b);
      }
    }
    for(let i=0;i<points.length;i+=2){
      const degree = neighbors[i/2];
      if(!degree)continue;
      const step = 1 / Math.sqrt(degree);
      const dx = points[i] - baseline[i] + push[i] * step;
      const dy = points[i+1] - baseline[i+1] + push[i+1] * step;
      const distance = Math.hypot(dx,dy);
      const scale = distance > MAX_POINT_OFFSET ? MAX_POINT_OFFSET / distance : 1;
      points[i] = baseline[i] + dx * scale;
      points[i+1] = baseline[i+1] + dy * scale;
    }
  }
  return points;
}

export function buildOverviewGeometry(input){
  const compacted = compactIslands(input);
  const baseline = compacted.coordinates;
  const coordinates = separateCrowdedPoints(baseline);
  const transformRegions = regions => compacted.transformRegions(regions).map(region => {
    const extentSquared = (POINT_SPACING * 6) ** 2;
    let shiftX=0,shiftY=0,totalWeight=0;
    for(let i=0;i<baseline.length;i+=2){
      const distanceSquared = (baseline[i] - region.x) ** 2 + (baseline[i+1] - region.y) ** 2;
      if(distanceSquared >= extentSquared)continue;
      const weight = 1 - distanceSquared / extentSquared;
      shiftX += (coordinates[i] - baseline[i]) * weight;
      shiftY += (coordinates[i+1] - baseline[i+1]) * weight;
      totalWeight += weight;
    }
    return totalWeight ? {...region,x:region.x+shiftX/totalWeight,y:region.y+shiftY/totalWeight} : region;
  });
  return {coordinates,transformRegions,compacted:baseline};
}
