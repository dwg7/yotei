# Project Yotei: elevation tiles on EqualTiles (preparation)

**Status (2026-12-23): preparation.** Survey Act (測量法) use approval has been applied for and is pending.
These files may change or be withdrawn.

**Corrected on 2026-12-24.** In the files published before this date, the order within the 5 m and 10 m sources was
reversed (DEM5C and 5B over DEM5A, DEM10B over DEM10A). Where they overlap, heights could be wrong by up to about 67 m
(at Chikyu and Shiripa, and in the margin around Yotei). The three files published before are rebuilt; if you took a
copy earlier, take them again.

Elevation of four areas in Hokkaido, resampled once onto EqualTiles A (HEALPix NESTED, authalic latitude, GRS80),
Norder 5 to 13 (finest about 1.55 m), 512 x 512 per tile, `hpxd` version 2. Each file also covers about 10 km around its area at a
coarser level (Norder 11, about 6 m), from the same GSI sources; Copernicus GLO-30 is used only where GSI has no data
(mainly the sea).

| file | area | bytes | SHA-256 |
|---|---|---|---|
| `yotei.equat` | Mt. Yotei, about 30 km square (inland) | 141,228,655 | `d7d22c53800a058abcb79b267b2e9c47bfe4ec860aa7b698bb8014d6e9e301d7` |
| `chikyu.equat` | Cape Chikyu, Muroran, about 13 km square (coast) | 10,636,576 | `c1f2eca3fa709be7119107328a6f9dddff08a4ff8017c6cadc89c3af56cab293` |
| `shiripa.equat` | Mt. Shiripa and Yoichi, about 13 km square (coast) | 28,631,158 | `9c4a8e59f0df254355408dece6fbd379e2f81c0968cb43012f1fa6d812376318` |
| `oshima.equat` | Oshima Peninsula (渡島半島), about 120 km by 150 km, without Okushiri (coast) | 1,271,885,032 | `18427f1bcf32e2d34dc506c98807fe0710e4bec3799dd6feb6e112d7c7ce5387` |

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
