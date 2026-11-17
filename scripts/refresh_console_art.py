#!/usr/bin/env python3
"""Link Wikipedia thumbnails for the explicitly annotated console benchmarks.

No image bytes are downloaded or bundled. Wikipedia page/file URLs and rights
notes remain with every link; thumbnail availability is not a copyright grant.
"""
import argparse, datetime, hashlib, json, urllib.parse
from pathlib import Path
from refresh_wikidata import fetch
ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache',type=Path,default=ROOT/'.cache'/'console-art')
    parser.add_argument('--output',type=Path,default=ROOT/'scripts'/'console-art.json')
    args=parser.parse_args()
    annotations=json.loads((ROOT/'scripts'/'console-annotations.json').read_text())['entries']
    entries=[]
    for start in range(0,len(annotations),8):
        chunk=annotations[start:start+8]
        titles=[urllib.parse.unquote(item['sourceUrl'].split('/wiki/',1)[1]).replace('_',' ') for item in chunk]
        params={'action':'query','titles':'|'.join(titles),'prop':'pageimages|pageprops','ppprop':'wikibase_item','piprop':'thumbnail|name','pithumbsize':600,'pilicense':'any','redirects':1,'format':'json'}
        digest=hashlib.sha256(('v2|'+'|'.join(titles)).encode()).hexdigest()[:16]
        result=fetch('https://en.wikipedia.org/w/api.php?'+urllib.parse.urlencode(params),args.cache/f'{digest}.json')
        redirects={item['from']:item['to'] for item in result.get('query',{}).get('redirects',[])}
        pages={page.get('title'):page for page in result.get('query',{}).get('pages',{}).values()}
        for item,title in zip(chunk,titles):
            page=pages.get(redirects.get(title,title),{})
            image=page.get('thumbnail',{}).get('source'); filename=page.get('pageimage')
            if image:
                entries.append({'name':item['name'],'wikidataId':page.get('pageprops',{}).get('wikibase_item'),'cover':image,'sourceUrl':item['sourceUrl'],'fileUrl':'https://en.wikipedia.org/wiki/File:'+urllib.parse.quote(filename.replace(' ','_')) if filename else item['sourceUrl'],'source':'Wikipedia pageimages thumbnail link','rights':'Linked artwork retains its respective owners’ rights; see the Wikipedia file page for the applicable copyright rationale/license. No artwork is bundled.'})
        print(f'Linked {len(entries)}/{min(start+8,len(annotations))} console benchmark thumbnails',flush=True)
    args.output.write_text(json.dumps({'fetchedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'definition':'External Wikipedia thumbnail URLs for explicitly sourced benchmark console games; no image data downloaded.','entries':entries},ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()
