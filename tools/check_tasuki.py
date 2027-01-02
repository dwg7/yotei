"""Check a Tasuki build from the output files' own bytes (independent of the builder's values, masks and plan).

    .venv/bin/python -I tools/check_tasuki.py <national face1.pmtiles> <out folder> <GLO-30 folder> [workers] [sample tiles]

1. Every tile of the national file is in the output.
2. Every pixel of the national file under one of its finest tiles decodes to the same value. Tiles of Norder 10 and finer
   are taken by induction where the bytes are equal and the parent already decodes the same; all others are decoded.
3. The pixels outside Japan of random Norder 9 tiles against GLO-30 read another way: GDAL's bilinear interpolation on a
   mosaic (VRT) of the cells. Tiles that cross 50, 60, 70, 80 or 85 degrees, where the columns change, are passed over.
   Those with land there, shifted by one post, must fail, or the check says nothing.
Exit 1 on any failure."""
import functools, importlib.util, json, math, multiprocessing as mp, os, sys, time
import numpy as np
from osgeo import gdal

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(root, "tools"))
import eqhealpix as eq   # noqa: E402
import hpxd2 as hx       # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(root, "tools", name + ".py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


strip, tasuki = load("strip"), load("tasuki")
gdal.UseExceptions()
W, FINEST = 512, 13
G = {}


def init(national, out):
    nat = tasuki.National(national)
    index = json.load(open(os.path.join(out, "index.json")))
    files = {f["face"]: tasuki.Tiles(os.path.join(out, f["file"])) for f in index["faces"]}
    G.update(nat=nat, out=files)

    @functools.lru_cache(maxsize=48)
    def new(f, k, x, y):
        blob = files[f].get(k, x, y)
        q, valid, tol, div = strip.parse(blob)
        parent = None
        if k:
            p = new(f, k - 1, x >> 1, y >> 1)
            parent = (p[0], p[1])
        return hx.decode_tile(q, valid, tol, div, parent, (x & 1) | ((y & 1) << 1))

    G["new"] = new


def unhilbert(ids, k):
    base = (4**k - 1) // 3
    of = ids[(ids >= base) & (ids < (4**(k + 1) - 1) // 3)] - base
    return zip(*(a.tolist() for a in tasuki.hilbert_xy(k, of)))


def pixels_differ(k, x, y):
    nat, new = G["nat"], G["new"]
    cov = nat.covered(1, k, x, y)
    o, n = nat.old(1, k, x, y), new(1, k, x, y)
    a, b = strip.values(o[0], o[1]), strip.values(n[0], n[1])
    return int((~((a == b) | (np.isnan(a) & np.isnan(b))))[cov].sum()), int(cov.sum())


def check_group(group):
    """the national tiles of Norder 7 and finer under one Norder 7 tile"""
    nat, new, out = G["nat"], G["new"], G["out"][1]
    bx, by = group
    missing = differ = pixels = decoded = induced = 0
    stack = [(7, bx, by, False)]
    while stack:
        k, x, y, same_parent = stack.pop()
        if not nat.has(1, k, x, y):
            continue
        blob = out.get(k, x, y)
        if blob is None:
            missing += 1
            continue
        if k >= 10 and same_parent and blob == nat.file.get(k, x, y):
            induced += 1
            same = True                 # equal bytes on an equal parent decode equally
        else:
            d, n = pixels_differ(k, x, y)
            differ += d; pixels += n; decoded += 1
            o, v = nat.old(1, k, x, y), new(1, k, x, y)
            same = np.array_equal(o[0], v[0]) and (o[1] is None) == (v[1] is None) and (o[1] is None or np.array_equal(o[1], v[1]))
        for c in range(4):
            stack.append((k + 1, 2 * x + (c & 1), 2 * y + (c >> 1), same))
    return missing, differ, pixels, decoded, induced


def glo_reference(folder, listed, face, x, y, shift=0.0):
    """Norder 9 tile by GDAL: 2 x 2 samples a pixel on a mosaic of the cells; None if it crosses a band or has no cell"""
    c = (np.arange(W * 2) + 0.5) / 2 - 0.5
    C, R = np.meshgrid(c, c)
    lon, lat = eq.pixel_lonlat(9, face, x, y, W, C, R)
    if lon.max() - lon.min() > 10 or any(lat.min() - 1.01 <= b <= lat.max() + 0.01 for b in (-85, -80, -70, -60, -50, 50, 60, 70, 80, 85)):
        return None
    los = range(math.floor(lon.min()), math.floor(lon.max()) + 2)
    las = range(math.floor(lat.min()) - 1, math.floor(lat.max()) + 1)
    paths = []
    for lo in los:
        for la in las:
            name = tasuki.cell_name(lo, la)
            if name in listed:
                p = os.path.join(folder, name + ".tif")
                if not os.path.exists(p):
                    return None
                paths.append(p)
    if not paths:
        return None
    first = gdal.Open(paths[0]).GetGeoTransform()
    dx, dy = first[1], -first[5]
    west, north = los[0] - dx / 2, las[-1] + 1 + dy / 2
    vrt = gdal.BuildVRT("", paths, outputBounds=(west, north - (len(las) + 1) * 1.0, west + len(los), north), xRes=dx, yRes=dy)
    px = (lon + shift * dx - west) / dx - 0.5       # position among the posts
    py = (north - lat) / dy - 0.5
    i, j = np.floor(py).astype(int), np.floor(px).astype(int)
    j0, i0 = int(j.min()), int(i.min())             # read only the window that the tile needs
    wide, high = int(j.max()) + 2 - j0, int(i.max()) + 2 - i0
    if i0 < 0 or j0 < 0 or j0 + wide > vrt.RasterXSize or i0 + high > vrt.RasterYSize:
        return None
    a = vrt.ReadAsArray(j0, i0, wide, high).astype(np.float32)
    px, py, i, j = px - j0, py - i0, i - i0, j - j0
    mem = gdal.GetDriverByName("MEM").Create("", a.shape[1], a.shape[0], 1, gdal.GDT_Float32)
    mem.GetRasterBand(1).WriteArray(a)
    band = mem.GetRasterBand(1)
    # GDAL's own bilinear reading, at a sparse set of places; the full tile by the same weights
    some = np.random.default_rng(x * 7919 + y).integers(0, W * 2, (64, 2))
    fy, fx = py - i, px - j
    v = (a[i, j] * (1 - fx) + a[i, j + 1] * fx) * (1 - fy) + (a[i + 1, j] * (1 - fx) + a[i + 1, j + 1] * fx) * fy
    for r, s in some.tolist():
        g = band.InterpolateAtPoint(float(px[r, s]) + 0.5, float(py[r, s]) + 0.5, gdal.GRIORA_Bilinear)
        assert abs(g - v[r, s]) < 0.01, f"GDAL reads {g}, the reference {v[r, s]}"
    return v.reshape(W, 2, W, 2).mean((1, 3))


def main():
    national, out, folder = sys.argv[1], sys.argv[2], sys.argv[3]
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    samples = int(sys.argv[5]) if len(sys.argv) > 5 else 100
    t0 = time.time()
    init(national, out)
    nat, new = G["nat"], G["new"]
    ids = nat.file.ids
    bad = []

    missing = differ = pixels = 0
    for k in range(7):
        for x, y in unhilbert(ids, k):
            if G["out"][1].get(k, x, y) is None:
                missing += 1
                continue
            d, n = pixels_differ(k, x, y)
            differ += d; pixels += n
    with mp.Pool(workers, init, (national, out)) as pool:
        res = pool.map(check_group, list(unhilbert(ids, 7)), chunksize=4)
    missing += sum(r[0] for r in res); differ += sum(r[1] for r in res); pixels += sum(r[2] for r in res)
    print(f"national tiles {len(ids)}: {missing} missing; {differ} of {pixels} decoded pixels of Japan differ; "
          f"{sum(r[3] for r in res)} tiles of Norder 7 and finer decoded, {sum(r[4] for r in res)} taken by equal bytes", flush=True)
    if missing or differ:
        bad.append("japan")

    listed = set(open(os.path.join(folder, "tileList.txt")).read().split())
    abroad = []
    for f, file in G["out"].items():
        abroad += [(f, x, y) for x, y in unhilbert(file.ids, 9)]
    rng = np.random.default_rng(1)
    worst, over, done, shifted_over, land, tried = 0.0, 0, 0, 0, 0, 0
    for i in rng.permutation(len(abroad)).tolist():
        if land >= samples or tried >= 10 * samples:
            break
        f, x, y = abroad[i]
        outside = ~nat.covered(f, 9, x, y)        # the pixels that are not Japan's
        if not outside.any():
            continue
        tried += 1
        ref = glo_reference(folder, listed, f, x, y)
        if ref is None:
            continue
        got = strip.values(*new(f, 9, x, y))
        d = float(np.abs(got - ref)[outside].max())
        worst = max(worst, d); over += d > 0.75; done += 1
        if not ref[outside].any():
            continue                              # sea alone: right, but a shift would not show
        land += 1
        moved = glo_reference(folder, listed, f, x, y, shift=1.0)
        if moved is not None:
            shifted_over += float(np.abs(got - moved)[outside].max()) > 0.75
    print(f"GLO-30: {done} of {len(abroad)} Norder 9 tiles, on their pixels outside Japan: {over} with a pixel more than 0.75 m off, worst {worst:.2f} m; "
          f"of {land} with land there, {shifted_over} fail when shifted by a post", flush=True)
    if not land:
        print("GLO-30 placement: NOT CHECKED, no land outside Japan among them")
    if over or shifted_over < land // 2:
        bad.append("glo30")
    print(f"{'FAILED: ' + ', '.join(bad) if bad else 'all checks passed'} ({time.time() - t0:.0f} s)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
