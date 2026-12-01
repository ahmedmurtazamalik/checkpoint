"""Verify Stuntman's exact original console credits and released mobile conversion."""
from datetime import datetime, timezone
import json
import re


GAME_ID = 'wikidata-Q2736071'
TITLE = 'Stuntman'
PLATFORMS = ['PlayStation 2']
SOURCE_PLATFORMS = ['PlayStation 2', 'Game Boy Advance']
MOBILE_PLATFORMS = ['Mobile phone']
MOBILE_KIND = 'exact-released-stuntman-mobile-conversion-v1'
MOBILE_PROOF = 'archived-stuntman-iomo-conversion-v1'
SCOPE_METHOD = 'stuntman-playstation-2-original-v1'
RELEASE_DATE = '2003-07-17'
RAW_HARDWARE = '[[PlayStation 2]], [[Game Boy Advance]]'
RAW_RELEASE = ("'''PlayStation 2'''<br />{{vgrelease|NA|25 June 2002|EU|6 September 2002|AU|13 September 2002}}"
               "'''Game Boy Advance'''<br />{{vgrelease|NA|24 June 2003|AU|4 July 2003|EU|8 August 2003}}")
RAW_DEVELOPER = '[[Ubisoft Reflections|Reflections Interactive]]{{efn|[[VD-dev|Velez & Dubail]] developed the Game Boy Advance version.}}'
SOURCES = {
    'ps2Release': ('https://worthplaying.com/article/2002/6/25/news/4442-infogrames-ships-stuntman-for-playstation2-screens/', 'openai-web'),
    'ps2Review': ('https://www.gamespot.com/reviews/stuntman-review/1900-2872044/', 'openai-web'),
    'gbaReview': ('https://www.gamespot.com/reviews/stuntman-review/1900-6073314/', 'openai-web'),
    'gbaCredits': ('https://www.mobygames.com/game/10214/stuntman/credits/gameboy-advance/', 'openai-web'),
    'mobileDeveloper': ('https://www.youtube.com/watch?v=VtLKs2gsVRQ', 'youtube-video-details'),
    'mobilePortfolio': ('https://glennbroadway.github.io/blog/all-the-games-i-ever-worked-on', 'html'),
    'mobileReview': ('https://www.gamespot.com/reviews/stuntman-review/1900-6094054/', 'openai-web'),
    'mobileRelease': ('https://gamefaqs.gamespot.com/mobile/920370-stuntman/data', 'openai-web'),
}
ORIGINAL_SOURCES = [
    {'sourceUrl': SOURCES['ps2Release'][0], 'platforms': PLATFORMS,
     'basis': 'Infogrames announces the released 2002 PlayStation 2 original by Reflections Interactive.'},
]
EXCLUDED = {
    'name': 'Stuntman (Game Boy Advance adaptation)', 'platforms': ['Game Boy Advance'],
    'relationship': 'separate-adaptation', 'sourceUrl': SOURCES['gbaReview'][0],
    'basis': 'The separately developed handheld release replaces most of the playable movie scenes, emphasizes different stunt patterns, and adds its own link-cable arena.',
}
SCOPE_ROLES = ('ps2Release', 'ps2Review', 'gbaReview', 'gbaCredits')


def video_description(raw):
    html = raw.decode('utf-8')
    match = re.search(r'ytInitialPlayerResponse\s*=\s*(?=\{)', html)
    if not match:
        raise ValueError('Missing source video metadata')
    document, _ = json.JSONDecoder().raw_decode(html[match.end():])
    video = document['videoDetails']
    if (video['videoId'] != 'VtLKs2gsVRQ' or video['title'] != 'Stuntman J2ME Mobile Game 2003'
            or video['author'] != 'Glenn Broadway' or video['channelId'] != 'UCskwUzSLx4bFffE6dDOZc4w'):
        raise ValueError('Wrong IOMO mobile Stuntman video or author')
    return video['shortDescription']


def artifact_text(role, artifact, root):
    from console_reclassified_profiles import ARCHIVE, archived_text, sha

    url, kind = SOURCES[role]
    if artifact['format'] != kind:
        raise ValueError('Wrong Stuntman source format')
    if kind != 'youtube-video-details':
        return archived_text(artifact, url, root)
    raw_hash = artifact['rawSha256']
    relative = ARCHIVE / (sha(url)[:24] + '-' + raw_hash[:12] + '.html')
    path = (root / relative).resolve()
    if (artifact['url'] != url or artifact['path'] != relative.as_posix()
            or not path.is_relative_to((root / ARCHIVE).resolve())
            or datetime.fromisoformat(artifact['acquiredAt']).date() > datetime.now(timezone.utc).date()):
        raise ValueError('Wrong IOMO video archive pointer')
    raw = path.read_bytes()
    if sha(raw) != raw_hash:
        raise ValueError('IOMO video archive bytes changed')
    text = video_description(raw)
    if sha(text) != artifact['textSha256']:
        raise ValueError('IOMO video description changed')
    return text


def developer_credits(original, handheld):
    return all((
        'Infogrames, Inc. has shipped "Stuntman,"' in original and 'for the PS2 computer Entertainment system' in original,
        'Developed by Reflections Interactive Limited' in original,
        '# Stuntman\nMoby ID: 10214' in handheld and '## Game Boy Advance credits (2003)' in handheld,
        'Original Concept (Reflections Interactive) | Martin Edmondson' in handheld,
        'Development: External Production | Fernando Velez, Guillaume Dubail' in handheld,
    ))


def console_adaptation(text):
    gba = text['gbaReview']
    return all((
        developer_credits(text['ps2Release'], text['gbaCredits']),
        'Stuntman for the PlayStation 2 is a very unusual driving game' in text['ps2Review'],
        'Stuntman originally appeared on the PlayStation 2, and it’s made the transition to the Game Boy Advance' in gba,
        'the scenes in the GBA version of Stuntman are different than those found in the PS2 game' in gba,
        'jumping the chimney in A Whoopin’ and A Hollerin’' in gba,
        'you have new scenes to master on the GBA' in gba,
        'Multiple players can compete using link cables' in gba,
    ))


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 2002
                or game['platforms'] != PLATFORMS or maintained['value'] != PLATFORMS
                or game['consoleMetadataReview']['originalFields']['platforms'] != SOURCE_PLATFORMS
                or article['title'] != 'Stuntman (video game)' or box['title'] != TITLE
                or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE or box['developer'] != RAW_DEVELOPER
                or hardware['sourceConsolePlatforms'] != SOURCE_PLATFORMS or hardware['sourceNonConsolePlatforms']
                or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms')):
            return None
        proof, = (item for item in maintained['evidence'] if item.get('sourceMethod') == SCOPE_METHOD)
        if (proof['kind'] != 'original-product-scope-review' or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or not proof['basis'] or proof['platforms'] != PLATFORMS
                or proof['sourceUrl'] != article['sourceUrl'] or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['platformFieldSha256'] != digest(RAW_HARDWARE) or proof['releaseFieldSha256'] != digest(RAW_RELEASE)
                or proof['developerFieldSha256'] != digest(RAW_DEVELOPER)
                or proof['originalSources'] != ORIGINAL_SOURCES or proof['excludedReleases'] != [EXCLUDED]):
            return None
        artifacts = proof['primaryArtifacts']
        if set(artifacts) == set(SCOPE_ROLES) and console_adaptation({
            role: artifact_text(role, artifacts[role], root) for role in SCOPE_ROLES
        }):
            return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['Game Boy Advance'],
                    'metadataOnlyIdentitySources': [],
                    'definition': 'The 2002 PlayStation 2 original and its separately developed handheld adaptation have distinct original gameplay scopes.'}
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return None


def mobile_playable_core(text):
    quote = text['mobileDeveloper']
    dual_role = text['mobilePortfolio'].partition('\nIOMO\n')[2].partition('\nJ2ME Games\n')[2]
    console, mobile, release = (text[role] for role in ('ps2Review', 'mobileReview', 'mobileRelease'))
    films = ('A Whoopin’ and a Hollerin’', 'Blood Oath', 'The Scarab of Lost Souls')
    return all((
        console_adaptation(text),
        'Whilst at IOMO I worked on this mobile version of Stuntman with Nick Reed and Cameron Kerr' in quote,
        'the gameplay of the PS2 original' in quote and 'mobile handsets and was released in 2003' in quote,
        'Stuntman (x3)' in dual_role.splitlines(),
        'The four Stuntman files (movies, really) are linked by codes' in mobile,
        'As in the 2002 console version , you have to drive a series of cars around a movie set, following the instructions of the director.' in mobile,
        all(film in console and film in mobile for film in films),
        '### Stuntman (2003)\nFirst Released\nJul 17, 2003\nPlatforms\nMOBI' in mobile,
        '1. Platform: Mobile' in release and '3. Developer: Iomo' in release
        and '4. Publisher: iFone Limited' in release and '5. Release: July 17, 2003' in release,
    ))


def verify_release(game, quality, entry, root):
    from console_coverage import classify_game
    from console_metadata_quality import DEFAULT_CACHES, source_record
    from console_reclassified_profiles import sha

    sources = entry['releaseSources']
    if set(sources) != set(SOURCES) or entry['releaseDate'] != RELEASE_DATE:
        return False
    if not mobile_playable_core({role: artifact_text(role, sources[role], root) for role in SOURCES}):
        return False
    article, box, errors = source_record(game, DEFAULT_CACHES)
    identity = quality['sourceIdentity']
    if (errors or not article or game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 2002
            or game['platforms'] != PLATFORMS or article['qualityProductSelection'] != 'exact-product-title'
            or box['title'] != TITLE or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE
            or article['sourceUrl'] != identity['sourceUrl'] or article['lastRevisionId'] != identity['sourceRevision']
            or article['revisionWikitextSha256'] != identity['revisionWikitextSha256']
            or entry['platformFieldSha256'] != sha(RAW_HARDWARE) or entry['releaseFieldSha256'] != sha(RAW_RELEASE)):
        return False
    release, = game['consoleExclusivityReview']['relatedReleases']
    return (classify_game(game)['status'] == 'reviewed-non-console-exclusive'
            and release['name'] == TITLE and release['platforms'] == MOBILE_PLATFORMS
            and release['sourceUrl'] == SOURCES['mobileReview'][0] and release['releaseDate'] == RELEASE_DATE
            and release['released'] is True and release['playableCoreGame'] is True
            and release['developer'] == 'IOMO' and release['publisher'] == 'iFone Limited')
