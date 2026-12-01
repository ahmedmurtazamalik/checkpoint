"""Identify the original Sega home release separately from its arcade namesake."""
import re


GAME_ID = 'wikidata-Q2536351'
TITLE = "Michael Jackson's Moonwalker"
ARTICLE_SHA = 'a566c400f4258a71da557bee1a703c4f6227e8356cc519686aec8d3ee105f637'
ARTICLE_URL = 'https://en.wikipedia.org/wiki/Michael_Jackson%27s_Moonwalker'
SELECTION = 'exact-moonwalker-home-release-infobox'
YEAR = 1990
PLATFORMS = ['Sega Genesis', 'Sega Master System']
GENESIS_MANUAL = 'https://archive.org/download/retrokit-manuals/megadrive/megadrive-original.zip/Michael%20Jackson%27s%20Moonwalker%20%28en%29.pdf'
MASTER_SYSTEM_MANUAL = 'https://archive.org/download/SEGAMasterSystemManuals/Michael%20Jackson%27s%20Moonwalker%20%28USA%29.pdf'
GENESIS_MODE = 'moonwalker-original-genesis-two-player'
GENESIS_MODE_QUOTE = 'Moonwalker can be played by 1 or 2 players. In 2 Player\ngames, players can share Control Pad 1'
MASTER_SYSTEM_SOLO_QUOTE = "Michael Jackson's Moonwalker is for one player only."


def exact_article(data, digest):
    return (data.get('wikidataId') == 'Q2536351' and data.get('pageId') == 1213864
            and data.get('sourceUrl') == ARTICLE_URL and data.get('lastRevisionId') == 1385484283
            and data.get('revisionWikitextSha256') == digest(data.get('revisionWikitext') or '') == ARTICLE_SHA)


def selected_box(game, data, boxes, digest):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != YEAR
            or game.get('description') != '1990 console video game'
            or game.get('platforms') not in (['Sega Genesis/Mega Drive'], PLATFORMS)
            or not exact_article(data, digest) or len(boxes) != 3):
        return None
    arcade, home, computer = boxes
    if (arcade.get('title') != TITLE or arcade.get('arcade_system') != '[[Sega System 18]]'
            or home.get('title') != TITLE or home.get('platforms') != '[[Mega Drive/Genesis]], [[Master System]]'
            or home.get('publisher') != 'Sega'
            or computer.get('title') != 'Moonwalker: The Computer Game'
            or computer.get('publisher') != '[[U.S. Gold]]'):
        return None
    return home


def own_passages(data, render, digest):
    if not exact_article(data, digest):
        return None
    match = re.search(
        r'(?ms)^== Sega console versions ==\s*\n(.*?)^=== Gameplay ===\s*\n(.*?)^=== Prototype ===',
        data['revisionWikitext'])
    if not match:
        return None
    introduction = render(match.group(1)).split(' A version was also rated', 1)[0].strip()
    gameplay = render(match.group(2))
    return [('Introduction', introduction), ('Sega console versions > Gameplay', gameplay)]


def scoped_multiplayer(game, sources):
    """Preserve the confirmed Genesis option and the explicit Master System solo rule."""
    from console_gameplay_variants import source_multiplayer

    if (game.get('id'), game.get('name'), game.get('year'), game.get('platforms')) != (
            GAME_ID, TITLE, YEAR, PLATFORMS):
        return None
    manuals = {}
    for platform, url, quote in (
            ('Sega Genesis', GENESIS_MANUAL, GENESIS_MODE_QUOTE),
            ('Sega Master System', MASTER_SYSTEM_MANUAL, MASTER_SYSTEM_SOLO_QUOTE)):
        matches = [source for source in sources
                   if (source.get('kind'), source.get('url'), source.get('platformScope'), source.get('objectiveOnly'))
                   == ('supplemental-official-manual', url, [platform], False) and source['text'].count(quote) == 1]
        if len(matches) != 1:
            return None
        manuals[platform] = matches[0]
    return source_multiplayer(manuals['Sega Genesis'], GENESIS_MODE_QUOTE, ['Sega Genesis'], GENESIS_MODE)
