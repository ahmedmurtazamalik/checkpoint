"""Independent replay of the limited digital-first/later-retail year proof."""
import datetime
import hashlib
import re
from urllib.parse import urlsplit


def required(game, source, audit):
    """Detect the raw later opening independently of a projected year scalar."""
    if game.get('platforms') != ['Wii U']:
        return False
    wiki = audit.frozen_article(source, game.get('externalIds', {}).get('wikidata'))
    boxes = audit.snapshot_game_boxes(wiki) if wiki else []
    if len(boxes) != 1 or wiki.get('title') != game.get('name') or boxes[0].get('title') != game.get('name'):
        return False
    import mwparserfromhell
    from console_metadata_quality import PLATFORMS
    opening = re.sub(r'\s+', ' ', mwparserfromhell.parse(PLATFORMS.remove_refs(wiki['revisionWikitext'].split('\n==', 1)[0])).strip_code())
    found = re.search(r'(?<!\w)' + re.escape(game['name']) + r' is a (20\d{2}) sports simulation video game\b', opening)
    years = re.findall(r'\b(19\d{2}|20\d{2})\b', PLATFORMS.remove_refs(boxes[0].get('released') or boxes[0].get('release') or ''))
    return bool(found and int(found[1]) != game.get('year') and set(years) == {found[1]})


def valid(game, source, hardware, metadata_reviews, audit):
    try:
        proof = hardware['initialReleaseChronologyReview']
        compact = game['consoleMetadataReview']
        if metadata_reviews is None:
            metadata_reviews = audit.read_json(audit.ROOT / compact['reviewFile'])
        entries = [entry for entry in metadata_reviews['entries'] if entry.get('id') == game['id']]
        if metadata_reviews.get('version') != 1 or len(entries) != 1:
            return False
        ledger = entries[0]
        raw_proofs = [item for item in ledger['evidence'] if item.get('kind') == 'archived-digital-first-release-chronology']
        if len(raw_proofs) != 1:
            return False
        raw_proof = raw_proofs[0]
        expected = {**raw_proof, 'section': raw_proof.get('section') or 'Manual field review.year',
                    'reviewFile': compact.get('reviewFile'), 'reviewEntryId': game['id'],
                    'reviewEntrySha256': audit.record_digest(ledger),
                    'sourceDescriptionSha256': compact.get('sourceDescriptionSha256'), 'manualReview': True}
        if (proof != expected or compact.get('reviewFile') not in {
                'scripts/console-metadata-reviews.json', 'scripts/console-expansion-3-metadata-reviews.json'}
                or compact.get('entryId') != game['id']
                or ledger.get('name') != compact.get('originalIdentity', {}).get('name')
                or ledger.get('year') != compact.get('originalIdentity', {}).get('year')
                or 'year' not in compact.get('originalFields', {})
                or ledger.get('expectedFields', {}).get('year') != compact['originalFields']['year']
                or ledger.get('fields', {}).get('year') != game.get('year')
                or compact.get('sourceDescriptionSha256') != audit.digest(game.get('description') or '')
                or ledger.get('sourceDescriptionSha256') != compact['sourceDescriptionSha256']
                or proof.get('metadataOnly') is not True or proof.get('field') != 'year' or not proof.get('basis')):
            return False
        wiki = audit.frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        boxes = audit.snapshot_game_boxes(wiki) if wiki else []
        if len(boxes) != 1:
            return False
        box = boxes[0]
        raw, title, year = wiki['revisionWikitext'], game['name'], game['year']
        if (wiki.get('title') != title or box.get('title') != title or box.get('platforms') != '[[Wii U]]'
                or game.get('platforms') != ['Wii U'] or proof.get('sourceUrl') != wiki.get('sourceUrl')
                or proof.get('sourceRevision') != wiki.get('lastRevisionId')
                or proof.get('sourceSha256') != wiki.get('revisionWikitextSha256')):
            return False
        import mwparserfromhell
        from console_metadata_quality import PLATFORMS, extract_supplemental_html
        opening = re.sub(r'\s+', ' ', mwparserfromhell.parse(PLATFORMS.remove_refs(raw.split('\n==', 1)[0])).strip_code())
        opening_match = re.search(r'(?<!\w)' + re.escape(title) + r' is a (20\d{2}) sports simulation video game\b', opening)
        section = re.search(r'(?ms)^=== Announcement and release ===\n(.+?)(?=^==|\Z)', raw)
        if not opening_match or int(opening_match[1]) != year + 1 or not section:
            return False
        text = re.sub(r'\s+', ' ', mwparserfromhell.parse(PLATFORMS.remove_refs(section[1])).strip_code()).strip()
        first = "The game was released initially on the Nintendo eShop to push Nintendo's digital distribution strategy,"
        digital = re.search(r'The first set of sports, Bowling and Tennis, were released in Japan on (October \d{1,2}, 20\d{2}), and in Europe and North America on (November \d{1,2}, 20\d{2})\.', text)
        retail = re.search(r'The complete version was physically sold separately starting in (20\d{2}) on July (\d{1,2}) in Europe, July (\d{1,2}) in Australia, July (\d{1,2}) in Japan, and July (\d{1,2}) in North America\.', text)
        if first not in text or not digital or not retail or retail[1] != opening_match[1]:
            return False
        digital_dates = [datetime.datetime.strptime(date, '%B %d, %Y').date().isoformat() for date in digital.groups()]
        retail_dates = [datetime.date(int(retail[1]), 7, int(day)).isoformat() for day in retail.groups()[1:]]
        expected_released = '{{Video game release|' + '|'.join(
            region + '|July ' + str(int(date[8:])) + ', ' + date[:4]
            for region, date in zip(['EU', 'AU', 'JP', 'NA'], retail_dates)) + '}}'
        released = box.get('released') or box.get('release') or ''
        if (released != expected_released or any(int(date[:4]) != year for date in digital_dates)
                or min(retail_dates) <= max(digital_dates)):
            return False
        chronology = {'section': 'Announcement and release', 'rawStart': section.start(1), 'rawEnd': section.end(1),
            'rawSha256': audit.digest(section[1]), 'textSha256': audit.digest(text), 'digitalFirstQuote': first,
            'digitalReleaseQuote': digital[0], 'retailReleaseQuote': retail[0],
            'digitalReleaseDates': digital_dates, 'retailReleaseDates': retail_dates,
            'selectedOpeningYear': int(opening_match[1]), 'selectedReleaseField': released,
            'selectedReleaseFieldSha256': audit.digest(released), 'initialReleaseYear': year}
        if proof.get('articleChronology') != chronology or set(proof.get('primaryArtifacts', {})) != {'product', 'launch'}:
            return False
        verified_dates = []
        for role, artifact in proof['primaryArtifacts'].items():
            url = urlsplit(artifact['sourceUrl'])
            source_id = audit.digest(artifact['sourceUrl'])[:24]
            acquired = datetime.datetime.fromisoformat(artifact['fetchedAt'].replace('Z', '+00:00')).date()
            if (url.scheme != 'https' or url.hostname != 'www.nintendo.com' or url.username or url.password
                    or url.port is not None or acquired > audit.AS_OF or artifact.get('sourceId') != source_id
                    or artifact.get('finalUrl') != artifact['sourceUrl'] or artifact.get('extractionVersion') != 'visible-html-v2'
                    or artifact.get('rawFile') != '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'):
                return False
            path = (audit.ROOT / artifact['rawFile']).resolve()
            if not path.is_relative_to((audit.ROOT / '.cache/console-expansion-3/supplemental/raw').resolve()):
                return False
            raw_html = path.read_bytes()
            extracted = extract_supplemental_html(raw_html)
            if (hashlib.sha256(raw_html).hexdigest() != artifact.get('rawSha256')
                    or audit.digest(extracted['text']) != artifact.get('textSha256') or extracted['title'] != artifact.get('title')):
                return False
            text = extracted['text']
            if role == 'product' and url.path.startswith('/en-gb/Games/Wii-U-download-software/'):
                card = re.search(r'(?m)^' + re.escape(title) + r'\nSystem: Wii U Release date: (\d{2}/\d{2}/\d{4})(?=\n|$)', text)
                relation = ('How you enjoy ' + title + ' is up to you. The retail version gives you full, unlimited access to all five sports, '
                            'while the download software offers a range of timed passes that let you choose which sports to play, and for how long.')
                if (not extracted['headings'] or extracted['headings'][0] != title
                        or not extracted['title'].startswith(title + ' | ') or relation not in text or not card):
                    return False
            elif role == 'launch' and re.fullmatch(r'/en-gb/News/20\d{2}/[A-Z][a-z]+/[^/]+\.html', url.path):
                heading = 'Available on Nintendo eShop now: ' + title
                card = re.search(r'(?m)^' + re.escape(heading) + r'\n(\d{2}/\d{2}/\d{4})(?=\n|$)', text)
                relation = title + ' is available to download now from Nintendo eShop, only on Wii U.'
                if extracted['headings'] != [heading] or not extracted['title'].startswith(heading + ' | ') or relation not in text or not card:
                    return False
            else:
                return False
            date = datetime.datetime.strptime(card[1], '%d/%m/%Y').date()
            if role == 'launch' and not url.path.startswith(date.strftime('/en-gb/News/%Y/%B/')):
                return False
            claim = {'role': role, 'title': title, 'platform': 'Wii U', 'releaseDate': date.isoformat(), 'quotes': [card[0], relation]}
            if artifact.get('releaseClaim') != claim or date > acquired or date > audit.AS_OF or date.year != year:
                return False
            verified_dates.append(date.isoformat())
        return (len(set(verified_dates)) == 1 and verified_dates[0] == digital_dates[1]
                and hardware.get('effectiveInitialReleaseYear') == year
                and hardware.get('sourceInitialReleaseYear') == int(opening_match[1])
                and hardware.get('sourceHoldsBeforeChronologyReview') == ['selected-source-initial-release-year-mismatch'])
    except (KeyError, TypeError, ValueError, AttributeError, OSError):
        return False
