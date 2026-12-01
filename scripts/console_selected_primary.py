"""Exact acquired counterpart articles for metadata-only adaptation review.

These sources cannot supply gameplay tags. Each declared device is supported by
an exact own-product card and every full readable article is sent to both
source-only semantic reviewers.
"""
import datetime
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

RIGHTS='Copyright/reuse terms are defined by the original source; no reuse license is inferred.'


def article_sections(blocks, game, quality, root=None):
    import console_faithful_core as frames
    import console_nhl_edition_sources as nhl
    import console_xena_original_scope as xena
    root=Path(root or quality.ROOT);result={}
    if not isinstance(blocks,list)or not 1<=len(blocks)<=6:return None
    for block in blocks:
        try:
            if block['sourceUrl'] in xena.SOURCES:
                sections = xena.source_sections(block, game, root, quality.PLATFORMS.CUTOFF)
                if result.keys() & sections.keys():return None
                result.update(sections)
                continue
            if block['sourceUrl'] in nhl.URLS:
                sections = nhl.source_sections(block,game,root,quality.PLATFORMS.CUTOFF,
                    quality.extract_supplemental_html,quality.extract_supplemental_pdf)
                if result.keys() & sections.keys():return None
                result.update(sections)
                continue
            product=block['product'];devices=product['platforms']
            if (block.get('metadataOnly')is not True or block.get('sourceLicense')!=RIGHTS
                    or not block.get('basis')or block.get('kind')not in {'official-product','published-review','contemporary-review'}
                    or not product.get('name')or type(product.get('year'))is not int or not 1970<=product['year']<=quality.PLATFORMS.CUTOFF.year
                    or not isinstance(devices,list)or not devices or len(devices)!=len(set(devices))):return None
            coverage=quality.load_module('selected_primary_hardware','console_coverage.py')
            if coverage.classify_platforms(devices)['status']!='reported-console-only':return None
            allowed=frames.OFFICIAL if block['kind']=='official-product'else frames.REVIEWS
            for url in (block['sourceUrl'],block['finalUrl']):
                parsed=urlsplit(url);host=parsed.hostname or''
                if (parsed.scheme!='https'or parsed.username or parsed.password or parsed.port not in(None,443)
                        or not any(host==name or host.endswith('.'+name)for name in allowed)):return None
            fetched=datetime.datetime.fromisoformat(block['fetchedAt'].replace('Z','+00:00')).date();path=root/block['rawFile']
            if (fetched>quality.PLATFORMS.CUTOFF or Path(block['rawFile']).is_absolute()
                    or not path.resolve().is_relative_to((root/'.cache/console-expansion-3/supplemental/raw').resolve())):return None
            raw=path.read_bytes()
            if block['extractionVersion']=='openai-web-v1':
                from console_supplement_web import extract_supplemental_web
                page=extract_supplemental_web(raw);receipt=json.loads(raw)
                if (block.get('artifactKind')!='public-web-retrieval-receipt'or block.get('extractionToolVersion')!=page['toolVersion']
                        or receipt.get('sourceUrl')!=block['sourceUrl']or page['finalUrl']!=block['finalUrl']):return None
            elif block['extractionVersion']=='visible-html-v2':page=quality.extract_supplemental_html(raw)
            else:return None
            text=page['text'];heading=block['titleQuote'];hardware=block['hardwareQuote'];dated=block['datedReleaseQuote']
            keys={quality.supplemental_title_key(value)for value in(product['name'],product['name']+' Review','Review: '+product['name'])}
            bilingual=heading.split('／')
            review_prefix=re.fullmatch(r"([^\n]{1,40}) Review - '(.+)'",heading)if (urlsplit(block['sourceUrl']).hostname or'').endswith('worthplaying.com')else None
            prefix_devices,prefix_aux,prefix_error=quality.hardware_field('Nintendo DS'if review_prefix[1]=='NDS'else review_prefix[1])if review_prefix else([],[],None)
            own=(quality.supplemental_title_key(heading)in keys or any(quality.own_review_header_supports(heading,device,product['name'])for device in devices)
                or review_prefix and quality.supplemental_title_key(review_prefix[2])==quality.supplemental_title_key(product['name'])and not prefix_error and not prefix_aux and set(prefix_devices)==set(devices)
                or len(bilingual)==2 and re.search(r'[\u3040-\u30ff\u3400-\u9fff]',bilingual[0])and quality.supplemental_title_key(bilingual[1])in keys)
            if (hashlib.sha256(raw).hexdigest()!=block['rawSha256']or quality.digest(text)!=block['textSha256']or page['title']!=block['title']
                    or block['sourceId']!=quality.digest(block['sourceUrl'])[:24]or len(text.split())<100
                    or heading not in [page['title'],*page['headings']]or not own
                    or re.search(r'\b(?:preview|upcoming|unreleased|planned|cancelled|canceled)\b',heading,re.I)
                    or not hardware or len(hardware)>1800 or text.count(hardware)!=1
                    or not all(quality.hardware_quote_supports(hardware,device,coverage,product['name'])or device in frames.edition_card_devices(hardware,product['name'])or hardware==heading and review_prefix and device in prefix_devices for device in devices)
                    or not dated or text.count(dated)!=1):return None
            elapsed=frames.primary_publication_date(block,dated,text,heading)
            if elapsed is None or elapsed>quality.PLATFORMS.CUTOFF or elapsed.year<product['year']:return None
            label='Primary metadata: '+block['sourceId']+' ['+', '.join(devices)+']'
            if label in result:return None
            result[label]=text
        except(OSError,ValueError,KeyError,TypeError,AttributeError,IndexError):return None
    return result
