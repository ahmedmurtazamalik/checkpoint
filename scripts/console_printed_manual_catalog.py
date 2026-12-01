"""Exact catalog-to-manual identity when the printed cover title is graphical."""
import datetime as dt
import hashlib
import re
from urllib.parse import urlsplit


CATALOG = 'https://www.gamesdatabase.org/game/nintendo-game-boy/tiny-toon-adventures-2-montanas-movie-madness'
MANUAL = ('https://www.gamesdatabase.org/Media/SYSTEM/Nintendo_Game_Boy/Manual/formated/'
          'Tiny_Toon_Adventures_2_-_Montana-s_Movie_Madness_-_1993_-_Konami.pdf')
TITLE = "Tiny Toon Adventures 2: Montana's Movie Madness"
SUBTITLE = "Montana's Movie Madness"
CATALOG_HEADING = "Tiny Toon Adventures 2 - Montana's Movie Madness - Nintendo Game Boy"
BOOKLET = 'DMG-T8-USA'
JUMP_INDEX = 'https://www.nintendo.co.jp/clvj/manuals/index.html'
JUMP_MANUAL = 'https://www.nintendo.co.jp/clvj/manuals/pdf/CLV-P-HBABJ.pdf'
JUMP_TITLE = 'Famicom Jump II: Saikyō no Shichinin'
JUMP_PRINT_TITLE = 'ファミコンジャンプII 最強の7人'
TOM_JERRY_ID = 'wikidata-Q22019772'
TOM_JERRY_TITLE = 'Tom and Jerry: The Movie'
TOM_JERRY_INDEX = 'https://www.gamesdatabase.org/game/sega-master-system/tom-and-jerry-the-movie.aspx'
TOM_JERRY_MANUAL = ('https://www.gamesdatabase.org/Media/SYSTEM/Sega_Master_System/Manual/formated/'
                    'Tom_And_Jerry_-_The_Movie_-_Sega.pdf')
TOM_JERRY_HEADING = 'Tom And Jerry - The Movie - Sega Master System'


def nintendo_jump_title(game, record, pdf, root, extract_html):
    identity = record['identity']
    witness = identity['catalogManualIdentity']
    if (game.get('name') != JUMP_TITLE or game.get('year') != 1991
            or record.get('sourceUrl') != JUMP_MANUAL or record.get('finalUrl') != JUMP_MANUAL
            or record.get('kind') != 'official-manual' or record.get('origin') != 'manual-source-review'
            or record.get('extractionVersion') != 'pdf-ocr-v1'
            or identity.get('canonicalTitle') != JUMP_TITLE or identity.get('titleQuote') != '最強'
            or identity.get('platforms') != ['NES'] or identity.get('titlePageNumber') != 7
            or witness.get('method') != 'archived-nintendo-manual-index-link-v1'
            or witness.get('sourceUrl') != JUMP_INDEX or witness.get('finalUrl') != JUMP_INDEX
            or witness.get('catalogTitle') != JUMP_PRINT_TITLE or len(pdf.get('pages', [])) < 7):
        return False
    raw_dir = (root / '.cache/console-expansion-3/supplemental/raw').resolve()
    url_id = hashlib.sha256(JUMP_INDEX.encode()).hexdigest()[:24]
    path = (root / witness['rawFile']).resolve()
    observed = dt.datetime.fromisoformat(witness['fetchedAt'].replace('Z', '+00:00')).date()
    if (not path.is_relative_to(raw_dir) or not path.is_file()
            or path.name != url_id + '-' + witness['rawSha256'][:12] + '.html'
            or witness['sourceId'] != url_id or observed > dt.datetime.now(dt.timezone.utc).date()):
        return False
    raw = path.read_bytes()
    catalog = extract_html(raw, include_image_labels=True)
    link = rb'<a\s+href="pdf/CLV-P-HBABJ\.pdf"[^>]*>([^<]*(?:<(?!/a>)[^>]*>[^<]*)*)</a>'
    items = re.findall(link, raw)
    alt = ('alt="' + JUMP_PRINT_TITLE + '"').encode()
    return (hashlib.sha256(raw).hexdigest() == witness['rawSha256']
            and hashlib.sha256(catalog['text'].encode()).hexdigest() == witness['textSha256']
            and JUMP_PRINT_TITLE in catalog['text'] and len(items) == 1 and items[0].count(alt) == 1
            and '最強' in pdf['pages'][6] and 'ROM' in pdf['pages'][6])


def exact_title(game, record, pdf, root, extract_html):
    from console_licensed_print_variants import PRINTED_BOOKLETS, issued_booklet_title
    from console_bartman_radioactive_man import GAME_ID as bartman_id, manual_catalog_identity as bartman_manual
    from console_ferrari_flintstones_variants import FERRARI, ferrari_manual_title
    from console_bass_rush_sources import GAME_ID as bass_rush_id, manual_catalog_identity as bass_rush_manual
    from console_fu_un_bakumatsu import GAME_ID as bakumatsu_id, manual_catalog_identity as bakumatsu_manual
    from console_kawasaki_modes import GAME_ID as kawasaki_id, manual_catalog_identity as kawasaki_manual
    from console_super_return_jedi import GAME_ID as jedi_id, manual_catalog_identity as jedi_manual
    from console_thq_adaptations import NICKTOONS, nicktoons_manual_identity
    if game.get('id') in PRINTED_BOOKLETS:
        return issued_booklet_title(game, record, pdf)
    if game.get('id') == FERRARI:
        return ferrari_manual_title(game, record, pdf)
    if game.get('id') == bass_rush_id:
        return bass_rush_manual(game, record, pdf, root, extract_html)
    if game.get('id') == bartman_id:
        return bartman_manual(game, record, pdf, root, extract_html)
    if game.get('id') == jedi_id:
        return jedi_manual(game, record, pdf, root, extract_html)
    if game.get('id') == bakumatsu_id:
        return bakumatsu_manual(game, record, pdf, root, extract_html)
    if game.get('id') == kawasaki_id:
        return kawasaki_manual(game, record, pdf, root, extract_html)
    if game.get('id') == NICKTOONS:
        return nicktoons_manual_identity(game, record, pdf, root)
    if game.get('id') == 'wikidata-Q4893630':
        return nintendo_jump_title(game, record, pdf, root, extract_html)
    if game.get('id') == TOM_JERRY_ID:
        return tec_toy_tom_jerry_title(game, record, pdf, root, extract_html)
    identity = record['identity']
    witness = identity['catalogManualIdentity']
    if (game.get('id') != 'wikidata-Q2484898' or game.get('name') != TITLE or game.get('year') != 1993
            or record.get('sourceUrl') != MANUAL or record.get('finalUrl') != MANUAL
            or record.get('kind') != 'official-manual' or record.get('origin') != 'manual-source-review'
            or record.get('extractionVersion') != 'pdftotext-v1'
            or identity.get('canonicalTitle') != TITLE or identity.get('titleQuote') != SUBTITLE
            or identity.get('platforms') != ['Game Boy'] or identity.get('titlePageNumber') != 5
            or witness.get('method') != 'archived-manual-catalog-link-and-printed-code-v1'
            or witness.get('sourceUrl') != CATALOG or witness.get('finalUrl') != CATALOG
            or witness.get('catalogTitle') != CATALOG_HEADING or witness.get('bookletCode') != BOOKLET
            or len(pdf.get('pages', [])) < 5
            or BOOKLET not in pdf['pages'][0] or SUBTITLE not in pdf['pages'][4].splitlines()):
        return False
    raw_dir = root / '.cache/console-expansion-3/supplemental/raw'
    url_id = hashlib.sha256(CATALOG.encode()).hexdigest()[:24]
    archive_name = url_id + '-' + witness['rawSha256'][:12] + '.html'
    path = (root / witness['rawFile']).resolve()
    observed = dt.datetime.fromisoformat(witness['fetchedAt'].replace('Z', '+00:00')).date()
    if (not path.is_relative_to(raw_dir.resolve()) or path.name != archive_name
            or witness['sourceId'] != url_id or observed > dt.datetime.now(dt.timezone.utc).date()
            or witness['coverTextSha256'] != hashlib.sha256(pdf['pages'][0].encode()).hexdigest()):
        return False
    raw = path.read_bytes()
    catalog = extract_html(raw)
    url_path = urlsplit(MANUAL).path.encode()
    return (hashlib.sha256(raw).hexdigest() == witness['rawSha256']
            and hashlib.sha256(catalog['text'].encode()).hexdigest() == witness['textSha256']
            and catalog['headings'] == [CATALOG_HEADING]
            and catalog['title'] == CATALOG_HEADING + ' - Games Database'
            and 'Publisher:Konami Info\nDeveloper:Konami Info\nYear:1993\n' in catalog['text']
            and raw.replace(b'//Manual/', b'/Manual/').count(url_path) == 1)


def tec_toy_tom_jerry_title(game, record, pdf, root, extract_html):
    from console_reclassified_profiles import archived_text

    identity = record['identity']
    witness = identity['catalogManualIdentity']
    if (game.get('name') != TOM_JERRY_TITLE or game.get('year') != 1992
            or record.get('sourceUrl') != TOM_JERRY_MANUAL or record.get('finalUrl') != TOM_JERRY_MANUAL
            or record.get('kind') != 'official-manual' or record.get('origin') != 'manual-source-review'
            or record.get('extractionVersion') != 'pdf-ocr-v1'
            or identity.get('canonicalTitle') != TOM_JERRY_TITLE or identity.get('titleQuote') != 'TOM E JERRY'
            or identity.get('platforms') != ['Sega Master System'] or identity.get('titlePageNumber') != 3
            or witness.get('method') != 'archived-tec-toy-tom-jerry-manual-link-v1'
            or witness.get('format') != 'html' or witness.get('acquiredAt') != record.get('fetchedAt')):
        return False
    pages = pdf.get('pages', [])
    if len(pages) < 3 or 'Coloque o cartucho TOM E JERRY no console, conforme' not in pages[2]:
        return False
    text = archived_text(witness, TOM_JERRY_INDEX, root)
    raw = (root / witness['path']).read_bytes()
    page = extract_html(raw)
    path = urlsplit(TOM_JERRY_MANUAL).path.encode()
    return (page['title'] == TOM_JERRY_HEADING + ' - Games Database'
            and page['headings'] == [TOM_JERRY_HEADING] and page['text'] == text
            and 'Publisher:Sega Info\nDeveloper:Sims Info' in text
            and raw.replace(b'//Manual/', b'/Manual/').count(path) == 1)
