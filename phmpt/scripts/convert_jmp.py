#!/usr/bin/env python3
"""Convert one JMP data table (.jmp) to Parquet (used by scripts/fetch_phmpt.py).

    python scripts/convert_jmp.py TABLE.jmp OUT.parquet

PHMPT released 40 inputs only as JMP tables (inputs/sources.csv, format jmp).
`reproduce.py fetch` converts each one with this module, the one JMP reader
of the kit. JMP's file format is not published; the reading below is a
Python port of JMPReader.jl (https://github.com/jaakkor2/JMPReader.jl,
commit 9fd68aa), Copyright (C) 2024 Jaakko Ruohio, MIT License, whose notice
is kept at the end of this file. Pilot 7's changes are under the
repository's MIT License (../../LICENSE).

It reads the column kinds the data tables of a submission hold: numbers,
dates, datetimes, durations and text. Any other kind (row states, an
unknown number format) stops the conversion instead of guessing. Where it
departs from JMPReader.jl:

- every text value is cut at its first NUL byte, not only fixed-width ones.
  JMP keeps text in buffers that end at the first NUL and shows only what
  comes before it. FDA's redaction left the tail of the original value
  behind such a NUL, so what follows it is never written;
- display format 0x90 (C4591001 S135 MH.MHDTC), which JMPReader.jl does not
  decode, is kept as the number, seconds since 1904-01-01, which is what
  the spec that reads it expects (c4591001/s135/spec/yamaa/helper/sdtm_mh.yaml);
- datetimes and durations keep microseconds, not milliseconds.

The Parquet file follows the conventions of the XPT conversions
(scripts/convert_xpt.py): numbers are double, a missing number is null,
missing text is "". Dates are date32, datetimes timestamp[us] and durations
duration[us].

The whole table is read into memory: the largest input, mRNA-1273-P301 S5
VS (868 MB, 1.6 million rows by 30 columns), peaks at about 2.4 GB and
takes seconds. Needs numpy and pyarrow.
"""
from __future__ import annotations

import gzip
import struct
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

MAGIC = b"\xff\xff\x00\x00"
VERSION = (7, 4, 0x00010001)
GZIP_START = b"\xef\xbe\xfe\xca"
EPOCH_1904 = 2082844800  # seconds from 1904-01-01 (JMP's origin) to 1970-01-01
DAYS_1904 = EPOCH_1904 // 86400

# Display formats (byte 4 of a column's type code) that mark a number as a
# date, a datetime or a duration; from JMPReader.jl src/constants.jl.
DATE = {0x65, 0x66, 0x67, 0x6E, 0x6F, 0x70, 0x71, 0x72, 0x75, 0x76, 0x7A, 0x7F, 0x88, 0x8B}
DATETIME = {0x69, 0x6A, 0x73, 0x74, 0x77, 0x78, 0x79, 0x7B, 0x7C, 0x7D, 0x7E, 0x80, 0x81, 0x82, 0x86, 0x87,
            0x89, 0x8A}
DURATION = {0x6C, 0x6D, 0x83, 0x84, 0x85}
# Plain numbers: best, fixed and other number formats, currency, longitude, latitude.
PLAIN = {0x00, 0x03, 0x42, 0x43, 0x44, 0x59, 0x60, 0x63, 0x5F, 0x51, 0x52, 0x53, 0x54, 0x55, 0x56}
KEPT_AS_NUMBER = {0x90}  # see the module docstring
NUMERIC_WIDTH = {1: "<i1", 2: "<i2", 4: "<i4", 8: "<f8"}
MAX_TEXT_BYTES = 2**31 - 1  # one Arrow string array


class JMPError(ValueError):
    """The file is not a JMP data table this reader can convert."""


class Reader:
    def __init__(self, data: bytes):
        self.b = data
        self.p = 0

    def read(self, n: int) -> bytes:
        out = self.b[self.p:self.p + n]
        if len(out) != n:
            raise JMPError("unexpected end of file")
        self.p += n
        return out

    def unpack(self, fmt: str):
        size = struct.calcsize(fmt)
        return struct.unpack("<" + fmt, self.read(size))

    def string(self, width: int) -> str:
        (n,) = self.unpack({1: "b", 2: "h", 4: "i"}[width])
        return self.read(n).decode("utf-8")

    def until(self, delim: bytes) -> None:
        i = self.b.find(delim, self.p)
        if i < 0:
            raise JMPError(f"marker {delim.hex()} not found")
        self.p = i + len(delim)


def header(r: Reader) -> tuple[int, int, list[str], list[int]]:
    """Row and column counts, column names and the file offset of each column."""
    if r.read(4) != MAGIC:
        raise JMPError("not a JMP data table")
    if r.unpack("III") != VERSION:
        raise JMPError("unsupported JMP file format")
    r.p = 0
    r.until(b"\x07\x00\x08\x00\x00\x00")
    r.p -= 38
    nrows, ncols = r.unpack("qi")
    r.unpack("5h")
    r.string(4)  # charset
    r.unpack("3H")
    r.unpack("d")  # save time
    r.unpack("H")
    r.string(4)  # build string
    # The column index follows the first run of 0xff whose counts add up to ncols.
    r.p = 2
    while True:
        r.until(b"\xff\xff")
        while r.p < len(r.b) and r.b[r.p] == 0xFF:
            r.p += 1
        if r.p >= len(r.b):
            raise JMPError("column index not found")
        r.p += 10
        n_visible, n_hidden = r.unpack("II")
        r.p += 8
        if n_visible + n_hidden == ncols:
            break
        r.p -= 18
    r.read(4 * (n_visible + n_hidden) + 2 * ncols + 4 * 7)
    while r.b[r.p:r.p + 2] in (b"\xfc\xff", b"\xfd\xff", b"\xfe\xff", b"\xff\xff"):
        r.p += 2
        (n,) = r.unpack("q")
        r.p += n
    (ncols2,) = r.unpack("i")
    if ncols2 != ncols:
        raise JMPError(f"column count {ncols} and {ncols2} disagree")
    offsets = list(r.unpack(f"{ncols}q"))
    names = []
    for off in offsets:
        r.p = off
        names.append(r.string(2))
    return nrows, ncols, names, offsets


def text(lengths: np.ndarray, data: bytes | np.ndarray, name: str) -> pa.Array:
    """A string array from value lengths and their concatenated bytes, cut at the first NUL."""
    lengths = np.asarray(lengths, dtype=np.int64)
    if (lengths < 0).any():
        raise JMPError(f"{name}: negative text length")
    ends = np.cumsum(lengths)
    if len(ends) and ends[-1] > MAX_TEXT_BYTES:
        raise JMPError(f"{name}: {ends[-1]:,} bytes of text, more than one Arrow string array holds")
    offsets = np.zeros(len(lengths) + 1, dtype=np.int32)
    offsets[1:] = ends
    buf = np.frombuffer(data, dtype=np.uint8)[:offsets[-1]] if not isinstance(data, np.ndarray) else data
    arr = pa.StringArray.from_buffers(len(lengths), pa.py_buffer(offsets.tobytes()),
                                      pa.py_buffer(np.ascontiguousarray(buf).tobytes()))
    arr.validate(full=True)  # every value is UTF-8
    if pc.any(pc.match_substring(arr, "\x00")).as_py():
        arr = pc.replace_substring_regex(arr, pattern=r"\x00[\s\S]*", replacement="")
    return arr


def fixed_text(a: bytes, nrows: int, width: int, name: str) -> pa.Array:
    """Fixed-width text: each value is `width` bytes, ending at its first NUL."""
    m = np.frombuffer(a, dtype=np.uint8)[len(a) - nrows * width:].reshape(nrows, width)
    nul = m == 0
    lengths = np.where(nul.any(axis=1), nul.argmax(axis=1), width)
    keep = np.arange(width)[None, :] < lengths[:, None]
    return text(lengths, m[keep], name)


def numbers(a: bytes, nrows: int, width: int, name: str) -> np.ndarray:
    if width not in NUMERIC_WIDTH:
        raise JMPError(f"{name}: unknown numeric width {width}")
    v = np.frombuffer(a[len(a) - width * nrows:], dtype=NUMERIC_WIDTH[width])
    if width == 8:
        return v.astype(np.float64)
    # An integer column marks a missing value with the type's minimum plus one.
    out = v.astype(np.float64)
    out[v == np.iinfo(v.dtype).min + 1] = np.nan
    return out


def column(r: Reader, nrows: int, offsets: list[int], i: int, name: str) -> pa.Array:
    r.p = offsets[i]
    r.string(2)
    dt1, dt2, dt3, dt4, dt5, dt6 = r.read(6)
    mark = r.p
    end = offsets[i + 1] if i + 1 < len(offsets) else len(r.b)
    if dt1 in (0x09, 0x0A):  # gzip-compressed column
        r.until(GZIP_START)
        zlen, ulen = r.unpack("QQ")
        a = gzip.decompress(r.read(zlen))
        if len(a) != ulen:
            raise JMPError(f"{name}: decompressed {len(a)} bytes, expected {ulen}")
    else:
        a = r.b[offsets[i]:end]

    if dt1 in (0x01, 0x0A):  # number, date, datetime or duration
        v = numbers(a, nrows, dt6, name)
        missing = np.isnan(v)
        if (dt4 == dt5 and dt4 in PLAIN | KEPT_AS_NUMBER) or dt5 in (0x5E, 0x63):
            return pa.array(v, pa.float64(), mask=missing)
        if dt4 in DATE:
            days = np.floor(np.where(missing, 0, v) / 86400).astype(np.int64) - DAYS_1904
            return pa.array(days.astype(np.int32), pa.date32(), mask=missing)
        us = np.round((np.where(missing, 0, v) - (EPOCH_1904 if dt4 in DATETIME else 0)) * 1e6).astype(np.int64)
        if dt4 in DATETIME:
            return pa.array(us, pa.timestamp("us"), mask=missing)
        if dt4 in DURATION:
            return pa.array(us, pa.duration("us"), mask=missing)
        raise JMPError(f"{name}: unknown number format {dt4:#04x}/{dt5:#04x}")
    if dt1 in (0xFF, 0xFE, 0xFC):  # integer
        v = numbers(a, nrows, dt5, name)
        return pa.array(v, pa.float64(), mask=np.isnan(v))
    if dt1 in (0x02, 0x09) and dt2 in (0x01, 0x02):  # text
        if ((dt3, dt4) == (0, 0) and dt5 > 0) or (1 <= dt3 <= 7 and dt4 == 0):
            return fixed_text(a, nrows, dt5, name)
        if (dt3, dt4, dt5) == (0, 0, 0):
            if dt1 == 0x09 and struct.unpack_from("<q", a)[0] == len(a):  # pooled values
                q = Reader(a)
                q.unpack("q")
                q.read(9)
                q.unpack("q")
                (wb,) = q.unpack("b")
                idx = np.frombuffer(q.read(wb * nrows), dtype={1: "<u1", 2: "<u2", 4: "<u4"}[wb]).astype(np.int64)
                (wb,) = q.unpack("b")
                fmt = {1: "b", 2: "h"}[wb]
                lengths, chunks = [], []
                for _ in range(int(idx.max()) if nrows else 0):
                    (n,) = q.unpack(fmt)
                    lengths.append(n)
                    chunks.append(q.read(n))
                pool = text(np.array([0] + lengths), b"".join(chunks), name)  # index 0 is ""
                return pool.take(pa.array(idx))
            if dt1 == 0x09:
                wb = a[8]
                if wb not in (1, 2):
                    raise JMPError(f"{name}: unknown text width size {wb}")
                lengths = np.frombuffer(a, dtype={1: "<i1", 2: "<i2"}[wb], count=nrows, offset=13)
                data = a[13 + wb * nrows:]
            else:
                r.p = mark + 6
                (n1,) = r.unpack("q")
                r.p += n1 + 2
                (n2,) = r.unpack("I")
                r.p += n2 + 8
                (wb,) = r.unpack("B")
                r.unpack("I")
                if wb not in (1, 2, 4):
                    raise JMPError(f"{name}: unknown text width size {wb}")
                lengths = np.frombuffer(r.read(wb * nrows), dtype={1: "<i1", 2: "<i2", 4: "<i4"}[wb])
                total = int(lengths.astype(np.int64).sum())
                data = r.b[end - total:end]
            return text(lengths, data, name)
    raise JMPError(f"{name}: column kind {bytes([dt1, dt2, dt3, dt4, dt5, dt6]).hex()} is not supported")


def read_jmp(path: str | Path) -> pa.Table:
    """The JMP data table at path, as an Arrow table with its columns in order."""
    r = Reader(Path(path).read_bytes())
    nrows, _, names, offsets = header(r)
    cols = [column(r, nrows, offsets, i, n) for i, n in enumerate(names)]
    return pa.table(cols, names=names)


def convert_file(jmp_path: str | Path, parquet_path: str | Path) -> tuple[int, int]:
    """Write the JMP table at jmp_path as Parquet; returns its row and column counts."""
    t = read_jmp(jmp_path)
    Path(parquet_path).parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(t, parquet_path)
    return t.num_rows, t.num_columns


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__.split("\n\n")[1])
    rows, cols = convert_file(sys.argv[1], sys.argv[2])
    print(f"{rows:,} rows, {cols} columns")

# JMPReader.jl, from which the reading above is ported
# (https://github.com/jaakkor2/JMPReader.jl/blob/9fd68aa2651a8dde002ecdbd06af4d8d832b18f2/LICENSE.md):
#
# MIT License
#
# Copyright (C) 2024 Jaakko Ruohio
#
# Permission is hereby granted, free of charge, to any person obtaining a
# copy of this software and associated documentation files (the "Software"),
# to deal in the Software without restriction, including without limitation
# the rights to use, copy, modify, merge, publish, distribute, sublicense,
# and/or sell copies of the Software, and to permit persons to whom the
# Software is furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice (including the next
# paragraph) shall be included in all copies or substantial portions of the
# Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
# FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
# DEALINGS IN THE SOFTWARE.
