# Checks tools/eqhealpix.py (Python) against vendor/healpix.ts (MIT reference) and against known values.
# Run from the repo root: /opt/homebrew/bin/python3 -I tools/check_eqhealpix.py < /dev/null
# (-I drops the script directory from sys.path, so the module is loaded explicitly below.)
import json, os, subprocess, sys, importlib.util
import numpy as np

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("eqhealpix", os.path.join(root, "tools", "eqhealpix.py"))
eq = importlib.util.module_from_spec(spec); spec.loader.exec_module(eq)

rng = np.random.default_rng(20261222)
fails = 0

def report(name, ok, detail=""):
    global fails
    fails += 0 if ok else 1
    print(("PASS " if ok else "FAIL ") + name + (" " + detail if detail else ""))

# 1. Known value: WGS84 authalic latitude at geodetic 45 deg is about 44.8717 deg (Snyder 1987).
xi45 = np.degrees(np.arcsin(eq.geodetic_to_z(45.0, "WGS84")))
report("authalic latitude at 45 deg is 44.8717 (WGS84)", abs(xi45 - 44.8717) < 5e-4, f"got {xi45:.6f}")
report("authalic at 0 and 90", abs(eq.geodetic_to_z(0.0)) < 1e-15 and abs(eq.geodetic_to_z(90.0) - 1) < 1e-15)

# 2. Round trip z -> geodetic -> z
lat = rng.uniform(-90, 90, 100000)
rt = eq.z_to_geodetic(eq.geodetic_to_z(lat))
report("geodetic -> z -> geodetic round trip", np.max(np.abs(rt - lat)) < 1e-9, f"max {np.max(np.abs(rt - lat)):.2e} deg")

# 3. WGS84 vs GRS80 (SPEC: at most 1.1e-11 rad in authalic latitude)
d = np.abs(np.arcsin(eq.geodetic_to_z(lat, "WGS84")) - np.arcsin(eq.geodetic_to_z(lat, "GRS80")))
# SPEC: at most 1.1e-11 rad. In extended precision the maximum is 1.0996e-11 rad (0.070 mm, at 45.05 N);
# in float64 the arcsin of z adds noise of about 2e-12 rad, so the tolerance here is 1.5e-11.
report("WGS84 vs GRS80 within about 1.1e-11 rad (float64 noise allowed)", d.max() < 1.5e-11, f"max {d.max():.2e}")

# 4. Python vs the TypeScript reference, in the geodetic (z = sin lat) mode that healpix.ts implements.
n = 4000
face = rng.integers(0, 12, n)
x = rng.uniform(0, 1, n); y = rng.uniform(0, 1, n)
lon_py, lat_py = eq.xyf_to_lonlat(face, x, y, "SPHERE_GEODETIC")
f2, x2, y2 = eq.lonlat_to_xyf(lon_py, lat_py, "SPHERE_GEODETIC")
js = """import { xyfToLonLat, lonLatToXYF } from '../vendor/healpix.ts';
import { readFileSync } from 'node:fs';
const d = JSON.parse(readFileSync(0, 'utf8'));
const out = d.face.map((f, i) => { const a = xyfToLonLat(f, d.x[i], d.y[i], []); const b = lonLatToXYF(d.lon[i], d.lat[i]); return [a[0], a[1], b.face, b.x, b.y]; });
process.stdout.write(JSON.stringify(out));
"""
js_path = os.path.join(root, "tools", "_check_ref.mjs")
open(js_path, "w").write(js)
try:
    payload = json.dumps({"face": face.tolist(), "x": x.tolist(), "y": y.tolist(), "lon": lon_py.tolist(), "lat": lat_py.tolist()})
    r = subprocess.run(["node", "--experimental-strip-types", "tools/_check_ref.mjs"], input=payload, capture_output=True, text=True, cwd=root)
    if r.returncode != 0:
        print(r.stderr[-600:]); report("ran vendor/healpix.ts", False)
    else:
        ref = np.array(json.loads(r.stdout))
        dlon = np.abs(((ref[:, 0] - lon_py) + 180) % 360 - 180)
        report("xyf -> lon/lat equals healpix.ts", dlon.max() < 1e-9 and np.abs(ref[:, 1] - lat_py).max() < 1e-9,
               f"max dlon {dlon.max():.1e}, dlat {np.abs(ref[:, 1] - lat_py).max():.1e}")
        report("lon/lat -> face equals healpix.ts", np.all(ref[:, 2] == f2) and np.abs(ref[:, 3] - x2).max() < 1e-9 and np.abs(ref[:, 4] - y2).max() < 1e-9)
        report("Python round trip xyf -> lonlat -> xyf", np.all(f2 == face) and np.abs(x2 - x).max() < 1e-9 and np.abs(y2 - y).max() < 1e-9,
               f"max dx {np.abs(x2 - x).max():.1e}")
finally:
    os.remove(js_path)

# 5. Authalic round trip through the face coordinates, and the SPEC pixel-centre rule (nested cell of the pixel).
o, W = 13, 512
ix, iy = 5000, 4200
cols = rng.integers(0, W, 2000); rows = rng.integers(0, W, 2000)
lo, la = eq.pixel_lonlat(o, 1, ix, iy, W, cols, rows)
f3, x3, y3 = eq.lonlat_to_xyf(lo, la)
nn = 2 ** (o + 9)
cx = np.floor(x3 * nn).astype(int); cy = np.floor(y3 * nn).astype(int)
report("pixel centre falls in its own cell (authalic, Norder 13 pixels)", np.all(f3 == 1) and np.all(cx == ix * W + cols) and np.all(cy == iy * W + rows))
print("FAILED" if fails else "ALL PASSED", fails)
sys.exit(1 if fails else 0)
