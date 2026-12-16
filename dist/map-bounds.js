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

// Center the occupied map, even if just one side has a remote category.
// Use the normal scale until a pin would cross the available screen edge.
export function horizontalOverviewFit(bounds,focus,width,coverage){
  const x=(focus.minX+focus.maxX)/2;
  const radius=Math.max(x-bounds.minX,bounds.maxX-x,90);
  const padding=Math.min(12,width*.04);
  const zoom=Math.min(width*coverage/Math.max(180,bounds.maxX-bounds.minX),(width/2-padding)/radius);
  return {x,zoom};
}

// Give individual markers and their halos room while keeping the neighborhood
// within the area outside the map controls and game details.
export function gameFocusZoom(offsets,rect,minimum,maximum){
  const separation=28;
  const halfWidth=(rect.right-rect.left)/2,halfHeight=(rect.bottom-rect.top)/2;
  const usableWidth=halfWidth-Math.min(40,halfWidth*.25);
  const usableHeight=halfHeight-Math.min(48,halfHeight*.25);
  let nearest=Infinity,fit=maximum;
  for(const {x,y} of offsets){
    const distance=Math.hypot(x,y);
    if(!Number.isFinite(distance)||distance*maximum<1)continue;
    nearest=Math.min(nearest,distance);
    fit=Math.min(fit,usableWidth/Math.abs(x),usableHeight/Math.abs(y));
  }
  return Math.min(maximum,Math.max(minimum,Math.min(fit,separation/nearest)));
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
