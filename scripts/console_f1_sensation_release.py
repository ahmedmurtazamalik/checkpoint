"""Own regional F-1 Sensation releases beside the canceled North American slot."""

KIND = 'archived-released-regions-with-canceled-region'
MODE_KIND = 'verified-original-nes-player-count'
GAME_ID = 'wikidata-Q3282642'
TITLE = 'F-1 Sensation'
RELEASE_FIELD = '{{vgrelease|JP|January 29, 1993|EU|1993|NA|Cancelled}}'
CARDS = {
    'japan': ('https://www.famitsu.com/game/title/19778/page/1', 'F-1 センセーション', '1993-01-29'),
    'japan-players': ('https://gamecatalog.net/f1-sensation/', 'F-1 センセーション', '1993-01-29'),
    'pal': ('https://nescartdb.com/profile/view/2120/formula-1-sensation', 'Formula 1 Sensation', '1993-02-23'),
}


def exact_game(game, wiki, box):
    return (game.get('id') == GAME_ID and game.get('name') == wiki.get('title') == TITLE
            and game.get('year') == 1993 and game.get('platforms') == ['NES']
            and box.get('title') == 'F-1 Sensation<br>Formula 1 Sensation'
            and box.get('platforms') == '[[Nintendo Entertainment System|NES]]'
            and (box.get('released') or box.get('release')) == RELEASE_FIELD)


def article_claim(game, wiki, box, digest):
    if not exact_game(game, wiki, box) or digest(wiki['revisionWikitext']) != wiki['revisionWikitextSha256']:
        raise ValueError('The original NES release and named canceled region changed')
    return {'releaseFieldSha256': digest(RELEASE_FIELD), 'initialReleaseDate': '1993-01-29',
            'releasedRegions': ['JP', 'EU'], 'canceledRegion': 'NA'}


def published_claim(extracted, url, role, game):
    card_url, title, date = CARDS[role]
    if game.get('id') != GAME_ID or url != card_url:
        raise ValueError('Unrecognized F-1 Sensation release artifact')
    if role == 'japan':
        page_title = title + ' (FC)の関連情報 | ゲーム・エンタメ最新情報のファミ通.com'
        if (extracted['title'].removesuffix('progress') != page_title
                or extracted['headings'][:1] != [title + '(FC)の関連情報']):
            raise ValueError('Expected the exact Japanese Famicom product')
        quote = ('発売日1993年1月29日\n価格5,800 円＋税\n対応機種FC他の機種を見る\n'
                 'ジャンルレース\nメーカーKONAMI')
    elif role == 'japan-players':
        if extracted['title'] != title + ' | コナミ' or extracted['headings'][:1] != [title]:
            raise ValueError('Expected the exact Japanese KDS-FE product')
        date_line = '発売日 1993年1月29日'
        if date_line not in extracted['text']:
            raise ValueError('Original Japanese Famicom release date missing')
        quote = '品番 KDS-FE\n最大人数 1人\n同時プレイ 1人専用'
    else:
        if extracted['title'] != title + ' - NesCartDB':
            raise ValueError('Expected the independently preserved original PAL cartridge')
        quote = ('Catalog ID\nNES-FL-NOE\nRegion\nGermany (PAL-B)\nClass\nLicensed\n'
                 'Release Date\nFebruary 23, 1993\nPublisher\nPalcom\nDeveloper\nKonami\nPlayers\n1')
    if extracted['text'].count(quote) != 1:
        raise ValueError('Released original title, hardware and region do not reproduce')
    return {'role': role, 'title': title, 'platform': 'NES', 'releaseDate': date, 'quotes': [quote]}


def singleplayer_review(game, wiki, box, hardware, maintained, digest):
    chronology = hardware.get('initialReleaseChronologyReview') or {}
    raw = box.get('modes') or box.get('mode') or ''
    if (not exact_game(game, wiki, box) or chronology.get('kind') != KIND
            or raw != '[[Single-player video game|Single-player]], [[Multiplayer video game|multiplayer]]'
            or not maintained or maintained.get('value') != ['Singleplayer']):
        return None
    for item in maintained.get('evidence', []):
        if (item.get('kind') == MODE_KIND and item.get('field') == 'modes' and item.get('metadataOnly') is True
                and item.get('sourceUrl') == wiki['sourceUrl'] and item.get('sourceRevision') == wiki['lastRevisionId']
                and item.get('sourceSha256') == wiki['revisionWikitextSha256'] and item.get('fieldSha256') == digest(raw)
                and item.get('basis') and item.get('modes') == ['Singleplayer']):
            return item
    return None
