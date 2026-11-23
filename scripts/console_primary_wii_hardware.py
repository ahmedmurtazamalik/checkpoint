"""Replay archived official Wii release cards used only for hardware metadata."""
from __future__ import annotations

import datetime as dt
import hashlib
from pathlib import Path
import re
from urllib.parse import urlsplit


def release_card(extracted, source_url, product_title):
    """Recognize positive own-title cards, never surrounding device navigation."""
    text = extracted['text']
    host = urlsplit(source_url).hostname
    path = urlsplit(source_url).path
    quoted = re.escape(product_title)
    if host == 'www.nintendo.com' and path.startswith('/en-gb/Games/WiiWare/'):
        if product_title not in extracted['headings']:
            raise ValueError('Official Wii product heading missing')
        match = re.search(r'(?m)^' + quoted + r'\nSystem: Wii Release date: (\d{2}/\d{2}/\d{4})(?=\n|$)', text)
        if not match:
            raise ValueError('Official Wii title/system/date card missing')
        released = dt.datetime.strptime(match[1], '%d/%m/%Y').date()
        layout = 'nintendo-title-system-release-card'
    elif host == 'www.konami.com' and path.startswith('/games/castlevania/'):
        match = re.match(quoted + r'\n[^\n]{1,180}\nRelease date[：:]([A-Z][a-z]{2} \d{1,2}, \d{4})\nPlatform[：:]Wii(?:®)? \(WiiWare\)(?=\n|$)', text)
        if not match or product_title not in extracted['title']:
            raise ValueError('Official Konami own-title Wii/date card missing')
        released = dt.datetime.strptime(match[1], '%b %d, %Y').date()
        layout = 'konami-title-platform-release-card'
    elif host == 'www.nintendo.com' and path.startswith('/en-gb/News/'):
        if not extracted['headings']:
            raise ValueError('Official release announcement heading missing')
        match = re.search(r'(?m)^' + re.escape(extracted['headings'][0]) + r'\n(\d{2}/\d{2}/\d{4})\nThe following WiiWare releases will be available in the Wii Shop Channel from tomorrow:\n' + quoted + r'(?=\n|$)', text)
        if not match:
            raise ValueError('Dated Nintendo Wii Shop own-title release listing missing')
        released = dt.datetime.strptime(match[1], '%d/%m/%Y').date() + dt.timedelta(days=1)
        layout = 'nintendo-dated-wii-shop-release-roster'
    else:
        raise ValueError('Unsupported official Wii hardware page')
    return {'layout': layout, 'productTitle': product_title, 'platform': 'Wii',
            'releaseDate': released.isoformat(), 'quote': match[0]}


def valid_artifact(game, proof, *, root, cutoff, data, box, extract, key, alias_valid):
    """Validate the actual raw bytes and an explicit canonical/own-alias title."""
    try:
        artifact = proof['primaryArtifact']
        url = proof['sourceUrl']
        source_id = hashlib.sha256(url.encode()).hexdigest()[:24]
        if (proof.get('kind') != 'primary-released-hardware-proof' or proof.get('metadataOnly') is not True
                or proof.get('field') != 'platforms' or proof.get('platforms') != ['Wii'] or not proof.get('basis')
                or artifact.get('sourceUrl') != url or artifact.get('finalUrl') != url
                or urlsplit(url).scheme != 'https' or urlsplit(url).username or urlsplit(url).password
                or urlsplit(url).port is not None or artifact.get('sourceId') != source_id
                or artifact.get('extractionVersion') != 'visible-html-v2'
                or artifact.get('rawFile') != '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'
                or dt.datetime.fromisoformat(artifact['fetchedAt'].replace('Z', '+00:00')).date() > cutoff):
            return False
        path = (root / artifact['rawFile']).resolve()
        if not path.is_relative_to((root / '.cache/console-expansion-3/supplemental/raw').resolve()):
            return False
        raw = path.read_bytes()
        extracted = extract(raw)
        if (hashlib.sha256(raw).hexdigest() != artifact.get('rawSha256')
                or hashlib.sha256(extracted['text'].encode()).hexdigest() != artifact.get('textSha256')
                or extracted['title'] != artifact.get('title')):
            return False
        card = artifact['releaseCard']
        expected = release_card(extracted, url, card['productTitle'])
        if (card != expected or int(card['releaseDate'][:4]) != game.get('year')
                or dt.date.fromisoformat(card['releaseDate']) > cutoff):
            return False
        alias = artifact.get('reviewedTitleAlias')
        if key(card['productTitle']) == key(game['name']) and key(game['name']):
            return alias is None
        return bool(alias and alias_valid({'reviewedTitleAlias': alias}, game, data, box,
                                         card['productTitle'], 'manual-source-review'))
    except (ValueError, KeyError, TypeError, OSError, AttributeError):
        return False
