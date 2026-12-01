#!/usr/bin/env python3
"""Check the PHMPT files of Pilot 7: the gate every pull request passes.

    python3 .github/scripts/check_phmpt_bundle.py ROOT [--source KIT]

ROOT is the repository root, holding `phmpt/` (the specs, the scripts, the
citations and the results) and `docs/phmpt/` (the pages and `evidence.json`).
In a git work tree the files checked are the ones git would commit: tracked,
or new and not ignored, so the inputs the kit fetched into its ignored folders
are left out. Until 2026-11-27 this gate ran on each export of the private
development repository; Pilot 7 owns it since (phmpt/DECISIONS.md, "Pilot 7
is the source"). CI runs it on every pull request without --source, and
.github/workflows/phmpt-gate.yml, on every pull request that changes a file
of phmpt/ or docs/phmpt/, runs it with --source after fetching every sponsor
program, received define and DM. The pre-push hook (.github/hooks/pre-push)
runs it before a push, with `--source phmpt` when the kit holds fetched
inputs (`reproduce.py fetch --programs` fetches the programs that
phmpt/inputs/programs.csv cites).

The rules:

1. every file matches the allowlist below, and no file has a data or
   document suffix or lies in a study's spec/source/ (sponsor programs and
   documents);
2. every file is ASCII text and the files stay under MAX_BYTES;
3. docs/phmpt/evidence.json has exactly the shape of EVIDENCE: no field
   the schema does not name;
4. no subject identifier appears in any file: the identifier patterns of
   the four studies always, and with --source every USUBJID and SUBJID of
   every fetched DM;
5. with --source, no run of SHINGLE words of the prose also occurs in a
   fetched sponsor program (`<study>/spec/source/program/`) or in the text
   of a fetched received define (`<cut>/spec/define/define-adam.xml`). Prose
   is what a person wrote about the data (prose()): page text outside code,
   the reasons and claims of the JSON files and differences.yaml, the
   comments of the scripts and specs, and any description, method or comment
   a spec keeps. The specs' expressions, names, labels and value maps are
   left out: they state what the submitted data holds, which a reproduction
   must;
6. in a spec, every submission `method` and every origin `description`
   other than a Predecessor's holds PLACEHOLDER: the received define states
   that text, and `reproduce.py define --transcribe` restates it locally
   (owner decision O1 of 2026-11-26).

It prints one line per violation and exits 1 if there is any. A line names
the file, the line and what was found, never the identifier or the copied
words: CI logs are public. It needs the standard library and PyYAML, plus
pyarrow for --source with fetched DMs.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

STUDIES = ("mrna-1273-p201", "mrna-1273-p301", "bnt162-01", "c4591001")
_S = "(?:" + "|".join(re.escape(s) for s in STUDIES) + ")"
_CUT = r"[a-z0-9][a-z0-9-]*"

# Every path the bundle may hold, relative to ROOT. Anything else fails.
ALLOWED = [re.compile(p) for p in (
    r"phmpt/(README|NOTICE)\.md",
    r"phmpt/reproduce\.sh",
    r"phmpt/\.gitignore",
    r"phmpt/(studies\.yaml|yamaa\.lock|requirements\.txt)",
    r"phmpt/DECISIONS\.md",
    r"phmpt/results/[a-z0-9_]+\.json",
    r"phmpt/inputs/(sources\.csv|programs\.csv|zips\.txt)",
    r"phmpt/results/differences\.yaml",
    r"phmpt/scripts/[a-z0-9_/]+\.py",
    r"phmpt/scripts/define/repro/[a-z0-9_]+\.yaml",
    rf"phmpt/{_S}/spec/yamaa/base/[a-z0-9_-]+\.yaml",
    rf"phmpt/{_S}/{_CUT}/spec/yamaa/(resolved/)?(helper/)?[a-z0-9_-]+\.yaml",
    # A resolved spec's record (phmpt/scripts/specs/resolve_specs.py): digests, layers, lines.
    rf"phmpt/{_S}/{_CUT}/spec/yamaa/resolved/(helper/)?[a-z0-9_-]+\.inspection\.json",
    r"docs/phmpt/(evidence|columns)\.json",
    r"docs/phmpt/(index|analysis-set|results|methods|glossary|coverage)\.md",
    r"docs/phmpt/findings/[a-z0-9-]+\.md",
    r"docs/phmpt/review/index\.md",
)]
# Never committed, whatever the allowlist says (phmpt/DECISIONS.md, "Pilot 7 is the source").
DENIED_SUFFIXES = {".parquet", ".xpt", ".jmp", ".sas", ".sas7bdat", ".pdf", ".xsl", ".xml",
                   ".zip", ".csv.gz", ".xlsx", ".xls", ".docx", ".rtf"}
# Where the kit keeps sponsor programs (`reproduce.py fetch --programs`) and documents. FDA
# released the programs as .txt, a suffix the kit's own files use, so the folder is denied.
DENIED_FOLDER = re.compile(rf"phmpt/{_S}/spec/source/")
# The resolved specs (phmpt/DECISIONS.md, "Resolved specs are committed", 2026-11-28) take
# about 14 MB of the bundle; the cap stays well below what a dump of PHMPT data would need.
MAX_BYTES = 40_000_000
SHINGLE = 12
PLACEHOLDER = "Withheld from publication: the received define states this text."
WITHHELD_KEYS = ("method", "description")
SPEC_FILE = re.compile(r"phmpt/.+/spec/yamaa/.+\.ya?ml")

# Subject identifiers as each study writes them (USUBJID, and SUBJID where
# it is distinctive). Checked even when the data is not at hand.
ID_PATTERNS = [re.compile(p) for p in (
    r"\bBNT162-01-\d{3}-\d{2}-\d{4}\b",
    r"\bC4591001[ _-]\d{4}[ _-]\d{8}\b",
    r"\bmRNA-1273-P\d{3}-[A-Z]{2}\d{3}-\d{4}\b",
    r"\b(?:US|CA)\d{7}\b",
)]

# The closed shape of evidence.json. A dict lists every key it may hold
# ("*" for a map with free keys); a list holds items of its one shape; a
# tuple is one of several shapes; a frozenset is a closed set of strings; a
# type is a leaf.
_INT, _STR, _BOOL = int, str, bool
# Who reruns a finding from PHMPT: phmpt-check on each pull request that changes its reproduction (and
# phmpt-rerun weekly), phmpt-rerun weekly and on demand only, or nobody but a reviewer.
RERUN = frozenset({"pull-request", "weekly", "local"})
# The colors of the overview's charts (docs/stylesheets/phmpt.css, phmpt-c-<color>).
COLOR = frozenset({"full", "partial", "defect", "open", "nc", "out"})
_COUNTS = {"*": _INT}
_DATASET = {
    "dataset": _STR, "verdict": _STR, "spec": _STR, "spec_lines": _INT, "layers": [_STR],
    "rows": _INT, "cols": _INT, "cells": _INT, "out_rows": _INT, "out_cols": _INT,
    "mismatched_cells": _INT, "within_tolerance_cells": _INT, "space_only_cells": _INT,
    "redacted_cells": _INT, "mismatched_columns": _COUNTS, "redacted_columns": _COUNTS,
    "malformed_cells": _INT, "malformed_columns": _COUNTS,
    "missing_columns": [_STR], "extra_columns": [_STR], "carried_columns": [_STR],
    "multiset": _BOOL, "rows_unpaired": _INT, "partitions": _INT,
    "missing_input": ({"missing": _STR, "reason": _STR, "decided": _STR, "columns": [_STR],
                       "cells": _COUNTS}, None),
    "submitted_defect": ({"defect": _STR, "reason": _STR, "decided": _STR, "columns": [_STR],
                          "cells": _COUNTS}, None),
    "reasons": [{"kind": _STR, "reason": _STR, "cells": _COUNTS}],
    "unexplained_columns": [_STR],
    "note": (_STR, None),
    "source": ({"zip": _STR, "member": _STR}, None),
}
_DEFINE = {
    "verdict": _STR, "received": _INT, "identical": _INT, "gap_only": _INT, "no_spec": _INT,
    "no_spec_datasets": [_STR], "unexplained": _INT, "gaps": _COUNTS,
    "classes": {"*": {"submitted": _INT, "generated": _INT, "match": _INT, "gap_only": _INT,
                      "no_spec": _INT}},
    "source": {"zip": _STR, "member": _STR},
}
EVIDENCE = {
    "schema_version": _INT,
    # source_commit and collected: the ADaM results; define: the define results, which
    # results/ may hold from another run with the same yamaa.
    "meta": {"yamaa_commit": _STR, "source_commit": _STR, "collected": _STR,
             "define": {"source_commit": _STR, "collected": _STR}},
    "gaps": {"*": {"label": _STR, "title": _STR, "yamaa_issue": _INT}},
    # A finding's result as the overview words and colors it, by the finding's `status`.
    "statuses": {"*": {"label": _STR, "color": COLOR}},
    "studies": {"*": {
        "title": _STR, "sponsor": _STR, "product": _STR,
        "cuts": {"*": {"title": _STR, "application": _STR, "sequence": _STR, "over": (_STR, None),
                       "datasets": [_DATASET], "define": (_DEFINE, None)}},
    }},
    "findings": [{"id": _STR, "kind": _STR, "study": _STR, "cut": _STR, "dataset": (_STR, None),
                  "verdict": _STR, "status": _STR, "claim": _STR, "page": _STR, "ci": RERUN,
                  "reproduce": [_STR]}],
}
SCHEMA_VERSION = 5  # 2 (2026-11-28): meta.define, the provenance of the define results;
# 3 (2026-11-28): a finding's `ci` names who reruns it (RERUN), no longer whether CI does (a bool);
# 4 (2026-11-28): a dataset's `malformed_cells` and `malformed_columns`, submitted cells holding more than
# one value, not compared (phmpt/scripts/verify_compare.py, MALFORMED);
# 5 (2026-11-30): a finding's `status` and the `statuses` that label it, and a defect's short `label`,
# so the review page's table of findings speaks the overview's words


class Row:
    """A list of fixed length whose items take these shapes in order (a compact table row)."""

    def __init__(self, *shapes):
        self.shapes = shapes


# columns.json: every submitted column of a dataset finding, by finding id; each row holds COLUMN_FIELDS.
# `layer` indexes `layers` and `note` indexes `notes`; both are null where the column has none.
COLUMN_FIELDS = ["name", "status", "cells", "redacted", "layer", "line", "note"]
COLUMNS = {
    "schema_version": _INT,
    "fields": [_STR],
    "statuses": {"*": _STR},
    "datasets": {"*": {"layers": [_STR], "notes": [_STR],
                       "columns": [Row(_STR, _STR, _INT, _INT, (_INT, None), (_INT, None), (_INT, None))]}},
}
COLUMNS_VERSION = 1


def shape_errors(value, shape, where="evidence.json") -> list[str]:
    """Where `value` leaves `shape`: a missing or unnamed key, or a wrong type."""
    if isinstance(shape, Row):
        if not isinstance(value, list) or len(value) != len(shape.shapes):
            return [f"{where}: expected a list of {len(shape.shapes)}"]
        return [e for i, (v, s) in enumerate(zip(value, shape.shapes)) for e in shape_errors(v, s, f"{where}[{i}]")]
    if isinstance(shape, tuple):
        for alt in shape:
            if alt is None and value is None or alt is not None and not shape_errors(value, alt, where):
                return []
        return [f"{where}: {type(value).__name__} matches none of its allowed shapes"]
    if isinstance(shape, frozenset):
        return [] if isinstance(value, str) and value in shape else [f"{where}: not one of {', '.join(sorted(shape))}"]
    if isinstance(shape, dict):
        if not isinstance(value, dict):
            return [f"{where}: expected an object"]
        if set(shape) == {"*"}:
            return [e for k, v in value.items() for e in shape_errors(v, shape["*"], f"{where}.{k}")]
        out = [f"{where}.{k}: not in the published schema" for k in value if k not in shape]
        out += [f"{where}.{k}: missing" for k in shape if k not in value]
        return out + [e for k, v in value.items() if k in shape for e in shape_errors(v, shape[k], f"{where}.{k}")]
    if isinstance(shape, list):
        if not isinstance(value, list):
            return [f"{where}: expected a list"]
        return [e for i, v in enumerate(value) for e in shape_errors(v, shape[0], f"{where}[{i}]")]
    if shape is int and isinstance(value, bool) or not isinstance(value, shape):
        return [f"{where}: expected {shape.__name__}"]
    return []


def bundle_files(root: Path) -> list[Path]:
    """The files under phmpt/ and docs/phmpt/ that git would commit; outside a work tree, all of them."""
    listed = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others",
                             "--exclude-standard", "--", "phmpt", "docs/phmpt"], capture_output=True)
    if listed.returncode == 0:
        return sorted(p for p in (root / n for n in listed.stdout.decode().split("\0") if n) if p.is_file())
    out = []
    for top in ("phmpt", "docs/phmpt"):
        base = root / top
        if base.is_dir():
            out += sorted(p for p in base.rglob("*") if p.is_file())
    return out


def unwithheld(text: str) -> list[int]:
    """Lines of a spec whose submission method or origin description is not PLACEHOLDER (rule 6)."""
    import yaml

    lines: list[int] = []

    def walk(node, inside: bool) -> None:
        if isinstance(node, yaml.MappingNode):
            # A Predecessor's description names its source column (DM.AGE), not define text.
            predecessor = any(k.value == "type" and getattr(v, "value", None) == "Predecessor"
                              for k, v in node.value)
            for k, v in node.value:
                if (inside and k.value in WITHHELD_KEYS and isinstance(v, yaml.ScalarNode)
                        and not (k.value == "description" and predecessor)):
                    if v.value != PLACEHOLDER:
                        lines.append(k.start_mark.line + 1)
                else:
                    walk(v, inside or k.value == "submission")
        elif isinstance(node, yaml.SequenceNode):
            for v in node.value:
                walk(v, inside)

    # libyaml's composer gives the same nodes and lines as PyYAML's, many times faster.
    walk(yaml.compose(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)), False)
    return lines


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


def shingles(text: str) -> set[tuple]:
    w = words(text)
    return {tuple(w[i:i + SHINGLE]) for i in range(len(w) - SHINGLE + 1)}


PROSE_KEYS = ("reason", "missing", "claim", "note", "notes", "description", "method", "comment")
_KEYED = re.compile(r"^(\s*-?\s*)(" + "|".join(PROSE_KEYS) + r"):\s?(.*)$")


def _yaml_prose(text: str) -> list[tuple[int, str]]:
    """Comments, and the values of PROSE_KEYS with their continuation lines."""
    out, indent = [], None
    for n, line in enumerate(text.splitlines(), 1):
        stripped = line.lstrip()
        depth = len(line) - len(stripped)
        if indent is not None and stripped and depth > indent and not stripped.startswith("#"):
            out.append((n, stripped))
            continue
        indent = None
        m = _KEYED.match(line)
        if m:
            out.append((n, m.group(3)))
            indent = len(m.group(1).replace("-", " ").rstrip(" ")) if m.group(1).strip() else len(m.group(1))
            continue
        hash_at = line.find(" #") if not stripped.startswith("#") else depth - 1
        if hash_at >= 0 or stripped.startswith("#"):
            out.append((n, line[hash_at + 1:].lstrip("# ")))
    return out


def _json_prose(text: str) -> list[tuple[int, str]]:
    """The strings of PROSE_KEYS, each at the line where the file writes it."""
    found: list[str] = []

    def walk(v, key=None):
        if isinstance(v, dict):
            for k, x in v.items():
                walk(x, k)
        elif isinstance(v, list):
            for x in v:
                walk(x, key)
        elif isinstance(v, str) and key in PROSE_KEYS:
            found.append(v)
    walk(json.loads(text))
    out, at, line = [], 0, 1
    for v in found:  # in file order, so each is looked for after the one before
        pos = text.find(json.dumps(v), at)
        if pos >= 0:
            line += text.count("\n", at, pos)
            at = pos
        out.append((line, v))
    return out


def prose(rel: str, text: str) -> list[tuple[int, str]]:
    """The part of a bundle file a person wrote about the data (rule 5), as (line, text) pieces in
    file order: words that follow each other in the pieces follow each other in the prose."""
    if rel.endswith(".md"):
        def blank(m):  # code is not prose; its line breaks are kept, so lines keep their numbers
            return " " + "\n" * m.group().count("\n")
        text = re.sub(r"`[^`]*`", blank, re.sub(r"```.*?```", blank, text, flags=re.S))
    elif rel.endswith(".json"):
        return _json_prose(text)
    elif rel.endswith((".yaml", ".yml")):
        return _yaml_prose(text)
    return list(enumerate(text.splitlines(), 1))


def source_files(source: Path) -> dict[str, list[Path]]:
    """The fetched inputs the --source rules read, by kind."""
    return {
        "programs": sorted(f for f in source.glob("*/spec/source/program/**/*")
                           if f.is_file() and f.suffix.lower() in {".txt", ".sas"}),
        "defines": sorted(source.glob("*/*/spec/define/define-adam.xml")),
        "DMs": sorted(source.glob("*/*/data/sdtm/dm.parquet")),
    }


def subject_ids(source: Path) -> set[str]:
    """Every USUBJID, and every SUBJID that is not a short number, of every cut's DM."""
    ids: set[str] = set()
    for dm in source_files(source)["DMs"]:
        import pyarrow.parquet as pq

        with open(dm, "rb") as fh:
            if fh.read(4) != b"PAR1":
                raise SystemExit(f"{dm} is not a Parquet file: fetch it again (scripts/reproduce.py fetch)")
        t = pq.read_table(dm, columns=["USUBJID", "SUBJID"]).to_pydict()
        ids.update(v.strip() for v in t["USUBJID"] if v and v.strip())
        ids.update(v.strip() for v in t["SUBJID"] if v and (len(v.strip()) >= 8 or not v.strip().isdigit()))
    return ids


def sponsor_texts(source: Path):
    """(where, text) of every fetched sponsor program and of the text of every received define."""
    import xml.etree.ElementTree as ET

    files = source_files(source)
    for f in files["programs"]:
        yield f"the sponsor program {f.relative_to(source).as_posix()}", f.read_text(errors="replace")
    for d in files["defines"]:
        text = " ".join(e.text or "" for e in ET.parse(d).iter() if e.tag.endswith("TranslatedText"))
        yield f"the received define of {d.relative_to(source).parts[0]}/{d.relative_to(source).parts[1]}", text


def copied_runs(texts: dict[str, str], source: Path) -> list[str]:
    """Rule 5: one line per bundle file whose prose shares a run of SHINGLE words with a sponsor
    program or received define. The line gives where the runs start and which sponsor text holds
    them, never the words. Only the bundle's runs are held; each sponsor text is matched against them."""
    prose_words: dict[str, tuple[list[str], list[int]]] = {}
    ours: set[tuple] = set()
    for rel, text in texts.items():
        try:
            pieces = prose(rel, text)
        except ValueError:  # evidence.json that is not JSON is reported above
            continue
        w, at = [], []
        for line, piece in pieces:
            for x in words(piece):
                w.append(x)
                at.append(line)
        prose_words[rel] = (w, at)
        ours.update(tuple(w[i:i + SHINGLE]) for i in range(len(w) - SHINGLE + 1))
    where: dict[tuple, str] = {}
    for label, text in sponsor_texts(source):
        for run in shingles(text) & ours:
            where.setdefault(run, label)
    del ours
    if not where:
        return []
    errors = []
    for rel, (w, at) in prose_words.items():
        hits = [(at[i], r) for i in range(len(w) - SHINGLE + 1) if (r := tuple(w[i:i + SHINGLE])) in where]
        if not hits:
            continue
        lines = sorted({line for line, _ in hits})
        labels = list(dict.fromkeys(where[r] for _, r in hits))  # in the order the file repeats them
        more = f" and {len(labels) - 1} other sponsor text(s)" if len(labels) > 1 else ""
        errors.append(f"{rel}:{lines[0]}: {len({r for _, r in hits})} run(s) of {SHINGLE} words also in "
                      f"{labels[0]}{more}; at line(s) {', '.join(map(str, lines[:10]))}"
                      + (", ..." if len(lines) > 10 else ""))
    return errors


def check(root: Path, source: Path | None = None) -> list[str]:
    errors: list[str] = []
    files = bundle_files(root)
    if not any(f.relative_to(root).as_posix() == "docs/phmpt/evidence.json" for f in files):
        errors.append("docs/phmpt/evidence.json: missing")
    total = 0
    texts: dict[str, str] = {}
    for f in files:
        rel = f.relative_to(root).as_posix()
        total += f.stat().st_size
        if any(rel.lower().endswith(s) for s in DENIED_SUFFIXES):
            errors.append(f"{rel}: a data or document file; never published")
            continue
        if DENIED_FOLDER.match(rel):
            errors.append(f"{rel}: a sponsor program or document; never published")
            continue
        if not any(p.fullmatch(rel) for p in ALLOWED):
            errors.append(f"{rel}: not in the publication allowlist")
            continue
        raw = f.read_bytes()
        bad = next((i for i, b in enumerate(raw) if b > 0x7F), None)
        if bad is not None:
            line = raw.count(b"\n", 0, bad) + 1
            errors.append(f"{rel}:{line}: non-ASCII byte 0x{raw[bad]:02X}")
            continue
        texts[rel] = raw.decode("ascii")
    if total > MAX_BYTES:
        errors.append(f"bundle: {total:,} bytes, more than {MAX_BYTES:,}")
    if "docs/phmpt/evidence.json" in texts:
        try:
            ev = json.loads(texts["docs/phmpt/evidence.json"])
        except ValueError as e:
            errors.append(f"docs/phmpt/evidence.json: not JSON ({e})")
        else:
            errors += shape_errors(ev, EVIDENCE)
            if ev.get("schema_version") != SCHEMA_VERSION:
                errors.append(f"docs/phmpt/evidence.json: schema_version is not {SCHEMA_VERSION}")
    if "docs/phmpt/columns.json" in texts:
        try:
            cols = json.loads(texts["docs/phmpt/columns.json"])
        except ValueError as e:
            errors.append(f"docs/phmpt/columns.json: not JSON ({e})")
        else:
            errors += shape_errors(cols, COLUMNS, "columns.json")
            if cols.get("fields") != COLUMN_FIELDS:
                errors.append(f"docs/phmpt/columns.json: fields are not {COLUMN_FIELDS}")
            if cols.get("schema_version") != COLUMNS_VERSION:
                errors.append(f"docs/phmpt/columns.json: schema_version is not {COLUMNS_VERSION}")
    for rel, text in texts.items():
        if SPEC_FILE.fullmatch(rel):
            try:
                lines = unwithheld(text)
            except Exception as e:  # noqa: BLE001  a spec that is not YAML is the finding
                errors.append(f"{rel}: not YAML ({str(e).splitlines()[0]})")
                continue
            if lines:
                errors.append(f"{rel}:{lines[0]}: {len(lines)} submission method or description text(s) "
                              "where the placeholder belongs")
    for rel, text in texts.items():
        for p in ID_PATTERNS:
            m = p.search(text)
            if m:
                errors.append(f"{rel}:{text.count(chr(10), 0, m.start()) + 1}: a subject identifier pattern")
                break
    if source is not None:
        ids = subject_ids(source)
        for rel, text in texts.items():
            # Tokens, and runs of three for identifiers written with spaces; each at its offset.
            tokens = [(m.group(), m.start()) for m in re.finditer(r"[A-Za-z0-9][A-Za-z0-9-]*", text)]
            grams = tokens + [(" ".join(t for t, _ in tokens[i:i + 3]), tokens[i][1])
                              for i in range(len(tokens) - 2)]
            hit = [(at, g) for g, at in grams if g in ids]
            if hit:
                errors.append(f"{rel}:{text.count(chr(10), 0, min(hit)[0]) + 1}: holds "
                              f"{len({g for _, g in hit})} subject identifier(s) of the submitted data")
        errors += copied_runs(texts, source)
    return errors


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", type=Path, help="the repository root, holding phmpt/ and docs/phmpt/")
    ap.add_argument("--source", type=Path,
                    help="a folder laid out like phmpt/ holding fetched inputs (phmpt/ itself after "
                         "reproduce.py fetch), for the data-backed checks")
    args = ap.parse_args()
    errors = check(args.root.resolve(), args.source.resolve() if args.source else None)
    for e in errors:
        print(f"ERROR: {e}")
    n = len(bundle_files(args.root))
    if args.source:
        found = source_files(args.source.resolve())
        against = "against " + ", ".join(f"{len(v)} fetched {k}" for k, v in found.items())
    else:
        against = "no --source: identifier patterns only, no copied-text check"
    print(f"PHMPT check: {n} file(s), {len(errors)} error(s) ({against})")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
