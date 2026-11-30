// Frame the central 95% on each axis so a few distant islands do not decide
// the scale of the overview or its decorative terrain. Small maps keep every
// point. Callers choose current or target coordinates without editing nodes.
export function centralMapBounds(nodes,{xKey='x',yKey='y',includeHidden=true}={}){
  const xs=[],ys=[];
  for(const node of nodes){
    const x=node[xKey],y=node[yKey];
    if((!includeHidden&&node.visible===false)||!Number.isFinite(x)||!Number.isFinite(y))continue;
    xs.push(x);ys.push(y);
  }
  if(!xs.length)return null;
  xs.sort((a,b)=>a-b);ys.sort((a,b)=>a-b);
  const trim=xs.length>=40?Math.floor(xs.length*.025):0,last=xs.length-1-trim;
  return {minX:xs[trim],maxX:xs[last],minY:ys[trim],maxY:ys[last],count:xs.length};
}

// Keep the full game envelope (including hidden games) for navigation. During
// animation, its starting points also need to remain reachable.
export function mapNavigationBounds(nodes,includeFrom=false){
  let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
  const include=(x,y)=>{if(!Number.isFinite(x)||!Number.isFinite(y))return;minX=Math.min(minX,x);minY=Math.min(minY,y);maxX=Math.max(maxX,x);maxY=Math.max(maxY,y);};
  for(const node of nodes){include(node.targetX,node.targetY);if(includeFrom)include(node.fromX,node.fromY);}
  if(!Number.isFinite(minX))return null;
  const padX=Math.max(96,(maxX-minX)*.06),padY=Math.max(96,(maxY-minY)*.06);
  return {minX:minX-padX,maxX:maxX+padX,minY:minY-padY,maxY:maxY+padY};
}
