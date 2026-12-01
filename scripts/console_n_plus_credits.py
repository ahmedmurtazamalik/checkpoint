"""Replay the original N+ publishers' own dated project credits."""
from datetime import datetime, timezone
import hashlib
from pathlib import Path


ROLE_FORMAT = 'metanet-n-plus-project-credits-v1'
ATARI_RELEASE = 'https://www.nintendoworldreport.com/news/16539/n-goes-gold-for-ds'
METANET_CORRECTION = 'https://www.metanetsoftware.com/2008/n-xbla-taking-the-world-by-storm'
METANET_POSTMORTEM = 'https://media.gdcvault.com/GD_Mag_Archives/GDM_September_2008.pdf'
ATARI_PLATFORM = 'for the Nintendo DS™ and the PSP® (PlayStation® Portable) system'
ATARI_CREDIT = (
    'NEW YORK, Aug. 11: Atari announces that development for the award-winning N+ for the Nintendo DS™ and the PSP® '
    '(PlayStation® Portable) system is complete! The successor to the beloved flash ninja game N, N+ is soon becoming '
    'the gold standard of ninja action-platform gaming. Created by Metanet and developed by SilverBirch Studios, N+, '
    'named "Best in Show" for PSP system from Gaming Excellence and "Best Handheld" from Blast Magazine at 2008\'s E3, '
    'is rated E for Everyone and will be available on August 26 in North America for the suggested retail price of $19.99.'
)
ATARI_PUBLICATION = 'by Nick DiMola - August 13, 2008, 10:58 am EDT'
XBOX_LINE = 'N+ for Xbox 360 LIVE! Arcade was developed by Slick Entertainment and published by Metanet Software.'
HANDHELD_LINE = 'N+ for DS and PSP was developed by Silverbirch Studios, published by Atari, and licensed by Metanet Software.'
LEVELS_LINE = 'Metanet also provided all level design for N+ XBLA and Single Player level design for N+ DS/PSP (and acted as Consultants), but you already knew that 😉'
DEV_TITLE = 'N+ XBLA: Taking the World by Storm'

SOURCE_VALUES = {
    'developer': ['Slick Entertainment', '(X360)', 'SilverBirch Studios', '(DS, PSP)', 'Metanet Software'],
    'publisher': ['Metanet Software', '(X360)', 'Atari', '(DS, PSP)'],
}
COMPANIES = {
    'developer': ['Slick Entertainment (Xbox 360)', 'SilverBirch Studios (Nintendo DS, PSP)', 'Metanet Software'],
    'publisher': ['Metanet Software (Xbox 360)', 'Atari (Nintendo DS, PSP)'],
}


def extract_archive(record, url, root, extract, suffix):
    fingerprint = record['rawSha256']
    source_id = hashlib.sha256(url.encode()).hexdigest()[:24]
    relative = Path(record['rawFile'])
    raw_dir = root / '.cache/console-expansion-3/supplemental/raw'
    path = (root / relative).resolve()
    if (record['sourceUrl'] != url or record['finalUrl'] != url or relative.is_absolute()
            or record['sourceId'] != source_id or not path.is_relative_to(raw_dir.resolve())
            or path.name != source_id + '-scope-v3-' + fingerprint[:12] + suffix):
        raise ValueError('Unverified original N+ archive location')
    observed = datetime.fromisoformat(record['fetchedAt'].replace('Z', '+00:00')).date()
    if not datetime(2008, 9, 1).date() <= observed <= datetime.now(timezone.utc).date():
        raise ValueError('N+ credits archive observation has not elapsed')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != fingerprint:
        raise ValueError('N+ source bytes changed')
    return raw, extract(raw)


def matches(game, field, values, companies, proof, atari_text, root, extract_html, extract_pdf):
    """Validate each exact product role and the actual commercial releases."""
    try:
        if (game['id'] != 'wikidata-Q2560415' or game['name'] != 'N+' or game['year'] != 2008
                or game['platforms'] != ['Xbox 360', 'Nintendo DS', 'PSP']
                or values != SOURCE_VALUES[field] or companies != COMPANIES[field]
                or proof['sourceUrl'] != ATARI_RELEASE or proof['platforms'] != ['Nintendo DS', 'PSP']
                or proof['excerpt'] != ATARI_CREDIT or proof['releaseYearQuote'] != ATARI_PUBLICATION):
            return False
        atari_lines = atari_text.splitlines()
        start = atari_lines.index(ATARI_PUBLICATION)
        press = atari_lines.index('Award-Winning E3 2008 Sensation N+ Goes Gold', start)
        if 'Source: Press Release' not in atari_lines[start:press] or atari_lines[press+1] != ATARI_CREDIT:
            return False

        correction = proof['developerCorrection']
        _, site = extract_archive(correction, METANET_CORRECTION, root, extract_html, '.html')
        correction_lines = site['text'].splitlines()
        byline = correction_lines.index(DEV_TITLE) + 1
        role = correction_lines.index(XBOX_LINE)
        if (correction['extractionVersion'] != 'visible-html-v2' or correction['title'] != site['title']
                or hashlib.sha256(site['text'].encode()).hexdigest() != correction['textSha256']
                or site['headings'][0] != DEV_TITLE or correction_lines[byline] != '26 Feb / by: M&R / 48 comments / tags : N+'
                or correction_lines[role:role+3] != [XBOX_LINE, HANDHELD_LINE, LEVELS_LINE]
                or 'Leave a reply' in correction_lines[:role]):
            return False

        postmortem = proof['originalPostmortem']
        _, pdf = extract_archive(postmortem, METANET_POSTMORTEM, root, extract_pdf, '.pdf')
        title, date = pdf['pages'][21:23]
        title_lines = title.splitlines()
        credit_line = next((i for i, line in enumerate(title_lines)
                            if line.startswith('The game was co-developed by Metanet Software and Slick ')), -1)
        release = ' '.join(date.split())
        return (postmortem['extractionVersion'] == 'pdftotext-v1' and postmortem['title'] == pdf['title']
                and postmortem['extractionToolVersion'] == pdf['toolVersion']
                and postmortem['pageHashes'] == [hashlib.sha256(page.encode()).hexdigest() for page in (title, date)]
                and all(value in title for value in ("METANET'S", 'WHAT IS THIS N+?', 'Xbox 360'))
                and credit_line >= 0 and title_lines[credit_line+1].startswith('Entertainment. Metanet Software')
                and all(value in release for value in ('RELEASE DATE:', 'February 20, 2008', 'PLATFORM:', 'Xbox Live Arcade')))
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return False
