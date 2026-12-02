"""Keep the three early Tecmo Super Bowl releases together by product."""

from copy import deepcopy
from datetime import date

from console_retained_editions import archived_product_cards
from console_selected_scope import sections


GAME_ID = 'wikidata-Q2236540'
TITLE = 'Tecmo Super Bowl'
YEAR = 1991
METHOD = 'tecmo-super-bowl-numbered-release-chain-v1'
PLATFORMS = ['NES', 'SNES', 'Sega Genesis']
ORIGINAL = [*PLATFORMS, 'PlayStation']
ARTICLE = 'https://en.wikipedia.org/wiki/Tecmo_Super_Bowl'
ARTICLE_SHA = 'a97ce16c631298e0bb48d0075f82e11eea16b0f8331047738d328175bace631c'
ARTICLE_REVISION = 1383314718
NES_MANUAL = ('https://gamingalexandria.com/highquality/NES/Tecmo%20Super%20Bowl/'
              'Tecmo%20Super%20Bowl%20-%20Manual%20%28Searchable%29.pdf')
SNES_MANUAL = 'https://www.retrogames.cz/manualy/SNES/SNES_Tecmo_Super_Bowl.pdf'
GENESIS_MANUAL = 'https://www.retrogames.cz/download_Genesis_manual.php?id=709'
PS1_CARD = 'https://psxdatacenter.com/games/SLUS-00070.html'
ORIGINAL_SOURCES = [
    {'sourceUrl': NES_MANUAL, 'platforms': ['NES'], 'basis': 'Tecmo’s issued NES instruction booklet for the 1991 cartridge.'},
    {'sourceUrl': SNES_MANUAL, 'platforms': ['SNES'], 'basis': 'Tecmo’s 1993 SNS-7T-USA instruction booklet retains the original three play formats and adds seasonal schedules.'},
    {'sourceUrl': GENESIS_MANUAL, 'platforms': ['Sega Genesis'], 'basis': 'Tecmo’s 1993 Genesis instruction booklet names the matching 28-team football game and its seasonal schedules.'},
]
PS1_RELEASE = {'name': TITLE, 'platforms': ['PlayStation'], 'relationship': 'separate-adaptation',
               'sourceUrl': PS1_CARD, 'basis': 'The separate 1996 SLUS-00070 disc follows the two numbered 16-bit sequels. Its packaging advertises polygon graphics, replay, live commentary and unrestricted trades.'}


def supporting_proof(game, article, box, hardware, maintained, *, root, extract, render, digest):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != YEAR
            or game.get('platforms') != PLATFORMS or not maintained or maintained.get('value') != PLATFORMS
            or article.get('pageId') != 213505 or article.get('wikidataId') != 'Q2236540'
            or article.get('sourceUrl') != ARTICLE or article.get('lastRevisionId') != ARTICLE_REVISION
            or article.get('revisionWikitextSha256') != ARTICLE_SHA or digest(article.get('revisionWikitext', '')) != ARTICLE_SHA
            or box.get('title') != TITLE or hardware.get('sourceConsolePlatforms') != ORIGINAL
            or hardware.get('sourceNonConsolePlatforms') != [] or hardware.get('sourceFieldError')):
        return None
    claims = [item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD]
    if len(claims) != 1:
        return None
    claim, = claims
    if (claim.get('kind') != 'original-product-scope-review' or claim.get('metadataOnly') is not True
            or claim.get('sourceUrl') != ARTICLE or claim.get('sourceSha256') != ARTICLE_SHA
            or claim.get('sourceRevision') != ARTICLE_REVISION or claim.get('platforms') != PLATFORMS
            or claim.get('platformFieldSha256') != digest(box.get('platforms', ''))
            or claim.get('releaseFieldSha256') != digest(box.get('released', ''))
            or claim.get('originalSources') != ORIGINAL_SOURCES or claim.get('excludedReleases') != [PS1_RELEASE]
            or not claim.get('basis')):
        return None
    source = sections(article, render)['Legacy > Sequels and related games']
    exact_chain = (
        '16-bit versions of Tecmo Super Bowl for the Super NES and Genesis were released in 1993',
        'Sequels to these versions, Tecmo Super Bowl II: Special Edition and Tecmo Super Bowl III: Final Edition',
        'These were followed by Tecmo Super Bowl for the PlayStation in 1996.',
        'reflected the rosters and attributes of the 1996 season',
    )
    cards = archived_product_cards(claim.get('primaryArtifacts', {}), root=root, urls={'playStation': PS1_CARD},
                                  minimum=date(1996, 1, 1), extract=extract, digest=digest)
    if not cards or not all(quote in source for quote in exact_chain):
        return None
    card = cards['playStation']['text']
    card_words = ('SLUS-00070', '1996', "Manufacturer's description:", 'Super refined polygon graphics',
                  'Instant replay', 'Live commentary', 'Unlimited player trades', 'New play book system and new plays')
    if not all(quote in card for quote in card_words):
        return None
    return {**deepcopy(claim), 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['PlayStation'],
            'metadataOnlyIdentitySources': [],
            'definition': 'The 1991 NES game and its 1993 Super NES and Genesis updates precede two numbered sequels and the separate 1996 PlayStation game.'}
