"""Exact archived publisher release cards for retained original-game hardware."""
import datetime as dt
import hashlib
import re
from urllib.parse import urlsplit


def release_claim(extracted, url, game, observed, key):
    text, title = extracted['text'], game['name']
    parts = urlsplit(url)
    dates, quotes = {}, []
    if parts.hostname == 'www.nintendo.com' and parts.path.startswith('/en-gb/Games/'):
        if title in extracted['headings'] and title in extracted['title']:
            for device in ('Wii', 'Wii U', 'New Nintendo 3DS'):
                match = re.search(r'(?m)^Virtual Console \(' + re.escape(device) + r'\)\nSystem\n' + re.escape(device) + r'(?: \(European version\))?\nRelease date\n(\d{2}/\d{2}/\d{4})(?=\n|$)', text)
                if match:
                    dates[device] = dt.datetime.strptime(match[1], '%d/%m/%Y').date().isoformat()
                    quotes.append(match[0])
            if not dates:
                raise ValueError('No positive dated original-product Virtual Console card')
            layout = 'nintendo-own-title-virtual-console-cards'
        elif title + ' & Four Swords' in extracted['headings']:
            product = title + ' & Four Swords'
            match = re.search(r'(?m)^' + re.escape(product) + r'\nSystem: Game Boy Advance Release date: (\d{2}/\d{2}/\d{4})(?=\n|$)', text)
            relation = title + ' is the complete Super Nintendo classic in portable form.'
            if not match or relation not in text or product not in extracted['title']:
                raise ValueError('Included original game lacks explicit complete-classic relationship')
            dates['Game Boy Advance'] = dt.datetime.strptime(match[1], '%d/%m/%Y').date().isoformat()
            quotes = [match[0], relation]
            layout = 'nintendo-gba-explicit-included-original'
        else:
            raise ValueError('Official product heading is another game')
        platforms = list(dates)
    elif (parts.hostname == 'www.nintendo.com' and parts.path == '/us/store/products/super-nintendo-entertainment-system-nintendo-classics-switch/'):
        match = re.search(r'(?ms)^Included games:\n(.+?)\nPick up and play\n', text)
        rows = [line for line in match[1].splitlines() if key(line) == key(title)] if match else []
        if (len(rows) != 1 or '\nSystem\nNintendo Switch\n' not in text
                or 'Super Nintendo Entertainment System' not in extracted['title']):
            raise ValueError('Released Nintendo Switch collection lacks exact included title/system')
        # The service's 2019 release date does not date every later roster entry.
        platforms, quotes, layout = ['Nintendo Switch'], [rows[0], 'System\nNintendo Switch'], 'nintendo-switch-current-included-original'
    elif (parts.hostname == 'en-americas-support.nintendo.com' and parts.path.startswith('/app/answers/detail/')):
        heading = 'Which Games Are Included in the Super NES Classic Edition?'
        section = text.split('\nGame List\n')
        if (heading not in extracted['headings'] or heading not in extracted['title'] or len(section) != 2
                or not any(key(line) == key(title) for line in section[1].splitlines())
                or not text.startswith(heading + '\nSuper NES Classic Edition\n')):
            raise ValueError('Nintendo Classic own included-game roster missing')
        platforms, quotes, layout = ['Super NES Classic Edition'], [heading, title], 'nintendo-classic-current-included-original'
    elif parts.hostname == 'blog.playstation.com':
        stamp = re.match(r'([A-Z][a-z]+ \d{1,2}, \d{4})', text)
        headings = list(re.finditer(r'(?m)^PS ?one Classics(?: for| [–—-])? PS3 / PSP(?=\n|$)', text))
        match = None
        if headings:
            heading = headings[0]
            remainder = text[heading.end() + 1:]
            # Later entries require an actual extracted section heading and
            # stop at the next actual heading. Older plain-text headers may
            # establish only their immediately adjacent first product row.
            if heading[0] in extracted['headings']:
                boundaries = [found.start() for name in extracted['headings']
                              for found in re.finditer(r'(?m)^' + re.escape(name) + r'(?=\n|$)', remainder)]
                section = remainder[:min(boundaries)] if boundaries else remainder
            else:
                section = remainder.split('\n', 1)[0]
            candidates = [entry for entry in re.finditer(r'(?m)^(.+?) \(\$\d+\.\d{2}\)(?=\n|$)', section)
                          if key(entry[1]) == key(title) and key(title)]
            if len(candidates) == 1:
                match = text[heading.start():heading.end() + 1 + candidates[0].end()]
        if not stamp or not match or 'PlayStation Store Update' not in extracted['headings']:
            raise ValueError('Dated PlayStation Store original-title PS3/PSP release missing')
        released = dt.datetime.strptime(stamp[1], '%B %d, %Y').date().isoformat()
        dates, platforms, quotes, layout = {'PlayStation 3': released, 'PSP': released}, ['PlayStation 3', 'PSP'], [stamp[1], match], 'playstation-dated-psone-classic-download'
    else:
        raise ValueError('Unsupported official original-game release layout')
    return {'layout': layout, 'originalTitle': title, 'platforms': platforms, 'releaseDates': dates,
            'observedAvailableOn': observed, 'quotes': quotes}


def valid_artifact(game, proof, *, root, cutoff, extract, key):
    try:
        value = proof['primaryReleaseArtifact']
        url = proof['sourceUrl']
        parts = urlsplit(url)
        source_id = hashlib.sha256(url.encode()).hexdigest()[:24]
        observed = dt.datetime.fromisoformat(value['fetchedAt'].replace('Z', '+00:00')).date()
        if (proof.get('kind') != 'archived-primary-release-proof' or proof.get('metadataOnly') is not True
                or proof.get('field') != 'platforms' or not proof.get('basis') or parts.scheme != 'https'
                or parts.username or parts.password or parts.port is not None or observed > cutoff
                or value.get('sourceId') != source_id or value.get('sourceUrl') != url or value.get('finalUrl') != url
                or value.get('extractionVersion') != 'visible-html-v2'
                or value.get('rawFile') != '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'):
            return False
        path = (root / value['rawFile']).resolve()
        if not path.is_relative_to((root / '.cache/console-expansion-3/supplemental/raw').resolve()):
            return False
        raw = path.read_bytes()
        extracted = extract(raw)
        if (hashlib.sha256(raw).hexdigest() != value.get('rawSha256')
                or hashlib.sha256(extracted['text'].encode()).hexdigest() != value.get('textSha256')
                or extracted['title'] != value.get('title')):
            return False
        if parts.hostname == 'my.nintendo.com':
            from console_nintendo_reward_release import reward_claim
            if proof.get('sourceMethod') != 'publisher-embedded-api-reward-detail-v1':
                return False
            expected = reward_claim(raw, url, game, observed.isoformat(), cutoff, extracted)
        elif parts.hostname == 'www.xbox.com':
            from console_xbox_included_release import replay
            expected = replay(game, proof, value, extracted, root=root, cutoff=cutoff, extract=extract, key=key)
        else:
            expected = release_claim(extracted, url, game, observed.isoformat(), key)
        return (value.get('releaseClaim') == expected and proof.get('platforms') == expected['platforms']
                and all(game['year'] <= int(date[:4]) and dt.date.fromisoformat(date) <= cutoff for date in expected['releaseDates'].values()))
    except (ValueError, KeyError, TypeError, OSError, AttributeError, IndexError, OverflowError):
        return False
