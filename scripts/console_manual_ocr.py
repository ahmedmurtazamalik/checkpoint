"""Reproducible OCR of explicitly selected pages from original public manuals.

This is deliberately separate from pdftotext-v1. OCR output is never a source
artifact: the original PDF, rendered page PNGs, tool/traineddata versions and
page text hashes remain bound. Approval additionally requires a dated visual
page review in the supplemental identity ledger.
"""
from pathlib import Path
import fcntl
import hashlib
import json
import os
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache/console-expansion-3/supplemental/ocr'
JAPANESE_DATA = CACHE.with_name('ocr-tessdata') / 'jpn.traineddata'
JAPANESE_DATA_SHA256 = '1f5de9236d2e85f5fdf4b3c500f2d4926f8d9449f28f5394472d9e8d83b91b4d'
OPTIONS = {'dpi': 240, 'language': 'eng', 'oem': 1, 'psm': 3,
           'preserveInterwordSpaces': 0, 'ompThreadLimit': 1}
METHOD = 'rendered-original-pdf-page-inspection'
# Adjust the raster size to the physical scale of these scanned booklets.
REVIEWED_RENDER_DPI = {
    '399feee20bdd85c49353ce7d5719ac492b95f2f50073193f8a40757da2dab799': 360,
    '09b71dd5a9d6cabe7de2b36887e5f08b64fe4e12ec0c7d301ab633f546b024bc': 120,
    'cd5d792f3180078814bf322d9a5cd201f3c67e08686b81d8b2823ab538ad7315': 60,
    '1def3f74ef9dbf192e685071172a6cf57506ab2d32c119cbdde1969f790ae179': 120,
    'e0632d0b1ca75343e0f1cb66897276b992f6128325b118be78e734e93b9c1014': 90,
    'c8ece87ccb98ab74f3a05d1a08cc2dd22750cc7e191440e42fd8df3073ac1cd6': 110,
    '417b6103e406dd234b8c943b082b2e195f7d297ea94ebfab6c3d50704389d826': 90,
    '11ced3835abc7cc1ef76b4872ed3b799cd2ac1d0e40cf6e0241789205c4ee299': 110,
    '430c7deb768f2cc3b7ee8bb19d5baa8ec5e741ac9629ca04ae4693e5b1dd7591': 120,
    '344b9192dd6d32b8fb9ba15de02f47d22ad8e9c72f53002a4af33770974a1178': 120,
    '18cca8c11c3341e624e42aa9d0fce11a4c3c74f0d8837a39d2104616cc28d6e0': 130,
    'eff58b496e7d8a0e047f0755a0727ca054d95f26dfcc7d6101063555e39cbba0': 130,
    '2829c133cae829ef21e751979ae2f9c5a831a36e6197a635b4ca0d2ee0a9b350': 125,
    '311f0ce6bef14f755a628ca70e6ad5c0f4dde098d8773f50db657faa988d669c': 100,
    '65b7f21b2f96e40686e4d52a5bd5bc79eaa0bf3e296f0f272b8d45b640308397': 120,
}
# Printed rules and credits on illustrated backgrounds may need a grayscale
# region for transcription. The original full page remains available for review.
REVIEWED_TEXT_REGIONS = {
    'dc939fe5a8cfadbdfb947f2ef41cb5b0bc03812f40cb17f1312ed0844df964f8': {
        '1': {'x': 800, 'y': 0, 'width': 285, 'height': 45},
    },
    '2fa488940db664d65beee0b1dc0505a2669c57074d207c84c5cc86ee9258514e': {
        '33': {'x': 270, 'y': 750, 'width': 1000, 'height': 2050},
    },
    'd8a09a794f01eb97dfe8134723ccbf09bd2ebd47854db80bd45e2f1d357f334b': {
        '10': {'x': 192, 'y': 1680, 'width': 4488, 'height': 1096},
    },
    '673c4c609a68d0d32c5976da901c67f9c5335ea30e626f83563067ba11c3f0f8': {
        '2': {'x': 490, 'y': 628, 'width': 585, 'height': 138},
    },
}


def digest(value):
    return hashlib.sha256(value.encode('utf-8') if isinstance(value, str) else value).hexdigest()


def run(command, **kwargs):
    try:
        return subprocess.run(command, capture_output=True, check=True, timeout=90, **kwargs)
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError('manual-ocr-tool-unavailable-or-failed') from error


def language_data(language):
    if language == 'jpn':
        if not JAPANESE_DATA.is_file() or digest(JAPANESE_DATA.read_bytes()) != JAPANESE_DATA_SHA256:
            raise ValueError('manual-ocr-frozen-japanese-traineddata-unavailable')
        return JAPANESE_DATA
    if language != 'eng':
        raise ValueError('manual-ocr-language-unapproved')
    langs = run(['tesseract', '--list-langs'])
    listing = (langs.stdout + langs.stderr).decode('utf-8', errors='strict')
    match = re.search(r'List of available languages in "([^"\n]+)"', listing)
    if not match:
        raise ValueError('manual-ocr-traineddata-location-unavailable')
    return Path(match[1]) / 'eng.traineddata'


def tool_versions(traineddata):
    poppler = run(['pdftoppm', '-v'])
    tess = run(['tesseract', '--version'])
    if not traineddata.is_file():
        raise ValueError('manual-ocr-traineddata-unavailable')
    return {'pdftoppm': (poppler.stderr or poppler.stdout).decode().splitlines()[0].strip(),
            'tesseract': (tess.stdout or tess.stderr).decode().splitlines()[0].strip(),
            'traineddataSha256': digest(traineddata.read_bytes())}


def normalized_text(value):
    return '\n'.join(line for raw in value.splitlines()
                     if (line := re.sub(r'\s+', ' ', raw).strip()))


def extract_manual_ocr(raw_bytes, page_numbers, *, cache_root=None, language='eng'):
    if not isinstance(raw_bytes, bytes) or not raw_bytes.startswith(b'%PDF-'):
        raise ValueError('manual-ocr-source-is-not-original-pdf')
    if (not isinstance(page_numbers, list) or not page_numbers or len(page_numbers) > 32
            or any(not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 80 for n in page_numbers)
            or page_numbers != sorted(set(page_numbers))):
        raise ValueError('manual-ocr-pages-must-be-unique-sorted-physical-pages')
    traineddata = language_data(language)
    versions = tool_versions(traineddata)
    raw_hash = digest(raw_bytes)
    regions = {page: region for page, region in REVIEWED_TEXT_REGIONS.get(raw_hash, {}).items()
               if int(page) in page_numbers}
    dpi = REVIEWED_RENDER_DPI.get(raw_hash, OPTIONS['dpi'])
    inputs = {'version': 'pdf-ocr-v1', 'rawSha256': raw_hash,
              'options': {**OPTIONS, 'dpi': dpi, 'language': language}, 'toolVersions': versions, 'pageNumbers': page_numbers}
    if regions:
        inputs['options']['grayscaleTextRegions'] = regions
    key = digest(json.dumps(inputs, sort_keys=True, separators=(',', ':')))
    cache = Path(cache_root) if cache_root is not None else CACHE
    directory = cache / key
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / '.render.lock').open('a+b') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        return cached_or_rendered_ocr(directory, raw_bytes, inputs, traineddata)


def cached_or_rendered_ocr(directory, raw_bytes, inputs, traineddata):
    options = inputs['options']
    page_numbers = inputs['pageNumbers']
    regions = options.get('grayscaleTextRegions', {})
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
                if str(page['pageNumber']) in regions:
                    region_image = directory / ('page-%03d-region.png' % page['pageNumber'])
                    if digest(region_image.read_bytes()) != page['ocrImageSha256']:
                        raise ValueError('manual-ocr-cache-text-region-changed')
            return result(inputs, entries, directory)
        except (OSError, ValueError, KeyError, TypeError):
            # A damaged cache cannot establish source text; recreate from PDF.
            pass
    entries = []
    env = dict(os.environ, OMP_THREAD_LIMIT='1')
    with tempfile.TemporaryDirectory(prefix='.render-', dir=directory) as temporary:
        working = Path(temporary)
        pdf = working / 'original.pdf'
        pdf.write_bytes(raw_bytes)
        for number in page_numbers:
            prefix = working / ('page-%03d' % number)
            render = ['pdftoppm', '-r', str(options['dpi']), '-f', str(number), '-l', str(number), '-png', '-singlefile']
            run([*render, str(pdf), str(prefix)])
            png = prefix.with_suffix('.png')
            if not png.is_file():
                raise ValueError('manual-ocr-physical-page-unavailable')
            page = {'pageNumber': number, 'imageSha256': digest(png.read_bytes())}
            text_png = png
            if region := regions.get(str(number)):
                region_prefix = prefix.with_name(prefix.name + '-region')
                run([*render, '-gray', '-x', str(region['x']), '-y', str(region['y']),
                     '-W', str(region['width']), '-H', str(region['height']), str(pdf), str(region_prefix)])
                text_png = region_prefix.with_suffix('.png')
                page['ocrImageSha256'] = digest(text_png.read_bytes())
            output = run(['tesseract', str(text_png), 'stdout', '-l', options['language'], '--tessdata-dir', str(traineddata.parent),
                          '--oem', str(OPTIONS['oem']), '--psm', str(OPTIONS['psm']),
                          '-c', 'preserve_interword_spaces=0'], env=env)
            text = normalized_text(output.stdout.decode('utf-8', errors='strict'))
            prefix.with_suffix('.txt').write_text(text)
            entries.append({**page, 'textSha256': digest(text)})
        for page_file in working.glob('page-*'):
            page_file.replace(directory / page_file.name)
        new_metadata = working / metadata.name
        new_metadata.write_text(json.dumps({'inputs': inputs, 'pages': entries}, ensure_ascii=False, indent=2) + '\n')
        new_metadata.replace(metadata)
    return result(inputs, entries, directory)


def result(inputs, entries, directory):
    pages = [''] * max(inputs['pageNumbers'])
    for page in entries:
        pages[page['pageNumber']-1] = (directory / ('page-%03d.txt' % page['pageNumber'])).read_text()
    text = '\n'.join(page for page in pages if page)
    enough_text = len(re.findall(r"\b[\w][\w'-]*\b", text)) >= 100
    if inputs['options']['language'] == 'jpn':
        enough_text = len(re.findall(r'[\u3040-\u30ff\u3400-\u9fff]', text)) >= 500
    if not enough_text or '\ufffd' in text:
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
    japanese = extracted['ocr']['options']['language'] == 'jpn'
    for visible, actual in zip(evidence, selected):
        roles, quotes = visible.get('roles'), visible.get('quotes')
        if (any(visible.get(k) != actual.get(k) for k in ('pageNumber','imageSha256','textSha256','ocrImageSha256'))
                or not isinstance(roles, list) or not roles or len(set(roles)) != len(roles)
                or not set(roles).issubset({'title','hardware','objective','mechanics'})
                or not isinstance(quotes, dict) or set(quotes) != set(roles)):
            raise ValueError('manual-ocr-visible-page-hash-or-role-mismatch')
        page = extracted['pages'][actual['pageNumber']-1]
        for role in roles:
            quote = quotes[role]
            if (not isinstance(quote, str) or not quote or quote not in page
                    or (role in {'objective','mechanics'} and (len(re.findall(r'[\u3040-\u30ff\u3400-\u9fff]', quote)) < 16
                        if japanese else len(quote.split()) < 8))
                    or (role == 'title' and (quote != identity.get('titleQuote')
                        or actual['pageNumber'] != identity.get('titlePageNumber')
                        or actual['textSha256'] != identity.get('titlePageTextSha256')))
                    or (role == 'hardware' and quote != identity.get('platformQuote'))):
                raise ValueError('manual-ocr-visible-page-identity-or-narrative-quote-mismatch')
            found.add(role)
    if found != {'title','hardware','objective','mechanics'}:
        raise ValueError('manual-ocr-title-hardware-objective-mechanics-must-be-visually-reviewed')
    return True
