"""Linked protocol citations name a declared document, a real page and its text."""

import io
import json
import unittest
from unittest import mock

from check_protocol_quotes import ROOT, misquoted, published_pages
from synthetic_evidence import check_citations, source_documents


def register(quote='CR-T \u226560% and CR-E', page=2, document='protocol-sap'):
    return {'findings': [{'id': 'GAP-X', 'citations': [
        {'document': document, 'section': '1', 'page': page, 'quote': quote}]}]}


class ProtocolCitationTests(unittest.TestCase):
    documents = [{'id': 'protocol-sap', 'pages': 2}]
    pages = {'protocol-sap': ['Another page', 'at which CR\u2013T \u2265 60 %\nand C R-E are met']}

    def test_committed_registers_cite_declared_documents(self):
        for study in json.loads((ROOT / '.github/synthetic-studies.json').read_text()):
            review = json.loads((ROOT / study / 'spec/review/findings.json').read_text())
            self.assertTrue(any(finding['citations'] for finding in review['findings']))
            check_citations(review, source_documents(ROOT, study))

    def test_undeclared_documents_and_pages_are_refused(self):
        check_citations(register(), self.documents)
        with self.assertRaisesRegex(ValueError, 'GAP-X: undeclared source document other'):
            check_citations(register(document='other'), self.documents)
        for page in (0, 3):
            with self.assertRaisesRegex(ValueError, f'GAP-X: page {page} is outside'):
                check_citations(register(page=page), self.documents)

    def test_quotations_match_the_cited_page_apart_from_spacing(self):
        self.assertEqual(misquoted(register(), self.pages), [])
        for changed in (register('CR-T \u226565% and CR-E'), register('CR-T <60% and CR-E'), register(page=1)):
            self.assertEqual(len(misquoted(changed, self.pages)), 1)

    def test_a_replaced_pdf_is_refused(self):
        with mock.patch('urllib.request.urlopen', return_value=io.BytesIO(b'%PDF other version')), \
                mock.patch.dict('sys.modules', pypdf=mock.Mock()):
            with self.assertRaisesRegex(ValueError, 'not the PDF that manifest.json records'):
                published_pages({'url': 'https://example.test/a.pdf', 'sha256': '0' * 64, 'pages': 2})


if __name__ == '__main__':
    unittest.main()
