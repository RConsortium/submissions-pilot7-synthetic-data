# Results

The results in numbers, by study and by cut, counted on the [analysis set](analysis-set.md). The [overview](index.md) draws them as charts; each study page lists every dataset, its result and the reason recorded for each difference. yamaa 0.9.0 (`d8c6947`), results collected 2026-11-28; terms: [glossary](glossary.md).

## By study

<div class="phmpt-table" markdown="1" role="region" aria-label="Results by study" tabindex="0">

| Study | Datasets reproduced | Columns reproduced | Cells reproduced | Define-XML elements reproduced | Define vs data findings |
| --- | --- | --- | --- | --- | --- |
| [mRNA-1273-P201](findings/mrna-1273-p201.md) | **30 / 30** (100%) | **2,569 / 2,569** (100%)<br>31 without input | **55.98M / 55.98M** (100%) | **4,091 / 4,091** (100%)<br>0 unexplained<br>7 by a submitted-define defect | [120 in 26 datasets](findings/define-data.md) |
| [mRNA-1273-P301](findings/mrna-1273-p301.md) | **54 / 54** (100%)<br>8 outside the analysis set | **5,306 / 5,306** (100%)<br>781 without input | **2.89B / 2.89B** (100%) | **7,671 / 7,671** (100%)<br>0 unexplained<br>5 by a submitted-define defect | [502 in 53 datasets](findings/define-data.md) |
| [BNT162-01](findings/bnt162-01.md) | **14 / 14** (100%) | **1,448 / 1,448** (100%) | **24.87M / 24.87M** (100%) | **2,846 / 2,846** (100%)<br>0 unexplained<br>5 by a submitted-define defect | [2 in 1 dataset](findings/define-data.md) |
| [C4591001](findings/c4591001.md) | **60 / 60** (100%) | **6,796 / 6,796** (100%)<br>158 without input | **2.50B / 2.50B** (100%) | **10,602 / 10,602** (100%)<br>0 unexplained<br>8 by a submitted-define defect | [64 in 49 datasets](findings/define-data.md) |
| **All** | **158 / 158** (100%)<br>8 outside the analysis set | **16,119 / 16,119** (100%)<br>970 without input | **5.47B / 5.47B** (100%) | **25,210 / 25,210** (100%)<br>0 unexplained<br>25 by a submitted-define defect | [688 in 129 datasets](findings/define-data.md) |

</div>

**Datasets**, **columns** and **cells reproduced** are counted within the analysis set: those equal to the submitted values under the comparison rules, of those in the set. A dataset counts when all of its analysis-set cells do. *Without input* counts the columns outside the set. The two define columns cover every dataset of a deliverable with a define. **Define-XML elements reproduced** counts the received elements of datasets with a spec that yamaa's composed define reproduces, exactly or apart from a [defect of the submitted define](glossary.md#define-defect); a define's elements are its OID-bearing parts: datasets, variables, methods, comments, codelists, value lists, where clauses, documents and result displays. Each study page names the defects of the submitted define. **Define vs data findings** counts where the sponsor's received define and submitted datasets disagree, release artifacts apart ([define consistency](findings/define-data.md)).

## By cut {#by-cut}

<div class="phmpt-table" markdown="1" role="region" aria-label="Results by cut" tabindex="0">

| Study and cut | Datasets reproduced | Columns reproduced | Cells reproduced | Define-XML elements reproduced | Define vs data findings |
| --- | --- | --- | --- | --- | --- |
| [mRNA-1273-P201 Day 57 analysis (BLA 125752 S3)](findings/mrna-1273-p201.md#s3-d57) | **15 / 15** (100%) | **1,242 / 1,242** (100%) | **26.33M / 26.33M** (100%) | **1,940 / 1,940** (100%)<br>0 unexplained<br>4 by a submitted-define defect | [54 in 12 datasets](findings/define-data.md#mrna-1273-p201-s3-d57) |
| [mRNA-1273-P201 Addendum 1 (BLA 125752 S3)](findings/mrna-1273-p201.md#s3-add1) | **15 / 15** (100%) | **1,327 / 1,327** (100%)<br>31 without input | **29.65M / 29.65M** (100%) | **2,151 / 2,151** (100%)<br>0 unexplained<br>3 by a submitted-define defect | [66 in 14 datasets](findings/define-data.md#mrna-1273-p201-s3-add1) |
| [mRNA-1273-P301 BLA interim analysis (BLA 125752 S3)](findings/mrna-1273-p301.md#s3) | **25 / 25** (100%) | **2,882 / 2,882** (100%)<br>35 without input | **2.21B / 2.21B** (100%) | **3,620 / 3,620** (100%)<br>0 unexplained<br>4 by a submitted-define defect | [349 in 25 datasets](findings/define-data.md#mrna-1273-p301-s3) |
| [mRNA-1273-P301 Interim analysis IA1b (27073 S5)](findings/mrna-1273-p301.md#s5) | **15 / 15** (100%)<br>4 outside the analysis set | **1,289 / 1,289** (100%)<br>374 without input | **351.38M / 351.38M** (100%) | **2,111 / 2,111** (100%)<br>0 unexplained<br>1 by a submitted-define defect | [80 in 14 datasets](findings/define-data.md#mrna-1273-p301-s5) |
| [mRNA-1273-P301 Interim analysis IA1a (19745-83 S80)](findings/mrna-1273-p301.md#s80) | **14 / 14** (100%)<br>4 outside the analysis set | **1,135 / 1,135** (100%)<br>372 without input | **328.91M / 328.91M** (100%) | **1,940 / 1,940** (100%)<br>0 unexplained | [73 in 14 datasets](findings/define-data.md#mrna-1273-p301-s80) |
| [BNT162-01 EUA 27034 S1 (Oct 2020)](findings/bnt162-01.md#27034) | **7 / 7** (100%) | **708 / 708** (100%) | **9.12M / 9.12M** (100%) | **1,405 / 1,405** (100%)<br>0 unexplained<br>3 by a submitted-define defect | [2 in 1 dataset](findings/define-data.md#bnt162-01-27034) |
| [BNT162-01 BLA 125742 S1 (Mar 2021)](findings/bnt162-01.md#125742) | **7 / 7** (100%) | **740 / 740** (100%) | **15.75M / 15.75M** (100%) | **1,441 / 1,441** (100%)<br>0 unexplained<br>2 by a submitted-define defect | 0 |
| [C4591001 Safety and efficacy (BLA 125742 S1)](findings/c4591001.md#s1) | **11 / 11** (100%) | **1,285 / 1,285** (100%)<br>26 without input | **584.29M / 584.29M** (100%) | **2,310 / 2,310** (100%)<br>0 unexplained<br>2 by a submitted-define defect | [16 in 11 datasets](findings/define-data.md#c4591001-s1) |
| [C4591001 1-month cut (BLA 125742 S211)](findings/c4591001.md#s211-1mth) | **11 / 11** (100%) | **1,285 / 1,285** (100%)<br>26 without input | **584.44M / 584.44M** (100%) | **2,259 / 2,259** (100%)<br>0 unexplained<br>2 by a submitted-define defect | [12 in 11 datasets](findings/define-data.md#c4591001-s211-1mth) |
| [C4591001 EUA resubmission (EUA 27034 S135)](findings/c4591001.md#s135) | **11 / 11** (100%) | **1,280 / 1,280** (100%)<br>29 without input | **583.75M / 583.75M** (100%) | **2,259 / 2,259** (100%)<br>0 unexplained<br>2 by a submitted-define defect | [14 in 11 datasets](findings/define-data.md#c4591001-s135) |
| [C4591001 6-month cut, ages 12-15 (BLA 125742 S211)](findings/c4591001.md#s211-6mth) | **9 / 9** (100%) | **949 / 949** (100%)<br>18 without input | **13.07M / 13.07M** (100%) | **1,675 / 1,675** (100%)<br>0 unexplained<br>2 by a submitted-define defect | [9 in 7 datasets](findings/define-data.md#c4591001-s211-6mth) |
| [C4591001 Supplementary datasets (BLA 125742 S1 Supp)](findings/c4591001.md#s1-supp) | **4 / 4** (100%) | **645 / 645** (100%)<br>14 without input | **357.79M / 357.79M** (100%) | No define | No define |
| [C4591001 XB datasets (BLA 125742 S6)](findings/c4591001.md#s6) | **2 / 2** (100%) | **261 / 261** (100%)<br>13 without input | **10.25M / 10.25M** (100%) | **569 / 569** (100%)<br>0 unexplained | [1 in 1 dataset](findings/define-data.md#c4591001-s6) |
| [C4591001 EUA safety and final efficacy (EUA 27034 S1)](findings/c4591001.md#s1-safety-fa-eff) | **9 / 9** (100%) | **835 / 835** (100%)<br>26 without input | **321.66M / 321.66M** (100%) | **1,530 / 1,530** (100%)<br>0 unexplained | [12 in 8 datasets](findings/define-data.md#c4591001-s1-safety-fa-eff) |
| [C4591001 EUA interim efficacy analysis (EUA 27034 S1)](findings/c4591001.md#s1-ia) | **3 / 3** (100%) | **256 / 256** (100%)<br>6 without input | **46.01M / 46.01M** (100%) | No define | No define |

</div>

The columns mean what they mean in the table by study.
