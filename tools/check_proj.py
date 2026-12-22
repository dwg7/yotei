# Independent check of the geometry: PROJ's +proj=healpix (ellipsoidal, authalic latitude inside PROJ) against
# tools/eqhealpix.py. Within one face the HEALPix plane and the EqualTiles face coordinates (x, y) should be related by
# an affine map (a 45 degree turn and a scale). We fit it by least squares and report the residual in metres.
# Also checks the 5 m tier path of resample.py against the 1 m tier on one tile.
# Run: /opt/homebrew/bin/python3 -I tools/check_proj.py < /dev/null
import importlib.util, os
import numpy as np
from osgeo import osr, gdal
gdal.UseExceptions()
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def load(name):
    sp = importlib.util.spec_from_file_location(name, os.path.join(root, "tools", name + ".py"))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
eq, rs = load("eqhealpix"), load("resample")

src = osr.SpatialReference(); src.ImportFromProj4("+proj=longlat +ellps=GRS80 +no_defs")
dst = osr.SpatialReference(); dst.ImportFromProj4("+proj=healpix +ellps=GRS80 +lon_0=0 +units=m +no_defs")
for s in (src, dst):
    s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
tr = osr.CoordinateTransformation(src, dst)
rng = np.random.default_rng(7)
for face in (1, 5, 9):     # polar cap (Hokkaido), equatorial belt, south polar cap
    n = 3000
    x = rng.uniform(0.02, 0.98, n); y = rng.uniform(0.02, 0.98, n)
    lon, lat = eq.xyf_to_lonlat(np.full(n, face), x, y)
    pts = np.array(tr.TransformPoints(np.column_stack([lon, lat]).tolist()))
    X, Y = pts[:, 0], pts[:, 1]
    A = np.column_stack([np.ones(n), x, y])
    cx, *_ = np.linalg.lstsq(A, X, rcond=None); cy, *_ = np.linalg.lstsq(A, Y, rcond=None)
    rx = X - A @ cx; ry = Y - A @ cy
    print("face %d: affine residual rms %.4f m, max %.4f m (plane extent %.0f km)" % (face, np.sqrt(np.mean(rx**2 + ry**2)), np.max(np.hypot(rx, ry)), np.ptp(X) / 1000))

# 5 m tier path against the 1 m tier, one flat and one steep tile
inv = __import__("json").load(open(os.path.join(root, "documentation", "reports", "pilot_inventory.json")))
order, face = inv["order"], inv["face"]
for name, (ix, iy) in (("flat 4680_3640", (4680, 3640)), ("summit tile", (4686, 3646))):
    h1, _ = rs.resample_tile(order, face, ix, iy, ss=3)
    old = rs.TIERS; rs.TIERS = ["jpnational5"]
    h5, l5 = rs.resample_tile(order, face, ix, iy, ss=3)
    rs.TIERS = ["jpnational10"]
    h10, l10 = rs.resample_tile(order, face, ix, iy, ss=3)
    rs.TIERS = old
    for t, h, l in (("5 m", h5, l5), ("10 m", h10, l10)):
        e = h - h1
        print("%s, %s tier: pixels filled %.1f%%, diff to the 1 m result rms %.2f m, max %.2f m" % (name, t, 100 * np.mean(~np.isnan(h)), np.sqrt(np.nanmean(e**2)), np.nanmax(np.abs(e))))
