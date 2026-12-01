from pathlib import Path
import sys
import json
import unittest
import importlib.util

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from console_supplement_web import extract_supplemental_web
spec = importlib.util.spec_from_file_location('web_receipt_audit', Path(__file__).resolve().parents[1] / 'scripts/audit-console-expansion-3.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class WebSupplementTests(unittest.TestCase):
    def receipt(self):
        url = 'https://example.com/game'
        body = ' '.join(['Players guide the hero through missions and rescue captives.'] * 12)
        return {'provider': 'openai-web', 'sourceUrl': url, 'request': {'open': [{'ref_id': url}]},
                'responseText': 'Example Review (' + url + ')\nSource: open({"ref_id":"' + url + '","lineno":null}); Total lines: 3\nL0: # Example Review\nL1: For 【1†PlayStation 2†example.com】\nL2: ' + body}

    def test_actual_lines_and_identity_metadata_are_reproduced(self):
        result = extract_supplemental_web(json.dumps(self.receipt()).encode())
        self.assertEqual(result['title'], 'Example Review')
        self.assertEqual(result['headings'], ['Example Review'])
        self.assertIn('For PlayStation 2', result['text'])
        self.assertNotIn('Total lines', result['text'])

    def test_line_wrapped_title_keeps_exact_retrieval_identity(self):
        receipt = self.receipt()
        receipt['responseText'] = receipt['responseText'].replace('Example Review (', '\n      Example Review\n     (', 1)
        result = extract_supplemental_web(json.dumps(receipt).encode())
        self.assertEqual(result['title'], 'Example Review')
        self.assertEqual(result['finalUrl'], receipt['sourceUrl'])
        receipt['request']['open'][0]['ref_id'] = 'https://other.example/game'
        with self.assertRaises(ValueError):
            extract_supplemental_web(json.dumps(receipt).encode())

    def test_other_urls_foreign_receipts_and_sparse_errors_fail(self):
        for field, value in [('provider', 'unverified'), ('sourceUrl', 'https://other.example/game'),
                             ('responseText', 'Failed to fetch the page')]:
            receipt = self.receipt(); receipt[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                extract_supplemental_web(json.dumps(receipt).encode())

    def test_response_line_defaults_and_explicit_line_requests(self):
        receipt = self.receipt()
        receipt['responseText'] = receipt['responseText'].replace('"lineno":null', '"lineno":92')
        self.assertEqual(extract_supplemental_web(json.dumps(receipt).encode())['title'], 'Example Review')
        request = receipt['request']['open'][0]
        request['lineno'] = 92
        self.assertEqual(extract_supplemental_web(json.dumps(receipt).encode())['title'], 'Example Review')
        request['lineno'] = 93
        with self.assertRaises(ValueError):
            extract_supplemental_web(json.dumps(receipt).encode())

    def test_short_typemoon_card_requires_a_complete_own_release_block(self):
        url = 'https://typemoon.com/contents/section/game'
        lines = ['フェイト/タイガーころしあむ', '* 対応機種:', 'PSP', '* ジャンル:', 'アクションゲーム',
                 '* リリース:', '2007/09/13', '* 開発:', 'キャビア', '* 発売:', 'カプコン', 'c TYPE-MOON']
        def document(values):
            response = f'フェイト/タイガーころしあむ - TYPEMOON.COM ({url})\nSource: open({json.dumps({"ref_id": url})})\n'
            response += '\n'.join(f'L{index}: {line}' for index, line in enumerate(values))
            return json.dumps({'provider': 'openai-web', 'sourceUrl': url, 'request': {'open': [{'ref_id': url}]},
                               'responseText': response})
        self.assertIn('2007/09/13', extract_supplemental_web(document(lines))['text'])
        with self.assertRaises(ValueError):
            extract_supplemental_web(document([line for line in lines if line != '2007/09/13']))

    def search_receipt(self):
        url = 'https://www.example.com/game/'
        body = ' '.join(['Players guide the hero through missions and rescue captives.'] * 12)
        return {'provider':'openai-web','sourceUrl':url,
            'request':{'search_query':[{'q':url,'domains':['example.com']}]},
            'responseText':'Blocked by robots.txt\nExample Review ('+url+')\n'
                'citeturn1search0 [wordlim: 200] This search summary must not become source prose.\n\n'
                '# Example Review\n\nFor PlayStation 2\n\n'+body+'\n'+'-'*80+'\n'
                'Other Review (https://www.example.com/other/)\nciteturn1search1 [wordlim: 200]\n'
                '# Other Review\nUnrelated source text must be excluded.'}

    def test_search_receipt_selects_only_exact_url_headed_document(self):
        result = extract_supplemental_web(json.dumps(self.search_receipt()).encode())
        self.assertEqual(result, audit.audit_indexed_public_document(json.dumps(self.search_receipt()).encode()))
        self.assertEqual(result['toolVersion'], 'openai-search-v1')
        self.assertEqual(result['title'], 'Example Review')
        self.assertEqual(result['headings'], ['Example Review'])
        self.assertNotIn('search summary',result['text'])
        self.assertNotIn('Other Review',result['text'])
        self.assertNotIn('Unrelated',result['text'])

    def test_search_snippets_other_queries_missing_and_ambiguous_documents_fail(self):
        for mutation in ['query','domain','missing','duplicate','snippet','sparse','provider']:
            receipt=self.search_receipt()
            if mutation=='query':receipt['request']['search_query'][0]['q']='Other game'
            if mutation=='domain':receipt['request']['search_query'][0]['domains']=['other.example']
            if mutation=='missing':receipt['sourceUrl']='https://www.example.com/absent/'
            if mutation=='duplicate':receipt['responseText']+='\n'+receipt['responseText']
            if mutation=='snippet':receipt['responseText']=receipt['responseText'].split('# Example Review')[0]
            if mutation=='sparse':receipt['responseText']=receipt['responseText'].replace('Players guide the hero through missions and rescue captives.','')
            if mutation=='provider':receipt['provider']='unverified'
            for reader in [extract_supplemental_web, audit.audit_indexed_public_document]:
                with self.subTest(mutation=mutation, reader=reader.__name__),self.assertRaises(ValueError):
                    reader(json.dumps(receipt).encode())


if __name__ == '__main__':
    unittest.main()
