"""Pure-Python ISO9660 reader — stdlib only, no external dependencies.

Parses the Primary Volume Descriptor (sector 16), the root directory
record, and recursively lists files/directories with sizes. Also detects
Windows install artefacts (install.wim / install.esd, sources/setup.exe)
and the presence of an El Torito boot image.

Limitations (honest): reads the plain ISO9660 filesystem only. Joliet
and Rock Ridge extensions are not decoded — names are returned as stored
in the primary volume descriptor (usually upper-case, with the ";1"
version suffix stripped for display). Multi-extent files are not
supported (rare for Windows ISOs).
"""

from __future__ import annotations

import os
import struct

SECTOR_SIZE = 2048
PVD_SECTOR = 16
BOOT_RECORD_SECTOR = 17


class IsoError(Exception):
    """Raised when a file is not a readable ISO9660 image."""


class IsoEntry:
    """One file or directory inside the ISO."""

    def __init__(self, path: str, size: int, is_dir: bool, extent: int):
        self.path = path          # e.g. "SOURCES/SETUP.EXE"
        self.size = size          # bytes (0 for directories)
        self.is_dir = is_dir
        self.extent = extent      # first sector of the data

    @property
    def name(self) -> str:
        return self.path.rsplit("/", 1)[-1]

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        kind = "dir " if self.is_dir else "file"
        return f"<IsoEntry {kind} {self.path!r} size={self.size}>"


def _u32_both(data: bytes, offset: int) -> int:
    """Read a both-endian 32-bit value (little-endian half first)."""
    return struct.unpack_from("<I", data, offset)[0]


def _u16_both(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def _parse_dir_record(data: bytes, offset: int):
    """Parse one directory record at ``offset``.

    Returns ``(record_dict, record_length)`` or ``(None, 0)`` when the
    record length byte is 0 (end of this sector's records / padding).
    """
    if offset >= len(data):
        return None, 0
    rec_len = data[offset]
    if rec_len == 0:
        return None, 0
    if offset + rec_len > len(data):
        raise IsoError(f"truncated directory record at offset {offset}")
    rec = data[offset:offset + rec_len]
    extent = _u32_both(rec, 2)
    size = _u32_both(rec, 10)
    flags = rec[25]
    name_len = rec[32]
    raw_name = rec[33:33 + name_len]
    return {
        "extent": extent,
        "size": size,
        "is_dir": bool(flags & 0x02),
        "raw_name": raw_name,
    }, rec_len


def _display_name(raw_name: bytes) -> str:
    """Decode a directory-record name, stripping the ISO9660 ';1' version."""
    if raw_name == b"\x00":
        return "."
    if raw_name == b"\x01":
        return ".."
    text = raw_name.decode("ascii", errors="replace")
    if ";" in text:  # version suffix, e.g. "SETUP.EXE;1"
        text = text.split(";", 1)[0]
    return text


class ISOImage:
    """A parsed ISO9660 image."""

    def __init__(self, path: str):
        self.path = path
        self.volume_id = ""
        self.volume_size = 0        # total sectors
        self.block_size = SECTOR_SIZE
        self.entries: list[IsoEntry] = []
        self.boot_image = False     # El Torito boot image present
        self._file = None

    # -- context manager -------------------------------------------------
    def __enter__(self) -> "ISOImage":
        self.open()
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def open(self) -> "ISOImage":
        if not os.path.isfile(self.path):
            raise IsoError(f"file not found: {self.path}")
        self._file = open(self.path, "rb")
        try:
            self._read_pvd()
            self._read_boot_record()
            self._read_tree()
        except Exception:
            self.close()  # never leak the handle on a failed open
            raise
        return self

    def close(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None

    # -- low level --------------------------------------------------------
    def _read_sector(self, sector: int) -> bytes:
        self._file.seek(sector * SECTOR_SIZE)
        data = self._file.read(SECTOR_SIZE)
        if len(data) < SECTOR_SIZE:
            raise IsoError(f"short read at sector {sector}")
        return data

    def _read_extent(self, extent: int, size: int) -> bytes:
        self._file.seek(extent * SECTOR_SIZE)
        data = self._file.read(size)
        if len(data) < size:
            raise IsoError(f"short read at extent {extent}")
        return data

    # -- parsing ----------------------------------------------------------
    def _read_pvd(self) -> None:
        pvd = self._read_sector(PVD_SECTOR)
        if pvd[0] != 1:
            raise IsoError("sector 16 is not a Primary Volume Descriptor "
                           f"(type={pvd[0]})")
        if pvd[1:6] != b"CD001":
            raise IsoError("sector 16 is not an ISO9660 volume "
                           "(missing 'CD001' identifier)")
        if pvd[6] != 1:
            raise IsoError(f"unsupported ISO9660 version: {pvd[6]}")
        self.volume_id = pvd[40:72].decode("ascii", errors="replace").strip()
        self.volume_size = _u32_both(pvd, 120)
        self.block_size = _u16_both(pvd, 128) or SECTOR_SIZE
        root_rec, _ = _parse_dir_record(pvd, 156)
        if root_rec is None:
            raise IsoError("Primary Volume Descriptor has no root "
                           "directory record")
        self._root = root_rec

    def _read_boot_record(self) -> None:
        """Detect an El Torito boot image (volume descriptor type 0)."""
        try:
            sector = self._read_sector(BOOT_RECORD_SECTOR)
        except IsoError:
            return
        if sector[0] != 0 or sector[1:6] != b"CD001":
            return
        if sector[7:39].rstrip(b"\x00 ") != b"EL TORITO SPECIFICATION":
            return
        catalog_sector = struct.unpack_from("<I", sector, 71)[0]
        try:
            catalog = self._read_sector(catalog_sector)
        except IsoError:
            return
        # Validation entry (32 bytes) + default entry: boot indicator 0x88.
        if len(catalog) >= 64 and catalog[32] == 0x88:
            self.boot_image = True

    def _read_tree(self) -> None:
        self.entries = []
        self._walk_dir(self._root["extent"], self._root["size"], "")

    def _walk_dir(self, extent: int, size: int, prefix: str) -> None:
        data = self._read_extent(extent, size)
        offset = 0
        while offset < len(data):
            rec, rec_len = _parse_dir_record(data, offset)
            if rec is None:
                # Zero-length record: skip to the next sector boundary.
                next_sector = ((offset // SECTOR_SIZE) + 1) * SECTOR_SIZE
                offset = next_sector
                continue
            offset += rec_len
            name = _display_name(rec["raw_name"])
            if name in (".", ".."):
                continue
            path = f"{prefix}/{name}" if prefix else name
            entry = IsoEntry(path, rec["size"], rec["is_dir"], rec["extent"])
            self.entries.append(entry)
            if rec["is_dir"]:
                self._walk_dir(rec["extent"], rec["size"], path)

    # -- queries ----------------------------------------------------------
    def files(self) -> list[IsoEntry]:
        """All regular files (not directories)."""
        return [e for e in self.entries if not e.is_dir]

    def dirs(self) -> list[IsoEntry]:
        return [e for e in self.entries if e.is_dir]

    def total_size(self) -> int:
        return sum(e.size for e in self.files())

    def find(self, name: str) -> IsoEntry | None:
        """Find an entry by case-insensitive name (anywhere in the tree)."""
        needle = name.lower()
        for entry in self.entries:
            if entry.name.lower() == needle:
                return entry
        return None

    def find_path(self, path: str) -> IsoEntry | None:
        """Find an entry by case-insensitive '/'-separated path."""
        needle = path.strip("/").lower()
        for entry in self.entries:
            if entry.path.lower() == needle:
                return entry
        return None

    def detect_windows(self) -> dict:
        """Detect Windows install artefacts. Keys are booleans."""
        wim = self.find_path("sources/install.wim")
        esd = self.find_path("sources/install.esd")
        setup = self.find_path("sources/setup.exe")
        return {
            "install_wim": wim is not None,
            "install_esd": esd is not None,
            "setup_exe": setup is not None,
            "sources_dir": self.find_path("sources") is not None,
            "boot_image": self.boot_image,
            "is_windows_iso": (wim is not None or esd is not None
                               or setup is not None),
        }


def read_iso(path: str) -> ISOImage:
    """Convenience: open and fully parse an ISO, returning the image."""
    return ISOImage(path).open()
