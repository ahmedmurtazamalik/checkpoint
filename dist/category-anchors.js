const clamp=(value,min,max)=>Math.max(min,Math.min(max,value));
const takeBest=(items,limit,compare)=>{
  const best=[];
  for(const item of items){let at=0;while(at<best.length&&compare(item,best[at])>=0)at++;if(at<limit){best.splice(at,0,item);if(best.length>limit)best.pop();}}
  return best;
};

// Categories can occupy several separate islands. Anchor each name in a local
// concentration of its actual members rather than between those islands.
export function findCategoryAnchors(nodes,{categoryCount=8}={}) {
  const visible=[],counts=new Uint32Array(categoryCount);
  let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
  nodes.forEach((node,index)=>{
    if(node.visible===false||!Number.isFinite(node.x)||!Number.isFinite(node.y))return;
    const point={node,index:node.index??index};visible.push(point);
    minX=Math.min(minX,node.x);maxX=Math.max(maxX,node.x);minY=Math.min(minY,node.y);maxY=Math.max(maxY,node.y);
    if(Number.isInteger(node.region)&&node.region>=0&&node.region<categoryCount)counts[node.region]++;
  });
  if(!visible.length)return [];
  const size=clamp(Math.max(maxX-minX,maxY-minY)/64,16,48),cells=new Map();
  const key=(x,y)=>`${x},${y}`;
  for(const point of visible){
    const {node}=point,cx=Math.floor(node.x/size),cy=Math.floor(node.y/size),id=key(cx,cy);
    if(!cells.has(id))cells.set(id,{cx,cy,points:[],counts:new Uint32Array(categoryCount)});
    const cell=cells.get(id);cell.points.push(point);
    if(Number.isInteger(node.region)&&node.region>=0&&node.region<categoryCount)cell.counts[node.region]++;
  }
  for(const cell of cells.values()){
    cell.localCounts=new Uint32Array(categoryCount);cell.total=0;
    for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){
      const nearby=cells.get(key(cell.cx+dx,cell.cy+dy));if(!nearby)continue;
      cell.total+=nearby.points.length;
      for(let i=0;i<categoryCount;i++)cell.localCounts[i]+=nearby.counts[i];
    }
  }
  const k=Math.min(30,visible.length),maxRing=Math.ceil(Math.max(maxX-minX,maxY-minY)/size)+2;
  function neighbors(point){
    const {x,y}=point.node,cx=Math.floor(x/size),cy=Math.floor(y/size),found=[];
    for(let ring=0;ring<=maxRing;ring++){
      // Widely separated filtered islands can leave millions of empty cells.
      // Once walking the rectangle costs more than visiting occupied cells,
      // use a bounded direct query instead of following the coordinate span.
      if((ring*2+1)**2>cells.size*2)return visible.map(candidate=>({point:candidate,distance:(candidate.node.x-x)**2+(candidate.node.y-y)**2})).sort((a,b)=>a.distance-b.distance||a.point.index-b.point.index).slice(0,k);
      for(let dy=-ring;dy<=ring;dy++)for(let dx=-ring;dx<=ring;dx++){
        if(ring&&Math.abs(dx)!==ring&&Math.abs(dy)!==ring)continue;
        const cell=cells.get(key(cx+dx,cy+dy));if(!cell)continue;
        for(const candidate of cell.points)found.push({point:candidate,distance:(candidate.node.x-x)**2+(candidate.node.y-y)**2});
      }
      if(found.length<k)continue;
      found.sort((a,b)=>a.distance-b.distance||a.point.index-b.point.index);
      // Anything in an unvisited cell lies beyond this rectangle's edge.
      const edge=Math.min(x-(cx-ring)*size,(cx+ring+1)*size-x,y-(cy-ring)*size,(cy+ring+1)*size-y);
      if(found[k-1].distance<=edge*edge||found.length===visible.length)return found.slice(0,k);
    }
    return found.slice(0,k);
  }
  const anchors=[];
  for(let i=0;i<categoryCount;i++){
    if(!counts[i])continue;
    const eligible=[...cells.values()].filter(cell=>cell.counts[i]);
    const cellScore=cell=>cell.localCounts[i]*(cell.localCounts[i]/cell.total)**2;
    const byDensity=(a,b)=>cellScore(b)-cellScore(a)||a.cy-b.cy||a.cx-b.cx;
    const selected=takeBest(eligible,12,byDensity);
    // Also inspect sizeable pure pockets, so a mixed dense center cannot hide
    // a better category island. Tiny isolated outliers are not representatives.
    const minimum=Math.min(counts[i],Math.max(8,Math.min(30,counts[i]/20)));
    const pure=takeBest(eligible.filter(cell=>cell.localCounts[i]>=minimum),4,(a,b)=>
      b.localCounts[i]/b.total-a.localCounts[i]/a.total||byDensity(a,b));
    for(const cell of pure)if(!selected.includes(cell))selected.push(cell);
    const candidates=new Map();
    for(const cell of selected){
      const members=cell.points.filter(point=>point.node.region===i);
      const centerX=members.reduce((sum,point)=>sum+point.node.x,0)/members.length;
      const centerY=members.reduce((sum,point)=>sum+point.node.y,0)/members.length;
      // Refine at several actual members within a cell. A category boundary
      // can cross a cell, and its centroid alone can land on the wrong side.
      const targets=[[centerX,centerY]];
      for(const dx of [.2,.5,.8])for(const dy of [.2,.5,.8])targets.push([(cell.cx+dx)*size,(cell.cy+dy)*size]);
      for(const [x,y] of targets){
        let chosen,distance=Infinity;
        for(const point of members){const d=(point.node.x-x)**2+(point.node.y-y)**2;if(!chosen||d<distance||(d===distance&&point.index<chosen.index)){chosen=point;distance=d;}}
        candidates.set(chosen.index,{point:chosen,cell});
      }
    }
    let best;
    for(const {point,cell} of candidates.values()){
      const nearest=neighbors(point),support=nearest.filter(candidate=>candidate.point.node.region===i).length,purity=support/nearest.length;
      const localPurity=cell.localCounts[i]/cell.total;
      const score=Math.sqrt(cell.localCounts[i])*localPurity**2*purity**4;
      const candidate={i,x:point.node.x,y:point.node.y,anchorIndex:point.index,count:counts[i],support,purity,supportRadius:Math.sqrt(nearest.at(-1)?.distance||0),score};
      // Prefer a visibly dominant neighborhood whenever the map has one.
      const dominant=purity>=.6,bestDominant=(best?.purity??0)>=.6;
      if(!best||(dominant&&!bestDominant)||(dominant===bestDominant&&(score>best.score||(score===best.score&&candidate.anchorIndex<best.anchorIndex))))best=candidate;
    }
    if(best){delete best.score;anchors.push(best);}
  }
  return anchors;
}
