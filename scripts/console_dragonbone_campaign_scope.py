"""Distinguish the released PS2 DragonBone Staff campaign from King's Bounty."""

from datetime import datetime, timezone

from console_manual_ocr import extract_manual_ocr


GAME_ID = 'wikidata-Q2386010'
KIND = 'archived-dragonbone-campaign-objectives-v1'
PLATFORM = 'PlayStation 2'
TITLE = 'Heroes of Might and Magic: Quest for the Dragon Bone Staff'
WIKI = 'https://en.wikipedia.org/wiki/Heroes_of_Might_and_Magic:_Quest_for_the_Dragon_Bone_Staff'
RELEASE = 'https://web.archive.org/web/20011014123024id_/http://www.3do.com/investors/pr_041701.html'
MANUALS = {
    'dragonbone': (
        'https://www.videogamemanual.com/PS2/Heroes%20of%20Might%20and%20Magic-%20Quest%20for%20the%20DragonBone%20Staff%20%28USA%29.pdf',
        '8fe0818804394166046a20e76d85a90be50ebb47870b9854a3eb989250470d8a', [4, 19, 30, 31], 31,
        'You will need the DragonBone Staff and the Fire Wyrm\nMalazak’s contract in your possession in order to defeat Malazak.',
    ),
    'kingsBounty': (
        'https://mocagh.org/nwc/kingsbounty-manual.pdf',
        '32ca08269af7402a4c972825f0fbe3bc3f47a0a8abbffabf603f5a613c15ac31', [22], 22,
        'When you have\nrecovered the Sceptre, you have won King’s Bounty.',
    ),
}


def required(game):
    return game.get('id') == GAME_ID


def manual_matches(root, proof, role):
    from console_reclassified_profiles import ARCHIVE, sha

    url, fingerprint, pages, number, excerpt = MANUALS[role]
    path = ARCHIVE / (sha(url)[:24] + '-' + fingerprint[:12] + '.pdf')
    if (proof.get('url') != url or proof.get('path') != path.as_posix()
            or proof.get('rawSha256') != fingerprint or proof.get('pageNumber') != number
            or proof.get('excerpt') != excerpt
            or datetime.fromisoformat(proof['acquiredAt']).date() > datetime.now(timezone.utc).date()):
        return False
    raw = (root / path).read_bytes()
    if sha(raw) != fingerprint:
        return False
    scanned = extract_manual_ocr(raw, pages)
    page = scanned['pages'][number - 1]
    return sha(page) == proof.get('pageTextSha256') and excerpt in page


def supporting_proof(game, article, box, maintained, *, root, digest):
    from console_reclassified_profiles import archived_text

    if (not required(game) or game.get('name') != TITLE or game.get('year') != 2001
            or game.get('platforms') != [PLATFORM] or article.get('sourceUrl') != WIKI
            or box.get('platforms') != '[[PlayStation 2]]' or not maintained
            or maintained.get('value') != [PLATFORM]):
        return None
    candidates = [item for item in maintained['evidence'] if item.get('kind') == KIND]
    if len(candidates) != 1:
        return None
    proof = candidates[0]
    if (proof.get('field') != 'platforms' or proof.get('metadataOnly') is not True
            or proof.get('sourceUrl') != RELEASE or proof.get('sourceRevision') != article.get('lastRevisionId')
            or proof.get('sourceSha256') != article.get('revisionWikitextSha256')
            or proof.get('platformFieldSha256') != digest(box['platforms'])
            or proof.get('releaseFieldSha256') != digest(box.get('released') or '')
            or proof.get('originalWinCondition') != 'Recover the Sceptre of Order'
            or proof.get('remakeWinCondition') != 'Recover the DragonBone Staff and defeat Malazak'):
        return None
    try:
        announcement = archived_text(proof['releaseAnnouncement'], RELEASE, root)
        if ('April 17, 2001' not in announcement or 'has shipped to retail outlets' not in announcement
                or 'an original game engine and streamlined play' not in announcement
                or 'the Heroes of Might and Magic: Quest for the DragonBone Staff game for the PlayStation®2' not in announcement
                or set(proof['printedManuals']) != set(MANUALS)
                or not all(manual_matches(root, proof['printedManuals'][role], role) for role in MANUALS)):
            return None
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    return proof
