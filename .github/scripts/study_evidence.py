"""Shared project inventory and publication checks for study evidence."""

import json
import os
import re
from pathlib import Path


def catalog(root):
    return json.loads((root / '.github/yamaa-studies.json').read_text())


def project_specs(root, study):
    import yaml

    project = root / study / 'spec/yamaa/project.yaml'
    declaration = yaml.safe_load(project.read_text())
    specs = declaration['adam']['specs']
    if not specs:
        raise ValueError(f'{study}: project has no active specifications')
    result = []
    for relative in specs:
        path = project.parent / relative
        domain = yaml.safe_load(path.read_text())['domain']
        result.append((domain, path))
    if len({name for name, _ in result}) != len(result):
        raise ValueError(f'{study}: duplicate project domains')
    return result


def shared_layers(root, study):
    """Repository files outside a study that its specifications inherit.

    Follows each specification's `parent` and `include`, as written, to the
    shared layers under the root spec/yamaa/. Validation records every source
    the engine reads, and publication refuses one this list leaves out.
    """
    import yaml

    root = Path(root).resolve()
    base = (root / study).resolve()
    directory = root / study / 'spec/yamaa'
    pending = sorted(p for p in directory.rglob('*') if p.suffix in {'.yaml', '.yml'}
                     and p.relative_to(directory).parts[0] != 'resolved') if directory.is_dir() else []
    seen, found = set(), set()
    while pending:
        path = pending.pop().resolve()
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        declaration = yaml.safe_load(path.read_text())
        if not isinstance(declaration, dict):
            continue
        for link in [declaration.get('parent'), *(declaration.get('include') or [])]:
            if isinstance(link, str):
                target = (path.parent / link).resolve()
                pending.append(target)
                if not target.is_relative_to(base) and target.is_relative_to(root):
                    found.add(target.relative_to(root).as_posix())
    return sorted(found)


def reviewed_datasets(root, study):
    """Project datasets with committed consistency-review claims, in project order."""
    if not (root / study / 'spec/yamaa/project.yaml').exists():
        return []
    review = root / study / 'spec/review'
    return [domain for domain, _ in project_specs(root, study)
            if (review / f'{domain.lower()}-claims.json').is_file()]


def validate_verifications(root, entries, reports, verifications, revision):
    """Refuse documented-rule findings from another commit, engine or dataset set.

    Every study with reviewed datasets needs a verification report from this
    revision, with the validation's engine, covering exactly those datasets.
    """
    for name in entries:
        reviewed = reviewed_datasets(root, name) if reports[name]['status'] != 'pending' else []
        report = verifications.get(name)
        if not reviewed:
            if report is not None:
                raise ValueError(f'{name}: verification report for a study without review claims')
            continue
        if report is None:
            raise ValueError(f'{name}: reviewed datasets {reviewed} have no verification report; '
                             'run verify_derivations.py --reviewed')
        if report.get('schema_version') != 2 or report.get('study') != name:
            raise ValueError(f'{name}: unsupported or misnamed verification report')
        if report.get('revision') != revision:
            raise ValueError(f'{name}: verification report is not from this source commit')
        if report.get('yamaa_version') != reports[name]['yamaa_version']:
            raise ValueError(f'{name}: verification report uses a different yamaa release')
        if [d['dataset'] for d in report.get('datasets', [])] != reviewed:
            raise ValueError(f'{name}: verification report does not cover exactly {reviewed}')


def engine_version(root, study):
    """The yamaa release a study installs from PyPI."""
    path = root / study / 'program/adam/python/requirements.txt'
    matches = re.findall(r'^yamaa==(\d+\.\d+\.\d+)$', path.read_text(), re.MULTILINE)
    if len(matches) != 1:
        raise ValueError(f'{study}: requirements must pin one yamaa release')
    return matches[0]


def validate_reports(root, entries, reports, expected_commit=None):
    """Refuse incomplete, failed, stale or overstated publication evidence."""
    versions, commits = set(), set()
    for name, entry in entries.items():
        report = reports[name]
        if report['study'] != name:
            raise ValueError(f'{name}: wrong study in evidence')
        commit = report.get('repository_commit')
        commits.add(commit)
        if expected_commit and commit != expected_commit:
            raise ValueError(f'{name}: evidence is not from this source commit')
        status = report.get('status')
        project = root / name / 'spec/yamaa/project.yaml'
        if status == 'pending':
            if not entry.get('allow_pending') or project.exists() or report['datasets']:
                raise ValueError(f'{name}: unexpected pending project')
            continue
        if status != 'succeeded' or not project.exists():
            raise ValueError(f'{name}: project did not succeed')
        version = engine_version(root, name)
        if report['yamaa_version'] != version:
            raise ValueError(f'{name}: evidence uses a different yamaa release')
        versions.add(version)
        expected = {domain: path.relative_to(root).as_posix()
                    for domain, path in project_specs(root, name)}
        datasets = report['datasets']
        if len(datasets) != len(expected) or {d['domain'] for d in datasets} != set(expected):
            raise ValueError(f'{name}: incomplete or duplicate dataset evidence')
        for dataset in datasets:
            if dataset['spec'] != expected[dataset['domain']]:
                raise ValueError(f'{name}: specification path does not match project')
            if dataset['build'] != 'succeeded':
                raise ValueError(f'{name}: dataset build failed')
            comparison = dataset['comparison']
            allowed = {'passed'} if entry['comparison'] == 'official' else {'passed', 'unavailable'}
            if comparison not in allowed:
                raise ValueError(f'{name}: invalid or missing reference comparison')
            if any(type(dataset[k]) is not int or dataset[k] < 0 for k in ('rows', 'columns')):
                raise ValueError(f'{name}: invalid dataset dimensions')
    if len(commits) != 1:
        raise ValueError('Study evidence comes from different source commits')
    if len(versions) > 1:
        raise ValueError('Study evidence uses different yamaa releases')


if __name__ == '__main__':
    # Emit the publication catalog as a GitHub Actions matrix.
    studies = json.dumps(list(catalog(Path(__file__).resolve().parents[2])))
    print(studies)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
            output.write(f'studies={studies}\n')
