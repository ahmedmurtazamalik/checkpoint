"""Bind the visually verified Family Computer branding on the original manual."""

FC_MANUAL = 'https://www.gamingalexandria.com/highquality/fc/F1%20Circus/F1%20Circus%20-%20Manua%20(Compressed).pdf'
PCE_MANUAL = 'https://db.hfsplay.fr/files/2019/12/06/F1Circus_PCE_HuCard_JP_Manual_XWT20Sl.pdf'
FC_OCR_HARDWARE = 'つ ファ 二 リ ー コ フ ビ ュー ラ ~ つ テラ 詩 コ ー は 任天堂 の 商標 で す 。'
FC_MANUAL_SHA256 = '52148e86de46680733e501240c275a0a2b35ad2ec0b50510b227996e45cfa015'
FC_PAGE_SHA256 = '620a88095f5ab8925a1ea6c43e16b34a25955e2a1e3fe03fa77fc6525175c689'


def famicom_hardware(record, platform):
    """Cross-check the exact OCR exception against the already replayed page."""
    identity = record.get('identity', {})
    if (record.get('id') != 'wikidata-Q3736507' or record.get('name') != 'F1 Circus' or record.get('year') != 1990
            or record.get('sourceUrl') != FC_MANUAL or record.get('finalUrl') != FC_MANUAL
            or record.get('extractionVersion') != 'pdf-ocr-v1' or record.get('rawSha256') != FC_MANUAL_SHA256
            or platform != 'NES' or identity.get('platforms') != ['NES']
            or identity.get('platformQuote') != FC_OCR_HARDWARE):
        return False
    pages = identity.get('ocrVisualReview', {}).get('pages', [])
    return sum(page.get('pageNumber') == 24 and page.get('imageSha256') == FC_PAGE_SHA256
               and page.get('quotes', {}).get('hardware') == FC_OCR_HARDWARE for page in pages) == 1
