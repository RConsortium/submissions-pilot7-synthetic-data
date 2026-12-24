#!/usr/bin/env python3
"""Tests for the saved resolved specs of the PHMPT kit (phmpt/scripts/specs/resolve_specs.py).

The site reads a dataset's resolved spec, so a saved copy that is missing,
edited by hand, older than its layers or from another yamaa release must be
refused. A small stand-in for yamaa composes the layers here; CI resolves the
real specs with the release.
"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SPECS = Path(__file__).resolve().parents[2] / "phmpt/scripts/specs"
HAVE = importlib.util.find_spec("yaml") is not None
LOCK = "version: 9.9.9\ncommit: abc123\nrepository: https://example.org/yamaa\n"
LAYER = "phmpt-study/c1/spec/yamaa/adxx.yaml"
BASE = "phmpt-study/spec/yamaa/base/adam-base.yaml"


def load():
    spec = importlib.util.spec_from_file_location("resolve_specs", SPECS / "resolve_specs.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(HAVE, "PyYAML")
class ResolvedSpecs(unittest.TestCase):
    def setUp(self):
        self.rs = load()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.kit = Path(self.tmp.name).resolve()
        self.rs.KIT = self.kit
        (self.kit / "yamaa.lock").write_text(LOCK)
        for rel, text in {BASE: "columns:\n- name: STUDYID\n  derivation: DM.STUDYID\n",
                          LAYER: "parent: ../../../spec/yamaa/base/adam-base.yaml\ndomain: ADXX\n"}.items():
            (self.kit / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.kit / rel).write_text(text)
        self.version, self.direct_url = "9.9.9", None
        engine = SimpleNamespace(info=lambda: {"version": self.version},
                                 spec=lambda path: SimpleNamespace(resolve=lambda: self.resolve(Path(path))))
        installed = SimpleNamespace(read_text=lambda _: self.direct_url)
        for patcher in (patch.dict(sys.modules, yamaa=engine),
                        patch("importlib.metadata.distribution", return_value=installed)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.target = self.rs.resolved_path(self.kit / LAYER)
        self.target.parent.mkdir(parents=True)
        self.target.write_text(self.rs.resolve_one(self.kit / LAYER, "9.9.9").text)

    def resolve(self, path):
        import yaml

        base = self.kit / BASE
        return {"entries": [{
            "specification": {"domain": yaml.safe_load(path.read_text())["domain"], **yaml.safe_load(base.read_text())},
            "mapping_order": {}, "resources": [], "layers": [str(base), str(path)],
            "origins": {"/columns/0/derivation": {"declaring_source": str(base), "line": 3}}}]}

    def refused(self, why):
        self.rs.load_resolved.cache_clear()
        with self.assertRaisesRegex(ValueError, why):
            self.rs.load_resolved(self.kit / LAYER)

    def test_a_current_resolved_spec_names_its_release_its_layers_and_where_a_column_is_derived(self):
        resolved = self.rs.load_resolved(self.kit / LAYER)
        self.assertEqual(resolved.model["columns"][0]["derivation"], "DM.STUDYID")
        self.assertEqual(resolved.layers, [BASE, LAYER])
        self.assertEqual(resolved.columns, {"STUDYID": [0, 3]})
        header = [line for line in self.target.read_text().splitlines() if line.startswith("#")]
        self.assertIn("yamaa 9.9.9", header[0])
        self.assertEqual(header[-2:], [f"#   {BASE}", f"#   {LAYER}"])

    def test_an_edited_layer_makes_it_stale(self):
        (self.kit / BASE).write_text("columns:\n- name: STUDYID\n  label: Study\n")
        self.refused(f"not what yamaa resolves {LAYER} to")

    def test_a_hand_edit_of_the_resolved_spec_is_refused(self):
        self.target.write_text(self.target.read_text() + "- name: USUBJID\n")
        self.refused(f"not what yamaa resolves {LAYER} to")

    def test_another_yamaa_release_or_a_source_build_is_refused(self):
        self.version = "9.9.8"
        self.refused("yamaa 9.9.8 is installed; yamaa.lock pins 9.9.9")
        self.version, self.direct_url = "9.9.9", '{"url": "file:///yamaa"}'
        self.refused("not the PyPI release yamaa.lock pins")

    def test_a_missing_resolved_spec_is_refused(self):
        self.target.unlink()
        self.refused("missing, or not what yamaa resolves")

    def test_paths_map_both_ways_for_helpers(self):
        helper = self.kit / "phmpt-study/c1/spec/yamaa/helper/adxx_walk.yaml"
        target = self.rs.resolved_path(helper)
        self.assertEqual(self.rs.rel(target), "phmpt-study/c1/spec/yamaa/resolved/helper/adxx_walk.yaml")
        self.assertEqual(self.rs.authored_path(target), helper)

    def test_text_that_yaml_1_2_reads_as_a_number_is_quoted(self):
        text = self.rs.dump({"map": {"08": "09", "1e3": "x", "on": "true", "DM.AGE": "-"}})
        self.assertEqual(text, "map:\n  '08': '09'\n  '1e3': x\n  'on': 'true'\n  DM.AGE: '-'\n")


if __name__ == "__main__":
    unittest.main()
