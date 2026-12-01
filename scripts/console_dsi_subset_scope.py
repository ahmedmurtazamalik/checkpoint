"""Replay Clubhouse Games' complete Nintendo DS release and DSiWare subsets."""

from datetime import date

from console_retained_editions import archived_product_cards


KIND = 'archived-dsiware-subset-scope'
ID = 'wikidata-Q233753'
TITLE = 'Clubhouse Games'
PLATFORMS = ['Nintendo DS']
SOURCE_URL = 'https://en.wikipedia.org/wiki/Clubhouse_Games'
PLATFORM_FIELD = '[[Nintendo DS]]<br />[[Nintendo DSi#Software library|DSiWare]]'
PAGES = {
    'original': 'https://www.nintendo.com/en-gb/Games/Nintendo-DS/42-All-Time-Classics-269879.html',
    'japan': 'https://www.nintendo.co.jp/ds/atgj/index.html',
    'cards': 'https://www.nintendo.co.jp/ds/dsiware/ktrj/index.html',
    'family': 'https://www.nintendo.com/en-gb/Games/Nintendo-DSiWare/A-Little-Bit-of-All-Time-Classics-Family-Games-261927.html',
    'strategy': 'https://www.nintendo.com/en-gb/News/2009/Exclusive-Pokemon-action-world-famous-UNO-and-much-more-to-download-this-week-251104.html',
}


def required(game):
    return game.get('id') == ID


def product_scope(pages):
    original, japan, cards, family, strategy = (pages[role] for role in PAGES)
    japanese_card = japan['raw'].decode('cp932', errors='replace')
    return (
        original['headings'][:1] == ['42 All-Time Classics']
        and 'System: Nintendo DS Release date: 29/09/2006' in original['text']
        and 'Nintendo DS Game Card' in original['text'].splitlines()
        and '42 All-Time Classics features a total of 42 famous games' in original['text']
        and japan['title'] == 'だれでもアソビ大全'
        and 'alt="40種類以上の定番ゲームを1本に収録　だれでもアソビ大全"' in japanese_card
        and 'alt="■発売日：2005年11月3日' in japanese_card
        and cards['title'] == 'ちょっとアソビ大全 じっくりトランプ'
        and '■配信開始日\n：2009年1月28日' in cards['text']
        and '※5つのトランプゲームは、DSソフト『だれでもアソビ大全』および『Wi-Fi対応 世界のだれでもアソビ大全』にも収録されています。' in cards['text']
        and family['headings'][:1] == ['A Little Bit of… All Time Classics™: Family Games']
        and 'System: Nintendo DSi, Nintendo 3DS Release date: 06/11/2009' in family['text']
        and 'features five popular board and parlour-style games: Hearts, Contract Bridge, Dominoes, Dots and Boxes, and Ludo.' in family['text']
        and '19/11/2009' in strategy['text'].splitlines()
        and 'Nintendo DSiWare' in strategy['text'].splitlines()
        and 'A Little Bit of… All-Time Classics: Strategy Games' in strategy['text'].splitlines()
        and 'third and final in the A Little Bit of… All-Time Classics series features five classic games' in strategy['text']
    )


def supporting_proof(game, data, box, maintained, *, root, extract, digest):
    if (not required(game) or game.get('name') != TITLE or game.get('year') != 2005
            or game.get('platforms') != PLATFORMS or not maintained or maintained.get('value') != PLATFORMS
            or box.get('title') != TITLE or box.get('platforms') != PLATFORM_FIELD
            or data.get('sourceUrl') != SOURCE_URL):
        return None
    proofs = [item for item in maintained.get('evidence', []) if item.get('kind') == KIND]
    if len(proofs) != 1:
        return None
    proof = proofs[0]
    if (proof.get('field') != 'platforms' or proof.get('platforms') != PLATFORMS
            or proof.get('sourceUrl') != PAGES['original'] or proof.get('metadataOnly') is not True
            or proof.get('excludedChannel') != 'DSiWare' or not proof.get('basis')
            or proof.get('sourceRevision') != data.get('lastRevisionId')
            or proof.get('sourceSha256') != data.get('revisionWikitextSha256')
            or proof.get('platformFieldSha256') != digest(PLATFORM_FIELD)
            or proof.get('releaseFieldSha256') != digest(box.get('released') or '')):
        return None
    pages = archived_product_cards(proof.get('primaryArtifacts', {}), root=root, urls=PAGES,
                                  minimum=date(2009, 11, 20), extract=extract, digest=digest)
    return proof if pages and product_scope(pages) else None
