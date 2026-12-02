"""Validate the original NES X-Men publisher and clear the unsupported studio."""

import re

from console_reclassified_profiles import ARCHIVE, sha


GAME_ID = 'wikidata-Q3989775'
TITLE = 'The Uncanny X-Men'
KIND = 'uncanny-x-men-original-nes-company-roles-v1'
PUBLISHER = 'LJN'
RELEASE_MONTH = '1989-12'
CATALOG_URL = 'https://web.archive.org/web/20140611225644id_/http://www.nintendo.com/consumer/downloads/nes_games.pdf'
CATALOG_SHA256 = 'aef66a5bd22c09cf775f28017d562b37e1238ddc94dfb8023e01c332b075ca9d'
MANUAL_URL = 'https://www.digitpress.com/library/manuals/nes/Uncanny%20X-Men.pdf'
MANUAL_SHA256 = '989fa1cf91d8fbab9a5ac162355462e2812cf5ebff92f26cbe7aee7e050b4fec'
CATALOG_ROW = "Marvel's X-Men LJN December 1989"
MANUAL_NOTICE = 'TM & © 1988 LJN Toys, Ltd.'


def artifact_path(url, fingerprint):
    return ARCHIVE / (sha(url)[:24] + '-' + fingerprint[:12] + '.pdf')


def original_document(root, proof, url, fingerprint):
    relative = artifact_path(url, fingerprint)
    path = (root / relative).resolve()
    if (proof.get('url') != url or proof.get('rawSha256') != fingerprint or proof.get('path') != relative.as_posix()
            or not path.is_relative_to((root / ARCHIVE).resolve())):
        raise ValueError('Wrong source document for the original NES X-Men release')
    raw = path.read_bytes()
    if sha(raw) != fingerprint:
        raise ValueError('Original NES X-Men source bytes changed')
    return raw


def cleared_developer(game, before, entry, root):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 1989
            or game.get('platforms') != ['NES'] or before != PUBLISHER
            or entry['fields'].get('publisher') != PUBLISHER or entry['fields'].get('releaseDate') != RELEASE_MONTH):
        return False
    proofs = [item for item in entry['evidence'] if item.get('kind') == KIND and item.get('field') == 'developer']
    if len(proofs) != 1:
        return False
    proof = proofs[0]
    if (proof.get('sourceUrl') != CATALOG_URL or proof.get('sourceValues') != [PUBLISHER]
            or proof.get('sourceRole') != 'publisher' or proof.get('developerStatus') != 'uncredited-in-reviewed-documents'
            or proof.get('catalogQuote') != CATALOG_ROW or proof.get('manualNotice') != MANUAL_NOTICE):
        return False
    try:
        from console_metadata_quality import extract_supplemental_pdf

        catalog = original_document(root, proof['catalog'], CATALOG_URL, CATALOG_SHA256)
        original_document(root, proof['manual'], MANUAL_URL, MANUAL_SHA256)
        catalog_rows = extract_supplemental_pdf(catalog)['pages'][7].splitlines()
        return any(re.sub(r'\s+', ' ', row).strip() == CATALOG_ROW for row in catalog_rows)
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError):
        return False
