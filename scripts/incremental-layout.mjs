import {buildOverviewGeometry,POINT_SPACING} from '../dist/layout-geometry.js';
import {SpatialIndex} from '../dist/spatial-index.js';

// A new dot inherits the displacement of its anchor when the UMAP islands
// are compacted and spaced. The original cohort always runs in fit order,
// even if a review-count change reorders the catalog for packaging.
export function packOverview(layout, ids) {
  const {positions, incrementalAnchors = {}} = layout;
  const original = Object.keys(positions);
  if (!original.length || original.length !== ids.length || new Set(ids).size !== ids.length)
    throw Error('Overview and catalog must have the same unique IDs');
  for (const id of ids) {
    const point = positions[id];
    if (!Object.hasOwn(positions,id) || !Array.isArray(point) || point.length !== 2 || !point.every(Number.isFinite))
      throw Error('Missing finite map position: ' + id);
  }
  const baseIds = original.filter(id => !Object.hasOwn(incrementalAnchors,id));
  const index = new Map(baseIds.map((id,i) => [id,2*i]));
  for (const [id,anchor] of Object.entries(incrementalAnchors)) {
    if (!Object.hasOwn(positions,id) || !index.has(anchor))
      throw Error('Invalid incremental map anchor for ' + id);
  }
  const base = buildOverviewGeometry(Float32Array.from(baseIds.flatMap(id => positions[id])));
  const align = source => {
    const result = new Float32Array(ids.length * 2);
    ids.forEach((id,i) => {
      const anchor = incrementalAnchors[id] ?? id;
      const start = index.get(anchor);
      result[2*i] = source[start] + (positions[id][0] - positions[anchor][0]);
      result[2*i+1] = source[start+1] + (positions[id][1] - positions[anchor][1]);
    });
    return result;
  };
  return {coordinates:align(base.coordinates), compacted:align(base.compacted), transformRegions:base.transformRegions};
}

// Match the overview's cosine distance over the exported, weighted factor
// blocks. Keys within each row are sorted by factor, then term.
function nearestAnchor(query, candidates) {
  let best = 0, anchor;
  for (const {row,norm} of candidates) {
    if (!norm) continue;
    let dot = 0, i = 0, j = 0;
    while (i < query.keys.length && j < row.keys.length) {
      if (query.keys[i] < row.keys[j]) i++;
      else if (query.keys[i] > row.keys[j]) j++;
      else dot += query.values[i++] * row.values[j++];
    }
    // The query norm is constant across candidates.
    const score = dot / norm;
    if (score > best || (score === best && score > 0 && row.id < anchor)) {
      best = score;
      anchor = row.id;
    }
  }
  if (!anchor) throw Error('No shared layout evidence for ' + query.id + '. Review its gameplay metadata.');
  return anchor;
}

// Check collisions in the displayed map, including earlier games from this
// batch. A deterministic spiral stays local and never pushes old points.
function placementSearch(coordinates) {
  const existing = Array.from({length:coordinates.length/2}, (_,i) => ({x:coordinates[i*2],y:coordinates[i*2+1]}));
  const grid = new SpatialIndex(POINT_SPACING * 4).rebuild(existing);
  const placed = [];
  return (id, [x,y], [packedX,packedY]) => {
    for (let step = 1; step <= 4096; step++) {
      const radius = .75 * Math.sqrt(step), angle = step * Math.PI * (3 - Math.sqrt(5));
      const rawX = Math.round((x + Math.cos(angle) * radius) * 100) / 100;
      const rawY = Math.round((y + Math.sin(angle) * radius) * 100) / 100;
      const px = Math.fround(packedX + (rawX - x)), py = Math.fround(packedY + (rawY - y));
      if (grid.nearest(px,py,POINT_SPACING) >= 0) continue;
      if (placed.some(([a,b]) => (a-px)**2 + (b-py)**2 <= POINT_SPACING**2)) continue;
      placed.push([px,py]);
      return [rawX,rawY];
    }
    throw Error('No free map position near the anchor for ' + id + '. Refit the overview.');
  };
}

export function extendOverview(previous, rows, modelVersion) {
  if (previous.modelVersion !== modelVersion)
    throw Error('The similarity model changed. Refit the overview before adding games.');
  const oldIds = Object.keys(previous.positions);
  const byId = new Map(rows.map(row => [row.id,row]));
  if (byId.size !== rows.length) throw Error('Duplicate catalog ID in map features');
  for (const id of oldIds) {
    if (!byId.has(id)) throw Error('Incremental layout cannot remove game: ' + id);
  }
  const {coordinates} = packOverview(previous, oldIds);
  const additions = [...byId.keys()].filter(id => !Object.hasOwn(previous.positions,id)).sort();
  if (!additions.length) return previous;

  const positions = {...previous.positions};
  const incrementalAnchors = {...previous.incrementalAnchors};
  const offset = new Map(oldIds.map((id,i) => [id,2*i]));
  const candidates = oldIds.map(id => {
    const row = byId.get(id);
    return {row,norm:Math.sqrt(row.values.reduce((sum,v) => sum + v*v, 0))};
  });
  const findSpot = placementSearch(coordinates);
  for (const id of additions) {
    const neighbor = nearestAnchor(byId.get(id), candidates);
    // Flatten links to the original cohort, so packaging needs no chain walk.
    const anchor = incrementalAnchors[neighbor] ?? neighbor;
    const start = offset.get(anchor);
    incrementalAnchors[id] = anchor;
    positions[id] = findSpot(id, positions[neighbor], [
      coordinates[start] + (positions[neighbor][0] - positions[anchor][0]),
      coordinates[start+1] + (positions[neighbor][1] - positions[anchor][1]),
    ]);
  }
  return {...previous, positions, incrementalAnchors, count:rows.length};
}
