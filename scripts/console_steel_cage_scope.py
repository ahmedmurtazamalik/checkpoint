"""Replay original WWF cartridge releases and later WWE dedicated editions."""
import json

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q2015463'
TITLE = 'WWF WrestleMania: Steel Cage Challenge'
METHOD = 'steel-cage-challenge-original-cartridges-v1'
COMPANY_KIND = 'archived-steel-cage-original-edition-company'
PLATFORMS = ['NES', 'Sega Master System', 'Game Gear']
RAW_HARDWARE = '{{ubl|[[Nintendo Entertainment System]]|[[Master System]]|[[Game Gear]]|[[TV game]]}}'
RAW_RELEASE = ("'''NES:''' {{vgrelease|EU|1992|NA|September 1992}} '''Game Gear:''' {{vgrelease|NA|1993|EU|June 1993}} "
               "'''Master System:''' {{vgrelease|EU|July 1993}} '''TV game:''' {{vgrelease|NA|2018}}")
COMPANIES = {'developer': ['Sculptured Software (NES)', 'Teeny Weeny Games (Sega Master System, Game Gear)'],
             'publisher': ['Acclaim Entertainment']}
RAW_COMPANIES = {
    'developer': '[[Sculptured Software]] {{small|(NES)}}<br>[[Teeny Weeny Games]] {{small|(Game Gear/SMS)}}',
    'publisher': ('[[Acclaim Entertainment]]{{efn|Released under the [[LJN]] brand name on the NES, '
                  'and the [[Flying Edge]] brand name on Sega consoles.}}<br>MSI Entertainment {{small|([[TV game]])}}'),
}
NES_MANUAL = 'https://www.nesfiles.com/NES/WrestleMania_Steel_Cage_Challenge/WrestleMania_Steel_Cage_Challenge.pdf'
MASTER_REVIEW = 'https://archive.org/download/sega-force-18/Sega%20Force%20%2318_text.pdf'
GAME_GEAR_REVIEW = 'https://www.smspower.org/Reviews/WWFWrestleManiaSteelCageChallenge-GG-SegaMasterForce'
NES_CREDIT = 'https://www.mobygames.com/game/30355/wwf-wrestlemania-steel-cage-challenge/credits/nes/?autoplatform=true'
SEGA_CREDIT = 'https://www.mobygames.com/game/36993/wwf-wrestlemania-steel-cage-challenge/'
MASTER_IDENTITY = 'https://www.smspower.org/Games/WWFWrestleManiaSteelCageChallenge-SMS'
MSI_RELEASE = 'https://gamefaqs.gamespot.com/dedicated/330910-wwe-wrestlemania-steel-cage-challenge/data'
REISSUE_COMPARISON = 'https://tcrf.tiago.zip/wiki/WWE_WrestleMania-3a_Steel_Cage_Challenge'
MINI_RELEASE = 'https://www.basicfun.com/product/arcade-classics-wwe-handheld-arcade-game/'
NES_TITLE = 'WWF WrestleMania Steel Cage Challenge'
MASTER_TITLE = 'WWF Steel Cage Challenge'
NES_HARDWARE = ('WWF Wrestle Mania Steel Cage Challenge Game Pak as\n'
                'described in your NINTENDO ENTERTAINMENT SYSTEM® manual.')
GEAR_HARDWARE = 'At last, Game Gear owners can take part in bodyslammin’'
SOURCES = {'nesManual': (NES_MANUAL, 'pdf'), 'masterReview': (MASTER_REVIEW, 'pdf'),
           'gameGearReview': (GAME_GEAR_REVIEW, 'html'), 'nesCredits': (NES_CREDIT, 'openai-web'),
           'segaCredits': (SEGA_CREDIT, 'openai-web'), 'masterCredits': (MASTER_IDENTITY, 'openai-web'),
           'msiRetail': (MSI_RELEASE, 'openai-web'), 'reissueComparison': (REISSUE_COMPARISON, 'openai-web'),
           'basicFun': (MINI_RELEASE, 'html')}
ORIGINALS = [
    {'sourceUrl': NES_MANUAL, 'platforms': ['NES'], 'basis': 'The original LJN Game Pak instruction booklet.'},
    {'sourceUrl': MASTER_REVIEW, 'platforms': ['Sega Master System'],
     'basis': 'The original June 1993 Sega Force review explicitly plays the Master System cartridge.'},
    {'sourceUrl': GAME_GEAR_REVIEW, 'platforms': ['Game Gear'],
     'basis': 'The original Sega Master Force review identifies and plays the handheld cartridge.'},
]
REISSUES = [
    {'name': 'WWE WrestleMania: Steel Cage Challenge', 'platforms': ['MSI Plug & Play TV Game'],
     'relationship': 'separate-dedicated-device-edition', 'sourceUrl': REISSUE_COMPARISON,
     'basis': 'The 2018 MSI standalone edition changes the branding and roster and disables the NES two-player match modes.'},
    {'name': 'WWE WrestleMania: Steel Cage Challenge Mini Arcade', 'platforms': ['Basic Fun Mini Arcade'],
     'relationship': 'separate-dedicated-device-edition', 'sourceUrl': MINI_RELEASE,
     'basis': 'Basic Fun identifies its own handheld device, based on the edited MSI edition and carrying another roster change.'},
]


def reviewed_title(canonical, observed, url, text):
    return ((canonical, observed, url) == (TITLE, MASTER_TITLE, MASTER_REVIEW)
            and 'arrived on the Master System. WWF Steel Cage.' in text
            and 'The first wrestler to climb to the top of the' in text)


def hardware_quote(quote, platform, title, url):
    return (quote, platform, title, url) in {
        (NES_HARDWARE, 'NES', TITLE, NES_MANUAL),
        (GEAR_HARDWARE, 'Game Gear', TITLE, GAME_GEAR_REVIEW),
    }


def content_claim(artifacts, root):
    if set(artifacts) != SOURCES.keys() or any(artifacts[role]['format'] != fmt for role, (_, fmt) in SOURCES.items()):
        return None
    text = {role: archived_text(artifacts[role], url, root) for role, (url, _) in SOURCES.items()}
    required = {
        'nesManual': [NES_HARDWARE, 'LJN LIMITED WARRANTY', 'To win a cage match, you must'],
        'masterReview': ['arrived on the Master System. WWF Steel Cage.',
                         'The first wrestler to climb to the top of the'],
        'gameGearReview': ['WWF WrestleMania Steel Cage Challenge - review by Sega Master Force magazine',
                           GEAR_HARDWARE, "wrestler to climb to the cage's top wins"],
        'nesCredits': ['## NES credits (1992)', 'Developed By | Sculptured Software for LJN Ltd.'],
        'segaCredits': ['* 1993 (Game Gear)', '* 1993 (SEGA Master System)', '* Teeny Weeny Games, Ltd.', '* Flying Edge, Inc.'],
        'masterCredits': ['Developed by: | Teeny Weeny Games, Krisalis (Audio)', 'Published by: | Flying Edge',
                          'Platform: | Master System', 'Released: | 1993'],
        'msiRetail': ['US | MSI Entertainment | | 840172056487 | 2018 |',
                      'The 2018 plug-and-play unit is based on the NES game'],
        'reissueComparison': ['As well as the changes from the original NES cartridge',
                              'were replaced with The Ultimate Warrior and Razor Ramon respectively.',
                              'Two-player mode is disabled', '2018 (MSI Entertainment), 2025 (Basic Fun)',
                              'This is based on the second MSI release',
                              "Randy Savage's slot is overwritten with the original data for Hulk Hogan"],
        'basicFun': ['WWE WrestleMania: Steel Cage Challenge mini arcade game', 'Includes 3 “AA” batteries.'],
    }
    if any(fragment not in text[role] for role, fragments in required.items() for fragment in fragments):
        return None
    return {'originalCartridges': PLATFORMS, 'msiProductCode': '840172056487', 'msiYear': 2018, 'basicFunYear': 2025,
            'sameNESCore': True, 'removedNESModes': ['Two-player matches'], 'rosterSubstitutions': True,
            'originalLabels': {'NES': 'LJN', 'Sega Master System': 'Flying Edge', 'Game Gear': 'Flying Edge'}}


def fingerprint(scope, digest):
    keys = ('platformFieldSha256', 'releaseFieldSha256', 'productClaim', 'primaryArtifacts')
    return digest(json.dumps({key: scope[key] for key in keys}, sort_keys=True, ensure_ascii=False, separators=(',', ':')))


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    try:
        original = game['consoleMetadataReview']['originalFields']
        if (game['id'] != GAME_ID or game['name'] != TITLE or article['title'] != TITLE or game['year'] != 1992
                or game['platforms'] != PLATFORMS or original['platforms'] != PLATFORMS or maintained['value'] != PLATFORMS
                or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE
                or any(box[field] != value for field, value in RAW_COMPANIES.items())
                or hardware['sourceConsolePlatforms'] != PLATFORMS or hardware['sourceNonConsolePlatforms']
                or hardware['sourceUnknownPlatforms'] or hardware['sourceFieldError'] != 'unknown-platform-token:TV game'):
            return None
        proof, = (item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD)
        if (proof['kind'] != 'original-product-scope-review' or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or not proof['basis'] or proof['sourceUrl'] != article['sourceUrl']
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['platformFieldSha256'] != digest(RAW_HARDWARE) or proof['releaseFieldSha256'] != digest(RAW_RELEASE)
                or proof['platforms'] != PLATFORMS or proof['originalSources'] != ORIGINALS or proof['excludedReleases'] != REISSUES):
            return None
        claim = content_claim(proof['primaryArtifacts'], root)
        if not claim or claim != proof['productClaim']:
            return None
        return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['TV game'],
                'metadataOnlyIdentitySources': [], 'definition': 'Original LJN and Flying Edge cartridges, with the edited dedicated WWE editions documented separately.'}
    except (KeyError, TypeError, ValueError, AttributeError, OSError):
        return None


def company_scope(game, article, box, field, maintained, hardware, digest):
    scope = hardware.get('originalProductScopeReview') or {}
    if (game.get('id') != GAME_ID or field not in COMPANIES or box.get(field) != RAW_COMPANIES[field]
            or scope.get('sourceMethod') != METHOD or hardware.get('holds') or not maintained
            or maintained.get('value') != ', '.join(COMPANIES[field])):
        return None
    entries = [item for item in maintained['evidence'] if item.get('kind') == COMPANY_KIND and item.get('field') == field]
    if len(entries) != 1:
        return None
    proof, = entries
    if (proof.get('metadataOnly') is not True or proof.get('sourceUrl') != article['sourceUrl']
            or proof.get('sourceRevision') != article['lastRevisionId'] or proof.get('sourceSha256') != article['revisionWikitextSha256']
            or proof.get('fieldSha256') != digest(box[field]) or proof.get('values') != COMPANIES[field]
            or proof.get('originalProductScopeSha256') != fingerprint(scope, digest)):
        return None
    return COMPANIES[field], [proof]
