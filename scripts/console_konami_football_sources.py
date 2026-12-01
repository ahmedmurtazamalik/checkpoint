"""Exact hardware labels in the original Konami football releases."""

PES = 'Pro Evolution Soccer'
PES2 = 'Pro Evolution Soccer 2'
ISS2000 = 'International Superstar Soccer 2000'
PES_ORIGINAL_PS = 'https://psxdatacenter.com/games/P/P/SLES-03795.html'
PES2_CUBE = 'https://www.nintendoworldreport.com/review/4056/winning-eleven-6-final-evolution-gamecube'
PES2_CUBE_TITLE = 'Winning Eleven 6: Final Evolution'

HARDWARE = {
    ('https://gamefaqs.gamespot.com/ps2/531118-pro-evolution-soccer/faqs/18302', PES, 'PlayStation 2'):
        '# Pro Evolution Soccer – FAQ\n### PlayStation 2',
    (PES_ORIGINAL_PS, PES, 'PlayStation'):
        'Serial Number In Disc SLES-03795',
    ('https://gamefaqs.gamespot.com/ps/582940-pro-evolution-soccer-2/faqs/25189', PES2, 'PlayStation'):
        '# Pro Evolution Soccer 2 – FAQ\n### PlayStation',
    ('https://www.theguardian.com/sport/2002/oct/24/thegear.greghowson', PES2, 'PlayStation 2'):
        'PS2 £39.99 Konami ****',
    (PES2_CUBE, PES2_CUBE_TITLE, 'GameCube'):
        'Review\nGC\n### Image: Japan\n### Winning Eleven 6: Final Evolution',
    ('https://gamefaqs.gamespot.com/n64/562991-international-superstar-soccer-2000/reviews/13829', ISS2000, 'Nintendo 64'):
        '# International Superstar Soccer 2000 – Review\n### Nintendo 64',
    ('https://www.jeuxvideo.com/articles/0000/00000882_test.htm', ISS2000, 'Game Boy Color'):
        ('Une nouvelle mouture qui débarque donc sur Game Boy Color pour nous plonger dans l\'enfer des stades '
         'et nous faire vivre de véritables saisons footballistiques.'),
}


def hardware_quote(quote, platform, title, url):
    return bool(quote) and HARDWARE.get((url, title, platform)) == quote


def cube_title(canonical, variant, url, text):
    return (canonical, variant, url) == (PES2, PES2_CUBE_TITLE, PES2_CUBE) and all(fragment in text for fragment in (
        HARDWARE[(PES2_CUBE, PES2_CUBE_TITLE, 'GameCube')],
        'by Ravi Hiranand - March 11, 2003', 'Training Challenge', 'Master League',
    ))
