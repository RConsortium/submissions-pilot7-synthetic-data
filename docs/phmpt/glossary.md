# Glossary

The terms the PHMPT reproduction pages use, grouped as a result is read.

## Studies, cuts and specs

### Cut {#cut}

One analysis deliverable of a study as PHMPT released it: the SDTM, the ADaM datasets and usually the define.xml of one eCTD application and sequence, such as *Day 57 analysis (BLA 125752 S3)*. Each cut is a folder `<study>/<cut>/` named after its sequence (`s3-d57`).

### Data-only folder {#data-only-cut}

A released set of data with no specs yet (`data_cuts` in `studies.yaml`). No result is reported for it.

### Spec {#spec}

The yamaa specification of one ADaM dataset (`<cut>/spec/yamaa/<dataset>.yaml`): its inputs, intermediate tables, keys and the derivation of every column. It is the executable reproduction.

### Resolved spec {#resolved-spec}

A spec as yamaa composes it from its layers (`yamaa resolve`), saved beside them in `<cut>/spec/yamaa/resolved/<dataset>.yaml` with the defaults yamaa fills in written out. Its `.inspection.json` names the yamaa release, the layers with a digest of each, and the layer and line that derive each column. It is one file to review per dataset, and the source these pages read; CI checks that yamaa still resolves the layers to it.

### Layer (parent) {#layer}

A spec can name another spec as its `parent:` and state only what differs. Every spec builds on the study's base layer (`spec/yamaa/base/`), and a later cut's spec is usually a layer over the earlier cut's spec of the same dataset. A layer can add or replace columns but cannot remove one, so a later spec that drops columns builds on the base layer only (`standalone` in `studies.yaml`).

### Helper spec {#helper-spec}

A spec for an intermediate table that a dataset spec reads (`spec/yamaa/helper/`). `verify` runs it first.

### Partition {#partition}

A large dataset runs in USUBJID partitions streamed through disk, so that every spec runs in 15 GB of memory (`partitions` in `studies.yaml`). The spec is unchanged; each partition is compared with the same subjects of the submitted dataset, and together they count as verifying the whole spec.

## Analysis set

### Analysis set {#analysis-set}

The part of the release the results are counted on, fixed from the release before any comparison: the ADaM datasets, columns, rows and cells whose every input is in the release and whose submitted value can be compared. A dataset is outside when the release lacks the domain its rows are built from; a column when its derivation reads an absent input or it is carried; a row when an absent input decides whether it exists; a cell when FDA redacted the submitted value or the submitted cell holds more than one value. Whether a value reproduces plays no part ([inputs outside the analysis set](findings/inputs.md)).

### Absent input {#absent-input}

An input a derivation reads that the release does not hold: a licensed dictionary or sponsor file that was not submitted, SDTM values FDA redacted, or records the released SDTM snapshot does not carry. Each one is recorded with the columns and rows it affects and the owner's decision (`results/differences.yaml`).

### Fully reproduced {#fully-reproduced}

Equal to the submitted value under the study's comparison rules. A dataset is fully reproduced when all of its analysis-set cells are, and yamaa writes no row the submitted dataset lacks apart from rows an absent input explains.

### Define vs data finding {#define-data}

A place where a received define and the submitted datasets it describes disagree: a dataset or variable in only one of them, a data type, a length, a codelist, a mandatory variable with missing values, keys that repeat, or a label. Both files are the sponsor's ([define vs data](findings/define-data.md)).

### Possible release artifact {#release-artifact}

A define-vs-data difference the release may have made: a column type or label, or the dataset label, in a file FDA redacted and rewrote (it holds `(b)(6)` values), a redacted variable FDA renamed, or the type, length or label of a file PHMPT released only as a JMP table. Listed, not counted.

## Dataset results

### Comparison rules {#comparison-rules}

How a study's datasets are compared (`compare` in `studies.yaml`): rows are matched on the dataset's keys; numbers are equal within 1e-10 and strings are compared with spaces removed (every study but BNT162-01, which is compared strictly); a submitted cell redacted to `(b)(6)`, or holding more than one value, is not compared.

### Exact {#exact}

yamaa's output equals the submitted dataset cell for cell: same rows, same columns, same values.

### Exact under the comparison rules {#exact-under-rules}

Equal once the comparison rules are applied, but not strictly equal: some numbers differ by less than 1e-10, some strings only by spaces, or some submitted cells are redacted to `(b)(6)` or hold more than one value. Counted as exact.

### (b)(6) redacted cell {#redacted}

A submitted value FDA replaced with `(b)(6)` (FOIA exemption 6, personal privacy) before release. It is not compared and is counted per column. When FDA redacted an SDTM value, the ADaM values derived from it cannot be recovered: see missing input.

### Cell holding more than one value {#malformed}

A submitted cell with a line break in a column the received define declares integer or float (C4591001 EUA S1 ADMH: one AENDY cell holds its value three times). The submitted file has no single value there, so the cell is not compared and is counted per column, like a redacted cell. The check reads only the submitted file and the define, before any comparison.

### Matches except missing input {#missing-input}

Every difference comes from an input the release lacks: a licensed dictionary that was not submitted (WHODRUG), a sponsor file the program reads, or SDTM values FDA redacted. The spec derives the columns as the program does. The verdict holds only while the differences stay within the columns and cell counts recorded for that input (`results/differences.yaml`), and it is reported apart from exact.

### Reproduced on a substitute input {#substitute-input}

The release lacks a domain, so the spec reads another release's snapshot of it. The differences are everything the two snapshots disagree on, so they are reported apart from missing input, with the number of subjects that reproduce exactly.

### Matches except a defect of the submitted file {#submitted-defect}

Every difference comes from the submitted file itself: rows its released program writes that the file lacks, so the file was not produced by the program text as released. The spec follows the program. Recorded under `submitted_defect` in `results/differences.yaml`, and reported apart from exact; a dataset that also lacks an input reads "matches except missing input and a defect of the submitted file".

### Open (N cells differ) {#open}

The dataset still differs and the cause is still to fix. The study page gives the diagnosed cause of each difference.

### No recorded reason yet {#no-reason}

A differing column that no entry of `results/differences.yaml` covers. It stays open until one does.

### Not checked {#not-checked}

The spec could not be run or compared (for example, its submitted dataset is not in the release).

### Carried column {#carried}

A column copied from the submitted dataset instead of derived, because the input it is derived from is not in the release. Carried columns are listed on the study page and never counted as derived.

### Submitted ADaM dataset as input {#adam-input}

A spec may read another submitted ADaM dataset where the program does, or where the released SDTM cannot supply the program's input. The dataset's notes name it.

### Program and submitted file disagree {#program-note}

The released program's text and the submitted file disagree: the file was not produced by the program as released, or the program contradicts its own stated intent (the spec then follows the intent). Where the spec departs from the program to match the file (C4591001 EUA interim ADC19EF), the note says so. Recorded as a note; it does not change the verdict.

### On hold {#hold}

A dataset the owner has put on hold; its result is shown with the hold noted.

## Define-XML

### Received define {#received-define}

The `define-adam.xml` of a cut as PHMPT released it. It is not published; `fetch` reads it from PHMPT.

### Reproduced-mode layer {#reproduced-mode-layer}

A metadata layer over a cut's specs (`<cut>/spec/define/`): what the received define declares that the specs do not carry, such as labels, methods, comments, codelists, value-level metadata, OIDs and order. `transcribe_define.py` writes it from the received define, so it holds only the received text and is not published; `define --transcribe` writes it again. yamaa composes the define from the specs and this layer.

### Element {#element}

An OID-bearing part of a define: a dataset (ItemGroupDef), variable (ItemDef), method, comment, codelist, value list, where clause, document or result display. Defines are compared element by element.

### Defect of the submitted define {#define-defect}

Received content that is invalid or nonstandard and that yamaa does not copy, by an owner decision recorded on a yamaa issue:

- **Repeated codelist `OrderNumber`.** A received codelist gives two items the same `OrderNumber`, which the ODM 1.3.2 schema forbids (`xs:unique` UC-CL-2 and UC-CL-4). yamaa writes no schema-invalid document, so the codelist is written without `OrderNumber`. ([yamaa#5022](https://github.com/elong0527/yamaa/issues/5022))
- **Nonstandard analysis-results metadata.** A received `AnalysisReason` or `AnalysisPurpose` that is not a published ARM 1.0 term (such as `SAP`, `Primary Endpoints`, or `PRIMARY OUTCOME MEASURE` broken by a line feed), or an empty `arm:Documentation` or `arm:ProgrammingCode`. yamaa writes the published term the value names and no empty element. ([yamaa#4824](https://github.com/elong0527/yamaa/issues/4824))
- **Method OID with a non-breaking space.** A received method OID ends in an invisible non-breaking space (U+00A0), which is not an identifier character (owner decision D398). yamaa writes the OID without it. ([yamaa#4935](https://github.com/elong0527/yamaa/issues/4935))

The first breaks the ODM schema; the other two are nonstandard content that yamaa's owner decided not to copy. An element that differs only by these defects counts as reproduced apart from submitted-define defects, and each study page counts them per cut. Earlier results also named *engine gaps*, things yamaa could not declare yet; the last were fixed by yamaa#5055 and yamaa#5062.

### No spec yet {#no-spec}

A dataset the received define describes but that has no spec here. Its elements are counted apart and are not compared.

### Unexplained difference {#unexplained}

A define difference that is neither a defect of the submitted define nor an element of a dataset with no spec.

## Inputs

### JMP-only input {#jmp-only}

A file PHMPT released only as a JMP table, not as a SAS transport file. JMP's file format is not published; the kit's fetch converts the table to Parquet with [`scripts/convert_jmp.py`](https://github.com/RConsortium/submissions-pilot7-synthetic-data/blob/main/phmpt/scripts/convert_jmp.py), a Python port of the open-source reader JMPReader.jl, and keeps it only with the row and column counts `inputs/sources.csv` records. Every text value is cut at its first NUL byte, as JMP shows it.

### Study-level lists {#study-lists}

Spreadsheets the C4591001 programs read (subject lists, term lists, a BMI scale), released as .xlsx. `scripts/convert_lists.py` copies their cells to `c4591001/data/lists/`.
