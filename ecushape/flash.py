"""Hardware class of a flash image: external bus setup at reset.

Two images can cross-flash when flash size, the SYSCON pair, the ADDRSEL
and BUSCON windows, the IDCHIP read, and the CPU all match. The image
identifiers are F27x and C167. F27x is a P6.3 clear or an XPERCON write.
C167 is a P4.7 clear. A baud reload that names one clock is part of that
name, as in C167@24MHz. A different clock does not match. A field left
unknown matches nothing. The boot-block hash is not part of that
comparison.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

from ecushape.corpus import bins, open_corpus

# JNB SYSCON.10 / MOV SYSCON,#a / JMPR / MOV SYSCON,#b. The two immediates
# differ by the ROMEN bit the reset preserves.
_JNB = bytes.fromhex("9a8903a0")
_JMPR = bytes.fromhex("0d02")
_SYS = 0x89
_MOV = bytes((0xE6, _SYS))
_IDCHIP = bytes.fromhex("f2f47cf0")
# CMP, then JMPR. The next instruction is BCLR of the chip-select pin.
# P6.3 is bit address 0xE6.3. P4.7 is bit address 0xE4.7.
_PIN = bytes.fromhex("48402d")
_P6_3 = bytes.fromhex("3ee6")
_P4_7 = bytes.fromhex("7ee4")
# EXTR #1, then MOV to short address 0x12. That address is XPERCON at
# 0xF024 while EXTR has the ESFR page selected. A C167 has no XPERCON.
_XPERCON = bytes.fromhex("d180e612")
# MOV S0BG,#reload, then MOV S0CON,#ctrl. Bit 15 runs the generator.
# Bit 13 is S0BRS. Async baud is fCPU / (16 * (2 + S0BRS) * (reload + 1)).
# 10416.7 baud is 62500/6. 125000 is the fast rate. Both name 20, 24, 32, or 40.
_S0BG = bytes((0xE6, 0x5A))
_S0CON = bytes((0xE6, 0xD8))
_S0R = 0x8000
_S0BRS = 13
# 87C196 McMESS pair, once. 0x8007/0x805F is 16 MHz. 0x8005/0x8047 is 12.
_KX_CLOCK = (
    (bytes.fromhex("07805f80"), 16),
    (bytes.fromhex("05804780"), 12),
)
_WIN = (0x0C, 0x8A, 0x0D, 0x8B, 0x0E, 0x8C, 0x0F, 0x8D)
_SPAN = 0x40
_BTYP = ("8d", "8m", "16d", "16m")
_HOLE = 0xFFFE0
_BOOT = 0x10000

COLUMNS = (
    "image",
    "family",
    "cpu",
    "flash_size",
    "syscon",
    "cscfg",
    "windows",
    "idchip",
    "ident",
    "boot_block",
    "status",
)
_MATCH = ("flash_size", "syscon", "windows", "idchip")


def size_label(n: int) -> str:
    if n and n % 1024 == 0:
        kb = n // 1024
        if kb % 1024 == 0:
            return f"{kb // 1024}MB"
        return f"{kb}KB"
    return f"{n}B"


def _imm(data: bytes, i: int) -> int:
    return data[i] | (data[i + 1] << 8)


def syscon_pairs(data: bytes) -> list[tuple[int, int, int]]:
    """Unique-or-not hits of the reset pair inside the first 64 KB."""
    window = data[:_BOOT]
    hits = []
    start = 0
    while True:
        i = window.find(_JNB, start)
        if i < 0:
            return hits
        start = i + 1
        if i + 14 > len(window):
            continue
        if window[i + 4:i + 6] != _MOV or window[i + 8:i + 10] != _JMPR or window[i + 10:i + 12] != _MOV:
            continue
        a = _imm(window, i + 6)
        b = _imm(window, i + 12)
        if a ^ b != 0x0400:
            continue
        hits.append((i, a, b))


def _packed_windows(data: bytes, at: int) -> tuple[int, ...] | None:
    """ADDRSEL1, BUSCON1, ... ADDRSEL4, BUSCON4 starting at this byte."""
    if at + 32 > len(data):
        return None
    if all(data[at + 4 * n] == 0xE6 and data[at + 4 * n + 1] == _WIN[n] for n in range(8)):
        return tuple(_imm(data, at + 4 * n + 2) for n in range(8))
    return None


def window_immediates(data: bytes, at: int) -> tuple[int, ...] | None:
    """The packed window run in the bytes that follow a SYSCON pair."""
    end = min(len(data), at + _SPAN)
    i = at
    while i + 32 <= end:
        found = _packed_windows(data, i)
        if found is not None:
            return found
        i += 1
    return None


def single_syscon(data: bytes) -> list[tuple[int, int, tuple[int, ...]]]:
    """MOV SYSCON,#imm with the window run packed on the next instruction.

    ME7.1 writes one value and does not test ROMEN. A hit counts only when
    that run starts immediately, and only the first 64 KB is searched.
    """
    window = data[:_BOOT]
    hits = []
    start = 0
    while True:
        i = window.find(_MOV, start)
        if i < 0:
            return hits
        start = i + 1
        if i >= 4 and window[i - 4:i] == _JNB:
            continue
        if i >= 2 and window[i - 2:i] == _JMPR:
            continue
        imms = _packed_windows(window, i + 4)
        if imms is None:
            continue
        hits.append((i, _imm(window, i + 2), imms))


def _window(addrsel: int, buscon: int) -> str:
    bus = f"{buscon:04x}"
    if addrsel == 0:
        return f"off/{bus}"
    start = (addrsel & 0xFFF0) << 8
    size = 1 << ((addrsel & 0xF) + 12)
    width = _BTYP[(buscon >> 6) & 3]
    return f"{start:06x}/{size_label(size)}/{width}/{bus}"


def windows_text(imms: tuple[int, ...]) -> str:
    return ",".join(f"{n + 1}:{_window(imms[2 * n], imms[2 * n + 1])}" for n in range(4))


def boot_block(data: bytes) -> str:
    """Hash of the last 64 KB. The 8 checksum bytes at file 0xFFFE0 are zeroed."""
    n = min(len(data), _BOOT)
    chunk = bytearray(data[len(data) - n:])
    start = _HOLE - (len(data) - n)
    if start < n and start + 8 > 0:
        lo = max(start, 0)
        hi = min(start + 8, n)
        chunk[lo:hi] = b"\x00" * (hi - lo)
    return hashlib.sha256(chunk).hexdigest()


def _even(data: bytes, needle: bytes):
    start = 0
    while True:
        i = data.find(needle, start)
        if i < 0:
            return
        if i % 2 == 0:
            yield i
        start = i + 1


# ME7Sum m38_detect: 128KB or 256KB, ident window holds /1/M3.8 or /1/M5.9.
_KX_LEN = (0x20000, 0x40000)
_KX_ID = 0xBF06
_KX_ID_END = 0xBF7A
_KX_NEEDLE = (b"/1/M3.8", b"/1/M5.9")


def kx_ident(data: bytes) -> bool:
    if len(data) not in _KX_LEN or len(data) < _KX_ID_END:
        return False
    window = data[_KX_ID:_KX_ID_END]
    return any(needle in window for needle in _KX_NEEDLE)


def kx_token(data: bytes) -> str:
    """Hardware field after the ME7Sum version, such as 400201."""
    window = data[_KX_ID:_KX_ID_END]
    for mark in (b"/1/M3.", b"/1/M5."):
        i = window.find(mark)
        if i < 0:
            continue
        rest = window[i + len(mark):]
        cut = rest.find(b"/")
        if cut < 0:
            continue
        rest = rest[cut + 1:]
        cut = rest.find(b"/")
        if cut < 0 or not rest[:cut].isdigit():
            continue
        rest = rest[cut + 1:]
        cut = rest.find(b"/")
        token = rest[:cut]
        if token.isalnum():
            return token.decode()
    return ""


def _sole(found: set[int]) -> int | None:
    return found.pop() if len(found) == 1 else None


def _mhz(reload: int, brs: int) -> int | None:
    step = 16 * (2 + brs) * ((reload & 0x1FFF) + 1)
    for num, den in ((62500, 6), (125000, 1)):
        freq, rest = divmod(num * step, den)
        mhz = freq // 1_000_000
        if rest == 0 and mhz * 1_000_000 == freq and mhz in (20, 24, 32, 40):
            return mhz
    return None


def asc_clock(data: bytes) -> int | None:
    """The one clock every running ASC0 baud pair names."""
    found: set[int] = set()
    for i in _even(data, _S0BG):
        if i + 8 > len(data) or data[i + 4:i + 6] != _S0CON:
            continue
        ctrl = _imm(data, i + 6)
        if (ctrl & _S0R) == 0:
            continue
        mhz = _mhz(_imm(data, i + 2), (ctrl >> _S0BRS) & 1)
        if mhz is not None:
            found.add(mhz)
    return _sole(found)


def kx_clock(data: bytes) -> int | None:
    """16 or 12 MHz when one McMESS baud pair is present."""
    return _sole({mhz for word, mhz in _KX_CLOCK if data.count(word) == 1})


def cpu_from(data: bytes) -> str:
    """F27x is a P6.3 clear or an XPERCON write. C167 is a P4.7 clear.

    No C166 part is recorded. Neither of those, plus the ME7Sum M3.8/M5.9
    ident, is 87C196. The ordering suffix is not read.
    """
    f27x = c167 = False
    for i in _even(data, _PIN):
        if i + 6 > len(data):
            break
        pin = data[i + 4:i + 6]
        f27x |= pin == _P6_3
        c167 |= pin == _P4_7
    f27x = f27x or any(_even(data, _XPERCON))
    if f27x != c167:
        return "F27x" if f27x else "C167"
    if not f27x and kx_ident(data):
        return "87C196"
    return "unknown"


def classify(data: bytes) -> dict[str, str]:
    kind = cpu_from(data)
    if kind == "87C196":
        mhz = kx_clock(data)
    elif kind in ("C167", "F27x"):
        mhz = asc_clock(data)
    else:
        mhz = None
    cpu = f"{kind}@{mhz}MHz" if mhz is not None else kind
    row = {
        "cpu": cpu,
        "flash_size": size_label(len(data)),
        "syscon": "unknown",
        "cscfg": "unknown",
        "windows": "unknown",
        "idchip": "unknown",
        "ident": "unknown",
        "boot_block": boot_block(data),
        "status": "unknown",
    }
    if kind == "87C196":
        token = kx_token(data)
        if token:
            row["ident"] = token
            row["status"] = "ok"
    hits = syscon_pairs(data)
    if len(hits) == 1:
        at, a, _b = hits[0]
        imms = window_immediates(data, at + 14)
        label = f"{a:04X}/{a ^ 0x0400:04X}"
    elif len(hits) == 0:
        singles = single_syscon(data)
        if len(singles) != 1:
            return row
        at, a, imms = singles[0]
        label = f"{a:04X}"
    else:
        return row
    row["syscon"] = label
    row["cscfg"] = "early" if a & 0x0040 else "latched"
    row["idchip"] = "yes" if _IDCHIP in data[at:at + _SPAN] else "no"
    if imms is None:
        return row
    row["windows"] = windows_text(imms)
    row["status"] = "ok"
    return row


def same_class(a: dict[str, str], b: dict[str, str]) -> bool:
    cpu_a = a.get("cpu") or ""
    cpu_b = b.get("cpu") or ""
    if cpu_a.startswith("87C196") or cpu_b.startswith("87C196"):
        token = a.get("ident") or "unknown"
        return (
            cpu_a == cpu_b
            and a.get("flash_size") == b.get("flash_size")
            and token not in ("", "unknown")
            and token == b.get("ident")
        )
    if not all(a[key] != "unknown" and a[key] == b[key] for key in _MATCH):
        return False
    return (cpu_a or "unknown") == (cpu_b or "unknown")


def catalog_rows(corpus: Path) -> list[dict[str, str]]:
    rows = []
    for image, family, path in bins(corpus):
        row = classify(path.read_bytes())
        row["image"] = image
        row["family"] = family
        rows.append(row)
    rows.sort(key=lambda row: row["image"])
    return rows


def write_catalog(corpus: Path, output: Path) -> int:
    rows = catalog_rows(corpus)
    lines = ["\t".join(COLUMNS)]
    lines.extend("\t".join(row[col] for col in COLUMNS) for row in rows)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return len(rows)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="flash-shape",
        description="Write a hardware cross-flash catalog for an ECU corpus",
    )
    parser.add_argument("corpus", nargs="?", type=Path, help="directory with corpus.tsv and images/")
    parser.add_argument("-o", "--output", type=Path, required=True, help="catalog TSV to write")
    args = parser.parse_args(argv)
    corpus = open_corpus(args.corpus, "flash-shape")
    count = write_catalog(corpus, args.output)
    print(f"{count} {args.output}")


if __name__ == "__main__":
    sys.exit(main())
