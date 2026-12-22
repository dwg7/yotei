# Builds levels 12 down to 5 from the Norder-13 float grids: every parent pixel is the mean of its four children
# (HEALPix cells are nested and of equal area, so this is the area mean of the finest data, no second resampling).
# A parent pixel is valid when at least YOTEI_MINCHILD (default 2) of its 4 children are valid (mean of the valid ones), like the 0.5 cover of
# the finest level. Then checks C3 with an independent route (global pixel coordinates, not the tile-quadrant code).
# Run: /opt/homebrew/bin/python3 -I tools/pyramid.py < /dev/null
import os, glob, json, sys
import numpy as np

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import importlib.util as _iu
_sp = _iu.spec_from_file_location("site_", os.path.join(root, "tools", "site.py")); _site = _iu.module_from_spec(_sp); _sp.loader.exec_module(_site)
P = _site.paths(root)
W, TOP, BOTTOM = 512, 13, 5
work = P["work"]
VIEW_ORDER = 11
HAS_VIEW = os.path.isdir(os.path.join(work, "view11"))
MINCHILD = int(os.environ.get("YOTEI_MINCHILD", "2"))   # a parent pixel is valid when at least this many of its 4 children are


def load_level(k):
    return load_level_dir(os.path.join(work, f"n{k}"))


def load_level_dir(folder):
    d = {}
    for f in glob.glob(os.path.join(folder, "*.h.npy")):
        ix, iy = map(int, os.path.basename(f).split(".")[0].split("_"))
        d[(ix, iy)] = f
    return d


def half(a):
    """2 x 2 means of a (rows, cols) float32 array with NaN; valid when at least 2 of 4 are valid."""
    b = a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2)
    v = ~np.isnan(b)
    cnt = v.sum(axis=(1, 3))
    tot = np.where(v, b, 0).sum(axis=(1, 3), dtype=np.float64)
    with np.errstate(invalid="ignore", divide="ignore"):
        m = (tot / cnt).astype(np.float32)
    m[cnt < MINCHILD] = np.nan
    return m


def build():
    if os.path.isdir(os.path.join(work, f"n{TOP}")) is False:
        sys.exit("run resample.py first")
    for k in range(TOP - 1, BOTTOM - 1, -1):
        child = load_level(k + 1)
        parents = sorted({(ix >> 1, iy >> 1) for ix, iy in child})
        out = os.path.join(work, f"n{k}"); os.makedirs(out, exist_ok=True)
        for (px, py) in parents:
            P = np.full((W, W), np.nan, dtype=np.float32)
            for b in (0, 1):           # b: row bit (iy), a: column bit (ix); SPEC: child i at column i&1, row i>>1
                for a in (0, 1):
                    f = child.get((2 * px + a, 2 * py + b))
                    if f is not None:
                        P[b * W // 2:(b + 1) * W // 2, a * W // 2:(a + 1) * W // 2] = half(np.load(f))
            np.save(os.path.join(out, f"{px}_{py}.h.npy"), P)
        print(f"Norder {k}: {len(parents)} tiles")
        if k == VIEW_ORDER:
            add_view(out)


def add_view(out):
    """The margin around the data (tools/outside.py): used where a level-11 pixel has no children."""
    for (ix, iy), f in load_level_dir(os.path.join(work, "view11")).items():
        v = np.load(f); p = os.path.join(out, f"{ix}_{iy}.h.npy")
        if os.path.exists(p):
            h = np.load(p); m = np.isnan(h); h[m] = v[m]; v = h
        np.save(p, v)


def check(samples=3000, seed=5):
    """C3: parent pixel vs the mean of its four children found through global pixel coordinates."""
    rng = np.random.default_rng(seed)
    worst = 0.0; total = 0
    for k in range(TOP - 1, BOTTOM - 1, -1):
        par, chi = load_level(k), load_level(k + 1)
        keys = list(par); cache = {}
        def get(level, tile):
            key = (level, tile)
            if key not in cache:
                f = (par if level == k else chi).get(tile)
                cache[key] = np.load(f) if f else None
            return cache[key]
        for _ in range(samples // 8):
            tix, tiy = keys[rng.integers(len(keys))]
            P = get(k, (tix, tiy))
            valid = np.argwhere(~np.isnan(P))
            if len(valid) == 0:
                continue
            for r, c in valid[rng.integers(len(valid), size=8)]:
                X, Y = tix * W + int(c), tiy * W + int(r)        # global pixel coordinates at this level
                vals = []
                for dy in (0, 1):
                    for dx in (0, 1):
                        gx, gy = 2 * X + dx, 2 * Y + dy
                        C = get(k + 1, (gx // W, gy // W))
                        vals.append(np.nan if C is None else C[gy % W, gx % W])
                v = np.array(vals, dtype=np.float64); ok = ~np.isnan(v)
                if HAS_VIEW and k == VIEW_ORDER and not ok.any():
                    continue                                    # a margin pixel: it has no children to agree with
                if ok.sum() < MINCHILD:
                    worst = max(worst, 1e9); continue
                worst = max(worst, abs(float(P[r, c]) - v[ok].mean())); total += 1
    return worst, total


if __name__ == "__main__":
    build()
    w, n = check()
    print(f"C3: {n} parent pixels checked against their children, max difference {w:.2e} m (accept <= 1e-4)")
    sys.exit(0 if w <= 1e-4 else 1)
