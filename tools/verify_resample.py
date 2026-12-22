# Checks of the S3 resampler output (work/n13). Read-only except for a VRT written to work/.
# 1. Orientation/position: random pixel centres vs the source read independently with gdallocationinfo (GDAL's own
#    coordinate handling, nearest source cell).  2. The highest pixel against Mt. Yotei's summit.  3. Convergence in ss.
# Run: /opt/homebrew/bin/python3 -I tools/verify_resample.py < /dev/null
import importlib.util, json, os, subprocess
import numpy as np
from osgeo import gdal
gdal.UseExceptions()
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def load(name):
    sp = importlib.util.spec_from_file_location(name, os.path.join(root, "tools", name + ".py"))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
eq, rs = load("eqhealpix"), load("resample")
inv = json.load(open(os.path.join(root, "documentation", "reports", "pilot_inventory.json")))
tiles, face, W, order = inv["tiles"], inv["face"], 512, inv["order"]
rng = np.random.default_rng(13)

# --- 1. against gdallocationinfo ------------------------------------------------
vrt_path = os.path.join(root, "work", "pilot_1m.vrt")
files = sorted(os.path.join(root, "inputs", "jpnational1", f) for f in os.listdir(os.path.join(root, "inputs", "jpnational1")) if f.endswith(".tif"))
gdal.BuildVRT(vrt_path, files, srcNodata=-9999, VRTNodata=-9999)
N = 600
pick = [tiles[i] for i in rng.integers(0, len(tiles), N)]
cols = rng.integers(0, W, N); rows = rng.integers(0, W, N)
lon = np.empty(N); lat = np.empty(N); mine = np.empty(N); local_range = np.empty(N)
for i, ((ix, iy), c, r) in enumerate(zip(pick, cols, rows)):
    h = np.load(os.path.join(root, "work", "n13", f"{ix}_{iy}.h.npy"))
    lo, la = eq.pixel_lonlat(order, face, ix, iy, W, np.array([c]), np.array([r]))
    lon[i], lat[i], mine[i] = lo[0], la[0], h[r, c]
    blk = h[max(r - 1, 0):r + 2, max(c - 1, 0):c + 2]
    local_range[i] = blk.max() - blk.min()
inp = "\n".join(f"{a:.10f} {b:.10f}" for a, b in zip(lon, lat)) + "\n"
res = subprocess.run(["gdallocationinfo", "-valonly", "-wgs84", vrt_path], input=inp, capture_output=True, text=True)
vals = np.array([float(x) for x in res.stdout.split()])
assert len(vals) == N, (len(vals), res.stderr[:300])
d = mine - vals
print("1. pixel mean vs nearest source cell at the pixel centre: N=%d" % N)
print("   |diff| median %.3f m, p90 %.3f m, p99 %.3f m, max %.3f m" % tuple(np.percentile(np.abs(d), [50, 90, 99, 100])))
print("   local relief (3x3 neighbourhood) median %.2f m; corr(|diff|, relief) %.2f" % (np.median(local_range), np.corrcoef(np.abs(d), local_range)[0, 1]))
# a mirrored or transposed tile would give diffs of the order of the relief over hundreds of metres
bad = np.abs(d) > 2.0
print("   pixels with |diff| > 2 m: %d of %d" % (bad.sum(), N))

# --- 2. summit ---------------------------------------------------------------------
best = (-1e9, None)
for ix, iy in tiles:
    h = np.load(os.path.join(root, "work", "n13", f"{ix}_{iy}.h.npy"))
    m = np.nanmax(h)
    if m > best[0]:
        r, c = np.unravel_index(np.nanargmax(h), h.shape); best = (float(m), (ix, iy, int(c), int(r)))
ix, iy, c, r = best[1]
lo, la = eq.pixel_lonlat(order, face, ix, iy, W, np.array([c]), np.array([r]))
dx = (lo[0] - 140.8114) * 111320 * np.cos(np.radians(42.8253)); dy = (la[0] - 42.8253) * 111200
print("2. highest pixel %.1f m at lon %.5f lat %.5f, %.0f m from the summit point (140.8114, 42.8253); Yotei is 1898 m" % (best[0], lo[0], la[0], np.hypot(dx, dy)))

# --- 3. convergence in ss, on the summit tile and one flat tile -----------------------------
for name, (tx, ty) in (("summit tile", (ix, iy)), ("tile 4680_3640", (4680, 3640))):
    ref, _ = rs.resample_tile(order, face, tx, ty, ss=6)
    out = []
    for ss in (1, 2, 3, 4):
        h, _ = rs.resample_tile(order, face, tx, ty, ss=ss)
        e = h - ref
        out.append("ss=%d rms %.3f max %.2f" % (ss, np.sqrt(np.nanmean(e ** 2)), np.nanmax(np.abs(e))))
    print("3.", name, "(difference to ss=6, metres):", "; ".join(out))
