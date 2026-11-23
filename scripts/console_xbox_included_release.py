"""An explicitly included original plus a bounded native Xbox360 store sale."""
import datetime as dt
import hashlib
from html.parser import HTMLParser
import re
from urllib.parse import parse_qs, urlsplit


def native_claim(extracted, raw, url, edition, key):
    parts = urlsplit(url)
    path_date = re.match(r'^/en-us/(20\d{2})/(\d{2})/(\d{2})/[^/]+/$', parts.path)
    if (parts.scheme != 'https' or parts.hostname != 'news.xbox.com' or not path_date
            or not extracted['title'].endswith(' - XBOX Wire')):
        raise ValueError('Native availability requires an actual dated Xbox Wire page')
    html = raw.decode('utf-8')
    published = re.findall(r'<div class="art-by__meta">([A-Z][a-z]+ \d{1,2}, 20\d{2}) · \d+ min read</div>', html)
    tables = re.findall(r'(?s)<h4>Xbox 360 Deals</h4>\s*(<table class="sortable">.*?</table>)', html)
    available = re.search(r'Here are this week’s games and add-on deals on the Xbox Games Store\. Discounts are valid now through (\d{2} [A-Z][a-z]+ 20\d{2})\.', extracted['text'])
    if len(published) != 1 or len(tables) != 1 or not available or not extracted['text'].startswith(available[0]):
        raise ValueError('Actual native sale header, table and available-now dates required')
    date = dt.datetime.strptime(published[0], '%B %d, %Y').date()
    until = dt.datetime.strptime(available[1], '%d %B %Y').date()
    if date != dt.date(*map(int, path_date.groups())) or until < date:
        raise ValueError('Displayed native sale dates disagree')

    class Rows(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.rows, self.cells, self.parts, self.links, self.current_links = [], None, None, None, None
        def handle_starttag(self, tag, attrs):
            if tag == 'tr':
                self.cells, self.links = [], []
            elif tag in {'td', 'th'}:
                self.parts, self.current_links = [], []
            elif tag == 'a' and self.parts is not None:
                self.current_links.append(dict(attrs).get('href'))
        def handle_data(self, text):
            if self.parts is not None:
                self.parts.append(text)
        def handle_endtag(self, tag):
            if tag in {'td', 'th'} and self.parts is not None:
                self.cells.append(re.sub(r'\s+', ' ', ''.join(self.parts)).strip())
                self.links.append(self.current_links)
                self.parts = None
            elif tag == 'tr' and self.cells is not None:
                self.rows.append((self.cells, self.links))
                self.cells = None
    parser = Rows(); parser.feed(tables[0]); parser.close()
    if not parser.rows or parser.rows[0][0] != ['Content Title', 'Content Type', 'Discount', 'Notes']:
        raise ValueError('Native sale table column scope changed')
    visible = 'Xbox 360 Deals\n' + '\n'.join(cell for cells, _ in parser.rows for cell in cells)
    if visible not in extracted['text']:
        raise ValueError('Native sale table is not visible in the archived article')
    rows = [(cells, links) for cells, links in parser.rows[1:] if len(cells) == 4 and key(cells[0]) == key(edition)]
    if len(rows) != 1 or rows[0][0][1] not in {'Arcade', 'Games On Demand'} or len(rows[0][1][0]) != 1:
        raise ValueError('Exact included edition is not a released native game in the selected table')
    cells, links = rows[0]
    product = urlsplit(links[0][0])
    if (product.hostname != 'marketplace.xbox.com' or product.scheme not in {'http', 'https'}
            or product.username or product.password or product.port is not None
            or not product.path.startswith('/Product/') or parse_qs(product.query).get('DownloadType') != ['Game']):
        raise ValueError('Sale row does not link a native Xbox marketplace game')
    return {'layout': 'xbox-wire-bounded-native-store-sale', 'releaseProductTitle': edition,
            'platform': 'Xbox 360', 'availableByDate': date.isoformat(), 'saleEndDate': until.isoformat(),
            'publicationDisplayQuote': published[0], 'availabilityQuote': available[0],
            'tableHeading': 'Xbox 360 Deals', 'rowColumns': cells, 'productUrl': links[0][0]}


def included_claim(extracted, url, game, observed, native, key):
    parts = urlsplit(url)
    headings, text = extracted['headings'], extracted['text']
    edition = headings[0] if headings else ''
    if (parts.hostname != 'www.xbox.com' or parts.scheme != 'https'
            or not re.fullmatch(r'/en-us/games/store/[^/]+/[A-Z0-9]{12}', parts.path)
            or not edition or not extracted['title'].startswith('Buy ' + edition + ' | ')
            or key(edition) == key(game['name']) or native.get('releaseProductTitle') != edition):
        raise ValueError('Own included-original product card missing')
    relation = ("Based on Ubisoft's award-winning franchise, " + edition + '™ includes two games in one—all new '
                + edition + ' content, as well as the original ' + game['name'] + '™ game.')
    description = text.split('\nDescription\n')
    own_description = description[1].split('\nPublished by\n', 1)[0] if len(description) == 2 else ''
    card = re.search(r'(?m)^Release date\n(\d{1,2}/\d{1,2}/20\d{2})(?=\nPlay with\n)', text)
    if (text.count(relation) != 1 or relation not in own_description
            or '\nPublished by\n' not in text or not card):
        raise ValueError('No explicit literal original-game inclusion and dated edition release')
    date = dt.datetime.strptime(card[1], '%m/%d/%Y').date()
    if date.year < game['year'] or date.isoformat() > native['availableByDate'] or native['platform'] != 'Xbox 360':
        raise ValueError('Included edition and actual native availability dates disagree')
    # A later sale establishes availability by its displayed date. It does not
    # assign that date as this original game's or the native edition's launch.
    return {'layout': 'xbox-explicit-included-original-and-native-store-sale', 'originalTitle': game['name'],
            'releaseProductTitle': edition, 'platforms': ['Xbox 360'], 'releaseDates': {},
            'editionReleaseDate': date.isoformat(), 'nativeAvailableByDate': native['availableByDate'],
            'observedAvailableOn': observed, 'quotes': [relation, card[0]]}


def replay(game, proof, artifact, extracted, *, root, cutoff, extract, key):
    value = proof['nativeReleaseArtifact']; url = value['sourceUrl']; parts = urlsplit(url)
    source_id = hashlib.sha256(url.encode()).hexdigest()[:24]
    acquired = dt.datetime.fromisoformat(value['fetchedAt'].replace('Z', '+00:00')).date()
    if (parts.scheme != 'https' or parts.username or parts.password or parts.port is not None
            or acquired > cutoff or value.get('sourceId') != source_id or value.get('finalUrl') != url
            or value.get('extractionVersion') != 'visible-html-v2'
            or value.get('rawFile') != '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'):
        raise ValueError('Native sale archive identity invalid')
    path = (root / value['rawFile']).resolve()
    if not path.is_relative_to((root / '.cache/console-expansion-3/supplemental/raw').resolve()):
        raise ValueError('Native archive outside the reviewed raw directory')
    raw = path.read_bytes(); page = extract(raw)
    if (hashlib.sha256(raw).hexdigest() != value.get('rawSha256')
            or hashlib.sha256(page['text'].encode()).hexdigest() != value.get('textSha256') or page['title'] != value.get('title')):
        raise ValueError('Native sale archive changed')
    native = native_claim(page, raw, url, extracted['headings'][0], key)
    if value.get('availabilityClaim') != native or dt.date.fromisoformat(native['availableByDate']) > acquired:
        raise ValueError('Native release is not elapsed exact archived evidence')
    observed = dt.datetime.fromisoformat(artifact['fetchedAt'].replace('Z', '+00:00')).date()
    claim = included_claim(extracted, proof['sourceUrl'], game, observed.isoformat(), native, key)
    if dt.date.fromisoformat(claim['editionReleaseDate']) > observed:
        raise ValueError('Included edition was not released by its acquisition date')
    return claim
