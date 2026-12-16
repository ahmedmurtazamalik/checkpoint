/** Append reviewed release copy in bounded shards without rewriting existing shards. */
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {readCatalog} from './catalog-source.mjs';
import {readDiscoveryDescriptions,validateDiscoveryDescriptionRecord} from './discovery-descriptions.mjs';

const directory = fileURLToPath(new URL('./discovery-descriptions/', import.meta.url));
const {games,summaries} = JSON.parse(fs.readFileSync(0, 'utf8'));
const old = readCatalog();
readDiscoveryDescriptions(old, {requireComplete:true});
if (!games.length || games.length !== summaries.length) throw Error('Missing release summaries');
const content = games.map((game,i) => {
  const row = validateDiscoveryDescriptionRecord(summaries[i], game);
  if (!row) throw Error('Incomplete summary for '+game.id);
  return JSON.stringify(row)+'\n';
}).join('');
if (Buffer.byteLength(content)>4*1024**2) throw Error('Batch exceeds one description shard');
const last = Math.max(...fs.readdirSync(directory).filter(f=>/^\d+\.jsonl$/.test(f)).map(f=>parseInt(f,10)));
const shard = path.join(directory, String(last+1).padStart(4,'0')+'.jsonl');
fs.writeFileSync(shard, content, {flag:'wx'});
try {
  const {coverage} = readDiscoveryDescriptions([...old,...games], {requireComplete:true});
  fs.writeFileSync(path.join(directory,'coverage.json'), JSON.stringify(coverage,null,2)+'\n');
} catch (error) {
  fs.unlinkSync(shard);
  throw error;
}
