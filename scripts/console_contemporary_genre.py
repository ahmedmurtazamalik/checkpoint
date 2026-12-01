"""Replay the archived contemporary genre card for an exact Game Boy product."""

import hashlib
import subprocess


KIND = 'archived-contemporary-genre-card'
FAMICOM_KIND = 'archived-exact-original-genre-card'
JUMP_TITLE = 'Famicom Jump II: Saikyō no Shichinin'
JUMP_CATALOG = 'https://www.famitsu.com/game/title/5060/page/1'
JUMP_HEADER = 'ファミコンジャンプII 最強の7人(FC)の関連情報'
WIZARDS = 'Wizards & Warriors X: The Fortress of Fear'
RAZE = 'https://retrocdn.net/images/e/e0/Raze_UK_04.pdf#page=73'
GENRES = ['Arcade Adventure']
CARD = '•ACCLAIM • ARCADE ADVENTURE'


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def raze_page(path):
    """Extract the visually checked lower review on printed page 73."""
    command = ['pdftotext', '-f', '73', '-l', '73', '-layout', '-x', '35', '-y', '485', '-W', '680', '-H', '430']
    return subprocess.run([*command, str(path), '-'], check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=20).stdout.decode()


def supporting_proof(game, data, box, maintained, root):
    if game.get('id') == 'wikidata-Q4893630':
        return famicom_jump_proof(game, data, box, maintained, root)
    if (not maintained or maintained['value'] != GENRES or game.get('name') != WIZARDS or game.get('year') != 1990
            or game.get('platforms') != ['Game Boy'] or data.get('title') != WIZARDS or box.get('title') != WIZARDS
            or box.get('genre')):
        return None
    proofs = [proof for proof in maintained['evidence'] if proof.get('kind') == KIND]
    if len(proofs) != 1:
        return None
    proof = proofs[0]
    try:
        artifact = proof['primaryArtifact']
        raw_dir = (root / '.cache/console-expansion-3/supplemental/raw').resolve()
        relative = '.cache/console-expansion-3/supplemental/raw/' + digest(RAZE)[:24] + '-' + artifact['rawSha256'][:12] + '.pdf'
        path = (root / relative).resolve()
        if (proof['field'] != 'genres' or proof['genres'] != GENRES or proof['metadataOnly'] is not True
                or not proof['basis'] or proof['sourceUrl'] != RAZE or proof['sourceKind'] != 'archived-contemporary-genre-card'
                or proof['sourceRevision'] != 'Raze February 1991, page 73'
                or proof['exactProductRevision'] != data['lastRevisionId'] or proof['exactProductSha256'] != data['revisionWikitextSha256']
                or proof['sourceSha256'] != artifact['rawSha256'] or proof['excerpt'] != 'ARCADE ADVENTURE'
                or artifact['sourceUrl'] != RAZE or artifact['path'] != relative or artifact['page'] != 73
                or artifact['extractor'] != 'pdftotext-printed-page-73-lower-review-v1'
                or not path.is_relative_to(raw_dir) or digest(path.read_bytes()) != artifact['rawSha256']):
            return None
        text = raze_page(path)
        if (artifact['textSha256'] != digest(text) or proof['sectionSha256'] != artifact['textSha256']
                or not text.startswith('FORTRESS\n') or 'OFFEA' not in text
                or text.count(CARD) != 1 or '& Warriors game on the Game Boy' not in text):
            return None
        return proof
    except (KeyError, TypeError, ValueError, OSError, AttributeError, subprocess.SubprocessError):
        return None


def famicom_jump_proof(game, data, box, maintained, root):
    if (not maintained or maintained['value'] != ['RPG'] or game.get('name') != JUMP_TITLE
            or game.get('year') != 1991 or game.get('platforms') != ['NES']
            or data.get('title') != JUMP_TITLE or box.get('title') != JUMP_TITLE
            or box.get('genre') != '[[Action role-playing game]]'):
        return None
    proofs = [proof for proof in maintained['evidence'] if proof.get('kind') == FAMICOM_KIND]
    if len(proofs) != 1:
        return None
    proof = proofs[0]
    try:
        artifact = proof['primaryArtifact']
        raw_dir = (root / '.cache/console-expansion-3/supplemental/raw').resolve()
        path = (raw_dir / (digest(JUMP_CATALOG)[:24] + '-' + artifact['rawSha256'][:12] + '.html')).resolve()
        if (not path.is_relative_to(raw_dir) or root / artifact['path'] != path
                or proof['field'] != 'genres' or proof['genres'] != ['RPG'] or proof['metadataOnly'] is not True
                or not proof['basis'] or proof['sourceUrl'] != JUMP_CATALOG or proof['sourceKind'] != FAMICOM_KIND
                or proof['exactProductRevision'] != data['lastRevisionId'] or proof['exactProductSha256'] != data['revisionWikitextSha256']
                or proof['fieldSha256'] != digest(box['genre']) or proof['sourceSha256'] != artifact['rawSha256']
                or proof['excerpt'] != 'ジャンルRPG' or artifact['sourceUrl'] != JUMP_CATALOG):
            return None
        from console_metadata_quality import extract_supplemental_html
        raw = path.read_bytes()
        page = extract_supplemental_html(raw)
        text = page['text']
        if (digest(raw) != artifact['rawSha256'] or digest(text) != proof['sectionSha256']
                or page['headings'][:1] != [JUMP_HEADER] or text.count(proof['excerpt']) != 1
                or '発売日1991年12月2日' not in text or 'メーカーバンダイ' not in text):
            return None
        return proof
    except (KeyError, TypeError, ValueError, OSError, AttributeError):
        return None
