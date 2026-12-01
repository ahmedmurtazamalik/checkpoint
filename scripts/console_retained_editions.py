"""Reproduce Nintendo's hardware and retained original game edition chain."""

from datetime import date, datetime, timezone
import hashlib
from pathlib import Path


KIND = 'archived-nintendo-retained-edition-chain'
COMPANION_KIND = 'archived-console-companion-release'
TITLE = 'Xenoblade Chronicles'
DIVA = 'Hatsune Miku: Project DIVA'
DIVA_PLATFORMS = ['PSP', 'PlayStation 3']
DIVA_DISPLAY_FIELD = '{{ubl|[[PlayStation Portable]]|[[PlayStation 3]] (Dreamy Theater)}}'
PRODUCT_TITLE = '初音ミク -Project DIVA- ドリーミーシアター 公式サイト'
EDITIONS = ['Nintendo Switch', 'Nintendo Switch 2']
PLATFORMS = ['Wii', 'New Nintendo 3DS', 'Wii U', *EDITIONS]
PAGES = {
    'original': 'https://www.nintendo.com/en-gb/Games/Wii/Xenoblade-Chronicles-284070.html',
    'switch': 'https://www.nintendo.com/en-gb/Games/Nintendo-Switch-games/Xenoblade-Chronicles-Definitive-Edition-1633054.html',
    'switch-2': 'https://www.nintendo.com/en-gb/Games/Nintendo-Switch-2-Edition/Xenoblade-Chronicles-Definitive-Edition-Nintendo-Switch-2-Edition-3116045.html',
    'relationship': 'https://www.nintendo.com/jp/switch/aubqa/index.html',
}
DIVA_PAGES = {'launch': 'https://info.miku.sega.jp/278', 'product': 'https://miku.sega.jp/dt/',
              'purchase': 'https://miku.sega.jp/dt/buy_2.html'}
SCHEDULED_TITLE = 'Hyrule Warriors: Age of Calamity'
SCHEDULED_EDITION = SCHEDULED_TITLE + ' – Definitive Edition'
SCHEDULED_PAGES = {
    'original': 'https://www.nintendo.com/en-gb/Games/Nintendo-Switch-games/Hyrule-Warriors-Age-of-Calamity-1838129.html',
    'scheduled': 'https://www.nintendo.com/us/store/products/hyrule-warriors-age-of-calamity-definitive-edition-switch-2/',
}


def required(game):
    name, platforms = game.get('name'), game.get('platforms', [])
    return ((name == TITLE and set(EDITIONS) <= set(platforms)) or (name == DIVA and 'PlayStation 3' in platforms))


def release_cards(pages):
    first = pages['original']
    updated = pages['switch']
    upgrade = pages['switch-2']
    relationship = pages['relationship']
    definitive = TITLE + ': Definitive Edition'
    successor = definitive + ' – Nintendo Switch 2 Edition'
    return (
        first['headings'][:2] == [TITLE, TITLE + ' 3D']
        and 'Wii download version (Wii U)\nSystem\nWii U\nRelease date\n05/08/2015' in first['text']
        and 'Xenoblade Chronicles 3D is available now, only for New Nintendo 3DS and New Nintendo 3DS XL.' in first['text']
        and updated['headings'][:1] == [definitive]
        and 'System: Nintendo Switch Release date: 29/05/2020' in updated['text']
        and 'Future Connected is a newly included story chapter' in updated['text']
        and upgrade['headings'][:1] == [successor]
        and 'System: Nintendo Switch 2 Release date: 09/06/2026' in upgrade['text']
        and 'Nintendo Switch game: ' + definitive in upgrade['text'].splitlines()
        and 'you can play the Nintendo Switch version of the game, without any of the additional features exclusive to the Nintendo Switch 2 Edition.' in upgrade['text']
        and relationship['title'] == 'Xenoblade Definitive Edition（ゼノブレイド ディフィニティブ・エディション） | Nintendo Switch | 任天堂'
        and '2010年に発売されたWiiソフト「ゼノブレイド」に追加要素が加わったリマスター版です。' in relationship['text']
    )


def companion_cards(pages):
    launch, product, purchase = (pages[role] for role in ('launch', 'product', 'purchase'))
    return (launch['headings'][:1] == ['本日開幕！「ドリーミーシアター」配信開始！']
            and '2010/6/24(木)' in launch['text']
            and '『初音ミク -Project DIVA- ドリーミーシアター』配信開始です！' in launch['text']
            and 'PSP版『初音ミク -Project DIVA-』とPSP本体' in launch['text']
            and product['title'] == purchase['title'] == PRODUCT_TITLE
            and '『初音ミク -Project DIVA-』が、\nPlayStation®3の美しい画面でプレイ可能になる！' in product['text']
            and 'ドリーミーシアター本体（PlayStation®3用ソフトウェア）' in purchase['text']
            and '接続アプリは、PlayStation®3とPSP®を接続する際の認証に使用します。' in purchase['text'])


def archived_product_cards(artifacts, *, root, urls, minimum, extract, digest):
    if set(artifacts) != set(urls):
        return None
    archive = Path('.cache/console-expansion-3/supplemental/raw')
    pages = {}
    try:
        for role, url in urls.items():
            artifact = artifacts[role]
            filename = digest(url)[:24] + '-' + artifact['rawSha256'][:12] + '.html'
            path = (root / archive / filename).resolve()
            acquired = datetime.fromisoformat(artifact['fetchedAt']).date()
            if (artifact['sourceUrl'] != url or artifact['finalUrl'] != url
                    or artifact['rawFile'] != (archive / filename).as_posix()
                    or not path.is_relative_to((root / archive).resolve())
                    or not minimum <= acquired <= datetime.now(timezone.utc).date()
                    or artifact['extractionVersion'] != 'visible-html-v2'):
                return None
            raw = path.read_bytes()
            extracted = extract(raw)
            if (hashlib.sha256(raw).hexdigest() != artifact['rawSha256'] or digest(extracted['text']) != artifact['textSha256']
                    or extracted['title'] != artifact['title']):
                return None
            pages[role] = {**extracted, 'raw': raw}
        return pages
    except (KeyError, TypeError, ValueError, AttributeError, OSError):
        return None


def scheduled_edition_is_separate(game, box, scope, cutoff, *, root, extract, digest):
    """Verify the displayed original and the separate, unreleased edition."""
    if (game.get('id') != 'wikidata-Q98969837' or game.get('name') != SCHEDULED_TITLE
            or game.get('year') != 2020 or game.get('platforms') != ['Nintendo Switch']
            or box.get('title') != SCHEDULED_TITLE or scope.get('sourceMethod') != 'nintendo-scheduled-edition-v1'
            or scope.get('excludedSourcePlatforms') != ['Nintendo Switch 2']):
        return False
    release = box.get('released', '')
    expected = ("'''Nintendo Switch'''{{vgrelease|WW|November 20, 2020}}"
                "'''Nintendo Switch 2'''{{Efn|Released for the [[Nintendo Switch 2]] as ''"
                + SCHEDULED_EDITION + "''.}}{{vgrelease|WW|February 25, 2027}}")
    if release != expected or cutoff >= date(2027, 2, 25):
        return False
    releases = scope.get('excludedReleases', [])
    if len(releases) != 1 or any(releases[0].get(key) != value for key, value in {
            'name': SCHEDULED_EDITION, 'platforms': ['Nintendo Switch 2'],
            'releaseDate': '2027-02-25', 'sourceUrl': SCHEDULED_PAGES['scheduled'],
            'relationship': 'separate-remaster'}.items()):
        return False
    pages = archived_product_cards(scope.get('primaryArtifacts', {}), root=root, urls=SCHEDULED_PAGES,
                                  minimum=date(2026, 11, 1), extract=extract, digest=digest)
    if not pages:
        return False
    original, scheduled = pages['original'], pages['scheduled']
    return (original['headings'][:1] == [SCHEDULED_TITLE]
            and 'System: Nintendo Switch Release date: 20/11/2020' in original['text']
            and scheduled['headings'][:1] == [SCHEDULED_EDITION]
            and 'System\nNintendo Switch 2' in scheduled['text']
            and 'Release date\nFebruary 25, 2027' in scheduled['text']
            and ('A separate product, the ' + SCHEDULED_TITLE
                 + ' game, is also available for Nintendo Switch and is playable on Nintendo Switch 2.') in scheduled['text'])


def supporting_proof(game, data, box, maintained, *, root, extract, digest):
    if not required(game) or not maintained or box.get('title') != game.get('name'):
        return None
    companion = game['name'] == DIVA
    if companion:
        if box.get('platforms') != DIVA_DISPLAY_FIELD or game.get('year') != 2009:
            return None
        platforms, editions, urls = DIVA_PLATFORMS, ['PlayStation 3'], DIVA_PAGES
        kind, minimum, linked_url, validate = COMPANION_KIND, date(2010, 6, 24), urls['product'], companion_cards
    else:
        if game.get('year') != 2010:
            return None
        platforms, editions, urls = PLATFORMS, EDITIONS, PAGES
        kind, minimum, linked_url, validate = KIND, date(2026, 6, 9), urls['relationship'], release_cards
    if maintained['value'] != platforms or game.get('platforms') != platforms:
        return None
    proofs = [item for item in maintained['evidence'] if item.get('kind') == kind]
    if len(proofs) != 1:
        return None
    proof = proofs[0]
    try:
        if (proof.get('field') != 'platforms' or proof.get('metadataOnly') is not True or not proof.get('basis')
                or proof.get('platforms') != editions or proof.get('sourceUrl') != linked_url
                or proof.get('sourceRevision') != data['lastRevisionId']
                or proof.get('sourceSha256') != data['revisionWikitextSha256']
                or proof.get('platformFieldSha256') != digest(box['platforms'])
                or proof.get('releaseFieldSha256') != digest(box['released'])):
            return None
        pages = archived_product_cards(proof['primaryArtifacts'], root=root, urls=urls, minimum=minimum,
                                      extract=extract, digest=digest)
        return proof if pages and validate(pages) else None
    except (KeyError, TypeError, ValueError, AttributeError, OSError):
        return None
