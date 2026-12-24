# Licensing and third-party material

Original Pilot 7 code and documentation are licensed under the [MIT
License](LICENSE). Study data and third-party material are explicitly excluded
from that grant. A repository-level MIT label does not describe every file.

## Scope of the MIT grant

The MIT grant covers original Pilot 7 programs, scripts, tests, workflow
configuration, derivation specifications, and documentation. It does not
replace existing third-party notices or grant rights in imported content.

Study datasets are excluded regardless of format, location, or whether they
are reference, synthetic, or derived datasets. This includes study `data/`
folders, data archives, and data-bearing outputs in `tlf/`, `log/`, or archived
study output folders. Copied study documents, reference metadata (including
Define-XML and imported spreadsheets), and extracts from third-party sources
are also excluded. Original code in a study folder remains covered by MIT.
Two groups of data are the exceptions, under MIT terms of their own:

- the CAR-T data; see [CAR-T OpenClinica data](#car-t-openclinica-data);
- the simulated data in `kn189/`, `kn564/`, and five archived studies; see
  [Simulated study data](#simulated-study-data).

A separate, explicit data license or permission is needed to establish reuse
rights where no existing data license applies.

## CDISC pilot data and reference material

Credit: CDISC SDTM/ADaM Pilot Project, study CDISCPILOT01, published by
[CDISC](https://github.com/cdisc-org/sdtm-adam-pilot-project).

The following paths contain imported CDISC pilot material or data from later
pilots that use the same study. They are not relicensed under MIT:

| Study | Data and imported references | Source |
| --- | --- | --- |
| CDISC Pilot 01 | `cdiscpilot01/data/`, `cdiscpilot01/spec/define/`, `cdiscpilot01/spec/source/` | [CDISC pilot repository](https://github.com/cdisc-org/sdtm-adam-pilot-project); the SAP and `programs/pilot6/` come from the [Pilot 6 repository](https://github.com/RConsortium/submissions-pilot6-adams-tlfs) |
| Submission Pilot 3 | `submission-pilot3/data/`, `submission-pilot3/spec/define/`, `submission-pilot3/spec/source/` | [Development repository](https://github.com/RConsortium/submissions-pilot3-adam/tree/main/submission), [submission package](https://github.com/RConsortium/submissions-pilot3-adam-to-fda) |
| Submission Pilot 5 | `submission-pilot5/data/`, `submission-pilot5/spec/define/`, `submission-pilot5/spec/source/` | [Dataset-JSON submission package](https://github.com/RConsortium/submissions-pilot5-datasetjson/tree/main/pilot5-submission); `spec/source/` comes from the [FDA submission package](https://github.com/RConsortium/submissions-pilot5-datasetjson-to-fda) |
| Submission Pilot 6 | `submission-pilot6/data/`, `submission-pilot6/spec/define/`, `submission-pilot6/spec/pilot6-specs.xlsx` | [Pilot 6 repository](https://github.com/RConsortium/submissions-pilot6-adams-tlfs); SDTM and ADaM data are staged from its DVC snapshot |
| Archived CDISC references | Formerly `.archieve/cdiscpilot1_simulation/reference/`; retained only in Git history at [`d65c7cb`](https://github.com/RConsortium/submissions-pilot7-synthetic-data/tree/d65c7cb350fdf0bc10fafcaac98bbfa50027278b/.archieve/cdiscpilot1_simulation/reference) | CDISC Pilot 01 study report and extracted tables and figures |

CDISC-origin content remains subject to CDISC's published terms; additional
upstream rights and notices may apply to later-pilot contributions. See the
[upstream terms](https://github.com/cdisc-org/sdtm-adam-pilot-project/blob/667511d4b183871d74392ba691c935c38d431d39/README.md)
and [disclaimer PDF](https://github.com/cdisc-org/sdtm-adam-pilot-project/blob/667511d4b183871d74392ba691c935c38d431d39/CDISC.Pilot%20Project%20Data.Website%20Disclaimer.v1.pdf).
A local copy of the published notice is retained in
[LICENSE-CDISC.txt](LICENSE-CDISC.txt).

CDISC's terms prohibit misleading users about the data, modifying or altering
the data, unlawful uses, use to compete with CDISC, distribution or sublicensing
for a fee, and distribution or sublicensing without attribution to CDISC.
They also prohibit allowing or assisting third parties to do these things.
The full notice controls; this paragraph is a summary, not a new license.

Some reference datasets in this repository have already been converted from
XPT or Dataset-JSON to Parquet. This licensing notice does not establish that
those conversions, further derivations, or redistribution are authorized.
Attribution and exclusion from MIT do not waive CDISC's restrictions. Obtain
written clarification or permission from CDISC for uses not clearly permitted,
including format conversions or redistribution of converted datasets.

## CAR-T OpenClinica data

`cart-t/data/odm/car-t-openclinica.xml` is a synthetic OpenClinica ODM 1.3
test export (protocol CART2020). It was committed in `32f4ba9` together with an
[MIT notice](cart-t/LICENSE-OpenClinica.txt), copyright 2025 OpenClinica.
`cart-t/LICENSE-OpenClinica.txt` keeps that notice byte for byte.

The following are distributed under those MIT terms:

- the source XML in `cart-t/data/odm/`;
- the SDTM and ADaM datasets derived from it, whether committed under
  `cart-t/data/sdtm/` and `cart-t/data/adam/` or produced by a build (Parquet,
  XPT, Define-XML, the native item table and QC evidence);
- the datasets of the earlier R implementation, preserved in Git history at
  [`c46bbef`](https://github.com/RConsortium/submissions-pilot7-synthetic-data/tree/c46bbefcf00c6f9af9d1cc9b25ec5827a4315ff2/.archieve/cart-t/data), and the row counts and
  metrics frozen from them in `cart-t/spec/review/archive-baseline.json`.

Pilot 7 contributions to these derived datasets are also licensed under the
root [MIT License](LICENSE). When redistributing any of them, keep both the
OpenClinica notice and the root MIT notice, for example by copying
`cart-t/LICENSE-OpenClinica.txt` and `LICENSE` beside the data. The CI
`cart-t-standardization` artifact includes both, together with this file.

The derived datasets are a review draft, not submission-ready data, and have
no independent reference or human statistical sign-off. This section records
the project's reading of the OpenClinica notice; it is not legal advice.

## Simulated study data

The data of the simulated studies are licensed under MIT. KN189 and KN564 each
have their own notice:

| Study | Notice | Data covered | Excluded |
| --- | --- | --- | --- |
| KN189 | [`kn189/LICENSE`](kn189/LICENSE) | ODM archive in `kn189/data/odm/` and everything derived from it | `kn189/spec/source/` |
| KN564 | [`kn564/LICENSE`](kn564/LICENSE) | ODM archive in `kn564/data/odm/` and everything derived from it | `kn564/spec/source/` |

"Everything derived from it" covers the SDTM and ADaM datasets, whether
committed or produced by a build (Parquet, XPT, Define-XML), including the
copies in the study ZIP files on the project website. Those ZIP files also hold
the excluded protocol and SAP copies. When redistributing the data, keep the
study's `LICENSE` with them.

The same MIT terms cover the simulated data of five archived studies, as they
stand in Git history at commit `195722c`. They have no notice of their own; keep
the root [LICENSE](LICENSE) with any copy:

| Archived study | Data covered | Excluded |
| --- | --- | --- |
| [CWMM-LAA1](https://github.com/RConsortium/submissions-pilot7-synthetic-data/tree/195722c091f64880d48c139f95fb06df918c86ac/.archieve/CWMM-LAA1) | `output/` | `data-raw/` |
| [EIDD-2801](https://github.com/RConsortium/submissions-pilot7-synthetic-data/tree/195722c091f64880d48c139f95fb06df918c86ac/.archieve/EIDD-2801) | Data the pipeline generates | `edc/crf_json/` |
| [ARA06](https://github.com/RConsortium/submissions-pilot7-synthetic-data/tree/195722c091f64880d48c139f95fb06df918c86ac/.archieve/ara06) | Data the pipeline generates | `edc/metadata/intake/` |
| [CATH](https://github.com/RConsortium/submissions-pilot7-synthetic-data/tree/195722c091f64880d48c139f95fb06df918c86ac/.archieve/cath) | `odm/odm.xml` and data the pipeline generates | `edc/metadata/intake/` |
| [RAVE](https://github.com/RConsortium/submissions-pilot7-synthetic-data/tree/195722c091f64880d48c139f95fb06df918c86ac/.archieve/rave) | Data the pipeline generates | `edc/metadata/intake/` |

"Data the pipeline generates" covers the raw forms, SDTM, ADaM and TLF outputs of
the archived code, including copies in Git history.

EIDD-2801 has its own simulator. The other data were generated with the
[clinical-trial-ipd-sim](https://github.com/RConsortium/pharma-skills/tree/main/clinical-trial-ipd-sim)
skill. None are records of participants in the original trials (NCT02578680,
NCT03142334, NCT06230523, NCT04392219, NCT00837434, NCT00789880, NCT00104299).
Say that the data are simulated when you publish or share them. This is a
request, not a license condition.

The skill is MIT-licensed, Copyright (c) 2026 Keiji AI, Erick Scott, Joshua
Chen. The `index.html` in the KN189 and KN564 archives is built from its page
template, so those two notices also carry that copyright line. It also applies to
the archived CATH `odm/DAG.md`, which shares text with the skill's CATH example.

The MIT grant does not cover:

- anything in the Excluded columns: protocol and SAP copies, the vendored
  EIDD-2801 CRF templates, trial registry records, published results, and the
  journal appendix in the RAVE folder;
- text quoted from those sources elsewhere, such as in `spec/review/`,
  `DAG.md` or `CRF_spec.md`;
- rights of others in terminologies and instruments that the data name, such
  as MedDRA, CTCAE, EORTC QLQ-C30, EQ-5D, FKSI-DRS, HAQ-DI and BVAS/WG.

This section records the project's reading; it is not legal advice.

## PHMPT reproduction

`phmpt/` and `docs/phmpt/` publish yamaa specifications, scripts and results
for four COVID-19 vaccine trials whose submissions FDA released on
[phmpt.org](https://phmpt.org/). They were developed in a private repository
until 2026-11-27 and in Pilot 7 since, and hold no PHMPT material: no
submitted dataset, define, program or document, and no participant-level
value. The scripts fetch those inputs from phmpt.org when run; what they fetch
keeps its own rights and is not covered by this repository's license. The
published specifications keep the values a reproduction must hold (variable
names, labels, codelist values) and replace the received defines' method and
origin texts with a placeholder.

The code, specifications and generated pages in these folders are original
work under the root MIT License, except the JMP reader
`phmpt/scripts/convert_jmp.py`, a port of third-party MIT code (see [Other
third-party notices](#other-third-party-notices)). `phmpt/NOTICE.md` repeats
this in the folder, and `.github/scripts/check_phmpt_bundle.py` checks every
change to them: an allowlist of paths with no data or document files, ASCII
text, a closed schema for `docs/phmpt/evidence.json`, and no subject
identifier pattern of the four studies. The export runs the same check with the data at
hand, adding every subject identifier and a comparison with the sponsors'
programs and defines. This section records the project's reading; it is not
legal advice.

## Other third-party notices

- Define-XML stylesheets under `cdiscpilot01/spec/define/` and
  `submission-pilot3/spec/define/` are retained unchanged from the submission
  packages identified by each study's `spec/source/manifest.json`.
  Their original copyright and license notices are preserved. Pilot 5 reuses
  the identical retained Pilot 3 stylesheets; each manifest records the
  corresponding upstream source. These imported files are not original Pilot 7
  code and are not relicensed by the root license. `define2-0-0.xsl` carries its
  own MIT notice, Copyright (c) 2013-2018 Lex Jansen.
- The ADaM programs in each pilot's `spec/source/programs/` are unchanged copies,
  kept as evidence for derivation reviews. Pilot 7 does not run them. They are not
  original Pilot 7 code and are not relicensed under MIT. Each study's
  `spec/source/manifest.json` pins their source:
  - `submission-pilot3/spec/source/programs/`: the submission package publishes no
    license; the [Pilot 3 development repository](https://github.com/RConsortium/submissions-pilot3-adam)
    publishes the same files under GPL-3.0.
  - `submission-pilot5/spec/source/programs/`: from the [Pilot 5 FDA submission
    package](https://github.com/RConsortium/submissions-pilot5-datasetjson-to-fda),
    under GPL-3.0.
  - `cdiscpilot01/spec/source/programs/pilot6/`: from the Pilot 6 repository, which
    publishes no license.
  - `cdiscpilot01/spec/source/programs/adae.sas`: from the CDISC pilot repository,
    under [CDISC's terms](#cdisc-pilot-data-and-reference-material).

  Keep [LICENSE-GPL-3.0.txt](LICENSE-GPL-3.0.txt) with any copy of the Pilot 3 or
  Pilot 5 programs.
- `.github/schemas/cdisc/` holds unchanged CDISC Define-XML schemas under their own
  [MIT notice](.github/schemas/cdisc/LICENSE).
- `docs/overrides/partials/header.html` is adapted from [MkDocs
  Material](https://github.com/squidfunk/mkdocs-material), Copyright (c) 2016-2025
  Martin Donath, MIT License. The file retains that notice in full.
- The earlier CAR-T R implementation, formerly `.archieve/cart-t/`, remains in
  Git history at [`c46bbef`](https://github.com/RConsortium/submissions-pilot7-synthetic-data/tree/c46bbefcf00c6f9af9d1cc9b25ec5827a4315ff2/.archieve/cart-t) under its
  OpenClinica MIT notice. Removing it from the tree does not change that license
  or its copyright attribution. See [CAR-T OpenClinica data](#car-t-openclinica-data)
  for the data it covers.
- `docs/stylesheets/extra.css` retains the [yamaa MIT
  notice](docs/stylesheets/LICENSE-yamaa.txt).
- `phmpt/scripts/convert_jmp.py` is a Python port of the reader in
  [JMPReader.jl](https://github.com/jaakkor2/JMPReader.jl) (commit `9fd68aa`),
  Copyright (C) 2024 Jaakko Ruohio, MIT License. The file retains that
  copyright and permission notice in full; Pilot 7's changes are under the
  root MIT License.
- `submission-pilot6/program/adam/upstream/` holds unchanged R programs and
  utilities from the [Pilot 6 repository](https://github.com/RConsortium/submissions-pilot6-adams-tlfs),
  which publishes no license. They are not original Pilot 7 code, are not
  relicensed under MIT, and retain their original rights.
- Other imported protocols, publications, registry extracts, and reference
  documents, including those of the archived studies kept only in Git history
  (formerly in `.archieve/`), retain their original rights and any applicable
  terms. Public availability alone is not a data license.

## Reuse and contributions

When distributing original Pilot 7 code, retain the MIT copyright and
permission notice. If also including third-party material, retain its notices,
attribution, and applicable terms, and establish permission for that use.
Describe a combined distribution as MIT-licensed code with separately governed
data; do not label the entire bundle as MIT-only.

Contribute only material you have the right to provide. Identify imported data
or reference content by source, affected paths, and applicable terms. New
original code and documentation contributions are intended to use MIT; this
does not change the terms of pre-existing third-party material or supply a
missing data permission.
