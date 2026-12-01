"""Replay the original Super Stardust HD and its retained Portable conversion."""
from datetime import date
import copy
import re


GAME_ID = 'wikidata-Q3504299'
TITLE = 'Super Stardust HD'
PORTABLE = 'Super Stardust Portable'
KIND = 'archived-stardust-portable-release-chain'
CREDIT_KIND = 'archived-stardust-developer-scope'
PLATFORMS = ['PlayStation 3', 'PSP', 'PlayStation 4', 'PlayStation 5']
PLATFORM_FIELD = '[[PlayStation 3]], [[PlayStation Portable]], [[PlayStation 4]]'
RELEASE_FIELD = ("'''PlayStation 3'''{{vgrelease|NA|28 June 2007|PAL|27 December 2007}}"
                 "'''PlayStation Portable'''{{vgrelease|PAL|25 November 2008|NA|4 December 2008}}"
                 "'''PlayStation 4'''{{vgrelease|NA|10 February 2015|PAL|11 February 2015}}")
DEVELOPER_FIELD = "[[Housemarque]]<br>'''''Ultra'''''<br>D3T"
PAGES = {
    'original': 'https://blog.playstation.com/2007/07/07/super-stardust-hd/',
    'chronology': 'https://blog.playstation.com/archive/2009/06/25/super-stardust-hd-celebrates-its-two-year-anniversary/',
    'portable': 'https://blog.playstation.com/2008/11/26/super-stardust-portable-coming-soon/',
    'psp-launch': 'https://blog.playstation.com/2008/12/04/playstation-store-update-63/',
    'converted': 'https://store.playstation.com/en-ie/concept/10004813',
    'ultra': 'https://d3tltd.com/our-work/super-stardust-ultra-ip-reboot-and-hd-remake/',
    'ultra-launch': 'https://blog.playstation.com/2015/02/06/super-stardust-ultra-launching-on-ps4-february-10th/',
    'cloud': ('https://blog.playstation.com/2022/05/16/all-new-playstation-plus-game-lineup-assassins-creed-'
              'valhalla-demons-souls-ghost-of-tsushima-directors-cut-nba-2k22-and-more-join-the-service/'),
}
PSP_RELATION = 'Super Stardust Portable is the PSP version of our previously released PS3 title Super Stardust HD'
PSP_GEOMETRY = 'The PSP version is played on a wrapping 2D field that is optimized for the PSP screen.'
PSP_OBJECTIVE = 'Your goal in the game is to simply destroy the waves after waves of enemies we throw at you'
CONVERSION = ('This title has been converted from the PSP™ (PlayStation®Portable) version to the '
              'PlayStation®4 and PlayStation®5 consoles')
SHARED_OBJECTIVE = ('Defend five vulnerable planets from incoming danger as you explode into some manic shoot ’em up action. '
                    'Take out entire space fleets across two exciting game modes: Arcade and Planet.')
ORIGINAL_DEVELOPER = 'was developed by a small team in Finland called Housemarque.'
ORIGINAL_OBJECTIVE = 'You battle to save five planets on the brink of extinction from massive asteroids and a horde of enemies'
ULTRA_IDENTITY = 'An HD Playstation 4 remake of the classic PS3 title, Super StardustHD for Sony Computer Entertainment Europe / XDev.'
STREAMING = ('The new PlayStation Plus will offer PS3 games to stream and play on PS4, PS5 and PC****. '
             'These are original, non-remastered versions of PS3 games')
STREAMED_GAME = 'Super Stardust HD | Housemarque, PS3'


def required(game):
    return game.get('id') == GAME_ID


def release_claim(pages):
    original, chronology, portable, launch, converted, ultra, ultra_launch, cloud = (pages[role] for role in PAGES)
    date_line = re.search(r'(?m)^Platform:PS4, PS5Release:(22/6/2022)Publisher:Sony Interactive Entertainment[^\n]*',
                          converted['text'])
    psp_roster = re.search(r'(?ms)^PlayStation Store for PSP\nDownloadable Games\n(.+?)\nGame Videos \(free\)$',
                           launch['text'])
    cloud_roster = re.search(r'(?ms)^Original PS3 Games \(via streaming\)\n(.+?)\nThird Party Partners$',
                             cloud['text'])
    if (original['headings'][:1] != [TITLE] or not original['text'].startswith('July 7, 2007')
            or ORIGINAL_DEVELOPER not in original['text'] or ORIGINAL_OBJECTIVE not in original['text']
            or chronology['headings'][:1] != ['Super Stardust HD Celebrates It’s Two Year Anniversary']
            or 'Game Designer, Housemarque' not in chronology['text'].splitlines()
            or 'released as the first globally launched PSN game on 28th of June, 2007' not in chronology['text']
            or portable['headings'][:1] != ['Super Stardust Portable Coming Soon']
            or 'the programming lead for Housemarque on Super Stardust Portable' not in portable['text']
            or not all(portable['text'].count(quote) == 1 for quote in (PSP_RELATION, PSP_GEOMETRY, PSP_OBJECTIVE))
            or launch['headings'][:1] != ['PlayStation Store Update'] or not launch['text'].startswith('December 4, 2008')
            or not psp_roster or psp_roster[1].splitlines().count('* Super Stardust Portable ($9.99)') != 1
            or converted['headings'][:1] != [PORTABLE] or not date_line
            or not all(converted['text'].count(quote) == 1 for quote in (CONVERSION, SHARED_OBJECTIVE))
            or ultra['headings'][:1] != ['SUPER STARDUST ULTRA – IP REBOOT AND HD REMAKE']
            or ULTRA_IDENTITY not in ultra['text']
            or 're-authoring all the in-game assets' not in ultra['text']
            or ultra_launch['headings'][:1] != ['Super Stardust Ultra Launching on PS4 February 10th']
            or not ultra_launch['text'].startswith('February 6, 2015')
            or 'from five newly designed planets' not in ultra_launch['text']
            or not cloud_roster or STREAMING not in cloud_roster[1]
            or cloud_roster[1].splitlines().count(STREAMED_GAME) != 1):
        return None
    return {
        'originalRelease': {'name': TITLE, 'platforms': ['PlayStation 3'], 'date': '2007-06-28'},
        'portableRelease': {'name': PORTABLE, 'platforms': ['PSP'], 'verifiedNorthAmericanDate': '2008-12-04'},
        'convertedRelease': {'name': PORTABLE, 'platforms': ['PlayStation 4', 'PlayStation 5'], 'date': '2022-06-22'},
        'separateRemake': {'name': 'Super Stardust Ultra', 'platforms': ['PlayStation 4'], 'date': '2015-02-10'},
        'originalCloudAccess': {'nativePlatform': 'PlayStation 3', 'streamingClients': ['PlayStation 4', 'PlayStation 5', 'PC']},
    }


def valid(game, data, box, proof, *, root, extract, digest):
    from console_retained_editions import archived_product_cards

    if (not required(game) or game.get('name') != TITLE or game.get('year') != 2007
            or game.get('platforms') != PLATFORMS or data.get('title') != TITLE
            or box.get('title') != TITLE or box.get('platforms') != PLATFORM_FIELD or box.get('released') != RELEASE_FIELD
            or proof.get('kind') != KIND or proof.get('field') != 'platforms' or proof.get('metadataOnly') is not True
            or not proof.get('basis') or proof.get('sourceUrl') != PAGES['converted']
            or proof.get('sourceRevision') != data.get('lastRevisionId')
            or proof.get('sourceSha256') != data.get('revisionWikitextSha256')
            or proof.get('platformFieldSha256') != digest(PLATFORM_FIELD)
            or proof.get('releaseFieldSha256') != digest(RELEASE_FIELD)
            or proof.get('platforms') != PLATFORMS):
        return False
    artifacts = proof.get('primaryArtifacts') or {}
    if (not isinstance(artifacts, dict) or set(artifacts) != set(PAGES)
            or any(not isinstance(artifacts[role], dict) or artifacts[role].get('sourceId') != digest(url)[:24]
                   for role, url in PAGES.items())):
        return False
    pages = archived_product_cards(artifacts, root=root, urls=PAGES, minimum=date(2022, 6, 22),
                                   extract=extract, digest=digest)
    claim = release_claim(pages) if pages else None
    return bool(claim and proof.get('releaseClaim') == claim)


def supporting_proof(game, data, box, maintained, *, root, extract, digest):
    if not maintained or maintained.get('value') != PLATFORMS:
        return None
    proofs = [proof for proof in maintained['evidence'] if proof.get('kind') == KIND]
    if len(proofs) == 1 and valid(game, data, box, proofs[0], root=root, extract=extract, digest=digest):
        return proofs[0]
    return None


def developer_proof(game, data, field, raw_field, values, maintained, scope, digest):
    if (not required(game) or field != 'developer' or raw_field != DEVELOPER_FIELD
            or values != ['Housemarque', 'Ultra', 'D3T'] or not maintained
            or maintained.get('value') != 'Housemarque' or scope.get('kind') != KIND):
        return None
    claims = [proof for proof in maintained['evidence'] if proof.get('kind') == CREDIT_KIND]
    if len(claims) != 1:
        return None
    proof = claims[0]
    if (proof.get('field') != field or proof.get('metadataOnly') is not True or not proof.get('basis')
            or proof.get('sourceUrl') != data['sourceUrl'] or proof.get('sourceRevision') != data['lastRevisionId']
            or proof.get('sourceSha256') != data['revisionWikitextSha256'] or proof.get('fieldSha256') != digest(raw_field)
            or proof.get('excerpt') != raw_field or proof.get('sourceValues') != values
            or proof.get('originalDeveloper') != 'Housemarque' or proof.get('separateRemakeCredit') != ['Ultra', 'D3T']
            or proof.get('originalCreditSha256') != scope['primaryArtifacts']['original']['rawSha256']
            or proof.get('separateRemakeSha256') != scope['primaryArtifacts']['ultra']['rawSha256']):
        return None
    return ['Housemarque'], [copy.deepcopy(proof)]
