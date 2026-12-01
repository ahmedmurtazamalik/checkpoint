/**
 * Structured, positive gameplay evidence. Terms describe things a player does,
 * how a game is organized, or the experience of playing it. A missing term is
 * unknown. Neither discovery copy, audience information nor names enter the model.
 */
export const GAMEPLAY_PROFILE_VERSION = '2';

const words = value => String(value ?? '').toLowerCase().replace(/&/g, ' and ')
  .replace(/['’]/g, '').replace(/[^a-z0-9]+/g, ' ').trim()
  .replace(/\brogue like\b/g, 'roguelike').replace(/\brogue lite\b/g, 'roguelite')
  .replace(/\bco operative\b|\bcooperative\b/g, 'co op')
  .replace(/\bperma death\b/g, 'permadeath').replace(/\bsoulslike\b/g, 'souls like');
const tagList = terms => terms.split('|').map(words);
const fact = (term, family, factors, {tags = '', text, when, secondary = false, tagSecondary = false} = {}) =>
  ({term, family, factors, tags: tagList(tags).filter(Boolean), text, when, secondary, tagSecondary});
const has = (...terms) => {
  const keys = terms.map(words);
  return known => keys.every(key => known.has(key)) ? keys : null;
};
const any = (...terms) => {
  const keys = terms.map(words);
  return known => {
    const best = keys.reduce((result, key) => (known.get(key)?.priority || 0) > (known.get(result)?.priority || 0) ? key : result, null);
    return best ? [best] : null;
  };
};
const all = (...conditions) => known => {
  const matched = conditions.map(condition => condition(known));
  return matched.every(Boolean) ? [...new Set(matched.flat())] : null;
};
const foreground = term => {
  const key = words(term);
  return known => (known.get(key)?.priority ?? 0) >= .69 ? [key] : null;
};

const FACTS = [
  // Structure and progression. A genre can support a narrower loop only where
  // the genre's definition entails it, such as repeated runs in roguelites.
  fact('mission driven progression', 'progression', {gameplay:1.06, story:.76}, {
    text:/\b(?:complete|undertake|accept|take on|embark on)\s+(?:(?:story|main|a series of|different|a variety of)\s+)?(?:missions|quests)\b|\b(?:mission[- ]based|quest[- ]driven|objective[- ]based) (?:gameplay|progression|campaign)\b|\b(?:progress|advance) through (?:the|a) (?:story|campaign) by (?:completing|finishing)\b/i,
  }),
  fact('freely chosen sandbox goals', 'progression', {gameplay:1.02, exploration:.72}, {
    text:/\b(?:set|create|choose|make) your own (?:goals|objectives|fun)\b|\b(?:no (?:set|fixed|predefined|specific) (?:goals?|objectives?)|freeform sandbox)\b/i,
    when:all(has('Sandbox'), any('Building','Physics','Destruction','Automation')),
  }),
  fact('physics experimentation and destruction', 'player actions', {gameplay:1.20, challenge:.43}, {
    text:/\b(?:caus(?:e|ing)|unleash(?:ing)?) (?:as much |massive |total )?destruction\b|\b(?:physics[- ]based|physics[- ]driven|ragdoll) (?:destruction|mayhem|sandbox)\b|\b(?:wreck|smash|destroy) (?:stuff|everything|objects) (?:with style|for points)\b/i,
    when:all(has('Physics'), any('Destruction','Sandbox')),
  }),
  fact('score chasing', 'progression', {challenge:1, gameplay:.55}, {
    tags:'Score Attack', text:/\b(?:beat|chase|set|reach) (?:your |the |a )?(?:personal[- ]best|high scores?)\b|\b(?:earn|rack up) (?:even )?(?:more )?points\b/i,
  }),
  fact('short repeated runs', 'progression', {gameplay:1.13, challenge:.92}, {
    tags:'Roguelike|Roguelite|Action Roguelike|Traditional Roguelike|Roguelike Deckbuilder',
    text:/\b(?:each|every|next|repeated) (?:attempt|run)\b|\bstart (?:a|your) (?:new|next) run\b/i,
  }),
  fact('persistent upgrades between runs', 'progression', {gameplay:1.04, challenge:.60}, {
    text:/\b(?:permanent (?:upgrades?|unlocks?) (?:after|between|across) runs|meta[- ]progression|upgrades? (?:that carry over|between runs)|between[- ]run upgrades?)\b/i,
  }),
  fact('reset on failure', 'challenge structure', {challenge:1.04}, {
    tags:'Permadeath', text:/\b(?:permadeath|permanent death|death (?:resets|ends) (?:the|your) run|lose (?:all|your) progress when you die)\b/i,
  }),
  fact('growing a character build', 'progression', {gameplay:.94, challenge:.68}, {
    text:/\b(?:allocate|spend|distribute) (?:your |earned )?(?:skill|attribute|talent) points\b|\b(?:skill trees?|character builds?|level up your (?:character|heroes|party))\b/i,
    when:all(any('RPG','Action RPG','JRPG','CRPG'), any('Character Customization','Loot','Class-Based','Skill Tree')),
  }),
  fact('equipment loot progression', 'progression', {gameplay:.84, challenge:.65}, {
    tags:'Looter Shooter', when:all(has('Loot'),any('Action RPG','Hack and Slash','Dungeon Crawler')),
    text:/\b(?:loot|collect|find) (?:rare |new |powerful )?(?:gear|equipment|weapons and armor)\b/i,
  }),
  fact('designing a deck', 'player actions', {gameplay:1.19, challenge:.78}, {
    tags:'Deckbuilding|Roguelike Deckbuilder', text:/\b(?:build|construct|customize|assemble|refine) (?:your|a|the|custom) (?:own )?(?:card )?deck\b/i,
  }),
  fact('alternating card turns', 'combat style', {combat:1.04, challenge:.82}, {
    tags:'Card Battler', when:all(any('Card Game','Deckbuilding'),any('Turn-Based Combat','Turn-Based Strategy','Turn-Based')),
    text:/\bturn[- ]based card (?:combat|battles?|gameplay)\b/i,
  }),
  fact('squad positioning and cover', 'combat style', {combat:1.13, challenge:.90}, {
    tags:'Squad-Based', text:/\b(?:command|reposition|maneuver|position|control) (?:your |elite |a )?(?:squad|squads)\b|\b(?:squad[- ]based tactics|flank (?:the|your) enem(?:y|ies)|(?:take|use) cover and)\b/i,
  }),
  fact('grid tactics', 'combat style', {combat:1.13, challenge:.92}, {
    tags:'Turn-Based Tactics|Tactical RPG|Strategy RPG',
    text:/\b(?:grid[- ]based|tile[- ]based) (?:combat|tactics|battles?)\b/i,
  }),
  fact('party turn combat', 'combat style', {combat:1.1, challenge:.67}, {
    when:all(any('Turn-Based Combat','Turn-Based'),any('Party-Based RPG','JRPG','CRPG')),
    text:/\b(?:party[- ]based turn[- ]based|turn[- ]based party) (?:combat|battles?)\b/i,
  }),
  fact('recruiting and maintaining a party', 'player actions', {gameplay:1, story:.48}, {
    tags:'Party-Based RPG',
    text:/\b(?:recruit|assemble|lead|manage|build) (?:a|your|the) party\b|\b(?:recruit|befriend) (?:new )?companions\b/i,
  }),
  fact('real time unit production', 'player actions', {gameplay:1.16, challenge:.8}, {
    when:all(any('RTS','Real-Time Strategy'),any('Base Building','Resource Management','Economy')),
    text:/\b(?:train|produce|recruit|build) (?:new |military |combat )?(?:units|armies|troops)\b/i,
  }),
  fact('harvesting resources for an economy', 'player actions', {gameplay:1.07, challenge:.87}, {
    when:all(any('RTS','Real-Time Strategy','4X'),any('Economy','Resource Management')),
    text:/\b(?:harvest|gather|manage|allocate) (?:limited |natural |your )?resources\b/i,
  }),
  fact('developing an empire', 'progression', {gameplay:1.13, challenge:.9}, {
    tags:'4X|Grand Strategy',
    text:/\b(?:rule|expand|build|develop|lead) (?:your |an?|the )?(?:civilization|empire|nation)\b/i,
  }),
  fact('automation production chains', 'player actions', {gameplay:1.22, challenge:.9}, {
    tags:'Automation|Factory', text:/\b(?:production chains?|assembly lines?|automate (?:production|manufacturing|resource processing))\b/i,
  }),
  fact('settlement management', 'player actions', {gameplay:1.15, challenge:.84}, {
    tags:'City Builder|Colony Sim',
    text:/\b(?:build|design|develop|manage|run) (?:a |an |your (?:own )?)?(?:city|town|colony|settlement|island community)\b/i,
  }),
  fact('survival needs and gathering', 'player actions', {gameplay:1.09, challenge:.98}, {
    tags:'Survival Crafting|Open World Survival Craft',
    text:/\b(?:(?:manage|monitor) (?:your )?(?:hunger|thirst)|(?:hunger|thirst) and (?:hunger|thirst|fatigue|temperature)|(?:gather resources|build a shelter) to survive)\b/i,
  }),
  fact('building shelters and bases', 'player actions', {gameplay:.98, exploration:.63}, {
    tags:'Base Building',
    text:/\b(?:construct|build|fortify|upgrade) (?:a|your|the|new) (?:own )?(?:base|shelter|outpost|fort|stronghold)\b/i,
  }),
  fact('gathering and crafting items', 'player actions', {gameplay:1.04, exploration:.45}, {
    when:all(has('Crafting'),any('Survival','Farming Sim','Life Sim','Resource Management')),
    text:/\b(?:craft (?:new |your own )?(?:tools|weapons|furniture|items)|(?:gather|collect) materials (?:to|and) craft)\b/i,
  }),
  fact('growing crops and tending animals', 'player actions', {gameplay:1.19, challenge:.48}, {
    tags:'Farming Sim',
    text:/\b(?:grow|plant|harvest|raise|cultivate) (?:crops|plants|vegetables|livestock|farm animals)\b|\b(?:tend|cultivate|run|restore) (?:to )?(?:your |a )?(?:own )?farm\b/i,
  }),
  fact('daily life and relationships', 'player actions', {gameplay:.94, story:.79}, {
    tags:'Life Sim',
    text:/\b(?:befriend|build relationships with|get to know|talk to) (?:the |your |local |animal )?(?:townsfolk|townspeople|villagers|neighbors|neighbours|residents)\b|\b(?:daily life|live out your life) (?:as|in|on)\b/i,
  }),
  fact('business and logistics', 'player actions', {gameplay:1.03, challenge:.78}, {
    when:all(has('Management'),any('Economy','Transportation','Tycoon')),
    text:/\b(?:run|build|manage|grow) (?:your (?:own )?|a |the )?(?:business|company|store|shop|fleet)\b/i,
  }),
  fact('transporting cargo', 'player actions', {gameplay:1.17, exploration:.75}, {
    when:has('Transportation','Driving'),
    text:/\b(?:deliver(?:s|ing)?|transport(?:ing)?|haul(?:ing)?)\s+(?:(?:a (?:vast )?variety of|important|heavy)\s+)?(?:cargo|freight|goods)\b|\b(?:cargo|freight) deliveries\b/i,
  }),
  fact('timed motorsport competition', 'player actions', {gameplay:1.16, challenge:.78}, {
    tags:'Racing Sim|Combat Racing|Kart Racing',
    when:all(has('Racing'), any('Driving','Automobile Sim')),
    text:/\b(?:race (?:against|on the|through)|compete in (?:arcade |off[- ]road |high[- ]speed )?races|time trials?|qualifying laps?)\b/i,
  }),
  fact('vehicle handling simulation', 'player actions', {gameplay:1.03, challenge:.83}, {
    tags:'Racing Sim|Automobile Sim',
    text:/\b(?:realistic (?:car|vehicle|driving|handling) physics|simulate[sd]? (?:vehicle|tire|tyre|driving|suspension))\b/i,
  }),
  fact('driving freely through an open world', 'player actions', {gameplay:1.25, exploration:1.03}, {
    when:all(foreground('Open World'),has('Racing','Driving')),
    text:/\bopen[- ]world (?:racing|(?:action )?driving)(?: (?:game|experience))?\b/i,
  }),
  fact('arcade vehicle control', 'player actions', {gameplay:1, challenge:.61}, {
    when:all(has('Arcade'),any('Racing','Driving')),
    text:/\b(?:arcade[- ]style (?:racing|driving|car handling)|drift(?:ing)? (?:round|around) corners)\b/i,
  }),
  fact('skating tricks and lines', 'player actions', {gameplay:1.13, challenge:.77}, {
    tags:'Skateboarding|Inline Skating',
    text:/\b(?:skateboard(?:ing)? tricks?|inline skat(?:es?|ers?|ing)|skating tricks?|grind rails?|perform (?:skate|skateboard) tricks?)\b/i,
  }),
  fact('team ball sport competition', 'player actions', {gameplay:1.04, challenge:.7}, {
    tags:'Soccer|Football (Soccer)|Basketball|Volleyball|Ice Hockey',
    text:/\b(?:football \(soccer\)|arcade[- ]style soccer|(?:play|compete in) (?:soccer|basketball|volleyball))\b/i,
  }),
  fact('story led action in an open area', 'progression', {gameplay:1.05, exploration:.69, story:.58}, {
    when:all(has('Open World','Story Rich','Third Person'),any('Action-Adventure','Action','Adventure')),
    text:/\b(?:open[- ]world action[- ]adventure|open[- ]world action adventure)\b/i,
  }),
  fact('revisiting areas with new abilities', 'exploration structure', {exploration:1.27, gameplay:.73}, {
    tags:'Metroidvania',
    text:/\b(?:ability[- ]gated|use (?:new|your) abilities to (?:reach|access|unlock)|(?:new abilities|movement upgrades) (?:let|allow) you (?:reach|access|unlock))\b/i,
  }),
  fact('interconnected regions', 'exploration structure', {exploration:1.10}, {
    tags:'Metroidvania',
    text:/\b(?:interconnected|interlinked) (?:world|regions|areas|planet|maps|kingdom|environment|levels|caverns)\b/i,
  }),
  fact('side scrolling exploration', 'exploration structure', {gameplay:.75, exploration:1.03}, {
    when:all(has('Metroidvania'), any('Side Scroller','2D','2D Platformer','2.5D')),
    text:/\b(?:side[- ]scrolling (?:combat and )?traversal|side[- ]scrolling exploration)\b/i,
  }),
  fact('exploring independently of objectives', 'exploration structure', {exploration:.92}, {
    text:/\b(?:explore (?:at your own pace|freely|in any order)|free[- ]roam|roam freely|non[- ]linear exploration)\b/i,
    when:has('Open World','Nonlinear'),
  }),
  fact('generated levels and encounters', 'exploration structure', {exploration:1.0, challenge:.54}, {
    tags:'Procedural Generation',
    text:/\b(?:procedurally generated|randomly generated) (?:levels|dungeons|maps|worlds|encounters|rooms)\b/i,
  }),
  fact('precise jumps and traversal', 'player actions', {gameplay:1.06, exploration:.88, challenge:.66}, {
    tags:'Precision Platformer',
    when:all(any('2D Platformer','Platformer'),any('Side Scroller','Difficult')),
    text:/\b(?:precis(?:e|ion) (?:jumps?|platforming)|(?:jump|leap) (?:between|across) platforms|time your jumps?)\b/i,
  }),
  fact('movement chains through terrain', 'exploration structure', {exploration:.97, gameplay:.74}, {
    tags:'Parkour',
    text:/\b(?:wall[- ]run(?:ning)?|wall[- ]jump(?:ing)?|parkour|vault (?:over |across )?(?:obstacles|rooftops))\b/i,
  }),
  fact('manipulating spatial puzzles', 'puzzle structure', {gameplay:1.12, exploration:.91, challenge:.8}, {
    tags:'Puzzle-Platformer|Puzzle Platformer',
    when:all(has('Puzzle'),any('Physics','Logic','Escape Room')),
    text:/\b(?:solve (?:spatial|environmental|physics[- ]based) (?:puzzles|challenges)|(?:spatial|environmental|physics[- ]based) puzzles|(?:redirect|manipulate|reflect|route) (?:laser|light) beams)\b/i,
  }),
  fact('first person puzzle solving', 'puzzle structure', {gameplay:1.18, exploration:.76, challenge:.56}, {
    when:all(foreground('Puzzle'),has('First-Person')),
    text:/\b(?:first[- ]person puzzle (?:game|adventure)|first[- ]person puzzle solving)\b/i,
  }),
  fact('investigating clues and deductions', 'player actions', {gameplay:1.05, exploration:.84, story:.68}, {
    tags:'Detective|Investigation',
    text:/\b(?:discover|collect|analyse|analyze|examine|follow|piece together) (?:the |hidden )?clues\b|\b(?:interrogate (?:witnesses|suspects|characters)|solve (?:a |the )?(?:murder|crime|case|mystery)|crack murders)\b/i,
  }),
  // Combat is about controls and decisions, not the presence of the Action tag.
  fact('melee combos and move chains', 'combat style', {combat:1.18, gameplay:.72}, {
    tags:"Beat 'em up|Hack and Slash|Character Action Game|Spectacle Fighter",
    text:/\b(?:chain(?:ing)? (?:attacks|combos)|(?:melee|fighting|combat|bone[- ]crunching) combos?|different fighting styles)\b/i,
  }),
  fact('head to head fighting rounds', 'combat style', {combat:1.18, challenge:.81}, {
    tags:'2D Fighter|3D Fighter|Traditional Fighting Game',
    when:all(has('Fighting'),any('Competitive','PvP','Esports')),
    text:/\b(?:one[- ]on[- ]one (?:fighting|duels|battles)|best of (?:three|five) rounds)\b/i,
  }),
  fact('knockback fighting on platforms', 'combat style', {combat:1.19, gameplay:.8, exploration:.45}, {
    tags:'Platform Fighter',
    text:/\b(?:platform fighter|knock (?:your )?opponents? (?:off|out of) (?:the )?(?:stage|arena|platform))\b/i,
  }),
  fact('defensive timing and counters', 'combat style', {combat:1.14, challenge:.96}, {
    tags:'Souls-like',
    text:/\b(?:parr(?:y|ying) (?:attacks|strikes|blows)|(?:dodge|block|parry) and (?:counter|strike|attack)|(?:precise|timed) (?:dodges|parries))\b/i,
  }),
  fact('aiming from first person', 'combat style', {combat:1.04, gameplay:.78}, {
    tags:'FPS|First-Person Shooter',
    text:/\b(?:first[- ]person shooter|shoot(?:ing)? from (?:a |the )?first[- ]person (?:view|perspective))\b/i,
  }),
  fact('aiming from third person', 'combat style', {combat:1.04, gameplay:.78}, {
    tags:'Third-Person Shooter',
    text:/\b(?:third[- ]person shooter|shoot(?:ing)? from (?:a |the )?third[- ]person (?:view|perspective))\b/i,
  }),
  fact('shooting from overhead', 'combat style', {combat:1.03, gameplay:.77}, {
    tags:'Top-Down Shooter|Twin Stick Shooter',
    text:/\b(?:top[- ]down shooter|twin[- ]stick shooter)\b/i,
  }),
  fact('dodging projectile patterns', 'combat style', {combat:1.14, challenge:.97}, {
    tags:'Bullet Hell',
    text:/\b(?:dodge (?:dense |intricate )?(?:bullet|projectile) patterns|bullet hell)\b/i,
  }),
  fact('avoiding enemy detection', 'combat style', {combat:.92, exploration:.62, challenge:.67}, {
    tags:'Stealth', tagSecondary:true,
    text:/\b(?:avoid (?:enemy |being )?detection|sneak past (?:guards|enemies)|stay undetected|remain (?:unseen|undetected)|stealth[- ](?:focused|action|gameplay)|(?:use|rely on|master) stealth)\b/i,
  }),
  fact('boss encounter execution', 'challenge structure', {challenge:1.08, combat:.73}, {
    tags:'Boss Rush', text:/\b(?:boss rush|(?:demanding|challenging|tough|pattern[- ]based) boss (?:fights?|battles?|encounters?))\b/i,
  }),
  fact('story choices and consequences', 'narrative structure', {story:1.23, gameplay:.54}, {
    tags:'Choices Matter|Branching Narratives|Choose Your Own Adventure',
    text:/\b(?:your (?:choices|decisions) (?:shape|affect|determine|change|influence)|branching (?:narrative|story|storylines?|dialogue)|meaningful dialogue choices)\b/i,
  }),
  fact('reading and dialogue progression', 'narrative structure', {story:1.16, gameplay:.72}, {
    tags:'Visual Novel|Interactive Fiction',
    text:/\b(?:visual novel|interactive fiction|dialogue[- ]driven (?:story|role[- ]playing|gameplay))\b/i,
  }),
  fact('narrative choices in role playing', 'narrative structure', {gameplay:1.45, story:1.15}, {
    when:known=>has('RPG','CRPG','Story Rich','Choices Matter')(known) ?? has('RPG','Dice','Tabletop','Narrative')(known),
  }),
  fact('relationship and social roles', 'narrative structure', {story:1.08, gameplay:.55}, {
    tags:'Dating Sim',
    text:/\b(?:social hierarchy|(?:build|develop) (?:your )?relationships|romance (?:options|companions|characters)|bond with (?:your |the )?(?:characters|companions|friends))\b/i,
  }),
  fact('protagonist led story', 'narrative structure', {story:.88}, {
    text:/\b(?:tells the story of|follow the story of|narrative[- ]driven|story[- ]driven (?:adventure|action|campaign|game)|character[- ]driven (?:story|narrative))\b/i,
  }),
  fact('school and coming of age setting', 'setting', {atmosphere:1, story:.7}, {
    text:/\b(?:boarding school|high school (?:life|student|students)|school (?:life|social hierarchy)|coming[- ]of[- ]age (?:story|adventure|narrative))\b/i,
  }),
  fact('crime and street life setting', 'setting', {atmosphere:.93, story:.64}, {
    text:/\b(?:organized crime|criminal (?:underworld|organizations|organisations|syndicate)|undercover cop|street gangs|gang warfare|mob (?:boss|family|families))\b/i,
    when:has('Crime','Open World'),
  }),
  fact('dread and being hunted', 'tone', {atmosphere:1.05, challenge:.49}, {
    tags:'Survival Horror',
    text:/\b(?:stalked by|being hunted by|hide from (?:the |a )?(?:monster|killer|creature)|evade (?:a |the )?(?:killer|monster|creature))\b/i,
  }),
  fact('gentle low stakes play', 'tone', {atmosphere:.95, challenge:.56}, {
    tags:'Cozy', when:all(has('Relaxing'),any('Life Sim','Farming Sim','Wholesome')),
    text:/\b(?:stress[- ]free|low[- ]stakes|relax(?:ing)? at your own pace|coz[yi] (?:life|farming|game|adventure))\b/i,
  }),
  fact('absurd and slapstick tone', 'tone', {atmosphere:.94}, {
    text:/\b(?:slapstick|absurd (?:comedy|humou?r|situations)|physical comedy|physics[- ]based (?:mayhem|humou?r))\b/i,
    when:all(has('Funny','Physics'),any('Destruction','Party Game','Sandbox')),
  }),
  // Party/server size is not itself a gameplay similarity. Only a specific
  // shared interaction is core; supported modes alone remain secondary.
  fact('cooperative interdependent play', 'player interaction', {gameplay:1.15, challenge:.64}, {
    tags:'Co-op Campaign',
    text:/\b(?:(?:created|designed|built) (?:purely|specifically|exclusively|only) for co[- ]?op|co[- ]?op[- ]only|(?:solve|overcome) (?:puzzles|obstacles|challenges) together|work together to (?:solve|escape|survive)|(?:unique|different) (?:and connected )?character abilities)\b/i,
  }),
  fact('deducing hidden players', 'player interaction', {gameplay:1.19, challenge:.78}, {
    tags:'Social Deduction',
    text:/\b(?:social deduction|hidden traitors?|identify (?:the |an )?(?:traitor|impostor)|eject(?:ing)? (?:all |the )?impostors?)\b/i,
  }),
  fact('optional cooperative mode', 'player interaction', {gameplay:.45}, {
    tags:'Co-op|Local Co-op|Online Co-op|Shared Split Screen Co-op', secondary:true,
  }),
];

function entries(value) {
  if (Array.isArray(value)) return value.flatMap(item => {
    const text = typeof item === 'string' ? item : item?.name || item?.description;
    return typeof text === 'string' ? [text] : [];
  });
  return value && typeof value === 'object' ? Object.keys(value) : [];
}
function sourceText(value) {
  return String(value ?? '').slice(0, 2800)
    .replace(/<[^>]*>/g, ' ').replace(/&(?:amp|nbsp);/g, ' ')
    .replace(/[\u0000-\u001f]/g, ' ').replace(/\s+/g, ' ').trim();
}
export function productDescription(game) {
  return game.steamProductReview?.playEvidence?.summary ?? game.description;
}
const list = value => Array.isArray(value) ? value : [];
function urlFor(game) {
  return game.steamProductReview?.playEvidence?.url || game.editorialMetadata?.sourceUrl ||
    (game.steamId ? 'https://store.steampowered.com/app/' + game.steamId + '/' :
      game.source?.wikipediaUrl || game.source?.url || game.url);
}
function compactEvidence(kind, text, url, section) {
  return {kind, text, ...(url ? {url} : {}), ...(section ? {section} : {})};
}

const COMPARISON_OR_NEGATION = /\b(?:not|never|without|cannot|can['’]t|doesn['’]t|don['’]t|lacks?|unlike|rather than|instead of|compared (?:to|with)|inspired by|reminiscent of|similar to|previous game|original game|earlier game|predecessor)\b/i;
const INCIDENTAL = /\b(?:optional|bonus|also available|side activit(?:y|ies)|mini[- ]?games?|extra mode|downloadable|DLC|expansion|modding|mods?|workshop|custom levels?)\b/i;
const CROSS_PROMOTION = /\b(?:skins?|cosmetics?|rewards?) for [^.!?]{1,85}\b(?:multiplayer|modes?|previous|other|available)\b/i;

function phraseMatch(passages, pattern) {
  let incidental;
  for (const passage of passages) for (const sentence of passage.sentences) {
    const match = pattern.exec(sentence);
    if (!match) continue;
    const prefix = sentence.slice(Math.max(0, match.index - 95), match.index);
    if (COMPARISON_OR_NEGATION.test(prefix) || CROSS_PROMOTION.test(sentence)) continue;
    const remainder = sentence.slice(match.index + match[0].length, match.index + match[0].length + 34);
    if (/^\s+(?:is|are|was|were)\s+(?:absent|unavailable|excluded|not included)\b/i.test(remainder)) continue;
    const evidence = compactEvidence(passage.kind, match[0], passage.url, passage.section);
    // Editorially sourced gameplay passages have explicit attribution. Keep
    // optional modes low-strength even when they are accurately described.
    if (INCIDENTAL.test(sentence)) incidental ||= evidence;
    else return {evidence, strength:passage.kind === 'source-description' ? .87 : .94, secondary:false};
  }
  return incidental ? {evidence:incidental, strength:.38, secondary:true} : null;
}

function factInput(game) {
  const known = new Map();
  const url = urlFor(game);
  function add(text, kind, link, priority, section) {
    const key = words(text);
    if (!key || (known.get(key)?.priority || 0) >= priority) return;
    known.set(key, {priority, evidence:compactEvidence(kind, text, link, section)});
  }
  const supplied = new Set();
  for (const text of entries(game.tags)) {
    const key = words(text);
    if (supplied.has(key)) continue;
    supplied.add(key);
    add(text, 'catalog-tag', url, Math.max(.48, .72 - (supplied.size - 1) * .013));
  }
  for (const text of entries(game.genres)) add(text, 'catalog-genre', url, .73);
  for (const text of entries(game.source?.originalGenres)) add(text, 'sourced-genre', game.source?.url, .81);
  for (const text of entries(game.categories)) add(text, 'store-mode', url, .55);
  for (const text of entries(game.modes)) add(text, 'reviewed-mode', game.consoleMetadataReview?.sourceUrls?.[0] || url, .70);
  const passages = [];
  function addPassage(kind, value, link, section) {
    const text = sourceText(value);
    if (text) passages.push({kind, url:link, section, sentences:text.split(/(?<=[.!?;])\s+/)});
  }
  const exactProduct = game.steamProductReview?.playEvidence;
  addPassage(exactProduct || game.editorialMetadata?.sourceUrl ? 'reviewed-description' : 'source-description',
    productDescription(game), url, exactProduct?.section);
  for (const entry of list(game.gameplayEnrichment?.evidence)) {
    if (!entry?.sourceUrl || !entry.tag || !entry.excerpt || !supplied.has(words(entry.tag))) continue;
    add(entry.tag, 'reviewed-tag', entry.sourceUrl, .93, entry.section);
    if (!/infobox/i.test(entry.section || '')) addPassage('reviewed-phrase', entry.excerpt, entry.sourceUrl, entry.section);
  }
  for (const entry of list(game.source?.mechanicTagEvidence)) {
    if (!entry?.sourceUrl || !entry.sourceExcerpt) continue;
    for (const tag of entries(entry.tags)) {
      if (supplied.has(words(tag))) add(tag, 'reviewed-tag', entry.sourceUrl, .93, entry.section);
    }
    addPassage('reviewed-phrase', entry.sourceExcerpt, entry.sourceUrl, entry.section);
  }
  return {known, passages};
}

function infer(rule, known, passages) {
  let best = rule.text ? phraseMatch(passages, rule.text) : null;
  for (const tag of rule.tags) {
    const entry = known.get(tag);
    if (!entry || (best?.strength || 0) >= entry.priority) continue;
    // Low-ranked tags and available coop modes should not define a game's loop.
    const secondary = entry.priority < .58 || rule.secondary || rule.tagSecondary;
    best = {evidence:entry.evidence, strength:secondary ? Math.min(.43, entry.priority) : entry.priority, secondary};
  }
  if (rule.when && (best?.strength || 0) < .57) {
    const supporting = rule.when(known);
    if (supporting?.length > 1) {
      const evidence = supporting.map(tag => known.get(tag).evidence);
      best = {evidence:compactEvidence('tag-combination', evidence.map(item => item.text).join(' + '), evidence[0].url), strength:.57, secondary:false};
    }
  }
  if (best && rule.secondary) return {...best, strength:Math.min(best.strength, .43), secondary:true};
  return best;
}

/** Returns evidence for consumers and audits. No feature is a negative claim. */
export function extractGameplayProfile(game) {
  const {known, passages} = factInput(game);
  const features = [];
  for (const rule of FACTS) {
    const signal = infer(rule, known, passages);
    if (!signal) continue;
    for (const [factor, weight] of Object.entries(rule.factors)) features.push({
      factor, term:rule.term, family:rule.family, role:signal.secondary ? 'secondary' : 'core',
      strength:weight * signal.strength, evidence:signal.evidence,
    });
  }
  return {sourceVersion:GAMEPLAY_PROFILE_VERSION, features};
}
