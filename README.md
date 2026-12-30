# ecu-shape

Hardware cross-flash classes and KWP connect shapes for a local ECU corpus. This directory is its own git repo. The parent NefMotoOpenSource tree gitignores it. It is not a submodule.

`make catalog` reads a corpus and writes two TSV files under `catalog/`. That directory is gitignored. The corpus is not copied into the checkout.

- `flash-shape` records the external bus setup, the CPU, and a boot-block hash.
- `kwp-shape` records how an image answers a KWP connect attempt, and whether that image stores `P0602` / `P1681`. The flasher does not read this catalog.

`web/index.php` reads both files on every request and groups part numbers that can cross-flash.

## Layout

```
ecushape/flash.py     bus setup, CPU, same-class rule
ecushape/kwp.py       connect, kernel, session gates
ecushape/corpus.py    corpus.tsv plus images/**/*.bin
web/index.php         lookup page
vehicles.yaml         engine code and year for each part
catalog/              generated dataset, gitignored
Makefile              make catalog
tests/                pytest
```

The corpus is the sibling directory `../ecu-corpus`, with `corpus.tsv` and `images/`. Set `ECU_CORPUS` to use a different directory. The corpus stays outside this repo.

## Cross-flash rule

Two images can share a column when all of these are known and equal:

- flash size
- SYSCON immediate (the ROMEN pair, or the single write)
- ADDRSEL/BUSCON windows
- IDCHIP read, yes or no
- CPU, `F27x`, `C167`, or `87C196`, with the clock when the baud reload names one, as in `C167@24MHz`

`unknown` matches nothing on the page. `cscfg` (SYSCON bit 6, early or latched chip select) is shown and is not a separate match field. The boot-block hash is a column only. It is neither required nor sufficient. An `87C196` image matches on flash size and the ident token instead of SYSCON, windows, and IDCHIP.

These are not the brick test: engine code, Bosch hardware number, layout block (`22m`, `24b`, `24C`, `24E`, `24G`, `24H`). A layout `24H` file has already run on a layout `24b` ECU.

The CPU comes from the image, not from the family string. The class is the line that signal can show.

- `CMP` / `JMPR` / `BCLR P6.3` (`48 40 2d` then `3e e6`) is an F27x build. P6.3 is the F27x chip select.
- The same sequence clearing `P4.7` (`7e e4`) is a C167 build.
- `EXTR #1` then `MOV` to short address `0x12` (`d1 80 e6 12`) writes XPERCON and is F27x. A C167 has no XPERCON.
- Both pins, or neither pin and no XPERCON write, leaves the CPU unknown.
- A 128KB or 256KB file whose ident window `0xBF06` through `0xBF7A` contains `/1/M3.8` or `/1/M5.9` is `87C196`. That is the ME7Sum `m38_detect` check. SYSCON, windows, and IDCHIP stay unknown. These images group by flash size and the ident hardware token in that window, such as `400201`. The token grouping is a conjecture. The bench pair inside `400201` is `8D0907557P` and `8D0907558M`.

The clock is part of the CPU name when one rate is named, as in `C167@24MHz`, `F27x@40MHz`, or `87C196@16MHz`. A different clock does not share a column. `C167@20MHz` does not match `C167@24MHz`. The image was built for that clock. No bench swap across clocks is recorded. Two clocks in one image, or none, leave the name bare. A bare name does not match a clocked one.

C167 and F27x take the clock from ASC0. The pair is `MOV S0BG,#reload` (`e6 5a`) and, as the next instruction, `MOV S0CON,#ctrl` (`e6 d8`) with bit 15 set. Bit 13 is S0BRS. The baud is `fCPU / (16 * (2 + S0BRS) * (reload + 1))`. The two rates are 10416.7 and 125000. The clocks those rates name are 20, 24, 32, and 40 MHz, and both rates have to name the same one. A word with bit 15 clear is not a running generator.

`87C196` takes the clock from the McMESS baud pair, present once. `07 80 5f 80` is 16 MHz. `05 80 47 80` is 12 MHz. The crystal is `f / (16 * (reload + 1))`, and the high bit of each word is not part of the reload. `8D0907558M-D01` is `87C196@16MHz`, token `400201`, 256KB (`07 80 5f 80` once). `8D0907558E-D03` is `87C196@12MHz`, token `400600`, 128KB (`05 80 47 80` once). They do not share a column. The third checksum hole ends at `0x1F00` plus the `ADD` immediate. `#0x120` runs through `0x201F`. `#0x100` stops at `0x2000` (`037906018H-V04`). That length is not a match field.

ME7.1, ME7.2, ME7.4, ME7.5, and ME71 images in this corpus are C167. ME7.1.1 images are F27x. `4Z7907551S-0020` is `F27x@32MHz`: `BCLR P6.3` seven times, and no `BCLR P4.7`. `022906032EG-5626` is F27x at 32 MHz, `07K906032B-7615` at 40 MHz, and `07K906032AA-8837` names no single clock. ME7.2 SYSCON (`E704/E304`) keeps those images in their own group. Do not split ME7.1 from ME7.5. Both are C167. ME7.8 is both: `0261206241` and `0261206579` are C167, and `0261208300` is F27x.

SYSCON is taken from the first 64 KB only.

- The pair is `JNB SYSCON.10` (`9a 89 03 a0`), `MOV SYSCON,#a`, `JMPR` (`0d 02`), `MOV SYSCON,#b`, with `a xor b == 0x0400`.
- The single write is one `MOV SYSCON` immediately followed by the eight window moves, and not preceded by that `JNB` or `JMPR`.
- Window order is ADDRSEL1, BUSCON1, ADDRSEL2, BUSCON2, ADDRSEL3, BUSCON3, ADDRSEL4, BUSCON4. A swapped pair stays `windows=unknown` and matches nothing.
- IDCHIP is the byte string `f2 f4 7c f0` inside the 64 bytes that follow the SYSCON hit.

The on-chip ROM is a separate fact. The flash calls it with `CALLS` to segment 0. DC-class startup calls `0x1342`. DH-class C167 startup calls `0x0F62`. The 16-bit additive checksum of that ROM was measured as `6DE5` on the DC processor and `DCA0` on the DH processor. Those values are not stored in the flash file. Inside each current bus class the startup target is the same, so the checksum does not split a group the bus already separated. Do not invent a checksum for a class that has no measurement.

The 5-baud table for the external-EPROM 07K images is the on-chip file at CPU `0x18000`. The 32 KB file at `0x000000` has no row. The measured row is slow address `0x01`, keys `EF` `8F`, and that file has no `0x11` row. The dumps are `07K906032AA-8837`, `07K906032AA-9792`, `07K906032BQ-1864`, and `07K906032CM-4585`. `kwp-shape` reads the `0x18000` file when it is beside the image and records connect `internal`. The on-chip image compares `0x81`, `0x85`, and `0x86` on RL4, and the `0x86` branch displacement is `0x18`. The catalog's `0x86` list looks for the RL5 chain, so that column stays `no`. Kernel upload and kernel `0xC5` stay `compare`. The erase and upload byte strings are absent from that file. `07K906032B-7615` has the same `0x01` row in the external image, so connect is `direct`, and a second row at `0x33` uses keys `E9` `8F`. The classifier does not record the `0x33` row. `07K906032BM-0711` has no 5-baud row in the external file and no on-chip dump, so connect stays `none`.

The seven `0261204790` images use a 20-byte 5-baud row. The row is slow address `0x11`, keys `DF` `8F`, then a `0x33` row. There is no `0x01` row. The 30-byte segment word is not in that record, so the scanner accepts the row when the next header starts `0x14` bytes later. Connect is `other`, `keys_11` is `df8f`, and slow `0x11` is `first-wake`. The dumps are `61103602`, `64503414`, `67303612`, `67303621`, `67303625`, `74003603`, and `91003718`. An `other` image whose accepted table has `0x11` and no `0x01` records the same slow `0x11` value. That set also includes the ME7.8 images and `0261208376-299BFK41`. Those other images keep `keys_11` `ef8f`. `me7-logger` writes `SLOW-0x11` for the `df8f` table.

EEPROM and immobilizer compatibility is not a class yet.

`p0602` is per image. Family does not select it. The column is `yes` when the flash file has the programming-flag fault test: prefix `DB 00 28 02 84 00`, then both stores `0xA5F0` and `0x5A0F` within 64 bytes. Most of those images use the R4 form. `07K906032B-7615` uses the R12 form. A `no` means this store was not found. The scan cannot see whether a live ECU currently has the EEPROM flag set. Software with this path stores `P0602` (customer) / `P1681` (CARB) after a key cycle when that flag is set. An unfinished KWP read or write can leave the flag set. `p0602` is not a cross-flash match field.

## CPUs

The class is not the ordering code. These are the exact parts named so far.

- AN87C196KR and AN87C196KK are `87C196` parts seen in the field. The M5.9.2 bench suffix is not recorded. NefMoto topic 1168 names `06A906018CG` as AN87C196KR. Which boards are KK is not recorded. M3.82 and M3.83 are the same family.
- C167CS is recorded as C167. IDCHIP high byte `0x0C` is that id. The compare is in the shared reset init, in ME7.5 and ME7.1.1 images.
- No C166 part is recorded. No F27x ordering code is recorded.

## Lookup page

```
php -S 127.0.0.1:8765 -t web
```

Open `http://127.0.0.1:8765/?pn=4B0906018DH` or `?pn=4B0906018`. The server reads `catalog/` on each request. Run `make catalog` again after a classifier change.

A lookup leads with the ME version, the CPU (`F27x@40MHz`, `C167@24MHz`, or `87C196@16MHz`, bare when the clock is not named), and the flash size of the images that matched. The engine configuration and code are the next line, such as `2.7T APB`. The CPU is the image signal. The family string is not a CPU.

The shape block names upload (0x35), programming (0x85), development (0x86), and checksum (0xC5), and shows which tool sends each step. When a matched image is `p0602` `yes`, the page prints a bold caution naming that software, and the shape fact is bold. A stem lookup that mixes `yes` and `no` names only the `yes` images.

Deploy is a checkout of this repo next to `ecu-corpus`, then `make catalog`. The root `.htaccess` answers the checkout URL and `web/` with `web/index.php` and forbids the rest. `web/.htaccess` is the same lock when the document root is `web/` itself. Apache needs `AllowOverride All` (or at least `FileInfo AuthConfig`) and `mod_rewrite`. Nginx does not read `.htaccess`. Include `nginx.conf` in the server block and replace the `ecu-shape` prefix with the checkout directory name. The PHP user needs to read `catalog/` and `vehicles.yaml` on disk.

The part stem is the base name with a trailing run of 1 to 3 letters removed when those letters follow a digit. `4B0906018DC` is stem `4B0906018`, index `DC`. A name that ends in a digit is its own stem. A lookup matches the image, an image that starts with the query plus `-`, or every index of that stem.

Table columns are only the board classes of the images that matched the query. Another board for that same part is listed under the table. It is not a cross-flash peer, and it does not chain to a third part.

Rows are the stem plus one engine code. `1.8T AWT` is the configuration and the code. Indexes with no code share one blank row for that stem. A `-0xxx` suffix (`0001` through `0999`) stands for that part. Any other suffix is its own calibration and stays visible.

`vehicles.yaml` is the vehicle list. One software version per part. A `-0xxx` row covers the other `-0xxx` versions of that base when they agree. A code or a year is written only when a source names it. When a part lists more than one code, one code is written: the one that looks most common, or the one already used by other rows. A source that only names the car leaves the code blank. Vehicle is the main model.

The page reads this file. `ECU_VEHICLES` replaces that path when it is set to a file. me7-logger `make -C publish` downloads this file from `master`.

Images whose names do not contain exactly one hyphen are skipped by the page and by `kwp-shape`. `flash-shape` still lists them.

## Commands

```
make catalog
pytest
```

`pyproject.toml` puts this directory on `sys.path` for pytest. `make catalog` rewrites both TSV files. The page does not re-read the binaries.
