"""Source chronology for HAL America's separate Adventures of Lolo 3 campaign."""
from console_jetsons_release import catalog_release_valid
from console_reclassified_profiles import archived_text


KIND = 'archived-distinct-lolo-3-regional-campaign-chronology'
GAME_ID = 'wikidata-Q2321007'
TITLE = 'Adventures of Lolo 3'
RELEASE_FIELD = '{{vgrelease|JP|December 26, 1990|NA|September 1991|EU|May 27, 1992}}'
HARDWARE_FIELD = '[[Nintendo Entertainment System]]'
RELEASE_MONTH = '1991-09'
CATALOG_ROW = 'Adventures of Lolo III , The Hal America September 1991'
JAPANESE_DATE = '1990-12-26'
JOINT_HEADING = 'アドベンチャーズ オブ ロロⅡ／ADVENTURES OF LOLO 3'
CATALOG_SECTION = 'NES Games\nTitle: Licensee Released\n'
FAMICOM_QUOTE = '発売日\n1990年12月26日\nジャンル\nパズル\n対応ハード\nファミリーコンピュータ\n発売元\nハル研究所'
AMERICAN_CREDIT = '©1991 HAL Laboratory,inc\nCOPYRIGHT AND TM 1987. 1989. 1991\nHAL AMERICA'
DIFFERENT_LEVELS = 'is a different game. It has a different difficulty curve and featured completely different stages.'
REUSE = 'The North American version of the game reused new gameplay elements, cutscenes, and graphics from the Japanese-only'
COMPARISON_HEADING = 'Adventures of Lolo 3 / Adventures of Lolo 2 - NES (1991)'
COMPARISON = 'the Japanese release has (mostly) different, but equally great, puzzles'
HTML_SOURCES = {
    'japaneseDeveloper': 'https://www.hallab.co.jp/works/detail/000760/',
    'englishDeveloper': 'https://www.hallab.co.jp/eng/works/detail/002752/',
    'publishedComparison': 'https://www.hardcoregaming101.net/eggerland/eggerland2.htm',
}


def exact_game(game, wiki, box):
    opening = wiki['revisionWikitext'].split('\n==', 1)[0]
    return (game.get('id') == GAME_ID and game.get('name') == wiki.get('title') == box.get('title') == TITLE
            and game.get('year') == 1991 and game.get('platforms') == ['NES']
            and box.get('platforms') == HARDWARE_FIELD and (box.get('released') or box.get('release')) == RELEASE_FIELD
            and "'''''Adventures of Lolo 3''''' is a 1990" in opening
            and opening.count(DIFFERENT_LEVELS) == 1 and opening.count(REUSE) == 1)


def article_claim(game, wiki, box, digest):
    if not exact_game(game, wiki, box) or digest(wiki['revisionWikitext']) != wiki['revisionWikitextSha256']:
        raise ValueError('Exact Western Lolo campaign and original regional article claim required')
    return {'releaseFieldSha256': digest(RELEASE_FIELD), 'selectedOpeningYear': 1990,
            'initialOriginalReleaseMonth': RELEASE_MONTH, 'relatedJapaneseReleaseDate': JAPANESE_DATE,
            'scopeQuotes': [DIFFERENT_LEVELS, REUSE]}


def published_claim(extracted):
    pages = extracted['pages']
    if (extracted['title'] != 'NES Games' or not pages or not pages[0].startswith(CATALOG_SECTION)
            or pages[0].splitlines().count(CATALOG_ROW) != 1
            or sum(page.splitlines().count(CATALOG_ROW) for page in pages) != 1):
        raise ValueError('Exact Nintendo of America campaign and release month required')
    return {'role': 'manufacturerCatalog', 'title': TITLE, 'platform': 'NES',
            'region': 'NA', 'releaseMonth': RELEASE_MONTH, 'quotes': [CATALOG_ROW]}


def scope_claim(texts):
    japanese, english, comparison = (texts[role] for role in HTML_SOURCES)
    english_date = 'Japanese Release Info\nJapanese Release Date\n' + JAPANESE_DATE
    before, separator, western_section = comparison.partition(COMPARISON_HEADING + '\n')
    western_section = western_section.split('\nAdventures of Lolo / Lolo no Daibouken - Gameboy (1994)', 1)[0]
    if (JOINT_HEADING not in japanese.splitlines() or FAMICOM_QUOTE not in japanese
            or JOINT_HEADING not in english.splitlines() or english_date not in english or AMERICAN_CREDIT not in english
            or not separator or COMPARISON_HEADING in before or COMPARISON not in western_section
            or 'Adventures of Lolo 3 (USA)' not in western_section or 'Adventures of Lolo 2 (JPN)' not in western_section):
        return None
    return {'originalProduct': TITLE, 'earlierProduct': 'Adventures of Lolo II',
            'earlierJapaneseReleaseDate': JAPANESE_DATE, 'earlierPlatform': 'Famicom',
            'relationship': 'related-separately-authored-puzzle-campaign', 'comparisonQuote': COMPARISON}


def archives_valid(artifacts, claim, root, cutoff, extract_pdf, digest):
    if set(artifacts) != {'manufacturerCatalog', *HTML_SOURCES}:
        return False
    texts = {role: archived_text(artifacts[role], url, root) for role, url in HTML_SOURCES.items()}
    scope = scope_claim(texts)
    return (scope is not None and scope == claim and catalog_release_valid(
        artifacts['manufacturerCatalog'], root, cutoff, extract_pdf, digest,
        release_month=RELEASE_MONTH, published=published_claim))


def native_scope_sources(chronology):
    catalog = chronology['primaryArtifacts']['manufacturerCatalog']
    japanese = chronology['primaryArtifacts']['japaneseDeveloper']
    comparison = chronology['primaryArtifacts']['publishedComparison']
    return (
        (catalog['sourceUrl'], catalog['rawSha256'], catalog['releaseClaim']['quotes'][0]),
        (japanese['url'], japanese['rawSha256'], JOINT_HEADING + '\n' + FAMICOM_QUOTE),
        (comparison['url'], comparison['rawSha256'], COMPARISON_HEADING + '\n' + COMPARISON),
    )
