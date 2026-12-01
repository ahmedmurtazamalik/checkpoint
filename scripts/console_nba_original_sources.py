"""Hardware evidence in the original NBA Live reviews and disc catalog."""

HARDWARE = {
    ('https://psxdatacenter.com/games/P/N/SLES-03720.html', 'NBA Live 2002', 'PlayStation'):
        'Serial Number In Disc SLES-03720',
    ('https://gamefaqs.gamespot.com/ps2/948808-nba-live-09/reviews/148550', 'NBA Live 09', 'PlayStation 2'):
        '# NBA Live 09 – Review\n### PlayStation 2',
    ('https://www.denofgeek.com/games/nba-live-09-ps3-review/', 'NBA Live 09', 'PlayStation 3'):
        'NBA Live 09 PS3 review',
    ('https://www.denofgeek.com/games/nba-live-09-sony-psp-review/', 'NBA Live 09', 'PSP'):
        '# NBA Live 09 Sony PSP review',
    ('https://www.nintendolife.com/reviews/2008/11/nba_live_09_all_play_wii', 'NBA Live 09', 'Wii'):
        '# NBA Live 09 All-Play Review (Wii)',
    ('https://www.worthplaying.com/article/2008/10/25/reviews/56077-xbox-360-review-nba-live-09/', 'NBA Live 09', 'Xbox 360'):
        "Xbox 360 Review - 'NBA Live '09'",
}


def hardware_quote(quote, platform, title, url):
    return bool(quote) and HARDWARE.get((url, title, platform)) == quote
