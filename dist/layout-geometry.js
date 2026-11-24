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
