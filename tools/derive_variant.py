# Y7 variants of the sea at a coastal site, derived from the full-tier float grids of work_<site>/n13 (lineage 4 = sea tier,
# Copernicus GLO-30). Writes work_<site>_<v>/n13 for v in S, A, B (and copies the inventory) so the usual pyramid / build
# tools run on them with YOTEI_SITE=<site>_<v>. Tiles with no valid pixel are not written.
#   S: as the bridge does: the sea tier is used as is.
#   A: sea-tier pixels at or below SEA_MAX_M (2 m) become invalid (rocks and land gaps above 2 m stay).
#   B: as A, but invalid sea within NEAR_M (500 m) of valid data becomes valid 0 m.
# Run: /opt/homebrew/bin/python3 -I tools/derive_variant.py <site> < /dev/null
import json, os, shutil, sys, glob
import numpy as np
from osgeo import gdal
gdal.UseExceptions()
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
site = sys.argv[1]
SEA_MAX_M, NEAR_M, PIX_M = 2.0, 500.0, 1.55
W = 512
src = os.path.join(root, f"work_{site}", "n13")
tiles = sorted(tuple(map(int, os.path.basename(f).split(".")[0].split("_"))) for f in glob.glob(os.path.join(src, "*.h.npy")))
ix0, iy0 = min(t[0] for t in tiles), min(t[1] for t in tiles)
nx, ny = max(t[0] for t in tiles) - ix0 + 1, max(t[1] for t in tiles) - iy0 + 1
H = np.full((ny * W, nx * W), np.nan, dtype=np.float32); L = np.zeros((ny * W, nx * W), dtype=np.uint8)
for ix, iy in tiles:
    sl = (slice((iy - iy0) * W, (iy - iy0 + 1) * W), slice((ix - ix0) * W, (ix - ix0 + 1) * W))
    H[sl] = np.load(os.path.join(src, f"{ix}_{iy}.h.npy")); L[sl] = np.load(os.path.join(src, f"{ix}_{iy}.l.npy"))
sea = (L == 4) & (H <= SEA_MAX_M)
HA = H.copy(); HA[sea] = np.nan
land = (~np.isnan(HA)).astype(np.uint8)
mem = gdal.GetDriverByName("MEM")
a = mem.Create("", land.shape[1], land.shape[0], 1, gdal.GDT_Byte); a.GetRasterBand(1).WriteArray(land)
d = mem.Create("", land.shape[1], land.shape[0], 1, gdal.GDT_Float32)
maxpx = int(NEAR_M / PIX_M) + 5
gdal.ComputeProximity(a.GetRasterBand(1), d.GetRasterBand(1), ["VALUES=1", "DISTUNITS=PIXEL", f"MAXDIST={maxpx}", "NODATA=99999"])
prox = d.GetRasterBand(1).ReadAsArray()
HB = HA.copy(); near = sea & (prox <= NEAR_M / PIX_M); HB[near] = 0.0
stats = {}
for v, arr in (("S", H), ("A", HA), ("B", HB)):
    out = os.path.join(root, f"work_{site}_{v}", "n13"); shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
    n = 0
    for ix, iy in tiles:
        t = arr[(iy - iy0) * W:(iy - iy0 + 1) * W, (ix - ix0) * W:(ix - ix0 + 1) * W]
        if np.isnan(t).all():
            continue
        np.save(os.path.join(out, f"{ix}_{iy}.h.npy"), t.copy()); n += 1
    shutil.copyfile(os.path.join(root, "documentation", "reports", f"{site}_inventory.json"), os.path.join(root, "documentation", "reports", f"{site}_{v}_inventory.json"))
    stats[v] = {"tiles_written": n, "valid_pixels": int((~np.isnan(arr)).sum())}
stats["pixels"] = {"sea_tier_le_2m": int(sea.sum()), "sea_made_valid_zero_B": int(near.sum()), "mosaic": list(H.shape)}
print(json.dumps(stats))
