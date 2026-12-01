"""Replay the separate home and Game Boy Color Armorines campaigns and credits."""
from console_reclassified_profiles import archived_text, sha
from console_supplement_web import extract_supplemental_web
from console_zelda_original_release import verified_bytes


GAME_ID = 'wikidata-Q2862795'
TITLE = 'Armorines: Project S.W.A.R.M.'
DEVICES = ['Nintendo 64', 'Game Boy Color', 'PlayStation']
DEVELOPER_KIND = 'archived-armorines-original-platform-developer-roles'
GENRE_KIND = 'archived-armorines-distinct-campaign-shooter-scope'
KINDS = {DEVELOPER_KIND: 'developer', GENRE_KIND: 'genre'}
N64 = ('https://web.archive.org/web/20040826001236id_/'
       'http://www.acclaim.com/company/pressReleases/product/armorinesInStores.html')
PS1 = ('https://web.archive.org/web/20040815190752id_/'
       'http://www.acclaim.com/company/pressReleases/product/ArmorinesPSX.html')
COLOR = 'https://www.videogamemanual.com/gbc/Armorines%20-%20Project%20S.W.A.R.M.%20(USA).pdf'
COLOR_MANUAL_SHA256 = 'f99b7380eea573b8b11104f25546e007f5330ca124268bcafb7818b2cccb595d'
PS_CREDITS = 'https://www.mobygames.com/game/5600/armorines-project-swarm/credits/playstation/'
ACCLAIM_ALIAS = 'ARMORINES IN PROJECT S.W.A.R.M'
N64_PLATFORM = 'The game is currently available for\nthe Nintendo* 64'
COLOR_PLATFORM = 'GAME BOY? COLOR VIDEO GAME SYSTEM.'
DESCRIPTION = (
    'The catalog spans two original Armorines games from Acclaim. On Nintendo 64 and PlayStation, Lewis or Lane '
    'shoots alien insects in first-person missions to stop the invasion of Earth. On Game Boy Color, Sgt. Snider '
    'investigates an outpost on Venus in a separate overhead shooting campaign. Home-console multiplayer '
    'and first-person controls apply only to Nintendo 64 and PlayStation.'
)
VARIANTS = {
    'Nintendo 64': (N64, 'Lewis or Lane defends Earth against invading alien insects in first-person missions', (
        'is a first-person action game that centers on an elite fighting force of Marines charged with saving the world',
        'Gamers will journey with one of two Armorines characters, Private Lewis',
    )),
    'PlayStation': (PS1, 'Lewis or Lane defends Earth against invading alien insects in first-person missions', (
        'Armorines: Project S.W.A.R.M for the PlayStation® game console will arrive in stores beginning today.',
        'an invading swarm of immense alien insects bent on colonizing Earth.',
        'Gamers will journey with one of two Armorines characters, Private Lewis and Private Lane',
    )),
    'Game Boy Color': (COLOR, 'Sgt. Snider investigates the silent Venus outpost in an overhead campaign', (
        'Follow these closely to advance.',
        'Sgt. Snider, to clear the situation on Venus.',
        'Main Weapons can be upgraded through 4 power levels by collecting pickups.',
    )),
}
RAW = {
    'developer': ('[[Acclaim Studios London]]{{efn|Ported to PlayStation by Distinctive Developments. '
                  'The Game Boy Color version was developed by Neon.}}'),
    'genre': '[[First-person shooter]]',
}
VALUES = {
    'developer': ['Acclaim Studios London', 'Distinctive Developments (PlayStation)', 'Neon Software (Game Boy Color)'],
    'genre': ['Shooter'],
}
TRANSCRIBED = 'Armorines - Distinctive Developments'
EXCERPTS = {'developer': 'Armorines in Project S.W.A.R.M was created by Acclaim Studios London',
            'genre': 'is a first-person action game that centers on an elite fighting force of'}


def known_source_kind(platform):
    return 'supplemental-official-manual' if platform == 'Game Boy Color' else 'supplemental-official-product'


def publisher_title(canonical, presented, url, source):
    headings = {N64: "Eliminate Alien Infestation With Acclaim's ", PS1: "Save The Planet From Insect Invasion In Acclaim's "}
    return (canonical == TITLE and ' '.join((presented or '').split()) == ACCLAIM_ALIAS and url in headings
            and headings[url] + ACCLAIM_ALIAS in ' '.join(source.split())
            and ('Armorines:\nProject S.W.A.R.M' if url == N64 else 'Armorines: Project S.W.A.R.M') in source)


def typed_hardware_quote(title, url, platform, quote, visually_reviewed_manual):
    if title not in {TITLE, ACCLAIM_ALIAS}:
        return False
    return ((url, platform, quote) == (N64, 'Nintendo 64', N64_PLATFORM)
            or (visually_reviewed_manual and (url, platform, quote) == (COLOR, 'Game Boy Color', COLOR_PLATFORM)))


def scoped_objective(value):
    return (('nintendo 64' in value or 'n64' in value) and 'playstation' in value and 'game boy color' in value
            and 'earth' in value and 'venus' in value and 'snider' in value
            and ('lewis' in value or 'lane' in value) and ('alien' in value or 'bug' in value))


def verified_claims(artifacts, root):
    from console_manual_ocr import extract_manual_ocr

    if (set(artifacts) != {'n64', 'ps1', 'color', 'psCredits'}
            or artifacts['color']['rawSha256'] != COLOR_MANUAL_SHA256):
        return False
    n64 = archived_text(artifacts['n64'], N64, root)
    ps1 = archived_text(artifacts['ps1'], PS1, root)
    manual = extract_manual_ocr(verified_bytes(artifacts['color'], COLOR, '.pdf', root), [4, 5, 8, 14])
    credits = extract_supplemental_web(verified_bytes(artifacts['psCredits'], PS_CREDITS, '.web.json', root))
    color = ' '.join(manual['text'].split())
    return (
        all(token in n64 for token in ('December 9, 1999', 'has arrived on store shelves',
                    'the Nintendo* 64 and will follow shortly for the PlayStation® game console.', EXCERPTS['developer']))
        and all(token in ' '.join(ps1.split()) for token in ('May 4, 2000', *VARIANTS['PlayStation'][2],
                    'first-person action game'))
        and all(token in color for token in ('Insert the ARMORINES: PROJECT SWARM™ Game Pak',
                    'Sgt. Snider, to clear the situation on Venus.',
                    'NEON SOFTWARE Basic Design Concept Boris Triebel Project Manager Boris Triebel Program Boris Leppin Kaya Memisogly'))
        and sha(manual['text']) == artifacts['color']['textSha256']
        and credits['toolVersion'] == 'openai-search-v1' and credits['finalUrl'] == PS_CREDITS
        and sha(credits['text']) == artifacts['psCredits']['textSha256']
        and all(token in credits['text'] for token in ('## PlayStation credits (2000)',
            TRANSCRIBED, 'Directors | Nigel Little, Keith Birkett', 'Programmers | Nigel Little, Kevin Thacker'))
    )


def field_scope(game, article, box, field, maintained, root):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 1999 or game['platforms'] != DEVICES
                or box['title'] != TITLE or box[field] != RAW[field]):
            return None
        display = ', '.join(VALUES[field]) if field == 'developer' else VALUES[field]
        if maintained['value'] != display or game['developer' if field == 'developer' else 'genres'] != display:
            return None
        kind, = (kind for kind, target in KINDS.items() if target == field)
        proof, = (item for item in maintained['evidence'] if item['kind'] == kind)
        documents = proof['releaseDocuments']
        if (proof['field'] != ('genres' if field == 'genre' else field) or proof['metadataOnly'] is not True
                or proof['values'] != VALUES[field] or proof['sourceUrl'] != N64 or proof['excerpt'] != EXCERPTS[field]
                or proof['basis'] != DESCRIPTION or proof['sourceSha256'] != documents['n64']['rawSha256']
                or proof['fieldSha256'] != sha(RAW[field]) or proof['selectedSourceUrl'] != article['sourceUrl']
                or proof['selectedSourceRevision'] != article['lastRevisionId']
                or proof['selectedSourceSha256'] != article['revisionWikitextSha256']
                or not verified_claims(documents, root)):
            return None
        return VALUES[field], [proof]
    except (KeyError, TypeError, ValueError, OSError, AttributeError):
        return None

