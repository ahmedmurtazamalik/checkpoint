from pathlib import Path
import copy
import datetime
import importlib.util
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import console_manual_ocr as ocr
import console_metadata_quality as quality
spec=importlib.util.spec_from_file_location('manual_ocr_independent_audit',ROOT/'scripts/audit-console-expansion-3.py')
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)


def pdf(lines):
    # Small genuine vector PDF fixture; no OCR result is supplied to extraction.
    content='BT /F1 12 Tf 40 750 Td 18 TL\n'+'\n'.join(('('+line.replace('\\','\\\\').replace('(','\\(').replace(')','\\)')+') Tj T*')for line in lines)+'\nET\n'
    objects=[b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
             b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
             b'<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>',
             ('<< /Length '+str(len(content.encode()))+' >>\nstream\n'+content+'endstream').encode()]
    raw=b'%PDF-1.4\n';offsets=[0]
    for index,obj in enumerate(objects,1):
        offsets.append(len(raw));raw+=str(index).encode()+b' 0 obj\n'+obj+b'\nendobj\n'
    start=len(raw);raw+=b'xref\n0 6\n0000000000 65535 f \n'+b''.join(('%010d 00000 n \n'%n).encode()for n in offsets[1:])
    return raw+('trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n'+str(start)+'\n%%EOF\n').encode()


@unittest.skipUnless(shutil.which('tesseract')and shutil.which('pdftoppm'),'fixed OCR executables unavailable')
class ManualOCRTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory=tempfile.TemporaryDirectory()
        cls.raw=pdf(['Example Manual','Nintendo Entertainment System',
            'Guide the hero through levels and rescue every captive.',
            'Press the jump button to cross gaps and avoid enemies.']+
            ['Collect keys to open doors and reach the next stage.']*12)
        cls.extracted=ocr.extract_manual_ocr(cls.raw,[1],cache_root=cls.directory.name)
        page=cls.extracted['ocr']['pages'][0]
        cls.record={'kind':'official-manual','origin':'manual-source-review','artifactKind':'original-pdf-ocr',
            'rawSha256':ocr.digest(cls.raw),'extractionToolVersion':cls.extracted['toolVersion'],'ocr':cls.extracted['ocr'],
            'identity':{'titleQuote':'Example Manual','platformQuote':'Nintendo Entertainment System',
                'titlePageNumber':1,'titlePageTextSha256':page['textSha256'],
                'ocrVisualReview':{'reviewedBy':'Codex','reviewedAt':'2026-11-23','method':ocr.METHOD,'pages':[
                    {**page,'roles':['title','hardware','objective','mechanics'],'quotes':{
                        'title':'Example Manual','hardware':'Nintendo Entertainment System',
                        'objective':'Guide the hero through levels and rescue every captive.',
                        'mechanics':'Press the jump button to cross gaps and avoid enemies.'}}]}}}

    @classmethod
    def tearDownClass(cls):cls.directory.cleanup()

    def check_both(self,record,extracted=None):
        extracted=extracted or self.extracted
        ocr.validate_visual_review(record,extracted,cutoff=datetime.date(2026,11,23))
        audit.audit_manual_ocr_pages(record,extracted)

    def rejected_by_both(self,record,extracted=None):
        for check in (lambda:ocr.validate_visual_review(record,extracted or self.extracted,cutoff=datetime.date(2026,11,23)),
                      lambda:audit.audit_manual_ocr_pages(record,extracted or self.extracted)):
            with self.assertRaises(ValueError):check()

    def test_actual_pdf_and_cached_page_bytes_reproduce(self):
        self.check_both(self.record)
        again=ocr.extract_manual_ocr(self.raw,[1],cache_root=self.directory.name)
        self.assertEqual(self.extracted,again)
        self.assertIn('Collect keys to open doors',again['text'])
        self.assertFalse(again['headings'])

    def test_wrong_artifact_blank_pdf_and_missing_physical_page_fail(self):
        for raw,pages in ((b'<html>Example Manual</html>',[1]),(pdf([]),[1]),(self.raw,[2])):
            with self.subTest(pages=pages,raw=raw[:10]),self.assertRaises(ValueError):
                ocr.extract_manual_ocr(raw,pages,cache_root=self.directory.name)

    def test_no_ocr_pdf_extractor_still_rejects_non_pdf(self):
        with self.assertRaises(ValueError):quality.extract_supplemental_pdf(b'not a PDF')

    def test_changed_raw_pdf_cannot_reuse_prior_visual_approval(self):
        changed=ocr.extract_manual_ocr(self.raw+b'% changed original artifact\n',[1],cache_root=self.directory.name)
        self.assertNotEqual(changed['ocr']['rawSha256'],self.extracted['ocr']['rawSha256'])
        self.rejected_by_both(self.record,changed)

    def test_changed_page_hash_rule_and_wrong_identity_page_fail(self):
        records=[]
        r=copy.deepcopy(self.record);r['identity']['ocrVisualReview']['pages'][0]['imageSha256']='0'*64;records.append(r)
        r=copy.deepcopy(self.record);r['identity']['titlePageNumber']=2;records.append(r)
        r=copy.deepcopy(self.record);r['ocr']['options']['dpi']=72;records.append(r)
        r=copy.deepcopy(self.record);r['identity']['ocrVisualReview']['pages'][0]['roles'].remove('mechanics');records.append(r)
        r=copy.deepcopy(self.record);r['identity']['ocrVisualReview']['pages'][0]['quotes']['hardware']='PlayStation 2';records.append(r)
        r=copy.deepcopy(self.record);r['identity']['ocrVisualReview']['reviewedAt']='2026-11-24';records.append(r)
        for r in records:
            with self.subTest(record=r):self.rejected_by_both(r)


if __name__=='__main__':unittest.main()
