"""Authenticate Roadsters' licensed monochrome and color cartridge release."""

from console_zelda_original_release import verified_bytes

GAME_ID = 'wikidata-Q3434110'
TITLE = 'Roadsters'
KIND = 'archived-roadsters-dual-mode-cartridge'
PORTABLE = ['Game Boy Color', 'Game Boy']
ORIGINAL_PLATFORMS = ['Nintendo 64', 'PlayStation', 'Dreamcast', 'Game Boy Color']
PLATFORMS = [*ORIGINAL_PLATFORMS, 'Game Boy']
PLATFORM_FIELD = '[[Nintendo 64]], [[PlayStation (console)|PlayStation]], [[Dreamcast]], [[Game Boy Color]]'
RELEASE_FIELD_SHA = 'df8c2fb327e6d44a658b6ed19b92ade3c96c04af69af54ef40cc13f136e01e2b'
REVIEW_URL = 'https://www.ign.com/articles/2000/02/24/roadsters-2'
REVIEW_SHA = 'a6e73c3ee4f44b7317cd6c4f659be216f5466b58fd45c85778d3489483945813'
HARDWARE_QUOTE = 'For Game Boy and Game Boy Color'
BOXES = {
    'northAmericanBox': ('https://images.launchbox-app.com/89d2a191-0301-4db5-86fc-3ceb243afc7b.jpg',
                         'b9286884e21a53922d9058730a37768165b39e3b481488fdf0c4473393e53ecc', 'DMG P ARRE'),
    'unitedKingdomBox': ('https://images.launchbox-app.com/7e31dced-83fc-46e6-9647-7fc5264af2de.jpg',
                         '9154c27f62e4738d39d8381617bf1a4f97064910e3836192c72252ad3d61dce0', 'DMG P ARRP'),
}
RELEASE = {'publisher': 'Titus Software Corp.', 'platforms': PORTABLE,
           'publicReleaseEstablishedBy': '2000-02-24',
           'northAmericanProductCode': BOXES['northAmericanBox'][2], 'ukProductCode': BOXES['unitedKingdomBox'][2],
           'distribution': 'One commercial Dual Mode Game Pak with monochrome and color gameplay'}


def retained_hardware_valid(game, article, box, proof, root, digest):
    """Verify the original package scans and a dated independent play report."""
    from console_metadata_quality import extract_supplemental_html

    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 1999 or game['platforms'] != PLATFORMS
                or box['title'] != TITLE or box['platforms'] != PLATFORM_FIELD or digest(box['released']) != RELEASE_FIELD_SHA
                or proof['kind'] != KIND or proof['field'] != 'platforms' or proof['metadataOnly'] is not True
                or proof['platforms'] != ['Game Boy'] or proof['sourceUrl'] != REVIEW_URL
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['platformFieldSha256'] != digest(PLATFORM_FIELD) or proof['releaseFieldSha256'] != RELEASE_FIELD_SHA
                or proof['verifiedRelease'] != RELEASE or not proof['basis']):
            return False
        review = proof['portableReview']
        if review['rawSha256'] != REVIEW_SHA:
            return False
        parsed = extract_supplemental_html(verified_bytes(review, REVIEW_URL, '.html', root))
        text = parsed['text']
        if (parsed['headings'][:1] != [TITLE] or digest(text) != review['textSha256']
                or text.splitlines().count(HARDWARE_QUOTE) != 1 or 'By Craig Harris' not in text
                or 'there are plenty of racing games available on the game boy' not in text.casefold()):
            return False
        for key, (url, raw_sha, code) in BOXES.items():
            package = proof[key]
            if (package['rawSha256'] != raw_sha or package['productCode'] != code
                    or package['approvedHardware'] != PORTABLE
                    or not verified_bytes(package, url, '.jpg', root).startswith(b'\xff\xd8\xff')):
                return False
        return True
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return False
