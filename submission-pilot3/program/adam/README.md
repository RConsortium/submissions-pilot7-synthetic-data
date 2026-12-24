# Submission Pilot 3 ADaM derivations

Python runs the [yamaa project](../../spec/yamaa/project.yaml):
ADSL -> ADAE -> ADADAS -> ADTTE -> ADLBC.
The yamaa release is pinned in [python/requirements.txt](python/requirements.txt).

Run the commands below from the repository root.

## Setup

Python 3.12+ is required. Install yamaa and the comparison tools:

```bash
python -m pip install -r submission-pilot3/program/adam/python/requirements.txt
```

The optional R planning generator requires R 4.2+ and `arrow`
(`install.packages("arrow")`).

## Run and compare

Generate the planning lookup, in Python or R, then the datasets:

```bash
python submission-pilot3/program/adam/python/make_plan.py
# or: Rscript --vanilla submission-pilot3/program/adam/R/make_plan.R
python submission-pilot3/program/adam/python/run.py
```

This writes `submission-pilot3/data/adam/<dataset>-yamaa.parquet`.
Compare the outputs with the official references:

```bash
python submission-pilot3/program/adam/python/compare.py
```

## Define-XML

[DEFINE.md](DEFINE.md) documents Define-XML 2.1 generation from this same
project and these same dataset specs. The shared generator validates XML
and reports all differences from the published Define-XML 2.0. Generation
and data checks can pass while the strict reproduction check is `incomplete`.
