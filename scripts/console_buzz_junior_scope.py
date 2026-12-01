"""Replay the original PS2 Buzz! Junior releases and their smaller spin-offs."""

import copy
import json

from console_reclassified_profiles import archived_text


METHOD = 'buzz-junior-original-and-subset-scope-v1'
PS2 = ['PlayStation 2']
PS3 = 'PlayStation 3'
JUNGLE = 'wikidata-Q1018339'
MONSTER = 'wikidata-Q1018338'
MONSTER_REVIEW = 'https://www.boggy.dk/gamepad/anmeldelse.php?id=3867&platform=3'
MONSTER_REVIEW_TITLE = 'Gamepad.dk-> PlayStation 2 -> Anmeldelse -> Buzz! Junior: Monster Rumble'
PRODUCTS = {
    JUNGLE: ('Buzz! Junior: Jungle Party', 2006, [*PS2, PS3, 'PSP'],
             '{{ubl|[[PlayStation 2]]|[[PlayStation 3]] <small>(PSN)</small>|[[PlayStation Portable]]}}',
             ['Magenta Software', 'FreeStyleGames']),
    MONSTER: ('Buzz! Junior: Monster Rumble', 2007, [*PS2, PS3],
              '{{ubl|[[PlayStation 2]]|[[PlayStation 3]] <small>(PSN)</small>}}',
              ['FreeStyleGames', 'Magenta Software']),
}
PAGES = {
    JUNGLE: {
        'launch': 'https://www.onpsx.de/news/im-dschungel-tanzen-die-affen-mit-buzz-junior-jungle-party/',
        'credits': 'https://worthplaying.com/event/Sony_Gamers_Day/Sony_Gamers_Day_2007/66436-buzz-junior-jungle-party-ps2-features-screens/',
        'ps3': 'https://blog.playstation.com/?p=7542',
        'psp': 'https://vandal.elespanol.com/analisis/psp/jungle-party/13082',
    },
    MONSTER: {
        'launch': 'https://www.computinghistory.org.uk/pages/cache/FULL-35787.htm',
        'credits': 'https://www.icstatic.com/Games/Buzz/',
        'ps3': 'https://blog.playstation.com/2009/10/15/playstation-store-update-107/',
    },
}


def original_review_hardware(url, title_quote, platform_quote, platform):
    if platform != PS2[0]:
        return False
    return (url, title_quote, platform_quote) in {
        (MONSTER_REVIEW, MONSTER_REVIEW_TITLE, PS2[0]),
        (PAGES[JUNGLE]['launch'], 'BUZZ! Junior: Jungle Party', 'exklusiv für PlayStation 2 erhältlich'),
    }


def release_claim(identity, texts):
    title, year, _, _, developers = PRODUCTS[identity]
    launch, credits, ps3 = (texts[role] for role in ('launch', 'credits', 'ps3'))
    if identity == JUNGLE:
        if ('ab sofort exklusiv für PlayStation 2 erhältlich' not in launch
                or 'bis zu 40 wilde und verrückte Mini-Spiele' not in launch
                or '27. Oktober 2006' not in launch
                or 'Developed by Magenta Software Ltd & FreeStyle Games Ltd, Buzz Jr. Jungle Party' not in credits
                or 'BUZZ! Jr.: Jungle Party. A bundle of five' not in ps3
                or '15 minijuegos en total' not in texts['psp']
                or 'Locura en la Jungla' not in texts['psp']
                or 'llega sorprendentemente a PSP' not in texts['psp']):
            return None
        subsets = [{'name': title, 'platforms': [PS3], 'minigames': 5},
                   {'name': 'Jungle Party', 'platforms': ['PSP'], 'minigames': 15}]
        count = 40
    else:
        if ('Buzz! Junior: Monster Rumble was released on 2 November 2007 in Europe.' not in launch
                or 'Sony Playstation 2' not in launch or 'SCES 54625' not in launch
                or 'nineteen of the twenty-five mini-games' not in launch
                or 'Buzz! Junior: Monster Rumble and Buzz! Junior: Robo Jam' not in credits
                or 'were both co-developed by FreeStyleGames and Magenta Software' not in credits
                or 'November 2007' not in credits or 'PS2' not in credits.splitlines()
                or 'BUZZ! Junior: Monster Rally' not in ps3 or 'Now for the PlayStation 3 system' not in ps3
                or 'through 5 mini-games from the original PS2 game' not in ps3):
            return None
        subsets = [{'name': 'Buzz! Junior: Monster Rally', 'platforms': [PS3], 'minigames': 5}]
        count = 25
    return {'name': title, 'year': year, 'console': PS2[0], 'publisher': 'Sony Computer Entertainment',
            'originalDevelopers': developers, 'originalEuropeanMinigames': count, 'separateSubsets': subsets}


def supporting_proof(game, data, box, hardware, maintained, *, root, digest):
    identity = game['id']
    title, year, previous, platform_field, _ = PRODUCTS[identity]
    if (game.get('name') != title or data.get('title') != title or box.get('title') != title
            or game.get('year') != year or game.get('platforms') != PS2
            or (game.get('consoleMetadataReview') or {}).get('originalFields', {}).get('platforms') != previous
            or box.get('platforms') != platform_field or hardware.get('sourceConsolePlatforms') != previous
            or hardware.get('sourceNonConsolePlatforms') or hardware.get('sourceFieldError')
            or hardware.get('sourceUnknownPlatforms') or not maintained or maintained.get('value') != PS2):
        return None
    proofs = [proof for proof in maintained['evidence'] if proof.get('sourceMethod') == METHOD]
    if len(proofs) != 1:
        return None
    proof = proofs[0]
    if (proof.get('kind') != 'original-product-scope-review' or proof.get('field') != 'platforms'
            or proof.get('metadataOnly') is not True or not proof.get('basis')
            or proof.get('sourceUrl') != data.get('sourceUrl') or proof.get('sourceRevision') != data.get('lastRevisionId')
            or proof.get('sourceSha256') != data.get('revisionWikitextSha256')
            or proof.get('platformFieldSha256') != digest(platform_field)
            or proof.get('releaseFieldSha256') != digest(box.get('released', '')) or proof.get('platforms') != PS2):
        return None
    try:
        artifacts = proof['primaryArtifacts']
        urls = PAGES[identity]
        if set(artifacts) != set(urls) or any(item['format'] != 'html' for item in artifacts.values()):
            return None
        claim = release_claim(identity, {role: archived_text(artifacts[role], url, root) for role, url in urls.items()})
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    if not claim or proof.get('releaseClaim') != claim:
        return None
    return {**copy.deepcopy(proof), 'effectivePlatforms': PS2, 'excludedSourcePlatforms': previous[1:],
            'metadataOnlyIdentitySources': [], 'definition': 'Original PS2 product followed by reduced standalone subsets.'}


def scope_digest(scope, digest):
    return digest(json.dumps(scope['releaseClaim'], sort_keys=True, ensure_ascii=False, separators=(',', ':')))


def developer_scope(game, data, field, raw, values, maintained, hardware, digest):
    scope = hardware.get('originalProductScopeReview') or {}
    if (game['id'] not in PRODUCTS or field != 'developer' or scope.get('sourceMethod') != METHOD
            or hardware.get('holds') or '(PS3)' not in raw or '[[Cohort Studios]]' not in raw):
        return None
    companies = scope['releaseClaim']['originalDevelopers']
    if not maintained or maintained.get('value') != ', '.join(companies):
        return None
    proofs = [proof for proof in maintained['evidence'] if proof.get('sourceMethod') == METHOD]
    if len(proofs) != 1:
        return None
    proof = proofs[0]
    if (proof.get('kind') != 'original-product-company-scope-review' or proof.get('metadataOnly') is not True
            or proof.get('sourceUrl') != data.get('sourceUrl') or proof.get('sourceRevision') != data.get('lastRevisionId')
            or proof.get('sourceSha256') != data.get('revisionWikitextSha256')
            or proof.get('fieldSha256') != digest(raw) or proof.get('sourceValues') != values
            or proof.get('retainedValues') != companies or proof.get('excludedCredit') != 'Cohort Studios (PS3)'
            or proof.get('originalProductScopeSha256') != scope_digest(scope, digest)):
        return None
    return companies, [copy.deepcopy(proof)]
