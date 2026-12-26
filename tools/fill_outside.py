# Gives the coarser levels (Norder 5 to 12) a real value outside the finest tiles, from the sea tier
# (GLO-30), and 0 where GLO-30 was not fetched. A viewer that stands a coarser tile in for a missing fine one then has
# nothing to stretch outward from the edge of the data. The finest level is not changed.
#   YOTEI_SITE=<site> .venv/bin/python -I tools/fill_outside.py < /dev/null     (changes work_<site>/n5..n12)
import functools, glob, importlib.util as iu, os, sys
import numpy as np
from osgeo import gdal

gdal.UseExceptions()
gdal.SetConfigOption("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")     # else every open lists the folder, 422,000 names
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(root, "tools"))
import eqhealpix as eq  # noqa: E402
sp = iu.spec_from_file_location("site_", os.path.join(root, "tools", "site.py")); st = iu.module_from_spec(sp); sp.loader.exec_module(st)
P = st.paths(root)
FACE, W = 1, 512
PART = 3600     # pixels read at a time; all of Japan at once would be 43 GB


@functools.lru_cache(maxsize=1)
def sea():
    """the GLO-30 files named by YOTEI_SEA as one mosaic"""
    return gdal.BuildVRT("", sorted(glob.glob(os.path.join(os.environ["YOTEI_SEA"], "*.tif"))))


@functools.lru_cache(maxsize=12)
def part(i, j):
    """part (row i, column j) of the mosaic with one more row and column, as far as the mosaic goes"""
    ds = sea()
    return ds.GetRasterBand(1).ReadAsArray(j * PART, i * PART, min(PART + 1, ds.RasterXSize - j * PART),
                                           min(PART + 1, ds.RasterYSize - i * PART), buf_type=gdal.GDT_Float32)


def glo30(lon, lat):
    """Bilinear GLO-30 height; 0 outside the fetched files."""
    x0, dx, _, y0, _, dy = sea().GetGeoTransform(); nx, ny = sea().RasterXSize, sea().RasterYSize
    c = (lon - x0) / dx - 0.5; r = (lat - y0) / dy - 0.5
    ok = (c >= 0) & (r >= 0) & (c < nx - 1) & (r < ny - 1)
    c0 = np.where(ok, c, 0).astype(int); r0 = np.where(ok, r, 0).astype(int)
    fc = c - c0; fr = r - r0
    out = np.zeros(c.shape, dtype=np.float32)
    where = (r0 // PART) * (nx // PART + 1) + c0 // PART
    for k in np.unique(where[ok]):
        m = ok & (where == k)
        i, j = divmod(int(k), nx // PART + 1)
        a = part(i, j); y, x, gx, gy = r0[m] - i * PART, c0[m] - j * PART, fc[m], fr[m]
        out[m] = (a[y, x] * (1 - gx) + a[y, x + 1] * gx) * (1 - gy) + (a[y + 1, x] * (1 - gx) + a[y + 1, x + 1] * gx) * gy
    return out


if __name__ == "__main__":
    if os.environ.get("YOTEI_INPUTS"):
        import outside  # noqa: E402
        n = 0
        for f in glob.glob(os.path.join(P["work"], "n12", "*.h.npy")):
            ix, iy = map(int, os.path.basename(f).split(".")[0].split("_"))
            h = np.load(f); m = np.isnan(h)
            if not m.any():
                continue
            v = outside.tile(12, FACE, ix, iy)
            take = m & ~np.isnan(v); h[take] = v[take]; n += int(take.sum())
            np.save(f, h)
        print(f"Norder 12: {n} margin pixels from the source tiers")

    for k in range(5, 13):
        filled = 0
        for f in glob.glob(os.path.join(P["work"], f"n{k}", "*.h.npy")):
            ix, iy = map(int, os.path.basename(f).split(".")[0].split("_"))
            h = np.load(f); m = np.isnan(h)
            if not m.any():
                continue
            rows, cols = np.nonzero(m)
            lon, lat = eq.pixel_lonlat(k, FACE, ix, iy, W, cols, rows)
            lon = np.where(lon > 180, lon - 360, lon)
            h[m] = glo30(lon, lat); filled += int(m.sum())
            np.save(f, h)
        print(f"Norder {k}: filled {filled} pixels")
