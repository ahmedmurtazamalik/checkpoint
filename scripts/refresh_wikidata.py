#!/usr/bin/env python3
"""Refresh the open multi-platform catalog from Wikidata (CC0).

No credentials. Sources and revisions are retained, successful requests cached.
Wikidata statement genres are mapped to the same taxonomy as Steam community
 tags; unknown categories are retained as labels, never generated as facts.
"""
from __future__ import annotations
import argparse, concurrent.futures, datetime, hashlib, json, math, re, time
from pathlib import Path
import urllib.parse, urllib.request, urllib.error

ROOT = Path(__file__).resolve().parents[1]
HEADERS = {"User-Agent": "WaypointGameAtlas/1.0 (open cross-platform game catalog)", "Accept": "application/json"}
# Translation of Wikidata genre labels into existing Steam vocabulary. These
# mappings describe taxonomy equivalences rather than new game annotations.
GENRES = {
 "action-adventure game": ["Action-Adventure", "Adventure", "Action"],
 "action role-playing game": ["Action RPG", "RPG", "Action"],
 "role-playing video game": ["RPG"], "Japanese role-playing game": ["JRPG", "RPG"],
 "platform game": ["Platformer"], "3D platformer": ["3D Platformer", "Platformer", "3D"],
 "2D platformer": ["2D Platformer", "Platformer", "2D"],
 "first-person shooter": ["FPS", "Action"], "third-person shooter": ["Third-Person Shooter", "Action"],
 "shooter game": ["Shooter", "Action"], "survival horror": ["Survival Horror", "Horror"],
 "survival game": ["Survival"], "horror game": ["Horror"],
 "fighting game": ["Fighting", "Action"], "beat 'em up": ["Beat em up", "Action"],
 "hack and slash": ["Hack and Slash", "Action"], "racing video game": ["Racing", "Driving"],
 "kart racing game": ["Racing", "Driving", "Colorful"], "sports video game": ["Sports"],
 "puzzle video game": ["Puzzle"], "puzzle-platformer": ["Puzzle Platformer", "Platformer", "Puzzle"],
 "adventure game": ["Adventure"], "point-and-click adventure": ["Point & Click", "Adventure"],
 "graphic adventure game": ["Adventure"], "visual novel": ["Visual Novel", "Story Rich"],
 "real-time strategy": ["RTS", "Strategy"], "turn-based strategy video game": ["Turn-Based Strategy", "Strategy"],
 "tactical role-playing game": ["Tactical RPG", "RPG", "Turn-Based Tactics"],
 "tactical shooter": ["Tactical Shooter", "Action"], "stealth game": ["Stealth"],
 "sandbox game": ["Sandbox"], "open-world video game": ["Open World", "Exploration"],
 "Metroidvania": ["Metroidvania", "Platformer", "Exploration"], "metroidvania": ["Metroidvania", "Platformer", "Exploration"],
 "Soulslike": ["Souls-like", "Action RPG", "Difficult"], "Soulslike game": ["Souls-like", "Action RPG", "Difficult"],
 "roguelike": ["Roguelike"], "roguelite": ["Roguelite"],
 "life simulation game": ["Life Sim", "Simulation"], "social simulation game": ["Life Sim", "Simulation"],
 "simulation video game": ["Simulation"], "construction and management simulation": ["Building", "Management", "Simulation"],
 "city-building game": ["City Builder", "Management"], "farming simulator": ["Farming Sim", "Simulation"],
 "rhythm game": ["Rhythm", "Music"], "music video game": ["Music", "Rhythm"],
 "party video game": ["Party Game", "Multiplayer"], "massively multiplayer online role-playing game": ["MMORPG", "RPG"],
 "multiplayer online battle arena": ["MOBA", "Multiplayer"], "battle royale game": ["Battle Royale", "Multiplayer"],
 "collect-a-thon": ["Collectathon", "Platformer"], "rail shooter": ["Shooter", "Action"],
 "vehicular combat game": ["Vehicular Combat", "Action"], "digital collectible card game": ["Card Game", "Deckbuilding"],
 "action game": ["Action"], "strategy video game": ["Strategy"],
}
GENRES.update({
 "adventure video game":["Adventure"], "action video game":["Action"],
 "2D platform game":["2D Platformer","Platformer","2D"], "3D platform game":["3D Platformer","Platformer","3D"],
 "association football video game":["Football","Sports"], "basketball video game":["Basketball","Sports"],
 "shoot 'em up":["Shoot Em Up","Action"], "3D fighting game":["3D Fighter","Fighting"], "2D fighting game":["2D Fighter","Fighting"],
 "business simulation game":["Management","Simulation"], "real-time tactics":["Real Time Tactics","Tactical","Strategy"],
 "computer wargame":["Military","Strategy"], "post-apocalyptic video game":["Post-apocalyptic"],
 "historical video game":["Historical"], "dark fantasy video game":["Dark Fantasy"],
 "fantasy video game":["Fantasy"], "science fiction video game":["Sci-fi"], "medieval video game":["Medieval"],
 "cyberpunk video game":["Cyberpunk"], "Western video game":["Western"],
 "massively multiplayer online game":["Massively Multiplayer"], "psychological horror fiction":["Psychological Horror","Horror"],
 "grand strategy wargame":["Grand Strategy","Strategy"], "4X":["4X","Strategy"],
 "space opera video game":["Space","Sci-fi"], "interactive film":["Interactive Fiction","Cinematic"],
 "character-action video game":["Character Action Game","Hack and Slash","Action"],
 "flight simulation video game":["Flight","Simulation"], "combat flight simulator game":["Flight","Military","Simulation"],
})
PLATFORMS = {
 "Microsoft Windows":"Windows", "Windows":"Windows", "Windows Phone":"Windows Phone",
 "macOS":"macOS", "OS X":"macOS", "Mac OS X":"macOS", "Linux":"Linux",
 "PlayStation":"PlayStation", "PlayStation 2":"PlayStation 2", "PlayStation 3":"PlayStation 3", "PlayStation 4":"PlayStation 4", "PlayStation 5":"PlayStation 5",
 "PlayStation Portable":"PSP", "PlayStation Vita":"PS Vita", "PlayStation VR":"PlayStation VR", "PlayStation VR2":"PlayStation VR2",
 "Nintendo Entertainment System":"NES", "Family Computer":"NES", "Super Nintendo Entertainment System":"SNES",
 "Nintendo 64":"Nintendo 64", "Nintendo GameCube":"GameCube", "GameCube":"GameCube", "Wii":"Wii", "Wii U":"Wii U",
 "Nintendo Switch":"Nintendo Switch", "Nintendo Switch 2":"Nintendo Switch 2", "Game Boy":"Game Boy", "Game Boy Color":"Game Boy Color", "Game Boy Advance":"Game Boy Advance", "Nintendo DS":"Nintendo DS", "Nintendo 3DS":"Nintendo 3DS",
 "Xbox":"Xbox", "Xbox 360":"Xbox 360", "Xbox One":"Xbox One", "Xbox Series X and Series S":"Xbox Series X|S",
 "Android":"Android", "iOS":"iOS", "Dreamcast":"Dreamcast", "Sega Saturn":"Sega Saturn", "Sega Genesis":"Sega Genesis",
}


def fetch(url, cache):
 if cache.exists(): return json.loads(cache.read_text())
 for attempt in range(7):
  try:
   with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=90) as response: data=json.load(response)
   if 'error' in data: raise RuntimeError(data['error'])
   cache.parent.mkdir(parents=True, exist_ok=True)
   tmp=cache.with_suffix('.part'); tmp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))); tmp.replace(cache)
   return data
  except Exception as error:
   if attempt == 6: raise
   delay = min(30, 2 ** attempt)
   if isinstance(error, urllib.error.HTTPError) and error.code == 429:
    delay = max(5, min(45, int(error.headers.get('Retry-After', '15') or 15)))
    print(f'Wikidata rate limit; retrying in {delay}s', flush=True)
   time.sleep(delay)


def values(entity, prop):
 out=[]
 for claim in entity.get('claims',{}).get(prop,[]):
  if claim.get('rank')=='deprecated': continue
  value=claim.get('mainsnak',{}).get('datavalue',{}).get('value')
  if value is not None: out.append(value)
 return out


def ids(entity,prop): return [value['id'] for value in values(entity,prop) if isinstance(value,dict) and 'id' in value]


def entity_batches(qids, cache, properties="labels|descriptions|claims"):
 wanted=set(qids)
 cached={}
 for path in sorted(cache.glob('entities-*.json')):
  for qid, entity in json.loads(path.read_text()).get('entities',{}).items():
   if qid not in wanted: continue
   if 'claims' in entity or 'claims' not in cached.get(qid,{}): cached[qid]=entity
 result={qid:entity for qid,entity in cached.items() if properties=='labels' or 'claims' in entity}
 qids=sorted(wanted-set(result)); batch_size=50 if properties=='labels' else 20
 chunks=[qids[i:i+batch_size] for i in range(0,len(qids),batch_size)]
 def batch(chunk):
  digest=hashlib.sha256(('|'.join(chunk)+(properties if properties=='labels' else '')).encode()).hexdigest()[:20]
  params=urllib.parse.urlencode({'action':'wbgetentities','ids':'|'.join(chunk),'props':properties,'languages':'en','format':'json'})
  cached = cache/f'entities-{digest}.json'
  if not cached.exists(): time.sleep(1.05)
  return fetch('https://www.wikidata.org/w/api.php?'+params,cached).get('entities',{})
 with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
  for index,entities in enumerate(executor.map(batch,chunks)):
   result.update(entities)
   if index%5==0: print(f'Fetched/cached {min((index+1)*batch_size,len(qids))}/{len(qids)} Wikidata entities',flush=True)
 return result


def multilingual_labels(qids, cache):
 """Proper names increasingly use Wikidata's universal 'mul' label."""
 result={}
 qids=sorted(set(qids))
 for start in range(0,len(qids),50):
  chunk=qids[start:start+50]
  digest=hashlib.sha256('|'.join(chunk).encode()).hexdigest()[:20]
  path=cache/f'multilingual-labels-{digest}.json'
  params=urllib.parse.urlencode({'action':'wbgetentities','ids':'|'.join(chunk),'props':'labels','languages':'en|mul','languagefallback':1,'format':'json'})
  if not path.exists():time.sleep(1.05)
  data=fetch('https://www.wikidata.org/w/api.php?'+params,path)
  result.update({qid:entity.get('labels',{}) for qid,entity in data.get('entities',{}).items()})
  print(f'Resolved multilingual labels {min(start+50,len(qids))}/{len(qids)}',flush=True)
 return result


def english_label(entity):
 labels=entity.get('labels',{})
 return (labels.get('en') or labels.get('mul') or {}).get('value')


def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--limit',type=int,default=1800)
 parser.add_argument('--min-sitelinks',type=int,default=10)
 parser.add_argument('--cache',type=Path,default=ROOT/'.cache'/'wikidata')
 parser.add_argument('--output',type=Path,default=ROOT/'scripts'/'wikidata-catalog.json')
 args=parser.parse_args()
 query=f'SELECT ?game ?sitelinks WHERE {{ ?game wdt:P31 wd:Q7889; wikibase:sitelinks ?sitelinks. FILTER(?sitelinks >= {args.min_sitelinks}) }} ORDER BY DESC(?sitelinks) ASC(?game) LIMIT {args.limit}'
 digest=hashlib.sha256(query.encode()).hexdigest()[:16]
 result=fetch('https://query.wikidata.org/sparql?'+urllib.parse.urlencode({'query':query,'format':'json'}),args.cache/f'query-{digest}.json')
 counts={row['game']['value'].rsplit('/',1)[-1]:int(row['sitelinks']['value']) for row in result['results']['bindings']}
 art_path=ROOT/'scripts'/'console-art.json'
 anchor_names={entry['wikidataId']:entry['name'] for entry in json.loads(art_path.read_text()).get('entries',[]) if entry.get('wikidataId')} if art_path.exists() else {}
 anchor_ids=list(anchor_names)
 if anchor_ids:
  anchor_query='SELECT ?game ?sitelinks WHERE { VALUES ?game { '+' '.join('wd:'+qid for qid in sorted(set(anchor_ids)))+' } ?game wikibase:sitelinks ?sitelinks. }'
  anchor_result=fetch('https://query.wikidata.org/sparql?'+urllib.parse.urlencode({'query':anchor_query,'format':'json'}),args.cache/'benchmark-sitelinks.json')
  counts.update({row['game']['value'].rsplit('/',1)[-1]:int(row['sitelinks']['value']) for row in anchor_result['results']['bindings']})
 entities=entity_batches(counts,args.cache)
 related={q for e in entities.values() for p in ['P136','P400','P179','P178'] for q in ids(e,p)}
 labels={**entities, **entity_batches(related-set(entities),args.cache,"labels")}
 missing_labels=[qid for qid,entity in labels.items() if not english_label(entity)]
 for qid,label_values in multilingual_labels(missing_labels,args.cache).items():
  if qid in labels: labels[qid]['labels'].update(label_values)
 def label(q): return english_label(labels.get(q,{}))
 entries=[]
 for q,count in counts.items():
  e=entities.get(q,{})
  name=english_label(e) or anchor_names.get(q)
  genre_labels=[label(v) for v in ids(e,'P136') if label(v)]
  platform_labels=[label(v) for v in ids(e,'P400') if label(v)]
  platforms=list(dict.fromkeys(PLATFORMS.get(v,v) for v in platform_labels))
  if not name or not genre_labels or not platforms: continue
  if re.search(r'\b(expansion pack|downloadable content|season pass|video game compilation|video game series|video game franchise|series of video games)\b',e.get('descriptions',{}).get('en',{}).get('value',''),re.I): continue
  tags=[]
  for genre in genre_labels:
   tags.extend(GENRES.get(genre,[]))
  if not tags: continue
  dates=[int(v['time'][1:5]) for v in values(e,'P577') if isinstance(v,dict) and re.match(r'\+\d{4}-',v.get('time',''))]
  if dates and min(dates)>datetime.datetime.now(datetime.timezone.utc).year: continue
  steamids=[int(v) for v in values(e,'P1733') if str(v).isdigit()]
  franchises=[label(v) for v in ids(e,'P179') if label(v)]
  urls=values(e,'P856'); wiki=e.get('sitelinks',{}).get('enwiki',{}).get('url')
  images=values(e,'P18')
  game={
   'id':f'wikidata-{q}', 'steamId':None, 'name':name, 'year':min(dates) if dates else None,
   'description':e.get('descriptions',{}).get('en',{}).get('value') or None,
   'genres':list(dict.fromkeys(tag for genre in genre_labels for tag in GENRES.get(genre,[])[:1])),
   'tags':list(dict.fromkeys(tags)), 'categories':[], 'platforms':platforms,
   'positive':None, 'negative':None, 'reviewCount':None, 'rating':None, 'popularity':None,
   'cover':('https://commons.wikimedia.org/wiki/Special:FilePath/'+urllib.parse.quote(images[0])+'?width=600') if images else None,
   'developer':', '.join(label(v) for v in ids(e,'P178') if label(v)) or None,
   'externalIds':{'wikidata':q,**({'steam':steamids} if steamids else {}),**({'igdbSlug':str(values(e,'P5794')[0])} if values(e,'P5794') else {})},
   'url':urls[0] if urls else (wiki or f'https://www.wikidata.org/wiki/{q}'),
   'audience':{'source':'wikidata-sitelinks','count':count,'definition':'Number of Wikimedia project sitelinks for this game; an encyclopedia coverage proxy, not reviews, sales, or players.','confidence':'medium'},
   'source':{'name':'Wikidata','url':f'https://www.wikidata.org/wiki/{q}','revision':e.get('lastrevid'),'license':'CC0','properties':{'genres':'P136','platforms':'P400','releaseDate':'P577','developer':'P178','franchise':'P179','steamId':'P1733'},'originalGenres':genre_labels},
  }
  if franchises: game['franchise']=franchises[0]
  entries.append({'game':game})
 meta={'source':'Wikidata','sourceUrl':'https://www.wikidata.org','license':'CC0','fetchedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'selection':f'Video game entities with at least {args.min_sitelinks} Wikimedia sitelinks, most linked first, up to {args.limit} entities, plus explicitly sourced benchmark game anchors; requires mapped genres and known platforms.','query':query,'notes':['Wikimedia sitelink count is encyclopedia coverage, not sales, player counts, reviews, or a reception score.','Genre tags are explicit taxonomy translations of Wikidata P136 statements. No game-specific tags are inferred from a title.','Platform history describes reported releases, not current storefront availability or region-specific purchasing.','Wikidata can be incomplete or inconsistent; Steam IDs merge exact identifiers only, never fuzzy titles.','Wikimedia artwork is linked, not bundled; each file retains its individual copyright/license.'],'entries':entries}
 args.output.write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
 print(f'Wrote {len(entries):,} structured game records to {args.output}',flush=True)

if __name__=='__main__':main()
