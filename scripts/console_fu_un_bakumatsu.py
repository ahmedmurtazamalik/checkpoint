"""Verify the exact Fu-un Bakumatsu-den releases and scoped player counts."""

from datetime import datetime, timezone
from html import unescape
import re

from console_reclassified_profiles import ARCHIVE, archived_text, sha


GAME_ID = 'wikidata-Q5506830'
TITLE = 'Fu-un Bakumatsu-den'
ORIGINAL_TITLE = '風雲 幕末伝'
PORTABLE_TITLE = '風雲 新撰組 -幕末伝- Portable'
PLATFORMS = ['PlayStation 2', 'PSP', 'PlayStation 3']
PS3_URL = ('https://web.archive.org/web/20161008125036id_/'
           'http://www.jp.playstation.com/software/title/jp0128npjd00070_000000000000000000.html')
PS3_TITLE = '風雲 幕末伝 | ソフトウェアカタログ | プレイステーション® オフィシャルサイト'
PS3_STORE = ('https://web.archive.org/web/20191116005824id_/'
             'https://store.playstation.com/ja-jp/product/JP0128-NPJD00070_00-0000000000000000')
PS2_SPECS = 'https://web.archive.org/web/20050209010854id_/http://www.genki.co.jp/games/bmd/about/index.html'
PS2_EVENT = 'https://game.watch.impress.co.jp/docs/20041213/genki.htm'
PS2_EVENT_HEADING = '元気、PS2「風雲 幕末伝」完成記念発表会'
PSP_RELEASE = 'https://www.4gamer.net/games/098/G009872/20091120051/'
PSP_CATALOG = 'https://www.fromsoftware.jp/jp/manual.html'
PSP_MANUAL_PATH = '/jp/static/pdf/078_FU-UN_SHINSENGUMI.pdf'
PSP_MANUAL = 'https://www.fromsoftware.jp' + PSP_MANUAL_PATH
PSP_OCR_TITLE = '風 厩 新 据 組 - 玉林 記 - Portabiks'
PSP_OCR_HARDWARE = 'この ゾ フ ト ウェ ア は PSPb (PlayStatonbPortable] 専 用 で す'
PSP_CATALOG_METHOD = 'archived-fromsoftware-original-manual-link-v1'
PS2_PROOF = ('タイトル\n風雲 幕末伝\n読み仮名\nふううんばくまつでん\n英文表記\nFU-UN BAKUMATSU-DEN\n'
             'プラットフォーム\nPlayStation 2\n発売日\n2005年1月20日\nジャンル\n本格歴史アクション\nプレイヤー\n1〜2人')
PS3_CARD = ('風雲 幕末伝\n元気(株)\n配信日\n2014年12月17日\n販売価格\n1,200円 （税込）\n'
            'ジャンル\n本格歴史アクション\nフォーマット\nPS3®\n販売形態\nダウンロード')
PS3_PLAY = 'この作品は、PS3で楽しめます。PS2アーカイブスについて詳しくはこちら。'
PS3_MODE = 'プレイヤー\n1～2人'
PSP_MODE = 'プレイ人数：1人'
MODE_KIND = 'archived-fu-un-bakumatsu-edition-player-count-v1'
MODE_BASIS = 'publisher-fu-un-bakumatsu-ps2-ps3-two-player'
ALIAS_METHOD = 'literal-fu-un-bakumatsu-edition-title-v1'


def source_hardware(url, platform, title, quote):
    if url == PSP_MANUAL:
        return (platform, title, quote) == ('PSP', TITLE, PSP_OCR_HARDWARE)
    if title != ORIGINAL_TITLE:
        return False
    return (url, platform, quote) in {(PS3_URL, 'PlayStation 3', PS3_CARD),
                                      (PS2_EVENT, 'PlayStation 2', PS2_EVENT_HEADING)}


def manual_catalog_identity(game, record, pdf, root, extract_html):
    identity = record['identity']
    witness = identity['catalogManualIdentity']
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 2005
            or record.get('sourceUrl') != PSP_MANUAL or record.get('finalUrl') != PSP_MANUAL
            or record.get('kind') != 'official-manual' or record.get('origin') != 'manual-source-review'
            or record.get('extractionVersion') != 'pdf-ocr-v1' or identity.get('platforms') != ['PSP']
            or identity.get('canonicalTitle') != TITLE or identity.get('titlePageNumber') != 2
            or identity.get('titleQuote') != PSP_OCR_TITLE or identity.get('platformQuote') != PSP_OCR_HARDWARE
            or witness.get('method') != PSP_CATALOG_METHOD or witness.get('sourceUrl') != PSP_CATALOG
            or witness.get('finalUrl') != PSP_CATALOG or witness.get('catalogTitle') != PORTABLE_TITLE
            or len(pdf.get('pages', [])) < 2 or PSP_OCR_TITLE not in pdf['pages'][1]
            or PSP_OCR_HARDWARE not in pdf['pages'][1]):
        return False
    source_id = sha(PSP_CATALOG)[:24]
    path = ARCHIVE / (source_id + '-' + witness['rawSha256'][:12] + '.html')
    resolved = (root / path).resolve()
    observed = datetime.fromisoformat(witness['fetchedAt']).date()
    if (witness.get('sourceId') != source_id or witness.get('rawFile') != path.as_posix()
            or not resolved.is_relative_to((root / ARCHIVE).resolve())
            or observed > datetime.now(timezone.utc).date()):
        return False
    raw = resolved.read_bytes()
    catalog = extract_html(raw)
    links = re.findall(r'<a class="link_pdf" href="' + re.escape(PSP_MANUAL_PATH) + r'"[^>]*>([^<]+)</a>',
                       raw.decode('utf-8'))
    return (sha(raw) == witness['rawSha256'] and sha(catalog['text']) == witness['textSha256']
            and [' '.join(unescape(link).split()) for link in links] == [PORTABLE_TITLE])


def release_claim(extracted, game, observed):
    text = extracted['text']
    release = '2014-12-17'
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 2005
            or extracted['title'] != PS3_TITLE or text.count(PS3_CARD) != 1 or text.count(PS3_PLAY) != 1
            or 'ゲームアーカイブスの種類\nPS2' not in text or release > observed):
        raise ValueError('Exact dated Sony Japan PS3 reissue is missing')
    return {'layout': 'playstation-japan-bakumatsu-ps3-download', 'originalTitle': TITLE,
            'platforms': ['PlayStation 3'], 'releaseDates': {'PlayStation 3': release},
            'observedAvailableOn': observed, 'quotes': [PS3_PLAY, PS3_CARD]}


def title_alias(game, article, platforms, digest):
    opening = article.get('revisionWikitext', '').split('\n==', 1)[0]
    original = "{{nihongo|'''''Fu-un Bakumatsu-den'''''|風雲 幕末伝}} is a Japanese [[PlayStation 2]] game made in 2005"
    handheld = ('it was remade for the [[PlayStation Portable]] as '
                "{{nihongo|''Fu-un Shinsengumi -Bakumatsu-den- Portable''|風雲 新撰組‐幕末伝‐portable}}")
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 2005
            or article.get('title') != TITLE or opening.count(original) != 1 or opening.count(handheld) != 1
            or digest(article['revisionWikitext']) != article['revisionWikitextSha256']):
        return None
    if platforms in (['PlayStation 2'], ['PlayStation 3']):
        value, excerpt = ORIGINAL_TITLE, original
    elif platforms == ['PSP']:
        value, excerpt = PORTABLE_TITLE, handheld
    else:
        return None
    return {'method': ALIAS_METHOD, 'value': value, 'excerpt': excerpt, 'sourceUrl': article['sourceUrl'],
            'revisionId': article['lastRevisionId'], 'sourceSha256': article['revisionWikitextSha256'],
            'openingWikitextSha256': digest(opening)}


def mode_claim(artifacts, root):
    urls = {'ps2': PS2_SPECS, 'ps3': PS3_URL, 'ps3Store': PS3_STORE, 'psp': PSP_RELEASE}
    if set(artifacts) != set(urls) or any(artifact.get('format') != 'html' for artifact in artifacts.values()):
        return None
    texts = {role: archived_text(artifacts[role], url, root) for role, url in urls.items()}
    if not all((
            PS2_PROOF in texts['ps2'] and '品番\nSLPM-65813' in texts['ps2'],
            PS3_CARD in texts['ps3'] and PS3_MODE in texts['ps3'],
            '本コンテンツ及び解説書は、PlayStation®2版発売当時の内容を再現しております。' in texts['ps3Store'],
            '・このソフトウェアは、PlayStation®3でお楽しみいただけます。' in texts['ps3Store'],
            '元気株式会社より2005年1月20日にPlayStation2で発売された' in texts['psp'],
            '配信元\nフロム・ソフトウェア' in texts['psp'],
            '対応機種\nＰＳＰ\nジャンル\n本格歴史アクション\nプレイヤー人数\n１名' in texts['psp'],
            '\n発売日：2009/12/10\n' in texts['psp'] and '\n' + PSP_MODE + '\n' in texts['psp'],
    )):
        return None
    return {'PlayStation 2': [1, 2], 'PlayStation 3': [1, 2], 'PSP': [1]}


def mode_evidence(game, article, box, maintained, source, root, digest):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 2005 or game['platforms'] != PLATFORMS
                or maintained['value'] != ['Singleplayer', 'Multiplayer'] or box['modes'] != '[[Single-player]]'
                or source['url'] != PS3_URL or source['platformScope'] != ['PlayStation 3']
                or source['kind'] != 'supplemental-official-product' or source['objectiveOnly']
                or source['text'].count(PS3_MODE) != 1):
            return None
        proof, = (item for item in maintained['evidence'] if item.get('kind') == MODE_KIND)
        if (proof['sourceUrl'] != PS3_URL or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['metadataOnly'] is not True
                or proof['modeFieldSha256'] != digest(box['modes']) or proof['modes'] != maintained['value']):
            return None
        claim = mode_claim(proof['primaryArtifacts'], root)
        if not claim or proof['editionPlayerCounts'] != claim:
            return None
        start = source['text'].index(PS3_MODE)
        keys = ('sourceSha256', 'sectionSha256', 'supplementalSourceId', 'sourceAcquisitionId', 'manifestEntrySha256',
                'platformScope', 'reviewedScopeBasis', 'sourceArtifactKind', 'sourceLicense')
        return {**{key: source[key] for key in keys}, 'tag': 'Multiplayer', 'sourceUrl': PS3_URL,
                'section': source['field'], 'sourceField': source['field'], 'sourceKind': source['kind'],
                'sourceTextSha256': source['sectionSha256'], 'excerpt': PS3_MODE, 'matchStart': start,
                'matchEnd': start + len(PS3_MODE), 'modePlatformScope': ['PlayStation 2', 'PlayStation 3'],
                'basis': MODE_BASIS}
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
