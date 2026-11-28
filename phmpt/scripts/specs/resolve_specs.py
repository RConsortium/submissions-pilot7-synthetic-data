#!/usr/bin/env python3
"""Save the resolved spec of every dataset and helper spec, as yamaa composes it.

A dataset spec is a stack of layers: the study's base layer
(<study>/spec/yamaa/base/), often an earlier cut's spec (`parent:`), and the
cut's own file. yamaa composes them into one specification (LAYER-1 to
LAYER-11). This script saves that composition beside the layers, so a reviewer
reads one file per dataset, and the site reads the same file:

    <study>/<cut>/spec/yamaa/<dataset>.yaml                       authored layer
    <study>/<cut>/spec/yamaa/resolved/<dataset>.yaml              resolved spec
    <study>/<cut>/spec/yamaa/resolved/<dataset>.inspection.json   its record
    (helper specs likewise, under helper/ and resolved/helper/)

The resolved YAML is the specification `yamaa resolve` returns, in the order
the layers write it, with the defaults the engine fills in written out. It is
a spec itself: yamaa checks it and resolves it to the same specification. A
`schema:` link to a helper spec names the helper's resolved file instead.

The inspection record names the yamaa release (yamaa.lock), the layers, a
sha256 of each file the resolution read and of the resolved YAML, and for
each column the layer and line that write its derivation. The site
(scripts/site/) reads these two files instead of the layers, and the
publication gate compares the digests, so a pull request that edits a layer
without rerunning this script fails.

    python scripts/specs/resolve_specs.py          write every resolved spec
    python scripts/specs/resolve_specs.py --check  fail if one differs from what yamaa resolves now

Run from phmpt/ with the kit's venv (sh reproduce.sh setup), which installs
the yamaa release of yamaa.lock. Reads no data.
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import importlib.metadata
import json
import os
import re
import sys
from pathlib import Path

import yaml

KIT = Path(__file__).resolve().parents[2]
FORMAT = "pilot7.phmpt-resolved-specification"
HEADER = ("# Resolved by yamaa {version} from the layers its .inspection.json lists, by\n"
          "# scripts/specs/resolve_specs.py. Edit the layers, not this file, then rerun it.\n")


def lock() -> dict:
    """The yamaa release and tag commit in yamaa.lock."""
    return {k: v for k, v in (line.split(":", 1) for line in (KIT / "yamaa.lock").read_text().splitlines()
                              if line and not line.startswith("#")) for v in [v.strip()]}


def authored_specs() -> list[Path]:
    """Every dataset and helper spec of every cut in studies.yaml, in a stable order."""
    studies = yaml.safe_load((KIT / "studies.yaml").read_text())
    out = []
    for study, st in studies.items():
        for cut in st["cuts"]:
            d = KIT / study / cut / "spec/yamaa"
            out += sorted(d.glob("*.yaml")) + sorted(d.glob("helper/*.yaml"))
    return out


def resolved_path(spec: Path) -> Path:
    """<cut>/spec/yamaa/[helper/]<name>.yaml -> <cut>/spec/yamaa/resolved/[helper/]<name>.yaml"""
    parts = spec.relative_to(KIT).parts
    i = parts.index("yamaa")
    return KIT.joinpath(*parts[:i + 1], "resolved", *parts[i + 1:])


def rel(p) -> str:
    return Path(p).resolve().relative_to(KIT).as_posix()


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("ascii")).hexdigest()


class _Dumper(yaml.CSafeDumper if hasattr(yaml, "CSafeDumper") else yaml.SafeDumper):
    pass


# PyYAML leaves `08` or `1e3` unquoted (they are not YAML 1.1 numbers), and yamaa reads YAML 1.2,
# where they are. Quote every string that could read as a number, a boolean or null.
_AMBIGUOUS = re.compile(r"[-+.]?[0-9].*|[-+]?\.(inf|nan)|(true|false|yes|no|on|off|null|y|n|~)?", re.I | re.S)
_Dumper.add_representer(str, lambda d, s: d.represent_scalar(
    "tag:yaml.org,2002:str", s, style="'" if _AMBIGUOUS.fullmatch(s) else None))


def dump(value) -> str:
    return yaml.dump(value, Dumper=_Dumper, sort_keys=False, allow_unicode=False, width=100)


def ordered(entry: dict):
    """The resolved specification in the order its layers write it (mapping_order)."""
    order = entry["mapping_order"]

    def walk(v, ptr=""):
        if isinstance(v, dict):
            return {k: walk(v[k], ptr + "/" + k.replace("~", "~0").replace("/", "~1")) for k in order.get(ptr, list(v))}
        if isinstance(v, list):
            return [walk(x, f"{ptr}/{i}") for i, x in enumerate(v)]
        return v
    return walk(entry["specification"])


def element(doc, path: str):
    """The container and key that a spec path such as `input.EV1X.schema` names."""
    value = parent = key = None
    value = doc
    for tok in re.findall(r"[^.\[\]]+", path):
        parent = value
        if isinstance(parent, list):
            key = int(tok) if tok.isdigit() else next(
                i for i, it in enumerate(parent) if isinstance(it, dict) and it.get("name", it.get("id")) == tok)
        else:
            key = tok
        value = parent[key]
    return parent, key


def column_origins(entry: dict, layers: list[str]) -> dict[str, list[int]]:
    """{column: [index into layers, line]}: where the column's derivation is written, else the column."""
    origins = entry["origins"]
    out = {}
    for i, col in enumerate(entry["specification"].get("columns") or []):
        o = origins.get(f"/columns/{i}/derivation") or origins.get(f"/columns/{i}")
        if o and o.get("declaring_source") and o.get("line"):
            src = rel(o["declaring_source"])
            if src in layers:
                out[col["name"]] = [layers.index(src), o["line"]]
    return out


def resolve_one(spec: Path, release: dict) -> tuple[str, str]:
    """The resolved YAML and the inspection record of one authored spec."""
    import yamaa

    entry = yamaa.spec(str(spec)).resolve()["entries"][0]
    target = resolved_path(spec)
    model = ordered(entry)
    read = [rel(p) for p in entry["layers"]]
    for r in entry["resources"]:
        if r["role"] == "producer_schema":  # a helper spec: link its resolved file
            producer = Path(r["location"]["path"]).resolve()
            parent, key = element(model, r["spec_path"])
            parent[key] = Path(os.path.relpath(resolved_path(producer), target.parent)).as_posix()
            read.append(rel(producer))
        elif r["role"] not in ("input_data", "output_data", "parent_specification"):
            raise SystemExit(f"{rel(spec)}: resource {r['role']} at {r['spec_path']} is new to this script")
    text = HEADER.format(version=release["version"]) + dump(model)
    layers = [rel(p) for p in entry["layers"]]
    record = {
        "format": FORMAT, "artifact_version": 1,
        "yamaa_version": release["version"], "yamaa_revision": release["commit"],
        "entry": rel(spec), "layers": layers,
        "inputs": {p: sha256((KIT / p).read_text(encoding="ascii")) for p in dict.fromkeys(read)},
        "files": {rel(target): sha256(text)},
        "columns": column_origins(entry, layers),
    }
    js = json.dumps(record, indent=1, ensure_ascii=True)
    js = re.sub(r"\[\s+(\d+),\s+(\d+)\s+\]", r"[\1, \2]", js) + "\n"
    return text, js


def admitted(target: Path, entry_spec: dict) -> str | None:
    """None when yamaa checks the written resolved spec and resolves it to the same specification
    (a helper's schema link aside); otherwise what differs."""
    import yamaa

    checked = yamaa.spec(str(target)).check()
    if checked.status != "succeeded":
        return f"yamaa check: {[i['condition'] for i in checked.issues.to_pylist()][:5]}"
    again = yamaa.spec(str(target)).resolve()["entries"][0]["specification"]

    def unlinked(s):
        s = json.loads(json.dumps(s))
        for v in (s.get("input") or {}).values():
            if isinstance(v, dict):
                v.pop("schema", None)
        return json.dumps(s, sort_keys=True)
    return None if unlinked(again) == unlinked(entry_spec) else "resolves to another specification"


def authored_path(resolved: Path) -> Path:
    """The inverse of resolved_path: <cut>/spec/yamaa/resolved/x.yaml -> <cut>/spec/yamaa/x.yaml"""
    parts = resolved.resolve().relative_to(KIT).parts
    i = parts.index("resolved")
    return KIT.joinpath(*parts[:i], *parts[i + 1:])


@functools.lru_cache(maxsize=None)
def load_resolved(spec: Path) -> tuple[dict, dict]:
    """(resolved spec, inspection record) of an authored spec, read without yamaa. Refuses a saved
    copy that is missing, edited by hand, from another yamaa release, or older than a file it read."""
    spec = Path(spec).resolve()
    target = resolved_path(spec)
    inspection = target.with_suffix(".inspection.json")
    again = "; run python scripts/specs/resolve_specs.py"
    if not target.is_file() or not inspection.is_file():
        raise ValueError(f"{rel(spec)}: no resolved spec{again}")
    record = json.loads(inspection.read_text())
    text = target.read_text(encoding="ascii")
    release = lock()
    if (record.get("format"), record.get("artifact_version"), record.get("entry")) != (FORMAT, 1, rel(spec)):
        raise ValueError(f"{rel(inspection)}: not the inspection record of {rel(spec)}{again}")
    if (record["yamaa_version"], record["yamaa_revision"]) != (release["version"], release["commit"]):
        raise ValueError(f"{rel(target)}: resolved by yamaa {record['yamaa_version']}, but yamaa.lock pins "
                         f"{release['version']}{again}")
    if record["files"] != {rel(target): sha256(text)}:
        raise ValueError(f"{rel(target)}: changed since it was resolved{again}")
    for p, digest in record["inputs"].items():
        f = KIT / p
        if not f.is_file() or sha256(f.read_text(encoding="ascii")) != digest:
            raise ValueError(f"{rel(target)}: {p} changed since it was resolved{again}")
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    return yaml.load(text, Loader=loader), record


def engine_ok(release: dict) -> str | None:
    import yamaa

    if yamaa.info()["version"] != release["version"]:
        return f"yamaa {yamaa.info()['version']} is installed; yamaa.lock pins {release['version']}"
    # A local build reports its version too: only the release from PyPI identifies the tag commit.
    if importlib.metadata.distribution("yamaa").read_text("direct_url.json"):
        return "yamaa was installed from a local file or a repository, not the PyPI release yamaa.lock pins"
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="write nothing; exit 1 if a saved file is stale")
    args = ap.parse_args()
    release = lock()
    problem = engine_ok(release)
    if problem:
        print(f"resolve_specs: {problem} (sh reproduce.sh setup)", file=sys.stderr)
        return 2
    specs = authored_specs()
    expected: dict[Path, str] = {}
    for spec in specs:
        text, record = resolve_one(spec, release)
        target = resolved_path(spec)
        expected[target] = text
        expected[target.with_suffix(".inspection.json")] = record
    existing = {p for p in KIT.glob("*/*/spec/yamaa/resolved/**/*") if p.is_file()}
    if args.check:
        stale = sorted({p for p in existing ^ set(expected)}
                       | {p for p, t in expected.items() if p.exists() and p.read_text() != t})
        for p in stale:
            print(f"stale: {rel(p) if p.exists() else p.relative_to(KIT).as_posix()}")
        print(f"{len(specs)} resolved specs: {'all current' if not stale else f'{len(stale)} files stale'}"
              + ("" if not stale else "; run python scripts/specs/resolve_specs.py"))
        return 1 if stale else 0
    for p, t in expected.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t, encoding="ascii")
    for p in existing - set(expected):
        p.unlink()
    import yamaa

    bad = [f"{rel(resolved_path(s))}: {why}" for s in specs
           if (why := admitted(resolved_path(s), yamaa.spec(str(s)).resolve()["entries"][0]["specification"]))]
    print(*bad, sep="\n") if bad else None
    print(f"wrote {len(specs)} resolved specs under <cut>/spec/yamaa/resolved/"
          + (f"; {len(bad)} do not resolve back to their layers" if bad else "; each resolves back to its layers"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
