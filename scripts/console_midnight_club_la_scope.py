"""Reproduce Rockstar's separate Los Angeles and L.A. Remix release claims."""

from copy import deepcopy

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q1514674'
TITLE = 'Midnight Club: Los Angeles'
METHOD = 'rockstar-midnight-club-la-and-remix-v1'
PLATFORMS = ['PlayStation 3', 'Xbox 360']
BASELINE = ['Xbox 360', 'PlayStation 3', 'PSP']
SOURCE_HARDWARE = [*PLATFORMS, 'PSP']
RAW_PLATFORM = '[[PlayStation 3]]<br />[[Xbox 360]]<br />[[PlayStation Portable]]'
RAW_RELEASE = '{{vgrelease|NA|October 21, 2008|EU|October 24, 2008|AUS|October 24, 2008}}'
RAW_DEVELOPER = "[[Rockstar San Diego]]<br />[[Rockstar London]] (''L.A. Remix'')"
DEVELOPER = 'Rockstar San Diego'
SOURCE_DEVELOPERS = [DEVELOPER, 'Rockstar London (L.A. Remix)']
REMIX = 'Midnight Club: LA Remix'
LAUNCH = 'https://www.webwire.com/ViewPressRel.asp?aId=77953'
ANNOUNCEMENT = 'https://ir.take2games.com/static-files/85b61409-e424-499b-b24f-d511b49cb03f'
LAUNCH_YEAR = 'WEBWIRE – Tuesday, October 21, 2008'
LAUNCH_HOME = ('Midnight Club: Los Angeles, is now available for the Xbox 360® video game and entertainment '
               'system from Microsoft and PLAYSTATION®3 computer entertainment system.')
LAUNCH_REMIX = 'Midnight Club: LA Remix is also available for the PSP® (PlayStation® Portable) system.'
LAUNCH_STUDIO = 'Developed by Rockstar San Diego, Midnight Club: Los Angeles provides a seamless, breathtaking environment'
LAUNCH_PORTABLE_STUDIO = ('Midnight Club: LA Remix for the PSP system provides another incredible portable racing '
                          'experience. Developed by Rockstar London, the game will take full advantage of the hardware')
ORIGINAL_SOURCES = [
    {'sourceUrl': LAUNCH, 'platforms': PLATFORMS,
     'basis': 'Rockstar’s dated press release states the original Los Angeles Xbox 360 and PS3 game shipped on October 21, 2008.'},
    {'sourceUrl': ANNOUNCEMENT, 'platforms': PLATFORMS,
     'basis': 'Take-Two identifies the two original console products and the separately titled PSP game.'},
]
EXCLUDED = {'name': REMIX, 'platforms': ['PSP'], 'sourceUrl': LAUNCH, 'relationship': 'separate-adaptation',
            'basis': 'The official release names Rockstar London’s separate PSP title and differentiates it from the shipped Rockstar San Diego game.'}


def release_claim(texts):
    ship = texts['launch']
    schedule = texts['announcement']
    if not all(ship.count(phrase) == 1 for phrase in (
            LAUNCH_YEAR, LAUNCH_HOME, LAUNCH_REMIX, LAUNCH_STUDIO, LAUNCH_PORTABLE_STUDIO)):
        return None
    if not all(phrase in schedule for phrase in (
            'Rockstar Games announces new release date for Midnight Club: Los Angeles on the Xbox 360(R) and',
            'PLAYSTATION(R)3 and Midnight Club: LA Remix for the PSP(R) system',
            'developed by series creator Rockstar San Diego, Midnight Club: Los Angeles',
            'Developed by Rockstar London, the game will take full advantage of the hardware')):
        return None
    return {'original': {'name': TITLE, 'platforms': PLATFORMS, 'releaseDate': '2008-10-21', 'developer': DEVELOPER},
            'portableAdaptation': {'name': REMIX, 'platforms': ['PSP'], 'releaseDate': '2008-10-21',
                                  'developer': 'Rockstar London'}}


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 2008
            or article.get('title') != TITLE or box.get('title') != TITLE or game.get('platforms') != PLATFORMS
            or (game.get('consoleMetadataReview') or {}).get('originalFields', {}).get('platforms') != BASELINE
            or box.get('platforms') != RAW_PLATFORM or box.get('released') != RAW_RELEASE or box.get('developer') != RAW_DEVELOPER
            or hardware.get('sourceConsolePlatforms') != SOURCE_HARDWARE or hardware.get('sourceNonConsolePlatforms')
            or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms')
            or not maintained or maintained.get('value') != PLATFORMS):
        return None
    candidates = [proof for proof in maintained['evidence'] if proof.get('sourceMethod') == METHOD]
    if len(candidates) != 1:
        return None
    proof, = candidates
    if (proof.get('kind') != 'original-product-scope-review' or proof.get('field') != 'platforms'
            or proof.get('metadataOnly') is not True or not proof.get('basis')
            or proof.get('sourceUrl') != article.get('sourceUrl') or proof.get('sourceRevision') != article.get('lastRevisionId')
            or proof.get('sourceSha256') != digest(article['revisionWikitext'])
            or proof.get('sourceSha256') != article.get('revisionWikitextSha256')
            or proof.get('platformFieldSha256') != digest(RAW_PLATFORM) or proof.get('releaseFieldSha256') != digest(RAW_RELEASE)
            or proof.get('platforms') != PLATFORMS or proof.get('originalSources') != ORIGINAL_SOURCES
            or proof.get('excludedReleases') != [EXCLUDED]):
        return None
    try:
        artifacts = proof['primaryArtifacts']
        if set(artifacts) != {'launch', 'announcement'} or artifacts['launch']['format'] != 'html' or artifacts['announcement']['format'] != 'pdf':
            return None
        claim = release_claim({'launch': archived_text(artifacts['launch'], LAUNCH, root),
                               'announcement': archived_text(artifacts['announcement'], ANNOUNCEMENT, root)})
    except (KeyError, OSError, TypeError, ValueError):
        return None
    if claim and proof.get('releaseClaim') == claim:
        return {**deepcopy(proof), 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['PSP'],
                'metadataOnlyIdentitySources': [],
                'definition': 'Rockstar’s named Los Angeles release and separate PSP L.A. Remix retain their own hardware and development credits.'}
    return None


def company_scope(game, article, field, raw, values, maintained, hardware, digest):
    scope = hardware.get('originalProductScopeReview') or {}
    if (game.get('id') != GAME_ID or field != 'developer' or raw != RAW_DEVELOPER or values != SOURCE_DEVELOPERS
            or scope.get('sourceMethod') != METHOD or hardware.get('holds') or not maintained
            or maintained.get('value') != DEVELOPER):
        return None
    candidates = [proof for proof in maintained['evidence'] if proof.get('sourceMethod') == METHOD]
    if len(candidates) != 1:
        return None
    proof, = candidates
    if (proof.get('kind') != 'original-product-company-scope-review' or proof.get('field') != field
            or proof.get('metadataOnly') is not True or not proof.get('basis')
            or proof.get('sourceUrl') != article.get('sourceUrl') or proof.get('sourceRevision') != article.get('lastRevisionId')
            or proof.get('sourceSha256') != article.get('revisionWikitextSha256') or proof.get('fieldSha256') != digest(raw)
            or proof.get('scopeArtifactSha256') != scope['primaryArtifacts']['launch']['rawSha256']
            or proof.get('sourceValues') != values or proof.get('retainedValues') != [DEVELOPER]
            or proof.get('excludedValues') != [{'sourceValue': SOURCE_DEVELOPERS[1], 'releaseName': REMIX}]):
        return None
    return [DEVELOPER], [deepcopy(proof)]
