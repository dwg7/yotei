# DECISIONS

Numbered, append-only. A decision that changes later gets a new entry that refers to the old one.

## Y1: Independent repository and agent (2026-12-22, decided with Hidenori)

Yotei is its own repository with its own agent session, CLAUDE.md, PLAN.md and memory. It is not a
subagent of the mapterhorn-japan-bridge session and not a branch of `hfu/mapterhorn`.

Why: the bridge repo holds no code, `hfu/mapterhorn` is kept close to upstream (bug fixes only), and
upstream mapterhorn is built on Web Mercator. The bridge project's own lessons (a fresh session per
generation, D156 machine mix-ups) say not to run two plans in one session.

Code is reused by reading it, or copying it with attribution, from `hfu/mapterhorn`; not by editing it.

## Y2: Work on gsi2024-5, inputs snapshotted (2026-12-22)

The repo location was approved by Hidenori on 2026-12-22. The snapshot copy below is a plan, not yet
done, and needs its own go-ahead.

This repo and all work files live on `/Volumes/gsi2024-5/yotei`. `source-store` on
Migrate-2025-04 is read-only for Yotei. Before any real run, copy the Hokkaido input files (about
80 GB) and the manifest (name, size, md5) to gsi2024-5, so that 2go's downloads cannot change the
inputs mid-run. 2go has priority for CPU and memory.

## Y3: Target output format is `hpxd` (2026-12-22, Hidenori's preference)

Aim: a bundle readable by maplibre-gl-equaltiles and by ortho-earth. Terrarium WebP stays an optional
second output for comparison with the bridge. Open consequences, tracked as S1/S2 in PLAN.md:
the format is lossy and has moved from version 1 to 4 within weeks; a compatible encoder is needed
(and its licence); the plugin's decoder version may lag; the quantisation (`tol`, unit) has to be
chosen against the accuracy criteria.

## Y4: Finest level Norder 13, proposed, not yet decided

Pixels must not be finer than the source (about 1.06 m): Norder 13 is 1.55 m, Norder 14 is 0.78 m.
Decide after S4 (pilot).

## Y5: Language (2026-12-22)

Chat with Hidenori is Japanese. Everything in this repository is English, because the EqualTiles and
plugin authors and Mapterhorn upstream may read it. One language per document.

## Y6: Level structure, a hypothesis: 5, 7, 9, 11, 13 with root 5 (2026-12-22, Hidenori)

Status: hypothesis, to be tested in S2 and S4, then confirmed or changed here.

**Update, 2026-12-22 (later, approved by Hidenori): levels 0, 1 and 3 are dropped; the bundle is
5, 7, 9, 11, 13 and `rootOrder` is 5** (level 5 stands alone, about 400 m pixels, a handful of tiles
over Hokkaido; levels 7 to 13 are predicted with `gap` = 2). Reasons: tiles at 0 to 3 are 1000 km or
more wide with Hokkaido a small part, they only serve world-scale views (the job of `dem-world`), and
dropping them loses almost nothing. Level 5 is kept because a root at 7 (100 m pixels) would leave the
bundle flat (0 m) for views coarser than about Mercator zoom 9; a root at 5 reaches about zoom 7.
Open: whether the v4 reference decoder accepts `rootOrder` other than 1 (S2), and whether the plugin
accepts `gap` = 2 at all: the plugin copy read on 2026-12-22 predicts from the parent one level up (S1).
The text below was written for 0, 1, 3, 5, 7, 9, 11, 13 and is kept as the record of the first idea.

- Keep the sparse levels of `dem-world` (it stores 0, 1, 3, 5, 7, 9) and add 11 and 13. Levels 0 and 1
  stand alone; from 3 on each tile is predicted from the tile two levels above (`gap` = 2).
- The bundle is **self-contained and made from our own data**: every level, also the coarse ones, is
  derived from the Hokkaido source resampled once. It does not lean on `dem-world` for any ancestor.
  Because HEALPix cells are nested and of equal area, a parent pixel is the mean of its four children,
  so the coarse levels follow from the finest one without a second resampling of the source.
- A reader asks for a tile and all its ancestors, so the chain 0, 1, 3, ... must be complete over
  Hokkaido. Levels 0 to 5 hold few tiles (a tile at Norder 5 is about 200 km wide); most pixels in them
  are invalid ("no data here").

Consequences to check:

1. Levels in between (2, 4, ..., 12) are not stored. A reader stretches the nearest coarser one, so a
   view that wants Norder 12 (3.1 m) gets Norder 11 (6.2 m) stretched. Is that acceptable, or do we
   add level 12? Costs: tiles at 13 about 125,000, at 11 about 8,000 (all levels together would be
   about 167,000 tiles, the sparse set about 134,000).
2. Level 13 is predicted from level 11 (a 4x stretch), a worse predictor than from level 12. Bytes per
   tile will be higher than with `gap` = 1. S2 measures both.
3. Prediction runs on decoded ancestors (closed loop), so the encoder must decode as it goes for the
   error to stay within `tol`.
4. Coarse levels over Hokkaido only: the pixels outside it are invalid. How a reader treats "invalid"
   next to `dem-world` (fall through, or "no land") is part of S6.
5. Sea: invalid (no land) or 0 m? The bridge uses 0 m. Open, to be compared in S4 (see Y7).

## Y7: Sea handling, to be compared in S4 (2026-12-22, Hidenori)

Hidenori would like sea to be "invalid" if the viewer still draws it, to be rid of the "wall" (D113,
D174, D182), which is a MapLibre effect of missing DEM tiles next to present ones.

What the plugin code read on 2026-12-22 does (not run yet): MapLibre never sees invalid pixels or
missing tiles, because the plugin builds every Mercator tile itself; where nothing exists it writes 0 m.
An invalid pixel below the root is filled with the smooth stretched value of its ancestor; at the root it
becomes 0 m. So "invalid" means "continue the coarser surface", not "hole". Expected consequence, a
hypothesis: next to a high coast, invalid sea pixels slope away from the land value (a ramp, not a
vertical wall). Alternative: sea near the coast as valid 0 m, only far offshore invalid.

S4 compares A (all sea invalid) and B (near-coast sea valid 0 m, far sea invalid) on a high-cliff coast
near Yotei, and S1 checks that the wall of D182 (near Takeshima, with `dem-world` as stand-in) does not
appear. Decide here after that.

## Y8: Licensing line and `hpxd` version (2026-12-22, Hidenori)

- **Yotei code is CC0 (planned; no LICENSE file yet).** Nothing from ortho-earth (GPL-3.0-or-later) is
  copied, translated or vendored into this repository. Its reference decoder `healpixdemdiff.ts` may be
  run locally from an external, git-ignored checkout as a test oracle; it is not distributed.
- **Yotei writes `hpxd` v2** for now. The v1/v2 format is fully described by the CC0 code of
  `yuiseki/maplibre-gl-equaltiles` (`src/dem.ts`), which may be read and reused. Same line as the plugin.
  Consequence: all levels, `gap` = 1, so Y6's sparse levels are not testable until v3/v4. v3/v4 will be
  considered when a CC0 or MIT licensed encoder or written specification is available.
- **Update 2026-12-22 (Hidenori): the ortho-earth viewer is on hold.** Only the MapLibre viewer is built for now;
  the paragraph below about `viewer-ortho/` describes how it would be done when it is resumed.
  Reason: if the MapLibre viewer shows the tiles well enough, there is no pressing need for a second
  viewer, and keeping the licensing arrangements simple is worth more than having both. We can come back
  to it later, if there is a reason to.
- Viewers: `viewer-maplibre/` (CC0, uses the CC0 plugin) first; `viewer-ortho/` later, in its own
  directory or repository under GPL-3.0-or-later, because a page that embeds ortho-earth is distribution
  of a combined work. The builder and the tiles never import ortho-earth.
- Open: whether ortho-earth reads v2 bundles (not tried; on hold); whether the plugin keeps reading v1/v2.

## Y9: Survey Act approval (2026-12-22, Hidenori)

The tiles are derived from GSI data (Fundamental Geospatial Data DEM). An application for use approval under
Article 30 of the Survey Act was filed on 2026-12-22 (product name `yotei`, whole country, DEM 1 m, 5 m and 10 m)
and is pending. A CC0 declaration covers copyright only and does not remove the conditions that come with the data.
The approval number will be shown on the site and in the README.

## Y10: Ellipsoid GRS80 (2026-12-22, Hidenori)

Yotei bundles are made on **GRS80** and `index.json` says `"ellipsoid": "GRS80"` (with `"lat": "authalic"`).
GRS80 is the ellipsoid of Japan's legal geodetic datum (JGD2011, and JGD2024 under the EPSG code 6668
that the source files carry), so the source latitudes are used as they are. SPEC section 2 allows it and
says that GRS80 and WGS84 bundles may be mixed: the authalic latitudes differ by at most 1.1e-11 rad
(measured in extended precision: 1.0996e-11 rad, 0.070 mm, at 45.05 N). `tools/eqhealpix.py` uses
GRS80 by default; WGS84 stays available for comparison. Closes S5 (the declaration part).

## Y11: Coastal pilots, C9 frozen, pyramid rule at the coast (2026-12-22, Hidenori)

Two coastal pilot sites, `chikyu` (Cape Chikyu, Muroran) and `shiripa` (Mt. Shiripa, Yoichi), each built in three
sea variants (S as the bridge, A sea invalid, B near-coast sea valid 0 m; Y7). The criteria C9a to C9f in PLAN.md
section 4 were written after the bundles were built and before any C9 number was computed, and are frozen as git
tag `criteria-v2` (what had been looked at beforehand is stated there). The numbers of `criteria-v1` are unchanged.
For these sites a parent pixel of the pyramid is valid when at least 1 of its 4 children is valid
(`YOTEI_MINCHILD=1`; the Yotei pilot used 2). Reason: with 2, a coastline loses about half a pixel per level, which
at Norder 5 is 200 m of land, and the sea-variant comparison would measure that erosion. The cost is that a coastal
parent pixel can be an average of land and invalid sea (valid children only), which is what C9b watches. If the
rule is kept for Hokkaido, the Yotei pilot should be rebuilt with it and compared (open).

## Y12: The sea is the `sea` tier as it is (variant S) (2026-12-22, Hidenori)

Yotei bundles carry the GLO-30 `sea` tier where no GSI tier has data, as the bridge does; the sea is not made
invalid. Evidence: `reports/C9.md` (criteria-v2). Variant A (sea invalid) leaves mounds of up to 31 to 50 m in the
sea, because the plugin fills invalid pixels from a stretched coarser tile; variant B (near-coast sea valid 0 m) is
as good as S but no smaller and adds a rule. This is a choice outside the frozen rule, which could not be applied
because C9c failed for every variant including S. The pyramid threshold at coasts (Y11) is not settled by this:
with S every pixel is valid, so it no longer matters at the sea; the value used for Hokkaido is open.
Revisit A if the plugin gets an option to keep invalid pixels at 0 m.

Next: seam blending between tiers in the resampler (C9e).

## Y13: Seam blending changes only the coarser side, offsets limited to 10 m (2026-12-22, decided 2026-12-23, Hidenori)

`tools/blend.py` runs after `tools/resample.py --layers` and before the pyramid; `reports/blend.md` has the numbers.
The finer tier and the sea are never changed. Outside the finer tier's edge the coarser tier is shifted to meet it and
returns to its own values within 64 pixels (about 100 m). The offset is limited to 10 m per tier step (twice the stated
accuracy of DEM10B; a pixel under two steps can move by up to 20 m). Where the tiers disagree by more, mostly sea
cliffs, the step stays. Reason: measured data is not to be bent into terrain that nobody measured (the bridge's blur
altered 1 m data, D180). Cost: **C9e as frozen is not met** (1.2 to 11.6 against 1.5; only the chikyu 1 m, 5 m
boundary passes); the frozen number is not changed. The uncapped run (1.1 to 2.7) stays available for comparison with
`YOTEI_BLEND_CAP=0`.

## Y14: Demo or die: public repository, data and demo site (2026-12-23, Hidenori)

dwg7 works by "demo or die": the work goes as far as a running demo.

While the approval is pending, the site and the README say that the data is under preparation and that the
approval has been applied for. The approval number is added when it is given.

Decisions taken for it:
- Repository `dwg7/yotei`, public, code and documents CC0. Documentation in `documentation/`, site in `docs/`
  (GitHub Pages).
- Deliverable: one `.equat` file per area (`hfu/equat`, version 0.1 draft), with the `hpxd` tiles, GRS80, authalic.
- Source Cooperative: `s3://smartmaps/foil4gr1/yotei/<area>.equat`; areas `yotei`, `chikyu`, `shiripa`. The same area
  is overwritten; a different area gets a new name.
- Demo: one `index.html` with scripts and styles inline (MapLibre's worker beside it), reading the `.equat` files with
  HTTP Range, order offset 0, with an area switcher.
- Attribution: GSI Fundamental Geospatial Data (DEM), "processed to make this"; the Copernicus GLO-30 notice (sea);
  MapLibre, the plugin (CC0) and equat. The approval number is written in one place (site and README); the file
  metadata points to the repository for it.
- Goal beyond the demo: nationwide `.equat` elevation tiles. The public build of the product is made from data obtained
  again after approval, as the application says.

## Y15: No 10 m data in the coastal fringe of the finer tiers (2026-12-23, Hidenori: "do not use 10 m there")

`tools/blend.py`: a 10 m pixel within 100 m both of the sea and of 1 m or 5 m data is not used; it takes the sea
tier's value. The finer data's shoreline is kept. Where there is no 1 m or 5 m data near, the 10 m tier stays. In the
pilots 93 to 98 % of 10 m pixels were in that fringe (median height 1.4 to 2.7 m, at cliffs up to 173 m). Cost: small
rocks or land that only the 10 m data has, next to finer data, disappear.

## Y16: The criteria stay as frozen; deviations are recorded (2026-12-23, Hidenori)

C9e is not rewritten (`tools/c9e_options.py` shows what a post-hoc C9e' would have given; not adopted). The deviation
comes from the data: the 10 m tier has to be used where nothing finer exists. After Y15: chikyu 1 m, 5 m 1.19, inside 1.5;
shiripa 1 m, 5 m 1.65, outside; the 10 m boundaries are left with 529, 27 and 5 pairs, too few to measure (the frozen
rule needs 1000).

## Y17: How the demo is built and published (2026-12-23)

- The page reads the `.equat` files itself (`@equat/reader`) and hands tiles to the plugin's `EqualTilesArchive` through
  its `readTile` option, with `Protocol({workers: 0})` (a function cannot be sent to a worker). MapLibre GL JS 6.23.0.
  `.equat` with `hpxd` elevation draws this way (checked locally for the three areas).
- `tools/make_area.sh` builds one area from the source files to a verified `.equat`; all three use the same pyramid
  rule (a parent pixel is valid when 1 of its 4 children is), which closes the open point of Y11.
- The public history starts fresh at publication.
- Hidenori approved (2026-12-23): rebuilding and packing the three areas, the site and documents, the upload to Source
  Cooperative, and starting the work to obtain the latest GSI data again before the approval arrives, including a
  contribution to another repository if that is where it belongs.

## Y18: Practice taken over from dwg7/cafebabe (2026-12-23)

Asked through Hidenori. The folder stays `documentation/` (Hidenori's instruction), although sister repositories use
`documents/`. Added: `AGENTS.md`; a `README.md` at the root of the data product on Source Cooperative (kept here as
`source-coop/README.md`); the pinned commits in the README; a scan of the tree before the first push; `docs/` as the
only published folder of the site. Attribution carries both the source and the statement that the data is processed,
on the site and in each file.

## Y19: The data in hand is the latest edition; checked again at approval (2026-12-23, Hidenori)

GSI's download is manual, and no update information has come from GSI, so the data already held is the latest edition:
there is nothing to update today. The condition "obtain the latest after approval" is met by a check made right after
the approval: if there has been no update, the data in hand is confirmed as the latest; if GSI has published an update
before the approval, it is downloaded and the areas are rebuilt before the official release. Refines Y14.

## Y20: The documents folder is `documents/` (2026-12-23, Hidenori)

As in the sister repositories, not `documentation/`. Replaces the folder name in Y14 and Y18; where older entries write
`documentation/`, read `documents/`.

## Y21: Coarser levels carry GLO-30 around the data (2026-12-23)

Smooth green fans reached into the sea from the edge of the data (seen by Hidenori at Shiripa). Cause, checked: not
10 m data (almost none is left after Y15). A viewer stands a coarser tile in where a fine tile is missing, and the
plugin fills that tile's invalid pixels by stretching still coarser values, which carries the height of the coast
outward: 26 m at 25 m outside the north-west edge of shiripa, 2 m at 300 m. Fix in the data: `tools/fill_outside.py`
gives the invalid pixels of Norder 5 to 12 the GLO-30 value. Norder 13 and every valid pixel are unchanged. The fans
disappear; the walls to 0 m at land edges go too. Cost: files a little larger (shiripa 5.7 to 6.7 MB). The stretching
itself may be worth raising with the plugin's author (not done).

## Y22: In the coastal fringe, GLO-30 does not stand above 0 m (2026-12-23)

The 30 m pixels of GLO-30 carry the height of a steep coast out over the water that the 1 m data leaves empty: a
strip along the shore, up to 75 m high at Shiripa. Hidenori asked to keep working on it. `tools/blend.py`
(`clamp_sea`): a sea-tier pixel above 0 m that lies within 64 pixels (about 100 m) both of the open sea (sea tier at
2 m or below) and of 1 m or 5 m data is set to 0 m. This extends Y15 and refines Y12 ("the sea tier as it is") for that
strip only. Set to 0: 225,346 pixels at chikyu, 52,300 at shiripa; left above 1 m: 0 and 22. The invariants of
`check_blend.py` hold (1 m pixels and the NaN mask unchanged, no other sea pixel changed, tiles equal one pass).
Measured also: the public mapterhorn-japan-bridge tiles have the same strip (at 200 sampled points per area where GSI
has no value and the sea tier is above 5 m in Yotei, all are above 1 m in the bridge; medians 10.8 and 6.1 m).

## Y23: The page reads `.equat` with its own HTTP source (2026-12-23)

The first view took about 8 s on the public site while the page itself arrived in 0.4 s. Cause: Chrome queues
concurrent requests for one URL behind each other (20 parallel range requests to the host take about 1 s outside the
browser). `demo/source.ts` asks with `cache: "no-store"`, fetches the first MiB (header, directory, coarse levels) in
one request. (An added step asking for a tile's ancestors together was taken out again: the plugin already does that.) Measured from slate, three loads each, median to the first idle
view: yotei 8.3 to 2.2 s, chikyu 7.5 to 2.0 s, shiripa 8.9 to 2.0 s. `no-store` alone gives most of it (2.8, 2.5,
2.2 s). Other places and devices are not measured.

## Y24: Back to equat's own reader (2026-12-23)

equat (`08b47a1`, hfu/equat#12) now sends `cache: "no-store"` from Chromium itself, so `demo/source.ts` (Y23) is
removed. Timed alternately against the public data, five loads each, median: yotei 3.1 s with either, chikyu 2.2 s,
shiripa 2.4 s. Ours used fewer requests (19, 6, 10 against 30, 27, 24) thanks to the 1 MiB preload, but that did not
show in the time. The same update makes `equat pack` take the bounds from its input when `--bbox` is not given.

## Y25: Full-window map with one small panel (2026-12-23, Hidenori: the top bar was clumsy, fewer words)

The header is gone. A floating panel holds the name, the Survey Act status as a badge (always visible), area tabs, a
3D switch and an "i" button for the description, links and file size. Text shows in one language, the browser's
(Japanese or English). The approval wording itself stays Japanese once a number is set. Data attribution is unchanged.

## Y26: The map may move about 10 km beyond each data window (2026-12-23, Hidenori: the scroll range was too tight)

On a wide screen the view was wider than the window, so the map could not move sideways at all. Each area now has a
`view` box (demo/config.ts) used both for the scroll limit and for where the elevation source is drawn. Outside the
window the picture comes from the coarse levels (GLO-30, Y21). Yotei stops at 141°E and 43°N (about 5 km east and
9 km north of its window): it was built with one GLO-30 cell, and beyond those lines there is no value. Going further
east needs the next cell and a rebuild and re-upload of `yotei.equat`.

## Y27: The URL carries the view (2026-12-23, Hidenori: add a hash so a view can be reproduced; use maplibre-gl-scale-hash)

`hfu/maplibre-gl-scale-hash` at `4d44804` (CC0). The area follows from the position, so the URL holds the view only;
`#shiripa` and the like still work. Straight-down views are written as a scale (`#S25000/lat/lon`), tilted views as a
zoom (`#zoom/lat/lon/bearing/pitch`): in scale mode a tilted view over terrain reopened 0.2 to 0.25 zoom levels off
(tested in headless Chrome), in zoom mode it reopened exactly.

## Y28: GLO-30 is the last resort, mainly for the sea (2026-12-23, Hidenori; replaces the margin part of Y21)

Land is taken from the GSI tiers (1 m > 5 m > 10 m) wherever they have data, also in the margin the map can move in and
at the coarse levels. `tools/outside.py` makes every Norder-11 tile of the view (window + 10 km) from the same tiers;
`pyramid.py` uses it where there are no finer children. The coastal rules (Y15, Y22) apply there too.

Why: measured with `tools/check_steps.py` on the published Shiripa file, the tiles inside the Norder-13 tiles matched
the source (median 0.00 m, p95 at most 0.11 m), while outside them they stood 6 to 9 m higher in the median (p95 17 to
19 m): GLO-30 includes the forest canopy. That was the jagged line at the edge of the finest tiles.

After the Chikyu and Yotei rebuild (same check): median 0.00 m at every level, inside and in the margin; p95 at most 0.15 m
(Chikyu) and 0.09 m (Yotei).

## Y29: Larger areas, and what else changed with them (2026-12-23, Hidenori: "enlarge and rebuild Yotei, Shiripa and Chikyu")

- Windows: Yotei 30 km square (was 20), Chikyu and Shiripa 13 km square (were 7). The Shiripa window was centred too
  far west: the cape (140.772° E) lay just outside it. It now holds the cape and central Yoichi.
- The page reads each area's window and view from `documents/reports/<area>_inventory.json` (no numbers by hand).
- Coast colours: the sea is 0 m, river surfaces sit at a few tens of centimetres, so blue ends at 0.4 to 0.6 m (was
  0.3 to 1.5 m, which tinted the low plain at Yoichi like water).
- `maplibre-gl-scale-hash` pinned at `406c8e5`: hfu/maplibre-gl-scale-hash#1 (scale from the camera when tilted over
  terrain, so the URL reopens the view) and #2 (round like MapLibre's hash). Both pull requests are open; move the pin
  to `main` after they are merged.
- A wider region (Oshima Peninsula size) was raised and put off.

## Y30: The larger areas are published (2026-12-23)

- Uploaded files match the local ones (sizes, 32 ranges of 64 KiB per file, README); page at `6e17232`; no page errors on
  desktop and phone sizes.
- First view until the map is ready, medians of two series from this machine: Yotei 5.1 and 3.3 s, Chikyu 3.6 and 3.0 s,
  Shiripa 4.2 and 3.6 s (38 to 43 range requests, 1.6 to 5 MB). Before: 3.1, 2.2, 2.4 s. The same file varies by 1 to 2 s
  between runs and one 64 KiB range takes about 0.6 s to the first byte, so the effect of the larger files is not separated.
- The thin east-west line on Yotei's south slope in 3D lies on a web-map tile edge (42.81152° N) and is not there from
  straight above without 3D: drawn by the 3D terrain mesh, not in the data. Not fixed.

## Y31: Scale control on the page (2026-12-23, Hidenori: "add the scale control we made")

- `hfu/maplibre-gl-scale-denominator-control` at `7cbccf9` replaces the direct use of `maplibre-gl-scale-hash`: it shows
  `1:N` above the scale bar, keeps the view in the URL, and a click goes to the nearest round scale.
- The package was split from `maplibre-gl-scale-hash` before that library's pull requests 1 and 2 (scale under tilted
  terrain; rounding like MapLibre) were merged. They are ported in
  hfu/maplibre-gl-scale-denominator-control#3; move the pin to `main` after it is merged.

## Y32: Colours of the page (2026-12-23, Hidenori: "E, with weaker shade and a deeper sea")

- Five candidates were drawn on the real data (the former ramp; shade only, as the Mapterhorn viewer does; MapLibre's
  multidirectional example; Crameri's oleron; a Swiss-manner tint). Chosen: the Swiss-manner tint, own values (CC0).
- Shade: MapLibre `multidirectional`, three directions, warm light and cool shade, exaggeration 0.4, translucent shadows.
- Sea and rivers: `#14304a`, the water colour of `dorayaki`, as a second colour-relief layer above the shade (coastal
  areas only), so the shade does not tint it: opaque up to 0.4 m, gone at 0.6 m.
- Coastal low ground starts in lowland green from 0 m. (The dark "no data" colour stays inland only; at the coast it had
  come through as grey patches below 1.5 m.)
- Not checked: how the tint reads with colour-vision deficiencies.

## Y33: Hash and scale control in their own packages (2026-12-23, Hidenori: "hash in hash, control in control")

- The URL hash and the scale calculation come from `hfu/maplibre-gl-scale-hash` (main `c3be88d`, adds `setScale`); the
  control comes from `hfu/maplibre-gl-scale-denominator-control` (main `f3dd909`), which uses the former. This replaces
  the port in Y31: both pull requests 3 were merged by Hidenori, and the pins are on `main`.
- Published together with the colours of Y32 (Hidenori: yes).

## Y34: Less washed-out ground (2026-12-23, Hidenori: "the ground looks a bit blown out"; chose D of four)

- Cause: in MapLibre's `multidirectional` hillshade the light at 45 degrees gives flat ground a highlight too, a warm
  white of about 14 %. A patch of flat plain read rgb(181,203,167) where the tint is rgb(169,197,161).
- All three lights now stand at 30 degrees (flat ground shows the tint itself), the tints up to 600 m are a little deeper,
  and the highlights are half transparent. The same patch reads rgb(152,185,142).
- Compared by `work/white.mjs` (not in git): now; 30 degrees only; with deeper tints; with softer highlights (chosen).

## Y35: Oshima Peninsula, the first wide area (2026-12-24, Hidenori: trial, then "prepare it")

- Area `oshima`: half widths 60 km by 75 km around 140.475, 42.05 (window 139.742 to 141.208 E, 41.369 to 42.727 N).
  Okushiri is left out; the northern tips of Shimokita and Tsugaru are inside. `make_area.sh` now takes a rectangle.
- Measured on slate (16 GB), 4 workers: 4 h 33 min (resampling 2 h 14, seam rule 1 h 26, which runs on one core);
  28,402 tiles at Norder 13; about 210 GB of intermediate files; largest process 2.3 GB; one file of 1.27 GB.
- The page loads it as it loads the small areas (locally about 0.5 s, 38 to 43 range requests for a first view). Over
  the network it has not been measured.
- Highest points in the built grid near four summits: Hakodate-yama 334.5 m, Komaga-take 1133, Kariba-yama 1520,
  Daisengen-dake 1072. Level steps, on a sample of 40 tiles per level: median 0.00 m, p95 at most 0.13 m.
- Seen once in two pictures of the overview: a thin horizontal line on a web-map tile edge (42.03297 N), gone when the
  same view was taken again. Drawing, not data; not fixed.
- Page: a fourth tab (渡島), listed last; an address is matched to the data windows first, then to the margins. Tabs are
  tighter on screens under 375 px.
- Whole country at this rate (estimate, not measured): about 5 days, 5 TB of intermediate files, 30 to 60 GB of output.
  It needs a build that works block by block and removes what it no longer needs.

## Y36: DEM5B/5C overwrote DEM5A (2026-12-24, found by an independent review; Hidenori: fix and rebuild)

- `resample.py` made one mosaic per tier from file names in plain order, and in a gdalbuildvrt mosaic the later file
  wins: DEM5C over 5B over 5A, DEM10B over 10A. The bridge had the same fault and fixed it (its D18, D20); it was not
  carried over here. At 42.32663 N 140.94053 E (Chikyu) the published file has 4.8 m, DEM5A (2025) 70.5 m, DEM5B (2010)
  3.3 m. The step checks could not see it: they compare with the same mosaic.
- Fix: the mosaic is ordered C, B, A (then by date), a file left out of a mosaic is an error, and `check_order.py` runs
  in every build (with the old order it fails at every telling point, with the new one at none).
- Also from the review: a run starts from empty folders and bundles only what it encoded; a missing source file stops
  the run; a file takes its name after verification and upload checks it against the README; `editions.py` compares the
  whole file selection, `oshima` included; the page no longer lets a slow load replace a later choice, and a failed area
  can be tried again; the notices name what is inside the prebuilt plugin (healpix.ts, MIT, among them).
- Not changed: the coast rules (Y15, Y22) also remove some steep shore land that both 10 m and GLO-30 hold; an address
  inside Chikyu opens Chikyu even if it was made in Oshima; tile errors are only logged; a nationwide build needs
  bundling and the GLO-30 fill to stop holding everything in memory.
- Rebuild: all four areas, from resampling on.
- Result: the order check passes in all four. Pixels that differ by more than 1 m from the old files: yotei finest 0
  (margin up to 25 m), chikyu finest 2.6% (up to 64 m), shiripa finest 3,182 (up to 40 m, margin 67 m), oshima finest
  0.04% (up to 64 m, margin 55 m). Level steps: median 0.00 m, p95 at most 0.14 m (oshima from a sample of 40 tiles
  per level). Oshima took 4 h 31 min; its summits are within 1.1 m of the finest source around them.

## Y37: pull requests are reviewed and merged by the agent (2026-12-24, Hidenori)

- From "merge after a check" to "be wrong early, fix early". The rule and its limits are in `CLAUDE.md`.

## Y38: Hokkaido with the Northern Territories, built block by block (2026-12-24, Hidenori: build it; prototype first)

- One file for the whole of Hokkaido up to Etorofu (`hokkaido`); the four smaller areas are to be retired once it is
  published and checked.
- A rectangle around it would be about 810,000 finest tiles, mostly sea. `tools/blocks.py` takes the tiles with GSI files
  under them and one ring around: 178,792 tiles in 85 blocks (Norder-7 tiles). A block resamples one tile beyond itself,
  so the seam rule sees what a one-piece build would; layers are removed after blending. No margin step: there is no GSI
  land outside the tiles, and the coarser levels are filled from GLO-30 as before.
- Sources are read where they are (links in `inputs_hokkaido/`). Within a block the mosaics of the GSI tiers get a fixed
  grid. The PMTiles writer now reads the tiles from files, so they are not all held in memory.
- Prototype (measured; blocks 72_56 and 71_56 of the Oshima Peninsula and 85_50 on Etorofu, 8,995 finest tiles):
  resampling and seam rule 49 min, encoding 11 min, 463 MB, peak memory about 6 GB. Against the one-piece Oshima build:
  9 pixels of the finest tiles differ by more than 1 cm (at most 15 cm), none in the tiles on a block edge.
- Whole area, from these figures (estimate): about 20 h, about 220 GB of disk at most, one file of about 9 GB.
- Etorofu and most of the far east have 10 m data only.

- Review before the whole run (2026-12-25) found and fixed:
  - Three GLO-30 cells were left out (N41E141 off Esan, N41E143 off Erimo, N45E149 at the end of Etorofu): the rule that
    leaves out Shimokita was applied to the 1 degree files too. The sea files are now the ones under the tiles.
  - Sea cells for which Copernicus publishes no file (N41E142, N43E147, N44E148) read 0 or invalid depending on the
    block. They are now 0 m everywhere, as on the coarser levels.
  - A killed worker would have left the build waiting for ever; it now ends with an error. Only one `blocks.py` runs in a
    work folder at a time, and `plan` refuses to change a plan that has blocks built from it.
  - Checked: 28 tiles on block borders made from both blocks, differences at most 0.06 mm; 6 prototype tiles unchanged; a
    small two-block build killed in `build` and in `encode` and run again gives the same bytes as an undisturbed one;
    the `.equat` directory code holds 240,000 entries up to 9.2 GB. The prototype blocks are built again.

## Y39: Hokkaido built, and what the checks found (2026-12-26)

- The run of 2026-12-25, 05:15 to 00:59 the next day: 178,792 finest tiles in 85 blocks, 0 errors, `equat verify` passes.
- The file is checked apart from the code that made it: 4,800 random pixels decoded from it against the source files read
  with GDAL. 1 m data: median difference 0.09 m, at most 1.1 m; 5 m: 0.13 and 2.6 m; none beyond the relief around the
  point. 10 m: 13 of 812 points are, by up to 10 m; the ones looked at are the seam rule at work.
- 11,387 finest tiles, every block border among them: no pixel without a value; mean step across a block border 0.28 m,
  across other tile edges 0.26 m, inside tiles 0.27 m. On 5,000 tiles shared with the `oshima` file 7 pixels differ by
  more than 1 cm, at most 15 cm.
- Found: the levels ended at Norder 5, so at the scales that show the whole island the page drew nothing (the plugin
  asks for Norder 4 and coarser there). The small areas never got that far out. Norder 0 to 4 are added (10 tiles).
  Norder 5 and below decode as before, so nothing else had to be made again; for that, Norder 0 to 5 are rounded before coding.
- Found: the page gave `orderOffset: 0` to the archive, but the plugin reads it from the protocol. The site so far showed
  elevation one level coarser than meant. Now set where it counts; the first view of Mt. Yotei reads 13 MB instead of 6.
- Found, not changed: the seam rule makes hollows in the water where 10 m data holds the sea as 0 m (DATA.md, limits).
  The remedy would be to leave 10 m pixels at exactly 0 m alone; it needs the blocks concerned built again.
- The page shows this one file; the former areas are buttons that move the view. Merged only once the file is published.
  The four area files stay until Hidenori confirms their withdrawal.

## Y40: the four area files are withdrawn (2026-12-26, Hidenori)

- `hokkaido.equat` was published on 2026-12-26: the public file was read back whole (SHA-256 as in its README), and
  `equat check` passes on it. The page was then switched to it (PR 9) and no reader of the old files was found.
- Hidenori confirmed deleting `yotei`, `chikyu`, `shiripa` and `oshima` `.equat` from Source Cooperative.
  `tools/withdraw.sh` puts the new data README in place first, then deletes them. Copies stay in the local `dist/`.
- `aws s3 cp` did not get 9 GB through, as one part that fails for good starts the file over; `tools/put_large.py` does.

## Y41: all of Japan (2026-12-26, Hidenori: start approved; mend what can be mended first)

- Same way as Hokkaido, site `japan`: 803,621 finest tiles with GSI files, 837,487 with the ring, 403 blocks. Estimate:
  about 4 days, 880 GB of grids, a file of about 43 GB. Packing at that size was tried with made-up tiles: 269 MB of
  memory, 11 min. Hokkaido stays as published until it is decided whether the national file replaces it.
- Seam rule, water: patches at exactly 0 m in the coarser data of at least 4,000 pixels (about 1 ha) are not shifted, and
  the shift grows from 0 over 8 pixels from them. A first version took every pixel at 0 m for water; that made pits
  and mounds in the zero-metre land of Nobi, where 0 m is also a height.
- Seam rule, floor: the trial then showed low shores pushed under 0 m (Chichijima, by up to 9 m). The shift now takes
  nothing below 0 m unless the coarser value or the finer edge there is lower itself. On 67 tiles with low ground from
  seven blocks: where the finer edge is above 0 m this is gone; the low ground of Tokyo and Nobi stays.
- GLO-30: it holds false heights below 0 m at the foot of sea cliffs (Chichijima, down to -14 m); where it is used, they
  are read as 0 m. In 65 blocks, 300 of its posts below -1 m have no GSI data, all where GSI leaves water empty.
- Guards, after what went wrong or nearly did in Hokkaido, and a review by a second agent (reading only):
  - a source file that changes during the run stops it; each block records the code that made it, and blocks of other
    code are not mixed in; marks are written only once the data is on the disk;
  - every step checks the free space first and leaves 60 GB; the workers end with their parent;
  - `bundle` refuses a set that is not complete, and inflates every stored tile;
  - the order check and the filling from GLO-30 read their mosaics in parts (43 GB in one array before);
  - GDAL no longer lists the source folder (422,000 names) each time it opens a file.
- `tools/check_order.py` on all of Japan: 5 m, 19,655 telling points in 55,916 meshes; 10 m, 121,423 points in 96 meshes;
  the worse product wins at none.
- 21 sea cells have no GLO-30 file; Copernicus answers 404 for all of them, so they are 0 m.
- Trial through `run_area.sh`: eight blocks (Nobi, Tokyo, the east of Hokkaido, Mt. Fuji, Naha, Chichijima, Nagasaki,
  Tomakomai), 24,720 finest tiles, 2 h 35 min; `equat verify` and `equat check` pass on all 33,255 tiles; no pixel without a
  value. After the two last changes above, Chichijima and Naha were built again the same way. Against the source files, 1 m data differs by 0.02 to 0.10 m in the median. Heights below 0 m in Tokyo and Nobi are kept.
- To do for the site: it draws heights below 0 m in the colour of the sea.

## Y42: water on the page, and land below 0 m (2026-12-27, Hidenori: prepare it, and compare with water from vector data)

- The page painted everything up to 0.4 m as water. With all of Japan, the land below 0 m (Koto in Tokyo, Nobi,
  Hachirogata) would have looked like sea.
- Compared on a small file made from the national sources (852 finest tiles there) and on `hokkaido`: (a) water by height,
  only near 0 m; (b) water areas of GSI's optimal vector tiles (`stars.optgeo.org/bvmap`, layer `WA`); (c) both.
  - By height alone, land that crosses 0 m keeps blotches of water, and rivers whose surface is below 0 m are lost (Tokyo; the
    new Kushiro river is about -1 m in the GSI data).
  - The vector areas are right in all of these places, but the tiles for zoom 7 and below hold no sea.
- Proposed: (c). By height below zoom 8, vector areas from zoom 8; by height also up to zoom 11 when the map is tilted beyond 45
  degrees, as the distance needs coarser tiles; by height everywhere when the vector tiles do not arrive.
- Land below 0 m has its own tint, a cooler green, darker down to -5 m.
- The page then depends on a second host for its water, about 0.1 to 0.2 MB a view in the test. Water newer or older than the
  heights can differ from them. Until the vector tiles have come, the sea shows in the land colour for a moment.

## Y43: water in deep teal, `#2f5d6e` (2026-12-27, Hidenori)

- Replaces the deep blue `#14304a` (Y32), for the sea, rivers and lakes alike, in one flat colour. The land keeps its tints.
- Compared over six views (Hokkaido, Oshima, Shiripa in 3D, Kushiro, Lake Toya, Tokyo's land below 0 m). Contrast to the
  lowland green: deep blue 6.3, deep teal 3.4, pale blue `#b4d2dc` and mid teal `#6d9fae` 1.35 each.
  - The deep blue cuts the land out and draws the eye first. The deep teal steps back, still shows narrow rivers, and is close
    to the cool shade of the relief (`#375f64`) in lightness and strength.
  - The pale and mid colours lose the rivers in the plain; the mid one is also hard to tell from land below 0 m.
  - A bluer `#38678a` came second: it competes with the warm heights.
- Not taken: rivers and lakes lighter than the sea (the vector tiles class part of the sea off Shiripa otherwise, which gave a
  square of river colour), and a light band along the coast (it spilled over the land and looked like depth, which we do not have).
- In a simulation of red- and green-blind sight (Machado 2009) the difference to the land is about the same as in normal sight.

## Y44: the national file is built and checked (2027-01-01, Hidenori: go on with the checks)

Measured, on `dist/japan.equat` from the run through `run_area.sh` (code `da8dc89`). Not published.

- The run: from 2026-12-26 10:51 to 2026-12-30 07:37, 403 blocks and 837,487 finest tiles with no error; the grids took
  about 75 h of it, with another heavy job sharing the machine. The file: 1,127,289 tiles, Norder 0 to 13, 46.0 GB
  (43 GB estimated). `equat verify` and `equat check` pass on it.
- The file against the grids it was made from, decoded with the plugin's decoder: Norder 0 to 5 are equal; 6 and 7 differ
  by at most 0.5 m, Norder 13 (3,000 random tiles) by at most 0.125 m, as the steps of the coding. The grids of Norder 8 to 12
  are deleted after coding to save room; there each tile was compared with the mean of its four children in the same
  file (60 tiles a level): mean 0.04 to 0.19 m, at most 0.75 m. The "hpxd versions 1, 2" that `equat check` reports are the
  tiles coded with `div` 1, as meant.
- The grids against the source files, read with GDAL at the point, in every block: no pixel without a value; heights
  -15.7 to 2,782 m. Points off by more than the relief around them plus 0.5 m: 1 m data 0 of 29,118; 5 m 7 of 9,857;
  10 m 113 of 4,319 (Hokkaido, Y39: 13 of 812); GLO-30 sea 6 of 52,466.
  - Five of them were made again from the sources with the production code, and gave the same value. On 10 m data, all
    but nine are within the 10 m the seam rule may shift. The nine are exactly 0 m: the coastal strip of Y15, where 10 m
    data next to both the sea and finer data is not used (DATA.md, limits). One of them is a 5 m point that lies on
    the edge of the 5 m data, where the resampler finds no 5 m value.
  - The GLO-30 points are 0 m in the source and -0.7 to -1.5 m in the file: the shift below 0 m that the floor rule
    allows where the finer edge is lower.
- Steps, on 30,342 finest tiles (every block border among them): across a block border 0.32 m on average, across other
  tile edges 0.32 m, inside tiles 0.32 m.
- On the page, served locally with its extent widened in a copy, at ten views (all of Japan, Koto, Nobi, Mt. Fuji
  tilted, Naha, Chichijima, the Seto Inland Sea, Sanriku, the south of Kyushu, Tsushima): no error; land below 0 m in its
  own tint.
- Before the national file can be shown: the page's extent (`BOUNDS`) and the name of the file are those of Hokkaido. At
  the scales that show all of Japan, the Korean peninsula and the Russian coast show from GLO-30, with the stepped edge
  of the tiles that hold it (Sakhalin does the same in `hokkaido`). Whether to change that is left to the decision to publish.

## Y45: how the national file goes out, and what stays (2027-01-01, Hidenori)

- The building machine cannot log in to Source Cooperative for now. The file goes up from another machine that can: that
  machine pulls it over SSH in checked 1 GiB chunks (`tools/chunks.py`, BUILD.md) and uploads it with `tools/upload.sh`. The
  credentials stay there; only the file moves. Measured: 43 chunks, one connection, 10.2 MB/s, 74 min for fetch and join, no
  retry; the joined file has the SHA-256 of the original. The upload itself still waits for the use approval and Hidenori's go.
- `hokkaido.equat` stays beside `japan.equat` for one week after `japan.equat` is published, until 2027-01-08, and is then
  withdrawn (it lies inside it; `japan` has the seam rules of Y41). The deletion itself still needs Hidenori's go on the day.
- The land abroad that GLO-30 shows at the overview scales, with the stepped edge of its tiles (Y44), stays as it is. It is to
  be done better when the data goes beyond Japan, Asia perhaps first.
- The page gets its places from a menu grouped by region instead of a row of buttons, so that more can come (PR 16).
- The first view shows Yonaguni to Etorofu, the Ogasawara Islands included; the whole extent would make the main islands small.

## Y46: `japan.equat` is published; next, a strip from pole to pole (2027-01-01, Hidenori)

- Published on Source Cooperative from the other machine (Y45), 15:07 JST. The public file was read back whole from the building machine:
  46,045,475,698 bytes, SHA-256 as in its README. The page reads it (PR 16); seen on the live site at six views, no error.
- Next product: a range of longitude holding Japan, from pole to pole, with mapterhorn's sources; Japan as in
  `japan.equat`; then eastwards to 180 degrees, then westwards. Plan and first measurements: PLAN-strip.md.
- The disk holding the source store stopped mounting on 2027-01-01 (no partition table read; the drive reports no
  fault). The strip does not need it. A rebuild of `japan` does.

## Y47: Tasuki (2027-01-01, Hidenori)

- The next product is named **Tasuki** (`tasuki.equat`): 120 to 155 degrees east, pole to pole, steps of 1 m abroad,
  first from `japan.equat` and GLO-30 alone (PLAN-strip.md).
- The first trial across Japan's edge (Tsushima and Busan) keeps every value of Japan. It showed that the page's water
  from GSI's vector tiles is wrong abroad; the page needs another rule before Tasuki is shown.

## Y48: water from a tile set of the whole world; after Tasuki, Asia and Africa (2027-01-01, Hidenori)

- The page's water now comes from OpenStreetMap water (OpenMapTiles schema, `openstreetmap_jp_planet` on
  stars.optgeo.org) at every zoom, instead of GSI's vector tiles (Y42), which end with Japan: abroad the sea showed in the
  land colour and their sea polygons lay over Korea. Water by height only when the tiles do not arrive. Seen at nine views,
  with and without the tiles. The page depends on the same host as before.
- After Tasuki, the next is a set for Asia and Africa.

## Y49: how Tasuki is built (2027-01-02)

Hidenori: go on into production once the review is dealt with; show what is ready, with a provisional service in mind;
the unit of production is a base face or an EqualTiles tile below it; keep the memory low; download slowly and for long,
try production often and in small steps.

Rules chosen by the agent while doing so (each can be changed by building again):

- A Norder 9 tile is built where it touches 120 to 155°E and a published GLO-30 cell, and is built whole.
- All of Japan is part of every build, whatever the units, so that a file that is shown holds what `japan.equat` holds.
- Abroad, heights below 0 m are kept (GLO-30 has the sea at 0 m; Lake Eyre and its like stay below it). In Japan's own
  blocks the national file's values stay as they are.
- Values are rounded to the tile's step before coding, so that a tile decodes to the same whatever its parent.
- zlib level 6 for new tiles (0.9 % larger than level 9 on a sample, 3.4 times as fast).

Publishing any of it still needs Hidenori's approval, and whether the pending Survey Act application covers the Japanese
data inside a product of another name is Hidenori's to confirm.

## Y50: the upload of Tasuki, and the Survey Act (2027-01-02, Hidenori)

- The upload of Tasuki to Source Cooperative is approved. It is not done before about 18:00 JST on 2027-01-03, and is
  then done from the building machine itself.
- Hidenori will arrange that the approval number applies to the Japanese data in Tasuki; no concern for the agent.
- The text of the published README is shown to Hidenori before it goes up.


## Y51: red relief views use a descriptive name and the original method only (2027-01-02, Hidenori)

- Only the original method (slope as red saturation, openness as lightness), whose patent (Japan 3670274) expired on
  2023-11-05 according to the inventor's 2024 report. The improved colour-adjusted method (Japan 5281518, in force
  until 2029) is not implemented.
- Name: "slope–openness red shading". "RRIM" and the Japanese product name are not used to name our figures, layers or
  files. "RRIM®" appears on rrim.jp. A registration of the Japanese name was not found by web search, and J-PlatPat was
  under maintenance: look it up before publishing.
- Credit in the text: the method follows the first version of the red relief image map devised by Tatsuro Chiba and
  Asia Air Survey, is our own implementation, and is not an Asia Air Survey product. Cite Chiba and Suzuki (2004) and
  Yokoyama et al. (1999).
- The company is not asked to approve this: a request would give it work and no benefit.
