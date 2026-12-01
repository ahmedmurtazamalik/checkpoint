"""Bind the original Boxing Legends of the Ring to its combined title page."""

GAME_ID = 'wikidata-Q2922966'
TITLE = 'Boxing Legends of the Ring'
TITLE_METHOD = 'literal-title-presentation:boxing-legends-own-original-title'
RAW_TITLE = TITLE + ' <br> Chavez II <br> Final Knockout'
RAW_PLATFORMS = '[[Sega Genesis]] <br> [[Super Nintendo Entertainment System|Super NES]]'
DEVICES = ['Sega Genesis', 'SNES']
GENESIS_MANUAL = 'https://segaretro.org/images/4/4e/Boxing_Legends_Of_The_Ring_MD_US_Manual.pdf'
SNES_MANUAL = ('https://archive.org/download/boxing-legends-of-the-ring-usa/'
               'Boxing%20Legends%20of%20the%20Ring%20%28%20USA%20%29.pdf')


def exact_game(game, article, box, digest):
    raw = article.get('revisionWikitext', '')
    lead = raw.split('\n==', 1)[0]
    return (game.get('id') == GAME_ID and game.get('name') == article.get('title') == TITLE
            and article.get('wikidataId') == 'Q2922966' and article.get('pageId') == 1202498
            and digest(raw) == article.get('revisionWikitextSha256')
            and game.get('year') == 1993 and game.get('platforms') == DEVICES
            and box.get('title') == RAW_TITLE and box.get('platforms') == RAW_PLATFORMS
            and box.get('caption') == 'North American cover art'
            and "'''''Boxing Legends of the Ring''''' is a [[professional boxing|boxing]] video game for the "
                '[[Sega Genesis]] and [[Super Nintendo Entertainment System|Super NES]] consoles.' in lead
            and 'In the Japanese version, the game takes place in a generic boxing ring' in lead
            and "A special version was released in Mexico and the [[American Southwest]] called '''''Chavez II'''''" in lead)
