"""Trial of the strip from pole to pole (PLAN-strip.md, T2): some N7 blocks, Japan taken over from the national file,
GLO-30 abroad to Norder 9. Face 1 only.

    .venv/bin/python -I tools/strip.py <japan face1.pmtiles> <japan plan.json> <folder of GLO-30 cells> <out folder> X,Y [X,Y ...]

X,Y are N7 tiles. Writes <out>/face1.pmtiles and index.json with those blocks and their ancestors, then checks that
 - every tile of Japan below Norder 9 decodes to the same values as in the national file,
 - every pixel of Norder 9 and coarser that lies under a finest tile of Japan has the national file's value.
The rules:
 - A pixel is Japan's where a finest (Norder 13) tile of the national file lies under it; it keeps that file's value.
 - Other pixels are abroad: at Norder 9 from GLO-30 (2 x 2 samples, below 0 m read as 0, whole metres), coarser the
   2 x 2 mean of the new children.
 - A tile whose values and decoded parent are unchanged is copied byte for byte; else it is coded again, from the decoded
   values, which gives the same values (coding is lossless with tol 0)."""
import functools, json, math, mmap, os, struct, sys, time, zlib
import numpy as np
from osgeo import gdal

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(root, "tools"))
import eqhealpix as eq   # noqa: E402
import hpxd2 as hx       # noqa: E402

gdal.UseExceptions()
W, FACE, FINEST, BLOCK, NATIVE, SS = 512, 1, 13, 7, 9, 2


def varint(b, p):
    v = s = 0
    while True:
        c = b[p]; p += 1
        v |= (c & 0x7F) << s; s += 7
        if c < 0x80:
            return v, p


class Japan:
    """The tiles of a PMTiles file written by hpxd2.write_pmtiles (one root directory, nothing compressed)."""

    def __init__(self, path):
        self.f = open(path, "rb"); self.m = mmap.mmap(self.f.fileno(), 0, prot=mmap.PROT_READ)
        off, ln = struct.unpack_from("<2Q", self.m, 8); data = struct.unpack_from("<Q", self.m, 56)[0]
        d = self.m[off:off + ln]; n, p = varint(d, 0)
        cols = []
        for _ in range(4):
            c = []
            for _ in range(n):
                v, p = varint(d, p); c.append(v)
            cols.append(c)
        ids, last = [], 0
        for v in cols[0]:
            last += v; ids.append(last)
        self.at, end = {}, 0
        for i, tid in enumerate(ids):
            o = end if cols[3][i] == 0 else cols[3][i] - 1
            end = o + cols[2][i]
            self.at[tid] = (data + o, cols[2][i])

    def get(self, k, x, y):
        e = self.at.get(hx.tile_id(k, x, y))
        return None if e is None else self.m[e[0]:e[0] + e[1]]


def parse(blob):
    """q, valid, tol, div of a stored tile"""
    raw = zlib.decompress(blob, -15)
    assert raw[:2] == b"HD"
    version, flags, tol = raw[2], raw[3], raw[4]
    assert struct.unpack_from("<H", raw, 5)[0] == W
    p, div = 7, 1
    if version == 2:
        div, p = raw[7], 8
    valid = None
    if flags & 1:
        valid = np.unpackbits(np.frombuffer(raw, np.uint8, W * W // 8, p), bitorder="little").astype(bool).reshape(W, W)
        p += W * W // 8
    b = np.frombuffer(raw, np.uint8, offset=p)
    ends = np.flatnonzero(b < 0x80); starts = np.r_[0, ends[:-1] + 1]
    zz = np.zeros(ends.size, np.int64)
    for i in range(int((ends - starts).max()) + 1):
        m = starts + i <= ends
        zz[m] |= (b[starts[m] + i] & 0x7F).astype(np.int64) << (7 * i)
    vals = (zz >> 1) ^ -(zz & 1)
    q = np.zeros((W, W), np.int64)
    if valid is None:
        q[:] = vals.reshape(W, W)
    else:
        q[valid] = vals
    return q, valid, tol, div


def values(fill, valid):
    return fill if valid is None else np.where(valid, fill, np.nan).astype(np.float32)


def main():
    japan, plan_path, sea, out = Japan(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
    blocks = [tuple(map(int, a.split(","))) for a in sys.argv[5:]]
    t0 = time.time()

    n13 = 1 << FINEST                             # where Japan has finest tiles, from the national build's plan
    mask = np.zeros((n13, n13), bool)
    plan = np.array(json.load(open(plan_path))["tiles"])
    mask[plan[:, 1], plan[:, 0]] = True
    span = 1 << (FINEST - BLOCK)
    finest = []
    for bx, by in blocks:
        ys, xs = np.nonzero(mask[by * span:(by + 1) * span, bx * span:(bx + 1) * span])
        finest += [(int(x) + bx * span, int(y) + by * span) for x, y in zip(xs, ys)]
    assert all(hx.tile_id(FINEST, x, y) in japan.at for x, y in finest), "the plan is not the file's"

    @functools.lru_cache(maxsize=1500)
    def old(k, x, y):
        """decoded (fill, valid, div) of the national file, or None"""
        blob = japan.get(k, x, y)
        if blob is None:
            return None
        q, valid, tol, div = parse(blob)
        parent = None
        if k:
            p = old(k - 1, x >> 1, y >> 1)
            parent = (p[0], p[1])
        fill, v = hx.decode_tile(q, valid, tol, div, parent, (x & 1) | ((y & 1) << 1))
        return fill, v, div

    @functools.lru_cache(maxsize=200)
    def covered(k, x, y):
        """pixels of a tile under which Japan has a finest tile"""
        n = 1 << (FINEST - k)
        g = mask[y * n:(y + 1) * n, x * n:(x + 1) * n]
        if n <= W:
            return np.repeat(np.repeat(g, W // n, 0), W // n, 1)
        return g.reshape(W, n // W, W, n // W).any((1, 3))

    @functools.lru_cache(maxsize=16)
    def cell(lo, la):
        ew, ns = "E" if lo >= 0 else "W", "N" if la >= 0 else "S"
        for name in (f"{ns}{abs(la):02d}_00_{ew}{abs(lo):03d}.tif",
                     f"Copernicus_DSM_COG_10_{ns}{abs(la):02d}_00_{ew}{abs(lo):03d}_00_DEM.tif"):
            p = os.path.join(sea, name)
            if os.path.exists(p):
                g = gdal.Open(p)
                return g.ReadAsArray().astype(np.float32), g.GetGeoTransform()
        used.add((lo, la, False))
        return None

    used = set()

    def glo30(x, y):
        """Norder 9 tile from GLO-30 alone, each sample from the cell it falls in"""
        n = W * SS; c = (np.arange(n) + 0.5) / SS - 0.5
        C, R = np.meshgrid(c, c)
        lon, lat = eq.pixel_lonlat(NATIVE, FACE, x, y, W, C, R)
        v = np.zeros(lon.shape, np.float32)
        lo_, la_ = np.floor(lon).astype(int), np.floor(lat).astype(int)
        for code_ in np.unique(lo_ * 1000 + (la_ + 90)).tolist():
            key = (code_ // 1000, code_ % 1000 - 90)
            c_ = cell(*key)
            m = (lo_ == key[0]) & (la_ == key[1])
            if c_ is None or not m.any():
                continue
            a, gt = c_
            px = np.clip((lon[m] - gt[0]) / gt[1] - 0.5, 0, a.shape[1] - 1.001)
            py = np.clip((lat[m] - gt[3]) / gt[5] - 0.5, 0, a.shape[0] - 1.001)
            i, j = py.astype(int), px.astype(int); fy, fx = py - i, px - j
            v[m] = (a[i, j] * (1 - fx) + a[i, j + 1] * fx) * (1 - fy) + (a[i + 1, j] * (1 - fx) + a[i + 1, j + 1] * fx) * fy
        v = np.maximum(v, 0)
        return np.rint(v.reshape(W, SS, W, SS).mean((1, 3))).astype(np.float32)

    # --- the values of every tile of Norder 9 and coarser that is in the trial ---
    new, divs = {}, {}
    nine = 1 << (NATIVE - BLOCK)
    for bx, by in blocks:
        for x in range(bx * nine, (bx + 1) * nine):
            for y in range(by * nine, (by + 1) * nine):
                o, cov = old(NATIVE, x, y), covered(NATIVE, x, y)
                g = glo30(x, y)
                if o is None:
                    assert not cov.any()
                    if not g.any():
                        continue                  # sea: no tile
                    new[(NATIVE, x, y)], divs[(NATIVE, x, y)] = g, 1
                else:
                    new[(NATIVE, x, y)] = np.where(cov, values(o[0], o[1]), g).astype(np.float32)
                    divs[(NATIVE, x, y)] = o[2]
    chain = {(BLOCK, bx, by) for bx, by in blocks}
    chain |= {(k, bx >> (BLOCK - k), by >> (BLOCK - k)) for bx, by in blocks for k in range(BLOCK)}
    chain |= {(k, x, y) for bx, by in blocks for k in (NATIVE - 1,) for x in range(bx * 2, bx * 2 + 2) for y in range(by * 2, by * 2 + 2)}
    for k, x, y in sorted(chain, reverse=True):
        o, cov = old(k, x, y), covered(k, x, y)
        h = np.zeros((W, W), np.float32) if o is None else values(o[0], o[1]).copy()
        for c in range(4):
            cx, cy = 2 * x + (c & 1), 2 * y + (c >> 1)
            child = new.get((k + 1, cx, cy))
            if child is None and (k + 1, cx, cy) not in chain and not (k + 1 == NATIVE and (cx >> 2, cy >> 2) in blocks):
                continue                          # a quadrant outside the trial keeps what it has
            q = (slice((c >> 1) * 256, (c >> 1) * 256 + 256), slice((c & 1) * 256, (c & 1) * 256 + 256))
            m = 0.0 if child is None else child.reshape(256, 2, 256, 2).mean((1, 3))
            h[q] = np.where(cov[q], h[q], m)
        if o is None and not h.any():
            continue
        if k <= 5:
            h = np.rint(h)
        new[(k, x, y)], divs[(k, x, y)] = h.astype(np.float32), (o[2] if o is not None else 1)

    # --- code from the top down ---
    stored, dec, count = {}, {}, {"copied": 0, "coded again": 0, "new": 0}

    def code(k, x, y, h, div, parent):
        o = old(k, x, y)
        if o is not None and np.array_equal(h, values(o[0], o[1]), equal_nan=True):
            po = old(k - 1, x >> 1, y >> 1) if k else None
            if parent is None or (po is not None and np.array_equal(po[0], parent[0])):
                count["copied"] += 1
                return japan.get(k, x, y), o[0], o[1]
        res = hx.encode_tile(h, 0, div, parent, (x & 1) | ((y & 1) << 1))
        count["coded again" if o is not None else "new"] += 1
        return res[0], res[1], res[2]

    for k, x, y in sorted(new):
        parent = dec[(k - 1, x >> 1, y >> 1)] if k else None
        blob, fill, valid = code(k, x, y, new[(k, x, y)], divs[(k, x, y)], parent)
        stored[(k, x, y)], dec[(k, x, y)] = blob, (fill, valid)
    # Norder 10 to 13: Japan's, unchanged in value; coded again only under a parent that decodes otherwise
    bad = 0
    for k in range(NATIVE + 1, FINEST + 1):
        level = {(x >> (FINEST - k), y >> (FINEST - k)) for x, y in finest}
        next_dec = {}
        for x, y in sorted(level):
            o = old(k, x, y)
            parent = dec[(k - 1, x >> 1, y >> 1)]
            blob, fill, valid = code(k, x, y, values(o[0], o[1]), o[2], parent)
            bad += not np.array_equal(values(fill, valid), values(o[0], o[1]), equal_nan=True)
            stored[(k, x, y)], next_dec[(k, x, y)] = blob, (fill, valid)
        if k > NATIVE + 1:
            for t in [t for t in dec if t[0] == k - 1]:
                del dec[t]                          # only the parents of the next level are needed
        dec.update(next_dec)
    print(f"{len(stored)} tiles: {count}, {sum(map(len, stored.values())) / 1e6:.1f} MB, {time.time() - t0:.0f} s", flush=True)

    # --- checks ---
    wrong = sum(int((values(*dec[t])[covered(*t)] != values(old(*t)[0], old(*t)[1])[covered(*t)]).sum())
                for t in new if old(*t) is not None)
    abroad = {k: sum(1 for t in new if t[0] == k and old(*t) is None) for k in range(NATIVE + 1)}
    missing = sorted({c for c in used})
    print(f"Norder 10 to 13: {bad} tiles decode otherwise than in the national file; Norder 9 and coarser: {wrong} pixels of Japan differ")
    print(f"tiles the national file has not, by Norder: { {k: v for k, v in abroad.items() if v} }; GLO-30 cells asked for and not there: {[(a, b) for a, b, _ in missing]}")

    os.makedirs(out, exist_ok=True)
    nine_tiles = [t for t in stored if t[0] == NATIVE]
    lo, la = [], []
    for _, x, y in nine_tiles:
        a, b = eq.pixel_lonlat(NATIVE, FACE, x, y, W, np.array([0, W - 1, 0, W - 1]), np.array([0, 0, W - 1, W - 1]))
        lo += [a.min(), a.max()]; la += [b.min(), b.max()]
    box = (float(min(lo)), float(min(la)), float(max(lo)), float(max(la)))
    meta = {"name": "yotei-tasuki-trial", "healpix": {"scheme": "healpix-face", "face": FACE, "z": "Norder", "x": "ix", "y": "iy", "tileY": "up"}}
    hx.write_pmtiles(os.path.join(out, "face1.pmtiles"), stored, meta, box, (0, FINEST))
    size = os.path.getsize(os.path.join(out, "face1.pmtiles"))
    levels = {str(k): {"div": 4 if k > 8 else 1, "tol": 0, "tiles": sum(t[0] == k for t in stored),
                       "bytes": sum(len(v) for t, v in stored.items() if t[0] == k)} for k in range(FINEST + 1)}
    index = {"made": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()), "lat": "authalic", "ellipsoid": "GRS80",
             "source": "Project Yotei (trial of the strip): the national file and Copernicus GLO-30",
             "attribution": "GSI Fundamental Geospatial Data (DEM), processed; Copernicus WorldDEM-30 (c) DLR e.V. and Airbus Defence and Space GmbH, provided under COPERNICUS.",
             "kind": "raster-dem", "format": "hpxd", "encoding": "hpxd-v2", "width": W, "minOrder": 0, "maxOrder": FINEST, "rootOrder": 0,
             "tol": 0, "levels": levels, "faces": [{"face": FACE, "file": "face1.pmtiles", "tiles": len(stored), "bytes": size}],
             "tiles": len(stored), "bytes": size}
    json.dump(index, open(os.path.join(out, "index.json"), "w"), indent=1)
    print(f"{out}: bounds {[round(v, 3) for v in box]}")


if __name__ == "__main__":
    main()
