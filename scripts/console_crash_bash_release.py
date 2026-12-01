"""Replay the localized Japanese Crash Bash Game Archives launch."""
import datetime as dt
import hashlib
import json
import re


LAUNCH = 'https://game.watch.impress.co.jp/docs/20080321/pssg.htm'
ALIAS = 'https://www.pspfanboy.com/2008/03/21/six-ps1-games-hit-japanese-psn/'
PRODUCT = 'JP9000-NPJI00061_00-0000000000000002'
SONY = 'https://store.playstation.com/ja-jp/product/' + PRODUCT
SONY_ERROR = ('https://store.playstation.com/ja-jp/error?productId=' + PRODUCT
              + '&widgetErrorType=emptyRequiredBatarang&widgetRoute=game-title&widgetStatusCode=204')
VITA_ROSTER = 'https://web.archive.org/web/20120831075630id_/http://www.jp.playstation.com:80/psvita/archives/lineup01.html'
VITA_INDEX = 'https://web.archive.org/web/20120830225312id_/http://www.jp.playstation.com:80/psvita/archives/'
STORE_COPY = ('https://psdeals.net/jp-store/game/2450866/'
              '%E3%82%AF%E3%83%A9%E3%83%83%E3%82%B7%E3%83%A5'
              '%E3%83%90%E3%83%B3%E3%83%87%E3%82%A3%E3%82%AF%E3%83%BC-'
              '%E3%82%AB%E3%83%BC%E3%83%8B%E3%83%90%E3%83%AB')
SOURCE_METHOD = 'publisher-launch-report-and-original-store-copy-v1'
VITA_METHOD = 'sony-japan-vita-released-original-roster-v1'
RELEASED = dt.date(2008, 3, 21)
TITLE = 'Crash Bash'
LOCALIZED = 'クラッシュ・バンディクー カーニバル'
PSP_SOLO = '※PSP®では、一人プレイのみお楽しみいただけます。(複数人数プレイには対応していません。)'
OWN_HARDWARE = 'このソフトウェアは、PLAYSTATION®3及びPSP® (PlayStation®Portable)でお楽しみいただけます。'


def read_archived_document(value, url, *, root, through, extract=None, final=None):
    """Bind each corroborating artifact to its actual URL and observed bytes."""
    source_id = hashlib.sha256(url.encode()).hexdigest()[:24]
    relative = '.cache/console-expansion-3/supplemental/raw/'
    filename = relative + source_id + ('.html' if extract else '.web.json')
    path = (root / filename).resolve()
    observed = dt.datetime.fromisoformat(value['fetchedAt'].replace('Z', '+00:00')).date()
    if (not RELEASED <= observed <= through
            or value['sourceId'] != source_id or value['sourceUrl'] != url
            or value['finalUrl'] != (final or url) or value['rawFile'] != filename
            or value['extractionVersion'] != ('visible-html-v2' if extract else 'public-indexed-view-receipt-v1')
            or not path.is_relative_to((root / relative).resolve())):
        raise ValueError('Localized PlayStation release corroboration must preserve the exact archived artifact')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != value['rawSha256']:
        raise ValueError('Localized PlayStation release corroboration changed')
    if not extract:
        return raw
    document = extract(raw)
    if (document['title'] != value['title']
            or hashlib.sha256(document['text'].encode()).hexdigest() != value['textSha256']):
        raise ValueError('Localized PlayStation release visible text changed')
    return document, raw


def archived_card(raw):
    """Recover only the exact store-copy page actually returned by retrieval."""
    receipt = json.loads(raw)
    operations = receipt.get('request', {}).get('open')
    if (receipt.get('provider') != 'openai-web' or receipt.get('sourceUrl') != STORE_COPY
            or set(receipt['request']) != {'open'} or not isinstance(operations, list) or len(operations) != 1
            or set(operations[0]) != {'ref_id', 'lineno'}
            or not re.fullmatch(r'turn\d+view\d+', operations[0]['ref_id'])
            or operations[0]['lineno'] != 172):
        raise ValueError('Missing exact indexed view receipt for preserved Sony store copy')
    response = receipt['responseText']
    heading, metadata, *_ = response.splitlines()
    operation = re.search(r'Source: open\((\{[^\n]+?\})\); Total lines:', metadata)
    expected_title = f'{LOCALIZED} PS3 / PSP price history & deals — PS Deals 日本'
    if (heading != f'{expected_title} ({STORE_COPY})' or 'Content type: text/html' not in metadata
            or not operation or json.loads(operation[1]) != operations[0]
            or response.count('\nL0: ') != 1):
        raise ValueError('Indexed view does not reproduce the same product page')
    rows = [(int(line[1]), line[2]) for line in re.finditer(r'(?m)^L(\d+):[ \t]*(.*)$', response)]
    if len({number for number, _ in rows}) != len(rows):
        raise ValueError('Indexed view has duplicate source line numbers')
    return dict(rows)


def replay(extracted, game, proof, observed, *, root, through, extract):
    artifact = proof['primaryReleaseArtifact']
    if (game.get('id') != 'wikidata-Q597808' or game.get('name') != TITLE or game.get('year') != 2000
            or proof.get('sourceMethod') != SOURCE_METHOD):
        raise ValueError('This localized announcement is specific to the original Crash Bash')
    alias, _ = read_archived_document(artifact['localizedTitleArtifact'], ALIAS, root=root, through=through, extract=extract)
    sony, shell = read_archived_document(artifact['sonyProductShell'], SONY, root=root, through=through, extract=extract, final=SONY_ERROR)
    card = archived_card(read_archived_document(artifact['preservedStoreCopy'], STORE_COPY, root=root, through=through))
    alias_line = 'Crash Bash (aka Crash Bandicoot Carnival)'
    alias_day = 'Posted Mar 21st 2008 12:30PM by Majed Athab'
    alias_start = 'Several PS1 games have hit the Japanese PSN today.'
    section = '【「ゲームアーカイブス」3月21日販売開始タイトル(PS3・PSPでプレイ可能)】'
    title_row = f'「{LOCALIZED}」(SCEJ)※'
    day = '(2008年3月21日)'
    launch_text = extracted['text']
    roster = re.search(r'(?m)^' + re.escape(section) + r'\n((?:「[^\n]+\n){6})', launch_text)
    released = ('株式会社ソニー・コンピュータエンタテインメント(SCEJ)は、プレイステーション 3用オンラインサービス「PLAYSTATION Store」の'
                '「ゲームアーカイブス」に、PS3・PSPでプレイ可能なプレイステーション規格のタイトルを、3月21日に追加した。価格は各600円。')
    if (extracted['headings'] != ['SCEJ、「ゲームアーカイブス」「METAL GEAR SOLID」など6タイトル追加']
            or launch_text.splitlines().count(day) != 1 or launch_text.splitlines().count(released) != 1
            or not roster or roster[1].splitlines().count(title_row) != 1
            or alias['headings'][:1] != ['Six PS1 games hit Japanese PSN']
            or alias['text'].splitlines().count(alias_day) != 1
            or alias['text'].splitlines().count(alias_line) != 1 or alias_start not in alias['text']
            or sony['title'] != 'PlayStationPlayStation'
            or f'"productId":"{PRODUCT}"'.encode() not in shell
            or f'product {PRODUCT} game-title is required but is empty with status code 204'.encode() not in shell
            or card.get(154) != '2008/03/21' or card.get(163) != '【46†Sony Interactive Entertainment】'
            or (card.get(167) or '').replace('　', ' ') != LOCALIZED or card.get(168) != '## Description'
            or 'npji00061_7.png†j.dl.playstation.net' not in card.get(169, '')
            or card.get(173) != PSP_SOLO or card.get(176) != '■発売年月日：2000年12月14日'
            or card.get(182) != OWN_HARDWARE
            or card.get(189) != 'Crash Bandicoot Carnival TM & ©2000 Universal Interactive Studios, Inc.'):
        raise ValueError('Exact localized Sony launch, canonical title mapping and original store scope are required')
    platforms = ['PlayStation 3', 'PSP']
    return {'layout': 'playstation-japan-localized-original-download', 'originalTitle': TITLE,
            'platforms': platforms, 'releaseDates': dict.fromkeys(platforms, RELEASED.isoformat()),
            'observedAvailableOn': observed, 'quotes': [day, released, section, title_row, alias_line, OWN_HARDWARE, PSP_SOLO]}


def replay_vita(extracted, game, proof, observed, *, root, through, extract):
    artifact = proof['primaryReleaseArtifact']
    if (game.get('id') != 'wikidata-Q597808' or game.get('name') != TITLE or game.get('year') != 2000
            or proof.get('sourceMethod') != VITA_METHOD):
        raise ValueError('The Sony Vita roster is specific to the original localized Crash Bash')
    alias, _ = read_archived_document(artifact['localizedTitleArtifact'], ALIAS, root=root, through=through, extract=extract)
    index, index_bytes = read_archived_document(artifact['publisherIndexArtifact'], VITA_INDEX, root=root,
                                               through=through, extract=extract)
    heading = 'PlayStation®Vita 我が青春・ダウンロード 600タイトル以上！'
    release = '2012/8/28公開 タイトル一覧'
    fee_label = '販売価格（円）'
    exact_row = 'クラッシュ・バンディクー® カーニバル\n600'
    rights = '©2012 Sony Computer Entertainment Inc. All Rights Reserved.'
    separator = f'タイトル\n{fee_label}\nタイトル\n{fee_label}\n'
    roster = extracted['text'].partition(separator)[2].partition('\n' + rights)[0]
    alias_line = 'Crash Bash (aka Crash Bandicoot Carnival)'
    if (extracted['headings'] != [release] or extracted['title'] != heading or index['title'] != heading
            or b'href="lineup01.html"' not in index_bytes or rights not in index['text']
            or extracted['text'].splitlines().count(rights) != 1 or ('\n' + roster + '\n').count('\n' + exact_row + '\n') != 1
            or alias['headings'][:1] != ['Six PS1 games hit Japanese PSN'] or alias['text'].splitlines().count(alias_line) != 1):
        raise ValueError('Exact original title and paid, elapsed Sony Vita lineup entry are required')
    return {'layout': 'playstation-japan-vita-dated-localized-roster', 'originalTitle': TITLE,
            'platforms': ['PS Vita'], 'releaseDates': {'PS Vita':'2012-08-28'}, 'observedAvailableOn': observed,
            'quotes': [heading, release, exact_row, alias_line]}
