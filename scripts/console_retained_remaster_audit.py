"""Independently replay the original and remastered hardware partition."""

import datetime
import hashlib

from console_retained_remaster import KIND, PAGES


def required(game, source, audit):
    if game.get('name') != 'Gravity Rush':
        return False
    article = audit.frozen_article(source, game.get('externalIds', {}).get('wikidata'))
    boxes = audit.snapshot_game_boxes(article) if article else []
    return any(box.get('title') == game['name'] and "'''''Remastered'''''" in (box.get('platforms') or '')
               for box in boxes)


def valid(game, source, hardware, metadata_reviews, audit):
    import mwparserfromhell
    from console_metadata_quality import extract_supplemental_html

    try:
        proof = hardware['retainedRemasterHardwareReview']
        compact = game['consoleMetadataReview']
        if metadata_reviews is None:
            metadata_reviews = audit.read_json(audit.ROOT / compact['reviewFile'])
        ledger, = (row for row in metadata_reviews['entries'] if row['id'] == game['id'])
        raw_proof, = (item for item in ledger['evidence'] if item.get('kind') == KIND)
        expected = {**raw_proof, 'section': raw_proof.get('section') or 'Manual field review.platforms',
                    'reviewFile': compact['reviewFile'], 'reviewEntryId': game['id'],
                    'reviewEntrySha256': audit.record_digest(ledger),
                    'sourceDescriptionSha256': compact['sourceDescriptionSha256'], 'manualReview': True}
        platforms = ['PS Vita', 'PlayStation 4']
        if (proof != expected or proof.get('field') != 'platforms' or proof.get('metadataOnly') is not True
                or not proof.get('basis') or proof.get('platforms') != platforms or game['platforms'] != platforms
                or compact['reviewFile'] != 'scripts/console-metadata-reviews.json' or compact.get('entryId') != game['id']
                or compact['sourceDescriptionSha256'] != audit.digest(game.get('description') or '')
                or ledger['sourceDescriptionSha256'] != compact['sourceDescriptionSha256']
                or ledger['fields'].get('platforms') != platforms
                or ledger['expectedFields'].get('platforms') != compact['originalFields'].get('platforms')
                or hardware.get('sourcePlatforms') != platforms or hardware.get('sourceFieldError') is not None):
            return False
        article = audit.frozen_article(source, game.get('externalIds', {}).get('wikidata'))
        box, = audit.snapshot_game_boxes(article)
        if (article.get('title') != 'Gravity Rush' or box.get('title') != article['title']
                or proof.get('sourceUrl') != article.get('sourceUrl') or proof.get('sourceRevision') != article.get('lastRevisionId')
                or proof.get('sourceSha256') != article.get('revisionWikitextSha256')):
            return False
        raw_field = box['platforms']
        release_field = box.get('released') or box.get('release') or ''
        template, = mwparserfromhell.parse(raw_field).nodes
        dates = mwparserfromhell.parse(release_field).filter_templates(recursive=False)
        if (str(template.name) != 'ubl' or [str(param.value) for param in template.params] !=
                ['[[PlayStation Vita]]', "'''''Remastered'''''", '[[PlayStation 4]]']
                or proof['platformFieldSha256'] != audit.digest(raw_field) or proof['releaseFieldSha256'] != audit.digest(release_field)
                or len(dates) != 2 or release_field != str(dates[0]) + "'''''Remastered'''''" + str(dates[1])
                or any(str(item.name) != 'Video game release' for item in dates)):
            return False
        release_dates = []
        for item in dates:
            params = [str(param.value) for param in item.params]
            if not params or len(params) % 2 or len(set(params[::2])) != len(params[::2]):
                return False
            release_dates.append({region: datetime.datetime.strptime(value, '%B %d, %Y').date()
                                  for region, value in zip(params[::2], params[1::2])})
        if (min(release_dates[0].values()).year != game['year']
                or min(release_dates[1].values()) <= min(release_dates[0].values())
                or set(proof['primaryArtifacts']) != set(PAGES)):
            return False
        for role, url in PAGES.items():
            artifact = proof['primaryArtifacts'][role]
            source_id = audit.digest(url)[:24]
            relative = '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'
            root = (audit.ROOT / '.cache/console-expansion-3/supplemental/raw').resolve()
            path = (audit.ROOT / relative).resolve()
            acquired = datetime.datetime.fromisoformat(artifact['fetchedAt'].replace('Z', '+00:00')).date()
            if (artifact['sourceUrl'] != url or artifact['finalUrl'] != url or artifact['sourceId'] != source_id
                    or artifact['rawFile'] != relative or artifact['extractionVersion'] != 'visible-html-v2'
                    or acquired > datetime.datetime.now(datetime.timezone.utc).date() or not path.is_relative_to(root)):
                return False
            raw = path.read_bytes()
            extracted = extract_supplemental_html(raw)
            claim = artifact['releaseClaim']
            if (hashlib.sha256(raw).hexdigest() != artifact['rawSha256']
                    or audit.digest(extracted['text']) != artifact['textSha256'] or extracted['title'] != artifact['title']
                    or extracted['title'] != claim['heading'] + ' – PlayStation.Blog'
                    or extracted['headings'][:1] != [claim['heading']]
                    or extracted['text'].count(claim['quote']) != 1):
                return False
            date_line = extracted['text'].splitlines()[0]
            midpoint = len(date_line) // 2
            if date_line[:midpoint] == date_line[midpoint:]:
                date_line = date_line[:midpoint]
            published = datetime.datetime.strptime(date_line, '%B %d, %Y').date()
            if published > min(acquired, audit.AS_OF) or published.isoformat() != claim['publicationDate']:
                return False
            if role == 'launch':
                if claim['heading'] != 'Gravity Rush Remastered Hits PS4 Today with Original Soundtrack' or published != release_dates[1]['NA']:
                    return False
                if claim['quote'] != 'Gravity Rush Remastered launches today on PS4!':
                    return False
            elif (claim['heading'] != 'Gravity Rush Remastered Coming to PS4 on February 9th, 2016'
                  or claim['quote'] != 'Gravity Rush Remastered, an upgraded version of the highly acclaimed PlayStation Vita hit'
                  or published >= release_dates[1]['NA']):
                return False
        return True
    except (KeyError, TypeError, ValueError, AttributeError, OSError):
        return False
