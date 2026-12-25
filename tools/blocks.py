# Builds a large area block by block (Y38). A block is one Norder-7 HEALPix tile (64 x 64 finest tiles, about 50 km).
# The finest tiles are the ones with GSI files under them, and one ring around them. A block resamples its tiles and one
# tile beyond (the seam rule looks one tile around), so blocks meet as if the area had been built in one piece; the
# per-tier layers are removed as soon as the block is blended. Then Norder 0 to 6 are made from all blocks' Norder 7,
# each block is encoded on its own, and the bundle is written tile by tile. Every step skips what is already done.
#   YOTEI_SITE=hokkaido YOTEI_SOURCE_STORE=<store> .venv/bin/python -I tools/blocks.py plan
#   YOTEI_SITE=hokkaido .venv/bin/python -I tools/blocks.py build [--only lon,lat ...]    < /dev/null
#   YOTEI_SITE=hokkaido .venv/bin/python -I tools/blocks.py encode [--only lon,lat ...]
#   YOTEI_SITE=hokkaido .venv/bin/python -I tools/blocks.py bundle
# build resamples and blends; encode also makes Norder 0 to 6 (a view of the whole area needs them, Y39); with --only just the blocks holding those points.
import argparse, csv, fcntl, importlib.util as iu, json, math, os, shutil, sys, time
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor
import numpy as np

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(root, "tools"))


def load(name):
    sp = iu.spec_from_file_location(name, os.path.join(root, "tools", name + ".py"))
    m = iu.module_from_spec(sp); sp.loader.exec_module(m); return m


P = load("site").paths(root)
WORK = P["work"]
FACE, W, BLOCK, ROOT = 1, 512, 7, 0
os.environ["YOTEI_ROOT"] = str(ROOT)      # for build_bundle.py, in the workers too
SPAN = 2 ** (13 - BLOCK)
WORKERS = int(os.environ.get("YOTEI_WORKERS", "4"))
TIERS = ["jpnational1", "jpnational5", "jpnational10", "jpnationalsea"]
R = 6378137.0


def area(lon, lat):
    """Hokkaido with the islands up to Etorofu; the north of Aomori (Shimokita) is left out."""
    return 41.33 < lat < 45.7 and 139.2 < lon < 149.2 and not (lat < 41.56 and lon > 140.7)


def lonlat(x, y):
    return math.degrees(x / R), math.degrees(2 * math.atan(math.exp(y / R)) - math.pi / 2)


def ring(tiles):
    return {(x + dx, y + dy) for x, y in tiles for dx in (-1, 0, 1) for dy in (-1, 0, 1)}


def key(t):
    return f"{t[0]}_{t[1]}"


def workers(*init):
    """a pool that raises when a worker is killed (multiprocessing.Pool would wait for it for ever)"""
    return ProcessPoolExecutor(WORKERS, mp.get_context("spawn"), *init)


def degree_cells(eq, tiles):
    """the 1 degree cells (west, south) that the tiles reach into"""
    t = np.array(sorted(tiles)); out = set()
    for dx in (0, 0.5, 1):
        for dy in (0, 0.5, 1):
            lo, la = eq.xyf_to_lonlat(np.full(len(t), FACE), (t[:, 0] + dx) / 2 ** 13, (t[:, 1] + dy) / 2 ** 13)
            for m in (-0.002, 0.002):
                out.update(zip(np.floor(lo + m).astype(int).tolist(), np.floor(la + m).astype(int).tolist()))
    return out


def plan():
    eq = load("eqhealpix")
    store = os.environ["YOTEI_SOURCE_STORE"]
    files, land = {}, set()
    for tier in TIERS:                          # the sea tier comes last: its files are the ones under the tiles
        files[tier] = []
        cells = degree_cells(eq, ring(land)) if tier == "jpnationalsea" else set()
        d = os.path.join(P["inputs"], tier); os.makedirs(d, exist_ok=True)
        with open(os.path.join(store, tier, "bounds.csv")) as fh:
            for r in csv.DictReader(fh):
                w, s = lonlat(float(r["left"]), float(r["bottom"])); e, n = lonlat(float(r["right"]), float(r["top"]))
                if not area((w + e) / 2, (s + n) / 2) and (round(w), round(s)) not in cells:
                    continue
                src = os.path.join(store, tier, r["filename"])
                if not os.path.exists(src):
                    sys.exit(f"{tier}: listed but missing: {r['filename']}")
                link = os.path.join(d, r["filename"])
                if not os.path.islink(link):
                    os.symlink(src, link)
                files[tier].append((r["filename"], w, s, e, n))
                if tier != "jpnationalsea":
                    k = 25 if tier == "jpnational10" else 5
                    lo, la = np.meshgrid(np.linspace(w, e, k), np.linspace(s, n, k))
                    _, x, y = eq.lonlat_to_xyf(lo.ravel(), la.ravel())
                    land.update(zip((x * 2 ** 13).astype(int).tolist(), (y * 2 ** 13).astype(int).tolist()))
        print(tier, len(files[tier]), "files", flush=True)
    tiles = sorted(ring(land))
    os.makedirs(WORK, exist_ok=True)
    new = json.dumps({"face": FACE, "tiles": tiles, "files": files}); path = os.path.join(WORK, "plan.json")
    if os.path.isdir(os.path.join(WORK, "done")) and (not os.path.exists(path) or open(path).read() != new):
        sys.exit(f"the plan has changed, and {WORK} holds blocks of the old one: move that folder away first")
    with open(path, "w") as fh:
        fh.write(new)
    print(f"{len(land)} tiles with GSI files, {len(tiles)} with the ring, {len({(x // SPAN, y // SPAN) for x, y in tiles})} blocks")


def read_plan():
    p = json.load(open(os.path.join(WORK, "plan.json")))
    p["tiles"] = {tuple(t) for t in p["tiles"]}
    p["blocks"] = {}
    for x, y in p["tiles"]:
        p["blocks"].setdefault((x // SPAN, y // SPAN), set()).add((x, y))
    return p


def chosen(p, only):
    if not only:
        return sorted(p["blocks"])
    eq = load("eqhealpix")
    out = []
    for s in only:
        lon, lat = map(float, s.split(","))
        _, x, y = eq.lonlat_to_xyf(np.array([lon]), np.array([lat]))
        out.append((int(x[0] * 2 ** BLOCK), int(y[0] * 2 ** BLOCK)))
        assert out[-1] in p["blocks"], f"no data at {s}"
    return out


def block_files(p, b):
    """the source files that reach into the block and its ring"""
    eq = load("eqhealpix")
    t = np.linspace(-1.5 / SPAN, 1 + 1.5 / SPAN, 60)
    x, y = np.meshgrid(b[0] + t, b[1] + t)
    lo, la = eq.xyf_to_lonlat(np.full(x.shape, FACE), x / 2 ** BLOCK, y / 2 ** BLOCK)
    w, s, e, n = lo.min() - 0.005, la.min() - 0.005, lo.max() + 0.005, la.max() + 0.005
    return {tier: [os.path.join(P["inputs"], tier, f[0]) for f in v if f[3] > w and f[1] < e and f[4] > s and f[2] < n]
            for tier, v in p["files"].items()}


_r = None


def init_resample(files):
    global _r
    _r = load("resample"); _r.FILES = files


def resample_job(a):
    x, y, out = a
    layers = {}
    h, l = _r.resample_tile(13, FACE, x, y, layers=layers)
    for t, v in layers.items():
        if not np.isnan(v).all():
            np.save(os.path.join(out, f"{x}_{y}.t{t}.npy"), v)
    np.save(os.path.join(out, f"{x}_{y}.h.npy"), h); np.save(os.path.join(out, f"{x}_{y}.l.npy"), l)


_bl = None


def blend_job(a):
    global _bl
    _bl = _bl or load("blend")
    x, y, src = a
    h, _ = _bl.blend_tile(src, x, y)
    np.save(os.path.join(WORK, "n13", f"{x}_{y}.h.npy"), h)


def parents(child):
    """{parent: grid} from {tile: grid or file} one level finer"""
    half = load("pyramid").half
    out = {}
    for x, y in sorted({(x >> 1, y >> 1) for x, y in child}):
        g = np.full((W, W), np.nan, dtype=np.float32)
        for b in (0, 1):
            for a in (0, 1):
                c = child.get((2 * x + a, 2 * y + b))
                if c is not None:
                    g[b * W // 2:(b + 1) * W // 2, a * W // 2:(a + 1) * W // 2] = half(np.load(c) if isinstance(c, str) else c)
        out[(x, y)] = g
    return out


def finest(tiles):
    return {t: os.path.join(WORK, "n13", key(t) + ".h.npy") for t in tiles}


def done(name):
    return os.path.join(WORK, "done", name)


def mark(name, **info):
    os.makedirs(os.path.join(WORK, "done"), exist_ok=True)
    json.dump(info, open(done(name), "w"))


def used(folder):
    return sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(folder) for f in fs)


def build(p, blocks):
    for d in ("n13", "n7raw"):
        os.makedirs(os.path.join(WORK, d), exist_ok=True)
    for i, b in enumerate(blocks):
        name = f"build_{key(b)}"
        if os.path.exists(done(name)):
            continue
        own = p["blocks"][b]
        need = sorted(ring(own) & p["tiles"])
        files = block_files(p, b)
        tmp = os.path.join(WORK, "tmp", key(b)); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
        t0 = time.time()
        with workers(init_resample, (files,)) as pool:
            list(pool.map(resample_job, [(x, y, tmp) for x, y in need], chunksize=2))
        t1 = time.time(); peak = used(tmp)
        with workers() as pool:
            list(pool.map(blend_job, [(x, y, tmp) for x, y in sorted(own)], chunksize=2))
        grids = finest(own)
        for _ in range(13 - BLOCK):
            grids = parents(grids)
        for t, g in grids.items():
            np.save(os.path.join(WORK, "n7raw", key(t) + ".h.npy"), g)
        shutil.rmtree(tmp)
        info = {"tiles": len(own), "resampled": len(need), "files": {t: len(v) for t, v in files.items()},
                "resample_s": round(t1 - t0), "blend_s": round(time.time() - t1), "tmp_bytes": peak}
        mark(name, **info)
        print(f"block {key(b)} ({i + 1}/{len(blocks)}): {info}", flush=True)


def fill(grids, order, fo, eq):
    """gaps of the coarser levels from GLO-30, as tools/fill_outside.py"""
    for (x, y), g in grids.items():
        m = np.isnan(g)
        if m.any():
            rows, cols = np.nonzero(m)
            lon, lat = eq.pixel_lonlat(order, FACE, x, y, W, cols, rows)
            g[m] = fo.glo30(lon, lat)


def save_level(grids, k):
    d = os.path.join(WORK, f"n{k}"); os.makedirs(d, exist_ok=True)
    for t, g in grids.items():
        np.save(os.path.join(d, key(t) + ".h.npy"), g)


def encode_level(pool, bb, k, tiles):
    div = 1 if k <= 8 else 4
    res = pool.map(bb.job, [(k, x, y, div, 0) for x, y in sorted(tiles)], chunksize=2)
    return {(r[1], r[2]): r[3] for r in res if r[3] is not None}


def encode(p, blocks):
    import build_bundle as bb   # imported by name, so that the workers can be given its job()
    eq = load("eqhealpix")
    os.environ.setdefault("YOTEI_SEA", os.path.join(P["inputs"], "jpnationalsea"))
    fo = load("fill_outside")
    raw = {tuple(map(int, f.split(".")[0].split("_"))): os.path.join(WORK, "n7raw", f) for f in os.listdir(os.path.join(WORK, "n7raw"))}
    # Norder 0 to 6 are made from the blocks built so far, and every block is predicted from them: when that set of
    # blocks has changed (a prototype first, then the whole area), what was encoded before is encoded again
    top = os.path.join(WORK, "done", "top")
    made = sorted(f for f in os.listdir(os.path.join(WORK, "done")) if f.startswith("build_"))
    if not os.path.exists(top) or json.load(open(top))["built"] != made:
        for f in os.listdir(os.path.join(WORK, "done")):
            if f.startswith("encode_"):
                os.remove(done(f))
        for d in ("hpxd", "dec"):
            shutil.rmtree(os.path.join(WORK, d), ignore_errors=True)
        mark("top", built=made)
    with workers() as pool:
        levels = {BLOCK: raw}
        for k in range(BLOCK - 1, ROOT - 1, -1):
            levels[k] = parents(levels[k + 1])
        for k in range(ROOT, BLOCK):                # top down: a child is predicted from the decoded parent
            fill(levels[k], k, fo, eq)
            if k <= 5:                              # rounded to the metre here, so a half does not go up or down with the parent
                levels[k] = {t: np.rint(g) for t, g in levels[k].items()}
            save_level(levels[k], k); encode_level(pool, bb, k, levels[k])
        for i, b in enumerate(blocks):
            name = f"encode_{key(b)}"
            if os.path.exists(done(name)):
                continue
            t0 = time.time()
            levels = {13: finest(p["blocks"][b])}
            for k in range(12, BLOCK - 1, -1):
                levels[k] = parents(levels[k + 1])
            count = bytes_ = 0
            for k in range(BLOCK, 14):
                if k < 13:
                    fill(levels[k], k, fo, eq); save_level(levels[k], k)
                got = encode_level(pool, bb, k, levels[k])
                count += len(got); bytes_ += sum(v[0] for v in got.values())
                if BLOCK < k < 13:                  # keep only what is stored
                    for t in levels[k]:
                        os.remove(os.path.join(WORK, f"n{k}", key(t) + ".h.npy"))
                if k > BLOCK:
                    for t in levels[k - 1]:          # the parents' decoded grids are no longer needed
                        for ext in (".f32", ".v"):
                            f = os.path.join(WORK, "dec", str(k - 1), key(t) + ext)
                            if os.path.exists(f):
                                os.remove(f)
            for t in levels[13]:
                for ext in (".f32", ".v"):
                    f = os.path.join(WORK, "dec", "13", key(t) + ext)
                    if os.path.exists(f):
                        os.remove(f)
            info = {"tiles": count, "bytes": bytes_, "encode_s": round(time.time() - t0)}
            mark(name, **info)
            print(f"block {key(b)} ({i + 1}/{len(blocks)}): {info}", flush=True)


def bundle(p):
    hx, editions = load("hpxd2"), load("editions")
    paths, levels = {}, {}
    for k in range(ROOT, 14):
        d = os.path.join(WORK, "hpxd", str(k))
        for f in os.listdir(d):
            x, y = map(int, f.split(".")[0].split("_"))
            paths[(k, x, y)] = os.path.join(d, f)
            v = levels.setdefault(str(k), {"div": 1 if k <= 8 else 4, "tol": 0, "tiles": 0, "bytes": 0})
            v["tiles"] += 1; v["bytes"] += os.path.getsize(os.path.join(d, f))
    encoded = [tuple(map(int, f.split("_")[1:])) for f in os.listdir(os.path.join(WORK, "done")) if f.startswith("encode_")]
    eq = load("eqhealpix")
    lo, la = [], []
    for x, y in set().union(*(p["blocks"][b] for b in encoded)):
        a, b_ = eq.pixel_lonlat(13, FACE, x, y, W, np.array([0, W - 1, 0, W - 1]), np.array([0, 0, W - 1, W - 1]))
        lo += [a.min(), a.max()]; la += [b_.min(), b_.max()]
    box = (float(min(lo)), float(min(la)), float(max(lo)), float(max(la)))
    ed = editions.of({"sources": {t: {"files": [f[0] for f in v]} for t, v in p["files"].items()}})
    attribution = ("GSI Fundamental Geospatial Data (DEM), processed (resampled and re-tiled) by the Yotei project; "
                   "Survey Act use approval applied for, see https://github.com/dwg7/yotei. Sea: produced using Copernicus WorldDEM-30 "
                   "\u00a9 DLR e.V. 2010-2014 and \u00a9 Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.")
    out = P["out"]; os.makedirs(out, exist_ok=True)
    meta = {"name": "yotei-hokkaido", "healpix": {"scheme": "healpix-face", "face": FACE, "z": "Norder", "x": "ix", "y": "iy", "tileY": "up"},
            "description": "Project Yotei: Hokkaido, elevation on EqualTiles A (HEALPix, authalic, GRS80), hpxd version 1/2.", "attribution": attribution}
    hx.write_pmtiles(os.path.join(out, "face1.pmtiles"), paths, meta, box, (ROOT, 13))
    n = os.path.getsize(os.path.join(out, "face1.pmtiles"))
    index = {"made": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()), "lat": "authalic", "ellipsoid": "GRS80",
             "source": "Project Yotei (Hokkaido) from GSI Fundamental Geospatial Data DEM (1 m, 5 m, 10 m) and Copernicus GLO-30 (sea), resampled once onto HEALPix cells",
             "attribution": attribution, "editions": ed, "kind": "raster-dem", "format": "hpxd", "encoding": "hpxd-v2", "width": W,
             "minOrder": ROOT, "maxOrder": 13, "rootOrder": ROOT, "tol": 0, "levels": levels,
             "faces": [{"face": FACE, "file": "face1.pmtiles", "tiles": len(paths), "bytes": n}], "tiles": len(paths), "bytes": n}
    json.dump(index, open(os.path.join(out, "index.json"), "w"), indent=1)
    print(f"face1.pmtiles: {len(paths)} tiles, {n / 1e6:.1f} MB, bounds {[round(v, 4) for v in box]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["plan", "build", "encode", "bundle"]); ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    os.makedirs(WORK, exist_ok=True)
    lock = open(os.path.join(WORK, "lock"), "w")    # held until this process ends
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(f"another blocks.py is at work in {WORK}")
    if a.step == "plan":
        plan()
    else:
        p = read_plan()
        if a.step == "bundle":
            bundle(p)
        else:
            {"build": build, "encode": encode}[a.step](p, chosen(p, a.only))
