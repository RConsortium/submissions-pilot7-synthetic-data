#!/usr/bin/env python3
"""Tests for the Define-XML chart of the PHMPT overview (phmpt/scripts/site/build_pages.py)."""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parents[2] / "phmpt/scripts/site"
HAVE = importlib.util.find_spec("yaml") is not None


def load():
    path = list(sys.path)
    sys.path.insert(0, str(SITE))
    try:
        spec = importlib.util.spec_from_file_location("build_pages", SITE / "build_pages.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = path
    return module


def define(item_def: dict) -> dict:
    return {"studies": {"s": {"c": {"no_spec_elements": {"ItemDef": 1},
                                    "classes": {"ItemDef": item_def,
                                                "CodeList": {"submitted": 4, "match": 4, "gap_only": 0}}}}}}


@unittest.skipUnless(HAVE, "PyYAML")
class DefineChart(unittest.TestCase):
    """Elements that differ for a reason other than a defect of the submitted define are not reproduced."""

    def test_defects_only_is_all_reproduced(self):
        out = "\n".join(load().define_chart(define({"submitted": 10, "match": 8, "gap_only": 1})))
        self.assertIn("by class, all reproduced", out)
        self.assertNotIn("phmpt-c-open", out)
        self.assertIn("1 by a defect", out)

    def test_an_unexplained_element_is_shown_and_counted(self):
        out = "\n".join(load().define_chart(define({"submitted": 10, "match": 7, "gap_only": 1})))
        self.assertNotIn("all reproduced", out)
        self.assertIn("by class, 1 not reproduced", out)
        self.assertIn('title="Differ otherwise, not reproduced: 1"', out)
        self.assertIn("7 of 9 byte for byte, 1 differ only by a defect of the submitted define, 1 differ otherwise",
                      out)
        self.assertIn("Not reproduced: differs otherwise", out)


if __name__ == "__main__":
    unittest.main()
