"""Reproduce the original Genesis and Game Gear development credits for Chakan."""
from console_reclassified_profiles import archived_text, sha


GAME_ID = 'wikidata-Q2947736'
TITLE = 'Chakan: The Forever Man'
KIND = 'archived-chakan-original-developer-interviews'
ORIGINAL_VALUE = 'Extended Play'
DEVELOPERS = [ORIGINAL_VALUE, 'Sega of America (Game Gear)']
HARDWARE = ['Sega Genesis', 'Game Gear']
SOURCES = {
    'genesisTeam': 'https://www.sega-16.com/2016/03/behind-the-design-chakan-the-forever-man/',
    'gameGearProgrammer': 'https://gdri.smspower.org/wiki/index.php/Interview%3APaul_Hutchinson',
}
QUOTE = 'PH: Sega of America, to be specific.'
PORT_SCOPE = 'Rather than simply water down the Genesis game, Hutchinson opted to redesign the levels and certain aspects of gameplay for the hardware'
BASIS = (
    'Original team interviews identify Extended Play as the Genesis studio and explain the separately developed Game Gear '
    'conversion. Game Gear programmer Paul Hutchinson explicitly identifies Sega of America as its development entity. '
    'He was an independent contractor, programmed the conversion and helped with audio and graphics. The adaptation '
    'retains Chakan’s sword-and-alchemy battle against supernatural foes but redesigns its stages for the handheld. '
    'The unreleased Dreamcast project and iPad prototype are distinct later projects.'
)


def verified_credits(artifacts, root):
    if set(artifacts) != set(SOURCES) or any(item['format'] != 'html' for item in artifacts.values()):
        return False
    genesis, gear = (archived_text(artifacts[role], url, root) for role, url in SOURCES.items())
    return (all(token in genesis for token in ('Miller and Foley formed Extended Play and hired a new team',
                'Chakan was unleashed upon Genesis owners', 'The Game Gear version of Chakan was released alongside the Genesis game.',
                'Virtually all aspects of the development were instead handled by Programmer Paul Hutchinson', PORT_SCOPE,
                'as with the Dreamcast version and for reasons unknown, it was never released.'))
            and all(token in gear for token in ('PH: I programmed SMS Spider-Man, GG Spider-Man, GG Chakan',
                'Sega provided sound and artwork and some programming help early on.',
                'The project managers were all inside Sega of America',
                'would you say Sega was the developer (entity) of these games', QUOTE)))


def developer_scope(game, article, box, maintained, root):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 1992 or game['platforms'] != HARDWARE
                or box['title'] != TITLE or box['developer'] != ORIGINAL_VALUE
                or game['developer'] != ', '.join(DEVELOPERS) or maintained['value'] != game['developer']):
            return None
        proof, = (row for row in maintained['evidence'] if row['kind'] == KIND)
        documents = proof['creditDocuments']
        if (proof['field'] != 'developer' or proof['metadataOnly'] is not True or proof['companies'] != DEVELOPERS
                or proof['sourceUrl'] != SOURCES['gameGearProgrammer'] or proof['excerpt'] != QUOTE
                or proof['basis'] != BASIS or proof['sourceSha256'] != documents['gameGearProgrammer']['rawSha256']
                or proof['fieldSha256'] != sha(ORIGINAL_VALUE) or proof['selectedSourceUrl'] != article['sourceUrl']
                or proof['selectedSourceRevision'] != article['lastRevisionId']
                or proof['selectedSourceSha256'] != article['revisionWikitextSha256']
                or not verified_credits(documents, root)):
            return None
        return DEVELOPERS, [proof]
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return None

