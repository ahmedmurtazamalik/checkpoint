"""Verify the exact Konami home and dual-mode handheld release records."""

from console_reclassified_profiles import archived_text
from console_zelda_original_release import verified_bytes


GAME_ID = 'wikidata-Q2875256'
TITLE = 'Azure Dreams'
KIND = 'archived-azure-dreams-dual-mode-cartridge'
STUDIOS = 'archived-azure-dreams-original-edition-developers'
PORTABLE = ['Game Boy Color', 'Game Boy']
PLATFORMS = ['PlayStation', *PORTABLE]
RAW_HARDWARE = '[[PlayStation (console)|PlayStation]], [[Game Boy Color]]'
RAW_RELEASE = "'''PlayStation'''{{vgrelease|JP|November 13, 1997|NA|July 10, 1998|EU|December 1998}}"
PORTABLE_HARDWARE = '[[Game Boy Color]]'
PORTABLE_RELEASE = '{{vgrelease|JP|August 5, 1999|NA|February 2000|EU|2000}}'
PORTABLE_DEVELOPER = '[[Konami#Former Subsidiaries|Kcen, Inc. (Konami Computer Entertainment Nagoya)]]'
PS_PRESS = 'https://web.archive.org/web/19990508143421id_/http://konami.com/news/press/98/pr-980710.htm'
PS_HARDWARE = 'KONAMI OF AMERICA, INC. BRINGS INNOVATIVE RPG ACTION TO THE PLAYSTATION IN AZURE DREAMS'
PS_TOKYO = 'https://web.archive.org/web/20020204092438id_/http://www.konamityo.com/1997/vx035.html'
GBC_MANUAL = 'https://www.videogamemanual.com/gbc/Azure%20Dreams%20(USA).pdf'
GBC_STUDIO = 'https://web.archive.org/web/20030202155607id_/http://www.konami.co.jp/kcen/rk179/index.html'
GBC_DIARY = 'https://web.archive.org/web/20030202202433id_/http://www.konami.co.jp/kcen/rk179/seisaku.html'
GBC_LISTING = 'https://www.famitsu.com/game/title/20715/page/1'
GBC_CREDITS = 'https://tk-nz.game.coocan.jp/gamedatabase/software/DB_NTM1_GB1999.html'
GBC_BOX = 'https://images.launchbox-app.com/r2_14b9ef9c-dbbc-4d2b-a7bd-00dd85b7dcd3.jpg'
GBC_BOX_SHA = '799bc68f424a4912a43d4d8430b84855e64537e67c2b9294f103d0efada98377'
BOX_TEXT = 'ゲームボーイ＆カラー共通カートリッジ'
CARTRIDGE = 'RK179-J1'
RELEASE = {'publisher': 'Konami', 'platforms': PORTABLE, 'japaneseDate': '1999-08-05', 'productCode': CARTRIDGE,
           'distribution': 'One Game Boy and Game Boy Color cartridge with Super Game Boy adapter support'}
COMPANIES = ['Konami Computer Entertainment Tokyo (PlayStation)',
             'Konami Computer Entertainment Nagoya (Game Boy Color, Game Boy)']


def konami_compatibility(quote, platform, title, url):
    return (quote, platform, title, url) == (PS_HARDWARE, 'PlayStation', TITLE, PS_PRESS)


def select_home_box(boxes):
    """Bind the independent review to the 1997 original among the same-title boxes."""
    if len(boxes) != 2 or any(box.get('title') != TITLE for box in boxes):
        return None
    home = [box for box in boxes if (box.get('platforms'), box.get('released')) == (RAW_HARDWARE, RAW_RELEASE)]
    portable = [box for box in boxes if (box.get('platforms'), box.get('released'), box.get('developer'))
                == (PORTABLE_HARDWARE, PORTABLE_RELEASE, PORTABLE_DEVELOPER)]
    return home[0] if len(home) == len(portable) == 1 else None


def japanese_product(artifact, url, root):
    from console_metadata_quality import extract_supplemental_html

    raw = verified_bytes(artifact, url, '.html', root)
    page = extract_supplemental_html(raw.decode('cp932').encode())
    from console_reclassified_profiles import sha
    if sha(page['text']) != artifact['textSha256']:
        raise ValueError('Japanese Konami product extraction changed')
    return page


def retained_hardware_valid(game, article, box, proof, root, digest):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 1997 or game['platforms'] != PLATFORMS
                or box['title'] != TITLE or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE
                or proof['kind'] != KIND or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or proof['platforms'] != ['Game Boy'] or proof['sourceUrl'] != GBC_LISTING
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['platformFieldSha256'] != digest(RAW_HARDWARE) or proof['releaseFieldSha256'] != digest(RAW_RELEASE)
                or proof['verifiedRelease'] != RELEASE or not proof['basis']):
            return False
        digital = japanese_product(proof['originalDeveloperProduct'], GBC_STUDIO, root)
        if (digital['title'] != 'アザーライフ アザードリームスＧＢ'
                or not all(quote in digital['text'].splitlines() for quote in (
                    '本格的ゲームボーイ魔物育成ダンジョンＲＰＧ登場！！', 'ゲームボーイ/スーパーゲームボーイ/ゲームボーイカラー 対応',
                    'アザーライフアザードリームスＧＢ［RK179-J1］', '好評発売中 ［定価 ４,３００円］'))):
            return False
        listing = archived_text(proof['datedRelease'], GBC_LISTING, root)
        package = proof['package']
        return (all(quote in listing for quote in ('アザーライフ アザードリームス GB', '発売日1999年8月5日',
                                                   '対応機種ゲームボーイ', 'メーカーKONAMI'))
                and package['rawSha256'] == GBC_BOX_SHA and package['productCode'] == CARTRIDGE
                and package['originalLabel'] == BOX_TEXT and package['marketedHardware'] == PORTABLE
                and verified_bytes(package, GBC_BOX, '.jpg', root).startswith(b'\xff\xd8\xff'))
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return False


def studio_documents(artifacts, root):
    tokyo = japanese_product(artifacts['tokyo'], PS_TOKYO, root)
    nagoya = japanese_product(artifacts['nagoya'], GBC_STUDIO, root)
    diary = japanese_product(artifacts['diary'], GBC_DIARY, root)
    credits = archived_text(artifacts['credits'], GBC_CREDITS, root)
    return (all(quote in tokyo['text'].splitlines() for quote in ('Other Life Azure Dreams', '発売日：1997年11月13日'))
            and 'アザーライフアザードリームスＧＢ［RK179-J1］' in nagoya['text'].splitlines()
            and diary['title'] == 'アザアザＧＢ制作日誌' and '街マップの圧縮作業' in diary['text']
            and 'Konami Computer Entertainment Nagoya (KCE NAGOYA)' in credits and 'DMG-AAZJ' in credits
            and '(RK179-J1)' in credits)
