# PHMPT reproduction kit

yamaa specifications that reproduce the ADaM datasets and Define-XML that
Moderna and Pfizer/BioNTech submitted for four COVID-19 vaccine trials, as
FDA released them on [phmpt.org](https://phmpt.org/) (Module 5, Full
Productions), and the scripts that check them. The results are on the
[Pilot 7 site](https://rconsortium.github.io/submissions-pilot7-synthetic-data/phmpt/) and in `../docs/phmpt/evidence.json`.

This folder is the source of the reproduction. It was developed in a
private repository until 2026-11-27 and has been developed here since
([`DECISIONS.md`](DECISIONS.md), "Pilot 7 is the source").

## What is here, and what is not

| Here | Not here (fetched from PHMPT when you run the kit) |
| --- | --- |
| `<study>/<cut>/spec/yamaa/`, `<study>/spec/yamaa/base/`: the specs | the submitted SDTM and ADaM datasets |
| `<study>/<cut>/spec/yamaa/resolved/`: each spec as yamaa composes it from its layers | |
| `scripts/`: fetch, convert, verify, transcribe, compose, compare, publish | the received `define-adam.xml` of each cut |
| `data/sources.csv`, `data/programs.csv`, `data/zips.txt`: the PHMPT zip and member of every input and sponsor program | the sponsors' programs (fetched only for the publication gate) and documents |
| `data/differences.yaml`: every known difference and its reason | participant-level values of any kind |
| `data/reproduction/`: the results, as counts and verdicts | the run reports (`.local-run/`) |
| `DECISIONS.md`: the owner's standing decisions | |

## Reproduce a result

Follow [`reproduce.sh`](reproduce.sh): its header says what you need and
what to run. In short, from the root of this repository:

```sh
sh phmpt/reproduce.sh setup              # once: install yamaa (yamaa.lock) and the kit
sh phmpt/reproduce.sh mrna-1273-p201     # fetch, define, verify, compare with the published results
```

CI runs the same steps from PHMPT and requires the published results:
`phmpt-check` on each pull request that changes the reproduction (every
define, and the mRNA-1273-P201 and BNT162-01 datasets), and `phmpt-rerun`
every cut of every study, one job per cut, once a week and on demand
(Actions, "PHMPT weekly rerun", Run workflow).

40 input files exist on PHMPT only as JMP tables; fetch converts them to
Parquet with `scripts/convert_jmp.py`, a Python port of the MIT-licensed
[JMPReader.jl](https://github.com/jaakkor2/JMPReader.jl) ([`NOTICE.md`](NOTICE.md)).
Keep what the kit fetches and writes local: never commit it, and never paste
rows, subject identifiers or program text from it into a review discussion.

## Change a spec or a result

Work in a branch. Every push is public, so commit only what `DECISIONS.md`
allows; the publication gate checks it on each pull request.

1. Edit the specs. A submission `method` or origin `description` keeps the
   placeholder: `reproduce.py define --transcribe` restates the received
   text locally. Then save the resolved specs, which the site reads:
   `python scripts/specs/resolve_specs.py` (from `phmpt/`, kit venv active).
2. Rerun what changed, from `phmpt/` with the kit's venv active:
   `python scripts/reproduce.py verify --study <study> --cut <cut>` and
   `python scripts/reproduce.py define --study <study> --transcribe`.
3. Compare your run with the recorded results:
   `python scripts/site/check_verdicts.py --study <study>`. To record new
   results, rerun every study (`sh phmpt/reproduce.sh all`, hours), then
   `python scripts/reproduce.py site`, which writes `data/reproduction/`
   (`scripts/site/collect_results.py`, and the submitted column names from
   `scripts/site/inventory_columns.py`) and the pages
   (`scripts/site/publish.py`). A difference with a known cause goes in
   `data/differences.yaml` first.
4. Before pushing, from the repository root:
   `python3 .github/scripts/check_phmpt_bundle.py .` and
   `python3 phmpt/scripts/site/publish.py --check`. With fetched inputs, add
   `--source phmpt` to the gate: it then also compares your text with the
   sponsor programs (`python scripts/reproduce.py fetch --programs`), the
   received defines and the DMs, as CI does. To run the gate on every push:
   `git config core.hooksPath .github/hooks`.
