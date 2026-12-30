"""KWP connect, kernel, and session-gate catalog for an ECU corpus.

Session replies stay unknown: the kernel upload and checksum bytes are present
on images that disagree on the bench. On images with the session dispatcher,
0x85 returns 0x22 from the engine-speed byte and 0x86 does not read that byte.
The 1A 9C precondition builder and the EEPROM page withhold are not in those
handlers, so those columns stay unknown.

Two bench overlays are applied by image, not by family. 8D0907558M-D01 is
the programming-wake path. Other M5.92 files stay on the scanner result.
One image hangs on checksum silence before erase.

p0602 is yes when the flash image has the programming-flag fault test.
Family does not select that column. A no means this store was not found.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ecushape.corpus import bins, open_corpus

ERASE = bytes.fromhex("8890887088602806f09cf3f8")
UPLOAD_HEAD = bytes.fromhex("88908860f09cf3f8")
UPLOAD_TAIL = bytes.fromhex("e147f80800ea80")

# Checksum silence before erase. The external image still has the checksum handler.
# An NRC is not this overlay. Do not add other images without a capture.
HANG_CHECKSUM_BEFORE_ERASE = "022906032EG-5626"

# Pin 43, the speed byte, and the OTP security sequence were measured on this
# image. The family string M5.92 does not select that row.
FIRST_WAKE_IMAGE = "8D0907558M-D01"

# Prefix of the programming-flag fault test, then the fault and clear stores.
# R4 is the published signature. R12 is 07K906032B-7615.
_P0602_PREFIX = bytes.fromhex("db0028028400")
_P0602_STORES = (
    (bytes.fromhex("e6f4f0a5"), bytes.fromhex("e6f40f5a")),
    (bytes.fromhex("e6fcf0a5"), bytes.fromhex("e6fc0f5a")),
)
_P0602_SPAN = 64

HEADER = (
    "image",
    "family",
    "connect",
    "slow_01",
    "slow_11",
    "keys_11",
    "engine_running_slow_01",
    "user_must_select_engine_stopped",
    "user_must_select_engine_running",
    "slow_fallback",
    "fast_fallback",
    "kernel_upload",
    "kernel_c5",
    "kernel_lists_86",
    "session_35",
    "session_c5",
    "login_27",
    "immo_precondition",
    "session_85_immo",
    "session_86_immo",
    "eeprom_from_0x30",
    "p0602",
    "bench_hang",
    "provenance",
)


def p0602(data: bytes) -> str:
    """yes when the programming-flag fault test stores 0xA5F0 and 0x5A0F."""
    start = 0
    while True:
        i = data.find(_P0602_PREFIX, start)
        if i < 0:
            return "no"
        start = i + 1
        window = data[i:i + _P0602_SPAN]
        if any(fault in window and clear in window for fault, clear in _P0602_STORES):
            return "yes"


def _slow_header(data: bytes, i: int) -> bool:
    if i + 7 > len(data):
        return False
    if data[i + 1] != 0x55 or data[i] not in (0x01, 0x11, 0x33, 0xFE):
        return False
    if data[i + 4] != ((~data[i + 3]) & 0xFF):
        return False
    comp_ok = data[i + 6] == ((~data[i]) & 0xFF)
    kwp1281 = data[i + 5] == 1 and data[i] == 0x01 and data[i + 2:i + 4] == bytes.fromhex("018a")
    return comp_ok or kwp1281


def chosen_rows(data: bytes) -> list[tuple[int, int, str]]:
    """Accepted 5-baud group. A 30-byte row needs the segment word. A 20-byte
    row is accepted when the next header starts 0x14 bytes later."""
    heads = [i for i in range(0, len(data) - 6) if _slow_header(data, i)]
    headset = set(heads)
    out = []
    for i in heads:
        long_ok = i + 0x1E <= len(data) and 0x80 <= int.from_bytes(data[i + 0x1C:i + 0x1E], "little") <= 0x8F
        if long_ok or (i + 0x14) in headset:
            out.append((i, data[i], data[i + 2:i + 4].hex()))
    if not out:
        return []
    groups = []
    cur = [out[0]]
    for rec in out[1:]:
        if rec[0] - cur[-1][0] <= 0x40:
            cur.append(rec)
        else:
            groups.append(cur)
            cur = [rec]
    groups.append(cur)
    best = None
    for group in groups:
        if {rec[1] for rec in group} & {0x01, 0x11}:
            if best is None or len(group) > len(best):
                best = group
    return best or []


def connect_kind(rows: list[tuple[int, int, str]]) -> str:
    if not rows:
        return "none"
    keys = {rec[1]: rec[2] for rec in rows}
    if keys.get(0x11) == "ef8f" and keys.get(0x01) == "018a":
        return "handoff"
    if keys.get(0x01) == "ef8f" and 0x11 not in keys:
        return "direct"
    return "other"


def connect(data: bytes) -> str:
    return connect_kind(chosen_rows(data))


def keys_11(rows: list[tuple[int, int, str]]) -> str:
    """Key bytes of the accepted 0x11 row, or unknown when that row is absent."""
    return {rec[1]: rec[2] for rec in rows}.get(0x11, "unknown")


def has_cmp(data: bytes, imm: int, start: int = 0, end: int | None = None, term: int | None = None) -> bool:
    end = len(data) - 3 if end is None else min(end, len(data) - 3)
    for i in range(start, end):
        if data[i] == 0x47 and (data[i + 1] & 0xF0) == 0xF0 and data[i + 2] == imm and (term is None or data[i + 3] == term):
            return True
    return False


def kernel(data: bytes) -> tuple[str, str, str]:
    hits = []
    start = 0
    while True:
        i = data.find(ERASE, start)
        if i < 0:
            break
        hits.append(i)
        start = i + 1
    if not hits:
        return "absent", "absent", "absent"
    for i in hits:
        j = data.find(UPLOAD_HEAD, i, i + 0x900)
        if j >= 0 and data[j + 9:j + 16] == UPLOAD_TAIL:
            c5 = "present" if has_cmp(data, 0xC5, i, i + 0x900) else "absent"
            lists = "no"
            for k in range(max(0, i - 0x3000), i + 0x200):
                if data[k:k + 4] == bytes.fromhex("47fa8100") and bytes.fromhex("47fa8500") in data[k:k + 28]:
                    lists = "yes" if bytes.fromhex("47fa8600") in data[k:k + 28] else "no"
                    break
            return "present", c5, lists
    return "not-found", "unknown", "unknown"


def init_columns(kind: str, addrs: set[int] | None = None) -> tuple[str, ...]:
    if kind == "handoff":
        return (
            "second-wake",
            "first-wake",
            "stays-kwp1281",
            "no",
            "slow-0x11-or-fast",
            "same-address",
            "target-list",
        )
    if kind == "direct":
        return (
            "first-wake",
            "no-entry",
            "first-wake",
            "no",
            "slow-0x01-or-fast",
            "none",
            "target-list",
        )
    if kind == "other" and addrs and 0x11 in addrs and 0x01 not in addrs:
        return ("unknown", "first-wake") + ("unknown",) * 5
    return ("unknown",) * 7


def session_chain(data: bytes) -> bool:
    needle85 = bytes.fromhex("47f48500")
    needle86 = bytes.fromhex("47f48600")
    start = 0
    while True:
        i = data.find(bytes.fromhex("47f48100"), start)
        if i < 0:
            return False
        window = data[i:i + 24]
        if needle85 in window and needle86 in window:
            return True
        start = i + 1


def internal_connect(path: Path) -> dict[str, str] | None:
    """K-line table in the on-chip image at CPU 0x18000, not in the external EPROM."""
    if not path.is_file():
        return None
    data = path.read_bytes()
    record = False
    for i in range(0, len(data) - 8):
        if data[i:i + 4] == bytes.fromhex("0155ef8f") and data[i + 4] == ((~data[i + 3]) & 0xFF):
            record = True
            break
    if not record:
        return None
    return {
        "connect": "internal",
        "slow_01": "ef8f-record",
        "slow_11": "no-entry",
        "keys_11": "unknown",
        "engine_running_slow_01": "unknown",
        "user_must_select_engine_stopped": "not-forced",
        "user_must_select_engine_running": "unknown",
        "slow_fallback": "none",
        "fast_fallback": "unknown",
        "kernel_upload": "compare" if has_cmp(data, 0x35, term=0) else "absent",
        "kernel_c5": "compare" if has_cmp(data, 0xC5, term=0) else "absent",
        "kernel_lists_86": "yes" if session_chain(data) else "no",
        "session_35": "unknown",
        "session_c5": "unknown",
        "login_27": "unknown",
        "immo_precondition": "unknown",
        "session_85_immo": "unknown",
        "session_86_immo": "unknown",
        "eeprom_from_0x30": "unknown",
        "p0602": "no",
        "bench_hang": "unknown",
        "provenance": "on-chip",
    }


def speed_pointer_rams(data: bytes) -> set[int]:
    """RAM words that point at the engine-speed byte predicate."""
    rams: set[int] = set()
    # movb of the speed byte, return 1 when it is 0, else return 0.
    tail = bytes.fromhex("3d02e014db00e004db00")
    start = 0
    while True:
        hit = data.find(tail, start)
        if hit < 0:
            break
        start = hit + 1
        if hit < 4:
            continue
        if data[hit - 4] != 0xF3 or data[hit - 3] != 0xF8:
            continue
        cpu = 0x800000 + hit - 4
        off = cpu & 0xFFFF
        seg = (cpu >> 16) & 0xFF
        store = bytes((0xE6, 0xF4, off & 0xFF, off >> 8, 0xE6, 0xF5, seg, 0x00, 0xF6, 0xF4))
        at = 0
        while True:
            found = data.find(store, at)
            if found < 0 or found + 12 > len(data):
                break
            rams.add(data[found + 10] | (data[found + 11] << 8))
            at = found + 1
    return rams


def session_handlers(data: bytes) -> tuple[int, int] | None:
    """CALLS targets of the 0x81 / 0x85 / 0x86 dispatcher, or None."""
    start = 0
    chain85 = bytes.fromhex("47fa8500")
    chain86 = bytes.fromhex("47fa8600")
    while True:
        i = data.find(bytes.fromhex("47fa8100"), start)
        if i < 0:
            return None
        start = i + 1
        if chain85 not in data[i:i + 16] or chain86 not in data[i:i + 20]:
            continue
        calls = []
        j = i
        end = min(len(data) - 4, i + 0x36)
        while j < end and len(calls) < 3:
            if data[j] == 0xDA and data[j + 1] >= 0x80:
                cpu = (data[j + 1] << 16) | data[j + 2] | (data[j + 3] << 8)
                if 0x800000 <= cpu < 0x800000 + len(data):
                    calls.append(cpu)
                j += 4
            else:
                j += 1
        here = 0x800000 + i
        if len(calls) == 3 and all(abs(cpu - here) < 0x4000 for cpu in calls):
            return calls[1], calls[2]
    return None


def loads_speed_pointer(blob: bytes, rams: set[int]) -> bool:
    for i in range(0, max(0, len(blob) - 8)):
        if blob[i:i + 2] != bytes.fromhex("f2f4") or blob[i + 4:i + 6] != bytes.fromhex("f2f5"):
            continue
        ram = blob[i + 2] | (blob[i + 3] << 8)
        if ram in rams and bytes.fromhex("4841") in blob[i:i + 16]:
            return True
    return False


def immo_columns(data: bytes) -> tuple[str, str, str, str]:
    """Precondition and EEPROM stay unknown. 0x85/0x86 are ignores when the
    refusal that is present is the engine-speed byte."""
    unknown = ("unknown", "unknown", "unknown", "unknown")
    pair = session_handlers(data)
    if not pair:
        return unknown
    h85, h86 = pair
    rams = speed_pointer_rams(data)
    b85 = data[h85 - 0x800000:h85 - 0x800000 + 0x200]
    b86 = data[h86 - 0x800000:h86 - 0x800000 + 0x200]
    s85 = "ignores" if loads_speed_pointer(b85[:0x28], rams) and bytes.fromhex("e6fd2200") in b85 else "unknown"
    s86 = "ignores" if (
        not loads_speed_pointer(b86[:0x28], rams)
        and bytes.fromhex("e7f88600") in b86
        and bytes.fromhex("e6fd1200") in b86
    ) else "unknown"
    return ("unknown", s85, s86, "unknown")


def first_wake_row() -> dict[str, str]:
    # The flash image has no session compares. The programming handler is in OTP.
    return {
        "connect": "first-wake",
        "slow_01": "pin43-off-is-held",
        "slow_11": "not-a-slow-address",
        "keys_11": "unknown",
        "engine_running_slow_01": "not-applicable",
        "user_must_select_engine_stopped": "pin-43",
        "user_must_select_engine_running": "pin-43",
        "slow_fallback": "none",
        "fast_fallback": "0x01-when-pin43-on",
        "kernel_upload": "absent",
        "kernel_c5": "absent",
        "kernel_lists_86": "absent",
        "session_35": "not-served",
        "session_c5": "whole-file-on-write",
        "login_27": "after-erase-0x33",
        "immo_precondition": "absent",
        "session_85_immo": "absent",
        "session_86_immo": "absent",
        "eeprom_from_0x30": "absent",
        "p0602": "no",
        "bench_hang": "unknown",
        "provenance": "bench",
    }


def apply_known_hang(image: str, row: tuple[str, ...]) -> tuple[str, ...]:
    if image != HANG_CHECKSUM_BEFORE_ERASE:
        return row
    items = list(row)
    items[-2] = "checksum-before-erase"
    items[-1] = "both"
    return tuple(items)


def as_row(image: str, family: str, fields: dict[str, str]) -> tuple[str, ...]:
    return (image, family, *(fields[name] for name in HEADER[2:]))


def catalog_rows(corpus: Path) -> list[tuple[str, ...]]:
    rows = []
    for image, family, path in bins(corpus):
        if image.count("-") != 1:
            continue
        data = path.read_bytes()
        flag = p0602(data)
        overlay = first_wake_row() if image == FIRST_WAKE_IMAGE else internal_connect(path.with_name(image + "-018000.bin"))
        if overlay:
            overlay["p0602"] = flag
            rows.append(apply_known_hang(image, as_row(image, family, overlay)))
            continue
        table = chosen_rows(data)
        kind = connect_kind(table)
        upload, c5, lists86 = kernel(data)
        slow = init_columns(kind, {rec[1] for rec in table})
        immo = immo_columns(data)
        fields = dict(zip(HEADER[3:11], (*slow[:2], keys_11(table), *slow[2:])))
        fields.update({
            "connect": kind,
            "kernel_upload": upload,
            "kernel_c5": c5,
            "kernel_lists_86": lists86,
            "session_35": "unknown",
            "session_c5": "unknown",
            "login_27": "unknown",
            "immo_precondition": immo[0],
            "session_85_immo": immo[1],
            "session_86_immo": immo[2],
            "eeprom_from_0x30": immo[3],
            "p0602": flag,
            "bench_hang": "unknown",
            "provenance": "image",
        })
        rows.append(apply_known_hang(image, as_row(image, family, fields)))
    rows.sort()
    return rows


def write_catalog(corpus: Path, output: Path) -> int:
    rows = catalog_rows(corpus)
    lines = ["\t".join(HEADER), *("\t".join(row) for row in rows)]
    output.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return len(rows)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="kwp-shape",
        description="Write a KWP shape catalog for an ECU corpus",
    )
    parser.add_argument("corpus", nargs="?", type=Path, help="directory with corpus.tsv and images/")
    parser.add_argument("-o", "--output", type=Path, required=True, help="catalog TSV to write")
    args = parser.parse_args(argv)
    corpus = open_corpus(args.corpus, "kwp-shape")
    count = write_catalog(corpus, args.output)
    print(f"{count} {args.output}")


if __name__ == "__main__":
    sys.exit(main())
