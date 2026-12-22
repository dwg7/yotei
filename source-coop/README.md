# Project Yotei: elevation tiles on EqualTiles (preparation)

**Status (2026-12-23): preparation.** Survey Act (測量法) use approval has been applied for and is pending.
These files may change or be withdrawn.

Elevation of three areas in Hokkaido, resampled once onto EqualTiles A (HEALPix NESTED, authalic latitude, GRS80),
Norder 5 to 13 (finest about 1.55 m), 512 x 512 per tile, `hpxd` version 2.

| file | area | bytes | SHA-256 |
|---|---|---|---|
| `yotei.equat` | Mt. Yotei, about 20 km square (inland) | 45,003,396 | `e6d9125de3dd5b12b349b4028014532dec1a05dce5b1a629bae79a0a308ceec0` |
| `chikyu.equat` | Cape Chikyu, Muroran, about 7 km square (coast) | 2,135,285 | `48afdc8a98799db28893232b07a2dcd4d3e0702ea5a704eaf828ba6722a3c2c6` |
| `shiripa.equat` | Mt. Shiripa, Yoichi, about 7 km square (coast) | 5,656,522 | `2a3cd2812fd7a1a7f73dda9481706eb4d287cf292de002779bae3b54303255e2` |

Format: [`.equat`](https://github.com/hfu/equat) (version 0.1 draft), one file per area, read with HTTP Range requests.
The same area is overwritten when rebuilt; a different area gets a new name.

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
