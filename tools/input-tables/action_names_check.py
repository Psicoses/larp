#!/usr/bin/env python3
"""Check the input action names of ``crates/larp-hle/src/actionnames.rs`` against your own copy
of the title's executable.

The executable stores no action names, only two hashes per action: its action enum holds the
hash of the name as written, and a parallel table, indexed the same way, holds the hash of the
name with case ignored. A name is right when both hashes match at the same index. Two 32-bit
hashes, so a chance match is about one in 2^64.

It uses only the Python standard library and only reads the two files it is given.

Exit codes: 0 every name passes, 1 a name fails, 2 bad input.
"""

from __future__ import annotations

import argparse
import re
import struct
import sys
from pathlib import Path

# Build 1.0.2.1 (the executable whose BLAKE3 starts with b99f876b74d4a77f). RVAs from the
# preferred base 0x140000000; another build moves them.
ENUM_RVA = 0x618E9F0  # entries of 12 bytes: {hash as written: u32, index: i32, 0: u32}
LOWER_RVA = 0x6191240  # u32 per index: the hash with case ignored
COUNT = 858


def joaat(name: str, ignore_case: bool = True) -> int:
    """The title's hash of a name (``namehash::joaat`` / ``joaat_as_written``)."""
    h = 0
    for b in (name.lower() if ignore_case else name).encode("utf-8"):
        h = (h + b) & 0xFFFFFFFF
        h = (h + (h << 10)) & 0xFFFFFFFF
        h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF
    h ^= h >> 11
    return (h + (h << 15)) & 0xFFFFFFFF


class BadInput(Exception):
    pass


def file_offset(image: bytes, rva: int) -> int:
    if image[:2] != b"MZ":
        raise BadInput("not a PE executable")
    pe = struct.unpack_from("<I", image, 0x3C)[0]
    sections = struct.unpack_from("<H", image, pe + 6)[0]
    optional = struct.unpack_from("<H", image, pe + 20)[0]
    for i in range(sections):
        o = pe + 24 + optional + i * 40
        _, va, raw_size, raw_ptr = struct.unpack_from("<IIII", image, o + 8)
        if va <= rva < va + raw_size:
            return raw_ptr + rva - va
    raise BadInput(f"RVA {rva:#x} is in no section (another build?)")


def names_of(source: Path) -> list[str]:
    text = source.read_text(encoding="utf-8")
    body = re.search(r"const ACTIONS: \[&str; (\d+)\] = \[(.*?)\];", text, re.S)
    if body is None:
        raise BadInput(f"{source}: no ACTIONS array")
    names = re.findall(r'"([^"]+)"', body.group(2))
    if len(names) != int(body.group(1)):
        raise BadInput(f"{source}: {len(names)} names, the array says {body.group(1)}")
    return names


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", type=Path, required=True, help="the title's executable (build 1.0.2.1)")
    ap.add_argument("--source", type=Path, required=True, help="crates/larp-hle/src/actionnames.rs")
    args = ap.parse_args(argv)
    try:
        image = args.exe.read_bytes()
        enum = [struct.unpack_from("<IiI", image, file_offset(image, ENUM_RVA) + 12 * i) for i in range(COUNT)]
        lower = struct.unpack_from(f"<{COUNT}I", image, file_offset(image, LOWER_RVA))
        names = names_of(args.source)
    except (BadInput, OSError, struct.error) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if any(index != i or zero != 0 for i, (_, index, zero) in enumerate(enum)):
        print("error: the enum table is not where build 1.0.2.1 has it", file=sys.stderr)
        return 2
    index_of = {h: i for i, (h, _, _) in enumerate(enum)}
    failed = 0
    for name in names:
        i = index_of.get(joaat(name, ignore_case=False))
        if i is None or lower[i] != joaat(name):
            failed += 1
            print(f"FAIL {name}: " + ("no enum entry has its hash" if i is None else f"index {i}, case-ignored hash differs"))
    print(f"{len(names) - failed} of {len(names)} names pass both hashes ({COUNT} actions in the enum)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
