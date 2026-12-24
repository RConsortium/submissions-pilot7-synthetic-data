"""Compare quoted protocol and SAP passages with the PDFs on ClinicalTrials.gov.

The repository links to those PDFs and keeps no copy, so this check downloads
them. Run it on demand after changing a citation in spec/review/findings.json;
the study build checks only that each cited document and page exists.
"""

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import urllib.request

from synthetic_evidence import check_citations, source_documents

ROOT = Path(__file__).resolve().parents[2]


def comparable(text):
    """Drop spacing, hyphens and bullets, which PDF text extraction does not keep."""
    text = text.replace('\u2019', "'").replace('\u2018', "'")
    return re.sub(r'[\s\u2022\u25cf\uf0b7\u2010-\u2014\u00ad-]+', '', text).lower()


def misquoted(review, pages):
    """Findings whose quotation is not on the cited page of the document."""
    return [f"{finding['id']}: page {citation['page']} of {citation['document']} does not hold the quotation"
            for finding in review['findings'] for citation in finding['citations']
            if comparable(citation['quote']) not in comparable(pages[citation['document']][citation['page'] - 1])]


def published_pages(document):
    from pypdf import PdfReader

    with urllib.request.urlopen(document['url'], timeout=60) as response:
        content = response.read()
    if hashlib.sha256(content).hexdigest() != document['sha256']:
        raise ValueError(f"{document['url']} is not the PDF that manifest.json records")
    pages = [page.extract_text() for page in PdfReader(io.BytesIO(content)).pages]
    if len(pages) != document['pages']:
        raise ValueError(f"{document['url']} has {len(pages)} pages, not {document['pages']}")
    return pages


def main():
    studies = list(json.loads((ROOT / '.github/synthetic-studies.json').read_text()))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study', nargs='*', help='default: ' + ' '.join(studies))
    errors = 0
    for study in parser.parse_args().study or studies:
        documents = source_documents(ROOT, study)
        review = json.loads((ROOT / study / 'spec/review/findings.json').read_text())
        check_citations(review, documents)
        found = misquoted(review, {d['id']: published_pages(d) for d in documents})
        quotations = sum(len(finding['citations']) for finding in review['findings'])
        print(*found, f'{study}: {quotations} quotation(s), {len(found)} error(s).', sep='\n')
        errors += len(found)
    return int(errors > 0)


if __name__ == '__main__':
    sys.exit(main())
