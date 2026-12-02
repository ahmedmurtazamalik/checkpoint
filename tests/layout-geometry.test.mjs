import assert from 'node:assert/strict';
import {buildOverviewGeometry,compactIslands} from '../dist/layout-geometry.js';

const source=new Float32Array([0,0, 4,0, 0,4, 4,4, 1000,200, 1004,200, 1000,204, 1004,204, 1800,200, 1804,204]);
const compacted=compactIslands(source,{cellSize:16,maxGap:100});
assert.equal(compacted.componentCount,3);
assert.equal(compacted.movedComponents,2);
assert.deepEqual(source,new Float32Array([0,0,4,0,0,4,4,4,1000,200,1004,200,1000,204,1004,204,1800,200,1804,204]),'Compaction must not mutate its source');
assert.deepEqual(compacted.coordinates.slice(0,8),source.slice(0,8),'The largest island anchors the overview');
for(const indices of [[0,1,2,3],[4,5,6,7],[8,9]]){
  const first=indices[0];
  for(const i of indices)for(const axis of [0,1])assert(Math.abs((compacted.coordinates[i*2+axis]-compacted.coordinates[first*2+axis])-(source[i*2+axis]-source[first*2+axis]))<.0001,'Rigid translations must preserve local island geometry');
}
const gap=(a,b)=>Math.hypot(compacted.coordinates[b*2]-compacted.coordinates[a*2],compacted.coordinates[b*2+1]-compacted.coordinates[a*2+1]);
assert(gap(3,4)<110&&gap(7,8)<110,'Excessive ocean gaps must shrink to nearby island boundaries');
assert.deepEqual(compactIslands(compacted.coordinates,{cellSize:16,maxGap:100}).coordinates,compacted.coordinates,'An already compact overview must stay stable');
assert.deepEqual(compactIslands(source,{cellSize:16,maxGap:100}).coordinates,compacted.coordinates,'Compaction must be deterministic');
const regions=compacted.transformRegions([{label:'ISLAND',x:1002,y:202}]);
assert(Math.abs(regions[0].x-(compacted.coordinates[8]+2))<.0001&&Math.abs(regions[0].y-(compacted.coordinates[9]+2))<.0001,'Region labels must follow the same island translation');
assert.equal(regions[0].label,'ISLAND');

// An island's direct path crosses a separate island: stop before the obstacle.
const blocked=new Float32Array([0,0,4,0,0,4,4,4, 1000,0,1004,4, 1000,500,1004,504, 500,250,504,254]);
const safe=compactIslands(blocked,{cellSize:16,maxGap:100,clearance:4});
for(let a=0;a<blocked.length/2;a++)for(let b=a+1;b<blocked.length/2;b++){
  const originalDistance=Math.hypot(blocked[a*2]-blocked[b*2],blocked[a*2+1]-blocked[b*2+1]);
  if(originalDistance>16)assert(Math.hypot(safe.coordinates[a*2]-safe.coordinates[b*2],safe.coordinates[a*2+1]-safe.coordinates[b*2+1])>4,'Compaction must keep separate islands from overlapping');
}
assert.deepEqual(compactIslands(new Float32Array()).coordinates,new Float32Array());
assert.throws(()=>compactIslands([0]),/paired/);
assert.throws(()=>compactIslands([NaN,0]),/Invalid/);

const crowded = new Float32Array([16,16, 16,16, 16.12,16.08, 25,24]);
const spaced = buildOverviewGeometry(crowded).coordinates;
assert.deepEqual(buildOverviewGeometry(crowded).coordinates,spaced,'Point spacing must be deterministic');
assert.deepEqual(crowded,new Float32Array([16,16, 16,16, 16.12,16.08, 25,24]),'Point spacing must preserve the input');
assert.deepEqual(spaced.slice(6),crowded.slice(6),'Already separated points must stay in place');
for(let i=0;i<6;i+=2){
  assert(Math.hypot(spaced[i]-crowded[i],spaced[i+1]-crowded[i+1])<2.501,'Crowded points must stay near their original position');
  for(let j=i+2;j<6;j+=2)assert(Math.hypot(spaced[i]-spaced[j],spaced[i+1]-spaced[j+1])>1.5,'Overlapping points must gain separation');
}
console.log('Layout geometry checks passed: bounded island compaction, rigid island geometry, obstacle clearance, matching region labels, and deterministic local point spacing.');
