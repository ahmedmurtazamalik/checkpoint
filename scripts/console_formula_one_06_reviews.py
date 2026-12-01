"""Bind the contemporary Formula One 06 reviews to their own retail devices."""

PS2_URL = 'https://www.jeuxvideo.com/articles/0000/00006733_test.htm'
PSP_URL = 'https://www.pocketgamer.com/formula-one-06/review/'
PS2_DEVICE = 'Rivaol - Journaliste jeuxvideo.com\nPS2 Sony Course'
PSP_DEVICE = 'By Joao Diniz Sanches\n|\nAug 31, 2006\nPSP\n|\nFormula One 06'


def original_review_hardware(quote, platform, title, url):
    if title != 'Formula One 06':
        return False
    return (url, platform, quote) in {
        (PS2_URL, 'PlayStation 2', PS2_DEVICE),
        (PSP_URL, 'PSP', PSP_DEVICE),
    }
