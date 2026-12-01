"""Verify the publisher and developer presentations of Transformers Prime."""

from console_reclassified_profiles import sha

GAME_ID = 'wikidata-Q3997504'
TITLE = 'Transformers: Prime – The Game'
ACTIVISION_TITLE = 'TRANSFORMERS PRIME™ Video Game'
ACTIVISION_RELEASE = ('https://investor.activision.com/news-releases/news-release-details/'
                      'kids-hit-cartoon-series-comes-life-activision-publishings')
NOW_PRODUCTION = 'https://www.nowpro.co.jp/result/game/442/index.html'
NOW_PRODUCTION_PLATFORMS = 'プラットフォーム | Wii U / Wii / Nintendo 3DS'
NOW_PRODUCTION_EDITIONS = ['Wii', 'Nintendo 3DS', 'Wii U']
NOW_PRODUCTION_REVIEW = 'https://www.commonsensemedia.org/game-reviews/transformers-prime-the-game'
ALTRON_RATING = 'https://www.esrb.org/ratings/32306/transformers-prime-the-game/'
DEVELOPER_KIND = 'activision-transformers-prime-original-developer-roles'
DEVELOPER_FIELD = '[[Now Production]] {{small|(Wii, Wii U, 3DS)}}<br/>Altron {{small|(DS)}}'
DEVELOPERS = ['Now Production (Wii, Nintendo 3DS, Wii U)', 'Altron Corporation (Nintendo DS)']
DEVELOPER_QUOTE = (
    "TRANSFORMERS PRIME is developed by Now Production (NowPro) for Nintendo's Wii system, Nintendo 3DS and Wii U, "
    'and by Altron Corporation for Nintendo DS.'
)
MULTIPLAYER = 'activision-transformers-prime-now-production-multiplayer'
MULTIPLAYER_QUOTE = (
    'For the Wii, Nintendo 3DS and Wii U versions of the game, players can also compete with or against '
    'their friends in adrenaline-pumping multiplayer modes that allow fans to choose from 11 different '
    'TRANSFORMERS characters from both factions.'
)
EDITIONS = {
    **dict.fromkeys(NOW_PRODUCTION_EDITIONS, (
        NOW_PRODUCTION_REVIEW, 'complete brawling and vehicle-driving missions, with separate versus modes',
        ('a colorful brawler with some racing segments',
         'fist-fighting against baddies, using a number of weapons',
         'The Nintendo DS version is a different game.'),
    )),
    'Nintendo DS': (ALTRON_RATING, 'explore as an Autobot in robot or vehicle form and defeat enemy robots', (
        'explore urban and terrestrial environments (in robot/vehicle form)',
        'they use lasers, energy swords, and rockets to dispatch enemy robots',
        "When in robot form, players' character can also punch and kick robots in closer hand-to-hand combat.",
    )),
}
DESCRIPTION = (
    'The profile spans all four releases issued together by Activision. Now Production built the Wii, Nintendo 3DS '
    'and Wii U game with brawling and vehicle-driving missions and separate multiplayer character battles. '
    'Altron built the distinct Nintendo DS adaptation under the same title with a separate campaign presentation. '
    'Nintendo DS players explore in robot and vehicle forms, using lasers, energy swords and rockets '
    'or hand-to-hand combat against enemy robots. The target is Megatron’s Decepticon army in each edition. '
    'Keep the three Now Production versions together and name the separate Nintendo DS mechanics.'
)


def publisher_title(canonical, presented, url, text):
    """Recognize the issuer's exact launch heading alongside its product URL."""
    return (canonical == TITLE and presented == ACTIVISION_TITLE and url == ACTIVISION_RELEASE
            and all(phrase in text for phrase in (
                f"Activision Publishing's {ACTIVISION_TITLE} - Available Now",
                'October 30, 2012 at 8:30 AM EDT',
                "for Nintendo's Wii system, Nintendo 3DS and Wii U, and by Altron Corporation for Nintendo DS",
                'For more information and exclusive updates, fans can visit www.TransformersPrimeTheGame.com.',
                'SOURCE Activision Publishing, Inc.',
            )))


def developer_platform(quote, platform, title, url):
    return (title == TITLE and url == NOW_PRODUCTION and quote == NOW_PRODUCTION_PLATFORMS
            and platform in NOW_PRODUCTION_EDITIONS)


def developer_proof(game, article, box, sources):
    """Bind the platform-qualified studio credits to the original Activision launch."""
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 2012
            or set(game.get('platforms') or ()) != set(EDITIONS) or box.get('developer') != DEVELOPER_FIELD):
        return None
    matches = [source for source in sources if source.get('kind') == 'supplemental-official-product'
               and source.get('url') == ACTIVISION_RELEASE and set(source.get('platformScope') or ()) == set(EDITIONS)]
    if len(matches) != 1:
        return None
    source, = matches
    if (not publisher_title(TITLE, ACTIVISION_TITLE, source['url'], source['text'])
            or source['text'].count(DEVELOPER_QUOTE) != 1):
        return None
    return {
        'kind': DEVELOPER_KIND, 'field': 'developer', 'metadataOnly': True,
        'basis': 'The exact Activision launch separates the two original studios by their released platforms.',
        'sourceUrl': ACTIVISION_RELEASE, 'sourceSha256': source['sourceSha256'],
        'section': 'Supplemental gameplay: ' + source['supplementalSourceId'],
        'sectionSha256': sha(source['text']), 'excerpt': DEVELOPER_QUOTE,
        'sourceKind': source['kind'], 'sourceAcquisitionId': source['supplementalSourceId'],
        'supplementalSourceId': source['supplementalSourceId'],
        'manifestEntrySha256': source['manifestEntrySha256'],
        'sourceLicense': 'Copyright/reuse terms are defined by the original source; no reuse license is inferred.',
        'selectedSourceUrl': article['sourceUrl'], 'selectedSourceRevision': article['lastRevisionId'],
        'selectedSourceSha256': article['revisionWikitextSha256'], 'fieldSha256': sha(DEVELOPER_FIELD),
        'values': DEVELOPERS,
    }


def reviewed_developers(game, article, box, maintained, sources):
    company = ', '.join(DEVELOPERS)
    proof = developer_proof(game, article, box, sources)
    receipts = [item for item in maintained['evidence'] if item.get('kind') == DEVELOPER_KIND]
    if (proof and maintained['value'] == game.get('developer') == company
            and len(receipts) == 1 and all(receipts[0].get(field) == value for field, value in proof.items())):
        return DEVELOPERS, receipts
    return None
