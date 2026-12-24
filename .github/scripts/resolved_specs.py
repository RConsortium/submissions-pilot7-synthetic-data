#!/usr/bin/env python3
"""Save and check each study's resolved specifications: one YAML file per dataset."""

import argparse
import hashlib
import importlib.metadata
from pathlib import Path
import tempfile

import yaml

from study_evidence import engine_version

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot_path(root, path):
    root, path = Path(root).resolve(), Path(path).resolve()
    parts = path.relative_to(root).parts
    if parts[1:3] != ("spec", "yamaa") or "resolved" in parts[3:]:
        raise ValueError(f"{path}: expected a study specification under spec/yamaa")
    return root.joinpath(*parts[:3], "resolved", *parts[3:])


def resolved_model(root, path):
    """The saved resolved YAML of an authored specification, read without yamaa."""
    target = snapshot_path(root, path)
    if not target.is_file():
        study = target.relative_to(Path(root).resolve()).parts[0]
        raise ValueError(f"{target}: missing resolved specification; run resolved_specs.py {study}")
    return yaml.safe_load(target.read_text())


def assert_engine(root, study):
    """Require the released yamaa the study pins, installed from PyPI."""
    expected = engine_version(root, study)
    installed = importlib.metadata.distribution("yamaa")
    if installed.version != expected:
        raise ValueError(f"{study}: yamaa {installed.version} is installed; requirements pin {expected}")
    # A local or repository build reports a version too; only PyPI identifies the release.
    if installed.read_text("direct_url.json"):
        raise ValueError(f"{study}: install the released yamaa {expected} from PyPI, not a source build")
    return expected


def specification_packet(root, path):
    """What publication shows for one specification.

    The model is the saved resolved YAML. The engine adds which source file
    wrote each value, so validation records it while yamaa is installed.
    """
    import yamaa
    from study_dashboard.specifications import capture_specification

    root, path = Path(root).resolve(), Path(path).resolve()
    target = snapshot_path(root, path)
    model = resolved_model(root, path)
    project = yamaa.project(root / path.relative_to(root).parts[0] / "spec/yamaa/project.yaml")
    packet = capture_specification(root, path, project.spec(model["domain"]).resolve())
    packet["model"] = model
    packet["snapshot"] = {"path": target.relative_to(root).as_posix(), "sha256": digest(target)}
    return packet


def execution_project(root, study):
    return Path(root) / study / "spec/yamaa/resolved/project.yaml"


def process_study(root, study, check=False):
    """Resolve every declared section; never read clinical data or run project code."""
    import yamaa
    from composed_specs import admit, project as composed_project, specification, write_yaml

    root = Path(root).resolve()
    assert_engine(root, study)
    project_file = root / study / "spec/yamaa/project.yaml"
    declaration = yaml.safe_load(project_file.read_text())
    project = yamaa.project(project_file)
    entries = {}
    for section in ("sdtm", "adam", "send"):
        for relative in declaration.get(section, {}).get("specs", []):
            path = (project_file.parent / relative).resolve()
            domain = yaml.safe_load(path.read_text())["domain"]
            entries[path] = next(e for e in project.spec(domain).resolve()["entries"]
                                 if Path(e["entry"]).resolve() == path)
    directory = project_file.parent / "resolved"
    producers = {path: snapshot_path(root, path) for path in entries}
    # A sibling directory has the same relative paths to study data, codelists
    # and functions. Check every generated file before promoting any of them.
    with tempfile.TemporaryDirectory(prefix=".resolved-", dir=project_file.parent) as temporary:
        stage = Path(temporary)
        write_yaml(stage / "project.yaml", composed_project(
            declaration, project_file, execution_project(root, study)))
        for path, entry in entries.items():
            target = producers[path]
            write_yaml(stage / target.relative_to(directory), specification(root, entry, target, producers))
        admit(stage)
        expected = {directory / p.relative_to(stage): p.read_text()
                    for p in stage.rglob("*") if p.is_file()}
    existing = {p for p in directory.rglob("*") if p.is_file()} if directory.exists() else set()
    if check:
        changed = existing ^ set(expected)
        changed.update(p for p, text in expected.items() if p.is_file() and p.read_text() != text)
        if changed:
            names = ", ".join(p.relative_to(root).as_posix() for p in sorted(changed))
            raise ValueError(f"{study}: stale or missing resolved specifications: {names}; run resolved_specs.py {study}")
    else:
        # Resolve the whole project successfully before replacing any file.
        for target, text in expected.items():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="ascii")
        for obsolete in existing - set(expected):
            obsolete.unlink()
    return len(entries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("studies", nargs="*")
    parser.add_argument("--check", action="store_true", help="Refuse drift without rewriting files")
    args = parser.parse_args()
    studies = args.studies or sorted(p.parent.parent.parent.name for p in ROOT.glob("*/spec/yamaa/project.yaml"))
    for study in studies:
        count = process_study(ROOT, study, args.check)
        print(f"{study}: {'checked' if args.check else 'saved'} {count} resolved specifications", flush=True)


if __name__ == "__main__":
    main()
