"""Bind the Infogrames cartridge's dated retail evidence to its regional titles."""
from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q3646676'
TITLE = 'Bugs Bunny & Lola Bunny: Operation Carrot Patch'
REVIEW_TITLE = 'Bugs Bunny & Lola Bunny'
KIND = 'archived-carrot-patch-retail-release-chronology'
RELEASE_MONTH = '1999-01'
YEAR = 1999
PLATFORMS = ['Game Boy Color']
HARDWARE = '[[Game Boy Color]]'
RELEASE_FIELD = '{{vgrelease|NA|January 11, 1999|FRA|January 18, 1999|UK|January 1999}}'
OPENING_ALIAS = ('{{efn-la|In-game English title in the European version: '
                 "'''''Bugs Bunny & Lola Bunny: Operation Carrots'''''; title in North America: "
                 "'''''Looney Tunes: Carrot Crazy'''''}}")
CATALOG = 'https://web.archive.org/web/20160402190758id_/http://www.nintendo.com/consumer/downloads/dmg_games.pdf'
FRANCE = 'https://www.jeuxvideo.com/jeux/gameboy-g-boy/00002085-bugs-bunny-lola-bunny.htm'
REVIEW = 'https://www.jeuxvideo.com/articles/0000/00000160_test.htm'
SOURCES = {'manufacturerCatalog': CATALOG, 'frenchRelease': FRANCE}
FORMATS = {'manufacturerCatalog': 'pdf', 'frenchRelease': 'openai-web'}
ROW = 'Looney Toons: "Carrot Crazy" Infogrames January 1999'
FRANCE_DATE = 'Sortie : 18 janv. 1999'
REVIEW_DATE = 'Publié le 06/02/1999 à 18:00'
PLATFORM_QUOTE = 'Bugs Bunny et Lola Bunny est une très bonne surprise sur Gameboy Color.'


def exact_game(game, wiki, box, digest):
    raw = wiki.get('revisionWikitext', '')
    opening = f"'''''{TITLE}'''''{OPENING_ALIAS}  is a 1998 [[Game Boy Color]] video game"
    return (game.get('id') == GAME_ID and game.get('name') == wiki.get('title') == TITLE
            and game.get('year') in {1998, YEAR} and game.get('platforms') == PLATFORMS
            and wiki.get('pageId') == 23893652 and digest(raw) == wiki.get('revisionWikitextSha256')
            and box.get('title') == 'Bugs Bunny & Lola Bunny:<br>Operation Carrot Patch'
            and box.get('platforms') == HARDWARE and box.get('released') == RELEASE_FIELD
            and raw.split('\n==', 1)[0].count(opening) == 1)


def article_claim(game, wiki, box, digest):
    if not exact_game(game, wiki, box, digest) or game['year'] != YEAR or game.get('releaseDate') != RELEASE_MONTH:
        raise ValueError('Exact regional Infogrames cartridge and corrected date required')
    return {'selectedOpeningYear': 1998, 'selectedReleaseFieldSha256': digest(RELEASE_FIELD),
            'selectedRegionalAliasSha256': digest(OPENING_ALIAS), 'initialOriginalReleaseMonth': RELEASE_MONTH}


def catalog_claim(artifacts, root, cutoff):
    if set(artifacts) != SOURCES.keys() or RELEASE_MONTH >= cutoff.isoformat()[:7]:
        return None
    if any(artifacts[role].get('format') != FORMATS[role] for role in SOURCES):
        return None
    catalog, french = (archived_text(artifacts[role], url, root) for role, url in SOURCES.items())
    if (catalog.splitlines().count(ROW) != 1 or 'Game Boy (original) Games\nTitle: Licensee Released' not in catalog
            or french.splitlines().count(FRANCE_DATE) != 1 or 'Bugs Bunny & Lola Bunny' not in french
            or 'Aidez les deux tourtereaux mangeurs de carottes à retrouver les carottes justement.' not in french):
        return None
    return {'name': TITLE, 'platform': PLATFORMS[0], 'publisher': 'Infogrames', 'releaseMonth': RELEASE_MONTH,
            'northAmericanCatalogQuote': ROW, 'frenchReleaseQuote': FRANCE_DATE}


def review_title(canonical, observed, url, text):
    return ((canonical, observed, url) == (TITLE, REVIEW_TITLE, REVIEW)
            and 'Test Bugs Bunny & Lola Bunny\n' + REVIEW_DATE in text
            and 'avec Opération Carottes.' in text and PLATFORM_QUOTE in text)


def review_hardware(quote, platform, title, url):
    return (quote, platform, title, url) == (PLATFORM_QUOTE, PLATFORMS[0], REVIEW_TITLE, REVIEW)


def month_evidence(basis, claim, digest):
    return {'kind': KIND + '-month', 'field': 'releaseDate', 'metadataOnly': True, 'sourceUrl': CATALOG,
            'basis': basis, 'excerpt': claim['northAmericanCatalogQuote'], 'releaseMonth': RELEASE_MONTH,
            'releaseClaimSha256': digest(claim)}
