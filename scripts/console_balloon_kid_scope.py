"""Replay Nintendo's preserved Balloon Kid editions and separate Famicom adaptation."""
import copy
from datetime import date, datetime, timezone
import hashlib
from pathlib import Path


GAME_ID = 'wikidata-Q2881381'
TITLE = 'Balloon Kid'
METHOD = 'nintendo-balloon-kid-remix-scope-v1'
PLATFORMS = ['Game Boy', 'Game Boy Color', 'Nintendo 3DS', 'Nintendo Switch']
FIELD = '[[Game Boy]], [[Nintendo Entertainment System|Family Computer]], [[Game Boy Color]]'
RELEASE_FIELD = ("'''''Balloon Kid'''''<br/>{{vgrelease|NA|October 1990}}{{vgrelease|EU|January 31, 1991}}"
                 "'''''Hello Kitty World'''''<br/>{{vgrelease|JP|March 27, 1992}}"
                 "'''''Balloon Fight GB'''''<br/>{{vgrelease|JP|July 31, 2000}}")
URLS = {
    'original-manual': ('https://www.gamesdatabase.org/Media/SYSTEM/Nintendo_Game_Boy/Manual/formated/'
                        'Balloon_Kid_-_1990_-_Nintendo.pdf'),
    'color-interview': ('https://web.archive.org/web/20121022221026id_/http://www.nintendo.co.jp/nom/0008/'
                        'b_fight/page02.html'),
    'color-catalog': 'https://www.nintendo.co.jp/n02/dmg/index.html',
    'japanese-3ds': 'https://www.nintendo.com/jp/titles/50010000007684.html',
    'english-3ds': 'https://www.nintendo.com/en-gb/Games/Game-Boy/Balloon-Kid--275473.html',
    'switch-launch': 'https://www.nintendo.com/us/whatsnew/more-games-flutter-and-float-to-nintendo-classics/',
    'switch-library': 'https://www.nintendo.com/us/store/products/game-boy-nintendo-classics-switch/',
    'famicom-manual': ('https://www.gamingalexandria.com/highquality/fc/Hello%20Kitty%20World/'
                       'Hello%20Kitty%20World%20-%20Manual.pdf'),
    'comparison': 'https://gaminghell.co.uk/BalloonKid4.html',
}
FORMATS = {'original-manual':'pdftotext-v1', 'famicom-manual':'pdf-ocr-v1',
           'color-interview':'visible-html-cp932-v1'}
FAMICOM_PAGES = [2, 7, 8, 24]
ORIGINAL_SOURCES = [
    {'sourceUrl': URLS['original-manual'], 'platforms': ['Game Boy'],
     'basis': 'Nintendo’s 1990 original instructions name the Game Boy and say that Alice follows the balloons of her brother Jim.'},
    {'sourceUrl': URLS['japanese-3ds'], 'platforms': ['Game Boy Color', 'Nintendo 3DS'],
     'basis': 'Nintendo names the 2000 Game Boy Color release and the 2011 3DS download for the same Alice campaign.'},
    {'sourceUrl': URLS['english-3ds'], 'platforms': ['Nintendo 3DS'],
     'basis': 'Nintendo separately lists the western original as a Nintendo 3DS Virtual Console download.'},
    {'sourceUrl': URLS['switch-launch'], 'platforms': ['Nintendo Switch'],
     'basis': 'Nintendo’s dated addition of the western original to the Game Boy library names the exact game and Nintendo Switch service.'},
]
EXCLUDED_RELEASE = {'name':'Hello Kitty World', 'platforms':['NES'], 'relationship':'separate-adaptation',
    'sourceUrl':URLS['famicom-manual'],
    'basis': ('The Famicom manual names Character Soft and the new Kitty, Mimmy and Tippy campaign. A full comparative playthrough '
              'documents taking out Balloon Trip and Vs., adding alternating play, replacing the factory stage, and changing scrolling '
              'and collisions. The separately authored release does not establish hardware for Alice’s campaign.')}


def extract_artifact(raw, role, extract_html, extract_pdf):
    """Decode only the known legacy Japanese Nintendo interview as CP932."""
    if role == 'color-interview':
        return extract_html(raw.decode('cp932').encode())
    if role == 'original-manual':
        return extract_pdf(raw)
    if role == 'famicom-manual':
        from console_manual_ocr import extract_manual_ocr
        return extract_manual_ocr(raw, FAMICOM_PAGES, language='jpn')
    return extract_html(raw)


def release_claim(pages):
    manual, famicom = (pages[role]['pages'] for role in ('original-manual', 'famicom-manual'))
    color, catalog, japan, english = (pages[role] for role in ('color-interview', 'color-catalog', 'japanese-3ds', 'english-3ds'))
    launch, roster, comparison = (pages[role] for role in ('switch-launch', 'switch-library', 'comparison'))
    if (not all(quote in page for page, quote in (
        (manual[2], 'Thank you for selecting "Balloon Kid™" for your Nintendo® GAME BOY™ .'),
        (manual[3], 'Help our Balloon Kid Heroine Alice find her brother Jim, by collecting the balloons'),
        (manual[6], 'VS PLAY - For two player competition'),
        (manual[6], 'BALLOON TRIP - For one player'),
        (manual[7], 'This is an action game that scrolls automatically to the left through eight stages.'),
    ))
        or color['title'] != 'バルーンファイトＧＢ／開発者インタビュー'
        or not all(quote in color['text'] for quote in (
            '90年にＧＢ版が製作された', 'カラー化することによって発売が可能',
            'カラーになったのと、アメリカ版のＧＢ版のときはセーブできなかった',
            '面も８つ用意しました', '２Ｐゲーム', '通信ケーブル', 'バルーントリップ'))
        or 'バルーンファイトＧＢ\nプリライト版\n→2000.7.31\n書き換え\n→2000.8.1' not in catalog['text']
        or japan['headings'][:1] != ['バルーンファイトGB'] or not all(quote in japan['text'] for quote in (
            'メーカー：任天堂', 'ダウンロード版配信開始日：\n2011.10.19', '2000年にニンテンドウパワー向けのゲームボーイカラー用ソフトとして発売',
            '風船につかまって飛ぶアリスを操作して、風に飛ばされた弟を追いかけます。', 'プレイ人数\n1人'))
        or english['headings'][:1] != ['Balloon Kid™'] or not all(quote in english['text'] for quote in (
            'Virtual Console (Nintendo 3DS)\nSystem\nNintendo 3DS (European version)\nRelease date\n26/01/2012',
            'Players\n1\nPublisher\nNintendo', '©1990 Nintendo'))
        or launch['headings'][:1] != ['More games flutter and float to Nintendo Classics']
        or '02/03/26Learn more' not in launch['text'].splitlines() or 'Balloon Kid™' not in launch['headings']
        or 'Game Boy™ – Nintendo Classics\nRegular Price:Free\nNintendo Switch' not in launch['text']
        or 'Float through eight different stages as you follow Jim\'s trail of balloons' not in launch['text']
        or roster['text'].splitlines().count('Balloon Kid™') != 1 or '\nSystem\nNintendo Switch\n' not in roster['text']
        or not all(quote in comparison['text'] for quote in (
            'the Famicom version from 1992- Hello Kitty World', "this isn't a straight port",
            'a mission to rescue her friend Tippy Bear', 'Vs. Play and Balloon Trip have been removed entirely',
            'the factory which is now completely different', 'the game no longer scrolls vertically',
            'Balloon Fight GB is a colourized version of Balloon Kid'))
        or not famicom_manual_matches(famicom)):
        return None
    return {'firstRelease': {'name':TITLE,'platform':'Game Boy','year':1990},
            'retainedColorRelease': {'name':'Balloon Fight GB','platform':'Game Boy Color','date':'2000-07-31'},
            'namedVirtualConsoleReleases': {'platform':'Nintendo 3DS','japan':'2011-10-19','europe':'2012-01-26',
                                             'singlePlayerOnly':True},
            'westernClassicsAddition': {'name':TITLE,'platform':'Nintendo Switch','announced':'2026-02-03'},
            'separateFamicomAdaptation': {'name':'Hello Kitty World','platform':'NES','publisher':'Character Soft','year':1992}}


def famicom_manual_matches(pages):
    # Exact printed Japanese identity, separate protagonists in play, and
    # Character Soft's publisher panel. Whitespace is OCR layout only.
    title, hardware, play, credit = (''.join(pages[index - 1].split()) for index in FAMICOM_PAGES)
    return ('ハローキティワールド' in title and 'ファミリーコンピュータ' in hardware
            and any(quote in play for quote in ('キティまたはミミィ', 'キティまだはミミィ'))
            and '風船をわりながら' in play
            and any(quote in credit for quote in ('株式会社キャラクターソフト', '株式会社キャラフターソフト')))


def proved_release(game, data, box, proof, *, root, extract_html, extract_pdf, digest):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 1990
            or game.get('platforms') != PLATFORMS or data.get('title') != TITLE or box.get('title') != TITLE
            or box.get('platforms') != FIELD or box.get('released') != RELEASE_FIELD
            or digest(data.get('revisionWikitext','')) != data.get('revisionWikitextSha256')
            or proof.get('kind') != 'original-product-scope-review' or proof.get('sourceMethod') != METHOD
            or proof.get('field') != 'platforms' or proof.get('metadataOnly') is not True or not proof.get('basis')
            or proof.get('sourceUrl') != data.get('sourceUrl') or proof.get('sourceRevision') != data.get('lastRevisionId')
            or proof.get('sourceSha256') != data.get('revisionWikitextSha256')
            or proof.get('platformFieldSha256') != digest(FIELD) or proof.get('releaseFieldSha256') != digest(RELEASE_FIELD)
            or proof.get('platforms') != PLATFORMS or proof.get('originalSources') != ORIGINAL_SOURCES
            or proof.get('excludedReleases') != [EXCLUDED_RELEASE]):
        return False
    artifacts = proof.get('primaryArtifacts') or {}
    if not isinstance(artifacts, dict) or set(artifacts) != set(URLS):
        return False
    archive = Path('.cache/console-expansion-3/supplemental/raw')
    cards = {}
    try:
        for role,url in URLS.items():
            artifact = artifacts[role]
            source_id, raw_sha = digest(url)[:24], artifact['rawSha256']
            relative = archive / (source_id + '-' + raw_sha[:12] + ('.pdf' if role.endswith('manual') else '.html'))
            path = (root / relative).resolve()
            observed = datetime.fromisoformat(artifact['fetchedAt']).date()
            if (artifact['sourceId'] != source_id or artifact['sourceUrl'] != url or artifact['finalUrl'] != url
                    or artifact['rawFile'] != relative.as_posix() or not path.is_relative_to((root / archive).resolve())
                    or not date(2026, 2, 3) <= observed <= datetime.now(timezone.utc).date()
                    or artifact['extractionVersion'] != FORMATS.get(role, 'visible-html-v2')):
                return False
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != raw_sha:
                return False
            page = extract_artifact(raw, role, extract_html, extract_pdf)
            if (page['title'] != artifact['title'] or digest(page['text']) != artifact['textSha256']
                    or (role.endswith('manual') and artifact.get('extractionToolVersion') != page['toolVersion'])
                    or (role == 'famicom-manual' and artifact.get('ocr') != page['ocr'])):
                return False
            cards[role] = page
        claim = release_claim(cards)
        return bool(claim and proof.get('releaseClaim') == claim)
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError):
        return False


def supporting_proof(game, data, box, hardware, maintained, **readers):
    if (not maintained or maintained.get('value') != PLATFORMS
            or hardware.get('sourceFieldError') is not None or hardware.get('sourceConsolePlatforms') != ['Game Boy', 'NES', 'Game Boy Color']
            or hardware.get('sourceNonConsolePlatforms') != [] or hardware.get('unsupportedRecordOnlyConsolePlatforms')):
        return None
    evidence = [proof for proof in maintained['evidence'] if proof.get('sourceMethod') == METHOD]
    if len(evidence) == 1 and proved_release(game, data, box, evidence[0], **readers):
        return {**copy.deepcopy(evidence[0]), 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['NES'],
                'metadataOnlyIdentitySources': [],
                'definition': 'Retain Alice’s original Game Boy campaign and Nintendo reissues. The distinct Famicom adaptation is separate.'}
    return None
