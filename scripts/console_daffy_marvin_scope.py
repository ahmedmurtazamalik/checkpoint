"""Replay the original SNES campaign and the distinct Game Boy adaptation."""

from datetime import datetime, timezone
import json
import re

from console_manual_ocr import extract_manual_ocr
from console_reclassified_profiles import ARCHIVE, archived_text, sha


GAME_ID = 'wikidata-Q1276884'
TITLE = 'Daffy Duck: The Marvin Missions'
METHOD = 'daffy-marvin-missions-snes-original-v1'
PLATFORMS = ['SNES']
SOURCE_PLATFORMS = ['SNES', 'Game Boy']
RAW_HARDWARE = '[[Super NES]], [[Game Boy]]'
RAW_RELEASE = ("'''Super NES'''{{vgrelease|NA|October 1993}} "
               "'''Game Boy'''{{vgrelease|JP|September 30, 1994|NA|January 1995}}")
RAW_DEVELOPER = '[[ICOM Simulations|ICOM Simulations, Inc.]] (SNES)<br>[[Sunsoft]] (GB)'
SOURCE_DEVELOPERS = ['ICOM Simulations, Inc. (SNES)', 'Sunsoft (GB)']
DEVELOPER = 'ICOM Simulations, Inc.'
ROSTERS = {
    'snesRoster': ('https://web.archive.org/web/20140611225644id_/http://www.nintendo.com/consumer/downloads/snes_games.pdf',
                   'b75e33dded40bcf5cfeca7e6813d87ce81e524d7658e09cb523190e676ed599b'),
    'gameBoyRoster': ('https://web.archive.org/web/20160402190758id_/http://www.nintendo.com/consumer/downloads/dmg_games.pdf',
                      '4ba543cdf9a75fba7955b18e8fb5abce0ac7ee3adcae5887dc7cbd9dffbf3448'),
}
MANUALS = {
    'snesManual': ('https://archive.org/download/daffy-duck-the-marvin-missions-usa/Daffy%20Duck%20-%20The%20Marvin%20Missions%20(%20USA%20).pdf',
                   '07831f42c3c7080e6bf4e32dc99fa4f8f6c4bff6f246c8d52bb988938d8bc5a5', [1, 3, 5]),
    'gameBoyManual': ('https://www.thegameisafootarcade.com/wp-content/uploads/2017/03/Daffy-Duck-The-Marvin-Missions-Game-Manual.pdf',
                      '325ba33a43f6a15999ac415d20f047a1b18ce03f295a3521c38058f57df4ed38', [1, 3, 4, 5, 8]),
}
REVIEW_URL = 'https://www.maniac.de/tests/daffy-duck-marvin-missions-im-klassik-test-snes/'
REVIEW_SHA = '625b82a08a453d5589f7a2efc7072c441737319e60ff6b367d5abe0aa4af2b28'
ORIGINAL_SOURCES = [
    {'sourceUrl': ROSTERS['snesRoster'][0], 'platforms': PLATFORMS,
     'basis': 'Nintendo of America lists the original Sunsoft SNES release in October 1993.'},
    {'sourceUrl': MANUALS['snesManual'][0], 'platforms': PLATFORMS,
     'basis': 'The complete 1993 Sunsoft SNS-YF-USA booklet describes twenty levels and an ambassador-rescue campaign.'},
]
EXCLUDED = {
    'name': 'Daffy Duck (Game Boy adaptation)', 'platforms': ['Game Boy'],
    'relationship': 'separate-adaptation', 'sourceUrl': MANUALS['gameBoyManual'][0],
    'basis': 'Sunsoft’s separately issued Game Boy game uses four stages, shootable clock gates, enemies and bosses defeated by jumping, and weapon changes purchased with score while paused.',
}


def manual_pages(artifact, role, root):
    """Verify the publisher's original scan and replay only the selected pages."""
    url, raw_hash, numbers = MANUALS[role]
    path = ARCHIVE / (sha(url)[:24] + '-' + raw_hash[:12] + '.pdf')
    if (artifact['url'] != url or artifact['format'] != 'pdf-ocr-v1' or artifact['path'] != path.as_posix()
            or artifact['rawSha256'] != raw_hash
            or datetime.fromisoformat(artifact['acquiredAt']).date() > datetime.now(timezone.utc).date()):
        raise ValueError('Invalid Sunsoft manual archive pointer')
    raw = (root / path).read_bytes()
    if sha(raw) != raw_hash:
        raise ValueError('Sunsoft manual archive bytes changed')
    extracted = extract_manual_ocr(raw, numbers)
    if extracted['ocr'] != artifact['ocr'] or sha(extracted['text']) != artifact['textSha256']:
        raise ValueError('Sunsoft manual archive pages changed')
    return extracted['pages']


def release_claim(artifacts, root):
    if set(artifacts) != set(ROSTERS) | set(MANUALS) | {'originalReview'}:
        return None
    for role, (url, raw_hash) in ROSTERS.items():
        archive = artifacts[role]
        if archive['format'] != 'pdf' or archive['rawSha256'] != raw_hash:
            return None
        date = {'snesRoster': 'October 1993', 'gameBoyRoster': 'January 1995'}[role]
        if not re.search(rf'(?m)^{re.escape(TITLE)}\s+Sunsoft\s+{date}$', archived_text(archive, url, root)):
            return None
    original = manual_pages(artifacts['snesManual'], 'snesManual', root)
    handheld = manual_pages(artifacts['gameBoyManual'], 'gameBoyManual', root)
    review = artifacts['originalReview']
    if review['format'] != 'html' or review['rawSha256'] != REVIEW_SHA:
        return None
    review_text = archived_text(review, REVIEW_URL, root)
    if not all((
            'SNS-YF-USA' in original[0] and '©1993 Sun Corporation of America.' in original[0],
            'Nintendo, Super Nintendo Entertainment System' in original[0],
            f'Insert the {TITLE} Game Pak' in original[2],
            'this one-player game has 20 levels' in original[2] and 'napped cosmic space ambassadors' in original[2],
            'Daffy must buy or find the weapon' in original[4] and 'guns have a recoil effect' in original[4],
            '© 1994 Sun Corporation of America' in handheld[0],
            'Daffy Duck Game Pak into the Game\nBoy System' in handheld[2],
            'four stages, Daffy will face robots' in handheld[3],
            'come across ringing alarm clocks. When shot down,' in handheld[4],
            'these clocks will open up passageways' in handheld[4] and 'jump on' in handheld[4],
            'He can use these points to change weapons' in handheld[7],
            "Publisher:Sunsoft\nDeveloper:Icom Simulations\nGenre:Jump'n'Run\nGetestet für:SNES\nErhältlich für:SNES" in review_text,
            'Daffys Reise durch die Galaxie führt ihn auf fünf belagerte Planeten' in review_text,
    )):
        return None
    return {'original': {'productCode': 'SNS-YF-USA', 'releaseMonth': '1993-10', 'levels': 20,
                         'developer': DEVELOPER, 'publisher': 'Sunsoft'},
            'adaptation': {'manualCode': 'DMG-YS-USA-2', 'northAmericanReleaseMonth': '1995-01', 'stages': 4,
                           'changedMechanics': ['Clock gates opened by shooting', 'Bosses defeated by jumping',
                                                'Score spent on weapon changes and health while paused']}}


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 1993 or article['title'] != TITLE
                or box['title'] != TITLE or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE
                or box['developer'] != RAW_DEVELOPER or box['caption'] != 'North American SNES box art'
                or box['image'] != 'DDMM front.jpg' or game['platforms'] != PLATFORMS
                or game['consoleMetadataReview']['originalFields']['platforms'] != SOURCE_PLATFORMS
                or hardware['sourceConsolePlatforms'] != SOURCE_PLATFORMS or hardware['sourceNonConsolePlatforms']
                or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms')
                or maintained['value'] != PLATFORMS):
            return None
        proof, = (item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD)
        if (proof['kind'] != 'original-product-scope-review' or proof['field'] != 'platforms'
                or proof['metadataOnly'] is not True or not proof['basis'] or proof['platforms'] != PLATFORMS
                or proof['sourceUrl'] != article['sourceUrl'] or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['platformFieldSha256'] != digest(RAW_HARDWARE) or proof['releaseFieldSha256'] != digest(RAW_RELEASE)
                or proof['developerFieldSha256'] != digest(RAW_DEVELOPER)
                or proof['originalSources'] != ORIGINAL_SOURCES or proof['excludedReleases'] != [EXCLUDED]):
            return None
        claim = release_claim(proof['primaryArtifacts'], root)
        if claim and proof['releaseClaim'] == claim:
            return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['Game Boy'],
                    'metadataOnlyIdentitySources': [],
                    'definition': 'The SNES and Game Boy manuals independently establish different campaigns and progression mechanics.'}
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError):
        return None


def scope_fingerprint(scope, digest):
    return digest(json.dumps({key: scope[key] for key in ('primaryArtifacts', 'releaseClaim')},
                             ensure_ascii=False, sort_keys=True, separators=(',', ':')))


def developer_scope(game, article, field, raw, values, maintained, hardware, digest):
    scope = hardware.get('originalProductScopeReview') or {}
    if (game['id'] != GAME_ID or field != 'developer' or scope.get('sourceMethod') != METHOD or hardware.get('holds')
            or raw != RAW_DEVELOPER or values != SOURCE_DEVELOPERS or not maintained or maintained['value'] != DEVELOPER):
        return None
    for proof in maintained['evidence']:
        if (proof.get('kind') == 'original-product-company-scope-review' and proof.get('sourceMethod') == METHOD
                and proof.get('field') == field and proof.get('metadataOnly') is True
                and proof.get('sourceUrl') == article['sourceUrl'] and proof.get('sourceRevision') == article['lastRevisionId']
                and proof.get('sourceSha256') == article['revisionWikitextSha256'] and proof.get('fieldSha256') == digest(raw)
                and proof.get('sourceValues') == values and proof.get('retainedValues') == [DEVELOPER]
                and proof.get('excludedCredit') == 'Sunsoft (GB)'
                and proof.get('originalProductScopeSha256') == scope_fingerprint(scope, digest)):
            return [DEVELOPER], [proof]
    return None
