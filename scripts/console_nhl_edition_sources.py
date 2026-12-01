"""Source replay for EA's distinct 2015 NHL 16 and NHL Legacy Edition manuals."""
import datetime as dt
import hashlib
from pathlib import Path
import re


EA_RELEASE = 'https://www.ea.com/games/nhl/amp/news/hut-season-opener'
EA_MANUAL = 'https://eaassets-a.akamaihd.net/eahelp/manuals/nhl-16-manual_Sony%20PlayStation%20'
REVIEW = 'https://www.gameswelt.de/nhl-16/test/zurueck-von-der-strafbank-245129/3'
GAME_ID = 'wikidata-Q20379871'
RIGHTS = 'Copyright/reuse terms are defined by the original source; no reuse license is inferred.'
PUBLISHED = dt.date(2015, 9, 18)
MANUALS = {
    EA_MANUAL + '4.pdf': ('NHL 16', ['PlayStation 4', 'Xbox One'],
                         'NEW TO NHL® 16', 'PLAYSTATION®4 SYSTEM'),
    EA_MANUAL + '3.pdf': ('NHL: Legacy Edition', ['PlayStation 3', 'Xbox 360'],
                         'Insert the NHL® Legacy Edition disc', 'PLAYSTATION®3 system'),
}
URLS = {*MANUALS, REVIEW}


def named_hardware_groups(raw):
    """Recognize the two literal edition labels surrounding actual device lists."""
    owners = ('NHL 16', 'NHL: Legacy Edition')
    marker = r"'''''([^'\n]+)'''''<br>\{\{Unbulleted list\|\|\[\[([^\[\]]+)\]\]\|\[\[([^\[\]]+)\]\]\|\}\}"
    match = re.fullmatch(marker + marker, raw)
    if not match or (match[1], match[4]) != owners:
        return None
    groups = {owners[0]:[match[2],match[3]], owners[1]:[match[5],match[6]]}
    return groups if groups == {value[0]:value[1] for value in MANUALS.values()} else None


def read_artifact(record, url, root, extract_html, extract_pdf):
    raw_id = hashlib.sha256(url.encode()).hexdigest()[:24]
    raw_sha = record['rawSha256']
    suffix = '.pdf' if url in MANUALS else '.html'
    raw_dir = root / '.cache/console-expansion-3/supplemental/raw'
    path = (root / record['rawFile']).resolve()
    if (not path.is_relative_to(raw_dir.resolve()) or Path(record['rawFile']).is_absolute()
            or path.name != raw_id + '-scope-v3-' + raw_sha[:12] + suffix
            or record['sourceId'] != raw_id or record['sourceUrl'] != url or record['finalUrl'] != url):
        raise ValueError('NHL edition article is outside its exact archived source scope')
    fetched = dt.datetime.fromisoformat(record['fetchedAt'].replace('Z', '+00:00')).date()
    if not PUBLISHED <= fetched <= dt.datetime.now(dt.timezone.utc).date():
        raise ValueError('NHL edition document must have an elapsed observation date')
    raw = path.read_bytes()
    pdf = url in MANUALS
    extracted = extract_pdf(raw) if pdf else extract_html(raw)
    if (record['extractionVersion'] != ('pdftotext-v1' if pdf else 'visible-html-v2')
            or (pdf and (record.get('artifactKind') != 'original-pdf'
                         or record['extractionToolVersion'] != extracted['toolVersion']))
            or hashlib.sha256(raw).hexdigest() != raw_sha or extracted['title'] != record['title']
            or hashlib.sha256(extracted['text'].encode()).hexdigest() != record['textSha256']
            or len(extracted['text'].split()) < 100):
        raise ValueError('Archived NHL edition document or its extraction changed')
    return extracted


def source_sections(record, game, root, cutoff, extract_html, extract_pdf, *, independent=False):
    if (game.get('id') != GAME_ID or game.get('name') != 'NHL 16' or game.get('year') != 2015
            or record.get('metadataOnly') is not True or record.get('sourceLicense') != RIGHTS
            or not record.get('basis') or cutoff < PUBLISHED):
        raise ValueError('NHL edition documents are specific to this exact reviewed original')
    url = record['sourceUrl']
    extracted = read_artifact(record, url, root, extract_html, extract_pdf)
    text = extracted['text']
    label = 'Primary metadata: ' + record['sourceId']
    if url == REVIEW:
        title = 'Test - NHL 16 : Zurück von der Strafbank'
        devices = ['PlayStation 4', 'Xbox One']
        byline = '| 15.09.2015 15:18 Uhr | Seite 3 von 3 | Kommentieren'
        if (record['kind'] != 'contemporary-review' or record['titleQuote'] != title
                or record['hardwareQuote'] != 'PS4\nOne' or record['datedReleaseQuote'] != byline
                or extracted['headings'][:1] != [title]
                or text.splitlines()[:5] != [title,'PS4','One','Von Andreas Philipp',byline]
                or 'Und die alten Konsolen?' not in extracted['headings']
                or 'NHL Legacy Edition beinhaltet keine der Änderungen' not in text):
            raise ValueError('Precise dated firsthand cross-edition comparison is required')
        name = 'NHL 16'
        result = {f'{label} [{", ".join(devices)}]':text}
    else:
        name, devices, title, hardware = MANUALS[url]
        release = read_artifact(record['publisherReleaseArtifact'],EA_RELEASE,root,extract_html,extract_pdf)
        quote = record['datedReleaseQuote']
        physical = extracted['pages'][1 if name == 'NHL 16' else 2]
        distinction = ('NHL 16 for either the Xbox One or PlayStation 4 or EA SPORTS NHL Legacy Edition '
                       'for either the Xbox 360 or PlayStation 3')
        if independent:
            rules = release['text'].partition('2015 Official Rules\n')[2].partition('\n2. Eligibility.')[0]
            title_proven = any(title in line for line in physical.splitlines())
            hardware_proven = hardware in physical.splitlines()
            exact_release = (quote.startswith('1. Entry.') and quote in rules
                             and distinction in quote and quote.count('September 18, 2015') == 1
                             and 'complete a game in the Hockey Ultimate Team mode.' in quote)
        else:
            title_proven = physical.count(title) == 1
            hardware_proven = physical.count(hardware) == 1
            exact_release = (release['text'].splitlines().count(quote) == 1
                             and quote.startswith('1. Entry.') and distinction in quote
                             and 'beginning 2:00:00 PM PST on September 18, 2015' in quote
                             and '2015 Official Rules' in release['text']
                             and 'complete a game in the Hockey Ultimate Team mode.' in quote)
        if (record['kind'] != 'official-product' or record['titleQuote'] != title
                or record['hardwareQuote'] != hardware or not title_proven or not hardware_proven
                or release['title'] != 'HUT 16 Season Opener' or not exact_release):
            raise ValueError('EA manual must name the own console edition in the same gameplay scope as the released product')
        result = {f'{label} [{", ".join(devices)}]':text,
                  f'{label} [Publisher release: {", ".join(devices)}]':release['text']}
    if record['product'] != {'name':name,'year':2015,'platforms':devices}:
        raise ValueError('NHL edition identity or released devices changed')
    return result
