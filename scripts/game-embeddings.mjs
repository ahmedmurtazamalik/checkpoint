import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {FACTOR_NAMES} from '../server/packed-format.js';
import {createEmbeddingIndex} from '../dist/similarity-embeddings.js';
import {readCatalogBytes} from './catalog-source.mjs';

const defaultDirectory = fileURLToPath(new URL('../dist/data/', import.meta.url));
const digest = value => createHash('sha256').update(value).digest('hex');

/** Load precomputed vectors by the exact catalog order. No model runs at build or query time. */
export function loadGameEmbeddings(games, directory = defaultDirectory, catalogBytes) {
  const metadataPath = path.join(directory, 'similarity-embeddings.json');
  const vectorPath = path.join(directory, 'similarity-embeddings.bin');
  if (!fs.existsSync(metadataPath) && !fs.existsSync(vectorPath)) return null;
  const metadataBytes = fs.readFileSync(metadataPath);
  const metadata = JSON.parse(metadataBytes);
  const bytes = fs.readFileSync(vectorPath);
  if (metadata.format !== 1 || metadata.count !== games.length ||
      !Array.isArray(metadata.factors) || metadata.factors.join() !== FACTOR_NAMES.join() ||
      metadata.idsSha256 !== digest(games.map(game => game.id).join('\n')) ||
      metadata.sha256 !== digest(bytes) || metadata.bytes !== bytes.length) {
    throw new Error('Similarity embeddings do not match the catalog and factor order');
  }
  if (metadata.catalogSha256 && metadata.catalogSha256 !== digest(catalogBytes ?? readCatalogBytes())) {
    throw new Error('The catalog snapshot changed. Rebuild the similarity embeddings.');
  }
  const values = new Int8Array(bytes.buffer, bytes.byteOffset, bytes.length);
  return {metadata, metadataBytes, index:createEmbeddingIndex(values, games.length, metadata.dimensions)};
}
