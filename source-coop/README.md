# Project Yotei: elevation tiles on EqualTiles (preparation)

**Status (2026-12-26): preparation.** Survey Act (測量法) use approval has been applied for and is pending.
These files may change or be withdrawn.

**Withdrawn on 2026-12-26:** `yotei.equat`, `chikyu.equat`, `shiripa.equat` and `oshima.equat`. The four areas are inside
`hokkaido.equat`; please use that one. If you hold a copy of `yotei`, `chikyu` or `shiripa` taken before 2026-12-24, do not
use it: heights in it can be wrong by up to about 67 m.

Elevation of the whole of Hokkaido up to Etorofu, resampled once onto EqualTiles A (HEALPix NESTED, authalic latitude,
GRS80), Norder 13 (about 1.55 m) down to 0, 512 x 512 per tile, `hpxd` version 2. Copernicus GLO-30 is used only where GSI
has no data (mainly the sea).

| file | area | bytes | SHA-256 |
|---|---|---|---|
| `hokkaido.equat` | Hokkaido with its islands, the Northern Territories included | 9,057,215,033 | `bdf9c40dc8d2c006bda62cb7ba61a85096b377d03932e2a4888f21d67c3cb785` |

Format: [`.equat`](https://github.com/hfu/equat) (version 0.1 draft), read with HTTP Range requests. In the far east the
source is 10 m data for the most part. The file is overwritten when rebuilt; a different area gets a new name. Its metadata
lists the editions of the source files it was made from (`editions`).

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
