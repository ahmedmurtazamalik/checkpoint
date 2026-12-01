"""Separate Probe's console game from Tiger's independently authored cartridge."""
import copy
from datetime import date, datetime, timezone
import hashlib
from pathlib import Path


GAME_ID = 'wikidata-Q604864'
TITLE = 'Batman & Robin'
METHOD = 'acclaim-tiger-product-separation-v1'
PLAYSTATION = ['PlayStation']
FIELD = '[[PlayStation (console)|PlayStation]], [[Game.com]]'
RELEASE_FIELD = '{{vgrelease|NA|4 August 1998|EU|21 August 1998}}'
SHIP = ('https://web.archive.org/web/20040826000744id_/http://www.acclaim.com/company/'
        'pressReleases/product/BatmanAndRobin.html')
PS_MANUAL = ('https://www.gamesdatabase.org/Media/SYSTEM/Sony_Playstation//Manual/formated/'
             'Batman_And_Robin_-_1998_-_Acclaim.pdf')
TIGER_MANUAL = 'https://messui.polygonal-moogle.com/mess/gcom_batman.pdf'
SHIP_HEADING = 'Acclaim Ships Batman* & Robin * for PlayStation®'
PS_HARDWARE = 'Developed exclusively for the Sony PlayStation®'
PS_CORE = 'the first 3-D third-person action adventure game featuring the Dark Knight.'
TIGER_CORE = 'ENEMIES MAY YOU MOVE ON IN YOUR'
ORIGINAL_SOURCE = {'sourceUrl': SHIP, 'platforms': PLAYSTATION,
                   'basis': 'Acclaim announced the exact PlayStation product and its three heroes, 3D city and detective mechanics.'}
EXCLUDED_RELEASE = {'name': TITLE, 'sourceUrl': TIGER_MANUAL, 'platforms': ['Game.com'],
                    'relationship': 'separate-adaptation',
                    'basis': ('Tiger published a distinct cartridge with two playable heroes and linear combat levels gated by '
                              'defeating enemies. Probe’s PlayStation game has three selectable heroes and time-based '
                              'detective scenarios in a 3D city.')}
MANUALS = {
    'playstation': (PS_MANUAL, [3, 7]),
    'gamecom': (TIGER_MANUAL, [4, 5, 6, 9]),
}


def acclaim_alias(canonical, observed, url, text):
    return (canonical == TITLE and observed == 'Batman And Robin' and url == SHIP
            and text.splitlines().count(SHIP_HEADING) == 1 and PS_HARDWARE in text
            and 'GLEN COVE, N.Y., August 4, 1998 -- Acclaim Entertainment, Inc.' in text)


def original_notice(page):
    return (page['title'] == 'acclaim.com > press releases > Batman And Robin'
            and acclaim_alias(TITLE, 'Batman And Robin', SHIP, page['text'])
            and 'Batman & Robin PlayStation® game' in page['text'] and PS_CORE in page['text']
            and 'Batman, Robin or Batgirl*' in page['text']
            and 'puzzle-solving detective work and edge-of-your-seat driving' in page['text'])


def distinct_play(playstation, gamecom):
    ps, tiger = playstation['pages'], gamecom['pages']
    return ('PlayStation’ game console' in ps[2]
            and 'You have three nights to unlock the puzzle that threatens Gotham City' in ps[2]
            and 'Allows you to view the clues you have collected so far. You may analyze, combine, enhance or zoom in on' in ps[6]
            and 'AT THE MAIN BATMAN & ROBIN SCREEN' in tiger[3]
            and 'ROBIN CARTRIDGE INTO CARTRIDGE SLOT I. TURN ON GAME.COM.' in tiger[3]
            and 'YOU CAN PLAY AS EITHER BATMAN OR ROBIN!' in tiger[4]
            and 'EACH LEVEL OF THE GAME IS BROKEN' in tiger[5] and 'FEATED A CERTAIN NUMBER OF' in tiger[5]
            and TIGER_CORE in tiger[5] and 'TIGER ELECTRONICS REPAIR CENTER' in tiger[8])


def proved_release(game, data, box, proof, *, root, extract, digest):
    from console_manual_ocr import extract_manual_ocr

    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 1998
            or game.get('platforms') != PLAYSTATION or data.get('title') != 'Batman & Robin (video game)'
            or box.get('title') != TITLE or box.get('platforms') != FIELD or box.get('released') != RELEASE_FIELD
            or digest(data.get('revisionWikitext', '')) != data.get('revisionWikitextSha256')
            or proof.get('kind') != 'original-product-scope-review' or proof.get('sourceMethod') != METHOD
            or proof.get('field') != 'platforms' or proof.get('metadataOnly') is not True or not proof.get('basis')
            or proof.get('sourceUrl') != data.get('sourceUrl') or proof.get('sourceRevision') != data.get('lastRevisionId')
            or proof.get('sourceSha256') != data.get('revisionWikitextSha256')
            or proof.get('platformFieldSha256') != digest(FIELD) or proof.get('releaseFieldSha256') != digest(RELEASE_FIELD)
            or proof.get('platforms') != PLAYSTATION):
        return False
    if proof.get('originalSources') != [ORIGINAL_SOURCE] or proof.get('excludedReleases') != [EXCLUDED_RELEASE]:
        return False
    artifacts = proof.get('primaryArtifacts') or {}
    if not isinstance(artifacts, dict) or set(artifacts) != {'acclaim', *MANUALS}:
        return False
    cache = Path('.cache/console-expansion-3/supplemental/raw')
    verified = {}
    try:
        for role, (url, pages) in {'acclaim': (SHIP, None), **MANUALS}.items():
            artifact = artifacts[role]
            source_id, sha = digest(url)[:24], artifact['rawSha256']
            relative = cache / (source_id + '-' + sha[:12] + ('.pdf' if pages else '.html'))
            path = (root / relative).resolve()
            fetched = datetime.fromisoformat(artifact['fetchedAt']).date()
            if (artifact['sourceId'] != source_id or artifact['sourceUrl'] != url or artifact['finalUrl'] != url
                    or artifact['rawFile'] != relative.as_posix() or not path.is_relative_to((root / cache).resolve())
                    or not date(1998, 8, 4) <= fetched <= datetime.now(timezone.utc).date()
                    or artifact['extractionVersion'] != ('pdf-ocr-v1' if pages else 'visible-html-v2')):
                return False
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != sha:
                return False
            page = extract_manual_ocr(raw, pages) if pages else extract(raw)
            if (page['title'] != artifact['title'] or digest(page['text']) != artifact['textSha256']
                    or (pages and (artifact['ocr'] != page['ocr']
                                   or artifact.get('extractionToolVersion') != page['toolVersion']))):
                return False
            verified[role] = page
        return original_notice(verified['acclaim']) and distinct_play(verified['playstation'], verified['gamecom'])
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError):
        return False


def supporting_proof(game, data, box, hardware, maintained, *, root, extract, digest):
    if (not maintained or maintained.get('value') != PLAYSTATION
            or hardware.get('sourceFieldError') != 'unknown-platform-token:Game.com'
            or hardware.get('sourceConsolePlatforms') != PLAYSTATION
            or hardware.get('sourceNonConsolePlatforms') != []):
        return None
    evidence = [proof for proof in maintained['evidence'] if proof.get('sourceMethod') == METHOD]
    if len(evidence) == 1 and proved_release(game, data, box, evidence[0], root=root, extract=extract, digest=digest):
        return {**copy.deepcopy(evidence[0]), 'effectivePlatforms': PLAYSTATION, 'excludedSourcePlatforms': ['Game.com'],
                'metadataOnlyIdentitySources': [],
                'definition': 'Acclaim’s actual PlayStation product and Tiger’s separately authored same-title Game.com cartridge.'}
    return None
