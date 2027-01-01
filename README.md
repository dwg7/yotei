# Project Yotei

Elevation tiles for Japan on [EqualTiles](https://equaltiles.org/) A (HEALPix, authalic latitude, GRS80),
resampled once from the GSI source GeoTIFFs, packed as one [`.equat`](https://github.com/hfu/equat) file.
The name is Mount Yotei, "Ezo Fuji", which looks about the same from every side, as an equal-area grid treats
every place alike.

国土地理院の標高データを、面積が等しいタイル(EqualTiles)に一度だけ再標本化する試作です。

**Status (2027-01-01): preparation.** Survey Act (測量法) use approval has been applied for and is pending.
The data here may change or be withdrawn.

Scope: the data covers all of Japan; the use approval was applied for the whole country.

- Demo: <https://dwg7.unopengis.org/yotei/>
- Data: <https://data.source.coop/smartmaps/foil4gr1/yotei/japan.equat> (46.05 GB; read by range requests, SHA-256 in
  [its README](source-coop/README.md)); `hokkaido.equat` (9.06 GB) stays beside it until 2027-01-08
- Documents: [documents/](documents/README.md)

## Area

`japan`: all of Japan, from Yonaguni and Okinotorishima to Minamitorishima and Etorofu. 日本全国。GLO-30 fills the sea and,
at the coarser levels, the land abroad (Y41, Y44).

`hokkaido`: Hokkaido with its islands, the Northern Territories (up to Etorofu) included. 北海道全土(択捉島まで)。It lies
inside `japan`, which was built with the seam rules of 2026-12-26 (Y41); it stays until 2027-01-08 and is then withdrawn (Y45).

The files made before it, `yotei`, `chikyu`, `shiripa` and `oshima` (Mt. Yotei, Cape Chikyu, Mt. Shiripa and the Oshima
Peninsula), lie inside it and were withdrawn on 2026-12-26.

Levels Norder 13 (about 1.55 m) to 0; elevation in `hpxd` version 2, readable by
[maplibre-gl-equaltiles](https://github.com/yuiseki/maplibre-gl-equaltiles). Built with that plugin at commit `2d8c7ed`, `hfu/equat` at
commit `08b47a1` and MapLibre GL JS 6.23.0.

## Sources and attribution

Geospatial Information Authority of Japan (GSI), Fundamental Geospatial Data, numerical elevation model,
processed (resampled and re-tiled). 国土地理院 基盤地図情報(数値標高モデル)を加工して作成。

Sea: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018
provided under COPERNICUS by the European Union and ESA; all rights reserved. The organisations in charge of the
Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30.

## Licence

Code and documents: CC0 1.0 ([LICENSE](LICENSE)), except `vendor/healpix.ts` (MIT, EqualTiles). The built site
contains other software, listed in [docs/THIRD_PARTY_NOTICES.md](docs/THIRD_PARTY_NOTICES.md). **CC0 does not
cover the data:** the elevation data stays subject to the terms of GSI (including the Survey Act) and of Copernicus.

Related: [mapterhorn-japan-bridge](https://github.com/hfu/mapterhorn-japan-bridge), the Web Mercator product this is
compared with.
