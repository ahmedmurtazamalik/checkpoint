"""Replay SIMS's original Game Gear portfolio for its exact Godzilla title."""

from datetime import datetime, timezone

from console_reclassified_profiles import ARCHIVE, archived_text, sha


GAME_ID = 'wikidata-Q2534139'
TITLE = 'Godzilla: Kaijuu no Daishingeki'
KIND = 'archived-godzilla-game-gear-development-v1'
COMPANIES = ['SIMS Co., Ltd.']
PORTFOLIO_URL = 'https://web.archive.org/web/19981212032759id_/http://www.sims.co.jp:80/simsinfo.html'
PORTFOLIO_SHA256 = 'd8954ba91b63586316b83615d54fc6c6d5e3f527b8a92b784115fefa1b9635a1'
RELEASE_URL = 'https://www.sega.jp/fb/segahard/gg/soft.html'
RELEASE_SHA256 = 'fa8cfb33e7536347a19122d6094a9a92efbe76ddd6a567fd6fb68d3f860570e9'
COMPANY = '会社名　シムス株式会社（SIMS CO.,LTD.）'
ACTIVITY = '事業内容　家庭用ゲームソフト（DS.SS、PC、携帯機、他）の開発'
HARDWARE = '『ゲームギア』'
PRODUCT = '・ゴジラ〜怪獣大進撃〜'


def portfolio_evidence(raw):
    """Keep the original Japanese title inside the company's Game Gear list."""
    text = raw.decode('iso2022_jp')
    _, works = text.split('<b>■　過去の作品</b>', 1)
    _, devices = works.split(f'<b>{HARDWARE}</b>', 1)
    game_gear, _ = devices.split('<b>『PC版ソフト』</b>', 1)
    return (text.count(COMPANY) == 1 and text.count(ACTIVITY) == 1
            and game_gear.count(PRODUCT + '　<br>') == 1)


def replay(game, article, raw_field, proof, root):
    try:
        if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 1995
                or game.get('platforms') != ['Game Gear'] or game.get('developer') != COMPANIES[0]
                or raw_field != '' or proof.get('kind') != KIND or proof.get('field') != 'developer'
                or proof.get('metadataOnly') is not True or proof.get('companies') != COMPANIES
                or proof.get('sourceUrl') != PORTFOLIO_URL or proof.get('fieldSha256') != sha(raw_field)
                or proof.get('articleUrl') != article['sourceUrl'] or proof.get('sourceRevision') != article['lastRevisionId']
                or proof.get('sourceSha256') != article['revisionWikitextSha256']):
            return False
        portfolio = proof['portfolio']
        path = ARCHIVE / (sha(PORTFOLIO_URL)[:24] + '-' + PORTFOLIO_SHA256[:12] + '.html')
        if (portfolio.get('path') != path.as_posix() or portfolio.get('rawSha256') != PORTFOLIO_SHA256
                or portfolio.get('encoding') != 'iso2022_jp'
                or portfolio.get('quotes') != [COMPANY, ACTIVITY, HARDWARE, PRODUCT]
                or datetime.fromisoformat(portfolio['acquiredAt']).date() > datetime.now(timezone.utc).date()):
            return False
        local = (root / path).resolve()
        if not local.is_relative_to((root / ARCHIVE).resolve()):
            return False
        raw = local.read_bytes()
        release = proof['releaseCatalog']
        if sha(raw) != PORTFOLIO_SHA256 or not portfolio_evidence(raw) or release.get('rawSha256') != RELEASE_SHA256:
            return False
        catalog = archived_text(release, RELEASE_URL, root)
        _, by_year = catalog.split('\n`１９９５`\n', 1)
        releases, _ = by_year.split('\n`１９９６`\n', 1)
        return any(row.startswith('`12月 8日` `ゴジラ 怪獣大進撃`') and '`G-3430`' in row
                   for row in releases.splitlines())
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return False
