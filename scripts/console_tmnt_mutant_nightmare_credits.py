"""Replay the credit split between Konami's console and Hudson's DS teams."""

from datetime import datetime, timezone


GAME_ID = 'wikidata-Q2049867'
KIND = 'archived-mutant-nightmare-production-v1'
WIKI = 'https://en.wikipedia.org/wiki/Teenage_Mutant_Ninja_Turtles_3:_Mutant_Nightmare'
HOME = 'Konami Computer Entertainment Studios'
HANDHELD = 'Hudson Soft'
COMPANIES = [HOME, HANDHELD]
PLATFORMS = ['GameCube', 'PlayStation 2', 'Xbox', 'Nintendo DS']
DOCUMENTS = {
    'issuer': 'https://www.nintendoworldreport.com/news/10587/konami-announces-new-tmnt-games',
    'regionalProduct': 'https://ogdb.eu/index.php?section=title&titleid=69125',
    'handheldStaff': 'https://bdjogos.com.br/jogo.php?id=3213',
    'hudsonStudioStaff': 'https://en.bdjogos.com.br/game.php?id=9509',
}
CLIPS = {
    'home': ('https://archive.org/details/gamecubelongplayteenagemutantninjaturtles3mutantnightmareus',
             '2fb4b2fb5bb8d1b632dbfd609847521b2c6cf87262e69468b0140073ca0f900a', 14700, 14840,
             {'production': 'KONAMI CORPORATION', 'gameDesigner': 'Takayuki Ide'}),
    'handheld': ('https://archive.org/details/NintendoDSLongplay116TeenageMutantNinjaTurtles3MutantNightmare',
                 'f22e068366ae8e16b5621c8215f3d737eb876f7420e73fae3ab11674dcf38136', 21885, 22024,
                 {'gameDesigner': 'Gen Suzuki', 'leadProgrammer': 'Katsuhiko Hosogai',
                  'programmer': 'Akihide Tanimura', 'publishedBy': 'Konami Corporation'}),
}
SHARED_STAFF = {'Gen Suzuki', 'Katsuhiko Hosogai', 'Akihide Tanimura', 'Hajime Hosokawa',
                'Kimio Kizaki', 'Koji Wajima', 'Tetsuhide Iwawaki', 'Osamu Oe'}


def clip_matches(root, role, proof):
    from console_reclassified_profiles import ARCHIVE, sha

    url, fingerprint, start, end, credit = CLIPS[role]
    path = ARCHIVE / (sha(url)[:24] + '-' + fingerprint[:12] + '.mp4')
    absolute = (root / path).resolve()
    return (proof['url'] == url and proof['path'] == path.as_posix() and proof['rawSha256'] == fingerprint
            and absolute.is_relative_to((root / ARCHIVE).resolve()) and proof['startSeconds'] == start
            and proof['endSeconds'] == end and proof['creditTranscription'] == credit
            and datetime.fromisoformat(proof['acquiredAt']).date() <= datetime.now(timezone.utc).date()
            and sha(absolute.read_bytes()) == fingerprint)


def developer_scope(game, article, field, raw_field, values, maintained, *, root):
    from console_reclassified_profiles import archived_text, sha

    if (game.get('id') != GAME_ID or field != 'developer' or game.get('year') != 2005 or game.get('platforms') != PLATFORMS
            or article.get('sourceUrl') != WIKI or raw_field != '[[Konami#Former subsidiaries|Konami Computer Entertainment Studios]]'
            or values != [HOME] or not maintained or maintained.get('value') != ', '.join(COMPANIES)):
        return None
    candidates = [item for item in maintained['evidence'] if item.get('kind') == KIND]
    if len(candidates) != 1:
        return None
    proof = candidates[0]
    try:
        if (proof['field'] != field or proof['metadataOnly'] is not True or proof['sourceUrl'] != DOCUMENTS['issuer']
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['fieldSha256'] != sha(raw_field) or proof['companies'] != COMPANIES
                or proof['developmentByPlatform'] != {device: HANDHELD if device == 'Nintendo DS' else HOME for device in PLATFORMS}
                or set(proof['sourceDocuments']) != set(DOCUMENTS) or set(proof['originalCredits']) != set(CLIPS)):
            return None
        issuer, german, exact_staff, hudson_staff = (
            archived_text(proof['sourceDocuments'][key], url, root) for key, url in DOCUMENTS.items())
        if (not all(clip_matches(root, role, item) for role, item in proof['originalCredits'].items())
                or 'TMNT3 for the PlayStation 2, Xbox and Nintendo GameCube' not in issuer
                or 'TMNT3 for the Nintendo DS utilizes the features of the handheld system' not in issuer
                or 'Nintendo DS\n* Hudson Soft Co., Ltd.' not in german or 'Originalentwicklung' not in german
                or 'desenvolvido pela Hudson e publicado pela Konami' not in exact_staff
                or 'developed by Hudson and published by Hudson' not in hudson_staff
                or not SHARED_STAFF <= set(exact_staff.splitlines()) & set(hudson_staff.splitlines())):
            return None
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    return COMPANIES, [proof]
