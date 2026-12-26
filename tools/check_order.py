# Where two or three products of one GSI tier overlap, does the mosaic of tools/resample.py give the best one (A, then
# B, then C)? The level and seam checks compare with that same mosaic, so they cannot see this (Y36).
#   /opt/homebrew/bin/python3 -I tools/check_order.py <inputs folder> [--plain-order] < /dev/null
# --plain-order builds the mosaic from sorted names, as before Y36, to show that the check notices it.
import importlib.util as iu, os, re, sys
import numpy as np
from osgeo import gdal

gdal.UseExceptions()
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sp = iu.spec_from_file_location("resample", os.path.join(root, "tools", "resample.py"))
rs = iu.module_from_spec(sp); sp.loader.exec_module(rs)


def read(ds):
    a = ds.GetRasterBand(1).ReadAsArray().astype(np.float32)
    a[(a == rs.NODATA) | ~np.isfinite(a)] = np.nan
    return a, ds.GetGeoTransform()


def at(a, gt, lon, lat):
    c = ((lon - gt[0]) / gt[1]).astype(int); r = ((lat - gt[3]) / gt[5]).astype(int)
    ok = (c >= 0) & (r >= 0) & (c < a.shape[1]) & (r < a.shape[0])
    out = np.full(lon.shape, np.nan, dtype=np.float32); out[ok] = a[r[ok], c[ok]]
    return out


bad_total = 0
inputs = sys.argv[1]
for tier in ("jpnational5", "jpnational10"):
    d = os.path.join(inputs, tier)
    meshes = {}
    for f in os.listdir(d):
        if f.endswith(".tif"):
            meshes.setdefault(re.split(r"-dem", f, flags=re.I)[0], []).append(os.path.join(d, f))
    mixed = {m: sorted(v, key=rs.mosaic_order) for m, v in meshes.items() if len(v) > 1}
    if not mixed:
        print(tier, "no mesh with two products"); continue
    files = sorted((os.path.join(d, f) for f in os.listdir(d) if f.endswith(".tif")), key=None if "--plain-order" in sys.argv else rs.mosaic_order)
    first = lambda name: re.search(r"FG-GML-(\d{4})", name)[1]     # one mosaic per first-order mesh: all files at once is too much for Japan
    by_mesh = {}
    for f in files:
        by_mesh.setdefault(first(f), []).append(f)
    vrt = at_mesh = None
    n = bad = 0
    for i, (m, group) in enumerate(sorted(mixed.items())):
        if i % max(1, len(mixed) // 200):
            continue                                    # about 200 meshes are enough
        if first(m) != at_mesh:
            at_mesh = first(m); vrt = gdal.BuildVRT("", by_mesh[at_mesh], srcNodata=rs.NODATA, VRTNodata=rs.NODATA)
        best, gb = read(gdal.Open(group[-1]))
        other, go = read(gdal.Open(group[-2]))
        r, c = np.nonzero(~np.isnan(best))
        r, c = r[::97], c[::97]
        lon = gb[0] + (c + 0.5) * gb[1]; lat = gb[3] + (r + 0.5) * gb[5]
        vb = best[r, c]; vo = at(other, go, lon, lat)
        tell = ~np.isnan(vo) & (np.abs(vo - vb) > 2)     # only points that can tell the two apart
        if not tell.any():
            continue
        x0, y0 = lon[tell].min(), lat[tell].max()
        col = int((x0 - vrt.GetGeoTransform()[0]) / vrt.GetGeoTransform()[1]); row = int((y0 - vrt.GetGeoTransform()[3]) / vrt.GetGeoTransform()[5])
        w = int((lon[tell].max() - x0) / vrt.GetGeoTransform()[1]) + 2; h = int((lat[tell].min() - y0) / vrt.GetGeoTransform()[5]) + 2
        a = vrt.GetRasterBand(1).ReadAsArray(col, row, min(w, vrt.RasterXSize - col), min(h, vrt.RasterYSize - row)).astype(np.float32)
        g = vrt.GetGeoTransform()
        v = at(a, (g[0] + col * g[1], g[1], 0, g[3] + row * g[5], 0, g[5]), lon[tell], lat[tell])
        k = ~np.isnan(v) & (v != rs.NODATA)
        n += int(k.sum()); bad += int((np.abs(v[k] - vo[tell][k]) < np.abs(v[k] - vb[tell][k])).sum())
    bad_total += bad
    print(f"{tier}: {len(mixed)} meshes with two or three products; {n} telling points, the worse product wins at {bad}")
    if n < 100:
        sys.exit(f"{tier}: too few points to tell")
    if bad > 0.02 * n:
        sys.exit(f"{tier}: the mosaic does not give the better product")
