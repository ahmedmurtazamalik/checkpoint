"""Independent raw-table replay of a released edition including the original."""
import datetime
import hashlib
import re
from urllib.parse import parse_qs, urlsplit
import xml.etree.ElementTree as ET


def expected(game, proof, primary, extracted, audit):
    try:
        title = game['name']; headings = extracted['headings']; text = extracted['text']
        edition = headings[0] if headings else ''
        source = urlsplit(proof['sourceUrl'])
        if (source.hostname != 'www.xbox.com' or source.scheme != 'https' or not edition
                or not re.fullmatch(r'/en-us/games/store/[^/]+/[A-Z0-9]{12}', source.path)
                or not extracted['title'].startswith('Buy ' + edition + ' | ')
                or audit.supplement_title_key(edition) == audit.supplement_title_key(title)):
            return None
        relation = ("Based on Ubisoft's award-winning franchise, " + edition + '™ includes two games in one—all new '
                    + edition + ' content, as well as the original ' + title + '™ game.')
        description = text.split('\nDescription\n')
        own_description = description[1].split('\nPublished by\n', 1)[0] if len(description) == 2 else ''
        date_card = re.search(r'(?m)^Release date\n(\d{1,2}/\d{1,2}/20\d{2})(?=\nPlay with\n)', text)
        if (text.count(relation) != 1 or relation not in own_description
                or '\nPublished by\n' not in text or not date_card):
            return None
        edition_date = datetime.datetime.strptime(date_card[1], '%m/%d/%Y').date()
        native = proof['nativeReleaseArtifact']; url = urlsplit(native['sourceUrl'])
        source_id = audit.digest(native['sourceUrl'])[:24]
        acquired = datetime.datetime.fromisoformat(native['fetchedAt'].replace('Z', '+00:00')).date()
        date_path = re.fullmatch(r'/en-us/(20\d{2})/(\d{2})/(\d{2})/[^/]+/', url.path)
        if (url.hostname != 'news.xbox.com' or url.scheme != 'https' or url.username or url.password
                or url.port is not None or not date_path or acquired > audit.AS_OF
                or native.get('sourceId') != source_id or native.get('finalUrl') != native['sourceUrl']
                or native.get('extractionVersion') != 'visible-html-v2'
                or native.get('rawFile') != '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'):
            return None
        path = (audit.ROOT / native['rawFile']).resolve()
        if not path.is_relative_to((audit.ROOT / '.cache/console-expansion-3/supplemental/raw').resolve()):
            return None
        raw = path.read_bytes()
        from console_metadata_quality import extract_supplemental_html
        page = extract_supplemental_html(raw)
        if (hashlib.sha256(raw).hexdigest() != native.get('rawSha256') or audit.digest(page['text']) != native.get('textSha256')
                or page['title'] != native.get('title') or not page['title'].endswith(' - XBOX Wire')):
            return None
        html = raw.decode('utf-8')
        dates = re.findall(r'<div class="art-by__meta">([A-Z][a-z]+ \d{1,2}, 20\d{2}) · \d+ min read</div>', html)
        blocks = re.findall(r'(?s)<h4>Xbox 360 Deals</h4>\s*(<table class="sortable">.*?</table>)', html)
        now = re.search(r'Here are this week’s games and add-on deals on the Xbox Games Store\. Discounts are valid now through (\d{2} [A-Z][a-z]+ 20\d{2})\.', page['text'])
        if len(dates) != 1 or len(blocks) != 1 or not now or not page['text'].startswith(now[0]):
            return None
        published = datetime.datetime.strptime(dates[0], '%B %d, %Y').date()
        expiry = datetime.datetime.strptime(now[1], '%d %B %Y').date()
        if (published != datetime.date(*map(int, date_path.groups())) or expiry < published
                or not game['year'] <= edition_date.year or not edition_date <= published <= acquired
                or edition_date > datetime.datetime.fromisoformat(primary['fetchedAt'].replace('Z', '+00:00')).date()):
            return None
        # This independent parser preserves actual table cells/links rather
        # than interpreting arbitrary prose after an Xbox360 navigation label.
        table = ET.fromstring(blocks[0])
        rows = []
        for tr in table.iter('tr'):
            cells = list(tr)
            if any(cell.tag not in {'td', 'th'} for cell in cells):
                return None
            values = [re.sub(r'\s+', ' ', ''.join(cell.itertext())).strip() for cell in cells]
            rows.append((values, cells))
        if not rows or rows[0][0] != ['Content Title', 'Content Type', 'Discount', 'Notes']:
            return None
        visible = 'Xbox 360 Deals\n' + '\n'.join(value for values, _ in rows for value in values)
        if visible not in page['text']:
            return None
        matches = [(values, cells) for values, cells in rows[1:] if len(values) == 4
                   and audit.supplement_title_key(values[0]) == audit.supplement_title_key(edition)]
        if len(matches) != 1 or matches[0][0][1] not in {'Arcade', 'Games On Demand'}:
            return None
        columns, cells = matches[0]
        links = list(cells[0].iter('a'))
        if len(links) != 1:
            return None
        product_url = links[0].get('href')
        product = urlsplit(product_url)
        if (product.hostname != 'marketplace.xbox.com' or product.scheme not in {'http', 'https'}
                or product.username or product.password or product.port is not None
                or not product.path.startswith('/Product/') or parse_qs(product.query).get('DownloadType') != ['Game']):
            return None
        claim = {'layout': 'xbox-wire-bounded-native-store-sale', 'releaseProductTitle': edition,
                 'platform': 'Xbox 360', 'availableByDate': published.isoformat(), 'saleEndDate': expiry.isoformat(),
                 'publicationDisplayQuote': dates[0], 'availabilityQuote': now[0],
                 'tableHeading': 'Xbox 360 Deals', 'rowColumns': columns, 'productUrl': product_url}
        if native.get('availabilityClaim') != claim:
            return None
        return {'layout': 'xbox-explicit-included-original-and-native-store-sale', 'originalTitle': title,
                'releaseProductTitle': edition, 'platforms': ['Xbox 360'], 'releaseDates': {},
                'editionReleaseDate': edition_date.isoformat(), 'nativeAvailableByDate': published.isoformat(),
                'observedAvailableOn': datetime.datetime.fromisoformat(primary['fetchedAt'].replace('Z', '+00:00')).date().isoformat(),
                'quotes': [relation, date_card[0]]}
    except (ValueError, KeyError, TypeError, AttributeError, OSError, ET.ParseError):
        return None
