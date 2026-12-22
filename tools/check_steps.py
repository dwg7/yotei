# Steps that show when zoomed out or at the edge of the data: at each level, how far the tiles stand from the source
# data at that level's own resolution, inside the finest (Norder 13) tiles and in the margin around them. A difference between the two
# medians is a step a viewer can see. Only pixels with GSI data count (tiers 1 to 3).
#   .venv/bin/python -I tools/check_steps.py <work folder> <inputs folder> [inventory with view_lonlat] < /dev/null
#   e.g. tools/check_steps.py work_final_shiripa_F10 inputs_final_shiripa
import glob, importlib.util as iu, json, os, sys
import multiprocessing as mp
import numpy as np

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = 512


def load(name, path):
    sp = iu.spec_from_file_location(name, path); m = iu.module_from_spec(sp); sp.loader.exec_module(m); return m


def job(args):
    order, ix, iy, path, inputs, fine, view = args
    os.environ["YOTEI_INPUTS"] = inputs
    out = load("outside", os.path.join(root, "tools", "outside.py"))
    r = out.resampler()
    eq = load("eqhealpix", os.path.join(root, "tools", "eqhealpix.py"))
    step = 4                                                  # every 4th pixel each way is plenty for medians
    ref, lin = r.resample_tile(order, 1, ix, iy, ss=4 if order < 11 else 3)
    h = np.load(path)
    rows, cols = np.mgrid[0:W:step, 0:W:step]
    lon, lat = eq.pixel_lonlat(order, 1, ix, iy, W, cols, rows)
    d = h[::step, ::step] - ref[::step, ::step]
    ok = ~np.isnan(d) & np.isin(lin[::step, ::step], (1, 2, 3))
    f = 2 ** (13 - order)                                     # which Norder-13 tile each pixel lies in
    tx, ty = (ix * W + cols) * f // W, (iy * W + rows) * f // W
    inw = np.isin(tx * 100000 + ty, fine)
    inv = (lon >= view[0]) & (lon <= view[2]) & (lat >= view[1]) & (lat <= view[3])
    return order, d[ok & inw].astype(np.float32), d[ok & inv & ~inw].astype(np.float32)


if __name__ == "__main__":
    work, inputs = sys.argv[1], sys.argv[2]
    inv = json.load(open(sys.argv[3] if len(sys.argv) > 3 else os.path.join(root, work, "inventory.json")))
    window = inv["window_lonlat"]
    fine = np.array([a * 100000 + b for a, b in inv["tiles"]])
    view = inv.get("view_lonlat") or (window[0] - 0.123, window[1] - 0.09, window[2] + 0.123, window[3] + 0.09)
    jobs = []
    for k in range(9, 14):
        for f in glob.glob(os.path.join(root, work, f"n{k}", "*.h.npy")):
            ix, iy = map(int, os.path.basename(f).split(".")[0].split("_"))
            jobs.append((k, ix, iy, f, inputs, fine, view))
    with mp.get_context("spawn").Pool(4) as pool:
        res = pool.map(job, jobs, chunksize=4)
    print(f"{work}: tile minus source at the same level (m); land pixels with GSI data")
    for k in range(9, 14):
        for name, i in (("inside", 1), ("margin", 2)):
            d = np.concatenate([x[i] for x in res if x[0] == k] or [np.zeros(0)])
            if d.size:
                print(f"  Norder {k} {name}: median {np.median(d):+6.2f}  p95 |d| {np.percentile(np.abs(d), 95):6.2f}  ({d.size} samples)")
            else:
                print(f"  Norder {k} {name}: no samples")
