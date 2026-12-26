# S3 resampler: GSI source GeoTIFFs -> float32 elevation grids on EqualTiles A (HEALPix, authalic, GRS80) tiles.
# One resampling from the source: every output pixel is the mean of ss x ss bilinear samples of the source
# surface placed uniformly in the pixel's cell. The cell mapping is equal-area, so a uniform sample in the face
# coordinates (x, y) is an area-weighted mean. Tiers are filled by priority (1 m > 5 m > 10 m > sea), per pixel,
# with no seam blending yet (to be compared with the bridge's blend in S4).
# Run: /opt/homebrew/bin/python3 -I tools/resample.py --order 13 --ss 3 --workers 4 [--limit N] [--out work/n13]
import argparse, importlib.util, json, os, re, sys, time
import numpy as np
from osgeo import gdal
gdal.UseExceptions()
gdal.SetConfigOption("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")     # else every open lists the folder, 422,000 names

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import importlib.util as _iu
_sp = _iu.spec_from_file_location("site_", os.path.join(root, "tools", "site.py")); _site = _iu.module_from_spec(_sp); _sp.loader.exec_module(_site)
P = _site.paths(root)
spec = importlib.util.spec_from_file_location("eqhealpix", os.path.join(root, "tools", "eqhealpix.py"))
eq = importlib.util.module_from_spec(spec); spec.loader.exec_module(eq)

TIERS = ["jpnational1", "jpnational5", "jpnational10", "jpnationalsea"]   # priority order; lineage code = index + 1
NODATA = -9999.0
_vrts = {}
FILES = None   # {tier: [paths]} when a caller (tools/blocks.py) gives the files itself instead of P["inputs"]
# the source grids (degrees); fixed for a part of a tier's files, so that every part samples the same grid
STEP = {"jpnational1": 1 / 90000, "jpnational5": 1 / 18000, "jpnational10": 1 / 9000}
GSI_NAME = re.compile(r"-DEM(?:1|5|10)([ABC])-(\d{8})\.tif$", re.I)


def mosaic_order(path):
    """Sort key for one GSI tier's mosaic. gdalbuildvrt lets the later file win where files overlap, so the worse
    product comes first (C, then B, then A) and, within one product, the older edition (Y36)."""
    m = GSI_NAME.search(os.path.basename(path))
    if not m:
        raise ValueError(f"cannot rank this file name: {path}")
    return "CBA".index(m[1].upper()), m[2], path


def vrt(tier):
    if tier not in _vrts:
        if FILES is None:
            d = os.path.join(P["inputs"], tier)
            found = [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".tif")]
        else:
            found = FILES[tier]
        files = sorted(found, key=None if tier == "jpnationalsea" else mosaic_order)
        if FILES is not None and not files:
            _vrts[tier] = None
            return None
        path = os.path.join("/vsimem", f"{tier}_{os.getpid()}.vrt")
        opts = {"srcNodata": NODATA, "VRTNodata": NODATA} if tier != "jpnationalsea" else {}
        if FILES is not None and tier in STEP:
            opts.update(resolution="user", xRes=STEP[tier], yRes=STEP[tier], targetAlignedPixels=True)
        ds = gdal.BuildVRT(path, files, **opts)
        left_out = set(files) - set(ds.GetFileList())      # gdalbuildvrt only warns when it skips a file
        if left_out:
            raise RuntimeError(f"{tier}: not in the mosaic: {sorted(left_out)[:5]}")
        _vrts[tier] = ds
    return _vrts[tier]


def sample_tier(tier, lon, lat):
    """Samples of one tier. When the files are a part of a tier (FILES), sea without a GLO-30 file is 0 m: a hole in
    the mosaic reads 0 but beyond its edge there is nothing, and that edge differs from block to block. GLO-30 holds
    false heights below 0 m at the foot of sea cliffs; it is read as 0 m there (Y41)."""
    out = _sample(tier, lon, lat)
    return np.where(out > 0, out, 0).astype(np.float32) if FILES is not None and tier == "jpnationalsea" else out


def _sample(tier, lon, lat):
    """Bilinear samples of one tier at (lon, lat) arrays (same shape). Returns float32 array, NaN where no data."""
    ds = vrt(tier)
    if ds is None:
        return np.full(lon.shape, np.nan, dtype=np.float32)
    gt = ds.GetGeoTransform()
    band = ds.GetRasterBand(1)
    nx, ny = ds.RasterXSize, ds.RasterYSize
    px = (lon - gt[0]) / gt[1] - 0.5
    py = (lat - gt[3]) / gt[5] - 0.5
    out = np.full(lon.shape, np.nan, dtype=np.float32)
    inside = (px >= -1) & (px <= nx) & (py >= -1) & (py <= ny)
    if not inside.any():
        return out
    xa, xb = int(np.floor(px[inside].min())), int(np.floor(px[inside].max())) + 2
    ya, yb = int(np.floor(py[inside].min())), int(np.floor(py[inside].max())) + 2
    xa0, xb0, ya0, yb0 = max(xa, 0), min(xb, nx), max(ya, 0), min(yb, ny)
    if xb0 <= xa0 or yb0 <= ya0:
        return out
    win = np.full((yb - ya, xb - xa), NODATA, dtype=np.float32)
    win[ya0 - ya:yb0 - ya, xa0 - xa:xb0 - xa] = band.ReadAsArray(xa0, ya0, xb0 - xa0, yb0 - ya0)
    win[~np.isfinite(win)] = NODATA
    x0 = np.floor(px).astype(np.int64); y0 = np.floor(py).astype(np.int64)
    fx = (px - x0).astype(np.float32); fy = (py - y0).astype(np.float32)
    wsum = np.zeros(lon.shape, dtype=np.float32); acc = np.zeros(lon.shape, dtype=np.float32)
    for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        ix = np.clip(x0 + dx - xa, 0, win.shape[1] - 1); iy = np.clip(y0 + dy - ya, 0, win.shape[0] - 1)
        inwin = (x0 + dx - xa >= 0) & (x0 + dx - xa < win.shape[1]) & (y0 + dy - ya >= 0) & (y0 + dy - ya < win.shape[0])
        h = win[iy, ix]
        ok = inwin & (h != NODATA) & inside
        wsum += np.where(ok, w, 0); acc += np.where(ok, w * h, 0)
    good = wsum >= 0.5
    out[good] = acc[good] / wsum[good]
    return out


def resample_tile(order, face, ix, iy, W=512, ss=3, min_cover=0.5, ellipsoid=eq.DEFAULT_ELLIPSOID, layers=None):
    """Returns (height float32 WxW with NaN, lineage uint8 WxW: 0 none, 1..4 tier)."""
    n = W * ss
    k = (np.arange(n) + 0.5) / ss - 0.5            # sub-sample positions in pixel units (pixel_lonlat adds 0.5)
    cols, rows = np.meshgrid(k, k)                  # rows index iy direction, row 0 on the south side (SPEC section 5)
    lon, lat = eq.pixel_lonlat(order, face, ix, iy, W, cols, rows, ellipsoid)
    height = np.full((W, W), np.nan, dtype=np.float32)
    lineage = np.zeros((W, W), dtype=np.uint8)
    for t, tier in enumerate(TIERS, start=1):
        todo = np.isnan(height)
        if not todo.any() and layers is None:
            break
        s = sample_tier(tier, lon, lat)
        v = ~np.isnan(s)
        cnt = v.reshape(W, ss, W, ss).sum(axis=(1, 3))
        tot = np.where(v, s, 0).reshape(W, ss, W, ss).sum(axis=(1, 3), dtype=np.float64)
        with np.errstate(invalid="ignore", divide="ignore"):
            mean = (tot / np.maximum(cnt, 1)).astype(np.float32)
        if layers is not None:                  # every tier on its own, for the seam step (tools/blend.py)
            layers[t] = np.where(cnt >= min_cover * ss * ss, mean, np.nan).astype(np.float32)
        take = todo & (cnt >= min_cover * ss * ss)
        height[take] = mean[take]; lineage[take] = t
    return height, lineage


def _job(args):
    order, face, ix, iy, ss, out, keep = args
    layers = {} if keep else None
    h, l = resample_tile(order, face, ix, iy, ss=ss, layers=layers)
    for t, a in (layers or {}).items():
        if not np.isnan(a).all():
            np.save(os.path.join(out, f"{ix}_{iy}.t{t}.npy"), a)
    np.save(os.path.join(out, f"{ix}_{iy}.h.npy"), h)
    np.save(os.path.join(out, f"{ix}_{iy}.l.npy"), l)
    return ix, iy, float(np.mean(~np.isnan(h))), np.bincount(l.ravel(), minlength=5).tolist()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--order", type=int, default=13); ap.add_argument("--ss", type=int, default=3)
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default=os.path.join(P["work"], "n13"))
    ap.add_argument("--layers", action="store_true", help="also write each tier on its own ({ix}_{iy}.t1..t4.npy)")
    a = ap.parse_args()
    inv = json.load(open(P["inventory"]))
    assert inv["order"] == a.order
    os.makedirs(a.out, exist_ok=True)
    tiles = inv["tiles"][:a.limit] if a.limit else inv["tiles"]
    jobs = [(a.order, inv["face"], ix, iy, a.ss, a.out, a.layers) for ix, iy in tiles]
    t0 = time.time(); done = 0; cover = []
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(a.workers) as pool:
        for ix, iy, c, lin in pool.imap_unordered(_job, jobs):
            done += 1; cover.append((ix, iy, c, lin))
            if done % 25 == 0 or done == len(jobs):
                print(f"{done}/{len(jobs)} tiles, {time.time() - t0:.0f} s", flush=True)
    json.dump(cover, open(os.path.join(a.out, "summary.json"), "w"))
    tot = np.array([c[3] for c in cover]).sum(axis=0)
    print("pixels by lineage (none,1m,5m,10m,sea):", tot.tolist(), "empty tiles:", sum(1 for c in cover if c[2] == 0))
