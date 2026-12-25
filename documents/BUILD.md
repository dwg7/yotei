# Building

Needs: GDAL with Python (Homebrew), Node 22, and the source GeoTIFFs of the
[mapterhorn-japan-bridge](https://github.com/hfu/mapterhorn-japan-bridge) pipeline on a local disk
(`YOTEI_SOURCE_STORE`; they are read, never written).

```sh
export YOTEI_SOURCE_STORE=<folder of source tiers: {tier}/bounds.csv and GeoTIFFs>   # or put it in local.env
sh tools/fetch_ext.sh                    # plugin and equat at pinned commits, into work/ext/
/opt/homebrew/bin/python3 -m venv --system-site-packages .venv && .venv/bin/python -m pip install scipy
sh tools/make_area.sh yotei   140.8114,42.8253 15
sh tools/make_area.sh chikyu  140.9830,42.3130 6.5
sh tools/make_area.sh shiripa 140.7520,43.2130 6.5
sh tools/make_area.sh oshima  140.475,42.05    60x75   # half widths east-west x north-south; hours (Y35)
node tools/build_docs.mjs                # demo/ -> docs/
```

Hokkaido, the file the site shows, is built block by block instead (Y38, Y39): about 20 hours, 220 GB of disk. Each step skips what is already done, so it can be run
again after a stop:

```sh
export YOTEI_SITE=hokkaido
YOTEI_SOURCE_STORE=<source folder> .venv/bin/python -I tools/blocks.py plan
/opt/homebrew/bin/python3 -I tools/check_order.py inputs_hokkaido < /dev/null
.venv/bin/python -I tools/blocks.py build  < /dev/null
.venv/bin/python -I tools/blocks.py encode < /dev/null
.venv/bin/python -I tools/blocks.py bundle < /dev/null
node work/ext/equat/packages/writer/dist/cli.js pack out_hokkaido -o dist/hokkaido.equat --bbox <bounds printed by bundle>
node work/ext/equat/packages/writer/dist/cli.js verify dist/hokkaido.equat --against out_hokkaido
```

Each run starts from empty folders: what an earlier run left is moved to `old/` (delete it by hand when no longer
wanted). A file keeps its name in `dist/` only after `equat verify`. After building, `tools/readme_sums.py` writes sizes
and SHA-256 into `source-coop/README.md`; `tools/upload.sh` refuses a file that differs from it.

`make_area.sh`: list source files (a listed file that is missing stops the run), copy them (MD5 checked), check the order
within a tier (`check_order.py`), resample once per source tier onto Norder 13, apply the
seam rule (Y13, Y15), make the margin around the window from the same tiers (`outside.py`, Y28), build the pyramid to Norder 5,
fill what is left of the coarser levels from GLO-30 (`fill_outside.py`), encode `hpxd`, pack with `equat pack`, check with
`equat verify`. Output: `dist/<area>.equat` (not in git). `tools/check_steps.py` measures steps between levels and at the
edge of the finest tiles.

To look at the site before publishing, serve `docs/` and `dist/` over HTTP with Range support and open
`index.html?data=<URL of dist/, ending in />` (`node tools/serve_docs.mjs` does both on 127.0.0.1:8789).

The approval number goes into `demo/config.ts` (`APPROVAL_NUMBER`) and into `README.md`; rebuild and push.

## When the approval arrives

1. Check whether GSI has published newer editions of DEM1A, DEM5 or DEM10 for the areas (a person, on GSI's site).
2. If not: record the date of the check in DATA.md; the published files are the latest.
3. If so: rebuild as below and upload (`sh tools/upload.sh`).
4. Put the approval number in `demo/config.ts` and `README.md`, update the status lines there and in
   `source-coop/README.md`, run `node tools/build_docs.mjs`, commit and push.

## Rebuilding from new editions

Needed when GSI announces new editions (none as of 2026-12-23, see DECISIONS.md Y19). The chain:

1. A person signs in to GSI's download service and fetches the parts (there is no bulk or change-list API).
2. [japan-geotiff-dem](https://github.com/optgeo/japan-geotiff-dem) converts them to GeoTIFF.
3. The source folder used here is brought up to date with them (the bridge does this for its own store).
4. `/opt/homebrew/bin/python3 -I tools/editions.py <source folder> < /dev/null` shows which files each area would
   now use and did not, and which it would drop (new editions and new cells).
   `hokkaido` is not in that list: move `work_hokkaido/` away, run `tools/blocks.py plan` again and compare the file
   lists in the two `plan.json`.
5. `tools/blocks.py` as above, or `tools/make_area.sh`, with `YOTEI_SOURCE_STORE=<source folder>` if it is not the default. It selects files through
   each tier's `bounds.csv`, so the folder needs that file too.

Each `.equat` records the editions it was made from in its metadata (`editions`).

To publish: `sh tools/upload.sh` in a shell where `source-coop login` was done.
