"""Replay original platform-specific credits and Freekstyle's shared racing core."""
from console_reclassified_profiles import archived_text, sha
from console_supplement_web import extract_supplemental_web
from console_zelda_original_release import verified_bytes


GAME_ID = 'wikidata-Q4354676'
TITLE = 'Freekstyle'
PLATFORMS = ['PlayStation 2', 'GameCube', 'Game Boy Advance']
DEVELOPER_KIND = 'archived-freekstyle-original-studio-and-conversion-credits'
PUBLISHER_KIND = 'archived-freekstyle-original-publisher-and-regional-packaging'
FIELDS = {DEVELOPER_KIND: 'developer', PUBLISHER_KIND: 'publisher'}
RAW_FIELDS = {
    'developer': ('[[EA Redwood Shores]], [[Page 44 Studios]]{{efn|Ported to GameCube by Hypnos Entertainment}}'
                  '<br>[[Full Fat]] <small>(GBA)</small>'),
    'publisher': ("'''PlayStation 2''', '''GameCube'''<br>[[EA Sports BIG]]<br>'''Game Boy Advance'''"
                  '{{vgrelease|NA|[[Destination Software]]|EU|[[Zoo Digital Publishing]]}}'),
}
COMPANIES = {
    'developer': ['EA Redwood Shores', 'Page 44 Studios', 'Hypnos Entertainment (GameCube)', 'Full Fat (Game Boy Advance)'],
    'publisher': ['EA Sports BIG', 'Destination Software (Game Boy Advance)'],
}
EA_INDEX = 'https://web.archive.org/web/20030416095751id_/http://info.ea.com/pr/prlist_05_big_02.php'
EA_PS2 = 'https://web.archive.org/web/20030416095751id_/http://info.ea.com/pr/pr220.doc'
EA_GC = 'https://web.archive.org/web/20030416095751id_/http://info.ea.com/pr/pr258.doc'
STUDIO_QA = 'https://www.gamespot.com/articles/freekstyle-qanda/1100-2849109/'
GAMECUBE_CREDITS = 'https://www.mobygames.com/game/14358/freekstyle/credits/gamecube/'
GBA_CREDITS = 'https://www.mobygames.com/game/235926/freekstyle/credits/gameboy-advance/?autoplatform=true'
FULL_FAT_PORTFOLIO = 'https://www.fullfat.com/portfolio/'
FULL_FAT_IMAGE = 'https://www.full-fat.com/wp-content/uploads/2014/02/Portfolio-Pictures-Freekstyle.jpg'
GBA_BOX = 'https://pub-8236c118aa18403eaf04f580999204ec.r2.dev/retro-games/gba/box2dback/Freekstyle.png'
GBA_REVIEW = 'https://www.gamespot.com/reviews/freekstyle-review/1900-6074380/'
GC_REVIEW = 'https://www.gamespot.com/reviews/freekstyle-review/1900-2879827/'
GC_EXCERPT = 'Nintendo GameCube Development'
BOX_EXCERPT = 'Published by Destination Software.'
BASIS = (
    'EA and Page 44’s development interview and the original release credits establish the home game’s team. '
    'The original GameCube credits identify Hypnos’s conversion group, while Full Fat’s portfolio and the original '
    'handheld credits establish its Game Boy Advance version. EA’s two dated release announcements establish '
    'the EA Sports BIG label. The original European Game Boy Advance box AGB P BFSP explicitly names Destination '
    'Software as publisher. It displays Zoo Digital Publishing’s brand and address beside the publishing statement. '
    'The contemporary GameCube and Game Boy Advance reviews independently document the shared motocross racing, '
    'trick and boost loop with distinct course layouts and modes.'
)
TEXTS = {
    'eaIndex': (EA_INDEX, 'html'),
    'teamInterview': (STUDIO_QA, 'openai-web'),
    'fullFatPortfolio': (FULL_FAT_PORTFOLIO, 'html'),
    'gameBoyFirsthand': (GBA_REVIEW, 'openai-web'),
    'gameCubeFirsthand': (GC_REVIEW, 'openai-web'),
}
ARTIFACTS = {
    'eaPlayStationAnnouncement': (EA_PS2, '.doc', '43f83402320997392e6cb8ad93d0be575cf790450781b98e835c9e378d8729d3'),
    'eaGameCubeAnnouncement': (EA_GC, '.doc', 'f3572b4fc7eae16722fa94c04f979528b0677b5499086ea5dbc63a3353d306fc'),
    'fullFatPortfolioImage': (FULL_FAT_IMAGE, '.jpg', 'a201afc6934c37d53aa74ed20f7fcea48993534658b2f53ea36c1f08d4e4b7ec'),
    'gameBoyOriginalPackage': (GBA_BOX, '.png', 'fded1dd4e065d407984419b7ea18cf9c7f154315601ffa5b271a428bcf5b6d6e'),
}
STAFF_CREDITS = {'gameCubeCredits': GAMECUBE_CREDITS, 'gameBoyCredits': GBA_CREDITS}


def replay_sources(sources, root):
    if (set(sources) != set(TEXTS) | set(ARTIFACTS) | set(STAFF_CREDITS)
            or any(sources[role]['format'] != kind for role, (_, kind) in TEXTS.items())):
        return False
    text = {role: archived_text(sources[role], url, root) for role,(url,_) in TEXTS.items()}
    raw = {role: verified_bytes(sources[role], url, ext, root) for role,(url,ext,_) in ARTIFACTS.items()}
    if any(sha(raw[role]) != fingerprint for role,(*_,fingerprint) in ARTIFACTS.items()):
        return False
    credits = {}
    for role, url in STAFF_CREDITS.items():
        capture = extract_supplemental_web(verified_bytes(sources[role], url, '.web.json', root))
        if (capture['toolVersion'] != 'openai-search-v1' or capture['finalUrl'] != url
                or sha(capture['text']) != sources[role]['textSha256']):
            return False
        credits[role] = capture['text']
    return all((
        'EA SHIPS FREEKSTYLE FOR THE NINTENDO GAMECUBE' in text['eaIndex'],
        'EA SHIPS FREEKSTYLE FOR THE PLAYSTATION 2' in text['eaIndex'],
        b'EA SHIPS FREEKSTYLE FOR THE PLAYSTATION 2' in raw['eaPlayStationAnnouncement'],
        b'June 18, 2002' in raw['eaPlayStationAnnouncement'],
        b'EA SHIPS FREEKSTYLE FOR THE NINTENDO GAMECUBE' in raw['eaGameCubeAnnouncement'],
        b'September 4, 2002' in raw['eaGameCubeAnnouncement'],
        b'EA SPORTS BIG' in raw['eaPlayStationAnnouncement'] and b'EA SPORTS BIG' in raw['eaGameCubeAnnouncement'],
        'development team at EA and Page 44 Studios' in text['teamInterview'],
        'Freekstyle' in text['fullFatPortfolio'].splitlines(),
        '#### ' + GC_EXCERPT in credits['gameCubeCredits'],
        'Scott C. DeFreitas (Hypnos Entertainment), Fred Ehnow (Hypnos Entertainment)' in credits['gameCubeCredits'],
        'Created and Developed by Full Fat' in credits['gameBoyCredits'],
        'Distributed by Destination Software Inc.' in credits['gameBoyCredits'],
        'Freekstyle on the GBA is a fair facsimile of its console counterpart' in text['gameBoyFirsthand'],
        'you’ll need to place first in before you can advance to the next competition' in text['gameBoyFirsthand'],
        'pulling off tricks is that it adds to your boost meter' in text['gameBoyFirsthand'],
        'Freekstyle for the GameCube offers the same fast-paced, high-flying racing action that the PS2 version does' in text['gameCubeFirsthand'],
    ))


def field_scope(game, article, box, field, maintained, root):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 2002 or game['platforms'] != PLATFORMS
                or article['title'] != TITLE or box['title'] != TITLE or box[field] != RAW_FIELDS[field]
                or game[field] != ', '.join(COMPANIES[field]) or maintained['value'] != game[field]):
            return None
        kind, = (kind for kind, target in FIELDS.items() if target == field)
        proof, = (item for item in maintained['evidence'] if item['kind'] == kind)
        url, evidence_role, excerpt = ((GAMECUBE_CREDITS, 'gameCubeCredits', GC_EXCERPT) if field == 'developer'
                                      else (GBA_BOX, 'gameBoyOriginalPackage', BOX_EXCERPT))
        sources = proof['releaseDocuments']
        if (proof['field'] != field or proof['metadataOnly'] is not True or proof['sourceUrl'] != url
                or proof['sourceSha256'] != sources[evidence_role]['rawSha256'] or proof['companies'] != COMPANIES[field]
                or proof['excerpt'] != excerpt or proof['basis'] != BASIS or proof['fieldSha256'] != sha(RAW_FIELDS[field])
                or proof['selectedSourceUrl'] != article['sourceUrl'] or proof['selectedSourceRevision'] != article['lastRevisionId']
                or proof['selectedSourceSha256'] != article['revisionWikitextSha256'] or not replay_sources(sources, root)):
            return None
        return COMPANIES[field], [proof]
    except (KeyError, AttributeError, TypeError, ValueError, OSError):
        return None

