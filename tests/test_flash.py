from ecushape.flash import catalog_rows, classify, same_class

_WIN = (0x0C, 0x8A, 0x0D, 0x8B, 0x0E, 0x8C, 0x0F, 0x8D)
DC_WIN = (0x3801, 0x040D, 0x1007, 0x04AD, 0, 0, 0, 0)
DH_WIN = (0x3801, 0x050C, 0x1007, 0x058C, 0, 0x0100, 0, 0x0100)
DC_WINDOWS = "1:380000/8KB/8d/040d,2:100000/512KB/16d/04ad,3:off/0000,4:off/0000"


def mov(reg: int, imm: int) -> bytes:
    return bytes((0xE6, reg, imm & 0xFF, imm >> 8))


def pair(a: int, b: int) -> bytes:
    return bytes.fromhex("9a8903a0") + mov(0x89, a) + bytes.fromhex("0d02") + mov(0x89, b)


def window_run(values: tuple[int, ...]) -> bytes:
    return b"".join(mov(reg, imm) for reg, imm in zip(_WIN, values))


def image(body: bytes, size: int = 0x100000, hole: bytes = b"\x11" * 8) -> bytes:
    data = bytearray(b"\xff" * size)
    data[0x100:0x100 + len(body)] = body
    if size > 0xFFFE8:
        data[0xFFFE0:0xFFFE8] = hole
    return bytes(data)


def dc_body() -> bytes:
    return pair(0xE604, 0xE204) + window_run(DC_WIN)


def dh_body() -> bytes:
    return pair(0xE644, 0xE244) + bytes.fromhex("f2f47cf0") + window_run(DH_WIN)


def write_corpus(tmp_path, files: dict[str, bytes]):
    images = tmp_path / "images" / "part"
    images.mkdir(parents=True)
    lines = ["name\tsha256\tsize\tfamily"]
    for name, blob in files.items():
        (images / f"{name}.bin").write_bytes(blob)
        lines.append(f"{name}\t\t\tME7.5")
    (tmp_path / "corpus.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_dc_matches_cm_not_dh(tmp_path):
    write_corpus(tmp_path, {
        "DC-0001": image(dc_body()),
        "CM-0008": image(dc_body(), hole=b"\x22" * 8),
        "DH-0004": image(dh_body()),
    })
    rows = {row["image"]: row for row in catalog_rows(tmp_path)}
    assert rows["DC-0001"]["syscon"] == "E604/E204"
    assert rows["DC-0001"]["cscfg"] == "latched"
    assert rows["DC-0001"]["windows"] == DC_WINDOWS
    assert rows["DC-0001"]["idchip"] == "no"
    assert rows["DC-0001"]["status"] == "ok"
    assert rows["DH-0004"]["cscfg"] == "early"
    assert rows["DH-0004"]["idchip"] == "yes"
    assert rows["DC-0001"]["boot_block"] == rows["CM-0008"]["boot_block"]
    assert same_class(rows["DC-0001"], rows["CM-0008"])
    assert not same_class(rows["DC-0001"], rows["DH-0004"])


def test_boot_block_is_not_the_match(tmp_path):
    changed = bytearray(image(dc_body()))
    changed[0xF1000] = 0x5A
    write_corpus(tmp_path, {"DC-0001": image(dc_body()), "DC-boot": bytes(changed)})
    rows = {row["image"]: row for row in catalog_rows(tmp_path)}
    assert rows["DC-0001"]["boot_block"] != rows["DC-boot"]["boot_block"]
    assert same_class(rows["DC-0001"], rows["DC-boot"])


S4_WIN = (0x3803, 0x040D, 0x1007, 0x04AE, 0, 0, 0, 0)
S4_WINDOWS = "1:380000/32KB/8d/040d,2:100000/512KB/16d/04ae,3:off/0000,4:off/0000"


def test_unconditional_syscon_is_its_own_class():
    body = mov(0x89, 0xE604) + window_run(S4_WIN)
    s4 = classify(image(body))
    other = classify(image(body, hole=b"\x22" * 8))
    early = classify(image(mov(0x89, 0xE644) + window_run(S4_WIN)))
    half = classify(image(body, size=0x80000))
    twice = classify(image(body + b"\xff" * 8 + body))
    assert s4["syscon"] == "E604"
    assert s4["cscfg"] == "latched"
    assert s4["windows"] == S4_WINDOWS
    assert s4["idchip"] == "no"
    assert s4["status"] == "ok"
    assert same_class(s4, other)
    assert not same_class(s4, early)
    assert not same_class(s4, classify(image(dc_body())))
    assert half["flash_size"] == "512KB"
    assert not same_class(s4, half)
    assert twice["status"] == "unknown"
    assert not same_class(twice, s4)


def test_f27x_does_not_match_c167():
    # CMP / JMPR / BCLR P4.7, and the same with BCLR P6.3.
    c167 = classify(image(dh_body() + bytes.fromhex("48402d047ee4")))
    other = classify(image(dh_body() + bytes.fromhex("48402d107ee4")))
    f27x = classify(image(dh_body() + bytes.fromhex("48402d043ee6")))
    assert c167["cpu"] == "C167"
    assert f27x["cpu"] == "F27x"
    assert same_class(c167, other)
    assert not same_class(c167, f27x)
    assert not same_class(other, f27x)


def kx_image(token: str, size: int = 0x40000) -> bytes:
    data = bytearray(b"\xff" * size)
    text = f"/1/M5.92/05/{token}/".encode()
    data[0xBF06:0xBF06 + len(text)] = text
    return bytes(data)


def test_kx_token_is_the_class():
    one = classify(kx_image("400201"))
    same = classify(kx_image("400201"))
    other = classify(kx_image("4220A9"))
    small = classify(kx_image("400201", 0x20000))
    assert one["cpu"] == "87C196"
    assert one["ident"] == "400201"
    assert one["status"] == "ok"
    assert one["syscon"] == "unknown"
    assert same_class(one, same)
    assert not same_class(one, other)
    assert not same_class(one, small)
    assert small["flash_size"] == "128KB"


def test_kx_ident_is_not_a_class():
    data = bytearray(b"\xff" * 0x40000)
    data[0xBF06:0xBF0E] = b"/1/M5.92"
    row = classify(bytes(data))
    assert row["cpu"] == "87C196"
    assert row["status"] == "unknown"
    assert row["syscon"] == "unknown"
    assert not same_class(row, row)
    c167 = classify(image(dh_body() + bytes.fromhex("48402d047ee4")))
    assert c167["cpu"] == "C167"
    assert classify(b"\xff" * 0x40000)["cpu"] == "unknown"
    big = bytearray(b"\xff" * 0x100000)
    big[0xBF06:0xBF0E] = b"/1/M5.92"
    assert classify(bytes(big))["cpu"] == "unknown"


def baud(reload: int, ctrl: int = 0x805C) -> bytes:
    return bytes((0xE6, 0x5A, reload & 0xFF, reload >> 8, 0xE6, 0xD8, ctrl & 0xFF, ctrl >> 8))


def test_clock_is_part_of_the_cpu():
    # Different clocks do not cross-flash. 0x47 is 10416.7 at 24 MHz.
    # 0x05 is 125000. 0x3B and 0x04 are the 20 MHz pair.
    pin = bytes.fromhex("48402d047ee4")
    fast = classify(image(dh_body() + pin + baud(0x47) + baud(0x05)))
    slow = classify(image(dh_body() + pin + baud(0x3B) + baud(0x04)))
    assert fast["cpu"] == "C167@24MHz"
    assert slow["cpu"] == "C167@20MHz"
    assert not same_class(fast, slow)
    f27x = classify(image(dh_body() + bytes.fromhex("48402d043ee6") + baud(0x77) + baud(0x09)))
    assert f27x["cpu"] == "F27x@40MHz"
    bare = classify(image(dh_body() + pin + baud(0x47, 0x005C)))
    assert bare["cpu"] == "C167"
    both = classify(image(dh_body() + pin + baud(0x47) + baud(0x3B)))
    assert both["cpu"] == "C167"


def test_kx_clock_is_part_of_the_cpu():
    fast = bytearray(kx_image("400201"))
    fast[0x100:0x104] = bytes.fromhex("07805f80")
    slow = bytearray(kx_image("400600", 0x20000))
    slow[0x100:0x104] = bytes.fromhex("05804780")
    one = classify(bytes(fast))
    other = classify(bytes(slow))
    assert one["cpu"] == "87C196@16MHz"
    assert other["cpu"] == "87C196@12MHz"
    assert not same_class(one, other)


def test_xpercon_write_is_f27x():
    row = classify(image(dh_body() + bytes.fromhex("d180e612030c")))
    assert row["cpu"] == "F27x"


def test_bad_xor_and_double_hit_match_nothing():
    bad = classify(image(pair(0xE604, 0xE200) + window_run(DC_WIN)))
    twice = classify(image(dc_body() + b"\xff" * 16 + dc_body()))
    other = classify(image(dc_body()))
    assert bad["status"] == "unknown"
    assert twice["status"] == "unknown"
    assert not same_class(bad, bad)
    assert not same_class(twice, twice)
    assert not same_class(bad, other)
    assert not same_class(twice, other)
