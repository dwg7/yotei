# Project Yotei: elevation tiles on EqualTiles (preparation)

**Status (2026-12-23): preparation.** Survey Act (測量法) use approval has been applied for and is pending.
These files may change or be withdrawn.

Elevation of three areas in Hokkaido, resampled once onto EqualTiles A (HEALPix NESTED, authalic latitude, GRS80),
Norder 5 to 13 (finest about 1.55 m), 512 x 512 per tile, `hpxd` version 2. Around each area the coarser levels
carry Copernicus GLO-30.

| file | area | bytes | SHA-256 |
|---|---|---|---|
| `yotei.equat` | Mt. Yotei, about 20 km square (inland) | 48,165,540 | `02df1292fcc71294be3123babaaa4186bd73c3bb3e09ec78f5958ada5a703b7c` |
| `chikyu.equat` | Cape Chikyu, Muroran, about 7 km square (coast) | 3,242,409 | `e1c7086a44e64517bc90210fb6c1823c93ed2626084850f614588ab84ca7cd6e` |
| `shiripa.equat` | Mt. Shiripa, Yoichi, about 7 km square (coast) | 6,671,353 | `80ecf897450320b71a3135bbe5efb35bccbfbec80e48848adddcd0e293e7653f` |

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
