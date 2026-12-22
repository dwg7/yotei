# The margin the map may move in (inventory "view_lonlat"), made from the same source tiers as the inside (1 m > 5 m >
# 10 m > GLO-30): every Norder-11 tile (pixels of about 6 m) that reaches into the view. pyramid.py uses these where
# there are no finer children, so the finest tiles meet a surface from the same data and not GLO-30, which stands
# several metres higher over forest.
#   YOTEI_SITE=<site>_F10 YOTEI_INPUTS=inputs_<site> .venv/bin/python -I tools/outside.py < /dev/null
import importlib.util as iu, json, os, sys
import multiprocessing as mp
import numpy as np

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORDER, W = 11, 512


def load(name, path):
    sp = iu.spec_from_file_location(name, path); m = iu.module_from_spec(sp); sp.loader.exec_module(m); return m


def resampler():
    """tools/resample.py reading the source copies named by YOTEI_INPUTS."""
    r = load("resample", os.path.join(root, "tools", "resample.py"))
    r.P = dict(r.P, inputs=os.path.join(root, os.environ["YOTEI_INPUTS"]))
    return r


_r = None
_b = None


def tile(order, face, ix, iy):
    """One tile from the source tiers, with the coast treated as inside the window (Y15, Y22)."""
    global _r, _b
    _r = _r or resampler()
    if _b is None:
        _b = load("blend", os.path.join(root, "tools", "blend.py"))
    _b.FRINGE = 64 >> (13 - order)             # the same distance on the ground as at order 13
    layers = {}
    h, l = _r.resample_tile(order, face, ix, iy, layers=layers)
    _, h, _ = _b.apply_fringe(layers, h, l, layers[4])
    return h


def job(args):
    face, ix, iy, out = args
    h = tile(ORDER, face, ix, iy)
    np.save(os.path.join(out, f"{ix}_{iy}.h.npy"), h)
    return float(np.mean(~np.isnan(h)))


if __name__ == "__main__":
    site = load("site_", os.path.join(root, "tools", "site.py"))
    P = site.paths(root)
    eq = load("eqhealpix", os.path.join(root, "tools", "eqhealpix.py"))
    inv = json.load(open(P["inventory"]))
    face, n = inv["face"], 2 ** ORDER
    w, s, e, nn = inv["view_lonlat"]
    _, x, y = eq.lonlat_to_xyf(np.array([w, e, w, e]), np.array([s, s, nn, nn]))
    ii, jj = np.meshgrid(np.arange(int(x.min() * n) - 2, int(x.max() * n) + 3),
                         np.arange(int(y.min() * n) - 2, int(y.max() * n) + 3), indexing="ij")
    keep = np.zeros(ii.shape, dtype=bool)
    for a in np.linspace(0, 1, 5):          # a tile reaches into the view when any of these points of it does
        for b in np.linspace(0, 1, 5):
            lon, lat = eq.xyf_to_lonlat(np.full(ii.shape, face), (ii + a) / n, (jj + b) / n)
            keep |= (lon >= w) & (lon <= e) & (lat >= s) & (lat <= nn)
    out = os.path.join(P["work"], "view11"); os.makedirs(out, exist_ok=True)
    jobs = [(face, int(i), int(j), out) for i, j in zip(ii[keep], jj[keep])]
    with mp.get_context("spawn").Pool(int(os.environ.get("YOTEI_WORKERS", "4"))) as pool:
        cover = list(pool.imap_unordered(job, jobs))
    print(f"view: {len(jobs)} Norder-{ORDER} tiles, {100 * np.mean(cover):.1f}% of their pixels from the sources")
