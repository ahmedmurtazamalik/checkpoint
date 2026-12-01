"""Keep Rodea's original Wii release and the paired adaptations distinct."""

GAME_ID = 'wikidata-Q933378'
TITLE = 'Rodea the Sky Soldier'
WII_NOTICE = 'https://nisamerica.com/pressreleases/Rodea_AnnounceWii_pb_03042015.pdf'
INTERVIEW = 'https://www.nintendo.com/en-gb/News/2015/October/Developer-Discussion-Rodea-the-Sky-Soldier-1062434.html'
UPDATED_DEVICES = ['Wii U', 'Nintendo 3DS']
MULTIPLAYER = 'nis-rodea-original-wii-multiplayer'
MULTIPLAYER_QUOTE = 'Multi (Wii Version Only)'
WII = ('fly through Garuda and battle Naga machines using the Wii Remote',
       ('defend Garuda from the Naga Empire once again',
        'Competitive Multiplayer – Exclusive to the Wii version of the game'))
UPDATED = ('explore the flying stages and improve Rodea’s capabilities',
           ('The Wii U and Nintendo 3DS versions are an adventure flying action game',
            'elements that allow the player to enhance Rodea and make him more powerful'))
EDITIONS = {'Wii': (WII_NOTICE, *WII),
            **dict.fromkeys(UPDATED_DEVICES, (INTERVIEW, *UPDATED))}
DESCRIPTION = (
    'Rodea takes flight to protect Garuda from the Naga Empire in all three released versions. '
    'The original Wii bonus disc uses direct Wii Remote pointer flight and features multiplayer races. '
    'The Wii U and Nintendo 3DS adaptations use more deliberate flight and exploration with upgrades for Rodea. '
    'Describe each release branch independently and keep multiplayer exclusive to the Wii disc.'
)
