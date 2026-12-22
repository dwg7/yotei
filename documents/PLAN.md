# PLAN

Status: Phase 0 (measuring) done on 2026-12-22; see `reports/PHASE0.md`. Phase 1 has not started.
The plan is deliberately short on later phases: spike results decide them.

## 1. Goal and non-goals

Goal: elevation tiles for Hokkaido on EqualTiles A (HEALPix, authalic latitude), resampled once from
the GSI source GeoTIFFs, with the 1 m / 5 m / 10 m / GLO-30 priority of the Mapterhorn bridge, packaged
as `face1.pmtiles` + `index.json` that maplibre-gl-equaltiles and ortho-earth can read.

Non-goals for now: the rest of Japan, vector layers, replacing the bridge, any change to
`hfu/mapterhorn`.

Why it is worth doing (agreed with Hidenori, 2026-12-22):

1. **Contribution: finer elevation than the public world bundle.** `dem-world` stops at Norder 9 on land
   (pixel about 25 m; the plugin README says Japan reaches Norder 10, about 12 m, from DEM10B). Yotei
   at Norder 13 is 1.55 m: 8 times finer than Norder 10 and 16 times finer than Norder 9 along a side
   (64 and 256 times the pixels). Hokkaido is where the GSI 1 m and 5 m laser data are already in hand.
2. **Learning.** Doing the whole chain once (HEALPix resampling, `hpxd` encoding, serving to a real
   viewer) is itself a goal. The know-how is written down as it is gained (`reports/`, decisions),
   including the dead ends.

So success is not only a tile set that renders: it is also an account of what was hard, and a bundle
other people can read.

"Resampled once" means: the input is the source GeoTIFF, never a Web Mercator tile. (The bridge's
aggregation already reads sources directly; what changes is the target grid.)

## 2. What is reused from the bridge, and what is new

| stage | bridge (`hfu/mapterhorn`) | Yotei |
|---|---|---|
| fetch, bounds, polygon | `source_*` | reused as is (read-only `source-store`, later a snapshot) |
| tier priority | `get_grouped_source_items` | same order: 1 > 5a > 5b > 5c > 10a > 10b > sea |
| warp to the target grid | Web Mercator z16 macrotiles | **new**: HEALPix face-1 cells |
| merge, seam blend | `aggregation_merge.py` | same logic (nodata fill, seam sigma cap 6) |
| overviews | 2x2 mean per zoom | **new**: per Norder, one level up is the 2x2 mean of the four children |
| encoding | Terrarium WebP | **new**: `hpxd` (primary), Terrarium WebP (optional comparison) |
| archive | planet + regions + merge | **new**: one face archive + `index.json` |
| wall fix (GLO-30 gap) | `build_wall_fix_archive.py` | to be re-examined: same data gap, different grid |

## 3. Spikes (each time-boxed; results go to `reports/` and a decision to DECISIONS.md)

| # | question | pass when |
|---|---|---|
| S1 | Does maplibre-gl-equaltiles give hillshade and 3D terrain on MapLibre 6.11.1 (the bridge site's pin) and the current 6.x, using the public `dem-world` bundle at Yotei summit? Which `hpxd` versions does its decoder accept? | terrain and hillshade render; version support known | **Done 2026-12-22 (`reports/S1.md`): terrain and hillshade work on MapLibre 6.11.1 and 6.23.1 with the plugin; open items: a 1 px seam line at `demorderoffset` 0, and the wall at a coverage edge over land.** |
| S2 | Is there an `hpxd` v4 encoder? Licence? If not, what is the smallest encoder that the reference decoder (`decodeHpxDemDiff`) reads back? Quantisation (`tol`, unit) against the accuracy criteria. Also size with `gap` = 2 (levels 9, 11, 13) against `gap` = 1 (adding 10, 12). | a tile written by us decodes with the reference decoder, error within the criteria, size measured against Terrarium WebP and across the two level layouts | **v2 part done 2026-12-22: a v2 encoder written from the CC0 plugin code, decodes exactly with the plugin's decoder; size per level measured (`reports/S2_v2.md`). v4 part waits for Yoshida (Y8).** |
| S3 | Resampling method: PROJ `+proj=healpix` with GDAL area averaging, or our own sampler on pixel centres from `healpix.ts` / the authalic formulas. | on a small area, pixel centres equal SPEC section 5; the result is the same to a stated tolerance by both methods | **Result 2026-12-22: pass for the Yotei area, see `reports/S3.md`** |
| S4 | Pilot around Yotei (about 20 km x 20 km, about 630 tiles at Norder 13): tiles, size, elevation difference and hillshade against the bridge (z15 samples fetched from stars). Also the sea comparison of Y7 (A: all sea invalid; B: near-coast sea valid 0 m) on a high-cliff coast, with the levels 5, 7, 9, 11, 13 of Y6. | numbers meet the acceptance criteria below | **Partly done 2026-12-22: C4, C5, C6, C7 and C10 met on the Yotei area (`reports/S2_v2.md`, `reports/S4_c6.md`); C8 (viewer) and the sea comparison (C9) are open.** |
| S5 | Ellipsoid and latitude declaration in `index.json` (`lat: authalic`; GRS80 matches JGD2011, WGS84 is the SPEC default; the difference is 0.07 mm). | decided: GRS80 (Y10) |
| S6 | How a finer Hokkaido bundle sits with the coarser `dem-world`. Working hypothesis (Y6): a self-contained bundle with levels 5, 7, 9, 11, 13 (root 5) made from our own data. The SPEC defines `replaces` and `covers` for vector layers only. Can the plugin load two raster-dem bundles and prefer the finer one, and what does it do with invalid pixels in the coarse levels? | an answer from the plugin's code and a test, and a proposal to the SPEC authors if the SPEC has a gap |

## 4. Acceptance criteria (FROZEN 2026-12-22 by Hidenori, tag `criteria-v1`; drafted the same day, before any S4 result)

Rule: once frozen (git tag `criteria-v1`), a number changes only through a new DECISIONS entry that says why, written
with the reason before or without reference to the result it would excuse. Numbers below are proposals; the reasoning
is given so they can be argued with.

Reference accuracy: GSI states the vertical accuracy of DEM1A and DEM5A as 0.3 m, DEM5B 0.7 m, DEM10B 5 m
(checked on 2026-12-22 against GSI's published figures, `maps.gsi.go.jp/development/hyokochi.html` and the Fundamental Geospatial
Data download service FAQ: DEM1A and DEM5A 0.3 m, DEM5B 0.7 m, DEM10B 5 m; cells with no measured point inside are within 2.0 m, which is
why C2 and C6 keep a p99 and a maximum, not only a median). We want coding and resampling to stay well
inside the 0.3 m of the 1 m data.

| # | what | metric | accept | where measured |
|---|---|---|---|---|
| C1 | geometry | pixel centres vs PROJ healpix and `healpix.ts`; tile addresses | passed in S3 (< 0.0001 m; identical) | S3, done |
| C2 | resampling vs source | 600+ random pixels vs source at the pixel centre | median <= 0.1 m, p99 <= 1 m, max <= 3 m | S3 done (0.03 / 0.48 / 0.83); repeat for any new area |
| C3 | levels 12 to 5 | each parent pixel = mean of its 4 children (float grids) | max difference <= 1e-4 m (float rounding) | pyramid step |
| C4 | `hpxd` coding error | decoded height minus float grid, per level 9, 11, 13 | rms <= 0.1 m and max <= 0.5 m (one third and about two times the 0.3 m source accuracy); levels 5 and 7: max <= 1 m | S2 / S4 |
| C5 | tile seams after coding | mean absolute height step across a tile edge divided by the same step inside tiles | <= 1.5 | S4 |
| C6 | against the bridge (z15-equivalent) | decoded Yotei heights vs bridge z16 heights averaged over our pixel footprint, whole pilot area | \|mean\| <= 0.1 m; rms <= 0.5 m; p99 <= 3 m; no pixel above 10 m (that would be an artefact) | S4 |
| C7 | size | bytes of the pilot `face1.pmtiles` (v2, levels 5 to 13) vs the bridge's tiles for the same area (all zooms, from stars) | target <= 0.5 x; acceptable <= 1.0 x; above that, report and discuss | S4 |
| C8 | viewer | MapLibre 6.11.1 and the current 6.x: terrain and hillshade draw with no console error; Yotei crater and gullies recognisable beside the bridge; no visible tile seams; time to first terrain tile recorded | all yes (visual items judged by Hidenori) | S1 / S4 |
| C9 | coast (Y7), on the two coastal pilots | see C9a to C9f below | frozen as `criteria-v2`; results in `reports/C9.md` (2026-12-22): sea fine for S and B, not for A; C9c and C9e not met | coastal pilots |
| C10 | encode/decode round trip | our v2 tiles decode with the plugin's own decoder (`dem.ts`) to exactly the values our encoder expects | exact (integer arithmetic) | S2 |

Notes: the comparison in C6 differs by design in two ways (the bridge went through Web Mercator and lossy WebP at 0.87 m
pixels; Yotei has 1.55 m pixels and a different encoder), so a floor of a few decimetres on steep ground is expected;
the thresholds allow for it. C7 counts only the pilot area, not the whole of Hokkaido. If the bridge's per-area bytes cannot
be measured from stars tiles, C7 is reported as an estimate and says so.

### C9 coast: FROZEN 2026-12-22 by Hidenori, tag `criteria-v2` (drafted the same day, before any C9 number)

Written after the coastal bundles were built and before any C9 number was computed. What had been looked at by then:
the input counts of the two sites, the height distribution of the GLO-30 (`sea`) tier at them (98 % of its pixels are
exactly 0 m; the rest are rocks, ships, land gaps), and the byte sizes of the six bundles. No rendered or decoded sea value.

Sites (centres approximate, only checked to contain land and sea): `chikyu` = Cape Chikyu, Muroran (140.9830 E, 42.3130 N,
+-3.5 km, 85 tiles; 1 m 0.9 M px, 5 m 8.5 M, 10 m 0.04 M, sea 12.9 M); `shiripa` = Mt. Shiripa, Yoichi (140.7250 E,
43.2200 N, +-3.5 km, 78 tiles; 1 m 17 M, 5 m 0.01 M, 10 m 0.03 M, sea 3.4 M). Variants (Y7, `tools/derive_variant.py`):
**S** the sea tier as is (what the bridge does); **A** sea-tier pixels at or below 2 m are invalid; **B** as A, plus invalid
sea within 500 m of valid data becomes valid 0 m. Pyramid threshold for the coastal sites: a parent pixel is valid when at
least 1 of its 4 children is (`YOTEI_MINCHILD=1`), not 2 as in the Yotei pilot, so that the coast does not shrink by half a
pixel per level; this deviates from the pilot's rule and was approved by Hidenori with the criteria (Y11).

How it is measured: the plugin (`DemArchive`, as built, in Node) builds the Web Mercator Terrarium tiles that MapLibre
would receive, at z12 and z14 (7 m pixels at z14), for the whole site. "Truth" is variant S's float grid at the same pixel
centres. Sea region = pixels whose truth comes from the sea tier and is <= 2 m; land = the rest. Distance to land is taken
from truth. All of this is independent of the variant being tested.

| # | metric | accept |
|---|---|---|
| C9a | sea flatness: rendered height in the sea region more than 50 m from land | >= 99.9 % of pixels within 1 m of 0; maximum <= 5 m |
| C9b | coastal band: sea region within 50 m of land | p99 of \|height\| <= 3 m (a gradual rise to the shore is allowed, a bleed of 100 m land heights is not) |
| C9c | land not damaged: land pixels, rendered vs truth | rms <= 0.5 m, p99 <= 3 m, none > 10 m (as C6) |
| C9d | no wall: for every sea pixel more than 50 m from land, the largest step to a neighbour | <= 3 m |
| C9e | tier seams on land (1 m to 5 m at `chikyu`, 5 m to 10 m where present): mean step across the boundary / mean step inside | <= 1.5 (as C5); on S only, the variants share the land |
| C9f | viewer: MapLibre 6.11.1, oblique view at the coast of each site, variants S, A, B | no vertical wall of sea water, judged by Hidenori; S is expected to be the reference for the D180/D182 symptom |

Choice rule: A if A meets C9a to C9d and C9f; otherwise B if B does; otherwise report, and S or a mixed rule is a new
decision. Sizes (already seen: 2.2 / 2.1 / 2.2 MB at `chikyu`, 5.7 / 5.6 / 5.7 MB at `shiripa`) are not a criterion. A
bundle ending at the sea needs no skirt; what happens at an edge over land was settled in S1 (a wall to 0 m) and is not
repeated here.

## 5. Phases

0. Measure (done).
1. Spikes S1 to S5.
2. Pilot around Yotei (S4), then freeze the format and the finest Norder (Y4).
   An independent review of the plan and the pilot result comes before phase 3.
3. Shiribeshi (about 1/20 of Hokkaido), to find scale problems.
4. All of Hokkaido, from the snapshot of the inputs.
5. Publication and the question of Japan-wide scope: not planned yet.

## 5a. Plan for the two weeks from 2026-12-23

Under Y8 (v2, own code only). Needs no `hpxd` v3/v4.

Week 1, float grids only: S3 resampler (checked against `vendor/healpix.ts` and SPEC section 5); the
Yotei pilot area (about 20 km square, about 630 tiles at Norder 13) as float32 grids; levels 5 to 13 by
2x2 means; comparison with the bridge at z15 (stars); the sea comparison of Y7 at float level; draft and
freeze the acceptance criteria (section 4) before looking at S4 results.

Week 2, `hpxd` v2: encoder from the CC0 plugin code; round trip with the plugin's decoder; `face1.pmtiles`
and `index.json`; S1 with MapLibre 6.11.1 and the current 6.x on our own pilot bundle, served locally;
size per level; list of open format questions. The ortho-earth viewer is on hold (Y8), and so is the
check whether ortho-earth reads v2; both can be resumed later.

Possible later coastal test areas (Hidenori, 2026-12-22): Cape Chikyu (Muroran), Mt. Shiripa (Yoichi), or the coast
south or north of Yotei; expand only after the current area gives enough confidence.

Inputs: the pilot needs a few hundred source files, read from `source-store` read-only; the 80 GB
snapshot of Y2 is not needed yet.

## 6. Risks

- `hpxd` is a moving target (v1 to v4 within weeks) and lossy; readers lag writers.
- A compatible encoder may exist only under GPL-3.0 (ortho-earth).
- The browser path re-projects to Mercator at view time (a second resampling); the native HEALPix plane
  draws shapes stretched. Neither replaces the bridge's viewer.
- The finest Norder 13 is 1.5x coarser than the 1 m source.
- Shared machine: 2go needs the CPU, memory and I/O of slate; Yotei yields.
- Coverage edges: sea fill (GLO-30 gaps, "wall" artefacts) and cells that are partly outside the data.

## 7. Interfaces with the neighbouring projects

- mapterhorn-japan-bridge (this machine, `/Volumes/Migrate-2025-04/github/mapterhorn-japan-bridge`):
  owns `source-store` and the 2go run. Yotei reads, never writes, there.
- EqualTiles (`kenjiyoshidahome2026-bit/equaltiles`): owns the SPEC; questions go to its issues.
- maplibre-gl-equaltiles (`yuiseki`), ortho-earth: readers of the bundle; format questions go to them.
