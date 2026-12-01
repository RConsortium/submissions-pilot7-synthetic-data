"""The PHMPT gate, one rule per case, on invented files.

Seam: check_phmpt_bundle.check() over a folder of files; every identifier,
program line, define text and value below is invented.
"""
import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
_name = "check_phmpt_bundle"
_spec = importlib.util.spec_from_file_location(_name, HERE / f"{_name}.py")
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

EVIDENCE = {"schema_version": gate.SCHEMA_VERSION, "meta": {"yamaa_commit": "abc1234", "source_commit": "def5678", "collected": "2026-01-01",
                                         "define": {"source_commit": "0123abc", "collected": "2026-01-01"}},
            "gaps": {}, "statuses": {}, "studies": {}, "findings": []}
COLUMNS = {"schema_version": 1, "fields": gate.COLUMN_FIELDS, "statuses": {"reproduced": "Reproduced"},
           "datasets": {"phmpt/bnt162-01/27034/ADXX": {"layers": ["bnt162-01/27034/spec/yamaa/adxx.yaml"], "notes": [],
                                                       "columns": [["AVAL", "reproduced", 0, 0, 0, 3, None]]}}}
SPEC = "phmpt/bnt162-01/27034/spec/yamaa/adxx.yaml"
RESOLVED = "phmpt/bnt162-01/27034/spec/yamaa/resolved/adxx.yaml"
PROGRAM = "phmpt/bnt162-01/spec/source/program/adam/invented_A_P_adxx.txt"
WITHHELD = f'"{gate.PLACEHOLDER}"'
REPO = HERE.parents[1]


def column(origin: str, text_key: str, text: str) -> str:
    """A spec with one column whose submission block holds an origin and a define text."""
    where = "      " if text_key == "description" else "    "
    return ("domain: ADXX\ncolumns:\n- name: AVAL\n  derivation: RAW.X\n  submission:\n    origins:\n"
            f"    - type: {origin}\n{where}{text_key}: {text}\n")


def bundle(root: Path, files: dict) -> None:
    base = {"docs/phmpt/evidence.json": json.dumps(EVIDENCE), "phmpt/README.md": "# Kit\n",
            SPEC: "domain: ADXX\ncolumns:\n- name: AVAL\n  derivation: RAW.X\n"}
    for rel, text in {**base, **files}.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if text is not None:
            p.write_bytes(text if isinstance(text, bytes) else text.encode())
        elif p.exists():
            p.unlink()


class GateRules(unittest.TestCase):
    def errors(self, files: dict, source=None) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle(root, files)
            return gate.check(root, source(root) if source else None)

    def test_each_rule_reports_its_violation(self):
        evidence_extra = {**EVIDENCE, "rows": [{"USUBJID": "X"}]}
        evidence_missing = {k: v for k, v in EVIDENCE.items() if k != "findings"}
        finding = {"id": "phmpt/s/c/ADXX", "kind": "dataset", "study": "s", "cut": "c", "dataset": "ADXX",
                   "verdict": "exact", "status": "full", "claim": "ADXX reproduces.", "page": "findings/s/#c",
                   "reproduce": []}
        rerun = lambda ci: json.dumps({**EVIDENCE, "findings": [{**finding, "ci": ci}]})
        cases = [
            ("a clean bundle", {}, []),
            ("a file outside the allowlist", {"phmpt/notes.md": "x\n"},
             ["phmpt/notes.md: not in the publication allowlist"]),
            ("the site pages", {f"docs/phmpt/{p}.md": "# Page\n" for p in
                                ("index", "analysis-set", "results", "methods", "glossary",
                                 "coverage", "findings/bnt162-01")}, []),
            ("the kit's runner", {"phmpt/reproduce.sh": "#!/bin/sh\n"}, []),
            ("the decisions and the results", {"phmpt/DECISIONS.md": "# Owner decisions\n",
                                               "phmpt/results/adam.json": "{}\n"}, []),
            ("a withheld method", {SPEC: column("Derived", "method", WITHHELD)}, []),
            ("a define method in a spec", {SPEC: column("Derived", "method", "Invented text of a received define")},
             [f"{SPEC}:8: 1 submission method or description text(s) where the placeholder belongs"]),
            ("a define description in a spec", {SPEC: column("Assigned", "description", "Invented define text")},
             [f"{SPEC}:8: 1 submission method or description text(s) where the placeholder belongs"]),
            ("a Predecessor's source column", {SPEC: column("Predecessor", "description", "RAW.X")}, []),
            ("a resolved spec and its record", {RESOLVED: column("Derived", "method", WITHHELD),
                                                RESOLVED.replace(".yaml", ".inspection.json"): "{}\n",
                                                RESOLVED.replace("resolved/", "resolved/helper/"): "domain: ADXX\n"},
             []),
            ("a define method in a resolved spec", {RESOLVED: column("Derived", "method", "Invented define text")},
             [f"{RESOLVED}:8: 1 submission method or description text(s) where the placeholder belongs"]),
            ("an inspection record outside resolved/", {SPEC.replace(".yaml", ".inspection.json"): "{}\n"},
             [f"{SPEC.replace('.yaml', '.inspection.json')}: not in the publication allowlist"]),
            ("a retired page", {"docs/phmpt/reproduce.md": "# Page\n"},
             ["docs/phmpt/reproduce.md: not in the publication allowlist"]),
            ("a site page outside the allowlist", {"docs/phmpt/notes.md": "x\n"},
             ["docs/phmpt/notes.md: not in the publication allowlist"]),
            ("a dataset", {"phmpt/bnt162-01/27034/data/adam/adxx.parquet": b"PAR1"},
             ["phmpt/bnt162-01/27034/data/adam/adxx.parquet: a data or document file; never published"]),
            ("a define", {"phmpt/bnt162-01/27034/spec/define/define-adam.xml": "<ODM/>"},
             ["phmpt/bnt162-01/27034/spec/define/define-adam.xml: a data or document file; never published"]),
            ("a sponsor program, released as .txt", {PROGRAM: "data x; set y; run;\n"},
             [f"{PROGRAM}: a sponsor program or document; never published"]),
            ("the program citations", {"phmpt/inputs/programs.csv": "study,cut,zip,member,bytes\n"}, []),
            ("a non-ASCII byte", {"phmpt/README.md": "# Kit\nrows \u00d7 columns\n"},
             ["phmpt/README.md:2: non-ASCII byte 0xC3"]),
            ("an evidence key the schema does not name", {"docs/phmpt/evidence.json": json.dumps(evidence_extra)},
             ["evidence.json.rows: not in the published schema"]),
            ("an evidence key missing", {"docs/phmpt/evidence.json": json.dumps(evidence_missing)},
             ["evidence.json.findings: missing"]),
            ("no evidence", {"docs/phmpt/evidence.json": None}, ["docs/phmpt/evidence.json: missing"]),
            ("a finding rerun weekly", {"docs/phmpt/evidence.json": rerun("weekly")}, []),
            ("a finding's rerun outside the closed set", {"docs/phmpt/evidence.json": rerun("nightly")},
             ["evidence.json.findings[0].ci: not one of local, pull-request, weekly"]),
            ("a schema 1 rerun flag", {"docs/phmpt/evidence.json": rerun(True)},
             ["evidence.json.findings[0].ci: not one of local, pull-request, weekly"]),
            ("a result color the charts do not draw", {"docs/phmpt/evidence.json": json.dumps(
                {**EVIDENCE, "statuses": {"full": {"label": "Fully reproduced", "color": "green"}}})},
             ["evidence.json.statuses.full.color: not one of defect, full, nc, open, out, partial"]),
            ("the column table", {"docs/phmpt/columns.json": json.dumps(COLUMNS)}, []),
            ("a column row of the wrong length", {"docs/phmpt/columns.json": json.dumps(
                {**COLUMNS, "datasets": {"d": {"layers": [], "notes": [], "columns": [["AVAL", "reproduced", 0]]}}})},
             ["columns.json.datasets.d.columns[0]: expected a list of 7"]),
            ("a column value in a row", {"docs/phmpt/columns.json": json.dumps(
                {**COLUMNS, "datasets": {"d": {"layers": [], "notes": [], "columns": [["AVAL", "reproduced", "1.5", 0,
                                                                                        None, None, None]]}}})},
             ["columns.json.datasets.d.columns[0][2]: expected int"]),
            ("a subject identifier pattern", {SPEC: "domain: ADXX\n# subject BNT162-01-999-99-9999\n"},
             [f"{SPEC}:2: a subject identifier pattern"]),
        ]
        for label, files, expected in cases:
            with self.subTest(case=label):
                self.assertEqual(self.errors(files), expected, label)

    def test_a_work_tree_is_checked_as_git_would_commit_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle(root, {"phmpt/.gitignore": "*/*/data/\n",
                          "phmpt/bnt162-01/27034/data/adam/adxx.parquet": b"PAR1"})
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            self.assertEqual(gate.check(root), [], "fetched data in an ignored folder is not checked")
            subprocess.run(["git", "-C", str(root), "add", "-f", "phmpt/bnt162-01/27034/data/adam/adxx.parquet"],
                           check=True)
            self.assertEqual(gate.check(root), ["phmpt/bnt162-01/27034/data/adam/adxx.parquet: "
                                                "a data or document file; never published"])

    def test_the_kit_ignores_and_the_gate_refuses_fetched_programs(self):
        """With the kit's own .gitignore, a fetched program is never committed, and refused if forced."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle(root, {"phmpt/.gitignore": (REPO / "phmpt/.gitignore").read_text(),
                          PROGRAM: "data x; set y; run;\n"})
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            self.assertEqual(gate.check(root), [], "a fetched program is ignored")
            subprocess.run(["git", "-C", str(root), "add", "-f", PROGRAM], check=True)
            self.assertEqual(gate.check(root), [f"{PROGRAM}: a sponsor program or document; never published"])

    PROGRAM_TEXT = ("if the invented flag is yes and the invented visit is the first then set "
                    "the invented analysis flag to yes for every record")
    DEFINE_TEXT = ("The invented analysis value is the mean of the two invented replicate readings, "
                   "rounded to one decimal place")

    def sponsor(self, root: Path) -> Path:
        """A fetched program and a fetched received define, as the kit lays them out."""
        src = root / "src"
        prog = src / PROGRAM.removeprefix("phmpt/")
        prog.parent.mkdir(parents=True)
        prog.write_text(self.PROGRAM_TEXT)
        define = src / "bnt162-01/27034/spec/define/define-adam.xml"
        define.parent.mkdir(parents=True)
        define.write_text(f"<ODM><Description><TranslatedText>{self.DEFINE_TEXT}</TranslatedText></Description></ODM>")
        return src

    def test_copied_runs_are_reported_by_line_never_by_their_words(self):
        page = "docs/phmpt/findings/bnt162-01.md"
        cases = [
            ("clean", {}, []),
            ("a program copied into a comment", {SPEC: f"domain: ADXX\n# {self.PROGRAM_TEXT}\n"},
             # 24 words: 13 runs of 12.
             [f"{SPEC}:2: 13 run(s) of 12 words also in the sponsor program "
              f"{PROGRAM.removeprefix('phmpt/')}; at line(s) 2"]),
            ("a program copied into an expression", {SPEC: f"domain: ADXX\nfilter: \"{self.PROGRAM_TEXT}\"\n"}, []),
            ("define text on a page, after code", {page: f"# Page\n\n```\ncode\nmore code\n```\n\n{self.DEFINE_TEXT}\n"},
             # 18 words: 7 runs of 12; the code block keeps its lines, so the text is on line 8.
             [f"{page}:8: 7 run(s) of 12 words also in the received define of bnt162-01/27034; at line(s) 8"]),
            ("define text in inline code", {page: f"# Page\n\n`{self.DEFINE_TEXT}`\n"}, []),
            ("a copied reason in a result", {"phmpt/results/adam.json": json.dumps(
                {"x": [{"reason": "own words"}, {"reason": self.DEFINE_TEXT}]}, indent=1)},
             ["phmpt/results/adam.json:7: 7 run(s) of 12 words also in the received define of "
              "bnt162-01/27034; at line(s) 7"]),
            ("runs from both", {SPEC: f"domain: ADXX\n# {self.PROGRAM_TEXT}\n# {self.DEFINE_TEXT}\n"},
             # 13 runs of the program on line 2 and 7 of the define on line 3; runs across the two are in neither.
             [f"{SPEC}:2: 20 run(s) of 12 words also in the sponsor program {PROGRAM.removeprefix('phmpt/')} "
              "and 1 other sponsor text(s); at line(s) 2, 3"]),
        ]
        for label, files, expected in cases:
            with self.subTest(case=label):
                errors = self.errors(files, self.sponsor)
                self.assertEqual(errors, expected, label)
                for e in errors:
                    for text in (self.PROGRAM_TEXT, self.DEFINE_TEXT):
                        self.assertNotIn(" ".join(text.lower().split()[2:6]), e.lower(), "copied words in a message")

    def test_subject_ids_of_the_data_are_reported_by_line_never_by_value(self):
        try:
            import pyarrow as pa
            import pyarrow.parquet as pq
        except ImportError:
            self.skipTest("pyarrow is not installed: the DM check needs it")

        def source(root: Path) -> Path:
            src = self.sponsor(root)
            dm = src / "bnt162-01/27034/data/sdtm/dm.parquet"
            dm.parent.mkdir(parents=True)
            pq.write_table(pa.table({"USUBJID": [f"ZZ-INVENTED-{i:04d}" for i in range(1, 201)],
                                     "SUBJID": [f"INV{i:04d}" for i in range(1, 201)]}), dm)
            return src

        cases = [
            ("clean", {}, []),
            ("a USUBJID of the data", {SPEC: "domain: ADXX\nfilter: RAW.USUBJID = 'ZZ-INVENTED-0001'\n"},
             [f"{SPEC}:2: holds 1 subject identifier(s) of the submitted data"]),
            ("two, the first on line 3", {SPEC: "domain: ADXX\n#\n# INV0007 and ZZ-INVENTED-0002\n"},
             [f"{SPEC}:3: holds 2 subject identifier(s) of the submitted data"]),
        ]
        for label, files, expected in cases:
            with self.subTest(case=label):
                errors = self.errors(files, source)
                self.assertEqual(errors, expected, label)
                self.assertFalse(any("INV" in e for e in errors), "an identifier in a message")


class ProgramCitations(unittest.TestCase):
    """phmpt/inputs/programs.csv cites each sponsor program as inputs/sources.csv cites a dataset."""

    def test_every_program_is_cited_by_zip_member_and_size(self):
        import csv

        import yaml

        rows = list(csv.DictReader((REPO / "phmpt/inputs/programs.csv").read_text().splitlines()))
        self.assertEqual(list(rows[0]), ["study", "cut", "zip", "member", "bytes"])
        studies = yaml.safe_load((REPO / "phmpt/studies.yaml").read_text())
        zips = set((REPO / "phmpt/inputs/zips.txt").read_text().split())
        for r in rows:
            with self.subTest(member=r["member"]):
                self.assertIn(r["cut"], studies[r["study"]]["cuts"])
                self.assertIn(r["zip"], zips)
                self.assertGreater(int(r["bytes"]), 0)
                self.assertRegex(r["member"], r"[-_]A[-_]P[-_].*\.txt$")
        self.assertEqual(len({(r["study"], r["member"]) for r in rows}), len(rows), "a program cited twice")

    def test_the_kit_keeps_them_where_the_gate_refuses_them(self):
        spec = importlib.util.spec_from_file_location("fetch_phmpt", REPO / "phmpt/scripts/fetch_phmpt.py")
        kit = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(kit)
        r = {"study": "bnt162-01", "member": "invented_A_P_adxx.txt"}
        self.assertEqual(kit.program_path(r).relative_to(REPO).as_posix(), PROGRAM)
        self.assertTrue(gate.DENIED_FOLDER.match(PROGRAM))
        ignored = subprocess.run(["git", "-C", str(REPO), "check-ignore", "-q", PROGRAM])
        if ignored.returncode == 128:
            self.skipTest("not a git work tree")
        self.assertEqual(ignored.returncode, 0, "phmpt/.gitignore does not ignore the fetched programs")


class PrePushHook(unittest.TestCase):
    """.github/hooks/pre-push runs the gate on each pushed commit and stops the push on a violation."""

    ZERO = "0" * 40

    def git(self, root: Path, *args: str) -> str:
        return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.org",
                               *args], check=True, capture_output=True, text=True).stdout.strip()

    def repo(self, tmp: str, files: dict) -> Path:
        """A clone with the hook, the gate and files committed on main; returns its root."""
        root = Path(tmp)
        bundle(root, {".github/hooks/pre-push": (REPO / ".github/hooks/pre-push").read_text(),
                      ".github/scripts/check_phmpt_bundle.py": (HERE / f"{_name}.py").read_text(),
                      "phmpt/.gitignore": (REPO / "phmpt/.gitignore").read_text(), **files})
        self.git(root, "init", "-q", "-b", "main")
        self.git(root, "add", "-A")
        self.git(root, "commit", "-q", "-m", "x")
        return root

    def push(self, root: Path, refs: str = "") -> subprocess.CompletedProcess:
        refs = refs or f"refs/heads/main {self.git(root, 'rev-parse', 'HEAD')} refs/heads/main {self.ZERO}\n"
        return subprocess.run(["sh", ".github/hooks/pre-push", "origin", "url"], cwd=root, input=refs,
                              capture_output=True, text=True)

    def test_a_clean_bundle_passes_without_fetched_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.push(self.repo(tmp, {}))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("no --source", r.stdout)

    def test_a_violation_stops_the_push(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.push(self.repo(tmp, {"phmpt/notes.md": "x\n"}))
        self.assertEqual(r.returncode, 1)
        self.assertIn("phmpt/notes.md: not in the publication allowlist", r.stdout)

    def test_the_pushed_commit_is_checked_not_the_work_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.repo(tmp, {"phmpt/notes.md": "x\n"})
            (root / "phmpt/notes.md").unlink()  # removed, but not committed: the push still publishes it
            r = self.push(root)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("phmpt/notes.md: not in the publication allowlist", r.stdout)

    def test_another_branch_is_checked_as_committed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.repo(tmp, {})
            self.git(root, "checkout", "-q", "-b", "other")
            bundle(root, {"phmpt/notes.md": "x\n"})
            self.git(root, "add", "-A")
            self.git(root, "commit", "-q", "-m", "y")
            other = self.git(root, "rev-parse", "HEAD")
            self.git(root, "checkout", "-q", "main")  # the work tree is clean; the branch pushed is not
            r = self.push(root, f"refs/heads/other {other} refs/heads/other {self.ZERO}\n")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("phmpt/notes.md: not in the publication allowlist", r.stdout)

    def test_a_deleted_ref_publishes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.repo(tmp, {"phmpt/notes.md": "x\n"})
            r = self.push(root, f"(delete) {self.ZERO} refs/heads/old {self.git(root, 'rev-parse', 'HEAD')}\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_fetched_programs_are_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.repo(tmp, {SPEC: "domain: ADXX\n# data x set y if the invented flag is yes then output run\n"})
            bundle(root, {PROGRAM: "data x; set y; if the invented flag is yes then output; run;\n"})  # ignored
            r = self.push(root)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(f"{SPEC}:2: 2 run(s) of 12 words also in the sponsor program", r.stdout)
        self.assertIn("1 fetched programs, 0 fetched defines, 0 fetched DMs", r.stdout)


if __name__ == "__main__":
    unittest.main()
