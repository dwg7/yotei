# C6 (criteria-v1): Yotei Norder-13 heights vs the bridge's z16 heights averaged over the same pixel footprint.
# Each Yotei pixel's footprint = the ss x ss sub-sample positions of resample.py; at each the bridge's decoded Terrarium
# surface (z16, bilinear) is read and the samples are averaged. Compares the float grids in work/n13 (pre-coding);
# the decoded-bundle comparison is repeated once the encoder exists.
# Run: /opt/homebrew/bin/python3 -I tools/compare_bridge.py --workers 4 < /dev/null
import argparse, glob, importlib.util, json, math, os, time
import numpy as np
from osgeo import gdal
gdal.UseExceptions()
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def load(name):
    sp = importlib.util.spec_from_file_location(name, os.path.join(root, "tools", name + ".py"))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
eq = load("eqhealpix")
Z, TS, W, SS = 16, 512, 512, 3
BIN, NBIN = 0.005, 4000            # |diff| histogram: 5 mm bins up to 20 m
CLASSES = [(0, 0.5), (0.5, 2), (2, 5), (5, 1e9)]   # local relief (max - min over 3x3) of our grid, metres
mosaic_path = os.path.join(root, "work", "bridge_mosaic.f32")

def tiles_range():
    xs, ys = [], []
    for f in glob.glob(os.path.join(root, "work", "bridge", str(Z), "*", "*.webp")):
        ys.append(int(os.path.basename(f)[:-5])); xs.append(int(os.path.basename(os.path.dirname(f))))
    return min(xs), max(xs), min(ys), max(ys)

def build_mosaic():
    x0, x1, y0, y1 = tiles_range()
    nx, ny = (x1 - x0 + 1) * TS, (y1 - y0 + 1) * TS
    mm = np.lib.format.open_memmap(mosaic_path, mode="w+", dtype=np.float32, shape=(ny, nx))
    mm[:] = np.nan
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            p = os.path.join(root, "work", "bridge", str(Z), str(x), f"{y}.webp")
            if not os.path.exists(p):
                continue
            ds = gdal.Open(p)
            a = ds.ReadAsArray().astype(np.float64)
            h = a[0] * 256 + a[1] + a[2] / 256 - 32768
            h[h < -1000] = np.nan
            mm[(y - y0) * TS:(y - y0 + 1) * TS, (x - x0) * TS:(x - x0 + 1) * TS] = h
    mm.flush()
    return (x0, y0, nx, ny)

def bridge_footprint_mean(mm, org, lon, lat):
    x0, y0, nx, ny = org
    n = 2.0 ** Z * TS
    mx = (lon + 180) / 360 * n - 0.5 - x0 * TS
    my = (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n - 0.5 - y0 * TS
    ix = np.floor(mx).astype(np.int64); iy = np.floor(my).astype(np.int64)
    fx = (mx - ix).astype(np.float32); fy = (my - iy).astype(np.float32)
    ix = np.clip(ix, 0, nx - 2); iy = np.clip(iy, 0, ny - 2)
    h00, h10, h01, h11 = mm[iy, ix], mm[iy, ix + 1], mm[iy + 1, ix], mm[iy + 1, ix + 1]
    s = (h00 * (1 - fx) + h10 * fx) * (1 - fy) + (h01 * (1 - fx) + h11 * fx) * fy
    return np.nanmean(s.reshape(W, SS, W, SS), axis=(1, 3))

def relief(h):
    p = np.pad(h, 1, mode="edge"); st = np.stack([p[i:i + W, j:j + W] for i in range(3) for j in range(3)])
    return np.nanmax(st, axis=0) - np.nanmin(st, axis=0)

def job(args):
    ix, iy, face, order = args
    mm = np.load(mosaic_path, mmap_mode="r")
    org = job.org
    if job.decoded:
        ours = np.fromfile(os.path.join(root, "work", "dec", "13", f"{ix}_{iy}.f32"), dtype=np.float32).reshape(W, W)
    else:
        ours = np.load(os.path.join(root, "work", "n13", f"{ix}_{iy}.h.npy"))
    k = (np.arange(W * SS) + 0.5) / SS - 0.5
    cols, rows = np.meshgrid(k, k)
    lon, lat = eq.pixel_lonlat(order, face, ix, iy, W, cols, rows)
    theirs = bridge_footprint_mean(mm, org, lon, lat)
    d = (ours - theirs).astype(np.float64)
    rel = relief(ours)
    out = {"n": 0, "sum": 0.0, "sumsq": 0.0, "max": 0.0, "over10": 0, "nan": int(np.isnan(d).sum()),
           "hist": np.zeros(NBIN + 1, dtype=np.int64), "cls": [], "worst": None}
    ok = ~np.isnan(d)
    a = np.abs(d[ok]); out["n"] = int(ok.sum()); out["sum"] = float(d[ok].sum()); out["sumsq"] = float((d[ok] ** 2).sum())
    if out["n"]:
        out["max"] = float(a.max()); out["over10"] = int((a > 10).sum())
        out["hist"] = np.bincount(np.minimum((a / BIN).astype(np.int64), NBIN), minlength=NBIN + 1)
        r, c = np.unravel_index(np.nanargmax(np.where(ok, np.abs(d), -1)), d.shape); out["worst"] = (ix, iy, int(c), int(r), float(d[r, c]), float(ours[r, c]))
    for lo, hi in CLASSES:
        m = ok & (rel >= lo) & (rel < hi)
        out["cls"].append({"n": int(m.sum()), "sum": float(d[m].sum()), "sumsq": float((d[m] ** 2).sum()),
                           "hist": np.bincount(np.minimum((np.abs(d[m]) / BIN).astype(np.int64), NBIN), minlength=NBIN + 1)})
    return out

def init(org, decoded=False):
    job.org = org
    job.decoded = decoded

def pct(hist, q):
    c = np.cumsum(hist); i = int(np.searchsorted(c, q * c[-1])); return (i + 1) * BIN

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--decoded", action="store_true", help="compare the decoded hpxd grids (work/dec/13) instead of the float grids"); a = ap.parse_args()
    inv = json.load(open(os.path.join(root, "documentation", "reports", "pilot_inventory.json")))
    t0 = time.time()
    org = build_mosaic() if not os.path.exists(mosaic_path) else (lambda r: (r[0], r[2], (r[1] - r[0] + 1) * TS, (r[3] - r[2] + 1) * TS))(tiles_range())
    print("mosaic ready", org, f"{time.time() - t0:.0f} s", flush=True)
    import multiprocessing as mp
    jobs = [(ix, iy, inv["face"], inv["order"]) for ix, iy in inv["tiles"]]
    tot = {"n": 0, "sum": 0.0, "sumsq": 0.0, "max": 0.0, "over10": 0, "nan": 0, "hist": np.zeros(NBIN + 1, dtype=np.int64)}
    cls = [{"n": 0, "sum": 0.0, "sumsq": 0.0, "hist": np.zeros(NBIN + 1, dtype=np.int64)} for _ in CLASSES]
    worst = []
    with mp.get_context("spawn").Pool(a.workers, initializer=init, initargs=(org, a.decoded)) as pool:
        for i, o in enumerate(pool.imap_unordered(job, jobs), 1):
            for key in ("n", "sum", "sumsq", "over10", "nan"): tot[key] += o[key]
            tot["max"] = max(tot["max"], o["max"]); tot["hist"] += o["hist"]
            for c, oc in zip(cls, o["cls"]):
                for key in ("n", "sum", "sumsq"): c[key] += oc[key]
                c["hist"] += oc["hist"]
            if o["worst"]: worst.append(o["worst"])
            if i % 100 == 0: print(f"{i}/{len(jobs)} {time.time() - t0:.0f} s", flush=True)
    def line(name, d):
        n = max(d["n"], 1)
        return "%-22s n=%11d  mean %+.3f  rms %.3f  median|d| %.3f  p99 %.3f" % (name, d["n"], d["sum"] / n, math.sqrt(d["sumsq"] / n), pct(d["hist"], 0.5), pct(d["hist"], 0.99))
    print("C6 (%s vs bridge z16 footprint mean)" % ("decoded hpxd grids" if a.decoded else "float grids"))
    print(line("all pixels", tot), " max %.2f  |d|>10 m: %d  nan: %d" % (tot["max"], tot["over10"], tot["nan"]))
    for (lo, hi), c in zip(CLASSES, cls):
        print(line("relief %.1f-%s m" % (lo, "inf" if hi > 1e8 else hi), c))
    worst.sort(key=lambda w: -abs(w[4]))
    print("largest differences (ix, iy, col, row, ours-bridge, ours):", [tuple(round(v, 2) if isinstance(v, float) else v for v in w) for w in worst[:5]])
    json.dump({"all": {k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in tot.items() if k != "hist"},
               "worst": worst[:20]}, open(os.path.join(root, "work", "c6_summary_decoded.json" if a.decoded else "c6_summary.json"), "w"))
