# Project Yotei: elevation tiles on EqualTiles (preparation)

**Status (2027-01-01): preparation.** Survey Act (測量法) use approval has been applied for and is pending.
These files may change or be withdrawn.

**Withdrawn on 2026-12-26:** `yotei.equat`, `chikyu.equat`, `shiripa.equat` and `oshima.equat`. The four areas are inside
`hokkaido.equat`; please use that one. If you hold a copy of `yotei`, `chikyu` or `shiripa` taken before 2026-12-24, do not
use it: heights in it can be wrong by up to about 67 m.

Elevation of all of Japan, resampled once onto EqualTiles A (HEALPix NESTED, authalic latitude, GRS80), Norder 13
(about 1.55 m) down to 0, 512 x 512 per tile, `hpxd` version 2. Copernicus GLO-30 is used only where GSI has no data: the
sea and, at the coarser levels, the land abroad.

| file | area | bytes | SHA-256 |
|---|---|---|---|
| `japan.equat` | all of Japan, from Yonaguni and Okinotorishima to Minamitorishima and Etorofu | 46,045,475,698 | `5dcf7196faf80f5ad0b29de1dffa29993f49a367932e9fdd4cd909f606c8a0b4` |
| `hokkaido.equat` | Hokkaido with its islands, the Northern Territories included | 9,057,215,033 | `bdf9c40dc8d2c006bda62cb7ba61a85096b377d03932e2a4888f21d67c3cb785` |

`japan.equat` covers Hokkaido too, built with the seam rules of 2026-12-26. `hokkaido.equat`, built before them, stays until
2027-01-08 and is then withdrawn: please move to `japan.equat`.

Format: [`.equat`](https://github.com/hfu/equat) (version 0.1 draft), read with HTTP Range requests. Where GSI has no 1 m
or 5 m data (in the far east of Hokkaido, for example) the source is 10 m data. The file is overwritten when rebuilt; a
different area gets a new name. Its metadata lists the editions of the source files it was made from (`editions`).

Code, documents and known limits: <https://github.com/dwg7/yotei>. Demo: <https://dwg7.unopengis.org/yotei/>.

## Source and terms

Geospatial Information Authority of Japan (GSI), Fundamental Geospatial Data, numerical elevation model (DEM1A, DEM5,
DEM10), **processed** (resampled, seams between source tiers adjusted, re-tiled) by Project Yotei.
国土地理院 基盤地図情報(数値標高モデル)を加工して作成。

Sea: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018
provided under COPERNICUS by the European Union and ESA; all rights reserved. The organisations in charge of the
Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30.

The data stays subject to the terms of GSI (including the Survey Act) and of Copernicus. The CC0 licence of the code
does not cover it.
