"""Tests for the pure-Python ISO9660 reader.

The test builds a minimal valid ISO9660 image from scratch (PVD +
terminator + root directory + one file + one sub-directory with a
file inside), so no fixture file is needed.
"""

import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from iso_forger_x.iso_reader import ISOImage, IsoError  # noqa: E402

SECTOR = 2048


def _both32(value: int) -> bytes:
    return struct.pack("<I", value) + struct.pack(">I", value)


def _both16(value: int) -> bytes:
    return struct.pack("<H", value) + struct.pack(">H", value)


def _dir_record(extent: int, size: int, name: bytes, is_dir: bool) -> bytes:
    """Build one ISO9660 directory record (34 bytes + name, padded even)."""
    rec_len = 33 + len(name)
    if rec_len % 2 == 1:
        rec_len += 1  # pad to even length
    rec = bytearray(rec_len)
    rec[0] = rec_len
    rec[2:10] = _both32(extent)
    rec[10:18] = _both32(size)
    # recording date: 7 bytes, 2026-12-07 12:00:00 GMT-3
    rec[18:25] = bytes([126, 12, 7, 12, 0, 0, 0x2D * 4 - 100 & 0xFF])
    rec[25] = 0x02 if is_dir else 0x00
    rec[28:32] = _both16(1)
    rec[32] = len(name)
    rec[33:33 + len(name)] = name
    return bytes(rec)


def _dir_data(extent: int, size: int, children: list[bytes]) -> bytes:
    data = bytearray(SECTOR)
    offset = 0
    for rec in [_dir_record(extent, size, b"\x00", True),
                _dir_record(extent, size, b"\x01", True)] + children:
        data[offset:offset + len(rec)] = rec
        offset += len(rec)
    return bytes(data)


def build_test_iso() -> bytes:
    """Layout: 16 PVD, 17 terminator, 18 root dir, 19 HELLO.TXT,
    20 SOURCES dir, 21 SETUP.EXE."""
    hello = b"Hello, ISO Forger X!\n"
    setup = b"MZ fake setup\n"

    root_children = [
        _dir_record(19, len(hello), b"HELLO.TXT;1", False),
        _dir_record(20, SECTOR, b"SOURCES", True),
    ]
    sources_children = [
        _dir_record(21, len(setup), b"SETUP.EXE;1", False),
    ]

    sectors = [bytes(SECTOR) for _ in range(22)]

    # Primary Volume Descriptor (sector 16)
    pvd = bytearray(SECTOR)
    pvd[0] = 1
    pvd[1:6] = b"CD001"
    pvd[6] = 1
    pvd[40:72] = b"TEST_ISO".ljust(32)
    pvd[120:128] = _both32(22)
    pvd[128:132] = _both16(1)
    pvd[132:136] = _both16(SECTOR)
    root_rec = _dir_record(18, SECTOR, b"\x00", True)
    pvd[156:156 + len(root_rec)] = root_rec
    sectors[16] = bytes(pvd)

    # Volume Descriptor Set Terminator (sector 17)
    term = bytearray(SECTOR)
    term[0] = 255
    term[1:6] = b"CD001"
    term[6] = 1
    sectors[17] = bytes(term)

    sectors[18] = _dir_data(18, SECTOR, root_children)
    sectors[19] = hello.ljust(SECTOR, b"\x00")
    sectors[20] = _dir_data(20, SECTOR, sources_children)
    sectors[21] = setup.ljust(SECTOR, b"\x00")
    return b"".join(sectors)


class TestIsoReader(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.iso_path = os.path.join(self.tmp.name, "test.iso")
        with open(self.iso_path, "wb") as fh:
            fh.write(build_test_iso())

    def tearDown(self):
        self.tmp.cleanup()

    def test_volume_id(self):
        with ISOImage(self.iso_path) as img:
            self.assertEqual(img.volume_id, "TEST_ISO")

    def test_lists_root_file(self):
        with ISOImage(self.iso_path) as img:
            entry = img.find_path("HELLO.TXT")
            self.assertIsNotNone(entry)
            self.assertFalse(entry.is_dir)
            self.assertEqual(entry.size, len(b"Hello, ISO Forger X!\n"))
            self.assertEqual(entry.extent, 19)

    def test_recurses_into_subdirectory(self):
        with ISOImage(self.iso_path) as img:
            setup = img.find_path("SOURCES/SETUP.EXE")
            self.assertIsNotNone(setup)
            self.assertEqual(setup.size, len(b"MZ fake setup\n"))
            sources = img.find_path("SOURCES")
            self.assertIsNotNone(sources)
            self.assertTrue(sources.is_dir)

    def test_file_and_dir_counts(self):
        with ISOImage(self.iso_path) as img:
            self.assertEqual(len(img.files()), 2)
            self.assertEqual(len(img.dirs()), 1)
            self.assertEqual(img.total_size(),
                             len(b"Hello, ISO Forger X!\n") + len(b"MZ fake setup\n"))

    def test_detect_windows(self):
        with ISOImage(self.iso_path) as img:
            det = img.detect_windows()
            self.assertTrue(det["setup_exe"])
            self.assertTrue(det["sources_dir"])
            self.assertFalse(det["install_wim"])
            self.assertFalse(det["install_esd"])
            self.assertFalse(det["boot_image"])
            self.assertTrue(det["is_windows_iso"])

    def test_rejects_non_iso(self):
        bad = os.path.join(self.tmp.name, "bad.iso")
        with open(bad, "wb") as fh:
            fh.write(b"not an iso" * 500)
        with self.assertRaises(IsoError):
            ISOImage(bad).open()

    def test_rejects_missing_file(self):
        with self.assertRaises(IsoError):
            ISOImage(os.path.join(self.tmp.name, "nope.iso")).open()


if __name__ == "__main__":
    unittest.main()
