# Agent notes

Read `README.md`. The running behavior is the committed modules. `make catalog` is how a checkout gets its dataset.

## Deploy

The checkout is the site. `web/index.php` is the only URL. It reads `catalog/flash-shape-catalog.tsv` and `catalog/kwp-shape-catalog.tsv` on each request, and `vehicles.yaml` from disk.

`catalog/` is not in git. On the machine that has the corpus:

```
make catalog
```

The corpus is `../ecu-corpus` beside this checkout, with `corpus.tsv` and `images/`. Set `ECU_CORPUS` to point somewhere else. The corpus is not copied into the checkout. After `classify()` or the KWP scanner changes, run `make catalog` again. The page does not re-read the binaries.

`.htaccess` and `nginx.conf` keep every path except `web/index.php` off the URL. Do not widen them to serve `catalog/`, `vehicles.yaml`, or the Python tree. PHP still needs to read `catalog/` and `vehicles.yaml`.

## Cross-flash

`ecushape/flash.py` is the match. A C167 or F27x column requires flash size, SYSCON, ADDRSEL/BUSCON windows, IDCHIP, and CPU, each known and equal. An `87C196` column requires flash size and the ident token. `cscfg` and `boot_block` are shown and are not match fields. Engine code, Bosch hardware number, and layout id are not match fields.

CPU comes from the image. The identifiers are F27x and C167. `BCLR P6.3` after `CMP` / `JMPR`, or an XPERCON write (`d1 80 e6 12`), is F27x. The same prefix then `BCLR P4.7` is C167. Both of those signals leave the CPU unknown. Neither of them, plus the ME7Sum ident window (`0xBF06` through `0xBF7A` holding `/1/M3.8` or `/1/M5.9` in a 128KB or 256KB file), is `87C196`. The ordering suffix is not read. That ident leaves SYSCON, windows, and IDCHIP unknown. The cross-flash class for these images is flash size plus the ident hardware token, such as `400201`. That grouping is a conjecture. Do not map the family string onto the CPU.

The clock is part of the CPU name when one rate is named: `C167@24MHz`, `F27x@40MHz`, `87C196@16MHz`. A different clock does not share a column. The image was built for that clock. No bench swap across clocks is recorded. Two clocks, or none, leave the name bare, and a bare name does not match a clocked one. C167 and F27x read the ASC0 pair `MOV S0BG,#reload` (`e6 5a`) then `MOV S0CON,#ctrl` (`e6 d8`) with bit 15 set. Bit 13 is S0BRS. Baud is `fCPU / (16 * (2 + S0BRS) * (reload + 1))`. The rates are 10416.7 and 125000, and both have to name the same clock among 20, 24, 32, and 40 MHz. `87C196` reads the McMESS pair once: `07 80 5f 80` is 16 MHz, `05 80 47 80` is 12 MHz. `8D0907558M-D01` is `87C196@16MHz`, token `400201`, 256KB. `8D0907558E-D03` is `87C196@12MHz`, token `400600`, 128KB. They do not share a column. ME7.1.1 images in the example corpus are F27x. `4Z7907551S-0020` is `F27x@32MHz` (`BCLR P6.3` seven times, no `BCLR P4.7`). `022906032EG-5626` is F27x at 32 MHz, `07K906032B-7615` at 40 MHz, and `07K906032AA-8837` names no single clock.

Specific parts are not classes. AN87C196KR and AN87C196KK are `87C196` parts seen in the field. The M5.9.2 bench suffix is not recorded. NefMoto topic 1168 names `06A906018CG` as AN87C196KR. Which boards are KK is not recorded. M3.8 is the same family. C167CS is recorded as C167. IDCHIP high byte `0x0C` is that id, in the shared reset init. No C166 part is recorded. No F27x ordering code is recorded.

The ME7Sum map in `csum/m38.c` was compared across the fifteen images that match that ident. Fourteen are 256KB. `8D0907558E-D03` is the 128KB file, and its ident says `/1/M3.82`. `06A906018CG-D02` is 256KB and its ident says `/1/M3.83`, so the length and the version letters disagree. The byte sum at `0xBF00` matches on all fifteen. The holes at `0x400` and `0x1B00`, and the 16KB windows from `0xC000`, follow the length. The third checksum hole ends at `0x1F00` plus the `ADD` immediate. `#0x120` runs through `0x201F` on fourteen files. `#0x100` stops at `0x2000` on `037906018H-V04`, inside the same `4220AH` ident group as `037906018D` and `037906018E`. That length is not a match field. The ident hardware field differs (`400201`, `400303`, `400600`, `4220A9`, `4220AH`, `4220KB`). `8D0907558M` shares `400201` with `8D0907557P` and `8D0907559`. The bench pair is `8D0907557P` flashed onto `8D0907558M`. Both are in the corpus. `8D0907559` is in that token and has no bench capture. The other tokens are `4220AH`, `4220A9`, `4220KB`, `400303`, and `400600`. The page groups each token with its flash size. The only measured KWP row is the `8D0907558M-D01` bench overlay.

NefMoto topic 13320 and an Audizine swap treat `8D0907557P` and `8D0907558M` as cross-flashable, which is the bench pair already in this note. `8D0907559-D03` is the same `400201` token and Bosch `0261204963`, in the `0261204` family with those two. `8D0907559C` is Bosch `0261206315` and is not this file. NefMoto topic 8340 says a `06A906018CG` file on an `8D0907557P` starts and the immobilizer then stops it, and that the `557P` board has no CAN controller. Topic 21549 says a `8D0907558E` file padded to 256KB stopped answering on an AGU M3.8.3, and that a `8D0907558M` file then ran on that same ECU. The other tokens (`4220AH`, `4220A9`, `4220KB`) have no bench cross-flash. `4220KB` is two Golf AEG calibrations, LEV and Tier 1. `4220A9` pairs two APK files with a 2.0 file that has no named code.

`same_class()` treats two missing CPU values as equal when the four bus fields match, so the bus tests can use synthetic images with no chip-select pin. A known CPU matches only that CPU. The page does not build a column for an unknown CPU.

SYSCON is read from the first 64 KB. The pair is `JNB SYSCON.10` and two immediates that differ by `0x0400`. The single write is one `MOV SYSCON` with the eight window moves packed on the next instruction, and that `MOV` is not the one inside the pair. Window order is ADDRSEL then BUSCON. A swapped image stays unknown. IDCHIP is `f2 f4 7c f0` within 64 bytes after the hit.

## Page

A lookup leads with ME version, CPU (`F27x@40MHz`, `C167@24MHz`, or `87C196@16MHz`, bare when the clock is not named), and flash size for the images that matched. The next line is the engine configuration and code. The family string is not a CPU. When a matched image is `p0602` `yes`, the page prints a bold caution naming that software, and the shape fact is bold. A mixed stem names only the `yes` images.

The shape block names upload (0x35), programming (0x85), development (0x86), and checksum (0xC5), and shows which tool sends each step.

The stem strips 1 to 3 trailing letters after a digit. Columns are the classes of the images that matched the query. Another board for that part is listed under the table and is not a peer. One engine code is one row. Indexes with no code share one blank row for that stem, shown as indexes.

A version matching `^0\d{3}$` stands for that part. Any other suffix is its own calibration. Agreed engine and code copy from known `0xxx` versions of the same base onto other `0xxx` versions that have no row. Disagreement copies nothing.

`vehicles.yaml` states when a code may be recorded. The page reads this file.

## KWP

`ecushape/kwp.py` states which session columns stay unknown and which two images are bench overlays. Do not add an overlay image without a capture. The family string does not select an overlay.

`p0602` is per image. Family does not select it. Scan the external flash file, including first-wake and on-chip overlay rows. The column is `yes` when prefix `DB 00 28 02 84 00` is followed within 64 bytes by both stores `0xA5F0` and `0x5A0F`. Most hits are the R4 form. `07K906032B-7615` is the R12 form. A `no` means this store was not found. Do not treat family as the class. Do not patch `2D` to `0D`. `p0602` is not a cross-flash match field.

`kwp-shape` reads `PART-VERSION-018000.bin` for the external-EPROM 07K images. The row is slow `0x01`, keys `EF` `8F`. The dumps are `07K906032AA-8837`, `07K906032AA-9792`, `07K906032BQ-1864`, and `07K906032CM-4585`. The 32 KB file at `0x000000` has no row. The on-chip compares of `0x81`, `0x85`, and `0x86` are on RL4, and the `0x86` branch is at displacement `0x18`, so `kernel_lists_86` stays `no`. Kernel upload and kernel `0xC5` stay `compare`. `07K906032B-7615` is `direct` from the external image and also has a `0x33` row, keys `E9` `8F`, which the classifier does not record. `07K906032BM-0711` has no row and no on-chip dump, so connect stays `none`.

The seven `0261204790` images have a 20-byte table: slow `0x11`, keys `DF` `8F`, then `0x33`. Connect is `other`. The catalog records `keys_11` `df8f`. Slow `0x11` is `first-wake` on every `other` image whose table has `0x11` and no `0x01`. The other init columns stay `unknown`. ME7.8 `other` rows keep `keys_11` `ef8f`.
