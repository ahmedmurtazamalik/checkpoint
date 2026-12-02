"""A dated digital launch and later complete retail package of one exact game.

This metadata-only contract retains the selected retail infobox and opening
claim. It cannot select another title, supply gameplay, or change hardware.
"""
import copy
import datetime as dt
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

DIGITAL_FIRST = 'archived-digital-first-release-chronology'
NAMED_EXPANSION = 'archived-separately-titled-expansion-chronology'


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


def expanded_article_claim(game, data, box, platforms):
    import mwparserfromhell
    title = 'Detective Pikachu'
    raw = data['revisionWikitext']
    if (game.get('name') != title or game.get('platforms') != ['Nintendo 3DS']
            or data.get('title') != title + ' (video game)' or data.get('qualityProductSelection') != 'exact-product-title'
            or box.get('title') != title or box.get('platforms') != '[[Nintendo 3DS]]'
            or sha(raw) != data.get('revisionWikitextSha256')):
        raise ValueError('Named expansion chronology requires the selected exact 3DS game')
    release_field = box.get('released') or box.get('release') or ''
    entries = re.fullmatch(
        r"''Birth of a New Duo''\{\{Video game release\|JP\|([^{}]+)\}\}"
        r"''Detective Pikachu''\{\{Video game release\|WW\|([^{}]+)\}\}", release_field)
    if not entries:
        raise ValueError('The release field must retain two separate named products')
    earlier, expanded = [dt.datetime.strptime(value, '%B %d, %Y').date() for value in entries.groups()]
    intro_source = platforms.remove_refs(raw.split('\n==', 1)[0])
    intro_source = re.sub(r'\{\{nihongo foot\|([^{}|]+)\|[^{}|]+\|[^{}|]+\}\}', r'\1', intro_source)
    intro = ' '.join(mwparserfromhell.parse(intro_source).strip_code().split())
    relation = ('A shorter, downloadable version of the game called Great Detective Pikachu: Birth of a New Duo was '
                f'released in Japan in {earlier:%B %Y}, while the full version was released worldwide in {expanded:%B %Y}.')
    if expanded.year != game['year'] or earlier >= expanded or relation not in intro:
        raise ValueError('Selected product chronology does not match its pinned release narrative')
    return {'earlierReleaseDate': earlier.isoformat(), 'expandedReleaseDate': expanded.isoformat(),
            'releaseFieldSha256': sha(release_field), 'narrativeQuote': relation}


def expanded_official_claim(extracted, url, role, game):
    parts = urlsplit(url)
    if (game.get('name') != 'Detective Pikachu' or parts.hostname != 'www.nintendo.com'
            or parts.scheme != 'https' or parts.query or parts.fragment):
        raise ValueError('Exact Nintendo product required')
    title = '名探偵ピカチュウ'
    text = extracted['text']
    date = r'(\d{4}\.\d{1,2}\.\d{1,2})'
    download = r'ダウンロード版配信開始日：\n' + date
    relation = ''
    if role == 'earlier' and parts.path == '/jp/titles/50010000039257.html':
        title += ' ～新コンビ誕生～'
        release = re.search(r'(?m)^' + download + r'$', text)
        relation = '※2018年3月23日発売予定の『名探偵ピカチュウ』は、『名探偵ピカチュウ ～新コンビ誕生～』のゲーム内容をすべて含んでいます。'
        if relation not in text:
            raise ValueError('Exact inclusion of the earlier named product is missing')
    elif role == 'expanded' and parts.path == '/jp/titles/50010000045116.html':
        release = re.search(r'(?m)^パッケージ版発売日：\n' + date + '\n' + download + r'$', text)
        if release and release[1] != release[2]:
            raise ValueError('Expanded product card does not establish one launch date')
    else:
        raise ValueError('Unrecognized named release product card')
    if (not release or not extracted['headings'] or extracted['headings'][0] != title
            or extracted['title'] != title + ' | ニンテンドー3DS | 任天堂'):
        raise ValueError('Named release product card identity mismatch')
    release_date = dt.datetime.strptime(release[1], '%Y.%m.%d').date().isoformat()
    return {'role': role, 'title': title, 'platform': 'Nintendo 3DS',
            'releaseDate': release_date, 'quotes': [release[0], *([relation] if relation else [])]}


def replay(game, data, box, maintained, *, root, cutoff, extract, platforms, extract_pdf=None):
    if not maintained or maintained.get('value') != game.get('year'):
        return None
    for proof in maintained.get('evidence', []):
        try:
            kind = proof.get('kind')
            if (kind not in {DIGITAL_FIRST, NAMED_EXPANSION, iss_pro_98.KIND, f1_sensation.KIND, jetsons.KIND, lolo.KIND,
                             sitio.KIND, black_manta.KIND, ribbit_king.KIND, carrot_patch.KIND,
                             demolition_man.KIND, asterix.KIND, somari.KIND}
                    or proof.get('field') != 'year'
                    or proof.get('metadataOnly') is not True or not proof.get('basis')
                    or proof.get('sourceUrl') != data['sourceUrl'] or proof.get('sourceRevision') != data['lastRevisionId']
                    or proof.get('sourceSha256') != data['revisionWikitextSha256']):
                continue
            if kind == asterix.KIND:
                catalogue = asterix.catalog_claim(proof['primaryArtifacts']['manufacturerCatalog'], root, cutoff, sha)
                if (catalogue and proof.get('releaseClaim') == catalogue
                        and proof.get('articleChronology') == asterix.article_claim(game, data, box, sha)):
                    return copy.deepcopy(proof)
                continue
            if kind == somari.KIND:
                chronology = somari.article_claim(game, data, box, sha)
                catalogue = somari.catalog_claim(proof['primaryArtifacts'], root, cutoff)
                if (chronology and catalogue and proof.get('articleChronology') == chronology
                        and proof.get('releaseClaim') == catalogue):
                    return copy.deepcopy(proof)
                continue
            if kind == demolition_man.KIND:
                boxes = platforms.infoboxes(platforms.remove_refs(data['revisionWikitext']))
                chronology = demolition_man.article_claim(game, data, boxes, sha)
                launch = demolition_man.primary_claim(proof['primaryArtifacts'], root, cutoff, extract_pdf, sha) if extract_pdf else None
                if (chronology and launch and box == boxes[0]
                        and proof.get('articleChronology') == chronology and proof.get('releaseClaim') == launch):
                    return copy.deepcopy(proof)
                continue
            if kind == ribbit_king.KIND:
                boxes = platforms.infoboxes(platforms.remove_refs(data['revisionWikitext']))
                chronology = ribbit_king.article_claim(game, data, boxes, sha)
                launch = ribbit_king.primary_claim(proof['primaryArtifacts'], root, cutoff)
                if (chronology and launch and box == boxes[0]
                        and game.get('releaseDate') == launch['releaseDate']
                        and proof.get('articleChronology') == chronology and proof.get('releaseClaim') == launch):
                    return copy.deepcopy(proof)
                continue
            if kind == sitio.KIND:
                catalog = sitio.catalog_claim(proof['primaryArtifacts'], root, cutoff)
                if (catalog and proof.get('releaseClaim') == catalog
                        and proof.get('articleChronology') == sitio.article_claim(game, data, box, sha)):
                    return copy.deepcopy(proof)
                continue
            if kind == carrot_patch.KIND:
                catalog = carrot_patch.catalog_claim(proof['primaryArtifacts'], root, cutoff)
                if (catalog and proof.get('releaseClaim') == catalog
                        and proof.get('articleChronology') == carrot_patch.article_claim(game, data, box, sha)):
                    return copy.deepcopy(proof)
                continue
            if kind == black_manta.KIND:
                scope = black_manta.scope_claim(proof['primaryArtifacts'], root, cutoff, extract_pdf, sha) if extract_pdf else None
                if (scope and scope == proof.get('releaseClaim')
                        and proof.get('articleChronology') == black_manta.article_claim(game, data, box, sha)):
                    return copy.deepcopy(proof)
                continue
            if kind == lolo.KIND:
                if (extract_pdf and proof.get('articleChronology') == lolo.article_claim(game, data, box, sha)
                        and lolo.archives_valid(proof['primaryArtifacts'], proof['regionalCampaignScope'],
                                               root, cutoff, extract_pdf, sha)):
                    return copy.deepcopy(proof)
                continue
            if kind == jetsons.KIND:
                artifacts = proof.get('primaryArtifacts', {})
                if (extract_pdf and proof.get('articleChronology') == jetsons.article_claim(game, data, box, sha)
                        and set(artifacts) == {'manufacturerCatalog'}
                        and jetsons.catalog_release_valid(artifacts['manufacturerCatalog'], root, cutoff, extract_pdf, sha)):
                    return copy.deepcopy(proof)
                continue
            if kind == iss_pro_98.KIND:
                chronology = iss_pro_98.article_claim(game, data, box, sha)
                expected_dates = {role: card[2] for role, card in iss_pro_98.CARDS.items()}
                claim_reader = iss_pro_98.published_claim
            elif kind == f1_sensation.KIND:
                chronology = f1_sensation.article_claim(game, data, box, sha)
                expected_dates = {role: card[2] for role, card in f1_sensation.CARDS.items()}
                claim_reader = f1_sensation.published_claim
            elif kind == NAMED_EXPANSION:
                chronology = expanded_article_claim(game, data, box, platforms)
                expected_dates = {'earlier': chronology['earlierReleaseDate'], 'expanded': chronology['expandedReleaseDate']}
                claim_reader = expanded_official_claim
            else:
                chronology = article_claim(game, data, box, platforms)
                expected_dates = dict.fromkeys(('product', 'launch'), chronology['digitalReleaseDates'][1])
                claim_reader = official_claim
            if proof.get('articleChronology') != chronology or set(proof.get('primaryArtifacts', {})) != set(expected_dates):
                continue
            for role, artifact in proof['primaryArtifacts'].items():
                url = artifact['sourceUrl']; parts = urlsplit(url)
                source_id = sha(url)[:24]
                acquired = dt.datetime.fromisoformat(artifact['fetchedAt'].replace('Z', '+00:00')).date()
                # Newly gathered edition evidence keeps its acquisition date.
                # The legacy cutoff still determines when a release can count.
                acquisition_limit = dt.datetime.now(dt.timezone.utc).date() if kind != DIGITAL_FIRST else cutoff
                if (parts.username or parts.password or parts.port is not None or acquired > acquisition_limit
                        or artifact.get('sourceId') != source_id or artifact.get('finalUrl') != url
                        or artifact.get('extractionVersion') != 'visible-html-v2'
                        or artifact.get('rawFile') != '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'):
                    raise ValueError('Invalid primary chronology archive identity')
                path = (root / artifact['rawFile']).resolve()
                if not path.is_relative_to((root / '.cache/console-expansion-3/supplemental/raw').resolve()):
                    raise ValueError('Archive outside retained source directory')
                raw = path.read_bytes(); extracted = extract(raw)
                claim = claim_reader(extracted, url, role, game)
                released = dt.date.fromisoformat(claim['releaseDate'])
                if (sha(raw) != artifact.get('rawSha256') or sha(extracted['text']) != artifact.get('textSha256')
                        or extracted['title'] != artifact.get('title') or artifact.get('releaseClaim') != claim
                        or released > acquired or released > cutoff or claim['releaseDate'] != expected_dates[role]):
                    raise ValueError('Changed, future or unrelated primary launch')
            return copy.deepcopy(proof)
        except (ValueError, KeyError, TypeError, OSError, AttributeError):
            continue
    return None
