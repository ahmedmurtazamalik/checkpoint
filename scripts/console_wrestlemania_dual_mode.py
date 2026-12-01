"""Bind WWF WrestleMania 2000's Game Boy release to original issued records."""

from console_licensed_print_variants import WWF as GAME_ID, WWF_TITLE as TITLE, WWF_LAUNCH, WWF_PORTABLE
from console_zelda_original_release import verified_bytes

KIND = 'archived-wrestlemania-2000-dual-mode-cartridge'
DEVELOPER_KIND = 'archived-wrestlemania-2000-original-developers'
DEVELOPER_FIELD = '[[Syn Sophia|AKI Corporation]] (N64)<br />[[Natsume Atari|Natsume Co., Ltd.]] (GBC)'
DEVELOPERS = ['AKI Corporation and Asmik Ace Entertainment (Nintendo 64)', 'Natsume (Game Boy, Game Boy Color)']
ORIGINAL_PLATFORMS = ['Nintendo 64', 'Game Boy Color']
PLATFORMS = [*ORIGINAL_PLATFORMS, 'Game Boy']
PLATFORM_FIELD = '[[Nintendo 64]]<br />[[Game Boy Color]]'
RELEASE_FIELD = ("'''Nintendo 64'''<br />{{vgrelease|NA|November 18, 1999|UK|December 10, 1999|JP|September 15, 2000}}"
                 "'''Game Boy Color'''<br />{{vgrelease|NA|November 18, 1999|EU|November 1999}}")
LAUNCH_SHA = '4ed2b0950dc41d5c4d940aeb64dc291aa0dff46d753ee3c8c7bf23e6b6c646af'
HARDWARE_QUOTE = ('WWF WrestleMania 2000 for Game Boy Color is also compatible with Super Game\n'
                  'Boy and Game Boy.')
DEVELOPER_QUOTES = [
    'wrestling game developer AKI Corporation\nin conjunction with Asmik Ace Entertainment Inc,',
    'game developer\nNatsume brings WWF WrestleMania 2000 to the Game Boy Color',
]
BOXES = {
    'northAmericanBox': ('https://images.launchbox-app.com/7f01103b-90bf-4e77-86f6-187ef347b646.jpg',
                         'fc2693da99cdbe1219ce0784f290b61663edbffdc4ecccb06bea10df9eee454d', 'DMG P AUWE'),
    'europeanBox': ('https://images.launchbox-app.com/ab779738-f006-4999-8bd3-04ed7d6dc03b.jpg',
                    '86583862e223b18cbf9c224771a63d63c93a7968bed843c84cf7fc46a1c0c214', 'DMG P AUWP'),
}
RELEASE = {'publisher': 'THQ/JAKKS Pacific, LLC', 'platforms': WWF_PORTABLE, 'northAmericanRelease': '1999-11-18',
           'northAmericanProductCode': BOXES['northAmericanBox'][2], 'europeanProductCode': BOXES['europeanBox'][2],
           'distribution': 'One commercial Dual Mode Game Pak with monochrome and color gameplay',
           'accessorySupport': 'Super Game Boy adapter for Super Nintendo'}


def retained_hardware_valid(game, article, box, proof, root, digest):
    from console_metadata_quality import extract_supplemental_html

    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 1999 or game['platforms'] != PLATFORMS
                or box['title'] != TITLE or box['platforms'] != PLATFORM_FIELD or box['released'] != RELEASE_FIELD
                or proof['kind'] != KIND or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or proof['platforms'] != ['Game Boy'] or proof['sourceUrl'] != WWF_LAUNCH
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['platformFieldSha256'] != digest(PLATFORM_FIELD) or proof['releaseFieldSha256'] != digest(RELEASE_FIELD)
                or proof['verifiedRelease'] != RELEASE or not proof['basis']):
            return False
        launch = proof['publisherLaunch']
        if launch['rawSha256'] != LAUNCH_SHA or launch['hardwareQuote'] != HARDWARE_QUOTE:
            return False
        text = extract_supplemental_html(verified_bytes(launch, WWF_LAUNCH, '.html', root))['text']
        if (digest(text) != launch['textSha256'] or text.count(HARDWARE_QUOTE) != 1
                or 'November 18, 1999 – THQ/JAKKS Pacific, LLC' not in text):
            return False
        for key, (url, raw_sha, code) in BOXES.items():
            package = proof[key]
            if (package['rawSha256'] != raw_sha or package['productCode'] != code
                    or package['approvedHardware'] != WWF_PORTABLE
                    or not verified_bytes(package, url, '.jpg', root).startswith(b'\xff\xd8\xff')):
                return False
        return True
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return False


def developer_scope(game, article, field, raw, values, maintained, *, root):
    """Replay the publisher’s distinct studio credits for the issued releases."""
    from console_metadata_quality import digest, extract_supplemental_html

    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 1999
            or game.get('platforms') != PLATFORMS or field != 'developer' or raw != DEVELOPER_FIELD
            or values != ['AKI Corporation (N64)', 'Natsume Co., Ltd. (GBC)']
            or not maintained or maintained.get('value') != ', '.join(DEVELOPERS)):
        return None
    try:
        proof, = (item for item in maintained['evidence'] if item.get('kind') == DEVELOPER_KIND)
        if (proof['field'] != field or proof['metadataOnly'] is not True or proof['sourceUrl'] != WWF_LAUNCH
                or proof['sourceRevision'] != article['lastRevisionId']
                or proof['sourceSha256'] != article['revisionWikitextSha256'] or proof['fieldSha256'] != digest(raw)
                or proof['sourceValues'] != values or proof['companies'] != DEVELOPERS or not proof['basis']):
            return None
        launch = proof['publisherLaunch']
        if launch['rawSha256'] != LAUNCH_SHA or launch['developerQuotes'] != DEVELOPER_QUOTES:
            return None
        text = extract_supplemental_html(verified_bytes(launch, WWF_LAUNCH, '.html', root))['text']
        if (digest(text) != launch['textSha256'] or any(text.count(quote) != 1 for quote in DEVELOPER_QUOTES)
                or text.count(HARDWARE_QUOTE) != 1 or 'November 18, 1999 – THQ/JAKKS Pacific, LLC' not in text):
            return None
        return DEVELOPERS, [proof]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
