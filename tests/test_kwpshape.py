import os
from pathlib import Path

import pytest

from ecushape.corpus import bins, default_corpus
from ecushape.kwp import FIRST_WAKE_IMAGE, HEADER, catalog_rows, chosen_rows, connect, immo_columns, init_columns, keys_11, p0602


def example_corpus() -> Path | None:
    env = os.environ.get("ECU_EXAMPLE")
    if env:
        path = Path(env)
        return path if (path / "corpus.tsv").is_file() else None
    for parent in Path(__file__).resolve().parents:
        cand = parent / "ghidra-me7-analyzer" / "example-corpus"
        if (cand / "corpus.tsv").is_file():
            return cand
    return None

# family, connect, session 0x85, session 0x86, bench hang, provenance
EXAMPLE_SHAPES = {
    "06A906032NL-0003": ("ME7.5", "handoff", "ignores", "ignores", "unknown", "image"),
    "4B0906018DQ-0060": ("ME7.5", "direct", "ignores", "ignores", "unknown", "image"),
    "022906032CT-0003": ("ME7.1", "handoff", "ignores", "ignores", "unknown", "image"),
    "4Z7907551S-0020": ("ME7.1.1", "handoff", "ignores", "ignores", "unknown", "image"),
    "022906032EG-5626": ("ME7.1.1", "direct", "ignores", "ignores", "checksum-before-erase", "both"),
    "07K906032AA-8837": ("ME7.1.1", "internal", "unknown", "unknown", "unknown", "on-chip"),
    "07K906032B-7615": ("ME7.1.1", "direct", "unknown", "unknown", "unknown", "image"),
    "4B0907551D-0002": ("ME71", "handoff", "ignores", "ignores", "unknown", "image"),
    "8D0907558E-D03": ("M3.82", "none", "unknown", "unknown", "unknown", "image"),
    "8D0907558M-D01": ("M5.92", "first-wake", "absent", "absent", "unknown", "bench"),
}

# One result per corpus image. Family is not the class.
P0602_YES = frozenset({
    "006410010A0-0000",
    "06A906032NL-0003",
    "06A906032SK-0030",
    "06A906032SL-0030",
    "07K906032B-7615",
    "4B0906018DQ-0010",
    "4B0906018DQ-0060",
    "4E0910559E-0040",
    "4Z7907551AA-0010",
    "4Z7907551S-0020",
    "4Z7907551T-0010",
    "8E0909518AK-0003",
    "8E0909518AK-0004",
    "8E0909518AQ-0010",
    "8E0909518AS-0003",
    "8E0909518BA-0001",
    "8E0910560G-0010",
    "8N0906018CJ-0001",
})

_P0602_PREFIX = bytes.fromhex("db0028028400")
_P0602_R4 = bytes.fromhex("e6f4f0a5") + bytes.fromhex("e6f40f5a")
_P0602_R12 = bytes.fromhex("e6fcf0a5") + bytes.fromhex("e6fc0f5a")


def corpus_dir() -> Path | None:
    env = os.environ.get("ECU_CORPUS")
    path = Path(env) if env else default_corpus()
    if (path / "corpus.tsv").is_file() and (path / "images").is_dir():
        return path
    return None


def corpus_images(corpus: Path) -> list[str]:
    names = []
    for line in (corpus / "corpus.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        name = line.split("\t", 1)[0]
        if name:
            names.append(name)
    return names


def record(addr: int, keys: str, flag: int = 0, size: int = 0x1E) -> bytes:
    rec = bytearray(size)
    rec[0] = addr
    rec[1] = 0x55
    rec[2:4] = bytes.fromhex(keys)
    rec[4] = (~rec[3]) & 0xFF
    rec[5] = flag
    rec[6] = (~addr) & 0xFF
    if size == 0x1E:
        rec[0x1C] = 0x80
    return bytes(rec)


def test_connect_handoff_and_direct():
    handoff = record(0x11, "ef8f") + record(0x01, "018a", flag=1)
    assert connect(handoff) == "handoff"
    assert connect(record(0x01, "ef8f")) == "direct"
    assert connect(b"\x00" * 64) == "none"


def test_connect_short_table():
    table = record(0x11, "df8f", size=0x14) + record(0x33, "0808", size=0x14)
    assert connect(table) == "other"
    assert keys_11(chosen_rows(table)) == "df8f"
    assert init_columns("other", {0x11, 0x33})[1] == "first-wake"
    assert init_columns("other", {0x01, 0x11}) == ("unknown",) * 7


def test_me72_short_table_in_corpus():
    corpus = corpus_dir()
    if corpus is None:
        pytest.skip("ecu corpus is not checked out")
    found = 0
    for image, _family, path in bins(corpus):
        if not image.startswith("0261204790-"):
            continue
        found += 1
        data = path.read_bytes()
        rows = chosen_rows(data)
        assert connect(data) == "other", image
        assert keys_11(rows) == "df8f", image
        assert init_columns("other", {rec[1] for rec in rows})[1] == "first-wake", image
    assert found == 7
    catalog = {row[0]: row for row in catalog_rows(corpus)}
    keys_at = HEADER.index("keys_11")
    connect_at = HEADER.index("connect")
    for image, row in catalog.items():
        if image.startswith("0261204790-"):
            assert row[connect_at] == "other" and row[keys_at] == "df8f", image
        elif image.startswith(("0261206241-", "0261206579-", "0261208300-")):
            assert row[connect_at] == "other" and row[keys_at] == "ef8f", image


def test_immo_columns_unknown_without_dispatcher():
    assert immo_columns(b"\x00" * 64) == ("unknown", "unknown", "unknown", "unknown")


def test_p0602_r4_store():
    assert p0602(_P0602_PREFIX + b"\x00" * 8 + _P0602_R4) == "yes"


def test_p0602_r12_store():
    assert p0602(_P0602_PREFIX + b"\x00" * 8 + _P0602_R12) == "yes"


def test_p0602_prefix_without_stores():
    assert p0602(_P0602_PREFIX + b"\x00" * 32) == "no"


def test_p0602_stores_without_prefix():
    assert p0602(_P0602_R4 + _P0602_R12) == "no"


def test_p0602_each_corpus_image():
    corpus = corpus_dir()
    if corpus is None:
        pytest.skip("ecu corpus is not checked out")
    rows = {row[0]: row for row in catalog_rows(corpus)}
    names = corpus_images(corpus)
    missing = sorted(P0602_YES - set(names))
    assert missing == []
    flag_at = HEADER.index("p0602")
    for name in names:
        assert name in rows, name
        want = "yes" if name in P0602_YES else "no"
        assert rows[name][flag_at] == want, name


def test_m592_family_is_not_the_bench_overlay(tmp_path):
    images = tmp_path / "images" / "06A906018"
    images.mkdir(parents=True)
    (images / "06A906018EF-V04.bin").write_bytes(b"\xff" * 64)
    (tmp_path / "corpus.tsv").write_text(
        "name\tsha\tsize\tfamily\n06A906018EF-V04\t\t\tM5.92\n",
        encoding="utf-8",
    )
    rows = catalog_rows(tmp_path)
    assert len(rows) == 1
    assert rows[0][0] == "06A906018EF-V04"
    assert rows[0][1] == "M5.92"
    assert rows[0][2] == "none"
    assert rows[0][-1] == "image"
    assert FIRST_WAKE_IMAGE == "8D0907558M-D01"


def test_example_corpus():
    example = example_corpus()
    if example is None:
        pytest.skip("example corpus is not checked out")
    rows = catalog_rows(example)
    assert [row[0] for row in rows] == sorted(EXAMPLE_SHAPES)
    for row in rows:
        got = (row[1], row[2], row[HEADER.index("session_85_immo")], row[HEADER.index("session_86_immo")], row[HEADER.index("bench_hang")], row[HEADER.index("provenance")])
        assert got == EXAMPLE_SHAPES[row[0]]
