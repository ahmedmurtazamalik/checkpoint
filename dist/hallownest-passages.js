// Decorative routes use the settled dot positions and the opaque rooms in the
// generated map. None of this geometry participates in picking or ranking.
const ROOM_COLORS=['#6d5b66','#5b5970','#71664e','#526a60','#536b79','#575e76','#695870','#485d64'];
const clamp=(value,min,max)=>Math.max(min,Math.min(max,value));

export function sampleHallownestRooms(image){
  const width=192,height=Math.max(1,Math.round(width*image.naturalHeight/image.naturalWidth));
  const canvas=globalThis.document?.createElement('canvas');
  if(!canvas)return [];
  canvas.width=width;canvas.height=height;
  const ctx=canvas.getContext('2d',{willReadFrequently:true});
  if(!ctx)return [];
  ctx.drawImage(image,0,0,width,height);
  const {data}=ctx.getImageData(0,0,width,height),samples=[];
  for(let y=0;y<height;y++)for(let x=0;x<width;x++){
    if(data[(y*width+x)*4+3]>=128)samples.push({x:(x+.5)/width,y:(y+.5)/height});
  }
  return samples;
}

function occupiedIslands(nodes,cellSize){
  const cells=new Map();
  for(const node of nodes){
    if(!Number.isFinite(node.x)||!Number.isFinite(node.y))continue;
    const x=Math.floor(node.x/cellSize),y=Math.floor(node.y/cellSize),key=`${x},${y}`;
    if(!cells.has(key))cells.set(key,{x,y,nodes:[],visited:false});
    cells.get(key).nodes.push(node);
  }
  const islands=[];
  for(const first of cells.values()){
    if(first.visited)continue;
    const queue=[first],island=[];first.visited=true;
    for(const cell of queue){
      for(const node of cell.nodes)island.push(node);
      for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){
        const next=cells.get(`${cell.x+dx},${cell.y+dy}`);
        if(!next||next.visited)continue;
        next.visited=true;queue.push(next);
      }
    }
    islands.push(island);
  }
  return islands.sort((a,b)=>b.length-a.length);
}

const distanceSquared=(a,b)=>(a.x-b.x)**2+(a.y-b.y)**2;

function describeRoom(island){
  const trim=Math.floor(island.length*.08),last=island.length-1-trim;
  const xs=island.map(node=>node.x).sort((a,b)=>a-b),ys=island.map(node=>node.y).sort((a,b)=>a-b);
  const categories=new Uint32Array(ROOM_COLORS.length);
  for(const node of island)if(Number.isInteger(node.region)&&node.region>=0&&node.region<categories.length)categories[node.region]++;
  let category=0;
  for(let i=1;i<categories.length;i++)if(categories[i]>categories[category])category=i;
  return {x:(xs[trim]+xs[last])/2,y:(ys[trim]+ys[last])/2,
    rx:clamp((xs[last]-xs[trim])/2+8,14,55),ry:clamp((ys[last]-ys[trim])/2+7,11,37),category};
}

export function buildHallownestPassages(nodes,world,samples,landmarks=[]){
  if(!world||!samples.length)return [];
  const artwork=samples.map(({x,y})=>({x:world.x+x*world.width,y:world.y+y*world.height}));
  const minCount=Math.max(6,Math.ceil(nodes.length*.0007));
  const cellSize=clamp(world.height/40,10,20);
  const pending=[];
  function addRoom(room){
    if(pending.length===36||pending.some(({room:existing})=>
      Math.abs(room.x-existing.x)<=existing.rx+8&&Math.abs(room.y-existing.y)<=existing.ry+8))return;
    let from=null,distance=Infinity;
    for(const point of artwork){
      const nextDistance=distanceSquared(room,point);
      if(nextDistance<distance){from=point;distance=nextDistance;}
    }
    // Avoid painting a second room over a cluster already on the map.
    if(distance<=Math.max(17,Math.min(room.rx,room.ry))**2)return;
    pending.push({room,from,distance});
  }
  // The largest point component is the central map. A thin chain of dots can
  // join a recognizable landmark to it, so also check the local landmarks.
  for(const island of occupiedIslands(nodes,cellSize).slice(1)){
    if(island.length<minCount||pending.length===36)break;
    addRoom(describeRoom(island));
  }
  for(const anchor of landmarks){
    const nearby=nodes.filter(node=>distanceSquared(node,anchor)<=26**2);
    if(nearby.length>=minCount)addRoom(describeRoom(nearby));
  }
  const passages=[];
  while(pending.length){
    let nearest=0;
    for(let i=1;i<pending.length;i++)if(pending[i].distance<pending[nearest].distance)nearest=i;
    const [{room,from}]=pending.splice(nearest,1);
    passages.push({room,from});
    for(const other of pending){
      const distance=distanceSquared(room,other.room);
      if(distance<other.distance){other.from=room;other.distance=distance;}
    }
  }
  return passages;
}

export function drawHallownestPassages(ctx,map,passages,alpha){
  if(!passages.length)return;
  const {camera,width,height}=map;
  ctx.save();
  ctx.globalAlpha=alpha*.72;
  ctx.translate(width/2,height/2);
  ctx.scale(camera.zoom,camera.zoom);
  ctx.translate(-camera.x,-camera.y);
  ctx.lineJoin='miter';
  ctx.beginPath();
  for(const {from,room} of passages){
    ctx.moveTo(from.x,from.y);
    if(Math.abs(room.x-from.x)>Math.abs(room.y-from.y)){
      const x=(from.x+room.x)/2;
      ctx.lineTo(x,from.y);ctx.lineTo(x,room.y);
    }else{
      const y=(from.y+room.y)/2;
      ctx.lineTo(from.x,y);ctx.lineTo(room.x,y);
    }
    ctx.lineTo(room.x,room.y);
  }
  ctx.strokeStyle='#c0bcb5';ctx.lineWidth=7;ctx.stroke();
  ctx.strokeStyle='#41495a';ctx.lineWidth=4.7;ctx.stroke();
  ctx.lineWidth=1.2;ctx.strokeStyle='#d9d3c5';
  for(const {room:{x,y,rx,ry,category}} of passages){
    const stepX=Math.min(8,rx*.35),stepY=Math.min(5,ry*.4);
    ctx.beginPath();
    ctx.moveTo(x-rx,y-ry+stepY);
    ctx.lineTo(x-rx+stepX,y-ry+stepY);ctx.lineTo(x-rx+stepX,y-ry);
    ctx.lineTo(x+rx-stepX,y-ry);ctx.lineTo(x+rx-stepX,y-ry+stepY);
    ctx.lineTo(x+rx,y-ry+stepY);ctx.lineTo(x+rx,y+ry-stepY);
    ctx.lineTo(x+rx-stepX,y+ry-stepY);ctx.lineTo(x+rx-stepX,y+ry);
    ctx.lineTo(x-rx+stepX,y+ry);ctx.lineTo(x-rx+stepX,y+ry-stepY);
    ctx.lineTo(x-rx,y+ry-stepY);ctx.closePath();
    ctx.fillStyle=ROOM_COLORS[category];ctx.fill();ctx.stroke();
  }
  ctx.restore();
}
