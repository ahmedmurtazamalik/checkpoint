"""A dated digital launch and later complete retail package of one exact game.

This metadata-only contract retains the selected retail infobox and opening
claim. It cannot select another title, supply gameplay, or change hardware.
"""
import copy
import datetime as dt
import hashlib
import re
from urllib.parse import urlsplit


def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def article_claim(game, data, box, platforms):
    import mwparserfromhell
    raw, title, year = data['revisionWikitext'], game['name'], game['year']
    if (data.get('title') != title or data.get('qualityProductSelection') != 'exact-product-title'
            or box.get('title') != title or game.get('platforms') != ['Wii U']
            or box.get('platforms') != '[[Wii U]]' or sha(raw) != data['revisionWikitextSha256']):
        raise ValueError('Chronology requires the singleton exact own game and unchanged Wii U hardware')
    intro = raw.split('\n==', 1)[0]
    opening = re.sub(r'\s+', ' ', mwparserfromhell.parse(platforms.remove_refs(intro)).strip_code())
    assertion = re.search(r'(?<!\w)' + re.escape(title) + r' is a (20\d{2}) sports simulation video game\b', opening)
    released = box.get('released') or box.get('release') or ''
    years = re.findall(r'\b(19\d{2}|20\d{2})\b', platforms.remove_refs(released))
    if not assertion or set(years) != {assertion[1]} or int(assertion[1]) != year + 1:
        raise ValueError('Selected opening and retail field must retain the same later year')
    section = re.search(r'(?ms)^=== Announcement and release ===\n(.+?)(?=^==|\Z)', raw)
    if not section:
        raise ValueError('Own pinned release timeline missing')
    text = re.sub(r'\s+', ' ', mwparserfromhell.parse(platforms.remove_refs(section[1])).strip_code()).strip()
    initial = "The game was released initially on the Nintendo eShop to push Nintendo's digital distribution strategy,"
    digital = re.search(r'The first set of sports, Bowling and Tennis, were released in Japan on (October \d{1,2}, 20\d{2}), and in Europe and North America on (November \d{1,2}, 20\d{2})\.', text)
    retail = re.search(r'The complete version was physically sold separately starting in (20\d{2}) on July (\d{1,2}) in Europe, July (\d{1,2}) in Australia, July (\d{1,2}) in Japan, and July (\d{1,2}) in North America\.', text)
    if initial not in text or not digital or not retail or retail[1] != assertion[1]:
        raise ValueError('Positive digital-first and physical-later relationship missing')
    digital_dates = [dt.datetime.strptime(value, '%B %d, %Y').date().isoformat() for value in digital.groups()]
    retail_dates = [dt.date(int(retail[1]), 7, int(day)).isoformat() for day in retail.groups()[1:]]
    expected_retail = '{{Video game release|' + '|'.join(
        region + '|July ' + str(int(date[8:])) + ', ' + date[:4]
        for region, date in zip(['EU', 'AU', 'JP', 'NA'], retail_dates)) + '}}'
    if (released != expected_retail or any(int(date[:4]) != year for date in digital_dates)
            or min(retail_dates) <= max(digital_dates)):
        raise ValueError('Timeline does not establish the retained initial year')
    return {'section': 'Announcement and release', 'rawStart': section.start(1), 'rawEnd': section.end(1),
            'rawSha256': sha(section[1]), 'textSha256': sha(text), 'digitalFirstQuote': initial,
            'digitalReleaseQuote': digital[0], 'retailReleaseQuote': retail[0],
            'digitalReleaseDates': digital_dates, 'retailReleaseDates': retail_dates,
            'selectedOpeningYear': int(assertion[1]), 'selectedReleaseField': released,
            'selectedReleaseFieldSha256': sha(released), 'initialReleaseYear': year}


def official_claim(extracted, url, role, game):
    parts, title, text = urlsplit(url), game['name'], extracted['text']
    if parts.hostname != 'www.nintendo.com' or parts.scheme != 'https':
        raise ValueError('Only actual Nintendo own-product launch evidence')
    if role == 'product' and parts.path.startswith('/en-gb/Games/Wii-U-download-software/'):
        card = re.search(r'(?m)^' + re.escape(title) + r'\nSystem: Wii U Release date: (\d{2}/\d{2}/\d{4})(?=\n|$)', text)
        relation = ('How you enjoy ' + title + ' is up to you. The retail version gives you full, unlimited access to all five sports, '
                    'while the download software offers a range of timed passes that let you choose which sports to play, and for how long.')
        if (not extracted['headings'] or extracted['headings'][0] != title
                or not extracted['title'].startswith(title + ' | ') or not card or relation not in text):
            raise ValueError('Own-title dated download card and retail relationship missing')
        quote, date, relation_quote = card[0], card[1], relation
    elif role == 'launch' and re.fullmatch(r'/en-gb/News/20\d{2}/[A-Z][a-z]+/[^/]+\.html', parts.path):
        heading = 'Available on Nintendo eShop now: ' + title
        card = re.search(r'(?m)^' + re.escape(heading) + r'\n(\d{2}/\d{2}/\d{4})(?=\n|$)', text)
        relation_quote = title + ' is available to download now from Nintendo eShop, only on Wii U.'
        if extracted['headings'] != [heading] or not extracted['title'].startswith(heading + ' | ') or not card or relation_quote not in text:
            raise ValueError('Dated actual own-title launch, rather than a future announcement, required')
        quote, date = card[0], card[1]
    else:
        raise ValueError('Unsupported chronology artifact role/layout')
    released = dt.datetime.strptime(date, '%d/%m/%Y').date()
    if role == 'launch' and not parts.path.startswith(released.strftime('/en-gb/News/%Y/%B/')):
        raise ValueError('Launch publication date conflicts with its dated news path')
    return {'role': role, 'title': title, 'platform': 'Wii U',
            'releaseDate': released.isoformat(), 'quotes': [quote, relation_quote]}


def replay(game, data, box, maintained, *, root, cutoff, extract, platforms):
    if not maintained or maintained.get('value') != game.get('year'):
        return None
    for proof in maintained.get('evidence', []):
        try:
            if (proof.get('kind') != 'archived-digital-first-release-chronology' or proof.get('field') != 'year'
                    or proof.get('metadataOnly') is not True or not proof.get('basis')
                    or proof.get('sourceUrl') != data['sourceUrl'] or proof.get('sourceRevision') != data['lastRevisionId']
                    or proof.get('sourceSha256') != data['revisionWikitextSha256']
                    or proof.get('articleChronology') != article_claim(game, data, box, platforms)
                    or set(proof.get('primaryArtifacts', {})) != {'product', 'launch'}):
                continue
            dates = []
            for role, artifact in proof['primaryArtifacts'].items():
                url = artifact['sourceUrl']; parts = urlsplit(url)
                source_id = sha(url)[:24]
                acquired = dt.datetime.fromisoformat(artifact['fetchedAt'].replace('Z', '+00:00')).date()
                if (parts.username or parts.password or parts.port is not None or acquired > cutoff
                        or artifact.get('sourceId') != source_id or artifact.get('finalUrl') != url
                        or artifact.get('extractionVersion') != 'visible-html-v2'
                        or artifact.get('rawFile') != '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'):
                    raise ValueError('Invalid primary chronology archive identity')
                path = (root / artifact['rawFile']).resolve()
                if not path.is_relative_to((root / '.cache/console-expansion-3/supplemental/raw').resolve()):
                    raise ValueError('Archive outside retained source directory')
                raw = path.read_bytes(); extracted = extract(raw)
                claim = official_claim(extracted, url, role, game)
                released = dt.date.fromisoformat(claim['releaseDate'])
                if (sha(raw) != artifact.get('rawSha256') or sha(extracted['text']) != artifact.get('textSha256')
                        or extracted['title'] != artifact.get('title') or artifact.get('releaseClaim') != claim
                        or released > acquired or released > cutoff or released.year != game['year']):
                    raise ValueError('Changed, future or unrelated primary launch')
                dates.append(released.isoformat())
            if len(set(dates)) != 1 or dates[0] != proof['articleChronology']['digitalReleaseDates'][1]:
                continue
            return copy.deepcopy(proof)
        except (ValueError, KeyError, TypeError, OSError, AttributeError):
            continue
    return None
