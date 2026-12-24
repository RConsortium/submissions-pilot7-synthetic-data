# Protocol and SAP

The protocol and SAP are one combined document, amendment 189-12 (31-May-2022).
ClinicalTrials.gov publishes it, and no copy is kept here:

- [Protocol and SAP (PDF)](https://cdn.clinicaltrials.gov/large-docs/80/NCT02578680/Prot_SAP_001.pdf)
- [Study record NCT02578680](https://clinicaltrials.gov/study/NCT02578680)

`manifest.json` records the link, page count and SHA-256 of the PDF. Findings in
`../review/findings.json` cite its PDF page numbers. To check every quotation
against the published PDF, run from the repository root:

```bash
python .github/scripts/check_protocol_quotes.py kn189
```

Review the protocol amendment, SAP/supplemental SAP and analysis cutoff in
`../review/findings.json` before selecting a definitive analysis version.
