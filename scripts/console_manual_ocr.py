"""Reproducible OCR of explicitly selected pages from original public manuals.

This is deliberately separate from pdftotext-v1. OCR output is never a source
artifact: the original PDF, rendered page PNGs, tool/traineddata versions and
page text hashes remain bound. Approval additionally requires a dated visual
page review in the supplemental identity ledger.
"""
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache/console-expansion-3/supplemental/ocr'
OPTIONS = {'dpi': 240, 'language': 'eng', 'oem': 1, 'psm': 3,
           'preserveInterwordSpaces': 0, 'ompThreadLimit': 1}
METHOD = 'rendered-original-pdf-page-inspection'


def digest(value):
    return hashlib.sha256(value.encode('utf-8') if isinstance(value, str) else value).hexdigest()


def run(command, **kwargs):
    try:
        return subprocess.run(command, capture_output=True, check=True, timeout=90, **kwargs)
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError('manual-ocr-tool-unavailable-or-failed') from error


def tool_versions():
    poppler = run(['pdftoppm', '-v'])
    tess = run(['tesseract', '--version'])
    langs = run(['tesseract', '--list-langs'])
    listing = (langs.stdout + langs.stderr).decode('utf-8', errors='strict')
    match = re.search(r'List of available languages in "([^"\n]+)"', listing)
    if not match:
        raise ValueError('manual-ocr-traineddata-location-unavailable')
    traineddata = Path(match[1]) / (OPTIONS['language'] + '.traineddata')
    if not traineddata.is_file():
        raise ValueError('manual-ocr-traineddata-unavailable')
    return {'pdftoppm': (poppler.stderr or poppler.stdout).decode().splitlines()[0].strip(),
            'tesseract': (tess.stdout or tess.stderr).decode().splitlines()[0].strip(),
            'traineddataSha256': digest(traineddata.read_bytes())}


def normalized_text(value):
    return '\n'.join(line for raw in value.splitlines()
                     if (line := re.sub(r'\s+', ' ', raw).strip()))


def extract_manual_ocr(raw_bytes, page_numbers, *, cache_root=None):
    if not isinstance(raw_bytes, bytes) or not raw_bytes.startswith(b'%PDF-'):
        raise ValueError('manual-ocr-source-is-not-original-pdf')
    if (not isinstance(page_numbers, list) or not page_numbers or len(page_numbers) > 32
            or any(not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 80 for n in page_numbers)
            or page_numbers != sorted(set(page_numbers))):
        raise ValueError('manual-ocr-pages-must-be-unique-sorted-physical-pages')
    versions = tool_versions()
    inputs = {'version': 'pdf-ocr-v1', 'rawSha256': digest(raw_bytes),
              'options': dict(OPTIONS), 'toolVersions': versions, 'pageNumbers': page_numbers}
    key = digest(json.dumps(inputs, sort_keys=True, separators=(',', ':')))
    cache = Path(cache_root) if cache_root is not None else CACHE
    directory = cache / key
    metadata = directory / 'extraction.json'
    if metadata.is_file():
        try:
            prior = json.loads(metadata.read_text())
            if prior['inputs'] != inputs:
                raise ValueError('manual-ocr-cache-inputs-changed')
            entries = prior['pages']
            if [p['pageNumber'] for p in entries] != page_numbers:
                raise ValueError('manual-ocr-cache-pages-changed')
            for page in entries:
                image = directory / ('page-%03d.png' % page['pageNumber'])
                text = directory / ('page-%03d.txt' % page['pageNumber'])
                if digest(image.read_bytes()) != page['imageSha256'] or digest(text.read_text()) != page['textSha256']:
                    raise ValueError('manual-ocr-cache-page-changed')
            return result(inputs, entries, directory)
        except (OSError, ValueError, KeyError, TypeError):
            # A damaged cache cannot establish source text; recreate from PDF.
            pass
    directory.mkdir(parents=True, exist_ok=True)
    entries = []
    env = dict(os.environ, OMP_THREAD_LIMIT='1')
    with tempfile.TemporaryDirectory(prefix='console-manual-ocr-') as temporary:
        pdf = Path(temporary) / 'original.pdf'
        pdf.write_bytes(raw_bytes)
        for number in page_numbers:
            prefix = directory / ('page-%03d' % number)
            run(['pdftoppm', '-r', str(OPTIONS['dpi']), '-f', str(number), '-l', str(number),
                 '-png', '-singlefile', str(pdf), str(prefix)])
            png = prefix.with_suffix('.png')
            if not png.is_file():
                raise ValueError('manual-ocr-physical-page-unavailable')
            output = run(['tesseract', str(png), 'stdout', '-l', OPTIONS['language'],
                          '--oem', str(OPTIONS['oem']), '--psm', str(OPTIONS['psm']),
                          '-c', 'preserve_interword_spaces=0'], env=env)
            text = normalized_text(output.stdout.decode('utf-8', errors='strict'))
            prefix.with_suffix('.txt').write_text(text)
            entries.append({'pageNumber': number, 'imageSha256': digest(png.read_bytes()), 'textSha256': digest(text)})
    metadata.write_text(json.dumps({'inputs': inputs, 'pages': entries}, ensure_ascii=False, indent=2) + '\n')
    return result(inputs, entries, directory)


def result(inputs, entries, directory):
    pages = [''] * max(inputs['pageNumbers'])
    for page in entries:
        pages[page['pageNumber']-1] = (directory / ('page-%03d.txt' % page['pageNumber'])).read_text()
    text = '\n'.join(page for page in pages if page)
    if len(re.findall(r"\b[\w][\w'-]*\b", text)) < 100 or '\ufffd' in text:
        raise ValueError('manual-ocr-insufficient-readable-selected-page-text')
    return {'title': text.splitlines()[0], 'text': text, 'headings': [], 'pages': pages,
            'ocr': {**inputs, 'pages': entries}, 'toolVersion': inputs['toolVersions'],
            'cacheDirectory': str(directory)}


def validate_visual_review(record, extracted, *, cutoff):
    """Validate page-bound attestations; callers still validate source identity."""
    identity = record.get('identity') or {}
    review = identity.get('ocrVisualReview') or {}
    if (record.get('kind') != 'official-manual' or record.get('origin') != 'manual-source-review'
            or record.get('artifactKind') != 'original-pdf-ocr'
            or record.get('ocr') != extracted.get('ocr')
            or record.get('rawSha256') != extracted['ocr']['rawSha256']
            or record.get('extractionToolVersion') != extracted['toolVersion']
            or review.get('method') != METHOD or review.get('reviewedBy') != 'Codex'
            or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', review.get('reviewedAt',''))
            or review['reviewedAt'] > cutoff.isoformat()):
        raise ValueError('manual-ocr-pipeline-or-visual-review-guard-mismatch')
    evidence = review.get('pages')
    selected = extracted['ocr']['pages']
    if not isinstance(evidence, list) or [p.get('pageNumber') for p in evidence] != [p['pageNumber'] for p in selected]:
        raise ValueError('manual-ocr-every-selected-page-requires-visual-review')
    found = set()
    for visible, actual in zip(evidence, selected):
        roles, quotes = visible.get('roles'), visible.get('quotes')
        if (any(visible.get(k) != actual[k] for k in ('pageNumber','imageSha256','textSha256'))
                or not isinstance(roles, list) or not roles or len(set(roles)) != len(roles)
                or not set(roles).issubset({'title','hardware','objective','mechanics'})
                or not isinstance(quotes, dict) or set(quotes) != set(roles)):
            raise ValueError('manual-ocr-visible-page-hash-or-role-mismatch')
        page = extracted['pages'][actual['pageNumber']-1]
        for role in roles:
            quote = quotes[role]
            if (not isinstance(quote, str) or not quote or quote not in page
                    or (role in {'objective','mechanics'} and len(quote.split()) < 8)
                    or (role == 'title' and (quote != identity.get('titleQuote')
                        or actual['pageNumber'] != identity.get('titlePageNumber')
                        or actual['textSha256'] != identity.get('titlePageTextSha256')))
                    or (role == 'hardware' and quote != identity.get('platformQuote'))):
                raise ValueError('manual-ocr-visible-page-identity-or-narrative-quote-mismatch')
            found.add(role)
    if found != {'title','hardware','objective','mechanics'}:
        raise ValueError('manual-ocr-title-hardware-objective-mechanics-must-be-visually-reviewed')
    return True
