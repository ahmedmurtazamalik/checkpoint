"""Replay an exact released remaster relationship without sourcing gameplay from it."""

import datetime as dt
import hashlib
import re


KIND = 'archived-retained-remaster-hardware'
TITLE = 'Gravity Rush'
PLATFORMS = ['PS Vita', 'PlayStation 4']
RAW_HARDWARE = "{{ubl|[[PlayStation Vita]]|'''''Remastered'''''|[[PlayStation 4]]}}"
PAGES = {
    'relationship': 'https://blog.playstation.com/2015/09/15/gravity-rush-remastered-coming-to-ps4-on-february-9th-2016/',
    'launch': 'https://blog.playstation.com/2016/02/02/gravity-rush-remastered-hits-ps4-today-with-original-soundtrack/',
}


def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def platform_dates(box):
    release = box.get('released') or box.get('release') or ''
    groups = re.fullmatch(r"\{\{Video game release\|([^{}]+)\}\}'''''Remastered'''''\{\{Video game release\|([^{}]+)\}\}", release)
    if not groups:
        raise ValueError('Exact original and remaster release partitions required')
    dates = []
    for group in groups.groups():
        tokens = group.split('|')
        if not tokens or len(tokens) % 2 or len(set(tokens[::2])) != len(tokens[::2]):
            raise ValueError('Missing or duplicate regional release dates')
        dates.append({region: dt.datetime.strptime(date, '%B %d, %Y').date().isoformat()
                      for region, date in zip(tokens[::2], tokens[1::2])})
    return dates


def official_claim(extracted, role):
    headings = {
        'relationship': ('Gravity Rush Remastered Coming to PS4 on February 9th, 2016',
                         'Gravity Rush Remastered, an upgraded version of the highly acclaimed PlayStation Vita hit'),
        'launch': ('Gravity Rush Remastered Hits PS4 Today with Original Soundtrack',
                   'Gravity Rush Remastered launches today on PS4!'),
    }
    heading, quote = headings[role]
    text = extracted['text']
    if (extracted['headings'][:1] != [heading]
            or extracted['title'] != heading + ' – PlayStation.Blog' or text.count(quote) != 1):
        raise ValueError('Exact publisher post and own-product statement required')
    date_line = re.fullmatch(r'(?P<date>[A-Z][a-z]+ \d{1,2}, \d{4})(?P=date)?', text.splitlines()[0])
    if not date_line:
        raise ValueError('Exact publisher publication date required')
    published = dt.datetime.strptime(date_line['date'], '%B %d, %Y').date().isoformat()
    return {'heading': heading, 'quote': quote, 'publicationDate': published}


def replay(game, data, box, maintained, *, root, cutoff, extract):
    if (not maintained or maintained['value'] != PLATFORMS or game.get('name') != TITLE
            or game.get('platforms') != PLATFORMS or data.get('title') != TITLE or box.get('title') != TITLE
            or data.get('qualityProductSelection') != 'exact-product-title' or box.get('platforms') != RAW_HARDWARE):
        return None
    for proof in maintained['evidence']:
        if proof.get('kind') != KIND:
            continue
        try:
            original_dates, remaster_dates = platform_dates(box)
            release_field = box.get('released') or box.get('release') or ''
            if (proof.get('field') != 'platforms' or proof.get('metadataOnly') is not True or not proof.get('basis')
                    or proof.get('platforms') != PLATFORMS or proof.get('sourceUrl') != data['sourceUrl']
                    or proof.get('sourceRevision') != data['lastRevisionId']
                    or proof.get('sourceSha256') != data['revisionWikitextSha256']
                    or sha(data['revisionWikitext']) != proof.get('sourceSha256')
                    or proof.get('platformFieldSha256') != sha(RAW_HARDWARE)
                    or proof.get('releaseFieldSha256') != sha(release_field)
                    or min(original_dates.values())[:4] != str(game['year'])
                    or min(remaster_dates.values()) <= min(original_dates.values())
                    or set(proof.get('primaryArtifacts', {})) != set(PAGES)):
                continue
            for role, url in PAGES.items():
                artifact = proof['primaryArtifacts'][role]
                source_id = sha(url)[:24]
                relative = '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'
                acquisition = dt.datetime.fromisoformat(artifact['fetchedAt'].replace('Z', '+00:00')).date()
                path = (root / relative).resolve()
                if (artifact.get('sourceUrl') != url or artifact.get('finalUrl') != url
                        or artifact.get('sourceId') != source_id or artifact.get('rawFile') != relative
                        or artifact.get('extractionVersion') != 'visible-html-v2'
                        or acquisition > dt.datetime.now(dt.timezone.utc).date()
                        or not path.is_relative_to((root / '.cache/console-expansion-3/supplemental/raw').resolve())):
                    raise ValueError('Invalid first-party archive identity')
                raw = path.read_bytes()
                extracted = extract(raw)
                claim = official_claim(extracted, role)
                published = dt.date.fromisoformat(claim['publicationDate'])
                if (sha(raw) != artifact.get('rawSha256') or sha(extracted['text']) != artifact.get('textSha256')
                        or extracted['title'] != artifact.get('title') or claim != artifact.get('releaseClaim')
                        or published > min(acquisition, cutoff)
                        or (role == 'relationship' and published.isoformat() >= remaster_dates['NA'])
                        or (role == 'launch' and published.isoformat() != remaster_dates['NA'])):
                    raise ValueError('Changed first-party source or conflicting release date')
            return proof
        except (TypeError, ValueError, OSError, KeyError, AttributeError):
            continue
    return None
