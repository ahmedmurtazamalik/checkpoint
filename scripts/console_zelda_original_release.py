"""Replay releases of the original Zelda and the separate Satellaview adaptation."""
from datetime import datetime, timezone

from console_reclassified_profiles import ARCHIVE, archived_text, sha


GAME_ID = 'wikidata-Q12395'
TITLE = 'The Legend of Zelda'
ARTICLE_TITLE = 'The Legend of Zelda (video game)'
KIND = 'archived-original-legend-of-zelda-release-scope'
BASELINE = ['Game Boy Advance', 'NES', 'Famicom Disk System', 'SNES', 'Wii', 'Nintendo Switch', 'Wii U', 'GameCube']
PLATFORMS = ['Famicom Disk System', 'NES', 'GameCube', 'Game Boy Advance', 'Wii', 'Nintendo 3DS', 'Wii U',
             'NES Classic Edition', 'Nintendo Switch', 'Game & Watch series']
RAW_HARDWARE = '[[Famicom Disk System]], [[Nintendo Entertainment System|NES]], [[GameCube]], [[Game Boy Advance]]'
RAW_RELEASE = ("{{Collapsible list|title={{nobold|February 21, 1986}}|'''Famicom Disk System'''{{vgrelease|JP|February 21, 1986}} "
               "'''NES'''{{vgrelease|NA|August 22, 1987|PAL|November 15, 1987|JP|February 19, 1994}} "
               "'''Game Boy Advance'''{{vgrelease|JP|February 14, 2004|NA|June 2, 2004|PAL|July 9, 2004}}\n}}")
SOURCES = {
    'originalVirtualConsole': ('https://www.nintendo.com/en-gb/Games/NES/The-Legend-of-Zelda-796345.html', 'html'),
    'originalTimeline': ('https://www.nintendo.co.jp/ngc/gzlj/syohin/what/index.html', 'html'),
    'originalMiniConsole': ('https://www.nintendo.co.jp/corporate/release/2016/160930.html', 'html'),
    'originalGba': ('https://www.nintendo.co.jp/n08/fmk/zelda1/index.html', 'html-with-image-labels'),
    'originalGameCube': ('https://www.gamespot.com/articles/the-legend-of-zelda-collectors-edition-bundle-impressions/1100-6083637/', 'openai-web'),
    'originalSwitch': ('https://www.nintendo.com/en-gb/Games/Nintendo-Switch-download-software/Nintendo-Entertainment-System-Nintendo-Classics-1434614.html?nsuid=70010000013627', 'html'),
    'originalGameAndWatch': ('https://www.nintendo.co.jp/hardware/gamewatch/zelda/index.html', 'html'),
    'broadcastAnnouncement': ('https://satella.kirara.st/kabe/index.php?date=19950728', 'html'),
    'broadcastComparison': ('https://project.satellaview.org/articles/2026-01-23-SatellaviewExplainer.html', 'html'),
}
NINTENDO_POWER = 'https://bszelda.zeldalegends.net/pics/NP225-2008.jpg'
NINTENDO_POWER_HASH = '94f5711418d20971a341be2ed4908e3a16273bdfa49eeaadb675618bea16bf16'
NINTENDO_POWER_CREDIT = 'Nintendo Power no. 225, February 2008, page 61'


def release_claim(texts):
    virtual, timeline, mini, gba, gc, switch, watch, announcement, comparison = (texts[role] for role in SOURCES)
    if not all((
            '１９８６年\n『ゼルダの伝説』ファミリーコンピュータディスクシステム' in timeline,
            '１９９５年\n『ゼルダの伝説』サテラビュー' in timeline,
            TITLE + '\nSystem: Nintendo Entertainment System, Wii, Nintendo 3DS, Wii U Release date: 16/02/2007' in virtual,
            'Virtual Console (Nintendo 3DS)\nSystem\nNintendo 3DS (European version)\nRelease date\n12/04/2012' in virtual,
            'Wii U (European version)\nRelease date\n29/08/2013' in virtual,
            'comes built-in with Nintendo Classic Mini: Nintendo Entertainment System' in virtual,
            'ゼルダの伝説\n1986/2/21\n任天堂' in mini and '2016年11月10日' in mini,
            'GAMEBOY ADVANCE ロゴ' in gba and '発売日：2004年2月14日（土）' in gba and '05 ゼルダの伝説１' in gba,
            '「ゼルダシリーズ」の原点' in gba and 'ゲームジャンル：アクションアドベンチャー／プレイ人数：1人' in gba,
            'bundled with the Nintendo GameCube for $99.99 beginning on November 17' in gc,
            'the four full Zelda games included on the disc–The Legend of Zelda, Zelda II' in gc,
            'the two NES classics were pretty much spot-on conversions of the 8-bit cartridge games' in gc,
            'Nintendo Entertainment System – Nintendo Classics\nSystem: Nintendo Switch Release date:' in switch,
            '\nIce Hockey\nStarting from:\nThe Legend of Zelda\nStarting from:' in switch,
            '2021.11.12' in watch and '11月12日（金）発売' in watch,
            'ファミリーコンピュータ ディスクシステムで発売した\n初代『ゼルダの伝説』『リンクの冒険』に、' in watch,
            '『ＢＳゼルダの伝説』特報！！' in announcement and '音声放送とゲームが合体！' in announcement,
            '８月６日からの毎週日曜日午後６時か\nらの１時間。' in announcement,
            'BS Legend of Zelda\nThis was the first soundlink game of the service.' in comparison,
            'You also do not play as Link, you are the BS-X character' in comparison,
            'the main map is smaller, but all the dungeons have completely different layouts' in comparison,
    )):
        return None
    return {'originalFamicomDiskRelease': '1986-02-21', 'originalGbaReleaseJapan': '2004-02-14',
            'originalWiiReleaseEurope': '2007-02-16', 'original3dsReleaseEurope': '2012-04-12',
            'originalWiiUReleaseEurope': '2013-08-29', 'originalFamicomMiniReleaseJapan': '2016-11-10',
            'originalGameAndWatchRelease': '2021-11-12', 'separateBroadcast': {
                'name': 'BS The Legend of Zelda', 'hardware': 'Super Famicom with Satellaview', 'initialBroadcast': '1995-08-06',
                'relationship': 'separate-episodic-remake'}}


def verified_bytes(artifact, url, extension, root):
    raw_hash = artifact['rawSha256']
    relative = ARCHIVE / (sha(url)[:24] + '-' + raw_hash[:12] + extension)
    real = (root / relative).resolve()
    if (artifact['url'] != url or artifact['path'] != relative.as_posix()
            or not real.is_relative_to((root / ARCHIVE).resolve())
            or datetime.fromisoformat(artifact['acquiredAt']).date() > datetime.now(timezone.utc).date()):
        raise ValueError('Invalid exact archive pointer')
    data = real.read_bytes()
    if sha(data) != raw_hash:
        raise ValueError('Source archive bytes changed')
    return data


def source_text(artifact, url, root):
    if artifact['format'] == 'html-with-image-labels':
        from console_metadata_quality import extract_supplemental_html
        text = extract_supplemental_html(verified_bytes(artifact, url, '.html', root), include_image_labels=True)['text']
        if sha(text) != artifact['textSha256']:
            raise ValueError('Source archive text changed')
        return text
    return archived_text(artifact, url, root)


def retained_hardware_valid(game, article, box, proof, root, digest):
    try:
        artifacts = proof['releaseSources']
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 1986 or article['title'] != ARTICLE_TITLE
                or game['platforms'] != PLATFORMS or game['consoleMetadataReview']['originalFields']['platforms'] != BASELINE
                or box['title'] != TITLE or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE
                or proof['kind'] != KIND or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or proof['sourceUrl'] != SOURCES['originalVirtualConsole'][0] or proof['platforms'] != PLATFORMS
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['platformFieldSha256'] != digest(RAW_HARDWARE) or proof['releaseFieldSha256'] != digest(RAW_RELEASE)
                or set(artifacts) != set(SOURCES) or any(artifacts[role]['format'] != form for role, (_, form) in SOURCES.items())):
            return False
        claims = release_claim({role: source_text(artifacts[role], url, root) for role, (url, _) in SOURCES.items()})
        image = proof['broadcastNintendoPowerScan']
        return (bool(claims) and claims == proof['releaseClaim'] and image['format'] == 'visually-reviewed-original-publication'
                and image['credit'] == NINTENDO_POWER_CREDIT and image['rawSha256'] == NINTENDO_POWER_HASH
                and bool(verified_bytes(image, NINTENDO_POWER, '.jpg', root)))
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return False
