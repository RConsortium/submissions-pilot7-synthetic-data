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
        self.assertIn('data-name="Differ otherwise, not reproduced" data-value="1"', out)
        self.assertIn("7 of 9 byte for byte, 1 differ only by a defect of the submitted define, 1 differ otherwise",
                      out)
        self.assertIn("Not reproduced: differs otherwise", out)


@unittest.skipUnless(HAVE, "PyYAML")
class BarTooltip(unittest.TestCase):
    """Each bar carries what its tooltip shows (docs/assets/phmpt/charts.js): title, total, and per segment the
    value, name, share and meaning."""

    def test_segments_carry_value_share_and_meaning(self):
        m = load()
        out = m.bar([("phmpt-c-full", 3, "Done", "3 datasets", "All match."),
                     ("phmpt-c-open", 1, "Left", "1 dataset", "Some <differ>."),
                     ("phmpt-c-out", 0, "Out", "0", "Never shown.")], "label", title="Cut A", total="4 datasets")
        self.assertIn('data-title="Cut A" data-total="4 datasets" tabindex="0"', out)
        self.assertIn('data-name="Done" data-value="3 datasets" data-share="75.0%" data-meaning="All match."', out)
        self.assertIn('data-meaning="Some &lt;differ&gt;."', out)
        self.assertNotIn("Never shown", out)
        self.assertNotIn("title=", out.replace("data-title=", ""))

    def test_a_bar_inside_a_link_leaves_the_focus_to_the_link(self):
        out = load().bar([("phmpt-c-full", 1, "Done", "1", "All match.")], "label", focusable=False)
        self.assertNotIn("tabindex", out)

    def test_a_tiny_share_is_not_shown_as_zero(self):
        m = load()
        self.assertEqual(m.share(1, 5_000_000), "<0.1%")
        self.assertEqual(m.share(5, 5), "100%")
        self.assertEqual(m.share(0, 5), "0%")


if __name__ == "__main__":
    unittest.main()
