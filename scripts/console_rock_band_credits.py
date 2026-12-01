"""Reproduce Harmonix's own edition-specific port credits for Rock Band."""
from datetime import datetime, timezone
import hashlib
from pathlib import Path


ROLE_FORMAT = 'harmonix-rock-band-port-credits-v1'
WII_RELEASE = 'https://s204.q4cdn.com/701424631/files/doc_news/2008/03/1/314214.pdf'
HARMONIX_STATEMENT = 'https://arstechnica.com/gaming/2008/03/rock-band-is-coming-to-the-wii-june-22/'
WII_BUNDLE = 'Rock Band for Wii will be released as a Special Edition bundle including the software, drums, microphone and a wireless guitar.'
WII_DATE = 'game Rock Band on the Wii™ home video game system from Nintendo in the U.S. and Canada on June 22, 2008 for the'
WII_TITLE = 'Wii Will Rock You! MTV Games, Harmonix and EA Announce Rock Band(TM) for Wii on June'
SOURCE_CREDIT = "[[Harmonix]]{{efn|PlayStation 2 and Wii's version developed by Pi Studios}}"
COMPANIES = ['Harmonix', 'Pi Studios (PlayStation 2, Wii)']


def matches(game, field, raw_field, values, companies, proof, official_text, root, extract_web):
    try:
        if (game['id'] != 'wikidata-Q1195153' or game['name'] != 'Rock Band' or game['year'] != 2007
                or game['platforms'] != ['Xbox 360', 'PlayStation 3', 'PlayStation 2', 'Wii']
                or field != 'developer' or raw_field != SOURCE_CREDIT or values != ['Harmonix'] or companies != COMPANIES
                or proof['sourceUrl'] != WII_RELEASE or proof['platforms'] != ['Wii']
                or proof['excerpt'] != WII_BUNDLE or proof['releaseYearQuote'] != WII_DATE):
            return False
        release_lines = official_text.splitlines()
        if (release_lines[:2] != [WII_TITLE, '22, 2008'] or WII_DATE not in release_lines[:10]
                or WII_BUNDLE not in release_lines[:10]):
            return False
        document = proof['harmonixStatement']
        raw_hash, source_id = document['rawSha256'], hashlib.sha256(HARMONIX_STATEMENT.encode()).hexdigest()[:24]
        archive = Path('.cache/console-expansion-3/supplemental/raw')
        relative = archive / (source_id + '-' + raw_hash[:12] + '.search.json')
        path = (root / document['rawFile']).resolve()
        if (document['sourceUrl'] != HARMONIX_STATEMENT or document['finalUrl'] != HARMONIX_STATEMENT
                or document['sourceId'] != source_id or document['rawFile'] != relative.as_posix()
                or not path.is_relative_to((root / archive).resolve())
                or document['extractionVersion'] != 'openai-search-v1'
                or not datetime(2008, 3, 24).date() <= datetime.fromisoformat(document['fetchedAt']).date()
                    <= datetime.now(timezone.utc).date()):
            return False
        raw = path.read_bytes()
        extracted = extract_web(raw)
        text = extracted['text']
        statement = ('> The feature-set is a lot closer to the PS2 version of Rock Band which\n'
                     "> was also developed by Pi Studios. We've decided to focus on getting the\n"
                     '> core gameplay on to the Wii and focus on making that awesome.')
        update = text.partition('Update from the Official Rock Band forums:\n')[2]
        return (hashlib.sha256(raw).hexdigest() == raw_hash and hashlib.sha256(text.encode()).hexdigest() == document['textSha256']
                and extracted['finalUrl'] == HARMONIX_STATEMENT and extracted['toolVersion'] == document['extractionVersion']
                and extracted['title'] == document['title'] == 'Rock Band is coming to the Wii: June 22 - Ars Technica'
                and 'Ben Kuchera – Mar 24, 2008' in text and update.count(statement) == 1)
    except (KeyError, TypeError, ValueError, OSError):
        return False
