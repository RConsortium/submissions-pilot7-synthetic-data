#!/usr/bin/env python3
"""Tests for the cells phmpt/scripts/verify_compare.py sets apart before comparing: a submitted cell that holds
more than one value (a line break in a column the received define declares integer or float)."""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "phmpt/scripts"
HAVE = all(importlib.util.find_spec(m) is not None for m in ("numpy", "pandas", "pyarrow"))


def load():
    spec = importlib.util.spec_from_file_location("verify_compare", SCRIPTS / "verify_compare.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["verify_compare"] = module
    spec.loader.exec_module(module)
    return module


def tables(derived: list, submitted: list):
    import pyarrow as pa
    keys = [str(i) for i in range(len(derived))]
    return (pa.table({"USUBJID": keys, "AENDY": pa.array(derived, pa.string())}),
            pa.table({"USUBJID": keys, "AENDY": pa.array(submitted, pa.string())}))


@unittest.skipUnless(HAVE, "numpy, pandas and pyarrow")
class MoreThanOneValue(unittest.TestCase):

    def column(self, derived, submitted, numeric):
        out, exp = tables(derived, submitted)
        report, ok, _ = load().compare(out, exp, ["USUBJID"], 1e-10, True, numeric=numeric)
        return report["columns"]["AENDY"], ok

    def test_a_line_break_in_an_integer_column_is_set_apart(self):
        col, ok = self.column(["-25", "3"], ["-25\r\n-25\r\n-25", "3"], frozenset({"AENDY"}))
        self.assertEqual((col["mismatches"], col["malformed_skipped"]), (0, 1))
        self.assertTrue(ok)

    def test_it_is_set_apart_before_comparing_whether_or_not_it_would_match(self):
        col, _ = self.column(["-25\n-25", "3"], ["-25\n-25", "3"], frozenset({"AENDY"}))
        self.assertEqual(col["malformed_skipped"], 1)

    def test_a_text_column_keeps_its_line_breaks_as_values(self):
        col, ok = self.column(["-25", "3"], ["-25\r\n-25", "3"], frozenset())
        self.assertEqual((col["mismatches"], col["malformed_skipped"]), (1, 0))
        self.assertFalse(ok)

    def test_a_text_date_in_an_integer_column_is_still_compared(self):
        col, ok = self.column(["27JUL2020", "3"], ["28JUL2020", "3"], frozenset({"AENDY"}))
        self.assertEqual((col["mismatches"], col["malformed_skipped"]), (1, 0))
        self.assertFalse(ok)


@unittest.skipUnless(HAVE, "numpy, pandas and pyarrow")
class DeclaredNumeric(unittest.TestCase):
    DEFINE = """<?xml version="1.0" encoding="UTF-8"?>
<ODM xmlns="http://www.cdisc.org/ns/odm/v1.3"><Study><MetaDataVersion>
<ItemGroupDef OID="IG.ADMH" Name="ADMH"><ItemRef ItemOID="IT.ADMH.AENDY"/><ItemRef ItemOID="IT.ADMH.ADURN"/>
<ItemRef ItemOID="IT.ADMH.MHTERM"/></ItemGroupDef>
<ItemGroupDef OID="IG.ADSL" Name="ADSL"><ItemRef ItemOID="IT.ADSL.AGE"/></ItemGroupDef>
<ItemDef OID="IT.ADMH.AENDY" Name="AENDY" DataType="integer"/>
<ItemDef OID="IT.ADMH.ADURN" Name="ADURN" DataType="float"/>
<ItemDef OID="IT.ADMH.MHTERM" Name="MHTERM" DataType="text"/>
<ItemDef OID="IT.ADSL.AGE" Name="AGE" DataType="integer"/>
</MetaDataVersion></Study></ODM>"""

    def test_the_integer_and_float_columns_of_one_dataset(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "define-adam.xml"
            path.write_text(self.DEFINE)
            vc = load()
            self.assertEqual(vc.declared_numeric(path, "admh"), frozenset({"AENDY", "ADURN"}))
            self.assertEqual(vc.declared_numeric(path, "ADXX"), frozenset())
            self.assertEqual(vc.declared_numeric(Path(d) / "none.xml", "ADMH"), frozenset())


if __name__ == "__main__":
    unittest.main()
