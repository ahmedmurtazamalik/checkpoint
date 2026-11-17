import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {gzipSync} from 'node:zlib';
import {readCatalog,readCatalogBytes} from '../scripts/catalog-source.mjs';

const directory=fs.mkdtempSync(path.join(os.tmpdir(),'waypoint-catalog-source-'));
try{
  const bytes=Buffer.from('[{"id":"test-game","name":"Pokémon 日本語"}]\n');
  fs.writeFileSync(path.join(directory,'games.json.gz'),gzipSync(bytes,{mtime:0}));
  assert.deepEqual(readCatalogBytes({directory}),bytes,'Gzip-only fresh clones must preserve exact uncompressed source bytes');
  assert.equal(readCatalog({directory})[0].name,'Pokémon 日本語');
  fs.writeFileSync(path.join(directory,'games.json'),'[]');
  assert.deepEqual(readCatalogBytes({directory}),bytes,'Canonical gzip must win over a stale ignored JSON copy');
  fs.writeFileSync(path.join(directory,'games.json.gz'),'corrupt');
  assert.throws(()=>readCatalogBytes({directory}),'A corrupt canonical source must not silently fall back to stale JSON');
  fs.unlinkSync(path.join(directory,'games.json.gz'));
  assert.deepEqual(readCatalog({directory}),[],'Local JSON-only catalogs remain readable before the first compressed export');
  console.log('Catalog source checks passed: gzip-only clones, exact bytes, canonical precedence, corruption errors, and JSON fallback.');
}finally{fs.rmSync(directory,{recursive:true,force:true});}
