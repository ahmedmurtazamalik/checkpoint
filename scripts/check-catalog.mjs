// Exercise the actual packaged browser data, without network or a browser install.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createRuntime} from '../server/runtime.js';
import {readCatalog} from './catalog-source.mjs';

const read = path => JSON.parse(fs.readFileSync(path));
const root = 'dist/client';
const manifest = read(root + '/runtime-manifest.json');
const config = read(root + manifest.runtimeConfigUrl);
const {rows} = read(root + manifest.indexUrl);
const map = new Float32Array(new Uint8Array(fs.readFileSync(root + manifest.mapUrl)).buffer);
const ids = new Set(rows.map(row => row[0]));
assert.equal(ids.size, manifest.count);
assert.equal(rows.length, manifest.count);
assert.equal(map.length, 2 * manifest.count);
assert.ok(map.every(Number.isFinite));
assert.ok(manifest.registeredBackgrounds, 'Missing map artwork');
assert.equal(read(root + '/updates.json').catalogSha256, read('dist/data/similarity-embeddings.json').catalogSha256);
const files = fs.readdirSync(root, {recursive:true, withFileTypes:true}).filter(f => f.isFile());
assert.ok(files.length < 20000, 'Static file budget exceeded');
for (const f of files) assert.ok(fs.statSync(f.parentPath + '/' + f.name).size < 25 * 1024 ** 2, f.name);
const batch = read('.cache/releases/batch.json');
const games = readCatalog();
assert.equal(games.length, manifest.count);
assert.ok(games.every((game,i) => game.id === rows[i][0] && game.name === rows[i][1]));
const runtime = await createRuntime(config, async path => new Response(fs.readFileSync(root + path)));
for (const id of new Set(['steam-367520', ...batch.added])) {
  const {game} = await runtime.game(id);
  assert.equal(game.id, id);
  assert.ok(game.discoveryDescription && game.discoveryDescriptionSource?.sources?.length, id);
  const {results} = await runtime.recommendations({id, limit:5});
  assert.ok(results.length && results.every(r => r.game.id !== id && ids.has(r.game.id) && Number.isFinite(r.score)), id);
}
console.log('Verified catalog, map, summaries, recommendations and asset sizes', manifest.count);
