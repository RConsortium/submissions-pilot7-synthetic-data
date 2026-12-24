# Submission Pilot 5 ADaM derivations

Python runs the [yamaa project](../../spec/yamaa/project.yaml):
ADSL -> ADAE -> ADADAS -> ADTTE -> ADLBC.
The yamaa release is pinned in [python/requirements.txt](python/requirements.txt).

Run the commands below from the repository root.

## Setup

Python 3.12+ is required. Install yamaa and the comparison tools:

```bash
python -m pip install -r submission-pilot5/program/adam/python/requirements.txt
```

## Run and compare

```bash
python submission-pilot5/program/adam/python/run.py
```

This writes `submission-pilot5/data/adam/<dataset>-yamaa.parquet`.
Compare the outputs with the official references:

```bash
python submission-pilot5/program/adam/python/compare.py
```

## Define-XML

[DEFINE.md](DEFINE.md) documents Define-XML 2.1 generation from this same
project and these same dataset specs. The shared generator validates XML
and reports all differences from the published Define-XML 2.0. Generation
and data checks can pass while the strict reproduction check is `incomplete`.
