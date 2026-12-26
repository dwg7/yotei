# The data

## State

Preparation. Survey Act Article 30 use approval: application filed 2026-12-22, pending. The application says the data
is obtained, in its latest editions, after approval. As of 2026-12-23 no update has been announced by GSI, so the
editions held, from which these files are made, are the latest. This is checked again right after approval (BUILD.md);
an update published before then is taken in first.

## Sources

In priority order (a pixel takes the first that has data):

1. GSI Fundamental Geospatial Data DEM1A (1 m)
2. DEM5A, DEM5B, DEM5C (5 m)
3. DEM10A, DEM10B (10 m)
4. Copernicus GLO-30, where no GSI tier has data (sea)

Within tier 2 the order is DEM5A, then 5B, then 5C; within tier 3, DEM10A, then 10B: where they overlap the better
product wins (`tools/check_order.py` checks it). The files built before 2026-12-24 had this the other way round (Y36).
The products of one tier are not blended at their edges.

The GSI files are read as the GeoTIFFs published in `smartmaps/japan-geotiff-dem` on Source Cooperative.

## Processing

- One resampling from the source grid to HEALPix NESTED cells on the authalic sphere of GRS80, Norder 13.
- Seam rule between tiers: the coarser side is shifted towards the finer one, by at most 10 m, fading over about 100 m;
  10 m data is not used within about 100 m of both the sea and 1 m or 5 m data, and GLO-30 is set to 0 m there where
  it stands higher. Files built from 2026-12-26 on (Y41): water that the coarser data holds as 0 m (about 1 ha or more) is
  not shifted, and nothing is shifted below 0 m unless the coarser value or the finer edge there is lower itself;
  and GLO-30 below 0 m is read as 0 m in the finest tiles.
- Coarser levels: mean of the valid children, down to Norder 5 (`hokkaido`: 0); pixels of those levels outside the data take GLO-30
  (0 m where no GLO-30 file was fetched, far from the area).
- `hpxd` version 2, lossless against the rounded values.

## Known limits

- Where source tiers disagree by more than 10 m, mostly sea cliffs, a step remains. The acceptance criterion C9e is
  not met there (see reports/blend.md).
- Small rocks or land that only the 10 m data has, next to finer data, are absent.
- The sea is GLO-30 (about 30 m).
- `hokkaido` as published on 2026-12-26: where 10 m data holds the sea or a lagoon as 0 m next to 1 m or 5 m land, the
  seam rule moves that water too: a hollow of a few metres (10 m at most) within about 100 m of the shore, mostly in the
  east (Akkeshi, Nemuro). About 0.01 to 0.02 % of the pixels that are not sea at 0 m (Y39). Files built later do not have
  this (Y41).
- Heights below 0 m elsewhere are in the GSI data: reclaimed and zero-metre land (Tokyo, Nobi), pits, basins (Tomakomai,
  to about -7 m). Next to such land the coarser data is shifted below 0 m with it.
- Around an area the coarser levels carry GLO-30 (Y21): coarse, and a small step or shading line can show where it
  meets the 1 m data.
- Within about 100 m of both the open sea and 1 m or 5 m data, GLO-30 is not allowed above 0 m (Y22). A rock or a
  structure that only GLO-30 has, in that strip, disappears.
