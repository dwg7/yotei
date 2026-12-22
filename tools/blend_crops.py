# Hillshade crops of the finest level for judging the seams: one row per place, panels: tiers (lineage), no blend,
# blend without a cap, blend with a 10 m cap. The images are in face coordinates, so up is not north (about 45 degrees).
# Run: .venv/bin/python -I tools/blend_crops.py < /dev/null   (needs work_<site>, work_<site>_F and work_<site>_F10)
import glob, os, importlib.util as iu
import numpy as np
from osgeo import gdal
gdal.UseExceptions()
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sp = iu.spec_from_file_location("eq", os.path.join(root, "tools", "eqhealpix.py")); eq = iu.module_from_spec(sp); sp.loader.exec_module(eq)
W, N, PIX = 512, 384, 1.55
PLACES = [("shiripa", 140.74537, 43.23492, "shiripa cliff, 10 m against 5 m and 1 m"), ("chikyu", 140.94204, 42.32264, "chikyu cliff, 10 m against 5 m"),
          ("chikyu", 140.96438, 42.33105, "chikyu, 1 m against 5 m")]
COL = np.array([[0, 0, 0], [230, 120, 60], [70, 140, 200], [90, 170, 90], [200, 200, 215]], dtype=np.uint8)   # none, 1m, 5m, 10m, sea


def crop(d, name, ix0, iy0, cx, cy, dtype, fill):
    a = np.full((N, N), fill, dtype)
    for ty in range((cy - N // 2) // W, (cy + N // 2) // W + 1):
        for tx in range((cx - N // 2) // W, (cx + N // 2) // W + 1):
            f = os.path.join(d, f"{ix0 + tx}_{iy0 + ty}.{name}.npy")
            if not os.path.exists(f):
                continue
            y0, x0 = ty * W - (cy - N // 2), tx * W - (cx - N // 2)
            ys, xs = slice(max(y0, 0), min(y0 + W, N)), slice(max(x0, 0), min(x0 + W, N))
            a[ys, xs] = np.load(f)[ys.start - y0:ys.stop - y0, xs.start - x0:xs.stop - x0]
    return a


def shade(h):
    mem = gdal.GetDriverByName("MEM").Create("", N, N, 1, gdal.GDT_Float32)
    mem.SetGeoTransform((0, PIX, 0, 0, 0, -PIX))
    mem.GetRasterBand(1).WriteArray(np.nan_to_num(h[::-1]))
    hs = gdal.DEMProcessing("", mem, "hillshade", format="MEM", computeEdges=True)
    return np.repeat(hs.GetRasterBand(1).ReadAsArray()[None], 3, axis=0)


rows = []
for site, lon, lat, label in PLACES:
    d = os.path.join(root, f"work_{site}", "n13")
    tiles = [tuple(map(int, os.path.basename(f).split(".")[0].split("_"))) for f in glob.glob(os.path.join(d, "*.h.npy"))]
    ix0, iy0 = min(t[0] for t in tiles), min(t[1] for t in tiles)
    face, x, y = eq.lonlat_to_xyf(np.array([lon]), np.array([lat]))
    cx, cy = int(x[0] * 2 ** 13 * W) - ix0 * W, int(y[0] * 2 ** 13 * W) - iy0 * W
    l = crop(d, "l", ix0, iy0, cx, cy, np.uint8, 0)
    panels = [COL[l[::-1]].transpose(2, 0, 1)]
    for sfx in os.environ.get("CROP_SET", ",_F,_F10").split(","):
        panels.append(shade(crop(os.path.join(root, f"work_{site}{sfx}", "n13"), "h", ix0, iy0, cx, cy, np.float32, np.nan)))
    sep = np.full((3, N, 6), 255, np.uint8)
    row = [panels[0]]
    for pn in panels[1:]:
        row += [sep, pn]
    rows.append(np.concatenate(row, axis=2).astype(np.uint8))
    print(label)
img = np.concatenate([np.concatenate([r, np.full((3, 10, r.shape[2]), 255, np.uint8)], axis=1) for r in rows], axis=1)
d = gdal.GetDriverByName("MEM").Create("", img.shape[2], img.shape[1], 3, gdal.GDT_Byte)
for b in range(3):
    d.GetRasterBand(b + 1).WriteArray(img[b])
gdal.GetDriverByName("PNG").CreateCopy(os.path.join(root, "work", "shots", os.environ.get("CROP_OUT", "seam_crops.png")), d)
