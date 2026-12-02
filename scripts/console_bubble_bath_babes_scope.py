"""Replay the Panesian NES release and the separate C&E Mega Drive game."""

import copy

from console_reclassified_profiles import archived_text, sha


GAME_ID = 'wikidata-Q3276866'
TITLE = 'Bubble Bath Babes'
METHOD = 'archived-panesian-bubble-bath-babes-nes-v1'
CREDIT_KIND = 'archived-panesian-bubble-bath-publisher-v1'
PLATFORMS = ['NES']
PUBLISHER = ['Panesian']
SOURCE_PUBLISHERS = ['Hacker International', 'American Video Entertainment']
RELEASE_URL = ('https://comics.ha.com/itm/video-games/nintendo/'
               'bubble-bath-babes-wata-92-cib-nes-panesian-1991-usa/a/7261-28010.s')
COMPARISON_URL = 'https://www.sega-16.com/2008/07/magic-bubble/'
HISTORY_URL = 'https://nerdlypleasures.blogspot.com/2020/04/the-taiwanese-connection-source-for.html'
SOURCES = {
    'originalBox': (RELEASE_URL, '1fc73174587f8e880864118e5aa59e52ce9fc235ceeb1c2ac8d17fa7cf19e25a'),
    'adaptationPlaytest': (COMPARISON_URL, '552f24980b61a3c853f39d4195c8e952b70f1d77b183284f92c1a3a12e86f86d'),
    'editionHistory': (HISTORY_URL, '7d1b170986d8a8676e35459e03ba72c7d09babe696c7df362286ab62029ce81c'),
}
ORIGINAL = {'sourceUrl': RELEASE_URL, 'platforms': PLATFORMS,
            'basis': 'The original boxed Panesian 1991 North American product identifies Bubble Bath Babes as an NES release.'}
EXCLUDED = {'name': 'Magic Bubble', 'platforms': ['Sega Genesis'], 'relationship': 'separate-adaptation',
            'sourceUrl': COMPARISON_URL,
            'basis': 'The separately authored C&E 1993 Mega Drive release substitutes transparent bubbles for upward gaps and adds a timed target mode and a two-player attack mode. These mechanics and modes belong to Magic Bubble.'}


def supporting_proof(game, article, box, hardware, maintained, root):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 1991
            or game.get('platforms') != PLATFORMS or game.get('developer') != 'C&E' or not maintained
            or maintained.get('value') != PLATFORMS or hardware.get('sourceFieldError') is not None
            or set(hardware.get('sourceConsolePlatforms', [])) != {'NES', 'Sega Genesis'}
            or hardware.get('sourceNonConsolePlatforms') != [] or hardware.get('unsupportedRecordOnlyConsolePlatforms')):
        return None
    try:
        proof, = [item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD]
        if (proof.get('kind') != 'original-product-scope-review' or proof.get('field') != 'platforms'
                or proof.get('metadataOnly') is not True or proof.get('sourceUrl') != article['sourceUrl']
                or proof.get('sourceRevision') != article['lastRevisionId']
                or proof.get('sourceSha256') != article['revisionWikitextSha256']
                or proof.get('sourceSha256') != sha(article['revisionWikitext'])
                or proof.get('platformFieldSha256') != sha(box['platforms'])
                or proof.get('releaseFieldSha256') != sha(box['released']) or proof.get('platforms') != PLATFORMS
                or proof.get('originalSources') != [ORIGINAL] or proof.get('excludedReleases') != [EXCLUDED]):
            return None
        documents = proof['primaryArtifacts']
        if set(documents) != set(SOURCES) or any(documents[role].get('rawSha256') != raw_sha
                                                   for role, (_, raw_sha) in SOURCES.items()):
            return None
        original, port, history = (archived_text(documents[role], url, root) for role, (url, _) in SOURCES.items())
        if ('Bubble Bath Babes - Wata 9.2 CIB, NES Panesian 1991 USA' not in original
                or any(quote not in port for quote in (
                    'Developer: C&E Inc. Publisher: C&E Inc. Players: 1-2 Released: 1993',
                    'it made a 16-bit version itself. It was for the Sega Mega Drive',
                    'the bubbles don’t continue to rise if there is space between them and other bubbles or the top',
                    'Type C is a versus mode, against the computer or your friend'))
                or any(quote not in history for quote in (
                    'developed on commission by C&E', 'Bubble Bath Babes by Panesian',
                    'Mermaids of Atlantis: The Riddle of the Magic Bubble without nudity released by AVE'))):
            return None
        return {**copy.deepcopy(proof), 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['Sega Genesis'],
                'metadataOnlyIdentitySources': [],
                'definition': 'The archived Panesian product supports the NES release. The separate Mega Drive adaptation and alternate NES titles are scoped to their original products.'}
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None


def publisher_scope(game, article, raw_field, values, maintained, hardware):
    scope = hardware.get('originalProductScopeReview') or {}
    if (game.get('id') != GAME_ID or game.get('publisher') != PUBLISHER[0] or scope.get('sourceMethod') != METHOD
            or hardware.get('holds') or not maintained or maintained.get('value') != PUBLISHER[0]
            or values != SOURCE_PUBLISHERS):
        return None
    proofs = [item for item in maintained['evidence'] if item.get('kind') == CREDIT_KIND]
    if len(proofs) != 1:
        return None
    proof = proofs[0]
    if (proof.get('field') != 'publisher' or proof.get('metadataOnly') is not True
            or proof.get('sourceUrl') != RELEASE_URL or proof.get('sourceRevision') != article['lastRevisionId']
            or proof.get('sourceSha256') != article['revisionWikitextSha256'] or proof.get('fieldSha256') != sha(raw_field)
            or proof.get('companies') != PUBLISHER or proof.get('sourceValues') != values
            or proof.get('publisherPartitions') != {
                'Panesian': TITLE, 'Hacker International': 'Soap Panic',
                'American Video Entertainment': 'Mermaids of Atlantis: The Riddle of the Magic Bubble'}):
        return None
    return PUBLISHER, proofs
