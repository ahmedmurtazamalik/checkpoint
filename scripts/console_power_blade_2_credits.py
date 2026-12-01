"""Recover the programming studio for the original Power Blade 2 cartridge."""

from console_reclassified_profiles import archived_text, sha
from console_zelda_original_release import verified_bytes

GAME_ID = 'wikidata-Q4047296'
TITLE = 'Power Blade 2'
COMPANIES = ['Natsume (programming)']
KIND = 'archived-power-blade-2-natsume-programming'
PERIODICAL = 'https://archive.org/download/Retro-Gamer-UK-2015/Retro%20Gamer%20UK%20139_text.pdf'
PERIODICAL_SHA = 'de49eb190d219f56375eaa5ad9f9c9b6207f50a70e52d7f7bc24d52a802a4584'
STUDIO_HISTORY = 'https://gdri.smspower.org/wiki/index.php/Natsume'
COMPOSER = 'https://kinuyoyamashita.com/credits.html'
PRINT_QUOTE = 'once again hired developer Natsume to do the job.'
STUDIO_QUOTE = 'Captain Saver / Power Blade 2 (programming) (JP/US Publisher: Taito)'
COMPOSER_QUOTE = '1992\nPower Blade 2 (FC)\nAll composition'
BASIS = (
    'The exact Power Blade 2 article in issue 139 of Retro Gamer documents that Taito hired Natsume for the sequel. '
    'The historical studio catalog identifies Natsume programming, and the original composer’s portfolio '
    'confirms the 1992 Famicom project separately from the preceding game.'
)


def replay(game, article, raw_field, proof, root, extract_pdf):
    if (game.get('id') != GAME_ID or game.get('name') != TITLE or game.get('year') != 1992
            or game.get('platforms') != ['NES'] or game.get('developer') != COMPANIES[0] or raw_field
            or proof.get('kind') != KIND or proof.get('field') != 'developer' or proof.get('metadataOnly') is not True
            or proof.get('companies') != COMPANIES or proof.get('basis') != BASIS
            or proof.get('sourceUrl') != article.get('sourceUrl')
            or proof.get('sourceRevision') != article.get('lastRevisionId')
            or proof.get('sourceSha256') != article.get('revisionWikitextSha256')
            or proof.get('fieldSha256') != sha('') or proof.get('excerpt') != PRINT_QUOTE):
        return False
    try:
        documents = proof['creditDocuments']
        if set(documents) != {'printedArticle', 'studioHistory', 'composer'}:
            return False
        magazine = documents['printedArticle']
        if (magazine.get('rawSha256') != PERIODICAL_SHA or magazine.get('page') != 114
                or magazine.get('printedHeading') != 'POWER BLADE 2'):
            return False
        extracted = extract_pdf(verified_bytes(magazine, PERIODICAL, '.pdf', root))
        page = extracted['pages'][113]
        scope = ' '.join(page.split())
        return (magazine.get('pageTextSha256') == sha(page)
                and 'the top brass at Taito decided that a sequel was needed, and ' + PRINT_QUOTE in scope
                and 'destroy the Delta Foundation' in scope
                and '\nFamicom/NES\n' in (studio := archived_text(documents['studioHistory'], STUDIO_HISTORY, root))
                and STUDIO_QUOTE in studio
                and COMPOSER_QUOTE in archived_text(documents['composer'], COMPOSER, root))
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError):
        return False
