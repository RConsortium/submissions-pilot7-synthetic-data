#!/usr/bin/env python3
"""Tests for the saved resolved specs of the PHMPT kit (phmpt/scripts/specs/resolve_specs.py).

The site reads a dataset's resolved spec instead of its layers, so a saved copy
that no longer matches its layers, its yamaa release or its own record must be
refused. These tests need PyYAML only, not yamaa.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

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
        self.kit = Path(self.tmp.name).resolve()
        self.rs.KIT = self.kit
        (self.kit / "yamaa.lock").write_text(LOCK)
        for rel, text in {BASE: "columns:\n- name: STUDYID\n",
                          LAYER: "parent: ../../../spec/yamaa/base/adam-base.yaml\ndomain: ADXX\n"}.items():
            (self.kit / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.kit / rel).write_text(text)
        self.save("domain: ADXX\ncolumns:\n- name: STUDYID\n  derivation: DM.STUDYID\n")

    def tearDown(self):
        self.tmp.cleanup()

    def save(self, text, version="9.9.9"):
        """Write a resolved spec and its record the way resolve_one does."""
        rs = self.rs
        target = rs.resolved_path(self.kit / LAYER)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        record = {"format": rs.FORMAT, "artifact_version": 1, "yamaa_version": version, "yamaa_revision": "abc123",
                  "entry": LAYER, "layers": [BASE, LAYER],
                  "inputs": {p: rs.sha256((self.kit / p).read_text()) for p in (BASE, LAYER)},
                  "files": {rs.rel(target): rs.sha256(text)}, "columns": {"STUDYID": [1, 2]}}
        target.with_suffix(".inspection.json").write_text(json.dumps(record))
        rs.load_resolved.cache_clear()

    def refused(self, why):
        with self.assertRaisesRegex(ValueError, why):
            self.rs.load_resolved(self.kit / LAYER)

    def test_a_current_resolved_spec_is_read_without_yamaa(self):
        model, record = self.rs.load_resolved(self.kit / LAYER)
        self.assertEqual(model["columns"][0]["derivation"], "DM.STUDYID")
        self.assertEqual(record["layers"][record["columns"]["STUDYID"][0]], LAYER)

    def test_an_edited_layer_makes_it_stale(self):
        (self.kit / BASE).write_text("columns:\n- name: STUDYID\n  label: Study\n")
        self.refused(f"{BASE} changed since it was resolved")

    def test_a_hand_edit_of_the_resolved_spec_is_refused(self):
        target = self.rs.resolved_path(self.kit / LAYER)
        target.write_text(target.read_text() + "- name: USUBJID\n")
        self.refused("changed since it was resolved")

    def test_another_yamaa_release_is_refused(self):
        self.save("domain: ADXX\n", version="9.9.8")
        self.refused("resolved by yamaa 9.9.8, but yamaa.lock pins 9.9.9")

    def test_a_missing_resolved_spec_is_refused(self):
        self.rs.resolved_path(self.kit / LAYER).unlink()
        self.refused("no resolved spec")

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
