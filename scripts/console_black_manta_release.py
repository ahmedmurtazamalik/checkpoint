"""Retain the distinct Taito NES localization dated by Nintendo's release roster."""
import re

from console_jetsons_release import catalog_release_valid
from console_reclassified_profiles import archived_text
from console_zelda_original_release import verified_bytes


GAME_ID = 'wikidata-Q8037625'
TITLE = 'Wrath of the Black Manta'
TITLE_METHOD = 'literal-title-presentation:black-manta-own-western-title'
KIND = 'archived-black-manta-western-release-chronology'
PUBLISHER_KIND = 'licensed-black-manta-western-publisher-credit'
PUBLISHER = 'Taito'
PLATFORMS = ['NES']
MONTH = '1990-04'
ROW = TITLE + ' Taito Software April 1990'
RAW_TITLE = 'Ninja Cop Saizou<br>' + TITLE
RAW_PLATFORMS = '[[Nintendo Entertainment System|Famicom/NES]]'
RAW_PUBLISHERS = '{{vgrelease|JP|Kyugo}}{{vgrelease|[[North America|NA]]/[[Europe|EU]]|[[Taito]]}}'
FAMITSU = 'https://www.famitsu.com/game/title/20079/page/1'
JAPANESE_MANUAL_INDEX = ('https://gamemanual.midnightmeattrain.com/entry/'
                         '%E5%BF%8D%E8%80%85COP%E3%82%B5%E3%82%A4%E3%82%BE%E3%82%A6')
JAPANESE_COVER = 'https://cdn-ak.f.st-hatena.com/images/fotolife/j/jackallsasaki/20241002/20241002031431.jpg'
JAPANESE_COVER_SHA = '1fd2d9ae1bbe013a370e9bc4aa2bea3039aac6cb4aef638770002dd741bcf15f'
COMPARISON = 'https://www.nerdypractitioners.co.uk/post/wrath-of-the-black-manta-nes-review'
SOURCES = {'japaneseRelease': FAMITSU, 'japaneseManualIndex': JAPANESE_MANUAL_INDEX, 'comparison': COMPARISON}
JAPANESE_TITLE = '忍者COPサイゾウ'
JAPANESE_DATE = '1989-11-17'
MANUAL = 'https://www.thegameisafootarcade.com/wp-content/uploads/2017/03/Wrath-of-the-Black-Manta-Game-Manual.pdf'
SCOPE_QUOTE = 'a whole extra level with the extra boss, a different electrical entity boss rather than the Voodoo Warrior'
ENDING_QUOTE = 'fighting an Alien mastermind for the final boss'


def exact_game(game, article, box, digest):
    raw = article.get('revisionWikitext', '')
    lead = raw.split('\n==', 1)[0]
    released = re.sub(r'<ref\b[^>]*>.*?</ref>', '', box.get('released', ''), flags=re.S)
    return (game.get('id') == GAME_ID and game.get('name') == article.get('title') == TITLE
            and game.get('platforms') == PLATFORMS and game.get('year') in {1989, 1990}
            and article.get('wikidataId') == 'Q8037625' and article.get('pageId') == 3868427
            and digest(raw) == article.get('revisionWikitextSha256') and box.get('title') == RAW_TITLE
            and box.get('platforms') == RAW_PLATFORMS and box.get('publisher') == RAW_PUBLISHERS
            and box.get('caption') == 'North American cover art'
            and released == '{{vgrelease|JP|November 17, 1989|NA|April 1990|EU|January 24, 1991}}'
            and "'''''Wrath of the Black Manta''''' is a [[Side-scrolling video game|side-scrolling]]" in lead
            and 'for the [[Nintendo Entertainment System]] in [[North America]] in 1990' in lead
            and 'but with drastic changes to the game\'s graphics, soundtrack and level designs.' in lead)


def article_claim(game, article, box, digest):
    if (not exact_game(game, article, box, digest) or game.get('year') != 1990 or game.get('releaseDate') != MONTH
            or not (game.get('artworkSource') or {}).get('fileUrl', '').endswith('/File:Wrath_of_the_Black_Manta_Cover.jpg')):
        raise ValueError('Exact Taito western layout, title and western artwork required')
    return {'releaseFieldSha256': digest(box['released']), 'selectedEarlierReleaseYear': 1989,
            'initialOriginalReleaseMonth': MONTH, 'earlierJapaneseReleaseDate': JAPANESE_DATE}


def published_claim(extracted):
    pages = extracted['pages']
    if (extracted['title'] != 'NES Games' or len(pages) < 14 or not pages[13].startswith('NES Games\nTitle: Licensee Released\n')
            or pages[13].splitlines().count(ROW) != 1 or sum(page.splitlines().count(ROW) for page in pages) != 1):
        raise ValueError('Exact Taito NES product and licensed release month required')
    return {'role': 'manufacturerCatalog', 'title': TITLE, 'platform': 'NES', 'region': 'NA',
            'releaseMonth': MONTH, 'quotes': [ROW]}


def scope_claim(artifacts, root, cutoff, extract_pdf, digest):
    if set(artifacts) != {'manufacturerCatalog', 'japaneseManualCover', *SOURCES}:
        return None
    texts = {role: archived_text(artifacts[role], url, root) for role, url in SOURCES.items()}
    cover = artifacts['japaneseManualCover']
    index = verified_bytes(artifacts['japaneseManualIndex'], JAPANESE_MANUAL_INDEX, '.html', root)
    if (cover.get('rawSha256') != JAPANESE_COVER_SHA or not verified_bytes(cover, JAPANESE_COVER, '.jpg', root).startswith(b'\xff\xd8')
            or (b'src="' + JAPANESE_COVER.encode() + b'"') not in index
            or JAPANESE_TITLE + '(FC)の関連情報' not in texts['japaneseRelease'].splitlines()
            or '発売日1989年11月17日' not in texts['japaneseRelease'].splitlines()
            or '1989年発売／ファミリーコンピュータ／アクション／有限会社九娯貿易' not in texts['japaneseManualIndex'].splitlines()
            or TITLE + ' (NES) Review' not in texts['comparison'].splitlines()
            or SCOPE_QUOTE not in texts['comparison'] or ENDING_QUOTE not in texts['comparison']
            or not catalog_release_valid(artifacts['manufacturerCatalog'], root, cutoff, extract_pdf, digest,
                                         release_month=MONTH, published=published_claim)):
        return None
    return {'title': TITLE, 'platform': 'NES', 'northAmericanReleaseMonth': MONTH, 'publisher': PUBLISHER,
            'earlierProduct': 'Ninja Cop Saizou', 'earlierJapanesePlatform': 'Famicom',
            'earlierJapaneseReleaseDate': JAPANESE_DATE, 'earlierJapanesePublisher': 'Kyugo Trading Co., Ltd.',
            'japanesePrintCode': 'KYG-NX', 'materialDifferences': [SCOPE_QUOTE, ENDING_QUOTE]}


def publisher_scope(game, article, box, chronology, maintained, digest):
    if (not chronology or chronology.get('kind') != KIND or not maintained or maintained.get('value') != PUBLISHER
            or game.get('publisher') != PUBLISHER or not exact_game(game, article, box, digest)):
        return None
    proofs = [item for item in maintained['evidence'] if item.get('kind') == PUBLISHER_KIND]
    if len(proofs) != 1:
        return None
    proof = proofs[0]
    catalog = chronology['primaryArtifacts']['manufacturerCatalog']
    if (proof.get('field') != 'publisher' or proof.get('metadataOnly') is not True or not proof.get('basis')
            or proof.get('sourceUrl') != article['sourceUrl'] or proof.get('sourceRevision') != article['lastRevisionId']
            or proof.get('sourceSha256') != article['revisionWikitextSha256'] or proof.get('fieldSha256') != digest(RAW_PUBLISHERS)
            or proof.get('excerpt') != ROW or proof.get('manufacturerCatalogSha256') != catalog['rawSha256']
            or proof.get('values') != [PUBLISHER]):
        return None
    return [PUBLISHER], [proof]
