"""Exact Japanese title labels printed in the own opening title template."""
import re

import mwparserfromhell


def opening_japanese_alias(game, data, render, key, digest):
    raw = data.get('revisionWikitext', '')
    lead = re.split(r'(?m)^==', raw, maxsplit=1)[0]
    allowed_headers = {'use mdy dates', 'use dmy dates', 'short description', 'italic title', 'notability',
                       'infobox video game', 'infobox videogame', 'infobox vg'}
    nodes = list(mwparserfromhell.parse(lead).nodes)
    title = None
    for index, node in enumerate(nodes):
        if isinstance(node, mwparserfromhell.nodes.Comment) or not str(node).strip():
            continue
        if not isinstance(node, mwparserfromhell.nodes.Template):
            return None
        name = re.sub(r'[ _]+', ' ', str(node.name).strip()).casefold()
        if name in allowed_headers:
            continue
        if name not in {'nihongo', 'nihongo foot'} or not node.has(1) or not node.has(2):
            return None
        # It must be the first prose assertion, not a later alias for another game.
        following = ''.join(str(part) for part in nodes[index + 1:])
        if not re.match(r'^\s*(?:is|was)\s+', following):
            return None
        title = node
        break
    if title is None:
        return None
    english, japanese = str(title.get(1).value), str(title.get(2).value).strip()
    if (re.search(r'\{\{|<|\n', english) or key(render(english)) != key(game['name']) or not key(game['name'])
            or not re.search(r'[\u3040-\u30ff\u3400-\u9fff]', japanese)
            or re.search(r'\{\{|\[\[|<|\n', japanese)):
        return None
    return {'method': 'literal-own-opening-nihongo-v1', 'role': 'Japanese title',
            'value': japanese, 'excerpt': str(title), 'templateName': str(title.name).strip(),
            'canonicalParameter': 1, 'canonicalTitleWikitext': english, 'aliasParameter': 2,
            'sourceUrl': data['sourceUrl'], 'revisionId': data['lastRevisionId'],
            'sourceSha256': data['revisionWikitextSha256'], 'openingWikitextSha256': digest(lead)}


def literal_page_title_alias(game, data, render, key, digest, intro):
    """Identity-only page label for one exact canonical product, without guessing."""
    raw = data.get('revisionWikitext', '')
    boxes = [template for template in mwparserfromhell.parse(raw).filter_templates()
             if re.sub(r'[ _]+', ' ', str(template.name).strip()).casefold()
             in {'infobox video game', 'infobox videogame', 'infobox vg'}]
    if len(boxes) != 1:
        return None
    box = {str(p.name).strip().lower(): str(p.value).strip() for p in boxes[0].params}
    raw_title = box.get('title') or box.get('name') or ''
    raw_year = box.get('released') or box.get('release') or ''
    page = re.sub(r'\s*\((?:(?:19|20)\d{2} )?video game\)\s*$', '', data.get('title', ''))
    opening = intro.split('\n\n', 1)[0]
    if (not key(page) or key(page) == key(game['name']) or key(render(raw_title)) != key(game['name'])
            or not re.fullmatch(r'(?:19|20)\d{2}', raw_year) or int(raw_year) != game.get('year')
            or not re.match(r'\s*' + re.escape(game['name']) + r'\s+(?:is|was)\s+(?:an?\s+)?', opening, re.I)
            or re.search(r'\b(?:DLC|expansions?|remakes?|remasters?|enhanced|editions?|versions?|ports?|compilations?|collections?)\b', opening, re.I)):
        return None
    return {'method': 'literal-own-page-title-canonical-product-v1', 'role': 'Own article page title',
            'value': page, 'pageTitle': data['title'], 'canonicalInfoboxTitleWikitext': raw_title,
            'releaseYearWikitext': raw_year, 'openingTextSha256': digest(opening),
            'sourceUrl': data['sourceUrl'], 'revisionId': data['lastRevisionId'],
            'sourceSha256': data['revisionWikitextSha256']}
