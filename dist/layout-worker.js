import { prepareGames, FACTORS, DEFAULT_WEIGHTS, similarityScore } from './similarity.js?v=2';

const WIDTH=2600, HEIGHT=1800;
const hash = value => {
  let result=2166136261;
  for(let i=0;i<String(value).length;i++) result=Math.imul(result^String(value).charCodeAt(i),16777619);
  return result>>>0;
};
function random(seed) { let x=seed>>>0; return ()=>{ x=(Math.imul(x,1664525)+1013904223)>>>0; return x/4294967296; }; }
const clamp=(value,min,max)=>Math.max(min,Math.min(max,value));

/** Weighted sparse PCA seeds a real content graph. PCA alone is not the map:
 * the neighbor graph is rebuilt and relaxed for every new set of weights.
 */
function project(games,weights) {
  let maxKey=0;
  for(const game of games) for(const factor of FACTORS) for(const key of game._vectors[factor].keys) maxKey=Math.max(maxKey,key+1);
  const dimensions=Math.max(1,maxKey*FACTORS.length);
  const totalWeight=FACTORS.reduce((s,f)=>s+Math.max(0,weights[f]??DEFAULT_WEIGHTS[f]),0)||1;
  const rows=games.map(game=>{
    const keys=[],values=[];
    FACTORS.forEach((factor,index)=>{
      const scale=Math.sqrt(Math.max(0,weights[factor]??DEFAULT_WEIGHTS[factor])/totalWeight);
      const vector=game._vectors[factor];
      if(scale) vector.keys.forEach((key,k)=>{keys.push(index*maxKey+key);values.push(vector.values[k]*scale);});
    });
    return {keys,values};
  });
  const mean=new Float64Array(dimensions);
  for(const row of rows) row.keys.forEach((key,i)=>mean[key]+=row.values[i]/games.length);
  const rng=random(892701);
  const axes=[];
  const normalize=vector=>{
    const length=Math.sqrt(vector.reduce((sum,x)=>sum+x*x,0))||1;
    for(let j=0;j<vector.length;j++)vector[j]/=length;
  };
  const multiply=vector=>{
    const result=new Float64Array(dimensions);
    let meanDot=0, sum=0;
    for(let j=0;j<dimensions;j++)meanDot+=mean[j]*vector[j];
    for(const row of rows) {
      let dot=-meanDot;
      for(let k=0;k<row.keys.length;k++)dot+=row.values[k]*vector[row.keys[k]];
      sum+=dot;
      for(let k=0;k<row.keys.length;k++)result[row.keys[k]]+=row.values[k]*dot;
    }
    for(let j=0;j<dimensions;j++)result[j]-=mean[j]*sum;
    return result;
  };
  for(let component=0;component<2;component++) {
    let vector=Float64Array.from({length:dimensions},()=>rng()-.5);
    normalize(vector);
    for(let iteration=0;iteration<22;iteration++) {
      vector=multiply(vector);
      for(const previous of axes) {
        let dot=0;for(let j=0;j<dimensions;j++)dot+=vector[j]*previous[j];
        for(let j=0;j<dimensions;j++)vector[j]-=dot*previous[j];
      }
      normalize(vector);
    }
    axes.push(vector);
  }
  const coordinates=rows.map(row=>axes.map(axis=>row.keys.reduce((sum,key,k)=>sum+row.values[k]*axis[key],0)));
  for(let axis=0;axis<2;axis++) {
    const ordered=coordinates.map(p=>p[axis]).sort((a,b)=>a-b);
    const lo=ordered[Math.floor(ordered.length*.015)]??-.1,hi=ordered[Math.min(ordered.length-1,Math.floor(ordered.length*.985))]??.1;
    for(const point of coordinates)point[axis]=(clamp((point[axis]-lo)/(hi-lo||1),-.1,1.1))*(axis?1300:2050)+(axis?250:275);
  }
  return coordinates;
}

function align(points,games,initialPositions) {
  if(!initialPositions)return points;
  const pairs=[];
  games.forEach((game,i)=>{ const old=initialPositions[game.id];if(old&&Number.isFinite(old[0])&&Number.isFinite(old[1]))pairs.push([points[i],old]); });
  if(pairs.length<3)return points;
  const mean=list=>list.reduce((s,p)=>[s[0]+p[0]/list.length,s[1]+p[1]/list.length],[0,0]);
  const a=mean(pairs.map(p=>p[0])), b=mean(pairs.map(p=>p[1]));
  let cross=0,dot=0,refCross=0,refDot=0;
  for(const [p,q] of pairs) {
    const x=p[0]-a[0],y=p[1]-a[1],u=q[0]-b[0],v=q[1]-b[1];
    dot+=x*u+y*v;cross+=x*v-y*u;
    refDot+=x*u-y*v;refCross+=x*v+y*u;
  }
  const reflect=Math.hypot(refDot,refCross)>Math.hypot(dot,cross);
  const angle=Math.atan2(reflect?refCross:cross,reflect?refDot:dot),cos=Math.cos(angle),sin=Math.sin(angle);
  return points.map(p=>{
    const x=p[0]-a[0],y=(p[1]-a[1])*(reflect?-1:1);
    return [b[0]+x*cos-y*sin,b[1]+x*sin+y*cos];
  });
}

function graph(games,weights) {
  const inverted=new Map();
  FACTORS.forEach(factor=>games.forEach((game,index)=>{
    const vector=game._vectors[factor];
    vector.keys.forEach((key,k)=>{
      const token=`${factor}:${key}`;
      if(!inverted.has(token))inverted.set(token,[]);
      inverted.get(token).push([index,vector.values[k]]);
    });
  }));
  const edges=[];
  const seen=new Set();
  const candidateScores=new Float64Array(games.length);
  games.forEach((game,index)=>{
    const candidates=[];
    for(const factor of FACTORS) {
      const weight=Math.max(0,weights[factor]??DEFAULT_WEIGHTS[factor]);
      if(!weight)continue;
      const vector=game._vectors[factor];
      // Specific, high-contribution features supply candidates for each active
      // factor; filters never restrict the candidate pool before graph retrieval.
      const terms=vector.keys.map((key,k)=>({key,value:vector.values[k]})).sort((a,b)=>b.value-a.value).slice(0,4);
      for(const {key,value} of terms) {
        const bucket=inverted.get(`${factor}:${key}`)||[];
        const step=bucket.length>96?Math.ceil(bucket.length/96):1;
        const offset=step>1?hash(`${index}:${key}`)%step:0;
        for(let j=offset;j<bucket.length;j+=step) {
          const [other,otherValue]=bucket[j];
          if(other!==index) {
            if(candidateScores[other]===0)candidates.push(other);
            candidateScores[other]+=weight*value*otherValue;
          }
        }
      }
    }
    const shortlist=candidates.sort((a,b)=>candidateScores[b]-candidateScores[a]).slice(0,48);
    const neighbors=shortlist.map(other=>[other,similarityScore(game,games[other],weights)]).sort((a,b)=>b[1]-a[1]).slice(0,7);
    for(const other of candidates)candidateScores[other]=0;
    for(const [other,similarity] of neighbors) {
      const key=index<other?`${index}:${other}`:`${other}:${index}`;
      if(!seen.has(key)){seen.add(key);edges.push([index,other,similarity]);}
    }
  });
  return edges;
}

const REGIONS=[
  ['THE WILD FRONTIER',['survival','open world survival craft','survival crafting']],
  ['KINGDOMS & QUESTS',['rpg','crpg','jrpg','action rpg']],
  ['THE STRATEGY ARCHIPELAGO',['strategy','grand strategy','4x','rts','turn based strategy']],
  ['BEYOND THE CROSSHAIR',['fps','third person shooter','tactical shooter','looter shooter']],
  ['WORLDS IN MOTION',['platformer','2d platformer','3d platformer','metroidvania']],
  ['THE STORYLANDS',['story rich','visual novel','interactive fiction','walking simulator']],
  ['THE MAKER’S COAST',['simulation','city builder','colony sim','automation','management']],
  ['AFTER DARK',['horror','survival horror','psychological horror']],
  ['THE FAST LANE',['racing','racing sim','driving','automobile sim','sports']],
];
function regionsFor(games,points) {
  return REGIONS.map(([label,tags])=>{
    const members=games.map((g,i)=>g._tags?.some(t=>tags.includes(t))?i:-1).filter(i=>i>=0);
    if(members.length<8)return null;
    // Label the densest portion, instead of the midpoint of scattered subgenres.
    const sorted=[...members].sort((a,b)=>(games[b]._popularity||0)-(games[a]._popularity||0)).slice(0,100);
    const x=sorted.reduce((sum,i)=>sum+points[i][0],0)/sorted.length;
    const y=sorted.reduce((sum,i)=>sum+points[i][1],0)/sorted.length;
    return {label,x,y,count:members.length};
  }).filter(Boolean);
}

export function generateLayout(games,weights=DEFAULT_WEIGHTS,initialPositions=null,onProgress=()=>{}) {
  if(!games.length)return {positions:{},regions:[],method:'weighted tag neighbor graph'};
  if(!games[0]._vectors)prepareGames(games);
  onProgress(.08,'Projecting weighted features');
  const projection=align(project(games,weights),games,initialPositions);
  // Retain the semantic UMAP geography when warming an existing map. New
  // weighted neighbors, rather than a wholesale PCA reseed, drive movement.
  const anchors=projection.map((p,i)=>{
    const old=initialPositions?.[games[i].id];
    return old?[old[0]*.92+p[0]*.08,old[1]*.92+p[1]*.08]:p;
  });
  const positions=anchors.map((p,i)=>[...(initialPositions?.[games[i].id] || p)]);
  onProgress(.3,'Finding new neighborhoods');
  const edges=graph(games,weights);
  const n=games.length,fx=new Float64Array(n),fy=new Float64Array(n);
  const jitter=random(126831);
  positions.forEach(p=>{p[0]+=(jitter()-.5)*9;p[1]+=(jitter()-.5)*9;});
  const iterations=70,cellSize=45;
  for(let iteration=0;iteration<iterations;iteration++) {
    const grid=new Map();
    fx.fill(0);fy.fill(0);
    for(let i=0;i<n;i++) {
      const p=positions[i],cx=Math.floor(p[0]/cellSize),cy=Math.floor(p[1]/cellSize),key=`${cx}:${cy}`;
      if(!grid.has(key))grid.set(key,[]);grid.get(key).push(i);
      fx[i]=(anchors[i][0]-p[0])*.003;fy[i]=(anchors[i][1]-p[1])*.003;
    }
    for(const [a,b,similarity] of edges) {
      const dx=positions[b][0]-positions[a][0],dy=positions[b][1]-positions[a][1],distance=Math.hypot(dx,dy)||.1;
      const target=25+65*(1-similarity)**2;
      const force=(distance-target)*.028;
      const x=force*dx/distance,y=force*dy/distance;
      fx[a]+=x;fy[a]+=y;fx[b]-=x;fy[b]-=y;
    }
    for(let i=0;i<n;i++) {
      const p=positions[i],cx=Math.floor(p[0]/cellSize),cy=Math.floor(p[1]/cellSize);
      for(let x=cx-1;x<=cx+1;x++)for(let y=cy-1;y<=cy+1;y++)for(const j of grid.get(`${x}:${y}`)||[]) {
        if(j<=i)continue;
        const dx=p[0]-positions[j][0],dy=p[1]-positions[j][1],square=dx*dx+dy*dy+.8;
        if(square>cellSize*cellSize)continue;
        const force=170/(square+15);
        fx[i]+=dx*force;fy[i]+=dy*force;fx[j]-=dx*force;fy[j]-=dy*force;
      }
    }
    const temperature=1-iteration/iterations*.65;
    for(let i=0;i<n;i++) {
      positions[i][0]+=clamp(fx[i],-13,13)*temperature;
      positions[i][1]+=clamp(fy[i],-13,13)*temperature;
    }
    if(iteration===25||iteration===50)onProgress(.55+iteration/iterations*.4,'Settling the map');
  }
  const result={};
  positions.forEach((p,i)=>{result[games[i].id]=p.map(value=>Math.round(value*100)/100);});
  return {
    positions:result,regions:regionsFor(games,positions),
    method:'Weighted sparse PCA initialization, approximate cosine nearest-neighbor graph, force relaxation',
    factors:weights,edges:edges.length,
  };
}

if(typeof self!=='undefined'&&typeof self.postMessage==='function')self.onmessage=event=>{
  const {type,games,weights=DEFAULT_WEIGHTS,initialPositions,requestId}=event.data;
  if(type!=='layout')return;
  try {
    const result=generateLayout(games,weights,initialPositions,(progress,message)=>self.postMessage({type:'progress',progress,message,requestId}));
    self.postMessage({type:'layout',...result,requestId});
  }catch(error){self.postMessage({type:'error',message:error.message,requestId});}
};
