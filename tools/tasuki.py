"""Build Tasuki, the strip from pole to pole (PLAN-strip.md): japan.equat's tiles and GLO-30, block by block, restartable.

    .venv/bin/python -I tools/tasuki.py plan   <national face1.pmtiles> <GLO-30 folder> <work folder>
    .venv/bin/python -I tools/tasuki.py blocks <national face1.pmtiles> <GLO-30 folder> <work folder> <workers> <unit> ...
    .venv/bin/python -I tools/tasuki.py top    <national face1.pmtiles> <GLO-30 folder> <work folder> <out folder> <unit> ...

A unit of production is a base face ("1") or an EqualTiles tile of one, of Norder 0 to 7, as face:order:x,y ("1:2:3,0").
All of Japan (the blocks with national tiles) is part of every build, whatever the units: a file that is shown holds at
least what japan.equat holds. "japan" alone names only that.

plan    writes <work>/plan.json (the N7 blocks and their Norder 9 tiles) and <work>/cells.txt (GLO-30 cells).
blocks  codes, for every block of the units, its tiles from Norder 8 down into <work>/parts/ (done ones kept), one
        Norder 2 tile after another, those with Japan first.
top     codes Norder 0 to 7 over the blocks of the units (name all that are to be in the file) and writes <out>/face<F>.pmtiles and index.json. Check with check_tasuki.py.

The rules (Y49):
 - A Norder 9 tile is built where it touches 120 to 155 degrees east and a published GLO-30 cell; it is built whole.
 - A pixel under a finest tile of the national file is Japan's and keeps that file's value. Elsewhere Norder 9 is GLO-30
   (2 x 2 samples, bilinear between posts, across cell edges; values below 0 m are kept; a cell not published is sea, 0 m),
   coarser the 2 x 2 mean of the children. Values are rounded to the tile's step before coding, so that what a tile
   decodes to does not depend on its parent.
 - A national tile whose values and decoded parent are unchanged is taken byte for byte."""
import functools, importlib.util, json, math, multiprocessing as mp, os, pickle, shutil, struct, sys, time
import numpy as np
from osgeo import gdal

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(root, "tools"))
import eqhealpix as eq   # noqa: E402
import hpxd2 as hx       # noqa: E402
_spec = importlib.util.spec_from_file_location("strip", os.path.join(root, "tools", "strip.py"))
strip = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(strip)

gdal.UseExceptions()
W, JAPAN_FACE, FINEST, BLOCK, NATIVE, SS = 512, 1, 13, 7, 9, 2
FACES = (1, 5, 6, 9)              # the base faces that 120 to 155 degrees east touches
WEST, EAST = 120.0, 155.0
ZLIB_LEVEL = 6                    # measured on land abroad: 0.9 % larger than level 9 and 3.4 times as fast
_E2 = eq.ELLIPSOIDS[eq.DEFAULT_ELLIPSOID]
_SERIES = (_E2 / 3 + 31 * _E2**2 / 180 + 517 * _E2**3 / 5040, 23 * _E2**2 / 360 + 251 * _E2**3 / 3780, 761 * _E2**3 / 45360)


def places(face, x, y, cols, rows):
    """eq.pixel_lonlat for Norder 9, the latitude by the series in the authalic latitude (within 2 mm, 8 times as fast)"""
    z, phi = eq.xyf_to_zphi(face, (x + (cols + 0.5) / W) / 512, (y + (rows + 0.5) / W) / 512)
    beta = np.arcsin(np.clip(z, -1, 1))
    lat = beta + _SERIES[0] * np.sin(2 * beta) + _SERIES[1] * np.sin(4 * beta) + _SERIES[2] * np.sin(6 * beta)
    lon = np.degrees(phi)
    return np.where(lon >= 180, lon - 360, lon), np.degrees(lat)


def cell_name(lo, la):
    return f"Copernicus_DSM_COG_10_{'S' if la < 0 else 'N'}{abs(la):02d}_00_{'W' if lo < 0 else 'E'}{abs(lo):03d}_00_DEM"


def wrap(lo):
    return (lo + 180) % 360 - 180


# ----------------------------------------------------------------------------------------------------- GLO-30

class Glo30:
    """Posts of the cells, read window by window. A cell's posts start on its west and north edges, so the last step to
    the east and south needs the neighbours' first column and row. South of a band of latitude the columns are fewer."""

    def __init__(self, folder):
        self.folder = folder
        self.listed = set(open(os.path.join(folder, "tileList.txt")).read().split())
        gdal.SetCacheMax(64 << 20)
        self.cell = functools.lru_cache(maxsize=24)(self._cell)
        self.first_row = functools.lru_cache(maxsize=16)(self._first_row)

    def path(self, name):
        return os.path.join(self.folder, name + ".tif")

    def _cell(self, lo, la):
        """the open cell with south-west corner (lo, la), or None where it is sea"""
        name = cell_name(wrap(lo), la)
        if name not in self.listed:
            return None
        if not os.path.exists(self.path(name)):
            raise SystemExit(f"{name} is published but not in {self.folder}: fetch it (it is not sea)")
        return gdal.Open(self.path(name))

    def _first_row(self, lo, la, ncols):
        """the northmost posts of cell (lo, la) and the first of its eastern neighbour, at ncols + 1 places"""
        a, e = self.cell(lo, la), self.cell(lo + 1, la)
        row = np.zeros(ncols + 1, np.float32) if a is None else np.zeros(a.RasterXSize + 1, np.float32)
        if a is not None:
            row[:-1] = a.ReadAsArray(0, 0, a.RasterXSize, 1)[0]
        if e is not None:
            row[-1] = e.ReadAsArray(0, 0, 1, 1)[0, 0]
        return np.interp(np.linspace(0, 1, ncols + 1), np.linspace(0, 1, len(row)), row).astype(np.float32)

    def window(self, lo, la, i0, i1, j0, j1):
        """posts [i0, i1) x [j0, j1) of the cell, its eastern column and southern row included"""
        a = self.cell(lo, la)
        rows, cols = a.RasterYSize, a.RasterXSize
        out = np.zeros((i1 - i0, j1 - j0), np.float32)
        h, w = min(i1, rows) - i0, min(j1, cols) - j0
        if h > 0 and w > 0:
            out[:h, :w] = a.ReadAsArray(j0, i0, w, h)
        if j1 > cols and h > 0:
            e = self.cell(lo + 1, la)
            if e is not None:
                out[:h, cols - j0] = e.ReadAsArray(0, i0, 1, h)[:, 0]
        if i1 > rows:
            out[rows - i0] = self.first_row(lo, la - 1, cols)[j0:j1] if la > -90 else out[rows - 1 - i0]
        return out

    def sample(self, lon, lat):
        """bilinear between posts at arrays of places; 0 where the cell is not published"""
        v = np.zeros(lon.shape, np.float32)
        lo_, la_ = np.floor(lon).astype(int), np.clip(np.floor(lat).astype(int), -90, 89)
        code = lo_ * 1000 + (la_ + 90)
        for c in np.unique(code).tolist():
            lo, la = c // 1000, c % 1000 - 90
            d = self.cell(lo, la)
            if d is None:
                continue
            m = code == c
            rows, cols = d.RasterYSize, d.RasterXSize
            px = np.clip((lon[m] - lo) * cols, 0, cols + 1 - 1.001)
            py = np.clip((la + 1 - lat[m]) * rows, 0, rows + 1 - 1.001)
            i, j = py.astype(int), px.astype(int); fy, fx = py - i, px - j
            i0, j0 = int(i.min()), int(j.min())
            a = self.window(lo, la, i0, int(i.max()) + 2, j0, int(j.max()) + 2)
            i -= i0; j -= j0
            v[m] = (a[i, j] * (1 - fx) + a[i, j + 1] * fx) * (1 - fy) + (a[i + 1, j] * (1 - fx) + a[i + 1, j + 1] * fx) * fy
        return v

    def tile(self, face, x, y, strip_rows=32):
        """Norder 9 tile, 2 x 2 samples a pixel, a strip of rows at a time"""
        c = (np.arange(W * SS) + 0.5) / SS - 0.5
        out = np.empty((W, W), np.float32)
        for r in range(0, W, strip_rows):
            C, R = np.meshgrid(c, c[r * SS:(r + strip_rows) * SS])
            lon, lat = places(face, x, y, C, R)
            out[r:r + strip_rows] = self.sample(lon, lat).reshape(strip_rows, SS, W, SS).mean((1, 3))
        return out


# ----------------------------------------------------------------------------------------------------- national file

class Tiles:
    """The tiles of a PMTiles file written by hpxd2.write_pmtiles: its one directory as three arrays, not a dictionary."""

    def __init__(self, path):
        # read with pread, not mmap: the pages of a 46 GB file would count as this process's memory
        self.fd = os.open(path, os.O_RDONLY)
        head = os.pread(self.fd, 127, 0)
        off, ln = struct.unpack_from("<2Q", head, 8); data = struct.unpack_from("<Q", head, 56)[0]
        b = np.frombuffer(os.pread(self.fd, ln, off), np.uint8)
        ends = np.flatnonzero(b < 0x80); starts = np.r_[0, ends[:-1] + 1]
        v = np.zeros(ends.size, np.int64)
        for i in range(int((ends - starts).max()) + 1):
            more = starts + i <= ends
            v[more] |= (b[starts[more] + i] & 0x7F).astype(np.int64) << (7 * i)
        n = int(v[0]); tid, runs, size, where = (v[1 + k * n:1 + (k + 1) * n] for k in range(4))
        assert np.all(runs == 1)
        self.ids = np.cumsum(tid); self.size = size.copy()
        # an offset of 0 means: right after the one before
        given = where > 0
        first = np.maximum.accumulate(np.where(given, np.arange(n), 0))
        before = np.r_[0, np.cumsum(size)[:-1]]
        self.off = data + np.where(given, where - 1, 0)[first] + before - before[first]

    def find(self, tid):
        i = int(np.searchsorted(self.ids, tid))
        return i if i < len(self.ids) and self.ids[i] == tid else -1

    def __contains__(self, tid):
        return self.find(tid) >= 0

    def ref(self, tid):
        i = self.find(tid)
        return None if i < 0 else (int(self.off[i]), int(self.size[i]))

    def get(self, k, x, y):
        r = self.ref(hx.tile_id(k, x, y))
        return None if r is None else os.pread(self.fd, r[1], r[0])


class National:
    def __init__(self, path):
        self.file, self.path = Tiles(path), path
        self.n13 = 1 << FINEST
        # where Japan has finest tiles: read from the file's own directory
        ids = self.file.ids
        base = (4**FINEST - 1) // 3
        self.mask = np.zeros((self.n13, self.n13), bool)
        x, y = hilbert_xy(FINEST, ids[ids >= base] - base)
        self.mask[y, x] = True
        self.old = functools.lru_cache(maxsize=48)(self._old)
        self.covered = functools.lru_cache(maxsize=64)(self._covered)

    def has(self, face, k, x, y):
        return face == JAPAN_FACE and hx.tile_id(k, x, y) in self.file

    def _old(self, face, k, x, y):
        """decoded (fill, valid, div) of the national file's tile, or None"""
        if not self.has(face, k, x, y):
            return None
        q, valid, tol, div = strip.parse(self.file.get(k, x, y))
        parent = None
        if k:
            p = self.old(face, k - 1, x >> 1, y >> 1)
            parent = (p[0], p[1])
        fill, v = hx.decode_tile(q, valid, tol, div, parent, (x & 1) | ((y & 1) << 1))
        return fill, v, div

    def _covered(self, face, k, x, y):
        if face != JAPAN_FACE:
            return np.zeros((W, W), bool)
        n = 1 << (FINEST - k)
        g = self.mask[y * n:(y + 1) * n, x * n:(x + 1) * n]
        if n <= W:
            return np.repeat(np.repeat(g, W // n, 0), W // n, 1)
        return g.reshape(W, n // W, W, n // W).any((1, 3))

    def ref(self, k, x, y):
        off, ln = self.file.ref(hx.tile_id(k, x, y))
        return (self.path, off, ln)


def hilbert_xy(z, d):
    """inverse of the Hilbert part of hpxd2.tile_id, for an array of positions within zoom z"""
    d = d.copy(); x = np.zeros_like(d); y = np.zeros_like(d); s = 1
    while s < (1 << z):
        rx = 1 & (d // 2); ry = 1 & (d ^ rx)
        flip = (ry == 0) & (rx == 1)
        x = np.where(flip, s - 1 - x, x); y = np.where(flip, s - 1 - y, y)
        swap = ry == 0
        x, y = np.where(swap, y, x), np.where(swap, x, y)
        x += s * rx; y += s * ry
        d //= 4; s *= 2
    return x, y


# ----------------------------------------------------------------------------------------------------- coding

def quantize(h, div):
    return (np.floor(h.astype(np.float64) * div + 0.5) / div).astype(np.float32)


def same(a, b):
    return np.array_equal(a, b, equal_nan=True)


def halve(h):
    return h.reshape(256, 2, 256, 2).mean((1, 3))


def compose(nat, face, k, x, y, children, built):
    """Values of a tile of Norder 8 or coarser. children: {0..3: 256 x 256 means}; built(c): is quadrant c part of the build.
    A quadrant that is not built keeps what the national file has (0 m without one)."""
    o = nat.old(face, k, x, y)
    cov = nat.covered(face, k, x, y)
    h = np.zeros((W, W), np.float32) if o is None else strip.values(o[0], o[1]).copy()
    for c in range(4):
        if not built(c):
            continue
        q = (slice((c >> 1) * 256, (c >> 1) * 256 + 256), slice((c & 1) * 256, (c & 1) * 256 + 256))
        h[q] = np.where(cov[q], h[q], children.get(c, 0.0))
    return h


def code(nat, face, k, x, y, h, div, parent):
    """(stored: bytes or a reference into the national file, fill, valid)"""
    o = nat.old(face, k, x, y)
    if o is not None and same(h, strip.values(o[0], o[1])):
        po = nat.old(face, k - 1, x >> 1, y >> 1) if k else None
        if parent is None or (po is not None and np.array_equal(po[0], parent[0])
                              and (po[1] is None) == (parent[1] is None) and (po[1] is None or np.array_equal(po[1], parent[1]))):
            return nat.ref(k, x, y), o[0], o[1]
    res = hx.encode_tile(h, 0, div, parent, (x & 1) | ((y & 1) << 1), level=ZLIB_LEVEL)
    assert res is not None and same(strip.values(res[1], res[2]), h), "coding is not lossless"
    return res[0], res[1], res[2]


def tile_values(nat, face, k, x, y, h):
    o = nat.old(face, k, x, y)
    div = o[2] if o is not None else 1
    return quantize(h, div), div


# ----------------------------------------------------------------------------------------------------- one block

def spill(stored, path):
    """write the coded blobs of a dictionary into one file and leave references to them (path, offset, length)"""
    at = 0
    with open(path + ".tmp", "wb") as fh:
        for t, v in stored.items():
            if not isinstance(v, tuple):
                fh.write(v)
                stored[t] = (path, at, len(v))
                at += len(v)
    os.replace(path + ".tmp", path)

G = {}


def init_worker(national, glo30, work):
    G.update(nat=National(national), glo=Glo30(glo30), work=work)


def part_path(work, f, bx, by):
    return os.path.join(work, "parts", f"{f}_{bx}_{by}")


def build_block(job):
    f, bx, by, nine = job
    nat, glo, work = G["nat"], G["glo"], G["work"]
    out = part_path(work, f, bx, by)
    if os.path.exists(out + ".pkl") and os.path.exists(out + ".n7.npy"):
        return 0
    nine = {tuple(t) for t in nine}
    values, divs = {}, {}
    for x in range(bx * 4, bx * 4 + 4):
        for y in range(by * 4, by * 4 + 4):
            o, cov = nat.old(f, NATIVE, x, y), nat.covered(f, NATIVE, x, y)
            if o is None:
                assert not cov.any()
                if (x, y) not in nine:
                    continue
                h = glo.tile(f, x, y)
                if not h.any():
                    continue                      # sea: no tile
            else:
                h = np.where(cov, strip.values(o[0], o[1]), glo.tile(f, x, y)) if (x, y) in nine else strip.values(o[0], o[1])
            values[(NATIVE, x, y)], divs[(NATIVE, x, y)] = tile_values(nat, f, NATIVE, x, y, h.astype(np.float32))
    for k, side in ((8, 2), (7, 1)):
        for x in range(bx * side, bx * side + side):
            for y in range(by * side, by * side + side):
                kids = {c: halve(values[(k + 1, 2 * x + (c & 1), 2 * y + (c >> 1))]) for c in range(4)
                        if (k + 1, 2 * x + (c & 1), 2 * y + (c >> 1)) in values}
                if not kids and not nat.has(f, k, x, y):
                    continue
                h = compose(nat, f, k, x, y, kids, lambda c: True)
                values[(k, x, y)], divs[(k, x, y)] = tile_values(nat, f, k, x, y, h)
    stored, dec = {}, {}
    if (7, bx, by) in values:
        top = values[(7, bx, by)]
        valid = ~np.isnan(top)
        dec[(7, bx, by)] = (np.nan_to_num(top), None if valid.all() else valid)
        o = nat.old(f, 7, bx, by)
        if o is not None and same(top, strip.values(o[0], o[1])):
            dec[(7, bx, by)] = (o[0], o[1])
    for k, x, y in sorted(t for t in values if t[0] > 7):
        blob, fill, valid = code(nat, f, k, x, y, values[(k, x, y)], divs[(k, x, y)], dec[(k - 1, x >> 1, y >> 1)])
        stored[(k, x, y)], dec[(k, x, y)] = blob, (fill, valid)
    # Japan below Norder 9: only the children of a Norder 9 tile that decodes otherwise are coded again; they decode as
    # before, so everything under them is taken byte for byte
    for k, x, y in [t for t in values if t[0] == NATIVE]:
        o = nat.old(f, k, x, y)
        if o is None:
            continue
        unchanged = np.array_equal(o[0], dec[(k, x, y)][0])
        for c in range(4):
            cx, cy = 2 * x + (c & 1), 2 * y + (c >> 1)
            if not nat.has(f, k + 1, cx, cy):
                continue
            if unchanged:
                stored[(k + 1, cx, cy)] = nat.ref(k + 1, cx, cy)
            else:
                old = nat.old(f, k + 1, cx, cy)
                stored[(k + 1, cx, cy)] = code(nat, f, k + 1, cx, cy, strip.values(old[0], old[1]), old[2], dec[(k, x, y)])[0]
            stack = [(k + 1, cx, cy)]
            while stack:
                pk, px, py = stack.pop()
                for d in range(4):
                    t = (pk + 1, 2 * px + (d & 1), 2 * py + (d >> 1))
                    if nat.has(f, *t):
                        stored[t] = nat.ref(*t)
                        stack.append(t)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    top = values.get((7, bx, by))
    spill(stored, out + ".bin")
    with open(out + ".tmp.npy", "wb") as fh:
        np.save(fh, np.zeros((0, 0), np.float32) if top is None else top)
    os.replace(out + ".tmp.npy", out + ".n7.npy")
    with open(out + ".tmp", "wb") as fh:
        pickle.dump(stored, fh, protocol=4)
    os.replace(out + ".tmp", out + ".pkl")
    return len(stored)


# ----------------------------------------------------------------------------------------------------- commands

def cmd_plan(national, glo30, work):
    nat, glo = National(national), Glo30(glo30)
    os.makedirs(work, exist_ok=True)
    n7 = 1 << BLOCK
    japan = set()                      # blocks with national tiles of Norder 7 and finer
    base = [(4**k - 1) // 3 for k in range(FINEST + 2)]
    ids = nat.file.ids
    for k in range(BLOCK, FINEST + 1):
        x, y = hilbert_xy(k, ids[(ids >= base[k]) & (ids < base[k + 1])] - base[k])
        japan |= set(zip((x >> (k - BLOCK)).tolist(), (y >> (k - BLOCK)).tolist()))
    u = np.linspace(0, 1, 33)
    U, V = np.meshgrid(u, u)
    blocks, cells = [], set()
    for f in FACES:
        for bx in range(n7):
            ys = np.arange(n7)
            lon, _ = eq.xyf_to_lonlat(f, (bx + U[::8, ::8][None]) / n7, (ys[:, None, None] + V[::8, ::8][None]) / n7)
            near = ((lon >= WEST - 2) & (lon <= EAST + 2)).any((1, 2))
            for by in ys[near | np.array([f == JAPAN_FACE and (bx, y) in japan for y in ys])].tolist():
                nine = []
                for x in range(bx * 4, bx * 4 + 4):
                    for y in range(by * 4, by * 4 + 4):
                        lon, lat = eq.xyf_to_lonlat(f, (x + U) / 512, (y + V) / 512)
                        if not ((lon >= WEST) & (lon <= EAST)).any():
                            continue
                        touched = set(zip(np.floor(lon).astype(int).ravel().tolist(),
                                          np.clip(np.floor(lat).astype(int), -90, 89).ravel().tolist()))
                        published = {(lo, la) for lo, la in touched if cell_name(wrap(lo), la) in glo.listed}
                        if not published:
                            continue
                        nine.append((x, y))
                        cells |= {(lo + i, la - j) for lo, la in published for i in (0, 1) for j in (0, 1)}
                is_japan = f == JAPAN_FACE and (bx, by) in japan
                if not nine and not is_japan:
                    continue
                blocks.append([f, bx, by, nine])
        print(f"face {f}: {sum(b[0] == f for b in blocks)} blocks", flush=True)
    missing_japan = japan - {(b[1], b[2]) for b in blocks if b[0] == JAPAN_FACE}
    assert not missing_japan, f"national blocks left out: {sorted(missing_japan)[:5]}"
    names = sorted({cell_name(wrap(lo), la) for lo, la in cells} & glo.listed)
    json.dump({"west": WEST, "east": EAST, "blocks": blocks, "japan": sorted(japan), "national": len(ids)}, open(os.path.join(work, "plan.json"), "w"))
    open(os.path.join(work, "cells.txt"), "w").write("\n".join(names) + "\n")
    for f in FACES:
        of = [b for b in blocks if b[0] == f]
        print(f"face {f}: {len(of)} blocks, {sum(len(b[3]) for b in of)} Norder 9 tiles at most")
    print(f"{len(blocks)} blocks, {len(names)} GLO-30 cells")


def jobs_of(work, units):
    """the planned blocks inside the units"""
    want = []
    for u in units:
        if u == "japan":
            continue
        p = u.split(":")
        k, x, y = (0, 0, 0) if len(p) == 1 else (int(p[1]), *map(int, p[2].split(",")))
        assert 0 <= k <= BLOCK, u
        want.append((int(p[0]), k, x, y))
    plan = json.load(open(os.path.join(work, "plan.json")))
    japan = {tuple(b) for b in plan["japan"]}
    got = [(f, bx, by, nine) for f, bx, by, nine in plan["blocks"]
           if (f == JAPAN_FACE and (bx, by) in japan)
           or any(f == uf and bx >> (BLOCK - k) == x and by >> (BLOCK - k) == y for uf, k, x, y in want)]
    assert got, f"no planned block in {units}"
    return got


def cmd_blocks(national, glo30, work, workers, *units):
    jobs = jobs_of(work, units)
    nat = National(national)
    japan = {(x >> 11, y >> 11) for y, x in zip(*np.nonzero(nat.mask))}       # Norder 2 tiles of face 1 with finest tiles
    del nat
    groups = {}
    for j in jobs:
        groups.setdefault((j[0], j[1] >> 5, j[2] >> 5), []).append(j)
    order = sorted(groups, key=lambda g: (FACES.index(g[0]), not (g[0] == JAPAN_FACE and g[1:] in japan), hx.tile_id(2, g[1], g[2])))
    t0, tiles, done = time.time(), 0, 0
    with mp.Pool(int(workers), init_worker, (national, glo30, work), maxtasksperchild=200) as pool:
        for g in order:
            name = f"{g[0]}:2:{g[1]},{g[2]}"
            for n in pool.imap_unordered(build_block, sorted(groups[g], key=lambda j: hx.tile_id(BLOCK, j[1], j[2]))):
                tiles += n; done += 1
                if done % 100 == 0:
                    print(f"{done}/{len(jobs)} blocks, {tiles} tiles, {(time.time() - t0) / 60:.0f} min (in {name})", flush=True)
            print(f"unit {name} done: {len(groups[g])} blocks; {done}/{len(jobs)} in {(time.time() - t0) / 60:.0f} min", flush=True)
    print("blocks done", flush=True)


def cmd_top(national, glo30, work, out, *units):
    nat = National(national)
    jobs = jobs_of(work, units)
    built = {(f, bx, by) for f, bx, by, _ in jobs}

    def n7(f, x, y):
        a = np.load(part_path(work, f, x, y) + ".n7.npy")
        return None if a.size == 0 else a

    chain = {(f, k, bx >> (BLOCK - k), by >> (BLOCK - k)) for f, bx, by in built for k in range(BLOCK)}
    covers = {(f, k, x >> (BLOCK - k), y >> (BLOCK - k)) for f, x, y in built for k in range(BLOCK + 1)}
    # Values go to files and only the halved values of one level stay in memory. A decoded tile has the values it was
    # coded from (lossless, rounded before), so a parent is read back from its file instead of being kept.
    folder = os.path.join(work, "top")
    shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder)
    have, halves = set(), {}
    for k in range(BLOCK - 1, -1, -1):
        level = {}
        for f, x, y in sorted((f, x, y) for f, kk, x, y in chain if kk == k):
            kids = {}
            for c in range(4):
                cx, cy = 2 * x + (c & 1), 2 * y + (c >> 1)
                if k + 1 < BLOCK:
                    if (f, cx, cy) in halves:
                        kids[c] = halves[(f, cx, cy)]
                elif (f, cx, cy) in built:
                    a = n7(f, cx, cy)
                    if a is not None:
                        kids[c] = halve(a)
            if not kids and not nat.has(f, k, x, y):
                continue
            h = compose(nat, f, k, x, y, kids, lambda c: (f, k + 1, 2 * x + (c & 1), 2 * y + (c >> 1)) in covers)
            h, div = tile_values(nat, f, k, x, y, h)
            np.save(os.path.join(folder, f"{f}_{k}_{x}_{y}.npy"), h)
            have.add((f, k, x, y, div))
            level[(f, x, y)] = halve(h)
        halves = level
    del halves
    print(f"{len(have)} tiles of Norder 0 to 6 composed", flush=True)

    @functools.lru_cache(maxsize=32)
    def decoded(f, k, x, y):
        h = np.load(os.path.join(folder, f"{f}_{k}_{x}_{y}.npy"))
        o = nat.old(f, k, x, y)
        if o is not None and same(h, strip.values(o[0], o[1])):
            return o[0], o[1]
        valid = ~np.isnan(h)
        return np.nan_to_num(h), None if valid.all() else valid

    stored = {}
    codes = open(os.path.join(folder, "blobs.tmp"), "wb")
    blobs, at = os.path.join(folder, "blobs.bin"), 0

    def keep(t, blob):
        nonlocal at
        if isinstance(blob, tuple):
            stored[t] = blob
        else:
            codes.write(blob); stored[t] = (blobs, at, len(blob)); at += len(blob)

    for f, k, x, y, div in sorted(have, key=lambda t: (t[1], t)):
        h = np.load(os.path.join(folder, f"{f}_{k}_{x}_{y}.npy"))
        keep((f, k, x, y), code(nat, f, k, x, y, h, div, decoded(f, k - 1, x >> 1, y >> 1) if k else None)[0])
    for f, x, y in sorted(built):
        a = n7(f, x, y)
        if a is None:
            continue
        o = nat.old(f, BLOCK, x, y)
        keep((f, BLOCK, x, y), code(nat, f, BLOCK, x, y, a, o[2] if o is not None else 1, decoded(f, BLOCK - 1, x >> 1, y >> 1))[0])
    codes.close(); os.replace(codes.name, blobs)
    print("Norder 0 to 7 coded", flush=True)

    os.makedirs(out, exist_ok=True)
    faces, total, count = [], 0, 0
    levels = {str(k): {"tol": 0, "tiles": 0, "bytes": 0} for k in range(FINEST + 1)}
    for f in sorted({b[0] for b in built}):
        of = {t[1:]: v for t, v in stored.items() if t[0] == f}
        for ff, bx, by in sorted(built):
            if ff == f:
                of.update(pickle.load(open(part_path(work, f, bx, by) + ".pkl", "rb")))
        if not of:
            continue
        for (k, x, y), v in of.items():
            levels[str(k)]["tiles"] += 1
            levels[str(k)]["bytes"] += v[2]
        box = face_box(f, [(x, y) for k, x, y in of if k == NATIVE])
        meta = {"name": "tasuki", "healpix": {"scheme": "healpix-face", "face": f, "z": "Norder", "x": "ix", "y": "iy", "tileY": "up"}}
        path = os.path.join(out, f"face{f}.pmtiles")
        hx.write_pmtiles(path + ".part", of, meta, box, (0, max(k for k, _, _ in of)))
        os.replace(path + ".part", path)
        size = os.path.getsize(path); total += size; count += len(of)
        faces.append({"face": f, "file": f"face{f}.pmtiles", "tiles": len(of), "bytes": size})
        print(f"face {f}: {len(of)} tiles, {size / 1e9:.2f} GB", flush=True)
    index = {"made": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()), "lat": "authalic", "ellipsoid": "GRS80",
             "source": "Project Yotei (Tasuki): GSI Fundamental Geospatial Data, processed, and Copernicus GLO-30",
             "attribution": ATTRIBUTION, "kind": "raster-dem", "format": "hpxd", "encoding": "hpxd-v2", "width": W,
             "minOrder": 0, "maxOrder": FINEST, "rootOrder": 0, "tol": 0, "levels": levels, "faces": faces,
             "tiles": count, "bytes": total, "units": list(units)}
    json.dump(index, open(os.path.join(out, "index.json"), "w"), indent=1)
    print(f"{count} tiles, {total / 1e9:.2f} GB")


def face_box(face, nine):
    """west, south, east, north of the Norder 9 tiles' edges"""
    t = np.array(nine)
    u = np.array([0.0, 0.5, 1.0])
    U, V = np.meshgrid(u, u)
    lon, lat = eq.xyf_to_lonlat(face, (t[:, 0, None, None] + U) / 512, (t[:, 1, None, None] + V) / 512)
    return float(lon.min()), float(lat.min()), float(lon.max()), float(lat.max())


ATTRIBUTION = ("Geospatial Information Authority of Japan (GSI), Fundamental Geospatial Data (DEM), processed "
               "(国土地理院 基盤地図情報(数値標高モデル)を加工して作成). Outside Japan and at sea: produced using Copernicus "
               "WorldDEM-30 (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS "
               "by the European Union and ESA; all rights reserved. The organisations in charge of the Copernicus programme "
               "by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30. "
               "Subject to the terms of GSI (including the Survey Act) and of Copernicus.")


if __name__ == "__main__":
    {"plan": cmd_plan, "blocks": cmd_blocks, "top": cmd_top}[sys.argv[1]](*sys.argv[2:])
