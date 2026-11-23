"""Typed own-reward data served in Nintendo's public expired reward page.

The server embeds an exact API response for the requested reward. This is
structured publisher metadata, never visible prose or gameplay evidence.
"""
import datetime as dt
import hashlib
import json
import re
from urllib.parse import urlsplit


def reward_claim(raw, url, game, observed, cutoff, extracted):
    parts = urlsplit(url)
    path = re.fullmatch(r'/rewards/([a-f0-9]{16})', parts.path)
    if (parts.scheme != 'https' or parts.hostname != 'my.nintendo.com' or not path
            or parts.query or parts.fragment or extracted['title'] != game['name'] + ' | Rewards | My Nintendo'):
        raise ValueError('Exact original own-reward document identity missing')
    html = raw.decode('utf-8')
    assignments = re.findall(r'(?m)^\s*embeddedResponses:\s*JSON\.parse\(("(?:\\.|[^"\\])*")\),\s*$', html)
    if len(assignments) != 1:
        raise ValueError('One literal server-embedded API response required')
    responses = json.loads(json.loads(assignments[0]))
    response = responses['api_reward_detail']; data = response['data']
    if (response.get('context') != {'parameters': {}, 'pathParameters': {'rewardId': path[1]}}
            or data.get('id') != path[1] or data.get('title') != game['name']
            or data.get('links', {}).get('myNintendo') != {'href': url}
            or data.get('category') != 'download_code' or data.get('type') != 'download_code'
            or data.get('disabled') is not False or data.get('visibility') != 'visible' or data.get('visible') is not False
            or data.get('beginsAt') is not None or data.get('beginsAtLocalTime') is not False
            or data.get('endsAtLocalTime') is not False or not data.get('itemId')
            or data.get('points') != [{'amount': 1000, 'category': 'platinum'}]
            or not {'3ds', 'offdevice_eshop'}.issubset(data.get('tags', []))):
        raise ValueError('Not the exact historical own download-code reward')
    for field in ['createdAt', 'endsAt', 'updatedAt']:
        if type(data.get(field)) is not int:
            raise ValueError('Historical reward record dates must be explicit Unix timestamps')
    created, ended, updated = [dt.datetime.fromtimestamp(data[field], dt.timezone.utc)
                               for field in ['createdAt', 'endsAt', 'updatedAt']]
    acquired = dt.date.fromisoformat(observed)
    if not (created < ended <= updated and ended.date() < acquired <= cutoff and updated.date() <= acquired):
        raise ValueError('Reward must be an elapsed preserved historical offer, not a preannouncement')
    description, notice = data['description'], data['notice']
    original = re.fullmatch(r'Originally released in (20\d{2}) for the Nintendo DS, this action game is now available for your Nintendo 3DS system\. Enjoy more than 180 microgames using touch controls\.', description)
    download = ('The download code will be displayed once you redeem your points for this reward. Visit the Nintendo eShop '
                'on your Nintendo 3DS system and enter your code to download this game.')
    required = '*A Nintendo 3DS system is required to use this reward.'
    dsiware = '*This game will be saved in system memory as "DSiWare" and will require 214 open blocks.'
    if (not original or int(original[1]) < game['year'] or not notice.startswith(download + '<br>')
            or required not in notice.split('<br>') or not any(part.startswith(dsiware) for part in notice.split('<br>'))
            or re.search(r'\b(?:planned|upcoming|unreleased|cancelled|canceled|remake|demo|trial)\b', description + notice, re.I)):
        raise ValueError('Literal original-game 3DS download and actual DSiWare instructions missing')
    stamp = lambda value: value.isoformat(timespec='seconds').replace('+00:00', 'Z')
    return {'layout': 'my-nintendo-own-embedded-expired-download-reward', 'originalTitle': game['name'],
            'rewardId': path[1], 'platforms': ['Nintendo 3DS'], 'releaseDates': {},
            'observedAvailableOn': observed, 'offerCreatedAt': stamp(created), 'offerEndedAt': stamp(ended),
            'recordUpdatedAt': stamp(updated), 'sourceRepresentation': 'embeddedResponses.api_reward_detail.data',
            'rewardDataSha256': hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
            'datesDefinition': 'Publisher offer/record timestamps are not game launch dates or archival acquisition dates.',
            'quotes': [description, download, required, dsiware]}
