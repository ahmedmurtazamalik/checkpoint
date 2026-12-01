"""Independent raw-artifact/frame replay for adaptation metadata articles."""
import datetime
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit


def article_sections(blocks, game, audit, root=None):
    from console_metadata_quality import extract_supplemental_html, extract_supplemental_pdf
    from console_faithful_core_audit import publication_date,own_edition_devices
    import console_nhl_edition_sources as nhl
    import console_xena_original_scope as xena
    root=Path(root or audit.ROOT);texts={}
    official={'nintendo.com','nintendo.co.jp','playstation.com','xbox.com','ea.com','sega.com','konami.com','capcom.com','atlus.com','hallab.co.jp'}
    editorial={'gamespot.com','nintendoworldreport.com','rpgfan.com','nintendolife.com','eurogamer.net','ign.com','worthplaying.com','destructoid.com'}
    if not isinstance(blocks,list)or not 1<=len(blocks)<=6:return None
    for record in blocks:
        try:
            if record['sourceUrl'] in xena.SOURCES:
                sections = xena.source_sections(record, game, root, audit.AS_OF)
                if texts.keys() & sections.keys():return None
                texts.update(sections)
                continue
            if record['sourceUrl'] in nhl.URLS:
                sections = nhl.source_sections(record,game,root,audit.AS_OF,
                    extract_supplemental_html,extract_supplemental_pdf,independent=True)
                if texts.keys() & sections.keys():return None
                texts.update(sections)
                continue
            product=record['product'];platforms=product['platforms'];kind=record['kind']
            if (record.get('metadataOnly')is not True or record.get('sourceLicense')!='Copyright/reuse terms are defined by the original source; no reuse license is inferred.'
                    or not record.get('basis')or kind not in {'official-product','published-review','contemporary-review'}
                    or not product.get('name')or type(product.get('year'))is not int or not 1970<=product['year']<=audit.AS_OF.year
                    or not isinstance(platforms,list)or not platforms or len(set(platforms))!=len(platforms)
                    or audit.classify_platforms(platforms)['status']!='reported-console-only'):return None
            for url in (record['sourceUrl'],record['finalUrl']):
                parsed=urlsplit(url);host=parsed.hostname or''
                if (parsed.scheme!='https'or parsed.username or parsed.password or parsed.port not in {None,443}
                        or not any(host==name or host.endswith('.'+name)for name in(official if kind=='official-product'else editorial))):return None
            fetched=datetime.datetime.fromisoformat(record['fetchedAt'].replace('Z','+00:00')).date();path=root/record['rawFile']
            if (fetched>audit.AS_OF or Path(record['rawFile']).is_absolute()
                    or not path.resolve().is_relative_to((root/'.cache/console-expansion-3/supplemental/raw').resolve())):return None
            raw=path.read_bytes()
            if record['extractionVersion']=='openai-web-v1':
                from console_supplement_web import extract_supplemental_web
                page=extract_supplemental_web(raw);receipt=json.loads(raw)
                if (record.get('artifactKind')!='public-web-retrieval-receipt'or record.get('extractionToolVersion')!=page['toolVersion']
                        or receipt.get('sourceUrl')!=record['sourceUrl']or page['finalUrl']!=record['finalUrl']):return None
            elif record['extractionVersion']=='visible-html-v2':page=extract_supplemental_html(raw)
            else:return None
            text=page['text'];title=record['titleQuote'];hardware=record['hardwareQuote'];dated=record['datedReleaseQuote']
            keys={audit.supplement_title_key(value)for value in(product['name'],product['name']+' Review','Review: '+product['name'])}
            bilingual=title.split('／')
            scoped_title=re.fullmatch(re.escape(product['name'])+r'\s+Review\s*\([^()]{1,80}\)',title,re.I)
            prefix=re.fullmatch(r"([^\n]{1,40}) Review - '(.+)'",title)if (urlsplit(record['sourceUrl']).hostname or'').endswith('worthplaying.com')else None
            prefix_hardware=audit.classify_platforms(['Nintendo DS'if prefix[1]=='NDS'else prefix[1]])if prefix else{}
            framed=bool(prefix and audit.supplement_title_key(prefix[2])==audit.supplement_title_key(product['name'])and prefix_hardware.get('status')=='reported-console-only'and set(prefix_hardware['consolePlatforms'])==set(platforms))
            own=(audit.supplement_title_key(title)in keys or scoped_title and any(audit.supplemental_hardware_statement(title,device,product['name'],record['sourceUrl'])for device in platforms)
                or framed
                or len(bilingual)==2 and re.search(r'[\u3040-\u30ff\u3400-\u9fff]',bilingual[0])and audit.supplement_title_key(bilingual[1])in keys)
            if (hashlib.sha256(raw).hexdigest()!=record['rawSha256']or audit.digest(text)!=record['textSha256']or page['title']!=record['title']
                    or record['sourceId']!=audit.digest(record['sourceUrl'])[:24]or len(text.split())<100
                    or title not in [page['title'],*page['headings']]or not own
                    or re.search(r'\b(?:preview|upcoming|unreleased|planned|cancelled|canceled)\b',title,re.I)
                    or not hardware or len(hardware)>1800 or text.count(hardware)!=1
                    or not all(audit.supplemental_hardware_statement(hardware,device,product['name'],record['sourceUrl'])or device in own_edition_devices(hardware,product['name'])or hardware==title and framed for device in platforms)
                    or not dated or text.count(dated)!=1):return None
            elapsed=publication_date(record,dated,text,title)
            if elapsed is None or elapsed>audit.AS_OF or elapsed.year<product['year']:return None
            name='Primary metadata: '+record['sourceId']+' ['+', '.join(platforms)+']'
            if name in texts:return None
            texts[name]=text
        except(OSError,ValueError,KeyError,TypeError,AttributeError,IndexError):return None
    return texts
