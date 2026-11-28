"""The PHMPT kit's JMP reader (phmpt/scripts/convert_jmp.py) on invented tables.

Seam: convert_jmp.read_jmp() and convert_file() over a JMP table that
jmp_table() below writes byte by byte, laid out the way the reader parses
one (header, column index, one record per column), and fetch_phmpt's count
check over its conversion. Every value is invented; no PHMPT file is read.
The reader was also checked against JMPReader.jl's own test tables and the
40 PHMPT originals (phmpt/DECISIONS.md, "JMP-only inputs are converted by
the kit"); those files are not stored here.

Needs numpy and pyarrow, which the shared CI job installs; without them
the tests are skipped.
"""
import datetime as dt
import gzip
import importlib.util
import struct
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[2] / "phmpt/scripts"
HAVE = all(importlib.util.find_spec(m) for m in ("numpy", "pyarrow"))
NEEDS = "numpy and pyarrow (installed with the PHMPT kit, and in the shared CI job)"


def load(name: str):
    """A kit script as a module; the sys.path entries it adds are taken out again."""
    path = list(sys.path)
    spec = importlib.util.spec_from_file_location(name, KIT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # fetch_phmpt imports convert_jmp by name
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = path
    return module


if HAVE:
    import pyarrow.parquet as pq

    cj = load("convert_jmp")

EPOCH = dt.datetime(1904, 1, 1)  # JMP's origin
NAN = float("nan")


def seconds(t) -> float:
    """Seconds since JMP's origin, as JMP stores a date or a datetime."""
    t = t if isinstance(t, dt.datetime) else dt.datetime(t.year, t.month, t.day)
    return (t - EPOCH).total_seconds()


def jmp_table(nrows: int, columns: list) -> bytes:
    """A JMP data table: columns are (name, record), record being the bytes after the name."""
    ncols = len(columns)
    head = b"\xff\xff\x00\x00" + struct.pack("<III", 7, 4, 0x00010001)
    head += struct.pack("<qi", nrows, ncols) + bytes(10)        # counts, 5 int16
    head += struct.pack("<i", 0) + bytes(6)                     # charset, 3 uint16
    head += b"\x07\x00\x08\x00\x00\x00" + bytes(2)              # the marker, in the save time
    head += bytes(2) + struct.pack("<i", 0)                     # uint16, build string
    head += b"\xff\xff" + bytes(10) + struct.pack("<II", ncols, 0) + bytes(8)
    head += bytes(4 * ncols + 2 * ncols + 4 * 7)                # column order, widths, 7 uint32
    head += struct.pack("<i", ncols)
    records = [struct.pack("<h", len(n.encode())) + n.encode() + rec for n, rec in columns]
    offset = len(head) + 8 * ncols
    offsets = []
    for rec in records:
        offsets.append(offset)
        offset += len(rec)
    return head + struct.pack(f"<{ncols}q", *offsets) + b"".join(records)


def number(values, kind=(0x01, 0, 0, 0, 0, 8), fmt="<d") -> bytes:
    return bytes(kind) + b"".join(struct.pack(fmt, v) for v in values)


def gzipped(kind, payload: bytes) -> bytes:
    z = gzip.compress(payload)
    return bytes(kind) + bytes(3) + b"\xef\xbe\xfe\xca" + struct.pack("<QQ", len(z), len(payload)) + z


def fixed(values, width: int) -> bytes:
    return bytes((0x02, 0x01, 0, 0, width, 0)) + b"".join(v.ljust(width, b"\x00") for v in values)


def variable(values) -> bytes:
    """Uncompressed text of any length: a block the reader skips, the lengths, then the bytes."""
    lengths = struct.pack(f"<{len(values)}h", *map(len, values))
    return (bytes((0x02, 0x01, 0, 0, 0, 0)) + bytes(6) + struct.pack("<q", 0) + bytes(2)
            + struct.pack("<I", 0) + bytes(8) + struct.pack("<BI", 2, max(map(len, values)))
            + lengths + b"".join(values))


def variable_gzipped(values) -> bytes:
    payload = struct.pack("<q", 0) + bytes([1]) + bytes(4) + bytes(map(len, values)) + b"".join(values)
    return gzipped((0x09, 0x01, 0, 0, 0, 0), payload)


def pooled(index, pool) -> bytes:
    """Compressed text as an index into a pool of distinct values; index 0 is the empty value."""
    body = bytes(9) + struct.pack("<q", 0) + struct.pack("<b", 1) + bytes(index) + struct.pack("<b", 1)
    body += b"".join(bytes([len(v)]) + v for v in pool)
    return gzipped((0x09, 0x01, 0, 0, 0, 0), struct.pack("<q", 8 + len(body)) + body)


@unittest.skipUnless(HAVE, NEEDS)
class ReadJmp(unittest.TestCase):
    def read(self, nrows, columns):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "table.jmp"
            path.write_bytes(jmp_table(nrows, columns))
            return cj.read_jmp(path)

    def test_numbers_and_missing_values(self):
        t = self.read(3, [
            ("X", number([1.5, NAN, -2.0])),
            ("I1", number([7, -127, -1], (0x01, 0, 0, 0, 0, 1), "<b")),
            ("I2", number([5, -32767, -3], (0xFF, 0, 0, 0, 2, 0), "<h")),
            ("I4", number([9, -2147483647, 0], (0xFC, 0, 0, 0, 4, 0), "<i")),
            ("FIXDEC", number([0.25, 1.0, NAN], (0x01, 0, 8, 0x03, 0x5E, 8))),
            ("PACKED", gzipped((0x0A, 0, 0, 0, 0, 8), struct.pack("<3d", 1.0, 2.0, NAN))),
        ])
        self.assertEqual(t.column_names, ["X", "I1", "I2", "I4", "FIXDEC", "PACKED"])
        self.assertEqual({str(f.type) for f in t.schema}, {"double"})
        self.assertEqual(t.to_pydict(), {"X": [1.5, None, -2.0], "I1": [7, None, -1], "I2": [5, None, -3],
                                         "I4": [9, None, 0], "FIXDEC": [0.25, 1.0, None],
                                         "PACKED": [1.0, 2.0, None]})

    def test_dates_datetimes_and_durations(self):
        days = [dt.date(2021, 3, 13), dt.date(1960, 2, 29)]
        times = [dt.datetime(2021, 3, 13, 10, 20, 30, 500000), dt.datetime(1904, 1, 1, 0, 0, 1)]
        t = self.read(3, [
            ("D", number([seconds(days[0]) + 3600, seconds(days[1]), NAN], (0x01, 0, 0, 0x65, 0x65, 8))),
            ("DT", number([seconds(times[0]), seconds(times[1]), NAN], (0x01, 0, 0, 0x69, 0x69, 8))),
            ("DUR", number([88201.25, 0.0, NAN], (0x01, 0, 0, 0x6C, 0x6C, 8))),
            ("KEPT", number([seconds(days[0]), NAN, 0.0], (0x01, 0, 0, 0x90, 0x90, 8))),
        ])
        self.assertEqual([str(f.type) for f in t.schema], ["date32[day]", "timestamp[us]", "duration[us]", "double"])
        self.assertEqual(t.column("D").to_pylist(), days + [None])
        self.assertEqual(t.column("DT").to_pylist(), times + [None])
        self.assertEqual(t.column("DUR").to_pylist(),
                         [dt.timedelta(seconds=88201, microseconds=250000), dt.timedelta(0), None])
        self.assertEqual(t.column("KEPT").to_pylist(), [seconds(days[0]), None, 0.0])

    def test_text_is_cut_at_its_first_nul(self):
        t = self.read(3, [
            ("FIX", fixed([b"AB", b"ABCDEF", b"XY\x00tai"], 6)),
            ("VAR", variable([b"keep\x00dropped text", b"", "\xe4bc".encode()])),
            ("ZVAR", variable_gzipped([b"one", b"two\x00hidden", b""])),
            ("POOL", pooled([1, 0, 2], [b"alpha", b"beta\x00hidden"])),
        ])
        self.assertEqual({str(f.type) for f in t.schema}, {"string"})
        self.assertEqual(t.to_pydict(), {"FIX": ["AB", "ABCDEF", "XY"], "VAR": ["keep", "", "\xe4bc"],
                                         "ZVAR": ["one", "two", ""], "POOL": ["alpha", "", "beta"]})

    def test_an_unknown_column_kind_stops_the_conversion(self):
        with self.assertRaisesRegex(cj.JMPError, r"ROWSTATE: column kind 090300000800 is not supported"):
            self.read(1, [("X", number([1.0])), ("ROWSTATE", gzipped((0x09, 0x03, 0, 0, 8, 0), bytes(8)))])
        with self.assertRaisesRegex(cj.JMPError, r"ODD: unknown number format 0x99/0x99"):
            self.read(1, [("ODD", number([1.0], (0x01, 0, 0, 0x99, 0x99, 8)))])
        with self.assertRaisesRegex(cj.JMPError, r"W: unknown numeric width 3"):
            self.read(1, [("W", bytes((0xFF, 0, 0, 0, 3, 0)) + bytes(3))])

    def test_a_file_that_is_not_a_jmp_table_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "table.jmp"
            path.write_bytes(b"PAR1" + bytes(60))
            with self.assertRaisesRegex(cj.JMPError, "not a JMP data table"):
                cj.read_jmp(path)
            path.write_bytes(b"\xff\xff\x00\x00" + struct.pack("<III", 3, 4, 3) + bytes(60))
            with self.assertRaisesRegex(cj.JMPError, "unsupported JMP file format"):
                cj.read_jmp(path)


@unittest.skipUnless(HAVE, NEEDS)
class FetchConversion(unittest.TestCase):
    """fetch_phmpt.convert_jmp_input: the Parquet is kept only with the counts inputs/sources.csv records."""

    def test_conversion_is_checked_against_the_recorded_counts(self):
        fetch = load("fetch_phmpt")
        with tempfile.TemporaryDirectory() as tmp:
            original = Path(tmp) / "xx.jmp"
            original.write_bytes(jmp_table(2, [("A", number([1.0, 2.0])), ("B", fixed([b"y", b"n"], 1))]))
            dest = Path(tmp) / "cut/data/sdtm/xx.parquet"
            self.assertIsNone(fetch.convert_jmp_input(original, dest, {"rows": "2", "columns": "2"}))
            self.assertEqual(pq.read_table(dest).to_pydict(), {"A": [1.0, 2.0], "B": ["y", "n"]})
            self.assertEqual(cj.convert_file(original, Path(tmp) / "again.parquet"), (2, 2))
            wrong = fetch.convert_jmp_input(original, dest, {"rows": "3", "columns": "2"})
            self.assertEqual(wrong, "converted to 2 rows and 2 columns, but inputs/sources.csv records 3 and 2; "
                                    "not kept")
            self.assertFalse(dest.exists())
            self.assertEqual(sorted(p.name for p in dest.parent.iterdir()), [], "no partial file is left")

    def test_a_conversion_is_kept_without_its_original_only_when_the_original_is_not_asked_for(self):
        fetch = load("fetch_phmpt")
        with tempfile.TemporaryDirectory() as tmp:
            original = Path(tmp) / "xx.jmp"
            original.write_bytes(jmp_table(2, [("A", number([1.0, 2.0]))]))
            dest = Path(tmp) / "cut/data/sdtm/xx.parquet"
            row = {"format": "jmp", "rows": "2", "columns": "1"}
            self.assertIsNone(fetch.convert_jmp_input(original, dest, row))
            self.assertTrue(fetch.present(row, dest))
            self.assertFalse(fetch.present(row, dest, jmp_original=True), "fetch --jmp fetches the original")
            dest.with_suffix(".jmp").write_bytes(original.read_bytes())
            self.assertTrue(fetch.present(row, dest, jmp_original=True))


class FetchKeepsDefines(unittest.TestCase):
    """fetch_phmpt.present: a define already there is kept only when it parses."""

    def test_a_define_cut_short_is_fetched_again(self):
        fetch = load("fetch_phmpt")
        row = {"format": "xml"}
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "define-adam.xml"
            self.assertFalse(fetch.present(row, dest))
            dest.write_text('<?xml version="1.0"?><ODM><Study OID="S"/></ODM>')
            self.assertTrue(fetch.present(row, dest))
            dest.write_text('<?xml version="1.0"?><ODM><Study OID="S"><MetaDataVer')
            self.assertFalse(fetch.present(row, dest))


if __name__ == "__main__":
    unittest.main()
