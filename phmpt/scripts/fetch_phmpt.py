#!/usr/bin/env python3
"""Fetch a cut's submitted datasets from PHMPT (python scripts/reproduce.py fetch).

inputs/sources.csv lists every dataset file the repository holds, and each
cut's received define-adam.xml, with the PHMPT Full Productions zip and the
zip member it came from. For each file in scope this reads only that member
from the zip on PHMPT's storage, with HTTP range requests (the zips are up to
tens of GB; a member is read without the rest), and writes it at its
repository path, or under --out-data to compare with the repository copy: a
SAS transport file converted to Parquet (scripts/convert_xpt.py), a define
copied byte for byte.

Forty files exist on PHMPT only as JMP tables (P301 and C4591001, format jmp).
Each is converted to Parquet by scripts/convert_jmp.py, a port of
JMPReader.jl (fetch_jmp), and its row and column counts are checked against
inputs/sources.csv; a conversion with other counts is deleted and reported.
The original is read into the system's temporary folder and deleted once
converted; with jmp=True (`fetch --jmp`) it is kept as <path>.jmp beside its
conversion, to compare the two in JMP.

A file already at its repository path is kept, so a rerun reads only what is
missing. A Parquet is kept when its row and column counts are the ones
inputs/sources.csv records; an interrupted conversion has fewer rows or no
footer and is fetched again. A define is kept when it parses as XML: it is
written as <name>.part and renamed once complete, and a copy cut short by an
older run that wrote in place does not parse. With jmp=True a JMP table is
kept only when its original <path>.jmp is there too.
refresh=True (`fetch --refresh`) fetches every file again; --out-data always
does.

Needs pyreadstat and zipfile-deflate64 (several zips use Deflate64).
"""
from __future__ import annotations

import collections
import csv
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "site"))


def norm(name: str) -> str:
    return " ".join(name.lower().replace(" to -", "-").split())


def sources(scope, dataset):
    want = set(scope)
    for r in csv.DictReader(open(ROOT / "inputs/sources.csv")):
        if (r["study"], r["cut"]) in want and (not dataset or Path(r["path"]).stem == dataset):
            yield r


def dest_path(r, out_data=None) -> Path:
    return (Path(out_data) if out_data else ROOT) / r["path"]


def present(r, dest, jmp_original=False) -> bool:
    """True when dest already holds this source row's file (see the module docstring)."""
    if not dest.exists():
        return False
    if r["format"] == "xml":
        import xml.etree.ElementTree as ET
        try:
            ET.parse(dest)
        except ET.ParseError:
            return False
        return True
    if r["format"] not in ("xpt", "jmp"):
        return True
    if r["format"] == "jmp" and jmp_original and not dest.with_suffix(".jmp").exists():
        return False
    import pyarrow.parquet as pq
    try:
        m = pq.ParquetFile(dest).metadata
    except (OSError, ValueError):  # no footer: an interrupted write, or a Git LFS pointer
        return False
    return (m.num_rows, m.num_columns) == (int(r["rows"]), int(r["columns"]))


def write_complete(dest, write):
    """Run write(path) on dest.part, then rename it to dest: dest exists only complete."""
    part = dest.with_name(dest.name + ".part")
    try:
        write(part)
        os.replace(part, dest)
    finally:
        part.unlink(missing_ok=True)


def fetch(scope, dataset=None, out_data=None, dry_run=False, jmp_files=False, refresh=False) -> int:
    rows = list(sources(scope, dataset))
    want = [r for r in rows if r["format"] in ("xpt", "jmp", "xml")]
    keep = set() if refresh or out_data else {r["path"] for r in want if present(r, dest_path(r), jmp_files)}
    todo = [r for r in want if r["path"] not in keep]
    n = collections.Counter(r["format"] for r in todo)
    print(f"{n['xpt']} SAS transport files, {n['jmp']} JMP tables and {n['xml']} defines to fetch"
          + (" (JMP originals kept as <path>.jmp)" if jmp_files and n["jmp"] else "")
          + (f"; {len(keep)} files already present, kept (--refresh fetches them again)" if keep else ""))
    if dry_run:
        for r in rows:
            kept = "  present, kept" if r["path"] in keep else ""
            print(f"  {r['path']}  <-  {r['zip'].rsplit('/', 1)[-1]} : {r['member']}  ({r['format']}){kept}")
        return 0
    if not todo:
        return 0
    import zipfile_deflate64  # noqa: F401  registers Deflate64 with zipfile
    from convert_xpt import convert_file
    from httpzip import HTTPRangeFile
    import io

    def copy_member(z, member):
        def write(path):
            with z.open(member) as src, open(path, "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 22)
        return write

    by_zip: dict[str, list] = {}
    for r in todo:
        by_zip.setdefault(r["zip"], []).append(r)
    bad = 0
    for url, items in by_zip.items():
        z = zipfile.ZipFile(io.BufferedReader(HTTPRangeFile(url), buffer_size=1 << 22))
        names = {norm(i.filename.rsplit("/", 1)[-1]): i.filename for i in z.infolist()}
        for r in items:
            member = names.get(norm(r["member"]))
            if member is None:
                print(f"  {r['path']}: {r['member']} is not in {url}"); bad += 1; continue
            dest = dest_path(r, out_data)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if r["format"] == "jmp":  # a JMP table, converted to Parquet here
                bad += fetch_jmp(copy_member(z, member), r, dest, out_data, keep=jmp_files)
                continue
            if r["format"] == "xml":  # a received define: its bytes, unchanged
                write_complete(dest, copy_member(z, member))
                note = ""
                if out_data and (ROOT / r["path"]).exists():
                    same = dest.read_bytes() == (ROOT / r["path"]).read_bytes()
                    note = "  equal to the repository copy" if same else "  DIFFERS from the repository copy"
                    bad += not same
                print(f"  {r['path']}: {dest.stat().st_size:,} bytes{note}")
                continue
            with tempfile.TemporaryDirectory() as tmp:
                xpt_path = os.path.join(tmp, "data.xpt")
                with z.open(member) as src, open(xpt_path, "wb") as dst:
                    shutil.copyfileobj(src, dst, 1 << 22)
                write_complete(dest, lambda path: convert_file(xpt_path, str(path), url.rsplit("/", 1)[-1]))
            note = ""
            if out_data and (ROOT / r["path"]).exists():
                import pyarrow.parquet as pq
                a, b = pq.read_table(dest), pq.read_table(ROOT / r["path"])
                note = "  equal to the repository copy" if a.equals(b) else "  DIFFERS from the repository copy"
                bad += not a.equals(b)
            print(f"  {r['path']}: {pq_rows(dest):,} rows{note}")
    return 1 if bad else 0


def fetch_jmp(write, r, dest, out_data=None, keep=False) -> int:
    """Fetch one JMP table with write(path), convert it to Parquet at dest and check it.

    The original goes to a temporary folder and is deleted once converted, or with
    keep=True to <dest>.jmp, where it stays. Returns 1 if the conversion failed."""
    with tempfile.TemporaryDirectory() as tmp:
        original = dest.with_suffix(".jmp") if keep else Path(tmp) / "table.jmp"
        write_complete(original, write)
        try:
            wrong = convert_jmp_input(original, dest, r)
        except Exception as e:  # noqa: BLE001  e.g. convert_jmp.JMPError, a column kind it does not read
            wrong = f"not converted: {type(e).__name__}: {e}"
    if wrong:
        print(f"  {r['path']}: {wrong}")
        return 1
    same, note = True, ""
    if out_data and (ROOT / r["path"]).exists():
        import pyarrow.parquet as pq
        same = pq.read_table(dest).equals(pq.read_table(ROOT / r["path"]))
        note = "  equal to the repository copy" if same else "  DIFFERS from the repository copy"
    print(f"  {r['path']}: {pq_rows(dest):,} rows, converted from JMP{note}")
    return 0 if same else 1


def convert_jmp_input(original, dest, r) -> str | None:
    """Convert the JMP table `original` to Parquet at dest (scripts/convert_jmp.py) and check
    its row and column counts against the inputs/sources.csv row r. Returns None, or what is
    wrong; a conversion with other counts is deleted."""
    import pyarrow.parquet as pq
    from convert_jmp import convert_file

    dest.parent.mkdir(parents=True, exist_ok=True)
    write_complete(dest, lambda path: convert_file(original, path))
    m = pq.ParquetFile(dest).metadata
    got, want = (m.num_rows, m.num_columns), (int(r["rows"]), int(r["columns"]))
    if got != want:
        dest.unlink()
        return (f"converted to {got[0]:,} rows and {got[1]} columns, but inputs/sources.csv records "
                f"{want[0]:,} and {want[1]}; not kept")
    return None


def pq_rows(p) -> int:
    import pyarrow.parquet as pq
    return pq.ParquetFile(p).metadata.num_rows


# ---------------------------------------------------------------- sponsor programs
def program_path(r) -> Path:
    """Where a program of inputs/programs.csv is kept: <study>/spec/source/program/adam/<member>.

    Every program listed is an ADaM program (A_P in its Bates name). No spec
    reads one: the publication gate compares the bundle's prose with them
    (rule 5 of .github/scripts/check_phmpt_bundle.py). The folder is ignored
    by .gitignore, and the gate refuses any file in it.
    """
    return ROOT / r["study"] / "spec/source/program/adam" / r["member"]


def fetch_programs(scope, dry_run=False, refresh=False) -> int:
    """Fetch the sponsor programs of inputs/programs.csv in scope (`fetch --programs`).

    inputs/programs.csv cites each program as inputs/sources.csv cites a dataset:
    the cut whose submission holds it, the PHMPT zip, the member and its size
    in bytes. A program already present with that size is kept; a fetched one
    of another size is reported and not kept.
    """
    want = set(scope)
    with open(ROOT / "inputs/programs.csv", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if (r["study"], r["cut"]) in want]
    keep = set() if refresh else {r["member"] for r in rows
                                  if program_path(r).is_file() and program_path(r).stat().st_size == int(r["bytes"])}
    todo = [r for r in rows if r["member"] not in keep]
    print(f"{len(todo)} sponsor programs to fetch"
          + (f"; {len(keep)} already present, kept (--refresh fetches them again)" if keep else ""))
    if dry_run:
        for r in rows:
            kept = "  present, kept" if r["member"] in keep else ""
            print(f"  {program_path(r).relative_to(ROOT)}  <-  {r['zip'].rsplit('/', 1)[-1]}{kept}")
        return 0
    if not todo:
        return 0
    import io

    import zipfile_deflate64  # noqa: F401  registers Deflate64 with zipfile
    from httpzip import HTTPRangeFile

    by_zip: dict[str, list] = {}
    for r in todo:
        by_zip.setdefault(r["zip"], []).append(r)
    bad = 0
    for url, items in by_zip.items():
        z = zipfile.ZipFile(io.BufferedReader(HTTPRangeFile(url), buffer_size=1 << 20))
        names = {norm(i.filename.rsplit("/", 1)[-1]): i.filename for i in z.infolist()}
        for r in items:
            member, dest = names.get(norm(r["member"])), program_path(r)
            if member is None:
                print(f"  {r['member']} is not in {url}"); bad += 1; continue
            dest.parent.mkdir(parents=True, exist_ok=True)

            def write(path, member=member, size=int(r["bytes"])):
                with z.open(member) as src, open(path, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                if path.stat().st_size != size:
                    raise ValueError(f"{path.stat().st_size:,} bytes, not the {size:,} inputs/programs.csv records")
            try:
                write_complete(dest, write)
            except ValueError as e:
                print(f"  {dest.relative_to(ROOT)}: {e}"); bad += 1
    print(f"{len(todo) - bad} sponsor programs fetched" + (f", {bad} failed" if bad else ""))
    return 1 if bad else 0
