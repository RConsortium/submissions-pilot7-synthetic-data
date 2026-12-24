# Owner decisions

The owner's standing decisions that shape what the PHMPT reproduction
reproduces and how its results are reported. Each entry gives the date, the scope and the
files that carry it. Specs and scripts point here instead of restating the
decision.

Two kinds of decision are kept elsewhere, each with its own date:

- Per-dataset decisions that a difference is a missing input are the
  `decided:` field of each entry in [`results/differences.yaml`](results/differences.yaml).
- What a reproduced define may write is decided in yamaa, on the issues that
  each [defect of the submitted define](../docs/phmpt/glossary.md#define-defect) links.

The entries up to 2026-11-27 were made in the private development
repository, whose working notes (`<study>/spec/review/`) record the
session-by-session history behind them. That repository is frozen; the notes
quote data and programs, so they stay there.

## Data

**JMP-only inputs are converted by the kit** (2026-11-27; replaces
"JMP-only datasets" below). *Scope:* the 40 dataset files PHMPT released
only as JMP tables. No source data is stored: `fetch` reads each JMP table
from PHMPT and converts it to Parquet with `scripts/convert_jmp.py`, the one
JMP reader of the kit. It is a Python port of
[JMPReader.jl](https://github.com/jaakkor2/JMPReader.jl) (commit `9fd68aa`,
MIT License, notice in the file); no other JMP reader is used or shipped.
Every text value is cut at its first NUL byte, as JMP shows it; what follows
can be text FDA redacted and is never written. fetch keeps a conversion only
with the row and column counts `inputs/sources.csv` records. Checked on
2026-11-28 on all 40 originals against the reviewed conversions the
published results used: equal, except 2 C4591001 EUA S1 `CO.COVAL` values
where the reviewed conversion kept the text after a NUL byte. The two
datasets that read that CO (ADSL, and ADVA through a helper) reran on the
new conversion with the published verdicts and cell counts. *Files:*
`scripts/convert_jmp.py`, `scripts/fetch_phmpt.py` (`fetch_jmp`),
`inputs/sources.csv` (`format` jmp).

**JMP-only datasets** (2026-11-22, and again on 2026-11-25; replaced on
2026-11-27, above). *Scope:* the
40 dataset files PHMPT released only as JMP tables (P301 SDTM and ADaM,
four C4591001 files). On 2026-11-22: no specs were to be built on them until
the conversions were checked. The checks were done by 2026-11-24. On
2026-11-25: no XPT version of the P301 S3, S5 or S80 ADSL or the S3 ADSLSF
is in any Module 5 zip, and an ADSL cannot be built from XPT alone, so the
checked JMP conversions stay the inputs until XPT versions are published.
*Files:* `inputs/sources.csv` (`format` jmp), `scripts/cut_jmp_strings.py`
(removed on 2026-11-28: the kit's reader cuts at the NUL itself).

## Specs

**P201 Addendum 1 per-protocol columns are carried, not derived**
(2026-11-22). *Scope:* the 26 per-protocol columns of the add1 ADSL (12 PP
flags, 12 reasons, DVBABFL, DVNABFL), and the Day 43 and Baseline
per-protocol cells of the add1 ADIS. They are carried from the submitted add1
datasets (inputs `ADSL_VO` and `ADIS_VO`) because their derivation reads the
manual deviation-review lists (`PP_LIST`, `PP_LIST2`), which Module 5 holds
for Day 57 only. The site lists them as carried columns, which are never
counted as derived. *Files:*
`mrna-1273-p201/s3-add1/spec/yamaa/adsl.yaml`, `adis.yaml`.

**Row identity when no submitted key is unique** (2026-11-23). *Scope:*
datasets in which no combination of submitted variables identifies a row
(C4591001 ADC19EF and ADSYMPT, P301 ASEQ-keyed datasets). The spec derives a
row number over a stated order as the key (`_SEQ` or `ASEQ`), following the
keys rule of yamaa PR #4775. The comparison drops `_SEQ`, or compares the rows
as a multiset. *Files:* the specs' `keys`, `scripts/verify_compare.py`.

**C4591001 EUA interim ADC19EF follows the submitted file** (2026-11-28;
replaces the 2026-11-27 decision for this dataset). *Scope:* the 1,156
PRCDCSAD rows (presence of CDC-defined symptoms) that `adc19ef-ia.sas` as
released writes and the submitted interim ADC19EF does not hold. The spec
drops them in its final filter, so the dataset reproduces the file exactly.
This departs from the released program to match the file: the program's
final step keeps PRCDCSAD, and no released document was found that states
the interim parameter list (the interim delivery has no define). With the
rows kept, every other row and cell matched, so these rows were the whole
difference. The dataset is reported "exact", with a program note that says
the spec follows the file over the program. *Files:*
`c4591001/s1-ia/spec/yamaa/adc19ef.yaml`, `results/differences.yaml`
(`program_notes`).

**Engine limitations go to yamaa** (2026-11-22). *Scope:* every yamaa
limitation found here. Each one is filed as a yamaa issue with a minimal
synthetic repro of invented data that does not mention this project, the
study or the sponsor. *Files:* `scripts/define/repro/` (the earlier
per-study repros stay in the frozen development repository).

## Verification

**Comparison rules** (2026-11-22). *Scope:* every study except BNT162-01.
Numbers are compared with a tolerance of 1e-10, and strings are compared
with spaces removed. BNT162-01 is compared strictly. A dataset that matches
only under these rules reads "exact under the comparison rules". *Files:*
`studies.yaml` (`compare`), `scripts/verify_compare.py`.

**Verification by subject partition** (2026-11-23; streamed through disk
from 2026-11-25). *Scope:* datasets too large to run in one piece in 15 GB
(P301 ADAR, ADARSUM, ADEFF; C4591001 ADC19EF, ADFACEVD and others). Running
the unchanged spec on USUBJID partitions and comparing each partition counts
as verifying the full spec. *Files:* `studies.yaml` (`partitions`),
`scripts/verify_compare.py` (`verify_run`).

**Redacted cells** (2026-11-25). *Scope:* a submitted cell holding exactly
`(b)(6)` (FOIA exemption 6, which FDA replaced before release). It is not
compared and is counted per column. A dataset that matches only because of it
reads "exact under the comparison rules", never strict. *Files:*
`scripts/verify_compare.py` (`REDACTED`).

**Submitted cells holding more than one value** (2026-11-28). *Scope:* a
submitted cell with a line break in a column the received define declares
integer or float. The cell holds more than one value, so the submitted file
has no single value there to compare with. Like a redacted cell, it is not
compared and is counted per column, and it is left out of the analysis set.
The check reads only the submitted file and the received define, before any
comparison, so whether the cell would match plays no part. On 2026-11-28 it
matched one cell in the release: C4591001 EUA S1 ADMH, one AENDY value
written three times (it was a submitted-file defect until then, below). Text
dates and times in such columns (the JMP and XPT conversions write SAS dates
as text) are values, not malformed cells. *Files:*
`scripts/verify_compare.py` (`MALFORMED`, `declared_numeric`),
`scripts/reproduce.py` (`verify_one`), `scripts/site/collect_results.py`,
`scripts/site/build_pages.py` (`input_scope`).

## Reporting

**Matches except missing input** (2026-11-25, named so on 2026-11-26).
*Scope:* differences that come only from an input the release lacks, such
as a licensed dictionary that was not submitted (WHODRUG) or SDTM values FDA
redacted. The spec derives the columns as the program does. The dataset is
reported as "matches except missing input", a category apart from exact, and
only while its differences stay within the declared columns and cell counts.
*Files:* `results/differences.yaml` (`missing_input`),
`scripts/site/collect_results.py`.

**Reproduced on a substitute input** (2026-11-26). *Scope:* datasets whose
spec reads another release's snapshot of a domain this release lacks (the
P301 S5 and S80 datasets built on the S3 FACE). They are reported apart from
"matches except missing input", with the number of subjects that reproduce
exactly: their differences are everything the two snapshots disagree on, not
a few values that cannot be recovered. *Files:* `results/differences.yaml`
(`substitute`, `subjects`), `scripts/site/collect_results.py`.

**Submitted ADaM datasets as inputs** (2026-11-26). *Scope:* a spec may read
another submitted ADaM dataset where the program does (ADARSUM reads ADAR) or
where the release's SDTM cannot supply the program's input (P301 S3 ADSL
reads CM through the submitted ADCM, since the released CM conversion has no
CMSEQ or CMINDC). Each dataset's notes on the site name the submitted ADaM
datasets it reads. *Files:* `scripts/site/collect_results.py`
(`adam_inputs`).

**Program text against its own note** (2026-11-26). *Scope:* where a
program's code and its stated intent disagree and the submitted data follow
the intent, the spec follows the intent and the case is recorded as an open
difference of the program (P301 S3 ADSLSF: two subjects with two screen
failures). *Files:* `results/differences.yaml` (`program_notes`).

**Matches except a defect of the submitted file** (2026-11-27). *Scope:*
differences that come from the submitted file itself, not from the spec or a
missing input: rows the released program writes that the file lacks
(C4591001 EUA interim ADC19EF, 1,156 PRCDCSAD rows). Since 2026-11-28 no
dataset is reported so: the C4591001 EUA ADMH cell that holds one AENDY
value three times is a submitted cell holding more than one value (above),
set apart before the comparison, and the interim ADC19EF spec follows the
file (Specs, above). The spec follows the
released program. The dataset is reported as "matches except a submitted-file
defect", a category apart from exact and from missing input, and only while
its differences stay within the declared columns and cell counts. *Files:*
`results/differences.yaml` (`submitted_defect`),
`scripts/site/collect_results.py`.

**Defects of the submitted define** (2026-11-27). *Scope:* every define
difference left at yamaa `ac826f0b`, which fixed the last engine gap
(yamaa#5055, #5062). Each is received content that yamaa does not copy by
an owner decision in yamaa: a codelist that repeats an `OrderNumber`, which
the ODM 1.3.2 schema forbids (yamaa#5022); an analysis reason or purpose
outside the published ARM terms, or an empty ARM element (yamaa#4824); and
a method OID ending in a non-breaking space (D398, yamaa#4935). They are
reported as defects of the submitted define, the define's counterpart of
"matches except a defect of the submitted file". Any other difference,
including one an engine gap used to explain, is unexplained. The Define-XML
engine gaps page is retired. *Files:* `scripts/define/compare_define.py`
(`DEFECTS`), `scripts/site/build_pages.py`, `scripts/site/publish.py`.

**No stand-in for a truncated input** (2026-11-27). *Scope:* P301 S3 ADCM,
whose CM input was truncated in the release. The 24 columns it cannot derive
stay a missing input; the values of a later cut (S5 CMSEQ) are not used in
their place, because they would make S3 look reproduced from an input that
was never received. *Files:* `results/differences.yaml` (`missing_input`).

**Holds** (2026-11-25). *Scope:* P201 Day 57 ADARP7D was put on hold on
2026-11-25. The hold was lifted on 2026-11-26 once it reproduced exactly
(150 rows). No dataset is on hold now. *Files:* `results/differences.yaml`
(`hold`).

**Layout for reviewers** (2026-11-28). *Scope:* the committed files of
`phmpt/`. The old `data/` folder, easily taken for participant data, is split
by what it holds: `inputs/` cites where PHMPT holds every input and sponsor
program (`sources.csv`, `programs.csv`, `zips.txt`; no data), and `results/`
holds the results (`adam.json`, `define.json` and the other collected files)
with `differences.yaml`, the recorded reason for every difference. The
README starts with the path to review one dataset: result, resolved spec,
layers, recorded difference, inputs, rerun. *Files:* `README.md`, `inputs/`,
`results/`.

**The engine is a yamaa release** (2026-11-28). *Scope:* every result.
`yamaa.lock` names a released yamaa version and the commit its PyPI files were
built from; `reproduce.sh setup` and CI install that version from PyPI instead
of building a commit with Rust. The first release pinned is 0.9.0 (tag commit
`d8c6947`), which replaced main at `ac826f0`; every study was rerun with it,
and the pages name the version and the commit with the results.
Updated 2026-12-24: the release pinned is 1.0.0, the one every study in this
repository uses. It resolves all 186 specs to the same content as 0.9.0, and a
full rerun with it gave the same results: only the version, commit and date
labels changed. Its tag `yamaa-v1.0.0` moved that day from `afbb8ce` to
`7d19b3e` with no change to the package sources; the lock keeps `afbb8ce`, the
commit the PyPI files were built from. *Files:* `yamaa.lock`, `reproduce.sh`,
`.github/workflows/phmpt-check.yml`, `scripts/site/collect_results.py`.

**Resolved specs are committed** (2026-11-28). *Scope:* every dataset and
helper spec. Beside its layers, each spec is saved as yamaa composes it
(`<cut>/spec/yamaa/resolved/<dataset>.yaml`, from `yamaa resolve`), with a
header that names the yamaa release and the layers. Reviewers read one file per
dataset, and the site's analysis and reporting read these files; they refuse a
copy that differs from what yamaa resolves the layers to now, and so does CI.
Updated 2026-12-24: the JSON record saved beside each file (layers, digests,
and the layer and line of each column) was removed. The site builder asks yamaa
for those facts, so it needs the release in `yamaa.lock` installed. The files
hold what the specs hold (placeholders for define text included), so the
publication gate checks them as specs; they take about 14 MB, and the gate's
size cap was raised from 20 MB to 40 MB for them. *Files:*
`scripts/specs/resolve_specs.py`, `scripts/site/collect_results.py`,
`scripts/site/build_pages.py`, `.github/scripts/check_phmpt_bundle.py`.

**Status is generated, not hand-kept.** *Scope:* every result. Since
2026-11-24, `results/*.json` is generated from the run reports by
`scripts/reproduce.py site`, and the engine is pinned in `yamaa.lock`.
The hand-kept verdict record (`data/status.json`) was retired then. This entry records how the repository works, not a
dated owner decision. *Files:*
`results/`, `scripts/site/collect_results.py`, `yamaa.lock`.

## Publication

**Sponsor programs are fetched for the gate, never committed**
(2026-11-28). *Scope:* the 186 sponsor ADaM programs the development
repository held (P201 61, P301 100, C4591001 25). `inputs/programs.csv` cites
each by PHMPT zip, member and size, as `inputs/sources.csv` cites an input;
`scripts/reproduce.py fetch --programs` fetches them into the ignored
`<study>/spec/source/program/`. No spec reads them. The publication gate
compares the prose of every PHMPT file with them and with the received
defines, and looks for the subject identifiers of every DM (`--source`): in
CI on each pull request that changes a file of `phmpt/` or `docs/phmpt/`
(since 2026-11-28 a job of its own, so that a change to text alone is
checked too), and before each push with the hook enabled. The gate refuses any file under `<study>/spec/source/`,
and its messages give a file and line, never the matched words. *Files:*
`inputs/programs.csv`, `scripts/fetch_phmpt.py` (`fetch_programs`),
`.github/scripts/check_phmpt_bundle.py`, `.github/hooks/pre-push`,
`.github/workflows/phmpt-gate.yml`.

**Pilot 7 is the source** (2026-11-27; replaces the export route of
"Publishing to Pilot 7" below). *Scope:* every file of the PHMPT
reproduction. The private development repository is frozen at its commit
`cfb2dd6`, whose export is Pilot 7 PR #276. From then on the specs, the
scripts, the results and the pages are developed here, in public, by pull
request.

- No PHMPT material is stored, here or in any other repository. Every input
  is fetched from [phmpt.org](https://phmpt.org/) when it is needed
  (`reproduce.sh`, `scripts/reproduce.py fetch`) into folders that
  `.gitignore` excludes.
- What may be committed: original code, specs and configuration, the
  citations of every input (`inputs/sources.csv`, `inputs/zips.txt`), the
  recorded reasons and decisions, and aggregate results (counts, verdicts,
  column names). Never: a PHMPT file or anything copied from one (datasets,
  received defines and their transcribed layers, generated defines, sponsor
  programs and documents), run outputs, subject identifiers, or notes that
  quote data or programs.
- O1, O2, O5 and O6 of 2026-11-26 stand. O3 and O4 are replaced: each change
  is a pull request that a maintainer merges, and there is no export.
- The publication gate checks every PHMPT file on each pull request, and CI
  reruns part of the reproduction from PHMPT.

*Files:* `phmpt/`, `docs/phmpt/`, `.github/scripts/check_phmpt_bundle.py`,
`.github/workflows/phmpt-check.yml`.

**Publishing to Pilot 7** (2026-11-26; its export route replaced on
2026-11-27, above). *Scope:* everything that left the development repository.
Results were published to Pilot 7 by pull request, with these
recommendations taken:

- O1: the dataset and helper specs are published, after the publication
  gate. Their submission `method` texts and non-Predecessor origin
  `description` texts are the received define's words, so the published copy
  replaces them with a placeholder; the transcription restates them locally.
- O2: no define is published, received or generated. The comparison counts,
  the defects of the submitted define and the scripts that regenerate it
  from PHMPT are.
- O3: the owner signs off; a pull request to Pilot 7 is sufficient, with no
  further review.
- O4: publication PRs are opened by hand from the export script until an
  automated route is worth its credential.
- O5: reviews are GitHub Discussions in Pilot 7.
- O6: the Pilot 7 section is "PHMPT reproduction".

*Files:* `inputs/sources.csv` (the received defines' PHMPT members).
