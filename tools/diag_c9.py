# Post-hoc diagnostics for C9c and C9e (added after the first C9 numbers; they do not replace the frozen criteria).
# Run: /opt/homebrew/bin/python3 -I tools/diag_c9.py <site> < /dev/null
import glob, os, sys, json
import numpy as np
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
site = sys.argv[1]; W = 512
src = os.path.join(root, f"work_{site}", "n13")
tiles = sorted(tuple(map(int, os.path.basename(f).split(".")[0].split("_"))) for f in glob.glob(os.path.join(src, "*.h.npy")))
ix0, iy0 = min(t[0] for t in tiles), min(t[1] for t in tiles)
nx, ny = max(t[0] for t in tiles) - ix0 + 1, max(t[1] for t in tiles) - iy0 + 1
H = np.full((ny * W, nx * W), np.nan, np.float32); L = np.zeros((ny * W, nx * W), np.uint8)
for ix, iy in tiles:
    sl = (slice((iy - iy0) * W, (iy - iy0 + 1) * W), slice((ix - ix0) * W, (ix - ix0 + 1) * W))
    H[sl] = np.load(os.path.join(src, f"{ix}_{iy}.h.npy")); L[sl] = np.load(os.path.join(src, f"{ix}_{iy}.l.npy"))
land = (~np.isnan(H)) & ~((L == 4) & (H <= 2.0))
out = {}
for t1, t2, name in ((1, 2, "1m|5m"), (2, 3, "5m|10m"), (1, 3, "1m|10m")):
    sg, ab = [], []
    for ax in (0, 1):
        a = H[:-1] if ax == 0 else H[:, :-1]; b = H[1:] if ax == 0 else H[:, 1:]
        la = L[:-1] if ax == 0 else L[:, :-1]; lb = L[1:] if ax == 0 else L[:, 1:]
        m = (land[:-1] if ax == 0 else land[:, :-1]) & (land[1:] if ax == 0 else land[:, 1:])
        p = m & (la == t1) & (lb == t2); q = m & (la == t2) & (lb == t1)
        d = np.concatenate([(a - b)[p], (b - a)[q]])        # always finer tier minus coarser tier
        sg.append(d)
        ins = m & (la == lb) & (la == t1); ab.append(np.abs((a - b)[ins]))
    d = np.concatenate(sg); ins = np.concatenate(ab)
    if d.size:
        out[name] = {"pairs": int(d.size), "finer_minus_coarser_mean": round(float(d.mean()), 3), "median": round(float(np.median(d)), 3),
                     "abs_median": round(float(np.median(np.abs(d))), 3), "abs_p90": round(float(np.percentile(np.abs(d), 90)), 3),
                     "inside_finer_abs_median": round(float(np.median(ins)), 3), "inside_finer_abs_mean": round(float(ins.mean()), 3)}
print(site, json.dumps(out))
