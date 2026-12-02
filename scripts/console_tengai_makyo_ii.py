"""Reproduce the original Tengai Makyō II campaign, editions and credits."""

from console_reclassified_profiles import archived_text
from console_game_boy_packages import archive_bytes, artifact_path
from console_zelda_original_release import verified_bytes


GAME_ID = 'wikidata-Q5398134'
TITLE = 'Tengai Makyō II: Manji Maru'
YEAR = 1992
METHOD = 'tengai-ii-original-campaign-editions-v1'
MODE_KIND = 'archived-tengai-ii-single-player-releases'
DEVELOPER_KIND = 'archived-tengai-ii-original-development'
PLATFORMS = ['PC Engine Super CD-ROM²', 'GameCube', 'PlayStation 2', 'Nintendo DS', 'PlayStation 3', 'PSP', 'PS Vita', 'PC Engine Mini']
SOURCE_DEVICES = PLATFORMS[:6]
RAW_HARDWARE = ('[[PC Engine Super CD-ROM²]], [[GameCube]], [[PlayStation 2]], [[Nintendo DS]], [[PlayStation Network]] '
                '(PCE CD version, for the [[PlayStation 3|PS3]] and [[PlayStation Portable|PSP]])')
RAW_RELEASE = ("{{collapsible list|title=March 26, 1992|'''PC Engine Super CD-ROM²'''<br />{{vgrelease|JP|March 26, 1992}}"
               "'''GameCube'''<br />{{vgrelease|JP|September 25, 2003}}'''PlayStation 2'''<br />{{vgrelease|JP|October 2, 2003}}"
               "'''Nintendo DS'''<br />{{vgrelease|JP|March 9, 2006}}'''PlayStation Network'''<br />{{vgrelease|JP|March 17, 2011}}}}")
RAW_MODES = '[[Single-player]], [[multiplayer]]'
RAW_DEVELOPER = '[[Red Entertainment|Red Company]]'
FIELD_ERROR = 'unknown-platform-token:(PCE CD version; for the  and )'
SOURCE_HOLDS = ['selected-source-platform-scope-unresolved']
DEVELOPERS = ['Red Company (original planning and supervision)', 'Hudson Soft (original development)',
              'Alfa System (original programming)', 'Sting (GameCube and PlayStation 2)', 'Suzak (Nintendo DS)']
SOLO = ['Singleplayer']
KONAMI = 'https://www.konami.com/games/jp/ja/products/dl_pspps3vita_tengai_manjimaru_arch/'
NINTENDO = 'https://www.nintendo.co.jp/ds/software/atmj/index.html'
MANUAL = 'https://dds.konami.com/games/manual/pcemini/jp_Tengai.pdf'
MANUAL_SHA256 = 'd4d490cd7df43942d271b6ec08d35fde9d0f92c7a0760a7ff1155974adee4698'
ALIAS = '天外魔境II MANJI MARU'
ARCHIVE_DEVICES = ['PlayStation 3', 'PSP', 'PS Vita']
ARCHIVE_HARDWARE = 'PlayStation®3, PlayStation®Vita, PSP® (PlayStation®Portable)'
SOURCES = {
    'original': 'https://www.famitsu.com/game/title/2719/page/1',
    'originalProgramming': 'https://www.alfasystem.net/a_m/works.html',
    'originalPublisher': 'https://red-entertainment.co.jp/corp/history',
    'originalCreative': 'https://red-entertainment.co.jp/gallery/cat02/392.html',
    'cubeDevelopment': 'https://raido.moe/staff/gc/gc_tengai_makyou_2.html',
    'ps2Development': 'https://raido.moe/staff/ps2/ps2_tengai_makyo_2.html',
    'dsDevelopment': 'https://www.inside-games.jp/article/2006/03/06/18046.html',
    'consoleRelease': 'https://game.watch.impress.co.jp/docs/20030828/tengai.htm',
    'rebuiltCampaign': 'https://www.inside-games.jp/article/2003/08/29/11496.html',
    'cube': 'https://chromagi.com/v2/nintendo/ngc/dol-gt2j-jpn/?lang=ja_JP',
    'ps2': 'https://www.famitsu.com/game/title/2715/page/1',
    'ds': NINTENDO,
    'pspCollection': 'https://m2.4gamer.net/games/062/G006229/',
    'pspOriginalContents': 'https://news.livedoor.com/article/detail/3634108/?_clicked=speciallink_float',
    'digital': KONAMI,
    'vitaHardware': 'https://sonyinteractive.com/jp/press-releases/2011/110914a/',
    'miniRoster': 'https://www.konami.com/games/pcemini/lineup/jp/en/',
    'miniRelease': 'https://www.inside-games.jp/article/2020/03/19/127944.html',
}
CREDIT_ROLES = ('originalProgramming', 'originalPublisher', 'originalCreative', 'cubeDevelopment', 'ps2Development', 'dsDevelopment')
PACKAGES = {
    'cube': ('https://images.launchbox-app.com/41da84fe-c0bd-48e0-a09f-d56ecf19fdbe.jpg',
             'dd5e1af5077d571488489c1bd5d3ac841cb8b1d1b576920374feccb576f0a97e',
             '4988607500115', 'このゲームは1992年発売『天外魔境II 卍MARU』と同じストーリーです。'),
    'ps2': ('https://images.launchbox-app.com/f90462df-1202-4762-8a19-6a5019b930ae.jpg',
            'a40f2ac3ce74814f32b0f348b715a95b40363ade29b5455a20d1e59c4222f552',
             '4988607050665', 'プレイ人数：1人'),
}
DATES = {'PC Engine Super CD-ROM²': '1992-03-26', 'GameCube': '2003-09-25', 'PlayStation 2': '2003-10-02',
         'Nintendo DS': '2006-03-09', 'PSP': '2008-07-31', 'PlayStation 3': '2011-03-17', 'PC Engine Mini': '2020-03-19'}
VITA_SCOPE = 'Konami lists PS Vita in its exact playable original archives product. The cited March 2011 date predates the hardware launch and applies to PS3 and PSP.'
ORIGINAL_SOURCES = [
    {'sourceUrl': SOURCES['original'], 'platforms': ['PC Engine Super CD-ROM²'],
     'basis': 'Famitsu documents Hudson’s March 1992 exact original release and the Super CD-ROM² format.'},
    {'sourceUrl': SOURCES['rebuiltCampaign'], 'platforms': ['GameCube', 'PlayStation 2'],
     'basis': 'Hudson preserved the complete original storyline and setting in the rebuilt GameCube and PlayStation 2 editions.'},
    {'sourceUrl': NINTENDO, 'platforms': ['Nintendo DS'],
     'basis': 'Nintendo identifies Hudson’s original campaign port with full voice and optional touchscreen controls.'},
    {'sourceUrl': SOURCES['pspOriginalContents'], 'platforms': ['PSP'],
     'basis': 'Hudson’s 2008 full PSP compilation includes the original playable second game.'},
    {'sourceUrl': KONAMI, 'platforms': ARCHIVE_DEVICES,
     'basis': 'Konami identifies the digital release as the original PC Engine Super CD-ROM² game.'},
    {'sourceUrl': SOURCES['miniRoster'], 'platforms': ['PC Engine Mini'],
     'basis': 'Konami’s Japanese console lineup includes the original full game.'},
]


def title_alias(title, observed, url, text):
    return (title, observed, url) == (TITLE, ALIAS, KONAMI) and f'{ALIAS}\nPS3®\nPS Vita\nPSP®' in text


def source_hardware(quote, platform, title, url):
    return (quote, title, url) == (ARCHIVE_HARDWARE, ALIAS, KONAMI) and platform in ARCHIVE_DEVICES


def package_claims(root):
    claims = {}
    for role, (url, raw_hash, product, quote) in PACKAGES.items():
        if not archive_bytes(root, url, raw_hash, 'jpg').startswith(b'\xff\xd8\xff'):
            raise ValueError('Expected exact original disc packaging')
        claims[role] = {'sourceUrl': url, 'path': artifact_path(url, raw_hash, 'jpg').as_posix(),
                        'rawSha256': raw_hash, 'productCode': product, 'observedQuote': quote}
    return claims


def company_texts(text):
    return ('1992/03/26\n『天外魔境' in text['originalProgramming']
            and 'アルファ、ハドソンよりプログラム業務を受託。' in text['originalProgramming']
            and '株式会社ハドソンよりPC Engine向け「天外魔境Ⅱ 卍MARU」発売' in text['originalPublisher']
            and 'ジパング' in text['originalCreative'] and '卍MARU' in text['originalCreative']
            and '"GAME CUBE" 版\nスタッフ' in text['cubeDevelopment']
            and '"PlayStation 2" 版\nスタッフ' in text['ps2Development']
            and all('制作\n（株）スティング\n制作プロデューサー' in text[role] for role in ('cubeDevelopment', 'ps2Development'))
            and '2006年3月9日にハドソンから発売される『天外魔境II MANJIMARU』の開発は朱雀' in text['dsDevelopment'])


def released_editions(text):
    return (company_texts(text) and '発売日1992年3月26日' in text['original']
            and 'プレイステーション 2' in text['consoleRelease'] and '発売日はGC版が9月25日で、PS2版が10月2日' in text['consoleRelease']
            and 'シナリオや世界観はオリジナル版を忠実に再現' in text['rebuiltCampaign']
            and '2003年9月25日' in text['cube'] and '発売日2003年10月2日' in text['ps2']
            and '発売日：2006年3月9日' in text['ds'] and 'タッチペンだけでバトルも移動も会話もプレイ' in text['ds']
            and '2008/07/31' in text['pspCollection'] and '【天外魔境コレクション】\n『天外魔境 ZIRIA』\n『天外魔境II』' in text['pspOriginalContents']
            and f'オリジナルハード\nPCエンジン\n' in text['digital'] and ARCHIVE_HARDWARE in text['digital']
            and '2011年03月17日' in text['digital'] and '2011年12月17日(土)から発売' in text['vitaHardware']
            and '\nTengai Makyo II\n（1992）\n' in text['miniRoster']
            and '本日3月19日発売開始' in text['miniRelease'] and '(C)2020 Konami Digital Entertainment' in text['miniRelease'])


def evidence_texts(artifacts, roles, root):
    if set(artifacts) != set(roles) or any(item.get('format') != 'html' for item in artifacts.values()):
        raise ValueError('Tengai requires its exact archival source set')
    return {role: archived_text(artifacts[role], SOURCES[role], root) for role in roles}


def exact_original(game, article, box):
    return (game['id'] == GAME_ID and game['name'] == TITLE and game['year'] == YEAR and game['platforms'] == PLATFORMS
            and article['title'] == TITLE and box['title'] == TITLE and box['platforms'] == RAW_HARDWARE and box['released'] == RAW_RELEASE)


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    try:
        if (not exact_original(game, article, box) or maintained['value'] != PLATFORMS
                or hardware['sourceConsolePlatforms'] != SOURCE_DEVICES or hardware['sourceNonConsolePlatforms']
                or hardware.get('sourceFieldError') != FIELD_ERROR or hardware.get('sourceUnknownPlatforms')):
            return None
        proof, = (item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD)
        if (proof['kind'] != 'original-product-scope-review' or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or proof['platforms'] != PLATFORMS or not proof['basis'] or proof['excludedReleases'] != []
                or proof['sourceUrl'] != article['sourceUrl'] or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['platformFieldSha256'] != digest(RAW_HARDWARE)
                or proof['releaseFieldSha256'] != digest(RAW_RELEASE) or proof['originalSources'] != ORIGINAL_SOURCES
                or proof['japanReleaseDates'] != DATES or proof['vitaReleaseScope'] != VITA_SCOPE
                or proof['originalDiscPackages'] != package_claims(root)):
            return None
        original_manual = proof['originalPublisherBooklet']
        if (original_manual['rawSha256'] != MANUAL_SHA256
                or not verified_bytes(original_manual, MANUAL, '.pdf', root).startswith(b'%PDF-')):
            return None
        if released_editions(evidence_texts(proof['primaryArtifacts'], SOURCES, root)):
            return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': [], 'metadataOnlyIdentitySources': [],
                    'definition': 'The rebuilt and emulated console editions retain the original complete Manjimaru campaign.'}
    except (AttributeError, KeyError, ValueError, OSError, TypeError):
        return None


def modes_scope(game, article, box, maintained, hardware, root, digest):
    try:
        if not exact_original(game, article, box) or box['modes'] != RAW_MODES or maintained['value'] != SOLO or hardware.get('holds'):
            return None
        proof, = (item for item in maintained['evidence'] if item.get('kind') == MODE_KIND)
        scope = hardware['originalProductScopeReview']
        if (scope['sourceMethod'] != METHOD or proof['field'] != 'modes' or proof['metadataOnly'] is not True
                or proof['sourceUrl'] != KONAMI or not proof['basis'] or proof['modes'] != SOLO
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['fieldSha256'] != digest(RAW_MODES) or scope['originalDiscPackages'] != package_claims(root)):
            return None
        sources = scope['primaryArtifacts']
        text = {role: archived_text(sources[role], SOURCES[role], root) for role in ('digital', 'ds', 'cube')}
        if ('プレイ人数\n1人\n' in text['digital'] and 'プレイ人数：１人' in text['ds'] and '\nプレイ人数\n1\n' in text['cube']):
            return proof
    except (AttributeError, KeyError, ValueError, OSError, TypeError):
        return None


def developer_scope(game, article, raw, values, maintained, hardware, root, digest):
    try:
        if (game['id'] != GAME_ID or game['platforms'] != PLATFORMS or raw != RAW_DEVELOPER
                or values != ['Red Company'] or maintained['value'] != ', '.join(DEVELOPERS) or hardware.get('holds')):
            return None
        proof, = (item for item in maintained['evidence'] if item.get('kind') == DEVELOPER_KIND)
        scope = hardware['originalProductScopeReview']
        if (scope['sourceMethod'] != METHOD or proof['field'] != 'developer' or proof['metadataOnly'] is not True
                or proof['sourceUrl'] != SOURCES['originalProgramming'] or not proof['basis'] or proof['companies'] != DEVELOPERS
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['fieldSha256'] != digest(RAW_DEVELOPER)):
            return None
        if company_texts({role: archived_text(scope['primaryArtifacts'][role], SOURCES[role], root)
                          for role in CREDIT_ROLES}):
            return DEVELOPERS, [proof]
    except (AttributeError, KeyError, ValueError, OSError, TypeError):
        return None
