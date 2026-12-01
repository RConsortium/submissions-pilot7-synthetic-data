# Methods

How each result is checked, and how the specs that produce it are organised. The five steps, and what AI drafting was given, are on the [overview](index.md#workflow); what the results are counted on is the [analysis set](analysis-set.md). yamaa 0.9.0 (`d8c6947`); terms: [glossary](glossary.md).

## Comparison

Three checks, each answered for every cut that has specs:

- **ADaM datasets.** Does the yamaa spec, run on the submitted SDTM, reproduce the submitted ADaM dataset cell for cell? `scripts/reproduce.py verify`, with `scripts/verify_compare.py`, matches rows on the dataset's keys and compares every cell under the study's [comparison rules](glossary.md#comparison-rules): numbers within 1e-10 and strings with spaces removed, except BNT162-01, compared strictly. Submitted cells FDA redacted to `(b)(6)` under FOIA exemption 6, or holding more than one value, have no value to compare with and are outside the analysis set.
- **Define-XML.** Does the define yamaa composes from those same specs, with a reproduced-mode metadata layer, match the received define element by element? (`scripts/define/compare_define.py`)
- **Define consistency.** Do the sponsor's received define and its submitted datasets agree? This check reads only the sponsor's files; yamaa plays no part (`scripts/define/check_define_data.py`, [define consistency](findings/define-data.md)).

## Specs

Each cut's spec is the executable reproduction. A later cut of a study is a **layer** over the earlier cut's spec (`parent:`) holding only what that cut changes; `scripts/specs/inherit_cut.py` writes a layer only when yamaa resolves it to the same specification as the standalone file it replaces. Beside the layers, `spec/yamaa/resolved/` holds each spec as yamaa composes it from its layers, one file per dataset or helper (`scripts/specs/resolve_specs.py`); read that file to review a dataset's whole spec, and the layers to see where each statement is written. These pages read the resolved specs.

| Cut | Specs | Layers over another cut | Spec lines |
| --- | ---: | ---: | ---: |
| [mRNA-1273-P201 s3-d57](findings/mrna-1273-p201.md#s3-d57) | 15 | 0 | 22,448 |
| [mRNA-1273-P201 s3-add1](findings/mrna-1273-p201.md#s3-add1) | 15 | 14 | 8,751 |
| [mRNA-1273-P301 s3](findings/mrna-1273-p301.md#s3) | 25 | 0 | 61,338 |
| [mRNA-1273-P301 s5](findings/mrna-1273-p301.md#s5) | 19 | 3 | 27,620 |
| [mRNA-1273-P301 s80](findings/mrna-1273-p301.md#s80) | 18 | 10 | 14,517 |
| [BNT162-01 27034](findings/bnt162-01.md#27034) | 7 | 0 | 15,003 |
| [BNT162-01 125742](findings/bnt162-01.md#125742) | 7 | 7 | 9,595 |
| [C4591001 s1](findings/c4591001.md#s1) | 11 | 0 | 42,763 |
| [C4591001 s211-1mth](findings/c4591001.md#s211-1mth) | 11 | 11 | 879 |
| [C4591001 s135](findings/c4591001.md#s135) | 11 | 11 | 962 |
| [C4591001 s211-6mth](findings/c4591001.md#s211-6mth) | 9 | 8 | 3,292 |
| [C4591001 s1-supp](findings/c4591001.md#s1-supp) | 4 | 4 | 1,354 |
| [C4591001 s6](findings/c4591001.md#s6) | 2 | 1 | 785 |
| [C4591001 s1-safety-fa-eff](findings/c4591001.md#s1-safety-fa-eff) | 9 | 9 | 5,033 |
| [C4591001 s1-ia](findings/c4591001.md#s1-ia) | 3 | 2 | 956 |

Three tiers of inheritance keep each statement in one place:

1. **Study base** (`<study>/spec/yamaa/base/`): the project settings, submission metadata and the columns every dataset of the study carries; every spec's chain starts there.
2. **Earlier cut** (`parent: ../../../<cut>/spec/yamaa/<dataset>.yaml`): a later cut's spec states only what the cut changes.
3. **Define layer** (`<cut>/spec/define/`): reproduced-mode metadata over the cut's spec; a later cut whose wrapper or codelists are identical points to the earlier cut's file.

## Standalone specs

A yamaa layer can add or replace members but cannot remove a column or intermediate its parent declares, so a later spec that drops one stays standalone over the study base. These are recorded, with the reason, in `studies.yaml` (`standalone`):

| Cut | Dataset | Why it is not a layer over the earlier cut |
| --- | --- | --- |
| mRNA-1273-P201 s3-add1 | ADARP7D | Rebuilt for the addendum from FACE/SUPPFACE and SUPPVS instead of EX: 33 Day-57 columns and 3 intermediates are gone. |
| mRNA-1273-P301 s80 | ADAE | 57 S5 columns (RTPCRBL, the _ADURN helpers) and the six HO_ICU intermediates are not in S80. |
| mRNA-1273-P301 s80 | ADAR1 | ADAR1 keeps the LOCAL rows of this cut's ADAR (helper/adar_all.yaml, a layer over adar.yaml), as in S5. |
| mRNA-1273-P301 s80 | ADAR2 | ADAR2 keeps the SYSTEMIC rows of this cut's ADAR (helper/adar_all.yaml, a layer over adar.yaml), as in S5. |
| mRNA-1273-P301 s80 | ADCM | 36 S5 columns (RTPCRBL, the _AENDT imputation helpers) and the SUPP_P intermediate are not in S80. |
| mRNA-1273-P301 s80 | ADEFF | S5 carries RTPCRBL and the MB_D intermediate; S80 has neither. |
| mRNA-1273-P301 s80 | ADIS | 10 S5 columns (RTPCRBL, the _CRITnFL_RAW helpers) are not in S80. |
| mRNA-1273-P301 s80 | ADMB | 13 S5 columns (RTPCRBL, the _AVISIT helpers) are not in S80. |
| mRNA-1273-P301 s80 | ADRISK | S5 carries RTPCRBL, three helper columns and the SC_LAST and SUPP_P intermediates; S80 has none of them. |
| C4591001 s211-6mth | ADXB | The 6-month program reads MB WGSCLINE records instead of XB and drops four of S6's flags with their intermediates (no 1-month ADXB). |
| C4591001 s1-ia | ADC19EF | adc19ef-ia.sas ends by dropping parameters whose rows the earlier steps read; helper/adc19ef_all.yaml is the layer over the EUA spec, and this spec applies that final filter and also drops PRCDCSAD, which the submitted file lacks (program note) |

## Helper specs

Where the sponsor's program builds an intermediate table in several passes, a helper spec in `spec/yamaa/helper/` builds it and the dataset spec reads its output through a schema link (`<work-dir>/<file>`, `schema:`); `scripts/reproduce.py verify` runs the helper first. C4591001 ADSYMPT reads the visit-collapse walk (`adsympt_visits.yaml`, a calculated-history group over its own rows, and `adsympt_vismap.yaml`), and C4591001 ADSL reads the infection-evidence events behind EV1MD2FL (`adsl_ev1.yaml`). A later cut's spec that inherits the dataset spec inherits its helpers too: they run on that cut's data.

## Define layer

Each cut's `spec/define/` folder holds the define layer: one reproduced-mode wrapper per dataset whose `parent` is the cut's spec, stating only the metadata the received define declares differently or that the spec does not carry (codelists, value-level metadata, received OIDs and orders, define-only columns). `scripts/define/transcribe_define.py` writes it from the received define; `scripts/define/compose_define.py` composes the cut's `define-adam-yamaa.xml`.
