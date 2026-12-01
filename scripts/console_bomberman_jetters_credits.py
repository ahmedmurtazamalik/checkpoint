"""Check Hudson's console development credit separately from the GBA game."""

from console_reclassified_profiles import archived_text, sha


GAME_ID = 'wikidata-Q4940645'
TITLE = 'Bomberman Jetters'
KIND = 'archived-bomberman-jetters-console-developer-v1'
PLATFORMS = ['PlayStation 2', 'GameCube']
RAW = '[[Hudson Soft]]<br />AI (GBA)'
SOURCE_VALUES = ['Hudson Soft', 'AI (GBA)']
DEVELOPER = 'Hudson Soft'
HANDHELD = 'Bomberman Jetters: The Legendary Bomberman'
SOURCES = {
    'hudsonConsoleAnnouncement': ('https://web.archive.org/web/20041212085729id_/'
                                  'http://www.hudson.co.jp/corp/news/bombjetters.html'),
    'nintendoReleasedRoster': 'https://www.nintendo.co.jp/ngc/before/2002.html',
    'majescoShippedRelease': 'https://www.nintendoworldreport.com/pr/9396/majesco-ships-bomberman-jetters-for-gamecube',
    'hudsonHandheldAnnouncement': 'https://game.watch.impress.co.jp/docs/20021004/hudson.htm',
    'playstationStaff': 'https://raido.moe/staff/ps2/ps2_bomberman_jetters.html',
}


def predecessor_nonlinear(game, evidence, text):
    """The frozen progression comparison attributes this phrase to Generation."""
    if (game.get('id') != GAME_ID or evidence.get('tag') != 'Nonlinear'
            or evidence.get('basis') != 'affirmative-explicit-phrase:nonlinear'
            or evidence.get('section') != 'Normal Mode' or evidence.get('sectionSha256') != sha(text)):
        return False
    sentence = ('While Generation featured non-linear progression, allowing players to attempt stages in any order, '
                'Jetters features sequential stage progression.')
    start = text.find(sentence)
    phrase = 'non-linear progression'
    return (start >= 0 and evidence.get('excerpt') == phrase and evidence.get('matchStart') == start + sentence.index(phrase)
            and evidence.get('matchEnd') == start + sentence.index(phrase) + len(phrase))


def developer_claim(texts):
    hudson, nintendo, majesco, handheld, staff = (texts[role] for role in SOURCES)
    if not all((
            '2002年11月29日\nボンバーマンジェッターズ' in hudson,
            '発売日：2002年12月19日(木)' in hudson,
            '対応機種：プレイステーション２（PS2）用\nニンテンドーゲームキューブ（GC）用\n（2作同時発売）' in hudson,
            '好評発売中のゲームボーイアドバンス（GBA）用「ボンバーマンジェッターズ 伝説のボンバーマン」では、アニメ作品の第1話と第2話のインターバルを補完する' in hudson,
            'プレイヤーは、アニメの主人公と同じ、"見習い"ボンバーマン「シロボン」を操作して' in hudson,
            '\n2002.12.19\nボンバーマン ジェッターズ\nハドソン\n' in nintendo,
            'Majesco Ships Bomberman Jetters for GameCube' in majesco,
            'Majesco Sales Inc., the sole operating subsidiary of ConnectivCorp, today announced that Bomberman Jetters has shipped' in majesco,
            'Developed by Hudson Soft, Bomberman Jetters features' in majesco,
            'GBA「ボンバーマンジェッターズ 伝説のボンバーマン」を10月24日に発売' in handheld,
            'プレーヤーは“伝説のボンバーマン”マイティとなり' in handheld,
            staff.startswith('Bomberman Jetters\nボンバーマンジェッターズ\n2002.12.19 Hudson Soft'),
            'せいさく\nかぶしきがいしゃハドソン\nCredits from the Japan PS2 release.' in staff,
    )):
        return None
    return {'consoleRelease': {'name': TITLE, 'platforms': PLATFORMS, 'date': '2002-12-19', 'developer': DEVELOPER},
            'qualifiedSeparateRelease': {'name': HANDHELD, 'platform': 'Game Boy Advance', 'date': '2002-10-24',
                                         'sourceQualifier': 'AI (GBA)'}}


def developer_scope(game, article, field, raw, values, maintained, *, root):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 2002
            or game.get('platforms') != PLATFORMS or field != 'developer' or raw != RAW or values != SOURCE_VALUES
            or not maintained or maintained.get('value') != DEVELOPER):
        return None
    try:
        proof, = [item for item in maintained['evidence'] if item.get('kind') == KIND]
        documents = proof['sourceDocuments']
        if (proof['field'] != field or proof['metadataOnly'] is not True or not proof['basis']
                or proof['sourceUrl'] != SOURCES['majescoShippedRelease']
                or proof['sourceRevision'] != article['lastRevisionId'] or proof['sourceSha256'] != article['revisionWikitextSha256']
                or proof['fieldSha256'] != sha(RAW) or proof['sourceValues'] != SOURCE_VALUES
                or proof['companies'] != [DEVELOPER] or set(documents) != set(SOURCES)
                or any(item['format'] != 'html' for item in documents.values())):
            return None
        claim = developer_claim({role: archived_text(documents[role], url, root) for role, url in SOURCES.items()})
        if claim and claim == proof['releaseClaim']:
            return [DEVELOPER], [proof]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None
    return None
