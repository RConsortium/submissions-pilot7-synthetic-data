---
hide:
  - toc
---

# Review a PHMPT finding

The [Findings](#findings) table below lists every claim the PHMPT
reproduction makes, one row per claim. Every claim is a draft pending human
review; one evidence-backed assessment is a complete contribution.

## How to review

1. **Choose a finding.** Filter the table by study, kind, result or who
   reruns it, or search for a dataset (`ADSL`) or a defect of the submitted
   define (`OrderNumber`). Findings that are not fully reproduced with every
   input released, and define defects, are the most useful to check.
2. **Check the evidence.** It gives the counts behind the claim, the reason
   recorded for every difference, the specification, and where the
   submitted file is on PHMPT. A dataset also lists every submitted column
   with its result, the reason recorded for it, and the line of the spec
   that derives it; filter the columns by result, or link to one column.
   Exact means the derived data equals the submitted data under the
   comparison rules, not that the specification follows the analysis plan;
   columns carried from the submitted dataset are not derived at all.
3. **Rerun it if you want rows.** Each finding says how CI reruns it from
   PHMPT: on each pull request that changes its reproduction and weekly
   (every define, and the mRNA-1273-P201 and BNT162-01 datasets), or weekly,
   on demand, and on a pull request that changes its cut (the
   mRNA-1273-P301 and C4591001 datasets, which take longer). This site
   publishes no PHMPT file and no participant-level value. The commands
   under **Reproduce it** fetch the inputs from [phmpt.org](https://phmpt.org/)
   and print the differences on your machine.
4. **Submit your assessment.** Choose **Agree**, **Disagree** or **Need
   clarification**, say what you checked, and select **Submit review on
   GitHub**. Check the pre-filled discussion, then select **Start
   discussion**. Drafts save in this browser only.

Do not paste rows, subject identifiers or program text from PHMPT files into
a discussion; describe the difference and cite the finding instead.

## Reproduce a result

Follow
[`phmpt/reproduce.sh`](https://github.com/RConsortium/submissions-pilot7-synthetic-data/blob/main/phmpt/reproduce.sh):
its header says what you need. From the root of a clone of this repository:

```sh
sh phmpt/reproduce.sh setup        # once: install yamaa (yamaa.lock) and the kit
sh phmpt/reproduce.sh bnt162-01    # fetch, define, verify, compare with the published results
```

To rerun one finding, run the commands under **Reproduce it** in `phmpt/`
after `. .local-run/venv/bin/activate`. Keep what you fetch and the
differences you find on your machine.

## Findings

Each row is one claim this site makes about a cut of a study: that an ADaM
dataset or the cut's define reproduces the submitted one, or that some define
differences come from a defect of the submitted define. **Result** uses the
words and colors of the [overview](../index.md). Select a row to open its
evidence, the commands that rerun it, and the review form.

<div id="phmpt-review" class="phmpt-review" data-review-url="https://github.com/RConsortium/submissions-pilot7-synthetic-data/discussions/new?category=general"></div>
