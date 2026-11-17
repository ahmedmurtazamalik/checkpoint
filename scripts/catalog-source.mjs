/** Read the canonical compressed source without requiring a generated JSON copy. */
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {gunzipSync} from 'node:zlib';

const defaultDirectory=fileURLToPath(new URL('../dist/data/',import.meta.url));

export function readCatalogBytes({directory=defaultDirectory}={}) {
  const compressed=path.join(directory,'games.json.gz');
  let source;
  try{source=fs.readFileSync(compressed);}catch(error){
    if(error.code!=='ENOENT')throw error;
    return fs.readFileSync(path.join(directory,'games.json'));
  }
  // A corrupt canonical source is an error; never hide it with stale local JSON.
  return gunzipSync(source);
}

export function readCatalog(options) {
  return JSON.parse(readCatalogBytes(options).toString('utf8'));
}
