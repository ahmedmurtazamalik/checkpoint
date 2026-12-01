"""Replay the original 3DO case and manual's explicit company roles."""

from datetime import datetime, timezone

from console_reclassified_profiles import ARCHIVE, sha


GAME_ID = 'wikidata-Q55612624'
TITLE = 'Kurokishi no Kamen'
STUDIO = 'Humming Bird Soft'
KIND = 'archived-kurokishi-retail-company-roles-v1'
PACKAGE = 'https://i.ebayimg.com/images/g/IgYAAOSwVtNnnHFH/s-l1600.webp'
SPINE = 'https://i.ebayimg.com/images/g/pGEAAOSw~~hnnHFP/s-l1600.webp'
TITLE_PHOTO_HASH = 'a6b8397a7609649c458b99ebd5c81ddf62e189a9594cd294ca30aa0b543b14d9'
ROLE_PHOTO_HASH = '2c4dd49432d494242c53f0db519a05c5c72e609f7b70bc3846c03721dfa792c2'
ARTIFACTS = {'matchingSpine': (SPINE, TITLE_PHOTO_HASH), 'packageAndManualBacks': (PACKAGE, ROLE_PHOTO_HASH)}
RAW_FIELDS = {'developer': '[[Group SNE]]<br>[[HummingBirdSoft]]',
              'publisher': '[[Matsushita Electric Industrial]]'}
RELEASE_PARAGRAPH = '企画・開発・発売元 株式会社M・A・C ハミングバードソフト'
ORIGINAL_ROLES = {'productCode': 'FZ-SJ0501', 'title': '黒き死の仮面', 'hardware': '3DO',
                  'planningDevelopmentAndPublishing': RELEASE_PARAGRAPH,
                  'distribution': '販売元 松下電器産業株式会社 インタラクティブ メディア事業部',
                  'creatorCopyright': '©1994 M・A・C Inc. H.Yasuda/Group SNE'}


def verified_photo(root, artifact, url, fingerprint):
    relative = ARCHIVE / (sha(url)[:24] + '-' + fingerprint[:12] + '.webp')
    path = (root / relative).resolve()
    observed = datetime.fromisoformat(artifact['fetchedAt']).date()
    if (artifact['sourceUrl'] != url or artifact['rawFile'] != relative.as_posix() or artifact['rawSha256'] != fingerprint
            or not path.is_relative_to((root / ARCHIVE).resolve()) or observed > datetime.now(timezone.utc).date()):
        return False
    data = path.read_bytes()
    return data.startswith(b'RIFF') and data[8:12] == b'WEBP' and sha(data) == fingerprint


def company_scope(game, article, field, raw, maintained, root):
    try:
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['year'] != 1994 or game['platforms'] != ['3DO']
                or field not in RAW_FIELDS or raw != RAW_FIELDS[field]
                or game[field] != STUDIO or maintained['value'] != STUDIO):
            return None
        proof, = (item for item in maintained['evidence'] if item.get('kind') == KIND)
        if (proof['field'] != field or proof['companies'] != [STUDIO] or proof['metadataOnly'] is not True
                or proof['sourceUrl'] != PACKAGE or proof['sourceRevision'] != 'FZ-SJ0501 case and booklet'
                or proof['sourceSha256'] != ROLE_PHOTO_HASH or proof['fieldSha256'] != sha(raw)
                or proof['excerpt'] != RELEASE_PARAGRAPH or proof['visualInspection'] != ORIGINAL_ROLES
                or proof['selectedSourceUrl'] != article['sourceUrl']
                or proof['selectedSourceRevision'] != article['lastRevisionId']
                or proof['selectedSourceSha256'] != article['revisionWikitextSha256']):
            return None
        photos = proof['creditDocuments']
        if set(photos) != set(ARTIFACTS) or not all(
                verified_photo(root, photos[role], url, fingerprint) for role, (url, fingerprint) in ARTIFACTS.items()):
            return None
        return [STUDIO], [proof]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
