"""Independent replay of the limited digital-first/later-retail year proof."""
import datetime
import hashlib
import re
from urllib.parse import urlsplit

import console_black_manta_release as black_manta
import console_asterix_release as asterix
import console_carrot_patch_release as carrot_patch
import console_demolition_man_release as demolition_man
import console_iss_pro_98_chronology as iss_pro_98
import console_f1_sensation_release as f1_sensation
import console_jetsons_release as jetsons
import console_lolo_3_release as lolo
import console_ribbit_king_release as ribbit_king
import console_sitio_release as sitio
import console_somari_release as somari


def named_archive_artifacts_valid(game, artifacts, audit, cards, published_claim):
    from console_metadata_quality import extract_supplemental_html

    if set(artifacts) != set(cards):
        return False
    today = datetime.datetime.now(datetime.timezone.utc).date()
    directory = (audit.ROOT / '.cache/console-expansion-3/supplemental/raw').resolve()
    for role, (url, _, release_date) in cards.items():
        artifact = artifacts[role]
        source_id = audit.digest(url)[:24]
        path = (directory / (source_id + '.html')).resolve()
        stamp = datetime.datetime.fromisoformat(artifact['fetchedAt'].replace('Z', '+00:00')).date()
        if (artifact.get('sourceId') != source_id or artifact.get('sourceUrl') != url or artifact.get('finalUrl') != url
                or artifact.get('extractionVersion') != 'visible-html-v2' or stamp > today
                or datetime.date.fromisoformat(release_date) > min(stamp, audit.AS_OF)
                or not path.is_relative_to(directory) or artifact.get('rawFile') != str(path.relative_to(audit.ROOT))):
            return False
        raw = path.read_bytes()
        extracted = extract_supplemental_html(raw)
        if (artifact.get('rawSha256') != hashlib.sha256(raw).hexdigest()
                or artifact.get('textSha256') != audit.digest(extracted['text'])
                or artifact.get('title') != extracted['title']
                or artifact.get('releaseClaim') != published_claim(extracted, url, role, game)):
            return False
    return True

def named_expansion_valid(game, wiki, box, hardware, proof, audit):
    import mwparserfromhell
    from console_metadata_quality import PLATFORMS, extract_supplemental_html

    title = 'Detective Pikachu'
    if (game.get('name') != title or game.get('platforms') != ['Nintendo 3DS'] or box.get('title') != title
            or box.get('platforms') != '[[Nintendo 3DS]]' or wiki.get('title') != title + ' (video game)'):
        return False
    release_field = box.get('released') or box.get('release') or ''
    template_earlier, template_expanded = mwparserfromhell.parse(release_field).filter_templates(recursive=False)
    earlier = datetime.datetime.strptime(str(template_earlier.get(2).value), '%B %d, %Y').date()
    expanded = datetime.datetime.strptime(str(template_expanded.get(2).value), '%B %d, %Y').date()
    if (release_field != "''Birth of a New Duo''" + str(template_earlier) + "''Detective Pikachu''" + str(template_expanded)
            or [str(template_earlier.name), str(template_expanded.name)] != ['Video game release'] * 2
            or [str(template_earlier.get(1).value), str(template_expanded.get(1).value)] != ['JP', 'WW']
            or any(len(template.params) != 2 for template in (template_earlier, template_expanded))
            or earlier >= expanded or expanded.year != game['year']):
        return False
    raw_intro = wiki['revisionWikitext'].split('\n==', 1)[0]
    rendered = mwparserfromhell.parse(PLATFORMS.remove_refs(raw_intro))
    for template in rendered.filter_templates():
        if str(template.name) == 'nihongo foot' and template.has('1'):
            rendered.replace(template, str(template.get('1').value))
    intro = re.sub(r'\s+', ' ', rendered.strip_code())
    relation = (f'A shorter, downloadable version of the game called Great Detective Pikachu: Birth of a New Duo was released '
                f'in Japan in {earlier:%B %Y}, while the full version was released worldwide in {expanded:%B %Y}.')
    chronology = {'earlierReleaseDate': earlier.isoformat(), 'expandedReleaseDate': expanded.isoformat(),
                  'releaseFieldSha256': audit.digest(release_field), 'narrativeQuote': relation}
    if relation not in intro or proof.get('articleChronology') != chronology:
        return False
    artifacts = proof['primaryArtifacts']
    if set(artifacts) != {'earlier', 'expanded'}:
        return False
    for role, product, product_number, expected_date in (
            ('earlier', '名探偵ピカチュウ ～新コンビ誕生～', '50010000039257', earlier),
            ('expanded', '名探偵ピカチュウ', '50010000045116', expanded)):
        artifact = artifacts[role]
        url = 'https://www.nintendo.com/jp/titles/' + product_number + '.html'
        source_id = audit.digest(url)[:24]
        root = (audit.ROOT / '.cache/console-expansion-3/supplemental/raw').resolve()
        path = (root / (source_id + '.html')).resolve()
        acquired = datetime.datetime.fromisoformat(artifact['fetchedAt'].replace('Z', '+00:00')).date()
        if (artifact.get('sourceUrl') != url or artifact.get('finalUrl') != url or artifact.get('sourceId') != source_id
                or artifact.get('extractionVersion') != 'visible-html-v2'
                or acquired > datetime.datetime.now(datetime.timezone.utc).date()
                or expected_date > min(acquired, audit.AS_OF) or not path.is_relative_to(root)
                or artifact.get('rawFile') != str(path.relative_to(audit.ROOT))):
            return False
        raw_html = path.read_bytes()
        extracted = extract_supplemental_html(raw_html)
        if (hashlib.sha256(raw_html).hexdigest() != artifact.get('rawSha256')
                or audit.digest(extracted['text']) != artifact.get('textSha256')
                or extracted['title'] != product + ' | ニンテンドー3DS | 任天堂'
                or artifact.get('title') != extracted['title'] or extracted['headings'][:1] != [product]):
            return False
        date_text = f'{expected_date.year}.{expected_date.month}.{expected_date.day}'
        download = 'ダウンロード版配信開始日：\n' + date_text
        if role == 'earlier':
            inclusion = f'※{expanded.year}年{expanded.month}月{expanded.day}日発売予定の『名探偵ピカチュウ』は、『{product}』のゲーム内容をすべて含んでいます。'
            quotes = [download, inclusion]
        else:
            quotes = ['パッケージ版発売日：\n' + date_text + '\n' + download]
        if not all('\n' + quote + '\n' in '\n' + extracted['text'] + '\n' for quote in quotes):
            return False
        if artifact.get('releaseClaim') != {'role': role, 'title': product, 'platform': 'Nintendo 3DS',
                                           'releaseDate': expected_date.isoformat(), 'quotes': quotes}:
            return False
    return (hardware.get('effectiveInitialReleaseYear') == game.get('year')
            and hardware.get('sourceInitialReleaseYear') == earlier.year
            and hardware.get('sourceHoldsBeforeChronologyReview') == ['selected-source-initial-release-year-mismatch'])


def required(game, source, audit):
    """Detect the raw later opening independently of a projected year scalar."""
    expanded = game.get('name') == 'Detective Pikachu' and game.get('platforms') == ['Nintendo 3DS']
    football = game.get('id') == iss_pro_98.GAME_ID
    canceled_region = game.get('id') == f1_sensation.GAME_ID
    jetsons_regional = game.get('id') == jetsons.GAME_ID
    lolo_campaign = game.get('id') == lolo.GAME_ID and game.get('year') == 1991
    sitio_release = game.get('id') == sitio.GAME_ID and game.get('year') == 1998
    manta_release = game.get('id') == black_manta.GAME_ID and game.get('year') == 1990
    ribbit_release = game.get('id') == ribbit_king.GAME_ID and game.get('year') == ribbit_king.YEAR
    carrot_release = game.get('id') == carrot_patch.GAME_ID and game.get('year') == carrot_patch.YEAR
    demolition_release = game.get('id') == demolition_man.GAME_ID and game.get('year') == demolition_man.YEAR
    asterix_release = game.get('id') == asterix.GAME_ID and game.get('year') == asterix.YEAR
    somari_release = game.get('id') == somari.GAME_ID and game.get('year') == somari.YEAR
    if game.get('platforms') != ['Wii U'] and not (
            expanded or football or canceled_region or jetsons_regional or lolo_campaign or sitio_release or manta_release
            or ribbit_release or carrot_release or demolition_release or asterix_release or somari_release):
        return False
    wiki = audit.frozen_article(source, game.get('externalIds', {}).get('wikidata'))
    boxes = audit.snapshot_game_boxes(wiki) if wiki else []
    if ribbit_release:
        return bool(wiki and ribbit_king.article_claim(game, wiki, boxes, audit.digest))
    if demolition_release:
        return bool(wiki and demolition_man.article_claim(game, wiki, boxes, audit.digest))
    if asterix_release:
        return len(boxes) == 1 and asterix.exact_game(game, wiki, boxes[0])
    if somari_release:
        return len(boxes) == 1 and somari.exact_game(game, wiki, boxes[0], audit.digest)
    if carrot_release:
        return len(boxes) == 1 and carrot_patch.exact_game(game, wiki, boxes[0], audit.digest)
    if football:
        return len(boxes) == 1 and iss_pro_98.exact_game(game, wiki, boxes[0])
    if canceled_region:
        return len(boxes) == 1 and f1_sensation.exact_game(game, wiki, boxes[0])
    if jetsons_regional:
        return len(boxes) == 1 and jetsons.exact_game(game, wiki, boxes[0])
    if lolo_campaign:
        return len(boxes) == 1 and lolo.exact_game(game, wiki, boxes[0])
    if sitio_release:
        return len(boxes) == 1 and sitio.exact_game(game, wiki, boxes[0], audit.digest)
    if manta_release:
        return len(boxes) == 1 and black_manta.exact_game(game, wiki, boxes[0], audit.digest)
    if expanded:
        if len(boxes) != 1 or wiki.get('title') != 'Detective Pikachu (video game)' or boxes[0].get('title') != game['name']:
            return False
        released = boxes[0].get('released') or boxes[0].get('release') or ''
        return "''Birth of a New Duo''" in released and "''Detective Pikachu''" in released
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
        raw_proofs = [item for item in ledger['evidence'] if item.get('kind') in {
            'archived-digital-first-release-chronology', 'archived-separately-titled-expansion-chronology',
            iss_pro_98.KIND, f1_sensation.KIND, jetsons.KIND, lolo.KIND, sitio.KIND, black_manta.KIND,
            ribbit_king.KIND, carrot_patch.KIND, demolition_man.KIND, asterix.KIND, somari.KIND}]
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
        if len(boxes) != (2 if proof['kind'] in {ribbit_king.KIND, demolition_man.KIND} else 1):
            return False
        box = boxes[0]
        raw, title, year = wiki['revisionWikitext'], game['name'], game['year']
        if (proof.get('sourceUrl') != wiki.get('sourceUrl')
                or proof.get('sourceRevision') != wiki.get('lastRevisionId')
                or proof.get('sourceSha256') != wiki.get('revisionWikitextSha256')):
            return False
        if proof['kind'] == 'archived-separately-titled-expansion-chronology':
            return named_expansion_valid(game, wiki, box, hardware, proof, audit)
        if proof['kind'] == somari.KIND:
            chronology = somari.article_claim(game, wiki, box, audit.digest)
            catalogue = somari.catalog_claim(proof['primaryArtifacts'], audit.ROOT, audit.AS_OF)
            return (bool(chronology and catalogue) and proof.get('releaseClaim') == catalogue
                    and proof.get('articleChronology') == chronology and hardware.get('sourceInitialReleaseYear') is None
                    and hardware.get('effectiveInitialReleaseYear') == somari.YEAR
                    and hardware.get('sourceReleaseStatus') == 'missing-release-date'
                    and hardware.get('sourceHoldsBeforeChronologyReview') == ['selected-source-release-status-unresolved'])
        if proof['kind'] == asterix.KIND:
            catalogue = asterix.catalog_claim(proof['primaryArtifacts']['manufacturerCatalog'], audit.ROOT,
                                              audit.AS_OF, audit.digest)
            return (bool(catalogue) and proof.get('releaseClaim') == catalogue
                    and proof.get('articleChronology') == asterix.article_claim(game, wiki, box, audit.digest)
                    and hardware.get('sourceInitialReleaseYear') == hardware.get('effectiveInitialReleaseYear') == asterix.YEAR
                    and hardware.get('sourceReleaseStatus') == 'unresolved-or-unreleased-date'
                    and hardware.get('sourceHoldsBeforeChronologyReview') == ['selected-source-release-status-unresolved'])
        if proof['kind'] == demolition_man.KIND:
            from console_metadata_quality import extract_supplemental_pdf
            launch = demolition_man.primary_claim(
                proof['primaryArtifacts'], audit.ROOT, audit.AS_OF, extract_supplemental_pdf, audit.digest)
            chronology = demolition_man.article_claim(game, wiki, boxes, audit.digest)
            return (bool(launch and chronology) and proof.get('articleChronology') == chronology
                    and proof.get('releaseClaim') == launch and compact['originalFields'].get('year') == 1994
                    and hardware.get('sourceInitialReleaseYear') == hardware.get('effectiveInitialReleaseYear') == demolition_man.YEAR
                    and hardware.get('sourceHoldsBeforeChronologyReview') == [])
        if proof['kind'] == ribbit_king.KIND:
            launch = ribbit_king.primary_claim(proof['primaryArtifacts'], audit.ROOT, audit.AS_OF)
            chronology = ribbit_king.article_claim(game, wiki, boxes, audit.digest)
            month_proof = [item for item in ledger['evidence'] if item.get('field') == 'releaseDate']
            return (bool(launch and chronology) and proof.get('articleChronology') == chronology
                    and proof.get('releaseClaim') == launch and compact['originalFields'].get('year') == 2000
                    and 'releaseDate' in ledger['expectedFields'] and 'releaseDate' in compact['originalFields']
                    and ledger['expectedFields']['releaseDate'] == compact['originalFields']['releaseDate']
                    and ledger['fields'].get('releaseDate') == game.get('releaseDate') == launch['releaseDate']
                    and month_proof == [{'kind': ribbit_king.KIND + '-date', 'field': 'releaseDate', 'metadataOnly': True,
                                         'sourceUrl': ribbit_king.NINTENDO, 'basis': proof['basis'],
                                         'excerpt': launch['manufacturerRow'], 'releaseDate': launch['releaseDate']}]
                    and hardware.get('sourceInitialReleaseYear') == hardware.get('effectiveInitialReleaseYear') == ribbit_king.YEAR
                    and hardware.get('sourceHoldsBeforeChronologyReview') == [])
        if proof['kind'] == iss_pro_98.KIND:
            return (proof.get('articleChronology') == iss_pro_98.article_claim(game, wiki, box, audit.digest)
                    and named_archive_artifacts_valid(game, proof['primaryArtifacts'], audit,
                                                       iss_pro_98.CARDS, iss_pro_98.published_claim)
                    and hardware.get('sourceInitialReleaseYear') == 1997 and hardware.get('effectiveInitialReleaseYear') == 1998
                    and hardware.get('sourceHoldsBeforeChronologyReview') == ['selected-source-initial-release-year-mismatch'])
        if proof['kind'] == f1_sensation.KIND:
            return (proof.get('articleChronology') == f1_sensation.article_claim(game, wiki, box, audit.digest)
                    and named_archive_artifacts_valid(game, proof['primaryArtifacts'], audit,
                                                       f1_sensation.CARDS, f1_sensation.published_claim)
                    and hardware.get('sourceInitialReleaseYear') == hardware.get('effectiveInitialReleaseYear') == 1993
                    and hardware.get('sourceReleaseStatus') == 'unresolved-or-unreleased-date'
                    and hardware.get('sourceHoldsBeforeChronologyReview') == ['selected-source-release-status-unresolved'])
        if proof['kind'] == jetsons.KIND:
            from console_metadata_quality import extract_supplemental_pdf
            records = proof['primaryArtifacts']
            return (set(records) == {'manufacturerCatalog'}
                    and proof.get('articleChronology') == jetsons.article_claim(game, wiki, box, audit.digest)
                    and jetsons.catalog_release_valid(records['manufacturerCatalog'], audit.ROOT, audit.AS_OF,
                                                       extract_supplemental_pdf, audit.digest)
                    and hardware.get('sourceHoldsBeforeChronologyReview') == []
                    and hardware.get('sourceInitialReleaseYear') == hardware.get('effectiveInitialReleaseYear') == 1992)
        if proof['kind'] == sitio.KIND:
            catalog = sitio.catalog_claim(proof['primaryArtifacts'], audit.ROOT, audit.AS_OF)
            month_proof = [item for item in ledger['evidence'] if item.get('field') == 'releaseDate']
            return (bool(catalog) and proof.get('releaseClaim') == catalog
                    and ledger['expectedFields']['year'] == 1997 and ledger['fields'].get('releaseDate') == sitio.RELEASE_MONTH
                    and 'releaseDate' in compact['originalFields']
                    and ledger['expectedFields'].get('releaseDate') == compact['originalFields']['releaseDate']
                    and month_proof == [{'kind': 'published-original-master-system-release-month', 'field': 'releaseDate',
                                         'metadataOnly': True, 'sourceUrl': sitio.SOURCES['yearMenu'], 'basis': proof['basis'],
                                         'releaseMonth': sitio.RELEASE_MONTH, 'releaseClaimSha256': audit.record_digest(catalog)}]
                    and proof.get('articleChronology') == sitio.article_claim(game, wiki, box, audit.digest)
                    and hardware.get('sourceInitialReleaseYear') == 1997 and hardware.get('effectiveInitialReleaseYear') == 1998
                    and hardware.get('sourceHoldsBeforeChronologyReview') == ['selected-source-initial-release-year-mismatch'])
        if proof['kind'] == carrot_patch.KIND:
            catalog = carrot_patch.catalog_claim(proof['primaryArtifacts'], audit.ROOT, audit.AS_OF)
            month_proof = [item for item in ledger['evidence'] if item.get('field') == 'releaseDate']
            return (bool(catalog) and proof.get('releaseClaim') == catalog
                    and proof.get('articleChronology') == carrot_patch.article_claim(game, wiki, box, audit.digest)
                    and ledger['expectedFields']['year'] == 1998
                    and ledger['fields'].get('releaseDate') == game.get('releaseDate') == carrot_patch.RELEASE_MONTH
                    and 'releaseDate' in compact['originalFields']
                    and ledger['expectedFields'].get('releaseDate') == compact['originalFields']['releaseDate']
                    and month_proof == [carrot_patch.month_evidence(proof['basis'], catalog, audit.record_digest)]
                    and hardware.get('sourceInitialReleaseYear') == hardware.get('effectiveInitialReleaseYear') == carrot_patch.YEAR
                    and hardware.get('sourceHoldsBeforeChronologyReview') == [])
        if proof['kind'] == black_manta.KIND:
            from console_metadata_quality import extract_supplemental_pdf
            from console_jetsons_release import CATALOG
            scope = black_manta.scope_claim(proof['primaryArtifacts'], audit.ROOT, audit.AS_OF, extract_supplemental_pdf, audit.digest)
            month_proof = [item for item in ledger['evidence'] if item.get('field') == 'releaseDate']
            return (bool(scope) and scope == proof.get('releaseClaim') and ledger['expectedFields']['year'] == 1989
                    and ledger['fields'].get('releaseDate') == black_manta.MONTH
                    and 'releaseDate' in compact['originalFields']
                    and ledger['expectedFields'].get('releaseDate') == compact['originalFields']['releaseDate']
                    and month_proof == [{'kind': 'licensed-black-manta-western-release-month', 'field': 'releaseDate',
                                         'metadataOnly': True, 'sourceUrl': CATALOG, 'basis': proof['basis'], 'excerpt': black_manta.ROW,
                                         'manufacturerCatalogSha256': proof['primaryArtifacts']['manufacturerCatalog']['rawSha256']}]
                    and proof.get('articleChronology') == black_manta.article_claim(game, wiki, box, audit.digest)
                    and hardware.get('sourceInitialReleaseYear') == 1989 and hardware.get('effectiveInitialReleaseYear') == 1990
                    and hardware.get('sourceHoldsBeforeChronologyReview') == ['selected-source-initial-release-year-mismatch'])
        if proof['kind'] == lolo.KIND:
            from console_metadata_quality import extract_supplemental_pdf
            return (ledger['expectedFields']['year'] == 1990
                    and proof.get('articleChronology') == lolo.article_claim(game, wiki, box, audit.digest)
                    and lolo.archives_valid(proof['primaryArtifacts'], proof['regionalCampaignScope'], audit.ROOT,
                                            audit.AS_OF, extract_supplemental_pdf, audit.digest)
                    and hardware.get('sourceInitialReleaseYear') == 1990
                    and hardware.get('effectiveInitialReleaseYear') == 1991
                    and hardware.get('sourceHoldsBeforeChronologyReview') == ['selected-source-initial-release-year-mismatch'])
        if (wiki.get('title') != title or box.get('title') != title or box.get('platforms') != '[[Wii U]]'
                or game.get('platforms') != ['Wii U']):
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
