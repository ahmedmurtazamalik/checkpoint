import assert from 'node:assert/strict';
import {ATLAS_BACKGROUND_ASSET,AtlasBackground} from '../dist/atlas-background.js';

const canvases = [];
const makeCanvas = () => {
  const canvas = {width: 0, height: 0, commands: []};
  for (const dimension of ['width', 'height']) {
    let size = 0;
    Object.defineProperty(canvas, dimension, {get: () => size, set(value) {size = value; canvas.commands.length = 0;}});
  }
  const gradient = (...args) => {
    finite(args);
    return {addColorStop(offset, color) {assert(offset >= 0 && offset <= 1); assert.equal(typeof color, 'string');}};
  };
  const target = {
    createLinearGradient: gradient,
    createRadialGradient: gradient,
    createImageData(width, height) {return {data: new Uint8ClampedArray(width * height * 4)};},
    createPattern(source, repeat) {assert.equal(repeat, 'repeat'); return {source};},
  };
  const context = new Proxy(target, {
    get(object, key) {
      if (key in object) return object[key];
      return (...args) => {finite(args); canvas.commands.push([key, ...args]);};
    },
  });
  canvas.getContext = type => {assert.equal(type, '2d'); return context;};
  canvases.push(canvas);
  return canvas;
};
function finite(args) {
  for (const value of args) if (typeof value === 'number') assert(Number.isFinite(value), 'All canvas geometry must be finite');
}
globalThis.document = {createElement(tag) {assert.equal(tag, 'canvas'); return makeCanvas();}};

const viewport = {draws: [], save() {}, restore() {}, drawImage(...args) {finite(args); this.draws.push(args);}};
const atlas = new AtlasBackground();
const map = {theme: 'frontier', width: 1280, height: 720, dpr: 2, camera: {x: 0, y: 0, zoom: .04}};
atlas.draw(viewport, map);
assert.equal(canvases.length, 0, 'Other themes must not allocate an Atlas surface');
map.theme = 'atlas';

for (const [width, height, dpr] of [[1280,720,2], [390,844,3], [7680,4320,4], [2560,480,1], [1,1,1]]) {
  Object.assign(map, {width, height, dpr});
  atlas.draw(viewport, map);
  const sheet = atlas.canvas;
  assert(sheet.width * sheet.height <= 2505000, 'High-resolution screens must stay within the existing bounded surface budget');
  assert(sheet.width <= Math.ceil((width + 64) * 1.5), 'Backing resolution must retain the 1.5x density limit');
  assert(sheet.commands.length > 0 && sheet.commands.length < 15000, 'Illustrated detail must have bounded paint work at every aspect ratio');
  const commandCount = sheet.commands.length;
  const allocationCount = canvases.length;
  for (const [x, y, zoom] of [[100,-60,.005], [1e8,-1e8,256], [0,0,.04]]) {
    map.camera = {x, y, zoom};
    const before = viewport.draws.length;
    atlas.draw(viewport, map);
    assert.equal(viewport.draws.length, before + 1, 'Each frame must only composite one cached sheet');
    assert.equal(sheet.commands.length, commandCount, 'Pan and zoom must not regenerate the illustration');
    assert.equal(canvases.length, allocationCount, 'Camera movement must not allocate any additional surfaces');
    const [, dx, dy, dw, dh] = viewport.draws.at(-1);
    assert(dw + dx >= width && dh + dy >= height && dx <= 0 && dy <= 0, 'The cached margin must cover camera drift without exposing an edge');
  }
}

const draws = viewport.draws.length;
map.width = 0;
atlas.draw(viewport, map);
assert.equal(viewport.draws.length, draws, 'A hidden viewport must not draw or allocate');
atlas.destroy();
assert.equal(atlas.canvas, null);
assert.equal(atlas.key, null);

const requests=[];
const image={naturalWidth:0,naturalHeight:0,set src(url){requests.push(url);}};
const illustrated=new AtlasBackground({imageFactory:()=>image});
Object.assign(map,{width:390,height:844,theme:'frontier'});
illustrated.draw(viewport,map);assert.equal(requests.length,0);
map.theme='atlas';illustrated.draw(viewport,map);
assert.deepEqual(requests,[ATLAS_BACKGROUND_ASSET]);
image.naturalWidth=1536;image.naturalHeight=1024;image.onload();
assert.equal(map.needsDraw,true,'Decoding must schedule a redraw of the active background');
illustrated.draw(viewport,map);
const imageDraws=illustrated.canvas.commands.filter(([method])=>method==='drawImage');
assert.equal(imageDraws.length,1,'The approved image replaces the procedural loading sheet');
const [,source,sourceX,sourceY,sourceWidth,sourceHeight,, ,width,height]=imageDraws[0];
assert.equal(source,image);
assert(sourceX>0&&Math.abs(sourceY)<1e-8,'Portrait layouts must center their cover crop');
assert(Math.abs(width/sourceWidth-height/sourceHeight)<1e-10,'The approved background must keep its aspect ratio');
assert.equal(requests.length,1);
illustrated.destroy();
assert.equal(image.onload,null,'Destroy must detach the image callback');
delete globalThis.document;
console.log('Atlas background checks passed: bounded detail and backing pixels, one cached image per frame, allocation-free camera movement, finite geometry across aspect ratios, and theme/hidden-viewport lifecycle.');
