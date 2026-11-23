"""Reproduce text from a frozen, single-page public web retrieval receipt.

The raw SHA identifies the acquisition receipt, not original website HTML.
Approval of product identity remains in the separate versioned manifest.
"""
from __future__ import annotations

import json
import re
from urllib.parse import urlsplit


def extract_supplemental_web(raw_bytes):
    document = json.loads(raw_bytes)
    if 'search_query' in document.get('request', {}):
        return extract_search_document(document)
    url = document.get('sourceUrl', '')
    parts = urlsplit(url)
    if (document.get('provider') != 'openai-web' or parts.scheme != 'https'
            or not parts.hostname or parts.username or parts.password
            or document.get('request') != {'open': [{'ref_id': url}]}):
        raise ValueError('Unverified single-page public retrieval receipt')
    response = document.get('responseText', '')
    if not isinstance(response, str):
        raise ValueError('Missing actual retrieval response')
    operations = re.findall(r'Source: open\((\{[^\n]*?\})\)', response)
    if len(operations) != 1 or json.loads(operations[0]).get('ref_id') != url:
        raise ValueError('Receipt does not reproduce the requested source URL')
    first = response.splitlines()[0] if response else ''
    match = re.fullmatch(r'(.+) \((https?://[^\s]+)\)', first)
    if not match:
        raise ValueError('Missing retrieved document title and URL')
    lines = []
    for line in response.splitlines():
        found = re.match(r'^L\d+:\s?(.*)$', line)
        if not found:
            continue
        text = re.sub(r'【\d+†([^†】]+)(?:†[^】]*)?】', r'\1', found[1])
        text = re.sub(r'\s+', ' ', text).strip()
        if text:
            lines.append(text)
    text = '\n'.join(lines)
    if len(text.split()) < 100:
        raise ValueError('Insufficient retrieved source narrative')
    headings = [re.sub(r'^#{1,6}\s+', '', line) for line in lines if re.match(r'^#{1,6}\s+', line)]
    return {'title': match[1], 'text': text, 'headings': headings,
            'finalUrl': match[2], 'toolVersion': 'openai-web-v1'}


def extract_search_document(document):
    """Select one exact URL's indexed document from an actual search receipt."""
    url = document.get('sourceUrl', ''); parts = urlsplit(url)
    query = document.get('request', {}).get('search_query')
    if (document.get('provider') != 'openai-web' or parts.scheme != 'https'
            or not parts.hostname or parts.username or parts.password
            or set(document.get('request', {})) != {'search_query'}
            or not isinstance(query, list) or len(query) != 1
            or set(query[0]) != {'q', 'domains'} or query[0]['q'] != url
            or query[0]['domains'] not in [[parts.hostname], [parts.hostname.removeprefix('www.')]]):
        raise ValueError('Unverified exact-URL public search receipt')
    response = document.get('responseText')
    if not isinstance(response, str):
        raise ValueError('Missing actual search response')
    headers = list(re.finditer(r'^([^\n]+) \((https?://[^\s]+)\)\s*\n(?=(?:cite[^\n]*search\d+|【turn\d+search\d+】))', response, re.M))
    matches = [(index, item) for index, item in enumerate(headers) if item[2] == url]
    if len(matches) != 1:
        raise ValueError('Search receipt lacks one exact requested document')
    index, match = matches[0]
    block = response[match.end():headers[index + 1].start() if index + 1 < len(headers) else len(response)]
    start = re.search(r'^#{1,6}\s+\S.*$', block, re.M)
    if not start:
        raise ValueError('Search snippets cannot stand in for a headed source document')
    # Search summaries, timestamps and other results are never source prose.
    lines = [re.sub(r'\s+', ' ', line).strip() for line in block[start.start():].splitlines()
             if line.strip() and not re.fullmatch(r'-{12,}', line.strip())]
    text = '\n'.join(lines)
    if len(text.split()) < 100:
        raise ValueError('Insufficient indexed source document narrative')
    headings = [re.sub(r'^#{1,6}\s+', '', line) for line in lines if re.match(r'^#{1,6}\s+', line)]
    return {'title': match[1], 'text': text, 'headings': headings,
            'finalUrl': url, 'toolVersion': 'openai-search-v1'}
