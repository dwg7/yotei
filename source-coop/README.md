# Project Yotei: elevation tiles on EqualTiles (preparation)

**Status (2026-12-23): preparation.** Survey Act (測量法) use approval has been applied for and is pending.
These files may change or be withdrawn.

Elevation of three areas in Hokkaido, resampled once onto EqualTiles A (HEALPix NESTED, authalic latitude, GRS80),
Norder 5 to 13 (finest about 1.55 m), 512 x 512 per tile, `hpxd` version 2. Each file also covers about 10 km around its area at a
coarser level (Norder 11, about 6 m), from the same GSI sources; Copernicus GLO-30 is used only where GSI has no data
(mainly the sea).

| file | area | bytes | SHA-256 |
|---|---|---|---|
| `yotei.equat` | Mt. Yotei, about 30 km square (inland) | 141,235,890 | `25cb558505af16621f1be8c0a1a786f3d270d895b507f501d2882ceaa616d149` |
| `chikyu.equat` | Cape Chikyu, Muroran, about 13 km square (coast) | 10,416,132 | `7929e7f6be34eafa02c847e4365178b288a1a77a0fcdd84cd242eb1ffe07dc03` |
| `shiripa.equat` | Mt. Shiripa and Yoichi, about 13 km square (coast) | 28,632,316 | `49e2430cdead2c89779fa99443651c9c102dc9fb2c8d94b74bf607de5c72b734` |

Format: [`.equat`](https://github.com/hfu/equat) (version 0.1 draft), one file per area, read with HTTP Range requests.
The same area is overwritten when rebuilt; a different area gets a new name. The metadata of each file lists the
editions of the source files it was made from (`editions`).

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
