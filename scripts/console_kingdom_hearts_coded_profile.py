"""Reproduce the original i-mode Kingdom Hearts Coded profile from archived sources."""
GAME_ID = 'wikidata-Q1083444'
TITLE = 'Kingdom Hearts Coded'
KIND = 'archived-original-feature-phone-profile'
PROFILE_URL = 'https://blog.jp.square-enix.com/kingdom/khcoded/'
RELEASE_DATE = '2009-06-03'
PREVIOUS_PLATFORMS = ['Nintendo DS', 'PlayStation 3']
PLATFORMS = ['mobile phone']
SOURCES = {
    'chronology': 'https://www.jp.square-enix.com/kingdom/archives/index.html',
    'launch': 'https://game.watch.impress.co.jp/docs/news/212315.html',
    'play': 'https://dengekionline.com/elem/000/000/168/168801/',
    'preinstalled': 'https://www.docomo.ne.jp/english/binary/pdf/support/trouble/manual/download/p01a/P-01A_E_13.pdf',
    'completion': 'https://blog.jp.square-enix.com/kingdom/2010/01/',
    'remake': 'https://www.jp.square-enix.com/company/ja/news/2010/html/cc19f177c99fc0e8e66e3c2554f3edcd1493e9a6.html',
    'film': 'https://www.jp.square-enix.com/kingdom/khhd2/sp/recoded.html',
    'planner': 'https://www.khinsider.com/news/Full-Text-of-Otona-Fami-Interview-with-Coded-Planner-1342',
}
REQUIRED_TEXT = {
    'chronology': ('2009年6月3日～（第1章配信）', '©Disney ©Disney/Pixar Developed by SQUARE ENIX'),
    'launch': ('RPG「KINGDOM HEARTS coded（キングダム ハーツ コーデッド）」の配信を、6月3日より開始した。',
               '配信は毎月1章ずつ行なわれ', 'データ世界のソラの新しい旅が始まる'),
    'play': ('NTT docomo P-01A／P-02A／P-03A', '＜iモード＞', 'Developed by SQUARE ENIX'),
    'preinstalled': ('KINGDOM HEARTS coded Olympus Colosseum -Side Episode-', 'coded” (pre-installed version).',
                     'Town) Special Edit Version”, the prologue of'),
    'completion': ('2010年1月28日 18:00', '「KH coded」の最終章エピソード8の\n配信を開始致しました！'),
    'remake': ('2009年6月から日本の携帯電話専用ゲームとして配信', 'をニンテンドーDS用にリメイクした'),
    'film': ('HD映像作品としてお楽しみいただけます。', '映像観賞後にはPS3®のカスタムテーマが入手可能！'),
    'planner': ("it's an action RPG", 'powers called debugging abilities unique to the digital world',
                'With the release of the 8th chapter, the game is now complete'),
}
METADATA = {
    'year': 2009,
    'releaseDate': RELEASE_DATE,
    'platforms': PLATFORMS,
    'url': PROFILE_URL,
    'publisher': 'Square Enix',
    'developer': 'Square Enix',
    'franchise': 'Kingdom Hearts',
    'genres': ['RPG', 'Puzzle'],
    'tags': ['Puzzle', 'Action RPG', 'Singleplayer'],
    'modes': ['Singleplayer'],
    'categories': ['Singleplayer'],
}


def artifacts_text(artifacts, root):
    from console_reclassified_profiles import archived_text
    if set(artifacts) != set(SOURCES):
        raise ValueError('Original i-mode release evidence is incomplete')
    texts = {key: archived_text(artifacts[key], url, root) for key, url in SOURCES.items()}
    if any(quote not in texts[key] for key, quotes in REQUIRED_TEXT.items() for quote in quotes):
        raise ValueError('Exact feature-phone, preview, remake or film evidence changed')
    raw = (root / artifacts['chronology']['path']).read_bytes()
    date = '2009年6月3日～（第1章配信）'.encode()
    local = raw.split(date, 1)[0][-900:]
    if (raw.count(date) != 1 or b'/khcoded_name.png' not in local
            or 'alt="NTT ドコモ FOMA"'.encode() not in local):
        raise ValueError('Publisher date lacks the exact original Coded product link')
    return texts


def prepared_review(game, artifacts, texts):
    from console_reclassified_profiles import sha
    passages = []
    for role, start, finish in (
        ('launch', 'スクエニ、iモード「KINGDOM HEARTS coded」', '[Reported by'),
        ('completion', 'KH coded 本日より最終章配信開始！', '2010年1月21日'),
        ('planner', "Kato: Like previous games", None),
    ):
        full = texts[role]
        first = full.index(start)
        last = full.index(finish, first) if finish else len(full)
        excerpt = full[first:last]
        passages.append({'url': SOURCES[role], 'kind': KIND, 'field': 'Original i-mode gameplay',
                         'text': excerpt, 'sourceSha256': artifacts[role]['rawSha256'],
                         'sectionSha256': sha(excerpt)})
    return {'id': game['id'], 'name': game['name'], 'year': game['year'],
            'platforms': game['platforms'], 'publisher': game['publisher'],
            'sourceDescriptionSha256': sha(game['description']),
            'sources': passages, 'sourceUrls': [row['url'] for row in passages],
            'sourceText': '\n\n'.join(row['text'] for row in passages)}


def valid(game, review, ledger, root):
    from console_metadata_quality import DEFAULT_CACHES, load_module, source_record
    from console_reclassified_profiles import sha
    try:
        public = game['metadataQuality']
        identity = review['sourceIdentity']
        compact = game['consoleMetadataReview']
        evidence, = (row for row in ledger['entries'] if row['id'] == GAME_ID)
        if (game['id'] != GAME_ID or game['name'] != TITLE or game['externalIds']['wikidata'] != 'Q1083444'
                or any(game.get(key) != value for key, value in METADATA.items())
                or compact['originalIdentity'] != {'name': TITLE, 'year': 2008}
                or compact['originalFields']['platforms'] != PREVIOUS_PLATFORMS
                or compact['sourceDescriptionSha256'] != sha(game['description'])
                or evidence['fields']['metadataQuality'] != public
                or identity['sourceType'] != KIND or identity['sourceUrl'] != PROFILE_URL
                or review['gameId'] != GAME_ID or review['name'] != TITLE or review['year'] != 2009
                or review['sourceDescriptionSha256'] != sha(game['description'])
                or public['objective'] != review['reviewedGameplay']['objective']
                or set(public['sourceUrls']) != {PROFILE_URL, *SOURCES.values()}
                or review['quality'] != {'readyForAuthoring': True, 'holds': []}):
            return False
        imported_year = compact['originalIdentity']['year']
        source, box, errors = source_record({**game, 'year': imported_year}, DEFAULT_CACHES)
        if (errors or source['wikidataId'] != 'Q1083444' or box['platforms'] != '[[NTT docomo]]'
                or identity['wikiSnapshot'] != {key: source[key] for key in ('lastRevisionId', 'revisionWikitextSha256')}
                or box['modes'] != '[[Single-player video game|Single-player]]' or '[[Puzzle video game|puzzle]]' not in box['genre']):
            return False
        artifact = identity['artifacts']
        texts = artifacts_text(artifact, root)
        prepared = prepared_review(game, artifact, texts)
        native = review['reviewedGameplay']
        importer = load_module('original_coded_native_importer', 'import-gameplay-source-review.py')
        jobs = root / '.cache/console-expansion-3/gameplay-jobs'
        job = native['generation']['jobId']
        rows, outputs, hashes = importer.replay_job(jobs, job, {GAME_ID: prepared})
        fingerprint = importer.match_validated_output(native, outputs[GAME_ID], rows[GAME_ID], job, hashes)
        objective = native['objective'].casefold()
        clear_heartless = 'data world' in objective and 'heartless' in objective
        investigate_journal = (('journal' in objective or 'jiminy' in objective)
                               and any(term in objective for term in ('debug', 'bug', 'corrupt')))
        return (review['gameplayGeneration'] == fingerprint and 'sora' in objective
                and (clear_heartless or investigate_journal) and native['status'] == 'ready'
                and any(tag['tag'] == 'Action RPG' for tag in native['tagEvidence']))
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return False
