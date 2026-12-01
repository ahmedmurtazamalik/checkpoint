"""Dated source cards distinguishing Konami's club and international releases."""
import re


KIND = 'archived-separately-titled-football-release-chronology'
GAME_ID = 'wikidata-Q1991333'
TITLE = 'International Superstar Soccer Pro 98'
JP_CLUB = 'J.League Jikkyō Winning Eleven 3'
RELEASE_FIELD = (
    "'''''J.League Jikkyō Winning Eleven 3'''''<br />{{vgrelease|JP|December 11, 1997}}"
    "'''''International Superstar Soccer Pro 98'''''<br />"
    '{{vgrelease|JP|May 28, 1998|NA|August 21, 1998|EU|September 1998|'
    'JP|November 12, 1998 <small>(Final Ver.)</small>}}'
)
FAMITSU_CARD = 'https://web.archive.org/web/{}id_/https://www.famitsu.com/cominy/?a=page_h_title&m=pc&redirect=no&title_id={}'
PRESS = 'https://web.archive.org/web/20000112182139id_/http://www.konami.com/news/press/98/pr-980821.htm'
CARDS = {
    'domestic-club': (FAMITSU_CARD.format('20201103082726', '16866'), 'Jリーグ実況ウイニングイレブン3', '1997-12-11'),
    'international-jp': (FAMITSU_CARD.format('20201102185236', '18268'),
        "ワールドサッカー 実況ウイニングイレブン3 〜ワールドカップ フランス'98〜", '1998-05-28'),
    'final-jp': (FAMITSU_CARD.format('20201102084528', '18269'),
        'ワールドサッカー 実況ウイニングイレブン3 〜Final Ver.〜', '1998-11-12'),
    'original-na': (PRESS, TITLE, '1998-08-21'),
}


def exact_game(game, wiki, box):
    return (game.get('id') == GAME_ID and game.get('name') == wiki.get('title') == box.get('title') == TITLE
            and game.get('year') == 1998 and game.get('platforms') == ['PlayStation']
            and box.get('platforms') == '[[PlayStation (console)|PlayStation]]'
            and (box.get('released') or box.get('release')) == RELEASE_FIELD)


def article_claim(game, wiki, box, digest):
    if not exact_game(game, wiki, box) or digest(wiki['revisionWikitext']) != wiki['revisionWikitextSha256']:
        raise ValueError('Named domestic, international and final release groups changed')
    return {'releaseFieldSha256': digest(RELEASE_FIELD), 'previousReleaseTitle': JP_CLUB,
            'previousReleaseDate': '1997-12-11', 'initialReleaseDate': '1998-05-28',
            'laterFinalReleaseDate': '1998-11-12'}


def published_claim(extracted, url, role, game):
    card_url, title, date = CARDS[role]
    if game.get('id') != GAME_ID or url != card_url:
        raise ValueError('Unrecognized game or dated original archive')
    text = extracted['text']
    if role == 'original-na':
        announcement = 'KONAMI KICKS OFF HIT SOCCER GAME FOR N64, PLAYSTATION AND GAME BOY'
        launch = 'For Immediate Release\nAugust 21, 1998\n' + announcement
        own_product = re.search(r'International Superstar Soccer Pro [�’\']98 for the Sony PlayStation', text)
        shipped = ('Konami of America, Inc., leading developer of electronic entertainment for the home video game and PC game '
                   'markets, announces the shipping of three new Konami Sports Series titles')
        if (extracted['title'] != 'Konami: ' + announcement or launch not in text or shipped not in text or not own_product):
            raise ValueError('Exact Konami shipment and PlayStation product line missing')
        quotes = [launch, shipped, own_product[0]]
    else:
        year, month, day = date.split('-')
        card = f'PS\n{title}\n発売日:\n{year}年{month}月{day}日\n価格:'
        own_panel = text.split('\n概要\n', 1)[0]
        if (extracted['title'] != title + ' まとめ [PS] / ファミ通.com'
                or extracted['headings'][:2] != ['ファミ通.com', title] or own_panel.count(card) != 1
                or 'メーカー:\nKONAMI' not in own_panel):
            raise ValueError('Original own title, device, date and publisher on Famitsu card required')
        quotes = [card, 'メーカー:\nKONAMI']
    return {'role': role, 'title': title, 'platform': 'PlayStation', 'releaseDate': date, 'quotes': quotes}
