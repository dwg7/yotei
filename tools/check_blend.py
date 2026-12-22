# Checks of tools/blend.py for one site: the layered resampling reproduces the earlier composite (I0); 1 m and sea
# pixels unchanged (I1); nothing changes farther than DIST from a finer tier (I2); size of the changes against the edge
# offsets (I3); tile-by-tile equals one pass over the whole mosaic (I4); C9e as frozen (mean step across a tier boundary
# / mean step inside, land only) before and after. Run: .venv/bin/python -I tools/check_blend.py <site> < /dev/null
import glob, json, os, sys, importlib.util as iu
import numpy as np
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sp = iu.spec_from_file_location("blend", os.path.join(root, "tools", "blend.py")); bl = iu.module_from_spec(sp); sp.loader.exec_module(bl)
site = sys.argv[1]; W = 512
base = os.path.join(root, f"work_{site}")
tiles = sorted(tuple(map(int, os.path.basename(f).split(".")[0].split("_"))) for f in glob.glob(os.path.join(base, "n13", "*.h.npy")))
ix0, iy0 = min(t[0] for t in tiles), min(t[1] for t in tiles)
shape = ((max(t[1] for t in tiles) - iy0 + 1) * W, (max(t[0] for t in tiles) - ix0 + 1) * W)


def mosaic(d, name, dtype=np.float32, fill=np.nan):
    a = np.full(shape, fill, dtype=dtype)
    for ix, iy in tiles:
        f = os.path.join(d, f"{ix}_{iy}.{name}.npy")
        if os.path.exists(f):
            a[(iy - iy0) * W:(iy - iy0 + 1) * W, (ix - ix0) * W:(ix - ix0 + 1) * W] = np.load(f)
    return a


same = lambda a, b: (a == b) | (np.isnan(a) & np.isnan(b))
L = mosaic(os.path.join(base, "n13"), "l", np.uint8, 0)
H0 = mosaic(os.path.join(base, "n13"), "h")
HL = mosaic(os.path.join(base, "n13L"), "h")
F = mosaic(os.path.join(root, f"work_{site}{bl.SUFFIX}", "n13"), "h")
res = {"I0_layered_composite_differs_px": int((~same(H0, HL)).sum())}
res["I1_changed_1m_px"] = int((~same(H0, F) & (L == 1)).sum())   # the sea tier is checked after the fringe rules below
res["I1_nan_mask_differs_px"] = int((np.isnan(H0) != np.isnan(F)).sum())
chg = ~same(H0, F)
for t, finer in ((2, L == 1), (3, (L == 1) | (L == 2))):
    if finer.any() and (chg & (L == t)).any():
        _, _, dist = bl.nearest_seed(finer, bl.DIST + 8)
        res[f"I2_tier{t}_changed_beyond_DIST_px"] = int((chg & (L == t) & (dist > bl.DIST + 1)).sum())
layers = {t: mosaic(os.path.join(base, "n13L"), f"t{t}") for t in (1, 2, 3)}
sea_layer = mosaic(os.path.join(base, "n13L"), "t4")
layers, H1, L1 = bl.apply_fringe(layers, H0, L, sea_layer)       # H1, L1: after the coastal fringe rule, before blending
LF = mosaic(os.path.join(root, f"work_{site}{bl.SUFFIX}", "n13"), "l", np.uint8, 0)
res["sea_px_set_to_0"] = int(((L == 4) & (H0 > 0) & (H1 == 0)).sum()); res["I1_sea_px_raised_or_moved_otherwise"] = int(((L == 4) & ~same(H0, F) & ~((H0 > 0) & (F == 0))).sum())
res["fringe_10m_px_to_sea"] = int(((L == 3) & (L1 != 3)).sum()); res["fringe_10m_px_left"] = int((L1 == 3).sum())
res["I4_lineage_px_differ"] = int((L1 != LF).sum())
whole, offs = bl.blend(layers, H1)
diff = np.abs(np.nan_to_num(whole) - np.nan_to_num(F))
res["I4_tile_vs_whole_px_differ"] = int((~same(whole, F)).sum()); res["I4_max_abs_diff_m"] = float(diff.max())
d = np.abs(F - H0)[chg]
res["I3_changed_px"] = int(chg.sum()); res["I3_changed_more_than_10m_px"] = int((d > 10).sum()); res["I3_change_abs_median_p99_max"] = [round(float(np.median(d)), 3), round(float(np.percentile(d, 99)), 3), round(float(d.max()), 3)]
res["I3_edge_offset_abs_median_p99_max"] = [round(float(np.median(np.abs(offs))), 3), round(float(np.percentile(np.abs(offs), 99)), 3), round(float(np.abs(offs).max()), 3)]


def c9e(H, L):
    land = (~np.isnan(H)) & ~((L == 4) & (H <= 2.0))
    out = {}
    for t1, t2, name in ((1, 2, "1m|5m"), (2, 3, "5m|10m"), (1, 3, "1m|10m")):
        cross, inside = [], []
        for ax in (0, 1):
            a = H[:-1] if ax == 0 else H[:, :-1]; b = H[1:] if ax == 0 else H[:, 1:]
            la = L[:-1] if ax == 0 else L[:, :-1]; lb = L[1:] if ax == 0 else L[:, 1:]
            m = (land[:-1] if ax == 0 else land[:, :-1]) & (land[1:] if ax == 0 else land[:, 1:])
            s = np.abs(a - b)
            cross.append(s[m & (((la == t1) & (lb == t2)) | ((la == t2) & (lb == t1)))])
            inside.append(s[m & (la == lb) & ((la == t1) | (la == t2))])
        c, i = np.concatenate(cross), np.concatenate(inside)
        if c.size:
            out[name] = {"pairs": int(c.size), "mean_cross": round(float(c.mean()), 3), "mean_inside": round(float(i.mean()), 3), "ratio": round(float(c.mean() / i.mean()), 2),
                         "median_cross": round(float(np.median(c)), 3), "p99_cross": round(float(np.percentile(c, 99)), 3)}
    return out


res["C9e_before"] = c9e(H0, L); res["C9e_after"] = c9e(F, LF)
json.dump(res, open(os.path.join(root, "documents", "reports", f"blend_{site}{bl.SUFFIX}.json"), "w"), indent=1)
for k, v in res.items():
    print(k, json.dumps(v))
