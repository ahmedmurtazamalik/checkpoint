"""Replay closure of a formerly console-only profile with a released non-console edition."""

from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
import re

from console_coverage import classify_game
from console_metadata_quality import (
    DEFAULT_CACHES, assess_game, extract_supplemental_html, extract_supplemental_pdf,
    load_module, merge_validated_review, source_record,
)
from console_supplement_web import extract_supplemental_web


RECEIPT_FILE = Path('scripts/console-reclassified-profiles.json')
ARCHIVE = Path('.cache/console-expansion-3/supplemental/raw')
YUME_ID = 'wikidata-Q597005'
YUME_SOURCES = {
    'compatibility': 'https://www.elecom.co.jp/support/list/gamepad/irevo/konami/konami.pdf#page=1',
    'controller': 'https://www.elecom.co.jp/products/JC-U1412TBK.html',
    'retrospective': 'https://game.watch.impress.co.jp/docs/kikaku/1546206-3.html',
    'distribution': 'https://game.watch.impress.co.jp/docs/20060314/irevo.htm',
}
YUME_FORMATS = {'compatibility': 'openai-web-pdf', 'controller': 'openai-web',
                'retrospective': 'html', 'distribution': 'html'}
UNTIL_DAWN_ID = 'wikidata-Q7897632'
UNTIL_DAWN_SOURCES = {
    'original': 'https://store.playstation.com/en-us/product/UP9000-CUSA00359_00-UNTILDAWN0000001',
    'relation': 'https://blog.playstation.com/2024/08/14/until-dawn-rebuilt-and-enhanced-for-ps5-and-pc-launches-october-4/',
    'ps5': 'https://store.playstation.com/en-us/concept/10007897/',
    'windows': 'https://store.steampowered.com/api/appdetails?appids=2172010&cc=us&l=en',
    'released-review': 'https://www.pcgamer.com/games/horror/until-dawn-review/',
}
CLONE_WARS_ID = 'wikidata-Q55232'
XBOX_PC_LAUNCH = 'https://news.xbox.com/en-us/2026/11/12/25-original-xbox-games-now-available-on-pc/'
CLONE_WARS_SOURCES = {
    'launch': XBOX_PC_LAUNCH,
    'xbox': 'https://www.xbox.com/en-us/games/store/star-wars-the-clone-wars/9n0rphxhhm4t',
    'playstation': 'https://store.playstation.com/en-us/concept/10010584',
}
CLONE_WARS_ORIGINAL_DEVICES = ['GameCube', 'PlayStation 2', 'Xbox']
CLONE_WARS_PS_CLASSICS = ['PlayStation 4', 'PlayStation 5']


def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def compatibility_text(raw, url):
    document = json.loads(raw)
    response = document['responseText']
    opens = re.findall(r'Source: open\((\{[^\n]*?\})\)', response)
    if (document['provider'] != 'openai-web' or document['sourceUrl'] != url
            or document['request'] != {'open': [{'ref_id': url}]}
            or len(opens) != 1 or json.loads(opens[0])['ref_id'] != url
            or response.splitlines()[0].strip() != f'({url})'
            or 'Content type: application/pdf; Number of pages: 2;' not in response):
        raise ValueError('Exact PDF retrieval receipt required')
    return '\n'.join(line for line in response.splitlines() if re.match(r'^L\d+@P[01](?:-[01])?: ', line))


def archived_text(artifact, url, root):
    extension = {'html': '.html', 'dated-html': '.html', 'openai-web': '.web.json', 'openai-web-pdf': '.web.json',
                 'steam-appdetails': '.json', 'pdf': '.pdf'}[artifact['format']]
    raw_hash = artifact['rawSha256']
    relative = ARCHIVE / (sha(url)[:24] + '-' + raw_hash[:12] + extension)
    path = (root / relative).resolve()
    acquired = datetime.fromisoformat(artifact['acquiredAt']).date()
    if (artifact['url'] != url or artifact['path'] != relative.as_posix()
            or not path.is_relative_to((root / ARCHIVE).resolve()) or acquired > datetime.now(timezone.utc).date()):
        raise ValueError('Invalid exact release archive pointer')
    raw = path.read_bytes()
    if artifact['format'] == 'openai-web-pdf':
        text = compatibility_text(raw, url)
    elif artifact['format'] == 'openai-web':
        extracted = extract_supplemental_web(raw)
        if extracted['finalUrl'] != url:
            raise ValueError('Retrieved a different release source')
        text = extracted['text']
    elif artifact['format'] == 'steam-appdetails':
        text = steam_release_text(raw)
    elif artifact['format'] == 'dated-html':
        text = dated_release_text(raw)
    elif artifact['format'] == 'pdf':
        text = extract_supplemental_pdf(raw)['text']
    else:
        text = extract_supplemental_html(raw)['text']
    if sha(raw) != raw_hash or sha(text) != artifact['textSha256']:
        raise ValueError('Release source bytes or extracted text changed')
    return text


def steam_release_text(raw):
    app = json.loads(raw)['2172010']
    if app['success'] is not True or app['data']['steam_appid'] != 2172010:
        raise ValueError('Wrong Steam app details response')
    return json.dumps(app['data'], ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def dated_release_text(raw):
    published, = re.findall(br'<meta property="article:published_time" content="([^"<>]+)"\s*/?>', raw)
    day = datetime.fromisoformat(published.decode('ascii')).date()
    return day.isoformat() + '\n' + extract_supplemental_html(raw)['text']


def xbox_pc_release(text, name):
    prefix, current = text.split('\nThe 21 additional games available to players in supported countries starting today are:\n', 1)
    rows, suffix = current.split('\nThese join the four games already available on PC:\n', 1)
    exact_rows = {name, name + ' (also available with XBOX Game Pass)'}
    return (prefix.splitlines()[0] == '2026-11-12' and bool(exact_rows.intersection(rows.splitlines()))
            and 'Requires Windows 11.' in suffix and 'download required (xbox.com/game-compatibility)' in suffix)


def clone_wars_playable_core(text):
    xbox, sony = text['xbox'], text['playstation']
    return (
        xbox_pc_release(text['launch'], 'Star Wars: The Clone Wars')
        and 'STAR WARS The Clone Wars' in xbox.splitlines()
        and 'Published by\nLucasArts\nDeveloped by\nPandemic Studios\nRelease date\n4/22/2003' in xbox
        and 'Play with\nXBOX One\nXBOX Series X|S\nPC\nHandheld\nCapabilities' in xbox
        and 'XBOX Play Anywhere' in xbox
        and 'Experience STAR WARS The Clone Wars originally released on the PlayStation®2 console' in sony
        and 'This title has been converted from the PlayStation®2 version to the PlayStation®4 and PlayStation®5 consoles' in sony
        and 'Platform:PS4, PS5Release:6/11/2024' in sony
    )


def verify_clone_wars_release(game, quality, entry, root):
    sources = entry['releaseSources']
    if set(sources) != set(CLONE_WARS_SOURCES) or entry.get('releaseDate') != '2026-11-12':
        return False
    if any(artifact['format'] != ('dated-html' if role == 'launch' else 'html')
           or datetime.fromisoformat(artifact['acquiredAt']).date() < date(2026, 11, 12)
           for role, artifact in sources.items()):
        return False
    text = {role: archived_text(sources[role], url, root) for role, url in CLONE_WARS_SOURCES.items()}
    if not clone_wars_playable_core(text):
        return False
    source, box, failures = source_record(game, DEFAULT_CACHES)
    identity = quality['sourceIdentity']
    if (failures or source is None or source['lastRevisionId'] != identity['sourceRevision']
            or source['sourceUrl'] != identity['sourceUrl'] or source['revisionWikitextSha256'] != identity['revisionWikitextSha256']
            or source['qualityProductSelection'] != 'exact-product-title'
            or box.get('title') != game['name'] or game['name'] != 'Star Wars: The Clone Wars' or game['year'] != 2002
            or box.get('platforms') != '[[GameCube]], [[PlayStation 2]], [[Xbox (console)|Xbox]]'
            or sha(box['platforms']) != entry['platformFieldSha256'] or sha(box['released']) != entry['releaseFieldSha256']
            or "'''Windows'''{{vgrelease|WW|November 12, 2026}}" not in box['released']):
        return False
    release, = game['consoleExclusivityReview']['relatedReleases']
    return (classify_game(game)['status'] == 'reviewed-non-console-exclusive'
            and game['platforms'] == CLONE_WARS_ORIGINAL_DEVICES + CLONE_WARS_PS_CLASSICS
            and release['name'] == game['name'] and release['platforms'] == ['Windows']
            and release['releaseDate'] == entry['releaseDate'] and release['sourceUrl'] == XBOX_PC_LAUNCH
            and release['released'] is True and release['playableCoreGame'] is True)


def until_dawn_playable_core(text):
    windows = json.loads(text['windows'])
    return (
        {'Until Dawn™ 2015', 'Only Your Choices Determine Who Survives'} <= set(text['original'].splitlines())
        and 'Platform:PS4Release:8/25/2015' in text['original']
        and 'Butterfly Effect – Carve your path to survival with branching story lines' in text['original']
        and 'Neil McEwan\nCreative Director, Ballistic Moon' in text['relation']
        and 'committed to keeping the original narrative intact' in text['relation']
        and 'its web of interconnected decisions, diverse branches' in text['relation']
        and 'the introduction of a modern third-person camera' in text['relation']
        and 'PS5 console and PC October 4, 2024' in text['relation']
        and {'Until Dawn™', 'PS5 Version'} <= set(text['ps5'].splitlines())
        and 'Platform:PS5Release:10/4/2024' in text['ps5']
        and 'Rebuilt and enhanced for PS5® consoles' in text['ps5']
        and windows['name'] == 'Until Dawn™' and windows['steam_appid'] == 2172010
        and windows['developers'] == ['Ballistic Moon'] and windows['publishers'] == ['PlayStation Publishing LLC']
        and windows['platforms']['windows'] is True
        and windows['release_date'] == {'coming_soon': False, 'date': 'Oct 4, 2024'}
        and 'every decision can make the difference between life and death' in windows['short_description']
        and 'Release date October 4, 2024' in text['released-review']
        and 'on PC, in a new, remastered version featuring a visual overhaul and some slight narrative additions' in text['released-review']
        and 'characters may die at any moment, permanently and irrevocably' in text['released-review']
    )


def verify_until_dawn_release(game, quality, entry, root):
    sources = entry['releaseSources']
    if set(sources) != set(UNTIL_DAWN_SOURCES) or entry.get('releaseDate') != '2024-10-04':
        return False
    if any(artifact['format'] != ('steam-appdetails' if role == 'windows' else 'html')
           or datetime.fromisoformat(artifact['acquiredAt']).date() < date(2024, 10, 4)
           for role, artifact in sources.items()):
        return False
    text = {role: archived_text(sources[role], url, root) for role, url in UNTIL_DAWN_SOURCES.items()}
    if not until_dawn_playable_core(text):
        return False
    source, box, failures = source_record(game, DEFAULT_CACHES)
    identity = quality['sourceIdentity']
    if (failures or source is None or source['lastRevisionId'] != identity['sourceRevision']
            or source['sourceUrl'] != identity['sourceUrl'] or source['revisionWikitextSha256'] != identity['revisionWikitextSha256']
            or source['qualityProductSelection'] != 'exact-product-title'
            or box.get('title') != game['name'] or game['name'] != 'Until Dawn' or game['year'] != 2015
            or box.get('platforms') != '{{ubl|[[PlayStation 4]]|[[PlayStation 5]]|[[Windows]]}}'
            or sha(box['platforms']) != entry['platformFieldSha256'] or sha(box['released']) != entry['releaseFieldSha256']
            or "'''PlayStation 5, Windows'''{{vgrelease|WW|4 October 2024}}" not in box['released']):
        return False
    release, = game['consoleExclusivityReview']['relatedReleases']
    return (classify_game(game)['status'] == 'reviewed-non-console-exclusive' and game['platforms'] == ['PlayStation 4']
            and release['name'] == game['name'] and release['platforms'] == ['PlayStation 5', 'Windows']
            and release['releaseDate'] == entry['releaseDate'] and release['sourceUrl'] == UNTIL_DAWN_SOURCES['windows']
            and release['released'] is True and release['playableCoreGame'] is True)


def verify_yume_release(game, quality, entry, root):
    sources = entry['releaseSources']
    if set(sources) != set(YUME_SOURCES) or entry.get('releaseYear') != 2006 or entry.get('availableBy') != '2006-11-28':
        return False
    if any(artifact['format'] != YUME_FORMATS[role] or datetime.fromisoformat(artifact['acquiredAt']).date() < date(2006, 11, 28)
           for role, artifact in sources.items()):
        return False
    text = {role: archived_text(sources[role], url, root) for role, url in YUME_SOURCES.items()}
    compatibility = text['compatibility']
    if (not re.search(r'^L\d+@P1: 夢ペンギン物語 FC ○(?:[ ○]+)$', compatibility, re.M)
            or not re.search(r'^L\d+@P1: JC-U1412T$', compatibility, re.M)
            or '更新：2006/11/28' not in compatibility or '当社製USBゲームパッドの動作確認状況' not in compatibility
            or '株式会社インターネットレボリューションのポータルサイト「i-revo」' not in compatibility
            or not {'JC-U1412Tシリーズ', '対応アーキテクチャー PC-AT Win98/Me/2000/XP対応'} <= set(text['controller'].splitlines())
            or '1991年に発売されたアクションゲーム「夢ペンギン物語」も、一度も移植されたことがない（※PC用のサブスク配信サービス「i-revo」で配信されたことはある）'
            not in text['retrospective']
            or '時間無制限のダウンロード販売' not in text['distribution']
            or 'ゲーム配信サービスは「i-revo ゲーム」として独立したコーナーを設置' not in text['distribution']):
        return False
    source, box, failures = source_record(game, DEFAULT_CACHES)
    identity = quality['sourceIdentity']
    if (failures or source is None or source['lastRevisionId'] != identity['sourceRevision']
            or source['sourceUrl'] != identity['sourceUrl'] or source['revisionWikitextSha256'] != identity['revisionWikitextSha256']
            or source['qualityProductSelection'] != 'exact-product-title'
            or box.get('title') != game['name'] or game['year'] != 1991
            or box.get('platforms') != '[[Nintendo Entertainment System|Family Computer]], i-Revo{{fact|date=May 2026}}'
            or sha(box['platforms']) != entry['platformFieldSha256'] or sha(box['released']) != entry['releaseFieldSha256']
            or "'''Famicom'''<br>{{vgrelease|JP|January 25, 1991}}'''i-Revo'''" not in box['released']):
        return False
    release, = game['consoleExclusivityReview']['relatedReleases']
    return (classify_game(game)['status'] == 'reviewed-non-console-exclusive' and game['platforms'] == ['NES']
            and release['name'] == game['name'] and release['platforms'] == ['Windows'] and release['releaseDate'] == '2006'
            and release['sourceUrl'] == YUME_SOURCES['compatibility'] and release['released'] is True
            and release['playableCoreGame'] is True)


def replay_gameplay(game, sidecar, entry, root, metadata_reviews):
    importer = load_module('console_reclassified_gameplay_importer', 'import-gameplay-source-review.py')
    jobs = root / '.cache/console-expansion-3/gameplay-jobs'
    native = sidecar['reviewedGameplay']
    job_id = native['generation']['jobId']
    if not importer.JOB_ID.fullmatch(job_id):
        raise ValueError('Invalid native gameplay job identity')
    rows = importer.indexed(importer.read_json(jobs / job_id / 'input.json')['games'], 'id')
    rows, outputs, fingerprints = importer.replay_job(jobs, job_id, rows)
    identity = game['id']
    source_input = rows[identity]
    output = {**outputs[identity], 'generation': native['generation'], 'reviewedAt': native['reviewedAt']}
    generation = importer.match_validated_output(output, outputs[identity], source_input, job_id, fingerprints)
    if generation != entry['gameplayGeneration']:
        raise ValueError('Receipt lacks exact completed source-only gameplay proof')
    assessed = merge_validated_review(assess_game(game, metadata_reviews=metadata_reviews), output, source_input)
    if any(sidecar[key] != assessed[key] for key in (
        'reviewedGameplay', 'sourceIdentity', 'fieldSnapshot', 'sourceHardwareReview', 'objectiveEvidence',
        'playFacts', 'tagEvidence', 'modes', 'associatedFields', 'objective', 'supportedTags', 'eligibleSourceSections',
    )):
        raise ValueError('Current exact gameplay or associated proof differs from the sidecar')
    return assessed


def valid(game, sidecar, entry, *, root, metadata_reviews):
    """Only a complete positively reclassified profile closes its frozen claim."""
    try:
        import console_cobra_mobile_scope as cobra
        import console_double_dragon_ii_release as double_dragon
        import console_stuntman_scope as stuntman
        import console_world_cup_scope as world_cup
        import console_ys_mask_of_sun as ys_mask
        identity = game['id']
        franchise, broad_tags = None, set()
        if identity == YUME_ID:
            kind, proof_kind, proof_url = 'exact-released-windows-reissue', 'archived-exact-irevo-release', YUME_SOURCES['compatibility']
            release_check = verify_yume_release
            source_holds = {'selected-source-platform-scope-unresolved'}
            raw_platforms, field_error = ['NES'], 'unknown-platform-token:i-Revo'
            source_genres, display_genres = ['Platformer, shooter'], ['Platformer', 'Shooter']
        elif identity == UNTIL_DAWN_ID:
            kind, proof_kind, proof_url = 'exact-released-windows-remaster', 'archived-exact-until-dawn-release', UNTIL_DAWN_SOURCES['windows']
            release_check = verify_until_dawn_release
            source_holds = {'selected-source-reports-nonconsole-hardware', 'selected-source-console-hardware-missing-from-record'}
            raw_platforms, field_error = ['PlayStation 4', 'PlayStation 5', 'Windows'], None
            source_genres, display_genres = ['Survival horror', 'Interactive drama'], ['Survival Horror', 'Interactive drama']
        elif identity == CLONE_WARS_ID:
            kind, proof_kind, proof_url = 'exact-released-windows-xbox-original', 'archived-xbox-pc-release', XBOX_PC_LAUNCH
            release_check = verify_clone_wars_release
            source_holds = set()
            raw_platforms, field_error = CLONE_WARS_ORIGINAL_DEVICES, None
            source_genres, display_genres = ['Action'], ['Action']
            franchise, broad_tags = 'Star Wars', {'Action'}
        elif identity == double_dragon.GAME_ID:
            kind = double_dragon.RELATED_KIND
            proof_kind, proof_url = double_dragon.WINDOWS_PROOF, double_dragon.WINDOWS_URLS['launch']
            release_check = double_dragon.verify_release
            source_holds = set()
            raw_platforms, field_error = double_dragon.RAW_PLATFORMS, None
            source_genres, display_genres = ["Beat 'em up"], ['Beat em up']
            franchise = 'Double Dragon'
        elif identity == stuntman.GAME_ID:
            kind, proof_kind, proof_url = stuntman.MOBILE_KIND, stuntman.MOBILE_PROOF, stuntman.SOURCES['mobileReview'][0]
            release_check = stuntman.verify_release
            source_holds = set()
            raw_platforms, field_error = stuntman.SOURCE_PLATFORMS, None
            source_genres, display_genres = ['Action-adventure, racing'], ['Action-Adventure', 'Racing']
            broad_tags = {'Racing'}
        elif identity == cobra.GAME_ID:
            kind, proof_kind, proof_url = cobra.KIND, cobra.PROOF_KIND, cobra.PRIMARY_CARD
            release_check = cobra.verify_release
            source_holds = set()
            raw_platforms, field_error = cobra.PLATFORMS, None
            source_genres, display_genres = ['Adventure'], ['Adventure']
            broad_tags = {'Adventure'}
        elif identity == world_cup.GAME_ID:
            kind, proof_kind, proof_url = world_cup.KIND, world_cup.EXCLUSIVITY_PROOF, world_cup.PC_LAUNCH
            release_check = world_cup.verify_release
            source_holds = {'selected-source-platform-scope-unresolved'}
            raw_platforms, field_error = world_cup.SOURCE_DEVICES, 'unknown-platform-token:X68000'
            source_genres, display_genres = ['Sports'], ['Sports']
            broad_tags = {'Sports'}
        elif identity == ys_mask.GAME_ID:
            kind, proof_kind, proof_url = ys_mask.KIND, ys_mask.WINDOWS_PROOF, ys_mask.SOURCES['contents']
            release_check = ys_mask.verify_release
            source_holds = set()
            raw_platforms, field_error = ys_mask.SOURCE_PLATFORMS, None
            source_genres, display_genres = ['Action role-playing'], ['Action RPG']
            franchise = 'Ys'
        else:
            return False
        if (entry['kind'] != kind or entry['id'] != identity or sidecar['gameId'] != identity or game.get('steamId')
                or entry['name'] != sidecar['name'] or sidecar['name'] != game['name']
                or entry['year'] != sidecar['year'] or sidecar['year'] != game['year']
                or entry['sourceDescriptionSha256'] != sidecar['sourceDescriptionSha256']
                or sidecar['sourceDescriptionSha256'] != sha(game['description'])
                or entry['exclusivityReviewSha256'] != sha(json.dumps(game['consoleExclusivityReview'], ensure_ascii=False, sort_keys=True, separators=(',', ':')))
                or not release_check(game, sidecar, entry, root)):
            return False
        if metadata_reviews['version'] != 1:
            return False
        ledger, = (row for row in metadata_reviews['entries'] if row['id'] == game['id'])
        compact = game['consoleMetadataReview']
        if (compact['entryId'] != game['id'] or compact['reviewFile'] != 'scripts/console-metadata-reviews.json'
                or compact['originalIdentity'] != {'name': game['name'], 'year': game['year']}
                or compact['sourceDescriptionSha256'] != entry['sourceDescriptionSha256']
                or ledger['sourceDescriptionSha256'] != entry['sourceDescriptionSha256']
                or ledger['name'] != game['name'] or ledger['year'] != game['year']
                or 'consoleExclusivityReview' not in compact['originalFields']
                or ledger['expectedFields']['consoleExclusivityReview'] != compact['originalFields']['consoleExclusivityReview']
                or ledger['fields']['consoleExclusivityReview'] != game['consoleExclusivityReview']
                or not any(proof.get('kind') == proof_kind and proof.get('metadataOnly') is True
                           and proof.get('field') == 'consoleExclusivityReview' and proof.get('sourceUrl') == proof_url
                           for proof in ledger['evidence'])):
            return False
        assessed = replay_gameplay(game, sidecar, entry, root, metadata_reviews)
        allowed_holds = source_holds | {'proven-nonconsole-core-release'}
        if (set(assessed['quality']['holds']) != allowed_holds or assessed['quality']['sourceErrors']
                or set(sidecar['quality']['holds']) != allowed_holds | {'record-not-console-only'}
                or sidecar['quality']['readyForAuthoring'] is not False
                or assessed['sourceHardwareReview']['sourceFieldError'] != field_error
                or assessed['sourceHardwareReview']['sourcePlatforms'] != raw_platforms):
            return False
        fields = assessed['associatedFields']
        modes = {proof['tag'] for proof in assessed['modes']}
        tags = {proof['tag'] for proof in assessed['tagEvidence']} | modes | broad_tags
        franchise_verified = (fields['franchise']['status'] == 'established' and fields['franchise']['values'] == [franchise]
                              if franchise else fields['franchise']['status'] == 'not-established')
        return (all(fields[field]['status'] == 'established' for field in ('publisher', 'developer', 'genre'))
                and all(game[field] == ', '.join(fields[field]['values']) for field in ('publisher', 'developer'))
                and franchise_verified and game.get('franchise') == franchise
                and fields['genre']['values'] == source_genres and game['genres'] == display_genres
                and tags == set(game['tags']) and bool(modes) and modes == set(game['modes'])
                and modes == set(game['categories']))
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return False
