# CDISC Pilot 01 ADaM derivations

Python runs the [yamaa project](../../spec/yamaa/project.yaml).
The project lists all ten datasets in reference Define-XML order, beginning
with ADSL, which supplies the shared subject-level data.
The yamaa release is pinned in [python/requirements.txt](python/requirements.txt).

The same specifications also generate Define-XML 2.0.0 and a comparison with
the published 1.0 reference. See [Define-XML generation and comparison](DEFINE.md)
for commands, coverage and explicit gaps.

Run the commands below from the repository root.

## Setup

Python 3.12+ is required. Install yamaa and the comparison tools:

```bash
python -m pip install -r cdiscpilot01/program/adam/python/requirements.txt
```

## Run and compare

```bash
python cdiscpilot01/program/adam/python/run.py
```

This writes `cdiscpilot01/data/adam/<dataset>-yamaa.parquet`.
Compare the outputs with the official references:

```bash
python cdiscpilot01/program/adam/python/compare.py
```

The ADQSNPIX specification is named `adqsnipx.yaml`; its reference is
`adqsnpix.parquet`. ADQSADAS and ADQSCIBC read SDTM QS and derived ADSL,
with window selection and LOCF implemented in their yamaa specifications.
