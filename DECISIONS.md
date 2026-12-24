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
