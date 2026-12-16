import {centralMapBounds} from './map-bounds.js?v=2';

const TAU=2*Math.PI;
const RADIAL_BINS=256, ANGULAR_BINS=48, ANGULAR_BANDS=4;
const MIN_CALIBRATION_POINTS=40;
const GEOMETRY_BLEND=.08;

function cumulativeDistribution(counts){
  const cumulative=new Float64Array(counts.length+1);
  for(let i=0;i<counts.length;i++)cumulative[i+1]=cumulative[i]+counts[i];
  const total=cumulative.at(-1);
  if(!total)return null;
  for(let i=1;i<cumulative.length;i++)cumulative[i]/=total;
  return cumulative;
}

function rankIn(cumulative,value){
  if(!cumulative)return value;
  const count=cumulative.length-1;
  const offset=value*count;
  const lower=Math.min(count-1,Math.floor(offset));
  return cumulative[lower]+(offset-lower)*(cumulative[lower+1]-cumulative[lower]);
}

function polarCoordinates(x,y,centerX,centerY,scale){
  const east=(x-centerX)/scale,north=(centerY-y)/scale;
  const lengthSquared=east*east+north*north;
  const radius=1-1/(1+lengthSquared);
  const turn=Math.atan2(north,east)/TAU;
  return {radius,turn:turn<0?turn+1:turn};
}

function findCalibration(points){
  if(points.length<MIN_CALIBRATION_POINTS)return {radial:null,angular:[]};
  const radii=new Uint32Array(RADIAL_BINS);
  for(const {radius} of points)radii[Math.min(RADIAL_BINS-1,Math.floor(radius*RADIAL_BINS))]++;
  const radial=cumulativeDistribution(radii);
  const turns=Array.from({length:ANGULAR_BANDS},()=>new Uint32Array(ANGULAR_BINS));
  for(const {radius,turn} of points){
    const rank=calibratedRank(radial,radius);
    const band=Math.min(ANGULAR_BANDS-1,Math.floor(rank*ANGULAR_BANDS));
    turns[band][Math.min(ANGULAR_BINS-1,Math.floor(turn*ANGULAR_BINS))]++;
  }
  return {radial,angular:turns.map(cumulativeDistribution)};
}

function calibratedRank(distribution,value){
  return GEOMETRY_BLEND*value+(1-GEOMETRY_BLEND)*rankIn(distribution,value);
}

function calibratedTurn(bands,rank,turn){
  if(!bands.length)return turn;
  const band=Math.max(0,Math.min(bands.length-1,rank*bands.length-.5));
  const lower=Math.floor(band),upper=Math.min(bands.length-1,lower+1);
  const start=calibratedRank(bands[lower],turn),end=calibratedRank(bands[upper],turn);
  return start+(band-lower)*(end-start);
}

// Calibrate once from the full overview, including filtered-out games. Each
// equal interval of z has equal sphere area, so the radial rank sets latitude.
// Interpolating circular ranks between bands spreads points around each ring.
export function createGlobeProjection(nodes){
  let xKey='targetX',yKey='targetY',bounds=centralMapBounds(nodes,{xKey,yKey});
  if(!bounds){
    xKey='x';yKey='y';bounds=centralMapBounds(nodes);
  }
  const {minX=0,maxX=0,minY=0,maxY=0}=bounds||{};
  const centerX=(minX+maxX)/2,centerY=(minY+maxY)/2;
  const scale=Math.max(1,.4*Math.max(maxX-minX,maxY-minY));
  const polar=(x,y)=>polarCoordinates(x,y,centerX,centerY,scale);
  const baseline=nodes.filter(node=>Number.isFinite(node[xKey])&&Number.isFinite(node[yKey]));
  const {radial,angular}=findCalibration(baseline.map(node=>polar(node[xKey],node[yKey])));
  return {
    centerX,centerY,scale,
    toSphere(x,y){
      const {radius,turn}=polar(x,y);
      const rank=calibratedRank(radial,radius);
      const angle=TAU*calibratedTurn(angular,rank,turn);
      const z=1-2*rank,circle=2*Math.sqrt(rank*(1-rank));
      return {x:circle*Math.cos(angle),y:circle*Math.sin(angle),z};
    },
  };
}

// At yaw and pitch zero, world +x points right, +y points north and +z
// points toward the viewer. Positive yaw and pitch look east and north.
export function globeAngles({x,y,z}){
  return {yaw:Math.atan2(x,z),pitch:Math.atan2(y,Math.hypot(x,z))};
}

export function globeView(yaw,pitch){
  return {sinYaw:Math.sin(yaw),cosYaw:Math.cos(yaw),sinPitch:Math.sin(pitch),cosPitch:Math.cos(pitch)};
}

export function projectGlobePoint({x,y,z},{sinYaw,cosYaw,sinPitch,cosPitch}){
  const depth=sinYaw*x+cosYaw*z;
  return {x:cosYaw*x-sinYaw*z,y:sinPitch*depth-cosPitch*y,z:cosPitch*depth+sinPitch*y};
}
