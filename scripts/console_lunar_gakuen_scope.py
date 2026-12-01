"""Replay the Game Gear Lunar original and the separately issued Saturn remake."""

from console_reclassified_profiles import archived_text


GAME_ID = 'wikidata-Q3843193'
TITLE = 'Lunar: Sanposuru Gakuen'
METHOD = 'game-arts-lunar-handheld-and-saturn-releases-v1'
PLATFORMS = ['Game Gear']
SOURCE_PLATFORMS = ['Game Gear', 'Sega Saturn']
RAW_HARDWARE = '[[Game Gear]], [[Sega Saturn]]'
RAW_RELEASE = "'''Game Gear'''{{vgrelease|JP|January 12, 1996}}'''Saturn'''{{vgrelease|JP|November 20, 1997}}"
SOURCES = {
    'original': ('https://www.gamearts.co.jp/ja/products/gg-lunar-sanposuru-gakuen.html', 'html'),
    'remake': ('https://www.gamearts.co.jp/ja/products/ss-magical-school-lunar.html', 'html'),
    'comparison': ('https://www.hardcoregaming101.net/magical-school-lunar/', 'openai-web'),
    'credits': ('https://gdri.smspower.org/wiki/index.php/Studio_Alex', 'html'),
}
ORIGINAL_HEADER = 'Lunar: Sanposuru Gakuen (ルナ さんぽする学園) - Game Gear (1996)'
ORIGINAL_LINK = 'it received a spin-off for the Game Gear known as Sanposuru Gakuen'
REMAKE_HEADER = 'Mahou Gakuen Lunar! (魔法学園LUNAR!) – Sega Saturn (1997)'
ORIGINAL_SOURCES = [{'sourceUrl': SOURCES['original'][0], 'platforms': PLATFORMS,
                     'basis': 'Game Arts identifies its original Game Gear cartridge and January 12, 1996 release.'}]
EXCLUDED = {'name': 'Magical School Lunar!', 'platforms': ['Sega Saturn'], 'relationship': 'separate-remake',
            'sourceUrl': SOURCES['remake'][0], 'basis': 'Game Arts dates the separately titled 1997 Saturn remake. '
            'The direct gameplay comparison documents rewritten chapters and a redesigned battle system.'}
COMPANIES = {
    'developer': ('Ehrgeiz{{efn|Direction and scenario by [[Studio Alex]]}}', ['Ehrgeiz'], ['Ehrgeiz', 'Studio Alex']),
    'publisher': ("[[Game Arts]]<br>'''Sega Saturn'''<br>[[Entertainment Software Publishing]]<br>[[Kadokawa Shoten]]",
                  ['Game Arts', 'Entertainment Software Publishing', 'Kadokawa Shoten'], ['Game Arts']),
}


def release_claim(texts):
    original, remake, comparison, credits = (texts[role] for role in SOURCES)
    requirements = (
        (original, ('for GAMEGEAR\nLUNAR さんぽする学園\n発売日1996年1月12日', 'プレイ人数1人\n対応機種ゲームギア',
                    'この島にある魔法学園に入学することになった、エリーとレナ。', '© 1995 GAME ARTS/STUDIO ALEX')),
        (remake, ('for SEGA SATURN\n魔法学園ルナ (MAGICAL SCHOOL LUNAR！)\n発売日1997年11月20日',
                  'プレイ人数1人\n対応機種セガサターン', '© 1997 角川書店/ESP/GAME ARTS/STUDIO ALEX')),
        (comparison, (ORIGINAL_HEADER, REMAKE_HEADER, ORIGINAL_LINK, 'they’re otherwise almost entirely different games.',
                      'a fairly standard first person battle system', 'and a new battle system.',
                      'what actually happens in those chapters is almost completely different.')),
        (credits, ('Game Gear\nLunar: Sanpo Suru Gakuen (direction, some programming, scenario) (JP Publisher: Game Arts)\n'
                   'Developer: Ehrgeiz; Some Graphics: Ikusabune, Ancient; Sound: Twofive',)),
    )
    if not all(all(text.count(quote) == 1 for quote in quotes) for text, quotes in requirements):
        return None
    return {'originalReleaseDate': '1996-01-12', 'remakeReleaseDate': '1997-11-20',
            'originalCompanyValues': {field: details[2] for field, details in COMPANIES.items()},
            'originalJapaneseTitle': 'LUNAR さんぽする学園', 'remakeJapaneseTitle': '魔法学園ルナ'}


def supporting_proof(game, article, box, hardware, maintained, *, root, digest):
    try:
        original = game['consoleMetadataReview']['originalFields']
        if (game['id'] != GAME_ID or game['name'] != TITLE or article['title'] != TITLE or game['year'] != 1996
                or game['platforms'] != PLATFORMS or original['platforms'] != SOURCE_PLATFORMS
                or box['platforms'] != RAW_HARDWARE or box['released'] != RAW_RELEASE
                or any(box[field] != details[0] for field, details in COMPANIES.items())
                or hardware['sourceConsolePlatforms'] != SOURCE_PLATFORMS or hardware['sourceNonConsolePlatforms']
                or hardware.get('sourceFieldError') or hardware.get('sourceUnknownPlatforms')
                or maintained['value'] != PLATFORMS):
            return None
        proof, = [item for item in maintained['evidence'] if item.get('sourceMethod') == METHOD]
        artifacts = proof['primaryArtifacts']
        if (proof['kind'] != 'original-product-scope-review' or proof['field'] != 'platforms'
                or proof['metadataOnly'] is not True or not proof['basis'] or proof['sourceUrl'] != article['sourceUrl']
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['platformFieldSha256'] != digest(RAW_HARDWARE) or proof['releaseFieldSha256'] != digest(RAW_RELEASE)
                or proof['platforms'] != PLATFORMS or proof['originalSources'] != ORIGINAL_SOURCES
                or proof['excludedReleases'] != [EXCLUDED] or set(artifacts) != set(SOURCES)
                or any(artifacts[role]['format'] != kind for role, (_, kind) in SOURCES.items())):
            return None
        claim = release_claim({role: archived_text(artifacts[role], url, root) for role, (url, _) in SOURCES.items()})
        if claim and claim == proof['releaseClaim']:
            return {**proof, 'effectivePlatforms': PLATFORMS, 'excludedSourcePlatforms': ['Sega Saturn'],
                    'metadataOnlyIdentitySources': [],
                    'definition': 'The issuer’s original cartridge and separate remake cards match the firsthand comparison.'}
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return None
    return None


def company_scope(game, article, field, raw, values, maintained, hardware, *, digest, fingerprint):
    scope = hardware.get('originalProductScopeReview') or {}
    if game['id'] != GAME_ID or field not in COMPANIES or scope.get('sourceMethod') != METHOD or hardware.get('holds') or not maintained:
        return None
    expected_raw, expected_values, retained = COMPANIES[field]
    if raw != expected_raw or values != expected_values or maintained['value'] != ', '.join(retained):
        return None
    proofs = [proof for proof in maintained['evidence'] if proof.get('sourceMethod') == METHOD]
    if len(proofs) != 1:
        return None
    proof = proofs[0]
    excluded = [{'sourceValue': value, 'releaseName': EXCLUDED['name']} for value in expected_values if value not in retained]
    if (proof.get('kind') != 'original-product-company-scope-review' or proof.get('field') != field
            or proof.get('metadataOnly') is not True or proof.get('sourceUrl') != article['sourceUrl']
            or proof.get('sourceRevision') != article['lastRevisionId'] or proof.get('sourceSha256') != article['revisionWikitextSha256']
            or proof.get('fieldSha256') != digest(raw) or proof.get('sourceValues') != values
            or proof.get('retainedValues') != retained or scope['releaseClaim']['originalCompanyValues'][field] != retained
            or proof.get('excludedValues') != excluded or proof.get('originalProductScopeSha256') != fingerprint(scope)):
        return None
    return retained, [proof]
