# KN564 synthetic analysis development

The source is the unchanged 994-subject ODM archive in `data/odm/`.
The protocol and SAP are one combined document: protocol 564-04 (13-Oct-2020)
and the appended supplemental SAP (22-Dec-2020) of NCT03142334. Read the
[PDF on ClinicalTrials.gov](https://cdn.clinicaltrials.gov/large-docs/34/NCT03142334/Prot_SAP_000.pdf);
no copy is kept here.

Install Python 3.12+ and the pinned dependencies, then run from the
repository root:

```bash
python -m pip install -r kn564/program/adam/python/requirements.txt
python .github/scripts/validate_yamaa.py kn564
```

The structural ODM adapter preserves source values, including fractional
laboratory values whose ODM metadata declares integer. The maintained YAML
in `spec/yamaa/` performs SDTM mappings and ADaM derivations without rounding
those source values. Outputs include Parquet, XPT and separate SDTM/ADaM
Define-XML. Independent XPT read-back checks every cell; both XML documents
are validated against the retained CDISC Define-XML 2.1 XSD.

The measured review record is in `.build/synthetic/kn564/`; its readable
findings are in `log/findings.md`. The authored register is
`spec/review/findings.json`. Review it in the dashboard before analysis use.

Source-summary DFS/OS and assessment-based DFS candidates remain distinct.
Cause-specific survival, BICR sensitivity analyses, COVID sensitivity, and
the complete prespecified PRO analysis lack required data. Week-52 PRO
coverage is checked using the SAP day window, not source nominal labels.
Primary endpoint flags remain missing and `APPRFL=N`. A successful build
is not an independent reference match, regulatory validation, or human sign-off.

Reviewers record and share their assessments in the dashboard. A review does not
resolve a finding; apply approved specification/data changes and rebuild the study.

## License and data use

The simulated ODM archive and every dataset derived from it, committed or
built, are licensed under the [MIT License](LICENSE). Keep that notice with any
copy of the data. Please also say that the data are simulated. The trial
protocol and SAP are excluded. See
[LICENSING.md](../LICENSING.md#simulated-study-data) for scope.
