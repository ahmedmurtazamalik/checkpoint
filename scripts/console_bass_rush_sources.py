"""Replay Visco's original Nintendo 64 manual and Dreamcast publisher card."""

from urllib.parse import unquote, urlsplit

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q2887309'
TITLE = 'Bass Rush: ECOGEAR PowerWorm Championship'
DREAMCAST_TITLE = 'BassRush Dream 〜ECOGEAR PowerWorm Championship〜'
DREAMCAST_URL = 'https://web.archive.org/web/20140804090403id_/http://sega.jp/dc/001210/'
DREAMCAST_HARDWARE = '型番\nT-5801M\n価格（税別）\n5,800円\n©2000 VISCO CORPORATION\nドリームキャスト一覧へ戻る'
N64_INDEX = 'https://www.ultra64.net/dark.php?id=Bass+Rush+-+ECOGEAR+PowerWorm+Championship&page=notices'
N64_PDF = ('https://www.ultra64.net/pdf/'
           'N64%20-%20Bass%20Rush%20-%20ECOGEAR%20PowerWorm%20Championship%20%28Japonais%29.pdf')
N64_PDF_SHA = '4c823245de82141e81b729b8e03b6c34ca39997d3178edc2364798d7de387216'
N64_HARDWARE = '@ つ り コ ン 64 の 場合'


def dreamcast_title(canonical, observed, url, text):
    """Verify the port's exact branded product card and original Visco serial."""
    heading = f'{DREAMCAST_TITLE}\nハマる、ビッグファイト！！\nＶＩＳＣＯ\n2000年12月21日発売\n'
    return ((canonical, observed, url) == (TITLE, DREAMCAST_TITLE, DREAMCAST_URL)
            and text.count(heading) == 1 and text.count(DREAMCAST_HARDWARE) == 1
            and 'ジャンル\n釣りシミュレーション\nプレイ人数\n1Ｐ\nメディア\nGD-ROM1枚組' in text
            and 'JANコード\n4959359-00901-0\n' + DREAMCAST_HARDWARE in text)


def hardware_quote(quote, platform, title, url, visually_reviewed_manual):
    return ((quote, platform, title, url, visually_reviewed_manual) in {
        (DREAMCAST_HARDWARE, 'Dreamcast', DREAMCAST_TITLE, DREAMCAST_URL, False),
        (N64_HARDWARE, 'Nintendo 64', TITLE, N64_PDF, True),
    })


def manual_catalog_identity(game, record, pdf, root, extract_html):
    """Bind the graphical original booklet to its direct, exact manual index."""
    identity = record['identity']
    witness = identity['catalogManualIdentity']
    pages = pdf.get('pages', [])
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 2000
            or set(game.get('platforms', [])) != {'Nintendo 64', 'Dreamcast'}
            or record.get('sourceUrl') != N64_PDF or record.get('finalUrl') != N64_PDF
            or record.get('rawSha256') != N64_PDF_SHA or record.get('kind') != 'official-manual'
            or record.get('origin') != 'manual-source-review' or record.get('extractionVersion') != 'pdf-ocr-v1'
            or identity.get('titleQuote') != 'Bass Rush' or identity.get('canonicalTitle') != TITLE
            or identity.get('titlePageNumber') != 7 or identity.get('platforms') != ['Nintendo 64']
            or identity.get('platformQuote') != N64_HARDWARE or len(pages) < 17
            or not pages[6].startswith('Bass Rush - ') or N64_HARDWARE not in pages[16]
            or witness.get('method') != 'archived-bass-rush-n64-manual-index-link-v1'
            or witness.get('format') != 'html' or witness.get('acquiredAt') != record.get('fetchedAt')):
        return False
    text = archived_text(witness, N64_INDEX, root)
    raw = (root / witness['path']).read_bytes()
    index = extract_html(raw)
    path = unquote(urlsplit(N64_PDF).path).lstrip('/')
    return (index['text'] == text
            and index['title'] == ('Notices et Manuels de Bass Rush - ECOGEAR PowerWorm Championship '
                                   'sur Nintendo 64 (N64) - Emulation64.fr')
            and 'Notice : Bass Rush - ECOGEAR PowerWorm Championship (Japonais)' in text
            and '(Manuel en Japonais - 39 pages)\n' in text
            and 'Plate-forme : Nintendo 64 (N64)\n' in text
            and raw.count(f"href='{path}'".encode()) == 2)
