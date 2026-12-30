#!/usr/bin/env python3
"""
mpkg-to-mp4
===========

Extract wallpaper.mp4 and all other embedded files from Wallpaper Engine
.mpkgs (PKGM0014 / PKGM0020) archives.

The script scans the current directory for .mpkg files and unpacks each one
into a folder named after the archive. Pure Python standard library — no
third-party dependencies.
"""

from __future__ import annotations

import os
import re
import struct
import sys
from dataclasses import dataclass
from pathlib import Path


# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #

MAGIC_PREFIX = "PKGM"
MAX_MAGIC_LEN = 32

_UNSAFE_CHARS = re.compile(r'[<>:"|?*\x00-\x1f]')
_RESERVED_WINDOWS_NAMES = re.compile(
    r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\..*)?$", re.IGNORECASE
)


# --------------------------------------------------------------------------- #
# Errors & data model
# --------------------------------------------------------------------------- #

class MpkgError(Exception):
    """Raised when an .mpkg file cannot be parsed."""


@dataclass(frozen=True)
class MpkgEntry:
    """A single file stored inside an .mpkg archive."""

    name: str
    offset: int
    size: int
    data: bytes


# --------------------------------------------------------------------------- #
# Parsing
# --------------------------------------------------------------------------- #

class _ByteReader:
    """Sequential reader that raises MpkgError on truncation."""

    def __init__(self, data: bytes) -> None:
        self._data = data
        self.pos = 0

    def read(self, n: int) -> bytes:
        end = self.pos + n
        if end > len(self._data):
            raise MpkgError("archive is truncated")
        chunk = self._data[self.pos:end]
        self.pos = end
        return chunk

    def u32(self) -> int:
        return struct.unpack("<I", self.read(4))[0]


def parse_mpkg(raw: bytes) -> list[MpkgEntry]:
    """Parse a PKGM archive and return its entries with data attached.

    Offsets in the entry table are *relative* to the start of the data
    section (the byte immediately after the entry table), not to the start
    of the file. Getting this wrong is the classic reason extracted
    preview.gif / wallpaper.mp4 files end up corrupted.
    """
    reader = _ByteReader(raw)

    magic_len = reader.u32()
    if not 0 < magic_len <= MAX_MAGIC_LEN:
        raise MpkgError(f"invalid magic length: {magic_len}")

    magic = reader.read(magic_len).decode("ascii", errors="replace")
    if not magic.startswith(MAGIC_PREFIX):
        raise MpkgError(f"unsupported container signature: {magic!r}")

    file_count = reader.u32()

    entries: list[MpkgEntry] = []
    for _ in range(file_count):
        name_len = reader.u32()
        name = reader.read(name_len).decode("utf-8", errors="replace")
        offset = reader.u32()
        size = reader.u32()
        entries.append(MpkgEntry(name=name, offset=offset, size=size, data=b""))

    data_region = reader.pos  # <- all entry offsets are relative to this

    resolved: list[MpkgEntry] = []
    for entry in entries:
        start = data_region + entry.offset
        end = start + entry.size
        if start < data_region or end > len(raw):
            raise MpkgError(
                f"entry {entry.name!r} points outside the data section"
            )
        resolved.append(
            MpkgEntry(
                name=entry.name,
                offset=entry.offset,
                size=entry.size,
                data=raw[start:end],
            )
        )

    return resolved


# --------------------------------------------------------------------------- #
# Extraction
# --------------------------------------------------------------------------- #

def sanitize_name(name: str) -> str | None:
    """Convert an entry name to a safe relative path, or return None."""
    name = name.replace("\\", "/").strip().lstrip("/")
    if not name:
        return None

    safe_parts: list[str] = []
    for part in name.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            return None
        part = _UNSAFE_CHARS.sub("_", part)
        if _RESERVED_WINDOWS_NAMES.match(part):
            return None
        safe_parts.append(part)

    return os.path.join(*safe_parts) if safe_parts else None


def extract_mpkg(archive: Path) -> tuple[int, int]:
    """Unpack a single archive into a folder named after it.

    Returns (extracted_count, total_count).
    """
    entries = parse_mpkg(archive.read_bytes())
    destination = archive.with_suffix("")

    extracted = 0
    for entry in entries:
        relative = sanitize_name(entry.name)
        if relative is None:
            print(f"    ! skipped unsafe path: {entry.name}")
            continue

        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(entry.data)
        extracted += 1

    return extracted, len(entries)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def find_archives(directory: Path) -> list[Path]:
    """Return all .mpkg files in *directory* (non-recursive), sorted."""
    return sorted(
        path
        for path in directory.iterdir()
        if path.is_file() and path.suffix.lower() == ".mpkg"
    )


def main() -> int:
    archives = find_archives(Path.cwd())
    if not archives:
        print("No .mpkg files found in the current directory.")
        return 0

    print(f"Found {len(archives)} .mpkg file(s).\n")

    succeeded = failed = 0
    for index, archive in enumerate(archives, 1):
        print(f"[{index}/{len(archives)}] {archive.name}")
        try:
            extracted, total = extract_mpkg(archive)
            print(f"    -> {archive.stem}/ ({extracted}/{total} files)")
            succeeded += 1
        except MpkgError as exc:
            print(f"    x failed: {exc}")
            failed += 1
        print()

    print(f"Done. Succeeded: {succeeded}, Failed: {failed}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())