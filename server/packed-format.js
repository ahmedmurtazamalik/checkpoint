/** Versioned, little-endian, typed-array storage. No per-game vector objects. */
export const MAGIC = 0x57415950;
export const FORMAT_VERSION = 2;
export const normalize = value => String(value ?? '').toLowerCase().replace(/&/g, ' and ').replace(/[^a-z0-9]+/g, ' ').trim()
  .replace(/\brogue like\b/g,'roguelike').replace(/\brogue lite\b/g,'roguelite').replace(/\bsoulslike\b/g,'souls like');
export const FACTOR_NAMES = ['gameplay','combat','exploration','story','atmosphere','challenge'];
export const align4 = n => (n + 3) & ~3;

export function decodeFeatures(buffer, schema) {
  const header=new Uint32Array(buffer,0,8);
  if(header[0]!==MAGIC || header[1]!==FORMAT_VERSION || header[2]!==schema.count) throw Error('Incompatible recommendation index');
  const output={};
  const types={u32:Uint32Array,u16:Uint16Array,u8:Uint8Array,i8:Int8Array,f32:Float32Array};
  for(const [name,section] of Object.entries(schema.sections)) output[name]=new types[section.type](buffer,section.offset,section.length);
  return output;
}

export function shardFor(id, count=256) {
  let hash=2166136261;
  for(const character of String(id)) hash=Math.imul(hash^character.charCodeAt(0),16777619);
  return (hash>>>0)%count;
}
