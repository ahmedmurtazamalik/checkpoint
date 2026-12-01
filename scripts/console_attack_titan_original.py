"""Original 2013 Japanese publisher credit and local play for Attack on Titan."""
import datetime as dt
import hashlib
from pathlib import Path
import re


GAME_ID = 'wikidata-Q20800425'
TITLE = 'Attack on Titan: Humanity in Chains'
OFFICIAL = ('https://web.archive.org/web/20140413101726id_/'
            'http://www.spike-chunsoft.co.jp:80/shingeki/')
NINTENDO = 'https://www.nintendo.co.jp/ir/pdf/2013/131031.pdf'
ROLE_FORMAT = 'nintendo-original-japan-publisher-roster'
LOCAL_RELEASE_CARD = ('対応ハード：ニンテンドー3DS ジャンル：立体機動アクション '
                      'プレイ人数：1人（通信プレイ時2～4 人） 発売日：2013年12月5日 '
                      '希望小売価格：6,090円（税込） CERO： D（17才以上対象）')
MODE_QUOTE = 'プレイ人数：1人（通信プレイ時2～4 人）'
MODE_BASIS = 'publisher-original-3ds-local-communication-play'


def mode_evidence(game, modes, supplemental):
    if (game.get('id') != GAME_ID or game.get('platforms') != ['Nintendo 3DS']
            or [item['tag'] for item in modes] != ['Singleplayer']):
        return None
    for source in supplemental:
        if (source['kind'] != 'supplemental-official-product' or source['objectiveOnly']
                or source['url'] != OFFICIAL or source['platformScope'] != ['Nintendo 3DS']
                or source['text'].splitlines().count(LOCAL_RELEASE_CARD) != 1):
            continue
        index = source['text'].index(MODE_QUOTE)
        keys = ('sourceSha256','sectionSha256','supplementalSourceId','sourceAcquisitionId','manifestEntrySha256',
                'platformScope','reviewedScopeBasis','sourceArtifactKind','sourceLicense')
        return {**{key:source[key] for key in keys}, 'tag':'Multiplayer', 'sourceUrl':source['url'],
                'section':source['field'],'sourceField':source['field'],'sourceKind':source['kind'],
                'sourceTextSha256':source['sectionSha256'],'excerpt':MODE_QUOTE,
                'matchStart':index,'matchEnd':index+len(MODE_QUOTE),'basis':MODE_BASIS}
    return None


def publisher_roster_matches(game, field, values, companies, primary, text, root, extract_pdf):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 2013
            or field != 'publisher' or values != ['Examu (JP)', 'Atlus (NA/EU)']
            or companies != ['Spike Chunsoft (JP)', 'Atlus (NA/EU)']
            or primary.get('sourceUrl') != OFFICIAL or primary.get('platforms') != ['Nintendo 3DS']
            or primary.get('excerpt') != 'SPIKE CHUNSOFT' or primary.get('releaseYearQuote') != LOCAL_RELEASE_CARD
            or text.splitlines()[:4] != ['進撃の巨人 人類最後の翼','3DSで進撃の巨人を体感せよ！',
                                       LOCAL_RELEASE_CARD,'SPIKE CHUNSOFT']
            or '©Spike Chunsoft Co., Ltd. All Rights Reserved.' not in text):
        return False
    try:
        roster = primary['nintendoPublisherRoster']
        raw_dir = root / '.cache/console-expansion-3/supplemental/raw'
        name = (hashlib.sha256(NINTENDO.encode()).hexdigest()[:24] + '-'
                + roster['rawSha256'][:12] + '.pdf')
        path = (root / roster['rawFile']).resolve()
        fetched = dt.datetime.fromisoformat(roster['fetchedAt'].replace('Z', '+00:00')).date()
        if (roster['sourceUrl'] != NINTENDO or roster['finalUrl'] != NINTENDO
                or Path(roster['rawFile']).is_absolute() or not path.is_relative_to(raw_dir.resolve())
                or path.name != name or not dt.date(2013,10,31) <= fetched <= dt.datetime.now(dt.timezone.utc).date()
                or roster['pageNumber'] != 7 or roster['extractionVersion'] != 'pdftotext-v1'):
            return False
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != roster['rawSha256']:
            return False
        pdf = extract_pdf(raw)
        page = pdf['pages'][6]
        row = '進撃の巨人～人類最後の翼～ スパイク・チュンソフト'
        first_country = re.split(r'(?m)^米国 ', page, maxsplit=1)[0]
        return (pdf['toolVersion'] == roster['extractionToolVersion']
                and hashlib.sha256(page.encode()).hexdigest() == roster['pageSha256']
                and '発売予定サードパーティソフト（一部抜粋：2013年10月～）' in first_country
                and 'ニンテンドー3DS Wii U' in first_country
                and '地域 名称 パブリッシャー 名称 パブリッシャー' in first_country
                and first_country.splitlines().count(row) == 1
                and roster['publisherRow'] == row)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        return False
