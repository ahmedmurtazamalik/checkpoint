"""Exact archived publisher release cards for retained original-game hardware."""
import datetime as dt
import hashlib
import re
from urllib.parse import urlsplit

import console_crash_bash_release
import console_evercade_release
import console_fu_un_bakumatsu
import console_metal_slader_scope
import console_metal_max_scope
import console_mystic_heroes_scope as mystic
import console_puyo_puyon_scope
import console_tak_variants as tak


SLY_VITA_LAUNCH = '/2014/05/27/the-sly-cooper-collection-arrives-on-ps-vita-today/'
SLY_PS3_STORE = '/2011/11/29/playstation-store-update-215/'
VITA_PS1_ROSTER = 'https://blog.playstation.com/archive/2012/08/27/ps-vita-system-software-update-v1-80-the-full-psone-classics-line-up'
CTR_PS1_CHART = 'https://blog.playstation.com/2014/12/11/playstation-store-novembers-top-sellers/'
R4_PS1_DOWNLOADS = 'https://blog.it.playstation.com/2011/06/06/aggiornamento-del-playstation-store-del-6-giugno-2011/'
PS_CLASSIC_FAQ = 'https://blog.playstation.com/2018/11/26/playstation-classic-the-miniature-ultimate-faq/'
R4_STORE = 'https://store.playstation.com/en-us/concept/10005099'
VERONICA_PS4 = 'https://store.playstation.com/de-de/product/EP0102-CUSA07343_00-SLES503060000001/'
SHADOW_PS2_ARCHIVE = 'https://archives.sega.jp/ps2archives/'
SEGA_ARCHIVE_LAUNCH = 'https://archives.sega.jp/'
SHADOW_PS2_SKU = b'jp0177npjd00041_000000000000000000.html'
MIDNIGHT_CLUB_PS3_ROSTER = 'https://blog.playstation.com/2013/05/22/the-warriors-coming-next-week-to-psn/'
COOKIE_CREAM_PS3_ROSTER = 'https://blog.playstation.com/2013/11/05/playstation-store-update-316/'
CLASSIC_POSTS = {VITA_PS1_ROSTER, CTR_PS1_CHART, R4_PS1_DOWNLOADS, PS_CLASSIC_FAQ, MIDNIGHT_CLUB_PS3_ROSTER,
                 COOKIE_CREAM_PS3_ROSTER, *tak.PS3_POSTS}
CTR = 'Crash Team Racing'
R4 = 'R4: Ridge Racer Type 4'
LOST_LEVELS = 'Super Mario Bros.: The Lost Levels'
LOST_LEVELS_VIRTUAL = 'https://www.nintendo.com/en-gb/Games/NES/Super-Mario-Bros-The-Lost-Levels-696744.html'
LOST_LEVELS_GBA = 'https://www.nintendo.co.jp/n08/fmk3/smariobro2/index.html'
LOST_LEVELS_FAMICOM = ('https://www.nintendo.com/en-gb/News/2016/November/'
                      'Nintendo-Classic-Mini-NES-special-interview-Volume-3-Super-Mario-Bros-1157085.html')
LOST_LEVELS_SWITCH = 'https://www.nintendo.com/us/store/products/nintendo-entertainment-system-nintendo-classics-switch/'
LOST_LEVELS_SOURCES = {LOST_LEVELS_VIRTUAL, LOST_LEVELS_GBA, LOST_LEVELS_FAMICOM, LOST_LEVELS_SWITCH}
CLAY_FIGHTER_WII = 'https://www.nintendo.com/en-gb/Games/Virtual-Console-Wii-/Clay-Fighter--276698.html'
SUPER_RETURN_JEDI_WII = ('https://www.nintendo.com/es-es/Juegos/Consola-virtual-Wii-/'
                         'Super-Star-Wars-Return-of-the-Jedi--279690.html')
LANGRISSER_IV_ARCHIVES = ('https://web.archive.org/web/20191213025714id_/'
    'https://www.jp.playstation.com/software/title/jp0038npjj00309_000000000000000001.html')
JAK_COLLECTION_LAUNCHES = {
    '/2012/02/07/jak-and-daxter-collection-available-in-store-and-on-psn-today/': (
        'PlayStation 3', '2012-02-07', 'February 7, 2012',
        'Jak and Daxter Collection Available In Store and on PSN Today',
        'Today the Jak and Daxter Collection launches exclusively on PS3.',
        'The Jak and Daxter Collection brings some of your favorite J&D adventures — Jak and Daxter: The Precursor Legacy, Jak II and Jak 3',
        'Mass Media has re-mastered each installment of the collection'),
    '/2013/06/18/jak-and-daxter-collection-out-today-on-ps-vita/': (
        'PS Vita', '2013-06-18', 'June 18, 2013',
        'Jak and Daxter Collection Out Today on PS Vita',
        'Today Jak and Daxter Collection launches on PS Vita.',
        'Jak and Daxter Collection brings three of your favorite Jak & Daxter adventures — Jak and Daxter: The Precursor Legacy, Jak II and Jak 3',
        'Mass Media has faithfully recreated the unique gameplay mechanics'),
}


def release_claim(extracted, url, game, observed, key, *, launch=None):
    text, title = extracted['text'], game['name']
    parts = urlsplit(url)
    dates, quotes = {}, []
    if url == CLAY_FIGHTER_WII:
        product = 'Clay Fighter™'
        release = 'Virtual Console (Wii)\nSystem\nWii\nRelease date\n06/02/2009'
        if (game.get('id') != 'wikidata-Q2634403' or title != 'ClayFighter' or game.get('year') != 1993
                or extracted['headings'][:3] != [product, 'Virtual Console (Wii)', 'SEGA MEGA DRIVE']
                or not extracted['title'].startswith(product + ' |') or text.count(release) != 1
                or observed < '2009-02-06'):
            raise ValueError('Exact original Sega Mega Drive game in the Wii Virtual Console is required')
        platforms, dates = ['Wii'], {'Wii': '2009-02-06'}
        quotes, layout = [product, release, 'SEGA MEGA DRIVE'], 'nintendo-clay-fighter-mega-drive-virtual-console'
    elif url == SUPER_RETURN_JEDI_WII:
        product = 'Super Star Wars: Return of the Jedi™'
        release = 'Consola virtual (Wii)\nConsola\nWii\nFecha de lanzamiento\n16-10-2009'
        if (game.get('id') != 'wikidata-Q54335' or title != product.removesuffix('™') or game.get('year') != 1994
                or extracted['headings'][:3] != [product, 'Consola virtual (Wii)', 'Super Nintendo']
                or not extracted['title'].startswith(product + ' |') or text.count(release) != 1
                or 'Distribuidor\nLucasArts\n' not in text or observed < '2009-10-16'):
            raise ValueError('Exact original Super Nintendo game in the Wii Virtual Console is required')
        platforms, dates = ['Wii'], {'Wii': '2009-10-16'}
        quotes, layout = [product, release, 'Super Nintendo'], 'nintendo-super-return-jedi-snes-virtual-console'
    elif parts.hostname == 'www.nintendo.com' and parts.path.startswith('/en-gb/Games/'):
        if title in extracted['headings'] and title in extracted['title']:
            for device in ('Wii', 'Wii U', 'New Nintendo 3DS', 'Nintendo 3DS'):
                match = re.search(r'(?m)^Virtual Console \(' + re.escape(device) + r'\)\nSystem\n' + re.escape(device) + r'(?: \(European version\))?\nRelease date\n(\d{2}/\d{2}/\d{4})(?=\n|$)', text)
                if match:
                    dates[device] = dt.datetime.strptime(match[1], '%d/%m/%Y').date().isoformat()
                    quotes.append(match[0])
            if not dates:
                raise ValueError('No positive dated original-product Virtual Console card')
            layout = 'nintendo-own-title-virtual-console-cards'
        elif title + ' & Four Swords' in extracted['headings']:
            product = title + ' & Four Swords'
            match = re.search(r'(?m)^' + re.escape(product) + r'\nSystem: Game Boy Advance Release date: (\d{2}/\d{2}/\d{4})(?=\n|$)', text)
            relation = title + ' is the complete Super Nintendo classic in portable form.'
            if not match or relation not in text or product not in extracted['title']:
                raise ValueError('Included original game lacks explicit complete-classic relationship')
            dates['Game Boy Advance'] = dt.datetime.strptime(match[1], '%d/%m/%Y').date().isoformat()
            quotes = [match[0], relation]
            layout = 'nintendo-gba-explicit-included-original'
        else:
            raise ValueError('Official product heading is another game')
        platforms = list(dates)
    elif url in LOST_LEVELS_SOURCES:
        return lost_levels_claim(extracted, url, game, observed)
    elif url in console_metal_slader_scope.VIRTUAL_CONSOLE_URLS:
        return console_metal_slader_scope.virtual_console_claim(extracted, url, game, observed)
    elif url in console_metal_max_scope.VIRTUAL_CONSOLE_URLS:
        return console_metal_max_scope.virtual_console_claim(extracted, url, game, observed)
    elif url == console_puyo_puyon_scope.SEGA_ARCHIVES:
        return console_puyo_puyon_scope.archives_claim(extracted, url, game, observed)
    elif url == console_fu_un_bakumatsu.PS3_URL:
        return console_fu_un_bakumatsu.release_claim(extracted, game, observed)
    elif url == LANGRISSER_IV_ARCHIVES:
        product = 'ラングリッサーIV＆V FINAL EDITION'
        inclusion = ('シリーズ中、最も完成された「V」のゲームシステムを「IV」にも導入。'
                     '快適なゲーム環境で「IV」「V」をプレイできます。')
        hardware = 'この作品は、PS3®／PS Vita／PS Vita TV／PSP®で楽しめます。'
        release = product + '\n(株)エクストリーム\n配信日\n2009年11月25日'
        format_card = 'フォーマット\nPS3®\nPS Vita\nPS Vita TV\nPSP®'
        if (game.get('id') != 'wikidata-Q1989010' or title != 'Langrisser IV' or game.get('year') != 1997
                or product not in extracted['headings'] or not extracted['title'].startswith(product + ' |')
                or not all(text.count(quote) == 1 for quote in (inclusion, hardware, release, format_card))
                or '販売形態\nダウンロード' not in text or 'ゲームアーカイブスの種類\nPS1' not in text
                or observed < '2019-12-13'):
            raise ValueError('Exact original Langrisser IV campaign and released PlayStation Archives bundle required')
        platforms = ['PlayStation 3', 'PSP', 'PS Vita']
        # The PS1-reissue card names one original distribution date. The archival
        # snapshot and official PS Plus history separately establish Vita access.
        dates = {'PlayStation 3': '2009-11-25', 'PSP': '2009-11-25'}
        quotes, layout = [release, inclusion, hardware, format_card], 'playstation-japan-released-langrisser-iv-bundle'
    elif (parts.hostname == 'www.nintendo.com' and parts.path == '/us/store/products/super-nintendo-entertainment-system-nintendo-classics-switch/'):
        match = re.search(r'(?ms)^Included games:\n(.+?)\nPick up and play\n', text)
        rows = [line for line in match[1].splitlines() if key(line) == key(title)] if match else []
        if (len(rows) != 1 or '\nSystem\nNintendo Switch\n' not in text
                or 'Super Nintendo Entertainment System' not in extracted['title']):
            raise ValueError('Released Nintendo Switch collection lacks exact included title/system')
        # The service's 2019 release date does not date every later roster entry.
        platforms, quotes, layout = ['Nintendo Switch'], [rows[0], 'System\nNintendo Switch'], 'nintendo-switch-current-included-original'
    elif (parts.hostname == 'en-americas-support.nintendo.com' and parts.path.startswith('/app/answers/detail/')):
        heading = 'Which Games Are Included in the Super NES Classic Edition?'
        section = text.split('\nGame List\n')
        if (heading not in extracted['headings'] or heading not in extracted['title'] or len(section) != 2
                or not any(key(line) == key(title) for line in section[1].splitlines())
                or not text.startswith(heading + '\nSuper NES Classic Edition\n')):
            raise ValueError('Nintendo Classic own included-game roster missing')
        platforms, quotes, layout = ['Super NES Classic Edition'], [heading, title], 'nintendo-classic-current-included-original'
    elif url == SHADOW_PS2_ARCHIVE:
        localized = 'シャドウ・ザ・ヘッジホッグ'
        product = 'ＰＳ３\n' + localized
        statement = 'PS3®ユーザーの皆様は、セガのPS2®向けタイトルをダウンロード販売でお楽しみいただけます。'
        headline = '・【PS2アーカイブス】『' + localized + '』本日より配信開始！'
        launch_text = launch['text'] if launch else ''
        event = re.search(r'(?m)^2013年6月19日\(水\)\n([^\n]+\n){0,3}' + re.escape(headline) + r'$', launch_text)
        if (game.get('id') != 'wikidata-Q1140411' or title != 'Shadow the Hedgehog' or game.get('year') != 2005
                or extracted['title'] != 'セガ ＰＳ２(R)アーカイブス｜ＳＥＧＡ'
                or text.count('\n' + product + '\n') != 1 or statement not in text
                or not launch or launch['title'] != 'セガ アーカイブス｜ＳＥＧＡ' or not event):
            raise ValueError('Sega PS2 archive row and dated original Shadow PS3 release are required')
        platforms, dates = ['PlayStation 3'], {'PlayStation 3':'2013-06-19'}
        layout, quotes = 'sega-ps2-archive-dated-ps3-download', [statement, product, event[0]]
    elif url in CLASSIC_POSTS and (url != tak.DREAMS_PS3_POST or title == tak.PROFILES[tak.DREAMS][0]):
        return classic_post_claim(extracted, url, title, observed)
    elif url == mystic.PS3_STORE:
        stamp = 'September 10, 2013'
        listing = 'PS2 Classics\n' + mystic.PS3_HEADING
        if (game.get('id') != mystic.GAME_ID or title != mystic.TITLE or game.get('year') != mystic.YEAR
                or not text.startswith(stamp) or observed < mystic.PS3_DATE
                or 'PS2 Classics' not in extracted['headings'] or text.count(listing) != 1):
            raise ValueError('Exact dated Mystic Heroes PS2 Classics sale is required')
        platforms, dates = ['PlayStation 3'], {'PlayStation 3': mystic.PS3_DATE}
        layout, quotes = 'playstation-mystic-heroes-ps2-classic', [stamp, listing]
    elif url == VERONICA_PS4:
        product = 'Resident Evil Code: Veronica X'
        released = '2017-05-09'
        date_card = ('Plattform:PS4Veröffentlichung:9.5.2017Herausgeber:CE EUROPE LIMITED'
                     'Genres:Horror, Horror, Action')
        conversion = 'Dieser Titel wurde von der Original-PlayStation®2-Version für das PS4™-System umgewandelt.'
        if (game.get('id') != 'wikidata-Q1050284' or title != 'Resident Evil – Code: Veronica'
                or game.get('year') != 2000 or extracted['headings'][:1] != [product]
                or not extracted['title'].startswith(product) or text.count(date_card) != 1
                or text.count(conversion) != 1 or observed < released):
            raise ValueError('Exact dated PlayStation 4 conversion of the original Veronica X is required')
        platforms, dates = ['PlayStation 4'], {'PlayStation 4': released}
        quotes, layout = [product, date_card, conversion], 'playstation-dated-code-veronica-x-ps4-conversion'
    elif parts.hostname == 'store.playstation.com' and parts.path.startswith('/en-us/concept/'):
        original_console = 'PlayStation®2'
        candidate = extracted['headings'][0] if extracted['headings'] else ''
        if url == R4_STORE and title == R4:
            candidate = candidate.removesuffix(' PS4 & PS5')
            original_console = 'PlayStation®'
        match = re.search(r'(?m)^Platform:PS4, PS5Release:(\d{1,2}/\d{1,2}/\d{4})Publisher:', text)
        original = 'Experience ' + candidate + ' originally released on the ' + original_console + ' console'
        conversion = 'This title has been converted from the ' + original_console + ' version to the PlayStation®4 and PlayStation®5 consoles'
        if not match or key(candidate) != key(title) or original not in text or conversion not in text:
            raise ValueError('Dated original-title conversion does not establish a PS4 and PS5 release')
        platforms = ['PlayStation 4', 'PlayStation 5']
        released = dt.datetime.strptime(match[1], '%m/%d/%Y').date().isoformat()
        if released > observed:
            raise ValueError('PlayStation conversion release date has not passed')
        dates = dict.fromkeys(platforms, released)
        layout = 'playstation-dated-ps2-classic-download' if original_console.endswith('2') else 'playstation-dated-ps1-classic-download'
        quotes = [original, conversion, match[0]]
    elif parts.hostname == 'blog.playstation.com' and parts.path == SLY_VITA_LAUNCH:
        launch = 'The Sly Collection is launching today on PS Vita!'
        original = ('The Sly Collection is a single purchase that features the original Sly Cooper, '
                    'Sly 2: Band of Thieves, and Sly 3: Honor Among Thieves')
        remaster = 'All three games have been remastered in widescreen HD'
        stamp = 'May 27, 2014'
        if (title != 'Sly 3: Honor Among Thieves' or not text.startswith(stamp + '\n')
                or extracted['headings'][:1] != ['The Sly Cooper Collection Arrives on PS Vita Today']
                or not all(text.count(quote) == 1 for quote in (launch, original, remaster))):
            raise ValueError('Exact announced collection release and original third game required')
        platforms, dates = ['PS Vita'], {'PS Vita': '2014-05-27'}
        quotes, layout = [stamp, launch, original, remaster], 'playstation-vita-released-sly-collection'
    elif parts.hostname == 'blog.playstation.com' and parts.path in JAK_COLLECTION_LAUNCHES:
        platform, released, stamp, heading, launch, original, relation = JAK_COLLECTION_LAUNCHES[parts.path]
        if (title != 'Jak and Daxter: The Precursor Legacy' or not text.startswith(stamp)
                or extracted['headings'][:1] != [heading]
                or not all(text.count(quote) == 1 for quote in (launch, original, relation))):
            raise ValueError('Exact dated Jak collection launch and original first game required')
        platforms, dates = [platform], {platform: released}
        quotes, layout = [stamp, launch, original, relation], 'playstation-released-jak-collection'
    elif parts.hostname == 'blog.playstation.com' and parts.path == SLY_PS3_STORE:
        stamp = 'November 29, 2011'
        quote = ('Sly 3: Honor Among Thieves ($9.99)\n'
                 'The Thieving Gang Returns for their Greatest Heist Ever! Now Remastered in HD for the PS3 system!')
        if (title != 'Sly 3: Honor Among Thieves' or not text.startswith(stamp)
                or extracted['headings'][:1] != ['PlayStation Store Update'] or text.count(quote) != 1):
            raise ValueError('Exact dated Sly 3 original game store listing required')
        platforms, dates = ['PlayStation 3'], {'PlayStation 3': '2011-11-29'}
        quotes, layout = [stamp, quote], 'playstation-ps3-sly-dated-store-download'
    elif parts.hostname == 'blog.playstation.com':
        stamp = re.match(r'([A-Z][a-z]+ \d{1,2}, \d{4})', text)
        headings = list(re.finditer(r'(?m)^PS ?one Classics(?: for| [–—-])? PS3 / PSP(?=\n|$)', text))
        match = None
        if headings:
            heading = headings[0]
            remainder = text[heading.end() + 1:]
            # Later entries require an actual extracted section heading and
            # stop at the next actual heading. Older plain-text headers may
            # establish only their immediately adjacent first product row.
            if heading[0] in extracted['headings']:
                boundaries = [found.start() for name in extracted['headings']
                              for found in re.finditer(r'(?m)^' + re.escape(name) + r'(?=\n|$)', remainder)]
                section = remainder[:min(boundaries)] if boundaries else remainder
            else:
                section = remainder.split('\n', 1)[0]
            candidates = [entry for entry in re.finditer(r'(?m)^(.+?) \(\$\d+\.\d{2}\)(?=\n|$)', section)
                          if key(entry[1]) == key(title) and key(title)]
            if len(candidates) == 1:
                match = text[heading.start():heading.end() + 1 + candidates[0].end()]
        if not stamp or not match or 'PlayStation Store Update' not in extracted['headings']:
            raise ValueError('Dated PlayStation Store original-title PS3/PSP release missing')
        released = dt.datetime.strptime(stamp[1], '%B %d, %Y').date().isoformat()
        dates, platforms, quotes, layout = {'PlayStation 3': released, 'PSP': released}, ['PlayStation 3', 'PSP'], [stamp[1], match], 'playstation-dated-psone-classic-download'
    else:
        raise ValueError('Unsupported official original-game release layout')
    return {'layout': layout, 'originalTitle': title, 'platforms': platforms, 'releaseDates': dates,
            'observedAvailableOn': observed, 'quotes': quotes}


def lost_levels_claim(extracted, url, game, observed):
    if (game.get('id') != 'wikidata-Q631331' or game.get('name') != LOST_LEVELS or game.get('year') != 1986):
        raise ValueError('Nintendo Lost Levels evidence is specific to the 1986 game')
    text = extracted['text']
    if url == LOST_LEVELS_GBA:
        title = 'ファミコンミニ／スーパーマリオブラザーズ２'
        device, launch, game_name = 'GAMEBOY ADVANCE ロゴ', '発売日：2004年8月10日（火）', '21 スーパーマリオブラザーズ２'
        if extracted['title'] != title or not all(line in text.splitlines() for line in (device, launch, game_name)):
            raise ValueError('Exact Famicom Mini Game Boy Advance title and date are required')
        platforms, dates = ['Game Boy Advance'], {'Game Boy Advance': '2004-08-10'}
        layout, quotes = 'nintendo-famicom-mini-original-game', [device, launch, game_name]
    elif url == LOST_LEVELS_FAMICOM:
        heading = 'Nintendo Classic Mini: NES special interview – Volume 3: Super Mario Bros.'
        original = (f'7. {LOST_LEVELS}: A platform game originally sold as Super Mario Bros. 2 '
                    'in Japan for the Famicom system in June 1986.')
        if extracted['headings'][:1] != [heading] or text.count(original) != 1:
            raise ValueError('Exact original Japanese Famicom sale is required')
        platforms, dates = ['NES'], {}
        layout, quotes = 'nintendo-original-famicom-release', [original]
    elif url == LOST_LEVELS_SWITCH:
        rows = re.search(r'(?ms)^Included games:\n(.+?)\nPick up and play\n', text)
        if (extracted['headings'][:1] != ['Nintendo Entertainment System™ – Nintendo Classics']
                or not rows or rows[1].splitlines().count(LOST_LEVELS) != 1
                or '\nSystem\nNintendo Switch\n' not in text):
            raise ValueError('The Nintendo Switch Classics roster must include the exact original game')
        platforms, dates = ['Nintendo Switch'], {}
        layout, quotes = 'nintendo-switch-nes-included-original', [LOST_LEVELS, 'System\nNintendo Switch']
    else:
        raise ValueError('Unknown exact Lost Levels release document')
    return {'layout': layout, 'originalTitle': LOST_LEVELS, 'platforms': platforms, 'releaseDates': dates,
            'observedAvailableOn': observed, 'quotes': quotes}


def classic_post_claim(extracted, url, title, observed):
    text, headings = extracted['text'], extracted['headings']
    if url == VITA_PS1_ROSTER and title in {CTR, R4}:
        heading = 'PS Vita System Software Update (v1.80) – The Full PSone Classics Line-up'
        statement = 'Here is a list of PSone Classics titles that will be available for download on 29th August:'
        row = {CTR: 'CTR: Crash Team Racing\nSCEE', R4: 'Ridge Racer Type 4\nNAMCO BANDAI GAMES EUROPE S.A.S.'}[title]
        start = text.find(statement)
        boundary = text.find('\nLatest News', start)
        if (headings[:1] != [heading] or not text.startswith('August 27, 2012\n')
                or start < 0 or boundary <= start or (text[start:boundary] + '\n').count('\n' + row + '\n') != 1
                or 'available for download directly on your PS Vita via PlayStation Store' not in text[:start]):
            raise ValueError('Released original game missing from the dated Sony Vita download roster')
        dates, platforms = {'PS Vita': '2012-08-29'}, ['PS Vita']
        layout, quotes = 'playstation-vita-dated-psone-roster', [statement, row]
    elif url == CTR_PS1_CHART and title == CTR:
        row = '10\nCTR: Crash Team Racing (PS3/PSP)'
        start = text.find('\nPS Classics\n')
        end = text.find('\nDid you like this?', start)
        if (headings[:1] != ['PlayStation Store: November’s Top Sellers']
                or not text.startswith('December 11, 2014') or start < 0 or end <= start
                or (text[start:end] + '\n').count('\n' + row + '\n') != 1 or observed < '2014-12-11'):
            raise ValueError('Exact Crash Team Racing PS3 and PSP sales entry missing')
        dates, platforms = {}, ['PlayStation 3', 'PSP']
        layout, quotes = 'playstation-dated-psone-sales', ['December 11, 2014', 'PS Classics', row]
    elif url == R4_PS1_DOWNLOADS and title == R4:
        section = 'Classici PSone (PS3 e PSP)'
        row = 'Ridge Racer Type 4 (€4.99) Rating: PEGI 3'
        if (headings[:1] != ['Aggiornamento del PlayStation Store del 6 Giugno 2011']
                or section not in headings or not text.startswith('6 Giugno, 2011\n')
                or text.count('\n' + section + '\n' + row + '\nAdd-On (PS3)\n') != 1):
            raise ValueError('Exact Italian R4 PS3 and PSP direct store entry missing')
        dates, platforms = {'PlayStation 3':'2011-06-06', 'PSP':'2011-06-06'}, ['PlayStation 3', 'PSP']
        layout, quotes = 'playstation-italy-dated-psone-download', ['6 Giugno, 2011', section, row]
    elif url == PS_CLASSIC_FAQ and title == R4:
        start = text.find('\nQ: Which games are pre-loaded on PlayStation Classic?\n')
        end = text.find('\n*Denotes a title based on the PAL version', start)
        date_quote = 'will be available December 3, 2018'
        row = 'R4 Ridge Racer Type 4'
        if (headings[:1] != ['PlayStation Classic: The (Miniature) Ultimate FAQ']
                or start < 0 or end <= start or (text[start:end] + '\n').count('\n' + row + '\n') != 1
                or 'is preloaded with 20 games' not in text[:start] or date_quote not in text[:start]):
            raise ValueError('Exact original R4 preloaded on the separately released PlayStation Classic missing')
        dates, platforms = {'PlayStation Classic':'2018-12-03'}, ['PlayStation Classic']
        layout, quotes = 'playstation-classic-included-original', [date_quote, row]
    elif url == MIDNIGHT_CLUB_PS3_ROSTER and title == 'Midnight Club: Street Racing':
        stamp = 'May 22, 2013'
        section = 'PS2 Classics Available on PSN:'
        service = 'our latest PS2 Classics release on PlayStation Network'
        device = 'another Rockstar Games PS2 Classic coming up for you to download to your PS3.'
        start = text.find('\n' + section + '\n')
        roster = text[start + len(section) + 2:].split('\n', 1)[0]
        if (headings[:1] != ['The Warriors Coming Next Week to PSN'] or not text.startswith(stamp)
                or start < 0 or text.count('\n' + section + '\n') != 1
                or service not in text[:start] or device not in text[:start]
                or roster.split(' | ').count(title) != 1 or observed < '2013-05-22'):
            raise ValueError('Exact original Midnight Club is absent from the dated PS3 download roster')
        dates, platforms = {}, ['PlayStation 3']
        layout, quotes = 'playstation-dated-ps2-ps3-roster', [stamp, device, service, section, title]
    elif url == COOKIE_CREAM_PS3_ROSTER and title == 'The Adventures of Cookie & Cream':
        stamp, section = 'November 5, 2013', 'PS2 Classic'
        row = title + ' ($9.99)'
        own_play = 'Players must guide the two cartoonish, bunny-like characters (Cookie and Cream) through parallel courses'
        if (headings[:1] != ['PlayStation Store Update'] or 'PS3 Full Games' not in headings or headings.count(section) != 1
                or not text.startswith(stamp) or text.count('\n' + section + '\n' + row + '\n') != 1
                or own_play not in text.split('\n' + row + '\n', 1)[1].split('\n', 1)[0]):
            raise ValueError('Exact paid Cookie & Cream PS2 Classic release missing')
        dates, platforms = {'PlayStation 3': '2013-11-05'}, ['PlayStation 3']
        layout, quotes = 'playstation-dated-cookie-cream-ps2-classic', [stamp, section, row, own_play]
    elif url == tak.DREAMS_PS3_POST and title == 'Tak 2: The Staff of Dreams':
        stamp, section, row = 'November 29, 2011', 'PS2 Classics', 'Tak 2 Staff Of Dreams ($9.99)'
        release = 'Tak is back! It’s time to bravely venture outside the pupanunu tribe and discover adventure!'
        if (headings[:1] != ['PlayStation Store Update'] or 'PS3 Full Games' not in headings or headings.count(section) != 1
                or not text.startswith(stamp) or text.count('\n' + '\n'.join([section, row, release]) + '\n') != 1
                or observed < '2011-11-29'):
            raise ValueError('Exact paid Tak 2 PlayStation 3 download missing')
        dates, platforms = {'PlayStation 3': '2011-11-29'}, ['PlayStation 3']
        layout, quotes = 'playstation-dated-tak-2-ps2-classic', [stamp, section, row, release]
    elif url == tak.CHALLENGE_PS3_POST and title == 'Tak: The Great Juju Challenge':
        stamp, section = 'March 21, 2012', 'PS2 Games'
        row = '\n'.join([title, 'Prices: £7.99, €9.99, AU$15.95', 'PEGI: 3', 'Availability: All'])
        if (headings[:1] != ['‘Heads-Up’ Game Store Update 21st March 2012'] or headings.count(section) != 1
                or not text.startswith(stamp + '\n') or '\nFor PlayStation 3 ' not in text
                or text.count('\n' + section + '\n' + row + '\nPS3 Downloadable Content\n') != 1
                or observed < '2012-03-21'):
            raise ValueError('Exact paid Great Juju Challenge PlayStation 3 download missing')
        dates, platforms = {'PlayStation 3': '2012-03-21'}, ['PlayStation 3']
        layout, quotes = 'playstation-dated-great-juju-ps2-classic', [stamp, section, row]
    else:
        raise ValueError('Publisher post is not approved for this original game')
    return {'layout':layout, 'originalTitle':title, 'platforms':platforms, 'releaseDates':dates,
            'observedAvailableOn':observed, 'quotes':quotes}


def valid_artifact(game, proof, *, root, cutoff, extract, key):
    try:
        value = proof['primaryReleaseArtifact']
        url = proof['sourceUrl']
        parts = urlsplit(url)
        source_id = hashlib.sha256(url.encode()).hexdigest()[:24]
        observed = dt.datetime.fromisoformat(value['fetchedAt'].replace('Z', '+00:00')).date()
        # This card states the elapsed conversion release day independently
        # of the day its store page was archived.
        dated_release = (parts.hostname == 'store.playstation.com' and parts.path.startswith('/en-us/concept/')
                         or parts.hostname == 'blog.playstation.com'
                         and parts.path in {SLY_VITA_LAUNCH, SLY_PS3_STORE, *JAK_COLLECTION_LAUNCHES}
                         or url in CLASSIC_POSTS or url in {SHADOW_PS2_ARCHIVE, console_fu_un_bakumatsu.PS3_URL, VERONICA_PS4, mystic.PS3_STORE,
                                                           LANGRISSER_IV_ARCHIVES}
                         or url in {console_crash_bash_release.LAUNCH, console_crash_bash_release.VITA_ROSTER}
                         or url in console_evercade_release.RELEASES or url in {CLAY_FIGHTER_WII, SUPER_RETURN_JEDI_WII}
                         or (console_metal_slader_scope.is_original(game) and url in console_metal_slader_scope.VIRTUAL_CONSOLE_URLS)
                         or console_metal_max_scope.virtual_console_game(game, url)
                         or (console_puyo_puyon_scope.is_original(game) and url == console_puyo_puyon_scope.SEGA_ARCHIVES)
                         or (game.get('id') == 'wikidata-Q631331' and url in LOST_LEVELS_SOURCES))
        last_observation = dt.datetime.now(dt.timezone.utc).date() if dated_release else cutoff
        image_labels = url == LOST_LEVELS_GBA
        extraction = 'visible-html-with-image-labels-v1' if image_labels else 'visible-html-v2'
        if (proof.get('kind') != 'archived-primary-release-proof' or proof.get('metadataOnly') is not True
                or proof.get('field') != 'platforms' or not proof.get('basis') or parts.scheme != 'https'
                or parts.username or parts.password or parts.port is not None or observed > last_observation
                or value.get('sourceId') != source_id or value.get('sourceUrl') != url or value.get('finalUrl') != url
                or value.get('extractionVersion') != extraction
                or value.get('rawFile') != '.cache/console-expansion-3/supplemental/raw/' + source_id + '.html'):
            return False
        path = (root / value['rawFile']).resolve()
        if not path.is_relative_to((root / '.cache/console-expansion-3/supplemental/raw').resolve()):
            return False
        raw = path.read_bytes()
        extracted = extract(raw, include_image_labels=True) if image_labels else extract(raw)
        if (hashlib.sha256(raw).hexdigest() != value.get('rawSha256')
                or hashlib.sha256(extracted['text'].encode()).hexdigest() != value.get('textSha256')
                or extracted['title'] != value.get('title')):
            return False
        if url == mystic.PS3_STORE and b'/games/mystic-heroes/cid=UP9000-NPUD20521_00-0000000000000000' not in raw:
            return False
        if url == SHADOW_PS2_ARCHIVE:
            related = value['launchArtifact']
            launch_id = hashlib.sha256(SEGA_ARCHIVE_LAUNCH.encode()).hexdigest()[:24]
            launch_name = '.cache/console-expansion-3/supplemental/raw/' + launch_id + '.html'
            launch_path = (root / launch_name).resolve()
            launch_date = dt.datetime.fromisoformat(related['fetchedAt']).date()
            if (related['sourceUrl'] != SEGA_ARCHIVE_LAUNCH or related['finalUrl'] != SEGA_ARCHIVE_LAUNCH
                    or related['sourceId'] != launch_id or related['rawFile'] != launch_name
                    or related['extractionVersion'] != 'visible-html-v2'
                    or not dt.date(2013,6,19) <= launch_date <= last_observation
                    or not launch_path.is_relative_to((root / '.cache/console-expansion-3/supplemental/raw').resolve())
                    or SHADOW_PS2_SKU not in raw):
                return False
            launch_raw = launch_path.read_bytes()
            launch = extract(launch_raw)
            if (hashlib.sha256(launch_raw).hexdigest() != related['rawSha256']
                    or hashlib.sha256(launch['text'].encode()).hexdigest() != related['textSha256']
                    or launch['title'] != related['title']):
                return False
            expected = release_claim(extracted,url,game,observed.isoformat(),key,launch=launch)
        elif url == console_crash_bash_release.LAUNCH:
            expected = console_crash_bash_release.replay(extracted, game, proof, observed.isoformat(),
                                                       root=root, through=last_observation, extract=extract)
        elif url == console_crash_bash_release.VITA_ROSTER:
            expected = console_crash_bash_release.replay_vita(extracted, game, proof, observed.isoformat(),
                                                            root=root, through=last_observation, extract=extract)
        elif url in console_evercade_release.RELEASES:
            expected = console_evercade_release.replay(extracted, url, game, observed.isoformat(), value, root)
        elif parts.hostname == 'my.nintendo.com':
            from console_nintendo_reward_release import reward_claim
            if proof.get('sourceMethod') != 'publisher-embedded-api-reward-detail-v1':
                return False
            expected = reward_claim(raw, url, game, observed.isoformat(), cutoff, extracted)
        elif parts.hostname == 'www.xbox.com':
            from console_xbox_included_release import replay
            expected = replay(game, proof, value, extracted, root=root, cutoff=cutoff, extract=extract, key=key)
        else:
            expected = release_claim(extracted, url, game, observed.isoformat(), key)
        return (value.get('releaseClaim') == expected and proof.get('platforms') == expected['platforms']
                and (expected['layout'] != 'playstation-dated-psone-sales' or dt.date(2014,12,11) <= cutoff)
                and (expected['layout'] != 'playstation-dated-ps2-ps3-roster' or dt.date(2013,5,22) <= cutoff)
                and all(game['year'] <= int(date[:4]) and dt.date.fromisoformat(date) <= min(observed, cutoff)
                        for date in expected['releaseDates'].values()))
    except (ValueError, KeyError, TypeError, OSError, AttributeError, IndexError, OverflowError):
        return False
