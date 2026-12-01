"""Exact Japanese title labels printed in the own opening title template."""
import re

import mwparserfromhell


ARTICLE_HEADERS = {'use mdy dates', 'use dmy dates', 'short description', 'italic title', 'notability',
                   'infobox video game', 'infobox videogame', 'infobox vg'}
OPENING_HEADERS = ARTICLE_HEADERS | {'about', 'for', 'more citations', 'more citations needed', 'one source',
                                     'distinguish', 'refimprove'}
BERSERK_ROMANIZED = 'Berserk: Millennium Falcon Hen Seima Senki no Shō'
BERSERK_JAPANESE = 'ベルセルク 千年帝国の鷹篇 聖魔戦記の章'
BERSERK_RUBY = 'ベルセルク 千年帝国の鷹（ミレニアム・ファルコン）篇 聖魔戦記の章'
GENJIN_LAND_TITLE = 'GB Genjin Land: Viva! Chikkun Ōkoku'
GENJIN_LAND_JAPANESE = 'GB原人ランド ビバ!ちっくん王国'
GENJIN_LAND_REVIEW = 'https://retroboy.hatenablog.com/entry/2018/10/25/210000'
GENJIN_LAND_REVIEW_HEADER = ('【GB】' + GENJIN_LAND_JAPANESE + ' ～7つのミニゲームを制覇せよ～'
                             '\nアクション\nゲームボーイ\n評価記事')


def genjin_land_review_title(canonical, observed, url, text):
    return (canonical == GENJIN_LAND_TITLE and observed == GENJIN_LAND_JAPANESE and url == GENJIN_LAND_REVIEW
            and text.startswith('2018-10-25\n' + GENJIN_LAND_REVIEW_HEADER)
            and GENJIN_LAND_JAPANESE + ' ©1994 HUDSON SOFT、1989・1994 RED' in text)


def genjin_land_review_hardware(quote, platform, title, url):
    return ((quote, platform, title, url)
            == (GENJIN_LAND_REVIEW_HEADER, 'Game Boy', GENJIN_LAND_JAPANESE, GENJIN_LAND_REVIEW))


A_RANK_THUNDER_REVIEW = 'https://www.sega-16.com/2019/06/a-rank-thunder-tanjouhen/'
A_RANK_THUNDER_HEADER = 'Sega CD Reviews\nA-Rank Thunder Tanjouhen\nWritten by Ken Horowitz on June 17, 2019'


def a_rank_thunder_review_hardware(quote, platform, title, url):
    return (quote, platform, title, url) == (
        A_RANK_THUNDER_HEADER, 'Sega CD', 'A-Rank Thunder Tanjouhen', A_RANK_THUNDER_REVIEW)


EVANDER_BOXING_REVIEWS = {
    'https://www.sega-16.com/2009/06/evander-holyfields-real-deal-boxing/': (
        'Sega Genesis', 'Genesis Reviews\nEvander Holyfield’s “Real Deal” Boxing\nWritten by Ken Horowitz on June 29, 2009'),
    'https://www.sega-16.com/2019/03/evander-holyfields-real-deal-boxing-2/': (
        'Game Gear', 'Game Gear Reviews\nEvander Holyfield’s “Real Deal” Boxing (Game Gear)\nWritten by Ryan Sullivan on March 28, 2019'),
}


def evander_boxing_review_hardware(quote, platform, title, url):
    return (title == "Evander Holyfield's Real Deal Boxing"
            and EVANDER_BOXING_REVIEWS.get(url) == (platform, quote))


WORLD_SERIES_95 = "World Series Baseball '95"
WORLD_SERIES_95_32X_REVIEW = ('https://archive.org/download/nextgen-issue-011/'
                              'Next_Generation_Issue_011_November_1995.pdf')


def world_series_95_print_review_title(canonical, observed, url, text):
    """The original 32X review shortens the name in its final paragraph."""
    return ((canonical, observed, url) == (WORLD_SERIES_95, "World Series '95", WORLD_SERIES_95_32X_REVIEW)
            and text.startswith('This title features all 28\nstadiums, up-to-date rosters, a full\n')
            and 'season, playoffs, the world series,\ntrading, drafting, all-time greats,' in text
            and text.endswith("World Series '95 for the 32X\nisn't much better than its 16-bit\n"
                              "counterpart, but it's easily the\nbest baseball game available. This\n"
                              "one won't disappoint.\nRating: *****"))


SPACE_ADVENTURE = 'The Space Adventure'
COBRA_JAPANESE = 'コブラⅡ～伝説の男～'
COBRA_PC_ENGINE = 'https://kumarajyu.blog.fc2.com/blog-entry-80.html'
COBRA_MEGA_CD = 'https://www.maniac.de/tests/the-space-adventure-im-klassik-test-mega-cd/'
COBRA_PC_ENGINE_CARD = '対応機種 PCエンジンCDROM2'
COBRA_MEGA_CD_CARD = 'Getestet für:MCD\nErhältlich für:MCD'


def cobra_original_title_alias(canonical, observed, url, text):
    return ((canonical, observed, url) == (SPACE_ADVENTURE, COBRA_JAPANESE, COBRA_PC_ENGINE)
            and 'PCエンジン ' + COBRA_JAPANESE + '\n公開2012年02月15日(水) 04:00\n' in text
            and 'コブラⅡ 伝説の男\n発売日 1991/06/07' in text
            and COBRA_PC_ENGINE_CARD in text and 'コピーライト ©HUDSON' in text)


def cobra_review_hardware(quote, platform, title, url):
    return (quote, platform, title, url) in {
        (COBRA_PC_ENGINE_CARD, 'TurboGrafx-CD', COBRA_JAPANESE, COBRA_PC_ENGINE),
        (COBRA_MEGA_CD_CARD, 'Sega CD', SPACE_ADVENTURE, COBRA_MEGA_CD),
    }


def berserk_opening_title(game, data, title, english, japanese, boxes, render):
    """Match the exact PS2 game's pinned literal regional title tuple."""
    return (game.get('id') == 'wikidata-Q2365251' and game.get('name') == BERSERK_ROMANIZED
            and data.get('title') == BERSERK_ROMANIZED and game.get('year') == 2004
            and english == 'Berserk Millennium Falcon Arc: Chapter of the Holy Demon War'
            and japanese == BERSERK_JAPANESE and title.has(3)
            and str(title.get(3).value).strip() == 'Beruseruku Millenium Falcon Hen Seima Senki no Shō'
            and len(boxes) == 1 and all(boxes[0].has(field) for field in ('title', 'platforms', 'released'))
            and render(str(boxes[0].get('title').value)).strip() == 'Berserk Millennium Empire Arc: Chapter of the Holy Demon War'
            and str(boxes[0].get('platforms').value).strip() == '[[PlayStation 2]]'
            and str(boxes[0].get('released').value).strip() == '{{vgrelease|JP|7 October 2004}}')


def opening_title_matches(game, japanese, observed, key):
    if key(japanese) == key(observed):
        return True
    if game.get('id') == 'wikidata-Q2365251' and game.get('name') == BERSERK_ROMANIZED and japanese == BERSERK_JAPANESE:
        return key(observed) == key(BERSERK_RUBY)
    return (game.get('id') == 'wikidata-Q3736507' and game.get('name') == 'F1 Circus'
            and japanese == 'エフワン サーカス' and key(observed) == key('F1サーカス'))


def footnote_japanese_alias(game, data, render, key, digest):
    lead = re.split(r'(?m)^==', data.get('revisionWikitext', ''), maxsplit=1)[0]
    match = re.search(r"(?m)^'''''([^\n']+)'''''(\{\{efn\|[^\n]+\}\})\s+(?:is|was)\s+", lead)
    if not match or key(render(match[1])) != key(game['name']):
        return None
    for node in mwparserfromhell.parse(lead[:match.start()]).nodes:
        if isinstance(node, mwparserfromhell.nodes.Comment) or not str(node).strip():
            continue
        if not isinstance(node, mwparserfromhell.nodes.Template) or re.sub(r'[ _]+', ' ', str(node.name).strip()).casefold() not in ARTICLE_HEADERS:
            return None
    notes = mwparserfromhell.parse(match[2]).filter_templates(recursive=False)
    if len(notes) != 1 or len(notes[0].params) != 1 or not notes[0].has(1):
        return None
    footnote = notes[0]
    nodes = footnote.get(1).value.nodes
    if (len(nodes) != 2 or str(nodes[0]).strip() != 'Known in Japan as'
            or not isinstance(nodes[1], mwparserfromhell.nodes.Template)
            or str(nodes[1].name).strip().casefold() != 'nihongo' or not nodes[1].has(2)):
        return None
    japanese = str(nodes[1].get(2).value).strip()
    if not re.fullmatch(r'[\u3040-\u30ff\u3400-\u9fffA-Za-z0-9 /・：ー()]+', japanese) or not re.search(r'[\u3040-\u30ff]', japanese):
        return None
    return {'method': 'literal-own-opening-japanese-footnote-v1', 'role': 'Japanese title', 'value': japanese,
            'excerpt': match[2], 'canonicalTitleWikitext': match[1], 'sourceUrl': data['sourceUrl'],
            'revisionId': data['lastRevisionId'], 'sourceSha256': data['revisionWikitextSha256'],
            'openingWikitextSha256': digest(lead)}


def opening_japanese_alias(game, data, render, key, digest):
    raw = data.get('revisionWikitext', '')
    lead = re.split(r'(?m)^==', raw, maxsplit=1)[0]
    nodes = list(mwparserfromhell.parse(lead).nodes)
    title = None
    for index, node in enumerate(nodes):
        if isinstance(node, mwparserfromhell.nodes.Comment) or not str(node).strip():
            continue
        if not isinstance(node, mwparserfromhell.nodes.Template):
            return None
        name = re.sub(r'[ _]+', ' ', str(node.name).strip()).casefold()
        if name in OPENING_HEADERS:
            continue
        if name not in {'nihongo', 'nihongo foot'} or not node.has(1) or not node.has(2):
            return None
        # It must be the first prose assertion, not a later alias for another game.
        following = ''.join(str(part) for part in nodes[index + 1:])
        repeated_name = r",\s*known in Europe as '''''" + re.escape(game['name']) + r"''''',"
        if not re.match(r'^\s*(?:' + repeated_name + r'\s*)?(?:is|was)\s+', following):
            return None
        title = node
        break
    if title is None:
        return None
    english, japanese = str(title.get(1).value), str(title.get(2).value).strip()
    # Ruby readings annotate literal kanji in a title. Only accept the fixed
    # two-argument reading syntax, without expanding other nested templates.
    japanese = re.sub(r'\{\{ruby\|([\u3400-\u9fff])\|[\u3040-\u30ff]+\}\}', r'\1', japanese)
    displayed_english = render(english)
    if key(displayed_english) != key(game['name']):
        # A source can use the own release's short title without its explicit presentation credit.
        short_english, separator, credit = displayed_english.partition(' Presented by ')
        short_japanese, japanese_separator, japanese_credit = japanese.partition('Presented by ')
        boxes = [node for node in nodes if isinstance(node, mwparserfromhell.nodes.Template)
                 and str(node.name).strip().casefold() in {'infobox video game', 'infobox videogame', 'infobox vg'}]
        if not berserk_opening_title(game, data, title, displayed_english, japanese, boxes, render):
            if (not separator or not japanese_separator or not credit.strip() or not japanese_credit.strip()
                    or key(short_english) != key(game['name']) or data.get('title') != game['name']
                    or len(boxes) != 1 or not boxes[0].has('title')
                    or key(render(str(boxes[0].get('title').value))) != key(displayed_english)):
                return None
            japanese = short_japanese.strip()
    if (re.search(r'\{\{|<|\n', english) or not key(game['name'])
            or not re.search(r'[\u3040-\u30ff\u3400-\u9fff]', japanese)
            or re.search(r'\{\{|\[\[|<|\n', japanese)):
        return None
    return {'method': 'literal-own-opening-nihongo-v1', 'role': 'Japanese title',
            'value': japanese, 'excerpt': str(title), 'templateName': str(title.name).strip(),
            'canonicalParameter': 1, 'canonicalTitleWikitext': english, 'aliasParameter': 2,
            'sourceUrl': data['sourceUrl'], 'revisionId': data['lastRevisionId'],
            'sourceSha256': data['revisionWikitextSha256'], 'openingWikitextSha256': digest(lead)}


def literal_page_title_alias(game, data, render, key, digest, intro):
    """Identity-only page label for one exact canonical product, without guessing."""
    raw = data.get('revisionWikitext', '')
    boxes = [template for template in mwparserfromhell.parse(raw).filter_templates()
             if re.sub(r'[ _]+', ' ', str(template.name).strip()).casefold()
             in {'infobox video game', 'infobox videogame', 'infobox vg'}]
    if len(boxes) != 1:
        return None
    box = {str(p.name).strip().lower(): str(p.value).strip() for p in boxes[0].params}
    raw_title = box.get('title') or box.get('name') or ''
    raw_year = box.get('released') or box.get('release') or ''
    page = re.sub(r'\s*\((?:(?:19|20)\d{2} )?video game\)\s*$', '', data.get('title', ''))
    opening = intro.split('\n\n', 1)[0]
    if (not key(page) or key(page) == key(game['name']) or key(render(raw_title)) != key(game['name'])
            or not re.fullmatch(r'(?:19|20)\d{2}', raw_year) or int(raw_year) != game.get('year')
            or not re.match(r'\s*' + re.escape(game['name']) + r'\s+(?:is|was)\s+(?:an?\s+)?', opening, re.I)
            or re.search(r'\b(?:DLC|expansions?|remakes?|remasters?|enhanced|editions?|versions?|ports?|compilations?|collections?)\b', opening, re.I)):
        return None
    return {'method': 'literal-own-page-title-canonical-product-v1', 'role': 'Own article page title',
            'value': page, 'pageTitle': data['title'], 'canonicalInfoboxTitleWikitext': raw_title,
            'releaseYearWikitext': raw_year, 'openingTextSha256': digest(opening),
            'sourceUrl': data['sourceUrl'], 'revisionId': data['lastRevisionId'],
            'sourceSha256': data['revisionWikitextSha256']}


KONAMI_JLEAGUE_TITLE = 'J-League Winning Eleven 2010 Club Championship'
KONAMI_JLEAGUE_LOCALIZED = 'Jリーグ ウイニングイレブン2010 クラブチャンピオンシップ'
KONAMI_JLEAGUE_MODE = ('https://web.archive.org/web/20100803002612id_/'
                      'http://www.konami.jp/we/2010/j/mode_j-player.html')

COOKIE_CREAM_DS_METHOD = 'literal-own-cookie-cream-ds-port-title-v1'
COOKIE_CREAM_DS_TITLE = 'Cookie & Cream'


def cookie_cream_ds_alias(game, article, digest):
    """Identify the explicitly named Nintendo DS version in the own opening."""
    title = 'The Adventures of Cookie & Cream'
    opening = article['revisionWikitext'].split('\n==', 1)[0]
    relationship = "In 2007, it was ported to the [[Nintendo DS]] as '''''Cookie & Cream'''''."
    if (game.get('id') != 'wikidata-Q7712517' or game.get('name') != title or game.get('year') != 2000
            or 'Nintendo DS' not in game.get('platforms', []) or article.get('title') != title
            or opening.count("'''''The Adventures of Cookie & Cream'''''") != 1 or opening.count(relationship) != 1):
        return None
    return {'method': COOKIE_CREAM_DS_METHOD, 'value': COOKIE_CREAM_DS_TITLE, 'role': 'Nintendo DS port title',
            'excerpt': relationship, 'sourceUrl': article['sourceUrl'], 'revisionId': article['lastRevisionId'],
            'sourceSha256': article['revisionWikitextSha256'], 'openingWikitextSha256': digest(opening)}


def konami_jleague_presentation(canonical, observed, url, text):
    """Match the exact archived Konami game and its own platform/logo header."""
    block = 'KONAMI\nPlayStation2\nJリーグウイニングイレブン2010クラブチャンピオンシップ\nHOME'
    return (canonical == KONAMI_JLEAGUE_TITLE and observed == KONAMI_JLEAGUE_LOCALIZED
            and url == KONAMI_JLEAGUE_MODE and ('\n' + text + '\n').count('\n' + block + '\n') == 1
            and '\nHOME > モード紹介 > Jプレイヤー\n' in text
            and '©2010 Konami Digital Entertainment' in text)
CHEESE_CAT_ASTROPHE_MEGA_DRIVE = ('https://www.digitpress.com/library/manuals/genesis/'
                                 'speedy%20gonzales%20and%20the%20cheese%20catastrophe.pdf')


def cheese_cat_astrophe_manual_title(canonical, observed, url, text):
    """Bind the original Mega Drive manual's reversed title ordering."""
    return ((canonical, observed, url) == ('Cheese Cat-Astrophe starring Speedy Gonzales',
                                           'SPEEDY GONZALES AND THE\nCHEESE CATASTROPHE',
                                           CHEESE_CAT_ASTROPHE_MEGA_DRIVE)
            and observed in text.split('\nIt has been several years', 1)[0]
            and 'Cat-Astrophe’ cartridge into the Mega Drive.' in text
            and 'friends and defeated Dr. Cheesefinger.' in text)
