# Size and time of Norder 9 tiles made from GLO-30 alone, on a few sample cells (for the pole-to-pole strip).
# Also: a tile encoded again against another parent decodes to the same values (so Japan can be taken over from japan.equat).
#   .venv/bin/python -I tools/strip_measure.py <folder holding N43_00_E132.tif, S06_00_E147.tif, S37_00_E148.tif, S78_00_E139.tif>
# (GLO-30 cells from s3://copernicus-dem-30m, renamed). Numbers in documents/PLAN-strip.md.
import sys, time, numpy as np
sys.path.insert(0, 'tools')
import eqhealpix as eq, hpxd2 as hx
from osgeo import gdal
W, N, D = 512, 9, 4
folder = sys.argv[1]
def tile(a, gt, face, ix, iy, order, ss=2):
    n = W * ss; c = (np.arange(n) + 0.5) / ss - 0.5
    C, R = np.meshgrid(c, c)
    lon, lat = eq.pixel_lonlat(order, face, ix, iy, W, C, R)
    x = (lon - gt[0]) / gt[1] - 0.5; y = (lat - gt[3]) / gt[5] - 0.5
    x = np.clip(x, 0, a.shape[1] - 1.001); y = np.clip(y, 0, a.shape[0] - 1.001)
    i, j = y.astype(int), x.astype(int); fy, fx = y - i, x - j
    v = (a[i, j] * (1 - fx) + a[i, j + 1] * fx) * (1 - fy) + (a[i + 1, j] * (1 - fx) + a[i + 1, j + 1] * fx) * fy
    return v.reshape(W, ss, W, ss).mean((1, 3)).astype(np.float32)
for name in ("N43_00_E132", "S06_00_E147", "S37_00_E148", "S78_00_E139"):
    g = gdal.Open(f"{folder}/{name}.tif"); a = g.ReadAsArray().astype(np.float64); gt = g.GetGeoTransform()
    w, n_, e, s = gt[0], gt[3], gt[0] + gt[1] * g.RasterXSize, gt[3] + gt[5] * g.RasterYSize
    # Norder 8 tiles whose four children lie inside the cell
    lo, la = np.meshgrid(np.linspace(w, e, 60), np.linspace(s, n_, 60))
    f, x, y = eq.lonlat_to_xyf(lo.ravel(), la.ravel())
    inside = []
    for t in sorted({(int(a_), int(b), int(c)) for a_, b, c in zip(f, x * 256, y * 256)}):
        g5 = np.linspace(0, W - 1, 9); C, R = np.meshgrid(g5, g5)
        tl, ta = eq.pixel_lonlat(8, t[0], t[1], t[2], W, C, R)
        if (tl > w).all() and (tl < e).all() and (ta > s).all() and (ta < n_).all():
            inside.append(t)
    pick = inside[::max(1, len(inside) // 3)][:3]
    sizes, secs, same = [], [], []
    for face, px, py in pick:
        kids = []
        for k in range(4):
            t0 = time.time()
            kids.append(tile(a, gt, face, 2 * px + (k & 1), 2 * py + (k >> 1), N)); secs.append(time.time() - t0)
        h = np.full((W, W), np.nan, np.float32)
        for k, kid in enumerate(kids):
            h[(k >> 1) * 256:(k >> 1) * 256 + 256, (k & 1) * 256:(k & 1) * 256 + 256] = kid.reshape(256, 2, 256, 2).mean((1, 3))
        _, pf, pv, _ = hx.encode_tile(h, 0, D)
        for k, kid in enumerate(kids):
            t0 = time.time(); st, fill, valid, _ = hx.encode_tile(kid, 0, D, (pf, pv), k); secs[k - 4] += time.time() - t0
            sizes.append(len(st))
            _, again, _, _ = hx.encode_tile(fill, 0, D, (pf + 7.25, pv), k)    # another parent
            same.append(np.array_equal(again, fill))
    if not sizes: print(name, "no Norder 8 tile lies wholly inside this cell", a.shape); continue
    print(f"{name}: cell pixels {a.shape[1]}x{a.shape[0]}, heights {a.min():.0f}..{a.max():.0f}; {len(sizes)} tiles: "
          f"{np.mean(sizes)/1e3:.0f} kB mean (min {min(sizes)/1e3:.0f}, max {max(sizes)/1e3:.0f}), "
          f"{np.mean(secs):.2f} s a tile on one core; re-encoded against another parent, same values: {sum(same)}/{len(same)}", flush=True)
