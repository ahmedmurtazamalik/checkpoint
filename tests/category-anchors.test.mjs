import assert from 'node:assert/strict';
import {findCategoryAnchors} from '../dist/category-anchors.js';

function cluster({x,y,region,count=80,spread=20,start=0}){
  return Array.from({length:count},(_,i)=>({index:start+i,x:x+Math.cos(i*2.399963)*Math.sqrt(i/count)*spread,y:y+Math.sin(i*2.399963)*Math.sqrt(i/count)*spread,region,visible:true}));
}
const wrongMiddle=cluster({x:0,y:0,region:1,count:160,spread:40});
const left=cluster({x:-200,y:-100,region:0,start:160});
const right=cluster({x:200,y:100,region:0,start:240});
const nodes=[...wrongMiddle,...left,...right];
const original=structuredClone(nodes);
const anchors=findCategoryAnchors(nodes,{categoryCount:3});
assert.equal(anchors.length,2,'Only categories with visible members receive anchors');
for(const anchor of anchors){
  const member=nodes.find(node=>node.index===anchor.anchorIndex);
  assert.equal(member.region,anchor.i,'A category anchor must be one of its actual members');
  assert.equal(anchor.x,member.x);assert.equal(anchor.y,member.y);
  assert(anchor.purity>=.9,'A label must describe the local game neighborhood');
  const nearest=nodes.map(node=>({node,distance:(node.x-anchor.x)**2+(node.y-anchor.y)**2})).sort((a,b)=>a.distance-b.distance).slice(0,30);
  assert(nearest.filter(({node})=>node.region===anchor.i).length>=27,'Independently measured nearest games must agree with the label');
}
const split=anchors.find(anchor=>anchor.i===0);
assert(Math.abs(split.x)>150,'A split category must not be labeled at its unrelated global median');
assert.equal(split.count,160,'Category counts include all islands, not just the labeled one');
assert.deepEqual(findCategoryAnchors(nodes,{categoryCount:3}),anchors,'Anchor selection must be deterministic');
assert.deepEqual(nodes,original,'Choosing labels must not move games or change classification');

const filtered=nodes.map(node=>({...node,visible:node.region===0&&node.x>0}));
const filteredAnchor=findCategoryAnchors(filtered,{categoryCount:3});
assert.equal(filteredAnchor.length,1);assert.equal(filteredAnchor[0].count,80);
assert(filteredAnchor[0].x>150,'Filtering must choose an anchor among remaining visible games');
assert.equal(filteredAnchor[0].purity,1,'Hidden games must not affect local category concentration');
const shifted=filtered.map(node=>({...node,x:node.x+1000,y:node.y-700}));
const shiftedAnchor=findCategoryAnchors(shifted,{categoryCount:3})[0];
assert(shiftedAnchor.x>1150&&shiftedAnchor.y<-550,'Anchors must follow the current layout after reflow');
assert.equal(shiftedAnchor.purity,1);

const large=cluster({x:0,y:0,region:0,count:250,start:0,spread:50});
const outlier=cluster({x:700,y:0,region:0,count:3,start:250,spread:2});
const other=cluster({x:300,y:300,region:1,count:100,start:253});
assert(Math.abs(findCategoryAnchors([...large,...outlier,...other])[0].x)<100,'A tiny remote pocket must not displace the representative category island');
assert.deepEqual(findCategoryAnchors([]),[]);
assert.deepEqual(findCategoryAnchors([{x:NaN,y:0,region:0},{x:0,y:0,region:0,visible:false}]),[]);
const single=findCategoryAnchors([{x:4,y:8,region:2}]);
assert.equal(single[0].i,2);assert.equal(single[0].x,4);assert.equal(single[0].y,8);assert.equal(single[0].purity,1);
const sparse=[{index:0,x:-1e12,y:-1e12,region:0},{index:1,x:1e12,y:1e12,region:1}];
const sparseAnchors=findCategoryAnchors(sparse);
assert.equal(sparseAnchors.length,2,'Sparse enormous spans must complete without walking empty space');
assert(sparseAnchors.every(anchor=>anchor.support===1&&anchor.purity===.5),'Sparse queries must still include the true nearest visible games');
console.log('Category anchor checks passed: local membership, split islands, representative support, visibility, reflow, and determinism.');
