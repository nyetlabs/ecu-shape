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

`ecushape/flash.py` is the match. A column requires flash size, SYSCON, ADDRSEL/BUSCON windows, IDCHIP, and CPU, each known and equal. `cscfg` and `boot_block` are shown and are not match fields. Engine code, Bosch hardware number, and layout id are not match fields.

CPU comes from the image. `BCLR P6.3` after `CMP` / `JMPR`, or an XPERCON write (`d1 80 e6 12`), is ST10. The same prefix then `BCLR P4.7` is C167. Both signals, or neither, is unknown. Do not map the family string onto the CPU.

`same_class()` treats two missing CPU values as equal when the four bus fields match, so the bus tests can use synthetic images with no chip-select pin. A known CPU matches only that CPU. The page does not build a column for an unknown CPU.

SYSCON is read from the first 64 KB. The pair is `JNB SYSCON.10` and two immediates that differ by `0x0400`. The single write is one `MOV SYSCON` with the eight window moves packed on the next instruction, and that `MOV` is not the one inside the pair. Window order is ADDRSEL then BUSCON. A swapped image stays unknown. IDCHIP is `f2 f4 7c f0` within 64 bytes after the hit.

## Page

The stem strips 1 to 3 trailing letters after a digit. Columns are the classes of the images that matched the query. Another board for that part is listed under the table and is not a peer. One engine code is one row. Indexes with no code share one blank row for that stem, shown as indexes.

A version matching `^0\d{3}$` stands for that part. Any other suffix is its own calibration. Agreed engine and code copy from known `0xxx` versions of the same base onto other `0xxx` versions that have no row. Disagreement copies nothing.

`vehicles.yaml` states when a code may be recorded. The page reads this file.

## KWP

`ecushape/kwp.py` states which session columns stay unknown and which two images are bench overlays. Do not add an overlay image without a capture. The family string does not select an overlay.
