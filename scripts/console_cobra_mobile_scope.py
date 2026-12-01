"""Verify Hudson's mobile release of the original Cobra II adventure."""

from datetime import date, datetime

from console_coverage import classify_game


GAME_ID = 'wikidata-Q3522798'
TITLE = 'The Space Adventure'
MOBILE_TITLE = 'COBRA'
KIND = 'exact-released-cobra-ii-mobile-port-v1'
PROOF_KIND = 'archived-hudson-cobra-ii-mobile-release-v1'
LAUNCH_DATE = '2008-05-12'
OBSERVED_BY = '2008-11-05'
PLATFORMS = ['TurboGrafx-CD', 'Sega CD']
PRIMARY_CARD = ('https://web.archive.org/web/20081105102944id_/'
                'http://www.hudson.co.jp:80/mobile/imode/iapp/pce/cobura.html')
SOURCES = {
    'original': ('https://web.archive.org/web/20040610231613id_/'
                 'http://www.hudson.co.jp/gamenavi/gamedb/index.cgi?f=Cobra2&mode=info'),
    'launch': ('https://web.archive.org/web/20080512224505id_/'
               'http://www.hudson.co.jp:80/mobile/imode/iapp/'),
    'product': PRIMARY_CARD,
    'dispatch': 'https://web.archive.org/web/20080517000648id_/https://www.famitsu.com/k_tai/news/1215090_1350.html',
    'rights': 'https://ag-rights.com/buichi_work.html',
}
FROZEN_PLATFORMS = '[[PC Engine CD]], [[Sega CD]]'
FROZEN_RELEASE = ("'''PC Engine CD''' {{vgrelease|JP|June 7, 1991}} "
                  "'''Sega CD''' {{vgrelease|NA|1995|EU|July 1995}}")
TITLE_RELATION = 'PCエンジンの名作「コブラII〜伝説の男〜」が装いも新たにアプリで登場！！'
CORE_GAMEPLAY = ('「ＣＯＢＲＡ」は、コマンド選択型のアドベンチャーゲームです。\n'
                 '随所に挿入されるコマンドを選択して、ストーリーを展開していきます。')
CORE_STORY = ('左腕にサイコガンを持つ海賊コブラ。\nコブラの前に現れたイレズミの美女・ジェーン。\n'
              'イレズミの謎と、隠された財宝を巡り、新たな冒険が始まる！')
RELEASE_BASIS = (
    'Hudson launched the exact PC Engine Cobra II adventure as COBRA for Japanese i-mode phones on May 12, 2008. '
    'Contemporaneous Famitsu documents the first two chapters available that day and seven announced weekly additions. '
    'Hudson’s exact product page remained published on November 5, after the planned rollout, and presents the retained '
    'Jane and treasure adventure and original command-selection gameplay as the mobile product. The port updates graphics '
    'and removes game-over outcomes. A-GIRL, the original rights holder, independently records this exact mobile release.'
)


def verify_core(original, launch, product, dispatch, rights):
    return (
        'タイトル\nコブラＩＩ 伝説の男\n発売日\n1991,06,07\n価格\n6,500円\n対応機種\nPCエンジンCDROM2' in original
        and 'アドベンチャーゲーム「COBRA」' in launch
        and '装いも新たにアプリで登場！！寺沢武一の代表作が、今ここに蘇る！[2008/05/12]' in launch
        and 'PCエンジンの名作「コブラII〜伝説の男〜」' in launch
        and TITLE_RELATION in product and CORE_STORY in product and CORE_GAMEPLAY in product
        and 'なお、ゲームオーバー（バッドエンド）に当たるものはありません。' in product
        and '©BUICHI TERASAWA\nA-GIRL RIGHTS\n©HUDSON SOFT' in product
        and 'コマンド選択型のアドベンチャーというゲームシステムはそのままに' in dispatch
        and 'ケータイ向けに移植した新作アプリ『COBRA（コブラ）』が、2008年5月12日より追加された。' in dispatch
        and '現時点では第2章までを配信中。今後は7週間連続で1章ずつ最新章を配信する予定' in dispatch
        and '第1章はお試し版として、誰でも無料でプレイすることが可能' in dispatch
        # The original page declares Shift-JIS but uses the Windows extension
        # for the Roman numeral in this row.
        and '携帯ゲームサイト「着☆あぷ♪ボンバーマン」にて「コブラ�U〜伝説の男」配信開始：ハドソン' in rights
    )


def verify_release(game, quality, entry, root):
    from console_metadata_quality import DEFAULT_CACHES, source_record
    from console_reclassified_profiles import archived_text, sha

    artifacts = entry['releaseSources']
    if (set(artifacts) != set(SOURCES) or entry.get('releaseDate') != LAUNCH_DATE
            or entry.get('availableBy') != OBSERVED_BY
            or any(record['format'] != 'html' or datetime.fromisoformat(record['acquiredAt']).date() < date(2008, 11, 5)
                   for record in artifacts.values())):
        return False
    texts = {role: archived_text(artifacts[role], url, root) for role, url in SOURCES.items()}
    if not verify_core(**texts):
        return False
    article, box, failures = source_record(game, DEFAULT_CACHES)
    identity = quality['sourceIdentity']
    if (failures or not article or not box or article['sourceUrl'] != identity['sourceUrl']
            or article['lastRevisionId'] != identity['sourceRevision']
            or article['revisionWikitextSha256'] != identity['revisionWikitextSha256']
            or article['qualityProductSelection'] != 'exact-product-title' or box['title'] != TITLE
            or game['name'] != TITLE or game['year'] != 1991 or game['platforms'] != PLATFORMS
            or box['platforms'] != FROZEN_PLATFORMS or box['released'] != FROZEN_RELEASE
            or entry['platformFieldSha256'] != sha(FROZEN_PLATFORMS)
            or entry['releaseFieldSha256'] != sha(FROZEN_RELEASE)):
        return False
    related, = game['consoleExclusivityReview']['relatedReleases']
    return (classify_game(game)['status'] == 'reviewed-non-console-exclusive'
            and related['name'] == MOBILE_TITLE and related['platforms'] == ['mobile phone']
            and related['releaseDate'] == LAUNCH_DATE and related['sourceUrl'] == PRIMARY_CARD
            and related['released'] is True and related['playableCoreGame'] is True
            and related['basis'] == RELEASE_BASIS)
