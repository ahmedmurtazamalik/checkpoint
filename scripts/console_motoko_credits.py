"""Replay the exact 1993 Famitsu report of the two original developers."""

from datetime import datetime, timezone

from console_reclassified_profiles import ARCHIVE, sha


GAME_ID = 'wikidata-Q16266786'
TITLE = 'Motoko-chan no Wonder Kitchen'
DEVELOPERS = ['Nintendo', 'Ajinomoto']
KIND = 'archived-motoko-famitsu-joint-development-v1'
FAMITSU_PAGE = 'https://archive.org/download/famitsu-0218/page/n8/mode/1up'
FAMITSU_SHA256 = '563e7eb174c79a9f2dc30514ba80001f3dbab4a6cb01599d56c1c43f8f9adaee'
FAMITSU_REVISION = 'Weekly Famitsu no. 218, February 19, 1993, printed page 9'
ORIGINAL_DEVELOPER_FIELD = '[[Ajinomoto]]'
JOINT_DEVELOPMENT = '味の素と任天堂が、スーパーファミコン用ソフトを共同開発している!?'
FAMITSU_INSPECTION = {
    'printTitle': 'もと子ちゃんのワンダーキッチン',
    'headlineTitle': 'ワンダーキッチン',
    'hardware': 'スーパーファミコン',
    'jointDevelopment': JOINT_DEVELOPMENT,
    'distribution': '味の素マヨネーズの販売促進キャンペーンのプレゼント用に作られた',
}
WALKTHROUGH_URL = 'https://gamefaqs.gamespot.com/snes/926449-motoko-chan-no-wonder-kitchen/faqs/79901'
WALKTHROUGH_HARDWARE = '# Motoko-chan no Wonder Kitchen – Walkthrough\n### Super Nintendo'
FIRSTHAND_URL = 'https://kakuyomu.jp/works/16818093074738502903/episodes/16818093079304808894'
JAPANESE_TITLE = 'もと子ちゃんのワンダーキッチン'
FIRSTHAND_HEADER = '私が遊んだスーパーファミコンソフト\n' + JAPANESE_TITLE + '（味の素・1993年）'


def original_title_alias(canonical, observed, url, text):
    return ((canonical, observed, url) == (TITLE, JAPANESE_TITLE, FIRSTHAND_URL)
            and text.startswith(FIRSTHAND_HEADER + '\n')
            and 'プレイ時期：リリース直後\nソフト入手：親戚にもらう\nクリア状況：エンディングまで' in text)


def exact_review_hardware(quote, platform, title, url):
    return (quote, platform, title, url) in {
        (WALKTHROUGH_HARDWARE, 'SNES', TITLE, WALKTHROUGH_URL),
        (FIRSTHAND_HEADER, 'SNES', JAPANESE_TITLE, FIRSTHAND_URL),
    }


def developer_scope(game, article, box, maintained, root):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 1993
                or game['platforms'] != ['SNES'] or box.get('developer') != ORIGINAL_DEVELOPER_FIELD
                or game['developer'] != ', '.join(DEVELOPERS) or maintained['value'] != game['developer']):
            return None
        proof, = (item for item in maintained['evidence'] if item.get('kind') == KIND)
        relative = ARCHIVE / (sha(FAMITSU_PAGE)[:24] + '-' + FAMITSU_SHA256[:12] + '.jpg')
        path = (root / relative).resolve()
        observed = datetime.fromisoformat(proof['fetchedAt']).date()
        if (proof['field'] != 'developer' or proof['companies'] != DEVELOPERS or proof['metadataOnly'] is not True
                or proof['sourceUrl'] != FAMITSU_PAGE or proof['sourceRevision'] != FAMITSU_REVISION
                or proof['rawFile'] != relative.as_posix() or proof['sourceSha256'] != FAMITSU_SHA256
                or not path.is_relative_to((root / ARCHIVE).resolve()) or observed > datetime.now(timezone.utc).date()
                or proof['excerpt'] != JOINT_DEVELOPMENT or proof['visualInspection'] != FAMITSU_INSPECTION
                or proof['fieldSha256'] != sha(ORIGINAL_DEVELOPER_FIELD)
                or proof['selectedSourceUrl'] != article['sourceUrl']
                or proof['selectedSourceRevision'] != article['lastRevisionId']
                or proof['selectedSourceSha256'] != article['revisionWikitextSha256']):
            return None
        raw = path.read_bytes()
        if not raw.startswith(b'\xff\xd8') or sha(raw) != FAMITSU_SHA256:
            return None
        return DEVELOPERS, [proof]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
