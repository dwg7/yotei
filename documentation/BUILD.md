# Building

Needs: GDAL with Python (Homebrew), Node 22, and the source GeoTIFFs of the
[mapterhorn-japan-bridge](https://github.com/hfu/mapterhorn-japan-bridge) pipeline on a local disk
(`tools/pilot_inventory.py` holds the path; they are read, never written).

```sh
sh tools/fetch_ext.sh                    # plugin and equat at pinned commits, into work/ext/
/opt/homebrew/bin/python3 -m venv --system-site-packages .venv && .venv/bin/python -m pip install scipy
sh tools/make_area.sh yotei   140.8114,42.8253 10
sh tools/make_area.sh chikyu  140.9830,42.3130 3.5
sh tools/make_area.sh shiripa 140.7250,43.2200 3.5
node tools/build_docs.mjs                # demo/ -> docs/
```

`make_area.sh`: list source files, copy them (MD5 checked), resample once per source tier onto Norder 13, apply the
seam rule (Y13, Y15), build the pyramid to Norder 5, encode `hpxd`, pack with `equat pack`, check with
`equat verify`. Output: `dist/<area>.equat` (not in git).

To look at the site before publishing, serve `docs/` and `dist/` over HTTP with Range support and open
`index.html?data=<URL of dist/, ending in />` (`node tools/serve_docs.mjs` does both on 127.0.0.1:8789).

The approval number goes into `demo/config.ts` (`APPROVAL_NUMBER`) and into `README.md`; rebuild and push.
