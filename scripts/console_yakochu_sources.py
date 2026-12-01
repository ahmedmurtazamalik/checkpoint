"""Verify the original Japanese Nintendo guide and Athena's product page."""

from datetime import datetime, timezone

from console_reclassified_profiles import ARCHIVE, sha


GAME_ID = 'wikidata-Q11431230'
TITLE = 'Yakōchū'
PUBLISHER = 'Athena'
KIND = 'archived-yakochu-original-publisher-v1'
SFC_URL = 'https://web.archive.org/web/20070120162455id_/http://www.nintendo.co.jp/n03/sf/npothers/pdf/adij.pdf'
GBC_URL = 'https://web.archive.org/web/20090414074124id_/http://www.athena-game.co.jp/yakogb/ygb.html'
SFC_HEADER = '● SHVC-ADJJ●ヤコウチュウ\nや こ う ち ゅ う\n夜光虫\nアテナ ●商品番号 221317 ●書き換え価格 : 1000円'
GBC_HEADER = '名称夜光虫GB対応機種ゲームボーイカラー専用'
RELEASE = '弊社より１９９５年に発売され好評を博したＳＦＣ用テキストアドベンチャーゲーム\n「夜光虫」のゲームボーイ移植版です。'
SFC_HARDWARE = 'カセットをスーパーファミコンに差し込み'
ARTIFACTS = {
    'nintendo': (SFC_URL, '.pdf', 'd2c56be4e47c7d6834f7277ead0e1a90a576b8d9bf9f9b6b71b583c5b7e19862'),
    'athena': (GBC_URL, '.html', '099dbf97eccbbd5af0ec4bcd542373d3fad17f19fba9d13a51bb36b590d7cf90'),
}


def own_product_title(canonical, observed, url, text):
    if canonical != TITLE:
        return False
    if url == SFC_URL and observed == '夜光虫':
        return text.startswith(SFC_HEADER + '\n') and SFC_HARDWARE in text
    return (url == GBC_URL and observed == '夜光虫GB' and text.startswith(GBC_HEADER + '\n')
            and '著作権表示(c) Athena 1999' in text and RELEASE in text)


def own_athena_header(canonical, observed, url, text):
    # The original Athena HTML labels the product in its opening specification
    # table. Its browser title is the site builder's default Untitled Document.
    return url == GBC_URL and own_product_title(canonical, observed, url, text)


def exact_hardware(quote, platform, title, url):
    return (quote, platform, title, url) in {
        (SFC_HARDWARE, 'SNES', '夜光虫', SFC_URL),
        (GBC_HEADER, 'Game Boy Color', '夜光虫GB', GBC_URL),
    }


def preserved_artifact(root, label, receipt):
    url, suffix, fingerprint = ARTIFACTS[label]
    relative = ARCHIVE / (sha(url)[:24] + '-' + fingerprint[:12] + suffix)
    path = (root / relative).resolve()
    observed = datetime.fromisoformat(receipt['fetchedAt']).date()
    if (receipt['sourceUrl'] != url or receipt['rawFile'] != relative.as_posix()
            or receipt['rawSha256'] != fingerprint
            or not path.is_relative_to((root / ARCHIVE).resolve())
            or observed > datetime.now(timezone.utc).date()):
        raise ValueError('Wrong original Yakōchū source receipt')
    raw = path.read_bytes()
    if sha(raw) != fingerprint:
        raise ValueError('Original Yakōchū source changed')
    return raw


def publisher_scope(game, article, box, maintained, root, extract_html, extract_pdf):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 1995
                or game['platforms'] != ['SNES', 'Game Boy Color'] or game['publisher'] != PUBLISHER
                or box.get('publisher') or maintained['value'] != PUBLISHER):
            return None
        proof, = (item for item in maintained['evidence'] if item.get('kind') == KIND)
        if (proof['field'] != 'publisher' or proof['companies'] != [PUBLISHER]
                or proof['metadataOnly'] is not True or proof['sourceUrl'] != GBC_URL
                or proof['sourceRevision'] != 'Wayback 20090414074124'
                or proof['sourceSha256'] != ARTIFACTS['athena'][2]
                or proof['fieldSha256'] != sha(box.get('publisher', '')) or proof['excerpt'] != RELEASE
                or proof['selectedSourceUrl'] != article['sourceUrl']
                or proof['selectedSourceRevision'] != article['lastRevisionId']
                or proof['selectedSourceSha256'] != article['revisionWikitextSha256']):
            return None
        documents = proof['creditDocuments']
        if set(documents) != set(ARTIFACTS):
            return None
        nintendo = extract_pdf(preserved_artifact(root, 'nintendo', documents['nintendo']))
        athena = extract_html(preserved_artifact(root, 'athena', documents['athena']))
        if not (own_product_title(TITLE, '夜光虫', SFC_URL, nintendo['text'])
                and own_athena_header(TITLE, '夜光虫GB', GBC_URL, athena['text'])):
            return None
        return [PUBLISHER], [proof]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
