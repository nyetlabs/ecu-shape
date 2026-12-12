# ecu-shape

Hardware cross-flash classes and KWP connect shapes for a local ECU corpus. This directory is its own git repo. The parent NefMotoOpenSource tree gitignores it. It is not a submodule.

`make catalog` reads a corpus and writes two TSV files under `catalog/`. That directory is gitignored. The corpus is not copied into the checkout.

- `flash-shape` records the external bus setup, the CPU, and a boot-block hash.
- `kwp-shape` records how an image answers a KWP connect attempt. The flasher does not read this catalog.

`web/index.php` reads both files on every request and groups part numbers that can cross-flash.

## Layout

```
ecushape/flash.py     bus setup, CPU, same-class rule
ecushape/kwp.py       connect, kernel, session gates
ecushape/corpus.py    corpus.tsv plus images/**/*.bin
web/index.php         lookup page
vehicles.yaml         engine code for each part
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
- CPU, `F27x`, `C167`, or `87C196`

`unknown` matches nothing on the page. `cscfg` (SYSCON bit 6, early or latched chip select) is shown and is not a separate match field. The boot-block hash is a column only. It is neither required nor sufficient. An `87C196` image matches on flash size and the ident token instead of SYSCON, windows, and IDCHIP.

These are not the brick test: engine code, Bosch hardware number, layout block (`22m`, `24b`, `24C`, `24E`, `24G`, `24H`). A layout `24H` file has already run on a layout `24b` ECU.

The CPU comes from the image, not from the family string. The class is the line that signal can show.

- `CMP` / `JMPR` / `BCLR P6.3` (`48 40 2d` then `3e e6`) is an F27x build. P6.3 is the F27x chip select.
- The same sequence clearing `P4.7` (`7e e4`) is a C167 build.
- `EXTR #1` then `MOV` to short address `0x12` (`d1 80 e6 12`) writes XPERCON and is F27x. A C167 has no XPERCON.
- Both pins, or neither pin and no XPERCON write, leaves the CPU unknown.
- A 128KB or 256KB file whose ident window `0xBF06` through `0xBF7A` contains `/1/M3.8` or `/1/M5.9` is `87C196`. That is the ME7Sum `m38_detect` check. SYSCON, windows, and IDCHIP stay unknown. These images group by flash size and the ident hardware token in that window, such as `400201`. The token grouping is a conjecture. The bench pair inside `400201` is `8D0907557P` and `8D0907558M`.

ME7.1, ME7.2, ME7.4, ME7.5, and ME71 images in this corpus are C167. ME7.1.1 images are F27x. ME7.2 SYSCON (`E704/E304`) keeps those images in their own group. Do not split ME7.1 from ME7.5. Both are C167. ME7.8 is both: `0261206241` and `0261206579` are C167, and `0261208300` is F27x.

SYSCON is taken from the first 64 KB only.

- The pair is `JNB SYSCON.10` (`9a 89 03 a0`), `MOV SYSCON,#a`, `JMPR` (`0d 02`), `MOV SYSCON,#b`, with `a xor b == 0x0400`.
- The single write is one `MOV SYSCON` immediately followed by the eight window moves, and not preceded by that `JNB` or `JMPR`.
- Window order is ADDRSEL1, BUSCON1, ADDRSEL2, BUSCON2, ADDRSEL3, BUSCON3, ADDRSEL4, BUSCON4. A swapped pair stays `windows=unknown` and matches nothing.
- IDCHIP is the byte string `f2 f4 7c f0` inside the 64 bytes that follow the SYSCON hit.

The on-chip ROM is a separate fact. The flash calls it with `CALLS` to segment 0. DC-class startup calls `0x1342`. DH-class C167 startup calls `0x0F62`. The 16-bit additive checksum of that ROM was measured as `6DE5` on the DC processor and `DCA0` on the DH processor. Those values are not stored in the flash file. Inside each current bus class the startup target is the same, so the checksum does not split a group the bus already separated. Do not invent a checksum for a class that has no measurement.

EEPROM and immobilizer compatibility is not a class yet.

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

A lookup leads with the ME version, the CPU (`F27x`, `C167`, or `87C196`), and the flash size of the images that matched. The engine configuration and code are the next line, such as `2.7T APB`. The CPU is the image signal. The family string is not a CPU.

Deploy is a checkout of this repo next to `ecu-corpus`, then `make catalog`. The root `.htaccess` answers the checkout URL and `web/` with `web/index.php` and forbids the rest. `web/.htaccess` is the same lock when the document root is `web/` itself. Apache needs `AllowOverride All` (or at least `FileInfo AuthConfig`) and `mod_rewrite`. Nginx does not read `.htaccess`. Include `nginx.conf` in the server block and replace the `ecu-shape` prefix with the checkout directory name. The PHP user needs to read `catalog/` and `vehicles.yaml` on disk.

The part stem is the base name with a trailing run of 1 to 3 letters removed when those letters follow a digit. `4B0906018DC` is stem `4B0906018`, index `DC`. A name that ends in a digit is its own stem. A lookup matches the image, an image that starts with the query plus `-`, or every index of that stem.

Table columns are only the board classes of the images that matched the query. Another board for that same part is listed under the table. It is not a cross-flash peer, and it does not chain to a third part.

Rows are the stem plus one engine code. `1.8T AWT` is the configuration and the code. Indexes with no code share one blank row for that stem. A `-0xxx` suffix (`0001` through `0999`) stands for that part. Any other suffix is its own calibration and stays visible.

`vehicles.yaml` is the vehicle list. One software version per part. A `-0xxx` row covers the other `-0xxx` versions of that base when they agree. A code is written only when a source names that one code. Two codes for one part, or a source that only names the car, stays blank.

The page reads this file. `ECU_VEHICLES` replaces that path when it is set to a file. me7-logger `make -C publish` downloads this file from `master`.

Images whose names do not contain exactly one hyphen are skipped by the page and by `kwp-shape`. `flash-shape` still lists them.

## Commands

```
make catalog
pytest
```

`pyproject.toml` puts this directory on `sys.path` for pytest. `make catalog` rewrites both TSV files. The page does not re-read the binaries.
