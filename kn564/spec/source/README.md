# Protocol and SAP

The protocol and SAP are one combined document, protocol 564-04 (13-Oct-2020) with the supplemental SAP (22-Dec-2020).
ClinicalTrials.gov publishes it, and no copy is kept here:

- [Protocol and SAP (PDF)](https://cdn.clinicaltrials.gov/large-docs/34/NCT03142334/Prot_SAP_000.pdf)
- [Study record NCT03142334](https://clinicaltrials.gov/study/NCT03142334)

`manifest.json` records the link, page count and SHA-256 of the PDF. Findings in
`../review/findings.json` cite its PDF page numbers. To check every quotation
against the published PDF, run from the repository root:

```bash
python .github/scripts/check_protocol_quotes.py kn564
```

Review the protocol amendment, SAP/supplemental SAP and analysis cutoff in
`../review/findings.json` before selecting a definitive analysis version.
