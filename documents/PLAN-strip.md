# Plan: Tasuki, the strip from pole to pole

Status 2027-01-01: range, steps and name decided; the first trial (T2) is done; nothing published. Asked for by Hidenori: a Yotei over a
range of longitude that holds Japan well, from the North Pole to the South Pole, with mapterhorn's list of sources; in
Japan the same as `japan.equat`. Then eastwards to 180 degrees, then westwards.

## 1. Extent

Proposed: **120°E to 155°E**, 90°S to 90°N. Japan (122.85°E to 154.02°E) lies inside with a margin; Taiwan's east, Korea,
the Russian Far East, New Guinea, eastern Australia with Tasmania and a sector of Antarctica come with it.

| range | GLO-30 land cells (of 26,450; measured on Copernicus' tile list) |
|---|---|
| 120 to 155°E | 3,145 |
| 120 to 180°E (the eastward step) | 4,175 |
| 90 to 180°E | 7,245 |

## 2. Sources

- **Japan:** `japan.equat` itself. Nothing is resampled again, and the GSI source store is not needed.
- **Elsewhere, first:** Copernicus GLO-30 only, to Norder 9 (pixels of about 25 m). Public, no login.
- **Later layers,** from mapterhorn's catalogue (`source-catalog/`, `attribution.json`), in this range: `au5a` to `au5i`
  (5 m) and `autas` (2 m), CC BY; `aatw` (Taiwan, 20 m, Open Government Data Licence). `nz` belongs to the eastward step.
  Each is checked for licence, vertical datum and order against GLO-30 before it is used. Korea, China and Russia have
  GLO-30 only in that catalogue.

## 3. Taking Japan over

The file's coding is closed-loop: a tile is predicted from its decoded parent. Measured: with `tol` 0, decoded values
coded again against another parent decode to exactly the same values (36 of 36 tiles on three samples).

- A tile of `japan.equat` whose parent stays the same is copied byte for byte.
- A coarse tile that gains land abroad (where Japan's build holds 0 m or a point sample) is made again; its descendants
  are **coded again from their decoded values**, without loss.
- To be proven on a trial area (T2): every pixel with GSI data in the new file equals `japan.equat`.

## 4. Measured and estimated

Measured, Norder 9 from GLO-30 (2 x 2 samples a pixel, one core; `tools/strip_measure.py`):

| sample | 0.25 m steps (as in Japan) | 1 m steps |
|---|---|---|
| Primorye (43°N 132°E) | 142 kB a tile | 79 kB |
| south-east Australia (37°S 148°E) | 154 kB | 89 kB |
| New Guinea coast cell (6°S 147°E, mostly sea or flat) | 8 kB | 5 kB |

Coding took about 0.1 s a tile (0.2 s at 1 m steps). The Antarctic sample cell (78°S) held no Norder 8 tile whole and
is not measured.

Estimated:

- Norder 9 tiles with land in 120 to 155°E: about 140,000 (from a 10 x 10 sampling of each land cell).
- File: Japan's 46 GB and 15 to 28 GB abroad (0.25 m steps), or about 10 to 16 GB more (1 m steps). **About 60 to 75 GB.**
- GLO-30 to download: 35 to 100 GB.
- Computing: hours, not days. Downloading and uploading take longer than building. Upload through the other machine
  at the measured 8.5 to 11.5 MB/s: 2 to 2.5 h a leg.

## 5. What the code lacks

1. **Several base faces.** The tools assume face 1 alone. The range needs faces 1 (north), 5 and 6 (equator) and 9 (south).
   This is the largest change: planning, parents, the margin across face edges, bundling.
2. **Sampling GLO-30 cell by cell.** Above 50° the cells have fewer columns, down to 360 near the poles; one mosaic at one
   resolution, as `fill_outside.py` makes, is wrong there.
3. **A finest Norder that varies** (13 in Japan, 9 elsewhere): the viewer must take the coarser tile where there is no
   finer one. It does so in `japan` at the coast; to be tried over a large area.
4. **The poles.** The data can reach 90°; MapLibre's Mercator view ends near 85°. Its globe view with this plugin is not
   tried.
5. The sea has no GLO-30 cells: no finest tiles there, 0 m from the coarse levels.

## 6. Storage on the build machine

- Free on the work disk: 629 GiB (2027-01-01).
- The national build's finest grids (`work_japan/n13`, 837,487 grids of 1 MiB, about 880 GB) are still there. The strip
  does not need them. They can be made again only with the source store, whose disk does not mount at present: they are
  kept for now. Deleting them needs Hidenori's approval.
- The strip needs about 150 GB of Norder 9 grids, up to 100 GB of GLO-30 and 75 GB of output: **it fits without
  deleting anything**, with little to spare.
- From now on a build codes and drops the grids of a block before it starts the next, so that the disk holds blocks,
  not the whole area. This is needed before the eastward and westward steps.

## 7. Steps

| | what | done when |
|---|---|---|
| T1 | measurements of section 4 | done 2027-01-01, Antarctica excepted |
| T2 | trial: two blocks across Japan's edge (Tsushima and Busan): take over, GLO-30 abroad | done 2027-01-01, see section 11 |
| T3 | several faces: a trial across faces 1, 5, 6 and 9, and at both poles | done 2027-01-02, see section 12 |
| T4 | viewer: mixed finest Norder, globe, poles | done 2027-01-02, see section 13 |
| T5 | independent review of this plan and of T2 and T3 | before the full build (CLAUDE.md) |
| T6 | download GLO-30, build, check, publish (Hidenori's go) | |
| E1 | eastwards to 180°, with New Zealand's 1 m | |
| W1 | westwards, by ranges | |
| A1 | after Tasuki: a set for Asia and Africa (Y48) | |

## 8. With mapterhorn

The list of sources, their licences and their file lists are mapterhorn's; attribution follows each source. Corrections
found on the way (a wrong datum, a hole, a licence that has changed) are worth sending upstream; each message needs
Hidenori's approval.

## 9. The name

**Tasuki** (襷), `tasuki.equat`: a sash from pole to pole across the globe, and the sash handed on in a relay, as the
strip is handed east and then west. It is a product of Project Yotei.

## 10. Decided (Hidenori, 2027-01-01)

1. The range is 120 to 155°E.
2. Heights abroad are coded in steps of 1 m; Japan keeps its steps.
3. The name is Tasuki.
4. The first version is made from `japan.equat` and GLO-30 alone. The finer sources come later, each after its vertical
   datum and its step against GLO-30 are checked.

Open: publication terms abroad are GLO-30's; the Japanese part keeps GSI's and the Survey Act's. One file holds both.

## 11. Trial T2 (measured, `tools/strip.py`)

Two N7 blocks: northern Tsushima (46,62) and Busan (46,63), with their ancestors, from `japan.equat`'s tiles and five
GLO-30 cells.

- 2,236 tiles, 59.5 MB packed; 2,212 copied byte for byte, 8 coded again, 16 new; 15 s. `equat verify` and `check` pass.
- No tile of Japan from Norder 10 to 13 decodes otherwise than in the national file, and no pixel of Japan at Norder 9
  and coarser differs.
- Only the immediate children of a tile that changed need coding again: they decode to the same values, so that the
  tiles below them stay as they are.
- On the page, Busan's terrain, river and harbour are right.
- Not shown by this trial: a join on land (there is only sea between the two), other faces, the poles.
- **Found, for T4: the page paints water wrongly abroad from zoom 8.** It takes water from GSI's vector tiles there.
  Where they have no tile, the sea shows in the land colour; where a tile of theirs reaches abroad, its water lies over
  the land as a straight-edged block. Without the vector tiles (water by height) the same views are right. The page will
  need to know where Japan ends, or a water source for the world. The live page uses the same rule and shows Korea's
  coarse terrain from `japan.equat`, so it is likely affected too (not checked). Since then the page takes water from a
  tile set of the whole world (Y48).

## 12. Trial T3 (measured, `tools/strip.py`)

Eleven N7 blocks (face:x,y): 6:0,127, 6:18,98 (New Ireland), 9:127,125 (Biak), 5:127,28 and 1:0,28 (Mindanao, one on
each side of the edge between faces 5 and 1), 9:99,127 (Timor), 9:125,102 (New Guinea), 1:110,105 (New Siberia),
9:34,27 (Adélie Land), 9:0,0 (the South Pole) and 1:36,8 (Guam).

- 248 tiles on faces 1, 5, 6 and 9, 12.5 MB packed, 49 s. `equat verify` and `check` pass. No pixel of Japan differs.
- 199 random pixels abroad: none more than 2 m outside the range of the GLO-30 posts around it (worst 0.7 m).
- On a local copy of the page with wider bounds, terrain shows on all four faces, and the join between faces 5 and 1
  on Mindanao cannot be seen. One face edge on land was looked at, no other.
- The South Pole block decodes (highest point 2,954 m at 89.3°S) but was not seen: the page's Mercator view ends near
  85°. The block at 6:0,127 is all sea and has no tile of its own. There is no land at the North Pole; New Siberia is
  the northernmost block.
- **Found: a cell that had not been fetched was silently read as sea** (one cell of Mindanao in the first run).
  `strip.py` now takes the publisher's `tileList.txt` and stops when a listed cell is missing. The full build must keep
  this rule. T2 was run again with it: no cell was missing and the output is identical.
- For T4: the page keeps both the view and the terrain source inside Japan's bounds; both must follow the file's extent.

## 13. Viewer T4 (measured, local page)

- The page now takes its bounds from the file's header. A file spanning more than 90 degrees of latitude is shown as a
  globe and the view is not held inside the bounds. `japan.equat` is shown as before: nine views of the new build and of
  the live page had no differing pixel.
- Tried with the blocks of T2 and T3 in one file (2,505 tiles): Japan's finest (Norder 13) and abroad (Norder 9) show in
  one view without holes; where a tile has no finer child the plugin reads the coarser one.
- **Limit: nothing is drawn beyond 85.05 degrees.** The page draws Web Mercator tiles. The file holds the data to the
  poles; MapLibre stretches the last row over the caps.
- Outside the bounds there is no height. Where no terrain tile is asked for, the page shows its own grey tone there, not
  the colour of water. At low zoom a terrain tile reaches beyond the bounds and shows flat land, which is right in shape.
- Still written for Japan alone, to change at publication: the page's text, views, overview and `DATA`.

