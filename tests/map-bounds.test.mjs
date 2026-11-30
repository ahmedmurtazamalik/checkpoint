import assert from 'node:assert/strict';
import {centralMapBounds,mapNavigationBounds} from '../dist/map-bounds.js';
import {GameMap,overviewBounds} from '../dist/map-engine.js';

const nodes=Array.from({length:100},(_,i)=>({x:i,y:200-i*2,targetX:i+1000,targetY:400-i,visible:i%2===0}));
nodes.push({x:NaN,y:0,targetX:0,targetY:Infinity},{x:0,y:Infinity,targetX:NaN,targetY:0});
const before=structuredClone(nodes);
assert.deepEqual(centralMapBounds(nodes),{minX:2,maxX:97,minY:6,maxY:196,count:100},'Each axis must trim its own distant 2.5% without depending on input order');
assert.deepEqual(centralMapBounds([...nodes].reverse()),centralMapBounds(nodes),'Registration must be independent of catalog order');
assert.deepEqual(centralMapBounds(nodes,{includeHidden:false}),{minX:2,maxX:96,minY:8,maxY:196,count:50},'A visible overview must trim only the matching games');
assert.deepEqual(centralMapBounds(nodes,{xKey:'targetX',yKey:'targetY'}),{minX:1002,maxX:1097,minY:303,maxY:398,count:100},'Camera framing must be able to use destination coordinates during reflow');
for(const includeHidden of [true,false])assert.deepEqual(overviewBounds(nodes,includeHidden),centralMapBounds(nodes,{xKey:'targetX',yKey:'targetY',includeHidden}),'Camera and decorative terrain must share the same percentile rule');
for(const count of [1,2,39]){
  const small=nodes.slice(0,count);
  assert.deepEqual(centralMapBounds(small),{minX:0,maxX:count-1,minY:200-(count-1)*2,maxY:200,count},'Small maps must retain every valid point');
}
assert.deepEqual(centralMapBounds(nodes.slice(0,40)),{minX:1,maxX:38,minY:124,maxY:198,count:40},'At 40 points, one outlier per axis end may be removed');
for(const values of [[],[{x:NaN,y:1}],[{x:1,y:Infinity}],[{x:1,y:2,visible:false}]])assert.equal(centralMapBounds(values,{includeHidden:false}),null,'An empty or invalid collection must have no bounds');
assert.deepEqual(nodes,before,'Bounds calculations must never sort or edit the source nodes');
const navigationNodes=[
  {targetX:10,targetY:20,fromX:-1000,fromY:-400,visible:true},
  {targetX:1000,targetY:500,fromX:2000,fromY:2000,visible:false},
  {targetX:NaN,targetY:-1e9,fromX:NaN,fromY:-1e9},
  {targetX:1e9,targetY:Infinity,fromX:1e9,fromY:NaN},
],navigationBefore=structuredClone(navigationNodes);
assert.deepEqual(mapNavigationBounds(navigationNodes),{minX:-86,maxX:1096,minY:-76,maxY:596},'Navigation must include hidden destinations, ignore invalid coordinate pairs and add at least 96 world units of padding per side');
assert.deepEqual(mapNavigationBounds(navigationNodes,true),{minX:-1180,maxX:2180,minY:-544,maxY:2144},'Animation navigation must include both endpoints and use 6% padding when it exceeds the minimum');
assert.deepEqual(mapNavigationBounds([{targetX:10,targetY:20}]),{minX:-86,maxX:106,minY:-76,maxY:116},'A singleton must still have useful padded navigation bounds');
assert.deepEqual(mapNavigationBounds([{targetX:NaN,targetY:0,fromX:5,fromY:8}],true),{minX:-91,maxX:101,minY:-88,maxY:104},'A valid animation origin must survive even when its destination is invalid');
for(const invalid of [[],[{targetX:NaN,targetY:0}],[{targetX:1,targetY:Infinity,fromX:NaN,fromY:2}]])for(const includeFrom of [true,false])assert.equal(mapNavigationBounds(invalid,includeFrom),null,'No valid endpoint pairs means no navigation envelope');
const navigationMap=Object.assign(Object.create(GameMap.prototype),{nodes:navigationNodes,layoutAnimating:false,panBounds:null});
const cached=navigationMap.navigationBounds();assert.deepEqual(cached,mapNavigationBounds(navigationNodes));
assert.equal(navigationMap.navigationBounds(),cached,'The navigation object must remain cached while panning, so City endpoint reservation is not repeated');
navigationMap.layoutAnimating=true;navigationMap.panBounds=null;
assert.deepEqual(navigationMap.navigationBounds(),mapNavigationBounds(navigationNodes,true),'Camera and City coverage must share the same animation endpoint envelope');
assert.deepEqual(navigationNodes,navigationBefore,'Navigation bounds must preserve coordinates and visibility');
console.log('Map bounds checks passed: shared central-95 framing, destination/animation endpoints, hidden games, invalid pairs, minimum/relative navigation padding, stable navigation caching, and data preservation.');
