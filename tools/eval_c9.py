# C9a to C9e (criteria-v2, PLAN.md section 4) for one coastal site. Uses the Mercator tiles the plugin built
# (tools/plugin_tiles.mjs, work/mtiles/<site>_<variant>_o<offset>/<z>/<x>/<y>.png) and variant S's float grid (work_<site>/n13)
# as truth. Pixels within 100 m of a pixel where the truth is missing (the edge of the data rectangle) are left out of the
# sea metrics, because the distance to land is unknown there.
# Run: /opt/homebrew/bin/python3 -I tools/eval_c9.py <site> < /dev/null
import glob, json, os, sys
import numpy as np
from osgeo import gdal
gdal.UseExceptions()
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import importlib.util as iu
sp = iu.spec_from_file_location("eq", os.path.join(root, "tools", "eqhealpix.py")); eq = iu.module_from_spec(sp); sp.loader.exec_module(eq)
site = sys.argv[1]
W, ORDER = 512, 13
src = os.path.join(root, f"work_{site}", "n13")
tiles = sorted(tuple(map(int, os.path.basename(f).split(".")[0].split("_"))) for f in glob.glob(os.path.join(src, "*.h.npy")))
ix0, iy0 = min(t[0] for t in tiles), min(t[1] for t in tiles)
nx, ny = max(t[0] for t in tiles) - ix0 + 1, max(t[1] for t in tiles) - iy0 + 1
H = np.full((ny * W, nx * W), np.nan, np.float32); L = np.zeros((ny * W, nx * W), np.uint8)
for ix, iy in tiles:
    sl = (slice((iy - iy0) * W, (iy - iy0 + 1) * W), slice((ix - ix0) * W, (ix - ix0 + 1) * W))
    H[sl] = np.load(os.path.join(src, f"{ix}_{iy}.h.npy")); L[sl] = np.load(os.path.join(src, f"{ix}_{iy}.l.npy"))


def read_png(f):
    a = gdal.Open(f).ReadAsArray().astype(np.float64)
    return a[0] * 256 + a[1] + a[2] / 256 - 32768


def mosaic(tag, z):
    fs = glob.glob(os.path.join(root, "work", "mtiles", tag, str(z), "*", "*.png"))
    xs = sorted({int(os.path.basename(os.path.dirname(f))) for f in fs}); ys = sorted({int(os.path.basename(f)[:-4]) for f in fs})
    first = read_png(fs[0]); T = first.shape[0]
    M = np.zeros((len(ys) * T, len(xs) * T))
    for f in fs:
        x = int(os.path.basename(os.path.dirname(f))); y = int(os.path.basename(f)[:-4])
        M[(y - ys[0]) * T:(y - ys[0] + 1) * T, (x - xs[0]) * T:(x - xs[0] + 1) * T] = read_png(f)
    return M, xs[0], ys[0], T


def truth_on(z, x0, y0, shape, T):
    n = 2.0 ** z
    rows, cols = np.mgrid[0:shape[0], 0:shape[1]]
    X = (x0 * T + cols + 0.5) / (T * n); Y = (y0 * T + rows + 0.5) / (T * n)
    lon = X * 360 - 180; lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * Y))))
    face, x, y = eq.lonlat_to_xyf(lon, lat)
    gx = np.floor(x * 2 ** ORDER * W).astype(np.int64) - ix0 * W; gy = np.floor(y * 2 ** ORDER * W).astype(np.int64) - iy0 * W
    ok = (face == 1) & (gx >= 0) & (gx < H.shape[1]) & (gy >= 0) & (gy < H.shape[0])
    t = np.full(shape, np.nan); l = np.zeros(shape, np.uint8)
    t[ok] = H[gy[ok], gx[ok]]; l[ok] = L[gy[ok], gx[ok]]
    ground = 156543.03392 * 256 / T / n * np.cos(np.radians(lat))      # m per pixel
    return t, l, float(ground.mean())


def dist_to(mask, px_m):
    mem = gdal.GetDriverByName("MEM")
    a = mem.Create("", mask.shape[1], mask.shape[0], 1, gdal.GDT_Byte); a.GetRasterBand(1).WriteArray(mask.astype(np.uint8))
    d = mem.Create("", mask.shape[1], mask.shape[0], 1, gdal.GDT_Float32)
    gdal.ComputeProximity(a.GetRasterBand(1), d.GetRasterBand(1), ["VALUES=1", "DISTUNITS=PIXEL", "NODATA=1e9"])
    return d.GetRasterBand(1).ReadAsArray() * px_m


def step_max(R, region, valid):
    """largest absolute step from each region pixel to its 4 neighbours (valid pairs only)"""
    out = np.zeros(R.shape)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        S = np.roll(R, (dy, dx), (0, 1)); V = np.roll(valid, (dy, dx), (0, 1))
        s = np.abs(R - S); s[~V] = 0
        out = np.maximum(out, s)
    return out[region]


res = {}
VARIANTS = os.environ.get("C9_VARIANTS", "S,A,B").split(",")   # S must come first
for z in (12, 14):
    for off in [int(o) for o in os.environ.get("C9_OFFSETS", "0,-1").split(",")]:
        R = {v: mosaic(f"{site}_{v}_o{off}", z) for v in VARIANTS}
        _, x0, y0, T = R["S"]
        shape = R["S"][0].shape
        t, l, px = truth_on(z, x0, y0, shape, T)
        valid = ~np.isnan(t)
        sea = valid & (l == 4) & (t <= 2.0)
        land = valid & ~sea
        d_land = dist_to(land, px)
        d_bad = dist_to(~valid, px)
        keep = d_bad > 100.0
        far = sea & (d_land > 50.0) & keep
        near = sea & (d_land <= 50.0) & keep
        for v in VARIANTS:
            M = R[v][0]
            r = {"px_m": round(px, 2), "far_px": int(far.sum()), "near_px": int(near.sum()), "land_px": int(land.sum())}
            a = np.abs(M[far])
            r["C9a_frac_within_1m"] = float((a <= 1.0).mean()); r["C9a_max"] = float(a.max()) if a.size else None
            b = np.abs(M[near]); r["C9b_p99"] = float(np.percentile(b, 99)) if b.size else None; r["C9b_max"] = float(b.max()) if b.size else None
            e = (M - t)[land]
            r["C9c_rms"] = float(np.sqrt(np.mean(e ** 2))); r["C9c_p99"] = float(np.percentile(np.abs(e), 99)); r["C9c_max"] = float(np.abs(e).max())
            r["C9d_max_step"] = float(step_max(M, far, valid | np.zeros_like(valid)).max()) if far.any() else None
            # post-hoc information, NOT the frozen C9c: land pixels at least 100 m from the data edge and not on steep truth
            # (largest 3 x 3 range in the truth below 10 m)
            mx = t.copy(); mn = t.copy()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    sh = np.roll(t, (dy, dx), (0, 1)); mx = np.fmax(mx, sh); mn = np.fmin(mn, sh)
            calm = land & keep & ((mx - mn) < 10.0)
            ec = (M - t)[calm]
            r["info_C9c_calm_inland_rms"] = float(np.sqrt(np.mean(ec ** 2))); r["info_C9c_calm_inland_p99"] = float(np.percentile(np.abs(ec), 99)); r["info_C9c_calm_inland_max"] = float(np.abs(ec).max()); r["info_calm_px"] = int(calm.sum())
            if v != "S":
                dd = (M - R["S"][0])[land]; r["land_A_or_B_minus_S_rendered_rms"] = float(np.sqrt(np.mean(dd ** 2)))
            if v == "S":      # where is the worst land difference, and how rough is the truth under that pixel?
                ee = np.where(land, np.abs(M - t), 0); j = np.unravel_index(np.argmax(ee), ee.shape)
                lon_lat = None
                n_ = 2.0 ** z; Xw = (x0 * T + j[1] + 0.5) / (T * n_); Yw = (y0 * T + j[0] + 0.5) / (T * n_)
                lon_ = Xw * 360 - 180; lat_ = float(np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * Yw)))))
                fc, xx, yy = eq.lonlat_to_xyf(np.array([lon_]), np.array([lat_]))
                gx = int(np.floor(xx[0] * 2 ** ORDER * W)) - ix0 * W; gy = int(np.floor(yy[0] * 2 ** ORDER * W)) - iy0 * W
                blk = H[max(gy - 3, 0):gy + 4, max(gx - 3, 0):gx + 4]
                r["worst_land_diff"] = {"lon": round(lon_, 5), "lat": round(lat_, 5), "truth": float(t[j]), "rendered": float(M[j]), "truth_range_in_7x7_px_block": float(np.nanmax(blk) - np.nanmin(blk)), "dist_to_sea_m": float(dist_to(sea, px)[j]), "dist_to_data_edge_m": float(d_bad[j])}
            res[f"z{z}_off{off}_{v}"] = r

# C9e on the float grid of S: steps across a tier boundary and inside, land only
land13 = (~np.isnan(H)) & ~((L == 4) & (H <= 2.0))
e = {}
for t1, t2 in ((1, 2), (2, 3), (1, 3)):   # lineage codes: 1 = 1 m, 2 = 5 m, 3 = 10 m, 4 = sea
    cross, inside = [], []
    for ax in (0, 1):
        a = H[:-1] if ax == 0 else H[:, :-1]; b = H[1:] if ax == 0 else H[:, 1:]
        la = L[:-1] if ax == 0 else L[:, :-1]; lb = L[1:] if ax == 0 else L[:, 1:]
        ma = (land13[:-1] if ax == 0 else land13[:, :-1]) & (land13[1:] if ax == 0 else land13[:, 1:])
        s = np.abs(a - b)
        cross.append(s[ma & (((la == t1) & (lb == t2)) | ((la == t2) & (lb == t1)))])
        inside.append(s[ma & (la == lb) & ((la == t1) | (la == t2))])
    c, i = np.concatenate(cross), np.concatenate(inside)
    e[f"{t1}|{t2}"] = {"boundary_pairs": int(c.size), "mean_cross": float(c.mean()) if c.size else None, "mean_inside": float(i.mean()) if i.size else None,
                      "ratio": float(c.mean() / i.mean()) if c.size >= 1000 else None}
res["C9e"] = e
json.dump(res, open(os.path.join(root, "documentation", "reports", f"C9_{site}{os.environ.get('C9_SUFFIX', '')}.json"), "w"), indent=1)
for k, v in res.items():
    print(k, json.dumps({a: (round(b, 4) if isinstance(b, float) else b) for a, b in v.items()}) if k != "C9e" else json.dumps(v))
