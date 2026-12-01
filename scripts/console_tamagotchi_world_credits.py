"""Credit the two documented production studios for the original N64 release."""

from datetime import datetime, timezone

from console_reclassified_profiles import ARCHIVE, archived_text, sha


GAME_ID = 'wikidata-Q2266230'
KIND = 'archived-tamagotchi-world-production-v1'
DEVELOPERS = ['Hudson Soft', 'A.I. Co.']
ARTICLE = 'https://en.wikipedia.org/wiki/64_de_Hakken!!_Tamagotchi:_Minna_de_Tamagotchi_World'
DOCUMENTS = {
    'firsthand': 'https://ephemeralenigmascom.wordpress.com/2026/08/10/64-de-hakken-tamagotchi-minna-de-tamagotchi-world/',
    'studioHistory': 'https://gdri.smspower.org/wiki/index.php/A.I',
    'releasedProduct': 'https://www.famitsu.com/game/title/2113/page/1',
}
ARTIFACTS = {
    'originalStaff': ('https://www.youtube.com/watch?v=ALGusR8s9ng', '.mp4',
                      '8c814a19b9d48c4306f206038e9eb077330948780ccae2037e053cb5acc138ae'),
    'originalManual': ('https://www.emulation64.net/pdf/N64%20-%2064%20de%20Hakken%20Tamagotchi%20Minna%20de%20Tamagotchi%20World%20%28Japonais%29.pdf', '.pdf',
                       '6e880c809f96f8cb8f91c1a7e543914d34cdd559927c88a1d1d4d00c76fca0d8'),
}
STAFF = {
    'designer': ['かねだ ひろゆき', 'のむら なおこ'],
    'programmer': ['さとう かつとし', 'たかはたけ のりひさ'],
    'soundProductManager': ['みつい けいすけ'],
    'mastering': ['いしかわ まさこ'],
    'producer': ['えんどう ひでとし'],
}


def artifact_matches(root, role, item):
    url, suffix, fingerprint = ARTIFACTS[role]
    archive_root = (root / ARCHIVE).resolve()
    relative = ARCHIVE / (sha(url)[:24] + '-' + fingerprint[:12] + suffix)
    archive = (root / relative).resolve()
    if (item['url'] != url or item['path'] != relative.as_posix() or item['rawSha256'] != fingerprint
            or not archive.is_relative_to(archive_root)
            or datetime.fromisoformat(item['acquiredAt']).date() > datetime.now(timezone.utc).date()):
        return False
    if role == 'originalStaff':
        if item.get('startSeconds') != 5150 or item.get('endSeconds') != 5178 or item.get('staffTranscription') != STAFF:
            return False
    elif item.get('coverCredit') != '© BANDAI 1997 © 1997 NINTENDO © 1997 HUDSON SOFT':
        return False
    return sha(archive.read_bytes()) == fingerprint


def developer_scope(game, data, field, raw_field, values, maintained, *, root):
    if (game['id'] != GAME_ID or field != 'developer' or game.get('year') != 1997 or game.get('platforms') != ['Nintendo 64']
            or data.get('sourceUrl') != ARTICLE or raw_field != '[[Hudson Soft]]' or values != ['Hudson Soft']
            or not maintained or maintained.get('value') != ', '.join(DEVELOPERS)):
        return None
    candidates = [row for row in maintained['evidence'] if row.get('kind') == KIND]
    if len(candidates) != 1:
        return None
    proof = candidates[0]
    try:
        if (proof['field'] != field or proof.get('metadataOnly') is not True or proof['sourceUrl'] != ARTICLE
                or proof['sourceRevision'] != data['lastRevisionId'] or proof['sourceSha256'] != data['revisionWikitextSha256']
                or proof['fieldSha256'] != sha(raw_field) or proof['developers'] != DEVELOPERS
                or set(proof['sourceDocuments']) != set(DOCUMENTS) or set(proof['primaryArtifacts']) != set(ARTIFACTS)):
            return None
        first, history, launch = (archived_text(proof['sourceDocuments'][role], url, root) for role, url in DOCUMENTS.items())
        if (not all(artifact_matches(root, role, artifact) for role, artifact in proof['primaryArtifacts'].items())
                or 'Developer(s): A.I. Co. (not that AI), Hudson Soft' not in first.splitlines()
                or 'the in-game credits mention designer names like Hiroyuki Kaneda and Naoko Nomura' not in first
                or 'sound product manager Keisuke Mitsui and Masako Ishikawa' not in first
                or '64 de Hakken! Tamagotchi: Minna de Tamagotchi World (JP Publisher: Bandai)' not in history.splitlines()
                or 'A.I frequently worked with Hudson' not in history or 'Hiroyuki Arai was the original president' not in history
                or not {'発売日1997年12月19日', 'メーカーバンダイ'}.issubset(launch.splitlines())):
            return None
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    return DEVELOPERS, [proof]
