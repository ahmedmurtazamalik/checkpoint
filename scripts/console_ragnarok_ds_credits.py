"""Verify the distinct developer, contractor, and publisher roles for Ragnarok DS."""
from datetime import datetime, timezone
import hashlib
from pathlib import Path


ROLE_FORMAT = 'ragnarok-ds-original-product-credits-v1'
XSEED = 'https://nintendoeverything.com/ragnarok-ds-goes-gold-xseed-confirms-ship-date/'
NINTENDO = 'https://www.nintendo.co.jp/ds/software/yrbj/index.html'
STAFF = 'https://www.mobygames.com/game/89811/ragnarok-ds/credits/nintendo-ds/'
INTERVIEW = 'https://game.watch.impress.co.jp/docs/20081029/rods.htm'
GUNGHO = 'https://www.gungho.co.jp/jp/news/uoiv2k0000001n4w.html'
GRAVITY = 'https://www.gamemeca.com/view.php?gid=78788'
XSEED_LINE = ('Look for Ragnarok DS as it starts shipping exclusively for Nintendo DS on February 16th 2010 at a '
              'suggested retail price of $34.99. For more information please visit the newly launched website at www.ragnarokds.com')
XSEED_DATE = 'Torrance, Calif., (January 28, 2010)'
CREDITS = {
    'developer': (['Tose'], ['GungHo Works', 'TOSE Software (development cooperation)']),
    'publisher': (['GungHo Online Entertainment', 'Gravity', 'Xseed Games'], ['GungHo Works', 'Gravity', 'Xseed Games']),
}
ARCHIVE = Path('.cache/console-expansion-3/supplemental/raw')


def digest(value):
    return hashlib.sha256(value.encode() if isinstance(value, str) else value).hexdigest()


def document(proof, url, root, extract, version, suffix):
    """Load the exact frozen document bound to its observed URL and text."""
    fingerprint = proof['rawSha256']
    relative = ARCHIVE / (digest(url)[:24] + '-' + fingerprint[:12] + suffix)
    path = (root / relative).resolve()
    observed = datetime.fromisoformat(proof['fetchedAt']).date()
    if (proof['sourceUrl'] != url or proof['rawFile'] != relative.as_posix()
            or proof['extractionVersion'] != version or not path.is_relative_to((root / ARCHIVE).resolve())
            or not datetime(2010, 2, 16).date() <= observed <= datetime.now(timezone.utc).date()):
        raise ValueError('Unverified Ragnarok DS credit archive')
    raw = path.read_bytes()
    if digest(raw) != fingerprint:
        raise ValueError('Ragnarok DS archive bytes changed')
    extracted = extract(raw)
    if (digest(extracted['text']) != proof['textSha256'] or extracted['title'] != proof['title']
            or extracted.get('finalUrl', url) != url):
        raise ValueError('Ragnarok DS archived publication changed')
    return extracted['text'].splitlines()


def matches(game, field, values, companies, proof, release_text, root, extract_html, extract_web):
    """Replay roles using the original hardware catalog, staff roll and regional releases."""
    try:
        if (game['id'] != 'wikidata-Q3280208' or game['name'] != 'Ragnarok DS' or game['year'] != 2008
                or game['platforms'] != ['Nintendo DS'] or (values, companies) != CREDITS[field]
                or proof['sourceUrl'] != XSEED or proof['platforms'] != ['Nintendo DS']
                or proof['excerpt'] != XSEED_LINE or proof['releaseYearQuote'] != XSEED_DATE):
            return False
        announcement = next(line for line in release_text.splitlines() if line.startswith(XSEED_DATE))
        if ('XSEED Games announced today that Ragnarok DS has gone gold' not in announcement
                or 'Developed by Gungho Works, Ragnarok DS' not in announcement
                or XSEED_LINE not in release_text.splitlines()):
            return False
        regional = proof['creditDocuments']
        nintendo = document(regional['originalRelease'], NINTENDO, root, extract_html, 'visible-html-v2', '.html')
        if (regional['originalRelease']['title'] != 'ラグナロクオンラインDS'
                or not {'メーカー名：ガンホー・ワークス', '発売日：2008年12月18日',
                        '© 2008 GungHo Works, Inc. All Rights Reserved.'}.issubset(nintendo)):
            return False
        if field == 'developer':
            staff = document(regional['staffRoll'], STAFF, root, extract_web, 'openai-search-v1', '.search.json')
            interview = document(regional['developerInterview'], INTERVIEW, root, extract_html, 'visible-html-v2', '.html')
            return ({'# Ragnarok DS', '## Nintendo DS credits (2010)', 'Product Developed by | GungHo Works Inc.',
                     '#### Development Cooperation by TOSE Software Co., Ltd.',
                     '#### Supervised by GungHo Online Entertainment, Inc.'}.issubset(staff)
                    and any(line.startswith('Gravityの「ラグナロクオンライン」開発チームは本作には監修という形で関わり、'
                                           '開発はすべてガンホー・ワークスで行なっているという。') for line in interview))
        korean = document(regional['koreanRelease'], GRAVITY, root, extract_html, 'visible-html-v2', '.html')
        japanese = document(regional['japanesePublisher'], GUNGHO, root, extract_html, 'visible-html-v2', '.html')
        return ('2009.06.25 17:47' in korean
                and any(line.startswith('글로벌 온라인게임 기업 그라비티(www.gravity.co.kr)는')
                        and '‘라그나로크 DS’를 오늘 공식 발매한다고 밝혔다.' in line for line in korean)
                and ('発売元・販売元', 'ガンホーワークス株式会社') in zip(japanese, japanese[1:])
                and 'NTR-P-YRBJ(JPN)' in japanese)
    except (KeyError, TypeError, ValueError, OSError, StopIteration):
        return False
