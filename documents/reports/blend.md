# Seam blending between the GSI tiers (2026-12-22, C9e)

`tools/blend.py`, after `tools/resample.py --layers`. The finer tier is never changed. Outside its edge the coarser data
is shifted to meet it (offset = finer minus coarser at the finer tier's edge pixels, fading to zero over 64 pixels,
about 100 m), 10 m under 5 m first, then that under 1 m. The sea tier is never changed. This differs from the bridge
(D180), which blurs both sides. numpy and scipy (local `.venv`, not in git). Numbers: `reports/blend_<site>_F*.json`,
crops `work/shots/seam_crops.png` (tiers; no blend; no cap; 10 m cap), from `tools/blend_crops.py`.

## Invariants (both sites, with and without a cap)

The layered resampling reproduces the earlier composite; 1 m pixels, sea pixels and the invalid mask are bit for bit
unchanged; nothing changes farther than 64 pixels from a finer tier; tile by tile (with a 384 px halo) equals one pass
over the whole mosaic. The pyramid and the bundle build run on the result; bundle sizes are unchanged (2.2 and 5.7 MB).
About 0.1 s per tile.

## C9e (frozen: mean step across a tier boundary / mean step inside <= 1.5)

| site, boundary | before | blend, no cap | blend, 10 m cap |
|---|---|---|---|
| chikyu 1 m, 5 m | 4.34 | 1.13 | 1.19 |
| chikyu 5 m, 10 m | 15.18 | 1.89 | 5.09 |
| shiripa 1 m, 5 m | 2.86 | 1.56 | 1.65 |
| shiripa 5 m, 10 m | 15.76 | 1.98 | 7.94 |
| shiripa 1 m, 10 m | 22.64 | 2.74 | 11.62 |

**C9e is still not met**: one of five passes without a cap. Median steps across the boundaries are 0.06 to 0.44 m;
what is left is a tail (p99 2 to 15 m). One known cause: some finer edge pixels have no coarser data under them (up to
148 per site and tier pair), so no offset can be taken there. The ratio also depends on its denominator: distorting the
coarse side raises the "inside" step and lowers the ratio.

## The cap is a choice (decided 2026-12-23: 10 m, Y13)

Offsets are large at sea cliffs, where the tiers disagree by up to 172 m (10 m data, from contours, against the laser
data). Without a cap the coarse data within 100 m of the edge is bent by that much: 6,400 (chikyu) and 7,500 (shiripa)
pixels change by more than 10 m, at most 62 and 176 m. With a 10 m cap (twice the stated accuracy of DEM10B) the real
disagreement stays as a step, the changes stay within 20 m (two passes), and C9e is worse at the 10 m boundaries.

## Other observations

- The first setting (offset turning smooth over 16 pixels) drew comb-like streaks next to a boundary; 4 pixels removes
  most of them, with C9e practically unchanged. Chosen by looking at the crops.
- An earlier numpy-only version (approximate nearest pixel) differed from the scipy version by up to 31 to 82 m at a
  few cliff pixels: where neighbouring edge offsets differ a lot, the result depends strongly on which is nearest.
- Not done: viewing the blended bundles in MapLibre; the Yotei pilot is all 1 m, so blending does not change it.

## After the coastal fringe rule (2026-12-23, Y15)

10 m pixels moved to the sea tier: 36,942 (chikyu, 2,003 left) and 30,130 (shiripa, 241 left). Invariants hold.
C9e with the 10 m cap and the rule: chikyu 1 m, 5 m 1.19; 5 m, 10 m 0.12 (529 pairs, under the 1000 the frozen rule
needs); shiripa 1 m, 5 m 1.65; 5 m, 10 m 27 pairs and 1 m, 10 m 5 pairs (not measurable). So the only measurable
value outside 1.5 is shiripa 1 m, 5 m.

## Final build (2026-12-23)

`tools/make_area.sh` output, `tools/check_blend.py final_chikyu` and `final_shiripa`: all invariants (I0, I1, I2, I4)
hold; C9e after blending is 1.19 (1m|5m, chikyu) and 1.65 (1m|5m, shiripa); 36,942 and 30,130 fringe pixels of 10 m
data take the sea value (Y15). At shiripa some of those were high ground at the sea cliff in the 10 m data (changes up
to about 100 m); where finer data is next to it, that is the accepted cost in Y15.

## Sea clamp in the coastal fringe (Y22, 2026-12-23)

`check_blend.py` after adding it: I0, I1, I2 and I4 hold, no sea pixel changes other than being set to 0 m;
`sea_px_set_to_0` 225,346 (chikyu), 52,300 (shiripa). C9e ratios unchanged (1.19, 1.65).
