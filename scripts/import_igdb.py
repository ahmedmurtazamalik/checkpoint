#!/usr/bin/env python3
"""Resumable IGDB enrichment; credentials stay in environment, never site assets.

TWITCH_CLIENT_ID + TWITCH_CLIENT_SECRET, or IGDB_CLIENT_ID + IGDB_ACCESS_TOKEN.
No credentials are needed for --from-json, which normalizes an existing export.
"""
from __future__ import annotations
import argparse, datetime, hashlib, json, os, re, sys, time
from pathlib import Path
import urllib.error, urllib.parse, urllib.request
from refresh_wikidata import GENRES, PLATFORMS

ROOT=Path(__file__).resolve().parents[1]
TAXONOMY={
 'Role-playing (RPG)':['RPG'], 'Adventure':['Adventure'], 'Platform':['Platformer'], 'Shooter':['Shooter','Action'],
 'Puzzle':['Puzzle'], 'Racing':['Racing','Driving'], 'Fighting':['Fighting','Action'], 'Sport':['Sports'],
 'Strategy':['Strategy'], 'Real Time Strategy (RTS)':['RTS','Strategy'], 'Turn-based strategy (TBS)':['Turn-Based Strategy','Strategy'],
 'Tactical':['Tactical'], 'Hack and slash/Beat \'em up':['Hack and Slash','Action'], 'Simulator':['Simulation'],
 'Visual Novel':['Visual Novel','Story Rich'], 'Music':['Rhythm','Music'], 'Point-and-click':['Point & Click','Adventure'],
 'Card & Board Game':['Card Game'], 'MOBA':['MOBA','Multiplayer'],
 'Action':['Action'], 'Fantasy':['Fantasy'], 'Science fiction':['Sci-fi'], 'Horror':['Horror'],
 'Thriller':['Thriller'], 'Survival':['Survival'], 'Historical':['Historical'], 'Stealth':['Stealth'], 'Comedy':['Comedy'],
 'Drama':['Drama'], 'Open world':['Open World','Exploration'], 'Sandbox':['Sandbox'], 'Warfare':['Military'],
 'metroidvania':['Metroidvania','Platformer','Exploration'], 'soulslike':['Souls-like','Action RPG','Difficult'],
 'roguelike':['Roguelike'], 'roguelite':['Roguelite'], 'third-person shooter':['Third-Person Shooter'],
 'first-person shooter':['FPS'], 'japanese role-playing game':['JRPG','RPG'], 'turn-based combat':['Turn-Based Combat'],
 '3d platformer':['3D Platformer','Platformer','3D'], '2d platformer':['2D Platformer','Platformer','2D'],
 'post-apocalyptic':['Post-apocalyptic'], 'cyberpunk':['Cyberpunk'], 'dark fantasy':['Dark Fantasy'],
}
FIELDS='id,name,slug,summary,first_release_date,updated_at,url,cover.image_id,genres.name,themes.name,keywords.name,platforms.name,franchises.name,collections.name,game_type.type,parent_game,version_parent,remakes,remasters,ports,rating,rating_count,involved_companies.developer,involved_companies.company.name,external_games.uid,external_games.url,external_games.external_game_source.name'


def request_json(url, body=None, headers=None):
    for attempt in range(5):
        try:
            req=urllib.request.Request(url,data=body,headers={'User-Agent':'WaypointGameAtlas/1.0',**(headers or {})})
            with urllib.request.urlopen(req,timeout=90) as response:return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code not in (429,500,502,503,504) or attempt==4:
                # No request headers, OAuth body, response tokens or secrets in logs.
                raise RuntimeError(f'IGDB request failed with HTTP {error.code}') from None
            time.sleep(min(30,int(error.headers.get('Retry-After','0') or 0) or 2**attempt))
    raise RuntimeError('IGDB request retries exhausted')


def token_headers():
    client=os.environ.get('TWITCH_CLIENT_ID') or os.environ.get('IGDB_CLIENT_ID')
    token=os.environ.get('IGDB_ACCESS_TOKEN')
    secret=os.environ.get('TWITCH_CLIENT_SECRET') or os.environ.get('IGDB_CLIENT_SECRET')
    if not client or (not token and not secret):
        raise RuntimeError('Set TWITCH_CLIENT_ID and TWITCH_CLIENT_SECRET, or IGDB_CLIENT_ID and IGDB_ACCESS_TOKEN. Credentials are read only from environment.')
    if not token:
        body=urllib.parse.urlencode({'client_id':client,'client_secret':secret,'grant_type':'client_credentials'}).encode()
        result=request_json('https://id.twitch.tv/oauth2/token',body,{'Content-Type':'application/x-www-form-urlencoded'})
        token=result['access_token']
    return {'Client-ID':client,'Authorization':f'Bearer {token}','Accept':'application/json','Content-Type':'text/plain'}


def names(items):return [x['name'] for x in items or [] if isinstance(x,dict) and x.get('name')]


def normalize(record):
    if not record.get('name') or record.get('version_parent'):return None
    kind=record.get('game_type',{}).get('type','').lower()
    if any(term in kind for term in ['bundle','dlc','expansion','mod','episode','season','pack']):return None
    genres=names(record.get('genres')); themes=names(record.get('themes')); keywords=names(record.get('keywords'))
    tags=list(dict.fromkeys(tag for label in genres+themes+keywords for tag in TAXONOMY.get(label,TAXONOMY.get(label.lower(),[]))))
    platforms=list(dict.fromkeys(PLATFORMS.get(label,{'PC (Microsoft Windows)':'Windows','Mac':'macOS','Xbox Series X|S':'Xbox Series X|S'}.get(label,label)) for label in names(record.get('platforms'))))
    if not tags or not platforms:return None
    external={'igdb':record['id'],'igdbSlug':record.get('slug')}; steam=[]
    for item in record.get('external_games',[]):
        source=item.get('external_game_source',{}).get('name','').lower(); url=item.get('url','')
        if source=='steam' or 'store.steampowered.com/app/' in url:
            uid=str(item.get('uid',''))
            match=re.search(r'/app/(\d+)',url)
            if uid.isdigit():steam.append(int(uid))
            elif match:steam.append(int(match.group(1)))
    if steam:external['steam']=list(dict.fromkeys(steam))
    image=record.get('cover',{}).get('image_id')
    franchises=names(record.get('franchises')) or names(record.get('collections'))
    game={
        'id':f"igdb-{record['id']}",'steamId':None,'name':record['name'],
        'year':datetime.datetime.fromtimestamp(record['first_release_date'],datetime.timezone.utc).year if record.get('first_release_date') else None,
        'description':record.get('summary') or None,'genres':list(dict.fromkeys(tag for label in genres for tag in TAXONOMY.get(label,[])[:1])),
        'tags':tags,'categories':[],'platforms':platforms,'positive':None,'negative':None,'reviewCount':None,'rating':None,'popularity':None,
        'cover':f'https://images.igdb.com/igdb/image/upload/t_cover_big/{image}.jpg' if image else None,
        'developer':', '.join(item.get('company',{}).get('name','') for item in record.get('involved_companies',[]) if item.get('developer')) or None,
        'url':record.get('url') or f"https://www.igdb.com/games/{record.get('slug',record['id'])}",'externalIds':external,
        'audience':{'source':'igdb-rating-count','count':record.get('rating_count',0),'confidence':'medium','definition':'Number of IGDB user ratings, calibrated separately against overlap Steam games. Not Steam reviews, sales, or current players.'},
        'source':{'name':'IGDB','url':record.get('url'),'updatedAt':record.get('updated_at'),'license':'IGDB API terms','originalGenres':genres,'originalThemes':themes,'originalKeywords':keywords},
        'relationships':{key:record[key] for key in ['remakes','remasters','ports','parent_game'] if record.get(key)},
    }
    if franchises:game['franchise']=franchises[0]
    if record.get('rating') is not None:game['reception']={'source':'IGDB user ratings','score':record['rating'],'sampleSize':record.get('rating_count',0),'scale':100}
    return {'game':game}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit',type=int,default=5000,help='Maximum normalized records; 0 for all released main games')
    parser.add_argument('--cache',type=Path,default=ROOT/'.cache'/'igdb')
    parser.add_argument('--output',type=Path,default=ROOT/'scripts'/'igdb-catalog.json')
    parser.add_argument('--from-json',type=Path,help='Normalize an existing array of expanded IGDB records without credentials')
    parser.add_argument('--refresh',action='store_true',help='Start a new dated cache generation rather than reuse saved pages')
    args=parser.parse_args(); records=[]
    if args.from_json:
        records=json.loads(args.from_json.read_text())
        if not isinstance(records,list):raise RuntimeError('--from-json must contain an array of IGDB game objects')
    else:
        headers=token_headers()
        epoch=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d') if args.refresh else 'initial'
        cache=args.cache/epoch;cache.mkdir(parents=True,exist_ok=True)
        cursor=0;normalized=0;now=int(time.time())
        while not args.limit or normalized<args.limit:
            path=cache/f'after-{cursor}.json'
            if path.exists():page=json.loads(path.read_text())
            else:
                query=f'fields {FIELDS}; where id > {cursor} & first_release_date <= {now} & version_parent = null & parent_game = null; sort id asc; limit 500;'
                page=request_json('https://api.igdb.com/v4/games',query.encode(),headers)
                if not isinstance(page,list):raise RuntimeError('IGDB returned an unexpected response')
                temporary=path.with_suffix('.part');temporary.write_text(json.dumps(page,ensure_ascii=False,separators=(',',':')));temporary.replace(path)
                time.sleep(.3) # Below IGDB's four requests/second ceiling.
            if not page:break
            records.extend(page);normalized+=sum(normalize(item) is not None for item in page);cursor=max(item['id'] for item in page)
            print(f'Cached {len(records):,} IGDB records; {normalized:,} eligible',flush=True)
    entries=[value for record in records if (value:=normalize(record))]
    if args.limit:entries=entries[:args.limit]
    output={'source':'IGDB','sourceUrl':'https://api-docs.igdb.com/','fetchedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'license':'IGDB API terms; commercial usage requires appropriate agreement','selection':'Released games with known platforms and mapped gameplay metadata, excluding editions, bundles, DLC, and mods. Remakes and remasters retain separate IGDB identities.','notes':['Credentials remain in the ingestion environment and are never written to static assets.','External Steam IDs merge records across storefronts; IGDB slug links existing Wikidata records where provided. No fuzzy-title merge.','Steam review percentages remain separate from IGDB user or critic ratings.','User-rating count is a distinct audience proxy, calibrated from overlap records where available.'],'entries':entries}
    args.output.write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
    print(f'Wrote {len(entries):,} normalized IGDB records to {args.output}')

if __name__=='__main__':
    try:main()
    except (RuntimeError,urllib.error.URLError) as error:sys.exit(str(error))
