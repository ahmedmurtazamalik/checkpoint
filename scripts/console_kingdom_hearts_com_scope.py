"""Replay the 2004 handheld original and its separately rebuilt console remake."""
from datetime import datetime, timezone
import json

from console_reclassified_profiles import ARCHIVE, archived_text, sha


GAME_ID = 'wikidata-Q843205'
TITLE = 'Kingdom Hearts: Chain of Memories'
BOX_TITLE = 'Kingdom Hearts:<br>Chain of Memories'
METHOD = 'chain-of-memories-original-and-remake-v1'
PLATFORMS = ['Game Boy Advance']
SOURCE_HARDWARE = ['Game Boy Advance', 'PlayStation 2']
ORIGINAL_HARDWARE = [*SOURCE_HARDWARE, 'PlayStation 3']
RAW_HARDWARE = '{{ubl| [[Game Boy Advance]] |[[PlayStation 2]]\n }}'
RAW_RELEASE = ("'''Game Boy Advance'''{{vgrelease|JP|November 11, 2004|NA|December 7, 2004|AU|January 13, 2005|EU|May 6, 2005}}"
               "'''''Re:Chain of Memories'''''<br>'''PlayStation 2'''{{vgrelease|JP|March 29, 2007|NA|December 2, 2008}}")
RAW_PUBLISHER = '{{vgrelease|WW|Square Enix|PAL|[[Nintendo]]}}'
PUBLISHERS = ['Square Enix', 'Disney Interactive']
SOURCES = {
    'originalDeveloper': ('https://www.jupiter.co.jp/e/product/game/gb/khcom.php', 'html'),
    'originalShipped': ('https://www.jp.square-enix.com/company/en/news/2005/download/0302-200502010000-01.pdf', 'pdf'),
    'originalEurope': ('https://www.nintendo.com/en-gb/Games/Game-Boy-Advance/Kingdom-Hearts-Chain-of-Memories-266881.html', 'html'),
    'remakePublisher': ('https://www.jp.square-enix.com/company/ja/news/2012/html/52c9b48e5a35e971a753b6ff4d3f5e72b565b226.html', 'html'),
    'remakePlayStation3': ('https://blog.playstation.com/2013/08/30/hands-on-with-kingdom-hearts-hd-1-5-remix/', 'html'),
    'remakeComparison': ('https://www.gamespot.com/articles/kingdom-hearts-re-chain-of-memories-hands-on/1100-6200568/', 'openai-web'),
}
PACKAGE = 'https://www.retrogame-shop.com/65665-thickbox_default/kingdom-hearts-chain-of-memories-tres-bon-etat.jpg'
PACKAGE_HASH = '6a8ffa96e4c6b545227ce74dc923ea5ef8d930c935b6e47d6480901edf3bf8d3'
PACKAGE_CREDIT = 'Imported into the E.E.A. by Nintendo of Europe GmbH'
ORIGINAL_SOURCES = [
    {'sourceUrl': SOURCES['originalDeveloper'][0], 'platforms': PLATFORMS,
     'basis': 'Original co-developer Jupiter identifies the Japanese handheld release and contemporary development and publishing credits.'},
    {'sourceUrl': SOURCES['originalShipped'][0], 'platforms': PLATFORMS,
     'basis': 'The original Square Enix and Disney Interactive shipment announcement identifies the released Game Boy Advance product.'},
]
EXCLUDED = {'name': 'Kingdom Hearts Re:Chain of Memories', 'platforms': ['PlayStation 2', 'PlayStation 3'],
            'relationship': 'separate-remake', 'sourceUrl': SOURCES['remakePublisher'][0],
            'basis': 'Square Enix identifies a rebuilt PlayStation 2 game and specifically names its later PlayStation 3 HD adaptation.'}


def release_claim(texts):
    jupiter, shipped, nintendo, square, sony, comparison = (texts[role] for role in SOURCES)
    if not all((
            TITLE + '\nModels\nGame Boy Advance\nGenre\nRPG\nRelease Date\nNovember 11, 2004\nPublisher\nSQUARE ENIX CO., LTD.' in jupiter,
            '©Developed by SQUARE ENIX/Jupiter' in jupiter,
            'KINGDOM HEARTS CHAIN OF MEMORIES SHIPS 1 MILLION UNITS' in shipped,
            'KINGDOM HEARTS CHAIN OF MEMORIES is available only for the Game Boy Advance.' in shipped,
            'release in North America on December 7, 2004' in shipped,
            TITLE + '\nSystem: Game Boy Advance Release date: 06/05/2005' in nintendo,
            'Publisher\nDisney Interactive\nDeveloper\nSquare Enix' in nintendo,
            '対応機種\n：PlayStation3' in square,
            '■KINGDOM HEARTS Re:Chain of Memories' in square,
            '2004年にゲームボーイアドバンスで発売された「KH CHAIN OF MEMORIES」をPS2向けにリメイクした作品が、更にHD化されて登場します。' in square,
            'the 3D remake of Chain of Memories, aptly titled Re: Chain of Memories' in sony,
            'Kingdom Hearts HD 1.5 Remix launches on September 10th for PS3' in sony,
            'Kingdom Hearts Re: Chain of Memories Hands-On' in comparison,
            'which was a remake of Chain of Memories on the PlayStation 2' in comparison,
            'there are more enemies (heartless) that appear and you have a lot more space to work with' in comparison,
            'you can insert cards anywhere in your deck' in comparison,
            'New minigames have been added to the 100 Acre Wood area' in comparison,
    )):
        return None
    return {'originalRelease': '2004-11-11', 'originalNorthAmericanRelease': '2004-12-07', 'originalEuropeanRelease': '2005-05-06',
            'originalDevelopers': ['Square Enix', 'Jupiter'], 'originalPublishers': PUBLISHERS,
            'europeanImporter': 'Nintendo of Europe GmbH', 'separateRemake': EXCLUDED}


def european_package_valid(artifact, root):
    relative = ARCHIVE / (sha(PACKAGE)[:24] + '-' + PACKAGE_HASH[:12] + '.jpg')
    actual = (root / relative).resolve()
    return (artifact['url'] == PACKAGE and artifact['format'] == 'visually-reviewed-original-package'
            and artifact['rawSha256'] == PACKAGE_HASH and artifact['path'] == relative.as_posix()
            and artifact['credit'] == PACKAGE_CREDIT
            and datetime.fromisoformat(artifact['acquiredAt']).date() <= datetime.now(timezone.utc).date()
            and actual.is_relative_to((root / ARCHIVE).resolve()) and sha(actual.read_bytes()) == PACKAGE_HASH)


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or article['title'] != TITLE or game['year'] != 2004
                or box['title'] != BOX_TITLE or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE
                or box['publisher'] != RAW_PUBLISHER or game['platforms'] != PLATFORMS
                or game['consoleMetadataReview']['originalFields']['platforms'] != ORIGINAL_HARDWARE
                or hardware['sourceConsolePlatforms'] != SOURCE_HARDWARE or hardware['sourceNonConsolePlatforms']
                or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms') or maintained['value'] != PLATFORMS):
            return None
        proof, = [item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD]
        artifacts = proof['primaryArtifacts']
        if (proof['kind'] != 'original-product-scope-review' or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or not proof['basis'] or proof['sourceUrl'] != article['sourceUrl'] or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['platformFieldSha256'] != digest(RAW_HARDWARE)
                or proof['releaseFieldSha256'] != digest(RAW_RELEASE) or proof['platforms'] != PLATFORMS
                or proof['originalSources'] != ORIGINAL_SOURCES or proof['excludedReleases'] != [EXCLUDED]
                or set(artifacts) != set(SOURCES)
                or any(artifacts[role]['format'] != expected_format for role, (_, expected_format) in SOURCES.items())):
            return None
        claim = release_claim({role: archived_text(artifacts[role], url, root) for role, (url, _) in SOURCES.items()})
        if claim and claim == proof['releaseClaim'] and european_package_valid(proof['europeanPackage'], root):
            return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['PlayStation 2'],
                    'metadataOnlyIdentitySources': [],
                    'definition': 'The original GBA cartridge is distinguished from the mechanically reworked PlayStation edition and its HD conversion.'}
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return None


def scope_digest(scope, digest):
    reviewed = {key: scope[key] for key in ('releaseClaim', 'europeanPackage', 'platformFieldSha256', 'releaseFieldSha256')}
    return digest(json.dumps(reviewed, ensure_ascii=False, sort_keys=True, separators=(',', ':')))


def publisher_scope(game, article, field, raw, values, maintained, hardware, digest):
    scope = hardware.get('originalProductScopeReview') or {}
    if (game['id'] != GAME_ID or field != 'publisher' or raw != RAW_PUBLISHER or values != ['Square Enix', 'Nintendo']
            or scope.get('sourceMethod') != METHOD or hardware.get('holds') or not maintained
            or maintained['value'] != ', '.join(PUBLISHERS)):
        return None
    proofs = [proof for proof in maintained['evidence'] if proof.get('sourceMethod') == METHOD]
    if len(proofs) != 1:
        return None
    proof = proofs[0]
    if (proof.get('kind') != 'original-product-company-scope-review' or proof.get('metadataOnly') is not True
            or proof.get('sourceUrl') != article['sourceUrl'] or proof.get('sourceRevision') != article['lastRevisionId']
            or proof.get('sourceSha256') != article['revisionWikitextSha256'] or proof.get('fieldSha256') != digest(raw)
            or proof.get('sourceValues') != values or proof.get('retainedValues') != PUBLISHERS
            or proof.get('regionalImporter') != scope['releaseClaim']['europeanImporter']
            or proof.get('originalProductScopeSha256') != scope_digest(scope, digest)):
        return None
    return PUBLISHERS, [proof]
