"""Authenticate the original Crackout disk release and mobile adaptation scope."""

from console_reclassified_profiles import ARCHIVE, archived_text, sha
from console_manual_ocr import extract_manual_ocr


GAME_ID = 'wikidata-Q3001971'
TITLE = 'Crackout'
KIND = 'archived-crackout-famicom-first-release-v1'
MANUAL_URL = ('https://www.gamingalexandria.com/fds/Nazo%20no%20Kabe%20-%20Block%20Kuzushi/'
              'Nazo%20no%20Kabe%20-%20Block%20Kuzushi%20-%20Manual.pdf')
MANUAL_SHA = 'fc4e9fc6bcd15e80ce8c2cf04ebf009a49234a1db8e5b965d72d3c1f3af7195e'
MOBILE = {
    'serviceLaunch': 'https://game.watch.impress.co.jp/docs/20020710/konami.htm',
    'changedRules': 'https://appget.com/garake/apps/1898/',
}
HARDWARE = 'Famicom Disk System'
HARDWARE_QUOTE = 'ディスクシステムの説\n明書も、よく読もう／'
TITLE_QUOTE = '謎 の壁／ブロックくずし'
PRINT_DATE = '1986 年 12 月 13 日 初版'
PLATFORMS = ['NES', HARDWARE]
RELEASE_FIELD = ("'''Family Computer Disk System'''\n{{vgrelease|JP|December 13, 1986}}\n"
                 "'''Nintendo Entertainment System'''{{vgrelease|EU|1991{{fact|date=October 2025}}|AUS|1991{{fact|date=October 2025}}}}")
PLATFORM_FIELD = '[[Family Computer Disk System]], [[Nintendo Entertainment System]]'


def manual_hardware(record, platform):
    identity = record.get('identity', {})
    return (platform == HARDWARE and record.get('id') == GAME_ID and record.get('kind') == 'official-manual'
            and record.get('sourceUrl') == MANUAL_URL and record.get('rawSha256') == MANUAL_SHA
            and record.get('extractionVersion') == 'pdftotext-v1' and identity.get('platformQuote') == HARDWARE_QUOTE
            and identity.get('titleQuote') == TITLE_QUOTE and identity.get('titlePageNumber') == 47)


def historical_claim(mobile):
    launch, adaptation = (mobile[key] for key in MOBILE)
    if not all((
            'を7月10日から開始した。' in launch,
            '■ 謎の壁ブロック崩し' in launch,
            '懐かしのブロック崩しゲームのアレンジ版「謎の壁」がEZwebにも登場。' in launch,
            '本アプリは、iモード版を上回る全50面を収録。最終面にはボスキャラクタが登場' in launch,
            'ファミコンディスクシステムの「謎の壁」がiアプリで登場！' in adaptation,
            'オリジナルはキーワードを集めるというちょっと変わったブロック崩しでしたが、iアプリでは単純なブロック崩しとして楽しめるようにアレンジ。' in adaptation,
    )):
        return None
    return {'firstPrint': {'date': '1986-12-13', 'hardware': HARDWARE, 'publisher': 'Konami', 'productCode': 'KDS-NZN'},
            'mobileAdaptation': {'hardware': 'Mobile phone', 'releaseEstablishedBy': '2002-07-10',
                                 'changedObjective': 'Removed the console game’s riddle to gather and enter a four-letter key'}}


def retained_hardware_valid(game, article, box, proof, root, digest):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 1986 or game['platforms'] != PLATFORMS
                or box['title'] != TITLE or box['platforms'] != PLATFORM_FIELD or box['released'] != RELEASE_FIELD
                or proof['kind'] != KIND or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or not proof['basis'] or proof['sourceUrl'] != MANUAL_URL or proof['platforms'] != [HARDWARE]
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['platformFieldSha256'] != digest(PLATFORM_FIELD) or proof['releaseFieldSha256'] != digest(RELEASE_FIELD)):
            return False
        manual = proof['manual']
        path = ARCHIVE / (sha(MANUAL_URL)[:24] + '-' + MANUAL_SHA[:12] + '.pdf')
        if manual['path'] != path.as_posix() or manual['rawSha256'] != MANUAL_SHA:
            return False
        text = archived_text(manual, MANUAL_URL, root)
        if TITLE_QUOTE not in text or HARDWARE_QUOTE not in text or 'KDS‑NZN' not in text:
            return False
        ocr = extract_manual_ocr((root / path).read_bytes(), [3, 5, 8, 15, 19, 39, 47], language='jpn')
        if (ocr['ocr'] != proof['editionOcr'] or PRINT_DATE not in ocr['pages'][46]
                or '1 文字 ずつ' not in ocr['pages'][7] or 'キ ー ボ ー ド に 入力 し よう' not in ocr['pages'][38]):
            return False
        artifacts = proof['mobileSources']
        claim = historical_claim({role: archived_text(artifacts[role], url, root) for role, url in MOBILE.items()})
        return bool(claim and set(artifacts) == set(MOBILE) and proof['verifiedRelease'] == claim)
    except (AttributeError, KeyError, IndexError, OSError, TypeError, ValueError):
        return False
