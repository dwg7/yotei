# Phase 0: measurements (2026-12-22)

Everything here was measured or read on `slate` on 2026-12-22, read-only. Numbers marked
*estimate* or *hypothesis* are not measurements. Scripts: `tools/count_tiles.mjs`,
`tools/source_size.py`.

## 1. What the sources are

Source files come from `hfu-mapterhorn/pipelines/source-store` (mapterhorn-japan-bridge's inputs),
which is the `smartmaps/japan-geotiff-dem` product. Checked with `gdalinfo` (GDAL 3.13.4) on
`FG-GML-6140-76-64-DEM1A-20250507.tif`:

- Geographic lon/lat, `EPSG:6668`, ellipsoid GRS 1980 (GDAL 3.13 now names it JGD2024; the bridge's
  D147 records why the code stayed 6668).
- Float32, nodata `-9999`, ZSTD, 512 x 512 blocks. This file: 1125 x 750 px, pixel 1.1111e-5 deg (0.04 arcsec).
- `bounds.csv` in the store is in Web Mercator (EPSG:3857, mapterhorn's own convention), not in the
  file's CRS. Convert before use.

Hokkaido main island (box lon 139.2 to 146.0, lat 41.3 to 45.6; this box also catches a little of
northern Aomori, so counts are slightly high):

| tier | files | size | cell |
|---|---|---|---|
| DEM1A, 1 m | 58,172 | 72.8 GB | 0.04" (about 0.9 m E-W x 1.24 m N-S at 43 N) |
| DEM5A/B/C, 5 m | 85,409 | 5.1 GB | 0.2" |
| DEM10A/B, 10 m | 1,045 | not computed (no file list in source-catalog); the whole country is 4.3 GB | 0.4" |
| Copernicus GLO-30 (sea fill) | 25 of 275 cells | about 0.5 GB (estimate) | 1" |

Total input for Hokkaido: about 80 GB.

## 2. Faces: Hokkaido is one face

With the authalic latitude on WGS84 (SPEC section 2), every file corner and centre, and the landmarks
Yotei, Hakodate, Matsumae, Sapporo, Wakkanai and Nemuro, fall in **face 1 (N1)**. So the product is
one `face1.pmtiles` plus `index.json`.

The polar/equatorial belt boundary (z = 2/3) is at geodetic latitude 41.9379 on WGS84, i.e. it runs
through the Oshima peninsula. Faces are diamonds, so this does not change the face; it matters for
the plugin's native-plane compass only. (Nagasaki in dorayaki's bundle is also face 1.)

## 3. Norder, pixel size, tile counts

A tile is 512 x 512 pixels, so a pixel is one cell of Norder k + 9. Area-equivalent pixel side on the
authalic sphere (R = 6371.0072 km):

| Norder | pixel | Hokkaido land tiles |
|---|---|---|
| 10 | 12.4 m | about 2,000 (counted: 2,196 from the 5 m files) |
| 11 | 6.2 m | about 8,000 (counted: 7,960) |
| 12 | 3.11 m | about 31,000 (counted: 29,642) |
| 13 | 1.55 m | about 125,000 (area estimate; counted 111,887, which undercounts: it samples 5 points per file) |
| 14 | 0.78 m | about 500,000 (area estimate) |

The 1 m source cell is about 1.06 m (geometric mean). Norder 14 would make pixels finer than the
source, so the finest sensible level is **Norder 13**, which is about 1.5x coarser than the source.
Powers of two leave no level in between. The bridge's z16 is about 0.87 m at 43 N, so comparisons
with the bridge are fair at its z15 (about 1.75 m), not at z16.

All orders together: about 167,000 land tiles (Norder 13 plus 1/3). *Estimate.*

## 4. Size (hypothesis, to be measured in S4)

- Bridge (1.7go, on stars only; the local copy was deleted): 274.8 GB, 67.3 M addressed tiles, 2.28 M
  unique tile contents. Hokkaido is about 21% of Japan's land, so its share is about 55 to 60 GB.
  *Estimate; not measured* (the stars file has no public raw URL).
- Yotei at Norder 13: about 1/3 of the bridge's tile count. In Terrarium WebP that would be about
  15 to 25 GB. In `hpxd` (lossy, predictive) it is expected to be much smaller. *Hypothesis.*

## 5. The `hpxd` format and the plugin

Read on 2026-12-22 from the data set card `KenjiYoshida/equaltiles-dem` and the code of
`yuiseki/maplibre-gl-equaltiles` (`src/dem.ts`):

- `hpxd` is now **version 4**: raw DEFLATE; header `"HD"`, version, flags (bit 0 mask), tol (u8), width
  (u16), unit exponent e (i8, unit = 2^e m), gap (u8); optional mask; then a range-coded stream.
  Each tile stores the residual against the stretched ancestor `gap` levels up, with CALIC GAP
  prediction, quantised by 2*tol+1. The card says earlier versions cannot be read by a version 1
  decoder, and the world data set is in whole metres (within 1 m of its masters).
- The plugin's decoder, as read, accepts **version 1 and 2 only**. The data set card describes
  version 4. Either the plugin is behind the data, or I read an old copy. S1 must settle this.
- The plugin serves `kind: raster-dem` bundles as Terrarium PNG in Web Mercator (re-projects at view
  time, so the browser does a second resampling) for MapLibre 5 and 6, or as native HEALPix-plane
  tiles for MapLibre 6 (`addProjection`, experimental).
- Reference decoder: `decodeHpxDemDiff` in `kenjiyoshidahome2026-bit/ortho-earth`
  (`packages/ortho-core/src/elevation/healpixdemdiff.ts`). That repo is **GPL-3.0**. EqualTiles'
  `lib/healpix.ts` is MIT (vendored here, unchanged), the SPEC is CC BY 4.0, the plugin is CC0.
  Whether an encoder exists, and under which licence, is not yet known.
- Public baseline: `https://tiles.equaltiles.org/dem-world` has Japan to Norder 9 (the plugin README
  says Norder 10 for Japan, from GSI DEM10B; the card says Norder 9, GLO-30 and Mapterhorn). Not
  reconciled.

## 6. Machine and disks (2026-12-22)

slate: Apple silicon, 10 cores, 16 GiB RAM. Free space: Migrate-2025-04 853 GiB, pmtiles-store
1,126 GiB, gsi2024-5 1,859 GiB (this repo lives here), dorayaki 186 GiB. The 2go pipeline will use
pmtiles-store and Migrate-2025-04; Yotei stays on gsi2024-5.

## 7. What was not measured

- No encoder, no resampling and no tile was produced yet.
- The bridge's Hokkaido share was not measured (see section 4).
- The plugin was not run (S1).
- Counts use a rectangle, not a Hokkaido outline.

## 8. Addendum (2026-12-22, later): the plugin lags the data

Checked `yuiseki/maplibre-gl-equaltiles` `src/dem.ts` on `main` (repository pushed 2026-12-22 08:07 UTC):
it is byte-identical to the copy read earlier. `parseHpxd` throws `hpxd: unknown version` for anything but
versions 1 and 2, and `grid()` predicts from the parent one level up (`order - 1`). The data set card of
`dem-world` describes **version 4** (gap, CALIC GAP prediction, range coding). So, as of this date, the
plugin cannot read the current `dem-world`, nor a v4 bundle made by us. Not run in a browser; this is from
the code. Consequences: S1 as first written (render `dem-world` with the plugin) is expected to fail on the
decoder, not on MapLibre; the plugin needs a v4 decoder (the reference is `decodeHpxDemDiff` in the GPL-3.0
ortho-earth), or Yotei writes v1/v2 (every level, `gap` = 1), which conflicts with Y6's sparse levels.

## 9. Correction (2026-12-22, evening): the served `dem-world` is v1/v2

Section 8 said the plugin could not read the current `dem-world`. That holds for the **data set card** (version 4, Hugging
Face) but not for what `tiles.equaltiles.org/dem-world` serves. Its `index.json` is dated 2026-12-16 and has
`fine: {minOrder: 10, unit: 0.25, div: 4, tol: 0}`. Tiles read with `pmtiles tile` from `face1.pmtiles` (public, read-only):
Norder 1, 3, 5, 9 are **version 1** (tol 0 or 1; one with a mask), Norder 10 (Japan, from DEM10B) is **version 2** with div 4
(unit 0.25 m). So the plugin should be able to read the served bundle, and S1 can start with it. The v4 bake is either not
yet deployed or lives elsewhere; an open question. Also useful: Japan at Norder 10 is stored at 0.25 m units, tol 0, 36 to 103 KB
per tile at 12 m pixels; and the served PMTiles have internal (directory) compression gzip, tile compression none.
