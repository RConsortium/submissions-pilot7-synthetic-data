#!/usr/bin/env python3
"""Select PR checks from a complete Git diff, including deleted/renamed paths."""

import argparse
import json
import os
from pathlib import Path
import subprocess

import yaml

from check_structure import discover_studies
from discover_core_studies import has_validatable_data
from study_evidence import catalog, shared_layers
from study_dashboard.synthetic import synthetic_catalog

CORE_CODE = {'.github/scripts/run_core.py', '.github/scripts/parquet_to_xpt.py',
             '.github/scripts/core_render_block.sh', '.github/scripts/core_block.jq'}
YAMAA_CODE = {'.github/scripts/validate_yamaa.py', '.github/scripts/study_evidence.py',
              '.github/scripts/resolved_specs.py',
              '.github/scripts/composed_specs.py',
              '.github/scripts/generate_define.py', '.github/scripts/define_metadata.py',
              '.github/scripts/legacy_define.py', '.github/scripts/compare_legacy_define.py',
              '.github/scripts/define_report.py',
              '.github/scripts/build_study_docs.py', '.github/scripts/build_index_table.py',
              '.github/yamaa-studies.json',
              '.github/workflows/yamaa-site.yml', 'requirements.txt'}
PUBLICATION_CODE = {'.github/scripts/build_study_docs.py', '.github/scripts/build_index_table.py',
                    '.github/scripts/resolved_specs.py',
                    '.github/scripts/composed_specs.py',
                    '.github/scripts/synthetic_odm.py', '.github/scripts/synthetic_checks.py',
                    '.github/scripts/synthetic_evidence.py', '.github/scripts/validate_synthetic.py',
                    '.github/workflows/synthetic-check.yml',
                    '.github/scripts/study_define.py', '.github/scripts/define_metadata.py',
                    '.github/scripts/legacy_define.py', '.github/scripts/compare_legacy_define.py',
                    '.github/scripts/study_evidence.py', '.github/scripts/study_artifacts.py',
                    '.github/scripts/study_metrics.py', '.github/scripts/dashboard_nav.py',
                    '.github/scripts/stage_study_artifacts.py', '.github/scripts/check_dashboard.sh',
                    '.github/dashboard.json', '.github/yamaa-studies.json', '.github/synthetic-studies.json',
                    '.github/workflows/yamaa-site.yml', '.github/workflows/study-check.yml',
                    # Validation jobs verify reviewed derivations; the bundle shows the report.
                    '.github/scripts/verify_derivations.py', '.github/scripts/consistency_report.py',
                    '.automation/consistency_review/rules.yaml', 'docs/requirements.txt'}
PUBLICATION_PREFIXES = ('.github/scripts/study_dashboard/', '.github/tests/dashboard/',
                        '.github/schemas/', 'docs/assets/dashboard/', 'docs/stylesheets/dashboard.css')
WORKER = '.github/workflows/study-check.yml'
PLAN = 'submission-pilot3/data/mapping/plan.csv'
PLAN_INPUTS = {PLAN,
               'submission-pilot3/data/sdtm/qs.parquet',
               'submission-pilot3/data/sdtm/ex.parquet'}
PY_PLAN = 'submission-pilot3/program/adam/python/make_plan.py'
R_PLAN = 'submission-pilot3/program/adam/R/make_plan.R'
COMPARE_INPUTS = {'.github/scripts/compare_adam.py',
                  'submission-pilot5/program/adam/adam-compare-keys.json'}
PHMPT_WORKER = '.github/workflows/phmpt-check.yml'
PHMPT_EVIDENCE = 'docs/phmpt/evidence.json'
# Files under phmpt/ that phmpt-check.yml never reads: the page builders and
# the results they collect (`reproduce.py site`), the spec-authoring helpers,
# the engine repros filed with yamaa, the zip citations and the local runner.
# A verdict they change reaches the check through docs/phmpt/evidence.json.
# Of scripts/site/, the job reads httpzip.py (fetch) and check_verdicts.py; of
# scripts/specs/, resolve_specs.py (it checks the saved resolved specs).
PHMPT_UNREAD = ('phmpt/scripts/site/', 'phmpt/results/', 'phmpt/scripts/specs/',
                'phmpt/scripts/define/repro/', 'phmpt/results/differences.yaml',
                'phmpt/inputs/zips.txt', 'phmpt/reproduce.sh')
PHMPT_READ = {'phmpt/scripts/site/httpzip.py', 'phmpt/scripts/site/check_verdicts.py',
              'phmpt/scripts/specs/resolve_specs.py'}
PHMPT_STUDIES = 'phmpt/studies.yaml'
# Files every cut's rerun depends on: the yamaa release, the kit's requirements and
# input list, and the fetch, conversion, verification and comparison code. A change
# to one reruns every cut that phmpt-check.yml leaves to phmpt-rerun.yml.
PHMPT_EVERY_CUT = {'phmpt/yamaa.lock', 'phmpt/requirements.txt', 'phmpt/inputs/sources.csv',
                   'phmpt/scripts/reproduce.py', 'phmpt/scripts/verify_compare.py',
                   'phmpt/scripts/fetch_phmpt.py', 'phmpt/scripts/convert_xpt.py',
                   'phmpt/scripts/convert_jmp.py', 'phmpt/scripts/convert_lists.py',
                   'phmpt/scripts/site/httpzip.py', 'phmpt/scripts/site/check_verdicts.py'}


def phmpt_verdicts(text):
    """{study: {cut: what phmpt-check.yml compares a rerun with}} in an evidence.json text.

    That is each cut's define verdict, unexplained and identical counts, and
    each dataset's spec, verdict and mismatched cells: all that
    check_verdicts.py --evidence and the job's report check read. Any other
    field changes the pages only.
    """
    studies = json.loads(text)['studies'] if text else {}
    return {study: {cut: ([results['define'][key] for key in ('verdict', 'unexplained', 'identical')]
                          if results.get('define') else None,
                          sorted([row['spec'], row['verdict'], row.get('mismatched_cells', 0)]
                                 for row in results['datasets']))
                    for cut, results in entry['cuts'].items()}
            for study, entry in studies.items()}


def phmpt_changed(changed, contents=None):
    """phmpt-check.yml reads a changed file, or a verdict it compares a rerun with changed.

    contents(path) gives a changed file's text before and after (None where
    absent); without it, any change to evidence.json counts.
    """
    if PHMPT_WORKER in changed:
        return True
    if PHMPT_EVIDENCE in changed:
        if contents is None:
            return True
        try:
            before, after = (phmpt_verdicts(text) for text in contents(PHMPT_EVIDENCE))
        except (ValueError, KeyError, TypeError):  # unreadable: rerun rather than skip
            return True
        if before != after:
            return True
    return any(path.startswith('phmpt/') and Path(path).suffix != '.md'
               and (path in PHMPT_READ or not path.startswith(PHMPT_UNREAD)) for path in changed)


def phmpt_cuts(root, changed, contents=None):
    """The cuts phmpt-rerun.yml reruns on a pull request, as 'study/cut'.

    phmpt-check.yml reruns every define and the datasets of the studies with
    `ci: true` in phmpt/studies.yaml. The other studies' cuts take up to an hour
    each, so a pull request reruns only the ones it can move: a cut whose specs
    changed (its layers and resolved specs, or the study's base layers), a cut
    whose verdicts that check_verdicts.py compares changed in evidence.json, and
    all of them when a file every cut depends on changed (PHMPT_EVERY_CUT).
    Without the evidence before and after, or when it is unreadable, every such
    cut is rerun.
    """
    path = root / PHMPT_STUDIES
    if not path.exists():
        return []
    weekly = [(study, cut) for study, info in (yaml.safe_load(path.read_text()) or {}).items()
              if not info.get('ci') for cut in (info.get('cuts') or {})]
    every = [f'{study}/{cut}' for study, cut in weekly]
    if changed & PHMPT_EVERY_CUT:
        return every
    picked = {(study, cut) for study, cut in weekly for p in changed
              if p.startswith((f'phmpt/{study}/{cut}/spec/yamaa/', f'phmpt/{study}/spec/yamaa/'))
              and Path(p).suffix != '.md'}
    if PHMPT_EVIDENCE in changed:
        if contents is None:
            return every
        try:
            before, after = (phmpt_verdicts(text) for text in contents(PHMPT_EVIDENCE))
        except (ValueError, KeyError, TypeError):  # unreadable: rerun rather than skip
            return every
        picked |= {(study, cut) for study, cut in weekly
                   if before.get(study, {}).get(cut) != after.get(study, {}).get(cut)}
    return [f'{study}/{cut}' for study, cut in weekly if (study, cut) in picked]


def select_checks(root, changed, contents=None):
    changed = set(changed)
    entries = catalog(root)
    synthetic = synthetic_catalog(root)
    manifest = json.loads((root / '.github/repo-structure.json').read_text())
    studies = sorted(set(entries) | set(discover_studies(str(root), manifest.get('non_study_dirs', []))))
    publication = bool(changed & PUBLICATION_CODE) or any(
        f'{study}/program/adam/python/requirements.txt' in changed for study in entries
    ) or any(
        path.startswith(PUBLICATION_PREFIXES) or
        any(path.startswith((f'{study}/data/', f'{study}/spec/', f'{study}/program/')) and Path(path).suffix != '.md'
            for study in synthetic) or
        any(path.startswith(f'{study}/spec/{part}/') for study in entries
            for part in ('source', 'define', 'review')) for path in changed)
    all_yamaa = publication or bool(changed & (YAMAA_CODE | {WORKER}))
    all_core = bool(changed & (CORE_CODE | {WORKER}))
    selected = []
    for study in studies:
        local = [path[len(study) + 1:] for path in changed if path.startswith(study + '/')]
        inputs = any(path.startswith(('data/sdtm/', 'data/adam/', 'data/mapping/'))
                     and Path(path).suffix.lower() != '.md'
                     and Path(path).name not in {'README.md', '.gitkeep', '.gitignore',
                                                 'dataset_comment.md', 'core-execution.json'}
                     and not Path(path).name.startswith('core-report-') for path in local)
        binary = any(path.startswith(('data/sdtm/', 'data/adam/'))
                     and Path(path).suffix.lower() in {'.parquet', '.xpt'} for path in local)
        python = any(path.startswith('program/adam/python/')
                     and (path.endswith('.py') or path.endswith('/requirements.txt'))
                     and path != 'program/adam/python/make_plan.py' for path in local)
        spec = any(path.startswith('spec/yamaa/') and path.endswith(('.yaml', '.yml')) for path in local)
        # A layer under the root spec/yamaa/ changes every study that inherits it.
        spec = spec or bool(changed & set(shared_layers(root, study)))
        r_changed = any(path.startswith('program/adam/R/') and path.lower().endswith('.r')
                        and path != 'program/adam/R/make_plan.R' for path in local)
        pending = entries.get(study, {}).get('allow_pending') and not (root / study / 'spec/yamaa/project.yaml').exists()
        preparation = bool(entries.get(study, {}).get('prepare')) and any(
            path.startswith(('program/', 'data/odm/')) and Path(path).suffix != '.md'
            for path in local)
        yamaa = study in entries and (inputs or python or spec or preparation or (all_yamaa and not pending))
        core = has_validatable_data(str(root), study) and (binary or all_core)
        r = (root / study / 'program/adam/R/run.R').exists() and (
            r_changed or WORKER in changed or f'{study}/program/adam/python/requirements.txt' in changed)
        if yamaa or core or r:
            selected.append({'study': study, 'yamaa': bool(yamaa), 'core': core, 'r': r})
    return {
        'studies': selected,
        'plan_python': bool(changed & (PLAN_INPUTS | {PY_PLAN, '.github/workflows/ci.yml'})),
        'plan_r': bool(changed & (PLAN_INPUTS | {R_PLAN, '.github/workflows/ci.yml'})),
        'compare': bool(changed & (COMPARE_INPUTS | {'.github/workflows/ci.yml'}))
                   or any(path.startswith('submission-pilot5/data/adam/') and path.endswith('.parquet') for path in changed),
        'publication': publication,
        'phmpt': phmpt_changed(changed, contents),
        'phmpt_cuts': phmpt_cuts(root, changed, contents),
        'website': publication or any(path.startswith('docs/') for path in changed)
                   or bool(changed & {'mkdocs.yml', '.github/scripts/build_study_docs.py',
                                      '.github/scripts/build_index_table.py',
                                      '.github/scripts/preview_site.py', '.github/yamaa-studies.json',
                                      '.github/workflows/yamaa-site.yml', '.github/scripts/check_ascii.py'}),
    }


def changed_paths(root, base, head):
    return [path for path in subprocess.check_output(
        ['git', 'diff', '--name-only', '--no-renames', '-z', base, head, '--'],
        cwd=root).decode().split('\0') if path]


def git_text(root, rev, path):
    """path's text at rev, or None when rev has no such file (any other Git failure raises)."""
    if not subprocess.check_output(['git', 'ls-tree', '--name-only', rev, '--', path], cwd=root):
        return None
    return subprocess.check_output(['git', 'show', f'{rev}:{path}'], cwd=root).decode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True)
    parser.add_argument('--head', default='HEAD')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    # No API pagination or file-count cap; renames expose both the old and new scope.
    scope = select_checks(root, changed_paths(root, args.base, args.head),
                          lambda path: (git_text(root, args.base, path), git_text(root, args.head, path)))
    print(json.dumps(scope, indent=2))
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
            for key, value in scope.items():
                if key == 'studies':
                    value = {'include': value} if value else {}
                output.write(f'{key}={json.dumps(value, separators=(",", ":"))}\n')


if __name__ == '__main__':
    main()
