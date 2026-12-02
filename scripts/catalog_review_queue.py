"""Keep the complete metadata research backlog and replay claim-level closure."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from build_catalog import ROOT, load_catalog
from catalog_enrichment import public_url, read_reviews, source_hash
from console_coverage import classify_game, metadata_ready
from console_reclassified_profiles import RECEIPT_FILE, valid as valid_reclassification

QUEUE_PATH = ROOT / 'scripts/metadata-review-backlog.json'
PRODUCT_ROLE_PATH = ROOT / 'scripts/gameplay-product-role-reviews.json'
GAMEPLAY = 'gameplay'
RELEASE = 'release-platform'
RETAINED = 'retained-platforms'
CONSOLE = 'console-profile'
KINETIC_NOVEL = 'kinetic-visual-novel'
AV_INSTALLATION = 'interactive-audiovisual-installation'
DIGITAL_PUBLICATION = 'standalone-digital-publication'
CREATION_PLATFORM = 'user-created-experience-platform'
PUBLISHED_VIDEO = 'published-video'
IMMERSIVE_PRESENTATION = 'immersive-presentation'
ACHIEVEMENT_COUNTDOWN = 'passive-achievement-countdown'
NON_GAME_ROLES = {'software-tool', 'board-game-companion', 'linear-vr-film', KINETIC_NOVEL, AV_INSTALLATION,
                  DIGITAL_PUBLICATION, CREATION_PLATFORM, PUBLISHED_VIDEO, IMMERSIVE_PRESENTATION,
                  ACHIEVEMENT_COUNTDOWN}
KINETIC_FORMAT = re.compile(
    r'\b(?:kinetic(?: visual)? novel|linear visual novel|visual novel game without player selections)\b',
    re.IGNORECASE,
)
KINETIC_INPUT_LIMIT = re.compile(
    r"\b(?:no (?:choices|gameplay|branching (?:paths|routes)|[\"“]?routes)|"
    r"(?:does not|doesn['’]t) offer (?:any )?choices|"
    r"cannot choose the fate of the characters|"
    r"(?:just|only) (?:click|tap) to (?:progress|advance))\b", re.IGNORECASE,
)
VISUAL_NOVEL_FORMAT = re.compile(
    r'\b(?:visual|interactive) novels?\b|ノベルゲーム|ビジュアルノベル|视觉小说|AVG小短剧|校园爱情的衍生剧|'
    r'第一个短篇小说系列',
    re.IGNORECASE,
)
NOVEL_READING_CONTROLS = re.compile(
    r'\b(?:read the texts? by left clicks or Enter keys|save / load / auto / skip / history|'
    r'skip q\.save q\.load save load auto option|history skip auto save prefs|q\.load save skip auto options|'
    r'completed this \(English Chapter 1\) story and can confirm that at a reasonably fast auto-read speed)\b|'
    r'左クリックまたは\[Enter\]で進行します|本游戏的演出编排为自动模式进行了最优化|开自动看一遍都不用动手|'
    r'如果全流程靠自动大概应该15小时左右|可以解放双手的自动播放功能，快进和回顾功能|'
    r'只用一直点着鼠标就能二十分钟通关|クリックすることで続きの文章が表示される|'
    r'自动放映在某些场景转换时会暂停|no choices needed\. Just click to end|只需要按空格就好|'
    r'按f键10秒过游戏|按ctrl一分钟就过去',
    re.IGNORECASE,
)
NOVEL_READING_ONLY = re.compile(
    r'\b(?:no choices(?: or branch(?:es|ing))?|no branching plot)\b|選択肢や分岐もなく、ひたすらテキストを読んでいく|'
    r'游戏采取篇章式，没有选项，攻略完一个人物方可开启下一篇章|没有分支选项，27个成就，单周目7小时通关|'
    r'没有选项，纯视觉小说|游戏内没有任何选项，就真的只是视觉小说|没有选项，玩家没有选择的余地|'
    r'没有选择向，即没有多种结局|нет никакого выбора, нет разнообразия концовок|'
    r'(?:无|没有)任何分支选项|无选项的纯视觉小说|只要好好观赏游戏内容就可以了没选项|'
    r'the only input the game requires is for you to click once on each "episode"',
    re.IGNORECASE,
)
NOVEL_READING_REPORTS = {1057680: 'https://www.cngal.org/articles/index/143'}
NOVEL_ISSUER_ARTICLES = {
    1263610: {
        'reading-format': 'https://note.com/ryodist/n/nf6c706fde243',
        'reading-controls': 'https://note.com/ryodist/n/n7c73b2e6dd0c',
    },
}
BADGE_COUNTDOWN_USE = re.compile(r'\bstart up to idle in the background and get the achievements\b', re.IGNORECASE)
BADGE_COUNTDOWN_OBSERVATION = re.compile(
    r'black screen which counts down achievements|unicolor screen a countdown runs down from 5k cheevos to zero',
    re.IGNORECASE,
)
INSTALLATION_FORMAT = re.compile(r'\b(?:art installation|art showcase|musical environment)\b', re.IGNORECASE)
INSTALLATION_GOAL_SCOPE = re.compile(
    r'\b(?:not to win, (?:lose|loose),? or compete|'
    r'rather than [^.!?]{0,120}\bpresenting objectives, puzzles, and challenges like a game|'
    r'is an experience, not a game or a demo)\b', re.IGNORECASE,
)
INSTALLATION_INTERACTION = re.compile(
    r'\b(?:fly freely|step into a painting|connect(?:ing)? the dots|'
    r'connect(?:ing)? (?:sounds|gems)|wander the museum)\b', re.IGNORECASE,
)
PUBLICATION_FORMAT = re.compile(r'\b(?:digital comic|digital (?:art |design )?book|animated graphic novel)\b',
                                re.IGNORECASE)
PUBLICATION_READER_USE = re.compile(
    r'\b(?:comic reader|book viewer|turn (?:the |each )?pages?|'
    r'(?:read|view|screencapped) every page|read via our Steam app|'
    r'use the contents page to fast-track back to it|'
    r'click when you are done reading one set of dialogue to move on to the next)\b', re.IGNORECASE,
)
PLATFORM_FORMAT = re.compile(
    r'\b(?:scripting sandbox without predefined goals|human co-experience platform|3D virtual world)\b',
    re.IGNORECASE,
)
PLATFORM_AUTHORED_CONTENT = re.compile(
    r'\b(?:game\s?modes created by other players|entirely user-generated|user-created world)\b', re.IGNORECASE,
)
PLATFORM_CLIENT_USE = re.compile(
    r'\b(?:create and host your very own experience|allows users to explore 3D digital worlds|'
    r'enter the virtual world)\b', re.IGNORECASE,
)
PRESENTATION_EVIDENCE = {
    'narrated-diary': {
        'format': ('虚构的声音日记的形式', None),
        'visitor-use': ('游戏仅有选择章节跟离开，没有操作',
                        'https://steamcommunity.com/profiles/76561198353873501/recommended/1021850/'),
        'observed-build': ('2019.2.27的版本', 'https://steamcommunity.com/profiles/76561198353873501/recommended/1021850/'),
        'presented-content': ('19个章节', None),
        'released-ending': ('暂时没有交互式选项，目前只有一个结局',
                            'https://steamcommunity.com/profiles/76561198383309338/recommended/1021850/'),
        'public-build': ('3599677', 'https://api.steamcmd.net/v1/info/1021850'),
        'public-manifest': ('4500343965409351703', 'https://api.steamcmd.net/v1/info/1021850'),
    },
    'real-time-countdown-show': {
        'format': ("real time New Year's Eve simulator", None),
        'visitor-use': ('it turns your keyboard into a simple midi keyboard',
                        'https://steamcommunity.com/id/deviationtv/recommended/1204270/'),
        'presented-content': ('New Year countdown and fireworks', None),
    },
    'recorded-interview-series': {
        'format': ('3D rendered, interactive talk show', None),
        'visitor-use': ('explore the fire watchtower in room-scale', None),
        'presented-content': ('capture performances and distribute them',
                              'https://media.gdcvault.com/gdc2017/Presentations/Building%20the%20FOOture.pdf#page=6'),
    },
    'film-and-historical-tour': {
        'format': ('both an immersive film and a virtual visit', None),
        'visitor-use': ('explore the cave by torchlight', None),
        'presented-content': ('with a brief narrative at each location',
                              'https://openarchive.usn.no/usn-xmlui/bitstream/handle/11250/3161032/'
                              'PhD_215_Ta_Online.pdf?isAllowed=y&sequence=7'),
    },
    'guided-educational-tour': {
        'format': ('educational tour of the ISS space station', 'https://www.thehouseoffables.com/en/projects/isstour/'),
        'visitor-use': ('moving between 8 modules', None),
        'presented-content': ('ESA holds all rights to the photos and videos used', None),
    },
    'virtual-painting-gallery': {
        'format': ('a gallery where you can get the feeling of being inside famous paintings', None),
        'visitor-use': ('movement is restricted in the experience', None),
        'presented-content': ('this is not a game', None),
    },
    'immersive-journalism': {
        'format': ('immersive journalism experiences', None),
        'visitor-use': ('walk on top of a radioactive waste repository', None),
        'presented-content': ('this is a narrative VR experience', None),
    },
    'virtual-walking-tour': {
        'format': ('a doorway connecting familiar Japanese scenery', None),
        'visitor-use': ('only teleportation move is supported', None),
        'presented-content': ('a 3-minute walk in Japan', None),
    },
    'walkable-painting': {
        'format': ('an immersive virtual reality environment', None),
        'visitor-use': ('the only alloted controls are for movement',
                        'https://steamcommunity.com/id/DeathlessVoid/recommended/482390/'),
        'presented-content': ('enjoy his iconic sunflowers in 3 dimensions', None),
    },
    'gaze-directed-painting': {
        'format': ('a virtual reality experience from The Dali Museum', None),
        'visitor-use': ('it relies solely on gaze movement',
                        'https://steamcommunity.com/id/DeathlessVoid/recommended/591360/'),
        'presented-content': ('as you explore Dali\'s painting', None),
    },
    'room-scale-museum': {
        'format': ('explore a virtual museum in room-scale VR', None),
        'visitor-use': ('roomscale VR lets you walk around', None),
        'presented-content': ('informative holographic plaques are placed next to each piece of art', None),
    },
    'photogrammetry-tour': {
        'format': ('real world locations into VR', None),
        'visitor-use': ('walk through the desolate vastness of Death Valley', None),
        'presented-content': ('guided tour audio and photos to interact with',
                              'https://steamcommunity.com/id/mjstrwy/recommended/452710/'),
    },
    'environment-showcase': {
        'format': ('discover four iconic environments from Deus Ex', None),
        'visitor-use': ('a series of VR environments that are not interactive, but completely explorable',
                        'https://steamcommunity.com/id/goyoelburro2/recommended/526180/'),
        'presented-content': ('a selection of 3D models of main characters and NPCs', None),
    },
    'fantasy-coaster-ride': {
        'format': ('an extremely realistic roller coaster simulator', None),
        'visitor-use': ('just sit and stare at the screen until it starts moving',
                        'https://steamcommunity.com/id/Talk-Nerdy-To-Me/recommended/663190/'),
        'presented-content': ('this unforgettable ride through magical grounds of Fantasy Land', None),
    },
    'medieval-coaster-ride': {
        'format': ('take a ride in the iconic rollercoaster', None),
        'visitor-use': ('look at the left to start Rift Coaster HD',
                        'https://steamcommunity.com/profiles/76561197965160538/recommended/663200/'),
        'presented-content': ('explore the medieval city while riding on the castle walls', None),
    },
    'promotional-showcase': {
        'format': ('a branded VR experience created by The Pulse', None),
        'visitor-use': ('movement is roomscale with a point to touch to move to next area',
                        'https://steamcommunity.com/id/Running-Target/recommended/612790/'),
        'presented-content': ('gaze activated and triggered interactions', None),
    },
    'orbital-viewing-sequence': {
        'format': ('a virtual experience that place the player in the position of a stranded astronaut', None),
        'visitor-use': ('the game begins with you opening a hatch',
                        'https://steamcommunity.com/id/sbenrap/recommended/547040/'),
        'presented-content': ('the remainder of the game floating in space looking at Earth',
                              'https://steamcommunity.com/id/sbenrap/recommended/547040/'),
    },
    'audiovisual-journey': {
        'format': ('a visionary music driven VR journey', None),
        'visitor-use': ('lets you paint beautiful and spectacular particle streams', None),
        'presented-content': ('the time the music fades and the lights go out',
                              'https://steamcommunity.com/id/ion_flux/recommended/928300/'),
    },
    'open-water-sailing-simulation': {
        'format': ('this FREE experience lets you test your sailing skills', None),
        'visitor-use': ('you can control the direction of the sailboat with the tiller',
                        'https://steamcommunity.com/id/AlconburyBlues/recommended/579050/'),
        'presented-content': ('you\'re really sailing in place',
                              'https://steamcommunity.com/id/FastLawyer/recommended/579050/'),
    },
    'ambient-tree-simulation': {
        'format': ('be a tree with no responsibilities other than to exist', None),
        'visitor-use': ('rotate view', None),
        'presented-content': ('watch the sun and the moon taking turns illuminating the tree',
                              'https://steamcommunity.com/profiles/76561198325448704/recommended/1282090/'),
    },
    'meditative-tree-display': {
        'format': ('be a tree with no responsibilities other than to exist', None),
        'visitor-use': ('you can toggle the music on and off',
                        'https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=1043500&count=100&maxlength=0'),
        'presented-content': ('u r just a tree in the middle of a meadow',
                              'https://steamcommunity.com/profiles/76561198113953843/recommended/1043500/'),
    },
    'animated-manga-presentation': {
        'format': ('a unique and brand new manga experience for VR', None),
        'visitor-use': ('separate frames that allow multiple viewing angles', None),
        'presented-content': ('just observe as panels come into and out of focus',
                              'https://steamcommunity.com/id/jordanthompson/recommended/692360/'),
    },
}
HISTORICAL_PRODUCT_ROLE_SOURCES = {
    'software-tool': {
        'Q1314490': {'https://web.archive.org/web/20000308124335id_/http://www.elecbyte.com/games/mugen/index.html'},
    },
    CREATION_PLATFORM: {
        'Q692989': {
            'https://www.sec.gov/Archives/edgar/data/1315098/000119312521075435/d87104d424b4.htm',
            'https://hbr.org/2022/03/the-ceo-of-roblox-on-scaling-community-sourced-innovation',
        },
        'Q106827': {
            'https://lindenlab.com/press-release/second-life-celebrates-10-year-anniversary',
            'https://lindenlab.com/press-release/second-life-debuts-virtual-book-tours',
        },
    },
}


def initial_backlog(games, reviews):
    """Capture the open profiles from the maintained queues before new review."""
    by_id = {game['id']: game for game in games}
    other_ids = {g['id'] for g in games
                 if g.get('steamId') or classify_game(g)['status'] != 'reported-console-only'}
    reviewed_gameplay = {e['id'] for e in reviews['gameplay-reviews.json']['entries']}
    reviewed_platforms = {e['id'] for e in reviews['platform-reviews.json']['entries'] if e['mode'] == 'replace'}
    pending_gameplay = other_ids - reviewed_gameplay
    pending_platforms = other_ids - reviewed_platforms
    platform_audit = reviews['release-platform-enrichment.json']['audit']
    pending = {
        CONSOLE: {g['id']: True for g in games if g['id'] not in other_ids and not metadata_ready(g)},
        GAMEPLAY: {e['id']: e['reason'] for e in reviews['gameplay-enrichment.json']['unresolved']
                   if e['id'] in pending_gameplay},
        RELEASE: {e['id']: {'reason': e['reason'], 'platforms': by_id[e['id']]['platforms']}
                  for e in platform_audit['unresolved'] if e['id'] in pending_platforms},
        RETAINED: {e['id']: e['platforms'] for e in platform_audit['retainedPlatformReviewQueue']
                   if e['id'] in pending_platforms},
    }
    return {scope: dict(sorted(entries.items())) for scope, entries in pending.items()}


def matching_review(game, entry):
    fingerprint = source_hash(game)
    if not entry or entry.get('sourceDescriptionSha256') != fingerprint:
        return False
    steam_product = game.get('steamProductReview') or {}
    if steam_product:
        original = steam_product.get('originalFields') or {}
        return (steam_product.get('sourceDescriptionSha256') == fingerprint
                and entry.get('steamId') == game.get('steamId')
                and entry.get('name') == original.get('name') and entry.get('year') == original.get('year'))
    if entry.get('name') != game['name']:
        return False
    if entry.get('year') == game.get('year'):
        return True
    correction = game.get('consoleMetadataReview') or {}
    original = correction.get('originalIdentity') or {}
    original_fields = correction.get('originalFields') or {}
    return (correction.get('entryId') == game['id'] and correction.get('sourceDescriptionSha256') == fingerprint
            and original.get('name') == game['name'] and 'year' in original_fields
            and original_fields['year'] == original.get('year') == entry.get('year'))


def gameplay_support(game, entry):
    if game.get('productType') == 'Video' or not matching_review(game, entry):
        return False
    receipt = entry.get('queueReview')
    if not isinstance(receipt, dict) or receipt.get('scope') != GAMEPLAY:
        return False
    url = receipt.get('objectiveSourceUrl')
    evidence = entry.get('evidence') or []
    found = {tag for item in evidence if public_url(item.get('sourceUrl')) and (item.get('excerpt') or item.get('basis'))
             for tag in item.get('tags', [item.get('tag')])}
    tags = set(entry.get('addTags') or []) | set(receipt.get('confirmedTags') or [])
    return (public_url(url) and bool(receipt.get('objective')) and bool(receipt.get('objectiveEvidence'))
            and bool(tags) and tags <= found and tags <= set(game.get('tags') or []))


def product_role_support(game, entry):
    if (not matching_review(game, entry) or entry.get('kind') not in NON_GAME_ROLES
            or not entry.get('purpose') or not entry.get('reason')):
        return False
    steam_id = game.get('steamId')
    wikidata = (game.get('externalIds') or {}).get('wikidata')
    historical_sources = HISTORICAL_PRODUCT_ROLE_SOURCES.get(entry['kind'], {}).get(wikidata, set())
    if steam_id:
        if steam_id != entry.get('steamId'):
            return False
    elif (entry.get('steamId') is not None or game['id'] != f'wikidata-{wikidata}'
            or wikidata != entry.get('wikidata') or not historical_sources):
        return False
    sources = entry.get('sources')
    if not isinstance(sources, list) or not sources:
        return False
    video_evidence = {}
    if entry['kind'] == PUBLISHED_VIDEO:
        correction = game.get('steamProductReview') or {}
        video_evidence = correction.get('productRoleEvidence') or {}
        if (game.get('productType') != 'Video' or correction.get('kind') != 'parent-video'
                or game.get('parentSteamId') != entry.get('parentSteamId')
                or video_evidence.get('kind') != 'animated-short' or not video_evidence.get('supportUrl')):
            return False
    exact_product_url = False
    role_requirements = {
        KINETIC_NOVEL: {'format': (KINETIC_FORMAT, True), 'interaction-limit': (KINETIC_INPUT_LIMIT, False)},
        ACHIEVEMENT_COUNTDOWN: {'passive-launch': (BADGE_COUNTDOWN_USE, True),
                                'countdown-observation': (BADGE_COUNTDOWN_OBSERVATION, True)},
        AV_INSTALLATION: {'format': (INSTALLATION_FORMAT, True), 'goal-scope': (INSTALLATION_GOAL_SCOPE, True),
                          'interaction': (INSTALLATION_INTERACTION, True)},
        DIGITAL_PUBLICATION: {'format': (PUBLICATION_FORMAT, True), 'reader-use': (PUBLICATION_READER_USE, True)},
        CREATION_PLATFORM: {'format': (PLATFORM_FORMAT, True), 'authored-content': (PLATFORM_AUTHORED_CONTENT, True),
                            'client-use': (PLATFORM_CLIENT_USE, True)},
    }.get(entry['kind'], {})
    presentation_evidence = {}
    if entry['kind'] == IMMERSIVE_PRESENTATION:
        presentation = entry.get('presentationKind')
        if not isinstance(presentation, str) or presentation not in PRESENTATION_EVIDENCE:
            return False
        if presentation == 'narrated-diary' and steam_id != 1021850:
            return False
        presentation_evidence = PRESENTATION_EVIDENCE[presentation]
        role_requirements = {
            scope: (re.compile(r'\b' + re.escape(excerpt) + r'\b', re.IGNORECASE), other_url is None)
            for scope, (excerpt, other_url) in presentation_evidence.items()
        }
    if entry['kind'] == CREATION_PLATFORM:
        if not isinstance(entry.get('year'), int):
            return False
        role_requirements['release-origin'] = (re.compile(rf'\b{entry["year"]}\b'), True)
    required_scopes = [set(role_requirements)]
    if entry['kind'] == KINETIC_NOVEL:
        reading_evidence = {'reading-format': (VISUAL_NOVEL_FORMAT, True),
                            'reading-controls': (NOVEL_READING_CONTROLS, True),
                            'reading-only': (NOVEL_READING_ONLY, True)}
        required_scopes.append(set(reading_evidence))
        role_requirements.update(reading_evidence)
    supported_scopes = set()
    app_id = str(steam_id)
    for source in sources:
        if not isinstance(source, dict):
            return False
        excerpt = source.get('excerpt')
        if (not public_url(source.get('url')) or not source.get('section') or not isinstance(excerpt, str)
                or not excerpt.strip() or source.get('excerptSha256') != hashlib.sha256(excerpt.encode()).hexdigest()):
            return False
        parsed = urlsplit(source['url'])
        paths = parsed.path.strip('/').split('/')
        exact_steam_url = (steam_id and parsed.hostname == 'store.steampowered.com' and len(paths) >= 2
                           and (paths[:2] == ['app', app_id]
                                or (paths[0] == 'eula' and paths[1].startswith(app_id + '_eula_'))))
        exact_source = exact_steam_url or (not steam_id and source['url'] in historical_sources)
        if video_evidence:
            exact_source = source['url'] == video_evidence['supportUrl'] and excerpt == f"Steam Support - {game['name']}"
            if (source['url'] == video_evidence.get('url') and excerpt == video_evidence.get('excerpt')):
                supported_scopes.add('video-format')
        exact_product_url = exact_product_url or bool(exact_source)
        scope = source.get('scope')
        if isinstance(scope, str) and scope in role_requirements:
            pattern, exact_required = role_requirements[scope]
            if scope in presentation_evidence and not exact_required and source['url'] != presentation_evidence[scope][1]:
                continue
            exact_first_hand_review = (steam_id and parsed.hostname == 'steamcommunity.com'
                                       and len(paths) == 4 and paths[0] in {'id', 'profiles'}
                                       and paths[2:] == ['recommended', app_id])
            exact_reader_app = (entry['kind'] == DIGITAL_PUBLICATION and scope == 'reader-use' and steam_id
                                and (exact_first_hand_review or (parsed.hostname == 'steamcommunity.com'
                                                                and paths[:2] == ['app', app_id])))
            exact_countdown_report = (entry['kind'] == ACHIEVEMENT_COUNTDOWN and scope == 'countdown-observation'
                                      and exact_first_hand_review)
            exact_novel_source = False
            if entry['kind'] == KINETIC_NOVEL and steam_id:
                if scope == 'reading-format':
                    exact_novel_source = (parsed.hostname == 'api.steampowered.com'
                                          and paths == ['ISteamNews', 'GetNewsForApp', 'v2']
                                          and parse_qs(parsed.query).get('appid') == [app_id])
                elif scope == 'reading-controls':
                    exact_novel_source = (exact_first_hand_review or (
                                          parsed.hostname in {'shared.akamai.steamstatic.com',
                                                              'shared.fastly.steamstatic.com'}
                                          and paths[:4] == ['store_item_assets', 'steam', 'apps', app_id]
                                          and len(paths) == 5 and re.fullmatch(r'ss_[a-f0-9]+\.[\w.]+', paths[4])))
                elif scope == 'reading-only':
                    exact_novel_source = (source['url'] == NOVEL_READING_REPORTS.get(steam_id)
                                          or exact_first_hand_review
                                          or (parsed.hostname == 'steamcommunity.com'
                                              and paths == ['app', app_id, 'reviews']))
                issuer_url = NOVEL_ISSUER_ARTICLES.get(steam_id, {}).get(scope)
                exact_novel_source = exact_novel_source or source['url'] == issuer_url
            if entry['kind'] == ACHIEVEMENT_COUNTDOWN and scope == 'countdown-observation':
                exact_source = exact_countdown_report
            if (exact_source or exact_reader_app or exact_novel_source or not exact_required) and pattern.search(excerpt):
                supported_scopes.add(scope)
    return (exact_product_url and any(scopes <= supported_scopes for scopes in required_scopes)
            and (not video_evidence or 'video-format' in supported_scopes))


def platform_support(game, entry, claim, scope):
    if not matching_review(game, entry) or scope not in (entry.get('queueReview') or []):
        return False
    confirmed, excluded = set(), set()
    for source in entry.get('sources') or []:
        if not public_url(source.get('url')) or not source.get('basis'):
            return False
        confirmed.update(source.get('platforms') or [])
        excluded.update(source.get('excludedPlatforms') or [])
    current = set(game.get('platforms') or [])
    if confirmed & excluded or excluded & current:
        return False
    if scope == RETAINED:
        return set(claim) <= (confirmed & current) | excluded
    # Imported platform labels sometimes contain a nonbreaking space.
    reviewed_labels = {' '.join(platform.split()) for platform in current | excluded}
    previous = {' '.join(platform.split()) for platform in claim['platforms']}
    return (entry.get('mode') == 'replace' and current == set(entry.get('platforms') or [])
            and bool(current) and current <= confirmed and previous <= reviewed_labels)


def configuration_release_support(game, parent, claim, parent_review, parent_claim):
    """Replay the exact Valve configuration alias before closing its release claim."""
    from copy import deepcopy
    from steam_product_reviews import REVIEW_PATH, apply_steam_product_reviews

    provenance = game.get('steamProductReview') or {}
    if (game.get('id') != 'steam-33229' or not parent or parent.get('steamId') != 33220
            or parent.get('platforms') != ['Windows', 'Xbox 360'] or not parent_claim
            or not platform_support(parent, parent_review, parent_claim, RELEASE)
            or provenance.get('kind') != 'configuration-alias' or game.get('productType') != 'Config'
            or game.get('parentSteamId') != 33220 or game.get('platforms') != []
            or (provenance.get('originalFields') or {}).get('platforms') != claim.get('platforms')):
        return False
    try:
        document = json.loads(REVIEW_PATH.read_text(encoding='utf-8'))
        entry, = (row for row in document['entries'] if row['id'] == game['id'] and row.get('kind') == 'configuration-alias')
        replay = deepcopy(game)
        apply_steam_product_reviews([replay, deepcopy(parent)], {**document, 'entries': [entry]})
        return replay == game
    except (KeyError, OSError, TypeError, ValueError):
        return False


def review_progress(backlog, games, reviews, console_entries, *, reclassifications=None, console_ledger=None,
                    product_roles=None):
    if backlog.get('version') != 1:
        raise ValueError('Unrecognized metadata review backlog version')
    by_id = {g['id']: g for g in games}
    if len(by_id) != len(games):
        raise ValueError('Metadata progress requires unique stable game IDs')
    completed_legacy = set(backlog.get('completedLegacyConsoleReviews', []))
    queued_ids = {identity for claims in backlog['claims'].values() for identity in claims}
    if not completed_legacy <= queued_ids or any(
        identity not in by_id or by_id[identity].get('steamId')
        for identity in completed_legacy
    ):
        raise ValueError('Completed legacy console reviews must reference queued non-Steam records')
    accepted_gaps = {scope: set(identities) for scope, identities in backlog.get('acceptedReviewGaps', {}).items()}
    if any(scope not in backlog['claims'] or not identities <= backlog['claims'][scope].keys()
           for scope, identities in accepted_gaps.items()):
        raise ValueError('Accepted review gaps must reference existing queued claims')
    gameplay = {e['id']: e for e in reviews['gameplay-reviews.json']['entries']}
    platforms = {e['id']: e for e in reviews['platform-reviews.json']['entries']}
    console = {e['gameId']: e for e in console_entries}
    reclassified = reclassifications or {}
    non_game_products = product_roles or {}
    profiles = {}
    claim_counts = Counter()
    for scope, claims in backlog['claims'].items():
        for identity, claim in claims.items():
            game = by_id.get(identity)
            if game is None:
                raise ValueError(f'Missing queued profile identity: {identity}')
            gameplay_disposition = release_disposition = None
            if scope == CONSOLE:
                proof = console.get(identity, {})
                import console_kingdom_hearts_coded_profile as coded
                closed = (metadata_ready(game) and proof.get('sourceDescriptionSha256') == source_hash(game)
                          and proof.get('reviewedGameplay', {}).get('status') == 'ready'
                          and proof.get('quality', {}).get('readyForAuthoring') is True
                          and not proof.get('quality', {}).get('holds'))
                if identity == coded.GAME_ID:
                    closed = coded.valid(game, proof, console_ledger, ROOT)
                if not closed and identity in reclassified:
                    closed = valid_reclassification(game, proof, reclassified[identity],
                                                    root=ROOT, metadata_reviews=console_ledger)
            elif scope == GAMEPLAY:
                closed = gameplay_support(game, gameplay.get(identity))
                if not closed and product_role_support(game, non_game_products.get(identity)):
                    closed = True
                    gameplay_disposition = 'no-standalone-gameplay'
            elif scope in (RELEASE, RETAINED):
                closed = platform_support(game, platforms.get(identity), claim, scope)
                if (not closed and scope == RELEASE and configuration_release_support(game, by_id.get('steam-33220'),
                        claim, platforms.get('steam-33220'), claims.get('steam-33220'))):
                    closed = True
                    release_disposition = 'no-independent-release'
            else:
                raise ValueError(f'Unknown review scope: {scope}')
            profile = profiles.setdefault(identity, {'name': game['name'], 'pending': {}, 'reviewed': []})
            if closed:
                profile['reviewed'].append(scope)
                if gameplay_disposition:
                    profile['gameplayDisposition'] = gameplay_disposition
                if release_disposition:
                    profile['releaseDisposition'] = release_disposition
            elif (scope == CONSOLE and identity in completed_legacy) or identity in accepted_gaps.get(scope, ()):
                profile.setdefault('acceptedGaps', {})[scope] = claim
            else:
                profile['pending'][scope] = claim
                claim_counts[scope] += 1
    open_ids = {identity for identity, profile in profiles.items() if profile['pending']}
    open_console = len(open_ids.intersection(backlog['claims'][CONSOLE]))
    for identity, profile in profiles.items():
        if not profile['pending'] and (identity in completed_legacy or profile.get('acceptedGaps')):
            profile['reviewStatus'] = 'complete'
    return {
        'profiles': len(profiles),
        'reviewedProfiles': sum(not profile['pending'] and not profile.get('acceptedGaps') for profile in profiles.values()),
        'completedProfiles': len(profiles) - len(open_ids),
        'completedLegacyConsoleReviews': len(completed_legacy - open_ids),
        'openConsoleProfiles': open_console, 'openOtherProfiles': len(open_ids) - open_console,
        'openClaims': dict(sorted(claim_counts.items())),
        'records': dict(sorted(profiles.items())),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', type=Path, default=ROOT / 'dist/data/games.json.gz')
    parser.add_argument('--output', type=Path, help='Write all per-profile claims and their status as JSON')
    args = parser.parse_args()
    backlog = json.loads(QUEUE_PATH.read_text(encoding='utf-8'))
    console = load_catalog(ROOT / 'scripts/console-metadata-quality.json.gz')
    receipt_path = ROOT / RECEIPT_FILE
    reclassifications, console_ledger = {}, None
    if receipt_path.exists():
        receipt = load_catalog(receipt_path)
        if receipt.get('version') != 1:
            raise ValueError('Unrecognized console reclassification ledger version')
        reclassifications = {entry['id']: entry for entry in receipt['entries']}
        if len(reclassifications) != len(receipt['entries']) or not reclassifications.keys() <= backlog['claims'][CONSOLE].keys():
            raise ValueError('Console reclassifications must reference distinct frozen console profiles')
        console_ledger = load_catalog(ROOT / 'scripts/console-metadata-reviews.json')
    product_roles = {}
    if PRODUCT_ROLE_PATH.exists():
        roles = load_catalog(PRODUCT_ROLE_PATH)
        if roles.get('version') != 1:
            raise ValueError('Unrecognized gameplay product role ledger version')
        product_roles = {entry['id']: entry for entry in roles['entries']}
        if len(product_roles) != len(roles['entries']) or not product_roles.keys() <= backlog['claims'][GAMEPLAY].keys():
            raise ValueError('Product role reviews must reference distinct frozen gameplay profiles')
    progress = review_progress(backlog, load_catalog(args.catalog), read_reviews(), console['entries'],
                               reclassifications=reclassifications, console_ledger=console_ledger,
                               product_roles=product_roles)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(progress, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in progress.items() if key != 'records'}, indent=2))


if __name__ == '__main__':
    main()
