import assert from 'node:assert/strict';
import fs from 'node:fs';
import crypto from 'node:crypto';
import {compactIslands} from '../dist/layout-geometry.js';
import {readDynamicGraph,generateDynamicLayout} from '../dist/dynamic-layout-worker.js';
import {findCategoryAnchors} from '../dist/category-anchors.js';

const root=new URL('../dist/client/',import.meta.url),read=name=>fs.readFileSync(new URL(name,root));
const manifest=JSON.parse(read('runtime-manifest.json'));
const mapBytes=read(manifest.mapUrl.slice(1)),coordinates=new Float32Array(mapBytes.buffer.slice(mapBytes.byteOffset,mapBytes.byteOffset+mapBytes.byteLength));
const index=JSON.parse(read(manifest.indexUrl.slice(1))),layout=JSON.parse(fs.readFileSync(new URL('../dist/data/layout.json',import.meta.url)));
const raw=Float32Array.from(index.rows.flatMap(row=>layout.positions[row[0]])),compacted=compactIslands(raw);
assert.deepEqual(coordinates,compacted.coordinates,'The packaged overview must compact excessive island gaps');
assert.deepEqual(manifest.regions,compacted.transformRegions(layout.regions),'Labels must follow their compacted islands');
const dynamic=JSON.parse(read('data/dynamic-layout.json'));
for(const part of dynamic.parts)assert.equal(crypto.createHash('sha256').update(read('data/'+part.url)).digest('hex'),part.sha256,'Repacked graph parts must retain valid integrity hashes');
const bytes=Buffer.concat(dynamic.parts.map(part=>read('data/'+part.url)));
const graph=readDynamicGraph(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength));
assert.equal(layout.modelVersion,manifest.modelVersion,'The layout features must use the catalog scoring model');
assert.equal(graph.meta.modelVersion,manifest.modelVersion,'The interactive map must use the catalog scoring model');
assert.deepEqual(graph.base,coordinates,'Interactive presets must start from the same compacted overview');
assert.deepEqual(await generateDynamicLayout(graph,graph.meta.defaultWeights),coordinates,'Balanced must restore the packaged overview exactly');
const nodes=index.rows.map((row,i)=>({index:i,region:row[6],visible:true,x:coordinates[i*2],y:coordinates[i*2+1]})),anchors=findCategoryAnchors(nodes);
assert.equal(anchors.length,8,'Every broad category must have a representative neighborhood in the shipped overview');
for(const anchor of anchors){
  assert.equal(nodes[anchor.anchorIndex].region,anchor.i,'A category title must be anchored to an actual member of that category');
  const nearest=nodes.map(node=>({region:node.region,distance:(node.x-anchor.x)**2+(node.y-anchor.y)**2})).sort((a,b)=>a.distance-b.distance).slice(0,30);
  assert(nearest.filter(node=>node.region===anchor.i).length>=18,`Category ${anchor.i} must label its own neighborhood, rather than a nearby unrelated cluster`);
}
console.log('Layout packaging checks passed: compact overview, matching labels, identical interactive base, exact Balanced reset, and locally representative category anchors.');
