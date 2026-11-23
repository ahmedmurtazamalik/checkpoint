"""Independent own historical Nintendo reward metadata replay; no script eval."""
import datetime
import json
import re
from urllib.parse import urlsplit


def expected(game, proof, raw, extracted, observed, audit):
    try:
        parts = urlsplit(proof['sourceUrl'])
        identity = re.fullmatch('/rewards/([a-f0-9]{16})', parts.path)
        if (parts.hostname != 'my.nintendo.com' or parts.scheme != 'https' or not identity or parts.query or parts.fragment
                or proof.get('sourceMethod') != 'publisher-embedded-api-reward-detail-v1'
                or extracted['title'] != game['name'] + ' | Rewards | My Nintendo'):
            return None
        # Decode two JSON string layers only. Never run the page's JavaScript.
        lines = [line.strip() for line in raw.decode('utf-8').splitlines() if line.strip().startswith('embeddedResponses:')]
        prefix, suffix = 'embeddedResponses: JSON.parse(', '),'
        if len(lines) != 1 or not lines[0].startswith(prefix) or not lines[0].endswith(suffix):
            return None
        state = json.loads(json.loads(lines[0][len(prefix):-len(suffix)]))
        record = state['api_reward_detail']; data = record['data']
        if (record.get('context') != {'parameters': {}, 'pathParameters': {'rewardId': identity[1]}}
                or data.get('id') != identity[1] or data.get('title') != game['name']
                or data.get('links', {}).get('myNintendo') != {'href': proof['sourceUrl']}
                or data.get('type') != 'download_code' or data.get('category') != 'download_code'
                or data.get('disabled') is not False or data.get('visibility') != 'visible' or data.get('visible') is not False
                or data.get('beginsAt') is not None or data.get('beginsAtLocalTime') is not False
                or data.get('endsAtLocalTime') is not False or not data.get('itemId')
                or data.get('points') != [{'amount': 1000, 'category': 'platinum'}]
                or not {'3ds', 'offdevice_eshop'} <= set(data.get('tags', []))):
            return None
        if any(type(data.get(field)) is not int for field in ['createdAt', 'endsAt', 'updatedAt']):
            return None
        created, expired, updated = [datetime.datetime.fromtimestamp(data[field], datetime.timezone.utc)
                                     for field in ['createdAt', 'endsAt', 'updatedAt']]
        if not (created < expired <= updated and expired.date() < observed <= audit.AS_OF and updated.date() <= observed):
            return None
        description, notice = data['description'], data['notice']
        original = re.fullmatch(r'Originally released in (20\d{2}) for the Nintendo DS, this action game is now available for your Nintendo 3DS system\. Enjoy more than 180 microgames using touch controls\.', description)
        download = ('The download code will be displayed once you redeem your points for this reward. Visit the Nintendo eShop '
                    'on your Nintendo 3DS system and enter your code to download this game.')
        required = '*A Nintendo 3DS system is required to use this reward.'
        memory = '*This game will be saved in system memory as "DSiWare" and will require 214 open blocks.'
        notices = notice.split('<br>')
        if (not original or int(original[1]) < game['year'] or not notice.startswith(download + '<br>')
                or required not in notices or not any(part.startswith(memory) for part in notices)
                or re.search(r'\b(?:planned|upcoming|unreleased|cancelled|canceled|remake|demo|trial)\b', description + notice, re.I)):
            return None
        stamp = lambda value: value.isoformat(timespec='seconds').replace('+00:00', 'Z')
        return {'layout': 'my-nintendo-own-embedded-expired-download-reward', 'originalTitle': game['name'],
                'rewardId': identity[1], 'platforms': ['Nintendo 3DS'], 'releaseDates': {},
                'observedAvailableOn': observed.isoformat(), 'offerCreatedAt': stamp(created), 'offerEndedAt': stamp(expired),
                'recordUpdatedAt': stamp(updated), 'sourceRepresentation': 'embeddedResponses.api_reward_detail.data',
                'rewardDataSha256': audit.record_digest(data),
                'datesDefinition': 'Publisher offer/record timestamps are not game launch dates or archival acquisition dates.',
                'quotes': [description, download, required, memory]}
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
        return None
