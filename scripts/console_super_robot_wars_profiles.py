"""Replay the original Super Robot Wars releases and their Game Archives editions."""
from datetime import date
from unicodedata import normalize

from console_reclassified_profiles import archived_text, sha


LINEUP = 'https://www.suparobo.jp/srw_lineup'
ALPHA = 'wikidata-Q3977603'
THIRD = 'wikidata-Q4636978'
FOURTH = 'wikidata-Q4415665'
THIRD_MANUAL = ('https://www.gamingalexandria.com/highquality/sfc/Dai-3-Ji%20Super%20Robot%20Taisen/'
                'Dai-3-Ji%20Super%20Robot%20Taisen%20-%20Manual.pdf')
THIRD_PS_GUIDE = ('https://daisanhinanjo.nobody.jp/%E7%AC%AC%E4%B8%89%E9%81%BF%E9%9B%A3%E6%89%80.jp/'
                  'suparobo/srw3_text003.html')
THIRD_PS_COMPARISON = THIRD_PS_GUIDE.replace('text003', 'text002')
THIRD_PS_HEADER = '第三避難所 PS版第3次スーパーロボット大戦 戦略'
ALPHA_GUIDE = 'https://gamefaqs.gamespot.com/ps/577805-super-robot-taisen-alpha/faqs/7776'
FOURTH_GUIDE = 'https://www.super-famicom.jp/data/ta/ta_0032.html'
FOURTH_OBJECTIVE = 'https://gcgx.games/srw4/scenario/1B.htm'
ALPHA_GUIDE_HEADER = 'Super Robot Taisen Alpha - Guide and Walkthrough - PlayStation - By Cyath - GameFAQs'

PROFILES = {
    ALPHA: {
        'name': 'Super Robot Wars Alpha', 'localized': 'スーパーロボット大戦α',
        'originalPlatforms': ['PlayStation', 'Dreamcast'],
        'dates': {'PlayStation': '2000-05-25', 'Dreamcast': '2001-08-30',
                  'PlayStation 3': '2011-12-21', 'PSP': '2011-12-21', 'PS Vita': '2012-08-28'},
        'lineup': [('スーパーロボット大戦α', 'PlayStation', '2000年5月25日'),
                   ('スーパーロボット大戦α for Dreamcast', 'ドリームキャスト', '2001年8月30日')],
        'documents': {
            'archive': ('https://blog.spalog.jp/?p=5991', 'もちろんPSPで持ち出してのプレイも可能です！'),
            'ps3': ('https://www.4gamer.net/games/000/G000000/20111221016/', 'トップ>PS3/PSP>シミュレーション'),
            'vita': ('https://www.famitsu.com/game/title/65366/reviews', 'スーパーロボット大戦α\nPS Vita'),
            'port': ('https://game.watch.impress.co.jp/docs/20010926/sr.htm',
                     'DC版は先に発売されたプレイステーション版「α」の戦闘シーンを3Dに'),
            'developer': ('https://raido.moe/staff/ps1/ps1_super_robot_taisen_alpha.html', '株式会社バンプレソフト ソフト開発部'),
            'publisher': ('https://raido.moe/staff/dc/dc_super_robot_taisen_alpha.html', '制作・販売\n株式会社バンプレスト'),
            'mode': ('https://psxdatacenter.com/games/SLPS-02528.html', 'Number Of Players\n1 Player'),
        },
        'developer': 'Banpresoft', 'playSources': {ALPHA_GUIDE: 'supplemental-published-review'},
    },
    THIRD: {
        'name': '3rd Super Robot Wars', 'localized': '第3次スーパーロボット大戦',
        'originalPlatforms': ['SNES', 'PlayStation'],
        'dates': {'SNES': '1993-07-23', 'PlayStation': '1999-12-22',
                  'PlayStation 3': '2011-01-26', 'PSP': '2011-01-26', 'PS Vita': '2012-08-28'},
        'lineup': [('第3次スーパーロボット大戦', 'スーパーファミコン', '1993年7月23日'),
                   ('第3次スーパーロボット大戦', 'PlayStation', '1999年12月22日')],
        'documents': {
            'archive': ('https://blog.spalog.jp/?p=5931', 'PSPでも（PS3でも）プレイできるので、'),
            'vita': ('https://www.famitsu.com/game/title/65510/reviews', '第3次スーパーロボット大戦\nPS Vita'),
            'port': ('https://psxdatacenter.com/games/SLPS-02530.html', 'Another version was released in 1993 models'),
            'comparison': (THIRD_PS_COMPARISON, 'シュウに関しての条件に変更はない。'),
            'developer': ('https://www.vgmpf.com/Wiki/index.php/Dai-3-Ji_Super_Robot_Taisen_%28SFC%29', 'Winky Soft Co., Ltd.'),
            'publisher': ('https://psxdatacenter.com/games/SLPS-02530.html', 'Banpresto'),
            'mode': ('https://psxdatacenter.com/games/SLPS-02530.html', 'Number Of Players\n1 Player'),
        },
        'developer': 'Winky Soft',
        'playSources': {THIRD_MANUAL: 'supplemental-official-manual', THIRD_PS_GUIDE: 'supplemental-published-review'},
    },
    FOURTH: {
        'name': '4th Super Robot Wars', 'localized': '第4次スーパーロボット大戦',
        'originalPlatforms': ['SNES', 'PlayStation', 'Sega Saturn'],
        'dates': {'SNES': '1995-03-17', 'PlayStation': '1996-01-26',
                  'PlayStation 3': '2011-07-06', 'PSP': '2011-07-06', 'PS Vita': '2012-08-28'},
        'lineup': [('第4次スーパーロボット大戦', 'スーパーファミコン', '1995年3月17日'),
                   ('第4次スーパーロボット大戦S', 'PlayStation', '1996年1月26日')],
        'documents': {
            'archive': ('https://blog.spalog.jp/?p=5969', 'PSPでもプレイできますので、'),
            'ps3': ('https://www.inside-games.jp/article/2011/07/07/50171.html?from=image-page-title',
                    'プレイステーション3及びプレイステーション・ポータブル内「ゲームアーカイブス」'),
            'port': ('https://www.inside-games.jp/article/2011/07/07/50171.html?from=image-page-title',
                     'スーパーファミコンで発売された『第4次スーパーロボット大戦』をベースに'),
            'vita': ('https://www.famitsu.com/game/title/65372/page/1', '第4次スーパーロボット大戦S\nPS Vita'),
            'developer': ('https://raido.moe/staff/ps1/ps1_dai4ji_super_robot_taisen_s.html', '制作\n（株）ウィンキーソフト'),
            'publisher': ('https://raido.moe/staff/ps1/ps1_dai4ji_super_robot_taisen_s.html', '企画・発売\n（株）バンプレスト'),
            'mode': ('https://psxdatacenter.com/games/SLPS-00196.html', 'Number Of Players\n1 Player'),
            'exclusion': ('https://dengekionline.com/articles/109826/', '話をかなり作りかえなければならない'),
        },
        'developer': 'Winky Soft',
        'playSources': {FOURTH_GUIDE: 'supplemental-published-review', FOURTH_OBJECTIVE: 'supplemental-published-review'},
    },
}


def title_alias(canonical, observed, url, text):
    aliases = {
        ALPHA_GUIDE: (ALPHA, 'Super Robot Taisen Alpha', 'Your mission objective here is simply to protect the White Base for 7 turns'),
        THIRD_MANUAL: (THIRD, '第 3 次 スー パー ロボ ッ ト 大 戦', 'ク エ ス ト'),
        THIRD_PS_GUIDE: (THIRD, '第3次スーパーロボット大戦', 'シナリオマップでは、一度に出撃できるユニットの数が制限されている。'),
        FOURTH_GUIDE: (FOURTH, '第4次スーパーロボット大戦', '1995年3月17日発売'),
        FOURTH_OBJECTIVE: (FOURTH, '第4次スーパーロボット大戦', 'アーガマをコロニーに隣接させる'),
    }
    if url not in aliases:
        return False
    identity, expected, marker = aliases[url]
    compact = lambda value: ''.join(normalize('NFKC', value).split())
    return (canonical == PROFILES[identity]['name'] and compact(observed) == compact(expected)
            and (url == ALPHA_GUIDE or compact(observed) in compact(text)) and compact(marker) in compact(text))


def hardware_quote(quote, platform, title, url):
    if url == ALPHA_GUIDE:
        return platform == 'PlayStation' and title == 'Super Robot Taisen Alpha' and quote == ALPHA_GUIDE_HEADER
    if url == THIRD_PS_GUIDE:
        return platform == 'PlayStation' and title == '第3次スーパーロボット大戦' and quote == THIRD_PS_HEADER
    return (platform == 'SNES' and (
        (url == THIRD_MANUAL and title == '第 3 次 スー パー ロボ ッ ト 大 戦'
         and quote == 'スー パー ファ ァ ミ コン 用 カセ')
        or (title == '第4次スーパーロボット大戦' and (
            (url == FOURTH_GUIDE and quote == '□■ top > SFC DATA > た □■')
            or (url == FOURTH_OBJECTIVE and quote == 'ＰＳ版のＳＦＣ版との違い')))))


def hardware_in_header(url, quote, header):
    return quote == header and (url, header) in {(ALPHA_GUIDE, ALPHA_GUIDE_HEADER), (THIRD_PS_GUIDE, THIRD_PS_HEADER)}


def source_documents(game, applied, root, kind):
    identity = game['id']
    profile = PROFILES[identity]
    platforms = list(profile['dates'])
    if (game.get('name') != profile['name'] or game.get('year') != int(next(iter(profile['dates'].values()))[:4])
            or game.get('externalIds', {}).get('wikidata') != identity.removeprefix('wikidata-')
            or game.get('platforms') != platforms or not applied or applied.get('value') != platforms
            or (game.get('consoleMetadataReview') or {}).get('originalFields', {}).get('platforms') != profile['originalPlatforms']):
        raise ValueError('Original Super Robot Wars product or platform partition changed')
    receipt, = [item for item in applied['evidence'] if item.get('kind') == kind]
    urls = {'lineup': LINEUP, **{role: source[0] for role, source in profile['documents'].items()}}
    if (receipt.get('metadataOnly') is not True or receipt.get('productId') != identity
            or receipt.get('sourceUrl') != LINEUP or receipt.get('platforms') != platforms
            or receipt.get('sourceDescriptionSha256') != sha(game.get('description') or '')
            or set(receipt['artifacts']) != set(urls)):
        raise ValueError('Super Robot Wars release receipt changed')
    return receipt, {role: archived_text(receipt['artifacts'][role], url, root) for role, url in urls.items()}


def metadata(receipt, texts, cutoff, kind, digest):
    profile = PROFILES[receipt['productId']]
    dates = profile['dates']
    roster = ['\n'.join([title, 'プラットフォーム', device, '発売日/サービス開始日', day,
                        'ジャンル', 'シミュレーションRPG']) for title, device, day in profile['lineup']]
    if (any(quote not in texts['lineup'] for quote in roster)
            or any(quote not in texts[role] for role, (_, quote) in profile['documents'].items())
            or '発売日2012年8月28日' not in texts['vita']
            or cutoff < date.fromisoformat(dates['PS Vita'])):
        raise ValueError('Exact original release, mode or original credits could not be replayed')

    def fact(role, quote, basis):
        artifact = receipt['artifacts'][role]
        return {'kind': kind, 'sourceUrl': artifact['url'], 'sourceSha256': artifact['rawSha256'],
                'section': role, 'sectionSha256': artifact['textSha256'], 'excerpt': quote, 'basis': basis,
                'sourceLicense': 'Original published source. No reuse license is inferred.'}

    claims = {role: fact(role, quote, basis) for role, quote, basis in [
        ('lineup', roster[0], 'The current issuer lists the original named game, launch date, hardware and genre.'),
        *((role, quote, 'Exact original or reissued product evidence.') for role, (_, quote) in profile['documents'].items()),
    ]}
    identity = {'sourceType': kind, 'wikidata': receipt['productId'].removeprefix('wikidata-'),
                'canonicalTitle': profile['name'], 'publishedTitle': profile['localized'], 'sourceUrl': LINEUP,
                'sourceArtifactSha256': receipt['artifacts']['lineup']['rawSha256'],
                'sourceArtifactsSha256': digest(receipt['artifacts'])}
    hardware = {'status': 'archived-primary-product-platforms', 'effectivePlatforms': list(dates),
                'releaseDates': dates, 'holds': [], 'reviewEntrySha256': receipt['reviewEntrySha256'],
                'evidence': [claims['lineup'], fact('lineup', roster[1], 'The publisher lists the second original campaign edition.'),
                             *(claims[role] for role in ('archive', 'ps3', 'vita', 'port', 'comparison') if role in claims)]}
    if 'exclusion' in claims:
        hardware['excludedReleases'] = [{'name': 'Super Robot Wars F and F Final', 'platforms': ['Sega Saturn'],
                                          'relationship': 'separate-adaptation', 'evidence': [claims['exclusion']]}]
    fields = {field: {'values': [value], 'status': 'established', 'evidence': [claims[role]]}
              for field, value, role in [('developer', profile['developer'], 'developer'), ('publisher', 'Banpresto', 'publisher'),
                                         ('franchise', 'Super Robot Wars', 'lineup'), ('genre', 'Tactical RPG', 'lineup')]}
    return identity, hardware, fields, [{**claims['mode'], 'tag': 'Singleplayer'}]


def review_context(game, hardware, fields):
    profile = PROFILES[game['id']]
    dates = ', '.join(f'{platform} {day}' for platform, day in profile['dates'].items())
    roles = ', '.join(f"{field} {', '.join(fields[field]['values'])}" for field in ('developer', 'publisher', 'franchise'))
    notes = {
        ALPHA: 'Dreamcast retains the original campaign with rebuilt battle presentation, added units and a new ending route.',
        THIRD: 'The later standalone PlayStation edition and PSN distribution retain the original scenario campaign. The PlayStation version reworks its presentation and mechanics.',
        FOURTH: 'The PlayStation S edition retains the Super Famicom campaign and adds scenarios and voices. The named Saturn F products contain a separate substantially rewritten campaign.',
    }
    summary = f"Exact reviewed release evidence for {profile['name']}. {roles}. Released local products: {dates}. {notes[game['id']]}"
    evidence = hardware['evidence'] + [item for field in fields.values() for item in field['evidence']]
    sources = [{'url': LINEUP, 'field': 'Archived original product metadata', 'kind': 'prior-primary-release-review',
                'text': summary, 'metadataOnly': True}]
    for index, item in enumerate(evidence, start=1):
        sources.append({'url': item['sourceUrl'], 'field': f'Exact release evidence {index}',
                        'kind': 'prior-primary-release-review', 'text': item['excerpt'], 'metadataOnly': True})
    return sources
