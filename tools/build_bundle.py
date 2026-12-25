# Builds the pilot bundle: hpxd v2 tiles for Norder 5..13 from the float grids in work/n{5..13}, closed loop, then
# out/face1.pmtiles + out/index.json. Per level it reports the coding error against the float grid (C4) and the bytes.
# Also writes work/hpxd/{k}/{ix}_{iy}.bin (stored tile) and work/dec/{k}/{ix}_{iy}.f32 (+ .v mask) for the decoder check.
# Run: /opt/homebrew/bin/python3 -I tools/build_bundle.py --levels "5-8:1,9-13:4" [--tol 0] [--workers 4] [--out out]
import sys
import argparse, importlib.util, json, os, time
import numpy as np

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import importlib.util as _iu
_sp = _iu.spec_from_file_location("site_", os.path.join(root, "tools", "site.py")); _site = _iu.module_from_spec(_sp); _sp.loader.exec_module(_site)
P = _site.paths(root)
def load(name):
    sp = importlib.util.spec_from_file_location(name, os.path.join(root, "tools", name + ".py"))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
hx = load("hpxd2")
W = 512
ROOT_ORDER, MAX_ORDER, FACE = int(os.environ.get("YOTEI_ROOT", "5")), 13, 1


def parse_levels(spec):
    div = {}
    for part in spec.split(","):
        rng, d = part.split(":")
        a, _, b = rng.partition("-")
        for k in range(int(a), int(b or a) + 1):
            div[k] = int(d)
    return div


def parent_state(k, ix, iy):
    base = os.path.join(P["work"], "dec", str(k - 1), f"{ix >> 1}_{iy >> 1}")
    fill = np.fromfile(base + ".f32", dtype=np.float32).reshape(W, W)
    vp = base + ".v"
    valid = np.fromfile(vp, dtype=np.uint8).reshape(W, W).astype(bool) if os.path.exists(vp) else None
    return fill, valid


def job(a):
    k, ix, iy, div, tol = a
    h = np.load(os.path.join(P["work"], f"n{k}", f"{ix}_{iy}.h.npy"))
    if k == ROOT_ORDER:
        res = hx.encode_tile(h, tol, div)
    else:
        res = hx.encode_tile(h, tol, div, parent_state(k, ix, iy), (ix & 1) | ((iy & 1) << 1))
    if res is None:
        return k, ix, iy, None
    stored, fill, valid, nq = res
    d1 = os.path.join(P["work"], "hpxd", str(k)); d2 = os.path.join(P["work"], "dec", str(k))
    os.makedirs(d1, exist_ok=True); os.makedirs(d2, exist_ok=True)
    with open(os.path.join(d1, f"{ix}_{iy}.bin"), "wb") as fh:      # closed here: an error at closing would else be lost (full disk)
        fh.write(stored)
    fill.tofile(os.path.join(d2, f"{ix}_{iy}.f32"))
    vpath = os.path.join(d2, f"{ix}_{iy}.v")
    if valid is not None:
        valid.astype(np.uint8).tofile(vpath)
    elif os.path.exists(vpath):
        os.remove(vpath)
    ok = ~np.isnan(h)
    e = fill[ok].astype(np.float64) - h[ok].astype(np.float64)
    return k, ix, iy, (len(stored), float((e ** 2).sum()), float(np.abs(e).max()), int(ok.sum()))


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import editions  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--levels", default="5-8:1,9-13:4"); ap.add_argument("--tol", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--out", default=P["out"])
    ap.add_argument("--only-up-to", type=int, default=MAX_ORDER)
    a = ap.parse_args()
    div = parse_levels(a.levels)
    import multiprocessing as mp
    stats = {}; made = []; t0 = time.time()
    for k in range(ROOT_ORDER, a.only_up_to + 1):
        tiles = sorted(tuple(map(int, os.path.basename(f).split(".")[0].split("_"))) for f in os.listdir(os.path.join(P["work"], f"n{k}")) if f.endswith(".h.npy"))
        with mp.get_context("spawn").Pool(a.workers) as pool:
            res = pool.map(job, [(k, ix, iy, div[k], a.tol) for ix, iy in tiles], chunksize=4)
        got = [r for r in res if r[3] is not None]
        assert len(got) == len(tiles), f"level {k}: tiles with no valid pixel"
        made += [(k, r[1], r[2]) for r in got]
        if k > ROOT_ORDER:
            have = {(r[1], r[2]) for r in got}
            parents = set(map(tuple, (np.array(list(have)) >> 1).tolist()))
        nb = sum(r[3][0] for r in got); sq = sum(r[3][1] for r in got); n = sum(r[3][3] for r in got); mx = max(r[3][2] for r in got)
        stats[k] = {"tiles": len(got), "bytes": nb, "div": div[k], "tol": a.tol, "rms": (sq / n) ** 0.5, "max": mx}
        print(f"Norder {k:2d}: div {div[k]} tol {a.tol}: {len(got):4d} tiles, {nb / 1e6:8.2f} MB ({nb / len(got) / 1e3:6.1f} KB/tile), "
              f"coding error rms {stats[k]['rms']:.4f} m max {mx:.3f} m  [{time.time() - t0:.0f} s]", flush=True)
    os.makedirs(a.out, exist_ok=True)
    tiles = {(k, ix, iy): open(os.path.join(P["work"], "hpxd", str(k), f"{ix}_{iy}.bin"), "rb").read() for k, ix, iy in made}
    inv = json.load(open(P["inventory"]))
    ed = editions.of(inv)
    w = inv["window_lonlat"]
    area = os.environ.get("YOTEI_AREA", "yotei")
    title = {"yotei": "Mt. Yotei", "chikyu": "Cape Chikyu, Muroran", "shiripa": "Mt. Shiripa, Yoichi", "oshima": "Oshima Peninsula"}.get(area, area)
    ATTRIBUTION = ("GSI Fundamental Geospatial Data (DEM), processed (resampled and re-tiled) by the Yotei project; "
                   "Survey Act use approval applied for, see https://github.com/dwg7/yotei. Sea: produced using Copernicus WorldDEM-30 "
                   "\u00a9 DLR e.V. 2010-2014 and \u00a9 Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.")
    meta = {"name": f"yotei-{area}", "healpix": {"scheme": "healpix-face", "face": FACE, "z": "Norder", "x": "ix", "y": "iy", "tileY": "up"},
            "description": f"Project Yotei: {title}, elevation on EqualTiles A (HEALPix, authalic, GRS80), hpxd version 1/2.", "attribution": ATTRIBUTION}
    rl, ml, dl = hx.write_pmtiles(os.path.join(a.out, "face1.pmtiles"), tiles, meta, (w[0], w[1], w[2], w[3]), (ROOT_ORDER, a.only_up_to))
    nbytes = os.path.getsize(os.path.join(a.out, "face1.pmtiles"))
    index = {"made": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()), "lat": "authalic", "ellipsoid": "GRS80",
             "source": f"Project Yotei ({title}) from GSI Fundamental Geospatial Data DEM (1 m, 5 m, 10 m) and Copernicus GLO-30 (sea), resampled once onto HEALPix cells",
             "attribution": ATTRIBUTION,
             "editions": ed,
             "kind": "raster-dem", "format": "hpxd", "encoding": "hpxd-v2", "width": W,
             "minOrder": ROOT_ORDER, "maxOrder": a.only_up_to, "rootOrder": ROOT_ORDER, "tol": a.tol,
             "levels": {str(k): {"div": s["div"], "tol": s["tol"], "tiles": s["tiles"], "bytes": s["bytes"]} for k, s in stats.items()},
             "faces": [{"face": FACE, "file": "face1.pmtiles", "tiles": len(tiles), "bytes": nbytes}], "tiles": len(tiles), "bytes": nbytes}
    json.dump(index, open(os.path.join(a.out, "index.json"), "w"), indent=1)
    print(f"face1.pmtiles: {len(tiles)} tiles, {nbytes / 1e6:.1f} MB (directory {rl} B, metadata {ml} B, data {dl / 1e6:.1f} MB)")
    json.dump(stats, open(os.path.join(P["work"], "build_stats.json"), "w"))
