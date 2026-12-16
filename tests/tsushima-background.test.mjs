import assert from 'node:assert/strict';
import {TsushimaBackground} from '../dist/tsushima-background.js';

let allocations = 0;
let layers = 0;
const gradient = {addColorStop() {}};
const canvas = () => {
  allocations++;
  const sheet = {width: 300, height: 150};
  const context = {
    canvas: sheet,
    createLinearGradient: () => gradient,
    createRadialGradient: () => gradient,
    createImageData: (w, h) => ({data: new Uint8ClampedArray(w * h * 4)}),
    createPattern: () => ({}),
    save() { layers++; },
    restore() { assert(layers > 0); layers--; },
    setTransform() {}, translate() {}, rotate() {}, scale() {},
    moveTo() {}, lineTo() {}, beginPath() {}, closePath() {}, ellipse() {},
    clip() {}, stroke() {}, fill() {}, fillRect() {}, putImageData() {},
  };
  sheet.getContext = () => context;
  return sheet;
};
globalThis.document = {createElement: canvas};
globalThis.Path2D = class { moveTo() {} ellipse() {} };

const frames = [];
const screen = {
  save() {}, restore() {},
  drawImage(sheet, ...rect) { frames.push({sheet, rect, alpha: this.globalAlpha}); },
};
const art = new TsushimaBackground();
const map = {theme:'atlas', width:1440, height:900, dpr:1, camera:{zoom:.5}, overviewZoom:.5};
art.draw(screen, map);
map.theme = 'tsushima';
map.width = 0;
art.draw(screen, map);
assert.equal(allocations, 0, 'Hidden or inactive maps should allocate nothing');
assert.equal(frames.length, 0);

for (const [width, height, dpr] of [[1440,900,1], [390,844,3], [7680,4320,4], [12000,140,2]]) {
  Object.assign(map, {width, height, dpr});
  map.camera.zoom = map.overviewZoom;
  art.draw(screen, map);
  const {sheet, rect, alpha} = frames.at(-1);
  assert.equal(layers, 0, 'Canvas state must balance across portrait and landscape crops');
  assert.equal(alpha, 1, 'Show the full illustration in overview');
  assert.deepEqual(rect, [0, 0, width, height]);
  assert(sheet.width * sheet.height <= 2_500_000);
  assert(Math.max(sheet.width, sheet.height) <= 4096);

  const before = allocations;
  for (const zoom of [.01, 1, 64, 256]) {
    map.camera = {x: 10_000 * zoom, y: -500 * zoom, zoom};
    const count = frames.length;
    art.draw(screen, map);
    assert.equal(frames.length, count + 1, 'A camera change composites a single sheet');
    assert.equal(frames.at(-1).sheet, sheet);
    assert.equal(allocations, before, 'Pan and zoom should reuse the painted sheet');
    const opacity = frames.at(-1).alpha;
    if (zoom <= map.overviewZoom) assert.equal(opacity, 1);
    else assert(opacity > 0 && opacity < 1, 'Detail zoom subdues the landscape');
  }
}

art.destroy();
assert.equal(art.canvas, null);
art.draw(screen, map);
assert.notEqual(frames.at(-1).sheet, frames.at(-2).sheet, 'The theme can be reopened after release');
art.destroy();
delete globalThis.document;
delete globalThis.Path2D;
console.log('Tsushima background checks passed.');
