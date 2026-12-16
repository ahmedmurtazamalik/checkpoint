import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {buildOverviewGeometry,POINT_SPACING} from '../dist/layout-geometry.js';
import {extendOverview,packOverview} from '../scripts/incremental-layout.mjs';

const base = {
  positions:{a:[10,10], b:[10,10], c:[11,11], d:[1700,330], e:[1701,331]},
  regions:[{label:'Puzzle', x:1700, y:330}], count:5, modelVersion:'v1',
};
const baseIds = Object.keys(base.positions);
const original = buildOverviewGeometry(Float32Array.from(Object.values(base.positions).flat()));
assert.ok(original.coordinates[6] < 500, 'The test island must move during compaction');
assert.notEqual(original.coordinates[0],original.coordinates[2], 'The test dots must separate during spacing');

const row = (id,keys,values = keys.map(() => 1)) => ({id,keys,values});
const rows = [row('a',[0]), row('b',[1]), row('c',[2,7],[2,8]), row('d',[2],[.1]), row('e',[3])];
const additions = Array.from({length:12},(_,i) => row('new-'+i,[2,4],[1,.4]));
const all = [...rows,...additions];
const first = extendOverview(base,all,'v1');
assert.equal(first.count,all.length);
assert.deepEqual(extendOverview(base,[...all].reverse(),'v1'),first,'Placements must ignore catalog order');
assert.equal(extendOverview(first,all,'v1'),first,'Replaying an accepted batch must be a no-op');
assert.equal(Object.keys(base.positions).length,5,'Do not mutate the original projection');
assert.deepEqual(Object.values(first.incrementalAnchors),additions.map(()=>'d'),
  'Use cosine similarity to choose the anchor even when a weaker match has a larger raw dot product');

function checkPositions(layout, orderedRows, oldIds, previous) {
  const ids = orderedRows.map(row => row.id);
  const packed = packOverview(layout,ids);
  const point = id => [...packed.coordinates.slice(ids.indexOf(id)*2,ids.indexOf(id)*2+2)];
  oldIds.forEach((id,i) => {
    assert.deepEqual(point(id),[...previous.coordinates.slice(2*i,2*i+2)],'Preserve each displayed position');
  });
  assert.deepEqual(packed.transformRegions(layout.regions),original.transformRegions(base.regions));
  for (const id of ids.filter(id => !oldIds.includes(id))) {
    const [x,y] = point(id);
    assert.ok(Math.hypot(x-point('d')[0],y-point('d')[1]) < 20,'Keep additions on their anchor island');
    for (const other of ids) {
      if (other !== id) assert.ok(Math.hypot(x-point(other)[0],y-point(other)[1]) > POINT_SPACING,
        'New dots must avoid both existing and newly added points');
    }
  }
  return packed;
}
const reordered = [...all].reverse();
const firstPacked = checkPositions(first,reordered,baseIds,original);
const next = [row('next',[4]), ...all];
const second = extendOverview(first,next,'v1');
assert.equal(second.incrementalAnchors.next,'d','A match from an earlier batch inherits the original island');
checkPositions(second,next,reordered.map(row => row.id),firstPacked);
for (const id of baseIds) assert.deepEqual(second.positions[id],base.positions[id]);
for (const {id} of additions) assert.deepEqual(second.positions[id],first.positions[id]);

assert.throws(() => extendOverview(base,rows.slice(1),'v1'),/cannot remove/);
assert.throws(() => extendOverview(base,rows,'v2'),/similarity model changed/);
assert.throws(() => extendOverview(base,[...rows,rows[0]],'v1'),/Duplicate/);
assert.throws(() => extendOverview(base,[...rows,row('unknown',[55])],'v1'),/No shared layout evidence/);
assert.throws(() => packOverview({...base,incrementalAnchors:{b:'missing'}},baseIds),/Invalid incremental/);
assert.throws(() => packOverview({...base,positions:{...base.positions,a:[0,NaN]}},baseIds),/finite map position/);

for (const flag of ['--preserve-overview','--force-graph']) {
  const attempt = spawnSync(process.execPath,['scripts/build-layout.mjs','--incremental',flag],{
    cwd:new URL('../',import.meta.url),encoding:'utf8',
  });
  assert.notEqual(attempt.status,0);
  assert.match(attempt.stderr,/Choose only one/);
}
console.log('Incremental map checks passed for two batches, reordered IDs, spacing, preserved labels and invalid inputs.');
