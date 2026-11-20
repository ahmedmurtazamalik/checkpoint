import json
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ConsoleExpansionFinalizeTests(unittest.TestCase):
    def test_stale_name_cannot_hide_current_copy_but_matching_research_withdraws_it(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            fingerprint = hashlib.sha256(b'original source').hexdigest()
            game = {'id': 'wikidata-Q42', 'name': 'Canonical title', 'year': 1995,
                    'description': 'original source', 'platforms': ['SNES'],
                    'cover': 'https://example.com/art.jpg', 'artworkSource': {'url': 'https://example.com/art'},
                    'metadataQuality': {'quality': {'readyForAuthoring': True, 'holds': []},
                        'reviewedGameplay': {'status': 'ready'},
                        'sourceIdentity': {'sourceUrl': 'https://example.com/game'},
                        'objective': 'Guide the hero through the stages to rescue the villagers.',
                        'objectiveEvidence': [{'sourceUrl': 'https://example.com/game', 'excerpt': 'rescue the villagers'}],
                        'tagEvidence': [], 'modes': []}}
            for name, value in {'baseline.json': [], 'accepted.json': {'entries': [{'game': game}]},
                                'updates.json': {'version': 1, 'entries': []},
                                'quality.json': {'version': 1, 'entries': []}}.items():
                (directory / name).write_text(json.dumps(value))
            good = {'id': game['id'], 'name': game['name'], 'sourceDescriptionSha256': fingerprint, 'status': 'complete'}
            stale = {**good, 'name': 'Superseded regional title'}
            drafts = directory / 'authored.jsonl'
            drafts.write_text(json.dumps(good) + '\n' + json.dumps(stale) + '\n')
            command = [sys.executable, str(ROOT / 'scripts/finalize-console-expansion.py')]
            for option, filename in [('baseline', 'baseline.json'), ('accepted', 'accepted.json'),
                                     ('metadata-reviews', 'updates.json'), ('baseline-quality', 'quality.json'),
                                     ('authored', 'authored.jsonl'), ('output', 'result.json'),
                                     ('quality-output', 'result-quality.json.gz'), ('report', 'report.json')]:
                command += ['--' + option, str(directory / filename)]
            command += ['--target', '1']
            result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            without_review = json.loads((directory / 'accepted.json').read_text())
            without_review['entries'][0]['game']['metadataQuality'].pop('reviewedGameplay')
            (directory / 'accepted.json').write_text(json.dumps(without_review))
            result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(json.loads((directory / 'report.json').read_text())['held'][0]['reason'],
                             'missing-complete-gameplay-source-review')
            (directory / 'accepted.json').write_text(json.dumps({'entries': [{'game': game}]}))
            with drafts.open('a') as handle:
                handle.write(json.dumps({**good, 'status': 'needs_research'}) + '\n')
            result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(json.loads((directory / 'report.json').read_text())['readyTotal'], 0)

    def test_incomplete_target_cannot_publish_a_reviewed_source(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            inputs = {'baseline.json': [], 'accepted.json': {'entries': []},
                      'updates.json': {'version': 1, 'entries': []},
                      'quality.json': {'version': 1, 'entries': []}}
            for name, value in inputs.items():
                (directory / name).write_text(json.dumps(value))
            (directory / 'authored.jsonl').write_text('')
            command = [sys.executable, str(ROOT / 'scripts/finalize-console-expansion.py'),
                       '--baseline', str(directory / 'baseline.json'), '--accepted', str(directory / 'accepted.json'),
                       '--metadata-reviews', str(directory / 'updates.json'), '--baseline-quality', str(directory / 'quality.json'),
                       '--authored', str(directory / 'authored.jsonl'), '--target', '1',
                       '--output', str(directory / 'result.json'), '--quality-output', str(directory / 'result-quality.json.gz'),
                       '--report', str(directory / 'report.json')]
            failed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(failed.returncode, 0)
            self.assertFalse((directory / 'result.json').exists())
            self.assertFalse((directory / 'result-quality.json.gz').exists())
            self.assertEqual(json.loads((directory / 'report.json').read_text())['readyTotal'], 0)
            partial = subprocess.run(command + ['--allow-partial'], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(partial.returncode, 0, partial.stderr)
            self.assertIs(json.loads((directory / 'result.json').read_text())['reviewed'], False)


if __name__ == '__main__':
    unittest.main()
