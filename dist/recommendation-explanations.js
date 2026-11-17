// Phrase only the shared evidence returned by the ranking API.
const PHRASES = {
  'story rich':'story-driven play', 'open world':'open-world exploration',
  'stealth':'stealth gameplay', 'metroidvania':'Metroidvania exploration',
  'souls like':'Souls-like gameplay', 'soulslike':'Souls-like gameplay',
  'action rpg':'action RPG gameplay', 'rpg':'role-playing elements',
  'exploration':'exploration', 'multiple endings':'multiple endings',
  'choices matter':'meaningful player choices', 'branching narratives':'branching stories',
  'difficult':'challenging gameplay', 'unforgiving':'unforgiving challenges',
  'fast paced':'fast-paced play', 'boss rush':'boss-focused challenges',
  'platformer':'platforming', '2d platformer':'2D platforming',
  '3d platformer':'3D platforming', 'precision platformer':'precision platforming',
  'puzzle platformer':'puzzle platforming', 'puzzle':'puzzles',
  'swordplay':'sword-based combat', 'hack and slash':'hack-and-slash combat',
  'turn based combat':'turn-based battles', 'turn based tactics':'turn-based tactics',
  'turn based strategy':'turn-based strategy', 'tactical':'tactical gameplay',
  'roguelike':'roguelike runs', 'roguelite':'roguelite runs',
  'survival':'survival mechanics', 'survival horror':'survival horror',
  'psychological horror':'psychological horror', 'horror':'horror themes',
  'dark fantasy':'dark fantasy worlds', 'fantasy':'fantasy settings', 'medieval':'medieval settings',
  'sci fi':'science-fiction settings', 'science fiction':'science-fiction settings',
  'cyberpunk':'cyberpunk settings', 'atmospheric':'an atmospheric world',
  'cinematic':'cinematic presentation', 'female protagonist':'female protagonists',
  'character customization':'character customization', 'lore rich':'rich world lore',
  'pixel graphics':'pixel-art visuals', 'pixel art':'pixel-art visuals',
  'hand drawn':'hand-drawn art', 'stylized':'stylized visuals',
  'resource management':'resource management', 'base building':'base building',
  'crafting':'crafting', 'building':'building mechanics',
  'relaxing':'a relaxed pace', 'cozy':'a cozy atmosphere',
};
const key = text => text.toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
const join = items => items.length<3 ? items.join(' and ') : `${items.slice(0,-1).join(', ')}, and ${items.at(-1)}`;

export function describeSimilarity(reasons) {
  const labels=[...new Map((Array.isArray(reasons)?reasons:[])
    .filter(label=>typeof label==='string'&&label.trim())
    .map(label=>[key(label),label.trim()])).values()].slice(0,3);
  if(!labels.length)return 'A broader match across your chosen factors.';
  const traits=[...new Set(labels.map(label=>PHRASES[key(label)]||label))];
  // Unknown taxonomy labels stay literal instead of gaining invented detail.
  return labels.every(label=>PHRASES[key(label)])
    ? `Both feature ${join(traits)}.`
    : `Shared traits: ${join(traits)}.`;
}
