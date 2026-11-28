#!/usr/bin/env python3
"""Tests for the defect classes of phmpt/scripts/define/compare_define.py."""
from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / "phmpt/scripts/define/compare_define.py"


def _load():
    """The module, with a stand-in for lxml where it is not installed: classify() does not use it.
    The stand-in is taken out of sys.modules again, so no other test sees it."""
    stub = importlib.util.find_spec("lxml") is None
    if stub:
        sys.modules["lxml"] = types.ModuleType("lxml")
        sys.modules["lxml.etree"] = sys.modules["lxml"].etree = types.ModuleType("lxml.etree")
    try:
        spec = importlib.util.spec_from_file_location("compare_define", PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        if stub:
            del sys.modules["lxml"], sys.modules["lxml.etree"]
    return module


cd = _load()

AR = "MetaDataVersion/arm:AnalysisResultDisplays/arm:ResultDisplay/arm:AnalysisResult"


def arm(attr: str, received: str, generated: str) -> str | None:
    return cd.classify("arm:ResultDisplay", "RD.X", f"{AR}@Analysis{attr}: {received!r} vs {generated!r}", set())


class ArmTerms(unittest.TestCase):
    """A received ARM term counts as published only in the attribute that takes it."""

    def test_a_published_term_in_its_own_attribute_is_not_a_defect(self):
        self.assertIsNone(arm("Reason", "SPECIFIED IN SAP", "SPECIFIED IN PROTOCOL"))
        self.assertIsNone(arm("Purpose", "PRIMARY OUTCOME MEASURE", "SECONDARY OUTCOME MEASURE"))

    def test_a_term_of_the_other_attribute_is_a_defect(self):
        self.assertEqual(arm("Reason", "PRIMARY OUTCOME MEASURE", "SPECIFIED IN SAP"), "arm-terms")
        self.assertEqual(arm("Purpose", "DATA DRIVEN", "PRIMARY OUTCOME MEASURE"), "arm-terms")

    def test_a_term_outside_arm_is_a_defect(self):
        self.assertEqual(arm("Reason", "SAP", "SPECIFIED IN SAP"), "arm-terms")
        self.assertEqual(arm("Purpose", "Primary Endpoints", "PRIMARY OUTCOME MEASURE"), "arm-terms")


if __name__ == "__main__":
    unittest.main()
